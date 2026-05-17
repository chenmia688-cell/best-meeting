# Best Meeting 项目 - Badcase 与优化方案

## 文档说明

本文档记录项目开发过程中遇到的所有问题、根本原因及解决方案，作为开发规范的一部分，帮助团队避免类似问题。

---

## 一、前端问题

### 1.1 缺少全局样式文件导致编译失败

**问题描述**
```
[plugin:vite:import-analysis] Failed to resolve import "./index.css" from "src/main.jsx". 
Does the file exist?
```

**发生场景**
- Vite 开发服务器启动时
- `main.jsx` 中导入了 `./index.css`，但文件不存在

**根本原因**
- 项目初始化时未创建 `index.css` 全局样式文件
- `main.jsx` 中有导入语句但实际文件缺失

**解决方案**
创建 `frontend/src/index.css` 文件，包含基础的全局样式：
```css
:root {
  font-family: Inter, system-ui, Avenir, Helvetica, Arial, sans-serif;
  line-height: 1.5;
  font-weight: 400;
}

* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}

body {
  margin: 0;
  min-width: 320px;
  min-height: 100vh;
}
```

**预防措施**
- 项目初始化时使用脚手架完整模板
- 定期检查导入语句与实际文件的一致性
- 使用 ESLint 规则检测无效导入

---

## 二、后端问题

### 2.1 Python 依赖版本冲突

**问题 2.1.1：httpx 版本冲突**

**问题描述**
```
ERROR: Cannot install -r requirements.txt (line 7) and httpx==0.26.0 
because these package versions have conflicting dependencies.

The conflict is caused by:
    The user requested httpx==0.26.0
    mcp 1.27.1 depends on httpx>=0.27.1
```

**根本原因**
- `requirements.txt` 指定 `httpx==0.26.0`（旧版本）
- `mcp>=1.14.0` 要求 `httpx>=0.27.1`（新版本）
- 版本要求互斥：`0.26.0 < 0.27.1`

**解决方案**
修改 `requirements.txt`，升级 httpx 版本：
```diff
- httpx==0.26.0
+ httpx>=0.27.1
```

---

**问题 2.1.2：python-multipart 版本冲突**

**问题描述**
```
ERROR: Cannot install -r requirements.txt (line 7) and python-multipart==0.0.6 
because these package versions have conflicting dependencies.

The conflict is caused by:
    The user requested python-multipart==0.0.6
    mcp 1.27.1 depends on python-multipart>=0.0.9
```

**根本原因**
- `requirements.txt` 指定 `python-multipart==0.0.6`
- `mcp>=1.14.0` 要求 `python-multipart>=0.0.9`

**解决方案**
```diff
- python-multipart==0.0.6
+ python-multipart>=0.0.9
```

---

**问题 2.1.3：uvicorn 版本冲突**

**问题描述**
```
ERROR: Cannot install -r requirements.txt (line 7) and uvicorn==0.27.0 
because these package versions have conflicting dependencies.

The conflict is caused by:
    The user requested uvicorn==0.27.0
    mcp 1.27.1 depends on uvicorn>=0.31.1
```

**根本原因**
- `requirements.txt` 指定 `uvicorn[standard]==0.27.0`
- `mcp>=1.14.0` 要求 `uvicorn>=0.31.1`

**解决方案**
```diff
- uvicorn[standard]==0.27.0
+ uvicorn[standard]>=0.31.1
```

---

**依赖冲突问题总结**

**共同根因**
- 引入新包（`mcp>=1.14.0`）时，未检查其依赖要求
- 使用固定版本（`==`）而非范围版本（`>=`），导致灵活性不足
- Python 3.14 过新，部分包可能缺少预编译 wheel

**通用解决流程**
1. **识别冲突**：仔细阅读 pip 错误信息，找出冲突的包和版本要求
2. **查看依赖树**：使用 `pip show <package>` 查看包的依赖要求
3. **升级依赖**：优先升级旧版本依赖包，而非降级新包
4. **测试兼容性**：升级后完整测试功能，确保无破坏性变更

**预防措施**
- 引入新依赖前，先用 `pip install --dry-run` 检查冲突
- 优先使用范围版本（`>=`），除非有明确的版本锁定需求
- 定期更新 `requirements.txt`，避免版本过旧
- 使用 `pip-tools` 或 `poetry` 管理依赖版本

---

### 2.2 TTS API 返回结构解析错误

**问题描述**
```
[ERROR] ✗ 处理失败: 'audio_url'
KeyError: 'audio_url'
```

**发生场景**
- TTS 语音合成完成后
- 尝试从 API 返回结果中提取音频 URL

**根本原因**

**代码预期的路径**：
```python
audio_url = result["output"]["audio_url"]  # ❌ 不存在
```

**实际 API 返回结构**：
```json
{
  "output": {
    "audio": {
      "url": "http://dashscope-result-bj.oss-cn-beijing.aliyuncs.com/...",
      "id": "audio_xxx",
      "expires_at": 1779088393,
      "data": ""
    },
    "finish_reason": "stop"
  },
  "usage": {"characters": 78}
}
```

音频 URL 实际在 `output.audio.url`，而非 `output.audio_url`。

**解决方案**

修改 `backend/services/bailian_service.py`：
```python
# 修改前
audio_url = result["output"]["audio_url"]

# 修改后
audio_url = result["output"]["audio"]["url"]
```

**调试技巧**
在解析 API 返回结果前，先打印完整结构：
```python
tts_logger.info(f"📋 TTS API 返回结果: {result}")
```

**预防措施**
- **查阅 API 文档**：在编码前仔细阅读官方 API 文档，确认返回结构
- **添加日志**：对第三方 API 返回结果，先记录完整日志再解析
- **防御性编码**：使用 `.get()` 方法或 try-except 处理可能缺失的字段
- **单元测试**：为 API 调用编写 mock 测试，验证解析逻辑
- **版本追踪**：关注第三方 API 的版本更新和破坏性变更

**示例：防御性解析**
```python
# 推荐写法
audio_url = result.get("output", {}).get("audio", {}).get("url")
if not audio_url:
    raise ValueError("TTS API 返回结果中缺少 audio URL")

# 或使用异常处理
try:
    audio_url = result["output"]["audio"]["url"]
except KeyError as e:
    tts_logger.error(f"解析 TTS 结果失败: {e}")
    tts_logger.error(f"完整返回: {result}")
    raise ValueError(f"TTS API 返回格式错误: 缺少字段 {e}")
```

---

### 2.3 MCP API 返回数据格式解析错误

**问题描述**
```
[ERROR] ✗ JSON 解析失败: Expecting property name enclosed in double quotes: line 1 column 2 (char 1)
[WARNING] ⚠ 搜索周边 POI 失败: unhandled errors in a TaskGroup (1 sub-exception)
[WARNING] ⚠ 获取中点地址失败: unhandled errors in a TaskGroup (1 sub-exception)
```

**发生场景**
- 计算相遇地点后，尝试获取中点地址（逆地理编码）
- 搜索中点周边的 POI（餐厅、咖啡厅等推荐地点）
- 两个功能都失败，导致无法提供具体地点名称

**根本原因**

**MCP API 返回的数据格式**：
```python
{
  'type': 'text', 
  'text': '{"pois":[...]}',  # 真正的 JSON 数据在这里
  'annotations': None, 
  'meta': None
}
```

**错误的代码逻辑**：
```python
# ❌ 错误：将字典转成字符串再解析
data_str = first_content.text if hasattr(first_content, 'text') else str(first_content)
data = json.loads(data_str)  # 报错！str(dict) 产生单引号，不是有效 JSON
```

`str(dict)` 会产生 Python 格式的字符串（键名用单引号），而 JSON 要求双引号：
```python
str({'key': 'value'})  # 结果: "{'key': 'value'}"  ❌ 单引号
json.dumps({'key': 'value'})  # 结果: '{"key": "value"}' ✅ 双引号
```

**解决方案**

修改 `backend/services/amap_mcp_client.py` 的数据解析逻辑：

```python
# ✅ 正确：先判断数据类型
if isinstance(first_content, dict):
    # 字典格式：直接取 text 字段
    data_str = first_content.get('text', '')
elif hasattr(first_content, 'text'):
    # 对象格式：访问 text 属性
    data_str = first_content.text
else:
    data_str = str(first_content)

# 再解析 JSON
data = json.loads(data_str)
```

**影响范围**
- `regeocode()` 方法：逆地理编码
- `search_nearby_pois()` 方法：周边 POI 搜索
- 任何需要解析 MCP API 返回结果的地方

**修复后的效果**
- ✅ 成功获取中点地址（如"上海市徐汇区中山西路"）
- ✅ 成功搜索周边 POI（如"安和里园林餐厅"、"骨碌餐厅"等）
- ✅ Deepseek 生成包含具体地点名称的回答

**预防措施**
1. **检查数据类型**：在解析 API 返回前，先用 `isinstance()` 或 `type()` 检查类型
2. **添加调试日志**：打印原始返回数据的类型和内容
3. **防御性编码**：
   ```python
   # 推荐写法
   if isinstance(data, dict):
       text = data.get('text', '')
   elif hasattr(data, 'text'):
       text = data.text
   else:
       text = str(data)
   ```
4. **单元测试**：为不同格式的返回数据编写测试用例
5. **API 文档对齐**：仔细阅读 MCP SDK 文档，了解返回格式的变化

**调试技巧**
当遇到类似错误时：
```python
# 1. 打印数据类型
print(f"数据类型: {type(first_content)}")

# 2. 打印原始数据
print(f"原始数据: {first_content}")

# 3. 如果是字典，打印所有键
if isinstance(first_content, dict):
    print(f"可用的键: {list(first_content.keys())}")

# 4. 打印即将解析的字符串
print(f"待解析的 JSON 字符串: {data_str[:200]}")
```

---

### 2.4 业务逻辑限制导致的错误

**问题 2.4.1：跨城市场景处理失败**

**问题描述**
```
[ERROR] ✗ JSON 解析失败，原始数据: API 调用失败：ENGINE_RESPONSE_DATA_ERROR
[ERROR] ✗ 地理编码失败: unhandled errors in a TaskGroup (1 sub-exception)
```

**发生场景**
- 用户输入："我们一共有三个人，A在北京，B在上海，C在杭州"
- 槽位提取：`location_a=北京, location_b=上海, city=杭州`
- 地理编码尝试在杭州市内查找"北京"地址

**根本原因**
- **槽位提取错误**：Deepseek 将"北京"、"上海"识别为地址，"杭州"识别为城市
- **实际情况**：三者都是城市名，而非同一城市内的地址
- **系统限制**：当前设计只支持在同一个城市内找两个地址的中点

**高德 API 调用参数**
```python
{'address': '北京', 'city': '杭州'}  # ❌ 在杭州市内找北京，不合理
```

**解决方案**

**短期方案**：
1. 在槽位提取后增加验证逻辑，判断提取的地址是否为城市名
2. 如果检测到跨城市场景，返回友好错误提示

**长期方案**：
1. 升级 Deepseek prompt，支持识别跨城市场景
2. 扩展系统支持跨城市中点计算（使用城市中心坐标）
3. 增加用户意图识别，区分"同城多地点"和"跨城市"场景

---

**问题 2.4.2：多地点场景仅处理前两个地点**

**问题描述**
- 用户输入："我们一共三个人，A在上海南站，B在长风公园地铁站，C在静安嘉里中心"
- 系统只计算了前两个地点（上海南站、长风公园地铁站）的中点
- 第三个地点（静安嘉里中心）被忽略

**根本原因**

**槽位提取限制**：
```python
# Deepseek prompt 只定义了两个槽位
{
    "location_a": "上海南站",
    "location_b": "长风公园地铁站",
    "city": "上海"
    # ❌ 没有 location_c
}
```

**中点计算限制**：
```python
# 当前算法只支持两个点
mid_lng = (lng_a + lng_b) / 2
mid_lat = (lat_a + lat_b) / 2
```

**解决方案**

**方案一：支持多地点槽位提取**
```python
# 修改 Deepseek prompt，返回地点列表
{
    "locations": ["上海南站", "长风公园地铁站", "静安嘉里中心"],
    "city": "上海"
}
```

**方案二：计算多点重心**
```python
# 支持 N 个地点的重心计算
def calculate_centroid(coordinates):
    """计算多个坐标点的几何重心"""
    n = len(coordinates)
    avg_lng = sum(coord[0] for coord in coordinates) / n
    avg_lat = sum(coord[1] for coord in coordinates) / n
    return (avg_lng, avg_lat)
```

**方案三：加权中点计算**
- 考虑每个人的交通方式、出发时间等因素
- 使用高德路径规划 API 计算实际通勤时间
- 找到时间最公平的中点（而非地理中点）

**预防措施**
- 在产品需求阶段明确支持的场景范围
- 对超出范围的输入，返回清晰的错误提示
- 记录用户的多地点需求，作为功能迭代依据

---

## 三、开发规范建议

### 3.1 依赖管理规范

1. **版本约束策略**
   - 核心依赖使用 `==` 锁定版本（如 `fastapi==0.109.0`）
   - 工具类依赖使用 `>=` 允许小版本更新（如 `httpx>=0.27.1`）
   - 定期（每月）更新依赖，测试兼容性

2. **依赖检查流程**
   ```bash
   # 引入新依赖前检查冲突
   pip install --dry-run <new-package>
   
   # 查看依赖树
   pip show <package-name>
   pipdeptree -p <package-name>
   ```

3. **环境隔离**
   - 每个项目使用独立虚拟环境
   - 使用 `.python-version` 文件锁定 Python 版本
   - 提供 `requirements-dev.txt` 区分开发和生产依赖

### 3.2 API 集成规范

1. **文档优先**
   - 集成前完整阅读 API 官方文档
   - 记录 API 版本号和更新日志链接
   - 关注 Breaking Changes 通知

2. **防御性编码**
   ```python
   # ✓ 推荐：安全解析嵌套字典
   audio_url = result.get("output", {}).get("audio", {}).get("url")
   
   # ✓ 推荐：明确的错误处理
   try:
       audio_url = result["output"]["audio"]["url"]
   except KeyError as e:
       logger.error(f"API 返回格式错误: {e}, 完整返回: {result}")
       raise ValueError(f"缺少必需字段: {e}")
   ```

3. **日志记录**
   - API 调用前记录请求参数
   - API 返回后记录完整响应（生产环境可脱敏）
   - 记录调用耗时，便于性能分析

4. **错误处理**
   - 对第三方 API 失败增加重试机制
   - 返回用户友好的错误提示（避免技术细节）
   - 记录失败原因供排查分析

### 3.3 业务逻辑规范

1. **输入验证**
   - 在业务逻辑层验证输入合法性
   - 对异常输入返回清晰错误提示
   - 记录边界 case 用于产品迭代

2. **功能边界**
   - 在文档中明确支持和不支持的场景
   - 对超出边界的请求，给出降级方案或提示
   - 收集用户反馈，评估扩展优先级

3. **测试覆盖**
   - 单元测试：覆盖核心算法逻辑
   - 集成测试：验证 API 调用链路
   - 端到端测试：模拟真实用户场景
   - 边界测试：测试异常输入和极限场景

### 3.4 调试与监控

1. **结构化日志**
   ```python
   logger.info("🔧 调用高德地理编码", extra={
       "address": address,
       "city": city,
       "request_id": request_id
   })
   ```

2. **调用链追踪**
   - 为每个请求生成唯一 ID
   - 记录完整调用链和每步耗时
   - 保存中间结果便于问题排查

3. **监控告警**
   - 监控 API 调用成功率和耗时
   - 设置异常阈值告警（如错误率 > 5%）
   - 定期分析失败日志，优化系统

---

## 四、快速排查清单

### 前端问题排查

- [ ] 检查文件是否存在（`ls` 或 IDE 文件树）
- [ ] 检查导入路径是否正确（相对路径、大小写）
- [ ] 清除缓存并重启服务（`npm run dev`）
- [ ] 查看浏览器控制台错误信息

### 后端问题排查

- [ ] 检查 Python 版本是否符合要求
- [ ] 检查虚拟环境是否激活
- [ ] 检查依赖是否完整安装（`pip list`）
- [ ] 检查环境变量是否配置（`.env` 文件）
- [ ] 查看后端日志详细错误堆栈
- [ ] 验证 API 密钥是否有效
- [ ] 测试第三方 API 是否可访问（网络、代理）

### API 集成问题排查

- [ ] 打印完整 API 请求参数
- [ ] 打印完整 API 返回结果
- [ ] 对比 API 文档确认返回结构
- [ ] 检查 API 版本是否匹配
- [ ] 验证 API 配额是否用尽

---

## 五、附录

### 5.1 最终稳定的 requirements.txt

```txt
fastapi==0.109.0
uvicorn[standard]>=0.31.1
python-multipart>=0.0.9
python-dotenv==1.0.0
aiofiles==23.2.1
httpx>=0.27.1
mcp>=1.14.0
```

### 5.2 推荐的 Python 版本

- **生产环境**：Python 3.11 或 3.12（主流稳定版本）
- **开发环境**：与生产环境保持一致
- **避免使用**：Python 3.14（过新，依赖支持不完善）

### 5.3 参考资源

- [pip 依赖冲突解决指南](https://pip.pypa.io/en/latest/topics/dependency-resolution/)
- [百炼平台 API 文档](https://help.aliyun.com/zh/model-studio/developer-reference/dashscope-api)
- [高德地图 MCP 文档](https://mcp.amap.com/docs)
- [FastAPI 最佳实践](https://fastapi.tiangolo.com/tutorial/)

---

**文档版本**：v1.1  
**最后更新**：2026-05-17  
**更新日志**：
- v1.1 (2026-05-17)：新增 2.3 节 "MCP API 返回数据格式解析错误"
- v1.0 (2026-05-17)：初始版本

**维护者**：开发团队
