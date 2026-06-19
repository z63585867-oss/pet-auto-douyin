# 宠物星球 - 云端部署指南

## 推荐方案对比

| 方案 | 配置 | 费用 | 24/7 | 难度 | 适合度 |
|------|------|------|------|------|--------|
| **Oracle Cloud Always Free** | 4核 24GB 200GB | 永久免费 | ✅ | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
| **Railway.app** | 0.5核 1GB | $5免费额 | ✅ | ⭐ | ⭐⭐⭐ |
| **Render Cron Jobs** | 1核 2GB | 750h/月 | ❌ 定时触发 | ⭐⭐ | ⭐⭐⭐ |

## 方式一：Oracle Cloud（推荐）

```
1. 注册 oracle.com/cloud/free（需信用卡验证，不扣费）
2. 创建 Ampere A1 实例（Ubuntu 22.04）
3. SSH 登录后执行：
   chmod +x cloud_deploy/deploy.sh
   ./cloud_deploy/deploy.sh
4. 首次运行需要扫码登录抖音：
   - 方案A: 把本机 data/browser_state/persistent 目录上传到服务器
   - 方案B: 用 VNC 远程桌面登录
5. 验证: python main.py --mode daily
```

## 方式二：Railway（最简单）

```
1. 注册 railway.app（GitHub 登录）
2. 新建项目 → Deploy from GitHub repo
3. 设置启动命令: python main.py --mode daily
4. 设置 Cron 定时: 每天 19:07, 20:23, 21:37
```

## 方式三：Render Cron Jobs

```
1. 注册 render.com（GitHub 登录）
2. Push 代码到 GitHub
3. render.yaml 已在 cloud_deploy/ 目录
4. Render 自动检测并创建 Cron Job
```

## 重要提示

1. **云端不需要 VPN**：海外服务器直连 YouTube + 抖音
2. **首次登录**：需要传输本地浏览器登录状态
3. **存储空间**：建议定期清理 data/downloads/ 旧文件
