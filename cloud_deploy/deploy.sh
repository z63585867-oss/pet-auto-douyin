#!/bin/bash
# ============================================================
# 宠物星球 - 云端部署脚本（Oracle Cloud / Ubuntu 22.04）
# ============================================================

set -e
echo "======================================"
echo "  宠物星球 - 云端环境搭建"
echo "======================================"

# 1. 系统更新 + 基础依赖
echo "[1/7] 系统更新..."
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3.10 python3.10-venv python3-pip ffmpeg curl git

# 2. Python 虚拟环境
echo "[2/7] Python 环境..."
python3.10 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install yt-dlp playwright pillow opencv-python pyyaml imagehash scenedetect

# 3. Playwright 浏览器
echo "[3/7] 安装 Chromium..."
playwright install chromium
playwright install-deps chromium

# 4. 创建目录
echo "[4/7] 目录结构..."
mkdir -p data/downloads data/processed data/uploaded data/logs data/browser_state data/bgm data/assets/covers

# 5. 生成 BGM
echo "[5/7] 生成 BGM..."
ffmpeg -f lavfi -i "sine=frequency=523:duration=30" \
       -f lavfi -i "sine=frequency=659:duration=30" \
       -f lavfi -i "sine=frequency=784:duration=30" \
       -filter_complex "[0:a]volume=0.08[a];[1:a]volume=0.06[b];[2:a]volume=0.06[c];[a][b][c]amix=inputs=3:duration=first,afade=t=in:d=2,afade=t=out:st=28:d=2" \
       -acodec libmp3lame -b:a 128k data/bgm/gentle_upbeat.mp3 -y 2>/dev/null
echo "BGM OK"

# 6. 配置首次登录（需要 HEADLESS=false 手动扫码一次）
echo "[6/7] 配置..."
echo "NOTE: 首次运行需要非 headless 模式扫码登录抖音"
echo "如果使用 Oracle Cloud，需要 VNC 或远程桌面来完成首次登录"

# 7. 设置定时任务
echo "[7/7] 定时任务..."
CRON_JOB="7 19 * * * cd $PWD && source venv/bin/activate && python main.py --mode daily >> data/logs/cron.log 2>&1"
(crontab -l 2>/dev/null; echo "$CRON_JOB") | crontab -

echo "======================================"
echo "  部署完成！"
echo "  首次运行: source venv/bin/activate && python main.py --mode daily"
echo "  定时任务: 每天 19:07 自动执行"
echo "======================================"
