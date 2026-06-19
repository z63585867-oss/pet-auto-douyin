@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 宠物星球 - 抖音全自动运营系统
echo ================================
start "" pythonw desktop_app\pet_auto_app.py
echo 程序已在后台启动! 查看系统托盘图标
