@echo off
chcp 65001 > nul
echo ============================================================
echo   🚀 KHỞI ĐỘNG HỆ THỐNG MEDAI AUTO-FILL FORM & DOCTOR PORTAL
echo ============================================================
echo.

set PYTHONUNBUFFERED=1

if exist .env (
    echo [INFO] Da tim thay file .env cau hinh.
) else (
    echo [WARN] Chua co file .env, dang tao tu .env.example...
    copy .env.example .env
)

echo.
echo [INFO] Dang khoi dong Web Server tren cong 8005...
echo [INFO] Mo trinh duyet va truy cap: http://localhost:8005/
echo.

python main.py

pause
