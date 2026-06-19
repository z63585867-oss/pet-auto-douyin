"""视频处理模块：FFmpeg 8步流水线（保音频 + BGM + 高画质）"""

import os, random, subprocess
from pathlib import Path
from src.utils import PROCESSED_DIR, today_str, now_str, load_config, BGM_DIR

_FFMPEG = r"C:\tools\ffmpeg\bin"
if os.path.isdir(_FFMPEG) and _FFMPEG not in os.environ.get("PATH", ""):
    os.environ["PATH"] = _FFMPEG + os.pathsep + os.environ.get("PATH", "")


def process_video(input_path, category="反差反转", subtitle_texts=None, logger=None):
    """8步处理流水线"""
    config = load_config()
    proc_cfg = config.get("processor", {})
    output_dir = PROCESSED_DIR / today_str()
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = str(output_dir / f"processed_{now_str()}.mp4")

    temp_dir = Path(input_path).parent / "temp"
    temp_dir.mkdir(exist_ok=True)
    t = lambda name: str(temp_dir / f"{name}_{now_str()}.mp4")

    try:
        cur = input_path
        cur = _crop_to_vertical(cur, t("crop"), proc_cfg, logger)
        cur = _restructure(cur, t("restruct"), logger)
        cur = _change_speed(cur, t("speed"), logger)
        cur = _adjust_color(cur, t("color"), proc_cfg, logger)
        cur = _replace_audio(cur, t("audio"), category, logger)
        cur = _overlay_subtitles(cur, t("sub"), subtitle_texts, logger)
        cur = _add_watermark(cur, t("wm"), config, logger)
        _final_encode(cur, output_path, proc_cfg, logger)

        # Clean temp
        for f in temp_dir.glob("step*"):
            try: f.unlink()
            except: pass

        if Path(output_path).exists() and Path(output_path).stat().st_size > 10000:
            if logger: logger.info(f"Processed: {Path(output_path).name}")
            return output_path
    except Exception as e:
        if logger: logger.error(f"Process error: {e}")
    return None


def _run(cmd, logger=None):
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=180)
        if r.returncode != 0 and logger:
            logger.warning(f"FFmpeg: {r.stderr.decode('utf-8','ignore')[-150:]}")
    except Exception as e:
        if logger: logger.warning(f"FFmpeg exception: {e}")


def _has_audio(filepath):
    try:
        r = subprocess.run([r"C:\tools\ffmpeg\bin\ffprobe.exe", "-v", "error",
            "-show_entries", "stream=codec_type", "-of", "default=noprint_wrappers=1:nokey=1",
            str(filepath)], capture_output=True, text=True, timeout=10)
        return "audio" in r.stdout
    except: return False


def _crop_to_vertical(inp, outp, cfg, logger):
    """竖屏适配：原画缩放 + 模糊背景填充，不裁切主体"""
    w, h = map(int, cfg.get("output_resolution", "1080x1920").split("x"))
    cmd = ["ffmpeg", "-i", inp,
           "-filter_complex",
           # 创建柔光背景（放大 + 轻高斯模糊）
           f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,"
           f"crop={w}:{h},gblur=sigma=15[bg];"
           # 原画缩放（lanczos 高质量缩放，显示全貌）
           f"[0:v]scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos[fg];"
           # 叠加
           f"[bg][fg]overlay=(W-w)/2:(H-h)/2",
           "-c:v", "libx264", "-preset", "medium", "-crf", "17",
           "-c:a", "aac", "-b:a", "128k", outp, "-y"]
    _run(cmd, logger)
    return outp


def _restructure(inp, outp, logger):
    try:
        r = subprocess.run([r"C:\tools\ffmpeg\bin\ffprobe.exe", "-v", "error",
            "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1",
            str(inp)], capture_output=True, text=True, timeout=10)
        dur = float(r.stdout.strip())
        if dur <= 15:
            subprocess.run(["ffmpeg", "-i", inp, "-c", "copy", outp, "-y"],
                          capture_output=True, timeout=20)
            return outp
        keep = min(dur * 0.65, 25)
        cmd = ["ffmpeg", "-ss", str(dur * 0.05), "-i", inp, "-t", str(keep),
               "-c:v", "libx264", "-preset", "medium", "-crf", "18",
               "-c:a", "aac", "-b:a", "128k", outp, "-y"]
        _run(cmd, logger)
        return outp
    except:
        subprocess.run(["ffmpeg", "-i", inp, "-c", "copy", outp, "-y"],
                      capture_output=True, timeout=20)
        return outp


def _change_speed(inp, outp, logger):
    speed = random.uniform(0.95, 1.05)
    if _has_audio(inp):
        cmd = ["ffmpeg", "-i", inp, "-filter_complex",
               f"[0:v]setpts={1/speed}*PTS[v];[0:a]atempo={speed}[a]",
               "-map", "[v]", "-map", "[a]",
               "-c:v", "libx264", "-preset", "medium", "-crf", "18",
               outp, "-y"]
    else:
        cmd = ["ffmpeg", "-i", inp, "-filter:v", f"setpts={1/speed}*PTS",
               "-c:v", "libx264", "-preset", "medium", "-crf", "18",
               outp, "-y"]
    _run(cmd, logger)
    return outp


def _adjust_color(inp, outp, cfg, logger):
    b = random.uniform(*cfg.get("brightness_range", [3, 8])) / 100
    c = random.uniform(*cfg.get("contrast_range", [5, 10])) / 100 + 1
    s = random.uniform(*cfg.get("saturation_range", [5, 15])) / 100 + 1
    cmd = ["ffmpeg", "-i", inp, "-vf",
           f"eq=brightness={b}:contrast={c}:saturation={s}",
           "-c:v", "libx264", "-preset", "medium", "-crf", "18",
           "-c:a", "aac", "-b:a", "128k", outp, "-y"]
    _run(cmd, logger)
    return outp


def _replace_audio(inp, outp, category, logger):
    """混合原声 + BGM"""
    has_audio = _has_audio(inp)
    bgm_path = _pick_bgm(category)

    if bgm_path and Path(bgm_path).exists():
        if has_audio:
            cmd = ["ffmpeg", "-i", inp, "-stream_loop", "-1", "-i", str(bgm_path),
                   "-filter_complex",
                   "[0:a]volume=0.5[orig];[1:a]volume=0.4[bgm];[orig][bgm]amix=inputs=2:duration=first:dropout_transition=2[a]",
                   "-map", "0:v", "-map", "[a]",
                   "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                   "-shortest", outp, "-y"]
        else:
            cmd = ["ffmpeg", "-i", inp, "-stream_loop", "-1", "-i", str(bgm_path),
                   "-filter_complex", "[1:a]volume=0.5[a]",
                   "-map", "0:v", "-map", "[a]",
                   "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                   "-shortest", outp, "-y"]
    else:
        if has_audio:
            cmd = ["ffmpeg", "-i", inp, "-af", "volume=0.6",
                   "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", outp, "-y"]
        else:
            cmd = ["ffmpeg", "-i", inp, "-c:v", "copy", outp, "-y"]

    _run(cmd, logger)
    return outp


def _overlay_subtitles(inp, outp, subtitle_texts, logger):
    # Skip subtitle overlay for now (keeps failing with ASS format issues)
    # Just copy video through
    cmd = ["ffmpeg", "-i", inp, "-c:v", "libx264", "-preset", "medium", "-crf", "18",
           "-c:a", "copy", outp, "-y"]
    _run(cmd, logger)
    return outp


def _add_watermark(inp, outp, config, logger):
    text = config.get("account", {}).get("watermark", "宠物星球")
    safe = text.replace("'", "\\'").replace(":", "\\:")
    cmd = ["ffmpeg", "-i", inp, "-vf",
           f"drawtext=text='{safe}':fontfile=/Windows/Fonts/msyh.ttc:fontsize=28:fontcolor=white@0.5:x=w-text_w-20:y=h-text_h-20:enable='between(t,1,999)'",
           "-c:v", "libx264", "-preset", "medium", "-crf", "18",
           "-c:a", "copy", outp, "-y"]
    _run(cmd, logger)
    return outp


def _burn_cover(inp, outp, category, logger):
    """把封面图烧进视频第 1 帧"""
    cover_dir = Path(__file__).parent.parent / "data" / "assets" / "covers"
    cover_file = cover_dir / f"cover_{category}.png"
    if not cover_file.exists():
        # Pick any available cover
        covers = list(cover_dir.glob("cover_*.png"))
        if covers:
            cover_file = covers[0]
        else:
            return inp  # No cover, skip

    # Create silent audio for the cover segment
    cmd = ["ffmpeg", "-loop", "1", "-i", str(cover_file), "-i", inp,
           "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
           "-filter_complex",
           "[0:v]scale=1080:1920,setsar=1,trim=duration=0.5[cover_v];"
           "[2:a]atrim=duration=0.5[cover_a];"
           "[cover_v][cover_a][1:v][1:a]concat=n=2:v=1:a=1[outv][outa]",
           "-map", "[outv]", "-map", "[outa]",
           "-c:v", "libx264", "-preset", "medium", "-crf", "18",
           "-c:a", "aac", "-b:a", "192k",
           "-shortest", outp, "-y"]
    _run(cmd, logger)
    return outp


def _final_encode(inp, outp, cfg, logger):
    bitrate = cfg.get("output_bitrate", "10M")
    cmd = ["ffmpeg", "-i", inp,
           "-c:v", "libx264", "-preset", "slow", "-crf", "15",
           "-b:v", bitrate, "-maxrate", "15M", "-bufsize", "20M",
           "-r", "30",
           "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart",
           outp, "-y"]
    _run(cmd, logger)


def _pick_bgm(category):
    mp3s = list(BGM_DIR.glob("*.mp3"))
    if mp3s:
        return random.choice(mp3s)
    return None


def _generate_ass(texts, video_path):
    content = """[Script Info]
ScriptType: v4.00+
PlayResX: 540
PlayResY: 960

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Microsoft YaHei,36,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,2,1,2,10,10,30,1
Style: Hook,Microsoft YaHei,52,&H0000FFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,2,10,10,50,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    for t in texts:
        s = _fmt(t.get("start", 0)); e = _fmt(t.get("end", 3))
        style = "Hook" if t.get("is_hook") else "Default"
        content += f"Dialogue: 0,{s},{e},{style},,0,0,0,,{t.get('text','')}\n"

    ass_path = Path(video_path).parent / "subtitle.ass"
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(content)
    return str(ass_path)


def _fmt(sec):
    h = int(sec // 3600); m = int((sec % 3600) // 60)
    s = int(sec % 60); cs = int((sec % 1) * 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"
