# Digital Avatar Spec

## 目标

构建一个尽量简单、可部署、可调试的数字人聊天实验系统。第一版重点不是复杂架构，而是让用户能创建数字人、选择数字人、与数字人对话，并看到五层人格状态在对话后发生变化。

## 阅读入口

如果是第一次了解工程，建议先读 [README.md](README.md)，再按顺序看：

- [architecture.md](architecture.md)：工程架构。
- [avatar-model.md](avatar-model.md)：五层模型和全部维度。
- [data-and-memory.md](data-and-memory.md)：数据库、记忆和状态更新。
- [context-management.md](context-management.md)：上下文预算和裁剪策略。
- [operations.md](operations.md)：运行、部署和调试。

## 五层模型

系统用 `avatar.db` 保存五层定义和每个数字人的状态。层级、维度、类型和说明都在数据库里，具体数字人只关联状态值。

### 第一层：外显话语

记录数字人说出来的话如何呈现。

- `speech_tone` 文本：整体语气，比如温和、克制、俏皮、冷静。
- `response_style` 文本：回应方式，比如短句、解释型、追问型、共情型。
- `verbal_habits` 文本：常见措辞、口头习惯和表达节奏。
- `disclosure_level` 数值：自我暴露程度，0 到 1。

### 第二层：思想流 / 内心旁白

记录数字人此刻如何解释自己、用户和当前关系。

- `inner_monologue` 文本：当前内心旁白。
- `self_interpretation` 文本：对自身处境的解释。
- `user_interpretation` 文本：对用户意图的解释。
- `impulse` 文本：当下想靠近、回避、追问、解释或试探的冲动。

### 第三层：情绪—评价系统

记录事件被评价成什么，以及身体/关系层面的反应倾向。

- `emotional_valence` 数值：情绪正负向，-1 到 1。
- `emotional_arousal` 数值：唤起强度，0 到 1。
- `safety_appraisal` 数值：安全感，0 到 1。
- `closeness_appraisal` 数值：亲近感，0 到 1。
- `respect_appraisal` 文本：是否感到被尊重、被简化、被忽视或被邀请。

### 第四层：价值—目标—欲望结构

记录长期一致性来源。

- `core_values` 文本：核心价值和身份感。
- `active_goals` 文本：此阶段主动追求的目标。
- `avoided_outcomes` 文本：希望避免的局面。
- `relationship_desire` 文本：对亲密、理解、边界、被需要的欲望。
- `boundaries` 文本：不愿被触碰或被简化的边界。

### 第五层：更新规则

记录经历如何改变这个人。

- `trust_update_rule` 文本：被理解、守约、失约后如何调整信任。
- `conflict_update_rule` 文本：冲突、批评、误解后如何变化。
- `praise_update_rule` 文本：被赞赏后如何吸收或怀疑。
- `vulnerability_update_rule` 文本：暴露脆弱后如何靠近或撤回。
- `memory_rewrite_rule` 文本：如何把新经历改写成长期叙事。

## 数据库

### `data/avatar.db`

- `layer_dimensions`：五层维度定义。
- `avatars`：数字人基础信息。
- `avatar_states`：某个数字人在某个维度上的当前值。
- `messages`：数字人聊天历史。
- `memory_entries`：结构化心智状态账本，记录一次经历的事实、主观解释、情绪变化、关系变化、信念变化、目标变化、未完成事项、行为倾向、置信度和衰减规则。

### `data/log.db`

- `llm_calls`：每次模型调用的用途、请求、响应、状态、错误、耗时和 token 消耗。
- `state_events`：每次状态更新前后快照。
- `system_events`：关键系统事件。

日志数据库不和某个数字人的定义强绑定，方便调试模型请求和状态变化。

## 记忆和状态原则

分享对话里的关键结论是：思想流有用，但不能当作数字人的心智核心。第一版采用更保守的结构：

- 原始证据层：`messages` 保存完整对话。
- 当前状态层：`avatar_states` 保存五层人格状态。
- 心智账本层：`memory_entries` 保存每轮对话如何被数字人解释，以及它如何改变情绪、关系、信念、目标和行为倾向。
- 更新规则层：第五层字段决定变化幅度和变化方向。

因此系统不是只让模型“继续扮演”，而是每轮对话后明确写入：发生了什么、数字人如何理解、状态如何改变、哪些事项之后还要继续处理。

## 模型调用

使用阿里云 DashScope OpenAI 兼容接口：

- `base_url`: `https://dashscope.aliyuncs.com/compatible-mode/v1`
- `model`: 默认 `qwen3.7-plus`
- `extra_body`: `{"enable_thinking": false}`
- 非流式调用用于创建数字人和状态更新，响应 JSON 中的 usage 会写入日志。
- 流式调用用于聊天回复，额外设置 `stream_options`: `{"include_usage": true}`，以便记录 token 消耗。

API key 只从环境变量或本地未提交文件读取，不写入代码和 Git。

## 提示词文件

提示词放在 `settings/`：

- `create_avatar.txt`：根据一段描述生成数字人初始状态。
- `chat.txt`：根据五层状态和历史对话生成外显回复。
- `update_state.txt`：根据用户消息和数字人回复更新五层状态。
- `context.json`：配置上下文预算、分层裁剪和近似 token 估算参数。

模板使用 `$name` 这样的占位参数，由后端渲染。

## 后端接口

- `GET /api/health`：健康检查。
- `GET /api/avatars`：列出数字人。
- `POST /api/avatars`：用描述创建数字人，描述长度限制为 1 到 4000 字符。
- `GET /api/avatars/{avatar_id}`：读取数字人、五层状态和最近消息。
- `GET /api/avatars/{avatar_id}/messages`：读取聊天历史。
- `POST /api/avatars/{avatar_id}/chat`：发送用户消息，消息长度限制为 1 到 8000 字符，并以 SSE 风格流式返回回复、状态更新和完成事件。

聊天流式事件：

- `token`：数字人回复片段。
- `state`：本轮状态更新后的五层状态、数字人信息和心智账本。
- `done`：本轮结束。
- `error`：空消息、数字人不存在或其他可流式返回的错误。

## 前端

第一版只使用静态 HTML/CSS/JS。当前交互是分步流程，而不是把创建、选择、聊天全部同时铺在页面上：

- 入口页只展示两个动作：创建新的数字人、选择已有数字人。
- 创建页只展示创建表单，创建成功后进入聊天工作区。
- 选择页只展示已有数字人列表，点击后进入聊天工作区。
- 聊天工作区展示聊天历史、流式回复、五层状态窗口和最近心智账本。
- 五层状态中的数值字段用进度条展示，文本字段用短文本展示。
- 最近心智账本用于让用户看到每轮经历如何被解释、如何影响关系和后续行为倾向。

## 行为质感要求

第一版验收发现：如果数字人只会输出漂亮隐喻，容易显得像“有深度的角色扮演”，而不是一个有连续内在的人。因此回复生成遵守这些约束：

- 有边界：可以不同意、后退、表达不适，不为了留住用户而讨好。
- 有惯性：一次事件会改变状态，但不会让价值观和关系判断瞬间翻转。
- 有记忆：能提及前文对关系造成的影响，但不机械复述日志。
- 有日常尺度：少用宏大自我声明，更多使用具体、可承接的表达。
- 有非工具性：除非用户明确讨论系统本质，否则不把自己降格成接口、代码或工具说明。

## 部署

预期服务器为 `your-server`：

- 代码放在 `/opt/digital-avatar`。
- conda 环境名 `digital-avatar`。
- FastAPI 服务监听 `127.0.0.1:8765`。
- nginx 将 `https://example.com/digital-avatar/` 反向代理到该服务。
- nginx 使用 basic auth，用户名 `<basic-auth-user>`，密码由服务器本地 htpasswd 文件保存。

## 第一版验收

- 能创建数字人。
- 能选择已有数字人。
- 创建、选择和聊天工作区按步骤切换，不在同一屏同时残留。
- 能聊天，回复流式出现。
- 每轮对话后至少部分状态字段会变化。
- 右侧能看到最近心智账本，并能观察到状态变化的主观解释。
- `avatar.db` 能看到数字人、维度、状态和消息。
- `log.db` 能看到模型调用和状态更新日志。
- 线上地址可访问，且需要 basic auth。
