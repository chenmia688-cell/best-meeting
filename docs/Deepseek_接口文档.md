# Deepseek API 开发文档

本文档整理了 Deepseek API 的接口规范，用于地址槽位提取和自然语言生成。

## 一、API 概览

Deepseek API 采用 OpenAI 兼容格式，支持对话补全、流式输出、函数调用等功能。

### 1.1 基本信息

- **API 端点**: `https://api.deepseek.com/chat/completions`
- **认证方式**: Bearer Token
- **Content-Type**: `application/json`
- **API Key 获取**: [Deepseek 平台](https://platform.deepseek.com/)

### 1.2 当前模型（2026）

| 模型名称 | 描述 | 状态 |
|---------|------|------|
| `deepseek-v4-pro` | 增强推理能力，适合复杂任务 | 推荐 |
| `deepseek-v4-flash` | 快速响应，适合简单任务 | 推荐 |
| `deepseek-chat` | 通用对话模型 | 2026/07/24 弃用 |
| `deepseek-reasoner` | 推理模型 | 2026/07/24 弃用 |

**建议**：使用 `deepseek-v4-pro` 或 `deepseek-chat` 作为默认模型。

---

## 二、Chat Completions API

### 2.1 请求格式

**HTTP 请求**：
```http
POST https://api.deepseek.com/chat/completions
Authorization: Bearer {API_KEY}
Content-Type: application/json
```

**请求体**：
```json
{
  "model": "deepseek-chat",
  "messages": [
    {
      "role": "system",
      "content": "你是一个地址提取助手"
    },
    {
      "role": "user",
      "content": "我在国贸，朋友在中关村"
    }
  ],
  "temperature": 0.7,
  "max_tokens": 2000,
  "stream": false
}
```

### 2.2 请求参数说明

| 参数 | 类型 | 必选 | 说明 |
|------|------|------|------|
| `model` | string | 是 | 模型名称 |
| `messages` | array | 是 | 对话消息列表 |
| `temperature` | float | 否 | 随机性控制（0-2），默认 0.7 |
| `max_tokens` | integer | 否 | 最大生成 token 数 |
| `top_p` | float | 否 | 核采样参数（0-1），默认 1 |
| `frequency_penalty` | float | 否 | 频率惩罚（-2.0 到 2.0） |
| `presence_penalty` | float | 否 | 存在惩罚（-2.0 到 2.0） |
| `stream` | boolean | 否 | 是否流式输出，默认 false |
| `stop` | array | 否 | 停止词列表 |
| `response_format` | object | 否 | 响应格式（如 JSON 模式） |

### 2.3 Messages 格式

每条消息包含 `role` 和 `content`：

```json
{
  "role": "system|user|assistant",
  "content": "消息内容"
}
```

**角色说明**：
- `system`: 系统提示词，定义 AI 的行为和任务
- `user`: 用户输入
- `assistant`: AI 回复（用于多轮对话）

### 2.4 响应格式（非流式）

```json
{
  "id": "chatcmpl-xxx",
  "object": "chat.completion",
  "created": 1234567890,
  "model": "deepseek-chat",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "AI 回复内容"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 36,
    "completion_tokens": 35,
    "total_tokens": 71
  }
}
```

**响应字段说明**：
- `choices[0].message.content`: AI 生成的回复内容
- `finish_reason`: 结束原因（`stop`、`length`、`content_filter` 等）
- `usage`: Token 使用量统计

---

## 三、槽位提取（Slot Extraction）

### 3.1 任务描述

从用户的自然语言描述中提取结构化信息（地址槽位）。

**示例输入**：
```
"我在国贸，朋友在中关村"
```

**期望输出**：
```json
{
  "location_a": "国贸",
  "location_b": "中关村",
  "city": "北京"
}
```

### 3.2 Prompt 设计

使用 JSON 模式确保输出格式一致：

```python
system_prompt = """你是一个地址提取助手。
从用户的描述中提取两个地址信息，以 JSON 格式返回。

输出格式：
{
  "location_a": "第一个地址",
  "location_b": "第二个地址",
  "city": "城市名称（如果提到）"
}

如果只提到一个地址，location_b 设为 null。
如果没有提到城市，city 设为 null。
只返回 JSON，不要有其他内容。"""

user_input = "我在国贸，朋友在中关村"
```

### 3.3 使用 response_format

启用 JSON 模式确保输出可解析：

```json
{
  "model": "deepseek-chat",
  "messages": [...],
  "response_format": {
    "type": "json_object"
  }
}
```

**注意**：使用 JSON 模式时，system prompt 中必须明确要求输出 JSON。

---

## 四、Function Calling（函数调用）

### 4.1 定义函数

如果需要更结构化的槽位提取，可以使用函数调用：

```json
{
  "model": "deepseek-chat",
  "messages": [...],
  "functions": [
    {
      "name": "extract_locations",
      "description": "提取用户描述中的两个地址",
      "parameters": {
        "type": "object",
        "properties": {
          "location_a": {
            "type": "string",
            "description": "第一个人的位置"
          },
          "location_b": {
            "type": "string",
            "description": "第二个人的位置"
          },
          "city": {
            "type": "string",
            "description": "城市名称"
          }
        },
        "required": ["location_a", "location_b"]
      }
    }
  ],
  "function_call": {
    "name": "extract_locations"
  }
}
```

### 4.2 函数调用响应

```json
{
  "choices": [
    {
      "message": {
        "role": "assistant",
        "function_call": {
          "name": "extract_locations",
          "arguments": "{\"location_a\":\"国贸\",\"location_b\":\"中关村\",\"city\":\"北京\"}"
        }
      },
      "finish_reason": "function_call"
    }
  ]
}
```

---

## 五、最佳实践

### 5.1 Temperature 参数选择

- **槽位提取**：使用低温度（0.1-0.3），确保输出稳定
- **自然语言生成**：使用中等温度（0.7-1.0），增加多样性

### 5.2 错误处理

常见错误码：
- `401`: API Key 无效或未授权
- `429`: 请求频率超限（Rate Limit）
- `500`: 服务器内部错误

建议实现重试机制和降级策略。

### 5.3 Token 优化

- 精简 system prompt，只保留必要说明
- 使用 `max_tokens` 限制输出长度
- 监控 `usage` 字段，控制成本

### 5.4 日志记录

记录完整的请求和响应用于调试：
- 请求参数（脱敏后的 API Key）
- 响应内容
- Token 使用量
- 错误信息

---

## 六、示例代码

### 6.1 Python 示例（使用 httpx）

```python
import httpx
import json

async def extract_locations(text: str, api_key: str) -> dict:
    """提取地址槽位"""
    url = "https://api.deepseek.com/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "deepseek-chat",
        "messages": [
            {
                "role": "system",
                "content": "你是一个地址提取助手。从用户描述中提取两个地址，以JSON格式返回：{\"location_a\": \"...\", \"location_b\": \"...\", \"city\": \"...\"}"
            },
            {
                "role": "user",
                "content": text
            }
        ],
        "temperature": 0.2,
        "response_format": {"type": "json_object"}
    }
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        result = response.json()
    
    content = result["choices"][0]["message"]["content"]
    return json.loads(content)
```

### 6.2 cURL 示例

```bash
curl https://api.deepseek.com/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $DEEPSEEK_API_KEY" \
  -d '{
    "model": "deepseek-chat",
    "messages": [
      {
        "role": "system",
        "content": "你是一个地址提取助手"
      },
      {
        "role": "user",
        "content": "我在国贸，朋友在中关村"
      }
    ],
    "temperature": 0.2
  }'
```

---

## 七、注意事项

1. **API Key 安全**：不要在代码中硬编码 API Key，使用环境变量
2. **请求频率**：注意 Rate Limit，避免频繁请求
3. **成本控制**：监控 Token 使用量，优化 Prompt
4. **模型选择**：根据任务复杂度选择合适模型
5. **错误处理**：实现完善的异常捕获和重试逻辑

---

## 八、参考链接

- [Deepseek API 官方文档](https://platform.deepseek.com/api-docs)
- [Deepseek 控制台](https://platform.deepseek.com/)
- [模型列表与定价](https://platform.deepseek.com/models)
