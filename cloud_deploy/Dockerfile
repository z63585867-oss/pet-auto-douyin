# ============================================================
# 宠物星球 - Docker 镜像（含 FFmpeg + Python + Chromium）
# ============================================================
FROM python:3.10-slim

# 安装 FFmpeg + Chromium 依赖
RUN apt-get update && apt-get install -y \
    ffmpeg \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Python 依赖
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Playwright
RUN pip install playwright && \
    playwright install chromium && \
    playwright install-deps chromium

# 项目文件
COPY config.yaml /app/config.yaml
COPY main.py /app/main.py
COPY src/ /app/src/
COPY data/bgm/ /app/data/bgm/
COPY data/assets/covers/ /app/data/assets/covers/
COPY run_first.py /app/run_first.py
COPY upload_now.py /app/upload_now.py

WORKDIR /app

# 生成 BGM（如果本地没有）
RUN mkdir -p data/bgm && \
    ffmpeg -f lavfi -i "sine=frequency=523:duration=30" \
           -f lavfi -i "sine=frequency=659:duration=30" \
           -f lavfi -i "sine=frequency=784:duration=30" \
           -filter_complex "[0:a]volume=0.08[a];[1:a]volume=0.06[b];[2:a]volume=0.06[c];[a][b][c]amix=inputs=3:duration=first,afade=t=in:d=2,afade=t=out:st=28:d=2" \
           -acodec libmp3lame -b:a 128k data/bgm/gentle_upbeat.mp3 -y 2>/dev/null || true

# 启动脚本
COPY cloud_deploy/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
