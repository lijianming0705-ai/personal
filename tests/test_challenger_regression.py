from __future__ import annotations

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import pytest

import agy_provider
import db
import decision_engine
import rag_engine


# ---------------------------------------------------------------------------
# 1. Real agy.EXE NDJSON stream-json parser regression
# ---------------------------------------------------------------------------


def test_extract_stream_json_parts_real_agy_shapes() -> None:
    """Verify _extract_stream_json_parts parses actual agy.EXE --output-format stream-json events."""
    ev_init = {
        "event": "init",
        "conversation_id": "0a428dce-d627-404e-8804-d2a2191f0efc",
        "init": {"model": "gemini-4-neon-high", "cwd": "D:\\dev\\personal"},
    }
    assert agy_provider._extract_stream_json_parts(ev_init) == ("", "", 0, False)

    ev_user = {
        "event": "step_update",
        "step_update": {"step_index": 0, "state": "DONE", "step_type": "user_input"},
    }
    assert agy_provider._extract_stream_json_parts(ev_user) == ("", "", 0, False)

    ev_thought = {
        "event": "step_update",
        "step_update": {
            "step_index": 1,
            "state": "ACTIVE",
            "step_type": "agent_thought",
            "thinking_delta": "Checking constraints...",
        },
    }
    assert agy_provider._extract_stream_json_parts(ev_thought) == (
        "Checking constraints...",
        "",
        0,
        False,
    )

    ev_resp_1 = {
        "event": "step_update",
        "step_update": {
            "step_index": 1,
            "state": "ACTIVE",
            "step_type": "agent_response",
            "text_delta": "OK",
        },
    }
    assert agy_provider._extract_stream_json_parts(ev_resp_1) == ("", "OK", 0, False)

    ev_resp_2 = {
        "event": "step_update",
        "step_update": {
            "step_index": 1,
            "state": "DONE",
            "step_type": "agent_response",
            "text_delta": "\n",
            "duration_seconds": 2.45,
            "usage": {"input_tokens": 2187, "output_tokens": 20, "total_tokens": 2207},
        },
    }
    assert agy_provider._extract_stream_json_parts(ev_resp_2) == ("", "\n", 2207, False)

    ev_result = {
        "event": "result",
        "result": {
            "status": "SUCCESS",
            "response": "OK\n",
            "duration_seconds": 31.24,
            "usage": {"input_tokens": 2187, "output_tokens": 20, "total_tokens": 2207},
        },
    }
    assert agy_provider._extract_stream_json_parts(ev_result) == ("", "OK\n", 2207, True)


def test_agy_provider_stream_chat_with_captured_ndjson(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify AntigravityCLIProvider.stream_chat deduplicates result.response and emits usage without invoking live agy.EXE."""
    fake_bin = tmp_path / "agy.EXE"
    fake_bin.write_text("", encoding="utf-8")

    ndjson_lines = [
        json.dumps({"event": "init", "init": {"model": "gemini-4-neon-high"}}).encode() + b"\n",
        json.dumps(
            {
                "event": "step_update",
                "step_update": {"step_type": "agent_thought", "thinking_delta": "Think1"},
            }
        ).encode()
        + b"\n",
        json.dumps(
            {
                "event": "step_update",
                "step_update": {"step_type": "agent_response", "text_delta": "OK"},
            }
        ).encode()
        + b"\n",
        json.dumps(
            {
                "event": "step_update",
                "step_update": {
                    "step_type": "agent_response",
                    "text_delta": "\n",
                    "usage": {"total_tokens": 2207},
                },
            }
        ).encode()
        + b"\n",
        json.dumps(
            {
                "event": "result",
                "result": {
                    "status": "SUCCESS",
                    "response": "OK\n",
                    "usage": {"total_tokens": 2207},
                },
            }
        ).encode()
        + b"\n",
    ]

    class _FakeStdout:
        def __init__(self, lines: list[bytes]) -> None:
            self._lines = list(lines)

        async def readline(self) -> bytes:
            return self._lines.pop(0) if self._lines else b""

    class _FakeStderr:
        async def read(self) -> bytes:
            return b""

    class _FakeProc:
        returncode: int | None = None

        def __init__(self, lines: list[bytes]) -> None:
            self.stdout = _FakeStdout(lines)
            self.stderr = _FakeStderr()

        async def wait(self) -> int:
            self.returncode = 0
            return 0

        def kill(self) -> None:
            self.returncode = -9

    async def _fake_exec(*_args: Any, **_kwargs: Any) -> _FakeProc:
        return _FakeProc(ndjson_lines)

    monkeypatch.setenv("ALLOW_CUSTOM_AGY_BINARY", "true")
    monkeypatch.setattr(agy_provider.asyncio, "create_subprocess_exec", _fake_exec)

    async def _collect() -> tuple[str, str, int]:
        prov = agy_provider.AntigravityCLIProvider(binary_path=str(fake_bin), default_model="neon4")
        thinking = ""
        text = ""
        tokens = 0
        async for ch in prov.stream_chat(
            [{"role": "user", "content": "Reply with only OK"}],
            model="neon4",
            mode="mentor",
        ):
            if ch.kind == "thinking":
                thinking += ch.delta
            elif ch.kind == "text":
                text += ch.delta
            elif ch.kind == "usage":
                tokens = max(tokens, ch.tokens_used)
        return thinking, text, tokens

    thinking, text, tokens = asyncio.run(_collect())
    assert thinking == "Think1"
    assert text == "OK\n"
    assert tokens == 2207


# ---------------------------------------------------------------------------
# 2. RAG Adversarial Queries & Short-Word / Emoji Recall
# ---------------------------------------------------------------------------


def test_rag_adversarial_queries_and_short_fallback(
    client: Any, isolated_env: dict[str, Path]
) -> None:
    proj = client.post(
        "/api/projects",
        json={"title": "RAG Adversarial", "vision": "Ensure FTS5 and SQL safety"},
    ).json()
    pid = proj["id"]

    r_doc = client.post(
        "/api/documents",
        json={
            "project_id": pid,
            "stage_num": 1,
            "title": "Unicode & Symbol Doc 🚀",
            "content": "精力管理与5000天倒计时。\nCafé naïve résumé.\nC++ and AI latency 累 止损.\n🚀🔥 emoji line.",
        },
    )
    assert r_doc.status_code == 201

    for q in (
        "",
        "   \t\n  ",
        "精力管理 " * 250,
        "a" * 4000,
        "Café naïve résumé",
        "🚀🔥",
        "𠀀𠀁",
        "' OR 1=1; --",
        '"); DROP TABLE documents; --',
        "AND OR NOT * : () ^",
        '"unclosed quote " test',
        "NEAR(精力 管理, 3)",
        "-title:test *foo* ^bar",
        "累",
        "AI",
        "C++",
    ):
        resp = client.get("/api/rag/search", params={"q": q, "include_global": True})
        assert resp.status_code == 200
        body = resp.json()
        assert "results" in body and "total_hits" in body

    assert client.get("/api/rag/search", params={"q": "累", "project_id": pid}).json()["total_hits"] >= 1
    assert client.get("/api/rag/search", params={"q": "AI", "project_id": pid}).json()["total_hits"] >= 1
    assert client.get("/api/rag/search", params={"q": "🚀🔥", "project_id": pid}).json()["total_hits"] >= 1

    # Direct 20,000-char query
    conn = db.get_connection(isolated_env["db_path"])
    try:
        res_20k = rag_engine.search_rag(conn, "精力管理 " * 4000, include_global=True)
        assert isinstance(res_20k, list)
    finally:
        conn.close()

    # Tables intact after SQLi probes
    docs_after = client.get("/api/documents", params={"project_id": pid})
    assert docs_after.status_code == 200
    assert len(docs_after.json()["items"]) == 1


# ---------------------------------------------------------------------------
# 3. PERT / Workflow Validation & 3-Node Cycle Rollback
# ---------------------------------------------------------------------------


def test_pert_validation_rejects_invalid_metrics_and_cycles(client: Any) -> None:
    pid = client.post(
        "/api/projects",
        json={"title": "PERT Validation", "vision": "Reject invalid PERT/duration/actuals"},
    ).json()["id"]

    # Zero and negative duration_days rejected
    for bad_dur in (0.0, -5.0):
        r = client.post(
            f"/api/projects/{pid}/workflow/nodes",
            json={"stage_num": 1, "title": "BadDur", "duration_days": bad_dur},
        )
        assert r.status_code == 400
        assert r.json()["code"] == "INVALID_WORKFLOW_METRICS"

    # Inverted PERT (o_days > m_days > p_days) and <= 0 rejected
    for pert in (
        {"o_days": 10.0, "m_days": 5.0, "p_days": 2.0},
        {"o_days": 0.0, "m_days": 2.0, "p_days": 4.0},
        {"o_days": 2.0, "m_days": 1.0, "p_days": 4.0},
    ):
        r = client.post(
            f"/api/projects/{pid}/workflow/nodes",
            json={"stage_num": 2, "title": "BadPERT", **pert},
        )
        assert r.status_code == 400
        assert r.json()["code"] == "INVALID_WORKFLOW_METRICS"

    # Valid diamond + disconnected component DAG
    n_s = client.post(
        f"/api/projects/{pid}/workflow/nodes",
        json={"stage_num": 1, "title": "S", "o_days": 0.25, "m_days": 0.75, "p_days": 1.5, "rcf_multiplier": 1.35},
    ).json()["node"]
    assert n_s["duration_days"] == pytest.approx(0.79, abs=0.01)

    n_a = client.post(
        f"/api/projects/{pid}/workflow/nodes",
        json={"stage_num": 2, "title": "A", "o_days": 3.0, "m_days": 4.0, "p_days": 5.0, "rcf_multiplier": 1.0, "dependencies": [n_s["id"]]},
    ).json()["node"]
    n_b = client.post(
        f"/api/projects/{pid}/workflow/nodes",
        json={"stage_num": 2, "title": "B", "o_days": 1.0, "m_days": 1.0, "p_days": 1.0, "rcf_multiplier": 1.0, "dependencies": [n_s["id"]]},
    ).json()["node"]
    n_e = client.post(
        f"/api/projects/{pid}/workflow/nodes",
        json={"stage_num": 3, "title": "E", "o_days": 2.0, "m_days": 2.0, "p_days": 2.0, "rcf_multiplier": 1.0, "dependencies": [n_a["id"], n_b["id"]]},
    ).json()["node"]
    n_x = client.post(
        f"/api/projects/{pid}/workflow/nodes",
        json={"stage_num": 1, "title": "X", "o_days": 1.0, "m_days": 1.0, "p_days": 1.0, "rcf_multiplier": 1.0},
    ).json()["node"]

    # Negative actual_days rejected
    r_neg_act = client.patch(f"/api/workflow/nodes/{n_a['id']}", json={"actual_days": -3.0})
    assert r_neg_act.status_code == 400
    assert r_neg_act.json()["code"] == "INVALID_WORKFLOW_METRICS"

    # 3-node cycle on PATCH rejected with rollback
    r_cyc = client.patch(f"/api/workflow/nodes/{n_s['id']}", json={"dependencies": [n_e["id"]]})
    assert r_cyc.status_code == 400
    assert r_cyc.json()["code"] == "CYCLE_DETECTED"

    wf = client.get(f"/api/projects/{pid}/workflow").json()
    by_id = {n["id"]: n for n in wf["nodes"]}
    assert wf["critical_path_ids"] == [n_s["id"], n_a["id"], n_e["id"]]
    assert by_id[n_b["id"]]["slack"] == pytest.approx(3.0, abs=1e-4)
    assert by_id[n_x["id"]]["is_critical"] is False


# ---------------------------------------------------------------------------
# 4. Multipart Upload Security & UTF-8 BOM Handling
# ---------------------------------------------------------------------------


def test_multipart_upload_rejects_binary_and_strips_bom(client: Any) -> None:
    pid = client.post(
        "/api/projects",
        json={"title": "Upload Security", "vision": "Reject binary and strip BOM"},
    ).json()["id"]

    # Path traversal filename must not write outside
    r_trav = client.post(
        "/api/documents/upload",
        data={"project_id": pid, "stage_num": "1", "title": ""},
        files={"file": ("../../evil.md", b"# Safe Content\nNo disk write", "text/markdown")},
    )
    assert r_trav.status_code == 201
    assert not Path(r"d:\dev\evil.md").exists()

    # Unsupported extension rejected
    r_exe = client.post(
        "/api/documents/upload",
        data={"project_id": pid, "stage_num": "1"},
        files={"file": ("malware.exe", b"MZ\x90\x00\x03\x00", "application/octet-stream")},
    )
    assert r_exe.status_code == 400
    assert r_exe.json()["code"] == "UNSUPPORTED_FILE_TYPE"

    # Extensionless binary payload rejected
    r_bin = client.post(
        "/api/documents/upload",
        data={"project_id": pid, "stage_num": "1"},
        files={"file": ("binary_payload", b"\x00\x01\x02\x7fELF\xff\xfe", "application/octet-stream")},
    )
    assert r_bin.status_code == 400

    # UTF-8 BOM stripped & Chinese filename indexed in RAG
    bom_bytes = "\ufeff# 阶段二复盘\n关键信号：不要忽略精力阈值。".encode("utf-8")
    r_bom = client.post(
        "/api/documents/upload",
        data={"project_id": pid, "stage_num": "2", "title": ""},
        files={"file": ("阶段二_复盘笔记.md", bom_bytes, "text/markdown")},
    )
    assert r_bom.status_code == 201
    doc_bom = r_bom.json()
    assert not doc_bom["content"].startswith("\ufeff")
    assert doc_bom["content"].startswith("# 阶段二复盘")
    assert client.get("/api/rag/search", params={"q": "精力阈值", "project_id": pid}).json()["total_hits"] >= 1

    # Empty .md upload handled cleanly
    r_empty = client.post(
        "/api/documents/upload",
        data={"project_id": pid, "stage_num": "1", "title": "EmptyUpload"},
        files={"file": ("empty.md", b"", "text/markdown")},
    )
    assert r_empty.status_code == 201


# ---------------------------------------------------------------------------
# 5. Mentor Code-Leakage Guardrail Hardening & Energy State Formatting
# ---------------------------------------------------------------------------


def test_mentor_guardrail_catches_unclosed_and_unfenced_code() -> None:
    notice = decision_engine.GUARDRAIL_NOTICE

    unclosed_py = (
        "诊断如下：\n```python\n"
        "import sqlite3\n"
        "def save_row(conn, val):\n"
        "    # insert into table\n"
        "    conn.execute('INSERT INTO t VALUES (?)', (val,))\n"
        "    for item in [1, 2, 3]:\n"
        "        print(item)\n"
        "    return True\n"
    )
    out_unclosed = decision_engine.sanitize_mentor_response(unclosed_py)
    assert notice in out_unclosed and "def save_row" not in out_unclosed

    unfenced_py = (
        "你可以这样写：\n"
        "import sqlite3\n"
        "def run_job(items):\n"
        "    results = []\n"
        "    for item in items:\n"
        "        results.append(item * 2)\n"
        "    return results\n"
    )
    out_py = decision_engine.sanitize_mentor_response(unfenced_py)
    assert notice in out_py and "def run_job" not in out_py

    unfenced_sql = (
        "CREATE TABLE projects (\n"
        "    id TEXT PRIMARY KEY,\n"
        "    title TEXT NOT NULL,\n"
        "    vision TEXT NOT NULL,\n"
        "    status TEXT DEFAULT 'active',\n"
        "    created_at TEXT NOT NULL\n"
        ");\n"
    )
    out_sql = decision_engine.sanitize_mentor_response(unfenced_sql)
    assert notice in out_sql and "CREATE TABLE projects" not in out_sql

    pseudo_4 = (
        "框架逻辑：\n```pseudocode\n"
        "IF energy < 45 THEN\n"
        "  switch_to_recovery()\n"
        "  defer_high_load_nodes()\n"
        "END IF\n"
        "```\n"
    )
    out_pseudo = decision_engine.sanitize_mentor_response(pseudo_4)
    assert notice not in out_pseudo and "switch_to_recovery" in out_pseudo


# ---------------------------------------------------------------------------
# 6. Decision Gates: Type 1 Low-Risk & All-Violating Compensatory Veto
# ---------------------------------------------------------------------------


def test_decision_gates_type1_and_all_violated_compensatory_veto(
    seeded_db_conn: Any,
) -> None:
    proj = db.list_projects(seeded_db_conn)[0]
    telemetry = decision_engine._collect_project_telemetry(seeded_db_conn, proj["id"])

    # RULE_TYPE1_ONEWAY_DOOR: rev=3.0, risk=3.0 must force TYPE_1_IRREVERSIBLE & disallow decisive
    matrix_ok = decision_engine.weighted_decision_matrix(
        [{"name": "收益", "weight": 0.5}, {"name": "安全与可逆性", "weight": 0.5}],
        [
            {"name": "Opt1", "scores": {"收益": 9.0, "安全与可逆性": 8.0}},
            {"name": "Opt2", "scores": {"收益": 6.0, "安全与可逆性": 8.0}},
        ],
    )
    roi_t1 = decision_engine.risk_roi_evaluator(
        option_name="Opt1",
        expected_upside=9.0,
        resource_cost=2.0,
        risk_level=3.0,
        reversibility=3.0,
    )
    gates_t1 = decision_engine.evaluate_decision_gates(matrix_ok, roi_t1, telemetry)
    assert gates_t1["door_type"] == "TYPE_1_IRREVERSIBLE"
    assert gates_t1["posture"] != "decisive"
    assert roi_t1["posture"] != "decisive"
    assert "RULE_TYPE1_ONEWAY_DOOR" in gates_t1["flag_ids"]
    assert gates_t1["pre_mortem_causes"]
    assert gates_t1["stop_loss_gates"]

    # RULE_COMPENSATORY_VETO when ALL options violate safety < 3.5: must NOT promote worse safety option
    matrix_all_bad = decision_engine.weighted_decision_matrix(
        [{"name": "Upside", "weight": 0.85}, {"name": "Safety", "weight": 0.15}],
        [
            {"name": "Bad1", "scores": {"Upside": 9.5, "Safety": 2.0}},
            {"name": "Bad2", "scores": {"Upside": 8.0, "Safety": 1.0}},
        ],
    )
    roi_bad = decision_engine.risk_roi_evaluator(
        option_name="Bad1",
        expected_upside=9.0,
        resource_cost=5.0,
        risk_level=4.0,
        reversibility=7.0,
    )
    gates_bad = decision_engine.evaluate_decision_gates(matrix_all_bad, roi_bad, telemetry)
    assert gates_bad["vetoed_by_floor"] is True
    assert matrix_all_bad["winner"] == "Bad1"
    assert gates_bad["posture"] == "cautious"


# ---------------------------------------------------------------------------
# 7. Concurrent Focus Limit Race (SQLite BEGIN IMMEDIATE)
# ---------------------------------------------------------------------------


def test_focus_limit_concurrent_creation_and_activation(
    isolated_env: dict[str, Path],
) -> None:
    db_path = isolated_env["db_path"]
    db.init_db(db_path)

    def _create_direct(idx: int) -> tuple[int, str]:
        conn = db.get_connection(db_path)
        try:
            p = db.create_project(
                conn,
                {"title": f"Race-{idx}", "vision": f"V-{idx}", "status": "active"},
            )
            return 201, p["id"]
        except db.AppError as exc:
            return exc.status_code, exc.code
        finally:
            conn.close()

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = [f.result() for f in as_completed([pool.submit(_create_direct, i) for i in range(10)])]

    ok = [r for r in results if r[0] == 201]
    rej = [r for r in results if r[0] == 409 and r[1] == "FOCUS_LIMIT_REACHED"]
    assert len(ok) == 3
    assert len(rej) == 7

    # Also test concurrent activation of paused projects when 3 active already exist
    conn_setup = db.get_connection(db_path)
    try:
        paused_ids = [
            db.create_project(conn_setup, {"title": f"Paused-{i}", "vision": "V", "status": "paused"})["id"]
            for i in range(4)
        ]
    finally:
        conn_setup.close()

    def _activate(pid: str) -> tuple[int, str]:
        conn = db.get_connection(db_path)
        try:
            db.update_project(conn, pid, {"status": "active"})
            return 200, ""
        except db.AppError as exc:
            return exc.status_code, exc.code
        finally:
            conn.close()

    with ThreadPoolExecutor(max_workers=4) as pool:
        act_results = [f.result() for f in as_completed([pool.submit(_activate, pid) for pid in paused_ids])]

    assert all(code == 409 and err == "FOCUS_LIMIT_REACHED" for code, err in act_results)

    conn_verify = db.get_connection(db_path)
    try:
        active_cnt = conn_verify.execute("SELECT COUNT(*) FROM projects WHERE status = 'active'").fetchone()[0]
        assert active_cnt == 3
    finally:
        conn_verify.close()
