#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""用 Playwright 把 HTML 设计稿截图成头像(400x400)和背景(1125x633)"""

import asyncio
from pathlib import Path
from playwright.async_api import async_playwright


HTML_FILE = Path(__file__).parent / "design_assets.html"
OUTPUT_DIR = Path(__file__).parent / "data" / "assets"


async def render():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(device_scale_factor=2)

        # 先设大一点的视口，确保渲染完整
        await page.set_viewport_size({"width": 1200, "height": 1000})
        await page.goto(f"file:///{HTML_FILE.as_posix()}")
        await page.wait_for_timeout(1000)

        # ---- 截图头像 400x400 ----
        avatar = page.locator(".avatar-wrapper")
        avatar_path = str(OUTPUT_DIR / "profile_picture.png")
        await avatar.screenshot(path=avatar_path, type="png")
        print(f"[OK] avatar: {avatar_path}")

        # ---- 截图背景 Banner 1125x633 ----
        bg = page.locator(".bg-wrapper")
        bg_path = str(OUTPUT_DIR / "background.png")
        await bg.screenshot(path=bg_path, type="png")
        print(f"[OK] background: {bg_path}")

        await browser.close()

    # 验证实际像素尺寸
    from PIL import Image
    a = Image.open(avatar_path)
    b = Image.open(bg_path)
    print(f"\n头像: {a.size[0]}x{a.size[1]}")
    print(f"背景: {b.size[0]}x{b.size[1]} (目标: 1125x633)")
    print("\nDone! Files in data/assets/")


if __name__ == "__main__":
    asyncio.run(render())
