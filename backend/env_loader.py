"""轻量级 .env 加载工具（避免缺少 python-dotenv 时无法读取本地密钥配置）。"""

import os
from pathlib import Path


def load_local_env(env_path: Path | None = None) -> None:
    target = env_path or (Path(__file__).resolve().parent.parent / ".env")
    if not target.exists():
        return
    for raw in target.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
