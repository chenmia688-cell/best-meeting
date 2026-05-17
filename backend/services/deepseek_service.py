"""
Deepseek 服务模块
用于槽位提取和自然语言生成
"""
import httpx
import json
from typing import Optional, Dict, Any
from utils.logger import deepseek_logger


class DeepseekService:
    """Deepseek 服务类"""
    
    def __init__(self, config: dict):
        """
        初始化 Deepseek 服务
        
        Args:
            config: 配置字典（从 .env 文件加载）
        """
        self.api_key = config.get("DEEPSEEK_API_KEY")
        self.base_url = config.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        self.model = config.get("DEEPSEEK_MODEL", "deepseek-chat")
        
        if not self.api_key or self.api_key == "your_deepseek_api_key_here":
            raise ValueError("请在 .env 文件中配置 DEEPSEEK_API_KEY")
        
        deepseek_logger.info(f"🤖 Deepseek 服务初始化成功，模型: {self.model}")
    
    async def extract_locations(self, text: str) -> Dict[str, Any]:
        """
        从文本中提取地址槽位
        
        Args:
            text: 识别的文本内容
            
        Returns:
            {
                "location_a": "第一个地址",
                "location_b": "第二个地址", 
                "city": "城市名称",
                "raw_response": {...}
            }
        """
        deepseek_logger.info(f"📍 开始提取地址槽位...")
        deepseek_logger.info(f"输入文本: {text}")
        
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        system_prompt = """你是一个地址提取助手。
从用户的描述中提取两个地址信息，以 JSON 格式返回。

输出格式：
{
  "location_a": "第一个地址",
  "location_b": "第二个地址",
  "city": "城市名称（如果提到）"
}

规则：
1. 如果只提到一个地址，location_b 设为 null
2. 如果没有明确提到城市，根据地名推测城市（如"国贸"推测为"北京"）
3. 只返回 JSON，不要有其他内容"""
        
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": text
                }
            ],
            "temperature": 0.2,
            "max_tokens": 500,
            "response_format": {"type": "json_object"}
        }
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(url, json=payload, headers=headers)
                response.raise_for_status()
                result = response.json()
            
            # 提取槽位
            content = result["choices"][0]["message"]["content"]
            slots = json.loads(content)
            
            deepseek_logger.success(f"✓ 槽位提取成功:")
            deepseek_logger.info(f"  - 地址A: {slots.get('location_a')}")
            deepseek_logger.info(f"  - 地址B: {slots.get('location_b')}")
            deepseek_logger.info(f"  - 城市: {slots.get('city')}")
            
            return {
                **slots,
                "raw_response": result
            }
        
        except json.JSONDecodeError as e:
            deepseek_logger.error(f"JSON 解析失败: {e}")
            deepseek_logger.error(f"原始内容: {content}")
            raise ValueError(f"Deepseek 返回格式错误: {e}")
        
        except httpx.HTTPStatusError as e:
            deepseek_logger.error(f"HTTP 请求失败: {e.response.status_code}")
            deepseek_logger.error(f"错误详情: {e.response.text}")
            raise
        
        except Exception as e:
            deepseek_logger.error(f"未知错误: {e}")
            raise
    
    async def generate_response(self, recommendation: Dict[str, Any]) -> str:
        """
        根据推荐结果生成自然语言回答
        
        Args:
            recommendation: 高德 MCP 返回的推荐结果
            
        Returns:
            生成的自然语言文本
        """
        deepseek_logger.info(f"💬 开始生成自然语言回答...")
        
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        # 提取关键信息
        meeting_point = recommendation.get("meeting_point", {})
        location_a = recommendation.get("location_a", {})
        location_b = recommendation.get("location_b", {})
        
        system_prompt = """你是一个友好的相遇地点推荐助手。
根据提供的地理位置信息，用简洁、自然、口语化的语言向用户推荐相遇地点。

要求：
1. 语气友好、口语化，像朋友聊天一样
2. 突出推荐地点的名称和位置
3. 简要说明选择理由（如距离平衡、交通便利等）
4. 如果有具体的地点名称（如餐厅、咖啡厅），要明确提到
5. 控制在 50 字以内
6. 不要使用"您"等过于正式的称呼，用"你们"即可"""
        
        # 构建上下文
        context = f"""两人位置：
- 地址A: {location_a.get('name')} ({location_a.get('address')})
- 地址B: {location_b.get('name')} ({location_b.get('address')})

推荐相遇地点：
- 名称: {meeting_point.get('name')}
- 地址: {meeting_point.get('address', '')}
- 理由: {meeting_point.get('reason', '')}
"""
        if meeting_point.get('type'):
            context += f"- 类型: {meeting_point.get('type')}\n"
        
        user_prompt = context + "\n请生成一句简洁的推荐语。"
        
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": user_prompt
                }
            ],
            "temperature": 0.8,
            "max_tokens": 200
        }
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(url, json=payload, headers=headers)
                response.raise_for_status()
                result = response.json()
            
            generated_text = result["choices"][0]["message"]["content"]
            deepseek_logger.success(f"✓ 回答生成成功: {generated_text}")
            
            return generated_text
        
        except Exception as e:
            deepseek_logger.error(f"生成回答失败: {e}")
            # 降级方案：使用模板生成
            fallback_text = f"建议你们在{meeting_point.get('name')}见面，{meeting_point.get('reason', '距离比较合适')}。"
            deepseek_logger.info(f"使用降级方案: {fallback_text}")
            return fallback_text
