"""调度模块：类型配比 + 发布时间控制 + 日计划生成"""

import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from src.utils import UPLOADED_DIR, today_str, is_weekend, load_config


PLAN_FILE = UPLOADED_DIR / f"daily_plan_{today_str()}.json"


def generate_daily_plan(logger=None):
    """
    生成今日发布计划

    Returns:
        list: [{category, scheduled_time (datetime), priority}, ...]
    """
    config = load_config()
    schedule_cfg = config.get("schedule", {})

    # 确定今天发几条
    if is_weekend():
        posts_count = schedule_cfg.get("posts_per_day_weekend", 5)
    else:
        posts_count = schedule_cfg.get("posts_per_day", 3)

    # 内容类型序列
    content_mix_key = "weekend" if is_weekend() else "weekday"
    categories = config.get("content_mix", {}).get(content_mix_key,
                                                      ["反差反转", "翻车合集", "人类反应"])

    # 确保类型够用（循环取）
    while len(categories) < posts_count:
        categories.extend(categories[:posts_count - len(categories)])

    # 发布时间（晚高峰黄金时段）
    times_cfg = schedule_cfg.get("times", {})
    time_slots = [
        times_cfg.get("golden1", "19:07"),
        times_cfg.get("golden2", "20:23"),
        times_cfg.get("golden3", "21:37"),
        times_cfg.get("extra1", "18:07"),
        times_cfg.get("extra2", "22:13"),
    ]

    # 生成计划
    plan = []
    for i in range(posts_count):
        cat = categories[i % len(categories)]
        time_str = time_slots[i % len(time_slots)]
        hour, minute = map(int, time_str.split(":"))
        scheduled = datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0)

        plan.append({
            "index": i + 1,
            "category": cat,
            "scheduled_time": scheduled.isoformat(),
            "status": "pending",
            "priority": "high" if i == 0 else "normal",
        })

    # 保存计划
    _save_plan(plan)

    if logger:
        logger.info(f"今日计划: {posts_count} 条视频")
        for p in plan:
            logger.info(f"  {p['index']}. [{p['category']}] → {p['scheduled_time']}")

    return plan


def get_next_pending(plan=None):
    """
    获取下一个待处理的发布任务

    Returns:
        dict or None: 下一个待发布项
    """
    if plan is None:
        plan = _load_plan()

    for item in plan:
        if item.get("status") == "pending":
            return item
    return None


def mark_completed(item_index, plan=None):
    """标记某条任务已完成"""
    if plan is None:
        plan = _load_plan()

    for item in plan:
        if item.get("index") == item_index:
            item["status"] = "completed"
            break

    _save_plan(plan)


def mark_failed(item_index, reason="", plan=None):
    """标记某条任务失败"""
    if plan is None:
        plan = _load_plan()

    for item in plan:
        if item.get("index") == item_index:
            item["status"] = "failed"
            item["reason"] = reason
            break

    _save_plan(plan)


def get_remaining_categories(plan=None):
    """
    返回今天还没发布的类别列表（用于下载时优先搜索）
    """
    if plan is None:
        plan = _load_plan()

    posted = set()
    remaining = []
    for item in plan:
        if item.get("status") in ("completed",):
            posted.add(item.get("category"))
        elif item.get("status") == "pending":
            if item.get("category") not in posted:
                remaining.append(item.get("category"))

    return remaining if remaining else ["反差反转"]


def get_daily_stats(plan=None):
    """获取今日发布统计"""
    if plan is None:
        plan = _load_plan()

    total = len(plan)
    completed = sum(1 for p in plan if p.get("status") == "completed")
    failed = sum(1 for p in plan if p.get("status") == "failed")
    pending = sum(1 for p in plan if p.get("status") == "pending")

    return {
        "total": total,
        "completed": completed,
        "failed": failed,
        "pending": pending,
    }


def _save_plan(plan):
    """保存计划到文件"""
    UPLOADED_DIR.mkdir(parents=True, exist_ok=True)
    with open(PLAN_FILE, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)


def _load_plan():
    """加载今日计划"""
    if PLAN_FILE.exists():
        with open(PLAN_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def get_title_for_category(category):
    """从配置中随机选择一个标题模板"""
    config = load_config()
    templates = config.get("title_templates", {}).get(category, [])
    if not templates:
        templates = config.get("title_templates", {}).get("反差反转", ["这也太可爱了吧！#萌宠"])
    return random.choice(templates)
