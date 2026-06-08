# 运行、部署和调试

## 本地运行

首次创建环境：

```powershell
conda env create -f environment.yml
```

启动：

```powershell
conda run -n digital-avatar python -m app.main
```

默认地址：

```text
http://127.0.0.1:8765
```

也可以运行：

```powershell
.\scripts\run.ps1
```

## API key

模型服务使用阿里云 DashScope OpenAI 兼容接口。

读取顺序：

1. `DASHSCOPE_API_KEY`
2. `ALIYUN_DASHSCOPE_API_KEY`
3. `DIGITAL_AVATAR_API_KEY_FILE`
4. 本地开发时的 `reference/ali-api.txt`

真实密钥文件不会提交 Git。

## 运行配置

`app/config.py` 支持这些环境变量：

| 变量 | 作用 | 默认值 |
|---|---|---|
| `DIGITAL_AVATAR_DATA_DIR` | SQLite 数据目录。 | `data/` |
| `DIGITAL_AVATAR_SETTINGS_DIR` | 提示词和上下文配置目录。 | `settings/` |
| `DIGITAL_AVATAR_STATIC_DIR` | 静态前端目录。 | `app/static/` |
| `DIGITAL_AVATAR_HOST` | FastAPI 监听地址。 | `127.0.0.1` |
| `DIGITAL_AVATAR_PORT` | FastAPI 监听端口。 | `8765` |
| `DIGITAL_AVATAR_MODEL` | 使用的模型名。 | `qwen3.7-plus` |
| `DASHSCOPE_BASE_URL` | DashScope OpenAI 兼容接口地址。 | `https://dashscope.aliyuncs.com/compatible-mode/v1` |
| `DASHSCOPE_API_KEY` / `ALIYUN_DASHSCOPE_API_KEY` | 模型 API key。 | 无 |
| `DIGITAL_AVATAR_API_KEY_FILE` | 从指定文件读取 API key。 | 无 |

## 线上部署

当前部署目标：

```text
your-server:/opt/digital-avatar
```

服务：

```text
digital-avatar.service
```

线上访问：

```text
https://example.com/digital-avatar/
```

服务监听：

```text
127.0.0.1:8765
```

## 常用检查

本地健康检查：

```powershell
curl.exe http://127.0.0.1:8765/api/health
```

线上健康检查：

```powershell
curl.exe -k -u <user>:<password> https://example.com/digital-avatar/api/health
```

服务器服务状态：

```bash
systemctl status digital-avatar --no-pager -l
```

服务器日志：

```bash
journalctl -u digital-avatar -n 80 --no-pager
```

nginx 检查：

```bash
nginx -t
systemctl reload nginx
```

## 调试建议

如果数字人回复不符合预期，优先看：

1. `settings/chat.txt`：回复生成规则。
2. `settings/update_state.txt`：状态更新规则。
3. 页面右侧心智账本：模型如何解释这轮互动。
4. `data/log.db.llm_calls`：模型实际请求、响应、耗时和 token 消耗。
5. `data/log.db.state_events`：状态变化前后快照。

查看最近模型调用 token 消耗：

```bash
sqlite3 data/log.db "SELECT id,purpose,status,prompt_tokens,completion_tokens,total_tokens,latency_ms FROM llm_calls ORDER BY id DESC LIMIT 10;"
```

查看最近状态更新：

```bash
sqlite3 data/log.db "SELECT id,avatar_id,event_type,created_at FROM state_events ORDER BY id DESC LIMIT 10;"
```

如果数字人“不像同一个人”，优先检查：

- `avatar_states` 中第四层和第五层是否频繁漂移。
- `memory_entries` 是否记录了高质量的关系变化。
- `chat.txt` 是否过度强调角色扮演，而不是状态连续性。
