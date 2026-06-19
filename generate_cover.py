#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成抖音统一封面 - 分板块品牌化"""

import sys, asyncio
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from playwright.async_api import async_playwright


COVERS = {
    "搞笑翻车": {"color": "#FF6B35", "icon": "😂", "subtitle": "今日快乐源泉"},
    "治愈时刻": {"color": "#FF9ECD", "icon": "💕", "subtitle": "治愈你的每一天"},
    "技能展示": {"color": "#4ECDC4", "icon": "🤯", "subtitle": "聪明得不像话"},
    "每日萌宠": {"color": "#FFD93D", "icon": "🐾", "subtitle": "可爱到犯规"},
    "反差反转": {"color": "#6C5CE7", "icon": "🔄", "subtitle": "结局想不到"},
    "人类反应": {"color": "#E17055", "icon": "😱", "subtitle": "铲屎官破防现场"},
}

HTML_TEMPLATE = """<!DOCTYPE html><html><head><meta charset="UTF-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:"Microsoft YaHei","PingFang SC",sans-serif}}
.cover{{width:1080px;height:1920px;position:relative;overflow:hidden;
  background:linear-gradient(170deg,{color}22 0%,{color}11 30%,#0a0a1a 100%);}}
.bg-circle{{position:absolute;width:800px;height:800px;border-radius:50%;
  background:radial-gradient(circle,{color}30 0%,transparent 70%);
  top:-200px;right:-100px;}}
.bg-circle2{{position:absolute;width:500px;height:500px;border-radius:50%;
  background:radial-gradient(circle,{color}20 0%,transparent 70%);
  bottom:100px;left:-100px;}}
.brand{{position:absolute;top:60px;width:100%;text-align:center;z-index:10;}}
.brand-text{{font-size:36px;font-weight:700;color:{color};letter-spacing:8px;opacity:0.9;}}
.section-badge{{position:absolute;top:140px;left:50%;transform:translateX(-50%);
  background:{color}33;border:2px solid {color}66;border-radius:50px;
  padding:16px 40px;z-index:10;}}
.section-icon{{font-size:48px;}}
.section-label{{font-size:32px;font-weight:700;color:{color};margin-left:12px;}}
.section-sub{{font-size:22px;color:{color}99;text-align:center;margin-top:6px;}}
.main-title{{position:absolute;top:55%;left:50%;transform:translate(-50%,-50%);
  text-align:center;z-index:10;width:80%;}}
.title-text{{font-size:72px;font-weight:900;color:white;
  text-shadow:0 4px 30px {color}66;line-height:1.3;}}
.bottom-bar{{position:absolute;bottom:80px;width:100%;text-align:center;z-index:10;}}
.bottom-logo{{font-size:28px;color:{color}88;letter-spacing:6px;}}
.bottom-tag{{font-size:20px;color:#ffffff44;margin-top:8px;letter-spacing:4px;}}
.stars{{position:absolute;inset:0;z-index:1;}}
</style></head><body>
<div class="cover">
  <div class="bg-circle"></div><div class="bg-circle2"></div>
  <div class="brand"><div class="brand-text">宠物星球</div></div>
  <div class="section-badge">
    <span class="section-icon">{icon}</span>
    <span class="section-label">{label}</span>
    <div class="section-sub">{subtitle}</div>
  </div>
  <div class="main-title"><div class="title-text">{title}</div></div>
  <div class="bottom-bar">
    <div class="bottom-logo">PET PLANET</div>
    <div class="bottom-tag">每天更新可爱小动物 · 关注不迷路</div>
  </div>
</div>
</body></html>"""

OUTPUT_DIR = Path("data/assets/covers")


def generate_cover_html(category, title_text):
    cfg = COVERS.get(category, COVERS["每日萌宠"])
    return HTML_TEMPLATE.format(
        color=cfg["color"], icon=cfg["icon"], label=category,
        subtitle=cfg["subtitle"], title=title_text,
    )


async def render_cover(category, title_text, output_name):
    html = generate_cover_html(category, title_text)
    html_path = OUTPUT_DIR / "_temp.html"
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(html, encoding="utf-8")

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1080, "height": 1920})
        await page.goto(f"file:///{html_path.as_posix()}")
        await page.wait_for_timeout(500)

        output_path = OUTPUT_DIR / f"{output_name}.png"
        await page.screenshot(path=str(output_path), type="png")
        await browser.close()

    html_path.unlink()
    return str(output_path)


async def generate_all():
    print("Generating covers for all categories...")
    for cat, cfg in COVERS.items():
        path = await render_cover(cat, cfg["subtitle"], f"cover_{cat}")
        print(f"  {cat}: {path}")
    print(f"\nDone! {len(COVERS)} covers in {OUTPUT_DIR}")


if __name__ == "__main__":
    asyncio.run(generate_all())
