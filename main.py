#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
宠物视频自动化搬运抖音系统 - 主入口

用法:
    python main.py --mode daily     # 每日完整流程
    python main.py --mode download  # 仅下载素材
    python main.py --mode process   # 仅处理已下载视频
    python main.py --mode publish   # 仅发布待发视频
    python main.py --mode comment   # 仅回复评论
    python main.py --mode test      # 测试模式（下载1条+处理+不上传）
"""

import sys
import time
import random
import argparse
from datetime import datetime
from pathlib import Path

# 添加项目根目录到 Python 路径
sys.path.insert(0, str(Path(__file__).parent))

from src.utils import load_config, setup_logging, ensure_dirs, now_str, DOWNLOAD_DIR
from src.downloader import search_and_download, cleanup_old_downloads
from src.selector import score_video
from src.dedup import is_already_downloaded, is_similar_to_uploaded, record_upload, record_rejected
from src.processor import process_video
from src.subtitle import generate_subtitle_data
from src.uploader import upload_video
from src.commenter import reply_to_comments
from src.scheduler import (
    generate_daily_plan, get_next_pending, mark_completed,
    mark_failed, get_remaining_categories, get_daily_stats,
    get_title_for_category,
)


def run_daily(logger):
    """每日完整流程：下载 → 筛选 → 处理 → 上传 → 评论"""
    config = load_config()

    logger.info("=" * 60)
    logger.info(f"宠物视频自动搬运 - 每日任务开始 [{now_str()}]")
    logger.info("=" * 60)

    # 1. 生成今日计划
    plan = generate_daily_plan(logger)
    if not plan:
        logger.warning("无法生成发布计划")
        return

    # 2. 确定需要下载的类型
    needed_categories = get_remaining_categories(plan)
    logger.info(f"需要下载的类型: {needed_categories}")

    # 3. 下载素材（按需要的类型搜索）
    all_videos = []
    for category in needed_categories:
        if len(all_videos) >= 10:  # 最多下载 10 条
            break
        videos = search_and_download(
            category=category,
            max_videos=3,  # 每个类别下载 3 条
            logger=logger,
        )
        for v in videos:
            all_videos.append({"path": v, "category": category})

    if not all_videos:
        logger.warning("没有下载到任何视频")
        return

    logger.info(f"共下载 {len(all_videos)} 条原始视频")

    # 4. 筛选评分
    passed_videos = []
    for item in all_videos:
        vpath = item["path"]
        result = score_video(vpath, logger=logger)

        if result["passed"]:
            # 检查去重
            if is_similar_to_uploaded(vpath):
                logger.info(f"跳过（与已上传视频相似）: {Path(vpath).name}")
                record_rejected(vpath)
                continue

            # 使用建议类别或原类别
            final_category = result.get("suggested_category") or item["category"]
            passed_videos.append({
                "path": vpath,
                "category": final_category,
                "score": result["score"],
            })
            logger.info(f"✅ [{result['score']}分] {final_category}: {Path(vpath).name}")
        else:
            reason = result.get("reason", "分数不达标")
            logger.info(f"❌ {reason}: {Path(vpath).name}")

    logger.info(f"筛选通过: {len(passed_videos)}/{len(all_videos)} 条")

    if not passed_videos:
        logger.warning("没有通过筛选的视频")
        return

    # 5. 处理视频（每一条按 8 步流水线）
    processed_videos = []
    for item in passed_videos:
        next_plan = get_next_pending(plan)
        if not next_plan:
            logger.info("今日计划已全部完成")
            break

        category = item["category"]
        vpath = item["path"]

        # 生成字幕数据
        subtitle_data = generate_subtitle_data(vpath, category)

        # 执行 8 步处理流水线
        output_path = process_video(
            vpath,
            category=category,
            subtitle_texts=subtitle_data,
            logger=logger,
        )

        if output_path:
            processed_videos.append({
                "path": output_path,
                "category": category,
                "plan_index": next_plan["index"],
            })
            logger.info(f"处理完成: {Path(output_path).name}")

    logger.info(f"处理成功: {len(processed_videos)} 条")

    # 6. 上传发布
    if not processed_videos:
        logger.warning("没有处理好的视频")
        return

    for item in processed_videos:
        video_path = item["path"]
        category = item["category"]
        plan_idx = item["plan_index"]

        # 生成标题
        title = get_title_for_category(category)

        logger.info(f"发布中: {title[:30]}...")

        success = upload_video(
            video_path=video_path,
            title=title,
            tags=["#萌宠", "#宠物日常", "#搞笑宠物"],
            logger=logger,
        )

        if success:
            mark_completed(plan_idx, plan)
            record_upload(
                video_id=Path(video_path).stem,
                filepath=video_path,
                category=category,
                title=title,
            )
            logger.info(f"✅ 发布成功: {title[:30]}...")
        else:
            mark_failed(plan_idx, "上传失败", plan)
            logger.error(f"❌ 发布失败: {title[:30]}...")

        # 发布间隔（20 分钟，晚高峰密集发布）
        if len(processed_videos) > 1:
            wait_seconds = 1200  # 20 分钟
            logger.info(f"等待 {wait_seconds // 60} 分钟后发布下一条...")
            time.sleep(wait_seconds)

    # 7. 评论回复
    logger.info("开始评论回复...")
    reply_count = reply_to_comments(logger)
    logger.info(f"回复了 {reply_count} 条评论")

    # 8. 清理旧下载
    cleanup_old_downloads(keep_days=7, logger=logger)

    # 9. 汇报结果
    stats = get_daily_stats(plan)
    logger.info("=" * 60)
    logger.info(f"今日任务完成: {stats['completed']}/{stats['total']} 条发布成功")
    logger.info("=" * 60)


def run_cloud(logger):
    """云端模式：下载→筛选→处理（不上传，给本地搬运工用）"""
    import shutil
    logger.info("=" * 60)
    logger.info("云端处理模式 - GitHub Actions")
    logger.info("=" * 60)

    videos = search_and_download(max_videos=12, logger=logger)
    logger.info(f"下载: {len(videos)} 条")

    if not videos:
        logger.warning("没有下载到视频")
        return

    # Rename to clean filenames
    import re
    for i, v in enumerate(videos):
        vp = Path(v)
        clean = re.sub(r'[#\"\'&|]', '', vp.name)
        if clean != vp.name:
            try:
                shutil.move(str(vp), str(vp.parent / clean))
                videos[i] = str(vp.parent / clean)
            except:
                pass

    # Score
    passed = []
    for v in videos:
        safe = str(Path(v).parent / "_score.mp4")
        try:
            shutil.copy2(v, safe)
            r = score_video(safe)
            if r["passed"] and not is_similar_to_uploaded(safe):
                passed.append((v, r))
        except:
            pass

    logger.info(f"通过筛选: {len(passed)}/{len(videos)}")

    # Process best 3
    passed.sort(key=lambda x: x[1]["score"], reverse=True)
    for i, (vpath, r) in enumerate(passed[:3]):
        cat = r.get("suggested_category", "技能展示")
        logger.info(f"处理 [{i+1}/3]: {Path(vpath).name[:40]} ({r['score']}分, {cat})")
        output = process_video(vpath, cat, None, logger)
        if output:
            logger.info(f"  -> {Path(output).name}")
        else:
            logger.warning(f"  处理失败")

    logger.info("云端处理完成")


def run_test(logger):
    """测试模式：下载 1 条 + 处理 + 不上传"""
    logger.info("=== 测试模式 ===")

    videos = search_and_download(max_videos=3, logger=logger)
    if not videos:
        logger.warning("没有下载到视频")
        return

    vpath = videos[0]
    logger.info(f"测试视频: {vpath}")

    result = score_video(vpath, logger=logger)
    logger.info(f"评分结果: {result}")

    if result["passed"]:
        subtitle_data = generate_subtitle_data(vpath, result.get("suggested_category", "反差反转"))
        output = process_video(
            vpath,
            category=result.get("suggested_category", "反差反转"),
            subtitle_texts=subtitle_data,
            logger=logger,
        )
        if output:
            logger.info(f"✅ 处理成功: {output}")
            logger.info("测试完成，视频未上传（测试模式）")
        else:
            logger.error("处理失败")
    else:
        logger.warning(f"视频未通过筛选: {result.get('reason')}")


def run_comment_only(logger):
    """仅回复评论"""
    logger.info("=== 评论回复模式 ===")
    count = reply_to_comments(logger)
    logger.info(f"回复了 {count} 条评论")


def run_publish_pending(logger):
    """发布待发视频（继续完成今日未发布的任务）"""
    logger.info("=== 发布待发视频 ===")
    import json
    from src.scheduler import PLAN_FILE

    if PLAN_FILE.exists():
        with open(PLAN_FILE, "r", encoding="utf-8") as f:
            plan = json.load(f)
    else:
        plan = generate_daily_plan(logger)

    pending = [p for p in plan if p.get("status") == "pending"]
    if not pending:
        logger.info("没有待发布的视频")
        return

    logger.info(f"还有 {len(pending)} 条待发布")

    # 找到处理好的视频文件
    from src.utils import PROCESSED_DIR
    from pathlib import Path

    processed_dir = PROCESSED_DIR / datetime.now().strftime("%Y%m%d")
    processed_files = list(processed_dir.glob("*.mp4")) if processed_dir.exists() else []

    if not processed_files:
        logger.warning("没有处理好的视频文件，请先运行 --mode daily")
        return

    for item in pending:
        if not processed_files:
            break
        video_path = str(processed_files.pop(0))
        category = item["category"]
        plan_idx = item["index"]

        title = get_title_for_category(category)
        logger.info(f"发布中: {title[:30]}...")

        success = upload_video(video_path, title, ["#萌宠", "#宠物日常"], logger)
        if success:
            mark_completed(plan_idx, plan)
        else:
            mark_failed(plan_idx, "上传失败", plan)


def main():
    parser = argparse.ArgumentParser(description="宠物视频自动化搬运系统")
    parser.add_argument(
        "--mode",
        choices=["daily", "download", "process", "publish", "comment", "test", "cloud"],
        default="daily",
        help="运行模式",
    )
    args = parser.parse_args()

    # 初始化
    config = load_config()
    logger = setup_logging(config)
    ensure_dirs()

    logger.info(f"模式: {args.mode}")

    # 执行
    if args.mode == "daily":
        run_daily(logger)
    elif args.mode == "test":
        run_test(logger)
    elif args.mode == "comment":
        run_comment_only(logger)
    elif args.mode == "publish":
        run_publish_pending(logger)
    elif args.mode == "cloud":
        run_cloud(logger)
    else:
        logger.info(f"模式 {args.mode} 暂未实现完整逻辑，使用 --mode daily 或 --mode test")
        run_daily(logger)


if __name__ == "__main__":
    main()
