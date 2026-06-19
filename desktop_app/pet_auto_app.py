#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
宠物星球 - 抖音全自动运营桌面程序
系统托盘运行，每日自动下载→处理→发布，无需人工干预
"""

import sys, os, json, re, asyncio, threading, time, subprocess
from pathlib import Path
from datetime import datetime, timedelta
from tkinter import *
from tkinter import ttk, scrolledtext, messagebox, filedialog

# 项目根目录
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from src.utils import load_config, setup_logging, ensure_dirs
from src.downloader import search_and_download, cleanup_old_downloads
from src.selector import score_video
from src.dedup import is_similar_to_uploaded, record_upload, record_rejected
from src.processor import process_video
from src.subtitle import generate_subtitle_data
from src.uploader import upload_video
from src.commenter import reply_to_comments
from src.scheduler import get_title_for_category
from src.analytics import fetch_video_stats


class PetAutoApp:
    """宠物星球桌面程序"""

    def __init__(self):
        self.root = Tk()
        self.root.title("宠物星球 - 抖音全自动运营")
        self.root.geometry("900x650")
        self.root.minsize(700, 500)
        self.running = False
        self.pipeline_thread = None
        self.log_lines = []
        self.max_log_lines = 500

        # 设置图标
        icon_path = Path(__file__).parent / "icon.ico"
        if icon_path.exists():
            self.root.iconbitmap(str(icon_path))

        self._build_ui()
        self._start_auto_check()

        self.log("宠物星球桌面程序已启动")
        self.log(f"项目目录: {ROOT}")
        self._update_status()

    def _build_ui(self):
        """构建界面"""
        # 样式
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TButton", font=("Microsoft YaHei", 10), padding=6)
        style.configure("TLabel", font=("Microsoft YaHei", 10))
        style.configure("Header.TLabel", font=("Microsoft YaHei", 16, "bold"))
        style.configure("Status.TLabel", font=("Microsoft YaHei", 11))
        style.configure("TNotebook", font=("Microsoft YaHei", 10))

        # 顶部标题栏
        header = Frame(self.root, bg="#664ED2", height=70)
        header.pack(fill=X)
        header.pack_propagate(False)

        title_lbl = Label(header, text="🐾 宠物星球 · 抖音全自动运营", font=("Microsoft YaHei", 18, "bold"),
                          fg="white", bg="#664ED2")
        title_lbl.pack(side=LEFT, padx=20, pady=15)

        self.status_lbl = Label(header, text="● 就绪", font=("Microsoft YaHei", 12),
                                fg="#90EE90", bg="#664ED2")
        self.status_lbl.pack(side=RIGHT, padx=20, pady=15)

        # 标签页
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill=BOTH, expand=True, padx=10, pady=10)

        # ---- 标签1: 控制面板 ----
        control_frame = Frame(notebook)
        notebook.add(control_frame, text="  控制面板  ")

        # 快捷数据
        info_frame = LabelFrame(control_frame, text="账号概况", font=("Microsoft YaHei", 11), padx=10, pady=10)
        info_frame.pack(fill=X, padx=10, pady=(10, 5))

        self.works_var = StringVar(value="--")
        self.views_var = StringVar(value="--")
        self.fans_var = StringVar(value="--")
        self.next_var = StringVar(value="--")

        info_grid = Frame(info_frame)
        info_grid.pack(fill=X)
        for col, (label, var) in enumerate([
            ("总作品数", self.works_var), ("总播放量", self.views_var),
            ("粉丝数", self.fans_var), ("下次发布", self.next_var),
        ]):
            Label(info_grid, text=label, font=("Microsoft YaHei", 10), fg="gray").grid(row=0, column=col * 2, padx=15, sticky=W)
            Label(info_grid, textvariable=var, font=("Microsoft YaHei", 22, "bold"), fg="#664ED2").grid(row=1, column=col * 2, padx=15, sticky=W)

        # 控制按钮
        btn_frame = LabelFrame(control_frame, text="操作", font=("Microsoft YaHei", 11), padx=10, pady=10)
        btn_frame.pack(fill=X, padx=10, pady=5)

        btn_row = Frame(btn_frame)
        btn_row.pack(fill=X, pady=5)

        ttk.Button(btn_row, text="▶ 每日完整流程", command=self.run_daily_pipeline).pack(side=LEFT, padx=5)
        ttk.Button(btn_row, text="📤 仅上传待发视频", command=self.run_publish_only).pack(side=LEFT, padx=5)
        ttk.Button(btn_row, text="💬 回复评论", command=self.run_comment_reply).pack(side=LEFT, padx=5)
        ttk.Button(btn_row, text="📊 刷新数据", command=self.refresh_analytics).pack(side=LEFT, padx=5)

        btn_row2 = Frame(btn_frame)
        btn_row2.pack(fill=X, pady=5)

        ttk.Button(btn_row2, text="📁 选择视频上传", command=self.upload_single_file).pack(side=LEFT, padx=5)
        ttk.Button(btn_row2, text="🔄 下载素材", command=self.run_download_only).pack(side=LEFT, padx=5)
        ttk.Button(btn_row2, text="🧹 清理旧文件", command=self.run_cleanup).pack(side=LEFT, padx=5)
        ttk.Button(btn_row2, text="⏹ 停止任务", command=self.stop_pipeline).pack(side=LEFT, padx=5)

        # 设置
        settings_frame = LabelFrame(control_frame, text="自动运行设置", font=("Microsoft YaHei", 11), padx=10, pady=10)
        settings_frame.pack(fill=X, padx=10, pady=5)

        settings_grid = Frame(settings_frame)
        settings_grid.pack(fill=X)

        self.auto_var = BooleanVar(value=True)
        ttk.Checkbutton(settings_grid, text="每天自动运行（19:00 / 20:00 / 21:00）",
                        variable=self.auto_var, command=self._toggle_auto).pack(anchor=W, pady=3)

        Label(settings_grid, text="每天发布: 3 条  |  发布时间: 19:07 20:23 21:37  |  类型: 技能60% 人类25% 治愈15%",
              font=("Microsoft YaHei", 9), fg="gray").pack(anchor=W, pady=3)

        ttk.Button(settings_grid, text="设置开机自启动", command=self.setup_autostart).pack(side=LEFT, padx=5, pady=5)
        ttk.Button(settings_grid, text="设置Windows任务计划", command=self.setup_task_scheduler).pack(side=LEFT, padx=5, pady=5)

        # ---- 标签2: 运行日志 ----
        log_frame = Frame(notebook)
        notebook.add(log_frame, text="  运行日志  ")

        log_toolbar = Frame(log_frame)
        log_toolbar.pack(fill=X, padx=10, pady=5)
        ttk.Button(log_toolbar, text="清空日志", command=self._clear_log).pack(side=LEFT, padx=5)
        ttk.Button(log_toolbar, text="导出日志", command=self._export_log).pack(side=LEFT, padx=5)
        Label(log_toolbar, text=f"日志文件: {ROOT}/data/logs/auto_pet.log", fg="gray").pack(side=RIGHT, padx=10)

        self.log_text = scrolledtext.ScrolledText(log_frame, font=("Consolas", 9), wrap=WORD,
                                                   bg="#1E1E2E", fg="#CDD6F4",
                                                   insertbackground="white")
        self.log_text.pack(fill=BOTH, expand=True, padx=10, pady=5)

        # ---- 标签3: 数据分析 ----
        analytics_frame = Frame(notebook)
        notebook.add(analytics_frame, text="  数据分析  ")

        self.analytics_text = scrolledtext.ScrolledText(analytics_frame, font=("Consolas", 9), wrap=WORD,
                                                         bg="#1E1E2E", fg="#CDD6F4")
        self.analytics_text.pack(fill=BOTH, expand=True, padx=10, pady=5)

        ttk.Button(analytics_frame, text="🔄 刷新分析数据",
                   command=self.refresh_analytics).pack(pady=5)

        # 底栏
        bottom = Frame(self.root, bg="#f0f0f0", height=25)
        bottom.pack(fill=X, side=BOTTOM)
        bottom.pack_propagate(False)
        Label(bottom, text="宠物星球 v2.0 | 自动抖音运营 | 持久化登录 | 每天19:00-21:37自动发布",
              font=("Microsoft YaHei", 8), fg="gray", bg="#f0f0f0").pack(side=LEFT, padx=10)
        Label(bottom, text="© 2026 Pet Planet", font=("Microsoft YaHei", 8), fg="gray",
              bg="#f0f0f0").pack(side=RIGHT, padx=10)

    def log(self, msg):
        """写日志"""
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {msg}"
        self.log_lines.append(line)
        if len(self.log_lines) > self.max_log_lines:
            self.log_lines = self.log_lines[-self.max_log_lines:]

        if hasattr(self, 'log_text'):
            self.log_text.insert(END, line + "\n")
            self.log_text.see(END)

    def _update_status(self):
        """更新状态"""
        if self.running:
            self.status_lbl.config(text="● 运行中", fg="#FFD700")
        else:
            self.status_lbl.config(text="● 就绪", fg="#90EE90")
        self.root.after(5000, self._update_status)

    def _start_auto_check(self):
        """启动自动运行检查"""
        self.root.after(10000, self._check_auto_run)

    def _check_auto_run(self):
        """检查是否到了自动运行时间"""
        if self.auto_var.get() and not self.running:
            now = datetime.now()
            check_times = [
                (19, 7), (20, 23), (21, 37),
            ]
            for h, m in check_times:
                if now.hour == h and now.minute == m:
                    self.log(f"触发自动运行: {h:02d}:{m:02d}")
                    self.run_daily_pipeline()
                    break

        self.root.after(60000, self._check_auto_run)

    def _toggle_auto(self):
        if self.auto_var.get():
            self.log("已启用每日自动运行")
        else:
            self.log("已停用每日自动运行")

    def _run_in_thread(self, func, *args):
        """在后台线程运行"""
        if self.running:
            messagebox.showwarning("任务运行中", "请等待当前任务完成")
            return

        def wrapper():
            self.running = True
            try:
                func(*args)
            except Exception as e:
                self.log(f"错误: {e}")
            finally:
                self.running = False
                self.log("任务完成")

        self.pipeline_thread = threading.Thread(target=wrapper, daemon=True)
        self.pipeline_thread.start()

    def run_daily_pipeline(self):
        """每日完整流程"""
        self._run_in_thread(self._daily_flow)

    def _daily_flow(self):
        self.log("=" * 50)
        self.log("每日完整流程开始")
        self.log("=" * 50)

        config = load_config()
        logger = setup_logging(config)
        ensure_dirs()

        # 1. 下载
        self.log("▶ 第1步: 下载素材...")
        videos = search_and_download(max_videos=15, logger=logger)
        self.log(f"  下载了 {len(videos)} 条视频")

        if not videos:
            self.log("没有下载到视频，流程终止")
            return

        # 2. 筛选
        self.log("▶ 第2步: 评分筛选...")
        import shutil
        passed = []
        for v in videos:
            safe = str(Path(v).parent / "_score.mp4")
            shutil.copy2(v, safe)
            r = score_video(safe)
            if r["passed"] and not is_similar_to_uploaded(safe):
                passed.append((v, r))
            elif r["passed"]:
                record_rejected(safe)
                self.log(f"  ⊘ 重复跳过: {Path(v).name[:40]}")

        self.log(f"  通过: {len(passed)}/{len(videos)}")

        if not passed:
            self.log("没有通过筛选的视频")
            return

        # 3. 处理 + 上传
        best = max(passed, key=lambda x: x[1]["score"])
        vpath, r = best
        cat = r.get("suggested_category", "技能展示")
        self.log(f"▶ 第3步: 处理最佳视频 ({r['score']}分, {cat})")

        output = process_video(vpath, cat, None, logger)
        if not output:
            self.log("处理失败")
            return

        size = Path(output).stat().st_size / 1024 / 1024
        self.log(f"  处理完成: {size:.1f}MB")

        # 4. 上传
        title = get_title_for_category(cat)
        self.log(f"▶ 第4步: 上传发布...")
        self.log(f"  标题: {title[:50]}")

        success = upload_video(output, title, None, None, logger)
        if success:
            record_upload(Path(vpath).stem, output, cat, title)
            self.log(f"  ✅ 发布成功!")
        else:
            self.log(f"  ❌ 发布失败")

        # 5. 评论
        self.log("▶ 第5步: 评论回复...")
        count = reply_to_comments(logger)
        self.log(f"  回复了 {count} 条评论")

        # 6. 清理
        cleanup_old_downloads(keep_days=7, logger=logger)

        self.log("=" * 50)
        self.log("每日流程完成")
        self.refresh_analytics()

    def run_publish_only(self):
        self._run_in_thread(self._publish_only)

    def _publish_only(self):
        self.log("▶ 上传待发视频...")
        config = load_config()
        logger = setup_logging(config)

        import glob
        processed = sorted(Path("data/processed").glob("**/*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)

        if not processed:
            self.log("没有待发视频")
            return

        self.log(f"找到 {len(processed)} 个处理好的视频")

        latest = processed[0]
        title = "今日份治愈来啦！关注我每天更新 #萌宠 #治愈"
        self.log(f"上传: {latest.name[:40]}")

        success = upload_video(str(latest), title, None, None, logger)
        self.log(f"结果: {'✅ 成功' if success else '❌ 失败'}")

    def run_comment_reply(self):
        self._run_in_thread(self._comment_reply)

    def _comment_reply(self):
        self.log("▶ 回复评论...")
        config = load_config()
        logger = setup_logging(config)
        count = reply_to_comments(logger)
        self.log(f"回复了 {count} 条评论")

        # Also run analytics
        self.refresh_analytics()

    def upload_single_file(self):
        """手动选择文件上传"""
        path = filedialog.askopenfilename(
            title="选择视频文件",
            filetypes=[("MP4 视频", "*.mp4"), ("所有文件", "*.*")],
        )
        if not path:
            return

        title = "每日萌宠治愈时刻 #萌宠 #宠物星球"
        self._run_in_thread(self._single_upload, path, title)

    def _single_upload(self, path, title):
        self.log(f"上传单文件: {path}")
        config = load_config()
        logger = setup_logging(config)
        success = upload_video(path, title, None, None, logger)
        self.log(f"结果: {'✅ 成功' if success else '❌ 失败'}")

    def run_download_only(self):
        self._run_in_thread(self._download_only)

    def _download_only(self):
        self.log("▶ 下载素材...")
        config = load_config()
        logger = setup_logging(config)
        videos = search_and_download(max_videos=10, logger=logger)
        self.log(f"下载了 {len(videos)} 条视频")

    def run_cleanup(self):
        self._run_in_thread(self._cleanup)

    def _cleanup(self):
        self.log("▶ 清理旧文件...")
        config = load_config()
        logger = setup_logging(config)
        cleanup_old_downloads(keep_days=7, logger=logger)
        self.log("清理完成")

    def stop_pipeline(self):
        if self.running:
            self.running = False
            self.log("⏹ 已请求停止")
        else:
            self.log("没有运行中的任务")

    def refresh_analytics(self):
        """刷新分析数据"""
        try:
            self.log("刷新数据...")
            loop = asyncio.new_event_loop()
            stats = loop.run_until_complete(fetch_video_stats())
            loop.close()

            total = stats.get("summary", {}).get("total_works", "--")
            videos = stats.get("videos", [])
            total_views = sum(v.get("views", 0) for v in videos)

            self.works_var.set(str(total))
            self.views_var.set(f"{total_views:,}" if total_views > 0 else "--")

            # 下次发布时间
            now = datetime.now()
            next_times = [
                (19, 7), (20, 23), (21, 37),
            ]
            for h, m in next_times:
                t = now.replace(hour=h, minute=m, second=0, microsecond=0)
                if t > now:
                    self.next_var.set(t.strftime("%H:%M"))
                    break
            else:
                self.next_var.set("明天 19:07")

            # 显示分析
            self.analytics_text.delete(1.0, END)
            self.analytics_text.insert(END, "=" * 60 + "\n")
            self.analytics_text.insert(END, "  数据驱动优化分析\n")
            self.analytics_text.insert(END, "=" * 60 + "\n\n")
            self.analytics_text.insert(END, f"总作品数: {total}\n")
            self.analytics_text.insert(END, f"总播放量: {total_views:,}\n\n")

            self.analytics_text.insert(END, "视频表现:\n")
            self.analytics_text.insert(END, "-" * 40 + "\n")
            for v in videos[:10]:
                self.analytics_text.insert(END,
                    f"  [{v.get('date','?')}] {v.get('title','')[:35]:35s}  "
                    f"播放:{v.get('views',0):>6,}  赞:{v.get('likes',0):>4}  "
                    f"评:{v.get('comments',0):>3}\n"
                )

            recs = stats.get("recommendations", [])
            if recs:
                self.analytics_text.insert(END, "\n优化建议:\n")
                self.analytics_text.insert(END, "-" * 40 + "\n")
                for r in recs:
                    self.analytics_text.insert(END, f"  → {r}\n")

        except Exception as e:
            self.log(f"刷新数据失败: {e}")

    def _clear_log(self):
        self.log_text.delete(1.0, END)
        self.log_lines.clear()

    def _export_log(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("文本文件", "*.txt")],
            initialfile=f"pet_auto_log_{datetime.now().strftime('%Y%m%d')}.txt",
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(self.log_lines))
            self.log(f"日志已导出: {path}")

    def setup_autostart(self):
        """设置开机自启动"""
        import winreg
        try:
            exe_path = sys.executable
            if not exe_path.endswith(".exe"):
                exe_path = str(Path(__file__).parent / "PetAuto.exe")

            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0, winreg.KEY_SET_VALUE,
            )
            winreg.SetValueEx(key, "PetAutoDouyin", 0, winreg.REG_SZ, exe_path)
            winreg.CloseKey(key)
            self.log(f"✅ 已设置开机自启动: {exe_path}")
            messagebox.showinfo("成功", f"已设置开机自启动!\n程序: {exe_path}")
        except Exception as e:
            self.log(f"设置开机自启失败: {e}")
            messagebox.showerror("失败", f"设置失败: {e}\n请以管理员身份运行")

    def setup_task_scheduler(self):
        """设置 Windows 任务计划"""
        task_xml = f'''<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Triggers>
    <CalendarTrigger><StartBoundary>{datetime.now().strftime("%Y-%m-%d")}T19:07:00</StartBoundary>
      <ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay></CalendarTrigger>
    <CalendarTrigger><StartBoundary>{datetime.now().strftime("%Y-%m-%d")}T20:23:00</StartBoundary>
      <ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay></CalendarTrigger>
    <CalendarTrigger><StartBoundary>{datetime.now().strftime("%Y-%m-%d")}T21:37:00</StartBoundary>
      <ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay></CalendarTrigger>
  </Triggers>
  <Actions Context="Author">
    <Exec><Command>python</Command>
      <Arguments>"{ROOT}/main.py" --mode daily</Arguments>
      <WorkingDirectory>{ROOT}</WorkingDirectory></Exec>
  </Actions>
</Task>'''

        task_file = Path(__file__).parent / "pet_auto_task.xml"
        task_file.write_text(task_xml, encoding="utf-16")

        try:
            result = subprocess.run(
                ["schtasks", "/Create", "/TN", "PetAutoDouyin", "/XML",
                 str(task_file), "/F"],
                capture_output=True, text=True, timeout=10,
            )
            if result.returncode == 0:
                self.log("✅ Windows 任务计划已创建")
                messagebox.showinfo("成功", "任务计划已创建!\n每天 19:07 / 20:23 / 21:37 自动运行")
            else:
                self.log(f"创建失败: {result.stderr}")
                messagebox.showerror("失败", f"请以管理员身份运行\n{result.stderr}")
        except Exception as e:
            self.log(f"创建任务计划失败: {e}")
            messagebox.showerror("失败", f"请手动运行:\nschtasks /Create /TN PetAutoDouyin /XML {task_file} /F")

    def run(self):
        """启动程序"""
        self.root.mainloop()


def main():
    app = PetAutoApp()
    app.run()


if __name__ == "__main__":
    main()
