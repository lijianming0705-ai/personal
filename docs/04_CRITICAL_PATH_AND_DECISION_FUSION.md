# 04 — 关键路径法（CPM/PERT/CCPM）、精力瓶颈与 `decision` 决策引擎深度融合架构

> **文档定位**：本规范为个人人生项目与精力管理平台（`d:\dev\personal`）提供核心进度计算、精力容量约束、风险门控及与 [`lijianming0705-ai/decision`](https://github.com/lijianming0705-ai/decision) 代码库 100% 对齐的工程融合方案。
> **理论锚定**：基于 Rounds 22–31 真实联网检索与二次验证（CPM/PERT、Reference Class Forecasting、Goldratt Critical Chain & Newbold RSEM、Kleitman 90 分钟超日节律、Calm Technology、MCDA WSM/Swing Weighting、Bezos Type 1/2 & Regret Minimization、Gary Klein Pre-Mortem、Taleb Barbell）。

---

## 1. 关键路径与不确定性引擎：CPM + PERT + RCF 校准

### 1.1 确定性 CPM 前后推算法（Forward / Backward Pass）
项目里程碑（Milestones / Tasks）建模为严格有向无环图 $G = (V, E)$，入库前必须经过 Kahn 拓扑排序环路检测。对于每个节点 $i \in V$，以有效期望工期 $D_i$（小时或精力块单位）执行两遍扫描：

1. **前推（Forward Pass，按拓扑正序）**：
   - 起点节点：$ES_i = 0$
   - 其余节点：$ES_i = \max_{p \in \text{Pred}(i)} (EF_p)$
   - 最早完成：$EF_i = ES_i + D_i$
   - 项目总基准工期：$T_{\text{project}} = \max_{i \in V} (EF_i)$
2. **后推（Backward Pass，按拓扑逆序）**：
   - 终点节点：$LF_i = T_{\text{project}}$
   - 其余节点：$LF_i = \min_{s \in \text{Succ}(i)} (LS_s)$
   - 最晚开始：$LS_i = LF_i - D_i$
3. **浮动时间与关键路径判定**：
   - **总浮动（Total Float）**：$TF_i = LS_i - ES_i = LF_i - EF_i$
   - **自由浮动（Free Float）**：$FF_i = \min_{s \in \text{Succ}(i)} (ES_s) - EF_i$（无后继则 $FF_i = TF_i$）
   - **关键路径（Critical Path）**：所有满足 $TF_i \le 0$ 的节点与紧前约束边构成的集合。任何关键路径节点的延迟都会 $1:1$ 推迟整体项目交付日。

### 1.2 PERT 三点估算与参考类预测（RCF）防规划谬误
针对个人项目极易陷入 Kahneman & Tversky 所指出的 **Planning Fallacy（规划谬误 / Inside View）**，平台采用三点估算 $(O_i, M_i, P_i)$（乐观、最可能、悲观）并叠加 Bent Flyvbjerg 的 **Reference Class Forecasting（RCF，外部视角基准校准）**：

- **原始 PERT 期望与方差**：
  $$t_{e,i} = \frac{O_i + 4 M_i + P_i}{6}, \qquad \sigma_i^2 = \left(\frac{P_i - O_i}{6}\right)^2$$
- **整条关键路径总方差（方差相加、不可直接加标准差）**：
  $$\sigma_{\text{CP}}^2 = \sum_{i \in CP} \sigma_i^2, \qquad \sigma_{\text{CP}} = \sqrt{\sigma_{\text{CP}}^2}$$
- **RCF 个人历史校准系数（$\alpha_{\text{rcf}}$）**：
  - 系统从用户历史已关闭里程碑的 `actual_hours / estimated_te_hours` 分布中计算个人偏差中位数（冷启动默认 $\alpha_{\text{rcf}} = 1.35$，即默认个人乐观低估 35%）。
  - 校准后调度工期：$D_i = t_{e,i} \cdot \alpha_{\text{rcf}}$。
  - **防呆告警规则**：若某节点用户填写 $P_i = M_i$（悲观值与最可能值相等，零风险余量），或 $\sigma_i > 0.35 \cdot t_{e,i}$（高方差黑箱节点），自动触发 `PLANNING_FALLACY_WARNING` 与 `HIGH_VARIANCE_NODE`。

---

## 2. 约束理论关键链（CCPM）与个人精力瓶颈叠加

### 2.1 为什么个人项目不能只用传统 CPM？
传统 CPM 假设并行分支可各自独立推进；但对于个人开发者/创作者，**执行者本人是唯一的全局瓶颈资源**。依据 Round 24–25 论证，个人工作同时面临：
1. **学生综合征（Student Syndrome）与帕金森定律（Parkinson's Law）**：把安全垫留在每个单任务上会被拖延与完美主义耗光；
2. **多任务切换税收（Weinberg 效应 & Attention Residue）**：并发 > 2 项任务时有效专注时间断崖下跌；
3. **生理精力节律约束（Kleitman 90 分钟 BRAC + Chronotype）**：人每天仅有 **2–3 个黄金高认知 90 分钟块（Peak Ultradian Blocks）**。即使工时表显示一天有 8 小时，高脑力关键任务也无法在精力低谷期（Trough / KSS $\ge 7$）有效完成。

### 2.2 混合缓冲计算（Newbold RSEM + 强相关尾部保护）
将每项任务剥离个人拖延安全垫，取激进 50% 概率工期 $t_{50,i} = O_i + 0.5(M_i - O_i)$（可按 $\alpha_{\text{rcf}}$ 修正），记单个任务抽出的安全量 $S_i = D_i - t_{50,i}$：
- **项目缓冲（Project Buffer, PB）**（置于关键链末端）：
  采用 Robert Newbold 的 **Root Square Error Method（RSEM）** 避免 Goldratt 50% 线性法在多节点长链下的虚胖，同时为强耦合外部阻塞风险设下限保护：
  $$PB = \max\left(\sqrt{\sum_{i \in CC} S_i^2},\; 0.25 \sum_{i \in CC} S_i\right)$$
- **接驳缓冲（Feeding Buffer, FB）**（置于非关键支链汇入关键链的节点前）：
  $$FB_b = \max\left(\sqrt{\sum_{j \in \text{Branch}_b} S_j^2},\; 0.25 \sum_{j \in \text{Branch}_b} S_j\right)$$
  且必须满足约束 $FB_b \le \text{可用自由浮动}$，避免人为把非关键链推成新关键链。

### 2.3 发烧图（Fever Chart）健康度监控
平台实时计算两个核心比例用于可视化监控与风险注入：
- **关键链完成率**：$P_{\text{done}} = \frac{\sum_{i \in CC_{\text{done}}} t_{50,i}}{\sum_{i \in CC} t_{50,i}} \times 100\%$
- **项目缓冲消耗率**：$B_{\text{used}} = \frac{\max(0,\; \text{Elapsed}_{CC} - \sum_{i \in CC_{\text{done}}} t_{50,i})}{PB} \times 100\%$
- **三色区域判定**：
  - **Green（安全）**：$B_{\text{used}} \le 0.30 + 0.50 \cdot P_{\text{done}}$（按比例稳定推进）
  - **Yellow（预警）**：介于绿区与红区之间（提前审视瓶颈节点，暂停非核心分支）
  - **Red（危险）**：$B_{\text{used}} > 0.55 + 0.45 \cdot P_{\text{done}}$（或 $P_{\text{done}} < 20\%$ 时缓冲已消耗 $> 40\%$）——立即触发强制减负/砍范围决策门！

### 2.4 精力瓶颈叠加算法（Energy-Aware Critical Chain）
每个任务节点携带 `cognitive_load` $\in \{\text{high}, \text{medium}, \text{low}\}$ 与 `required_peak_blocks`（所需 90 分钟黄金专注块数）。
- 用户每日配置可用容量 `daily_peak_blocks`（默认 2 块，依据近期 KSS / 精力自评动态折减：当 KSS $\ge 7$ 或自评精力 $\le 2/5$ 时，可用块临时降为 $0\text{–}1$）。
- **精力瓶颈检测**：若在关键路径任意滚动 7 天窗口内，$\sum \text{required\_peak\_blocks} > 7 \times \text{effective\_daily\_peak\_blocks}$，这些超载节点被标记为 **`energy_bottleneck = true`**，系统提示将其中的 `low`/`medium` 任务剥离到低谷期（Trough Batching），或通过 Decision 引擎评估缩减范围/外包/延期。

---

## 3. 与 `decision` 仓库的精确融合架构

### 3.1 `decision` 仓库既有内核对齐清单
经核查参考代码库（`decision_agent.py`, `db.py`, `antigravity_provider.py`, `workspace/SOUL.md`），现有核心组件如下：
- **Agent 运行时**：基于 `HKUDS/nanobot`（`Nanobot` + `AgentLoop` + `ToolRegistry` + `DecisionTraceHook`），默认接入 `AntigravityCLIProvider`（`agy` / `-gy`，默认模型 `gemini-4-neon-high`），通过 `<nanobot_tool_calls>` 协议调度工具，并保留 `stream_local_decision_demo` 离线兜底引擎。
- **三大核心工具**：
  1. `weighted_decision_matrix(criteria, options)` → 返回 `normalized_criteria`, `ranking`, `winner`, `lead_margin`。
  2. `risk_roi_evaluator(option_name, expected_upside, resource_cost, risk_level, reversibility)` → 计算 `roi_index`, `recommended_confidence`, `posture`（`cautious` / `decisive` / `phased`）。
  3. `save_decision_record(title, category, recommended_option, confidence, verdict)` → 生成 `dec_<hex8>` 并暂存至 `result_sink` 由 `app.py` 写入 SQLite WAL (`workspace/decision.db`)。
- **4 层 `decision_chain` DAG**（`build_decision_chain()`）：
  - Tier 1：`understand`（问题与约束）
  - Tier 2：`branch_0 .. branch_k`（互斥候选方案，含 `score`, `selected`, `breakdown`, `delta_from_winner`）
  - Tier 3：`risk_roi`（风险与 ROI 评估）
  - Tier 4：`outcome`（最终裁决、`action_plan` 与 `trace`）

### 3.2 平台数据如何喂入 `weighted_decision_matrix` 与 `risk_roi_evaluator`

当用户在生命周期平台触发一次重要决策（例如 Stage Gate 评审、技术选型、关键路径 Red Zone 救火、或者“是否开启新副业/项目”）时，后端构建一个精简的 **`DecisionContextPacket`（上限 2,500 tokens）** 传入 `stream_decision_agent()`：

```json
{
  "project_id": "proj_01",
  "current_stage": 3,
  "user_prior_hypothesis": "优先自研完整后端，预计两周搞定",
  "telemetry": {
    "kss_recent_avg": 5.8,
    "effective_daily_peak_blocks": 2,
    "active_wip_count": 2,
    "rcf_multiplier": 1.38,
    "cpm_critical_path_hours": 64.0,
    "project_buffer_zone": "YELLOW",
    "buffer_consumed_pct": 42.0,
    "chain_progress_pct": 25.0,
    "energy_bottleneck_nodes": ["ms_auth_oauth", "ms_dag_canvas"]
  },
  "rag_evidence": [
    {
      "citation": "[doc_stage2_scope:c04#L18-L24]",
      "doc_type": "stage_doc",
      "stage": 2,
      "excerpt": "硬约束：每周仅余 10 小时业余峰值精力，不可影响主业现金流。"
    },
    {
      "citation": "[qa_20261210_02:c01#L1-L6]",
      "doc_type": "archived_qa",
      "stage": 2,
      "excerpt": "Mentor 质疑：若无预售验证直接重度开发，将重演去年 3 个月弃坑。"
    }
  ]
}
```

#### 数据映射协议（Data-to-Tool Mapping）：
1. **注入 `weighted_decision_matrix`**：
   - 系统提示词要求 `agy`（`gemini-4-neon-high`）采用 **Swing Weighting（摇摆赋权）** 生成 4–5 项准则，且必须包含平台强制精力维度（如 `"精力与时间可行性"` / `"Energy & Schedule Feasibility"`）。
   - **遥测约束打分**：若 `effective_daily_peak_blocks <= 1` 或 `active_wip_count >= 2` 或某方案直接扩大关键路径工期超出 RCF 预算，Agent 不得在该维度给出虚高评分（超过 6.0 分必须引用明确删减依据）。
   - **非补偿性否决门（Non-Compensatory Veto Post-Check）**：`WeightedDecisionMatrixTool` 执行后，融合层检查最高分方案是否在任意“安全底线维度（Energy / Principal Safety / Reversibility）”得分 `< 3.5`；若触发，则标记 `vetoed_by_floor = true`，强制将 `phased / 70-30 试水方案` 推举为备选第一或降级为 `cautious`。
2. **注入 `risk_roi_evaluator`**：
   - `expected_upside` (1–10)：结合 Stage 1–2 真实验证证据强度（若只有口头夸奖无 Mom Test 行为证据，上限锁定 `<= 6.5`）。
   - `resource_cost` (1–10)：由 CPM 关键路径总工时 × `rcf_multiplier` ÷ 当前剩余精力块预算 自动归一化推导（如超过可用预算 1.5 倍则 `resource_cost >= 8.0`）。
   - `risk_level` (1–10)：基础执行不确定性 + Fever Chart 红/黄区惩罚（Yellow +1.0, Red +2.5）+ 高 PERT 方差节点惩罚。
   - `reversibility` (1–10)：由 Bezos Type 1/2 检测决定（不可逆资金锁定、辞职、长期合同等 `<= 4.0`；7 天轻量 MVP 或可撤回配置 `>= 7.5`）。
3. **归档至 `save_decision_record` 与 `decisions` 表**：
   - 除原有 `title`, `category`, `recommended_option`, `confidence`, `verdict` 外，扩展落库 `project_id`, `stage`, `door_type`, `energy_kss_snapshot`, `pre_mortem_causes`, `stop_loss_gates`, `rag_citations`, `review_due_at`，同时自动写入 RAG 索引，实现“历史决策即未来证据”。

### 3.3 双层 DAG 融合视图：4 层 Decision-Chain + CPM 关键路径图

平台采用 **Sugiyama 分层布局** 与 **Amber Case 平静技术（Calm Tech）渐进式披露** 原则，统一渲染或切换两种联动视图：

```text
[Tier 1: Understand & Telemetry]
   问题拆解 + 精力基线 (Peak=2块/天) + RCF=1.38x + RAG 引用 [doc_stage2_scope:c04]
         │
         ├─── (74.2) ──> [Tier 2: branch_0] 方案A: 完整全栈重构 (VETO: 精力负荷超限)
         ├─── (89.4 ★) ─> [Tier 2: branch_1] 方案B: 复用现成内核 + 14天MVP试点 [Selected]
         └─── (78.1) ──> [Tier 2: branch_2] 方案C: 暂缓 Hold，先清现有 WIP
                               │
                               ▼ (已选)
[Tier 3: Risk, ROI & Type 1/2 Gate]
   ROI=86.5 | 可逆度=8.8 (Type 2) | 止损线: 14天内<5个有效反馈即Pivot | Pre-Mortem已附
                               │
                               ▼ (87%)
[Tier 4: Outcome & CPM Critical Chain Link]
   生成 action_plan ──▶ 一键落地为 Project Milestone DAG 节点
       ├── [M1: 接口契约] (ES=0, EF=4, TF=0 ★Critical)
       ├── [M2: 矩阵融合] (ES=4, EF=10, TF=0 ★Critical, ⚡Energy Bottleneck)
       │        └── [Feeding Buffer: 2.2h] ◀── [M2b: UI文案] (TF=5.5h)
       └── [Project Buffer: 3.6h | Fever Chart: 🟢 Green]
```

**Calm Tech 视觉规范**：
- 默认画布仅高亮主选决策路径与关键路径主脊（`TF == 0`），非关键节点以低饱和灰阶呈现；
- 精力超载节点仅显示一枚紧凑闪电徽章（`⚡`），缓冲健康度用顶部单一状态胶囊（`🟢/🟡/🔴`）表达，绝不在画布堆叠长串公式；点击节点后在右侧抽屉按需展示 `ES/EF/LS/LF`、`PERT (O,M,P)` 与完整引用片段。

---

## 4. 循证风险预警与决策门控规则（可编码规则引擎）

下表定义的所有规则均已结构化，可直接由 Python 后端规则引擎在工具调用前后确定性评估（不依赖 LLM 自由发挥）：

| 规则 ID | 触发条件（确定性表达式） | 认知偏差 / 理论依据 | 强制系统动作（Gate Action & UI Warning） |
|---|---|---|---|
| `RULE_TYPE1_ONEWAY_DOOR` | `reversibility <= 4.0`（无论 `risk_level` 高低） | Bezos Type 1 不可逆单向门（Round 28） | 强制标记 `door_type = "TYPE_1_IRREVERSIBLE"`；**禁止**输出 `decisive` 姿态；必须弹出 `user_prior_hypothesis` + 3 条 **Pre-Mortem 死因** 后才可推进；建议先拆出 Type 2 小步探针。 |
| `RULE_COMPENSATORY_VETO` | `winner_score >= 75` 但任一核心安全维度（`Energy` / `Safety` / `Reversibility`）得分 `< 3.5` | MCDA WSM 补偿性陷阱（Round 27） | 标记 `vetoed_by_floor = true`，在 Tier 2 节点展示红色底线告警，自动将“带保护的折中/分阶段方案”提升为首选建议。 |
| `RULE_FEVER_RED_ZONE` | `buffer_consumed_pct > 55 + 0.45 * chain_progress_pct` | Goldratt CCPM Fever Chart 红区（Round 24） | 触发 **Red Zone 止血门**：冻结新建分支里程碑，自动调用 `decision_agent.py` 评估“砍范围（Descope）vs 延期（Reschedule）vs 挂起（Hold）”。 |
| `RULE_ENERGY_OVERLOAD` | `kss_score >= 7` 或滚动 7 天 `required_peak_blocks > effective_capacity` | Kleitman BRAC 超日节律 & 认知过载（Round 25） | 标记 `energy_bottleneck = true`；阻止新建高脑力节点排期，向用户建议将低脑力事务批处理并安排 20 分钟恢复/睡眠补偿。 |
| `RULE_WIP_CONGESTION` | `active_doing_projects > 2` 或高脑力并发 `> 1` | Little 定律与 Weinberg 切换损耗（Round 34） | 触发 `WIP_LIMIT_EXCEEDED` 警告；进入新项目 Stage 4 前强制要求先在现有项目中执行 `HOLD` 或 `COMPLETE`。 |
| `RULE_PLANNING_FALLACY` | 任务满足 `P == M` 或 `estimated_hours < rcf_multiplier * historical_median * 0.7` | Kahneman 规划谬误 & Flyvbjerg RCF（Round 23） | 弹出参考类预测校准提示，自动给出按 `rcf_multiplier` 放大后的工期预览供一键采纳。 |
| `RULE_SUNK_COST_TRAP` | 某阶段连续 `>= 2` 次缓冲红区或连续 `>= 2` 个验证里程碑失败，用户仍选择 `追加投入` | 沉没成本偏误 & Cooper Kill Gate（Round 29, 32） | 强制触发 **“零基础重估测试”**：*“如果今天你还没有投入这 X 小时，你还会用剩下的精力重开这个方案吗？”* 并要求填写可量化的最终 **Stop-Loss Kill Date**。 |
| `RULE_VANITY_VALIDATION` | Stage 1/5 提交的证据文本中仅包含赞美/浏览量/AI 好评，无行为或付费/实测指标 | Mom Test & 虚荣指标防护（Round 33, 35） | 拦截 Stage Gate 过关（`RECYCLE`），提示补充“过去具体行为或可操作留存/实测数据”。 |
| `RULE_BARBELL_STOP_LOSS` | `posture == "phased"` 或 `"cautious"` 但 `stop_loss_gates` 为空 | Taleb 杠铃策略下行封顶（Round 31） | 自动补全或强制用户确认至少 1 条硬止损规则（含时间盒 `timebox_days`、精力上限 `max_peak_blocks` 与退出指标）。 |

### 4.1 后端规则评估器参考契约（Python 伪接口）
```python
def evaluate_decision_gates(
    matrix_res: dict,
    roi_res: dict,
    telemetry: dict,
    stage: int,
) -> dict:
    flags: list[dict] = []
    rev = float(roi_res.get("metrics", {}).get("reversibility", 7.0))
    risk = float(roi_res.get("metrics", {}).get("risk_level", 5.0))

    # 1. Bezos Type 1 Irreversibility Gate (fixes decision_agent.py blindspot when risk < 7.5)
    door_type = "TYPE_1_IRREVERSIBLE" if rev <= 4.0 else "TYPE_2_REVERSIBLE"
    if door_type == "TYPE_1_IRREVERSIBLE":
        flags.append({
            "rule_id": "RULE_TYPE1_ONEWAY_DOOR",
            "severity": "BLOCKING",
            "requires_premortem": True,
            "requires_prior_hypothesis": True,
            "forced_posture": "cautious" if risk >= 6.0 else "phased",
        })

    # 2. Fever Chart Red Zone Gate
    p = float(telemetry.get("chain_progress_pct", 0.0)) / 100.0
    b = float(telemetry.get("buffer_consumed_pct", 0.0)) / 100.0
    if b > (0.55 + 0.45 * p):
        flags.append({"rule_id": "RULE_FEVER_RED_ZONE", "severity": "HIGH"})

    # 3. Energy & WIP Gate
    if telemetry.get("kss_recent_avg", 4.0) >= 7.0 or telemetry.get("energy_bottleneck_nodes"):
        flags.append({"rule_id": "RULE_ENERGY_OVERLOAD", "severity": "HIGH"})
    if int(telemetry.get("active_wip_count", 1)) > 2:
        flags.append({"rule_id": "RULE_WIP_CONGESTION", "severity": "WARNING"})

    return {"door_type": door_type, "flags": flags}
```
