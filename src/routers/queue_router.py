from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.services.db_manager import (
    get_queue_items,
    add_to_queue,
    update_queue_status,
    remove_from_queue,
    get_db_connection
)

router = APIRouter(prefix="/api/v1/queue", tags=["Queue Management (Hàng Đợi Khám)"])


class AddToQueueRequest(BaseModel):
    patient_id: str
    reason: Optional[str] = "Khám sức khỏe tổng quát"
    fee: Optional[str] = "150.000 ₫"
    type: Optional[str] = "general"


class UpdateQueueStatusRequest(BaseModel):
    status: str = Field(..., description="Trạng thái: waiting | in_progress | completed | skipped")
    encounter_id: Optional[str] = None


@router.get("/", summary="Danh sách bệnh nhân trong Hàng Đợi khám hôm nay")
async def list_queue(today_only: bool = True):
    """Lấy danh sách hàng đợi cùng số liệu KPI thời gian thực từ CSDL."""
    items = get_queue_items(today_only=today_only)

    waiting_count = sum(1 for i in items if i.get("status") == "waiting")
    in_progress_count = sum(1 for i in items if i.get("status") == "in_progress")
    completed_count = sum(1 for i in items if i.get("status") == "completed")

    return {
        "kpi": {
            "waiting": waiting_count,
            "in_progress": in_progress_count,
            "completed": completed_count
        },
        "items": items
    }


@router.post("/", summary="Thêm bệnh nhân vào Hàng Đợi khám")
async def add_patient_to_queue(req: AddToQueueRequest):
    """Đưa bệnh nhân vào hàng đợi khám."""
    res = add_to_queue(
        patient_id=req.patient_id,
        reason=req.reason or "Khám sức khỏe",
        fee=req.fee or "150.000 ₫",
        q_type=req.type or "general"
    )
    return {"status": "success", "item": res}


@router.put("/{queue_id}/status", summary="Cập nhật trạng thái lượt trong hàng đợi")
async def change_queue_status(queue_id: int, req: UpdateQueueStatusRequest):
    """Cập nhật trạng thái: Đang chờ -> Đang khám -> Hoàn tất."""
    update_queue_status(queue_id, status=req.status, encounter_id=req.encounter_id)
    return {"status": "success", "queue_id": queue_id, "new_status": req.status}


@router.delete("/{queue_id}", summary="Xóa lượt khỏi hàng đợi")
async def delete_queue_item(queue_id: int):
    """Xóa một lượt khám khỏi danh sách hàng đợi."""
    remove_from_queue(queue_id)
    return {"status": "success", "message": f"Đã xóa lượt khám #{queue_id}"}
