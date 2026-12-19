from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import cpm_engine
import rag_engine
import seed

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "workspace" / "personal_5000.db"
DEFAULT_CONFIG_PATH = BASE_DIR / "config.json"


class AppError(Exception):
    """Structured domain/HTTP error carrying status_code, detail, code, and extra payload."""

    def __init__(
        self,
        status_code: int,
        detail: str,
        code: str = "ERROR",
        extra: dict[str, Any] | None = None,
    ):
        self.status_code = int(status_code)
        self.detail = detail
        self.code = code
        self.extra = extra or {}
        super().__init__(detail)


def get_db_path() -> Path:
    raw = os.environ.get("PERSONAL_DB_PATH")
    if raw and raw.strip():
        return Path(raw.strip()).expanduser().resolve()
    return DEFAULT_DB_PATH.resolve()


def get_config_path() -> Path:
    raw = os.environ.get("PERSONAL_CONFIG_PATH")
    if raw and raw.strip():
        return Path(raw.strip()).expanduser().resolve()
    return DEFAULT_CONFIG_PATH.resolve()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _today_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _json_loads(raw: Any, default: Any) -> Any:
    if raw is None:
        return default
    if isinstance(raw, (list, dict)):
        return raw
    try:
        return json.loads(raw)
    except Exception:
        return default


def get_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = Path(db_path).expanduser().resolve() if db_path else get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    if conn.in_transaction:
        yield conn
        return
    conn.execute("BEGIN IMMEDIATE;")
    try:
        yield conn
        if conn.in_transaction:
            conn.execute("COMMIT;")
    except Exception:
        if conn.in_transaction:
            try:
                conn.execute("ROLLBACK;")
            except sqlite3.Error:
                pass
        raise


def init_db(db_path: str | Path | None = None) -> Path:
    path = Path(db_path).expanduser().resolve() if db_path else get_db_path()
    conn = get_connection(path)
    try:
        conn.executescript(
            """
                CREATE TABLE IF NOT EXISTS user_profile (
                    id TEXT PRIMARY KEY,
                    display_name TEXT NOT NULL DEFAULT 'Explorer',
                    birth_date TEXT NOT NULL DEFAULT '',
                    horizon_title TEXT NOT NULL DEFAULT '5000 Days Intentional Horizon',
                    horizon_start_date TEXT NOT NULL,
                    horizon_days INTEGER NOT NULL DEFAULT 5000,
                    daily_deep_work_budget_hours REAL NOT NULL DEFAULT 4.0,
                    max_active_projects INTEGER NOT NULL DEFAULT 3,
                    locale TEXT NOT NULL DEFAULT 'zh-CN',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS energy_logs (
                    id TEXT PRIMARY KEY,
                    log_date TEXT NOT NULL,
                    physical_energy INTEGER NOT NULL CHECK (physical_energy BETWEEN 1 AND 10),
                    mental_focus INTEGER NOT NULL CHECK (mental_focus BETWEEN 1 AND 10),
                    emotional_calm INTEGER NOT NULL CHECK (emotional_calm BETWEEN 1 AND 10),
                    sleep_hours REAL NOT NULL CHECK (sleep_hours BETWEEN 0 AND 24),
                    cognitive_load INTEGER NOT NULL CHECK (cognitive_load BETWEEN 1 AND 10),
                    deep_work_hours REAL NOT NULL DEFAULT 0.0,
                    mood_tag TEXT NOT NULL DEFAULT 'steady',
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_energy_logs_date
                    ON energy_logs(log_date DESC, created_at DESC);

                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    vision TEXT NOT NULL,
                    not_do_list TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'active'
                        CHECK (status IN ('active', 'paused', 'completed', 'archived')),
                    current_stage INTEGER NOT NULL DEFAULT 1 CHECK (current_stage BETWEEN 1 AND 6),
                    target_days INTEGER NOT NULL DEFAULT 90 CHECK (target_days BETWEEN 1 AND 5000),
                    energy_requirement TEXT NOT NULL DEFAULT 'medium'
                        CHECK (energy_requirement IN ('low', 'medium', 'high')),
                    priority_rank INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS stage_checklist_items (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                    stage_num INTEGER NOT NULL CHECK (stage_num BETWEEN 1 AND 6),
                    code TEXT NOT NULL DEFAULT '',
                    sort_order INTEGER NOT NULL DEFAULT 0,
                    check_type TEXT NOT NULL DEFAULT 'Do-Confirm'
                        CHECK (check_type IN ('Read-Do', 'Do-Confirm')),
                    title TEXT NOT NULL,
                    guidance_tip TEXT NOT NULL DEFAULT '',
                    blindspot_trap TEXT NOT NULL DEFAULT '',
                    evidence_required TEXT NOT NULL DEFAULT '',
                    gate_severity TEXT NOT NULL DEFAULT 'WARNING'
                        CHECK (gate_severity IN ('BLOCKING', 'WARNING')),
                    is_critical_gate INTEGER NOT NULL DEFAULT 0 CHECK (is_critical_gate IN (0, 1)),
                    is_checked INTEGER NOT NULL DEFAULT 0 CHECK (is_checked IN (0, 1)),
                    evidence_note TEXT NOT NULL DEFAULT '',
                    checked_at TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_checklist_proj_stage
                    ON stage_checklist_items(project_id, stage_num, sort_order);

                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    project_id TEXT REFERENCES projects(id) ON DELETE CASCADE,
                    stage_num INTEGER NOT NULL DEFAULT 0 CHECK (stage_num BETWEEN 0 AND 6),
                    title TEXT NOT NULL,
                    doc_type TEXT NOT NULL DEFAULT 'markdown'
                        CHECK (doc_type IN ('markdown', 'note', 'reflection', 'research', 'artifact')),
                    content TEXT NOT NULL,
                    source_ref TEXT NOT NULL DEFAULT '',
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    word_count INTEGER NOT NULL DEFAULT 0,
                    content_hash TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_documents_proj_stage
                    ON documents(project_id, stage_num, updated_at DESC);

                CREATE TABLE IF NOT EXISTS qa_archive (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                    stage_num INTEGER NOT NULL CHECK (stage_num BETWEEN 1 AND 6),
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    thinking TEXT NOT NULL DEFAULT '',
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL,
                    mode TEXT NOT NULL CHECK (mode IN ('antigravity_cli', 'local_mentor')),
                    citations_json TEXT NOT NULL DEFAULT '[]',
                    tokens_used INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_qa_proj_stage
                    ON qa_archive(project_id, stage_num, created_at DESC);

                CREATE TABLE IF NOT EXISTS rag_chunks (
                    id TEXT PRIMARY KEY,
                    source_type TEXT NOT NULL CHECK (source_type IN ('doc', 'qa', 'decision')),
                    source_id TEXT NOT NULL,
                    project_id TEXT,
                    stage_num INTEGER NOT NULL DEFAULT 0,
                    title TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    line_start INTEGER NOT NULL DEFAULT 1,
                    line_end INTEGER NOT NULL DEFAULT 1,
                    content TEXT NOT NULL,
                    search_tokens TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_rag_source
                    ON rag_chunks(source_type, source_id);

                CREATE VIRTUAL TABLE IF NOT EXISTS rag_chunks_fts USING fts5(
                    chunk_id UNINDEXED,
                    title,
                    content,
                    search_tokens,
                    tokenize='unicode61'
                );

                CREATE TABLE IF NOT EXISTS workflow_nodes (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                    stage_num INTEGER NOT NULL CHECK (stage_num BETWEEN 1 AND 6),
                    title TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    duration_days REAL NOT NULL DEFAULT 3.0,
                    o_days REAL NOT NULL DEFAULT 2.0,
                    m_days REAL NOT NULL DEFAULT 3.0,
                    p_days REAL NOT NULL DEFAULT 5.0,
                    actual_days REAL DEFAULT NULL,
                    rcf_multiplier REAL NOT NULL DEFAULT 1.35,
                    cognitive_load TEXT NOT NULL DEFAULT 'medium'
                        CHECK (cognitive_load IN ('low', 'medium', 'high')),
                    required_peak_blocks INTEGER NOT NULL DEFAULT 2,
                    energy_cost INTEGER NOT NULL DEFAULT 5 CHECK (energy_cost BETWEEN 1 AND 10),
                    status TEXT NOT NULL DEFAULT 'todo'
                        CHECK (status IN ('todo', 'in_progress', 'done', 'blocked')),
                    dependencies_json TEXT NOT NULL DEFAULT '[]',
                    owner_note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_wf_project
                    ON workflow_nodes(project_id, stage_num);

                CREATE TABLE IF NOT EXISTS risk_warnings (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                    severity TEXT NOT NULL CHECK (severity IN ('red', 'amber', 'watch')),
                    category TEXT NOT NULL CHECK (category IN ('energy', 'critical_path', 'stage_gate', 'evidence', 'focus')),
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    recommendation TEXT NOT NULL,
                    citations_json TEXT NOT NULL DEFAULT '[]',
                    acknowledged INTEGER NOT NULL DEFAULT 0 CHECK (acknowledged IN (0, 1)),
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_risks_project
                    ON risk_warnings(project_id, acknowledged, created_at DESC);

                CREATE TABLE IF NOT EXISTS project_decisions (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                    stage_num INTEGER NOT NULL DEFAULT 5,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    user_prior_hypothesis TEXT NOT NULL DEFAULT '',
                    recommended_option TEXT NOT NULL,
                    confidence INTEGER NOT NULL,
                    verdict TEXT NOT NULL,
                    door_type TEXT NOT NULL DEFAULT 'TYPE_2_REVERSIBLE'
                        CHECK (door_type IN ('TYPE_1_IRREVERSIBLE', 'TYPE_2_REVERSIBLE')),
                    vetoed_by_floor INTEGER NOT NULL DEFAULT 0 CHECK (vetoed_by_floor IN (0, 1)),
                    pre_mortem_causes_json TEXT NOT NULL DEFAULT '[]',
                    stop_loss_gates_json TEXT NOT NULL DEFAULT '[]',
                    gate_flags_json TEXT NOT NULL DEFAULT '[]',
                    rag_citations_json TEXT NOT NULL DEFAULT '[]',
                    decision_json TEXT NOT NULL,
                    chain_json TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    tokens_used INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_proj_decisions
                    ON project_decisions(project_id, created_at DESC);
                """
        )

        with transaction(conn):
            existing_profile = conn.execute(
                "SELECT id FROM user_profile WHERE id = 'default'"
            ).fetchone()
            if existing_profile is None:
                now_ts = _now_iso()
                conn.execute(
                    """
                    INSERT INTO user_profile (
                        id, display_name, birth_date, horizon_title,
                        horizon_start_date, horizon_days, daily_deep_work_budget_hours,
                        max_active_projects, locale, updated_at
                    ) VALUES ('default', 'Explorer', '', '5000 Days Intentional Horizon', ?, 5000, 4.0, 3, 'zh-CN', ?)
                    """,
                    (_today_str(), now_ts),
                )
    finally:
        conn.close()
    return path


# ---------------------------------------------------------------------------
# Profile & 5000-Day Countdown
# ---------------------------------------------------------------------------

def _row_to_profile(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "display_name": row["display_name"],
        "birth_date": row["birth_date"],
        "horizon_title": row["horizon_title"],
        "horizon_start_date": row["horizon_start_date"],
        "horizon_days": int(row["horizon_days"]),
        "daily_deep_work_budget_hours": float(row["daily_deep_work_budget_hours"]),
        "max_active_projects": int(row["max_active_projects"]),
        "locale": row["locale"],
        "updated_at": row["updated_at"],
    }


def get_profile_and_countdown(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM user_profile WHERE id = 'default'").fetchone()
    if row is None:
        now_ts = _now_iso()
        with transaction(conn):
            conn.execute(
                """
                INSERT OR IGNORE INTO user_profile (
                    id, display_name, birth_date, horizon_title,
                    horizon_start_date, horizon_days, daily_deep_work_budget_hours,
                    max_active_projects, locale, updated_at
                ) VALUES ('default', 'Explorer', '', '5000 Days Intentional Horizon', ?, 5000, 4.0, 3, 'zh-CN', ?)
                """,
                (_today_str(), now_ts),
            )
        row = conn.execute("SELECT * FROM user_profile WHERE id = 'default'").fetchone()

    profile = _row_to_profile(row)
    try:
        start_dt = date.fromisoformat(profile["horizon_start_date"][:10])
    except Exception:
        start_dt = datetime.now(timezone.utc).date()

    today_dt = datetime.now(timezone.utc).date()
    days_elapsed = max(0, (today_dt - start_dt).days)
    horizon_days = max(1, profile["horizon_days"])
    days_remaining = max(0, horizon_days - days_elapsed)
    pct_elapsed = round(min(100.0, (days_elapsed / horizon_days) * 100.0), 2)
    weeks_remaining = round(days_remaining / 7.0, 1)
    deep_work_hours_remaining = round(
        days_remaining * profile["daily_deep_work_budget_hours"], 1
    )

    active_count = int(
        conn.execute("SELECT COUNT(*) FROM projects WHERE status = 'active'").fetchone()[0]
    )
    max_active = int(profile["max_active_projects"])
    focus_slots_available = max(0, max_active - active_count)

    return {
        "profile": profile,
        "countdown": {
            "days_elapsed": days_elapsed,
            "days_remaining": days_remaining,
            "pct_elapsed": pct_elapsed,
            "weeks_remaining": weeks_remaining,
            "deep_work_hours_remaining": deep_work_hours_remaining,
            "active_projects_count": active_count,
            "max_active_projects": max_active,
            "focus_slots_available": focus_slots_available,
        },
    }


def update_profile(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    allowed = {
        "display_name",
        "birth_date",
        "horizon_title",
        "horizon_start_date",
        "horizon_days",
        "daily_deep_work_budget_hours",
        "max_active_projects",
        "locale",
    }
    updates: dict[str, Any] = {}
    for k, v in (data or {}).items():
        if k in allowed and v is not None:
            updates[k] = v

    if "horizon_days" in updates:
        updates["horizon_days"] = max(1, int(updates["horizon_days"]))
    if "daily_deep_work_budget_hours" in updates:
        val = float(updates["daily_deep_work_budget_hours"])
        if val <= 0 or val > 16:
            raise AppError(400, "daily_deep_work_budget_hours must be in (0, 16].", "INVALID_PROFILE")
        updates["daily_deep_work_budget_hours"] = round(val, 2)
    if "max_active_projects" in updates:
        val_p = int(updates["max_active_projects"])
        if val_p < 1 or val_p > 10:
            raise AppError(400, "max_active_projects must be between 1 and 10.", "INVALID_PROFILE")
        updates["max_active_projects"] = val_p
    if "horizon_start_date" in updates:
        try:
            date.fromisoformat(str(updates["horizon_start_date"])[:10])
        except ValueError as exc:
            raise AppError(400, "Invalid horizon_start_date format (YYYY-MM-DD).", "INVALID_DATE") from exc

    if updates:
        updates["updated_at"] = _now_iso()
        set_sql = ", ".join(f"{col} = ?" for col in updates.keys())
        with transaction(conn):
            conn.execute(
                f"UPDATE user_profile SET {set_sql} WHERE id = 'default'",
                list(updates.values()),
            )
    return get_profile_and_countdown(conn)


# ---------------------------------------------------------------------------
# Energy Telemetry
# ---------------------------------------------------------------------------

def _row_to_energy(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "log_date": row["log_date"],
        "physical_energy": int(row["physical_energy"]),
        "mental_focus": int(row["mental_focus"]),
        "emotional_calm": int(row["emotional_calm"]),
        "sleep_hours": float(row["sleep_hours"]),
        "cognitive_load": int(row["cognitive_load"]),
        "deep_work_hours": float(row["deep_work_hours"]),
        "mood_tag": row["mood_tag"],
        "notes": row["notes"],
        "created_at": row["created_at"],
    }


def _score_energy_entry(entry: dict[str, Any]) -> float:
    sleep_norm = min(10.0, (float(entry["sleep_hours"]) / 8.0) * 10.0)
    raw_score = (
        float(entry["physical_energy"]) * 0.30
        + float(entry["mental_focus"]) * 0.35
        + float(entry["emotional_calm"]) * 0.20
        + sleep_norm * 0.15
    ) * 10.0
    load_penalty = max(0.0, (float(entry["cognitive_load"]) - 7.0) * 4.0)
    return round(max(0.0, min(100.0, raw_score - load_penalty)), 1)


def compute_energy_summary(logs: list[dict[str, Any]]) -> dict[str, Any]:
    if not logs:
        baseline = {
            "physical_energy": 7,
            "mental_focus": 7,
            "emotional_calm": 7,
            "sleep_hours": 7.0,
            "cognitive_load": 5,
        }
        score = _score_energy_entry(baseline)
        return {
            "composite_energy_score": score,
            "burnout_risk": "low",
            "energy_trend": "stable",
            "drift_signals": [],
            "recommended_mode": "deep_push",
            "logs_count": 0,
        }

    latest = logs[0]
    composite = _score_energy_entry(latest)
    recent3 = logs[:3]
    recent2 = logs[:2]

    avg_load_3 = sum(float(x["cognitive_load"]) for x in recent3) / len(recent3)
    avg_sleep_3 = sum(float(x["sleep_hours"]) for x in recent3) / len(recent3)
    avg_sleep_2 = sum(float(x["sleep_hours"]) for x in recent2) / len(recent2)

    drift_signals: list[str] = []
    if composite < 45.0:
        drift_signals.append(f"composite_energy_low ({composite}/100 < 45)")
    elif composite < 60.0:
        drift_signals.append(f"composite_energy_depleted ({composite}/100 < 60)")

    if len(recent3) >= 3 and avg_load_3 >= 8.5 and avg_sleep_3 < 6.5:
        drift_signals.append(
            f"sustained_3day_overload (avg_load={avg_load_3:.1f}, avg_sleep={avg_sleep_3:.1f}h)"
        )
    if len(recent2) >= 2 and avg_sleep_2 < 6.0:
        drift_signals.append(f"sleep_debt_2day (avg_sleep={avg_sleep_2:.1f}h < 6.0h)")
    elif float(latest["sleep_hours"]) < 6.0:
        drift_signals.append(f"acute_sleep_deficit ({latest['sleep_hours']}h < 6.0h)")

    if int(latest["cognitive_load"]) >= 9:
        drift_signals.append(f"peak_cognitive_overload (load={latest['cognitive_load']}/10)")
    elif int(latest["cognitive_load"]) >= 7:
        drift_signals.append(f"elevated_cognitive_load (load={latest['cognitive_load']}/10)")

    if composite < 45.0 or (len(recent3) >= 3 and avg_load_3 >= 8.5 and avg_sleep_3 < 6.5):
        burnout_risk = "critical"
    elif composite < 60.0 or (len(recent2) >= 2 and avg_sleep_2 < 6.0) or int(latest["cognitive_load"]) >= 9:
        burnout_risk = "high"
    elif composite < 75.0 or int(latest["cognitive_load"]) >= 7:
        burnout_risk = "moderate"
    else:
        burnout_risk = "low"

    if burnout_risk in ("critical", "high"):
        recommended_mode = "recovery_protect"
    elif burnout_risk == "moderate":
        recommended_mode = "steady_maintain"
    else:
        recommended_mode = "deep_push"

    if len(logs) < 2:
        energy_trend = "stable"
    else:
        prev_scores = [_score_energy_entry(item) for item in logs[1:5]]
        prev_avg = sum(prev_scores) / len(prev_scores)
        delta = composite - prev_avg
        if delta >= 4.0:
            energy_trend = "improving"
        elif delta <= -4.0:
            energy_trend = "declining"
        else:
            energy_trend = "stable"

    return {
        "composite_energy_score": composite,
        "burnout_risk": burnout_risk,
        "energy_trend": energy_trend,
        "drift_signals": drift_signals,
        "recommended_mode": recommended_mode,
        "logs_count": len(logs),
    }


def log_energy(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    eng_id = _new_id("eng")
    log_date = str(data.get("log_date") or _today_str())[:10]
    physical = int(data["physical_energy"])
    mental = int(data["mental_focus"])
    calm = int(data["emotional_calm"])
    sleep_h = float(data["sleep_hours"])
    cog_load = int(data["cognitive_load"])
    deep_h = float(data.get("deep_work_hours") or 0.0)
    mood_tag = str(data.get("mood_tag") or "steady")[:40]
    notes = str(data.get("notes") or "")
    now_ts = _now_iso()

    for name, val in (
        ("physical_energy", physical),
        ("mental_focus", mental),
        ("emotional_calm", calm),
        ("cognitive_load", cog_load),
    ):
        if not (1 <= val <= 10):
            raise AppError(400, f"{name} must be between 1 and 10.", "INVALID_ENERGY_METRIC")
    if not (0.0 <= sleep_h <= 24.0):
        raise AppError(400, "sleep_hours must be between 0 and 24.", "INVALID_ENERGY_METRIC")

    with transaction(conn):
        conn.execute(
            """
            INSERT INTO energy_logs (
                id, log_date, physical_energy, mental_focus, emotional_calm,
                sleep_hours, cognitive_load, deep_work_hours, mood_tag, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (eng_id, log_date, physical, mental, calm, sleep_h, cog_load, deep_h, mood_tag, notes, now_ts),
        )

    row = conn.execute("SELECT * FROM energy_logs WHERE id = ?", (eng_id,)).fetchone()
    bundle = get_energy_logs_and_summary(conn, days=14)
    return {"entry": _row_to_energy(row), "summary": bundle["summary"]}


def get_energy_logs_and_summary(
    conn: sqlite3.Connection, days: int = 14
) -> dict[str, Any]:
    limit = max(1, min(int(days or 14) * 4, 200))
    rows = conn.execute(
        "SELECT * FROM energy_logs ORDER BY log_date DESC, created_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    logs = [_row_to_energy(r) for r in rows]
    summary = compute_energy_summary(logs)
    return {"logs": logs, "summary": summary}


# ---------------------------------------------------------------------------
# Projects, Checklists & Stage Gate Advancement
# ---------------------------------------------------------------------------

def _row_to_project(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "title": row["title"],
        "vision": row["vision"],
        "not_do_list": row["not_do_list"],
        "status": row["status"],
        "current_stage": int(row["current_stage"]),
        "target_days": int(row["target_days"]),
        "energy_requirement": row["energy_requirement"],
        "priority_rank": int(row["priority_rank"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _row_to_checklist(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "stage_num": int(row["stage_num"]),
        "code": row["code"],
        "sort_order": int(row["sort_order"]),
        "check_type": row["check_type"],
        "title": row["title"],
        "guidance_tip": row["guidance_tip"],
        "blindspot_trap": row["blindspot_trap"],
        "evidence_required": row["evidence_required"],
        "gate_severity": row["gate_severity"],
        "is_critical_gate": int(row["is_critical_gate"]),
        "is_checked": int(row["is_checked"]),
        "evidence_note": row["evidence_note"],
        "checked_at": row["checked_at"],
    }


def _check_active_focus_limit(
    conn: sqlite3.Connection, exclude_project_id: str | None = None
) -> None:
    prof = conn.execute(
        "SELECT max_active_projects FROM user_profile WHERE id = 'default'"
    ).fetchone()
    max_active = int(prof["max_active_projects"]) if prof else 3
    if exclude_project_id:
        active_count = int(
            conn.execute(
                "SELECT COUNT(*) FROM projects WHERE status = 'active' AND id != ?",
                (exclude_project_id,),
            ).fetchone()[0]
        )
    else:
        active_count = int(
            conn.execute("SELECT COUNT(*) FROM projects WHERE status = 'active'").fetchone()[0]
        )
    if active_count >= max_active:
        raise AppError(
            409,
            f"Focus limit reached: at most {max_active} active projects allowed under 5000 Days focus constraint.",
            code="FOCUS_LIMIT_REACHED",
            extra={
                "active_projects_count": active_count,
                "max_active_projects": max_active,
            },
        )


def create_project(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    title = str(data.get("title") or "").strip()
    vision = str(data.get("vision") or "").strip()
    if not title or not vision:
        raise AppError(400, "Project title and vision are required.", "INVALID_PROJECT")

    status = str(data.get("status") or "active")
    if status not in ("active", "paused", "completed", "archived"):
        raise AppError(400, f"Invalid project status '{status}'.", "INVALID_PROJECT")

    target_days = int(data.get("target_days") or 90)
    if not (1 <= target_days <= 5000):
        raise AppError(400, "target_days must be between 1 and 5000.", "INVALID_PROJECT")

    energy_req = str(data.get("energy_requirement") or "medium")
    if energy_req not in ("low", "medium", "high"):
        raise AppError(400, "Invalid energy_requirement.", "INVALID_PROJECT")

    not_do_list = str(data.get("not_do_list") or "")
    priority_rank = int(data.get("priority_rank") or 1)
    seed_starter = bool(data.get("seed_starter_workflow", False))

    prj_id = _new_id("prj")
    now_ts = _now_iso()

    with transaction(conn):
        if status == "active":
            _check_active_focus_limit(conn)
        conn.execute(
            """
            INSERT INTO projects (
                id, title, vision, not_do_list, status, current_stage,
                target_days, energy_requirement, priority_rank, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?)
            """,
            (prj_id, title, vision, not_do_list, status, target_days, energy_req, priority_rank, now_ts, now_ts),
        )
        seed.seed_project_checklists(conn, prj_id)
        if seed_starter:
            seed.seed_starter_workflow(conn, prj_id)

    return get_project(conn, prj_id)


def get_project(conn: sqlite3.Connection, project_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        raise AppError(404, f"Project '{project_id}' not found.", code="PROJECT_NOT_FOUND")
    return _row_to_project(row)


def list_projects(
    conn: sqlite3.Connection, status: str | None = None
) -> list[dict[str, Any]]:
    if status:
        rows = conn.execute(
            "SELECT * FROM projects WHERE status = ? ORDER BY priority_rank ASC, updated_at DESC",
            (status,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM projects ORDER BY priority_rank ASC, updated_at DESC"
        ).fetchall()

    energy_summary = get_energy_logs_and_summary(conn, days=14)["summary"]
    profile_data = get_profile_and_countdown(conn)["profile"]
    daily_budget = float(profile_data["daily_deep_work_budget_hours"])

    items: list[dict[str, Any]] = []
    for row in rows:
        proj = _row_to_project(row)
        pid = proj["id"]
        stages = get_project_stages(conn, pid)
        cur_stage_obj = next(
            (s for s in stages if s["stage_num"] == proj["current_stage"]), stages[0]
        )
        total_chk = sum(s["total_items"] for s in stages)
        done_chk = sum(s["checked_items"] for s in stages)
        overall_pct = round((done_chk / max(1, total_chk)) * 100.0, 1)

        wf_nodes = list_workflow_nodes(conn, pid)
        cpm = cpm_engine.compute_cpm_and_ccpm(
            wf_nodes,
            latest_energy_composite=energy_summary["composite_energy_score"],
            burnout_risk=energy_summary["burnout_risk"],
            daily_deep_work_budget_hours=daily_budget,
        )
        risk_counts = {"red": 0, "amber": 0, "watch": 0}
        for r in conn.execute(
            "SELECT severity, COUNT(*) AS cnt FROM risk_warnings WHERE project_id = ? AND acknowledged = 0 GROUP BY severity",
            (pid,),
        ).fetchall():
            sev = r["severity"]
            if sev in risk_counts:
                risk_counts[sev] = int(r["cnt"])

        proj["readiness_summary"] = {
            "current_stage_readiness_pct": cur_stage_obj["readiness_pct"],
            "current_stage_gate_status": cur_stage_obj["gate_status"],
            "overall_readiness_pct": overall_pct,
        }
        proj["cpm_summary"] = {
            "node_count": len(wf_nodes),
            "total_duration": cpm["total_duration"],
            "project_buffer_days": cpm["project_buffer_days"],
            "fever_zone": cpm["fever_zone"],
            "energy_bottlenecks_count": cpm["energy_bottlenecks_count"],
        }
        proj["risk_summary"] = risk_counts
        items.append(proj)
    return items


def update_project(
    conn: sqlite3.Connection, project_id: str, data: dict[str, Any]
) -> dict[str, Any]:
    existing = get_project(conn, project_id)
    allowed = {
        "title",
        "vision",
        "not_do_list",
        "status",
        "current_stage",
        "target_days",
        "energy_requirement",
        "priority_rank",
    }
    updates: dict[str, Any] = {}
    for k, v in (data or {}).items():
        if k in allowed and v is not None:
            updates[k] = v

    if "status" in updates and updates["status"] not in (
        "active",
        "paused",
        "completed",
        "archived",
    ):
        raise AppError(400, f"Invalid status '{updates['status']}'.", "INVALID_PROJECT")
    if "current_stage" in updates:
        st = int(updates["current_stage"])
        if not (1 <= st <= 6):
            raise AppError(400, "current_stage must be between 1 and 6.", "INVALID_PROJECT")
        updates["current_stage"] = st
    if "target_days" in updates:
        td = int(updates["target_days"])
        if not (1 <= td <= 5000):
            raise AppError(400, "target_days must be between 1 and 5000.", "INVALID_PROJECT")
        updates["target_days"] = td

    if updates:
        updates["updated_at"] = _now_iso()
        set_sql = ", ".join(f"{col} = ?" for col in updates.keys())
        with transaction(conn):
            if updates.get("status") == "active" and existing["status"] != "active":
                _check_active_focus_limit(conn, exclude_project_id=project_id)
            conn.execute(
                f"UPDATE projects SET {set_sql} WHERE id = ?",
                [*updates.values(), project_id],
            )
    return get_project(conn, project_id)


def delete_project(conn: sqlite3.Connection, project_id: str) -> bool:
    get_project(conn, project_id)
    with transaction(conn):
        # Atomically purge all RAG chunks & FTS rows belonging to this project or its children
        chunk_rows = conn.execute(
            """
            SELECT id FROM rag_chunks
            WHERE project_id = ?
               OR (source_type = 'doc' AND source_id IN (SELECT id FROM documents WHERE project_id = ?))
               OR (source_type = 'qa' AND source_id IN (SELECT id FROM qa_archive WHERE project_id = ?))
               OR (source_type = 'decision' AND source_id IN (SELECT id FROM project_decisions WHERE project_id = ?))
            """,
            (project_id, project_id, project_id, project_id),
        ).fetchall()
        chunk_ids = [r[0] for r in chunk_rows]
        if chunk_ids:
            placeholders = ",".join("?" for _ in chunk_ids)
            conn.execute(
                f"DELETE FROM rag_chunks_fts WHERE chunk_id IN ({placeholders})",
                chunk_ids,
            )
            conn.execute(
                f"DELETE FROM rag_chunks WHERE id IN ({placeholders})",
                chunk_ids,
            )
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    return True


def get_project_stages(conn: sqlite3.Connection, project_id: str) -> list[dict[str, Any]]:
    get_project(conn, project_id)
    rows = conn.execute(
        """
        SELECT * FROM stage_checklist_items
        WHERE project_id = ?
        ORDER BY stage_num ASC, sort_order ASC, id ASC
        """,
        (project_id,),
    ).fetchall()
    by_stage: dict[int, list[dict[str, Any]]] = {i: [] for i in range(1, 7)}
    for r in rows:
        item = _row_to_checklist(r)
        by_stage[item["stage_num"]].append(item)

    stages: list[dict[str, Any]] = []
    for sdef in seed.STAGE_DEFINITIONS:
        snum = sdef["stage_num"]
        items = by_stage[snum]
        total_items = len(items)
        checked_items = sum(1 for x in items if x["is_checked"] == 1)
        readiness_pct = round((checked_items / max(1, total_items)) * 100.0, 1)

        crit_items = [x for x in items if x["is_critical_gate"] == 1]
        crit_total = len(crit_items)
        crit_passed = sum(
            1
            for x in crit_items
            if x["is_checked"] == 1 and bool((x["evidence_note"] or "").strip())
        )
        gate_status = "passed" if crit_passed == crit_total else "blocked"
        blindspot_warnings = [
            {
                "id": x["id"],
                "code": x["code"],
                "title": x["title"],
                "blindspot_trap": x["blindspot_trap"],
                "gate_severity": x["gate_severity"],
            }
            for x in items
            if x["is_checked"] == 0 and x["blindspot_trap"]
        ]

        stages.append(
            {
                "stage_num": snum,
                "name": sdef["name"],
                "short_name": sdef["short_name"],
                "en_name": sdef["en_name"],
                "goal": sdef["goal"],
                "mentor_role": sdef["mentor_role"],
                "total_items": total_items,
                "checked_items": checked_items,
                "readiness_pct": readiness_pct,
                "critical_gates_total": crit_total,
                "critical_gates_passed": crit_passed,
                "gate_status": gate_status,
                "blindspot_warnings": blindspot_warnings,
                "items": items,
            }
        )
    return stages


def update_checklist_item(
    conn: sqlite3.Connection,
    item_id: str,
    is_checked: int | bool | None = None,
    evidence_note: str | None = None,
) -> dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM stage_checklist_items WHERE id = ?", (item_id,)
    ).fetchone()
    if row is None:
        raise AppError(404, f"Checklist item '{item_id}' not found.", "CHECKLIST_NOT_FOUND")

    new_checked = int(row["is_checked"]) if is_checked is None else (1 if is_checked else 0)
    new_note = row["evidence_note"] if evidence_note is None else str(evidence_note)
    checked_at = row["checked_at"]
    if is_checked is not None:
        checked_at = _now_iso() if new_checked == 1 else None

    with transaction(conn):
        conn.execute(
            """
            UPDATE stage_checklist_items
            SET is_checked = ?, evidence_note = ?, checked_at = ?
            WHERE id = ?
            """,
            (new_checked, new_note, checked_at, item_id),
        )

    updated_row = conn.execute(
        "SELECT * FROM stage_checklist_items WHERE id = ?", (item_id,)
    ).fetchone()
    updated_item = _row_to_checklist(updated_row)
    stages = get_project_stages(conn, updated_item["project_id"])
    stage_obj = next(
        s for s in stages if s["stage_num"] == updated_item["stage_num"]
    )
    return {"item": updated_item, "stage": stage_obj}


def add_checklist_item(
    conn: sqlite3.Connection, project_id: str, data: dict[str, Any]
) -> dict[str, Any]:
    get_project(conn, project_id)
    stage_num = int(data.get("stage_num") or 1)
    if not (1 <= stage_num <= 6):
        raise AppError(400, "stage_num must be between 1 and 6.", "INVALID_STAGE")
    title = str(data.get("title") or "").strip()
    if not title:
        raise AppError(400, "Checklist item title is required.", "INVALID_CHECKLIST")

    check_type = str(data.get("check_type") or "Do-Confirm")
    if check_type not in ("Read-Do", "Do-Confirm"):
        check_type = "Do-Confirm"

    gate_severity = str(data.get("gate_severity") or "WARNING").upper()
    if gate_severity not in ("BLOCKING", "WARNING"):
        gate_severity = "WARNING"

    is_critical_gate = 1 if (gate_severity == "BLOCKING" or bool(data.get("is_critical_gate"))) else 0
    if is_critical_gate == 1:
        gate_severity = "BLOCKING"

    max_order_row = conn.execute(
        "SELECT COALESCE(MAX(sort_order), 0) FROM stage_checklist_items WHERE project_id = ? AND stage_num = ?",
        (project_id, stage_num),
    ).fetchone()
    sort_order = int(max_order_row[0]) + 1
    chk_id = _new_id("chk")

    with transaction(conn):
        conn.execute(
            """
            INSERT INTO stage_checklist_items (
                id, project_id, stage_num, code, sort_order, check_type, title,
                guidance_tip, blindspot_trap, evidence_required, gate_severity,
                is_critical_gate, is_checked, evidence_note, checked_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, '', NULL)
            """,
            (
                chk_id,
                project_id,
                stage_num,
                str(data.get("code") or ""),
                sort_order,
                check_type,
                title,
                str(data.get("guidance_tip") or ""),
                str(data.get("blindspot_trap") or ""),
                str(data.get("evidence_required") or ""),
                gate_severity,
                is_critical_gate,
            ),
        )
    row = conn.execute("SELECT * FROM stage_checklist_items WHERE id = ?", (chk_id,)).fetchone()
    return _row_to_checklist(row)


def advance_project_stage(
    conn: sqlite3.Connection, project_id: str, force: bool = False
) -> dict[str, Any]:
    with transaction(conn):
        proj = get_project(conn, project_id)
        cur_stage = int(proj["current_stage"])
        if not force:
            rows = conn.execute(
                """
                SELECT * FROM stage_checklist_items
                WHERE project_id = ? AND stage_num = ? AND is_critical_gate = 1
                ORDER BY sort_order ASC
                """,
                (project_id, cur_stage),
            ).fetchall()
            missing: list[dict[str, Any]] = []
            for r in rows:
                if int(r["is_checked"]) != 1:
                    missing.append(
                        {
                            "id": r["id"],
                            "code": r["code"],
                            "title": r["title"],
                            "reason": "unchecked",
                        }
                    )
                elif not str(r["evidence_note"] or "").strip():
                    missing.append(
                        {
                            "id": r["id"],
                            "code": r["code"],
                            "title": r["title"],
                            "reason": "missing_evidence",
                        }
                    )
            if missing:
                raise AppError(
                    409,
                    f"Stage {cur_stage} gate blocked: {len(missing)} critical gate item(s) incomplete.",
                    code="STAGE_GATE_BLOCKED",
                    extra={
                        "current_stage": cur_stage,
                        "missing_gates": missing,
                    },
                )

        now_ts = _now_iso()
        if cur_stage < 6:
            conn.execute(
                "UPDATE projects SET current_stage = ?, updated_at = ? WHERE id = ?",
                (cur_stage + 1, now_ts, project_id),
            )
        else:
            conn.execute(
                "UPDATE projects SET status = 'completed', updated_at = ? WHERE id = ?",
                (now_ts, project_id),
            )

    return {
        "project": get_project(conn, project_id),
        "stages": get_project_stages(conn, project_id),
    }


# ---------------------------------------------------------------------------
# Documents (with Atomic RAG Indexing & Purge)
# ---------------------------------------------------------------------------

def _row_to_document(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "stage_num": int(row["stage_num"]),
        "title": row["title"],
        "doc_type": row["doc_type"],
        "content": row["content"],
        "source_ref": row["source_ref"],
        "tags": _json_loads(row["tags_json"], []),
        "word_count": int(row["word_count"]),
        "content_hash": row["content_hash"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def create_document(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    project_id = data.get("project_id")
    if project_id is not None and str(project_id).strip():
        project_id = str(project_id).strip()
        get_project(conn, project_id)
    else:
        project_id = None

    stage_num = int(data.get("stage_num") if data.get("stage_num") is not None else 0)
    if not (0 <= stage_num <= 6):
        raise AppError(400, "stage_num must be between 0 and 6.", "INVALID_DOCUMENT")

    title = str(data.get("title") or "").strip()
    content = str(data.get("content") or "")
    if not title:
        raise AppError(400, "Document title is required.", "INVALID_DOCUMENT")

    doc_type = str(data.get("doc_type") or "markdown")
    if doc_type not in ("markdown", "note", "reflection", "research", "artifact"):
        doc_type = "markdown"

    source_ref = str(data.get("source_ref") or "")
    tags = data.get("tags") or []
    tags_json = json.dumps(list(tags), ensure_ascii=False)
    word_count = len(content.split())
    content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
    doc_id = _new_id("doc")
    now_ts = _now_iso()

    with transaction(conn):
        conn.execute(
            """
            INSERT INTO documents (
                id, project_id, stage_num, title, doc_type, content, source_ref,
                tags_json, word_count, content_hash, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                doc_id,
                project_id,
                stage_num,
                title,
                doc_type,
                content,
                source_ref,
                tags_json,
                word_count,
                content_hash,
                now_ts,
                now_ts,
            ),
        )
        rag_engine.index_document_chunks(
            conn,
            doc_id=doc_id,
            title=title,
            content=content,
            project_id=project_id,
            stage_num=stage_num,
            created_at=now_ts,
        )

    return get_document(conn, doc_id)


def get_document(conn: sqlite3.Connection, doc_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    if row is None:
        raise AppError(404, f"Document '{doc_id}' not found.", "DOCUMENT_NOT_FOUND")
    return _row_to_document(row)


def list_documents(
    conn: sqlite3.Connection,
    project_id: str | None = None,
    stage_num: int | None = None,
    include_global: bool = False,
) -> list[dict[str, Any]]:
    clauses: list[str] = ["1=1"]
    params: list[Any] = []
    if project_id is not None:
        if include_global:
            clauses.append("(project_id = ? OR project_id IS NULL)")
            params.append(project_id)
        else:
            clauses.append("project_id = ?")
            params.append(project_id)
    if stage_num is not None:
        s_val = int(stage_num)
        if include_global and project_id is not None and s_val > 0:
            clauses.append("(stage_num = ? OR (project_id IS NULL AND stage_num = 0))")
            params.append(s_val)
        else:
            clauses.append("stage_num = ?")
            params.append(s_val)

    sql = f"SELECT * FROM documents WHERE {' AND '.join(clauses)} ORDER BY updated_at DESC"
    rows = conn.execute(sql, params).fetchall()
    return [_row_to_document(r) for r in rows]


def update_document(
    conn: sqlite3.Connection, doc_id: str, data: dict[str, Any]
) -> dict[str, Any]:
    existing = get_document(conn, doc_id)
    new_title = str(data["title"]).strip() if data.get("title") is not None else existing["title"]
    new_content = str(data["content"]) if data.get("content") is not None else existing["content"]
    new_type = str(data["doc_type"]) if data.get("doc_type") is not None else existing["doc_type"]
    if new_type not in ("markdown", "note", "reflection", "research", "artifact"):
        new_type = existing["doc_type"]
    new_stage = int(data["stage_num"]) if data.get("stage_num") is not None else existing["stage_num"]
    if not (0 <= new_stage <= 6):
        raise AppError(400, "stage_num must be between 0 and 6.", "INVALID_DOCUMENT")
    new_tags = data["tags"] if data.get("tags") is not None else existing["tags"]
    tags_json = json.dumps(list(new_tags), ensure_ascii=False)
    word_count = len(new_content.split())
    content_hash = hashlib.sha256(new_content.encode("utf-8")).hexdigest()
    now_ts = _now_iso()

    with transaction(conn):
        rag_engine.purge_rag_for_source(conn, "doc", doc_id)
        conn.execute(
            """
            UPDATE documents
            SET title = ?, content = ?, doc_type = ?, stage_num = ?,
                tags_json = ?, word_count = ?, content_hash = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                new_title,
                new_content,
                new_type,
                new_stage,
                tags_json,
                word_count,
                content_hash,
                now_ts,
                doc_id,
            ),
        )
        rag_engine.index_document_chunks(
            conn,
            doc_id=doc_id,
            title=new_title,
            content=new_content,
            project_id=existing["project_id"],
            stage_num=new_stage,
            created_at=now_ts,
        )

    return get_document(conn, doc_id)


def delete_document(conn: sqlite3.Connection, doc_id: str) -> bool:
    get_document(conn, doc_id)
    with transaction(conn):
        rag_engine.purge_rag_for_source(conn, "doc", doc_id)
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    return True


# ---------------------------------------------------------------------------
# Q&A Archive
# ---------------------------------------------------------------------------

def _row_to_qa(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "stage_num": int(row["stage_num"]),
        "question": row["question"],
        "answer": row["answer"],
        "thinking": row["thinking"],
        "provider": row["provider"],
        "model": row["model"],
        "mode": row["mode"],
        "citations": _json_loads(row["citations_json"], []),
        "tokens_used": int(row["tokens_used"]),
        "created_at": row["created_at"],
    }


def create_qa_entry(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    project_id = str(data.get("project_id") or "")
    get_project(conn, project_id)
    stage_num = int(data.get("stage_num") or 1)
    if not (1 <= stage_num <= 6):
        raise AppError(400, "stage_num must be between 1 and 6.", "INVALID_QA")

    question = str(data.get("question") or "").strip()
    answer = str(data.get("answer") or "").strip()
    if not question or not answer:
        raise AppError(400, "question and answer are required.", "INVALID_QA")

    qa_id = _new_id("qa")
    now_ts = _now_iso()
    mode = str(data.get("mode") or "local_mentor")
    if mode not in ("antigravity_cli", "local_mentor"):
        mode = "local_mentor"

    citations_json = json.dumps(data.get("citations") or [], ensure_ascii=False)

    with transaction(conn):
        conn.execute(
            """
            INSERT INTO qa_archive (
                id, project_id, stage_num, question, answer, thinking,
                provider, model, mode, citations_json, tokens_used, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                qa_id,
                project_id,
                stage_num,
                question,
                answer,
                str(data.get("thinking") or ""),
                str(data.get("provider") or "antigravity_cli"),
                str(data.get("model") or "gemini-4-neon-high"),
                mode,
                citations_json,
                int(data.get("tokens_used") or 0),
                now_ts,
            ),
        )
        rag_engine.index_qa_chunks(
            conn,
            qa_id=qa_id,
            project_id=project_id,
            stage_num=stage_num,
            question=question,
            answer=answer,
            created_at=now_ts,
        )

    row = conn.execute("SELECT * FROM qa_archive WHERE id = ?", (qa_id,)).fetchone()
    return _row_to_qa(row)


def list_qa_entries(
    conn: sqlite3.Connection, project_id: str, stage_num: int | None = None
) -> list[dict[str, Any]]:
    get_project(conn, project_id)
    if stage_num is not None:
        rows = conn.execute(
            "SELECT * FROM qa_archive WHERE project_id = ? AND stage_num = ? ORDER BY created_at DESC",
            (project_id, int(stage_num)),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM qa_archive WHERE project_id = ? ORDER BY created_at DESC",
            (project_id,),
        ).fetchall()
    return [_row_to_qa(r) for r in rows]


def delete_qa_entry(conn: sqlite3.Connection, qa_id: str) -> bool:
    row = conn.execute("SELECT id FROM qa_archive WHERE id = ?", (qa_id,)).fetchone()
    if row is None:
        raise AppError(404, f"Q&A entry '{qa_id}' not found.", "QA_NOT_FOUND")
    with transaction(conn):
        rag_engine.purge_rag_for_source(conn, "qa", qa_id)
        conn.execute("DELETE FROM qa_archive WHERE id = ?", (qa_id,))
    return True


# ---------------------------------------------------------------------------
# Workflow Nodes (CPM + PERT + CCPM)
# ---------------------------------------------------------------------------

def _row_to_workflow_node(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "stage_num": int(row["stage_num"]),
        "title": row["title"],
        "description": row["description"],
        "duration_days": float(row["duration_days"]),
        "o_days": float(row["o_days"]),
        "m_days": float(row["m_days"]),
        "p_days": float(row["p_days"]),
        "actual_days": float(row["actual_days"]) if row["actual_days"] is not None else None,
        "rcf_multiplier": float(row["rcf_multiplier"]),
        "cognitive_load": row["cognitive_load"],
        "required_peak_blocks": int(row["required_peak_blocks"]),
        "energy_cost": int(row["energy_cost"]),
        "status": row["status"],
        "dependencies": _json_loads(row["dependencies_json"], []),
        "owner_note": row["owner_note"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def list_workflow_nodes(
    conn: sqlite3.Connection, project_id: str
) -> list[dict[str, Any]]:
    get_project(conn, project_id)
    rows = conn.execute(
        "SELECT * FROM workflow_nodes WHERE project_id = ? ORDER BY stage_num ASC, created_at ASC",
        (project_id,),
    ).fetchall()
    return [_row_to_workflow_node(r) for r in rows]


def _resolve_pert_fields(data: dict[str, Any], existing: dict[str, Any] | None = None) -> tuple[float, float, float, float, float]:
    if data.get("duration_days") is not None:
        raw_dur = float(data["duration_days"])
        if raw_dur <= 0:
            raise AppError(400, "duration_days must be > 0.", "INVALID_WORKFLOW_METRICS")

    if data.get("rcf_multiplier") is not None:
        raw_rcf = float(data["rcf_multiplier"])
        if raw_rcf <= 0:
            raise AppError(400, "rcf_multiplier must be > 0.", "INVALID_WORKFLOW_METRICS")
        rcf = round(raw_rcf, 2)
    else:
        rcf = float(existing["rcf_multiplier"] if existing else 1.35)

    has_pert = any(data.get(k) is not None for k in ("o_days", "m_days", "p_days"))
    if has_pert:
        o_val = float(data["o_days"]) if data.get("o_days") is not None else float(existing["o_days"] if existing else 2.0)
        m_val = float(data["m_days"]) if data.get("m_days") is not None else float(existing["m_days"] if existing else max(o_val, 3.0))
        p_val = float(data["p_days"]) if data.get("p_days") is not None else float(existing["p_days"] if existing else max(m_val, 5.0))
        if o_val <= 0 or m_val <= 0 or p_val <= 0:
            raise AppError(
                400,
                "PERT estimates o_days, m_days, and p_days must all be > 0.",
                "INVALID_WORKFLOW_METRICS",
            )
        if not (o_val <= m_val <= p_val):
            raise AppError(
                400,
                "PERT estimates must satisfy o_days <= m_days <= p_days.",
                "INVALID_WORKFLOW_METRICS",
            )
        o_val = round(o_val, 2)
        m_val = round(m_val, 2)
        p_val = round(p_val, 2)
        te = (o_val + 4.0 * m_val + p_val) / 6.0
        duration_days = round(te, 2)
        return duration_days, o_val, m_val, p_val, rcf

    if data.get("duration_days") is not None:
        dur = round(float(data["duration_days"]), 2)
        m_val = dur
        o_val = round(max(0.01, 0.75 * m_val), 2)
        p_val = round(max(m_val, 1.25 * m_val), 2)
        return dur, o_val, m_val, p_val, rcf

    if existing:
        return (
            float(existing["duration_days"]),
            float(existing["o_days"]),
            float(existing["m_days"]),
            float(existing["p_days"]),
            rcf,
        )

    return 3.0, 2.25, 3.0, 3.75, rcf


def create_workflow_node(
    conn: sqlite3.Connection, project_id: str, data: dict[str, Any]
) -> dict[str, Any]:
    get_project(conn, project_id)
    title = str(data.get("title") or "").strip()
    if not title:
        raise AppError(400, "Workflow node title is required.", "INVALID_WORKFLOW_NODE")

    stage_num = int(data.get("stage_num") or 1)
    if not (1 <= stage_num <= 6):
        raise AppError(400, "stage_num must be between 1 and 6.", "INVALID_WORKFLOW_NODE")

    dur, o_d, m_d, p_d, rcf = _resolve_pert_fields(data)
    cog = str(data.get("cognitive_load") or "medium")
    if cog not in ("low", "medium", "high"):
        cog = "medium"
    req_blocks = int(data.get("required_peak_blocks") if data.get("required_peak_blocks") is not None else 2)
    if req_blocks < 0:
        raise AppError(400, "required_peak_blocks must be >= 0.", "INVALID_WORKFLOW_METRICS")
    ecost = int(data.get("energy_cost") if data.get("energy_cost") is not None else 5)
    if ecost < 1 or ecost > 10:
        raise AppError(400, "energy_cost must be between 1 and 10.", "INVALID_WORKFLOW_METRICS")
    status = str(data.get("status") or "todo")
    if status not in ("todo", "in_progress", "done", "blocked"):
        status = "todo"
    actual_days = float(data["actual_days"]) if data.get("actual_days") is not None else None
    if actual_days is not None and actual_days < 0:
        raise AppError(400, "actual_days must be >= 0.", "INVALID_WORKFLOW_METRICS")
    deps = [str(x) for x in (data.get("dependencies") or []) if str(x).strip()]

    node_id = _new_id("wf")
    now_ts = _now_iso()

    with transaction(conn):
        conn.execute(
            """
            INSERT INTO workflow_nodes (
                id, project_id, stage_num, title, description,
                duration_days, o_days, m_days, p_days, actual_days, rcf_multiplier,
                cognitive_load, required_peak_blocks, energy_cost, status,
                dependencies_json, owner_note, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                node_id,
                project_id,
                stage_num,
                title,
                str(data.get("description") or ""),
                dur,
                o_d,
                m_d,
                p_d,
                actual_days,
                rcf,
                cog,
                req_blocks,
                ecost,
                status,
                json.dumps(deps),
                str(data.get("owner_note") or ""),
                now_ts,
                now_ts,
            ),
        )
        all_nodes = [
            _row_to_workflow_node(r)
            for r in conn.execute(
                "SELECT * FROM workflow_nodes WHERE project_id = ? ORDER BY stage_num ASC, created_at ASC",
                (project_id,),
            ).fetchall()
        ]
        try:
            cpm_engine.compute_cpm_and_ccpm(all_nodes)
        except cpm_engine.CycleDetectedError as exc:
            raise AppError(
                400,
                str(exc),
                code="CYCLE_DETECTED",
                extra={"cycle_nodes": exc.cycle_nodes},
            ) from exc

    row = conn.execute("SELECT * FROM workflow_nodes WHERE id = ?", (node_id,)).fetchone()
    return _row_to_workflow_node(row)


def update_workflow_node(
    conn: sqlite3.Connection, node_id: str, data: dict[str, Any]
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM workflow_nodes WHERE id = ?", (node_id,)).fetchone()
    if row is None:
        raise AppError(404, f"Workflow node '{node_id}' not found.", "WORKFLOW_NODE_NOT_FOUND")

    existing = _row_to_workflow_node(row)
    project_id = existing["project_id"]

    dur, o_d, m_d, p_d, rcf = _resolve_pert_fields(data, existing)
    title = str(data["title"]).strip() if data.get("title") is not None else existing["title"]
    if not title:
        raise AppError(400, "Workflow node title cannot be empty.", "INVALID_WORKFLOW_NODE")

    stage_num = int(data["stage_num"]) if data.get("stage_num") is not None else existing["stage_num"]
    if not (1 <= stage_num <= 6):
        raise AppError(400, "stage_num must be between 1 and 6.", "INVALID_WORKFLOW_NODE")

    cog = str(data["cognitive_load"]) if data.get("cognitive_load") is not None else existing["cognitive_load"]
    if cog not in ("low", "medium", "high"):
        cog = existing["cognitive_load"]

    status = str(data["status"]) if data.get("status") is not None else existing["status"]
    if status not in ("todo", "in_progress", "done", "blocked"):
        raise AppError(400, f"Invalid node status '{status}'.", "INVALID_WORKFLOW_NODE")

    req_blocks = (
        int(data["required_peak_blocks"])
        if data.get("required_peak_blocks") is not None
        else existing["required_peak_blocks"]
    )
    if req_blocks < 0:
        raise AppError(400, "required_peak_blocks must be >= 0.", "INVALID_WORKFLOW_METRICS")
    ecost = (
        int(data["energy_cost"])
        if data.get("energy_cost") is not None
        else existing["energy_cost"]
    )
    if ecost < 1 or ecost > 10:
        raise AppError(400, "energy_cost must be between 1 and 10.", "INVALID_WORKFLOW_METRICS")
    actual_days = (
        float(data["actual_days"])
        if "actual_days" in data and data["actual_days"] is not None
        else (None if "actual_days" in data and data["actual_days"] is None else existing["actual_days"])
    )
    if actual_days is not None and actual_days < 0:
        raise AppError(400, "actual_days must be >= 0.", "INVALID_WORKFLOW_METRICS")
    deps = (
        [str(x) for x in data["dependencies"] if str(x).strip()]
        if "dependencies" in data and data["dependencies"] is not None
        else existing["dependencies"]
    )
    desc = str(data["description"]) if data.get("description") is not None else existing["description"]
    owner_note = str(data["owner_note"]) if data.get("owner_note") is not None else existing["owner_note"]
    now_ts = _now_iso()

    with transaction(conn):
        conn.execute(
            """
            UPDATE workflow_nodes
            SET stage_num = ?, title = ?, description = ?,
                duration_days = ?, o_days = ?, m_days = ?, p_days = ?,
                actual_days = ?, rcf_multiplier = ?, cognitive_load = ?,
                required_peak_blocks = ?, energy_cost = ?, status = ?,
                dependencies_json = ?, owner_note = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                stage_num,
                title,
                desc,
                dur,
                o_d,
                m_d,
                p_d,
                actual_days,
                rcf,
                cog,
                req_blocks,
                ecost,
                status,
                json.dumps(deps),
                owner_note,
                now_ts,
                node_id,
            ),
        )
        all_nodes = [
            _row_to_workflow_node(r)
            for r in conn.execute(
                "SELECT * FROM workflow_nodes WHERE project_id = ? ORDER BY stage_num ASC, created_at ASC",
                (project_id,),
            ).fetchall()
        ]
        try:
            cpm_engine.compute_cpm_and_ccpm(all_nodes)
        except cpm_engine.CycleDetectedError as exc:
            raise AppError(
                400,
                str(exc),
                code="CYCLE_DETECTED",
                extra={"cycle_nodes": exc.cycle_nodes},
            ) from exc

    updated_row = conn.execute("SELECT * FROM workflow_nodes WHERE id = ?", (node_id,)).fetchone()
    return _row_to_workflow_node(updated_row)


def delete_workflow_node(conn: sqlite3.Connection, node_id: str) -> str:
    row = conn.execute("SELECT project_id FROM workflow_nodes WHERE id = ?", (node_id,)).fetchone()
    if row is None:
        raise AppError(404, f"Workflow node '{node_id}' not found.", "WORKFLOW_NODE_NOT_FOUND")
    project_id = row["project_id"]

    with transaction(conn):
        siblings = conn.execute(
            "SELECT id, dependencies_json FROM workflow_nodes WHERE project_id = ? AND id != ?",
            (project_id, node_id),
        ).fetchall()
        now_ts = _now_iso()
        for sib in siblings:
            deps = _json_loads(sib["dependencies_json"], [])
            if node_id in deps:
                cleaned = [d for d in deps if d != node_id]
                conn.execute(
                    "UPDATE workflow_nodes SET dependencies_json = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(cleaned), now_ts, sib["id"]),
                )
        conn.execute("DELETE FROM workflow_nodes WHERE id = ?", (node_id,))
    return project_id


# ---------------------------------------------------------------------------
# Risk Warnings
# ---------------------------------------------------------------------------

def _row_to_risk(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "severity": row["severity"],
        "category": row["category"],
        "title": row["title"],
        "description": row["description"],
        "recommendation": row["recommendation"],
        "citations": _json_loads(row["citations_json"], []),
        "acknowledged": int(row["acknowledged"]),
        "created_at": row["created_at"],
    }


def replace_project_risks(
    conn: sqlite3.Connection, project_id: str, warnings: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    get_project(conn, project_id)
    now_ts = _now_iso()
    with transaction(conn):
        conn.execute("DELETE FROM risk_warnings WHERE project_id = ?", (project_id,))
        for w in warnings:
            rsk_id = _new_id("rsk")
            sev = str(w.get("severity") or "watch")
            if sev not in ("red", "amber", "watch"):
                sev = "watch"
            cat = str(w.get("category") or "evidence")
            if cat not in ("energy", "critical_path", "stage_gate", "evidence", "focus"):
                cat = "evidence"
            conn.execute(
                """
                INSERT INTO risk_warnings (
                    id, project_id, severity, category, title,
                    description, recommendation, citations_json, acknowledged, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    rsk_id,
                    project_id,
                    sev,
                    cat,
                    str(w.get("title") or "Risk Warning"),
                    str(w.get("description") or ""),
                    str(w.get("recommendation") or ""),
                    json.dumps(w.get("citations") or [], ensure_ascii=False),
                    now_ts,
                ),
            )
    return list_project_risks(conn, project_id)


def list_project_risks(
    conn: sqlite3.Connection, project_id: str
) -> list[dict[str, Any]]:
    get_project(conn, project_id)
    rows = conn.execute(
        """
        SELECT * FROM risk_warnings
        WHERE project_id = ?
        ORDER BY acknowledged ASC,
                 CASE severity WHEN 'red' THEN 0 WHEN 'amber' THEN 1 ELSE 2 END ASC,
                 created_at DESC
        """,
        (project_id,),
    ).fetchall()
    return [_row_to_risk(r) for r in rows]


def acknowledge_risk(
    conn: sqlite3.Connection, risk_id: str, acknowledged: bool = True
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM risk_warnings WHERE id = ?", (risk_id,)).fetchone()
    if row is None:
        raise AppError(404, f"Risk warning '{risk_id}' not found.", "RISK_NOT_FOUND")
    with transaction(conn):
        conn.execute(
            "UPDATE risk_warnings SET acknowledged = ? WHERE id = ?",
            (1 if acknowledged else 0, risk_id),
        )
    updated = conn.execute("SELECT * FROM risk_warnings WHERE id = ?", (risk_id,)).fetchone()
    return _row_to_risk(updated)


# ---------------------------------------------------------------------------
# Project Decisions
# ---------------------------------------------------------------------------

def _row_to_decision(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "stage_num": int(row["stage_num"]),
        "title": row["title"],
        "category": row["category"],
        "prompt": row["prompt"],
        "user_prior_hypothesis": row["user_prior_hypothesis"],
        "recommended_option": row["recommended_option"],
        "confidence": int(row["confidence"]),
        "verdict": row["verdict"],
        "door_type": row["door_type"],
        "vetoed_by_floor": bool(row["vetoed_by_floor"]),
        "pre_mortem_causes": _json_loads(row["pre_mortem_causes_json"], []),
        "stop_loss_gates": _json_loads(row["stop_loss_gates_json"], []),
        "gate_flags": _json_loads(row["gate_flags_json"], []),
        "rag_citations": _json_loads(row["rag_citations_json"], []),
        "decision": _json_loads(row["decision_json"], {}),
        "decision_chain": _json_loads(row["chain_json"], {}),
        "provider": row["provider"],
        "model": row["model"],
        "mode": row["mode"],
        "tokens_used": int(row["tokens_used"]),
        "created_at": row["created_at"],
    }


def save_project_decision(
    conn: sqlite3.Connection, project_id: str, data: dict[str, Any]
) -> dict[str, Any]:
    get_project(conn, project_id)
    dec_id = str(data.get("id") or _new_id("dec"))
    stage_num = int(data.get("stage_num") or 5)
    title = str(data.get("title") or "Project Decision")
    category = str(data.get("category") or "strategic")
    prompt = str(data.get("prompt") or "")
    user_prior = str(data.get("user_prior_hypothesis") or "")
    recommended_option = str(data.get("recommended_option") or "")
    confidence = int(data.get("confidence") or 75)
    verdict = str(data.get("verdict") or "")
    door_type = str(data.get("door_type") or "TYPE_2_REVERSIBLE")
    if door_type not in ("TYPE_1_IRREVERSIBLE", "TYPE_2_REVERSIBLE"):
        door_type = "TYPE_2_REVERSIBLE"
    vetoed_by_floor = 1 if data.get("vetoed_by_floor") else 0

    pre_mortem = list(data.get("pre_mortem_causes") or [])
    stop_loss = list(data.get("stop_loss_gates") or [])
    gate_flags = list(data.get("gate_flags") or [])
    rag_citations = list(data.get("rag_citations") or [])
    decision_payload = data.get("decision") or {}
    chain_payload = data.get("decision_chain") or data.get("chain") or {}

    now_ts = _now_iso()
    with transaction(conn):
        conn.execute(
            """
            INSERT INTO project_decisions (
                id, project_id, stage_num, title, category, prompt,
                user_prior_hypothesis, recommended_option, confidence, verdict,
                door_type, vetoed_by_floor, pre_mortem_causes_json,
                stop_loss_gates_json, gate_flags_json, rag_citations_json,
                decision_json, chain_json, provider, model, mode, tokens_used, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                dec_id,
                project_id,
                stage_num,
                title,
                category,
                prompt,
                user_prior,
                recommended_option,
                confidence,
                verdict,
                door_type,
                vetoed_by_floor,
                json.dumps(pre_mortem, ensure_ascii=False),
                json.dumps(stop_loss, ensure_ascii=False),
                json.dumps(gate_flags, ensure_ascii=False),
                json.dumps(rag_citations, ensure_ascii=False),
                json.dumps(decision_payload, ensure_ascii=False),
                json.dumps(chain_payload, ensure_ascii=False),
                str(data.get("provider") or "antigravity_cli"),
                str(data.get("model") or "gemini-4-neon-high"),
                str(data.get("mode") or "local_demo"),
                int(data.get("tokens_used") or 0),
                now_ts,
            ),
        )
        rag_engine.index_decision_chunks(
            conn,
            decision_id=dec_id,
            project_id=project_id,
            stage_num=stage_num,
            title=title,
            verdict=verdict,
            recommended_option=recommended_option,
            user_prior_hypothesis=user_prior,
            pre_mortem_causes=pre_mortem,
            stop_loss_gates=stop_loss,
            created_at=now_ts,
        )

    row = conn.execute("SELECT * FROM project_decisions WHERE id = ?", (dec_id,)).fetchone()
    return _row_to_decision(row)


def list_project_decisions(
    conn: sqlite3.Connection, project_id: str
) -> list[dict[str, Any]]:
    get_project(conn, project_id)
    rows = conn.execute(
        "SELECT * FROM project_decisions WHERE project_id = ? ORDER BY created_at DESC",
        (project_id,),
    ).fetchall()
    return [_row_to_decision(r) for r in rows]
