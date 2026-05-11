@echo off
chcp 65001 >nul
echo ========================================
echo   Agent System 启动脚本
echo ========================================
echo.

REM 切换到项目目录
cd /d "%~dp0"

REM 启动后端
echo [1/2] 启动后端 (port 8000)...
start "Agent Backend" cmd /k "cd /d %~dp0 && python -m uvicorn server.main:app --host 0.0.0.0 --port 8000 --reload"
timeout /t 3 /nobreak >nul

REM 启动前端
echo [2/2] 启动前端 (port 5173)...
start "Agent Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"
timeout /t 3 /nobreak >nul

echo.
echo ========================================
echo   启动完成！
echo   后端: http://localhost:8000
echo   前端: http://localhost:5173
echo ========================================
echo.
echo 请在浏览器打开: http://localhost:5173
pause
