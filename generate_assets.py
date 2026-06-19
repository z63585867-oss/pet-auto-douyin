#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成抖音头像和背景图"""

import math
from PIL import Image, ImageDraw, ImageFont, ImageFilter


def create_gradient(size, color1, color2, angle=180):
    """创建渐变背景"""
    w, h = size
    img = Image.new("RGBA", (w, h))
    draw = ImageDraw.Draw(img)

    for y in range(h):
        ratio = y / h if angle == 180 else (1 - y / h)
        r = int(color1[0] + (color2[0] - color1[0]) * ratio)
        g = int(color1[1] + (color2[1] - color1[1]) * ratio)
        b = int(color1[2] + (color2[2] - color1[2]) * ratio)
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    return img


def get_font(size, bold=True):
    """获取字体"""
    font_paths = [
        "C:/Windows/Fonts/msyhbd.ttf",   # 微软雅黑粗体
        "C:/Windows/Fonts/msyh.ttc",      # 微软雅黑常规
        "C:/Windows/Fonts/simhei.ttf",    # 黑体
        "C:/Windows/Fonts/STZHONGS.TTF",  # 华文中宋
    ]
    for fp in font_paths:
        try:
            return ImageFont.truetype(fp, size)
        except Exception:
            continue
    return ImageFont.load_default()


def draw_circle(draw, center, radius, fill, outline=None, width=0):
    """画圆"""
    x, y = center
    bbox = [x - radius, y - radius, x + radius, y + radius]
    draw.ellipse(bbox, fill=fill, outline=outline, width=width)


def draw_paw(draw, center, size, color):
    """画爪印"""
    cx, cy = center
    s = size

    # 主肉垫
    draw.ellipse([cx - s * 0.5, cy - s * 0.1, cx + s * 0.5, cy + s * 0.6], fill=color)

    # 四个小趾垫
    pad_r = s * 0.18
    offsets = [
        (-s * 0.28, -s * 0.25),
        (-s * 0.08, -s * 0.4),
        (s * 0.12, -s * 0.35),
        (s * 0.3, -s * 0.15),
    ]
    for ox, oy in offsets:
        draw.ellipse(
            [cx + ox - pad_r, cy + oy - pad_r, cx + ox + pad_r, cy + oy + pad_r],
            fill=color,
        )


def draw_star(draw, center, size, color, points=4):
    """画星星"""
    cx, cy = center
    r1 = size
    r2 = size * 0.4

    vertices = []
    for i in range(points * 2):
        angle = math.pi / 2 + math.pi * i / points
        r = r1 if i % 2 == 0 else r2
        x = cx + r * math.cos(angle)
        y = cy - r * math.sin(angle)
        vertices.append((x, y))

    draw.polygon(vertices, fill=color)


def create_profile_picture():
    """生成头像：400x400"""
    size = 400
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 圆形遮罩区域
    mask = Image.new("L", (size, size), 0)
    mask_draw = ImageDraw.Draw(mask)
    draw_circle(mask_draw, (size // 2, size // 2), size // 2 - 4, 255)

    # 背景渐变（暖橙到粉紫）
    bg = create_gradient((size, size), (255, 107, 66), (255, 82, 148))
    # 圆形裁剪
    circle_img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    circle_bg = Image.new("RGBA", (size, size))
    circle_bg.paste(bg)

    # 大圆底
    draw_circle(draw, (size // 2, size // 2), size // 2 - 4, None, (255, 255, 255, 80), 6)

    # 中心星球
    planet_cx, planet_cy = size // 2, size // 2 - 20
    planet_r = 80

    # 星球主体
    draw_circle(draw, (planet_cx, planet_cy), planet_r, (255, 255, 255, 240))

    # 星球光晕（外环）
    for i in range(3):
        alpha = 100 - i * 25
        draw_circle(
            draw, (planet_cx, planet_cy), planet_r + 15 + i * 8,
            None, (255, 255, 255, alpha), 2
        )

    # 星球上的爪印
    draw_paw(draw, (planet_cx, planet_cy - 5), 50, (255, 107, 66, 220))

    # 星球光环
    ring_bbox = [
        planet_cx - planet_r - 25, planet_cy - planet_r - 25,
        planet_cx + planet_r + 25, planet_cy + planet_r + 25,
    ]
    # 画半圆环
    for angle in range(30, 150, 3):
        rad = math.radians(angle)
        rx = planet_cx + (planet_r + 30) * math.cos(rad)
        ry = planet_cy + (planet_r + 30) * math.sin(rad)
        # 画小亮点
        draw.ellipse([rx - 2, ry - 2, rx + 2, ry + 2], fill=(255, 200, 100, 200))

    # 小星星装饰
    stars_positions = [
        (60, 80), (330, 70), (50, 280), (340, 290),
        (80, 180), (310, 200), (200, 50),
    ]
    for sx, sy in stars_positions:
        sz = 6 if (sx + sy) % 3 == 0 else 4
        draw_star(draw, (sx, sy), sz, (255, 225, 150, 200))

    # 底部文字 "宠物星球"
    font = get_font(32)
    text = "宠物星球"
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx, ty = (size - tw) // 2, size - 65
    # 文字阴影
    draw.text((tx + 1, ty + 1), text, font=font, fill=(0, 0, 0, 60))
    draw.text((tx, ty), text, font=font, fill=(255, 255, 255, 250))

    # 输出
    img = img.resize((200, 200), Image.LANCZOS)
    output_path = "data/assets/profile_picture.png"
    import os
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    img.save(output_path, "PNG")
    print(f"头像已生成: {output_path}")
    return output_path


def create_background():
    """生成背景图：1080x1920（抖音个人主页背景）"""
    w, h = 1080, 1920
    img = Image.new("RGBA", (w, h))
    draw = ImageDraw.Draw(img)

    # ---- 深空渐变背景 ----
    bg = create_gradient((w, h), (25, 15, 65), (10, 5, 35))
    img.paste(bg, (0, 0))

    # ---- 星云光晕 ----
    # 顶部光晕
    nebula1 = Image.new("RGBA", (600, 500))
    nd1 = ImageDraw.Draw(nebula1)
    for i in range(20):
        r = 250 - i * 8
        alpha = 8 - i * 0.35
        if alpha <= 0:
            break
        draw_circle(nd1, (300, 200), r, (130, 80, 200, int(alpha)))
    nebula1 = nebula1.filter(ImageFilter.GaussianBlur(40))
    img.paste(nebula1, (500, -100), nebula1)

    # 底部光晕
    nebula2 = Image.new("RGBA", (600, 400))
    nd2 = ImageDraw.Draw(nebula2)
    for i in range(15):
        r = 200 - i * 10
        alpha = 10 - i * 0.6
        if alpha <= 0:
            break
        draw_circle(nd2, (300, 250), r, (255, 130, 80, int(alpha)))
    nebula2 = nebula2.filter(ImageFilter.GaussianBlur(30))
    img.paste(nebula2, (100, 1400), nebula2)

    # ---- 星星 ----
    import random
    random.seed(42)
    for _ in range(120):
        sx = random.randint(50, w - 50)
        sy = random.randint(50, h - 50)
        sr = random.randint(1, 3)
        alpha = random.randint(80, 220)
        draw.ellipse([sx - sr, sy - sr, sx + sr, sy + sr],
                     fill=(255, 255, 255, alpha))

    # 大星星
    for _ in range(15):
        sx = random.randint(100, w - 100)
        sy = random.randint(100, h - 300)
        sz = random.randint(4, 8)
        draw_star(draw, (sx, sy), sz, (255, 240, 180, random.randint(120, 200)))

    # ---- 中央大星球 ----
    planet_cx = w // 2
    planet_cy = 600
    planet_r = 200

    # 光晕
    glow = Image.new("RGBA", (w, 500))
    gd = ImageDraw.Draw(glow)
    for i in range(30):
        r = planet_r + 40 + i * 8
        alpha = 40 - i * 1.3
        if alpha <= 0:
            break
        draw_circle(gd, (planet_cx, 250), r, (255, 255, 255, int(alpha)))
    glow = glow.filter(ImageFilter.GaussianBlur(15))
    img.paste(glow, (0, planet_cy - 250), glow)

    # 星球主体
    planet_center = (planet_cx, planet_cy)
    draw_circle(draw, planet_center, planet_r, (255, 255, 255, 15))
    draw_circle(draw, planet_center, planet_r - 5, None, (255, 255, 255, 40), 3)

    # 星球内装饰 - 大爪印
    draw_paw(draw, (planet_cx, planet_cy - 10), 160, (255, 255, 255, 180))

    # 环
    for angle in range(0, 360, 2):
        rad = math.radians(angle)
        rx = planet_cx + (planet_r + 50) * math.cos(rad)
        ry = planet_cy + (planet_r + 50) * math.sin(rad)
        if 30 < angle < 210:  # 只画一半环
            r = 2
            alpha = 150 if angle < 120 else 100
            draw.ellipse([rx - r, ry - r, rx + r, ry + r],
                         fill=(255, 220, 150, alpha))

    # ---- 标题文字 ----
    title_font = get_font(120)
    title = "宠物星球"
    bbox = draw.textbbox((0, 0), title, font=title_font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx, ty = (w - tw) // 2, 1000

    # 发光效果
    for offset in range(5, 0, -1):
        draw.text((tx, ty + offset), title, font=title_font,
                  fill=(255, 255, 255, 10 + offset * 3))
    draw.text((tx, ty), title, font=title_font, fill=(255, 255, 255, 250))

    # ---- 副标题 ----
    sub_font = get_font(45)
    subtitle = "每日萌宠 · 治愈你的每一天"
    bbox = draw.textbbox((0, 0), subtitle, font=sub_font)
    sw, sh = bbox[2] - bbox[0], bbox[3] - bbox[1]
    sx = (w - sw) // 2
    draw.text((sx, ty + th + 30), subtitle, font=sub_font, fill=(255, 255, 255, 160))

    # ---- 底部装饰爪印 ----
    for i, (px, py) in enumerate([
        (200, 1450), (500, 1520), (780, 1480), (350, 1650), (650, 1620)
    ]):
        alpha = 60 + i * 15
        sz = 30 + i * 5
        draw_paw(draw, (px, py), sz, (255, 255, 255, alpha))

    # ---- 底部信息 ----
    info_font = get_font(30)
    info_text = "🐱 每天更新可爱小动物 🐶"
    bbox = draw.textbbox((0, 0), info_text, font=info_font)
    iw, ih = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((w - iw) // 2, h - 120), info_text, font=info_font,
              fill=(255, 255, 255, 100))

    # 输出
    output_path = "data/assets/background.png"
    import os
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    img.save(output_path, "PNG")
    print(f"背景图已生成: {output_path} ({w}x{h})")
    return output_path


if __name__ == "__main__":
    print("=" * 50)
    print("宠物星球 - 抖音头像 & 背景图生成")
    print("=" * 50)
    create_profile_picture()
    create_background()
    print("\n✅ 全部生成完成！文件在 data/assets/ 目录下")
