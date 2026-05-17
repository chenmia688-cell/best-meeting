"""
日志系统模块
提供中文简洁日志，记录完整调用链
"""
import logging
import json
from pathlib import Path
from datetime import datetime
from typing import Any, Dict


class ChineseLogger:
    """中文日志器"""
    
    def __init__(self, name: str, log_dir: Path = None):
        """
        初始化日志器
        
        Args:
            name: 日志器名称
            log_dir: 日志目录（可选）
        """
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.INFO)
        
        # 控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter(
            '%(asctime)s [%(levelname)s] %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        console_handler.setFormatter(console_formatter)
        
        # 清除已有的处理器，避免重复
        if not self.logger.handlers:
            self.logger.addHandler(console_handler)
        
        # 文件处理器（如果指定了日志目录）
        if log_dir:
            log_dir.mkdir(exist_ok=True)
            log_file = log_dir / f"{name}_{datetime.now().strftime('%Y%m%d')}.log"
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(logging.DEBUG)
            file_formatter = logging.Formatter(
                '%(asctime)s [%(levelname)s] %(name)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            file_handler.setFormatter(file_formatter)
            self.logger.addHandler(file_handler)
    
    def info(self, message: str):
        """信息日志"""
        self.logger.info(message)
    
    def success(self, message: str):
        """成功日志（绿色提示）"""
        self.logger.info(f"✓ {message}")
    
    def warning(self, message: str):
        """警告日志"""
        self.logger.warning(f"⚠ {message}")
    
    def error(self, message: str):
        """错误日志"""
        self.logger.error(f"✗ {message}")
    
    def debug(self, message: str):
        """调试日志"""
        self.logger.debug(message)


class CallChainLogger:
    """调用链日志记录器"""
    
    def __init__(self, storage_dir: Path):
        """
        初始化调用链日志器
        
        Args:
            storage_dir: 存储目录
        """
        self.storage_dir = storage_dir
        self.storage_dir.mkdir(exist_ok=True)
        self.current_chain = None
    
    def start_chain(self, request_id: str):
        """
        开始新的调用链
        
        Args:
            request_id: 请求 ID
        """
        self.current_chain = {
            "request_id": request_id,
            "started_at": datetime.now().isoformat(),
            "steps": []
        }
    
    def add_step(self, name: str, data: Dict[str, Any]):
        """
        添加步骤
        
        Args:
            name: 步骤名称
            data: 步骤数据
        """
        if self.current_chain:
            step = {
                "name": name,
                "timestamp": datetime.now().isoformat(),
                **data
            }
            self.current_chain["steps"].append(step)
    
    def finish_chain(self, success: bool = True, error: str = None):
        """
        结束调用链并保存
        
        Args:
            success: 是否成功
            error: 错误信息（如果失败）
        """
        if self.current_chain:
            self.current_chain["finished_at"] = datetime.now().isoformat()
            self.current_chain["success"] = success
            if error:
                self.current_chain["error"] = error
            
            # 保存到文件
            filename = f"{self.current_chain['request_id']}_chain.json"
            filepath = self.storage_dir / filename
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(self.current_chain, f, ensure_ascii=False, indent=2)
            
            self.current_chain = None
            return str(filepath)
        return None


# 全局日志器实例
app_logger = ChineseLogger("app")
asr_logger = ChineseLogger("asr")
deepseek_logger = ChineseLogger("deepseek")
mcp_logger = ChineseLogger("mcp")
tts_logger = ChineseLogger("tts")
