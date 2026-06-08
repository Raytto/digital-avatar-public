from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent


def _read_secret(path: Path) -> str | None:
    try:
        value = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return value or None


@dataclass(frozen=True)
class Settings:
    root_dir: Path
    data_dir: Path
    settings_dir: Path
    static_dir: Path
    host: str
    port: int
    dashscope_api_key: str | None
    dashscope_base_url: str
    model: str


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    data_dir = Path(os.getenv("DIGITAL_AVATAR_DATA_DIR", ROOT_DIR / "data"))
    settings_dir = Path(os.getenv("DIGITAL_AVATAR_SETTINGS_DIR", ROOT_DIR / "settings"))
    static_dir = Path(os.getenv("DIGITAL_AVATAR_STATIC_DIR", ROOT_DIR / "app" / "static"))

    key = os.getenv("DASHSCOPE_API_KEY") or os.getenv("ALIYUN_DASHSCOPE_API_KEY")
    key_file = os.getenv("DIGITAL_AVATAR_API_KEY_FILE")
    if not key and key_file:
        key = _read_secret(Path(key_file))
    if not key:
        key = _read_secret(ROOT_DIR / "reference" / "ali-api.txt")

    return Settings(
        root_dir=ROOT_DIR,
        data_dir=data_dir,
        settings_dir=settings_dir,
        static_dir=static_dir,
        host=os.getenv("DIGITAL_AVATAR_HOST", "127.0.0.1"),
        port=int(os.getenv("DIGITAL_AVATAR_PORT", "8765")),
        dashscope_api_key=key,
        dashscope_base_url=os.getenv(
            "DASHSCOPE_BASE_URL",
            "https://dashscope.aliyuncs.com/compatible-mode/v1",
        ),
        model=os.getenv("DIGITAL_AVATAR_MODEL", "qwen3.7-plus"),
    )

