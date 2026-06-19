#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
本地上传监听器
监控 data/processed/ 目录，自动上传新视频到抖音
配合 GitHub Actions 云端处理使用
"""

import sys, os, json, time, re, asyncio
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.uploader import upload_video
from src.scheduler import get_title_for_category
from src.utils import load_config, setup_logging

WATCH_DIR = Path("data/processed")
UPLOADED_LOG = Path("data/uploaded/watcher_uploaded.json")


def get_processed_videos():
    """获取所有处理好的视频（按时间排序）"""
    if not WATCH_DIR.exists():
        return []
    videos = sorted(WATCH_DIR.glob("**/*.mp4"), key=lambda p: p.stat().st_mtime)
    return videos


def get_uploaded_ids():
    """获取已上传的视频 ID"""
    if UPLOADED_LOG.exists():
        return set(json.loads(UPLOADED_LOG.read_text(encoding="utf-8")))
    return set()


def mark_uploaded(video_path):
    """标记视频已上传"""
    ids = get_uploaded_ids()
    ids.add(str(video_path))
    UPLOADED_LOG.parent.mkdir(parents=True, exist_ok=True)
    UPLOADED_LOG.write_text(json.dumps(list(ids), ensure_ascii=False))


def main():
    config = load_config()
    logger = setup_logging(config)

    logger.info("=== 上传监听器启动 ===")

    uploaded_ids = get_uploaded_ids()
    videos = get_processed_videos()

    new_videos = [v for v in videos if str(v) not in uploaded_ids]
    logger.info(f"发现 {len(new_videos)} 个新视频待上传")

    if not new_videos:
        logger.info("无新视频，退出")
        return

    # 逐个上传
    for i, video in enumerate(new_videos):
        logger.info(f"[{i+1}/{len(new_videos)}] {video.name[:40]}")

        title = get_title_for_category("技能展示")
        success = upload_video(str(video), title, None, None, logger)

        if success:
            mark_uploaded(str(video))
            logger.info(f"  ✅ 上传成功: {title[:40]}")
        else:
            logger.error(f"  ❌ 上传失败")

        # 间隔
        if i < len(new_videos) - 1:
            time.sleep(60)

    logger.info(f"上传完成: {len(new_videos)} 条")


if __name__ == "__main__":
    main()
