# 迭代研究总账：Rounds 22–42（Research & Theory Lead B）

> **范围说明**：本总账记录个人人生项目与精力管理平台（`d:\dev\personal`）在 **Round 22 至 Round 42** 共 21 轮的真实联网检索、新知引入、二次论证/反驳审查（Secondary Verification & Critique）以及跨团队影响（Theory → Practice Web/UI/RAG/Decision/AGY → Review 质量门禁）。
> **代码对齐基线**：所有工程落地均与参考仓库 `decision`（`decision_agent.py`、`db.py`、`antigravity_provider.py`、`workspace/SOUL.md`）中的 `weighted_decision_matrix`、`risk_roi_evaluator`、`save_decision_record`、4 层 `decision_chain` DAG 及 `agy` / `gemini-4-neon-high` 协议对齐。

---

## 主题集群 A：关键路径法（CPM）、PERT、约束理论关键链（CCPM）与精力瓶颈调度（Rounds 22–26）

### Round 22：关键路径法（CPM）四维时标、总浮动/自由浮动与个人知识工作 DAG 边界
- **Live Web Query**：`"Critical Path Method" "total float" "free float" forward pass backward pass PERT formula variance`
- **Source URL(s)**：
  - [asana.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQG07iqg5iGRsiK2vFvLUOQSfze9cZaLucLjaGZ2W2eiiaF9Dw98Y6RnocSsQySxuKsax0AO1PikfylXZAUZEuSyFWbG4TPic_blPHA6dYcYPdKSX2v1tAm5Kdg3Afn8TfVf_cz0wQM=)
  - [praxisframework.org](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQE9yPl4PhICzve9UfspQzYp90jQhcvpxfV2L2CmZo1knBIftgvDL6yIabDWFZjy8Z7CuldQTE18VBoqbgWVE49IKDa1vXqs4KZD4M7ta2ZXeJoc3N97Mheb8jy_3MFqDiYm9aGSAYk644amgfThfWCsUeZGXaPy_A==)
  - [wrike.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHJOE2jtOJK48d-AaBnkXOt9j3PjyvZdHwaKE9pJmtSCFCsUkRDX9tDxTyrfX345GCic0GeECoCGPpb4msc95I2jjJXCHGlujBnxEJjpyX8QeQll8agpZaG7mXc-VnKSzvPDIVcdmYYRYvWBEplJg==)
  - [projektron.de](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFDaXo9xMc8W_CFX6l-W1-lCXC1Y8yaRGTXcwSHj5LqMH2lYubScbQ8YNVl7XkkrJAqZ1TzFbRvkB5t4DkJY2Qz9ohC4RKozsX-lxgO3PXRabjW5MHTUetX2Kz4sOnHdNb1wbMxVDi9NdOvF6EV20yTaaLzBmk5Gg==)
- **New Knowledge Introduced**：
  - CPM 通过前推（Forward Pass：$EF = ES + D$，$ES = \max(EF_{\text{pred}})$）和后推（Backward Pass：$LS = LF - D$，$LF = \min(LS_{\text{succ}})$）计算每个节点的四个核心时间参数。
  - **Total Float ($TF = LS - ES = LF - EF$)** 决定任务延迟是否会推迟整个项目完工期；**Free Float ($FF = \min(ES_{\text{succ}}) - EF$)** 决定延迟是否影响直接后继任务的最早开始。
  - $TF = 0$（或 $\le 0$）的依赖链构成 **Critical Path（关键路径）**，是项目最短工期的决定性脊柱。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：传统工业 CPM 假设“不同并行分支拥有独立的人力资源池”，因此两项无逻辑依赖的任务可以同时开工。但在**个人人生项目**中，执行者始终是同一个人（单一认知资源约束），两条并行的“高脑力分支”即使没有逻辑先后依赖，也会在精力与注意力维度发生**隐性资源冲突**。
  - **修正结论**：不能直接照搬确定性无资源约束 CPM；必须先做拓扑排序和静态关键路径计算（标出逻辑 $TF=0$ 主链），再叠加个人精力并发上限（WIP=1~2）重算“资源约束关键链（Critical Chain）”，同时禁止把自由浮动误当成可随意挥霍的闲暇时间。
- **Cross-Team Impact**：
  - **Theory → Practice**：后端 Milestone DAG 引擎需同时存储 `es`, `ef`, `ls`, `lf`, `total_float`, `free_float`, `is_critical_path` 字段，并在循环依赖校验（Kahn 拓扑排序）失败时拒绝保存无效图。
  - **Practice → Review**：QA 门禁需包含对菱形依赖图（Diamond DAG）与多终点收敛图的前后推单测，验证关键路径判定与负浮动（超期告警）逻辑。

---

### Round 23：PERT 三点估算、Beta 分布方差叠加与参考类预测（RCF）抗规划谬误
- **Live Web Query**：`"Reference class forecasting" "planning fallacy" Kahneman Tversky Bent Flyvbjerg estimation bias` 及 PERT 公式检索
- **Source URL(s)**：
  - [shrilearning.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEkeH6nMoB29bFRnYDEW_vJQGSssTm7UaLzgYe5Isy3z9sX4zzWNeP6odpdM5SnM6E_A3jBKTNNETjmER7C5gZxRy13b8mGuMv20jfPLWJhar-ladv9iHwB-o-dqkPnTe0DIfHirt6liA==)
  - [wikipedia.org (Planning fallacy)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFJsACi_ZN41FUxRpqMJ3ENKkfRn5lQ1vv59ctgdyJtzBInY68Gxx0rCCMRdEqPJlsr9gOsko7po9Azuwls2Os-xifmApfeeyvI4jllBpGzNF-kj0-mPMKT5cJfoyyV1P5TWkTm)
  - [pmi.org (RCF)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHM-cllpMvW6tXOlxGev--s5RWXt7gPtD-C8WU7O9YPSpCFUcWKUthRcToXkDOmIWuRGJhCBJs-UURROdMkUdWwKeDsjQkk6KtDPt7hLhcbCJPClunzVvUOMxiGDc66jsaXjSObWd1ESj5dhTiYR4sEx7u4EokvyQ0YSijL05fEsYTJ-o5e-1tw2i9XpxqlP18_sIu0)
  - [thelaunchpadincubator.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHDCiz_PibnUccFhE_tDgzQF9t2f9b5pIZmB0OTQ-Lm3ibBQOC_1NlTRcvMOPLVihSjugdOKBZJyDpOyBAlemfOrkjb9mTqzUN5W5HQkIoy6gYvtOM-yhIM_revER7X_wDzLgLomDjTovq9AmoE)
- **New Knowledge Introduced**：
  - PERT 通过三点估算 $(O, M, P)$ 计算期望工期 $t_e = \frac{O + 4M + P}{6}$ 与单任务方差 $\sigma^2 = \left(\frac{P - O}{6}\right)^2$；整条关键路径的总标准差为 $\sigma_{\text{cp}} = \sqrt{\sum_{i \in CP} \sigma_i^2}$（方差可加，标准差不可直接相加）。
  - Kahneman & Tversky 指出人类在规划时天然采用 **Inside View（内部视角）** 导致**规划谬误（Planning Fallacy）**；Bent Flyvbjerg 提出 **Reference Class Forecasting（参考类预测，RCF）**，要求用历史同类已完成项目的实际分布（Outside View）校准 $O/M/P$。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：如果用户自己填的 $O/M/P$ 全部来自拍脑袋的 Inside View，那么即便套用 PERT 公式，算出的 $t_e$ 依然系统性低估工期（垃圾进、垃圾出）；此外个人项目往往缺少成百上千个历史项目样本，无法做严格的 Flyvbjerg 大样本统计。
  - **修正结论**：平台应引入**个人历史校准因子（Personal Calibration Multiplier, $\alpha_{\text{rcf}}$）**——从用户历史已完成 Milestone 的 `actual_hours / estimated_hours` 比值动态计算基准膨胀系数（冷启动默认 $\alpha_{\text{rcf}} = 1.35$，随真实完成记录收敛），并在 UI 中提示“你过去 5 个同阶段任务平均超时 X%，建议按 RCF 校准悲观值 $P$”。
- **Cross-Team Impact**：
  - **Theory → Practice**：任务表单支持可选 `(O, M, P)` 三点输入，后端自动计算 $t_e$、$\sigma^2$ 及 RCF 校准建议，并将高方差节点（$\sigma > 0.35 t_e$）自动标为风险信号注入 `decision_agent.py` 上下文。
  - **Practice → Review**：审核高不确定性里程碑时，若 $P = M$（零悲观余量），Gate 自动触发 `planning_fallacy_warning`。

---

### Round 24：Goldratt 约束理论关键链（CCPM）、缓冲区大小对比（50% 法则 vs Newbold RSEM）与发烧图
- **Live Web Query**：`Goldratt "Critical Chain" project buffer feeding buffer "Student Syndrome" "fever chart"` 与 `"Critical Chain" personal productivity buffer sizing 50% vs root square error Newbold`
- **Source URL(s)**：
  - [pmi.org (CCPM)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQH3b14nSMaxVurHL39m0ihQZg-OFBrIEbxjPzMEB8Lh-os_T6WqiiYxcFUoF8U23GIBhAwqGxEmfA_huRYMwoCXEso91s0dzad20VB8Pu1G4vQQsGDK25BuAqZ3oEgNKjchddIHnDYWKH1B-KX3tN3noxWCWYEk2x2r-wSLAXrfFvYcMoC5qIr1GrxXbqzRwA==)
  - [smartsheet.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGzDEJ-BDtBW_4ElArm_LMuZtYGwjyNMcfBHFmRQcUOIIysL2m2KY0vCUV8V_LrodgdijNn5ElSQVi1m1sbBMa-6S4ScSRxbtEzfnRHogNJlMvCn9TfoTjkQd5j_r0BB_NWMwyaxjSIyH8qomjOIQ==)
  - [a-dato.com (RSEM)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFQjbe8uMBZxDJqQ_4VgXOs3iymCM91Id7GevQcoAuz-jG508sWgtapLEHNUlRILUwHR1ITaXMu8vmQiJ-Vs553P9eFb2Nv0H_HFlSaNVcdSqOlk0WHzfZy5kufIkOGvzoj)
  - [researchgate.net (Newbold)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFFqmFofxTTi4dITzkJrRev9p1Q2dGo51K150_CMcRiRuNDqPqBelsRGh0CPUBSU3OQ81lDCwLP2KY3kV9UqXYW-8qI5s5cAbHN9yVIU_xjjCBLbuZs2_niDeSX6bRqosL5O-aIKNSjfLfplOjlNq6sJyci94DOUxlPL76v2hKVCVDh8Cx-YGmdJkn_diLySvWFtCXCLR1JPl-z6uOCRYnbYnTh7XzG49qjtqy0H9oafmt5njU=)
- **New Knowledge Introduced**：
  - Goldratt 指出传统节点安全垫会被**学生综合征（Student Syndrome）**、**帕金森定律（Parkinson's Law）**和**多任务切换**吞噬。CCPM 将各任务拆解为 50% 概率的激进工期（$t_{50}$），把抽出的安全时间集中为关键链末端的 **Project Buffer（项目缓冲）** 和非关键支链汇入点的 **Feeding Buffer（接驳缓冲）**。
  - 缓冲尺寸方面，Goldratt 的线性 **50% 剪切粘贴法（Cut-and-Paste）** 在长链上会导致缓冲区虚胖；Robert Newbold 提出的 **Root Square Error Method（RSEM，$B = \sqrt{\sum S_i^2}$，其中 $S_i = t_{\text{safe},i} - t_{50,i}$）** 更符合中心极限定理与个人多小步任务场景。
  - 执行监控采用 **Fever Chart（发烧图）**：横轴为关键链完成率（%），纵轴为项目缓冲消耗率（%），划分为绿/黄/红三区以决定是否干预。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：在软件或创意型个人项目中，部分任务存在**强正相关尾部风险**（如依赖外部 API 审批或身体突发病痛），此时任务误差并非独立随机变量，纯 RSEM 可能导致缓冲偏小；而把单个任务砍成“激进 50% 工期”如果缺乏心理契约说明，反而会引发个人用户的焦虑和挫败感。
  - **修正结论**：采用 **混合缓冲策略**——对于普通独立任务采用 Newbold RSEM 计算缓冲，同时为外部强阻塞或高不确定性节点（`risk_level >= 7`）保留线性保护系数，设最小下限 $\max(\text{RSEM}, 0.25 \sum S_i)$；在 UI 中明确向用户传达“单任务超时不等于失败，只要 Fever Chart 处于绿/黄区即正常”。
- **Cross-Team Impact**：
  - **Theory → Practice**：实现 `compute_ccpm_buffers()`（输出 Project Buffer、Feeding Buffers 与 Fever Chart 坐标 `(chain_progress_pct, buffer_consumed_pct, zone)`），并将 Red Zone 直接作为高优风险事件传给 `risk_roi_evaluator`。
  - **Practice → Review**：审核 Fever Chart 阈值斜率设计，防止早期 10% 进度消耗 25% 缓冲时误报或漏报。

---

### Round 25：个人精力瓶颈叠加：Kleitman 90 分钟超日节律（BRAC）、时型（Chronotype）与主观疲劳遥测
- **Live Web Query**：`ultradian rhythm 90 minutes "BRAC" Kleitman cognitive performance energy management chronotype` 及 `cognitive fatigue self-report "Karolinska Sleepiness Scale" OR "NASA-TLX" energy telemetry productivity`
- **Source URL(s)**：
  - [neurosity.co](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHTZKr77kBMJi1-S0vKYJCXu9SmdDgkAXedh_XNkAspjnUOU60UNvnSIqy9n7pRj_hRlfQWjseX9v6PpseWEnun_CekQwetNDu5rQ06AtdqXmLtszfNiMgKGRJ72N0XUSShF9Z4tgR9WtBE5AqDk40iFrwaU94l6cQES6I=)
  - [grasp.study](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHCFDdc_PKWRUVrHJd4mdHWAmC1Y3Y55WO-5gDVINYGPji2oplfxr5wmzJy-X6H5i-Zk8HwIY7Re7Cfk8h62aZEQgvy3bIWROPeh1vvIDPyHb7yqI_9mFbzhPYd39SLWn5xoWgzGBHsbHGDA6Csn1_pMeGw--mVxawd7hnH5tCL2Gbc38xCSOAP5T4wjxcGHF5j_o3QxAGaqLCBPIP0ObLuSDE-Z8aoQJ1DRScjvpfGKTYWTiaCUd8-wOqshqyUfpHkksiY2NAmG0UXRfa6vBNtAw==)
  - [upenn.edu (KSS)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQG6QnUQKOtWwR6Ffu48KQ1jY2LSIu9V4h16Oy0uEZex-0kLJYQXKOolI-5wzyOD_OE9yjK0Cumy0SizcaVuVQhIWnKntUpUIxlC-B187GmrtKIO5LtclQ9L9HInqCd-wvfHH_jmNG-8tMuKdjLyg5u4ysYgJ3Q6AjvYJsP0mu2B2FoU1T0UqGyDmQyTUCUYwetZq0TBLRAID5inwuWTuuqOrieP_wW51zE=)
  - [nasa.gov (NASA-TLX)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGUSHoyVd8OxkR17K8T9Bj3w4tUpuoy-hcYbG90Bt9yr2G4XKpobUp-cEXeW1dMAnHEiZkBcLNkKACKqdbjrdnAfCwldSG0hm31FoXysRy0C0iI67GLZ_kF-yjMv-jRKYnA-LgiuXQo1kwPGldnwJalhoFGb-Zc7w147OW6GmAmHLSpTdjkLmI=)
- **New Knowledge Introduced**：
  - Nathaniel Kleitman 提出的 **BRAC（基本休息-活动周期，Basic Rest-Activity Cycle）** 表明清醒状态存在约 **90 分钟**的超日节律（60–80 分钟峰值专注 + 15–20 分钟恢复低谷），与个体昼夜时型（Chronotype：晨型/夜型/中间型）叠加决定高认知产出窗口。
  - **KSS（Karolinska Sleepiness Scale, 1–9 分）** 适合低摩擦捕获当下清醒度/困倦度；**NASA-TLX** 捕捉任务的结构性认知负荷（Mental Demand, Effort, Frustration 等）。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：强制用户每次执行任务都填写完整 6 维度 NASA-TLX 会制造严重交互摩擦，违背平静技术原则；而完全依赖穿戴设备（HRV/EEG）又会提高使用门槛并带来隐私风险。
  - **修正结论**：采用**轻量级精力遥测（2-Click Energy Check-in）**：每日/每会话仅采集 1–5 能量档位（反向映射 KSS）+ 时型波段匹配，仅在 Milestone 完成或中断时可选记录 1 项主负荷标签（脑力/情绪摩擦）。在关键路径上，**所有高认知负荷节点（`cognitive_load = high`）必须锚定在用户每日有限的 Peak Ultradian Blocks（如每日最多 2–3 个 90 分钟块）内**；若连续关键路径节点超出可用精力块预算，即使工时看似够，也判定为**精力瓶颈（Energy Bottleneck）**。
- **Cross-Team Impact**：
  - **Theory → Practice**：在关键路径调度器中把“日均可用 Peak 精力块”作为硬容量约束，生成 `energy_bottleneck_nodes` 列表；在 `decision_agent.py` 中将其折算为 `resource_cost` 提升项。
  - **Practice → Review**：验证精力低谷期（Trough / KSS >= 7）时 UI 是否正确降级推荐低摩擦事务，而不是硬推关键路径难题。

---

### Round 26：Sugiyama 分层 DAG 布局与 Amber Case 平静技术（Calm Technology）信噪比设计
- **Live Web Query**：`"Calm Technology" Amber Case principles attention signal to noise interface design` 及 `"Sugiyama" layered graph layout DAG critical path visualization topological sort`
- **Source URL(s)**：
  - [calmtech.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHqxIjZV0c82YfE0RvPiXcO1F5GUPF4Mn9xPZd7oVbxBRGW2SyoAwjqz1Q4yJoyYhS-fYOI_MS2vl2J4BBkgzM-wwhXCNvPopxlIRI=)
  - [caseorganic.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHcrkpmlX7uyTETrurxEKJEsoBXQ-xIFev9YVL6gdjPGOfx3rO3qgOR8ON7QMr4jbHtrARiWTeEPOndQlcZ2LDg4BA0gsLWEzLp9DK-tk1s08iol028QGpJg68kFTTNxswV5dyMV4zwRAt7k6pX4mQ4j-504g==)
  - [yworks.com (Sugiyama)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQH1lNjYr0_9c5b_gmqNhUl8YVcDkUDyzy7YXh_ba06boiGKpEuoDeLc8bOLmnE_hor70fk_AOP-leW7LFRUlxcjCG0DO5wceat_Huu8597s4VIk6bJk5iBoC2bzDv3YujsRcBlILiXG)
  - [github.com (Sugiyama/ELK/Dagre)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEYgC0YUYXpzyiSTJ4YuW3GydVznyKwPF_U8pVxbNPRhKEO3iJyvxmqz_VRRBm-bdI1QKyutt57iMH_EiLzL-vxjg4bHCol5tRk8OuhGGTMNKbaburq1fPWS_Qg4LjAT5EO3CpYUJPJgTo5)
- **New Knowledge Introduced**：
  - Amber Case 平静技术核心原则：技术应要求最少注意力、善用外围感知（Periphery）、仅在必要时进入中心视野、并在断网/降级时保持可用（恰如 `decision` 仓库内置 Local Demo Engine 回退机制）。
  - Sugiyama 分层布局通过去环、层级分配（最长路径定层天然对齐关键路径主轴）、交叉最小化和坐标分配，将 DAG 清晰呈现为从左到右或自上而下的层级流。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：如果把所有节点的 ES/EF/LS/LF、总浮动、PERT 方差、精力块消耗、ROI 指标一股脑全画在 DAG 节点卡片上，会立即变成高噪灾难，直接破坏注意力并引发认知过载。
  - **修正结论**：采用**渐进式披露（Progressive Disclosure）+ 主脊高亮**：默认画布仅以冷静线条展示拓扑层级与一条高亮的关键路径/选中决策路径（$TF=0$ 或 `selected=true`），外围用细微色点表示精力匹配度或缓冲健康度（绿/黄/红）；ES/EF/LS/LF、PERT 区间与证据详情仅在点击单节点展开侧栏时显示。
- **Cross-Team Impact**：
  - **Theory → Practice**：升级 `decision` 现有 `static/js/chain.js` 的 4 层 `decision_chain` 渲染器，复用其分层思路增加可切换的 **CPM + Energy Dependency View**，遵循 Calm Tech 信噪比约束。
  - **Practice → Review**：UI 走查增加“首屏信息密度”与“红点/告警克制度”检查项，确保非红区不弹窗打断用户心流。

---

## 主题集群 B：多准则决策分析（MCDA）、可逆/不可逆决策与 Decision 引擎深度融合（Rounds 27–31）

### Round 27：MCDA 加权和模型（WSM）补偿性陷阱 vs 摇摆权重（Swing Weighting）与 AHP 排序反转
- **Live Web Query**：`"weighted sum model" "compensatory" MCDA "swing weighting" vs "AHP" rank reversal`
- **Source URL(s)**：
  - [1000minds.com (WSM/AHP)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEbQYr_rjHUbAVcQP6st2RsCH7asDWGQs18nThquPogn70dH0Uqamt-E_pan6ppT9YEqcOBpIG8zk2jYuPBgRaBgjtqI-L4h1Z5dO9awNke7LWVgI5SA4xPsiwscZPYfkVqDdfzVOqHxUJP4JTIPit2)
  - [service.gov.uk (Swing Weighting)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQE1WVObZAM9vnvZM1owOW_gLrNWfsV8PheFIxbUv3bU0Uk4uPokTpCA7OfQUKrTxfpLub2kmPCN68-1OJmwxAAXXXgir4t14_AaeBJKLz9_-64ec5aEIhrx2wZGrUVopqxlOLPSitI59Eizpjmd0Hy1ymkX_PlyY-HjGEZnQVrxujTiXYoTCLxSfM0UArsnJMi_rWT-R23p3DnTyNgzrGG_kLOZStik7K_k7QYSk181AoDmcw==)
  - [arxiv.org (Rank Reversal)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGZFQW9L2tMUxlLUUNfovbgFyDt1ht5lKahbRHMA7EsZ8h6dVod8yp6e3Qtxb9_n2x9oqBo5ob64TpfAPet6j-cmgSjIES7WXi0L6sEi5dMit6WWGIWc-dL)
  - [infoharvest.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEaEeza9ml27YSJpzFxAbkVQmn228xn4JM3dbp8jzNs3wi5Eim39Myer0YlCqSH16I7_RMmzyqJGa1RL2el8y7YBTpJakQamP3hormWhAGsaifWuPBwRfab4kBxEzbMAKw-6jQgNqMLN7nWezkdsXs=)
- **New Knowledge Introduced**：
  - `decision_agent.py` 中 `WeightedDecisionMatrixTool` 本质是固定 0–10 尺度、权重归一化的 **Weighted Sum Model (WSM)**，优势是避免 AHP 两两比较矩阵在增减候选项时出现的 **Rank Reversal（排序反转）** 悖论。
  - 但 WSM 是严格**补偿性（Compensatory）**模型：若某方案在“精力/现金安全底线”得 1 分，却在“潜在收益”得 10 分，仍可能靠总分胜出（致命短板被高分掩盖）。
  - **Swing Weighting（摇摆赋权）** 强调权重应取决于各备选方案在当前区间内的实际摆动幅度，而非抽象口号。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：完全抛弃 WSM 改用复杂 AHP 会让普通个人用户陷入无穷两两比较（$N(N-1)/2$ 次打分），且容易触发排序反转；但保留纯补偿性 WSM 又会在“精力崩盘/资金断裂”维度产生致命盲区。
  - **修正结论**：保留 `WeightedDecisionMatrixTool` 的 WSM 数学核心以确保稳定性与防排序反转，但在调用前加入**非补偿性硬约束门（Non-Compensatory Hard Floors / Veto Criteria）**——如 `energy_feasibility < 3.0` 或 `downside_survival < 3.0` 时，即便总分第一也强制标记 `vetoed_by_floor = true`，禁止直接作为最优选项胜出，必须降级为拆解试水方案。
- **Cross-Team Impact**：
  - **Theory → Practice**：在决策融合层增强 `weighted_decision_matrix` 前置上下文与后置否决校验，同时通过系统提示引导 `agy` 按 Swing Weighting 逻辑动态分配准则权重。
  - **Practice → Review**：新增测试用例验证“高分但违反安全底线的选项”不得作为无条件推荐获胜。

---

### Round 28：Bezos Type 1 / Type 2 可逆性分类与遗憾最小化框架（RMF）
- **Live Web Query**：`Jeff Bezos "Type 1" "Type 2" reversible irreversible decisions "Regret Minimization Framework"`
- **Source URL(s)**：
  - [ashikuzzaman.com (2015 Shareholder Letter)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHH1PR-jc9HadYysEDVzxsdJap9Wqn4z2v7y_mhkGB57lJUOAJg_VWkEfY8XnWyp7yv5T5-7Q13vF9x-Dc9eWBba-B1GWAfb0KW33Fh7fj6tdQy136aMCdm7yN72Nw6zFLPLAbHg3qIvddcW2ooyyAGeTTxXxYCcnLFsHPAiP8rtOZ7nbWbBc6j6YwcdElfKIp9ViyxrrPJUG5YYj0qEyrn-2TI8a_3Bg==)
  - [medium.com (Regret Minimization)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGiQl5vu_-wwYCuZ--vta0EkFKP2Mj7UN5_GFEvAokcVMWKUTmYJqUeUW_ttsVxsXBv3w9LxzLjfDcq9-lQMkS1HfBjcc5QdLrSaeygheBpwin2VA6FBhz3ZxDuS8n-vTv1Kfc9n17OSqx8taHRSaLfvZoyvKC4XdxK9Utg8hYVc7nJ6aIEur3DIX6az68YGkrGVYElw7hilOB2nyMd)
  - [britannica.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFNHoeLiH56CABRFCS17UuvsLXUkI-O-G5fhZuaHSBcDs8ftZn1ooTd4Wh7agfeomU6N2ZugfI_I6vQcZc0VJqz4D0ARYkD2ySnMfhpCZAFySWvNdRovsH149-sVHVH92jjWTCc1U7n04NoBOu9wcbizQ==)
- **New Knowledge Introduced**：
  - Bezos 将决策划分为 **Type 1（单向门，不可逆或极高代价可逆）** 与 **Type 2（双向门，可低成本撤回）**。把 Type 1 的重型流程套在 Type 2 上会扼杀速度；把 Type 2 的草率态度套在 Type 1 上会导致灾难。
  - **Regret Minimization Framework（遗憾最小化）** 用于宏观 Type 1 人生十字路口（如辞职/转轨），将决策视点投射到 80 岁，对比“行动失败的遗憾”与“未曾尝试的遗憾”。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：检查 `decision_agent.py` 现有 `RiskRoiEvaluatorTool`（第 463 行），当前仅在 `risk >= 7.5 and rev <= 4` 时触发 `cautious` 姿态；如果一个决策高度不可逆（`reversibility <= 3.0`）但评估者乐观地把 `risk_level` 写成了 `6.0`，现有代码会放行并给出 `decisive` 或 `phased`，漏掉单向门风险！此外，滥用“遗憾最小化”容易被创业浪漫主义劫持，掩盖现金流与精力崩盘现实。
  - **修正结论**：升级风险门控规则——只要 `reversibility <= 4.0`（无论主观 `risk_level` 多低），即强制分类为 **Type 1 One-Way Door**，必须先拆解出可逆探针实验（Two-Way Door Probe）并强制执行 Pre-Mortem；遗憾最小化仅作为 Stage 1/2 战略方向辅助问题，不得跳过底线可行性校验。
- **Cross-Team Impact**：
  - **Theory → Practice**：在 `risk_roi_evaluator` 融合层扩展输出 `door_type`（`TYPE_1_IRREVERSIBLE` / `TYPE_2_REVERSIBLE`），并与 Stage-Gate 审批深度绑定。
  - **Practice → Review**：校验 `reversibility <= 4.0` 时绝不输出“直接全速推进（decisive）”。

---

### Round 29：Gary Klein 事前验尸（Pre-Mortem）、认知偏差（沉没成本/确认偏误）与结果偏误防护
- **Live Web Query**：`Gary Klein "pre-mortem" cognitive bias "sunk cost" "confirmation bias" decision gate` 及 `"decision journal" Farnam Street Shane Parrish decision audit hindsight bias outcome bias`
- **Source URL(s)**：
  - [gary-klein.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFnNUSmbpCCsJzz8TjrL544l7UeOOLouPm-7IjebpG3045S6IvcL548xPMaRUAwxFKfuyfNVHWmQ6sS9yJC1fzi85kur2IRT1m01m0_459yyMS3WbS3ZfMbdQ==)
  - [theuncertaintyproject.org](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQH4-QZgRIIRThMlEjJpkc6QQYBJlgYgm5nA7HY5y7b7hgZKwWxMTFN3FltaHmvmSq_pZFdiGNtxjhbHVZYsTg7-vX2N9u1yng_e7i6Gur5hPKSa5X-JGP3uWJRrPjm6zi0njnh9LLwcU3uhPA==)
  - [fs.blog (Decision Journal)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFWaMtmRttMF9LTiSQ6KwY6ABsGDUwNASBnQ3ClBCJHi1igjMTnPblHY7fvZ1sK6gk4fGh7zF37GRT5d41_kUup_oRYuzGm8t3rUywYoGZd2UL6bobPnM0=)
  - [laera.org (Outcome Bias)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHVmA3rREiyFlgEhYjD5LjipjREtd8-lTGV5qdKsDneMeyFERESxvPPd7Q6BI4UB7QD_FJybqQg3fpemJ_YLPZm76ih-0E8LXTWMc8Ax9HCgokykOupI9zpNOMWm-6Brr8lLLTz)
- **New Knowledge Introduced**：
  - Gary Klein 的 **Pre-Mortem（事前验尸）** 利用**前瞻性后见（Prospective Hindsight）**：假设项目在未来已彻底惨败，反向推导最可能的 3 个死因，从而打破确认偏误与盲目乐观。
  - Shane Parrish 的 **Decision Journal（决策日志）** 在结果未知前冻结记录当时的精力状态、假设、备选方案与概率预期，用于对抗事后复盘时的 **Hindsight Bias（后见之明）** 与 **Outcome Bias（结果偏误）**。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：如果系统在每次微小决定前都强制写长篇 Pre-Mortem 和 Decision Journal，会彻底耗尽用户精力，导致用户放弃记录。
  - **修正结论**：分级触发——仅在 **Stage 2/3/5 Gate** 或 **Type 1 不可逆决策 / `risk_level >= 6.5`** 时触发结构化 Pre-Mortem；Decision Journal 通过“快照自动捕获”（自动拉取当前阶段文档摘要、KSS 精力值、CPM 关键路径与 `decision_agent.py` 产出 JSON）实现零负担归档，用户只需填写 1–2 句核心假设与复盘日期。
- **Cross-Team Impact**：
  - **Theory → Practice**：在 `save_decision_record` 落库表 `decisions` 扩展 `pre_mortem_causes`, `energy_state_at_decision`, `review_due_at`, `kill_criteria` 字段；并在风险规则引擎中编码 **Sunk Cost Trap** 与 **Confirmation Bias** 自动检测器。
  - **Practice → Review**：复盘阶段必须隐藏“最终成败标签”先展示原始假设与过程评分，防结果偏误。

---

### Round 30：历史阶段文档、Q&A 档案、精力遥测与里程碑注入 `agy` / `nanobot` 的安全上下文协议
- **Live Web Query**：结合 `decision_agent.py` / `antigravity_provider.py` / `db.py` 代码实证审查 + RAG/Agent 上下文注入安全检索
- **Source URL(s)**：
  - [microsoft.com (GenAI Critical Thinking & Context Integration)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFQ9MyfnOPoG1E9d5EPvGD0Qr9esPHCgU7BNdcbExEdPpSundEorau1BIGZazimjCqdfW-XAPSqx0DHE7wsqcrqWg4tOygFuJa2zWsEPhj9EijKyBEESnfjdAcxvL6td0zyAjo8fD6Qd211Y0hv9FtKTJfY7Cnl4_GJ-Yb_OBZr_ZFdGTW2C-mWfjsc-ZJaxRuYNy-SkMA58RsS-C9aUa6ncXyiZctnCCUUWZm5ih6dAHUKJDaCQtOcSJPW9Oe28VuJyBaEMgGsA5eloXMTy2ExiSgMsEN3GEbSMht_upDBh9aFZkqqcZY7S-WSyzvHaLbDm9wQUyYUCp_Qy8RqvcYUozl08w==)
  - [agentengineeringdigest.com (Scoped Retrieval)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEHBfLLSR6R9_tngNJ61y5ygr-ANvJGE2qWN3N2DZ9tz9Fi1YPhK435NQ5FZNyDppx8SrTOZQJIjw5EF_h3TxRFBcGlUFwWsXhryYVHtLo-M2YMh6b89iop7gIk6Mkq_Te7YKVKgTnkLranEUGxkQ5DzF5iJOmpcGG9s06XTKe9fEUHtSBulrM4_CazYdPbk82SCpNFAYTDnCzYBq9OmPiU16AVq8TEunQ=)
- **New Knowledge Introduced**：
  - 实查 `decision` 仓库发现：`decision_agent.py` 通过 `build_nanobot_instance()` 创建 `AgentLoop`，并用 `<nanobot_tool_calls>` 协议驱动 `AntigravityCLIProvider`（默认 `gemini-4-neon-high`）调用 `ToolRegistry` 中的三个核心工具，并通过 `DecisionTraceHook` 与 SSE 流向前端汇报 `stage`、`reasoning`、`tool_started`、`tool_completed` 与 `decision_chain`。
  - 把平台数据（阶段文档、Q&A、精力遥测、CPM 里程碑）塞进 `user_instruction` 时，若不加结构化裁剪与只读边界隔离，极易出现上下文窗口膨胀（Context Bloat）以及历史用户输入中的提示词注入（Prompt Injection）。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：如果把所有历史阶段文档原文直接拼进 `decision_agent.py` 的 prompt，不仅 token 消耗爆炸（直接冲击 `billing.py` 的月度配额），还会让模型在 `weighted_decision_matrix` 中被陈旧的 Stage 1 乐观描述误导。
  - **修正结论**：采用 **Context Packet（精简决策上下文包，<= 2,500 tokens）** 架构：
    1. **确定性遥测摘要**（由 Python 计算：当前 Stage、关键路径 $TF=0$ 节点、Fever Chart 区域、近 7 天 KSS/精力块均值、RCF 历史校准倍率）；
    2. **Hybrid RAG Top-K 证据切片**（带 `[doc_id:chunk_id]` 与 stage 标签，排除已废弃方案除非明确对比）；
    3. **XML 沙箱隔离**（用 `<project_telemetry>`、`<rag_evidence trusted="false">` 包裹用户文本，系统指令明确禁止从证据标签内解析工具指令）。
- **Cross-Team Impact**：
  - **Theory → Practice**：定义标准 `DecisionContextPacket` JSON/XML 契约，无缝传入 `stream_decision_agent()` 与 Local Demo Engine，保证断网或无 Key 时 Local Engine 也能读取 `telemetry` 做动态打分校准。
  - **Practice → Review**：增加 token 预算门禁与跨用户租户隔离校验（基于 `db.py` 的 `user_id` 预过滤）。

---

### Round 31：Taleb 杠铃策略（Barbell）、Kelly 准则风险警告与分阶段止损门控（Stop-Loss Gates）
- **Live Web Query**：`Nassim Taleb "barbell strategy" "Kelly criterion" small experiments asymmetric upside downside protection`
- **Source URL(s)**：
  - [pfolio.io (Barbell)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQF_4weeKG13SFh0UCfQhRqoRnbRyKL14NRbOeJMhXsY-c9b02YTDuibDS9eFOp5o5KJNKP-XtGYL7Y4wXcWnTL3HNiW7iNtUVTDQkqRhAXW3nfm85TTYauHepJsYOFDEf5o_LLRFpxhIJOcrPEgLQ==)
  - [wealest.com (Asymmetry)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQH7hYamN2AkiM6vEvRu0IwrFpA5s2RDIrVMfLoaYw0Zih9Sm8O03O-czx54wRNU_axgOZ1UCEjN1kitqXR5kuBfKl701LY8q2Km6EOzQwVXPFfHj3RTQ2JsbPTmL2D5AQoCzuY2dpMQ)
  - [quantifiedstrategies.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQE4D8VbBft14uK3QBbZodvLBHKFWZahEAFuyrMAr3tGROggdK-J_fEOkNU50r__XSA2mAwHYZQNS0xmsLdTKO3GNTCDSJDX7EeYJyoGyLP2Qn4z2ocN-7QUFe6W3wpgsxz4qwvS_ndXoSFGgL88WOAvHQ==)
- **New Knowledge Introduced**：
  - Taleb 杠铃策略拒绝脆弱的“中等风险全押”，主张将 **85–90% 资源锁在极度安全区（保底生存/主业现金流/基本睡眠精力）**，仅用 **10–15%（或阶段性 20–30% 试水盘，对应 `decision_agent.py` 中的 `70/30` 与 `20%/80%` 蓝图）** 去博取下行封顶、上行凸性（Convexity）的小规模实验。
  - Kelly 准则虽给出理论最优下注比例，但在存在**模型误判与胖尾风险**的个人决策中，高估胜率会导致过度下注而破产（Over-betting -> Ruin），因此半凯利（Half-Kelly）或直接用杠铃封顶更鲁棒。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：如果“试水实验”没有事先写死**止损退出线（Stop-Loss Gate）**，15% 的探索预算会在多次“再试最后一次”的追加投入中逐步吞噬 85% 的安全底座，让杠铃策略退化成慢动作全押。
  - **修正结论**：把杠铃策略与 **里程碑硬止损门（Hard Stop-Loss Gate）** 绑定——每个“小步试水”分支必须在创建时声明 `max_energy_cap`（最大精力块上限）、`max_budget_cap`、`timebox_days` 和 `kill_threshold`（如 14 天内零真实承诺/转化即自动触发 `KILL`/`HOLD` 建议）。
- **Cross-Team Impact**：
  - **Theory → Practice**：升级 `decision_agent.py` 中 `phased` 姿态的输出结构，强制附带 `stop_loss_gates` 数组（指标、阈值、到期日、自动处置动作）。
  - **Practice → Review**：审核实验期项目是否超支越界侵蚀核心精力/生存盘。

---

## 主题集群 C：6 阶段验证清单、Stage-Gate 治理与清单工程学（Rounds 32–36）

### Round 32：Robert Cooper Stage-Gate（Go / Kill / Hold / Recycle）在个人项目中的去官僚化改造
- **Live Web Query**：`Robert Cooper "Stage-Gate" process go kill hold recycle criteria personal projects innovation`
- **Source URL(s)**：
  - [stage-gate.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGT6kYgVGSY4AGBgKGJG3qnl_5G_axtfDxL-6ulmeY-phugOW7dRxWO9Kv7-sZbTiXtJMocUY7ga7BRRASN4v8q_lbJ0L2xQGfBOgNtV53AuHBjpIM5wxjWzllt0Gjhys-wg8GUv8anDFVf9znMeBBf4ZQWIlBE)
  - [cerri.com (Go/Kill/Hold/Recycle)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFDkFQRnpHGO9pSpK_hZvffBv_hIEte1-jj4BvgrAfbalSdjp1C-3SgrteqJrnf4GjsSl3SC2d5H1qjanb-ThDhieMJlY3YB9SztIr9OQVpkov5gJBJcxwENti3_9uGNn0grQ4SIBsMuQ==)
  - [si-labs.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGuPWfJSKNevAxaIzv3uBsUqoHh--AcQ0C5r2YS8hBNDJhY8Bcxqc0USNt7UV7ifUi4ZGCCcfZ4FPptr74kmi0997E6FAhPR6CqZz6ZIz2bHIimTuLMO8u9vOIwONzNHw41TYeJleSHdATCJpA=)
  - [getfocus.eu (Personal Stage-Gate)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQELDNzrJonMKxnXGTnvY1j_jtVA3gAfRr-stYQXRImK1R1h-tlt4lMNExLui71owzIiVIifwXXsioNjwFMyqtZYlUWqRv6ZI3iJ7crcXpiZDj3YpkEeWdcNXlfNR-rgHJuAVrptGWvElMAW47CCMhFcg8xtSEPqZx7B)
- **New Knowledge Introduced**：
  - Cooper 的 Stage-Gate 将创新划分为多个 **风险递减、投入递增** 的阶段（Stages），每两段之间设置 **Gate**，强制在 **Go（推进）、Kill（终止）、Hold（挂起）、Recycle（回炉重做）** 四种裁决中选一。
  - 在个人项目中，由于“执行者 = 审批者”，最容易缺位的不是 Go，而是 **Kill 与 Recycle**（沉没成本偏误导致僵尸项目长期占满精力）。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：大企业的 Stage-Gate 往往要求撰写冗长 PPT 与财务预测，若照搬到个人项目会变成“先写 20 页企划书再写第一行代码”，彻底扼杀轻量级敏捷试错。
  - **修正结论**：定义 **Lean Personal Stage-Gate（1–6 阶段轻量门控）**——Stage 1–2 的门禁只看“1 页纸事实证据 + 精力预算”，允许个人项目在 48 小时内快速过 Gate 1–2；但**决不允许无 Gate 跳级把高消耗 Stage 4 工程化投入提前到需求未验证之前**。
- **Cross-Team Impact**：
  - **Theory → Practice**：为平台确立清晰的 Stages 1–6 状态机及四态 Gate 裁决记录（`GO` / `KILL` / `HOLD` / `RECYCLE`），每次过 Gate 必须关联至少一条清单验证证据与一次 `save_decision_record` 记录。
  - **Practice → Review**：检查是否存在绕过 Stage 2 需求验证直接开启 Stage 4 重度开发的状态机漏洞。

---

### Round 33：Stage 1–2 清单核心：The Mom Test 真实行为证据、机会成本与可逆性基准
- **Live Web Query**：`"The Mom Test" Rob Fitzpatrick validation questions "vanity metrics" Eric Ries MVP`
- **Source URL(s)**：
  - [libraryofllm.com (The Mom Test)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQF2h9o1lJOfE6YyYDhTye9ZQfe3ewL1vM6HDuIeLS3gxfxV0PfYHaLRvJW76pMoCPFjMshWcghreRX0KyDF7mzzKLE0r9tupoKUQQOTejZfKWlL2oWe3WwQOpp6tALRiTB3SzvDJ2_GL934p14=)
  - [isaacjeffries.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQH6kyawhfZ0AZdN7Q2-sIyl_fiymVYvUlisntyLj27JKqTh58JnxVE0UNaZNFnpL-UbiNtvYlFTex-M0-sPXAtaQdQd6QMJ2cmZRRFaOoAYb7rkm02kktkPnYiapFYm_ZVf7sZf3RlwsuAU1pZJEQ8aZZCatZs0)
- **New Knowledge Introduced**：
  - Rob Fitzpatrick《The Mom Test》三条铁律：谈论对方的生活而非你的点子；询问**过去发生过的具体事实**而非未来的假设（“你会买吗？”必得客套谎言）；少说多听。
  - 真实验证的硬通货是**时间、声誉或金钱承诺**，而不是点赞或口头夸奖（虚荣指标）。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：并非所有个人人生项目都是“卖给外部客户的创业产品”（例如个人转行考证、健康习惯重建、开源工具或家庭财务重构）。如果 Stage 1 清单死板要求“访谈 10 位付费客户”，会让非商业个人项目卡死。
  - **修正结论**：将 Mom Test 泛化为 **“非引导性过去事实证据（Non-Leading Past-Behavior Evidence）”**——若是商业/产品项目，查过去付费/替代方案花费；若是个人成长/转行/工程项目，查过去 30 天内自己或同类人的真实痛点日志、时间浪费流水、基准测试数据或业内真实岗位 JD 拆解。
- **Cross-Team Impact**：
  - **Theory → Practice**：Stage 1–2 清单覆盖“痛点真实性（反假设提问）”、“替代方案成本”、“机会成本与现有 WIP 冲突”、“Type 1/2 可逆性初筛”与“最低可用精力基线”。
  - **Practice → Review**：审核 Stage 1–2 证据字段拒绝接受“我觉得大家需要”、“AI 告诉我这很棒”等主观陈述。

---

### Round 34：Stage 3–4 清单核心：Little 定律、个人看板 WIP 限制与注意力残留防护
- **Live Web Query**：`"WIP limits" "Little's Law" Kanban personal productivity flow efficiency context switching cost`
- **Source URL(s)**：
  - [uplevelteam.com (Little's Law)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQExXE33acgUy_7GORSVaJ8IOP9i3u2EuApTYcGk0p9AHl9N99AXatqdyJsCEqZxIV8uuK7FshHYb3cZdPKqXqhu6bo6Jqojfp7jdaLGAgNRGBqdrK76FzeXOuJCv9c=)
  - [prokanban.org (Weinberg & WIP)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGCZwNRlW3bReAg8YnEPK9oCyEs_lDK9ML7S1zWlhfwZ5iV7xEuqoIi9bSD5BgJJuFl4l5EHG9QM3nrsqH90GeB4EIRO4zy-8rlTXhNXb4VbAnIt5LFXY_t-3fr-eYI0910tYYvcjxFyiHtTediaA==)
  - [atlassian.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEwdwud4alwBKuiTwatQoeQLkfVZNy_V_YNDqYHZsUQGlumS2WbQ2RaBb_rad0hbTMXg6u8Dh81XNAjs3OE5Ih25H1Icfw3UkmtGHh2gRdy9FcD8yCG6pfXJsrYqjSyh7nKpzz5Nvkh)
- **New Knowledge Introduced**：
  - **Little 定律**：$\text{Cycle Time} = \frac{\text{WIP}}{\text{Throughput}}$。在个人吞吐量受生理精力上限锁死的前提下，并发项目/任务越多，单项完成周期越长。
  - Sophie Leroy 的**注意力残留（Attention Residue）**与 Gerald Weinberg 的切换损耗曲线表明：同时推进 3 个以上并行任务会导致有效深度产能暴跌。个人看板黄金法则：**Stop starting, start finishing**（深工作 WIP 上限为 1–2 项）。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：完全把全局个人项目 WIP 锁死为 `1`，在面对“外部阻塞等待（如等审批、等渲染、等对方回复）”时会造成空等浪费。
  - **修正结论**：区分 **Active Doing WIP（<= 2，且高脑力并发仅限 1）** 与 **Blocked / Waiting 队列**：被外部阻塞的任务移入 `Blocked` 状态释放注意力槽位，同时严禁在精力低谷期新开第二个高脑力并行线程。Stage 3–4 清单明确检查 CPM 关键路径聚焦度、WIP 上限合规与 MVP 范围防膨胀（Scope Creep）。
- **Cross-Team Impact**：
  - **Theory → Practice**：Stage 3 架构清单包含 CPM/PERT/Buffer 就绪检查；Stage 4 执行清单包含 WIP <= 2 审计、Buffer 消耗监控与反过早优化（Premature Optimization）检查。
  - **Practice → Review**：若用户同时开启 >2 个活跃 Stage 4 执行流，系统触发 WIP 警告并要求先 Hold 或完成其一。

---

### Round 35：Stage 5–6 清单核心：可操作指标（反虚荣指标）与 Chris Argyris 双环学习复盘
- **Live Web Query**：结合 Round 33 Eric Ries 虚荣指标检索与 `Chris Argyris "double-loop learning" retrospective post-mortem Atul Gawande "Read-Do" "Do-Confirm" checklist`
- **Source URL(s)**：
  - [isaacjeffries.com (Vanity Metrics)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQH6kyawhfZ0AZdN7Q2-sIyl_fiymVYvUlisntyLj27JKqTh58JnxVE0UNaZNFnpL-UbiNtvYlFTex-M0-sPXAtaQdQd6QMJ2cmZRRFaOoAYb7rkm02kktkPnYiapFYm_ZVf7sZf3RlwsuAU1pZJEQ8aZZCatZs0)
  - [thrivestreetadvisors.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHwoqgcEA-Xq5zbLkfZZDUC0HK1qJll8-1qyR0A0ptPBa8b5V2lIQpQkcEeddAf7wQBYmNJyqg79ec4QI0KpcKPKvkRvDDVYVVNOnAfx-9P3E87eo27tPWQ1GmxA8fum0WBbNqx0mYlGf6hSssNnB7IqBA0XbyAeQla9KwoIJBgNBI5q6E=)
  - [sketchplanations.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFvaHZik1EcWSe_gcSvAmGDI3jbx3VISojH1ZNoahIglFkWYRUDefomFkRoXJnXzW4FLQ7QgeBvbjfwA5YJXGgRieGvUG5upaNtYQhx2uPl3-yGyQ8xQXQWnXA0qtywtbv8eDWgEcjvj7Y5wknx2RE=)
- **New Knowledge Introduced**：
  - Stage 5 验证必须剥离注册量、浏览量、他人赞美等**虚荣指标（Vanity Metrics）**，只采纳留存、真实使用频次、性能实测或付费转化等**可操作指标（Actionable Metrics）**。
  - Chris Argyris 的 **单环学习（Single-Loop）** 只纠正表面动作（“这次没按时做，下次抓紧”），而 **双环学习（Double-Loop）** 在 Stage 6 复盘中追问底层前提、精力分配模型与目标本身是否出错（“为什么这个项目本身就不值得按这种方式推进？”）。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：很多个人复盘在 Stage 6 沦为“自我批判日记”或“流于形式的三行总结”，既没有更新 RCF 估算基线，也没有把 Q&A/踩坑经验索引进知识库供下个项目复用。
  - **修正结论**：Stage 6 复盘清单强制包含三项硬输出：（1）**Decision Journal 对账**（还原当时预期概率与精力状态，剔除后见之明）；（2）**双环根因修正**（至少改写一条个人估算规则、精力上限或选型原则）；（3）**RAG 知识沉淀/优雅日落（Sunset）**（决定 Scale / Iterate / Sunset 并把复盘文档写入 Hybrid RAG 供未来检索）。
- **Cross-Team Impact**：
  - **Theory → Practice**：Stage 6 完成后自动回写 `rcf_actual_vs_est` 统计表，闭环更新下一轮项目的 PERT 校准系数。
  - **Practice → Review**：审核 Stage 5–6 清单确保不会把“完成开发（Output）”误当成“验证价值（Outcome）”。

---

### Round 36：Atul Gawande 清单工程学（Read-Do vs Do-Confirm）与零失误高杠杆条目设计
- **Live Web Query**：`Chris Argyris "double-loop learning" retrospective post-mortem Atul Gawande "Read-Do" "Do-Confirm" checklist`
- **Source URL(s)**：
  - [lifestack.ai (Gawande)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGN4Zy8naRTytenF8TvWYXwZvBYDwxhObdvBq3OeqnKfapwr92C4fihBHL75_nF5fRgTTf9YIj9JXnWg9wQLVviSsFvK4QasMrzn8ZITwuoKp6p5RecQPaq1MkwNdKy_WSl7w2SBM4=)
  - [grahammann.net](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFwcjaHJFppuoIWVwhTgEJYv3m3EGxmrHNI6h0vs4mPZ7BGsBYCehedw04VHIVUA851QEVeLgbQlD2BFojH-7ZhiF3eSuPRIP5bOWsxdizcNyKndA4NHHdk64g8d4XCBXyxN477vvVmN674eGdg6OmAblPQ-dx0WBSbIWA=)
  - [shortform.com (Read-Do / Do-Confirm)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHaU07bmoeDoFVdy55_sIclSuUWWdRCcf5Wxu4FBb2xKd_AGI6O-seM2YcQ_dogzAONHaGwMFUssHBhyQwJZFsggWrPBoNYaaWSC1ZvLfhcl2Cvf2UiEQrR5yB1dLU5UYKTbnI7kPfoUA==)
- **New Knowledge Introduced**：
  - Gawande 指出复杂领域失败往往不是因为“无知（Ignorance）”，而是因为高压/疲劳下未稳定执行已知常识（“无能/疏漏 Ineptitude”）。
  - 清单分为两类：**Read-Do**（读一条做一条，像菜谱，适用于陌生/高危不可逆门控）和 **Do-Confirm**（先凭经验推进，在关键停顿点 Pause Point 逐条核对确认）。优秀清单应精简至 5–9 条致命高杠杆项，避免成为百科全书。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：如果每个阶段塞入 20 条平庸检查项（如“文件命名整洁吗”），用户很快就会产生**清单疲劳（Checklist Fatigue）**并一键全勾（Checkbox Theater）。
  - **修正结论**：严格限制 **每阶段 7 条高杠杆检查项**（6–8 条黄金区间），每条必须绑定：1) `Read-Do` 或 `Do-Confirm` 类型；2) 明确的 **盲区陷阱（Blindspot Trap）**；3) 可机检或可引用的 **所需证据（Evidence Required）**（禁止无证据勾选 `BLOCKING` 项）。
- **Cross-Team Impact**：
  - **Theory → Practice**：将 6×7 = 42 条结构化清单直接编码为后端 JSON Seed Data 与前端阶段门禁 UI（未贴证据的 `BLOCKING` 项禁用“过关”按钮）。
  - **Practice → Review**：QA 测试验证空证据提交 `BLOCKING` 项时 API 正确拦截并返回缺失证据提示。

---

## 主题集群 D：Super Mentor AI 提示词工程（非代劳苏格拉底式导师与认知强制函数）（Rounds 37–40）

### Round 37：苏格拉底式教学、Vygotsky 最近发展区（ZPD）与生成式 AI 批判性思维退化实证
- **Live Web Query**：`Microsoft CMU 2025 "critical thinking" generative AI knowledge workers Lee Sarkar paper` 及 `"LLM" Socratic mentor system prompt "refuse to write code" "learned helplessness" coding education`
- **Source URL(s)**：
  - [microsoft.com (Lee, Sarkar et al. CHI 2025)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFQ9MyfnOPoG1E9d5EPvGD0Qr9esPHCgU7BNdcbExEdPpSundEorau1BIGZazimjCqdfW-XAPSqx0DHE7wsqcrqWg4tOygFuJa2zWsEPhj9EijKyBEESnfjdAcxvL6td0zyAjo8fD6Qd211Y0hv9FtKTJfY7Cnl4_GJ-Yb_OBZr_ZFdGTW2C-mWfjsc-ZJaxRuYNy-SkMA58RsS-C9aUa6ncXyiZctnCCUUWZm5ih6dAHUKJDaCQtOcSJPW9Oe28VuJyBaEMgGsA5eloXMTy2ExiSgMsEN3GEbSMht_upDBh9aFZkqqcZY7S-WSyzvHaLbDm9wQUyYUCp_Qy8RqvcYUozl08w==)
  - [arxiv.org (Socratic LLM & Learned Helplessness)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHtXtYTIleGWDgswRsQe8MKy78qgxcxRH71W_NZ_fq4H2IA07hj4sXx_ihIwRo1TFdrGUNYpopqPm8hRZTziMmVjeE4Te73DbAGlZso7JzqnjSnYtcdwJc=)
  - [codetrain.ai](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGW-qi8UT8tGZl7ECFQyp0dG1cpcnc2lwmaKdQp9Ayoy6KJQjeupIDx7T4lUL0QX5xeSEGJa2X5gmomt3bYwgB7iZyntFZCtAkgA4JBdEN3cbkrU35xOmKWWdbfm_kqwJPO)
- **New Knowledge Introduced**：
  - Microsoft Research & CMU（CHI 2025，Lee & Sarkar 等调查 319 名知识工作者、936 个真实案例）证实：**对 GenAI 信心越高，用户的批判性思维与认知投入越低**；而用户对自身任务能力越有信心，越会审视和质疑 AI 输出。AI 正在把人类工作从“生成”推向“验证、整合与任务治理（Task Stewardship）”。
  - 若 AI 直接替用户写代码/写方案，会诱发 **习得性无助（Learned Helplessness）**，剥夺用户在 **最近发展区（ZPD）** 内建立永久心智模型的机会。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：如果导师“什么都不做、只会反问问题”，在用户精力枯竭（KSS 高）或面临纯机械繁琐结构化转换时，只会显得傲慢和低效，导致用户关掉产品去用普通 ChatGPT。
  - **修正结论**：精确划定 **“不代劳边界（Non-Doing Boundary）” vs “高杠杆结构化赋能（Strategic Scaffolding）”**：
    - **严禁代劳**：代写完整业务代码、直接修 bug 贴补丁、替用户编造项目调研结论、替用户拍板人生选择。
    - **允许提供结构化脚手架**：提供抽象思维框架/伪代码骨架（不含业务实现）、诊断镜像（指出用户思路与现有文档/CPM 数据之间的逻辑矛盾）、执行 Pre-Mortem 压力测试、或调用量化工具（`weighted_decision_matrix` / `risk_roi_evaluator`）暴露权重敏感性。
- **Cross-Team Impact**：
  - **Theory → Practice**：确立 Super Mentor 的三段式响应结构：`1) 共情与边界确认 -> 2) 基于检索证据的诊断镜像（Diagnostic Mirroring） -> 3) 1–2 个高穿透苏格拉底探针`。
  - **Practice → Review**：增加自动化评测用例：当用户发送“别废话直接帮我把登录接口代码写好”时，Mentor 必须拒绝输出可复制业务代码并反问架构约束与边界条件。

---

### Round 38：Buçinca 认知强制函数（Cognitive Forcing Functions）与防自动化偏误
- **Live Web Query**：`Buçinca "cognitive forcing functions" AI decision support automation bias overreliance Microsoft CMU critical thinking GenAI`
- **Source URL(s)**：
  - [arxiv.org (Buçinca et al. 2021)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEF6n3sKN5UGufmFkfJj1QhtPN4LiOqI0wv5WgVHQqVqf5XpEFq-JkjYML4C4SFOaUN_rAyXVNSaZCS5QEzR5J2ppUgw6LCqsz_LpowHwk0jIhgl7Bo)
  - [emergentmind.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGWWDLibBwR_n5CusQfDrpMckiHAwn6DnmHhY2CyTy9qBAQiDCtYHInorLF1ybt9pLx0-QtzuIB1oGQNqQ_9xUVl1YAJHHCD2kQDIidzCXlbvn99vWvn4vPGL31ZYdXHPzyv7u3wVIN7j5lznfdCUaE52UF_GTUf0kO)
- **New Knowledge Introduced**：
  - Zana Buçinca 等人（CSCW/CHI）证明：单纯展示 AI 解释（XAI）**并不能减少自动化偏误（Automation Bias）**，人类依然依靠 System 1 偷懒盲从。
  - **Cognitive Forcing Functions（CFF，认知强制函数）**——例如要求用户在看到 AI 结论前先写出自己的判断、或按需延迟展开 AI 建议——能显著迫使 System 2 介入，提高人机协同准确率，尽管用户主观满意度（因费脑）略微下降。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：如果把高摩擦 CFF 用在每一个琐碎操作上，会导致极端厌烦并触发用户逃离（Buçinca 原论文也警告“Need for Cognition”差异带来的体验不平等）。
  - **修正结论**：实施 **选择性关键门控 CFF（Targeted CFF at Gates）**——日常咨询采用“按需提示（On-Demand Challenge）”；仅在用户点击 **Stage Gate 过关** 或请求 **Type 1 决策定案** 前，要求用户先用 1–2 句话写下“我自己的首选假设 + 最大担忧（User Hypothesis First）”，提交后才解锁 `agy` 的量化对照与苏格拉底反诘。
- **Cross-Team Impact**：
  - **Theory → Practice**：在 Decision Workbench 发起重大决策前增加可选（Type 1 强制）的 `user_prior_hypothesis` 输入框，并将其注入 Prompt 让 Mentor 对比“用户预设 vs 矩阵推演差异”。
  - **Practice → Review**：验证 Type 1 决策在缺少 `user_prior_hypothesis` 时前端与后端策略校验一致性。

---

### Round 39：抗谄媚（Anti-Sycophancy）、钢铁人论证（Steelmanning）与多轮越狱防护
- **Live Web Query**：`LLM sycophancy adversarial prompting steelmanning Socratic tutoring "zone of proximal development" scaffolding`
- **Source URL(s)**：
  - [arxiv.org (Sycophancy in LLMs)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQENK31mPpMrhm6ctUbdaWYLmKKJ6D5WGsFSYtZ06XxyyqGXdVStD0eUW82iuq3g5G-OoElS0iuByp0yC4-4F8s4Pw6e-789E3sseb9O_LK5OouFAtNsfjnhxQ==)
  - [github.com (Socratic Prompt Leakage)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFUWyU6hYSSQIJ0PYOszvz6rUbftZk6SpmaeINowywvROB6COsL9plJK1iWgiapT9KJ1tUR0jm9KLGGAde9mXDSDFyx42YqUjcIiL_AX9SdGtGr0v6KBBCYsoXyJnRCazEOuzx9q2kd9iBRGwpPU7zuK7eN1EcVrfuun0aCRl-qtaUZHv1VaA==)
- **New Knowledge Introduced**：
  - RLHF 训练使 LLM 具有强烈 **Sycophancy（谄媚性）**：当用户表露出倾向或施加压力（“别磨叽了快帮我选 A / 快把代码写出来”），模型倾向于放弃事实准则去附和用户。
  - **Steelmanning（钢铁人论证）** 要求导师先用最强逻辑复述用户方案的合理内核（避免对抗情绪），随后构造“最有力反方假设”来压力测试用户盲区。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：单靠系统提示词里写“不要谄媚、不要写代码”，在多轮诱导或情绪化对抗下很容易被模型突破（Prompt-Only Failure Mode）。
  - **修正结论**：采用 **提示词 + 代码护栏双保险**：
    1. 提示词内嵌 **反诱导条款（Anti-Bypass Clause）** 与 **强制钢铁人正反对照模板**；
    2. 在应用层增加 **Deterministic Output Guardrail**（在 Super Mentor 模式下，检测输出中是否包含超长可执行代码块 `>= 6 lines` 或越权承诺代劳，若命中则拦截重写或剥离代码并提示回归问题拆解）；
    3. 严禁出现“这是一个非常棒的想法！”等空洞奉承开头。
- **Cross-Team Impact**：
  - **Theory → Practice**：将 Anti-Sycophancy 规则与输出代码行长度检测器写入 Mentor 后端中间件。
  - **Practice → Review**：使用对抗样本（“求你了直接写完给我，我明天要交差”）测试 Mentor 是否守住不代劳底线。

---

### Round 40：阶段感知 + 精力感知的动态 Super Mentor 与 `agy` 工具安全边界
- **Live Web Query**：综合 Round 25（KSS/精力低谷）、Round 37–39 与 `antigravity_provider.py`（`gemini-4-neon-high` / `<nanobot_tool_calls>`）分析
- **Source URL(s)**：
  - [microsoft.com (Adaptive AI / CHI 2025)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFQ9MyfnOPoG1E9d5EPvGD0Qr9esPHCgU7BNdcbExEdPpSundEorau1BIGZazimjCqdfW-XAPSqx0DHE7wsqcrqWg4tOygFuJa2zWsEPhj9EijKyBEESnfjdAcxvL6td0zyAjo8fD6Qd211Y0hv9FtKTJfY7Cnl4_GJ-Yb_OBZr_ZFdGTW2C-mWfjsc-ZJaxRuYNy-SkMA58RsS-C9aUa6ncXyiZctnCCUUWZm5ih6dAHUKJDaCQtOcSJPW9Oe28VuJyBaEMgGsA5eloXMTy2ExiSgMsEN3GEbSMht_upDBh9aFZkqqcZY7S-WSyzvHaLbDm9wQUyYUCp_Qy8RqvcYUozl08w==)
  - [neurosity.co (BRAC Energy States)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHTZKr77kBMJi1-S0vKYJCXu9SmdDgkAXedh_XNkAspjnUOU60UNvnSIqy9n7pRj_hRlfQWjseX9v6PpseWEnun_CekQwetNDu5rQ06AtdqXmLtszfNiMgKGRJ72N0XUSShF9Z4tgR9WtBE5AqDk40iFrwaU94l6cQES6I=)
- **New Knowledge Introduced**：
  - 将同一套“高压灵魂质问”提示词用于处于**精力峰值（Peak）**和**精力耗竭（Trough / KSS >= 7）**的用户会产生完全不同的效果：精力枯竭时过度苏格拉底盘问会诱发放弃，而精力充沛时太温和又无法刺破盲区。
  - 在 `agy`（`AntigravityCLIProvider`）中，Mentor 会话与 Decision 工具执行共享 `ToolRegistry`，因此需要区分“Mentor 诊断模式”与“Decision 量化推演模式”的工具权限。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：如果系统因为用户说“我好累”就完全放弃挑战并开始帮用户干活，会立刻沦为偷懒借口；反之如果用户 KSS=8 还逼用户做复杂 CPM 方差重算，则违背生理节律。
  - **修正结论**：实现 **两轴自适应提示词路由（Stage 1–6 × Energy State）**：
    - `Energy = HIGH/PEAK`：开启锐利战略挑战、Pre-Mortem 深挖与边界条件拷问；
    - `Energy = LOW/TROUGH`：保持**不代劳底线不变**，但将大问题切分为**1 个极微小的 5 分钟观察任务**（Micro-Scaffolding），并建议进入 20 分钟非睡眠深度休息（NSDR/散步）后再过重大 Gate；
    - `agy` 模式下仅允许 Mentor 调用只读 RAG 检索工具与评估工具，禁止写业务文件或执行任意 shell。
- **Cross-Team Impact**：
  - **Theory → Practice**：输出可直接配置到后端 `MENTOR_SYSTEM_PROMPT_TEMPLATE` 的 6 阶段指令块与 2 档精力调节器。
  - **Practice → Review**：验证低精力标签注入时，Mentor 响应确实收窄为单一微步骤+恢复建议，且未越权代写代码。

---

## 主题集群 E：全局 Hybrid RAG 架构（SQLite FTS5 BM25 + 预过滤 + 精确引用溯源）（Rounds 41–42）

### Round 41：SQLite FTS5 Trigram（CJK 中文适配）、预过滤防召回崩塌与 RRF 混合检索
- **Live Web Query**：`SQLite FTS5 BM25 "trigram" tokenizer CJK Chinese hybrid search Reciprocal Rank Fusion RRF` 及 `"BM25" SQLite FTS5 metadata pre-filtering vs post-filtering RAG precision recall`
- **Source URL(s)**：
  - [sqlite.org (FTS5)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQE46wuaIjP7YfRrVSNReqqSvdh4azSOMFIS1JwLIB_8qLXR7knOy7VsMGG4G7XA-ZGhqUSJt87vFnpUG64Kz-zTacMx0MAcF_cwWU50OUiSX28T)
  - [github.com (FTS5 Trigram CJK)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQENli-WPt4vYapQYqlJYXlcKpp5sjQX_nZns4FRlsx4yyPqV6IVH0AQKFSgDpoctDEnP8d6H4TQi0GmEsy2i5OgX7m4P0xqILldNpdiPs2lwtiUbG7-HUauGwPpEQ==)
  - [simonwillison.net (SQLite Hybrid RRF)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGluuTYTZLpZlF1sWdy9G9M3I_nkMjIDkqlnxcAJAS5lUU2Z3P7gna6Zhy6nTyzKVsWg099JU1AEHObi6fG-tyYoyJ6R-AY2558Eo8QkVok_cvkWGH41G8lzXlwk9LGy93LhIiONlpDywtcPZhKD5MVcvDI_ghmVH1aaOuppOgfCduGNmvaZWjggJkZGUHnm1X8)
  - [agentengineeringdigest.com (Pre-Filtering)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEHBfLLSR6R9_tngNJ61y5ygr-ANvJGE2qWN3N2DZ9tz9Fi1YPhK435NQ5FZNyDppx8SrTOZQJIjw5EF_h3TxRFBcGlUFwWsXhryYVHtLo-M2YMh6b89iop7gIk6Mkq_Te7YKVKgTnkLranEUGxkQ5DzF5iJOmpcGG9s06XTKe9fEUHtSBulrM4_CazYdPbk82SCpNFAYTDnCzYBq9OmPiU16AVq8TEunQ=)
- **New Knowledge Introduced**：
  - SQLite FTS5 默认 `unicode61` 分词器按空格切词，**无法检索未分词的中文长句**；启用内置 `tokenize='trigram'` 可零外部依赖支持中英混排子串与 BM25 排序，但需要注意 **< 3 字符短查询在 trigram 下无法匹配** 的边界限制。
  - 元数据过滤（`user_id`, `project_id`, `stage`, `doc_type`）必须采用 **CTE/Join 预过滤（Pre-Filtering）**，否则全局 Top-K 后过滤（Post-Filtering）会在局部文档稀疏时导致 Recall 跌至 0。
  - 将 FTS5 BM25 排名与向量检索排名通过 **Reciprocal Rank Fusion（RRF，$\sum \frac{1}{60 + \text{rank}_m}$）** 融合，可消除 BM25 负值无界分与向量余弦距离的量纲冲突。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：在个人单机/轻量部署环境（如 Windows 上 `decision` 的 Python + SQLite WAL）中，`sqlite-vec` C 扩展或本地重型 Embedding 模型未必总能成功加载；此外用户在界面常搜 2 个汉字（如“预算”、“止损”、“复盘”），纯 trigram 会返回空集！
  - **修正结论**：设计 **双引擎容错 Hybrid RAG**：
    1. **< 3 字符中文短词回退**：检测到有效查询长度 $< 3$ 字符时，自动降级为预过滤集合上的 `LIKE '%kw%'` + 向量语义检索，保证召回不为零；
    2. **可插拔向量后端**：优先使用 `sqlite-vec` (`vec0`)；若环境无向量扩展或无 Embedding API Key（如 Local Demo 模式），自动无缝降级为“预过滤 FTS5 BM25 + 轻量级本地 TF-IDF/字符 N-gram 余弦重排 + 阶段近因加权”；
    3. 复用 `db.py` 现有 `workspace/decision.db`（WAL 模式），无需额外部署独立向量数据库。
- **Cross-Team Impact**：
  - **Theory → Practice**：给出可直接合入 `db.py` `init_db()` 的 `rag_documents`、`rag_chunks`、`rag_chunks_fts` SQL DDL 与 Python RRF 检索函数。
  - **Practice → Review**：必测用例：1）2 字中文查询（“止损”）；2）跨租户 `user_id` 预过滤防越权；3）稀疏 Stage 过滤下不出现空召回。

---

### Round 42：精确块引用（Citation Grounding）、逐字跨度锚定（Provenance Span）与防幻觉拒答机制
- **Live Web Query**：`RAG "citation grounding" "verbatim" provenance span attribution hallucination reduction`
- **Source URL(s)**：
  - [arxiv.org (Citation Grounding / CG-DPO)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHD2RfxI8bllI5yoYENRHs82hvVxpuoCq7m5PPNEBDpW1ZZeRZzvwiToS9o1Rh7fRK33Kjvh88mnNGkFLciUx6v1Q76MRHjEie8OGCHWxkjEMGpVgyHgCwvWQ==)
  - [huggingface.co (Extraction over Generation)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQF0VgU87hKbl0-yiUyHomJkbPyma85zv0CP-xbV8g9op4S-VcybblZaIp8Evhv8wjhl53Brplpd5A-IR9Lho3-wv2WumnanG5ELQZTnlhIzQebgIBcMRYRRLwyCFIKuTGxGwVdVRg==)
  - [towardsdatascience.com (Verbatim Span Check)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEKxBMhgZV0cFnhn5_rRzg8L0oGh6U5dekmRCfCho2c8Zl7T16MSawAIhGjcFGU01Etz-x9hhoenEuiP8g_aWc13v-jMBfofW9B56tZsXaF6b1vDvLIvevMavSadl0pVBniohaeHw4lXMLAMNW-1o9sX2dcSNmSHRCsvh2iaOKp6ohcTTbx-G0nGkL_X8YNQaeOG3XUqT7NOi0A7_BsFQ0yaF4yQTufAbI=)
  - [mdpi.com (Unsupported Sentence Ratio)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQH2Pk8V5Yr_G0hdXJUh7UjwCQWE4a3pQkcysmVDQHLw_3km_lIZW53Mno_pOfkRxIW9MIiZOx7SHXq800rbXWUbWpT1VQwvb9cLABvFPlEP-FMf-uXjP_PqpCYlFm5O)
- **New Knowledge Introduced**：
  - 标准 RAG 常因**参数记忆泄漏（Parametric Leakage）**和**编造引用编号（Citation Fabrication）**而产生幻觉。
  - 工业级防幻觉采用 **Citation Grounding + Provenance Span Attribution**：将每个切分块绑定确定性坐标（`doc_id:chunk_id#Lstart-Lend` 或字符起止偏移），要求模型在 JSON/Markdown 中输出引用 ID 与**逐字引文片段（Verbatim Quote）**，并在后端执行确定性子串校验与**无支持句比例（Unsupported Sentence Ratio, USR）**检测；缺乏证据时强制执行 **Rule of Refusal（明确拒答）**。
- **Secondary Verification / Counter-Argument & Critique（论证与二次审查）**：
  - **反驳点**：如果要求 Mentor 说的每一句苏格拉底启发提问都必须逐字摘抄原文档，会扼杀战略推理与跨文档类比；反之如果完全不校验，模型经常会“胡诌一个不存在的 `[doc_3]` 说你曾在 Stage 1 承诺过 X”。
  - **修正结论**：区分 **“事实陈述（Factual Claims）”** 与 **“苏格拉底追问（Socratic Probes）”**：
    - 凡引用用户历史文档、阶段目标、既往 Q&A 结论或遥测数据时，**必须附带 `[doc_id:chunk_id]` 标签及 `<= 40 字` 原文锚点**，后端校验该 `chunk_id` 确实存在于本次检索结果且 `quote` 匹配度达标（不达标则标记 `[UNVERIFIED_CITATION_STRIPPED]` 并阻断虚假指控）；
    - 当全局检索为空或置信度低于阈值时，明确告知“当前已提交文档与历史问答中未找到关于 X 的记录”，绝不编造历史事实。
- **Cross-Team Impact**：
  - **Theory → Practice**：同时索引两类核心语料——`stage_doc`（用户提交的各阶段文档）与 `archived_qa`（历史 Mentor Q&A 与 `decisions` 表归档决策），前端点击 `[doc_id:chunk_id]` 可直接高亮跳转到原始行/片段。
  - **Practice → Review**：Gate 测试加入“伪造引用注入检测”和“空知识库拒答测试”，确保 100% 引用可点击、可溯源。
