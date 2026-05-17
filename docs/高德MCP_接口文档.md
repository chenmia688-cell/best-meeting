# 高德 MCP 服务开发文档

## 概述

本项目使用高德地图的 MCP (Model Context Protocol) 服务进行地理编码和相遇地点计算。

## MCP 架构

```
后端服务 (FastAPI)
    ↓
MCP Client (本地)
    ↓ HTTP Streamable Connection
MCP Server (高德远端)
    ↓
高德地图 API
```

## 配置说明

### 环境变量

在 `.env` 文件中配置：

```env
# 高德地图 MCP 配置
AMAP_API_KEY=your_amap_api_key_here
AMAP_MCP_URL=
AMAP_GEOCODE_DEFAULT_CITY=北京
```

**配置说明**：
- `AMAP_API_KEY`: 高德地图 API Key（必填）
- `AMAP_MCP_URL`: 完整的 MCP URL（可选，留空则自动构建）
- `AMAP_GEOCODE_DEFAULT_CITY`: 地理编码的默认城市（可选）

### MCP URL 构建规则

- 如果提供了 `AMAP_MCP_URL`，则直接使用
- 如果未提供，则使用 `AMAP_API_KEY` 构建：
  ```
  https://mcp.amap.com/mcp?key={AMAP_API_KEY}
  ```

## 标准流程

### 1. 初始化 MCP 客户端

```python
from services.amap_mcp_client import AmapMCPClient

amap_mcp_client = AmapMCPClient(config, storage_dir)
```

### 2. MCP 连接流程

```python
async with streamable_http_client(mcp_url) as streams:
    read_stream, write_stream, *_ = streams  # 注意：使用 *_ 接收额外返回值
    
    async with ClientSession(read_stream, write_stream) as session:
        # 1. 初始化会话
        await session.initialize()
        
        # 2. 获取可用工具列表（必须步骤，不可跳过）
        tools_result = await session.list_tools()
        tool_names = [tool.name for tool in tools_result.tools]
        
        # 3. 验证工具是否存在
        if "maps_geo" not in tool_names:
            raise ValueError(f"工具不存在")
        
        # 4. 调用工具
        result = await session.call_tool(
            "maps_geo",
            arguments={"address": "国贸", "city": "北京"}
        )
```

### 3. 常用工具

| 工具名称 | 功能 | 参数 |
|---------|------|------|
| `maps_geo` | 地址转坐标（地理编码） | `address`, `city` |
| `maps_regeocode` | 坐标转地址（逆地理编码） | `location` |
| `maps_distance` | 计算距离 | `origins`, `destination`, `type` |
| `maps_direction_walking` | 步行路线规划 | `origin`, `destination` |
| `maps_direction_driving` | 驾车路线规划 | `origin`, `destination` |
| `maps_text_search` | POI 文本搜索 | `keywords`, `city` |
| `maps_around_search` | 周边搜索 | `location`, `keywords`, `radius` |

### 4. 结果解析

MCP 返回的结果需要兼容处理：

```python
# MCP 格式：顶层有 results[] 或 content[]
# REST 格式：顶层有 geocodes[] 或 status

def _parse_geocode_result(result: dict) -> dict:
    content = result.get("content", [])
    data = json.loads(content[0].text)
    
    # 兼容两种格式
    results = data.get("results") or data.get("geocodes") or []
    
    # 归一化返回
    return {
        "lng": float,
        "lat": float,
        "formatted_address": str,
        "level": str,
        "raw": dict
    }
```

## 日志记录规范

### 1. MCP 调用链日志

每次 MCP 调用都会生成完整的调用链日志，保存在 `storage/` 目录：

```json
{
  "request_id": "geocode_20260517142500",
  "mcp_url_host": "https://mcp.amap.com/mcp",
  "mcp_enabled": true,
  "default_city": "北京",
  "started_at": "2026-05-17T14:25:00",
  "steps": [
    {
      "name": "initialize",
      "timestamp": "2026-05-17T14:25:01",
      "success": true,
      "error": null
    },
    {
      "name": "list_tools",
      "timestamp": "2026-05-17T14:25:02",
      "success": true,
      "tools": ["maps_geo", "maps_distance", ...],
      "raw_preview": {"tool_count": 10}
    },
    {
      "name": "call_tool",
      "timestamp": "2026-05-17T14:25:03",
      "tool": "maps_geo",
      "arguments_preview": {"address": "国贸", "city": "北京"},
      "success": true,
      "raw_preview": {...}
    }
  ],
  "normalized_result": {
    "lng": 116.45,
    "lat": 39.91,
    ...
  },
  "fallback_used": false,
  "fallback_reason": null,
  "finished_at": "2026-05-17T14:25:04"
}
```

### 2. 控制台日志

```
🗺️  高德 MCP 客户端初始化成功
MCP URL Host: https://mcp.amap.com/mcp
默认城市: 北京
🔍 开始地理编码: 国贸 (城市: 北京)
📡 正在初始化 MCP 会话...
✓ MCP 会话初始化成功
📋 正在获取可用工具列表...
✓ 获取到 10 个工具
可用工具: maps_geo, maps_distance, maps_regeocode, ...
🔧 调用工具: maps_geo
参数: {"address": "国贸", "city": "北京"}
🔍 正在解析地理编码结果...
✓ 地理编码成功:
  - 地址: 北京市朝阳区国贸
  - 坐标: (116.45, 39.91)
  - 精度: 商圈
✓ MCP 调用链已保存: geocode_20260517142500_mcp_chain.json
```

## 常见问题

### 1. 跳过 list_tools() 直接调用工具

**错误做法**：
```python
# ❌ 假设工具存在，直接调用
result = await session.call_tool("maps_geo", ...)
```

**正确做法**：
```python
# ✓ 先获取工具列表，验证后再调用
tools = await session.list_tools()
tool_names = [t.name for t in tools.tools]
if "maps_geo" in tool_names:
    result = await session.call_tool("maps_geo", ...)
```

### 2. SDK 解包错误

**错误做法**：
```python
# ❌ 写死两个返回值，SDK 升级后可能失败
read_stream, write_stream = streams
```

**正确做法**：
```python
# ✓ 使用 *_ 接收可能的额外返回值
read_stream, write_stream, *_ = streams
```

### 3. 地址不指定城市

**错误做法**：
```python
# ❌ 不传城市参数，可能匹配到错误城市
result = await session.call_tool("maps_geo", arguments={"address": "西湖"})
```

**正确做法**：
```python
# ✓ 传入城市参数，确保匹配正确
result = await session.call_tool("maps_geo", arguments={"address": "西湖", "city": "杭州"})
```

### 4. API Key 泄露

**错误做法**：
```python
# ❌ 日志中打印完整 URL 或 Key
logger.info(f"MCP URL: {full_mcp_url}")
```

**正确做法**：
```python
# ✓ 只记录 Host，不记录 Key
logger.info(f"MCP URL Host: https://mcp.amap.com/mcp")
```

## 依赖要求

```txt
mcp>=1.14.0
httpx>=0.26.0
```

## 参考资源

- [高德地图开放平台](https://lbs.amap.com/)
- [MCP Protocol Specification](https://github.com/modelcontextprotocol)
- 项目技能文档: `.cursor/skills/amap-mcp-service/SKILL.md`
