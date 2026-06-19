#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成桌面图标 ICO 文件"""

from PIL import Image, ImageDraw, ImageFont
import math

SIZES = [256, 128, 64, 48, 32, 16]


def draw_icon(size):
    """画一个可爱的宠物星球图标"""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    margin = size * 0.08
    cx = size / 2
    cy = size / 2

    # 圆角方形背景
    bg_r = size * 0.42
    draw.rounded_rectangle(
        [(margin, margin), (size - margin, size - margin)],
        radius=int(size * 0.2),
        fill=(102, 78, 218),  # 紫色
    )

    # 星球（橙色渐变模拟）
    planet_r = int(size * 0.25)
    for i in range(planet_r, 0, -2):
        ratio = i / planet_r
        r = int(255 - 50 * ratio)
        g = int(180 - 100 * (1 - ratio))
        b = int(80 - 50 * (1 - ratio))
        draw.ellipse(
            [(cx - i, cy - i * 0.9), (cx + i, cy + i * 0.9)],
            fill=(r, g, b),
        )

    # 星球高光
    highlight_r = int(planet_r * 0.35)
    draw.ellipse(
        [(cx - highlight_r * 1.5, cy - planet_r * 0.5),
         (cx - highlight_r * 0.3, cy - planet_r * 0.1)],
        fill=(255, 240, 200, 120),
    )

    # 爪印（白色简化版）
    paw_cy = int(cy * 0.95)
    paw_cx = int(cx * 0.9)
    paw_s = size * 0.12
    # 主肉垫
    draw.ellipse(
        [(paw_cx - paw_s * 0.4, paw_cy - paw_s * 0.1),
         (paw_cx + paw_s * 0.4, paw_cy + paw_s * 0.5)],
        fill=(255, 255, 255, 230),
    )
    # 小趾垫
    toe_s = paw_s * 0.22
    offsets = [
        (-paw_s * 0.25, -paw_s * 0.2),
        (-paw_s * 0.06, -paw_s * 0.32),
        (paw_s * 0.1, -paw_s * 0.28),
        (paw_s * 0.24, -paw_s * 0.12),
    ]
    for ox, oy in offsets:
        draw.ellipse(
            [(paw_cx + ox - toe_s, paw_cy + oy - toe_s),
             (paw_cx + ox + toe_s, paw_cy + oy + toe_s)],
            fill=(255, 255, 255, 220),
        )

    # 星星点缀
    stars = [
        (cx * 0.6, cy * 0.35),
        (cx * 1.4, cy * 0.5),
        (cx * 0.55, cy * 1.2),
        (cx * 1.55, cy * 1.1),
    ]
    for sx, sy in stars:
        star_s = size * 0.03
        draw.ellipse(
            [(sx - star_s, sy - star_s), (sx + star_s, sy + star_s)],
            fill=(255, 240, 180, 180),
        )

    return img


def main():
    images = []
    for size in SIZES:
        img = draw_icon(size)
        images.append(img)
        print(f"  {size}x{size} OK")

    output = "desktop_app/icon.ico"
    images[0].save(
        output,
        format="ICO",
        sizes=[(s, s) for s in SIZES],
    )
    print(f"\nIcon saved: {output}")


if __name__ == "__main__":
    import os
    os.makedirs("desktop_app", exist_ok=True)
    main()
