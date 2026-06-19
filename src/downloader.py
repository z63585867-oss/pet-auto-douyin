"""素材下载模块：使用 yt-dlp 从 YouTube/Reddit/TikTok 搜索并下载宠物视频"""

import os
import random
import subprocess
from pathlib import Path
from src.utils import DOWNLOAD_DIR, today_str, now_str, load_config, ensure_dirs


def get_search_keywords(category=None):
    """获取搜索关键词列表"""
    config = load_config()
    all_keywords = config.get("keywords", {})

    if category and category in all_keywords:
        return all_keywords[category]
    # 如果没有指定类型，随机选一个类型
    if all_keywords:
        category = random.choice(list(all_keywords.keys()))
        return all_keywords[category]
    return ["funny cats", "cute dogs", "funny pets"]


def search_and_download(category=None, max_videos=10, logger=None):
    """
    搜索并下载宠物视频

    Args:
        category: 视频类型（反差反转/翻车合集/技能展示 等）
        max_videos: 最多下载条数
        logger: 日志对象

    Returns:
        list: 下载成功的视频路径列表
    """
    ensure_dirs()
    config = load_config()
    sources_config = config.get("sources", {})

    min_duration = config.get("min_duration", 5)
    max_duration = config.get("max_duration", 65)

    downloaded = []
    keywords = get_search_keywords(category)
    keyword = random.choice(keywords)

    if logger:
        logger.info(f"搜索类别: {category or '随机'}, 关键词: {keyword}")

    # ---- YouTube Shorts ----
    if sources_config.get("youtube_shorts", True):
        try:
            results = _download_from_youtube(keyword, max_videos,
                                             min_duration, max_duration, logger)
            downloaded.extend(results)
        except Exception as e:
            if logger:
                logger.warning(f"YouTube 下载失败: {e}")

    # ---- Reddit (暂时关闭) ----
    if sources_config.get("reddit", False) and len(downloaded) < max_videos:
        try:
            results = _download_from_reddit(max_videos - len(downloaded), logger)
            downloaded.extend(results)
        except Exception as e:
            if logger:
                logger.warning(f"Reddit 下载失败: {e}")

    # ---- TikTok (暂时关闭) ----
    if sources_config.get("tiktok", False) and len(downloaded) < max_videos:
        try:
            # TikTok 用不同的关键词池（更适合竖屏）
            tiktok_kw = random.choice([
                "funny pet", "cute cat", "dog tricks", "pet fail",
                "cat funny", "dog funny"
            ])
            results = _download_from_tiktok(tiktok_kw, max_videos - len(downloaded),
                                            min_duration, max_duration, logger)
            downloaded.extend(results)
        except Exception as e:
            if logger:
                logger.warning(f"TikTok 下载失败: {e}")

    if logger:
        logger.info(f"共下载 {len(downloaded)} 条视频")

    return downloaded


def _download_from_youtube(keyword, max_videos, min_dur, max_dur, logger=None):
    """从 YouTube 下载 Shorts"""
    search_query = f"ytsearch{max_videos * 4}:{keyword} shorts"
    output_dir = DOWNLOAD_DIR / today_str()
    output_dir.mkdir(parents=True, exist_ok=True)

    output_template = str(output_dir / f"yt_%(id)s_%(title).80s.%(ext)s")

    cmd = [
        "yt-dlp",
        "--proxy", "http://127.0.0.1:57777",
        "--max-downloads", str(max_videos),
        "--match-filter", "duration < 65",
        "--format", "best",
        "--no-playlist",
        "--output", output_template,
        "--socket-timeout", "30",
        "--retries", "5",
        "--merge-output-format", "mp4",
        search_query,
    ]

    return _run_ytdlp(cmd, output_dir, "yt_", logger)


def _download_from_reddit(max_videos, logger=None):
    """从 Reddit 宠物板块下载"""
    subreddits = [
        "aww", "cats", "dogs", "AnimalsBeingDerps",
        "funnyanimals", "WhatsWrongWithYourDog", "StartledCats",
        "cat", "dog", "holdmycatnip", "AnimalsBeingBros"
    ]
    subreddit = random.choice(subreddits)
    url = f"https://www.reddit.com/r/{subreddit}/"

    output_dir = DOWNLOAD_DIR / today_str()
    output_dir.mkdir(parents=True, exist_ok=True)
    output_template = str(output_dir / f"rd_%(id)s_%(title).80s.%(ext)s")

    cmd = [
        "yt-dlp",
        "--proxy", "http://127.0.0.1:57777",
        "--max-downloads", str(max_videos),
        "--format", "best",
        "--no-playlist",
        "--output", output_template,
        "--socket-timeout", "30",
        "--retries", "5",
        url,
    ]

    return _run_ytdlp(cmd, output_dir, "rd_", logger)


def _download_from_tiktok(keyword, max_videos, min_dur, max_dur, logger=None):
    """从 TikTok 下载"""
    search_query = f"tiktoksearch:{max_videos * 2}:{keyword}"

    output_dir = DOWNLOAD_DIR / today_str()
    output_dir.mkdir(parents=True, exist_ok=True)
    output_template = str(output_dir / f"tk_%(id)s_%(title).80s.%(ext)s")

    cmd = [
        "yt-dlp",
        "--proxy", "http://127.0.0.1:57777",
        "--max-downloads", str(max_videos),
        "--format", "best",
        "--no-playlist",
        "--output", output_template,
        "--socket-timeout", "30",
        "--retries", "5",
        search_query,
    ]

    return _run_ytdlp(cmd, output_dir, "tk_", logger)


def _run_ytdlp(cmd, output_dir, prefix, logger=None):
    """执行 yt-dlp 命令并返回下载成功的文件列表"""
    try:
        result = subprocess.run(cmd, capture_output=True, text=True,
                               encoding='utf-8', errors='replace', timeout=300)

        if logger:
            # 记录 stdout 最后几行
            stdout_lines = [l for l in result.stdout.strip().split('\n') if l.strip()]
            stderr_lines = [l for l in result.stderr.strip().split('\n') if 'WARNING' in l or 'ERROR' in l or 'Error' in l]

            if stdout_lines:
                logger.debug(f"yt-dlp stdout: {stdout_lines[-1]}")
            if stderr_lines:
                for l in stderr_lines[-3:]:
                    logger.warning(f"yt-dlp: {l.strip()}")

            if result.returncode not in (0, 101):  # 101 = max downloads reached, normal
                logger.warning(f"yt-dlp exit={result.returncode}, checking files anyway...")

        # 找到新下载的文件（不管退出码，文件可能已成功下载）
        downloaded = []
        if output_dir.exists():
            for f in output_dir.glob(f"{prefix}*.mp4"):
                if f.stat().st_size > 10000:  # 至少 10KB
                    downloaded.append(str(f))

        return downloaded

    except subprocess.TimeoutExpired:
        if logger:
            logger.warning("yt-dlp 下载超时")
        return []
    except Exception as e:
        if logger:
            logger.warning(f"yt-dlp 异常: {e}")
        return []


def cleanup_old_downloads(keep_days=7, logger=None):
    """清理超过 N 天的旧下载文件"""
    import time
    cutoff = time.time() - keep_days * 86400
    for subdir in DOWNLOAD_DIR.iterdir():
        if subdir.is_dir():
            try:
                if subdir.stat().st_mtime < cutoff:
                    import shutil
                    shutil.rmtree(subdir)
                    if logger:
                        logger.info(f"清理旧下载: {subdir}")
            except Exception:
                pass
