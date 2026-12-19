from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import rag_engine

DEFAULT_DOCS_DIR = Path(__file__).resolve().parent / "docs"

STAGE_DEFINITIONS: list[dict[str, Any]] = [
    {
        "stage_num": 1,
        "name": "探索与痛点验证 (Discovery & Problem Validation)",
        "short_name": "探索验证",
        "en_name": "Discovery & Problem Validation",
        "goal": "证明解决的是真实、高频或高代价痛点，而非自我感动型伪需求。",
        "mentor_role": "痛点审计官",
    },
    {
        "stage_num": 2,
        "name": "问题界定、范围收敛与可行性门控 (Framing, Scoping & Feasibility)",
        "short_name": "界定收敛",
        "en_name": "Framing, Scoping & Feasibility",
        "goal": "界定边界、进行可逆性（Type 1/2）分级，完成多方案对比与防过度投入止损门控。",
        "mentor_role": "边界与可逆性架构师",
    },
    {
        "stage_num": 3,
        "name": "架构设计、关键路径与精力排期 (Architecture, CPM & Energy Planning)",
        "short_name": "关键路径",
        "en_name": "Architecture, CPM & Energy Planning",
        "goal": "建立拓扑无环的 Milestone DAG、RCF 校准的 PERT 估算、CCPM 缓冲与 90 分钟超日节律排期。",
        "mentor_role": "约束理论调度教练",
    },
    {
        "stage_num": 4,
        "name": "聚焦执行与 MVP 交付 (Focused Execution & WIP-Controlled Build)",
        "short_name": "聚焦交付",
        "en_name": "Focused Execution & WIP-Controlled Build",
        "goal": "遵循“停止开启，开始完成”原则保护关键链缓冲，严防注意力残留与过早优化。",
        "mentor_role": "WIP 守门员与去噪教练",
    },
    {
        "stage_num": 5,
        "name": "实证验证、发布与信号复盘 (Empirical Validation & Telemetry Review)",
        "short_name": "实证复盘",
        "en_name": "Empirical Validation & Telemetry Review",
        "goal": "直面真实外部反馈与可操作指标，用冷酷数据检验最初假设，拒绝沉没成本护短。",
        "mentor_role": "冷酷信号裁判",
    },
    {
        "stage_num": 6,
        "name": "双环复盘、知识复利与扩展/日落门控 (Retrospective, Compounding & Sunset)",
        "short_name": "双环复利",
        "en_name": "Retrospective, Compounding & Sunset",
        "goal": "完成 Chris Argyris 双环学习、校准个人 RCF 估算参数，并将文档与 Q&A 沉淀进全局 Hybrid RAG 实现复利。",
        "mentor_role": "双环学习导师",
    },
]

STAGE_CHECKLIST_ITEMS: list[dict[str, Any]] = [
    # Stage 1
    {
        "stage_num": 1,
        "code": "S1-01",
        "sort_order": 1,
        "check_type": "Read-Do",
        "title": "过去行为非引导事实（Mom Test）",
        "guidance_tip": "你是否核验过目标用户（或你自己）在过去 30 天内为该痛点真实付出的时间、金钱或替代方案成本，而非询问“你会用吗”？",
        "blindspot_trap": "客套谎言陷阱：问“我的点子好不好”只会收获礼貌赞美与虚假阳性信号。",
        "evidence_required": "至少 3 条过去行为记录、访谈纪要或真实时间/开销流水引用。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 1,
        "code": "S1-02",
        "sort_order": 2,
        "check_type": "Do-Confirm",
        "title": "非虚荣信号核对",
        "guidance_tip": "支撑立项的依据是否排除了点赞、浏览量、他人夸奖或 AI 鼓励，而是基于真实的行动承诺或痛点频率？",
        "blindspot_trap": "虚荣指标自嗨：把“AI 说这是好点子”或朋友圈点赞误当成需求成立。",
        "evidence_required": "量化痛点发生频率（如每周耗时 >= 3h）或预售/意向承诺证明。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 1,
        "code": "S1-03",
        "sort_order": 3,
        "check_type": "Do-Confirm",
        "title": "现有替代方案拆解",
        "guidance_tip": "你是否列出当前解决该痛点的 2–3 种既有工具/做法，并指出它们具体哪里不够用？",
        "blindspot_trap": "重造轮子偏误：忽视成熟免费工具，只因“自己想写”而立项。",
        "evidence_required": "竞品/替代方案对比简表（含切换成本与差异化点）。",
        "gate_severity": "WARNING",
        "is_critical_gate": 0,
    },
    {
        "stage_num": 1,
        "code": "S1-04",
        "sort_order": 4,
        "check_type": "Do-Confirm",
        "title": "遗憾最小化与真实动机",
        "guidance_tip": "用 1 句话说明：若 3 年后未做此事是否遗憾？此项目是源自真实内在/收益需求，还是单纯逃避当前棘手任务？",
        "blindspot_trap": "逃避型立项（Procrastination Project）：用开新坑来逃避主业或现有项目的困难阶段。",
        "evidence_required": "动机陈述 + 当前所有阻塞中旧项目的状态说明。",
        "gate_severity": "WARNING",
        "is_critical_gate": 0,
    },
    {
        "stage_num": 1,
        "code": "S1-05",
        "sort_order": 5,
        "check_type": "Read-Do",
        "title": "最低可用精力与 WIP 基线",
        "guidance_tip": "核对当前在途活跃项目数（Active Doing WIP）与每周真实可用峰值精力块（90 分钟块），确认有空槽接纳探索？",
        "blindspot_trap": "精力幻觉：以为每天下班后都能连续高效工作 4 小时。",
        "evidence_required": "近 7 天精力自评均值与现有活跃 WIP 清单（<= 2）。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 1,
        "code": "S1-06",
        "sort_order": 6,
        "check_type": "Do-Confirm",
        "title": "48 小时低成本探针定义",
        "guidance_tip": "是否能在不写重型系统/不花大钱的前提下，定义一个 48 小时内可完成的最小验证动作？",
        "blindspot_trap": "先建设后验证：还没确认有人需要，先花两周搭环境、设计 Logo。",
        "evidence_required": "1 个 48 小时探针行动描述及成功/淘汰阈值。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 1,
        "code": "S1-07",
        "sort_order": 7,
        "check_type": "Do-Confirm",
        "title": "Stage 1 决策快照（Decision Journal）",
        "guidance_tip": "是否已记录本次探索立项的初始假设、主观成功概率及复盘观察窗口？",
        "blindspot_trap": "后见之明重构：两周后失败时忘记最初到底在赌什么假设。",
        "evidence_required": "绑定决策记录 ID 或初始假设文本。",
        "gate_severity": "WARNING",
        "is_critical_gate": 0,
    },
    # Stage 2
    {
        "stage_num": 2,
        "code": "S2-01",
        "sort_order": 1,
        "check_type": "Read-Do",
        "title": "至少 3 个互斥方案比选",
        "guidance_tip": "是否将单一想法拆解出至少 2–3 个互斥备选（含“轻量 MVP / 借用现成工具 / 暂缓”），并通过加权决策矩阵评估？",
        "blindspot_trap": "单选项伪决策（Whether-or-Not Trap）：只盯着“做不做 A”，忽略“用 20% 成本替代 A”的方案 B。",
        "evidence_required": "weighted_decision_matrix 输出记录，含至少 3 个备选方案及权重说明。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 2,
        "code": "S2-02",
        "sort_order": 2,
        "check_type": "Read-Do",
        "title": "Bezos Type 1 / Type 2 可逆性定级",
        "guidance_tip": "本方案是否涉及不可逆投入（大额资金锁定、辞职、长期合约、不可逆架构绑定）？若 reversibility <= 4.0，是否已强制降级为可逆探针？",
        "blindspot_trap": "把单向门当双向门：在未验证期押注不可逆成本，导致无法体面退出。",
        "evidence_required": "risk_roi_evaluator 评估结果，含 reversibility 分值与 door_type 标签。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 2,
        "code": "S2-03",
        "sort_order": 3,
        "check_type": "Read-Do",
        "title": "Gary Klein 事前验尸（Pre-Mortem）",
        "guidance_tip": "假设 3 个月后本项目彻底失败并烂尾，最可能的 3 个死因是什么（技术/精力/需求/外部依赖）？",
        "blindspot_trap": "内部视角盲目乐观：假设全程零卡点、零突发干扰。",
        "evidence_required": "3 条具体失败情景及对应前置缓解动作。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 2,
        "code": "S2-04",
        "sort_order": 4,
        "check_type": "Do-Confirm",
        "title": "非核心范围削减清单（Not-To-Do List）",
        "guidance_tip": "是否明确写出了“第一期绝对不做”的至少 3 项功能/欲望，锁定单一主闭环？",
        "blindspot_trap": "范围蔓延（Scope Creep）：顺手加上账号体系、多端同步、复杂皮肤把 MVP 拖死。",
        "evidence_required": "Not-To-Do 排除清单（>= 3 项）及唯一核心主流程描述。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 2,
        "code": "S2-05",
        "sort_order": 5,
        "check_type": "Do-Confirm",
        "title": "杠铃策略硬止损线（Stop-Loss Gate）",
        "guidance_tip": "是否在行动计划中设好了明确的时间盒、精力块上限与“自动终止/转型阈值”？",
        "blindspot_trap": "无止损漂移：投入远超预期却因为“快做好了”无限加仓。",
        "evidence_required": "stop_loss_gates 配置（包含 timebox_days, max_peak_blocks, kill_threshold）。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 2,
        "code": "S2-06",
        "sort_order": 6,
        "check_type": "Do-Confirm",
        "title": "认知强制函数（用户先验假设）",
        "guidance_tip": "在查看 AI 最终裁决前，你是否独立写下了自己的首选方案与最大顾虑？",
        "blindspot_trap": "自动化偏误（Automation Bias）：直接采纳 AI 看似工整的推荐而放弃独立审视。",
        "evidence_required": "非空 user_prior_hypothesis 字段记录。",
        "gate_severity": "WARNING",
        "is_critical_gate": 0,
    },
    {
        "stage_num": 2,
        "code": "S2-07",
        "sort_order": 7,
        "check_type": "Do-Confirm",
        "title": "依赖可行性与硬前置核验",
        "guidance_tip": "所有关键外部资源（API 权限、硬件采购、关键协作人时间、资金）是否已确认可得且无隐性长阻塞？",
        "blindspot_trap": "隐形阻塞假设：做完 80% 才发现核心接口根本不对外开放。",
        "evidence_required": "关键外部依赖可用性核对证明或本地替代方案。",
        "gate_severity": "WARNING",
        "is_critical_gate": 0,
    },
    # Stage 3
    {
        "stage_num": 3,
        "code": "S3-01",
        "sort_order": 1,
        "check_type": "Read-Do",
        "title": "里程碑 DAG 无环与粒度拆解",
        "guidance_tip": "所有阶段任务是否已拆解为可验证里程碑（单节点 <= 8h 或 <= 4 个精力块），且前置依赖无环路？",
        "blindspot_trap": "巨无霸黑箱节点：把“完成后端开发（40小时）”当成一个节点，无法监控进度与缓冲。",
        "evidence_required": "拓扑校验通过的 DAG 节点表（含 predecessors 与可交付物定义）。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 3,
        "code": "S3-02",
        "sort_order": 2,
        "check_type": "Read-Do",
        "title": "PERT 三点估算与 RCF 校准",
        "guidance_tip": "每个关键任务是否已填写 (O, M, P) 三点估算（禁止 P = M），并应用个人历史偏差系数 alpha_rcf 校准？",
        "blindspot_trap": "规划谬误（Inside View）：只填最顺利情况下的耗时，完全忽略调试与返工。",
        "evidence_required": "所有节点含 o_days, m_days, p_days（满足 P > M）及校准后 D_i。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 3,
        "code": "S3-03",
        "sort_order": 3,
        "check_type": "Do-Confirm",
        "title": "关键路径与 CCPM 缓冲计算",
        "guidance_tip": "系统是否已算清 TF = 0 关键路径、Newbold RSEM 项目缓冲（PB）与非关键支线缓冲？",
        "blindspot_trap": "缓冲分散浪费：把安全时间留在每一步内部，触发学生综合征拖到最后一天。",
        "evidence_required": "关键路径节点列表、PB 数值与 Fever Chart 初始基线。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 3,
        "code": "S3-04",
        "sort_order": 4,
        "check_type": "Read-Do",
        "title": "精力峰值窗口匹配（BRAC / Chronotype）",
        "guidance_tip": "关键路径上的所有 cognitive_load = high 节点，是否已分配到个人黄金 90 分钟块内，且滚动 7 天未超容？",
        "blindspot_trap": "虚假排期：把高强度架构/写代码排在加班后 KSS >= 7 的深夜低谷期。",
        "evidence_required": "精力容量校验通过（energy_bottleneck_nodes == [] 或已显式削峰）。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 3,
        "code": "S3-05",
        "sort_order": 5,
        "check_type": "Do-Confirm",
        "title": "阶段交付物与验收标准前置（DoD）",
        "guidance_tip": "每个关键里程碑是否写明了可客观验收的“完成定义（Definition of Done）”？",
        "blindspot_trap": "模糊完工：写了 3 天代码却说不清怎样算“这一步真正跑通”。",
        "evidence_required": "每个关键节点绑定的可验证 DoD / 测试指令 / 产物链接。",
        "gate_severity": "WARNING",
        "is_critical_gate": 0,
    },
    {
        "stage_num": 3,
        "code": "S3-06",
        "sort_order": 6,
        "check_type": "Do-Confirm",
        "title": "历史经验 RAG 检索防重踩坑",
        "guidance_tip": "是否已通过 Hybrid RAG 检索过往相似项目/问答记录，确认未重复设计已证伪的架构方案？",
        "blindspot_trap": "记忆断层：半年前在旧项目踩过的坑，在新项目重新掉进去。",
        "evidence_required": "至少 1 次检索记录或显式标注“无历史相似冲突”。",
        "gate_severity": "WARNING",
        "is_critical_gate": 0,
    },
    {
        "stage_num": 3,
        "code": "S3-07",
        "sort_order": 7,
        "check_type": "Do-Confirm",
        "title": "止损日期写入日历与触发器",
        "guidance_tip": "Stage 3 完成后预期的第一个 MVP 里程碑与 Stop-Loss 检查日是否已固定？",
        "blindspot_trap": "无限期推迟交付：只有开发任务列表，没有硬检查日期。",
        "evidence_required": "明确的 target_mvp_date 与 stop_loss_review_date。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    # Stage 4
    {
        "stage_num": 4,
        "code": "S4-01",
        "sort_order": 1,
        "check_type": "Read-Do",
        "title": "全局个人 WIP 硬上限合规",
        "guidance_tip": "当前处于 Doing 状态的活跃项目是否 <= 2（且同时推进的高认知任务是否 <= 1）？",
        "blindspot_trap": "并发自杀（Weinberg 损耗）：同时开 3 个项目写代码，80% 脑力耗死在上下文切换与注意力残留上。",
        "evidence_required": "系统 WIP 计数快照（active_high_load_tasks <= 1 且 active_projects <= 2）。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 4,
        "code": "S4-02",
        "sort_order": 2,
        "check_type": "Do-Confirm",
        "title": "Fever Chart 缓冲健康检查",
        "guidance_tip": "检查当前关键链完成率与项目缓冲消耗率，是否未落入 Red Zone？若已入 Red Zone，是否已执行降范围/救火决策？",
        "blindspot_trap": "鸵鸟效应：缓冲早已耗光却假装进度正常，直到截止日才崩溃。",
        "evidence_required": "当前 Fever Chart 坐标与区域状态（若为 RED，需附带调整决策 ID）。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 4,
        "code": "S4-03",
        "sort_order": 3,
        "check_type": "Do-Confirm",
        "title": "90/20 超日节律与恢复合规",
        "guidance_tip": "连续执行高脑力块后是否落实了 15–20 分钟非屏幕恢复（而非刷手机）？KSS >= 7 时是否已停写核心逻辑？",
        "blindspot_trap": "肾上腺素硬扛：靠咖啡和意志力硬熬低谷期，结果制造出大量隐蔽 Bug，次日还得返工。",
        "evidence_required": "本阶段精力遥测记录（无连续 > 3 块未休息的透支记录，或已触发低谷批处理）。",
        "gate_severity": "WARNING",
        "is_critical_gate": 0,
    },
    {
        "stage_num": 4,
        "code": "S4-04",
        "sort_order": 4,
        "check_type": "Do-Confirm",
        "title": "反过早优化与反镀金核验",
        "guidance_tip": "本期开发是否仅覆盖了 Stage 2 锁定的核心闭环，未擅自引入未要求的抽象层、微优化或炫技功能？",
        "blindspot_trap": "工程虚荣（Gold Plating）：核心流程还没跑通，先花两天重构通用插件引擎。",
        "evidence_required": "产物变更对比 Stage 2 Scope Spec 的一致性自检说明。",
        "gate_severity": "WARNING",
        "is_critical_gate": 0,
    },
    {
        "stage_num": 4,
        "code": "S4-05",
        "sort_order": 5,
        "check_type": "Read-Do",
        "title": "关键路径端到端冒烟验证",
        "guidance_tip": "MVP 核心闭环是否已经在真实输入下从头跑到尾，而非只靠 mock 数据或脑补“应该能通”？",
        "blindspot_trap": "Mock 幻觉：单元测试全绿，但真实环境一连就挂。",
        "evidence_required": "真实端到端运行日志、截图或测试输出报告。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 4,
        "code": "S4-06",
        "sort_order": 6,
        "check_type": "Do-Confirm",
        "title": "未决阻塞项显式归因与升级",
        "guidance_tip": "若有节点卡住超过 1 个时间盒（如 > 2 个精力块无进展），是否已将其标为 Blocked 并求助或切换替代路径？",
        "blindspot_trap": "硬磕死胡同：在一个非关键细节上死磕 6 小时不求助、不绕路。",
        "evidence_required": "卡点记录或 Blocked 清理状态证明。",
        "gate_severity": "WARNING",
        "is_critical_gate": 0,
    },
    {
        "stage_num": 4,
        "code": "S4-07",
        "sort_order": 7,
        "check_type": "Do-Confirm",
        "title": "MVP 可交付包就绪",
        "guidance_tip": "是否生成了可供真实用户/自己真实环境试用的最小可用交付物（链接/安装包/演示脚本）？",
        "blindspot_trap": "永久 99% 状态：代码在本地电脑里躺着，永远差一点“还没准备好给人看”。",
        "evidence_required": "可访问的部署地址、本地构建产物或录屏/文档路径。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    # Stage 5
    {
        "stage_num": 5,
        "code": "S5-01",
        "sort_order": 1,
        "check_type": "Read-Do",
        "title": "可操作指标（Actionable Metrics）采集",
        "guidance_tip": "是否采集到了真实使用留存、核心任务耗时缩短率、故障率或真实付费/转化，而非总点击量或赞美？",
        "blindspot_trap": "虚荣指标遮眼：因为有 50 个点击就宣布成功，却没人用第二次。",
        "evidence_required": "实测指标对比表（对比 Stage 2 预设成功阈值）。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 5,
        "code": "S5-02",
        "sort_order": 2,
        "check_type": "Do-Confirm",
        "title": "预设止损线（Stop-Loss Gate）对照",
        "guidance_tip": "将当前实测数据直接对照 Stage 2 写死的 kill_threshold，是否真实达标而非事后临时篡改及格线？",
        "blindspot_trap": "移动球门柱（Moving the Goalposts）：结果不达标时偷偷改口说“其实这不算核心指标”。",
        "evidence_required": "Stage 2 Stop-Loss 原文引用 vs 本期实测值对照记录。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 5,
        "code": "S5-03",
        "sort_order": 3,
        "check_type": "Do-Confirm",
        "title": "真实失败/异常日志审计",
        "guidance_tip": "试用期间暴露的所有异常、用户卡顿或个人放弃使用的真实断点，是否已按严重度客观归档？",
        "blindspot_trap": "幸存者与确认偏误：只记住别人夸的 1 句话，过滤掉 5 个静默流失者的困惑。",
        "evidence_required": "异常/流失/摩擦清单（至少记录 Top 3 真实阻力）。",
        "gate_severity": "WARNING",
        "is_critical_gate": 0,
    },
    {
        "stage_num": 5,
        "code": "S5-04",
        "sort_order": 4,
        "check_type": "Do-Confirm",
        "title": "精力 ROI 投入产出评估",
        "guidance_tip": "统计本阶段累计消耗的峰值精力块与真实产出价值，单位精力 ROI 是否满足继续放大的门槛？",
        "blindspot_trap": "高耗低产疲劳战：产品勉强能用，但维护它每周要榨干你 80% 业余精力。",
        "evidence_required": "实际消耗精力块总计 vs 产出价值评分（risk_roi_evaluator 复算）。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 5,
        "code": "S5-05",
        "sort_order": 5,
        "check_type": "Do-Confirm",
        "title": "Decision Journal 盲测对账",
        "guidance_tip": "遮蔽最终成败情绪，回看 Stage 1/2 留存的假设与概率预测：哪些预测准确？哪些错得离谱？",
        "blindspot_trap": "结果偏误（Resulting）：靠运气蒙对就觉得过程完美，或因外部黑天鹅否定合理决策。",
        "evidence_required": "假设-结果逐条对照笔记。",
        "gate_severity": "WARNING",
        "is_critical_gate": 0,
    },
    {
        "stage_num": 5,
        "code": "S5-06",
        "sort_order": 6,
        "check_type": "Read-Do",
        "title": "下一步路径裁决（Scale / Iterate / Kill）",
        "guidance_tip": "基于实证数据，调用决策引擎明确裁定下一轮是放大投入、局部回炉重构还是体面终止？",
        "blindspot_trap": "僵尸维持：既不放大也不终止，把半死不活的项目无限期挂在待办里耗心神。",
        "evidence_required": "裁决记录 ID 与下一步明确结论。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 5,
        "code": "S5-07",
        "sort_order": 7,
        "check_type": "Do-Confirm",
        "title": "用户/外部真实反馈原文归档",
        "guidance_tip": "是否保留了至少 3 条未经修饰的原始反馈记录（用于后续 RAG 检索）？",
        "blindspot_trap": "二次转述失真：只存自己总结的漂亮结论，丢失原始语境。",
        "evidence_required": "原始反馈文档/问答记录入库确认。",
        "gate_severity": "WARNING",
        "is_critical_gate": 0,
    },
    # Stage 6
    {
        "stage_num": 6,
        "code": "S6-01",
        "sort_order": 1,
        "check_type": "Read-Do",
        "title": "RCF 实际工期偏差回写",
        "guidance_tip": "是否已核对关键里程碑的“实际耗时 vs PERT 估算耗时”，并将偏差率回写个人 RCF 基准库？",
        "blindspot_trap": "永远从零估算：每次做完项目不记账，下一个项目继续低估 50%。",
        "evidence_required": "实际/估算比值汇总数据，更新个人 RCF 系数基准。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 6,
        "code": "S6-02",
        "sort_order": 2,
        "check_type": "Read-Do",
        "title": "Chris Argyris 双环学习追问",
        "guidance_tip": "除了修补表面动作（单环），你是否追问并改写了一项底层规则（如选题标准、精力分配上限、选型偏好）？",
        "blindspot_trap": "纯单环自我感动：每次复盘都写“下次要更自律/更抓紧”，从不改系统约束。",
        "evidence_required": "至少 1 条可执行的“系统级/个人准则更新（Rule Update）”。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 6,
        "code": "S6-03",
        "sort_order": 3,
        "check_type": "Do-Confirm",
        "title": "跨阶段关键经验与反模式萃取",
        "guidance_tip": "本项目最值得复用的 1 个模式与最痛的 1 个反模式，是否已写成带标签的独立复盘文档？",
        "blindspot_trap": "经验随记忆蒸发：项目一结束文档就吃灰，半年后完全想不起细节。",
        "evidence_required": "结构化复盘 Markdown 提交记录（已分块索引进 RAG）。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 6,
        "code": "S6-04",
        "sort_order": 4,
        "check_type": "Do-Confirm",
        "title": "精力恢复与认知卸载审计",
        "guidance_tip": "项目收尾后，你是否评估了累计疲劳负债并安排了足够的恢复窗口再开启下一高脑力周期？",
        "blindspot_trap": "连续过劳透支：一个项目刚结束立刻无缝冲进下一个，导致中期崩盘。",
        "evidence_required": "收尾精力评估状态（KSS/恢复期排期确认）。",
        "gate_severity": "WARNING",
        "is_critical_gate": 0,
    },
    {
        "stage_num": 6,
        "code": "S6-05",
        "sort_order": 5,
        "check_type": "Do-Confirm",
        "title": "沉没成本清理与优雅日落（Sunset）",
        "guidance_tip": "若裁决为 KILL 或 HOLD，是否已明确归档代码/文档、取消无用订阅、彻底从 Active WIP 移除？",
        "blindspot_trap": "心理账本残留：名义上放弃了，心里和桌面还挂着“有空再搞”，持续制造隐形内疚。",
        "evidence_required": "状态确认及 WIP 清零证明。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
    {
        "stage_num": 6,
        "code": "S6-06",
        "sort_order": 6,
        "check_type": "Do-Confirm",
        "title": "可复用资产剥离（Compounding Assets）",
        "guidance_tip": "是否有可抽离为通用模板、脚手架或清单的资产，使下次同类项目启动成本降低？",
        "blindspot_trap": "每次从零造轮子：所有心血锁死在一个死项目里无法迁移。",
        "evidence_required": "资产路径列表或“无可剥离资产”显式声明。",
        "gate_severity": "WARNING",
        "is_critical_gate": 0,
    },
    {
        "stage_num": 6,
        "code": "S6-07",
        "sort_order": 7,
        "check_type": "Do-Confirm",
        "title": "Hybrid RAG 语料质量抽检",
        "guidance_tip": "在全局知识检索中搜索本项目核心关键词，确认阶段文档与归档 Q&A 均能被精确命中并正确引用行号？",
        "blindspot_trap": "只写不查（Write-Only Graveyard）：存了一堆文档但因标题混乱或未入库，根本检索不到。",
        "evidence_required": "1 次实际 RAG 检索命中验证日志或返回的 chunk_id。",
        "gate_severity": "BLOCKING",
        "is_critical_gate": 1,
    },
]

assert len(STAGE_CHECKLIST_ITEMS) == 42, "Canonical checklist must contain exactly 42 items."


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _extract_markdown_title(content: str, fallback: str) -> str:
    for line in (content or "").splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()[:120]
    return fallback


def _count_words(text: str) -> int:
    return len((text or "").split())


def sync_workspace_docs(
    conn: sqlite3.Connection,
    docs_dir: str | Path | None = None,
) -> dict[str, int]:
    """Idempotently ingest d:\\dev\\personal\\docs\\**\\*.md into global documents & RAG index."""
    resolved_dir = Path(
        docs_dir
        or os.environ.get("PERSONAL_DOCS_DIR")
        or DEFAULT_DOCS_DIR
    ).resolve()

    if not resolved_dir.exists() or not resolved_dir.is_dir():
        total = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        return {"synced_count": 0, "skipped_count": 0, "total_docs": int(total)}

    md_files = sorted(resolved_dir.rglob("*.md"))
    synced_count = 0
    skipped_count = 0
    now_ts = _now_iso()

    for md_path in md_files:
        try:
            content = md_path.read_text(encoding="utf-8")
        except OSError:
            continue

        rel_sub = md_path.relative_to(resolved_dir).as_posix()
        source_ref = f"docs/{rel_sub}"
        content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
        title = _extract_markdown_title(content, md_path.stem)
        word_count = _count_words(content)

        existing = conn.execute(
            """
            SELECT id, content_hash
            FROM documents
            WHERE project_id IS NULL AND source_ref = ?
            """,
            (source_ref,),
        ).fetchone()

        if existing is not None:
            doc_id = existing[0]
            old_hash = existing[1]
            if old_hash == content_hash:
                # Ensure chunks exist if somehow cleared
                has_chunks = conn.execute(
                    "SELECT 1 FROM rag_chunks WHERE source_type = 'doc' AND source_id = ? LIMIT 1",
                    (doc_id,),
                ).fetchone()
                if has_chunks is not None:
                    skipped_count += 1
                    continue

            conn.execute(
                """
                UPDATE documents
                SET title = ?, doc_type = 'research', content = ?, word_count = ?,
                    content_hash = ?, updated_at = ?
                WHERE id = ?
                """,
                (title, content, word_count, content_hash, now_ts, doc_id),
            )
            rag_engine.index_document_chunks(
                conn,
                doc_id=doc_id,
                title=title,
                content=content,
                project_id=None,
                stage_num=0,
                created_at=now_ts,
            )
            synced_count += 1
        else:
            doc_id = f"doc_{uuid.uuid4().hex[:12]}"
            tags_json = json.dumps(["5000-days", "research", "theory"], ensure_ascii=False)
            conn.execute(
                """
                INSERT INTO documents (
                    id, project_id, stage_num, title, doc_type, content, source_ref,
                    tags_json, word_count, content_hash, created_at, updated_at
                ) VALUES (?, NULL, 0, ?, 'research', ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc_id,
                    title,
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
                project_id=None,
                stage_num=0,
                created_at=now_ts,
            )
            synced_count += 1

    total = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    return {
        "synced_count": synced_count,
        "skipped_count": skipped_count,
        "total_docs": int(total),
    }


def seed_project_checklists(conn: sqlite3.Connection, project_id: str) -> None:
    """Populate the 42 canonical checklist items for a newly created project."""
    for item in STAGE_CHECKLIST_ITEMS:
        chk_id = f"chk_{uuid.uuid4().hex[:12]}"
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
                item["stage_num"],
                item["code"],
                item["sort_order"],
                item["check_type"],
                item["title"],
                item["guidance_tip"],
                item["blindspot_trap"],
                item["evidence_required"],
                item["gate_severity"],
                item["is_critical_gate"],
            ),
        )


def seed_starter_workflow(conn: sqlite3.Connection, project_id: str) -> list[str]:
    """Populate a crisp 6-node starter PERT/CCPM DAG for a project."""
    now_ts = _now_iso()
    n1 = f"wf_{uuid.uuid4().hex[:12]}"
    n2 = f"wf_{uuid.uuid4().hex[:12]}"
    n3 = f"wf_{uuid.uuid4().hex[:12]}"
    n4 = f"wf_{uuid.uuid4().hex[:12]}"
    n5 = f"wf_{uuid.uuid4().hex[:12]}"
    n6 = f"wf_{uuid.uuid4().hex[:12]}"

    starter_nodes = [
        (
            n1, 1, "Mom Test 真实痛点访谈与行为核验",
            "采集过去 30 天真实时间/金钱痛点证据，完成 48 小时探针验证。",
            2.0, 1.5, 2.0, 3.5, 1.35, "medium", 2, 5, "done", [],
        ),
        (
            n2, 2, "Type 1/2 可逆性边界与 Not-To-Do 收敛",
            "输出 >=3 个互斥方案对比，锁定 MVP 最小闭环与 14 天止损线。",
            2.5, 1.5, 2.5, 4.0, 1.35, "high", 3, 7, "in_progress", [n1],
        ),
        (
            n3, 3, "关键路径排期与黄金精力块对齐",
            "拆解里程碑 DAG，校准 RCF 工期，确保高认知任务落在每日峰值精力块。",
            2.0, 1.0, 2.0, 3.0, 1.35, "medium", 2, 5, "todo", [n2],
        ),
        (
            n4, 3, "并行支线：参考类资料与替代工具梳理",
            "整理现有工具短板与防坑检索记录，为 MVP 省去重复造轮子成本。",
            1.5, 1.0, 1.5, 2.5, 1.25, "low", 1, 3, "todo", [n1],
        ),
        (
            n5, 4, "核心闭环 MVP 构建与端到端冒烟",
            "在严格 WIP<=2 约束下交付最小可用核心闭环并完成真实输入验证。",
            5.0, 3.0, 5.0, 9.0, 1.35, "high", 4, 8, "todo", [n3, n4],
        ),
        (
            n6, 5, "实证数据复盘与 Go/Iterate/Kill 裁决",
            "对照 Stage 2 止损线核验真实留存与单位精力 ROI。",
            2.0, 1.0, 2.0, 3.5, 1.35, "medium", 2, 6, "todo", [n5],
        ),
    ]

    for (
        nid, stage_num, title, desc, dur, o_d, m_d, p_d, rcf, cog, blocks, ecost, status, deps
    ) in starter_nodes:
        conn.execute(
            """
            INSERT INTO workflow_nodes (
                id, project_id, stage_num, title, description,
                duration_days, o_days, m_days, p_days, actual_days, rcf_multiplier,
                cognitive_load, required_peak_blocks, energy_cost, status,
                dependencies_json, owner_note, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, '', ?, ?)
            """,
            (
                nid, project_id, stage_num, title, desc,
                dur, o_d, m_d, p_d, rcf, cog, blocks, ecost, status,
                json.dumps(deps), now_ts, now_ts,
            ),
        )
    return [n1, n2, n3, n4, n5, n6]


def ensure_demo_seed(conn: sqlite3.Connection) -> dict[str, Any]:
    """Idempotently seed 1 starter energy log + 1 starter project ONLY when DB has 0 projects and 0 energy logs."""
    proj_count = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
    energy_count = conn.execute("SELECT COUNT(*) FROM energy_logs").fetchone()[0]

    if proj_count > 0 or energy_count > 0:
        return {"seeded": False, "project_id": None}

    now_ts = _now_iso()
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    eng_id = f"eng_{uuid.uuid4().hex[:12]}"
    conn.execute(
        """
        INSERT INTO energy_logs (
            id, log_date, physical_energy, mental_focus, emotional_calm,
            sleep_hours, cognitive_load, deep_work_hours, mood_tag, notes, created_at
        ) VALUES (?, ?, 7, 8, 7, 7.5, 5, 3.5, 'steady', ?, ?)
        """,
        (eng_id, today_str, "精力基线校准：保持每日 2 个 90 分钟高认知黄金块，避免低谷硬扛。", now_ts),
    )

    prj_id = f"prj_{uuid.uuid4().hex[:12]}"
    conn.execute(
        """
        INSERT INTO projects (
            id, title, vision, not_do_list, status, current_stage,
            target_days, energy_requirement, priority_rank, created_at, updated_at
        ) VALUES (?, ?, ?, ?, 'active', 2, 60, 'medium', 1, ?, ?)
        """,
        (
            prj_id,
            "5000天个人知识复利工作台",
            "在未来 60 天内验证并交付最小可用的个人项目与精力节律工作台，让每次复盘沉淀为可检索复利资产。",
            "1. 不做多端原生 App\n2. 不做复杂社交与团队协作\n3. 不引入外部重型向量数据库",
            now_ts,
            now_ts,
        ),
    )

    seed_project_checklists(conn, prj_id)
    seed_starter_workflow(conn, prj_id)

    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    sample_content = (
        "# Stage 1 痛点行为证据摘要\n"
        "- 过去 30 天内因同时开启 4 个并行想法，导致注意力残留严重，其中 2 个项目在 Stage 2 前停滞。\n"
        "- 实测每日可用黄金 90 分钟专注块仅为 2 块，必须将活跃项目控制在 3 个以内并设置 14 天止损线。\n"
    )
    content_hash = hashlib.sha256(sample_content.encode("utf-8")).hexdigest()
    conn.execute(
        """
        INSERT INTO documents (
            id, project_id, stage_num, title, doc_type, content, source_ref,
            tags_json, word_count, content_hash, created_at, updated_at
        ) VALUES (?, ?, 1, ?, 'note', ?, 'starter_stage1_evidence.md', ?, ?, ?, ?, ?)
        """,
        (
            doc_id,
            prj_id,
            "Stage 1 痛点行为证据与精力约束记录",
            sample_content,
            json.dumps(["mom-test", "wip", "energy"], ensure_ascii=False),
            _count_words(sample_content),
            content_hash,
            now_ts,
            now_ts,
        ),
    )
    rag_engine.index_document_chunks(
        conn,
        doc_id=doc_id,
        title="Stage 1 痛点行为证据与精力约束记录",
        content=sample_content,
        project_id=prj_id,
        stage_num=1,
        created_at=now_ts,
    )

    return {"seeded": True, "project_id": prj_id}
