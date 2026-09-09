from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1/patients", tags=["Patients & EMR"])

# Mock Patient Database for autonomous operation
PATIENTS_DB = [
    {
        "id": "BN-2026-089",
        "name": "Lê Văn A",
        "dob": "15/08/1978",
        "age": 48,
        "gender": "Nam",
        "phone": "0912.345.678",
        "address": "Số 18 ngõ 86 Trần Thái Tông, Cầu Giấy, Hà Nội",
        "job": "Kỹ sư xây dựng",
        "blood_type": "O+",
        "insurance_code": "DN4010123456789",
        "allergies": "Penicillin, Aspirin",
        "chronic_diseases": "Tăng huyết áp vô căn (1 năm)",
        "vitals": {
            "bp": "120/80 mmHg",
            "hr": "75 bpm",
            "temp": "36.8 °C",
            "spo2": "98 %"
        },
        "encounters_count": 4,
        "last_visit": "10/08/2026",
        "status": "Đang chờ khám"
    },
    {
        "id": "BN-2026-090",
        "name": "Trần Thị Mai",
        "dob": "22/11/1985",
        "age": 41,
        "gender": "Nữ",
        "phone": "0988.112.233",
        "address": "Phường Mỹ Đình 2, Nam Từ Liêm, Hà Nội",
        "job": "Giáo viên",
        "blood_type": "A+",
        "insurance_code": "GD4010987654321",
        "allergies": "Không có",
        "chronic_diseases": "Đau nửa đầu Migraine",
        "vitals": {
            "bp": "115/75 mmHg",
            "hr": "78 bpm",
            "temp": "37.0 °C",
            "spo2": "99 %"
        },
        "encounters_count": 2,
        "last_visit": "02/08/2026",
        "status": "Đang chờ khám"
    },
    {
        "id": "BN-2026-091",
        "name": "Nguyễn Hoàng Nam",
        "dob": "04/05/1992",
        "age": 34,
        "gender": "Nam",
        "phone": "0904.556.778",
        "address": "Quận Hoàn Kiếm, Hà Nội",
        "job": "Nhân viên văn phòng",
        "blood_type": "B+",
        "insurance_code": "DN4010555666777",
        "allergies": "Dị ứng hải sản",
        "chronic_diseases": "Đau thắt lưng thoái hóa",
        "vitals": {
            "bp": "125/85 mmHg",
            "hr": "80 bpm",
            "temp": "36.6 °C",
            "spo2": "98 %"
        },
        "encounters_count": 1,
        "last_visit": "Hôm nay",
        "status": "Đang chờ khám"
    }
]

class ExamRecordRequest(BaseModel):
    doctor: Optional[str] = "BS. Nguyễn Minh Tuấn"
    chief_complaint: Optional[str] = "Đau lâm sàng"
    diagnosis: Optional[str] = "Hoàn tất ca khám y khoa"
    form_data: Optional[Dict[str, Any]] = None

@router.get("/", summary="Danh sách bệnh nhân EMR")
async def get_patients_list():
    return PATIENTS_DB

@router.get("/{patient_id}", summary="Chi tiết hồ sơ bệnh nhân")
async def get_patient_profile(patient_id: str):
    pat = next((p for p in PATIENTS_DB if p["id"] == patient_id), None)
    if not pat:
        raise HTTPException(status_code=404, detail="Không tìm thấy bệnh nhân")
    return pat

@router.post("/{patient_id}/examinations", summary="Lưu kết quả ca khám & Ký số EMR")
async def save_patient_examination(patient_id: str, req: ExamRecordRequest):
    pat = next((p for p in PATIENTS_DB if p["id"] == patient_id), None)
    if not pat:
        # If not found in seed DB, create placeholder entry
        pat = {
            "id": patient_id,
            "name": "Bệnh Nhân",
            "dob": "15/08/1980",
            "age": 46,
            "gender": "Nam",
            "phone": "0912.345.678",
            "address": "Hà Nội",
            "status": "Đã hoàn thành khám"
        }
        PATIENTS_DB.append(pat)
    
    pat["status"] = "Đã hoàn thành khám"
    pat["encounters_count"] = pat.get("encounters_count", 0) + 1
    
    return {
        "status": "success",
        "message": f"Đã lưu kết quả khám & ký số EMR cho bệnh nhân {patient_id} thành công.",
        "patient_id": patient_id,
        "doctor": req.doctor,
        "diagnosis": req.diagnosis
    }
