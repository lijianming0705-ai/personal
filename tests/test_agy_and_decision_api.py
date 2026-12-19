from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest


def _parse_sse_events(raw_text: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for line in raw_text.splitlines():
        line = line.strip()
        if not line.startswith("data:"):
            continue
        payload = line[len("data:") :].strip()
        if not payload or payload == "[DONE]":
            continue
        events.append(json.loads(payload))
    return events


@pytest.mark.parametrize(
    ("raw_model", "expected"),
    [
        ("neon4", "gemini-4-neon-high"),
        ("neon-4", "gemini-4-neon-high"),
        ("neon4-high", "gemini-4-neon-high"),
        ("agy/neon4", "gemini-4-neon-high"),
        ("antigravity_cli/gemini-4-neon-high", "gemini-4-neon-high"),
        ("gemini4-neon-high", "gemini-4-neon-high"),
        ("neon4-xhigh", "gemini-4-neon-xhigh"),
        ("neon4-medium", "gemini-4-neon-medium"),
        ("neon4-low", "gemini-4-neon-low"),
    ],
)
def test_agy_model_alias_normalization(raw_model: str, expected: str) -> None:
    import agy_provider

    assert agy_provider.normalize_agy_model(raw_model) == expected


def test_agy_prompt_mode_split_and_windows_budget() -> None:
    import agy_provider

    long_rag_header = "EVIDENCE_HEADER " + ("关键路径与精力遥测证据。" * 600)  # > 7000 chars
    messages = [
        {"role": "system", "content": long_rag_header},
        {"role": "user", "content": "Old turn 1 " * 400},
        {"role": "assistant", "content": "Old reply 1 " * 400},
        {"role": "user", "content": "Old turn 2 " * 400},
        {"role": "assistant", "content": "Old reply 2 " * 400},
        {"role": "user", "content": "Current stage question: what should I cut?"},
    ]

    mentor_prompt = agy_provider.build_prompt(messages, tools=None, mode="mentor")
    assert len(mentor_prompt) <= 24000
    assert "<nanobot_tool_calls>" not in mentor_prompt
    assert "EVIDENCE_HEADER" in mentor_prompt
    assert "Current stage question: what should I cut?" in mentor_prompt
    # Preserve at least 8000 chars of the system header without truncating system content
    assert len(long_rag_header) > 6000
    assert long_rag_header[:6000] in mentor_prompt

    dummy_tools = [
        {
            "type": "function",
            "function": {
                "name": "weighted_decision_matrix",
                "description": "Score options",
                "parameters": {"type": "object", "properties": {}},
            },
        }
    ]
    decision_prompt = agy_provider.build_prompt(messages, tools=dummy_tools, mode="decision")
    assert len(decision_prompt) <= 24000
    assert "<nanobot_tool_calls>" in decision_prompt
    assert "weighted_decision_matrix" in decision_prompt


def test_mentor_code_leakage_guardrail() -> None:
    import decision_engine

    leaked = (
        "Here is my analysis:\n\n"
        "```python\n"
        "import os\n"
        "import sqlite3\n"
        "def build_app(path):\n"
        "    conn = sqlite3.connect(path)\n"
        "    cur = conn.cursor()\n"
        "    cur.execute('SELECT 1')\n"
        "    return conn\n"
        "```\n\n"
        "And a short 2-line concept:\n"
        "```text\n"
        "O -> M -> P\n"
        "```\n"
    )
    sanitized = decision_engine.enforce_non_doing_guardrail(leaked)
    assert "import sqlite3" not in sanitized
    assert "def build_app" not in sanitized
    assert "Super Mentor" in sanitized or "护栏" in sanitized
    assert "O -> M -> P" in sanitized


def test_config_normalization_and_isolation(client, isolated_env: dict[str, Path]) -> None:
    repo_cfg = Path(__file__).resolve().parent.parent / "config.json"
    repo_cfg_before = repo_cfg.read_text(encoding="utf-8")

    st = client.get("/api/status")
    assert st.status_code == 200
    assert st.json()["model"] == "gemini-4-neon-high"

    upd = client.post(
        "/api/config",
        json={"provider": "antigravity_cli", "model": "neon4", "force_local_ai": True},
    )
    assert upd.status_code == 200
    assert upd.json()["model"] == "gemini-4-neon-high"

    # Verify isolated config changed while repo config.json was NEVER mutated
    saved_isolated = json.loads(isolated_env["config_path"].read_text(encoding="utf-8"))
    assert saved_isolated["model"] == "gemini-4-neon-high"
    assert repo_cfg.read_text(encoding="utf-8") == repo_cfg_before


def test_mentor_sse_streaming_archival_and_rag_indexing(client) -> None:
    p_res = client.post(
        "/api/projects",
        json={
            "title": "Mentor SSE Project",
            "vision": "Verify mentor streaming and RAG archival",
            "not_do_list": "No bloated features",
        },
    )
    assert p_res.status_code == 201
    pid = p_res.json()["id"]

    # Seed a stage document for RAG context injection
    doc_res = client.post(
        "/api/documents",
        json={
            "project_id": pid,
            "stage_num": 1,
            "title": "Mom Test 访谈记录",
            "doc_type": "note",
            "content": "第1行：受访者每周在手动整理日报上花费4小时。\n第2行：唯一核心痛点是检索历史决策耗时。",
        },
    )
    assert doc_res.status_code == 201

    with client.stream(
        "POST",
        f"/api/projects/{pid}/mentor/ask/stream",
        json={
            "stage_num": 1,
            "question": "基于我的 Mom Test 访谈记录，STAGE1_UNIQUE_TOKEN 我现在应该砍掉什么？",
            "model": "neon4",
            "force_demo": True,
            "locale": "zh-CN",
        },
    ) as resp:
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers.get("content-type", "")
        raw_sse = "".join(resp.iter_text())

    events = _parse_sse_events(raw_sse)
    types = [e["type"] for e in events]
    assert "status" in types
    assert "rag_context" in types
    assert "text_delta" in types
    assert "completed" in types

    completed_evt = next(e for e in events if e["type"] == "completed")
    qa_record = completed_evt["qa_record"]
    assert qa_record["project_id"] == pid
    assert qa_record["model"] == "gemini-4-neon-high"
    assert qa_record["answer"]

    # Mandatory Q&A archival check
    qa_list = client.get(f"/api/projects/{pid}/qa")
    assert qa_list.status_code == 200
    assert any(q["id"] == qa_record["id"] for q in qa_list.json()["items"])

    # Mandatory Global Hybrid RAG indexing check
    rag_res = client.get("/api/rag/search", params={"q": "STAGE1_UNIQUE_TOKEN", "project_id": pid})
    assert rag_res.status_code == 200
    hits = rag_res.json()["results"]
    assert any(h["source_type"] == "qa" and h["source_id"] == qa_record["id"] for h in hits)

    # Deleting Q&A purges RAG chunks
    del_qa = client.delete(f"/api/qa/{qa_record['id']}")
    assert del_qa.status_code == 200
    rag_after = client.get("/api/rag/search", params={"q": "STAGE1_UNIQUE_TOKEN", "project_id": pid})
    assert not any(h["source_id"] == qa_record["id"] for h in rag_after.json()["results"])


def test_decision_gate_rules_type1_and_compensatory_veto() -> None:
    import decision_engine

    telemetry = {
        "cpm": {"fever_zone": "green", "chain_progress_pct": 20.0, "buffer_consumed_pct": 5.0, "nodes": []},
        "energy_summary": {"burnout_risk": "low", "composite_energy_score": 82.0},
        "kss_score": 3.0,
        "active_wip_count": 1,
    }

    # 1. RULE_TYPE1_ONEWAY_DOOR when reversibility <= 4.0
    matrix_1 = {
        "winner": "All-in Irreversible Bet",
        "ranking": [
            {
                "name": "All-in Irreversible Bet",
                "total_score": 82.0,
                "selected": True,
                "breakdown": {"safety": 7.0, "energy_fit": 7.0, "reversibility": 2.5},
            },
            {
                "name": "48h Reversible Probe",
                "total_score": 76.0,
                "selected": False,
                "breakdown": {"safety": 8.0, "energy_fit": 8.0, "reversibility": 9.0},
            },
        ],
    }
    roi_1 = {"metrics": {"reversibility": 2.5, "risk_level": 7.5}, "posture": "decisive"}
    type1_gates = decision_engine.evaluate_decision_gates(
        matrix_res=matrix_1,
        roi_res=roi_1,
        telemetry=telemetry,
        stage_num=2,
        stop_loss_gates=[],
    )
    assert type1_gates["door_type"] == "TYPE_1_IRREVERSIBLE"
    assert "RULE_TYPE1_ONEWAY_DOOR" in type1_gates["flag_ids"]
    assert type1_gates["posture"] in ("cautious", "phased")
    assert roi_1["posture"] in ("cautious", "phased")
    assert len(type1_gates["stop_loss_gates"]) >= 1
    assert len(type1_gates["pre_mortem_causes"]) >= 1

    # 2. RULE_COMPENSATORY_VETO when top option >= 75 overall but safety/energy/reversibility < 3.5
    matrix_2 = {
        "winner": "High-Upside Burnout Trap",
        "ranking": [
            {
                "name": "High-Upside Burnout Trap",
                "total_score": 84.0,
                "selected": True,
                "breakdown": {"upside": 9.5, "safety": 2.0, "energy_fit": 2.5, "reversibility": 7.0},
            },
            {
                "name": "Sustainable Phased MVP",
                "total_score": 74.0,
                "selected": False,
                "breakdown": {"upside": 7.5, "safety": 8.0, "energy_fit": 8.0, "reversibility": 8.5},
            },
        ],
    }
    roi_2 = {"metrics": {"reversibility": 7.0, "risk_level": 5.0}, "posture": "decisive"}
    veto_gates = decision_engine.evaluate_decision_gates(
        matrix_res=matrix_2,
        roi_res=roi_2,
        telemetry=telemetry,
        stage_num=2,
        stop_loss_gates=["Kill if energy < 50"],
    )
    assert veto_gates["vetoed_by_floor"] is True
    assert "RULE_COMPENSATORY_VETO" in veto_gates["flag_ids"]
    assert matrix_2["winner"] == "Sustainable Phased MVP"


def test_decision_fusion_sse_stream_persistence_and_rag(client) -> None:
    p_res = client.post(
        "/api/projects",
        json={
            "title": "Decision Fusion Project",
            "vision": "Verify 4-tier decision chain & Type 1 veto",
            "seed_starter_workflow": True,
        },
    )
    assert p_res.status_code == 201
    pid = p_res.json()["id"]

    with client.stream(
        "POST",
        f"/api/projects/{pid}/decision/stream",
        json={
            "prompt": "应该全职辞职并投入50万不可逆资金自建平台，还是先做48小时可逆验证探针？DECISION_UNIQUE_KEY",
            "stage_num": 2,
            "user_prior_hypothesis": "先做48小时可逆验证探针，避免单向门锁定。",
            "pre_mortem_causes": ["核心需求未验证即重资产投入"],
            "stop_loss_gates": ["7天内未获得3个真实行为承诺则立即止损"],
            "force_demo": True,
            "locale": "zh-CN",
        },
    ) as resp:
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers.get("content-type", "")
        raw_sse = "".join(resp.iter_text())

    events = _parse_sse_events(raw_sse)
    evt_types = [e["type"] for e in events]
    assert "status" in evt_types
    assert "stage" in evt_types
    assert "tool_started" in evt_types
    assert "tool_completed" in evt_types
    assert "completed" in evt_types

    stage_names = [e["stage"] for e in events if e["type"] == "stage"]
    for req_stage in ("understand", "matrix", "risk_roi", "synthesize"):
        assert req_stage in stage_names

    tool_names = {e["name"] for e in events if e["type"] == "tool_completed"}
    assert {"weighted_decision_matrix", "risk_roi_evaluator"}.issubset(tool_names)

    completed_evt = next(e for e in events if e["type"] == "completed")
    dec = completed_evt["decision"]
    assert dec["door_type"] == "TYPE_1_IRREVERSIBLE"
    assert "RULE_TYPE1_ONEWAY_DOOR" in dec["gate_flags"]
    assert len(dec["stop_loss_gates"]) >= 1

    # Verify 4-tier decision_chain structure
    chain = dec["decision_chain"]
    tiers = {n["tier"] for n in chain["nodes"]}
    assert {1, 2, 3, 4}.issubset(tiers)
    assert len(chain["edges"]) >= 3

    # Verify persistence in GET /api/projects/{id}/decisions and Global RAG indexing
    hist = client.get(f"/api/projects/{pid}/decisions")
    assert hist.status_code == 200
    assert any(d["id"] == dec["id"] for d in hist.json()["items"])

    rag_hits = client.get("/api/rag/search", params={"q": "不可逆", "project_id": pid})
    assert rag_hits.status_code == 200
    assert any(h["source_type"] == "decision" and h["source_id"] == dec["id"] for h in rag_hits.json()["results"])


def test_multipart_document_upload_and_sync_docs(client) -> None:
    p_res = client.post(
        "/api/projects",
        json={"title": "Doc Upload Proj", "vision": "Test multipart upload"},
    )
    assert p_res.status_code == 201
    pid = p_res.json()["id"]

    md_bytes = (
        "# Stage 2 Upload Evidence\n"
        "Line 2: UPLOAD_UNIQUE_SIGNAL_99 verified in multipart upload.\n"
    ).encode("utf-8")
    up = client.post(
        "/api/documents/upload",
        data={"project_id": pid, "stage_num": "2", "title": "Uploaded Evidence", "doc_type": "markdown"},
        files={"file": ("evidence_stage2.md", md_bytes, "text/markdown")},
    )
    assert up.status_code == 201
    uploaded = up.json()
    assert uploaded["title"] == "Uploaded Evidence"
    assert uploaded["source_ref"] == "evidence_stage2.md"

    rag = client.get("/api/rag/search", params={"q": "UPLOAD_UNIQUE_SIGNAL_99", "project_id": pid})
    assert rag.status_code == 200
    assert any(h["source_id"] == uploaded["id"] for h in rag.json()["results"])

    sync_res = client.post("/api/rag/sync-docs")
    assert sync_res.status_code == 200
    assert sync_res.json()["total_docs"] >= 7
