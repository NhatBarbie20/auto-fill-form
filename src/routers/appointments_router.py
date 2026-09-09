from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from src.services.db_manager import (
    get_all_appointments,
    create_appointment,
    update_appointment,
    get_db_connection
)

router = APIRouter(prefix="/api/v1/appointments", tags=["Clinic Schedule & Appointments (Lịch Hẹn)"])


class AppointmentCreateRequest(BaseModel):
    patient_id: str
    doctor_name: Optional[str] = "BS. Nguyễn Minh Tuấn"
    specialty: Optional[str] = "respiratory"
    appt_date: str = Field(..., description="Ngày hẹn (YYYY-MM-DD)")
    appt_time: str = Field(..., description="Giờ hẹn (HH:MM)")
    reason: Optional[str] = "Khám định kỳ"
    fee: Optional[str] = "150.000 ₫"
    status: Optional[str] = "confirmed"
    notes: Optional[str] = ""


class AppointmentUpdateRequest(BaseModel):
    appt_date: Optional[str] = None
    appt_time: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None


@router.get("/", summary="Danh sách lịch hẹn khám & tái khám")
async def list_appointments(
    date: Optional[str] = Query(None, description="Lọc theo ngày (YYYY-MM-DD) hoặc 'all'"),
    status: Optional[str] = Query(None, description="Lọc theo trạng thái (confirmed/pending/done/cancelled)"),
    specialty: Optional[str] = Query(None, description="Lọc theo chuyên khoa")
):
    """Lấy danh sách lịch hẹn từ CSDL."""
    return get_all_appointments(date=date, status=status, specialty=specialty)


@router.post("/", summary="Đặt lịch hẹn khám mới")
async def add_appointment(req: AppointmentCreateRequest):
    """Tạo lịch hẹn khám mới cho bệnh nhân."""
    created = create_appointment(req.model_dump())
    return {"status": "success", "appointment": created}


@router.put("/{appt_id}", summary="Cập nhật hoặc dời lịch hẹn")
async def edit_appointment(appt_id: str, req: AppointmentUpdateRequest):
    """Cập nhật ngày, giờ, trạng thái hoặc ghi chú của lịch hẹn."""
    update_appointment(appt_id, req.model_dump(exclude_unset=True))
    return {"status": "success", "message": f"Đã cập nhật lịch hẹn {appt_id}"}


@router.delete("/{appt_id}", summary="Hủy lịch hẹn")
async def cancel_appointment(appt_id: str):
    """Hủy lịch hẹn bằng cách đổi trạng thái sang 'cancelled'."""
    update_appointment(appt_id, {"status": "cancelled"})
    return {"status": "success", "message": f"Đã hủy lịch hẹn {appt_id}"}
