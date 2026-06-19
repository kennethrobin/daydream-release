@echo off
REM Daydream -- Double-click Installer (by Mina Systems)
REM ====================================================
REM Fetches and runs install.ps1 from the Daydream GitHub repo.
REM No prior PowerShell / ExecutionPolicy setup needed.

title Daydream Installer
echo.
echo ==========================================
echo   Daydream -- Quick Install
echo   by Mina Systems
echo ==========================================
echo.
echo This will download and run the installer from:
echo   https://raw.githubusercontent.com/kennethrobin/daydream-release/main/install.ps1
echo.
echo A PowerShell window will appear. Follow the prompts there.
echo.
pause

powershell -NoProfile -ExecutionPolicy Bypass -Command "iwr -useb https://raw.githubusercontent.com/kennethrobin/daydream-release/main/install.ps1 | iex"

echo.
echo Installer finished. You can close this window.
pause
