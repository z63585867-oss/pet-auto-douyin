"""抖音上传模块 - 持久化登录 + JS点击 + 文件选择器"""

import sys, re, asyncio
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from playwright.async_api import async_playwright
from src.utils import BROWSER_STATE_DIR

USER_DATA = str(Path("data/browser_state/persistent").resolve())


async def _dismiss_popups(page):
    for _ in range(5):
        closed = False
        for text in ["我知道了", "知道了", "确定"]:
            try:
                btn = page.locator(f"button:has-text('{text}')").first
                if await btn.count() > 0 and await btn.is_visible(timeout=500):
                    await btn.click()
                    await page.wait_for_timeout(1000)
                    closed = True
            except:
                pass
        if not closed:
            break


async def _js_click(page, text):
    result = await page.evaluate(f"""() => {{
        for(let b of document.querySelectorAll('button'))
            if(b.innerText && b.innerText.includes('{text}') && !b.disabled)
                {{ b.click(); return 'ok'; }}
        return 'nf';
    }}""")
    return result == "ok"


def _get_cover_path(category):
    """根据视频类别找对应封面"""
    cover_dir = Path("data/assets/covers")
    cover_file = cover_dir / f"cover_{category}.png"
    if cover_file.exists():
        return str(cover_file.resolve())
    # Fallback to any cover
    covers = list(cover_dir.glob("cover_*.png"))
    return str(covers[0].resolve()) if covers else None


def category_from_title(title):
    """从标题推断类别"""
    title = title or ""
    if "搞笑" in title or "翻车" in title or "笑" in title:
        return "搞笑翻车"
    if "智商" in title or "聪明" in title or "技能" in title:
        return "技能展示"
    if "治愈" in title or "蜕变" in title or "救" in title:
        return "治愈时刻"
    if "破防" in title or "反应" in title or "懵" in title:
        return "人类反应"
    if "反转" in title or "结局" in title:
        return "反差反转"
    return "每日萌宠"


def upload_video(video_path, title, tags=None, schedule_time=None, logger=None):
    return asyncio.run(_upload(video_path, title, logger))


async def _upload(video_path, title, logger):
    abs_path = str(Path(video_path).resolve())
    if not Path(abs_path).exists():
        if logger: logger.error(f"Video not found: {abs_path}")
        return False

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA,
            headless=False,
            viewport={"width": 1280, "height": 900},
        )
        page = await context.new_page()
        page.set_default_timeout(30000)

        try:
            # 1. Open upload page
            await page.goto("https://creator.douyin.com/creator-micro/content/upload",
                            wait_until="domcontentloaded")
            await page.wait_for_timeout(8000)
            await _dismiss_popups(page)

            # 2. Login check (usually persistent login works)
            body = await page.evaluate("document.body ? document.body.innerText || '' : ''")
            if "扫码登录" in body and "creator" in body:
                if logger: logger.warning("Need QR login - persistent session expired?")
                return False

            # 3. Upload - frame input (most reliable) then file chooser fallback
            if logger: logger.info("Uploading...")
            uploaded = False
            # Method A: frame input
            for idx, frame in enumerate(page.frames):
                fi = frame.locator("input[type=file]")
                if await fi.count() > 0:
                    await fi.first.set_input_files(abs_path)
                    uploaded = True
                    if logger: logger.info(f"Uploaded via frame {idx}")
                    break
            # Method B: file chooser fallback
            if not uploaded:
                try:
                    async with page.expect_file_chooser(timeout=30000) as fc:
                        await page.locator("body").click(position={"x": 540, "y": 350})
                    chooser = await fc.value
                    await chooser.set_files(abs_path)
                    uploaded = True
                    if logger: logger.info("Uploaded via file chooser")
                except Exception as e:
                    if logger: logger.error(f"Upload failed: {e}")
                    return False

            # 4. Wait for processing + fill title
            for i in range(90):
                await page.wait_for_timeout(2000)
                ti = page.locator('input[placeholder*="标题"]').first
                if await ti.count() > 0:
                    await ti.fill(title)
                    if logger: logger.info(f"Title filled ({(i+1)*2}s), waiting 90s...")
                    await page.wait_for_timeout(90000)
                    break
                if i % 15 == 14 and logger:
                    logger.debug(f"  Processing... ({(i+1)*2}s)")

            await _dismiss_popups(page)
            await page.wait_for_timeout(2000)

            # 5. Set cover image (if available)
            cover_path = _get_cover_path(category_from_title(title))
            if cover_path:
                try:
                    # Look for cover upload button
                    cover_btn = page.locator('text=编辑封面').first
                    if await cover_btn.count() == 0:
                        cover_btn = page.locator('text=封面').first
                    if await cover_btn.count() > 0 and await cover_btn.is_visible(timeout=3000):
                        await cover_btn.click()
                        await page.wait_for_timeout(2000)
                        # Upload cover
                        async with page.expect_file_chooser(timeout=10000) as fc:
                            await page.locator('text=上传封面').first.click()
                        chooser = await fc.value
                        await chooser.set_files(cover_path)
                        await page.wait_for_timeout(2000)
                        # Confirm
                        for t in ['确定', '完成', '保存']:
                            b = page.locator(f"button:has-text('{t}')").first
                            if await b.count() > 0 and await b.is_visible(timeout=1000):
                                await b.click()
                                break
                        if logger: logger.info("Cover set")
                except Exception as e:
                    if logger: logger.debug(f"Cover setting skipped: {e}")

            # 6. JS click publish
            ok = await _js_click(page, "发布")
            if logger: logger.info(f"Publish clicked: {ok}")

            await page.wait_for_timeout(10000)
            await _dismiss_popups(page)
            await page.wait_for_timeout(5000)

            # 6. Verify
            await page.goto("https://creator.douyin.com/creator-micro/content/manage")
            await page.wait_for_timeout(8000)
            body = await page.evaluate("document.body.innerText")
            nums = re.findall(r"共\s*(\d+)\s*个?作品", body)
            count = int(nums[0]) if nums else 0

            if logger:
                logger.info(f"Total works: {count}")

            return True

        except Exception as e:
            if logger:
                logger.error(f"Upload failed: {e}")
            return False
        finally:
            await context.close()
