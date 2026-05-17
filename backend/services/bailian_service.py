"""
百炼平台服务模块
处理语音识别（ASR）和语音合成（TTS）
"""
import base64
import os
import httpx
from pathlib import Path
from typing import Optional
from utils.logger import asr_logger, tts_logger


def clear_proxy_env():
    """
    清除所有代理环境变量
    避免影响百炼平台 API 调用
    """
    proxy_vars = [
        'HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy',
        'ALL_PROXY', 'all_proxy', 'NO_PROXY', 'no_proxy'
    ]
    for var in proxy_vars:
        if var in os.environ:
            del os.environ[var]


def load_env_config():
    """
    从 .env 文件加载配置
    不使用系统环境变量
    """
    from dotenv import dotenv_values
    config = dotenv_values(".env")
    return config


class BailianService:
    """百炼平台服务类"""
    
    def __init__(self, config: dict):
        """
        初始化百炼服务
        
        Args:
            config: 配置字典（从 .env 文件加载）
        """
        # 清除代理环境变量
        clear_proxy_env()
        
        self.api_key = config.get("DASHSCOPE_API_KEY")
        self.base_url = config.get("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com")
        self.asr_model = config.get("ASR_MODEL", "qwen3-asr-flash")
        self.tts_model = config.get("TTS_MODEL", "cosyvoice-v3-flash")
        self.tts_voice = config.get("TTS_VOICE", "longanyang")
        
        if not self.api_key or self.api_key == "your_dashscope_api_key_here":
            raise ValueError("请在 .env 文件中配置 DASHSCOPE_API_KEY")
        
        asr_logger.info(f"🎤 百炼 ASR 服务初始化成功，模型: {self.asr_model}")
        tts_logger.info(f"🔊 百炼 TTS 服务初始化成功，模型: {self.tts_model}")
    
    async def audio_to_text(self, audio_file_path: Path) -> dict:
        """
        语音转文本（ASR）
        
        Args:
            audio_file_path: 音频文件路径
            
        Returns:
            {
                "text": "识别的文本内容",
                "model": "模型名称",
                "usage": {...}
            }
        """
        asr_logger.info(f"🎙️  开始语音识别: {audio_file_path.name}")
        
        # 读取音频文件并转换为 BASE64
        audio_bytes = audio_file_path.read_bytes()
        base64_str = base64.b64encode(audio_bytes).decode('utf-8')
        
        asr_logger.info(f"音频文件大小: {len(audio_bytes)} 字节")
        asr_logger.info(f"BASE64 编码后大小: {len(base64_str)} 字符")
        
        # 根据文件扩展名确定 MIME 类型
        mime_types = {
            '.mp3': 'audio/mpeg',
            '.wav': 'audio/wav',
            '.webm': 'audio/webm',
            '.ogg': 'audio/ogg',
            '.m4a': 'audio/mp4',
        }
        file_extension = audio_file_path.suffix.lower()
        mime_type = mime_types.get(file_extension, 'audio/webm')
        
        # 构建 Data URI
        data_uri = f"data:{mime_type};base64,{base64_str}"
        
        # 构建请求
        url = f"{self.base_url}/compatible-mode/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.asr_model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_audio",
                            "input_audio": {
                                "data": data_uri
                            }
                        }
                    ]
                }
            ],
            "stream": False,
            "asr_options": {
                "language": "zh",
                "enable_itn": True
            }
        }
        
        # 发送请求
        asr_logger.info(f"📡 正在调用百炼 ASR API...")
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            result = response.json()
        
        # 提取识别文本
        text = result["choices"][0]["message"]["content"]
        
        asr_logger.success(f"✓ 语音识别成功")
        asr_logger.info(f"识别文本: {text}")
        asr_logger.info(f"Token 使用: {result.get('usage', {})}")
        
        return {
            "text": text,
            "model": result.get("model", self.asr_model),
            "usage": result.get("usage", {})
        }
    
    async def text_to_audio(self, text: str, output_path: Optional[Path] = None) -> dict:
        """
        文本转语音（TTS）
        
        Args:
            text: 待合成的文本
            output_path: 输出音频文件路径（可选）
            
        Returns:
            {
                "audio_url": "音频文件URL",
                "local_path": "本地保存路径（如果指定了 output_path）",
                "usage": {...}
            }
        """
        tts_logger.info(f"🔊 开始语音合成...")
        tts_logger.info(f"待合成文本: {text}")
        
        url = f"{self.base_url}/api/v1/services/audio/tts/SpeechSynthesizer"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.tts_model,
            "input": {
                "text": text,
                "voice": self.tts_voice
            },
            "parameters": {
                "format": "mp3",
                "sample_rate": 22050,
                "volume": 50,
                "rate": 1.0
            }
        }
        
        # 发送请求
        tts_logger.info(f"📡 正在调用百炼 TTS API...")
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            result = response.json()
        
        # 提取音频 URL（百炼 API 返回格式：output.audio.url）
        audio_url = result["output"]["audio"]["url"]
        
        tts_logger.success(f"✓ 语音合成成功")
        tts_logger.info(f"音频 URL: {audio_url}")
        
        # 如果指定了输出路径，下载音频文件
        local_path = None
        if output_path:
            tts_logger.info(f"📥 正在下载音频文件...")
            async with httpx.AsyncClient() as client:
                audio_response = await client.get(audio_url)
                audio_response.raise_for_status()
                output_path.write_bytes(audio_response.content)
                local_path = str(output_path)
            tts_logger.success(f"✓ 音频文件已保存: {output_path.name}")
        
        return {
            "audio_url": audio_url,
            "local_path": local_path,
            "usage": result.get("usage", {})
        }
