from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3

import pytest

import db
import rag_engine
import seed


def test_5000_day_countdown_math_and_profile_update(db_conn: sqlite3.Connection) -> None:
    today = datetime.now(timezone.utc).date()
    start_100_days_ago = (today - timedelta(days=100)).isoformat()

    res = db.update_profile(
        db_conn,
        {
            "display_name": "Kai",
            "horizon_start_date": start_100_days_ago,
            "horizon_days": 5000,
            "daily_deep_work_budget_hours": 4.0,
            "max_active_projects": 3,
            "locale": "zh-CN",
        },
    )
    c = res["countdown"]
    assert res["profile"]["display_name"] == "Kai"
    assert c["days_elapsed"] == 100
    assert c["days_remaining"] == 4900
    assert c["pct_elapsed"] == 2.0
    assert c["weeks_remaining"] == 700.0
    assert c["deep_work_hours_remaining"] == 19600.0
    assert c["active_projects_count"] == 0
    assert c["max_active_projects"] == 3
    assert c["focus_slots_available"] == 3

    with pytest.raises(db.AppError) as exc_info:
        db.update_profile(db_conn, {"daily_deep_work_budget_hours": 20.0})
    assert exc_info.value.status_code == 400


@pytest.mark.parametrize(
    ("entries", "expected_risk", "expected_mode", "min_score", "max_score"),
    [
        # High energy, good sleep, low cognitive load -> low / deep_push
        (
            [{"physical_energy": 9, "mental_focus": 9, "emotional_calm": 8, "sleep_hours": 8.0, "cognitive_load": 5}],
            "low",
            "deep_push",
            80.0,
            95.0,
        ),
        # Moderate score (< 75) or cognitive load == 7 -> moderate / steady_maintain
        (
            [{"physical_energy": 7, "mental_focus": 7, "emotional_calm": 6, "sleep_hours": 7.0, "cognitive_load": 7}],
            "moderate",
            "steady_maintain",
            60.0,
            74.9,
        ),
        # Single high load (>= 9) or composite < 60 -> high / recovery_protect
        (
            [{"physical_energy": 6, "mental_focus": 6, "emotional_calm": 5, "sleep_hours": 6.5, "cognitive_load": 9}],
            "high",
            "recovery_protect",
            45.0,
            60.0,
        ),
        # Composite < 45 -> critical / recovery_protect
        (
            [{"physical_energy": 3, "mental_focus": 4, "emotional_calm": 4, "sleep_hours": 4.0, "cognitive_load": 9}],
            "critical",
            "recovery_protect",
            0.0,
            44.9,
        ),
        # 3-day sustained overload (avg_load >= 8.5 and avg_sleep < 6.5) -> critical even if latest score >= 45
        (
            [
                {"physical_energy": 7, "mental_focus": 7, "emotional_calm": 7, "sleep_hours": 6.0, "cognitive_load": 9},
                {"physical_energy": 7, "mental_focus": 7, "emotional_calm": 7, "sleep_hours": 6.0, "cognitive_load": 9},
                {"physical_energy": 7, "mental_focus": 7, "emotional_calm": 7, "sleep_hours": 6.0, "cognitive_load": 8},
            ],
            "critical",
            "recovery_protect",
            45.0,
            80.0,
        ),
    ],
)
def test_energy_composite_and_burnout_thresholds(
    db_conn: sqlite3.Connection,
    entries: list[dict],
    expected_risk: str,
    expected_mode: str,
    min_score: float,
    max_score: float,
) -> None:
    summary = {}
    for entry in reversed(entries):
        res = db.log_energy(db_conn, entry)
        summary = res["summary"]

    assert summary["burnout_risk"] == expected_risk
    assert summary["recommended_mode"] == expected_mode
    assert min_score <= summary["composite_energy_score"] <= max_score


def test_max_3_active_projects_focus_constraint(db_conn: sqlite3.Connection) -> None:
    created = []
    for idx in range(3):
        p = db.create_project(
            db_conn,
            {
                "title": f"Active Project {idx + 1}",
                "vision": f"Deliver outcome {idx + 1}",
                "not_do_list": "No scope creep",
            },
        )
        created.append(p)

    # 4th active project MUST fail with 409 FOCUS_LIMIT_REACHED
    with pytest.raises(db.AppError) as exc_info:
        db.create_project(
            db_conn,
            {"title": "4th Active", "vision": "Over WIP limit", "status": "active"},
        )
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "FOCUS_LIMIT_REACHED"

    # Creating a paused 4th project succeeds, but activating it fails with 409
    paused = db.create_project(
        db_conn,
        {"title": "Paused Project", "vision": "Wait in backlog", "status": "paused"},
    )
    assert paused["status"] == "paused"

    with pytest.raises(db.AppError) as exc_act:
        db.update_project(db_conn, paused["id"], {"status": "active"})
    assert exc_act.value.status_code == 409
    assert exc_act.value.code == "FOCUS_LIMIT_REACHED"

    # Pausing one active project frees a slot
    db.update_project(db_conn, created[0]["id"], {"status": "paused"})
    reactivated = db.update_project(db_conn, paused["id"], {"status": "active"})
    assert reactivated["status"] == "active"


def test_42_checklists_stage_gate_blocking_force_and_stage6_completion(
    db_conn: sqlite3.Connection,
) -> None:
    p = db.create_project(
        db_conn,
        {"title": "Lifecycle Gate Project", "vision": "Verify all 6 stage gates"},
    )
    stages = db.get_project_stages(db_conn, p["id"])
    assert len(stages) == 6
    all_items = [item for s in stages for item in s["items"]]
    assert len(all_items) == 42
    for s in stages:
        assert len(s["items"]) == 7
        for item in s["items"]:
            assert item["check_type"] in ("Read-Do", "Do-Confirm")
            assert item["gate_severity"] in ("BLOCKING", "WARNING")
            assert item["is_critical_gate"] == (1 if item["gate_severity"] == "BLOCKING" else 0)
            assert item["blindspot_trap"]
            assert item["evidence_required"]

    # Stage 1 advance blocked when critical gates are unchecked
    with pytest.raises(db.AppError) as blocked_exc:
        db.advance_project_stage(db_conn, p["id"], force=False)
    assert blocked_exc.value.status_code == 409
    assert blocked_exc.value.code == "STAGE_GATE_BLOCKED"
    assert any(m["reason"] == "unchecked" for m in blocked_exc.value.extra["missing_gates"])

    # Checking a critical gate WITHOUT evidence_note must still block with missing_evidence
    s1_crit = [it for it in stages[0]["items"] if it["is_critical_gate"] == 1]
    assert len(s1_crit) >= 2
    db.update_checklist_item(db_conn, s1_crit[0]["id"], is_checked=1, evidence_note="   ")
    with pytest.raises(db.AppError) as ev_exc:
        db.advance_project_stage(db_conn, p["id"], force=False)
    assert ev_exc.value.status_code == 409
    assert any(
        m["id"] == s1_crit[0]["id"] and m["reason"] == "missing_evidence"
        for m in ev_exc.value.extra["missing_gates"]
    )

    # Complete all Stage 1 critical gates with evidence -> advance succeeds
    for item in s1_crit:
        db.update_checklist_item(
            db_conn,
            item["id"],
            is_checked=1,
            evidence_note=f"Verified evidence for {item['code']}",
        )
    res_adv = db.advance_project_stage(db_conn, p["id"], force=False)
    assert res_adv["project"]["current_stage"] == 2

    # Force advance through Stages 2 -> 6, and verify Stage 6 completion frees focus slot
    for expected_stage in (3, 4, 5, 6):
        r = db.advance_project_stage(db_conn, p["id"], force=True)
        assert r["project"]["current_stage"] == expected_stage
        assert r["project"]["status"] == "active"

    # Advancing past Stage 6 marks completed and frees focus slot
    completed_res = db.advance_project_stage(db_conn, p["id"], force=True)
    assert completed_res["project"]["current_stage"] == 6
    assert completed_res["project"]["status"] == "completed"
    countdown = db.get_profile_and_countdown(db_conn)["countdown"]
    assert countdown["active_projects_count"] == 0
    assert countdown["focus_slots_available"] == 3


def test_global_hybrid_rag_cjk_english_short_words_and_atomic_purge(
    db_conn: sqlite3.Connection,
) -> None:
    # 1. Idempotent docs/*.md ingestion
    sync1 = seed.sync_workspace_docs(db_conn)
    assert sync1["synced_count"] >= 7
    sync2 = seed.sync_workspace_docs(db_conn)
    assert sync2["synced_count"] == 0
    assert sync2["skipped_count"] == sync1["synced_count"]

    proj = db.create_project(
        db_conn,
        {"title": "RAG Provenance Test", "vision": "Test hybrid search & purge"},
    )
    doc = db.create_document(
        db_conn,
        {
            "project_id": proj["id"],
            "stage_num": 2,
            "title": "AI 精力节律与 Type-1 止损日志",
            "doc_type": "note",
            "content": "第1行：记录 AI 辅助下的认知负荷。\n第2行：如果累了就停下做 90 分钟恢复。\n第3行：Type-1 不可逆决策必须触发止损门控。",
        },
    )
    qa = db.create_qa_entry(
        db_conn,
        {
            "project_id": proj["id"],
            "stage_num": 2,
            "question": "如何避免 sunk cost 沉没成本？",
            "answer": "依据 Newbold CCPM 缓冲监控与 14 天止损线，及时止损比继续加仓更重要。",
            "mode": "local_mentor",
        },
    )
    dec = db.save_project_decision(
        db_conn,
        proj["id"],
        {
            "stage_num": 2,
            "title": "MVP Scope Lock 止损方案",
            "prompt": "Should we ship lean?",
            "recommended_option": "Lean 48h Probe",
            "confidence": 82,
            "verdict": "Ship the 48h probe and enforce 止损 gate before investing in full infra.",
            "user_prior_hypothesis": "Lean probe reduces sunk cost.",
            "pre_mortem_causes": ["Over-engineering auth"],
            "stop_loss_gates": ["7天内未获得3个真实行为承诺则触发止损"],
        },
    )

    # CJK search across docs + qa + decision
    cjk_hits = rag_engine.search_rag(db_conn, "止损", project_id=proj["id"], limit=10)
    source_types = {h["source_type"] for h in cjk_hits}
    assert {"doc", "qa", "decision"}.issubset(source_types)
    global_cjk_hits = rag_engine.search_rag(db_conn, "5000天", limit=10)
    assert any(h["source_type"] == "doc" and h["project_id"] is None for h in global_cjk_hits)
    for h in cjk_hits:
        assert h["line_start"] >= 1
        assert h["line_end"] >= h["line_start"]
        assert h["citation"] == f"[{h['source_id']}:{h['chunk_id']}#L{h['line_start']}-L{h['line_end']}]"

    # English + <3-char short words + punctuation-heavy queries (must never throw FTS5 syntax error)
    for q in ("Newbold", "AI", "累", '"Type-1" * : ? !'):
        hits = rag_engine.search_rag(db_conn, q, limit=5)
        assert len(hits) >= 1, f"Expected RAG hit for query {q!r}"

    # Citation verifier accepts retrieved citation and strips fabricated ones
    sample_hit = cjk_hits[0]
    verified = rag_engine.verify_citations(
        f"Valid {sample_hit['citation']} and fake [doc_fake123:chk_rag_deadbeef#L1-L2].",
        cjk_hits,
    )
    assert sample_hit["citation"] in verified["valid_citations"]
    assert "[doc_fake123:chk_rag_deadbeef#L1-L2]" in verified["invalid_citations"]
    assert "[CITATION_INVALID_REMOVED]" in verified["text"]

    # Atomic purge on update_document
    db.update_document(
        db_conn,
        doc["id"],
        {"content": "完全更新后的正文内容，不包含旧关键词XYZ_UNIQUE_OLD。"},
    )
    old_doc_hits = rag_engine.search_rag(db_conn, "第1行：记录", project_id=proj["id"])
    assert not any(h["source_id"] == doc["id"] for h in old_doc_hits)

    # Atomic purge on delete_qa_entry
    db.delete_qa_entry(db_conn, qa["id"])
    assert db_conn.execute("SELECT COUNT(*) FROM rag_chunks WHERE source_id = ?", (qa["id"],)).fetchone()[0] == 0
    assert db_conn.execute(
        "SELECT COUNT(*) FROM rag_chunks_fts WHERE content MATCH '\"sunk\"' AND chunk_id NOT IN (SELECT id FROM rag_chunks)"
    ).fetchone()[0] == 0

    # Atomic purge on delete_project (cleans doc + decision + any remaining chunks)
    dec_id = dec["id"]
    doc_id = doc["id"]
    db.delete_project(db_conn, proj["id"])
    orphan_chunks = db_conn.execute(
        "SELECT COUNT(*) FROM rag_chunks WHERE source_id IN (?, ?)", (doc_id, dec_id)
    ).fetchone()[0]
    assert orphan_chunks == 0
    orphan_fts = db_conn.execute(
        "SELECT COUNT(*) FROM rag_chunks_fts WHERE chunk_id NOT IN (SELECT id FROM rag_chunks)"
    ).fetchone()[0]
    assert orphan_fts == 0
