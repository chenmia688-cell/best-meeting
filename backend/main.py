from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
import os
import json
from pathlib import Path
from datetime import datetime
from dotenv import dotenv_values

# 导入服务模块
from services.bailian_service import BailianService
from services.deepseek_service import DeepseekService
from services.amap_mcp_client import AmapMCPClient
from utils.logger import app_logger, CallChainLogger

# 加载配置（不从环境变量读取，只从 .env 文件读取）
config = dotenv_values(".env")

app = FastAPI(title="Best Meeting API")

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5177"],  # 前端地址
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 确保 Storage 文件夹存在
STORAGE_DIR = Path(config.get("STORAGE_DIR", "storage"))
STORAGE_DIR.mkdir(exist_ok=True)

# 初始化服务
app_logger.info("=" * 60)
app_logger.info("🚀 Best Meeting API 启动中...")
app_logger.info("=" * 60)

bailian_service = None
deepseek_service = None
amap_mcp_client = None

try:
    bailian_service = BailianService(config)
except ValueError as e:
    app_logger.warning(f"百炼服务初始化失败 - {e}")

try:
    deepseek_service = DeepseekService(config)
except ValueError as e:
    app_logger.warning(f"Deepseek 服务初始化失败 - {e}")

try:
    amap_mcp_client = AmapMCPClient(config, STORAGE_DIR)
except ValueError as e:
    app_logger.warning(f"高德 MCP 客户端初始化失败 - {e}")

app_logger.info("=" * 60)
app_logger.success("✓ 所有服务初始化完成")
app_logger.info("=" * 60)


@app.get("/")
async def root():
    """健康检查"""
    services_status = {
        "bailian": bailian_service is not None,
        "deepseek": deepseek_service is not None,
        "amap_mcp": amap_mcp_client is not None
    }
    return {
        "status": "ok",
        "message": "Best Meeting API is running",
        "services": services_status
    }


@app.post("/api/upload-audio")
async def upload_audio(audio: UploadFile = File(...)):
    """
    接收前端上传的音频文件，保存到 storage 文件夹，并调用 ASR 进行识别
    
    Args:
        audio: 音频文件
        
    Returns:
        保存的文件信息 + ASR 识别结果
    """
    try:
        # 验证文件类型
        if not audio.content_type.startswith("audio/"):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file type: {audio.content_type}. Only audio files are allowed."
            )
        
        # 生成唯一文件名（时间戳 + 原始文件名）
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        original_filename = audio.filename
        file_extension = Path(original_filename).suffix
        new_filename = f"{timestamp}_{original_filename}"
        
        app_logger.info(f"📥 接收音频文件: {original_filename}")
        
        # 保存音频文件路径
        audio_file_path = STORAGE_DIR / new_filename
        
        # 保存音频文件
        content = await audio.read()
        with open(audio_file_path, "wb") as f:
            f.write(content)
        
        app_logger.success(f"✓ 音频文件已保存: {new_filename}")
        
        # 调用 ASR 服务进行语音识别
        asr_result = None
        asr_text = ""
        if bailian_service:
            try:
                asr_result = await bailian_service.audio_to_text(audio_file_path)
                asr_text = asr_result["text"]
                
                # 将 ASR 结果保存到 storage 文件夹
                asr_result_filename = f"{timestamp}_asr_result.json"
                asr_result_path = STORAGE_DIR / asr_result_filename
                with open(asr_result_path, "w", encoding="utf-8") as f:
                    json.dump({
                        "audio_file": new_filename,
                        "timestamp": timestamp,
                        "asr_result": asr_result,
                        "text": asr_text
                    }, f, ensure_ascii=False, indent=2)
                
                app_logger.success(f"✓ ASR 结果已保存: {asr_result_filename}")
                
            except Exception as asr_error:
                app_logger.error(f"ASR 识别失败: {asr_error}")
                asr_result = {"error": str(asr_error)}
        
        return JSONResponse(
            status_code=200,
            content={
                "success": True,
                "message": "Audio file uploaded and processed successfully",
                "data": {
                    "audio_file": {
                        "filename": new_filename,
                        "original_filename": original_filename,
                        "file_size": len(content),
                        "file_path": str(audio_file_path),
                        "timestamp": timestamp
                    },
                    "asr_result": {
                        "text": asr_text,
                        "full_result": asr_result,
                        "saved_to": f"{timestamp}_asr_result.json" if asr_result else None
                    }
                }
            }
        )
    
    except HTTPException as he:
        raise he
    except Exception as e:
        app_logger.error(f"处理失败: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to upload and process audio: {str(e)}"
        )


@app.post("/api/process-audio")
async def process_audio(audio: UploadFile = File(...)):
    """
    完整流程：音频上传 → ASR → Deepseek 槽位提取 → 高德 MCP → Deepseek 生成回答 → TTS
    
    Args:
        audio: 音频文件
        
    Returns:
        合成的语音文件
    """
    # 初始化调用链日志
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    request_id = f"req_{timestamp}"
    call_chain_logger = CallChainLogger(STORAGE_DIR)
    call_chain_logger.start_chain(request_id)
    
    try:
        app_logger.info("=" * 60)
        app_logger.info(f"🎯 开始处理完整流程，请求 ID: {request_id}")
        app_logger.info("=" * 60)
        
        # 验证服务可用性
        if not all([bailian_service, deepseek_service, amap_mcp_client]):
            missing = []
            if not bailian_service:
                missing.append("百炼服务")
            if not deepseek_service:
                missing.append("Deepseek")
            if not amap_mcp_client:
                missing.append("高德 MCP")
            
            error_msg = f"服务未就绪: {', '.join(missing)}"
            app_logger.error(error_msg)
            call_chain_logger.finish_chain(success=False, error=error_msg)
            raise HTTPException(status_code=503, detail=error_msg)
        
        # 1. 保存音频文件
        app_logger.info("📍 步骤 1/5: 保存音频文件")
        new_filename = f"{timestamp}_{audio.filename}"
        audio_file_path = STORAGE_DIR / new_filename
        content = await audio.read()
        with open(audio_file_path, "wb") as f:
            f.write(content)
        
        call_chain_logger.add_step("save_audio", {
            "filename": new_filename,
            "size": len(content)
        })
        app_logger.success(f"✓ 音频已保存: {new_filename}")
        
        # 2. ASR 语音识别
        app_logger.info("📍 步骤 2/5: ASR 语音识别")
        asr_result = await bailian_service.audio_to_text(audio_file_path)
        asr_text = asr_result["text"]
        
        call_chain_logger.add_step("asr", {
            "text": asr_text,
            "model": asr_result.get("model")
        })
        
        # 保存 ASR 结果
        asr_result_path = STORAGE_DIR / f"{timestamp}_asr_result.json"
        with open(asr_result_path, "w", encoding="utf-8") as f:
            json.dump(asr_result, f, ensure_ascii=False, indent=2)
        
        # 3. Deepseek 槽位提取
        app_logger.info("📍 步骤 3/5: Deepseek 槽位提取")
        slots = await deepseek_service.extract_locations(asr_text)
        
        call_chain_logger.add_step("slot_extraction", {
            "location_a": slots.get("location_a"),
            "location_b": slots.get("location_b"),
            "city": slots.get("city")
        })
        
        # 保存槽位提取结果
        slots_path = STORAGE_DIR / f"{timestamp}_slots.json"
        with open(slots_path, "w", encoding="utf-8") as f:
            json.dump(slots, f, ensure_ascii=False, indent=2)
        
        # 4. 高德 MCP 计算相遇地点
        app_logger.info("📍 步骤 4/5: 高德 MCP 计算相遇地点")
        recommendation = await amap_mcp_client.calculate_meeting_point(
            location_a=slots.get("location_a"),
            location_b=slots.get("location_b"),
            city=slots.get("city")
        )
        
        call_chain_logger.add_step("mcp_recommendation", {
            "meeting_point": recommendation.get("meeting_point", {}).get("name")
        })
        
        # 保存推荐结果
        recommendation_path = STORAGE_DIR / f"{timestamp}_recommendation.json"
        with open(recommendation_path, "w", encoding="utf-8") as f:
            json.dump(recommendation, f, ensure_ascii=False, indent=2)
        
        # 5. Deepseek 生成自然语言回答
        app_logger.info("📍 步骤 5/5: Deepseek 生成回答")
        response_text = await deepseek_service.generate_response(recommendation)
        
        call_chain_logger.add_step("generate_response", {
            "text": response_text
        })
        
        # 6. TTS 语音合成
        app_logger.info("📍 步骤 6/6: TTS 语音合成")
        tts_output_path = STORAGE_DIR / f"{timestamp}_response.mp3"
        tts_result = await bailian_service.text_to_audio(
            text=response_text,
            output_path=tts_output_path
        )
        
        call_chain_logger.add_step("tts", {
            "audio_file": f"{timestamp}_response.mp3",
            "audio_url": tts_result.get("audio_url")
        })
        
        # 完成调用链
        call_chain_logger.finish_chain(success=True)
        
        app_logger.info("=" * 60)
        app_logger.success("✓ 完整流程处理成功！")
        app_logger.info("=" * 60)
        
        # 返回音频文件
        return FileResponse(
            path=tts_output_path,
            media_type="audio/mpeg",
            filename=f"response_{timestamp}.mp3"
        )
    
    except Exception as e:
        error_msg = str(e)
        app_logger.error(f"处理失败: {error_msg}")
        call_chain_logger.finish_chain(success=False, error=error_msg)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process audio: {error_msg}"
        )


if __name__ == "__main__":
    import uvicorn
    port = int(config.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
