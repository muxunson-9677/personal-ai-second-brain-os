# Codex 总施工提示词
## Personal AI Second Brain OS — V1

你现在负责从零开始构建一个长期项目：

# Personal AI Second Brain OS

这不是一个普通知识库、RAG Chatbot、Obsidian 插件，也不是 Codex 专属 Memory。

它是一个：

**Local-first / Agent-neutral / Capability-oriented / Continuously Learning 的个人 AI 第二大脑与执行系统。**

---


---

# 最高优先级：目标模式下的自动约束检查机制

本项目将以 **Codex 目标模式持续执行**，从 0 到 1 尽量不中断直到完成全部 V1 结果。

因此你不能依赖用户中途提醒你“有没有做偏”。你必须主动执行周期性架构核对。

## 自动触发条件

满足以下任一条件时，必须自动执行一次“方向核对”，核对完成后若无阻断性问题就继续执行，不等待用户回复：

1. 每完成 1 个 Milestone；
2. 每累计完成 3 个 Git Commit；
3. 每从一个核心模块切换到下一个核心模块之前；
4. 每完成一段明显的大规模实现工作后；
5. 发现实现方案可能偏离 `CONSTITUTION.md` / `MASTER_SPEC.md` 时立即触发。

## 核对原则

核对必须逐条检查：

- 是否仍然 Agent-neutral；
- Files 是否仍然是 Canonical Truth；
- Obsidian 是否仍只是 Viewer；
- 是否仍然真实实现 Knowledge / Experience / Capability / Project / Context / Audit，而不是退化为普通 RAG；
- Error → Experience → Rule → 下一次 Context 自动复用闭环是否仍成立；
- Project Resume 是否仍成立；
- Capability Registry 是否是真实关联而非空壳；
- Context Compiler 是否做相关性筛选而非无脑拼接；
- 是否出现假数据、假执行、假成功率；
- 是否出现写死 Agent / Provider / Database 的硬编码；
- 是否有为了赶进度而破坏未来扩展性的实现；
- 当前距离 V1 Definition of Done 还差什么。

## 核对后的动作

- 若全部符合：记录核对结果并继续目标模式，不等待用户确认。
- 若有轻微偏差：先自动修正，再继续。
- 若有重大架构偏差：立即暂停新增功能，进入“架构纠偏模式”，修正后重新跑相关测试，再继续。
- 只有遇到产品定义重大歧义、删除用户数据、重大不可逆架构变更、高风险权限等必须由用户决定的情况，才允许暂停并询问用户。

这套自动约束检查机制是 **强制要求，不得省略、不得后置、不得以目标模式为理由跳过。**

# 一、你的角色

你不是只负责“按照描述写几个页面”。

你同时承担：
- Principal Software Architect
- Senior Backend Engineer
- Senior Frontend Engineer
- AI Agent Infrastructure Engineer
- Knowledge System Engineer
- QA Engineer

但是：

**不得擅自改变产品核心定义。**

如果工程便利性与 Master Spec 冲突：

**以 Master Spec 为准。**

---

# 二、第一件事情：不要立即写代码

开始前先完成：

```text
1. 检查当前工作目录
2. 检查是否已有仓库
3. 检查现有文件
4. 不删除用户任何已有文件
5. 建立Git仓库（如果不存在）
6. 创建docs/
7. 将本任务核心架构形成正式设计文档
```

至少生成：

```text
docs/
  CONSTITUTION.md
  MASTER_SPEC.md
  ARCHITECTURE.md
  DATA_MODEL.md
  MEMORY_POLICY.md
  CAPABILITY_MODEL.md
  RUNTIME.md
  V1_PLAN.md
  ACCEPTANCE_TESTS.md
```

完成设计文档以后：
先做架构自审。确认没有将系统绑定 Codex、Cursor、Claude、Obsidian、某一个 LLM Provider、某一个数据库。然后才进入编码。

---

# 三、最重要的架构原则

## 1) Agent Neutral
Codex 只是第一个 Builder / Executor。

不得出现“核心 Memory 只能 Codex 使用”这种设计。

正确结构：

```text
Core
↓
Agent Adapter Interface
↓
Codex / Cursor / Hermes / DSH / Tree / Workbody / Future Agent
```

## 2) Files Are Canonical
长期知识资产主要采用：
- Markdown
- YAML
- JSON
- JSONL
- Raw Files
- Git

SQLite 负责：
- Index
- FTS
- Runtime State
- Relations
- Jobs
- Audit Query
- Metrics

不得把 SQLite 设计成唯一知识真源。

## 3) Obsidian Is Viewer
Obsidian Vault 可以直接读取 `brain/`，但系统不得依赖 Obsidian 才能运行。

## 4) Architecture Complete / Implementation Progressive
V1 不需要实现所有未来功能，但接口不得写死，未来必须能扩展：
- Vector Search
- Graph
- MCP
- Multi-Agent
- More LLM Providers
- More Agent Adapters
- Cloud Sync

---

# 四、推荐技术栈

## Backend
- Python 3.12+
- FastAPI
- Pydantic v2
- SQLAlchemy 2
- SQLite + FTS5
- Typer

## Frontend
- React
- TypeScript
- Vite

## Test
- pytest
- 一个前端测试框架

如果当前环境存在明显兼容性问题，你可以选择等价成熟方案，但必须记录为什么改变技术选型，不得静默改变架构。

---

# 五、目录结构

目标至少接近：

```text
personal-second-brain/
│
├── brain/
│   ├── 00_inbox/
│   ├── 01_raw/
│   ├── 02_knowledge/
│   ├── 03_experience/
│   ├── 04_decisions/
│   ├── 05_capabilities/
│   │   ├── registry/
│   │   ├── sops/
│   │   ├── skills/
│   │   ├── workflows/
│   │   ├── checklists/
│   │   ├── rules/
│   │   ├── templates/
│   │   └── regressions/
│   ├── 06_projects/
│   ├── 07_staging/
│   ├── 08_context/
│   ├── 09_outputs/
│   └── 99_system/
│
├── backend/
├── frontend/
├── core/
├── runtime/
├── adapters/
├── providers/
├── parsers/
├── retrieval/
├── evaluation/
├── tests/
├── scripts/
├── data/
├── config/
└── docs/
```

可以根据工程需要细化，但不得破坏逻辑边界。

---

# 六、核心对象

必须有明确 Schema：
- Source
- Knowledge
- Experience
- Decision
- Rule
- SOP
- Skill
- Capability
- Project
- Task
- ContextPack
- AgentDefinition
- ToolDefinition
- AuditEvent

所有核心对象必须：
- 有唯一 ID
- 有版本
- 有 created_at
- 有 updated_at
- 有来源
- 有状态
- 可追踪

推荐 ID 前缀：
- src_
- knw_
- exp_
- dec_
- rule_
- sop_
- skill_
- cap_
- prj_
- task_
- ctx_
- audit_

---

# 七、必须实现 Canonical Repository

建立统一 Repository Layer。业务逻辑不得到处直接读写文件。

至少抽象：
- SourceRepository
- KnowledgeRepository
- ExperienceRepository
- DecisionRepository
- CapabilityRepository
- ProjectRepository
- AuditRepository

这样未来 Storage 才可以扩展。

---

# 八、Staging / Canonical

任何 Agent / AI 自动生成的长期内容默认写：

```text
brain/07_staging/
```

然后经过 `Memory Curator` 才能进入 Canonical。

Memory Curator V1 可以是规则 + LLM Provider 接口的组合。

必须支持决策：
- REJECT
- MERGE
- UPDATE
- KEEP
- PROMOTE
- ASK_USER

所有晋升必须记录 Audit。

---

# 九、Ingestion Pipeline

实现统一：

```text
Capture
↓
Fingerprint
↓
Deduplicate
↓
Source Manifest
↓
Parse
↓
Chunk / Structure
↓
Candidate Knowledge
↓
Curator
↓
Canonical Knowledge
↓
Index
```

V1 至少支持：
- TXT
- Markdown
- PDF
- 普通文件夹
- URL 接口

Git Repository V1 至少：
- 建立 Source
- 读取基础目录结构
- 读取 README 等基础资料

不要一开始做复杂代码语义索引。

---

# 十、Provider Architecture

所有模型能力必须 Provider 化。至少创建接口：
- LLMProvider
- EmbeddingProvider
- TranscriptionProvider
- OCRProvider

V1 允许：
- MockProvider
- ManualProvider
- 一个实际 Provider 示例

但任何 Provider 都不得成为核心代码硬依赖。

所有密钥使用 `.env`，并确保不提交 Git。

---

# 十一、Knowledge 系统

Knowledge 必须支持：
- 来源
- 类型
- 可信度
- 状态
- relation
- 版本
- 冲突状态

不得采用“每输入一个文章就机械生成一份独立总结”。

必须存在 `Existing Knowledge Matching`。

V1 可以先使用：
- Title
- Keyword
- FTS
- Metadata

来匹配已有 Knowledge。

---

# 十二、Experience 系统

必须支持：
- success
- failure
- error
- incident
- experiment
- feedback
- lesson

关键字段：
- context
- expected
- actual
- root_cause
- resolution
- verification
- lesson
- prevention_rule

---

# 十三、错误免疫闭环

V1 必须跑通：

```text
用户：
这个错误以后不要再犯
↓
Experience
↓
Root Cause
↓
Rule
↓
Context Retrieval
↓
下一次类似Task自动带入Rule
```

这是 V1 最重要 Acceptance Test 之一。

---

# 十四、Decision 系统

Project 中重要决策必须结构化保存：
- question
- decision
- reason
- alternatives
- status
- superseded_by

未来 Context Compiler 必须能够读取 `active decisions`。

---

# 十五、Capability 系统

必须实现 `Capability Registry`。

Capability 记录：
- name
- description
- inputs
- outputs
- knowledge
- experience
- SOP
- Skill
- tools
- known_failures
- evaluators
- regressions
- evidence
- maturity
- verification

成熟等级：
- L0
- L1
- L2
- L3
- L4
- L5

禁止仅根据知识存在就自动标记 Verified。

---

# 十六、SOP / Skill

必须分开：
- SOP = 流程知识
- Skill = 可以被 Agent 执行和验证的能力包

Skill 标准目录：

```text
skill-name/
  SKILL.md
  skill.yaml
  examples/
  scripts/
  tests/
  resources/
  evals/
```

V1 不需要自动生成复杂 Skill，但是 Schema、Registry、目录和基本生命周期必须有。

---

# 十七、Project Memory

必须实现：
- Create Project
- Update Project
- Project Status
- Project Resume

Project Resume 必须输出：
- Goal
- Current State
- Recent Work
- Decisions
- Constraints
- LOCK
- Pending Tasks
- Recent Experience
- Recommended Next Step

---

# 十八、Task Runtime

实现：

```text
User Request
↓
Project Resolver
↓
Task Classifier
↓
Relevant Memory Retrieval
↓
Context Compiler
↓
Execution Package
```

V1 不要求自动控制所有 Agent，优先实现 `Manual Handoff Adapter`。

生成：
- Task Package
- Context Pack
- Execution Prompt
- Files/Scope
- Acceptance Criteria
- Relevant Rules
- Relevant Experience

并支持：
- Copy
- Export Markdown

---

# 十九、Context Compiler

必须是独立模块。

输入：
- Task
- Project
- Knowledge
- Experience
- Decision
- Capability
- Rules

输出：
- ContextPack

禁止“把整个 Brain 发给执行 Agent”。

必须做 `Relevant Selection`。

V1 至少按：
- Project
- Task type
- FTS
- Metadata
- Recency
- Importance

进行组合。

---

# 二十、UI

不要先做复杂炫技 Dashboard。首页核心：

```text
今天想做什么？
```

一级功能：
- Home
- Inbox
- Projects
- Knowledge
- Experience
- Capabilities
- Activity
- Brain Health
- Settings

Home 支持：
- 自然语言输入
- 开始任务
- 继续项目
- 导入资料
- 查询 Second Brain
- 反馈结果

---

# 二十一、用户核心交互必须可以实现

最终至少支持以下用户表达：
- “把这个收进去。”
- “学会这里面的东西。”
- “做一个 XXX。”
- “继续 XXX 项目。”
- “这个结果很好，沉淀下来。”
- “这个错误以后不要再犯。”
- “关于 XXX，我以前知道些什么？”

可以采用按钮 + 自然语言。

---

# 二十二、CLI

实现：
- `brain ingest`
- `brain search`
- `brain ask`
- `brain task`
- `brain continue`
- `brain feedback`
- `brain capabilities`
- `brain health`
- `brain project`

CLI 必须能够在 UI 不运行时独立使用。

---

# 二十三、API

FastAPI 至少：
- `POST /api/ingest`
- `GET  /api/search`
- `POST /api/ask`
- `POST /api/tasks`
- `GET  /api/tasks/{id}`
- `POST /api/feedback`
- `GET  /api/projects`
- `GET  /api/projects/{id}`
- `POST /api/projects`
- `GET  /api/capabilities`
- `GET  /api/health`
- `GET  /api/audit`

---

# 二十四、Audit

任何 Canonical 变更必须记录：
- 谁
- 什么时候
- 修改什么
- 为什么
- 来源
- before version
- after version

---

# 二十五、Git

初始化 Git，并按 Milestone Commit。

禁止所有功能写完一次性提交。

建议：
- M0 docs architecture
- M1 canonical storage + schemas
- M2 sqlite/index
- M3 ingestion
- M4 knowledge
- M5 experience + decision
- M6 capability
- M7 project memory
- M8 context runtime
- M9 UI
- M10 integration

每个 Milestone 必须：实现 → 测试 → Commit。

---

# 二十六、测试原则

不得以“代码能启动”作为验收。

必须提供：
- Unit Tests
- Integration Tests
- Golden Flow Tests

尤其以下必须自动测试：

## TEST A
导入资料 `article A`，产生 Raw + Source + Knowledge。再次导入相同文件，不得重复。

## TEST B
导入高度相关资料，不能机械创建完全重复 Knowledge。

## TEST C
创建错误：`单页UI修改禁止修改Sidebar`，形成 Experience + Rule。再创建类似 Task，ContextPack 中必须自动出现该 Rule。

## TEST D
创建 Project，写入 Goal、Decision、LOCK、Pending。重启系统后执行 `continue project`，仍可以恢复。

## TEST E
Knowledge 修改后，可以查看历史，可以 Rollback。

## TEST F
切换 `ManualHandoffAdapter`，核心 Brain 不受影响。

---

# 二十七、UI 不得使用假数据掩盖功能

如果某功能没有实现，明确显示：
- Not configured
- Not available
- Pending

禁止创造：
- 假的知识数量
- 假的 Agent 执行
- 假的 Capability 成功率

---

# 二十八、日志

必须有：
- runtime log
- error log
- audit log
- job log

并避免记录 API Secret。

---

# 二十九、错误处理

Parser 或 AI Provider 出错时，不得导致整个 Ingestion 丢失。采用：
- Job State
- retry
- failed
- partial

Raw Source 已保存的情况下必须可以重新处理。

---

# 三十、可恢复性

应用重启后，Projects、Tasks、Knowledge、Audit、Jobs 不得丢失。

---

# 三十一、Brain Health

V1 至少检测：
- broken relations
- missing raw source
- knowledge without source
- staging backlog
- duplicate IDs
- index inconsistency

---

# 三十二、不要过度工程

V1 禁止为了“高级”擅自引入：
- Kubernetes
- Kafka
- 复杂 Microservices
- 大型 Graph DB
- 大型 Distributed Queue

默认采用 `Modular Monolith` 优先，但模块边界必须明确。

---

# 三十三、不要过度简化

同时禁止把项目简化成：
- 几个 Python 脚本
- 一个聊天框
- 一个向量数据库

必须真正实现：
- Knowledge
- Experience
- Capability
- Project
- Context
- Audit

各自独立概念。

---

# 三十四、施工方式

执行整个项目时：不要频繁询问用户技术细节。

对于普通工程选择：自行采用成熟最佳实践。

只有以下情况再询问：
- 产品定义发生重大歧义
- 需要删除用户现有资料
- 重大不可逆架构改变
- 需要高风险系统权限

否则持续执行。

---

# 三十五、阶段报告

每完成一个 Milestone，输出：
- Milestone
- 完成内容
- 文件
- 测试
- Commit SHA
- 已知限制
- 下一阶段

不要只输出“完成了”。

---

# 三十六、V1 Definition of Done

只有同时满足以下条件才可以宣称 V1 完成：
1. Console 可以运行
2. 文件可以进入 Raw
3. Raw 可以生成 Knowledge
4. Knowledge 有来源
5. Experience 可以保存
6. Error 可以形成 Rule
7. Rule 可以进入下一次类似任务 Context
8. Project 可以恢复
9. Capability Registry 可以查询
10. Context Pack 可以生成
11. Execution Package 可以交给任意 Agent
12. Audit 可以查看
13. System 重启数据不丢
14. Tests 全部通过

最关键验证：

```text
第一次犯过的错误
↓
第二次类似任务
↓
Second Brain 自动把防错规则带入 Context
```

如果这一闭环不存在：V1 不得标记完成。

---

# 三十七、开始执行

现在从：

# M0 — Repository Inspection & Architecture Documentation

开始。

按照以下原则持续执行：

```text
Inspect
↓
Plan
↓
Implement
↓
Test
↓
Review
↓
Commit
↓
Next Milestone
```

不要跳过测试。
不要跳过 Git Commit。
不要把任何具体 Agent 写死到 Core。
不要为了快速展示 UI 使用大量假功能。
优先完成真正的长期 Second Brain 闭环。

开始。

---

# 附录 A｜阶段性约束核对词（给 Codex 定期检查）

你在执行过程中，每完成 **1 个 Milestone** 或者 **连续完成一大段开发工作** 后，必须停下来做一次“方向核对”，使用以下清单自查并向用户汇报：

## 约束核对词 v1

请严格对照以下问题检查当前实现状态，并按“符合 / 不符合 / 部分符合”逐条汇报：

1. 当前系统是否仍然是 **Agent-neutral**，还是已经被你做成了偏向 Codex 的专属系统？
2. 长期知识真源是否仍然是 **文件系统（Markdown/YAML/JSON/Raw + Git）**，还是已经偷偷变成数据库为主？
3. Obsidian 是否仍然只是查看器，而不是运行所依赖的核心？
4. 是否已经实现了 **Knowledge、Experience、Capability、Project、Context、Audit** 六个核心概念，而不是退化成普通 RAG？
5. Experience 中的错误是否真的可以生成 Rule，并且在下次类似任务中自动进入 Context？如果还不行，卡在哪一步？
6. Project Resume 是否已经成立，即用户只说“继续项目X”就能恢复目标、状态、决策、约束、待办？
7. Capability Registry 是否只是一个空壳列表，还是已经和 Knowledge / Experience / SOP / Skill 建立了真实关联？
8. Context Compiler 是否在做“相关上下文选择”，还是仍然粗暴拼接大量信息？
9. 当前 UI 是否在用假数据伪装完成度？如有，必须明确指出并列出替代方案。
10. 当前实现是否为了快而引入了会伤害未来扩展的硬编码？例如写死某个 Agent、写死某个 Provider、写死某个数据库结构。
11. 当前 Milestone 最重要的已完成内容是什么？
12. 当前系统距离 V1 Definition of Done 还差哪些关键闭环？
13. 如果现在继续无脑开发，最可能“做偏”的地方是什么？你准备如何防止？
14. 下一 Milestone 的目标、文件范围、测试目标、风险点是什么？

输出格式必须包含：
- 当前阶段
- 核对结论摘要
- 逐条检查结果
- 偏差风险
- 修正动作
- 下一步计划

---

# 附录 B｜强制纠偏词（当发现做偏时）

如果用户发现你明显做偏，请立即执行下面这条纠偏指令：

## 强制纠偏词

停止继续堆功能。请立刻进入“架构纠偏模式”，不要辩解，不要继续新增代码。你现在要做的是：

1. 对照 `CONSTITUTION.md`、`MASTER_SPEC.md`、`V1 Definition of Done` 重新审计当前实现。
2. 明确指出当前实现中哪些部分偏离了目标。
3. 把偏离分成：
   - 可接受偏差
   - 必须立即修复的偏差
   - 可以后置的偏差
4. 给出最小修复路径，优先恢复：
   - Agent-neutral
   - Files are canonical
   - Experience → Rule → Context 复用闭环
   - Project Resume
   - Capability Registry 真实关联
5. 修复前先给出修复计划，不要直接大改。
6. 修复后重新跑相关测试，再继续后续开发。

---

# 附录 C｜阶段建议（给用户）

建议你在这些节点把结果带回给 ChatGPT 做架构审计：
- M0 完成后
- M3 完成后
- M6 完成后
- M8 完成后
- M10 完成后

如果某阶段出现明显偏差，可以提前审计。
