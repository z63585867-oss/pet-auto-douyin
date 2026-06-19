#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""首次运行：下载1条高清视频 → 处理 → 打开浏览器登录 → 上传存草稿"""

import sys
import asyncio
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src.utils import load_config, setup_logging, ensure_dirs
from src.downloader import search_and_download
from src.selector import score_video
from src.processor import process_video
from src.subtitle import generate_subtitle_data


def main():
    config = load_config()
    config.setdefault("logging", {})["level"] = "DEBUG"
    logger = setup_logging(config)
    ensure_dirs()

    print("=" * 60)
    print("  宠物星球 - 首次运行")
    print("=" * 60)

    # ---- Step 1: 下载 ----
    print("\n[1/3] 搜索下载国外宠物视频...")
    videos = search_and_download(max_videos=5, logger=logger)
    if not videos:
        print("[X] 没有下载到视频，请检查网络后重试")
        return
    print(f"  下载了 {len(videos)} 条视频")

    # ---- Step 2: 筛选 + 处理最佳的一条 ----
    print("\n[2/3] 筛选评分 & 视频处理...")
    best = None
    best_score = 0
    for vpath in videos:
        result = score_video(vpath, logger=logger)
        print(f"  {Path(vpath).name}: {result['score']}分 [{result.get('suggested_category', 'unknown')}]")
        if result["passed"] and result["score"] > best_score:
            best_score = result["score"]
            best = {"path": vpath, "category": result.get("suggested_category", "反差反转")}

    if not best:
        print("[X] 没有通过筛选的视频，请重试")
        return

    print(f"\n  [OK] 选中最佳: {Path(best['path']).name} ({best_score}分)")
    subtitle_data = generate_subtitle_data(best["path"], best["category"])
    output = process_video(best["path"], best["category"], subtitle_data, logger)
    if not output:
        print("[X] 视频处理失败")
        return
    print(f"  处理完成: {output}")

    # ---- Step 3: 打开浏览器上传 ----
    print("\n[3/3] 打开浏览器 - 请扫码登录抖音创作者后台")
    print("  " + "-" * 50)
    print("  [!]️  浏览器窗口将弹出，请扫码登录")
    print("  登录后视频会自动上传存为草稿")
    print("  " + "-" * 50)

    asyncio.run(_upload_draft(output, best["category"], config, logger))


async def _upload_draft(video_path, category, config, logger):
    """上传视频并保存为草稿"""
    from playwright.async_api import async_playwright
    import time
    import random

    output_path = str(Path(video_path).resolve())
    from src.utils import BROWSER_STATE_DIR

    state_file = BROWSER_STATE_DIR / "douyin_state.json"

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )

        if state_file.exists():
            context = await browser.new_context(
                storage_state=str(state_file),
                viewport={"width": 1280, "height": 900},
            )
            print("  [OK] 检测到已登录状态，跳过扫码")
        else:
            context = await browser.new_context(viewport={"width": 1280, "height": 900})

        page = await context.new_page()
        page.set_default_timeout(60000)

        # 打开创作者中心
        upload_url = "https://creator.douyin.com/creator-micro/content/upload"
        await page.goto(upload_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(3000)

        # 检查登录
        logged_in = await page.evaluate("""() => {
            return document.cookie.includes('sessionid') || document.querySelector('[class*="avatar"]') !== null;
        }""")

        if not logged_in:
            print("\n  [!]️  请在浏览器中扫码登录抖音！")
            print("  登录后程序会自动继续...\n")
            for _ in range(40):  # 等 2 分钟
                await page.wait_for_timeout(3000)
                logged_in = await page.evaluate("""() => {
                    return document.cookie.includes('sessionid') || document.querySelector('[class*="avatar"]') !== null;
                }""")
                if logged_in:
                    print("  [OK] 登录成功！")
                    break

        if not logged_in:
            print("[X] 登录超时，请重新运行")
            await browser.close()
            return

        # 保存登录状态
        BROWSER_STATE_DIR.mkdir(parents=True, exist_ok=True)
        await context.storage_state(path=str(state_file))

        # 如果在别的页面，跳回上传页
        if "upload" not in page.url:
            await page.goto(upload_url, wait_until="domcontentloaded")
            await page.wait_for_timeout(3000)

        # 上传视频文件
        print("  正在上传视频...")
        try:
            # 找文件上传 input
            file_input = page.locator('input[type="file"]').first
            if await file_input.count() == 0:
                # 尝试点击上传区域触发
                await page.locator('body').click(position={"x": 400, "y": 300})
                await page.wait_for_timeout(2000)
                file_input = page.locator('input[type="file"]').first

            await file_input.set_input_files(output_path)
            print(f"  视频已选择: {Path(output_path).name}")
        except Exception as e:
            print(f"  [X] 上传失败: {e}")
            await page.screenshot(path=str(BROWSER_STATE_DIR / "upload_error.png"))
            await browser.close()
            return

        # 等待上传完成
        print("  等待视频处理...")
        for i in range(60):
            await page.wait_for_timeout(3000)
            done = await page.evaluate("""() => {
                let body = document.body.innerText || '';
                return body.includes('编辑') || document.querySelector('input[placeholder*="标题"]') !== null;
            }""")
            if done:
                print(f"  上传完成！(等待了 {(i+1)*3}s)")
                break

        # 从标题模板中选一个
        templates = config.get("title_templates", {}).get(category, ["这也太可爱了吧！#萌宠 #宠物"])
        title = random.choice(templates)

        # 填写标题
        try:
            title_input = page.locator('input[placeholder*="标题"]').first
            if await title_input.count() == 0:
                title_input = page.locator('[class*="title"] input').first
            if await title_input.count() > 0:
                await title_input.click()
                await page.wait_for_timeout(500)
                await title_input.fill(title)
                print(f"  标题: {title}")
        except Exception:
            print("  [!]️  未能自动填写标题")

        # 找"存草稿"或"发布"按钮 - 优先存草稿
        await page.wait_for_timeout(2000)

        # 尝试找存草稿按钮
        draft_clicked = False
        draft_selectors = [
            'text=存草稿',
            'text=保存草稿',
            'button:has-text("草稿")',
        ]
        for sel in draft_selectors:
            try:
                btn = page.locator(sel).first
                if await btn.count() > 0:
                    await btn.click()
                    draft_clicked = True
                    print("  [OK] 已保存为草稿！")
                    break
            except Exception:
                continue

        if not draft_clicked:
            print("\n  [!]️  没找到「存草稿」按钮")
            print("  视频已上传，请手动在浏览器中点击「存草稿」或「发布」")
            print("  浏览器保持打开 60 秒，操作完不要关...")
            await page.wait_for_timeout(60000)

        # 保存状态
        await context.storage_state(path=str(state_file))
        await page.wait_for_timeout(2000)
        await browser.close()

    print("\n" + "=" * 60)
    print("  [OK] 完成！去抖音创作者后台查看草稿箱")
    print("  https://creator.douyin.com")
    print("=" * 60)


if __name__ == "__main__":
    main()
