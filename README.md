# Digital Avatar

一个最小可用的五层数字人实验项目。

## 本地运行

```powershell
conda env create -f environment.yml
conda activate digital-avatar
python -m app.main
```

默认访问：

```text
http://127.0.0.1:8765
```

API key 优先从 `DASHSCOPE_API_KEY` 环境变量读取；如果没有设置，会在本地开发时读取 `reference/ali-api.txt`。这个密钥文件不会提交到 Git。

## 目录

- `docs/README.md`：文档入口和阅读路线
- `docs/architecture.md`：工程架构和核心流程
- `docs/avatar-model.md`：数字人五层模型、维度含义和影响
- `docs/data-and-memory.md`：数据库、心智账本、状态更新机制
- `docs/context-management.md`：大模型请求上下文预算和裁剪策略
- `docs/operations.md`：本地运行、线上部署和调试
- `docs/spec.md`：当前规格和设计约束
- `app/`：FastAPI 后端与静态前端
- `settings/`：大模型提示词模板和上下文预算配置
- `data/`：运行时 SQLite 数据库，默认不提交
- `scripts/`：本地启动和部署辅助脚本

## 如何入手

如果你想理解这个工程，建议先读：

1. `docs/architecture.md`
2. `docs/avatar-model.md`
3. `docs/data-and-memory.md`
4. `docs/context-management.md`

这些文档会说明系统怎么跑、数字人如何生成回复、五层状态分别代表什么、一次聊天如何改变数字人，以及上下文长度如何控制。
