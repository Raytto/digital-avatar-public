# 数据、记忆和状态更新

## 两个 SQLite 数据库

当前系统使用两个 SQLite 文件。

### `data/avatar.db`

和数字人直接相关的数据。

| 表 | 作用 |
|---|---|
| `layer_dimensions` | 五层维度定义。包括层级、维度 key、维度名称、类型、描述、默认值。 |
| `avatars` | 数字人基础信息，包括名字、摘要、创建描述。 |
| `avatar_states` | 某个数字人在某个维度上的当前状态值。 |
| `messages` | 原始聊天记录，是证据层。 |
| `memory_entries` | 心智账本，记录每轮对话如何被数字人解释。 |

### `data/log.db`

和调试相关的数据。

| 表 | 作用 |
|---|---|
| `llm_calls` | 每次模型调用的请求、回复、状态、错误、耗时和 token 消耗。 |
| `state_events` | 每次状态更新前后的快照。 |
| `system_events` | 预留的系统事件日志。 |

`llm_calls` 的关键字段：

| 字段 | 代表什么 |
|---|---|
| `purpose` | 调用用途，例如 `create_avatar`、`chat`、`update_state`。 |
| `request_json` | 发送给模型的请求，不包含 API key。 |
| `response_text` | 模型返回的文本；流式聊天会拼接完整回复后记录。 |
| `response_json` | 非流式完整响应，或流式响应中的 usage 摘要。 |
| `prompt_tokens` | 输入 token 数。 |
| `completion_tokens` | 输出 token 数。 |
| `total_tokens` | 输入和输出总 token 数。 |
| `usage_json` | 模型返回的完整 usage 结构。 |
| `status` / `error` | 调用是否成功，以及失败原因。 |
| `latency_ms` | 调用耗时。 |

如果某些历史日志的 token 字段为空，通常表示它们产生于 token 记录机制上线之前。

## 心智账本字段

每轮对话后会写入一条 `memory_entries`。

| 字段 | 代表什么 |
|---|---|
| `event_fact` | 发生了什么，尽量接近事实。 |
| `subjective_interpretation` | 数字人如何主观解释这件事。 |
| `emotion_delta` | 情绪发生了什么变化。 |
| `relationship_delta` | 关系、安全感、亲近感、信任如何变化。 |
| `belief_delta` | 对自己、用户或世界的判断是否变化。 |
| `goal_delta` | 当前目标是否变化。 |
| `unfinished_items` | 之后还要观察或处理什么。 |
| `behavior_tendency` | 下次类似场景更可能怎么回应。 |
| `confidence` | 这条解释的置信度，0 到 1。 |
| `decay_rule` | 这条经历如何衰减或被强化。 |

## 当前记忆机制

当前版本包含三层：

1. 原始证据层：`messages`
2. 当前状态层：`avatar_states`
3. 心智账本层：`memory_entries`

聊天时会取：

- 最近聊天消息，具体条数和预算由 `settings/context.json` 控制。
- 最近心智账本，具体条数和预算由 `settings/context.json` 控制。
- 当前全部五层状态

这能支撑短期连续性，但还不是完整长期记忆系统。

每次模型请求还会经过上下文管理，避免长期聊天后把提示词撑爆。详见 [context-management.md](context-management.md)。

## 当前状态更新机制

每轮聊天结束后：

1. 使用 `settings/update_state.txt` 让模型输出状态变化和心智账本。
2. 后端只应用模型返回的变化字段。
3. 数值字段有最大变化幅度限制：
   - `emotional_valence` 单轮最多变化 `0.35`
   - 其他数值字段单轮最多变化 `0.25`
4. 文本字段直接替换为模型返回的新文本，并截断到 1200 字符以内。
5. 写入 `state_events`，保留 before/after 快照。

如果状态更新模型不可用或输出无法解析，系统会走保底更新：微调少量数值状态，写入一条保底心智账本，并在 `state_events.event_type` 中记录为 `fallback_update`。

## 当前机制的边界

当前版本还没有做：

- 重要度评分检索
- 长期语义人格记忆
- 周期性记忆整合
- 过期记忆自动衰减
- 第五层更新规则的慢变量保护
- 多用户隔离
- 同一数字人并发聊天锁

这些是后续最值得优化的方向。

## 如果要观察一次状态更新

可以看这三个地方：

1. 页面右侧五层状态：看当前状态。
2. 页面右侧心智账本：看这轮经历如何被解释。
3. `data/log.db.state_events`：看状态更新前后的完整 JSON。
