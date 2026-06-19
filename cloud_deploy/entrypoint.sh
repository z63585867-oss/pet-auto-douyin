#!/bin/bash
# Docker 启动脚本

echo "=== 宠物星球 云端启动 ==="
echo "启动时间: $(date)"
echo "工作目录: $(pwd)"

# 创建必要目录
mkdir -p data/downloads data/processed data/uploaded data/logs data/browser_state

# 打印环境信息
python --version
ffmpeg -version 2>/dev/null | head -1 || echo "FFmpeg not found!"

# 立即执行一次每日流程
echo "执行每日流程..."
python main.py --mode daily 2>&1 | tee -a data/logs/docker_run.log

echo "完成时间: $(date)"
