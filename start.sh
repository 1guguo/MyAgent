#!/bin/bash

echo "========================================"
echo "  Agent System 启动脚本"
echo "========================================"
echo ""

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

# 启动后端
echo "[1/2] 启动后端 (port 8000)..."
cd "$PROJECT_DIR"
python -m uvicorn server.main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!
sleep 2

# 启动前端
echo "[2/2] 启动前端 (port 5173)..."
cd "$PROJECT_DIR/frontend"
npm run dev &
FRONTEND_PID=$!
sleep 2

echo ""
echo "========================================"
echo "  启动完成！"
echo "  后端: http://localhost:8000"
echo "  前端: http://localhost:5173"
echo "========================================"
echo ""
echo "请在浏览器打开: http://localhost:5173"
echo "按 Ctrl+C 停止所有服务"

# 等待进程
wait
