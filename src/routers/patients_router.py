from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from src.services.db_manager import (
    get_all_patients,
    get_patient_by_id,
    upsert_patient,
    save_or_update_draft_encounter,
    finalize_encounter
)

router = APIRouter(prefix="/api/v1/patients", tags=["Patients & EMR"])


class PatientCreateOrUpdateRequest(BaseModel):
    id: Optional[str] = None
    code: Optional[str] = None
    name: str = Field(..., description="Họ và tên bệnh nhân")
    gender: str = Field(..., description="Giới tính (Nam/Nữ)")
    dob: Optional[str] = "1980-01-01"
    age: Optional[int] = 40
    phone: Optional[str] = ""
    cccd: Optional[str] = ""
    email: Optional[str] = ""
    blood_type: Optional[str] = "O+"
    blood: Optional[str] = None
    insurance_code: Optional[str] = ""
    bhyt: Optional[str] = None
    job: Optional[str] = ""
    ethnic: Optional[str] = "Kinh"
    country: Optional[str] = "Việt Nam"
    city: Optional[str] = "Hà Nội"
    ward: Optional[str] = ""
    address: Optional[str] = ""
    rel_name: Optional[str] = ""
    relName: Optional[str] = None
    rel_phone: Optional[str] = ""
    relPhone: Optional[str] = None
    rel_relation: Optional[str] = "Vợ/Chồng"
    relRelation: Optional[str] = None
    rel_dob: Optional[str] = ""
    relDob: Optional[str] = None
    rel_gender: Optional[str] = "Nữ"
    relGender: Optional[str] = None
    rel_address: Optional[str] = ""
    relAddress: Optional[str] = None
    allergies: Optional[str] = "Không có"
    allergy: Optional[str] = None
    chronic_diseases: Optional[str] = ""
    vitals: Optional[Dict[str, Any]] = None
    vitals_latest: Optional[Dict[str, Any]] = None
    status: Optional[str] = "waiting"


class ExamRecordRequest(BaseModel):
    doctor: Optional[str] = "BS. Nguyễn Minh Tuấn"
    chief_complaint: Optional[str] = "Đau lâm sàng"
    diagnosis: Optional[str] = "Hoàn tất ca khám y khoa"
    icd10: Optional[str] = "Z00"
    form_data: Optional[Dict[str, Any]] = None
    vitals: Optional[Dict[str, Any]] = None
    medications: Optional[str] = None
    fee: Optional[str] = "150.000 ₫"


@router.get("/", summary="Danh sách bệnh nhân EMR")
async def get_patients_list(
    search: Optional[str] = Query(None, description="Tìm kiếm họ tên, mã BN, SĐT, CCCD"),
    gender: Optional[str] = Query(None, description="Lọc theo giới tính"),
    allergy: Optional[str] = Query(None, description="Lọc dị ứng (allergy / no_allergy)"),
    profile_status: Optional[str] = Query("complete", description="Trạng thái hồ sơ: complete / all / walk_in_pending")
):
    """Lấy danh sách hồ sơ bệnh nhân từ cơ sở dữ liệu SQLite."""
    return get_all_patients(search=search, gender=gender, allergy=allergy, profile_status=profile_status)


@router.post("/", summary="Tạo mới hoặc cập nhật hồ sơ bệnh nhân")
async def create_or_update_patient(req: PatientCreateOrUpdateRequest):
    """Tạo mới hoặc cập nhật hồ sơ bệnh nhân vào CSDL."""
    saved = upsert_patient(req.model_dump(exclude_unset=True))
    return {"status": "success", "patient": saved}


@router.get("/{patient_id}", summary="Chi tiết hồ sơ bệnh nhân")
async def get_patient_profile(patient_id: str):
    """Lấy thông tin chi tiết một bệnh nhân."""
    pat = get_patient_by_id(patient_id)
    if not pat:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy bệnh nhân: {patient_id}")
    return pat


@router.put("/{patient_id}", summary="Cập nhật toàn diện hồ sơ bệnh nhân")
async def update_patient_profile(patient_id: str, req: PatientCreateOrUpdateRequest):
    """Lưu các thay đổi của hồ sơ bệnh nhân từ màn hình quản lý."""
    data = req.model_dump(exclude_unset=True)
    data["id"] = patient_id
    saved = upsert_patient(data)
    return {"status": "success", "patient": saved}


@router.post("/{patient_id}/examinations", summary="Lưu kết quả ca khám & Ký số EMR (Tương thích)")
async def save_patient_examination(patient_id: str, req: ExamRecordRequest):
    """Lưu kết quả ca khám cho bệnh nhân vào CSDL SQLite."""
    import time
    pat = get_patient_by_id(patient_id)
    if not pat:
        # Nếu bệnh nhân chưa có, tạo mới
        upsert_patient({"id": patient_id, "name": "Bệnh Nhân", "gender": "Nam"})

    encounter_id = f"EMR-{patient_id.replace('BN-', '')}-{int(time.time()) % 10000:04d}"
    
    # Tạo và khóa sổ ca khám ngay
    save_or_update_draft_encounter(
        encounter_id=encounter_id,
        patient_id=patient_id,
        form_data=req.form_data or {},
        doctor_name=req.doctor or "BS. Nguyễn Minh Tuấn",
        diagnosis=req.diagnosis or "Hoàn tất ca khám y khoa",
        icd10=req.icd10 or "Z00"
    )

    finalized = finalize_encounter(
        encounter_id=encounter_id,
        doctor_name=req.doctor or "BS. Nguyễn Minh Tuấn",
        diagnosis=req.diagnosis or "Hoàn tất ca khám y khoa",
        icd10=req.icd10 or "Z00",
        form_data=req.form_data or {},
        vitals=req.vitals,
        medications=req.medications,
        fee=req.fee or "150.000 ₫"
    )

    return {
        "status": "success",
        "message": f"Đã lưu kết quả khám & ký số EMR cho bệnh nhân {patient_id} thành công.",
        "encounter_id": encounter_id,
        "encounter": finalized
    }
