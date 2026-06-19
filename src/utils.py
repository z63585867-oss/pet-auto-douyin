"""工具函数：日志、文件操作、时间处理"""

import os
import yaml
import logging
import hashlib
from pathlib import Path
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler


# ============================================================
# 项目路径
# ============================================================
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DOWNLOAD_DIR = DATA_DIR / "downloads"
PROCESSED_DIR = DATA_DIR / "processed"
UPLOADED_DIR = DATA_DIR / "uploaded"
LOGS_DIR = DATA_DIR / "logs"
BROWSER_STATE_DIR = DATA_DIR / "browser_state"
BGM_DIR = DATA_DIR / "bgm"
CONFIG_PATH = PROJECT_ROOT / "config.yaml"


def load_config():
    """加载配置文件"""
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def setup_logging(config=None):
    """设置日志系统"""
    if config is None:
        config = {}
    log_config = config.get("logging", {})
    level = getattr(logging, log_config.get("level", "INFO"))
    log_file = PROJECT_ROOT / log_config.get("file", "data/logs/auto_pet.log")

    log_file.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("pet_auto")
    logger.setLevel(level)

    # 文件日志（轮转）
    fh = RotatingFileHandler(
        log_file,
        maxBytes=log_config.get("max_size_mb", 10) * 1024 * 1024,
        backupCount=log_config.get("backup_count", 5),
        encoding="utf-8",
    )
    fh.setLevel(level)
    fh.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    ))

    # 控制台日志
    ch = logging.StreamHandler()
    ch.setLevel(level)
    ch.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))

    logger.addHandler(fh)
    logger.addHandler(ch)

    return logger


def get_video_md5(filepath):
    """计算视频文件的 MD5 哈希"""
    hash_md5 = hashlib.md5()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()


def ensure_dirs():
    """确保所有数据目录存在"""
    for d in [DOWNLOAD_DIR, PROCESSED_DIR, UPLOADED_DIR, LOGS_DIR,
              BROWSER_STATE_DIR, BGM_DIR]:
        d.mkdir(parents=True, exist_ok=True)


def today_str():
    """返回今天的日期字符串"""
    return datetime.now().strftime("%Y%m%d")


def now_str():
    """返回当前时间字符串"""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def is_weekend():
    """判断今天是否是周末"""
    return datetime.now().weekday() >= 5


def safe_filename(text, max_len=80):
    """生成安全的文件名"""
    import re
    text = re.sub(r'[\\/:*?"<>|]', '_', text)
    return text[:max_len]
