"""应用数据目录与默认文件路径配置

默认数据目录为仓库根目录下的 data/，可通过 DATA_DIR 环境变量覆盖。
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
_env_data_dir = os.environ.get("DATA_DIR", "").strip()
DATA_DIR = (
    Path(_env_data_dir).expanduser().resolve()
    if _env_data_dir
    else BASE_DIR / "data"
)
DOWNLOADS_DIR = DATA_DIR / "downloads"
COOKIE_FILE = DATA_DIR / "cookie.txt"
LOG_FILE = DATA_DIR / "music_api.log"
