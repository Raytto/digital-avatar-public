# 上下文管理

## 为什么需要

当前聊天请求会把这些内容传给大模型：

- 系统提示词
- 当前五层状态
- 最近聊天历史
- 最近心智账本
- 用户最新消息

如果不控制长度，长期聊天后可能出现：

- 请求超出模型上下文窗口。
- 成本和延迟上升。
- 过多旧信息稀释当前状态。
- 某一类内容，例如聊天历史，挤掉更重要的五层状态。

## 模型窗口和项目预算

[Qwen Cloud 官方文档](https://docs.qwencloud.com/developer-guides/getting-started/text-generation-models)列出 `qwen3.7-plus` 为 `1M` 上下文窗口。当前项目按一半使用：

```text
request_context_budget_tokens = 500000
```

同时预留回复空间：

```text
response_token_reserve = 65536
```

因此代码会尽量把输入上下文压在约 `434464` tokens 以内。

## 配置文件

上下文参数放在：

```text
settings/context.json
```

主要配置：

| 配置 | 作用 |
|---|---|
| `model_context_window_tokens` | 模型总上下文窗口。 |
| `request_context_budget_tokens` | 本项目每次请求允许使用的上下文预算。 |
| `response_token_reserve` | 给模型回复预留的 token 数。 |
| `token_estimation` | 近似 token 估算参数。 |
| `chat.message_history` | 聊天历史条数和长度预算。 |
| `chat.memory_entries` | 心智账本条数和长度预算。 |
| `chat.layers` | 五层状态的分层预算。 |
| `state_update` | 状态更新请求的上下文预算。 |
| `create_avatar` | 创建数字人请求的描述和维度定义长度预算。 |

## 当前分层预算

聊天请求中，各层状态有单独预算：

| 层 | 预算 |
|---|---:|
| 外显话语 | 8,000 tokens |
| 思想流 / 内心旁白 | 10,000 tokens |
| 情绪—评价系统 | 8,000 tokens |
| 价值—目标—欲望结构 | 10,000 tokens |
| 更新规则 | 10,000 tokens |

聊天历史和心智账本也有单独预算：

| 内容 | 限制 |
|---|---:|
| 最近聊天历史 | 最多 120 条，最多 180,000 tokens，单条最多 12,000 tokens |
| 最近心智账本 | 最多 80 条，最多 120,000 tokens，单条最多 5,000 tokens |

状态更新请求也会单独裁剪：

| 配置 | 内容 | 限制 |
|---|---|---:|
| `state_update.user_message_max_tokens` | 用户最新消息 | 最多 12,000 tokens |
| `state_update.assistant_reply_max_tokens` | 数字人刚才回复 | 最多 30,000 tokens |

创建数字人请求会裁剪：

| 配置 | 内容 | 限制 |
|---|---|---:|
| `create_avatar.description_max_tokens` | 用户创建描述 | 最多 12,000 tokens，保留头部 |
| `create_avatar.dimensions_max_tokens` | 维度定义 JSON | 最多 40,000 tokens，保留头部 |

## 裁剪策略

当前策略偏保守：

- 文本过长时保留尾部，因为最近内容通常更重要。
- 创建数字人描述保留头部，因为开头通常定义核心设定。
- 聊天历史从最近往前保留。
- 心智账本从最近往前保留。
- 五层状态按层预算裁剪，每个字段也有单独上限。
- 最后再做一次总请求预算兜底，优先保留系统提示和最新用户消息。
- 如果系统提示和最新用户消息本身过长，会继续压缩，直到估算 token 数落入总预算。

接口层还有更早的一道字符长度限制：创建描述最多 `4000` 字符，单条聊天消息最多 `8000` 字符。上下文管理是在通过接口校验后，进一步控制真正传给模型的内容。

代码入口：

- [../app/context_manager.py](../app/context_manager.py)
- [../settings/context.json](../settings/context.json)

## 局限

当前使用近似 token 估算，而不是精确 tokenizer。原因是项目保持轻量，不额外引入模型专属 tokenizer。估算偏保守：中文按 `0.7` 字符约等于 `1` token 计算。

后续如果对成本和窗口利用率要求更高，可以接入更精确的 tokenizer。
