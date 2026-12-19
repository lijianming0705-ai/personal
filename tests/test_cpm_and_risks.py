from __future__ import annotations

import math
import sqlite3

import pytest

import cpm_engine
import db


def _diamond_nodes() -> list[dict]:
    # A -> B (long), A -> C (short), B+C -> D
    return [
        {
            "id": "A",
            "stage_num": 1,
            "title": "Node A",
            "o_days": 1.0,
            "m_days": 2.0,
            "p_days": 3.0,  # te = 2.0, *1.5 = 3.0
            "rcf_multiplier": 1.5,
            "cognitive_load": "medium",
            "required_peak_blocks": 2,
            "energy_cost": 5,
            "status": "done",
            "dependencies": [],
        },
        {
            "id": "B",
            "stage_num": 2,
            "title": "Node B (Critical)",
            "o_days": 2.0,
            "m_days": 4.0,
            "p_days": 6.0,  # te = 4.0, *1.5 = 6.0
            "rcf_multiplier": 1.5,
            "cognitive_load": "high",
            "required_peak_blocks": 4,
            "energy_cost": 8,
            "status": "in_progress",
            "dependencies": ["A"],
        },
        {
            "id": "C",
            "stage_num": 2,
            "title": "Node C (Parallel Slack)",
            "o_days": 1.0,
            "m_days": 1.0,
            "p_days": 1.0,  # te = 1.0, *1.0 = 1.0, planning_fallacy_warning=True
            "rcf_multiplier": 1.0,
            "cognitive_load": "low",
            "required_peak_blocks": 1,
            "energy_cost": 3,
            "status": "todo",
            "dependencies": ["A"],
        },
        {
            "id": "D",
            "stage_num": 4,
            "title": "Node D (Extreme Variance)",
            "o_days": 1.0,
            "m_days": 2.0,
            "p_days": 15.0,  # te = (1+8+15)/6 = 4.0, sigma = 14/6 = 2.333 > 0.35*4=1.4 -> high_variance_warning
            "rcf_multiplier": 1.0,
            "cognitive_load": "high",
            "required_peak_blocks": 3,
            "energy_cost": 9,
            "status": "todo",
            "dependencies": ["B", "C"],
        },
    ]


def test_cpm_pert_rcf_and_critical_path_math() -> None:
    res = cpm_engine.compute_cpm_and_ccpm(
        _diamond_nodes(),
        latest_energy_composite=82.0,
        burnout_risk="low",
        daily_deep_work_budget_hours=4.5,
    )
    by_id = {n["id"]: n for n in res["nodes"]}

    # Critical path: A (3.0) -> B (6.0) -> D (4.0) = 13.0
    assert res["total_duration"] == pytest.approx(13.0, abs=1e-6)
    assert res["critical_path_ids"] == ["A", "B", "D"]
    assert {"from": "A", "to": "B"} in res["critical_edges"]
    assert {"from": "B", "to": "D"} in res["critical_edges"]

    assert by_id["A"]["es"] == 0.0 and by_id["A"]["ef"] == 3.0 and by_id["A"]["slack"] == 0.0
    assert by_id["B"]["es"] == 3.0 and by_id["B"]["ef"] == 9.0 and by_id["B"]["slack"] == 0.0
    assert by_id["C"]["es"] == 3.0 and by_id["C"]["ef"] == 4.0
    assert by_id["C"]["ls"] == 8.0 and by_id["C"]["lf"] == 9.0 and by_id["C"]["slack"] == 5.0
    assert by_id["C"]["is_critical"] is False
    assert by_id["C"]["planning_fallacy_warning"] is True
    assert by_id["D"]["es"] == 9.0 and by_id["D"]["ef"] == 13.0 and by_id["D"]["slack"] == 0.0
    assert by_id["D"]["high_variance_warning"] is True

    # Newbold RSEM buffer math on critical nodes [A, B, D]
    # A: t50 = 1 + 0.5*(2-1) = 1.5, D = 3.0 -> S = 1.5
    # B: t50 = 2 + 0.5*(4-2) = 3.0, D = 6.0 -> S = 3.0
    # D: t50 = 1 + 0.5*(2-1) = 1.5, D = 4.0 -> S = 2.5
    expected_rsem = math.sqrt(1.5**2 + 3.0**2 + 2.5**2)
    expected_buf = round(max(expected_rsem, 0.25 * (1.5 + 3.0 + 2.5)), 2)
    assert res["project_buffer_days"] == pytest.approx(expected_buf, abs=1e-6)
    assert res["fever_zone"] == "green"


@pytest.mark.parametrize(
    ("b_actual", "b_status", "expected_zone"),
    [
        (3.2, "done", "green"),
        (4.8, "in_progress", "yellow"),
        (7.5, "in_progress", "red"),
        (None, "blocked", "red"),
    ],
)
def test_ccpm_fever_chart_zones(
    b_actual: float | None, b_status: str, expected_zone: str
) -> None:
    nodes = _diamond_nodes()
    nodes[1]["actual_days"] = b_actual
    nodes[1]["status"] = b_status
    res = cpm_engine.compute_cpm_and_ccpm(nodes)
    assert res["fever_zone"] == expected_zone


def test_cycle_detection_in_engine_and_db(db_conn: sqlite3.Connection) -> None:
    # Direct cycle in engine
    cyclic = [
        {"id": "n1", "duration_days": 2.0, "dependencies": ["n2"]},
        {"id": "n2", "duration_days": 2.0, "dependencies": ["n1"]},
    ]
    with pytest.raises(cpm_engine.CycleDetectedError):
        cpm_engine.compute_cpm_and_ccpm(cyclic)

    # Self-dependency in engine
    with pytest.raises(cpm_engine.CycleDetectedError):
        cpm_engine.compute_cpm_and_ccpm([{"id": "self", "duration_days": 2.0, "dependencies": ["self"]}])

    # DB CRUD cycle check raises AppError 400 CYCLE_DETECTED and rolls back
    proj = db.create_project(db_conn, {"title": "Cycle Test", "vision": "Reject cycles"})
    n1 = db.create_workflow_node(db_conn, proj["id"], {"stage_num": 1, "title": "Step 1"})
    n2 = db.create_workflow_node(
        db_conn, proj["id"], {"stage_num": 2, "title": "Step 2", "dependencies": [n1["id"]]}
    )
    with pytest.raises(db.AppError) as exc_info:
        db.update_workflow_node(db_conn, n1["id"], {"dependencies": [n2["id"]]})
    assert exc_info.value.status_code == 400
    assert exc_info.value.code == "CYCLE_DETECTED"
    # Verify n1 dependencies were rolled back cleanly
    reloaded = [n for n in db.list_workflow_nodes(db_conn, proj["id"]) if n["id"] == n1["id"]][0]
    assert reloaded["dependencies"] == []


def test_energy_bottleneck_90min_peak_block_coupling() -> None:
    nodes = _diamond_nodes()

    # Rested with 3 daily peak blocks (21 weekly > 7 unfinished critical blocks) -> 0 bottlenecks
    rested = cpm_engine.compute_cpm_and_ccpm(
        nodes,
        latest_energy_composite=85.0,
        burnout_risk="low",
        daily_deep_work_budget_hours=4.5,
    )
    assert rested["effective_daily_peak_blocks"] == 3
    assert rested["energy_bottlenecks_count"] == 0

    # High burnout risk / depleted energy -> effective_daily_peak_blocks drops to 1;
    # unfinished critical high-load nodes (B, D) are flagged as energy bottlenecks, done node A is not.
    depleted = cpm_engine.compute_cpm_and_ccpm(
        nodes,
        latest_energy_composite=50.0,
        burnout_risk="high",
        daily_deep_work_budget_hours=4.5,
    )
    assert depleted["effective_daily_peak_blocks"] == 1
    by_id = {n["id"]: n for n in depleted["nodes"]}
    assert by_id["A"]["energy_bottleneck"] is False  # done
    assert by_id["B"]["energy_bottleneck"] is True
    assert by_id["C"]["energy_bottleneck"] is False  # non-critical & low load
    assert by_id["D"]["energy_bottleneck"] is True
    assert depleted["energy_bottlenecks_count"] == 2


def test_5_source_evidence_grounded_risk_scanner(client) -> None:
    # Account for starter seed project if already active; fill up to 3 active projects so WIP congestion triggers
    existing_active = client.get("/api/projects", params={"status": "active"}).json()["items"]
    needed = max(1, 3 - len(existing_active))
    projects = []
    for i in range(needed):
        r = client.post(
            "/api/projects",
            json={
                "title": f"Risk Scan Proj {i + 1}",
                "vision": "Test 5-source risk scanning",
                "target_days": 10,
                "energy_requirement": "high",
                "seed_starter_workflow": i == 0,
            },
        )
        assert r.status_code == 201
        projects.append(r.json())

    pid = projects[0]["id"]

    # Source 1: Energy overload
    er = client.post(
        "/api/energy",
        json={
            "physical_energy": 3,
            "mental_focus": 4,
            "emotional_calm": 4,
            "sleep_hours": 4.5,
            "cognitive_load": 9,
            "deep_work_hours": 1.0,
            "mood_tag": "anxious",
            "notes": "Sleep deprived and overloaded",
        },
    )
    assert er.status_code == 201

    # Source 2: Blocked critical workflow node + planning fallacy
    wf_res = client.get(f"/api/projects/{pid}/workflow")
    assert wf_res.status_code == 200
    wf_nodes = wf_res.json()["nodes"]
    crit_node = next(n for n in wf_nodes if n["is_critical"] and n["status"] != "done")
    pr = client.patch(
        f"/api/workflow/nodes/{crit_node['id']}",
        json={"status": "blocked", "o_days": 2.0, "m_days": 3.0, "p_days": 3.0},
    )
    assert pr.status_code == 200

    # Source 3: Advance stage forcibly so Stage 1 unchecked critical gates remain behind current_stage=2
    adv = client.post(f"/api/projects/{pid}/advance-stage", json={"force": True})
    assert adv.status_code == 200

    # Source 4: Document + Q&A containing risk/drift keywords (anxiety, burnout, scope creep)
    doc_r = client.post(
        "/api/documents",
        json={
            "project_id": pid,
            "stage_num": 2,
            "title": "Risk Drift Reflection",
            "doc_type": "reflection",
            "content": "最近感觉很焦虑和拖延，范围蔓延导致核心任务卡住，担心来不及。",
        },
    )
    assert doc_r.status_code == 201
    doc_id = doc_r.json()["id"]

    # Run 5-source risk scan
    scan_r = client.post(f"/api/projects/{pid}/risks/scan")
    assert scan_r.status_code == 200
    scan_data = scan_r.json()
    items = scan_data["items"]
    categories = {item["category"] for item in items}

    assert {"energy", "critical_path", "stage_gate", "evidence", "focus"}.issubset(categories)
    assert scan_data["summary"]["red"] >= 1

    # Evidence risk warning MUST carry verbatim [source_id:chunk_id#Lstart-Lend] citation
    evidence_items = [it for it in items if it["category"] == "evidence"]
    assert evidence_items
    ev_cits = [c for it in evidence_items for c in it["citations"]]
    assert any(
        c.get("source_id") == doc_id and f"[{doc_id}:" in str(c.get("citation", "")) and "#L" in str(c.get("citation", ""))
        for c in ev_cits
    )

    # Acknowledge / unacknowledge toggle works
    first_risk_id = items[0]["id"]
    ack_r = client.patch(f"/api/risks/{first_risk_id}", json={"acknowledged": True})
    assert ack_r.status_code == 200
    assert ack_r.json()["acknowledged"] == 1
