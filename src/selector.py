"""视频质量自动评分模块：下载后打分，<60 分丢弃"""

import os
import subprocess
import cv2
import numpy as np
from pathlib import Path

# FFmpeg 路径
_FFMPEG_DIR = r"C:\tools\ffmpeg\bin"
if os.path.isdir(_FFMPEG_DIR) and _FFMPEG_DIR not in os.environ.get("PATH", ""):
    os.environ["PATH"] = _FFMPEG_DIR + os.pathsep + os.environ.get("PATH", "")


def score_video(filepath, source_info=None, logger=None):
    """
    对下载的视频进行质量评分

    Args:
        filepath: 视频文件路径
        source_info: 来源信息（点赞数、平台等）
        logger: 日志对象

    Returns:
        dict: {score: int, duration: float, has_human: bool, scene_changes: int,
               has_motion: bool, passed: bool, reason: str}
    """
    result = {
        "score": 0,
        "duration": 0,
        "has_human": False,
        "scene_changes": 0,
        "has_motion": False,
        "passed": False,
        "reason": "",
        "suggested_category": "",
    }

    # 基础检查：文件存在且大小合理
    path = Path(filepath)
    if not path.exists():
        result["reason"] = "文件不存在"
        return result
    if path.stat().st_size < 10000:
        result["reason"] = "文件太小（可能损坏）"
        return result

    # 获取视频信息（处理 unicode 路径）
    try:
        cap = cv2.VideoCapture(str(filepath))
    except Exception:
        # 如果 unicode 路径失败，尝试用短路径
        import tempfile, shutil
        tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
        tmp_path = tmp.name
        tmp.close()
        shutil.copy2(str(filepath), tmp_path)
        filepath = tmp_path
        cap = cv2.VideoCapture(tmp_path)
    if not cap.isOpened():
        result["reason"] = "无法打开视频"
        return result

    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    if fps > 0:
        result["duration"] = frame_count / fps
    else:
        # 备选：用 ffprobe
        result["duration"] = _get_duration_ffprobe(filepath)

    duration = result["duration"]

    # ---- 1. 时长评分（黄金时长 8-25s）----
    if 8 <= duration <= 25:
        result["score"] += 30
    elif 5 <= duration <= 35:
        result["score"] += 20
    elif duration > 65:
        result["reason"] = f"时长 {duration:.1f}s 超标（>60s）"
        cap.release()
        return result
    else:
        result["score"] += 5  # 太短也有基本分

    # ---- 2. 画面变化检测（场景切换次数）----
    scene_changes = _detect_scene_changes(cap, fps, frame_count)
    result["scene_changes"] = scene_changes
    if scene_changes >= 4:
        result["score"] += 25
    elif scene_changes >= 2:
        result["score"] += 15
    else:
        result["score"] += 5  # 单场景但可能有其他优点
        if duration > 15:
            result["reason"] = "画面长时间不变 + 时长长的视频，完播率堪忧"

    # ---- 3. 人类互动检测 ----
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    has_human = False
    frames_checked = 0
    while frames_checked < min(frame_count, 10):
        ret, frame = cap.read()
        if not ret:
            break
        if frames_checked % max(1, int(frame_count / 5)) == 0:
            if _detect_human_presence(frame):
                has_human = True
                break
        frames_checked += 1
    result["has_human"] = has_human
    if has_human:
        result["score"] += 20

    # ---- 4. 突然动作检测（反转潜力）----
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    has_motion = _detect_sudden_motion(cap, fps, frame_count)
    result["has_motion"] = has_motion
    if has_motion:
        result["score"] += 15

    # ---- 5. 来源热度加分 ----
    if source_info:
        likes = source_info.get("likes", 0)
        if likes > 50000:
            result["score"] += 15
        elif likes > 10000:
            result["score"] += 10
        elif likes > 1000:
            result["score"] += 5

    cap.release()

    # ---- 6. 分辨率检查（360p 源通过，处理器超分到 1080p）----
    if height < 360:
        result["reason"] = f"分辨率过低 ({width}x{height}，要求 ≥360p)"

    # ---- 判定 ----
    if result["score"] >= 60 and not result.get("reason"):
        result["passed"] = True

    # ---- 建议类别 ----
    if result["passed"]:
        result["suggested_category"] = _suggest_category(result, duration, has_human)
    elif not result.get("reason"):
        result["reason"] = f"总分 {result['score']} 未达标（需 ≥60）"

    if logger:
        logger.debug(f"评分: {path.name} → {result['score']}分 "
                      f"({duration:.1f}s, {scene_changes}场景切换, "
                      f"{'有人' if has_human else '无人'}) "
                      f"{'✅' if result['passed'] else '❌'}")

    return result


def _get_duration_ffprobe(filepath):
    """用 ffprobe 获取视频时长"""
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(filepath)],
            capture_output=True, text=True, timeout=10
        )
        return float(result.stdout.strip())
    except Exception:
        return 0


def _detect_scene_changes(cap, fps, frame_count):
    """检测场景切换次数（基于帧间差异）"""
    changes = 0
    prev_frame = None
    threshold = 30.0  # 帧间差异阈值

    sample_interval = max(1, int(fps * 0.5))  # 每 0.5 秒采样一次
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

    frame_idx = 0
    while frame_idx < frame_count:
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ret, frame = cap.read()
        if not ret:
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.resize(gray, (160, 90))  # 降采样加速

        if prev_frame is not None:
            diff = np.mean(np.abs(gray.astype(np.float32) - prev_frame.astype(np.float32)))
            if diff > threshold:
                changes += 1

        prev_frame = gray
        frame_idx += sample_interval

    return changes


def _detect_human_presence(frame):
    """检测画面中是否有人类存在（简化版：肤色检测 + 轮廓）"""
    try:
        # 缩小图片加速
        small = cv2.resize(frame, (320, 240))
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)

        # 肤色范围
        lower_skin = np.array([0, 20, 70], dtype=np.uint8)
        upper_skin = np.array([20, 255, 255], dtype=np.uint8)
        mask = cv2.inRange(hsv, lower_skin, upper_skin)

        # 肤色占比 > 5% 认为有人
        skin_ratio = np.sum(mask > 0) / mask.size
        return skin_ratio > 0.05
    except Exception:
        return False


def _detect_sudden_motion(cap, fps, frame_count):
    """检测是否有突然的大幅度动作（反转/冲突潜力）"""
    motions = []
    sample_interval = max(1, int(fps * 0.3))

    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    prev_gray = None
    frame_idx = 0

    while frame_idx < frame_count:
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ret, frame = cap.read()
        if not ret:
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.resize(gray, (160, 90))

        if prev_gray is not None:
            diff = np.mean(np.abs(gray.astype(np.float32) - prev_gray.astype(np.float32)))
            motions.append(diff)

        prev_gray = gray
        frame_idx += sample_interval

    if len(motions) < 3:
        return False

    # 检查是否有"突然飙升"的运动幅度（某个点的运动远高于平均值）
    avg_motion = np.mean(motions)
    max_motion = np.max(motions)
    if max_motion > avg_motion * 3 and max_motion > 15:
        return True
    return False


def _suggest_category(result, duration, has_human):
    """根据视频特征建议类别"""
    if has_human and result["scene_changes"] >= 3:
        return "人类反应"
    elif result["has_motion"] and result["scene_changes"] >= 4:
        return "反差反转"
    elif result["scene_changes"] <= 2 and duration <= 15:
        if result["has_motion"]:
            return "翻车合集"
        return "技能展示"
    elif duration >= 15:
        return "治愈逆袭"
    else:
        return "翻车合集"
