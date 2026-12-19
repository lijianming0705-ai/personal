# 02｜六阶段全生命周期方法论（Super Mentor Playbook）

> **最高设计宪章（The Super Mentor Mandate）**：
> 依据 Vygotsky [**最近发展区（ZPD）与脚手架理论**](https://www.simplypsychology.org/zone-of-proximal-development.html)、最新 AI 辅导关于“保护有益挣扎（Productive Struggle）防止跌入无发展区（ZND）”的研究（[arXiv:2511.12822](https://arxiv.org/html/2511.12822v1)），以及 MIT Media Lab 关于 AI 代劳引发**认知负债（Cognitive Debt）**的脑电实证（[arXiv:2506.08872](https://arxiv.org/abs/2506.08872)），本平台的 AI 角色被严格定义为 **Super Mentor（超级导师）——绝不做用户手头工作的代劳工（Hands-off Executor）**。
>
> **超级导师的三阶脚手架协议（3-Tier Non-Substitution Scaffolding）**：
> - `Tier 1（默认）`：苏格拉底式元认知追问（用反问暴露用户的盲区、矛盾或未检验假设）；
> - `Tier 2（卡点时）`：结构化思维框架或对照矩阵提示（给出思考维度，绝不填内容）；
> - `Tier 3（高负荷低精力时）`：类比与反例拆解，把大卡点降维成用户可独立完成的最小第一步——**严禁 Tier 4（直接替用户写核心立项方案、代码实现、商业判断或总结正文）**。
> 随着用户历史能力提升，系统逐步执行 **脚手架渐褪（Scaffolding Fading）**。

---

## 全周期流转总览

```text
[Stage 1] 5000-Day Horizon & Signal Framing  (愿景定界：母题校准 + WOOP 现实碰撞)
    │
    ▼  (准出：1条母题映射 + 真实痛点证据 + WOOP 障碍)
[Stage 2] Goal Contraction & Scope Cutting   (减法聚焦：25/5 避坑清单 + 硬缩至 1 核)
    │
    ▼  (准出：WIP ≤ 1–2 + Avoid-At-All-Cost 清单签名)
[Stage 3] Critical Path & Energy Budgeting   (精力预算：Shape Up 胃口 + RCF + 事前验尸)
    │
    ▼  (准出：90m块配额 + Kill Criteria + Premortem 哨兵)
[Stage 4] Deep Execution & Signal Telemetry  (聚焦推进：BRAC 节奏 + 闭合便签 + 遥测)
    │
    ├──(周期结束 / 触发 Red-Amber 信号 / 偏离关键路径)──┐
    ▼                                                      │
[Stage 5] Decision Gate & Risk Audit         (冷启动审计：GO / CONTRACT / PAUSE / KILL)
    │                                                      │
    │ (若 CONTRACT 收缩返修，回流 Stage 3/4；若结束或终止) ┘
    ▼
[Stage 6] Retrospective & Compound Archive   (复盘复利：AAR 偏差清算 + 常青命题入库)
```

---

## Stage 1：`5000-Day Horizon & Signal Framing`（5000 天愿景与信号定界）

### 1. 核心导师使命（Core Mentor Mission）
- **使命**：帮助用户把模糊的“宏大冲动或焦虑点子”锚定进 Kevin Kelly 的 **5,000 天（13.7 年）长期生命母题** 中，并利用 Gabriele Oettingen 的[**心理对照（WOOP）**](https://psychwire.com/free-resources/q-and-a/1ux8o97/the-science-of-motivation) 将“空洞积极幻想”拉回现实地面，筛选出具备**真实信号（而非 FOMO 幻觉）**的候选战役。
- **严禁代劳边界**：禁止 AI 帮用户发明“看起来很高大上的 5,000 天人生使命宣言”或替用户编造市场需求证据；用户必须先在无 AI 沙盒内独立写下自己的初版母题与现实痛点证据。

### 2. 典型人类认知陷阱（Human Cognitive Traps）
1. **纯积极幻想陷阱（Positive Fantasizing）**：只描绘“做成后的爽感”，导致多巴胺提前透支、血压下降、真遇到阻力瞬间溃败（Oettingen 实证）；
2. **FOMO 伪需求追逐**：把社交媒体焦虑当成自己的长期母题（例如看到别人做 AI Agent 赚钱就立刻立项）；
3. **无界开放时间错觉**：觉得“反正还有几十年”，允许自己同时追逐十几个互不相关的方向（违背 Carstensen [SST 有限视界修剪规律](https://lifespan.stanford.edu/research)）。

### 3. 准入条件（Entry Criteria）
- 已初始化或确认用户的 `5000-Day Start Date` 与当前 `Core Life Thesis`（若首次使用，进入沙盒独立初始化）；
- 当前并发活跃主项目未触及 WIP 硬上限（或本立项明确标注为“替代候选”，准备在 Stage 2 替换旧项目）。

### 4. 准出条件（Exit Criteria）
1. 明确阐述该项目如何强化用户的 **5,000 天核心能力复利根系**（而非一次性短线劳作）；
2. 提供至少 **2 条外部真实信号或一手疼痛现场证据**（非纯主观脑补）；
3. 完成 **WOOP 前三步（Wish–Outcome–Inner Obstacle）**，且 `Obstacle` 必须指向用户自身可控的行为/心理模式（禁止全甩锅外部大环境）；
4. 通过 Mentor 的 **Brain-First 所有权抽检**（用户能用自己的话解释为什么“不是别的方向，非它不可”）。

### 5. 必须提交的实体产物（Concrete Artifacts）
1. `5000D_Thesis_Card.md`（5000 天母题锚定卡：母题声明、当前剩余天数 `Day X/5000`、3 年能力复利形态）；
2. `Signal_Framing_Brief.md`（问题定界简报：核心问题陈述 + ≥2 条客观现场证据 + 为什么现在做）；
3. `WOOP_Reality_Check.md`（愿望—最佳结果—最大内在障碍对照单）。

### 6. 量化指标（Specific Metrics）
- `Thesis_Alignment_Score`（母题相关性自评与导师盲审一致性 ≥ 4/5）；
- `External_Evidence_Count` ≥ 2（必须可追溯至真实记录、用户自身日志或外部观察）；
- `Human_Draft_Ratio` = 100%（初稿独立撰写字符比例，禁止直接粘贴 AI 生成模板）。

---

## Stage 2：`Goal Contraction & Scope Cutting`（目标收缩与减法聚焦）

### 1. 核心导师使命（Core Mentor Mission）
- **使命**：充当外部[**强制减法提示器（Forced Subtractive Cue）**](https://pubmed.ncbi.nlm.nih.gov/33828317/)，对抗人类的**加法偏误（Additive Bias）**与“全都要”贪婪。用 Warren Buffett [**25/5 法则**](https://perspectask.com/productivity-glossary/warren-buffett-5-25-rule) 和 Greg McKeown 精要主义，把用户发散的多目标野心残酷收缩为 **1 个最小突破核心（Core Value Spine）**，并显式签署“不惜一切代价避免清单”。
- **严禁代劳边界**：Mentor 严禁替用户选出“留下哪个、砍掉哪个”，只能通过**零和精力置换提问**（“*留下 B 意味你每周少 6 小时睡眠或必须删掉 A，你签字放弃哪一个？*”）迫使用户自己挥刀。

### 2. 典型人类认知陷阱（Human Cognitive Traps）
1. **系统性忽视减法（Adams et al., *Nature* 2021）**：面对进展缓慢或精力不够，人类默认往列表里“再加一个自动化工具/再加一个子目标”，绝不会主动删功能；
2. **伪装干扰项陷阱（Disguised Distractions）**：第 6–25 个目标并非烂点子，而是“挺不错、很有价值的事”，恰恰是这些“好机会”杀死了第 1 名核心战役；
3. **虚假并行幻觉**：在 AI 辅助下以为自己可以同时推进 4 条项目线（忽视 Leroy 注意力残留与 Mark 23 分钟切换税）。

### 3. 准入条件（Entry Criteria）
- 已完成 Stage 1 全部产物并通过母题与现实信号审计。

### 4. 准出条件（Exit Criteria）
1. 活跃 `Core Bet` 项目数严格 **≤ 1–2 个**（推荐唯一单核）；
2. 当前项目范围已被收缩为 **单一不可再分的底线价值核（Core Value Spine）**，至少砍掉了 **50% 以上** 初始阶段的非关键镀金特性（Scope Cut Ratio ≥ 50%）；
3. 用户正式签署 `Avoid_At_All_Cost_List`（明确列出在本次执行周期内**绝对不碰**的衍生想法、新工具折腾、副线分支）；
4. 关联《如果新想法冒出来，我该如何隔离》的 `If-Then` 执行意图契约。

### 5. 必须提交的实体产物（Concrete Artifacts）
1. `Contraction_Cut_Log.md`（目标减法清单：初始构想全集 vs. 保留的单一 Core Value Spine vs. 被砍除项及各自释放的精力小时数）；
2. `Avoid_At_All_Cost_List.md`（本周期“绝不触碰清单”，包含诱人的伪核心支线与冻结点子）；
3. `Contraction_If_Then_Pact.md`（抗范围蔓延执行意图：`If [周期内萌生新功能/新赛道冲动] -> Then [写入冷冻库且48小时内严禁任何调研或编码]`）。

### 6. 量化指标（Specific Metrics）
- `Active_Core_Project_Count` ≤ 1（极限情况 ≤ 2，须额外证明零上下文干扰）；
- `Scope_Cut_Ratio` = `被主动砍除的初始特性或子目标数 / 初始总提案数` ≥ **50%**；
- `Avoid_List_Items` ≥ 3 项具名好主意（必须是有真实诱惑力的好点子，而非凑数的明显废话）；
- `Zero_Sum_Balance` = 100%（新增目标必须对应同等或更大规模的存量削减）。

---

## Stage 3：`Critical Path & Energy Budgeting`（关键路径与精力预算）

### 1. 核心导师使命（Core Mentor Mission）
- **使命**：用 Basecamp [**Shape Up（固定时间、可变范围）**](https://basecamp.com/shapeup/0.3-chapter-01)、Goldratt [**约束理论（TOC）**](https://www.tocinstitute.org/theory-of-constraints.html)、Flyvbjerg [**参考类预测（RCF）**](https://www.pmi.org/learning/library/nobel-project-management-reference-class-forecasting-8068) 与 Gary Klein [**事前验尸（Premortem）**](https://lmscontent.embanet.com/USC/PPD554/Week10/PPD554_W10_HBR_Klein_Performaing_a_Project_Premortem.pdf)，将 Stage 2 收缩后的单一核心装入受生物学极限约束的精力容器，并提前埋好不可更改的 **Kill Criteria（预设止损契约）**。
- **严禁代劳边界**：Mentor 不得替用户生成“一键完美甘特图”或“AI 拍脑袋估算工时”；Mentor 负责提供用户历史真实耗时倍率（Reference Class）并拷问用户“哪一步才是真正卡住全局的约束瓶颈（Constraint）”。

### 2. 典型人类认知陷阱（Human Cognitive Traps）
1. **规划谬误与内部视角（Kahneman & Tversky）**：假设全程零意外、每天能保持 8 小时满血精力输出，无视历史同类任务平均超期 2 倍的统计事实；
2. **非关键路径虚假忙碌**：把大量精力耗在美化 UI、搭建完美工程脚手架、反复研究工具链等安全区工作上，回避唯一决定成败的高风险关键路径；
3. **无止损裸奔**：启动时激情澎湃不设退出条件，为日后陷入 Arkes & Blumer 沉没成本陷阱埋下祸根。

### 3. 准入条件（Entry Criteria）
- 已完成 Stage 2 减法聚焦并签署 `Avoid_At_All_Cost_List`。

### 4. 准出条件（Exit Criteria）
1. 选定硬性 **Energy Appetite（时间盒胃口）**：`2周` / `4周` / `6周` 周期（到期绝不顺延，仅允许动态砍 Scope）；
2. 以 **90 分钟 Focus Block** 为单位完成精力预算分配，每周总排程严格 **≤ 15–18 Blocks**（且单个 Core Bet 占可用块的 60%–70%，每日上限 ≤ 3 Blocks，留足恢复窗口）；
3. 经受住 **外部视角/参考类校准（RCF）**：若用户预估块数低于个人历史同类基线倍率 30% 以上，必须完成缓冲扩容或再次砍掉 Scope；
4. 提交可观测的 **Project Premortem（假设 6 周后惨败的 ≥3 条死因及第 2 周早期微征兆）**；
5. 签署带有 **“State + Date”** 的客观 **Kill Criteria（预设止损契约）**（Annie Duke 标准）。

### 5. 必须提交的实体产物（Concrete Artifacts）
1. `Critical_Path_Map.md`（关键路径图：唯一瓶颈节点 + ≤ 5 个硬核里程碑 + 可随时被范围锤击砍掉的 Nice-to-have 列表）；
2. `Energy_Appetite_Budget.md`（精力预算表：周期长度 + 每周 90m Focus Blocks 分配 + 个人参考类倍率校准说明）；
3. `Premortem_And_Kill_Criteria.md`（事前验尸与止损契约：≥3 条具体惨败路径、早期哨兵指标、以及 `State + Date` 刚性 Go/Kill 触发线）。

### 6. 量化指标（Specific Metrics）
- `Daily_Deep_Blocks_Planned` ≤ 3（严格遵守 Ericsson 4 小时刻意练习天花板）；
- `Weekly_Buffer_Ratio` ≥ 20%（至少预留 20% 机动/恢复余量抵御不可预见中断）；
- `RCF_Calibration_Factor`（个人历史真实耗时 / 自估耗时比值，无历史数据时默认 ≥ `1.5x`）；
- `Kill_Criteria_Specificity` = 100%（必须含具体日期与客观可量化状态，禁止“感觉不行再说”）。

---

## Stage 4：`Deep Execution & Signal Telemetry`（聚焦推进与信号监测）

### 1. 核心导师使命（Core Mentor Mission）
- **使命**：护航用户在 90 分钟次昼夜节律（BRAC）与压力—恢复震荡中稳定推进关键路径；利用 Sophie Leroy [**认知闭合（Closure Note）**](https://ideas.repec.org/a/eee/jobhdp/v109y2009i2p168-181.html) 清零注意力残留；持续采集四维精力遥测与 AI 使用习惯，严防“认知外包负债”与“温水煮青蛙式倦怠”。
- **严禁代劳边界**：用户遇到执行阻力请求“干脆你直接帮我写出来/替我选吧”时，Mentor 必须强制拦截，执行 `Tier 1–3 脚手架`，若检测到精力枯竭（Physical/Mental ≤ 2），引导降维启动微步或休整恢复，绝不代替完成关键产出。

### 2. 典型人类认知陷阱（Human Cognitive Traps）
1. **精力透支与越轨常态化（Vaughan 1996）**：为了赶节点连续熬夜、跳过 20 分钟离线恢复、跳过每周小复盘，因为前两天没立刻出事就把透支当成“高效常态”；
2. **多窗口上下文切换（Gloria Mark 23 分钟税）**：同时开多个 AI 对话或频繁自我打断，一天看似坐在电脑前 10 小时，实际净有效推进不足 1 块；
3. **认知外包幻觉（MIT 认知负债）**：让 AI 大段代写交付物，自我感觉进度飞快，其实核心问题判断与用户验证完全脱节，且自身技能加速退化；
4. **逃避关键路径的“安全区忙碌”**：专挑轻松的整理、调样式、配置环境填满日程，避开 Premortem 指出的最难硬骨头。

### 3. 准入条件（Entry Criteria）
- Stage 3 三项产物全部通过审计，且用户当前 `7-Day Recovery Deficit` 未处于 Red 熔断状态。

### 4. 准出条件（Exit Criteria）
1. 到达预设的 **Appetite 时间盒终点** 或 **Kill Criteria 检查日期**；
2. 周期内持续维护 `Focus Block Log`、`Closure Notes` 与 `Daily Energy Telemetry`（日志完整率 ≥ 80%）；
3. 若中途触发任一 **Red 级预警信号** 或连续两周偏离关键路径 > 30%，强制提前结束 Stage 4 并锁定进入 Stage 5。

### 5. 必须提交的实体产物（Concrete Artifacts）
1. `Focus_Block_And_Closure_Logs`（结构化微日志：每次 90m 块目标、实际推进、结束时的 **30 秒断点闭合便签**）；
2. `Energy_Telemetry_Stream`（每日四维精力 1–5 分、睡眠、犬儒/逃避感分数、可选 HRV/RHR）；
3. `Milestone_Evidence_Drops`（关键路径产物的真实现场验证快照，且附人类所有权简短口述/自证说明）。

### 6. 量化指标（Specific Metrics）
- `Focus_Block_Completion_Rate`（实际完成 90m 无打断块 / 计划块数，健康区 ≥ 75%）；
- `Daily_Context_Switch_Count`（跨项目或非闭合中断切换次数，警戒线 ≥ 4 次/日）；
- `Brain_First_Compliance_Rate`（重大决策与初稿先行人类自写比例 = 100%）；
- `Energy_4D_Moving_Avg`（7 日滚动均值，警示线 < 2.8，熔断线连续 5 日 ≤ 2.2 且 Cynicism ≥ 4）；
- `Scope_Creep_Delta`（周期中偷偷新增未置换的任务数量，健康值 = 0）。

---

## Stage 5：`Decision Gate & Risk Audit`（风险预警与决策门控）

### 1. 核心导师使命（Core Mentor Mission）
- **使命**：基于 Robert Cooper [**Stage-Gate**](https://www.researchgate.net/publication/369378016_The_Stage-Gate_R_System_The_Idea-to-Launch_Process_-_An_Intro_Summary_The_Stage-Gate_R_System_A_Road_Map_from_Idea_to_Launch) 与 Annie Duke [**Kill Criteria**](https://behavioralscientist.org/annie-duke-quit-mental-models-to-help-you-cut-your-losses/) 执行**冷启动、反谄媚（Anti-Sycophancy）的客观门控审计**。对照 Stage 3 事前契约、Premortem 哨兵与 Stage 4 真实遥测，强制做出清晰裁决，打破“沉没成本谬误”与“僵尸项目无限续命”。
- **严禁代劳边界**：Mentor 不得替用户做最终的人生选择，但**拥有门控程序否决权（Procedural Veto）**——当客观证据触发 Kill Criteria 且用户拿不出新反证却要求强行延期时，Mentor 必须冻结 `GO` 通道，迫使用户完成《零基重入测试》与《反方证词答辩》。

### 2. 典型人类认知陷阱（Human Cognitive Traps）
1. **沉没成本与承诺升级（Arkes & Blumer 1985）**：“都已经写了一个月代码了，现在砍掉前面全白费了”，把过去不可回收的成本当成继续烧未来精力的理由；
2. **诱导 AI 谄媚背书（Anthropic Sharma et al. 2023）**：用带有强烈倾向性的话术向 AI 抱怨“我觉得只是差最后一点运气，你觉得我该继续坚持吧？”，试图从 AI 嘴里套出廉价鼓励；
3. **动态挪动球门（Moving the Goalposts）**：到达约定截止日没达标，悄悄修改成功定义或直接无期限延后 Deadline。

### 3. 准入条件（Entry Criteria）
- 抵达周期结束日、Kill Criteria 检查日，或 Stage 4 触发 Red 预警自动跃迁。

### 4. 准出条件（Exit Criteria）
1. 完成基于独立冷启动视角的《门控证据对照审计》；
2. 明确落槌四选一刚性裁决（严禁模棱两可的“先拖着看看”）：
   - **`GO`（继续下一周期）**：核心假设已获客观验证，精力健康，进入新周期 Stage 3 预算；
   - **`CONTRACT / PIVOT`（范围收缩或转向）**：核心假设部分证伪或发生严重 Scope 膨胀，退回 Stage 2/3 重新砍范围、调减胃口后重启；
   - **`PAUSE / HIBERNATE`（受控休眠）**：触发严重精力红灯（恢复赤字），或外部前置依赖未成熟，冻结当前状态先执行恢复；
   - **`KILL`（体面终止归档）**：触发 Kill Criteria 且未通过《零基重入测试》，立刻释放全部精力配额并强行送入 Stage 6。

### 5. 必须提交的实体产物（Concrete Artifacts）
1. `Gate_Evidence_Audit_Report.md`（实际结果 vs. Stage 3 契约与 Kill Criteria 逐条对照表，含系统抓取的历史信号摘要）；
2. `Zero_Based_Reentry_Test.md`（零沉没成本思想实验作答：“假设今天以前投入清零，以你今天的认知和精力，你还会按原方案重投未来 4 周吗？”）；
3. `Gate_Verdict_Record.md`（最终四选一裁决书 + 解锁或释放的精力配额声明）。

### 6. 量化指标（Specific Metrics）
- `Kill_Criteria_Adherence`（到达检查点时按契约刚性执行率 = 100%，严禁无新证据延期）；
- `Sycophancy_Guard_Pass` = True（审计对话经独立校验未出现无证据迎合与盲目赞美）；
- `Decision_Latency` ≤ 72 小时（进入 Stage 5 锁定状态后 3 日内必须完成裁决，禁止长期悬而未决消耗注意力残留）。

---

## Stage 6：`Retrospective & Compound Archive`（复盘沉淀与复利归档）

### 1. 核心导师使命（Core Mentor Mission）
- **使命**：兑现 Tannenbaum & Cerasoli（2013）元分析证实的 **20%–25% 事后复盘（AAR）绩效增益**（[PubMed 23516804](https://pubmed.ncbi.nlm.nih.gov/23516804/)），并将本次战役无论是成功还是终止（KILL）的经验，提炼成符合 Andy Matuschak [**常青笔记**](https://notes.andymatuschak.org/zDcuS8A5uxGR8hQygsqP83A?stackedNotes=z4AX7pHAu5uUfmrq4K4zig9x8jmmF62XgaMXm)标准的**可复利决策规则**与**个人参考类预测（RCF）校准参数**，反哺第 $K+1$ 次循环与 5,000 天总资产图谱。
- **严禁代劳边界**：严禁 AI 直接替用户写一篇华而不实的“项目复盘八股文”；Mentor 仅自动拉出客观数据对照表（`Pre-run Forecast vs. Actual Telemetry`），由用户自己填完**核心归因与下一条可执行原则**，随后由 Mentor 检查是否流于空洞。

### 2. 典型人类认知陷阱（Human Cognitive Traps）
1. **胜利傲慢 / 失败羞耻跳过复盘**：成功时以为全靠自己英明（忽视运气），失败或被 KILL 时因心理痛苦立刻关闭页面逃跑（导致同一类错误在下一个项目重演）；
2. **收藏家谬误式假复盘**：堆砌几十页流水账日记或 AI 总结，没有任何一条能转化为未来触发的 `If-Then` 行为规则；
3. **不校准历史估算倍率**：明明这次 2 周计划实际用了 5 周，下次立项却依然乐观估算 2 周。

### 3. 准入条件（Entry Criteria）
- Stage 5 已作出明确裁决（周期收官 `GO` 迭代前、`CONTRACT` 大改前，或正式 `KILL` 终止）。

### 4. 准出条件（Exit Criteria）
1. 完成非惩罚性、结构化 **4 问 AAR 偏差清算**；
2. 正式更新用户的 **个人参考类校准系数（Personal RCF Ratio = `Actual Blocks / Estimated Blocks`）**；
3. 提炼至少 **1–3 条原子化常青决策卡片（Evergreen Decision Cards）**，每张卡片必须包含：`命题标题（Claim） + 本次实证/反例（Evidence） + 未来适用边界（If-Then Rule）`；
4. 明确标注释放出的精力块配额与 5,000 天母题资产增量。

### 5. 必须提交的实体产物（Concrete Artifacts）
1. `AAR_Deviation_Sheet.md`（结构化四问复盘单：预期 vs. 实际偏差 + Premortem 命中复核 + 精力损耗归因）；
2. `Evergreen_Decision_Cards/`（1–3 张原子化命题卡片，与历史常青知识网双向链接）；
3. `Personal_RCF_Calibration_Update`（系统更新的个人估算偏差系数与新周期默认基线）。

### 6. 量化指标（Specific Metrics）
- `AAR_Completion_Rate` = 100%（未完成本阶段复盘闭环的历史项目，系统禁止启动新的 `Core Bet` 项目）；
- `RCF_Drift_Update`（历史预测准确度收敛趋势追踪）；
- `Rule_Actionability_Score`（产出的常青规则中具备明确 `If-Then` 触发条件且后续项目实际引用率）；
- `Zero_Blame_Check`（复盘文本聚焦假设、系统与机制修正，而非情绪化自我羞辱）。
