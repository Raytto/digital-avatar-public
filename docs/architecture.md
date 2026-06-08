# 工程架构

## 目录结构

```text
digital-avatar/
  app/
    main.py          FastAPI 路由入口
    services.py      创建数字人、聊天、状态更新、心智账本写入
    context_manager.py 上下文预算、估算和裁剪
    db.py            SQLite 初始化、五层维度定义、日志表定义
    llm.py           阿里云 DashScope / OpenAI 兼容接口封装
    config.py        路径、端口、模型、API key 配置
    static/          纯 HTML/CSS/JS 前端
  settings/          大模型提示词模板和上下文预算配置
  docs/              工程文档
  data/              运行时 SQLite 数据库，不提交 Git
  scripts/           运行和部署辅助说明
  reference/         本地参考资料，不全部提交 Git
```

## 运行时组件

```mermaid
flowchart LR
  User["用户浏览器"] --> Nginx["nginx /digital-avatar/ + basic auth"]
  Nginx --> FastAPI["FastAPI 127.0.0.1:8765"]
  FastAPI --> Static["静态前端 HTML/CSS/JS"]
  FastAPI --> Services["业务逻辑 services.py"]
  Services --> AvatarDB["data/avatar.db"]
  Services --> LogDB["data/log.db"]
  Services --> Prompts["settings/*.txt"]
  Services --> ContextConfig["settings/context.json"]
  Services --> LLM["阿里云 DashScope qwen3.7-plus"]
```

## 核心流程

### 创建数字人

1. 前端调用 `POST /api/avatars`，提交一段数字人描述；接口层限制描述长度为 1 到 4000 字符。
2. 后端读取 `settings/context.json`，按创建预算裁剪描述和维度定义。
3. 后端读取 `settings/create_avatar.txt`。
4. 大模型根据描述和全部维度定义生成：
   - 数字人名字
   - 一句话摘要
   - 五层状态初始值
5. 如果模型不可用或 JSON 解析失败，后端会使用 `_fallback_profile` 生成一个保底数字人。
6. 后端写入：
   - `avatars`
   - `avatar_states`
7. 前端加载新数字人，展示五层状态。

代码入口：

- `app/main.py` 的 `api_create_avatar`
- `app/services.py` 的 `create_avatar`
- `settings/create_avatar.txt`

### 聊天

1. 前端调用 `POST /api/avatars/{id}/chat`；接口层限制单条消息长度为 1 到 8000 字符。
2. 后端先写入用户消息到 `messages`。
3. 后端读取：
   - 当前五层状态
   - 最近聊天历史
   - 最近心智账本
4. 后端按 `settings/context.json` 裁剪上下文。
5. 后端渲染 `settings/chat.txt`。
6. 大模型流式生成数字人外显回复，并在 `llm_calls` 中记录请求、响应、耗时和 token 消耗。
7. 前端收到 `token` 事件后边接收边展示。
8. 后端写入数字人回复到 `messages`。
9. 如果聊天模型失败，后端会使用 `_fallback_reply` 生成保底回复。
10. 后端调用状态更新模型，渲染 `settings/update_state.txt`。
11. 后端更新 `avatar_states`，写入 `memory_entries` 和 `log.db`。
12. 如果状态更新模型失败，后端会使用 `_fallback_update_state` 做保底更新。
13. 前端收到 `state` 事件后刷新五层状态和心智账本，最后收到 `done` 事件结束本轮。

代码入口：

- `app/services.py` 的 `chat_stream`
- `app/services.py` 的 `_chat_prompt`
- `app/services.py` 的 `_update_state_with_llm`
- `settings/chat.txt`
- `settings/update_state.txt`

### 模型调用和日志

模型调用集中在 `app/llm.py` 的 `DashScopeLLM`：

- `complete()` 用于创建数字人和状态更新。
- `stream()` 用于聊天回复，设置 `stream_options.include_usage = true`，以便流式响应最后返回 token 用量。
- 每次调用都会写入 `data/log.db.llm_calls`。
- `llm_calls` 会保存 `prompt_tokens`、`completion_tokens`、`total_tokens` 和完整 `usage_json`；旧日志如果产生于该机制之前，这些字段可能为空。

状态变化日志集中在 `data/log.db.state_events`，保存更新前后的五层状态快照。

## 前端结构

当前前端是分步静态页面：

- 入口页：只提供两项选择，创建新的数字人或选择已有数字人。
- 创建页：只展示创建表单，创建成功后进入聊天工作区。
- 选择页：只展示已有数字人列表，点击后进入聊天工作区。
- 聊天工作区：左侧是聊天历史和输入框，右侧是五层状态和心智账本。
- 工作区顶部提供“重新选择”，回到入口页，不保留创建页或选择列表的可见残留。

前端没有构建工具，没有 npm 依赖，适合快速实验。

## 当前架构取舍

当前工程刻意保持简单：

- 不做复杂用户系统，先由 nginx basic auth 保护页面。
- 不引入前端框架，减少启动成本。
- 不引入 ORM，直接用 SQLite 和 SQL，便于观察数据。
- 不做完整长期记忆检索，先用最近消息和最近心智账本保证短期连续性。

后续如果继续做强，可以优先补长期记忆层，而不是先重构 UI。
