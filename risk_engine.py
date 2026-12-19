from __future__ import annotations

import sqlite3
from typing import Any

import cpm_engine
import db
import rag_engine

RISK_KEYWORDS: tuple[str, ...] = (
    "焦虑",
    "拖延",
    "超支",
    "来不及",
    "失眠",
    "卡住",
    "蔓延",
    "放弃",
    "疲惫",
    "耗竭",
    "止损",
    "blocked",
    "burnout",
    "overwhelmed",
    "scope creep",
    "delay",
    "uncertain",
    "fatigue",
    "exhausted",
)


def _citation(
    *,
    source_type: str,
    source_id: str,
    title: str,
    line_start: int = 1,
    line_end: int = 1,
    citation: str | None = None,
    excerpt: str = "",
) -> dict[str, Any]:
    cit = citation or f"[{source_id}:{source_type}#L{line_start}-L{line_end}]"
    return {
        "source_type": source_type,
        "source_id": source_id,
        "title": title,
        "line_start": int(line_start),
        "line_end": int(line_end),
        "citation": cit,
        "excerpt": (excerpt or title)[:240],
    }


def _find_chunk_citation_for_source(
    conn: sqlite3.Connection,
    source_type: str,
    source_id: str,
    title: str,
    keyword: str = "",
    fallback_text: str = "",
) -> dict[str, Any]:
    rows = conn.execute(
        """
        SELECT id, line_start, line_end, content
        FROM rag_chunks
        WHERE source_type = ? AND source_id = ?
        ORDER BY chunk_index ASC
        """,
        (source_type, source_id),
    ).fetchall()

    chosen = None
    kw_low = (keyword or "").lower()
    if rows:
        if kw_low:
            for r in rows:
                if kw_low in (r["content"] or "").lower():
                    chosen = r
                    break
        if chosen is None:
            chosen = rows[0]

        chunk_id = chosen["id"]
        l_start = int(chosen["line_start"])
        l_end = int(chosen["line_end"])
        excerpt = " ".join((chosen["content"] or "").split())[:220]
        return _citation(
            source_type=source_type,
            source_id=source_id,
            title=title,
            line_start=l_start,
            line_end=l_end,
            citation=f"[{source_id}:{chunk_id}#L{l_start}-L{l_end}]",
            excerpt=excerpt,
        )

    excerpt = " ".join((fallback_text or title).split())[:220]
    return _citation(
        source_type=source_type,
        source_id=source_id,
        title=title,
        line_start=1,
        line_end=1,
        citation=f"[{source_id}:c01#L1-L1]",
        excerpt=excerpt,
    )


def scan_project_risks(conn: sqlite3.Connection, project_id: str) -> dict[str, Any]:
    """Scan all 5 evidence streams, persist project risks, and return items + severity counts."""
    project = db.get_project(conn, project_id)
    profile_bundle = db.get_profile_and_countdown(conn)
    profile = profile_bundle["profile"]
    energy_bundle = db.get_energy_logs_and_summary(conn, days=14)
    energy_logs = energy_bundle["logs"]
    energy_summary = energy_bundle["summary"]
    stages = db.get_project_stages(conn, project_id)
    wf_nodes = db.list_workflow_nodes(conn, project_id)
    cpm = cpm_engine.compute_cpm_and_ccpm(
        wf_nodes,
        latest_energy_composite=energy_summary["composite_energy_score"],
        burnout_risk=energy_summary["burnout_risk"],
        daily_deep_work_budget_hours=float(profile["daily_deep_work_budget_hours"]),
    )

    warnings: list[dict[str, Any]] = []

    # -----------------------------------------------------------------------
    # Stream 1: Energy Telemetry (RULE_ENERGY_OVERLOAD)
    # -----------------------------------------------------------------------
    burnout_risk = str(energy_summary.get("burnout_risk") or "low")
    drift_signals = list(energy_summary.get("drift_signals") or [])
    comp_score = float(energy_summary.get("composite_energy_score") or 70.0)
    if burnout_risk in ("high", "critical") or drift_signals:
        energy_cits: list[dict[str, Any]] = []
        for log in energy_logs[:3]:
            excerpt = (
                f"{log['log_date']} 体能={log['physical_energy']}/10, "
                f"专注={log['mental_focus']}/10, 睡眠={log['sleep_hours']}h, "
                f"负荷={log['cognitive_load']}/10 ({log['mood_tag']})"
            )
            if log.get("notes"):
                excerpt += f" | {log['notes'][:80]}"
            energy_cits.append(
                _citation(
                    source_type="energy",
                    source_id=log["id"],
                    title=f"Energy Check-in {log['log_date']}",
                    citation=f"[{log['id']}:energy#L1-L1]",
                    excerpt=excerpt,
                )
            )
        if not energy_cits:
            energy_cits.append(
                _citation(
                    source_type="energy",
                    source_id="energy_baseline",
                    title="Energy Telemetry Summary",
                    citation="[energy_baseline:telemetry#L1-L1]",
                    excerpt=f"composite={comp_score}/100, burnout_risk={burnout_risk}",
                )
            )

        if burnout_risk == "critical":
            sev = "red"
        elif burnout_risk == "high" or comp_score < 60.0:
            sev = "amber"
        else:
            sev = "watch"

        warnings.append(
            {
                "severity": sev,
                "category": "energy",
                "title": f"[RULE_ENERGY_OVERLOAD] 精力与认知负荷预警 ({comp_score:.1f}/100 · {burnout_risk})",
                "description": (
                    f"近期精力综合评分为 {comp_score:.1f}/100（风险等级: {burnout_risk}），"
                    f"触发信号: {'; '.join(drift_signals) if drift_signals else '认知负荷偏高'}。"
                    f"今日有效 90 分钟峰值块容量受限为 {cpm['effective_daily_peak_blocks']} 块/天。"
                ),
                "recommendation": (
                    "立即切换至 recovery_protect 模式：暂停高认知新特性开发，将低认知事务批处理，"
                    "落实 20 分钟非屏幕 NSDR 恢复并优先补足 >=7.5 小时睡眠。"
                ),
                "citations": energy_cits,
            }
        )

    # -----------------------------------------------------------------------
    # Stream 2: CPM + PERT + CCPM Fever Chart (RULE_FEVER_RED_ZONE / RULE_PLANNING_FALLACY)
    # -----------------------------------------------------------------------
    computed_nodes = cpm.get("nodes") or []
    cur_stage = int(project["current_stage"])
    if not computed_nodes and cur_stage >= 2:
        warnings.append(
            {
                "severity": "amber",
                "category": "critical_path",
                "title": "关键路径工作流尚为空白（缺少 PERT 里程碑拆解）",
                "description": (
                    f"项目当前已处于 Stage {cur_stage}，但 workflow_nodes 为空，"
                    "无法计算关键路径 (Slack=0)、CCPM RSEM 缓冲与 90 分钟峰值块容量匹配。"
                ),
                "recommendation": "在「关键路径工作流」标签页至少拆解 3 个带 (O, M, P) 三点估算的里程碑节点。",
                "citations": [
                    _citation(
                        source_type="project",
                        source_id=project_id,
                        title=project["title"],
                        citation=f"[{project_id}:stage{cur_stage}#L1-L1]",
                        excerpt=f"Project '{project['title']}' at Stage {cur_stage} has 0 workflow nodes.",
                    )
                ],
            }
        )
    elif computed_nodes:
        blocked_critical = [
            n for n in computed_nodes if n.get("is_critical") and n.get("status") == "blocked"
        ]
        if blocked_critical:
            cits = [
                _citation(
                    source_type="workflow",
                    source_id=n["id"],
                    title=n["title"],
                    citation=f"[{n['id']}:cpm#L1-L1]",
                    excerpt=f"Stage {n['stage_num']} | Slack=0 | ES={n['es']}d -> EF={n['ef']}d | Status=blocked",
                )
                for n in blocked_critical[:4]
            ]
            warnings.append(
                {
                    "severity": "red",
                    "category": "critical_path",
                    "title": f"关键路径节点发生阻塞 ({len(blocked_critical)} 个 Slack=0 节点受阻)",
                    "description": (
                        "关键路径节点（Slack=0）阻塞将 1:1 直接推迟项目整体交付："
                        + "、".join(n["title"] for n in blocked_critical[:3])
                    ),
                    "recommendation": "立即在决策工作台评估绕行替代路径或砍除次要范围，解除关键路径阻塞。",
                    "citations": cits,
                }
            )

        fever_zone = str(cpm.get("fever_zone") or "green")
        total_dur = float(cpm.get("total_duration") or 0.0)
        target_days = float(project["target_days"])
        if fever_zone == "red" or total_dur > target_days:
            crit_nodes = [n for n in computed_nodes if n.get("is_critical")] or computed_nodes[:2]
            cits = [
                _citation(
                    source_type="workflow",
                    source_id=n["id"],
                    title=n["title"],
                    citation=f"[{n['id']}:ccpm#L1-L1]",
                    excerpt=(
                        f"D={n['duration_days']}d (RCF×{n['rcf_multiplier']}), "
                        f"actual={n.get('actual_days')}, buffer_consumed={cpm['buffer_consumed_pct']}%"
                    ),
                )
                for n in crit_nodes[:4]
            ]
            reason_parts: list[str] = []
            if fever_zone == "red":
                reason_parts.append(
                    f"CCPM Fever Chart 落入 RED 区（进度 {cpm['chain_progress_pct']}% vs 缓冲消耗 {cpm['buffer_consumed_pct']}%）"
                )
            if total_dur > target_days:
                reason_parts.append(
                    f"RCF 校准后关键路径工期 {total_dur:.1f} 天超出目标周期 {target_days:.0f} 天"
                )
            warnings.append(
                {
                    "severity": "red",
                    "category": "critical_path",
                    "title": "[RULE_FEVER_RED_ZONE] 关键链缓冲危机 / 工期超限",
                    "description": "；".join(reason_parts) + f"（Project Buffer={cpm['project_buffer_days']}d）。",
                    "recommendation": "触发 Red Zone 止血门：冻结非核心分支任务，通过决策引擎执行砍范围 (Descope) 或重构关键链。",
                    "citations": cits,
                }
            )
        elif fever_zone == "yellow" or int(cpm.get("energy_bottlenecks_count") or 0) > 0:
            eb_nodes = [n for n in computed_nodes if n.get("energy_bottleneck")]
            ref_nodes = eb_nodes if eb_nodes else [n for n in computed_nodes if n.get("is_critical")][:3]
            cits = [
                _citation(
                    source_type="workflow",
                    source_id=n["id"],
                    title=n["title"],
                    citation=f"[{n['id']}:energy_cpm#L1-L1]",
                    excerpt=(
                        f"load={n['cognitive_load']}, peak_blocks={n['required_peak_blocks']}×90m, "
                        f"energy_cost={n['energy_cost']}/10, fever={fever_zone}"
                    ),
                )
                for n in ref_nodes[:4]
            ]
            warnings.append(
                {
                    "severity": "amber",
                    "category": "critical_path",
                    "title": (
                        f"关键路径精力瓶颈与黄区缓冲预警 "
                        f"(瓶颈节点 {cpm.get('energy_bottlenecks_count', 0)} 个 · Fever={fever_zone.upper()})"
                    ),
                    "description": (
                        f"当前可用峰值块容量为 {cpm['effective_daily_peak_blocks']} 块/天；"
                        + (
                            f"受精力威胁的高认知关键节点: {', '.join(n['title'] for n in eb_nodes[:3])}。"
                            if eb_nodes
                            else f"CCPM 缓冲消耗已达 {cpm['buffer_consumed_pct']}%（Yellow 警戒区）。"
                        )
                    ),
                    "recommendation": "将高脑力关键节点拆分至 <=2 峰值块粒度并严格保护上午黄金 90 分钟段，非关键低负荷任务后移至低谷期。",
                    "citations": cits,
                }
            )

        fallacy_nodes = [
            n
            for n in computed_nodes
            if n.get("planning_fallacy_warning") or n.get("high_variance_warning")
        ]
        if fallacy_nodes:
            has_crit_fallacy = any(n.get("is_critical") and n.get("planning_fallacy_warning") for n in fallacy_nodes)
            cits = [
                _citation(
                    source_type="workflow",
                    source_id=n["id"],
                    title=n["title"],
                    citation=f"[{n['id']}:pert#L1-L1]",
                    excerpt=(
                        f"O={n['o_days']}d, M={n['m_days']}d, P={n['p_days']}d, "
                        f"fallacy={n['planning_fallacy_warning']}, high_var={n['high_variance_warning']}"
                    ),
                )
                for n in fallacy_nodes[:4]
            ]
            warnings.append(
                {
                    "severity": "amber" if has_crit_fallacy else "watch",
                    "category": "critical_path",
                    "title": f"[RULE_PLANNING_FALLACY] PERT 乐观估算偏差或高方差黑箱节点 ({len(fallacy_nodes)} 个)",
                    "description": (
                        "检测到存在 P <= M（无风险余量）或标准差过高 (>0.35*Te) 的节点："
                        + "、".join(n["title"] for n in fallacy_nodes[:3])
                    ),
                    "recommendation": "补充真实的悲观耗时 P (> M) 并应用 >=1.35x RCF 校准；将高方差黑箱节点拆细为 <=4 峰值块的子任务。",
                    "citations": cits,
                }
            )

    # -----------------------------------------------------------------------
    # Stream 3: Unchecked Stage-Gate Critical Items (RULE_VANITY_VALIDATION)
    # -----------------------------------------------------------------------
    missing_prior: list[dict[str, Any]] = []
    missing_current: list[dict[str, Any]] = []
    for st in stages:
        snum = int(st["stage_num"])
        if snum > cur_stage:
            continue
        for item in st["items"]:
            if int(item["is_critical_gate"]) == 1 and (
                int(item["is_checked"]) != 1 or not str(item.get("evidence_note") or "").strip()
            ):
                if snum < cur_stage:
                    missing_prior.append(item)
                else:
                    missing_current.append(item)

    if missing_prior or missing_current:
        all_missing = missing_prior + missing_current
        cits = [
            _citation(
                source_type="checklist",
                source_id=it["id"],
                title=f"{it.get('code') or 'GATE'} {it['title']}",
                citation=f"[{it['id']}:stage{it['stage_num']}#L1-L1]",
                excerpt=(
                    f"Stage {it['stage_num']} BLOCKING gate "
                    f"({'unchecked' if int(it['is_checked']) != 1 else 'missing_evidence'}): "
                    f"{it.get('blindspot_trap') or it['title']}"
                ),
            )
            for it in all_missing[:5]
        ]
        warnings.append(
            {
                "severity": "red" if missing_prior else "amber",
                "category": "stage_gate",
                "title": (
                    f"[RULE_VANITY_VALIDATION] 阶段关键门控未闭环 "
                    f"(前置阶段遗留 {len(missing_prior)} 项 · 当前 Stage {cur_stage} 待补 {len(missing_current)} 项)"
                ),
                "description": (
                    "存在关键阻断门控（BLOCKING）未勾选或缺少客观证据备注，可能遗留认知盲区："
                    + "、".join(f"{it.get('code', '')} {it['title']}".strip() for it in all_missing[:3])
                ),
                "recommendation": "回到「自检清单」补齐可核验的行为/指标证据备注后再推进阶段，严禁以口头估算替代门控。",
                "citations": cits,
            }
        )

    # -----------------------------------------------------------------------
    # Stream 4: Historical Docs & Q&A Evidence / Missing Docs (RULE_SUNK_COST_TRAP)
    # -----------------------------------------------------------------------
    proj_docs = db.list_documents(conn, project_id=project_id, include_global=False)
    qa_items = db.list_qa_entries(conn, project_id)

    evidence_hits: list[dict[str, Any]] = []
    seen_cit_keys: set[tuple[str, str]] = set()

    for doc in proj_docs:
        body = f"{doc['title']}\n{doc['content']}"
        low = body.lower()
        for kw in RISK_KEYWORDS:
            if kw.lower() in low:
                cit = _find_chunk_citation_for_source(
                    conn, "doc", doc["id"], doc["title"], keyword=kw, fallback_text=doc["content"]
                )
                key = ("doc", doc["id"])
                if key not in seen_cit_keys:
                    seen_cit_keys.add(key)
                    evidence_hits.append({"keyword": kw, "cit": cit})
                break

    for qa in qa_items:
        body = f"{qa['question']}\n{qa['answer']}"
        low = body.lower()
        for kw in RISK_KEYWORDS:
            if kw.lower() in low:
                cit = _find_chunk_citation_for_source(
                    conn,
                    "qa",
                    qa["id"],
                    f"Stage {qa['stage_num']} Q&A: {qa['question'][:48]}",
                    keyword=kw,
                    fallback_text=body,
                )
                key = ("qa", qa["id"])
                if key not in seen_cit_keys:
                    seen_cit_keys.add(key)
                    evidence_hits.append({"keyword": kw, "cit": cit})
                break

    # Also query Hybrid RAG across project docs/Q&A for explicit risk signals
    for rag_q in ("拖延 焦虑 止损 阻塞", "burnout blocked delay scope creep"):
        rag_res = rag_engine.search_rag(
            conn, rag_q, project_id=project_id, include_global=False, limit=3
        )
        for hit in rag_res:
            key = (hit["source_type"], hit["source_id"])
            if key not in seen_cit_keys and float(hit.get("score") or 0.0) >= 0.25:
                seen_cit_keys.add(key)
                evidence_hits.append(
                    {
                        "keyword": rag_q.split()[0],
                        "cit": _citation(
                            source_type=hit["source_type"],
                            source_id=hit["source_id"],
                            title=hit["title"],
                            line_start=hit["line_start"],
                            line_end=hit["line_end"],
                            citation=hit["citation"],
                            excerpt=hit["excerpt"],
                        ),
                    }
                )

    if evidence_hits:
        matched_kws = sorted({h["keyword"] for h in evidence_hits})
        cits = [h["cit"] for h in evidence_hits[:5]]
        warnings.append(
            {
                "severity": "amber" if len(evidence_hits) >= 2 else "watch",
                "category": "evidence",
                "title": f"[RULE_SUNK_COST_TRAP] 历史文档与 Q&A 检索到风险摩擦信号 ({len(evidence_hits)} 处证据)",
                "description": (
                    f"在项目文档与归档问答中检出风险关键词（{', '.join(matched_kws[:6])}），"
                    "提示存在范围蔓延、情绪摩擦或沉没成本滞留风险。"
                ),
                "recommendation": "对照引用原文进行零基础重估测试（Zero-Base Re-evaluation），在决策工作台核定硬止损日期。",
                "citations": cits,
            }
        )

    if cur_stage >= 2 and len(proj_docs) == 0:
        # Must carry non-empty structured citations even when project docs == 0
        theory_hits = rag_engine.search_rag(
            conn, "Stage-Gate 证据 复盘", include_global=True, limit=1
        )
        if theory_hits:
            h = theory_hits[0]
            missing_doc_cit = _citation(
                source_type=h["source_type"],
                source_id=h["source_id"],
                title=h["title"],
                line_start=h["line_start"],
                line_end=h["line_end"],
                citation=h["citation"],
                excerpt=h["excerpt"],
            )
        else:
            missing_doc_cit = _citation(
                source_type="project",
                source_id=project_id,
                title=project["title"],
                citation=f"[{project_id}:docs#L1-L1]",
                excerpt=f"Stage {cur_stage} project has 0 submitted stage documents.",
            )
        warnings.append(
            {
                "severity": "amber",
                "category": "evidence",
                "title": f"Stage {cur_stage} 缺少阶段沉淀文档（Write-Only / 记忆断层风险）",
                "description": (
                    f"当前项目已推进至 Stage {cur_stage}，但尚未提交任何阶段文档，"
                    "Super Mentor 与决策引擎缺少可逐字引用的项目一手动机与边界证据。"
                ),
                "recommendation": "在「阶段文档与全局 RAG」至少提交 1 篇范围收敛或实证记录文档以激活精确溯源。",
                "citations": [missing_doc_cit],
            }
        )

    # -----------------------------------------------------------------------
    # Stream 5: Concurrent High-Energy WIP / Focus Constraint (RULE_WIP_CONGESTION)
    # -----------------------------------------------------------------------
    active_rows = conn.execute(
        "SELECT id, title, current_stage, energy_requirement FROM projects WHERE status = 'active' ORDER BY priority_rank ASC"
    ).fetchall()
    active_count = len(active_rows)
    high_energy_projects = [r for r in active_rows if r["energy_requirement"] == "high"]
    concurrent_high_tasks = [
        n
        for n in computed_nodes
        if n.get("status") == "in_progress" and n.get("cognitive_load") == "high"
    ]

    if active_count >= 3 or (active_count >= 2 and len(high_energy_projects) >= 2) or len(concurrent_high_tasks) > 1:
        focus_cits = [
            _citation(
                source_type="project",
                source_id=r["id"],
                title=r["title"],
                citation=f"[{r['id']}:wip#L1-L1]",
                excerpt=f"Active project at Stage {r['current_stage']} (energy_requirement={r['energy_requirement']})",
            )
            for r in active_rows[:4]
        ]
        for tn in concurrent_high_tasks[:2]:
            focus_cits.append(
                _citation(
                    source_type="workflow",
                    source_id=tn["id"],
                    title=tn["title"],
                    citation=f"[{tn['id']}:wip_task#L1-L1]",
                    excerpt=f"Concurrent high-load task currently in_progress ({tn['required_peak_blocks']}×90m)",
                )
            )

        is_amber = (
            active_count >= 3
            or (active_count >= 2 and len(high_energy_projects) >= 2)
            or len(concurrent_high_tasks) > 1
        )
        warnings.append(
            {
                "severity": "amber" if is_amber else "watch",
                "category": "focus",
                "title": f"[RULE_WIP_CONGESTION] 并发专注负荷预警 ({active_count} 个活跃项目 · {len(concurrent_high_tasks)} 个高认知在途任务)",
                "description": (
                    f"当前同时激活 {active_count} 个项目（其中高脑力项目 {len(high_energy_projects)} 个），"
                    f"本项目同时存在 {len(concurrent_high_tasks)} 个高认知进行中任务。"
                    "依据 Little 定律与 Weinberg 效应，并发切换会造成严重注意力残留。"
                ),
                "recommendation": "遵循「停止开启，开始完成」：暂停 1 个次要项目至 Paused，且同时仅推进 1 个高认知关键任务。",
                "citations": focus_cits,
            }
        )

    persisted = db.replace_project_risks(conn, project_id, warnings)
    summary = {"red": 0, "amber": 0, "watch": 0}
    for item in persisted:
        sev = item.get("severity")
        if sev in summary:
            summary[sev] += 1

    return {"items": persisted, "summary": summary}
