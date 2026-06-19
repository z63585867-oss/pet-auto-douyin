"""数据驱动优化模块：抓取抖音创作者数据，自动调优策略"""

import sys, json, re, asyncio
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).parent.parent))

from playwright.async_api import async_playwright

USER_DATA = str(Path("data/browser_state/persistent").resolve())
ANALYTICS_FILE = Path("data/uploaded/analytics_history.json")


async def fetch_video_stats():
    """拉取所有视频的播放数据"""
    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA, headless=False,
            viewport={"width": 1280, "height": 900},
        )
        page = await context.new_page()
        page.set_default_timeout(30000)

        await page.goto("https://creator.douyin.com/creator-micro/content/manage")
        await page.wait_for_timeout(8000)

        # 等待视频列表加载
        videos = []
        for _ in range(5):
            await page.wait_for_timeout(3000)
            try:
                # 提取视频数据
                data = await page.evaluate("""() => {
                    let items = [];
                    document.querySelectorAll('[class*="video"], [class*="item"], [class*="card"]').forEach(el => {
                        let text = el.innerText || '';
                        if (text.includes('播放')) {
                            items.push(text);
                        }
                    });
                    // Also try table rows
                    document.querySelectorAll('tr, [class*="row"]').forEach(el => {
                        let text = el.innerText || '';
                        if (text.includes('播放') && text.length < 500) {
                            items.push(text);
                        }
                    });
                    return items;
                }""")
                if data:
                    videos = data
                    break
            except:
                pass

        body = await page.evaluate("document.body.innerText")
        await context.close()

        return _parse_stats(body)


def _parse_stats(body):
    """从页面文本解析视频数据"""
    stats = {"videos": [], "summary": {}, "recommendations": []}

    # 提取作品总数
    m = re.search(r"共\s*(\d+)\s*个?作品", body)
    stats["summary"]["total_works"] = int(m.group(1)) if m else 0

    # 提取各状态数量
    for status in ["已发布", "审核中", "未通过"]:
        idx = body.find(status)
        if idx > 0:
            nearby = body[max(0, idx - 20):idx + 30]
            nums = re.findall(r"(\d+)", nearby)
            stats["summary"][status] = int(nums[0]) if nums else 0

    # 提取单个视频数据
    video_pattern = re.compile(
        r"(\d{2}:\d{2})\s+(.+?)\s+.*?(\d{4})年(\d{2})月(\d{2})日.*?"
        r"播放\s*(\d+).*?点赞\s*(\d+).*?评论\s*(\d+).*?分享\s*(\d+)",
        re.DOTALL
    )
    for m in video_pattern.finditer(body):
        stats["videos"].append({
            "duration": m.group(1),
            "title": m.group(2)[:60],
            "date": f"{m.group(3)}-{m.group(4)}-{m.group(5)}",
            "views": int(m.group(6)),
            "likes": int(m.group(7)),
            "comments": int(m.group(8)),
            "shares": int(m.group(9)),
        })

    # 生成建议
    if stats["videos"]:
        total_views = sum(v["views"] for v in stats["videos"])
        total_likes = sum(v["likes"] for v in stats["videos"])
        if total_views > 0:
            like_rate = total_likes / total_views * 100
            if like_rate < 1:
                stats["recommendations"].append("点赞率偏低，尝试更有争议性的钩子标题")
            if like_rate > 5:
                stats["recommendations"].append("点赞率表现好，加大同类内容产出")

        # 最多播放的视频特征
        best = max(stats["videos"], key=lambda v: v["views"])
        stats["best_video"] = best
        stats["recommendations"].append(f"最佳视频: {best['title'][:30]}... ({best['views']}播放)")

    # 保存历史
    _save_history(stats)
    return stats


def _save_history(stats):
    history = []
    if ANALYTICS_FILE.exists():
        history = json.loads(ANALYTICS_FILE.read_text(encoding="utf-8"))
    history.append({"time": datetime.now().isoformat(), **stats})
    if len(history) > 100:
        history = history[-100:]
    ANALYTICS_FILE.parent.mkdir(parents=True, exist_ok=True)
    ANALYTICS_FILE.write_text(json.dumps(history, ensure_ascii=False, indent=2))


def get_optimization_advice():
    """基于历史数据给出优化建议"""
    if not ANALYTICS_FILE.exists():
        return "暂无历史数据，保持当前策略"

    history = json.loads(ANALYTICS_FILE.read_text(encoding="utf-8"))
    if len(history) < 2:
        return "数据不足，继续收集"

    latest = history[-1]
    prev = history[-2]

    advice = []
    if latest["summary"].get("total_works", 0) > prev["summary"].get("total_works", 0):
        advice.append("作品数增长中，保持发布频率")

    if latest.get("videos"):
        views = [v["views"] for v in latest["videos"]]
        avg_views = sum(views) / len(views)
        advice.append(f"平均播放: {avg_views:.0f}")

        if avg_views < 100:
            advice.append("播放偏低，建议优化标题钩子和封面")
        elif avg_views > 1000:
            advice.append("播放表现好，考虑加大发布量")

    return "\n".join(advice)


if __name__ == "__main__":
    stats = asyncio.run(fetch_video_stats())
    print(json.dumps(stats, ensure_ascii=False, indent=2))
