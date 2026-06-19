"""去重检查模块：MD5 哈希 + 感知哈希 + 已上传记录"""

import os
import json
import imagehash
from pathlib import Path
from PIL import Image
from src.utils import get_video_md5, UPLOADED_DIR

# FFmpeg 路径
_FFMPEG_DIR = r"C:\tools\ffmpeg\bin"
if os.path.isdir(_FFMPEG_DIR) and _FFMPEG_DIR not in os.environ.get("PATH", ""):
    os.environ["PATH"] = _FFMPEG_DIR + os.pathsep + os.environ.get("PATH", "")


HISTORY_FILE = UPLOADED_DIR / "upload_history.json"


def load_history():
    """加载已上传/下载的历史记录"""
    if HISTORY_FILE.exists():
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"uploaded_videos": [], "downloaded_ids": [], "rejected_hashes": []}


def save_history(history):
    """保存历史记录"""
    UPLOADED_DIR.mkdir(parents=True, exist_ok=True)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)


def is_already_downloaded(video_id, history=None):
    """检查视频 ID 是否已下载过"""
    if history is None:
        history = load_history()
    return video_id in history["downloaded_ids"]


def is_already_uploaded(video_md5, history=None):
    """检查 MD5 是否已上传过"""
    if history is None:
        history = load_history()
    return any(v["md5"] == video_md5 for v in history["uploaded_videos"])


def is_similar_to_uploaded(filepath, history=None, threshold=80):
    """用感知哈希 + MD5 双重检查是否与已上传视频相似"""
    if history is None:
        history = load_history()

    # 1. MD5 精确匹配（最快）
    md5 = get_video_md5(filepath)
    for record in history.get("uploaded_videos", []):
        if record.get("md5") == md5:
            return True

    # 2. 感知哈希模糊匹配
    try:
        new_hash = _get_video_phash(filepath)
        if new_hash is None:
            return False

        for record in history.get("uploaded_videos", []):
            stored_hash = record.get("phash")
            if stored_hash:
                try:
                    old_hash = imagehash.hex_to_hash(stored_hash)
                    # 用汉明距离判断相似度
                    distance = new_hash - old_hash
                    max_distance = len(new_hash.hash) ** 2 * (1 - threshold / 100)
                    if distance < max_distance:
                        return True
                except Exception:
                    continue
    except Exception:
        pass
    return False


def _get_video_phash(filepath):
    """从视频提取感知哈希（截取中间帧）"""
    import subprocess
    import tempfile

    try:
        # 用 FFmpeg 获取视频时长
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(filepath)],
            capture_output=True, text=True, timeout=10
        )
        duration = float(result.stdout.strip())

        # 取中间时间点的帧
        mid_time = duration / 2
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
            tmp_path = tmp.name

        subprocess.run(
            ["ffmpeg", "-ss", str(mid_time), "-i", str(filepath),
             "-vframes", "1", "-q:v", "2", tmp_path, "-y"],
            capture_output=True, timeout=15
        )

        if Path(tmp_path).exists():
            img = Image.open(tmp_path)
            phash = imagehash.phash(img)
            Path(tmp_path).unlink()
            return phash
    except Exception:
        pass
    return None


def record_upload(video_id, filepath, category, title, source_url=""):
    """记录一次成功上传"""
    history = load_history()
    md5 = get_video_md5(filepath)
    phash = _get_video_phash(filepath)

    history["uploaded_videos"].append({
        "video_id": video_id,
        "md5": md5,
        "phash": str(phash) if phash else "",
        "category": category,
        "title": title,
        "source_url": source_url,
        "filepath": str(filepath),
        "uploaded_at": __import__('datetime').datetime.now().isoformat(),
    })

    if video_id not in history["downloaded_ids"]:
        history["downloaded_ids"].append(video_id)

    # 只保留最近 500 条记录
    if len(history["uploaded_videos"]) > 500:
        history["uploaded_videos"] = history["uploaded_videos"][-500:]

    save_history(history)


def record_rejected(filepath):
    """记录被拒绝的视频哈希（避免重复下载处理）"""
    history = load_history()
    phash = _get_video_phash(filepath)
    if phash:
        history["rejected_hashes"].append(str(phash))
        if len(history["rejected_hashes"]) > 200:
            history["rejected_hashes"] = history["rejected_hashes"][-200:]
    save_history(history)
