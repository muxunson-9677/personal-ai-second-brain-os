# Personal AI Second Brain OS
## Master Architecture & Product Specification
### Version 1.0

---

# 1. 产品定义

Personal AI Second Brain OS 是一个：

**Local-first、Agent-neutral、Capability-oriented、Continuously Learning 的个人 AI 认知与执行系统。**

核心任务不是“保存资料”，而是完成以下闭环：

```text
获得资料
↓
理解知识
↓
实践
↓
形成经验
↓
抽象方法
↓
形成SOP
↓
形成Skill
↓
形成Capability
↓
自动完成真实任务
↓
复盘
↓
更新知识、经验和能力
```

最终系统必须实现：

> 用户只表达目标，系统负责调用过去积累的一切完成任务。

---

# 2. 六大核心层

系统采用六层核心结构。

## L1 — SOURCE / RAW
回答：**我曾经接触过什么？**

包括：网页、文章、PDF、Word、Markdown、TXT、PPT、Excel、图片、截图、视频、音频、字幕、课程、GitHub Repository、项目代码、Chat、AI 聊天记录、会议记录、产品文档、用户输入、Agent 执行结果。

RAW 必须尽可能保存原貌。AI 生成的摘要不得覆盖原始资料。

## L2 — KNOWLEDGE / WIKI
回答：**Second Brain 知道什么？**

Knowledge 不是文章摘要，而是结构化知识对象。主要类型：
- Concept
- Principle
- Method
- Framework
- Tool
- Pattern
- Anti-pattern
- Case
- Comparison
- Research Finding
- Best Practice
- Reference

## L3 — EXPERIENCE / MEMORY
回答：**我们过去真正经历过什么？**

Experience 与 Knowledge 必须分开。Knowledge 是“一般应该如何”，Experience 是“我们以前真的发生过什么”。

至少包括：
- Success
- Failure
- Error
- Incident
- Experiment
- Decision
- Feedback
- Lesson
- Postmortem
- Observation
- Preference
- Constraint

## L4 — CAPABILITY
回答：**Second Brain 现在真正会做什么？**

至少包括：
- Capability Registry
- Capability Graph
- SOP
- Skill
- Workflow
- Checklist
- Prompt
- Template
- Decision Rule
- Heuristic
- Tool Recipe
- Best Practice
- Anti-pattern
- Evaluator
- Regression Test

## L5 — RUNTIME
回答：**现在这件事情应该怎么做？**

Runtime 负责：任务理解、上下文编译、规划、能力路由、Agent 路由、工具路由、执行、评估、回归。

## L6 — REFLECTION & EVOLUTION
回答：**系统完成一次任务后，如何永久变强？**

闭环：

```text
Task
↓
Result
↓
Evaluation
↓
Reflection
↓
New Knowledge
↓
New Experience
↓
Rule Update
↓
SOP Update
↓
Skill Update
↓
Regression Update
↓
Capability Update
```

---

# 3. 核心原则

## 3.1 Agent Neutral
Codex、Cursor、Hermes、DSH、Tree、Workbody 只是执行器。Second Brain 必须是你的，不属于任何单一 Agent。

## 3.2 Files Are Canonical
长期资产优先用以下开放格式保存：
- Markdown
- YAML
- JSON
- JSONL
- Raw Files
- Git

SQLite 负责：索引、FTS、运行态、关系、任务、审计查询，不得成为唯一真源。

## 3.3 Obsidian Is Viewer
Obsidian 可以作为浏览界面，但不是系统本体。关闭 Obsidian，Second Brain 仍要运行。

## 3.4 Architecture Complete, Implementation Progressive
V1 不需要所有功能都实现，但架构必须完整、可扩展，不能为了偷懒把未来路线堵死。

## 3.5 Error Immunity
错误不能只记录，必须进入免疫链：

```text
Failure
↓
Incident
↓
Root Cause
↓
Resolution
↓
Verification
↓
Lesson
↓
Prevention Rule
↓
SOP / Skill Update
↓
Regression Test
```

## 3.6 Knowledge Promotion
所有有价值信息允许按以下路径晋升：

```text
RAW → Information → Knowledge → Pattern → Experience → Procedure → SOP → Skill → Capability → Verified Capability → Autonomous Capability
```

---

# 4. 数据对象

## 4.1 Source Object
```yaml
id: src_xxxxxxxxx
type: article | pdf | video | course | repo | chat | image | note
title: ""
source_uri: ""
local_path: ""
created_at: ""
ingested_at: ""
author: ""
published_at: ""
language: zh-CN
content_hash: ""
mime_type: ""
project_id: null
status:
  parsed: false
  indexed: false
  knowledge_extracted: false
provenance:
  acquisition_method: user_upload
  original_source: ""
  license_note: ""
relations: []
```

## 4.2 Knowledge Object
```yaml
id: knw_xxxxxxxxx
type: concept
title: "Context Engineering"
summary: >
  在有限上下文窗口中选择对当前任务最有价值的信息。
body: |
  完整知识正文……
domain:
  - AI
  - Agent
  - Context Engineering
sources:
  - src_xxxxx
confidence: 0.91
status: verified
validity:
  valid_from: ""
  valid_until: null
  stale: false
relations:
  - type: related_to
    target: knw_xxxxx
  - type: contradicts
    target: knw_xxxxx
  - type: supports
    target: knw_xxxxx
created_at: ""
updated_at: ""
```

## 4.3 Experience Object
```yaml
id: exp_xxxxxxxxx
type: failure
title: "单页UI修改污染Sidebar"
project_id: prj_xxxxx
task_id: task_xxxxx
context: |
  当时正在进行……
expected: |
  仅修改内容页面。
actual: |
  Agent同时修改了Sidebar。
impact: medium
root_causes:
  - scope_not_enforced
  - insufficient_diff_review
resolution: |
  恢复Sidebar并限定文件白名单。
verification:
  status: passed
  evidence:
    - commit_xxx
lessons:
  - "单页UI任务必须建立作用域白名单。"
prevention_rules:
  - rule_xxxxx
sources:
  - task_xxxxx
  - git_commit_xxxxx
created_at: ""
```

## 4.4 Decision Object
```yaml
id: dec_xxxxx
project_id: prj_xxxxx
question: "排行榜页面是否修改Sidebar？"
decision: "禁止修改。"
reason:
  - "Sidebar已经LOCK"
  - "并行任务必须保持作用域隔离"
alternatives:
  - "一起重构Sidebar"
rejected_because:
  - "风险太高"
status: active
superseded_by: null
```

## 4.5 Prevention Rule
```yaml
id: rule_xxxxx
name: "LOCK页面禁止跨范围修改"
trigger:
  task_type:
    - ui_page_edit
condition:
  locked_files_exist: true
rule: "未显式授权，不得修改LOCK文件。"
severity: veto
origin:
  experience_id: exp_xxxxx
verification:
  method: git_diff_scope
```

## 4.6 SOP Object
```yaml
id: sop_xxxxx
name: "单页面UI修改SOP"
purpose: "安全修改单个已有页面。"
inputs:
  - target_page
  - reference_images
  - user_requirements
steps:
  - inspect_current_state
  - identify_scope
  - create_file_allowlist
  - implement
  - visual_review
  - automated_test
  - diff_scope_check
  - user_acceptance
veto_rules:
  - rule_xxxxx
outputs:
  - changed_files
  - screenshots
  - test_report
success_criteria:
  - no_out_of_scope_change
  - tests_pass
```

## 4.7 Capability Object
```yaml
id: cap_xxxxx
name: "产品体验审计"
description: "针对现有应用完成产品、交互和体验审计。"
status: verified
maturity: 4
inputs:
  - repository
  - screenshots
  - product_goal
outputs:
  - audit_report
  - redesign_plan
  - acceptance_criteria
knowledge:
  - knw_xxxx
experiences:
  - exp_xxxx
sops:
  - sop_xxxx
skills:
  - skill_product_audit
required_tools:
  - filesystem
  - screenshot
  - browser
known_failures:
  - over_design
  - poor_scope_control
evaluators:
  - evaluator_product_quality
regressions:
  - regression_xxxx
evidence:
  - project_xxx
metrics:
  executions: 12
  successes: 10
last_verified: ""
```

## 4.8 Project Object
```yaml
id: prj_xxxxx
name: "项目名称"
goal: ""
status: active
current_state: ""
architecture: []
constraints: []
locked_decisions: []
milestones: []
active_tasks: []
completed_tasks: []
pending_tasks: []
decisions: []
experiences: []
capabilities_used: []
important_files: []
repositories: []
last_session_summary: ""
next_recommended_action: ""
```

## 4.9 Task Object
```yaml
id: task_xxxxx
request: ""
project_id: null
task_type: ""
goal: ""
constraints: []
risk_level: low
required_capabilities: []
context_pack_id: ""
execution_plan: []
executor_assignments: []
status: pending
results: []
evaluation: {}
created_at: ""
completed_at: null
```

## 4.10 Context Pack
```yaml
task:
  goal: ""
project:
  current_state: ""
  constraints: []
  locked_decisions: []
relevant_knowledge: []
relevant_experiences: []
relevant_errors: []
relevant_decisions: []
capabilities: []
skills: []
rules: []
regressions: []
acceptance_criteria: []
permissions: []
prohibited_actions: []
```

---

# 5. 目录结构建议

```text
personal-second-brain/
│
├── brain/
│   ├── 00_inbox/
│   ├── 01_raw/
│   │   ├── articles/
│   │   ├── courses/
│   │   ├── documents/
│   │   ├── videos/
│   │   ├── audio/
│   │   ├── repositories/
│   │   ├── chats/
│   │   └── images/
│   ├── 02_knowledge/
│   ├── 03_experience/
│   │   ├── successes/
│   │   ├── failures/
│   │   ├── incidents/
│   │   ├── experiments/
│   │   ├── feedback/
│   │   └── lessons/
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
├── app/
├── core/
├── runtime/
├── adapters/
├── parsers/
├── retrieval/
├── evaluation/
├── migrations/
├── scripts/
├── tests/
├── data/
├── config/
└── docs/
```

---

# 6. 技术栈建议

## Backend
- Python 3.12+
- FastAPI
- Pydantic
- SQLAlchemy
- SQLite
- SQLite FTS5
- Typer

## Frontend
- React
- TypeScript
- Vite

## Canonical Files
- Markdown
- YAML
- JSON
- JSONL

## Parsing
- Markdown / TXT
- PDF
- DOCX
- HTML
- Image Metadata
- Subtitle
- Audio/Video Transcript Adapter
- Repository

---

# 7. V1 功能范围

## 必须实现

### Core
- Canonical file storage
- SQLite index
- Object schemas
- IDs
- Relations
- Audit

### Ingestion
- Text
- Markdown
- URL 基础导入接口
- PDF
- 文件夹
- Git Repository metadata

### Knowledge
- Candidate extraction
- Wiki update
- Provenance
- Conflict flag

### Memory
- Experience
- Error
- Decision
- Feedback
- Prevention Rule

### Capability
- SOP
- Skill metadata
- Capability Registry
- Maturity

### Projects
- Create
- Status
- Resume
- Context

### Runtime
- Task
- Context Compiler
- Manual Handoff
- Execution Package

### UI
- Console
- Inbox
- Projects
- Knowledge
- Experience
- Capabilities
- Activity
- Settings

### CLI/API
- 基础可运行版本

## 暂不强求
- 全自动控制所有 Agent
- 复杂 Graph Database
- 自动浏览全部互联网
- 完整 Embedding 系统
- 复杂分布式任务
- 移动 App
- 云同步
- 多人协同

---

# 8. 推荐的一级用户体验

首页原则：**先是输入框，不是复杂 Dashboard。**

```text
SECOND BRAIN

今天想做什么？
[____________________________________]

开始任务   继续项目   收进第二大脑   问我的第二大脑
```

一级页面建议：
- Home
- Inbox
- Projects
- Knowledge
- Experience
- Capabilities
- Activity
- Brain Health
- Settings

用户常见指令：
- “把这个收进去。”
- “学会这里面的东西。”
- “做一个 XXX。”
- “继续 XXX 项目。”
- “这个结果很好，沉淀下来。”
- “这个错误以后不要再犯。”
- “关于 XXX，我以前知道些什么？”

---

# 9. 验收标准

## TEST A
输入一篇 AI Agent 文章。
要求：
1. Raw 存在。
2. Source Manifest 存在。
3. Knowledge 产生。
4. Source 引用可追踪。
5. 第二篇相似文章不得简单生成重复 Knowledge。
6. Search 可以查到。

## TEST B
输入：
“这个错误以后不要再犯：修改单页的时候不要碰 Sidebar。”
要求：
1. 创建 Experience。
2. 创建或更新 Prevention Rule。
3. 关联 Project。
4. 记录 Audit。
5. 下一次类似 Task 生成 Context 时自动包含该 Rule。

## TEST C
完成某任务后输入：
“这个结果很好，沉淀下来。”
要求：
1. 创建 Success Experience。
2. 分析可复用 Pattern。
3. 产生 Candidate SOP/Skill 或解释为什么无需产生。
4. 更新相关 Capability 证据。

## TEST D
用户说：
“继续项目 X。”
要求恢复：
- Goal
- Current State
- Latest Work
- Decisions
- Constraints
- LOCK
- Pending
- Recommended Next Step

## TEST E
换 Agent。比如从 Codex 切换到 Generic Manual Handoff，历史知识、经验、Capability 不得丢失。

## TEST F
关闭 Obsidian、关闭某个 Agent，Second Brain 仍可运行。这证明：
- Obsidian 不是 Brain
- Agent 也不是 Brain

---

# 10. Definition of Done

第一阶段真正 Done 的标准不是 UI 打开了，也不是数据库建好了，而是：

> 一个真实问题第一次发生以后，其经验能够进入 Second Brain，并在第二次类似任务中自动参与 Context 构建。

只有做到这一点，才证明 Second Brain 已经开始产生复利。
