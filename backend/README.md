# Best Meeting Backend

基于 FastAPI 的后端服务，用于处理音频上传、ASR 转文本、槽位提取、地图推荐和 TTS 语音合成。

## 快速开始

### 1. 安装依赖

```bash
cd backend
pip install -r requirements.txt
```

### 2. 配置环境变量

编辑 `.env` 文件并填入你的 API Keys：

- `DASHSCOPE_API_KEY`: 阿里云百炼平台密钥
- `DEEPSEEK_API_KEY`: Deepseek API 密钥
- `AMAP_API_KEY`: 高德地图 API 密钥

### 3. 启动服务

```bash
python main.py
```

或使用 uvicorn：

```bash
uvicorn main:app --reload --port 8000
```

服务将在 `http://localhost:8000` 启动。

## API 接口

### POST /api/upload-audio

上传音频文件，保存到 storage 文件夹，并调用百炼 ASR 进行语音识别。

**请求**:
- Content-Type: `multipart/form-data`
- Body: `audio` (音频文件)

**响应**:
```json
{
  "success": true,
  "message": "Audio file uploaded and processed successfully",
  "data": {
    "audio_file": {
      "filename": "20260517_121500_recording.webm",
      "original_filename": "recording.webm",
      "file_size": 12345,
      "file_path": "storage/20260517_121500_recording.webm",
      "timestamp": "20260517_121500"
    },
    "asr_result": {
      "text": "我在国贸，朋友在中关村",
      "full_result": {
        "text": "我在国贸，朋友在中关村",
        "model": "qwen3-asr-flash",
        "usage": {...}
      },
      "saved_to": "20260517_121500_asr_result.json"
    }
  }
}
```

## 项目结构

```
backend/
├── main.py              # 主应用入口
├── services/            # 服务模块
│   ├── __init__.py
│   └── bailian_service.py  # 百炼平台服务（ASR + TTS）
├── requirements.txt     # Python 依赖
├── .env                 # 环境变量配置
├── .gitignore          # Git 忽略文件
├── storage/            # 音频文件和 ASR 结果存储目录
└── README.md           # 项目说明
```

## 技术栈

- FastAPI: Web 框架
- Uvicorn: ASGI 服务器
- python-dotenv: 环境变量管理
- httpx: HTTP 客户端（用于调用外部 API）

## 注意事项

1. **代理环境变量**：调用百炼平台服务时会自动清除代理环境变量
2. **配置读取**：所有配置从 `.env` 文件读取，不从系统环境变量读取
3. **BASE64 编码**：音频文件通过 BASE64 编码上传到百炼平台
4. **存储目录**：ASR 识别结果会保存为 JSON 文件到 storage 目录
