#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""上传视频到抖音 - 完整自动发布（持久化登录 + JS原生点击）"""

import sys, json, asyncio, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from playwright.async_api import async_playwright

TITLE = "铲屎官当场破防！！！狗子对邮递员的反应笑死 #萌宠 #狗狗"
USER_DATA = str(Path("data/browser_state/persistent").resolve())


def load_video_path():
    with open("data/assets/last_processed.json", "r", encoding="utf-8") as f:
        return json.load(f)["path"]


async def dismiss_popups(page):
    """关闭弹窗"""
    for _ in range(5):
        closed = False
        for text in ["我知道了", "知道了", "确定"]:
            try:
                btn = page.locator(f'button:has-text("{text}")').first
                if await btn.count() > 0 and await btn.is_visible(timeout=1000):
                    await btn.click()
                    await page.wait_for_timeout(1000)
                    closed = True
            except:
                pass
        if not closed:
            break


async def js_click(page, button_text):
    """用 JS 原生点击按钮（抖音认这个）"""
    result = await page.evaluate(f"""() => {{
        let btns = document.querySelectorAll('button');
        for(let b of btns) {{
            if(b.innerText && b.innerText.includes('{button_text}') && !b.disabled) {{
                b.click();
                return 'ok';
            }}
        }}
        return 'not_found';
    }}""")
    return result == "ok"


async def upload_and_publish(video_path, title):
    """上传视频并发布"""
    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA,
            headless=False,
            viewport={"width": 1280, "height": 900},
        )
        page = await context.new_page()
        page.set_default_timeout(30000)

        # 1. 打开上传页
        await page.goto(
            "https://creator.douyin.com/creator-micro/content/upload",
            wait_until="domcontentloaded",
        )
        await page.wait_for_timeout(5000)
        await dismiss_popups(page)

        # 检查登录
        body = await page.evaluate("document.body ? document.body.innerText || '' : ''")
        if "扫码登录" in body:
            print(">>> 请扫码登录（仅此一次）")
            for i in range(120):
                await page.wait_for_timeout(2000)
                body = await page.evaluate("document.body ? document.body.innerText || '' : ''")
                if "内容管理" in body:
                    print("登录成功！状态已保存")
                    break
            await page.wait_for_timeout(3000)
            await dismiss_popups(page)
            # 重新导航到上传页
            await page.goto(
                "https://creator.douyin.com/creator-micro/content/upload",
                wait_until="domcontentloaded",
            )
            await page.wait_for_timeout(5000)

        # 2. 点上传区域 → 文件选择器
        print("选择视频文件...")
        btn = page.locator("text=上传视频").first
        if await btn.count() == 0:
            btn = page.locator("text=点击上传").first
        if await btn.count() > 0:
            async with page.expect_file_chooser(timeout=15000) as fc:
                await btn.click()
            chooser = await fc.value
            await chooser.set_files(video_path)
            print("文件已选择")
        else:
            print("FAIL: 找不到上传按钮")
            await context.close()
            return False

        # 3. 等转码 + 填标题
        print("等待转码...")
        title_filled = False
        for i in range(90):
            await page.wait_for_timeout(2000)
            ti = page.locator('input[placeholder*="标题"]').first
            if await ti.count() > 0:
                await ti.fill(title)
                print(f"标题已填 ({(i + 1) * 2}s)")
                # 等更久——标题出现 ≠ 转码完成
                print("等待转码完全结束...")
                await page.wait_for_timeout(60000)
                title_filled = True
                break
            if i % 15 == 14:
                print(f"  处理中... ({(i + 1) * 2}s)")

        if not title_filled:
            print("FAIL: 标题框未出现")
            await context.close()
            return False

        await dismiss_popups(page)
        await page.wait_for_timeout(2000)

        # 4. JS 原生点击「发布」
        print("发布中...")
        ok = await js_click(page, "发布")
        if not ok:
            ok = await js_click(page, "立即发布")
        if not ok:
            print("FAIL: 找不到发布按钮")
            await context.close()
            return False

        print("已点击发布，等待提交...")
        await page.wait_for_timeout(10000)
        await dismiss_popups(page)
        await page.wait_for_timeout(5000)

        # 5. 验证结果
        await page.goto("https://creator.douyin.com/creator-micro/content/manage")
        await page.wait_for_timeout(8000)
        body = await page.evaluate("document.body.innerText")
        nums = re.findall(r"共\s*(\d+)\s*个?作品", body)
        count = int(nums[0]) if nums else 0

        if count > 0:
            print(f">>> 发布成功！作品数: {count}")
            await context.close()
            return True
        else:
            print(">>> 作品数仍为 0，发布可能失败")
            await context.close()
            return False


async def main():
    video_path = load_video_path()
    abs_path = str(Path(video_path).resolve())
    print(f"Video: {Path(abs_path).name} ({Path(abs_path).stat().st_size / 1024 / 1024:.1f}MB)")
    success = await upload_and_publish(abs_path, TITLE)
    print(f"Result: {'SUCCESS' if success else 'FAILED'}")


if __name__ == "__main__":
    asyncio.run(main())
