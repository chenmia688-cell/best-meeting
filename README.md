# Best Meeting - 智能相遇地点推荐

基于语音交互的智能相遇地点推荐系统，通过 AI 语音识别、大模型理解和地图服务，为用户推荐最佳相遇地点。

## 项目架构

```
前端（React）→ 麦克风录音 → 上传音频
  ↓
后端（FastAPI）→ 百炼 ASR（语音转文本）
  ↓
Deepseek（槽位提取：提取两人位置）
  ↓
高德 MCP 服务（计算相遇地点推荐）
  ↓
Deepseek（生成自然语言回答）
  ↓
百炼 TTS（文本转语音）
  ↓
前端播放语音结果
```

## 技术栈

### 前端
- React 18
- Vite
- Axios
- Web Audio API（录音）

### 后端
- FastAPI
- Python 3.9+
- 阿里云百炼平台（ASR + TTS）
- Deepseek API（大模型理解）
- 高德 MCP 服务（地图计算）

## 项目结构

```
best_meeting/
├── frontend/           # 前端应用（React + Vite）
│   ├── src/
│   │   ├── App.jsx    # 主组件（录音 + 播放）
│   │   ├── App.css    # 样式
│   │   └── main.jsx   # 入口文件
│   ├── package.json
│   └── vite.config.js # Vite 配置（代理到 8013 端口）
├── backend/            # 后端服务（FastAPI）
│   ├── services/       # 服务模块
│   │   ├── __init__.py
│   │   ├── bailian_service.py    # 百炼平台（ASR + TTS）
│   │   ├── deepseek_service.py   # Deepseek（槽位提取 + 生成）
│   │   └── amap_mcp_client.py    # 高德 MCP 客户端
│   ├── utils/          # 工具模块
│   │   ├── __init__.py
│   │   └── logger.py   # 日志系统（中文日志 + 调用链）
│   ├── main.py         # 主应用入口
│   ├── requirements.txt
│   ├── .env            # 配置文件
│   └── storage/        # 存储目录（音频、结果、日志）
├── docs/               # 文档
│   ├── 百炼_接口文档.md
│   ├── Deepseek_接口文档.md
│   └── 高德MCP_接口文档.md
└── README.md
```

## 快速开始

### 1. 启动前端

```bash
cd frontend
npm install
npm run dev
```

前端将在 `http://localhost:5177` 启动。

### 2. 配置后端

编辑 `backend/.env` 文件，填入你的 API Keys：

```env
DASHSCOPE_API_KEY=sk-your-dashscope-key    # 阿里云百炼
DEEPSEEK_API_KEY=sk-your-deepseek-key      # Deepseek
AMAP_API_KEY=your-amap-key                  # 高德地图
```

### 3. 安装后端依赖

```bash
cd backend
pip install -r requirements.txt
```

**重要依赖**：
- `mcp>=1.14.0` - Model Context Protocol 客户端
- `httpx>=0.26.0` - HTTP 客户端
- `fastapi` - Web 框架

### 4. 启动后端

```bash
cd backend
python main.py
```

后端将在 `http://localhost:8013` 启动。（注意：端口是 8013，不是 8000）

### 5. 使用应用

1. 打开浏览器访问 `http://localhost:5177`
2. 点击"开始录音"按钮
3. 说出你和朋友的位置，例如："我在国贸，朋友在中关村"
4. 点击"停止录音"
5. 等待 AI 处理（约 10-30 秒）：
   - ASR 识别语音
   - Deepseek 提取地址
   - 高德 MCP 计算相遇点
   - Deepseek 生成推荐语
   - TTS 合成语音
6. 自动播放推荐结果

## 当前进度

- [x] 前端录音功能
- [x] 音频上传功能
- [x] 百炼 ASR 语音识别
- [x] ASR 结果保存
- [x] Deepseek 槽位提取
- [x] 高德 MCP 地图推荐
- [x] Deepseek 生成回答
- [x] 百炼 TTS 语音合成
- [x] 完整流程集成
- [x] 中文日志系统
- [x] MCP 调用链记录

## 开发规范

### 1. 配置管理
- 所有配置从 `.env` 文件读取，不使用系统环境变量
- API Key 不记录在日志中（只记录脱敏信息）

### 2. 日志系统
- 使用中文简洁日志，清晰标注每个步骤
- 日志符号：`🎤 ASR`、`🤖 Deepseek`、`🗺️ 高德 MCP`、`🔊 TTS`
- 状态符号：`✓ 成功`、`✗ 失败`、`⚠ 警告`

### 3. MCP 调用规范
- 必须先调用 `list_tools()` 再调用具体工具
- 使用 `read_stream, write_stream, *_` 解包，避免 SDK 升级问题
- 完整记录 MCP 调用链到 storage 目录
- 地理编码必须传入城市参数，避免歧义

### 4. 存储规范
所有中间结果保存到 `backend/storage/` 目录：
- `{timestamp}_recording.webm` - 原始录音
- `{timestamp}_asr_result.json` - ASR 识别结果
- `{timestamp}_slots.json` - 槽位提取结果
- `{timestamp}_mcp_chain.json` - MCP 调用链日志
- `{timestamp}_recommendation.json` - 推荐结果
- `{timestamp}_response.mp3` - TTS 合成语音
- `{timestamp}_chain.json` - 完整调用链

## API 文档

详见 [docs/百炼_接口文档.md](docs/百炼_接口文档.md)

## License

MIT
