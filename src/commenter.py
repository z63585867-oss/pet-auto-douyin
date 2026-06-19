"""评论自动回复模块：通过 Playwright 登录创作者中心回复评论"""

import time
import random
import json
import asyncio
from pathlib import Path
from src.utils import BROWSER_STATE_DIR, UPLOADED_DIR, load_config


REPLIED_FILE = UPLOADED_DIR / "replied_comments.json"
STATE_FILE = BROWSER_STATE_DIR / "douyin_state.json"


def reply_to_comments(logger=None):
    """
    自动回复评论

    Returns:
        int: 回复的评论数量
    """
    return asyncio.run(_reply_async(logger))


async def _reply_async(logger):
    """异步回复主流程"""
    from playwright.async_api import async_playwright

    config = load_config()
    reply_config = config.get("comment_reply", {})
    if not reply_config.get("enabled", True):
        if logger:
            logger.info("评论自动回复已禁用")
        return 0

    replied_ids = _load_replied_ids()
    max_replies = reply_config.get("max_replies_per_run", 30)
    rules = reply_config.get("rules", [])
    default_replies = reply_config.get("default_replies", ["谢谢关注！🐾"])

    reply_count = 0

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )

        if STATE_FILE.exists():
            context = await browser.new_context(
                storage_state=str(STATE_FILE),
                viewport={"width": 1280, "height": 900},
            )
        else:
            if logger:
                logger.warning("没有登录状态，跳过评论回复")
            await browser.close()
            return 0

        try:
            page = await context.new_page()
            page.set_default_timeout(30000)

            # 打开评论管理页面
            comment_url = "https://creator.douyin.com/creator-micro/manage/comment"
            await page.goto(comment_url, wait_until="domcontentloaded")
            await page.wait_for_timeout(5000)

            # 获取未回复的评论
            comments = await _fetch_comments(page, logger)
            if not comments:
                if logger:
                    logger.info("没有新评论")
                await _save_state(context)
                await browser.close()
                return 0

            if logger:
                logger.info(f"发现 {len(comments)} 条新评论")

            # 逐条匹配并回复
            for comment in comments:
                if reply_count >= max_replies:
                    break
                if comment["id"] in replied_ids:
                    continue

                reply_text = _match_reply(comment["text"], rules, default_replies)

                if logger:
                    logger.debug(f"回复 [{comment['user'][:10]}]: {reply_text[:20]}...")

                success = await _do_reply(page, comment, reply_text, logger)
                if success:
                    reply_count += 1
                    replied_ids.add(comment["id"])
                    # 随机间隔 3-8 秒，模拟人类行为
                    await page.wait_for_timeout(random.randint(3000, 8000))

            _save_replied_ids(replied_ids)
            await _save_state(context)

        except Exception as e:
            if logger:
                logger.error(f"评论回复异常: {e}")
        finally:
            await browser.close()

    if logger:
        logger.info(f"共回复 {reply_count} 条评论")
    return reply_count


async def _fetch_comments(page, logger):
    """从评论管理页面获取未回复评论"""
    try:
        comments = await page.evaluate("""() => {
            let results = [];
            // 尝试从页面 DOM 提取评论数据
            let items = document.querySelectorAll('[class*="comment"], [class*="Comment"], [class*="item"]');
            items.forEach((item, idx) => {
                let text = item.innerText || '';
                if (text.length > 2 && text.length < 500) {
                    results.push({
                        id: 'comment_' + Date.now() + '_' + idx,
                        text: text.split('\\n')[0].trim().substring(0, 200),
                        user: '用户',
                    });
                }
            });
            return results.slice(0, 20);
        }""")
        return comments
    except Exception as e:
        if logger:
            logger.warning(f"获取评论失败: {e}")
        return []


def _match_reply(comment_text, rules, default_replies):
    """根据规则匹配回复内容"""
    for rule in rules:
        keywords = rule.get("keywords", [])
        replies = rule.get("replies", [])
        if any(kw in comment_text for kw in keywords) and replies:
            return random.choice(replies)
    return random.choice(default_replies)


async def _do_reply(page, comment, reply_text, logger):
    """执行回复操作"""
    try:
        # 尝试找回复按钮并点击
        reply_btns = page.locator('text=回复').all()
        if len(reply_btns) > 0:
            await reply_btns[0].click()
            await page.wait_for_timeout(1000)

            # 找输入框
            textarea = page.locator('textarea, [contenteditable="true"]').first
            if await textarea.count() > 0:
                await textarea.type(reply_text, delay=50)
                await page.wait_for_timeout(500)

                # 发送
                send_btn = page.locator('button:has-text("发送"), button:has-text("回复")').first
                if await send_btn.count() > 0:
                    await send_btn.click()
                    return True

                # 尝试回车发送
                await page.keyboard.press("Enter")
                return True
        return False
    except Exception as e:
        if logger:
            logger.debug(f"回复失败: {e}")
        return False


def _load_replied_ids():
    """加载已回复的评论 ID"""
    if REPLIED_FILE.exists():
        try:
            with open(REPLIED_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            pass
    return set()


def _save_replied_ids(replied_ids):
    """保存已回复的评论 ID"""
    REPLIED_FILE.parent.mkdir(parents=True, exist_ok=True)
    # 只保留最近 1000 条
    ids_list = list(replied_ids)[-1000:]
    with open(REPLIED_FILE, "w", encoding="utf-8") as f:
        json.dump(ids_list, f, ensure_ascii=False)


async def _save_state(context):
    """保存浏览器状态"""
    BROWSER_STATE_DIR.mkdir(parents=True, exist_ok=True)
    await context.storage_state(path=str(STATE_FILE))
