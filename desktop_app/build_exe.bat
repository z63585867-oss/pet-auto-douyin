@echo off
chcp 65001 >nul
echo ========================================
echo  宠物星球 - 桌面程序打包
echo ========================================
echo.

cd /d "%~dp0\.."

echo [1/3] 安装 PyInstaller...
pip install pyinstaller -q

echo [2/3] 打包中...
pyinstaller --noconfirm --onefile --windowed ^
  --name "宠物星球-抖音运营" ^
  --icon="desktop_app\icon.ico" ^
  --add-data "config.yaml;." ^
  --add-data "src;src" ^
  --add-data "data/bgm;data/bgm" ^
  --add-data "data/assets;data/assets" ^
  --hidden-import "PIL" ^
  --hidden-import "cv2" ^
  --hidden-import "playwright" ^
  --hidden-import "yt_dlp" ^
  --hidden-import "imagehash" ^
  --hidden-import "scenedetect" ^
  --hidden-import "yaml" ^
  --hidden-import "asyncio" ^
  --hidden-import "json" ^
  --hidden-import "re" ^
  --hidden-import "threading" ^
  --hidden-import "tkinter" ^
  --hidden-import "subprocess" ^
  --hidden-import "shutil" ^
  --collect-all "playwright" ^
  --collect-all "yt_dlp" ^
  --paths="src" ^
  "desktop_app\pet_auto_app.py"

if %ERRORLEVEL% EQU 0 (
    echo.
    echo [3/3] ✅ 打包成功!
    echo 程序位置: dist\宠物星球-抖音运营.exe
    echo 右键 → 发送到桌面快捷方式
) else (
    echo.
    echo [3/3] ❌ 打包失败，请检查错误信息
)

pause
