# Agent System

基于 **ReAct（Reasoning + Acting）循环** 的 AI Agent 系统，支持 Web UI 交互。用户提问后，模型自主推理决定是否需要调用工具，执行工具后获取结果，继续推理，直至给出最终回答。

## 核心特性

- **ReAct 推理循环**：模型自主决定何时调用工具，获取信息后继续推理
- **SSE 流式响应**：实时推送思考过程、工具调用和最终回答
- **持久化会话管理**：会话自动保存，支持多会话切换
- **内置 6 个工具**：文件读写、HTTP 请求、网络搜索、Shell 命令、目录浏览
- **多模态支持**：支持图片上传（基于 qwen3.6-plus 原生多模态能力）
- **Token 统计**：实时统计输入/输出 Token 消耗
- **三栏 UI**：左侧会话管理 + 中间对话 + 右侧思考过程时间线
- **可选参数面板**：可调整最大迭代次数、温度、最大输出 Token

## 自我进化记忆系统

Agent 具备**自主学习能力**，通过 Markdown 记忆文件实现自我进化：

```
交互 → 反思 → 记录 → 下次应用 → 验证效果 → 修正/强化记忆
```

### 记忆类型

| 类型 | 说明 |
|------|------|
| `user` | 用户偏好、角色信息 |
| `feedback` | 用户纠正/肯定 |
| `skills` | 学到的模式/最佳实践 |
| `project` | 技术决策 |
| `reflection` | 自我评估 |

### 记忆工具

| 工具 | 功能 |
|------|------|
| `save_memory` | 保存新记忆 |
| `search_memory` | 按关键词搜索 |
| `delete_memory` | 删除过时记忆 |

每次对话结束后，Agent 会自动反思并保存有价值的发现，下次对话时自动检索相关记忆注入到系统 Prompt 中。

## 技术栈

| 层 | 技术 |
|----|------|
| **前端** | React + TypeScript + Vite |
| **后端** | Python + FastAPI |
| **LLM** | 阿里云 DashScope qwen3.6-plus（OpenAI 兼容 API） |
| **部署** | 前后端分离部署 |

## 架构

```
┌──────────────┐     ┌──────────────┐     ┌──────────────────┐
│   Web UI     │────▶│  FastAPI     │────▶│   LLM Backend    │
│  (React+TS)  │     │   (Python)   │     │  qwen3.6-plus    │
│              │     │              │     │  (多模态)        │
└──────────────┘     └──────────────┘     └──────────────────┘
                            │
                            ▼
                    ┌──────────────┐     ┌──────────────┐
                    │ Tool Registry│     │ Memory Store │
                    │ (内置+自定义) │     │ (Markdown)   │
                    └──────────────┘     └──────────────┘
```

## 快速开始

### 环境要求

- Python 3.10+
- Node.js 18+
- 阿里云 DashScope API Key

### 安装

```bash
# 后端依赖
pip install -r requirements.txt

# 前端依赖
cd frontend && npm install
```

### 配置

编辑 `config.json`，填入你的 API Key：

```json
{
  "llm": {
    "api_key": "your-api-key",
    "base_url": "https://coding.dashscope.aliyuncs.com/v1",
    "model": "qwen3.6-plus",
    "max_tokens": 4096,
    "temperature": 0.7
  }
}
```

### 启动

**方式一：启动脚本**

```bash
# Windows
start.bat

# Linux/Mac
chmod +x start.sh && ./start.sh
```

**方式二：手动启动**

```bash
# 终端1 - 后端
python -m uvicorn server.main:app --host 0.0.0.0 --port 8000 --reload

# 终端2 - 前端
cd frontend && npm run dev
```

启动后访问：http://localhost:5173

## 项目结构

```
├── memory/                          # 记忆存储
│   ├── user/                        # 用户偏好
│   ├── feedback/                    # 纠正/肯定
│   ├── skills/                      # 最佳实践
│   ├── project/                     # 技术决策
│   └── reflection/                  # 自我评估
├── server/
│   ├── main.py                      # FastAPI 入口
│   ├── config.py                    # 配置管理
│   ├── models.py                    # Pydantic 模型
│   ├── core/agent.py                # Agent 核心（ReAct 循环）
│   ├── api/routes.py                # REST API 路由
│   ├── memory/
│   │   ├── models.py                # 记忆数据模型
│   │   ├── store.py                 # MemoryStore 类
│   │   └── prompt_builder.py        # 系统 Prompt 增强
│   └── tools/
│       ├── registry.py              # 工具注册中心
│       ├── builtin.py               # 内置工具
│       └── memory_tools.py          # 记忆管理工具
├── frontend/src/
│   ├── App.tsx                      # 根组件
│   ├── components/
│   │   ├── Sidebar.tsx              # 左侧会话管理
│   │   ├── ChatArea.tsx             # 中间对话区域
│   │   └── ThoughtPanel.tsx         # 右侧思考过程
│   └── services/api.ts              # API 客户端（SSE 解析）
├── sessions/                        # 会话持久化存储
├── config.json                      # 运行时配置
├── start.bat                        # Windows 启动脚本
└── start.sh                         # Linux/Mac 启动脚本
```

## 工具列表

| 工具 | 功能 | 状态 |
|------|------|------|
| `read_file` | 读取文件内容 | 已实现 |
| `write_file` | 写入文件内容 | 已实现 |
| `http_request` | 发送 HTTP 请求 | 已实现 |
| `search_web` | 网络搜索（DuckDuckGo） | 已实现 |
| `run_command` | 执行 Shell 命令 | 已实现 |
| `list_directory` | 列出目录内容 | 已实现 |
| `save_memory` | 保存新记忆 | 已实现 |
| `search_memory` | 搜索记忆 | 已实现 |
| `delete_memory` | 删除记忆 | 已实现 |
| `visual_audit` | 视觉审计（图片分析） | 预留 |
| `verify_image_with_evidence` | 基于证据的图片验证 | 预留 |

## API 接口

```
POST   /api/sessions                  创建会话
GET    /api/sessions                  会话列表
GET    /api/sessions/{id}             会话详情
DELETE /api/sessions/{id}             删除会话
POST   /api/sessions/{id}/chat        发送消息（SSE 流式响应）
GET    /api/tools                     工具列表
POST   /api/tools/{name}/test         测试执行工具
GET    /api/memories                  查看所有记忆
GET    /api/memories/{entry_id}       查看单条记忆
GET    /health                        健康检查
```

## 许可证

MIT
