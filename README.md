# 🐱 宠物视频自动搬运抖音系统

每天自动从 YouTube/Reddit/TikTok 下载国外宠物视频 → 按章法筛选 → 处理成抖音标准 → 自动上传 → 自动回复评论。

## 快速开始

### 1. 环境准备

```bash
# Python 依赖
pip install -r requirements.txt

# Playwright 浏览器
npx playwright install chromium

# FFmpeg（视频处理核心）
# 下载: https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip
# 解压到 C:\tools\ffmpeg，确认 C:\tools\ffmpeg\bin\ffmpeg.exe 存在
```

### 2. 首次配置

编辑 `config.yaml`，修改：
- `account.name` — 你的抖音账号昵称
- `account.watermark` — 视频水印文字

### 3. 首次登录（必须手动扫码一次）

```bash
# 测试模式：下载1条 → 处理 → 不上传
python main.py --mode test
```

### 4. 每日自动运行

```bash
# 完整流程：下载 → 筛选 → 处理 → 上传 → 评论
python main.py --mode daily
```

## 运行模式

| 模式 | 命令 | 说明 |
|------|------|------|
| `daily` | `python main.py --mode daily` | 完整每日流程 |
| `test` | `python main.py --mode test` | 测试（下载+处理，不上传） |
| `comment` | `python main.py --mode comment` | 仅回复评论 |
| `publish` | `python main.py --mode publish` | 仅发布待发视频 |

## 定时任务（Claude Code CronCreate）

系统通过 Claude Code 的 CronCreate 实现每日自动运行，不需要 Windows 任务计划：

- **主任务**: 每天上午 10:07 自动运行 `python main.py --mode daily`
- **晚评论**: 每天晚上 21:37 自动回复新评论

## 搬运章法

系统内置 6 大爆款筛选标准：
1. 反差反转（8-15s）
2. 人类反应 + 宠物行为（10-18s）
3. 技能/聪明得不像话（8-12s）
4. 失败/翻车合集（8-12s）
5. 反差萌/跨物种友情（12-20s）
6. 治愈/逆袭故事（15-30s）

每条视频经过 8 步处理流水线：智能裁剪 → 结构重组 → 变速 → 调色 → BGM → 字幕 → 水印 → 最终编码。

## 项目结构

```
pet-auto-douyin/
├── main.py              # 主入口
├── config.yaml          # 配置文件
├── requirements.txt     # 依赖
├── data/
│   ├── downloads/       # 原始下载视频
│   ├── processed/       # 处理后的视频
│   ├── uploaded/        # 上传记录
│   ├── logs/            # 日志
│   ├── browser_state/   # 浏览器登录状态
│   └── bgm/             # 本地 BGM 库
└── src/
    ├── downloader.py    # 素材下载
    ├── selector.py      # 质量评分
    ├── processor.py     # 视频处理
    ├── subtitle.py      # 字幕生成
    ├── uploader.py      # 抖音上传
    ├── commenter.py     # 评论回复
    ├── scheduler.py     # 调度管理
    ├── dedup.py         # 去重检查
    └── utils.py         # 工具函数
```
