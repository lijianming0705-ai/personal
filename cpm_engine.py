from __future__ import annotations

import json
import math
from collections import deque
from typing import Any


class CycleDetectedError(Exception):
    """Raised when a workflow DAG contains a cycle or self-dependency."""

    def __init__(self, cycle_nodes: list[str] | None = None, message: str | None = None):
        self.cycle_nodes = cycle_nodes or []
        msg = message or (
            f"Dependency cycle detected involving nodes: {', '.join(self.cycle_nodes)}"
            if self.cycle_nodes
            else "Dependency cycle detected in workflow graph."
        )
        super().__init__(msg)


def _parse_dependencies(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, list):
        return [str(x) for x in raw if x is not None and str(x).strip()]
    if isinstance(raw, str):
        s = raw.strip()
        if not s:
            return []
        try:
            parsed = json.loads(s)
            if isinstance(parsed, list):
                return [str(x) for x in parsed if x is not None and str(x).strip()]
        except json.JSONDecodeError:
            return []
    return []


def compute_cpm_and_ccpm(
    nodes: list[dict[str, Any]],
    latest_energy_composite: float = 70.0,
    burnout_risk: str = "low",
    daily_deep_work_budget_hours: float = 4.0,
) -> dict[str, Any]:
    """Compute PERT+RCF durations, Kahn topological validation, CPM pass, CCPM RSEM buffer, and energy bottlenecks."""
    base_daily_blocks = max(1, int(float(daily_deep_work_budget_hours or 4.0) // 1.5))
    risk_norm = (burnout_risk or "low").lower()
    energy_val = float(latest_energy_composite if latest_energy_composite is not None else 70.0)
    if risk_norm in ("high", "critical") or energy_val < 55.0:
        effective_daily_peak_blocks = 1
    else:
        effective_daily_peak_blocks = base_daily_blocks

    if not nodes:
        return {
            "total_duration": 0.0,
            "critical_path_ids": [],
            "critical_edges": [],
            "critical_variance": 0.0,
            "project_buffer_days": 0.0,
            "chain_progress_pct": 0.0,
            "buffer_consumed_pct": 0.0,
            "fever_zone": "green",
            "effective_daily_peak_blocks": effective_daily_peak_blocks,
            "energy_bottlenecks_count": 0,
            "nodes": [],
            "edges": [],
        }

    node_map: dict[str, dict[str, Any]] = {}
    ordered_ids: list[str] = []
    for raw_node in nodes:
        nid = str(raw_node["id"])
        node_map[nid] = dict(raw_node)
        ordered_ids.append(nid)

    preds: dict[str, list[str]] = {nid: [] for nid in ordered_ids}
    succs: dict[str, list[str]] = {nid: [] for nid in ordered_ids}
    in_degree: dict[str, int] = {nid: 0 for nid in ordered_ids}

    for nid in ordered_ids:
        raw_deps = (
            node_map[nid]["dependencies"]
            if "dependencies" in node_map[nid]
            else node_map[nid].get("dependencies_json")
        )
        dep_list = _parse_dependencies(raw_deps)
        seen_deps: set[str] = set()
        clean_deps: list[str] = []
        for dep_id in dep_list:
            if dep_id == nid:
                raise CycleDetectedError([nid], f"Self-dependency detected on node '{nid}'.")
            if dep_id in node_map and dep_id not in seen_deps:
                seen_deps.add(dep_id)
                clean_deps.append(dep_id)
                preds[nid].append(dep_id)
                succs[dep_id].append(nid)
                in_degree[nid] += 1
        node_map[nid]["_clean_deps"] = clean_deps

    # Kahn's topological sort
    queue: deque[str] = deque(nid for nid in ordered_ids if in_degree[nid] == 0)
    topo_order: list[str] = []
    while queue:
        u = queue.popleft()
        topo_order.append(u)
        for v in succs[u]:
            in_degree[v] -= 1
            if in_degree[v] == 0:
                queue.append(v)

    if len(topo_order) < len(ordered_ids):
        cycle_nodes = [nid for nid in ordered_ids if in_degree[nid] > 0]
        raise CycleDetectedError(cycle_nodes)

    # PERT + RCF duration calculation
    o_map: dict[str, float] = {}
    m_map: dict[str, float] = {}
    p_map: dict[str, float] = {}
    te_map: dict[str, float] = {}
    rcf_map: dict[str, float] = {}
    d_map: dict[str, float] = {}
    var_map: dict[str, float] = {}
    pf_warn: dict[str, bool] = {}
    hv_warn: dict[str, bool] = {}

    for nid in topo_order:
        n = node_map[nid]
        base_dur = float(n.get("duration_days") if n.get("duration_days") is not None else 3.0)
        o_raw = n.get("o_days")
        m_raw = n.get("m_days")
        p_raw = n.get("p_days")
        if o_raw is not None and m_raw is not None and p_raw is not None:
            o_val = max(0.1, float(o_raw))
            m_val = max(o_val, float(m_raw))
            p_val = max(m_val, float(p_raw))
        else:
            m_val = round(max(0.5, base_dur), 2)
            o_val = round(max(0.1, 0.75 * m_val), 2)
            p_val = round(max(m_val, 1.25 * m_val), 2)

        te = (o_val + 4.0 * m_val + p_val) / 6.0
        rcf = float(n.get("rcf_multiplier") if n.get("rcf_multiplier") is not None else 1.35)
        rcf = max(0.5, rcf)
        scheduled_d = round(te * rcf, 2)
        sigma = (p_val - o_val) / 6.0
        variance = sigma ** 2

        o_map[nid] = round(o_val, 2)
        m_map[nid] = round(m_val, 2)
        p_map[nid] = round(p_val, 2)
        te_map[nid] = round(te, 2)
        rcf_map[nid] = round(rcf, 2)
        d_map[nid] = scheduled_d
        var_map[nid] = round(variance, 4)
        pf_warn[nid] = bool(p_val <= m_val)
        hv_warn[nid] = bool(te > 0 and sigma > 0.35 * te)

    # Forward pass
    es: dict[str, float] = {}
    ef: dict[str, float] = {}
    for u in topo_order:
        es[u] = round(max((ef[p] for p in preds[u]), default=0.0), 2)
        ef[u] = round(es[u] + d_map[u], 2)

    total_duration = round(max((ef[u] for u in topo_order), default=0.0), 2)

    # Backward pass
    ls: dict[str, float] = {}
    lf: dict[str, float] = {}
    slack: dict[str, float] = {}
    free_float: dict[str, float] = {}
    is_critical: dict[str, bool] = {}

    for u in reversed(topo_order):
        lf[u] = round(min((ls[s] for s in succs[u]), default=total_duration), 2)
        ls[u] = round(lf[u] - d_map[u], 2)
        slack[u] = round(ls[u] - es[u], 2)
        min_succ_es = min((es[s] for s in succs[u]), default=total_duration)
        free_float[u] = round(max(0.0, min_succ_es - ef[u]), 2)
        is_critical[u] = abs(slack[u]) < 1e-6

    critical_path_ids = [u for u in topo_order if is_critical[u]]
    critical_variance = round(sum(var_map[u] for u in critical_path_ids), 4)

    edges: list[dict[str, Any]] = []
    critical_edges: list[dict[str, Any]] = []
    for u in topo_order:
        for p in preds[u]:
            edge_crit = bool(
                is_critical[p] and is_critical[u] and abs(ef[p] - es[u]) < 1e-6
            )
            edge_obj = {"from": p, "to": u, "is_critical": edge_crit}
            edges.append(edge_obj)
            if edge_crit:
                critical_edges.append({"from": p, "to": u})

    # CCPM Newbold RSEM Buffer & Fever Chart
    t50: dict[str, float] = {}
    safety: dict[str, float] = {}
    for u in topo_order:
        t50_val = o_map[u] + 0.5 * (m_map[u] - o_map[u])
        t50[u] = t50_val
        safety[u] = max(0.0, d_map[u] - t50_val)

    if critical_path_ids:
        sum_s = sum(safety[u] for u in critical_path_ids)
        rsem_s = math.sqrt(sum(safety[u] ** 2 for u in critical_path_ids))
        project_buffer_days = round(max(rsem_s, 0.25 * sum_s), 2)

        sum_t50 = sum(t50[u] for u in critical_path_ids)
        done_t50 = sum(
            t50[u]
            for u in critical_path_ids
            if node_map[u].get("status") == "done"
        )
        chain_progress_pct = round((done_t50 / max(sum_t50, 0.1)) * 100.0, 1)

        overrun_days = sum(
            max(0.0, float(node_map[u]["actual_days"]) - t50[u])
            for u in critical_path_ids
            if node_map[u].get("actual_days") is not None
        ) + sum(
            0.5 * d_map[u]
            for u in critical_path_ids
            if node_map[u].get("status") == "blocked"
        )
        buffer_consumed_pct = round(
            max(0.0, min(200.0, (overrun_days / max(project_buffer_days, 0.5)) * 100.0)),
            1,
        )
    else:
        project_buffer_days = 0.0
        chain_progress_pct = 0.0
        buffer_consumed_pct = 0.0

    if buffer_consumed_pct > 55.0 + 0.45 * chain_progress_pct:
        fever_zone = "red"
    elif buffer_consumed_pct > 30.0 + 0.50 * chain_progress_pct:
        fever_zone = "yellow"
    else:
        fever_zone = "green"

    # 90-Min Peak Block Energy Bottleneck Coupling
    effective_weekly_peak_blocks = 7 * effective_daily_peak_blocks
    total_unfinished_critical_peak_blocks = sum(
        int(node_map[u].get("required_peak_blocks") or 0)
        for u in critical_path_ids
        if node_map[u].get("status") != "done"
    )

    energy_bottleneck_map: dict[str, bool] = {}
    for u in topo_order:
        n = node_map[u]
        cog = str(n.get("cognitive_load") or "medium").lower()
        ecost = int(n.get("energy_cost") if n.get("energy_cost") is not None else 5)
        status = str(n.get("status") or "todo")
        energy_bottleneck_map[u] = bool(
            is_critical[u]
            and status != "done"
            and (cog == "high" or ecost >= 7)
            and (
                risk_norm in ("high", "critical")
                or energy_val < 60.0
                or total_unfinished_critical_peak_blocks > effective_weekly_peak_blocks
            )
        )

    energy_bottlenecks_count = sum(1 for u in topo_order if energy_bottleneck_map[u])

    enriched_nodes: list[dict[str, Any]] = []
    for nid in ordered_ids:
        n = node_map[nid]
        enriched_nodes.append(
            {
                "id": nid,
                "project_id": n.get("project_id", ""),
                "stage_num": int(n.get("stage_num") or 1),
                "title": n.get("title", ""),
                "description": n.get("description", ""),
                "duration_days": d_map[nid],
                "te_days": te_map[nid],
                "o_days": o_map[nid],
                "m_days": m_map[nid],
                "p_days": p_map[nid],
                "actual_days": (
                    float(n["actual_days"]) if n.get("actual_days") is not None else None
                ),
                "rcf_multiplier": rcf_map[nid],
                "cognitive_load": str(n.get("cognitive_load") or "medium"),
                "required_peak_blocks": int(
                    n.get("required_peak_blocks")
                    if n.get("required_peak_blocks") is not None
                    else 2
                ),
                "energy_cost": int(
                    n.get("energy_cost") if n.get("energy_cost") is not None else 5
                ),
                "status": str(n.get("status") or "todo"),
                "dependencies": n["_clean_deps"],
                "owner_note": n.get("owner_note", ""),
                "es": es[nid],
                "ef": ef[nid],
                "ls": ls[nid],
                "lf": lf[nid],
                "slack": slack[nid],
                "free_float": free_float[nid],
                "is_critical": is_critical[nid],
                "energy_bottleneck": energy_bottleneck_map[nid],
                "planning_fallacy_warning": pf_warn[nid],
                "high_variance_warning": hv_warn[nid],
                "variance": var_map[nid],
                "created_at": n.get("created_at", ""),
                "updated_at": n.get("updated_at", ""),
            }
        )

    return {
        "total_duration": total_duration,
        "critical_path_ids": critical_path_ids,
        "critical_edges": critical_edges,
        "critical_variance": critical_variance,
        "project_buffer_days": project_buffer_days,
        "chain_progress_pct": chain_progress_pct,
        "buffer_consumed_pct": buffer_consumed_pct,
        "fever_zone": fever_zone,
        "effective_daily_peak_blocks": effective_daily_peak_blocks,
        "energy_bottlenecks_count": energy_bottlenecks_count,
        "nodes": enriched_nodes,
        "edges": edges,
    }
