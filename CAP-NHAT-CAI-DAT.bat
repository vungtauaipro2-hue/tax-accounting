@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo Dang cap nhat cai dat tu thu muc thong-tin ...
echo.
python scripts\tu_dong.py --bao-cao
echo.
pause
