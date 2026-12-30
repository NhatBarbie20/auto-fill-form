import time
import logging
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.services.asr_service import ASRService, SUPPORTED_MODELS

logger = logging.getLogger("auto_fill_form.settings")

router = APIRouter(prefix="/api/v1/settings", tags=["System Settings"])


class ASRModelChangeRequest(BaseModel):
    model: str = Field(..., description="ID của mô hình ASR (elevenlabs, zipformer, gipformer hoặc gipformer_server)")


@router.get("/asr", summary="Lấy danh sách và cấu hình mô hình ASR hiện tại")
async def get_asr_settings():
    """
    Trả về mô hình ASR đang được kích hoạt cùng danh sách đầy đủ các mô hình khả dụng.
    """
    active_model = ASRService.get_active_model()
    models = ASRService.list_available_models()
    active_meta = SUPPORTED_MODELS.get(active_model, {})

    return {
        "status": "success",
        "active_model": active_model,
        "active_model_name": active_meta.get("name", active_model),
        "models": models
    }


@router.post("/asr", summary="Thay đổi mô hình ASR đang hoạt động")
async def update_asr_model(req: ASRModelChangeRequest):
    """
    Chuyển đổi mô hình nhận diện giọng nói ASR (ElevenLabs Scribe, Zipformer-30M, Gipformer-65M local hoặc trên server).
    Tự động nạp vào bộ nhớ RAM và giữ cache cho các lần chuyển đổi sau.
    """
    target_id = req.model.lower().strip()
    if target_id not in SUPPORTED_MODELS:
        raise HTTPException(
            status_code=400,
            detail=f"Mô hình '{target_id}' không hợp lệ. Các mô hình được hỗ trợ: {list(SUPPORTED_MODELS.keys())}"
        )

    t0 = time.time()
    success = ASRService.set_active_model(target_id)
    elapsed = time.time() - t0

    if not success:
        err_msg = (
            "Không thể khởi tạo ElevenLabs STT. Vui lòng kiểm tra ELEVENLABS_STT_KEY trong .env."
            if target_id == "elevenlabs"
            else "Không thể dùng Thinklabs v3 trên server. Vui lòng kiểm tra VOICE_API_KEY trong .env."
            if target_id == "gipformer_server"
            else f"Không thể khởi tạo mô hình {SUPPORTED_MODELS[target_id]['name']}. Vui lòng kiểm tra lại file trọng số trên máy chủ."
        )
        raise HTTPException(
            status_code=500,
            detail=err_msg
        )

    model_meta = SUPPORTED_MODELS[target_id]
    logger.info(f"[Settings API] Đã đổi ASR model sang '{target_id}' trong {elapsed:.3f}s")

    return {
        "status": "success",
        "active_model": target_id,
        "active_model_name": model_meta["name"],
        "elapsed_seconds": round(elapsed, 3),
        "message": f"Đã kích hoạt thành công mô hình {model_meta['name']}!"
    }
