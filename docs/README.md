# 文档入口

这个目录是理解 `digital-avatar` 工程的入口。建议按下面顺序阅读：

1. [architecture.md](architecture.md)：先看整体架构，理解前端、后端、数据库、模型调用如何连起来。
2. [avatar-model.md](avatar-model.md)：重点文档，解释数字人五层结构、每一层有哪些维度、每个维度代表什么、会影响什么。
3. [data-and-memory.md](data-and-memory.md)：理解 SQLite 表、心智账本、状态更新和日志。
4. [context-management.md](context-management.md)：理解每次大模型请求如何控制上下文长度。
5. [operations.md](operations.md)：本地运行、线上部署、调试入口。
6. [spec.md](spec.md)：原始规格和设计约束，适合作为需求基线。

## 当前工程一句话

这是一个最小可用的五层数字人实验系统：用户先创建/选择数字人，再和它聊天；系统每轮对话后会更新五层人格状态，并把这次经历写入“心智账本”。

## 代码入口

- 后端入口：[../app/main.py](../app/main.py)
- 业务逻辑：[../app/services.py](../app/services.py)
- 数据库定义和五层维度：[../app/db.py](../app/db.py)
- 模型调用封装：[../app/llm.py](../app/llm.py)
- 上下文管理：[../app/context_manager.py](../app/context_manager.py)
- 前端页面：[../app/static/index.html](../app/static/index.html)
- 前端交互：[../app/static/app.js](../app/static/app.js)
- 提示词和上下文配置：[../settings](../settings)

## 当前文档状态

文档已覆盖：

- 工程目录和架构
- 数字人创建、聊天、状态更新的完整流程
- 五层人格维度字典
- 每个维度对回复和状态更新的影响
- SQLite 表结构和日志用途
- 上下文预算和裁剪策略
- 模型调用 token 消耗记录
- 本地运行和线上部署方式

暂未深入覆盖：

- 长期语义记忆检索和周期性整合，因为当前代码还没有实现完整的长期记忆系统。
- 多用户隔离、权限管理和复杂运维，因为当前项目仍是个人实验版。
