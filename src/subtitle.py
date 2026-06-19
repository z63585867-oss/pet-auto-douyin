"""字幕生成模块：钩子大字 + 关键词变色 + 节奏同步"""

import random
from pathlib import Path


def generate_subtitle_data(video_path, category="反差反转", duration=None):
    """
    根据视频类型和时长生成字幕时间轴数据

    Args:
        video_path: 视频文件路径（用于获取时长）
        category: 视频类型
        duration: 视频时长（秒），如果不传则自动获取

    Returns:
        list: [{text, start, end, is_hook, color}, ...]
    """
    if duration is None:
        duration = _get_duration(video_path)

    hook_texts = _get_category_hooks(category)
    body_texts = _get_body_texts(category)
    cta_texts = _get_cta_texts(category)

    subtitle_data = []

    # ---- 0-3s: 钩子大字 ----
    hook_text = random.choice(hook_texts)
    # 分成两行显示（每行最多 8 个字）
    lines = _split_text(hook_text, 8)
    for i, line in enumerate(lines):
        subtitle_data.append({
            "text": line,
            "start": 0.2,
            "end": 3.5 + i * 0.5,
            "is_hook": True,
            "color": "yellow" if i == 0 else "white",
        })

    # ---- 3-8s: 铺垫字幕 ----
    if body_texts and duration > 5:
        body = random.choice(body_texts)
        subtitle_data.append({
            "text": body,
            "start": 4.0,
            "end": 8.5,
            "is_hook": False,
            "color": "white",
        })

    # ---- 8-18s: 核心内容 ----
    # 这里留空，让原视频画面说话
    # 只在有需要时叠加关键词
    highlight_words = ["翻车", "惊了", "破防", "懵了", "居然", "打脸", "绝了", "离谱"]
    word = random.choice(highlight_words)
    subtitle_data.append({
        "text": word + "？！",
        "start": duration * 0.4,
        "end": duration * 0.4 + 2,
        "is_hook": False,
        "color": "red",
    })

    # ---- 最后 3 秒: CTA ----
    if duration > 10:
        cta = random.choice(cta_texts)
        subtitle_data.append({
            "text": cta,
            "start": duration - 3,
            "end": duration,
            "is_hook": False,
            "color": "white",
        })

    return subtitle_data


def _get_category_hooks(category):
    """各类型的钩子文字池"""
    hooks = {
        "反差反转": [
            "看到最后3秒前别下结论 👀",
            "这结果我是真没想到…",
            "前面有多淡定后面就有多狼狈",
            "这反转我看了10遍",
            "一开始我以为很普通…结果 👀",
        ],
        "翻车合集": [
            "今日份快乐源泉 🤣",
            "没有一个动作是多余的",
            "活着全靠运气说的就是它",
            "这家宠物也太好笑了吧",
            "看完不笑你来找我 😂",
        ],
        "人类反应": [
            "铲屎官当场破防！！！",
            "主人：我到底养了个什么",
            "养宠物前的你 vs 养宠物后的你",
            "这个反应也太真实了 🤣",
            "铲屎官一天的血压变化",
        ],
        "技能展示": [
            "你家宠物有这个智商吗？",
            "看完我跪了…这是狗还是人",
            "这智商测试满分💯",
            "聪明得不像话 🤯",
            "我怀疑它是人假扮的",
        ],
        "跨物种友情": [
            "这才是真正的友谊吧 🥹",
            "两个不同世界的生命走到了一起",
            "它们的友情让人类惭愧",
            "世界破破烂烂，小动物缝缝补补",
            "谁说猫狗不能做朋友？",
        ],
        "治愈逆袭": [
            "从绝望到希望，看哭了 🥹",
            "它的一生因为一个人而改变",
            "流浪犬的逆袭之路",
            "生命的力量，从来不会被辜负",
            "当初没人要的它，现在活成了光",
        ],
    }
    return hooks.get(category, hooks["反差反转"])


def _get_body_texts(category):
    """铺垫文字"""
    texts = {
        "反差反转": ["看起来一切正常…", "注意看画面里的它 👀", "这个时候还很淡定…"],
        "翻车合集": ["准备好笑了吗…", "一个动作证明它的智商", "接下来就是见证奇迹的时刻"],
        "人类反应": ["铲屎官还没意识到发生了什么…", "注意看主人的表情变化"],
        "技能展示": ["注意第5秒的操作", "这不是特效…是真的", "看看什么叫智商碾压"],
        "跨物种友情": ["它们相遇的那一天…", "一个偶然的邂逅改变了两个生命"],
        "治愈逆袭": ["这是它刚被救回来的时候…", "我们都以为它撑不过去…"],
    }
    return texts.get(category, ["注意看…"])


def _get_cta_texts(category):
    """结尾引导互动文字"""
    return [
        "你家主子也这样吗？评论区见 🐾",
        "关注我，每天治愈一下 ❤️",
        "点赞的宝子们发财致富！",
        "评论区说说你家宠物的神操作",
        "双击屏幕给毛孩子一个小心心 ❤️",
    ]


def _split_text(text, max_chars_per_line):
    """将长文本拆分成多行（每行不超过 max_chars 个字）"""
    text = text.strip()
    if len(text) <= max_chars_per_line:
        return [text]

    # 简单分行
    lines = []
    current = ""
    for char in text:
        if len(current) >= max_chars_per_line:
            lines.append(current)
            current = char
        else:
            current += char
    if current:
        lines.append(current)
    return lines


def _get_duration(video_path):
    """获取视频时长"""
    import subprocess
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)],
            capture_output=True, text=True, timeout=10
        )
        return float(result.stdout.strip())
    except Exception:
        return 15  # 默认 15 秒
