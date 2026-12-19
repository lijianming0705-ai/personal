from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Iterator

import httpx
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import db
import seed


def _write_isolated_config(config_path: Path, force_local_ai: bool = True) -> Path:
    payload = {
        "provider": "antigravity_cli",
        "model": "gemini-4-neon-high",
        "agy_binary_path": "",
        "agy_effort": "",
        "timeout_s": 120,
        "force_local_ai": force_local_ai,
    }
    config_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return config_path


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    """Isolate DB, config.json, and deterministic local AI per test."""
    db_path = tmp_path / "test_personal_5000.db"
    cfg_path = _write_isolated_config(tmp_path / "test_config.json", force_local_ai=True)

    monkeypatch.setenv("PERSONAL_DB_PATH", str(db_path))
    monkeypatch.setenv("PERSONAL_CONFIG_PATH", str(cfg_path))
    monkeypatch.setenv("PERSONAL_DOCS_DIR", str(ROOT_DIR / "docs"))
    monkeypatch.setenv("FORCE_LOCAL_AI", "true")
    monkeypatch.setenv("ALLOW_CUSTOM_AGY_BINARY", "false")

    return {"tmp_path": tmp_path, "db_path": db_path, "config_path": cfg_path}


@pytest.fixture()
def db_conn(isolated_env: dict[str, Path]) -> Iterator[Any]:
    db.init_db(isolated_env["db_path"])
    conn = db.get_connection(isolated_env["db_path"])
    try:
        yield conn
    finally:
        conn.close()


@pytest.fixture()
def seeded_db_conn(db_conn: Any) -> Any:
    seed.sync_workspace_docs(db_conn)
    seed.ensure_demo_seed(db_conn)
    return db_conn


@pytest.fixture()
def client(isolated_env: dict[str, Path]) -> Iterator[Any]:
    from fastapi.testclient import TestClient
    import app as app_module

    with TestClient(app_module.app) as test_client:
        yield test_client


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def live_server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    """Start a real uvicorn server against an isolated temporary DB & config for Playwright E2E."""
    tmp_dir = tmp_path_factory.mktemp("e2e_server")
    db_path = tmp_dir / "e2e_personal_5000.db"
    cfg_path = _write_isolated_config(tmp_dir / "e2e_config.json", force_local_ai=True)
    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"

    env = os.environ.copy()
    env["PERSONAL_DB_PATH"] = str(db_path)
    env["PERSONAL_CONFIG_PATH"] = str(cfg_path)
    env["PERSONAL_DOCS_DIR"] = str(ROOT_DIR / "docs")
    env["FORCE_LOCAL_AI"] = "true"
    env["ALLOW_CUSTOM_AGY_BINARY"] = "false"

    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        cwd=str(ROOT_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    deadline = time.monotonic() + 30.0
    ready = False
    last_err: Exception | None = None
    with httpx.Client(trust_env=False, timeout=10.0) as probe_client:
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                out, err = proc.communicate(timeout=3)
                raise RuntimeError(
                    f"uvicorn exited early with code {proc.returncode}:\n{out.decode(errors='replace')}\n{err.decode(errors='replace')}"
                )
            try:
                resp = probe_client.get(f"{base_url}/api/status")
                if resp.status_code == 200:
                    ready = True
                    break
            except Exception as exc:
                last_err = exc
            time.sleep(0.25)

    if not ready:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        raise RuntimeError(f"Live uvicorn server failed to become ready at {base_url}: {last_err}")

    try:
        yield base_url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(tmp_dir, ignore_errors=True)
