@echo off
chcp 65001 >nul
rem 第一次用：建立 Python 虛擬環境並安裝套件（需要先裝 Python 3.10 以上）
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    py -3 -m venv .venv || goto :err
)
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements.txt || goto :err
echo.
echo 完成。執行 run.bat 啟動。要試監聽功能再執行：
echo   .venv\Scripts\python -m pip install -r requirements-test.txt
pause
exit /b 0
:err
echo 安裝失敗
pause
exit /b 1
