# Deployment Notes

目标服务器：`your-server`

建议路径：

```bash
/opt/digital-avatar
```

服务监听：

```text
127.0.0.1:8765
```

nginx location 建议：

```nginx
location = /digital-avatar {
    return 301 /digital-avatar/;
}

location /digital-avatar/ {
    auth_basic "Digital Avatar";
    auth_basic_user_file /etc/nginx/.digital-avatar.htpasswd;

    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_buffering off;

    proxy_pass http://127.0.0.1:8765/;
}
```

systemd service 建议：

```ini
[Unit]
Description=Digital Avatar
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/digital-avatar
EnvironmentFile=/opt/digital-avatar/.env
ExecStart=/opt/conda/envs/digital-avatar/bin/python -m app.main
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

当前服务器实际 conda 基础路径为 `/opt/conda`，因此已部署服务使用：

```ini
ExecStart=/opt/conda/envs/digital-avatar/bin/python -m app.main
```

密钥不写入 Git。服务器通过 `/opt/digital-avatar/.env` 指向本地密钥文件 `/opt/digital-avatar/.dashscope-api-key`。
