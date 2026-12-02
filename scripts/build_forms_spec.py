"""
Sinh chuẩn JSON 3 tầng (MediAI Form & Prompt Spec v2) trong `src/forms/`
từ `D:\\Form Generating\\shared-schemas` và `src/form-template/schema_pain_record.json`.

Chạy: python scripts/build_forms_spec.py
"""

import json
import shutil
from pathlib import Path
from typing import Any, Dict, List

AUTO_FILL_ROOT = Path(__file__).resolve().parent.parent
FORM_GEN_ROOT = Path(r"D:\Form Generating")
FG_SCHEMAS_DIR = FORM_GEN_ROOT / "shared-schemas"
FG_REGISTRY_PATH = FG_SCHEMAS_DIR / "registry.json"
PAIN_SCHEMA_PATH = AUTO_FILL_ROOT / "src" / "form-template" / "schema_pain_record.json"

FORMS_DIR = AUTO_FILL_ROOT / "src" / "forms"
CORE_DIR = FORMS_DIR / "core"
BLOCKS_DIR = FORMS_DIR / "blocks"
PAIN_BLOCKS_DIR = BLOCKS_DIR / "pain_record"
TEMPLATES_DIR = FORMS_DIR / "templates"
SAMPLES_DIR = FORMS_DIR / "samples"


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _field(
    ftype: str,
    label_vi: str,
    scope: str = "present",
    infer: bool = False,
    hint: str = "",
    fmt: str = "",
    enum_values: List[Any] | None = None,
    value_range: List[int] | None = None,
    synonyms: List[str] | None = None,
) -> Dict[str, Any]:
    obj: Dict[str, Any] = {
        "type": ftype,
        "label_vi": label_vi,
        "temporal_scope": scope,
        "allow_inference": infer,
    }
    if fmt:
        obj["format"] = fmt
    if enum_values is not None:
        obj["enum_values"] = enum_values
    if value_range is not None:
        obj["range"] = value_range
    if hint:
        obj["extraction_hint"] = hint
    if synonyms:
        obj["synonyms"] = synonyms
    return obj


def build_field_catalog() -> Dict[str, Any]:
    """Tạo từ điển trường nguyên tử chuẩn dùng chung giữa tất cả các form."""
    fields: Dict[str, Dict[str, Any]] = {
        # ── 1. HEADER & CƠ SỞ Y TẾ ──
        "header.so_y_te": _field("text", "Sở Y tế", "admin", False, "Tên Sở Y tế chủ quản (chỉ điền nếu có nêu)."),
        "header.benh_vien": _field("text", "Bệnh viện", "admin", False, "Tên bệnh viện khám/điều trị."),
        "header.khoa": _field("text", "Khoa / Trung tâm", "admin", False, "Tên khoa hoặc phòng khám tiếp nhận."),
        "header.buong": _field("text", "Buồng bệnh", "admin", False),
        "header.giuong": _field("text", "Giường bệnh", "admin", False),
        "header.ma_luu_tru": _field("text", "Số lưu trữ", "admin", False),
        "header.ma_yt": _field("text", "Mã y tế (Mã YT)", "admin", False),
        "header.ma_nguoi_benh": _field("text", "Mã người bệnh (PID)", "admin", False, "Chỉ điền khi hội thoại nêu rõ mã BN; không tự bịa."),
        "header.so_vao_vien": _field("text", "Số vào viện", "admin", False),
        "header.so_ngoai_tru": _field("text", "Số ngoại trú", "admin", False),
        "header.ngay_kham_dau": _field("date", "Ngày khám đầu tiên", "admin", True, "Quy đổi theo NGÀY HÔM NAY nếu nói tương đối.", "DD/MM/YYYY"),

        # ── 2. HÀNH CHÍNH BỆNH NHÂN (Tái sử dụng chéo giữa TT32 & Bệnh án Đau) ──
        "patient.full_name": _field("text", "Họ và tên người bệnh", "admin", False, "Chỉ điền khi hội thoại nhắc rõ họ tên thật; viết hoa đầy đủ.", "IN HOA tiếng Việt"),
        "patient.dob": _field("date", "Ngày sinh", "admin", True, "Quy đổi ngày nói bằng lời sang DD/MM/YYYY; chỉ biết năm thì ghi năm.", "DD/MM/YYYY"),
        "patient.age": _field("number", "Tuổi", "admin", True, "Có thể tính từ năm sinh theo NGÀY HÔM NAY."),
        "patient.don_vi_tuoi": _field("text", "Đơn vị tuổi (tháng/ngày với trẻ nhỏ)", "admin", True),
        "patient.gender_code": _field("enum", "Giới tính (1: Nam, 2: Nữ)", "admin", True, "Suy luận từ cách xưng hô, tên đệm, lời kể.", enum_values=[1, 2]),
        "patient.gender_text": _field("enum", "Giới tính", "admin", True, "Suy luận từ cách xưng hô, tên đệm, lời kể.", enum_values=["Nam", "Nữ", "Khác"]),
        "patient.occupation": _field("text", "Nghề nghiệp", "admin", True),
        "patient.occupation_code": _field("text", "Mã nghề nghiệp", "admin", False),
        "patient.ethnic": _field("text", "Dân tộc", "admin", False),
        "patient.ethnic_code": _field("text", "Mã dân tộc", "admin", False),
        "patient.foreign_country": _field("text", "Ngoại kiều / Quốc gia", "admin", False),
        "patient.foreign_code": _field("text", "Mã ngoại kiều", "admin", False),
        "patient.nationality": _field("text", "Quốc tịch", "admin", False),
        "patient.address_full": _field("text", "Địa chỉ đầy đủ", "admin", False, "Chỉ điền khi có nêu trong hội thoại."),
        "patient.addr_so_nha": _field("text", "Số nhà / Đường", "admin", False),
        "patient.addr_thon_pho": _field("text", "Thôn / Phố", "admin", False),
        "patient.addr_xa_phuong": _field("text", "Xã / Phường", "admin", False),
        "patient.addr_huyen_quan": _field("text", "Quận / Huyện / Thị xã", "admin", False),
        "patient.addr_ma_huyen": _field("text", "Mã Huyện/Quận", "admin", False),
        "patient.addr_tinh_tp": _field("text", "Tỉnh / Thành phố", "admin", False),
        "patient.addr_ma_tinh": _field("text", "Mã Tỉnh/TP", "admin", False),
        "patient.workplace": _field("text", "Nơi làm việc", "admin", False),
        "patient.doi_tuong": _field("enum", "Đối tượng (1:BHYT, 2:Thu phí, 3:Miễn, 4:Khác)", "admin", True, enum_values=[1, 2, 3, 4]),
        "patient.bhyt_expiry": _field("date", "BHYT giá trị đến ngày", "admin", False, fmt="DD/MM/YYYY"),
        "patient.bhyt_number": _field("text", "Số thẻ BHYT", "admin", False),
        "patient.cccd": _field("text", "Số CCCD/CMND", "admin", False),
        "patient.email": _field("text", "Email", "admin", False),
        "patient.phone_home": _field("text", "Điện thoại nhà", "admin", False),
        "patient.phone_work": _field("text", "Điện thoại cơ quan", "admin", False),
        "patient.phone_mobile": _field("text", "Số điện thoại di động", "admin", False, "Giữ nguyên định dạng gốc."),
        "patient.relative_info": _field("text", "Họ tên, địa chỉ người nhà khi cần báo tin", "admin", False),
        "patient.relative_phone": _field("text", "Điện thoại người nhà", "admin", False),
        "patient.marital_status": _field("text", "Tình trạng hôn nhân", "admin", True),
        "patient.num_kids": _field("text", "Số con", "admin", True),
        "patient.is_working": _field("text", "Hiện còn đang làm việc không", "admin", True),
        "patient.stop_working_due_to_pain": _field("text", "Phải nghỉ việc do đau/bệnh", "present", True),
        "patient.physical_disability": _field("text", "Khuyết tật thể chất", "past", False, "Chỉ điền khi có nhắc; không tự điền phủ định mặc định."),

        # Hành chính Nhi (Bố / Mẹ)
        "patient.father_name": _field("text", "Họ tên Bố", "admin", False),
        "patient.father_occupation": _field("text", "Nghề nghiệp Bố", "admin", False),
        "patient.father_edu": _field("text", "Trình độ văn hóa Bố", "admin", False),
        "patient.mother_name": _field("text", "Họ tên Mẹ", "admin", False),
        "patient.mother_occupation": _field("text", "Nghề nghiệp Mẹ", "admin", False),
        "patient.mother_edu": _field("text", "Trình độ văn hóa Mẹ", "admin", False),

        # Hành chính Ngoại trú bổ sung
        "outpatient.visit_hour": _field("text", "Giờ đến khám", "admin", False),
        "outpatient.visit_minute": _field("text", "Phút đến khám", "admin", False),
        "outpatient.visit_date": _field("date", "Ngày đến khám", "admin", True, fmt="DD/MM/YYYY"),
        "outpatient.referral_source": _field("enum", "Nơi giới thiệu (1:Cơ quan y tế, 2:Tự đến, 3:Khác)", "admin", True, enum_values=[1, 2, 3]),
        "outpatient.referral_diagnosis": _field("text", "Chẩn đoán của nơi giới thiệu", "past", False),

        # ── 3. QUẢN LÝ NGƯỜI BỆNH (NỘI TRÚ TT32) ──
        "mgmt.admit_hour": _field("text", "Giờ vào viện", "admin", False),
        "mgmt.admit_minute": _field("text", "Phút vào viện", "admin", False),
        "mgmt.admit_date": _field("date", "Ngày vào viện", "admin", True, fmt="DD/MM/YYYY"),
        "mgmt.direct_admit_type": _field("enum", "Trực tiếp vào (1:Cấp cứu, 2:KKB, 3:Khoa ĐTr)", "admin", True, enum_values=[1, 2, 3]),
        "mgmt.referral_type": _field("enum", "Nơi giới thiệu (1:CQ y tế, 2:Tự đến, 3:Khác)", "admin", True, enum_values=[1, 2, 3]),
        "mgmt.admit_count": _field("text", "Vào viện do bệnh này lần thứ", "past", True),
        "mgmt.dept_name": _field("text", "Tên khoa nhập viện", "admin", False),
        "mgmt.dept_hour": _field("text", "Giờ vào khoa", "admin", False),
        "mgmt.dept_minute": _field("text", "Phút vào khoa", "admin", False),
        "mgmt.dept_date": _field("date", "Ngày vào khoa", "admin", True, fmt="DD/MM/YYYY"),
        "mgmt.dept_days": _field("text", "Số ngày điều trị tại khoa", "present", False),
        "mgmt.transfer_hospital_type": _field("enum", "Chuyển viện (1:Tuyến trên, 2:Tuyến dưới, 3:CK)", "plan", False, enum_values=[1, 2, 3]),
        "mgmt.transfer_hospital_name": _field("text", "Chuyển đến cơ sở y tế", "plan", False),
        "mgmt.discharge_hour": _field("text", "Giờ ra viện", "plan", False),
        "mgmt.discharge_minute": _field("text", "Phút ra viện", "plan", False),
        "mgmt.discharge_date": _field("date", "Ngày ra viện", "plan", False, fmt="DD/MM/YYYY"),
        "mgmt.discharge_type": _field("enum", "Hình thức ra viện (1:Ra viện, 2:Xin về, 3:Bỏ về, 4:Đưa về)", "plan", False, enum_values=[1, 2, 3, 4]),
        "mgmt.total_days": _field("text", "Tổng số ngày điều trị", "present", False),

        # ── 4. CHẨN ĐOÁN HÀNH CHÍNH & PHẪU THUẬT (MỤC III & IV TT32) ──
        "diag.referral_text": _field("text", "Chẩn đoán nơi chuyển đến", "past", False),
        "diag.referral_icd": _field("text", "Mã ICD nơi chuyển đến", "past", False),
        "diag.kkb_text": _field("text", "Chẩn đoán KKB / Cấp cứu", "present", False),
        "diag.kkb_icd": _field("text", "Mã ICD KKB / Cấp cứu", "present", False),
        "diag.admit_dept_text": _field("text", "Chẩn đoán khi vào khoa điều trị", "present", False),
        "diag.admit_dept_icd": _field("text", "Mã ICD khi vào khoa điều trị", "present", False),
        "diag.has_procedure": _field("checkbox", "Có làm thủ thuật", "present", False),
        "diag.has_surgery": _field("checkbox", "Có phẫu thuật", "present", False),
        "diag.discharge_main": _field("text", "Chẩn đoán ra viện - Bệnh chính", "present", False),
        "diag.discharge_main_icd": _field("text", "Mã ICD Bệnh chính ra viện", "present", False),
        "diag.discharge_comorbid": _field("text", "Chẩn đoán ra viện - Bệnh kèm theo", "present", False),
        "diag.discharge_comorbid_icd": _field("text", "Mã ICD Bệnh kèm theo ra viện", "present", False),
        "diag.has_complication_tai_bien": _field("checkbox", "Có tai biến", "present", False),
        "diag.has_complication_bien_chung": _field("checkbox", "Có biến chứng", "present", False),

        # Phẫu thuật (hệ Ngoại)
        "diag.pre_op": _field("text", "Chẩn đoán trước phẫu thuật", "present", False),
        "diag.pre_op_icd": _field("text", "Mã ICD trước phẫu thuật", "present", False),
        "diag.post_op": _field("text", "Chẩn đoán sau phẫu thuật", "present", False),
        "diag.post_op_icd": _field("text", "Mã ICD sau phẫu thuật", "present", False),
        "diag.surgery_cause": _field("text", "Nguyên nhân tai biến/phẫu thuật", "present", False),
        "diag.surgery_cause_icd": _field("text", "Mã nguyên nhân", "present", False),
        "diag.surgery_count": _field("text", "Tổng số lần phẫu thuật", "past", False),
        "diag.days_post_op": _field("text", "Tổng số ngày điều trị sau phẫu thuật", "present", False),

        # YHCT song song (mục III)
        "diag.referral_yhct_text": _field("text", "Chẩn đoán YHCT nơi chuyển đến", "past", False),
        "diag.referral_yhct_icd": _field("text", "Mã YHCT nơi chuyển đến", "past", False),
        "diag.kkb_yhct_text": _field("text", "Chẩn đoán YHCT KKB/Cấp cứu", "present", False),
        "diag.kkb_yhct_icd": _field("text", "Mã YHCT KKB/Cấp cứu", "present", False),
        "diag.admit_yhct_text": _field("text", "Chẩn đoán YHCT vào khoa", "present", False),
        "diag.admit_yhct_icd": _field("text", "Mã YHCT vào khoa", "present", False),
        "diag.admit_comorbid": _field("text", "Bệnh kèm theo khi vào khoa (YHHĐ)", "present", False),
        "diag.admit_comorbid_icd": _field("text", "Mã bệnh kèm theo (YHHĐ)", "present", False),
        "diag.admit_comorbid_yhct": _field("text", "Bệnh kèm theo khi vào khoa (YHCT)", "present", False),
        "diag.admit_comorbid_yhct_icd": _field("text", "Mã bệnh kèm theo (YHCT)", "present", False),
        "diag.discharge_main_yhct": _field("text", "Chẩn đoán ra viện - Bệnh chính YHCT", "present", False),
        "diag.discharge_main_yhct_icd": _field("text", "Mã bệnh chính YHCT", "present", False),
        "diag.discharge_comorbid_yhct": _field("text", "Chẩn đoán ra viện - Bệnh kèm theo YHCT", "present", False),
        "diag.discharge_comorbid_yhct_icd": _field("text", "Mã bệnh kèm theo YHCT", "present", False),

        # Tình trạng ra viện
        "discharge.outcome": _field("enum", "Kết quả điều trị (1:Khỏi, 2:Đỡ/giảm, 3:Không đổi, 4:Nặng hơn, 5:Tử vong)", "present", False, enum_values=[1, 2, 3, 4, 5]),
        "discharge.pathology": _field("enum", "Giải phẫu bệnh (1:Lành tính, 2:Nghi ngờ, 3:Ác tính)", "present", False, enum_values=[1, 2, 3]),
        "discharge.death_hour": _field("text", "Giờ tử vong", "present", False),
        "discharge.death_minute": _field("text", "Phút tử vong", "present", False),
        "discharge.death_date": _field("date", "Ngày tử vong", "present", False, fmt="DD/MM/YYYY"),
        "discharge.death_cause": _field("text", "Nguyên nhân chính tử vong", "present", False),
        "discharge.death_cause_icd": _field("text", "Mã ICD nguyên nhân tử vong", "present", False),
        "discharge.autopsy": _field("checkbox", "Khám nghiệm tử thi", "present", False),
        "discharge.autopsy_diag": _field("text", "Chẩn đoán giải phẫu tử thi", "present", False),
        "discharge.autopsy_icd": _field("text", "Mã ICD giải phẫu tử thi", "present", False),
        "discharge.director_name": _field("text", "Giám đốc bệnh viện", "admin", False),
        "discharge.dept_head_name": _field("text", "Trưởng khoa", "admin", False),
        "discharge.sign_day": _field("text", "Ngày ký", "admin", False),
        "discharge.sign_month": _field("text", "Tháng ký", "admin", False),
        "discharge.sign_year": _field("text", "Năm ký", "admin", False),

        # ── 5. LÂM SÀNG CỐT LÕI (BỆNH SỬ, TIỀN SỬ, DỊ ỨNG, THUỐC, KẾ HOẠCH) ──
        "clinical.chief_complaint": _field("text", "Lý do vào viện / Lý do đến khám", "present", True, "Tóm tắt triệu chứng chính khiến người bệnh đến khám hôm nay."),
        "clinical.disease_day": _field("text", "Vào ngày thứ mấy của bệnh", "present", True),
        "clinical.illness_history": _field("text", "Quá trình bệnh lý (khởi phát, diễn biến, đã điều trị)", "past", True, "Ghi theo trình tự thời gian từ lúc khởi phát đến hiện tại."),
        "clinical.personal_history": _field("text", "Tiền sử bản thân (bệnh nền, phẫu thuật, thói quen, dị ứng)", "past", True),
        "clinical.family_history": _field("text", "Tiền sử gia đình", "past", True, "Chỉ ghi khi hội thoại nhắc bệnh lý gia đình."),
        "clinical.allergies": _field("text", "Tiền sử dị ứng (thuốc, thức ăn, hóa chất)", "past", False, "Ghi rõ dị nguyên nếu có; chỉ ghi 'Không' nếu BN phủ nhận rõ ràng.", synonyms=["dị ứng", "mẫn cảm", "phản ứng thuốc"]),
        "clinical.chronic_diseases": _field("text", "Bệnh mạn tính hiện có", "present", True, "Bao gồm bệnh nền như THA, ĐTĐ và hội chứng đau/bệnh kéo dài nhiều năm."),
        "clinical.current_treated_diseases": _field("text", "Bệnh lý đang được điều trị", "present", True),
        "clinical.past_surgical_interventions": _field("text", "Phẫu thuật / Thủ thuật đã làm trong quá khứ", "past", False, "Ghi MỌI cuộc mổ cũ kèm năm/bệnh viện nếu có."),
        "clinical.surgical_complications": _field("text", "Biến chứng / diễn biến bất thường sau mổ cũ", "past", False),
        "clinical.non_childhood_diseases": _field("text", "Bệnh từng mắc nay đã khỏi", "past", False),
        "clinical.current_medications": _field("text", "Thuốc đang dùng & liều lượng", "present", False, "Chỉ ghi thuốc ĐANG dùng hiện tại; nếu đã ngừng ghi rõ 'Hiện không dùng thuốc'.", synonyms=["thuốc đang uống", "đang dùng", "đơn thuốc"]),
        "clinical.seen_doctor_before": _field("text", "Đã từng đi khám bác sĩ trước đây chưa ('Có'/'Chưa')", "past", True, "Nếu kể bất kỳ lần khám/chữa cũ nào thì ghi 'Có'."),
        "clinical.doctor_name_specialty": _field("text", "Tên / chuyên khoa bác sĩ & bệnh viện đã khám trước đây", "past", False),
        "clinical.benefited_treatments": _field("text", "Các phương pháp đã giúp giảm triệu chứng / có hiệu quả", "past", False),
        "clinical.explorations_and_results": _field("text", "Kết quả chụp chiếu / XN / chẩn đoán của nơi khác trước đây", "past", False),

        # Bảng đặc điểm liên quan bệnh (TT32 - 19 mẫu)
        "related.allergy_checked": _field("checkbox", "Đặc điểm liên quan: Dị ứng", "past", False),
        "related.allergy_duration": _field("text", "Thời gian / chi tiết Dị ứng (tháng)", "past", False),
        "related.drugs_checked": _field("checkbox", "Đặc điểm liên quan: Ma túy", "past", False),
        "related.drugs_duration": _field("text", "Thời gian dùng Ma túy (tháng)", "past", False),
        "related.alcohol_checked": _field("checkbox", "Đặc điểm liên quan: Rượu bia", "past", False),
        "related.alcohol_duration": _field("text", "Thời gian dùng Rượu bia (tháng)", "past", False),
        "related.tobacco_checked": _field("checkbox", "Đặc điểm liên quan: Thuốc lá", "past", False),
        "related.tobacco_duration": _field("text", "Thời gian hút Thuốc lá (tháng/năm)", "past", False),
        "related.pipe_tobacco_checked": _field("checkbox", "Đặc điểm liên quan: Thuốc lào", "past", False),
        "related.pipe_tobacco_duration": _field("text", "Thời gian hút Thuốc lào", "past", False),
        "related.other_checked": _field("checkbox", "Đặc điểm liên quan: Khác", "past", False),
        "related.other_duration": _field("text", "Chi tiết đặc điểm liên quan khác", "past", False),

        # Sinh hiệu
        "vitals.pulse": _field("text", "Mạch (lần/phút)", "present", False, "Chỉ điền khi có con số đo thực tế.", synonyms=["mạch", "nhịp tim"]),
        "vitals.temperature": _field("text", "Nhiệt độ (°C)", "present", False, synonyms=["nhiệt độ", "sốt", "thân nhiệt"]),
        "vitals.bp": _field("text", "Huyết áp (mmHg)", "present", False, fmt="SYS/DIA (VD: 120/80)", synonyms=["huyết áp", "HA"]),
        "vitals.respiratory_rate": _field("text", "Nhịp thở (lần/phút)", "present", False, synonyms=["nhịp thở"]),
        "vitals.weight": _field("text", "Cân nặng (kg)", "present", False, synonyms=["cân nặng", "nặng"]),
        "vitals.height": _field("text", "Chiều cao (cm)", "present", False, synonyms=["chiều cao", "cao"]),
        "vitals.bmi": _field("text", "Chỉ số BMI", "present", True, "Có thể tính từ cân nặng (kg) và chiều cao (cm) nếu đủ cả hai."),

        # Khám toàn thân & Cơ quan (TT32)
        "exam.general": _field("text", "Khám toàn thân (tri giác, da niêm, phù, hạch, tuyến giáp)", "present", False),
        "exam.surgical_local": _field("text", "Khám bệnh ngoại khoa / Khám chuyên khoa tại chỗ", "present", False),
        "exam.organ_cardio": _field("text", "Khám Tuần hoàn", "present", False),
        "exam.organ_resp": _field("text", "Khám Hô hấp", "present", False),
        "exam.organ_gi": _field("text", "Khám Tiêu hóa", "present", False),
        "exam.organ_uro": _field("text", "Khám Thận - Tiết niệu - Sinh dục", "present", False),
        "exam.organ_neuro": _field("text", "Khám Thần kinh", "present", False),
        "exam.organ_msk": _field("text", "Khám Cơ - Xương - Khớp", "present", False),
        "exam.organ_ent": _field("text", "Khám Tai - Mũi - Họng", "present", False),
        "exam.organ_dental": _field("text", "Khám Răng - Hàm - Mặt", "present", False),
        "exam.organ_eye": _field("text", "Khám Mắt", "present", False),
        "exam.organ_endo": _field("text", "Khám Nội tiết, dinh dưỡng và các bệnh lý khác", "present", False),
        "exam.organ_ent_dental_eye_endo_pediatric": _field("text", "Khám TMH - RHM - Mắt - Dinh dưỡng (Nhi)", "present", False),
        "exam.paraclinical_needed": _field("text", "Các xét nghiệm cận lâm sàng cần làm", "plan", False),
        "exam.record_summary": _field("text", "Tóm tắt bệnh án", "present", True, "Tóm tắt 2-4 câu lâm sàng nếu đủ dữ liệu."),

        # Chẩn đoán khoa, Tiên lượng, Hướng điều trị
        "dept_diag.main": _field("text", "Chẩn đoán khi vào khoa - Bệnh chính", "present", False),
        "dept_diag.comorbid": _field("text", "Chẩn đoán khi vào khoa - Bệnh kèm theo", "present", False),
        "dept_diag.differential": _field("text", "Chẩn đoán phân biệt", "present", False),
        "clinical.prognosis": _field("text", "Tiên lượng", "present", False),
        "clinical.treatment_plan": _field("text", "Hướng điều trị / Kế hoạch xử trí tiếp theo", "plan", False, "Bao gồm thuốc, thủ thuật dự kiến, vật lý trị liệu, hẹn tái khám."),
        "clinical.doctor_name": _field("text", "Bác sĩ khám / điều trị", "admin", False, "Chỉ điền nếu nêu tên bác sĩ."),
        "clinical.exam_day": _field("text", "Ngày làm bệnh án", "admin", True),
        "clinical.exam_month": _field("text", "Tháng làm bệnh án", "admin", True),
        "clinical.exam_year": _field("text", "Năm làm bệnh án", "admin", True),

        # Ngoại trú (15, 16, 17, 29)
        "outpatient.exam_parts": _field("text", "Khám bệnh các bộ phận", "present", False),
        "outpatient.paraclinical_summary": _field("text", "Tóm tắt kết quả cận lâm sàng", "present", False),
        "outpatient.initial_diagnosis": _field("text", "Chẩn đoán ban đầu", "present", False),
        "outpatient.treatment_given": _field("text", "Đã xử lý (thuốc, chăm sóc)", "present", False),
        "outpatient.discharge_diagnosis": _field("text", "Chẩn đoán khi ra viện", "present", False),
        "outpatient.discharge_diagnosis_icd": _field("text", "Mã chẩn đoán ra viện", "present", False),
        "outpatient.treat_from": _field("date", "Điều trị ngoại trú từ ngày", "present", True, fmt="DD/MM/YYYY"),
        "outpatient.treat_to": _field("date", "Điều trị ngoại trú đến ngày", "plan", True, fmt="DD/MM/YYYY"),
        "outpatient.sum_diag_main": _field("text", "Tổng kết - Bệnh chính", "present", False),
        "outpatient.sum_diag_main_icd": _field("text", "Tổng kết - Mã ICD Bệnh chính", "present", False),
        "outpatient.sum_diag_comorbid": _field("text", "Tổng kết - Bệnh kèm theo", "present", False),
        "outpatient.sum_diag_comorbid_icd": _field("text", "Tổng kết - Mã ICD Bệnh kèm theo", "present", False),

        # Nhi khoa sinh trưởng (02, 06, 28)
        "ped.child_order": _field("text", "Con thứ mấy", "past", False),
        "ped.para": _field("text", "PARA của mẹ", "past", False),
        "ped.birth_status": _field("enum", "Tình trạng khi sinh (1:Đẻ thường, 2:Forceps, 3:Giác hút, 4:Đẻ chỉ huy, 5:Mổ đẻ, 6:Đẻ khác)", "past", False, enum_values=[1, 2, 3, 4, 5, 6]),
        "ped.birth_weight": _field("text", "Cân nặng lúc sinh (kg)", "past", False),
        "ped.congenital_defect": _field("checkbox", "Có dị tật bẩm sinh", "past", False),
        "ped.congenital_defect_detail": _field("text", "Cụ thể tật bẩm sinh", "past", False),
        "ped.motor_dev": _field("text", "Phát triển về vận động", "past", False),
        "ped.mental_dev": _field("text", "Phát triển về tinh thần", "past", False),
        "ped.other_history": _field("text", "Các bệnh lý khác (quá trình sinh trưởng)", "past", False),
        "ped.feeding_type": _field("enum", "Nuôi dưỡng (1:Sữa mẹ, 2:Nuôi nhân tạo, 3:Hỗn hợp)", "past", False, enum_values=[1, 2, 3]),
        "ped.weaning_month": _field("text", "Cai sữa tháng thứ", "past", False),
        "ped.care_type": _field("enum", "Chăm sóc (1:Tại nhà, 2:Tại nhà trẻ)", "past", False, enum_values=[1, 2]),
        "ped.other_vaccines": _field("text", "Tiêm chủng các mũi khác", "past", False),
        "ped.height_cm": _field("text", "Chiều cao trẻ (cm)", "present", False),
        "ped.chest_circ": _field("text", "Vòng ngực (cm)", "present", False),
        "ped.head_circ": _field("text", "Vòng đầu (cm)", "present", False),

        # YHCT (18, 19, 20)
        "yhct.vong_chan": _field("text", "Vọng chẩn (hình thái, sắc mặt, chất lưỡi, rêu lưỡi)", "present", False),
        "yhct.van_chan": _field("text", "Văn chẩn (tiếng nói, hơi thở, mùi)", "present", False),
        "yhct.van_chan_hoi": _field("text", "Vấn chẩn (hỏi hàn nhiệt, mồ hôi, ăn uống, đại tiểu tiện)", "present", False),
        "yhct.thiet_chan": _field("text", "Thiết chẩn (xúc chẩn, mạch chẩn)", "present", False),
        "yhct.tom_tat_tu_chan": _field("text", "Tóm tắt Tứ chẩn", "present", True),
        "yhct.bien_chung": _field("text", "Biện chứng luận trị", "present", False),
        "yhct.bat_cuong": _field("text", "Chẩn đoán YHCT - Bát cương", "present", False),
        "yhct.benh_danh": _field("text", "Chẩn đoán YHCT - Bệnh danh", "present", False),
        "yhct.tang_phu": _field("text", "Chẩn đoán YHCT - Tạng phủ", "present", False),
        "yhct.kinh_mach": _field("text", "Chẩn đoán YHCT - Kinh mạch", "present", False),
        "yhct.dinh_vi_benh": _field("text", "Chẩn đoán YHCT - Định vị bệnh", "present", False),
        "yhct.nguyen_nhan": _field("text", "Chẩn đoán YHCT - Nguyên nhân", "present", False),
        "yhct.phap_dieu_tri": _field("text", "Pháp điều trị YHCT", "plan", False),
        "yhct.phuong_duoc": _field("text", "Phương dược (bài thuốc cổ phương / gia giảm)", "plan", False),
        "yhct.khong_dung_thuoc": _field("text", "Điều trị không dùng thuốc (châm cứu, xoa bóp, bấm huyệt...)", "plan", False),

        # Tổng kết bệnh án (Trang cuối TT32)
        "summary.clinical_course": _field("text", "Tổng kết: Quá trình bệnh lý và diễn biến lâm sàng", "past", True),
        "summary.lab_results": _field("text", "Tổng kết: Tóm tắt kết quả XN cận lâm sàng", "present", False),
        "summary.treatment_methods": _field("text", "Tổng kết: Phương pháp điều trị đã áp dụng", "past", False),
        "summary.discharge_status": _field("text", "Tổng kết: Tình trạng người bệnh ra viện", "present", False),
        "summary.next_plan": _field("text", "Tổng kết: Hướng điều trị và các chế độ tiếp theo", "plan", False),
        "summary.xray_count": _field("text", "Số tờ phim X-quang", "present", False),
        "summary.ct_count": _field("text", "Số tờ phim CT Scanner", "present", False),
        "summary.ultrasound_count": _field("text", "Số tờ Siêu âm", "present", False),
        "summary.lab_count": _field("text", "Số tờ Xét nghiệm", "present", False),
        "summary.other_doc_type": _field("text", "Hồ sơ khác (tên loại)", "present", False),
        "summary.other_doc_count": _field("text", "Số tờ hồ sơ khác", "present", False),
        "summary.total_docs": _field("text", "Tổng số tờ toàn bộ hồ sơ", "present", False),
        "summary.deliverer_name": _field("text", "Người giao hồ sơ", "admin", False),
        "summary.receiver_name": _field("text", "Người nhận hồ sơ", "admin", False),
        "summary.treating_doctor": _field("text", "Bác sĩ điều trị", "admin", False),
        "summary.day": _field("text", "Ngày tổng kết", "admin", True),
        "summary.month": _field("text", "Tháng tổng kết", "admin", True),
        "summary.year": _field("text", "Năm tổng kết", "admin", True),

        # ── 6. TRƯỜNG CHUYÊN BIỆT BỆNH ÁN ĐAU 19 TRANG (30_benh_an_dau) ──
        "pain.nurse_name": _field("text", "Điều dưỡng tiếp nhận", "admin", False),
        "pain.main_syndrome": _field("text", "Hội chứng đau chính / Lý do khám chính", "present", True, "Ưu tiên tên hội chứng bác sĩ kết luận; nếu chưa có thì tóm tắt triệu chứng chính."),
        "pain.patient_causes": _field("text", "Nguyên nhân đau theo lời kể của bệnh nhân", "past", False),
        "pain.under_anticoagulants": _field("text", "Đang dùng thuốc chống đông máu không", "present", False),
        "pain.anticoagulant_name": _field("text", "Tên thuốc chống đông", "present", False),
        "pain.anticoagulant_dosage": _field("text", "Liều thuốc chống đông", "present", False),
        "pain.anticoagulant_reason": _field("text", "Lý do dùng thuốc chống đông", "present", False),
        "pain.under_antiplatelet": _field("text", "Đang dùng thuốc chống kết tập tiểu cầu không", "present", False),
        "pain.antiplatelet_name": _field("text", "Tên thuốc chống kết tập tiểu cầu", "present", False),
        "pain.antiplatelet_dosage": _field("text", "Liều thuốc chống kết tập tiểu cầu", "present", False),
        "pain.antiplatelet_reason": _field("text", "Lý do dùng thuốc chống kết tập tiểu cầu", "present", False),
        "pain.start_date": _field("text", "Thời điểm khởi phát cơn đau", "past", True),
        "pain.aggravation_date": _field("text", "Thời điểm / sự kiện làm đau tăng nặng", "past", True),
        "pain.primary_location": _field("text", "Vị trí đau chính", "present", False),
        "pain.extension": _field("text", "Vị trí đau lan tỏa", "present", True),
        "pain.evolution": _field("text", "Diễn biến cơn đau từ lúc khởi phát đến nay", "past", True),
        "pain.provocated_cause": _field("text", "Yếu tố kích thích / làm tăng đau", "present", True),
        "pain.spontaneous_daytime": _field("text", "Thời điểm xuất hiện đau trong ngày", "present", True),
        "pain.type_of_activity": _field("text", "Ảnh hưởng của hoạt động tới cơn đau", "present", True),
        "pain.vas_current": _field("vas", "Điểm đau VAS hiện tại (0-10)", "present", False, "CHỈ điền khi hội thoại nêu con số; không tự chấm.", value_range=[0, 10]),
        "pain.vas_max": _field("vas", "Điểm đau VAS mạnh nhất 4 tuần qua (0-10)", "past", False, value_range=[0, 10]),
        "pain.vas_min": _field("vas", "Điểm đau VAS trung bình 4 tuần qua (0-10)", "past", False, value_range=[0, 10]),
        "pain.clinical_synthesis": _field("text", "Tổng hợp quan sát lâm sàng (Trang 15)", "present", True, "Tóm tắt 2-4 câu lâm sàng súc tích khi đủ dữ liệu."),
        "pain.topographic_diagnostic": _field("text", "Chẩn đoán định khu tổn thương", "present", False),
        "pain.diagnostic_etiology": _field("text", "Chẩn đoán căn nguyên của bác sĩ hôm nay", "present", False, "Không đưa chẩn đoán cũ đã bị bác bỏ vào đây."),
        "pain.target_pain_location": _field("text", "Vị trí đau mục tiêu cần điều trị", "present", False),
        "pain.etiological_factors": _field("text", "Tổng hợp yếu tố căn nguyên", "present", False),
    }
    return {
        "$schema": "MediAIFieldCatalog/v2",
        "version": "2.0.0",
        "fields": fields,
    }


def _block(block_id: str, title_vi: str, fields: List[Dict[str, Any]], rules: List[str] | None = None, mapping_hints: List[str] | None = None) -> Dict[str, Any]:
    obj: Dict[str, Any] = {
        "$schema": "MediAIFormBlock/v2",
        "block_id": block_id,
        "title_vi": title_vi,
        "fields": fields,
    }
    if rules:
        obj["block_rules"] = rules
    if mapping_hints:
        obj["mapping_hints"] = mapping_hints
    return obj


def _ref(ref: str, target_key: str, page: int, priority: int = 2, section: str = "") -> Dict[str, Any]:
    item: Dict[str, Any] = {"ref": ref, "target_key": target_key, "page": page, "priority": priority}
    if section:
        item["section"] = section
    return item


def _inline(field_id: str, ftype: str, label_vi: str, page: int, priority: int = 3, section: str = "", scope: str = "present", infer: bool = False, hint: str = "", value_range: List[int] | None = None) -> Dict[str, Any]:
    item: Dict[str, Any] = {
        "field_id": field_id,
        "type": ftype,
        "label_vi": label_vi,
        "page": page,
        "priority": priority,
        "temporal_scope": scope,
        "allow_inference": infer,
    }
    if section:
        item["section"] = section
    if hint:
        item["extraction_hint"] = hint
    if value_range is not None:
        item["range"] = value_range
    return item


def build_all_blocks() -> Dict[str, Dict[str, Any]]:
    blocks: Dict[str, Dict[str, Any]] = {}

    # ── Khối dùng chung Bộ Y tế (01..29) ──
    blocks["header_standard"] = _block("header_standard", "Tiêu đề bệnh án nội trú", [
        _ref("header.so_y_te", "header.soYTe", 1, 3, "header"),
        _ref("header.benh_vien", "header.benhVien", 1, 3, "header"),
        _ref("header.khoa", "header.khoa", 1, 2, "header"),
        _ref("header.buong", "header.buong", 1, 3, "header"),
        _ref("header.giuong", "header.giuong", 1, 3, "header"),
        _ref("header.ma_luu_tru", "header.soLuuTru", 1, 3, "header"),
        _ref("header.ma_yt", "header.maYT", 1, 3, "header"),
    ])
    blocks["header_outpatient"] = _block("header_outpatient", "Tiêu đề bệnh án ngoại trú", [
        _ref("header.so_y_te", "header.soYTe", 1, 3, "header"),
        _ref("header.benh_vien", "header.benhVien", 1, 3, "header"),
        _ref("header.khoa", "header.khoa", 1, 2, "header"),
        _ref("header.ma_luu_tru", "header.soLuuTru", 1, 3, "header"),
        _ref("header.ma_yt", "header.maYT", 1, 3, "header"),
        _ref("header.so_ngoai_tru", "header.soNgoaiTru", 1, 3, "header"),
    ])
    blocks["header_yhct"] = _block("header_yhct", "Tiêu đề bệnh án YHCT", [
        _ref("header.so_y_te", "header.soYTe", 1, 3, "header"),
        _ref("header.benh_vien", "header.benhVien", 1, 3, "header"),
        _ref("header.khoa", "header.khoa", 1, 2, "header"),
        _ref("header.buong", "header.buong", 1, 3, "header"),
        _ref("header.giuong", "header.giuong", 1, 3, "header"),
        _ref("header.ma_luu_tru", "header.soLuuTru", 1, 3, "header"),
        _ref("header.ma_yt", "header.maYT", 1, 3, "header"),
        _ref("header.ma_nguoi_benh", "header.maNguoiBenh", 1, 2, "header"),
        _ref("header.so_vao_vien", "header.soVaoVien", 1, 3, "header"),
    ])

    admin_common_fields = [
        _ref("patient.full_name", "hanhChinh.hoVaTen", 1, 1, "hanhChinh"),
        _ref("patient.dob", "hanhChinh.sinhNgay", 1, 1, "hanhChinh"),
        _ref("patient.age", "hanhChinh.tuoi", 1, 1, "hanhChinh"),
        _ref("patient.gender_code", "hanhChinh.gioi", 1, 1, "hanhChinh"),
        _ref("patient.ethnic", "hanhChinh.danToc", 1, 3, "hanhChinh"),
        _ref("patient.ethnic_code", "hanhChinh.maDanToc", 1, 3, "hanhChinh"),
        _ref("patient.foreign_country", "hanhChinh.ngoaiKieu", 1, 3, "hanhChinh"),
        _ref("patient.foreign_code", "hanhChinh.maNgoaiKieu", 1, 3, "hanhChinh"),
        _ref("patient.addr_so_nha", "hanhChinh.diaChi.soNha", 1, 2, "hanhChinh"),
        _ref("patient.addr_thon_pho", "hanhChinh.diaChi.thonPho", 1, 2, "hanhChinh"),
        _ref("patient.addr_xa_phuong", "hanhChinh.diaChi.xaPhuong", 1, 2, "hanhChinh"),
        _ref("patient.addr_huyen_quan", "hanhChinh.diaChi.huyenQuan", 1, 2, "hanhChinh"),
        _ref("patient.addr_ma_huyen", "hanhChinh.diaChi.maHuyenQuan", 1, 3, "hanhChinh"),
        _ref("patient.addr_tinh_tp", "hanhChinh.diaChi.tinhThanhPho", 1, 2, "hanhChinh"),
        _ref("patient.addr_ma_tinh", "hanhChinh.diaChi.maTinhThanhPho", 1, 3, "hanhChinh"),
        _ref("patient.doi_tuong", "hanhChinh.doiTuong", 1, 2, "hanhChinh"),
        _ref("patient.bhyt_expiry", "hanhChinh.bhytGiaTriDen", 1, 3, "hanhChinh"),
        _ref("patient.bhyt_number", "hanhChinh.soTheBhyt", 1, 3, "hanhChinh"),
        _ref("patient.relative_info", "hanhChinh.nguoiNha", 1, 2, "hanhChinh"),
        _ref("patient.relative_phone", "hanhChinh.dienThoaiNguoiNha", 1, 2, "hanhChinh"),
    ]
    blocks["admin_adult"] = _block("admin_adult", "I. Hành chính (Người lớn)", admin_common_fields + [
        _ref("patient.occupation", "hanhChinh.ngheNghiep", 1, 2, "hanhChinh"),
        _ref("patient.occupation_code", "hanhChinh.maNgheNghiep", 1, 3, "hanhChinh"),
        _ref("patient.workplace", "hanhChinh.noiLamViec", 1, 2, "hanhChinh"),
    ])
    blocks["admin_yhct"] = _block("admin_yhct", "I. Hành chính (YHCT)", admin_common_fields + [
        _ref("patient.occupation", "hanhChinh.ngheNghiep", 1, 2, "hanhChinh"),
        _ref("patient.occupation_code", "hanhChinh.maNgheNghiep", 1, 3, "hanhChinh"),
        _ref("patient.workplace", "hanhChinh.noiLamViec", 1, 2, "hanhChinh"),
        _ref("patient.cccd", "hanhChinh.soCCCD", 1, 2, "hanhChinh"),
    ])
    blocks["admin_pediatric"] = _block("admin_pediatric", "I. Hành chính (Nhi khoa / Bố Mẹ)", admin_common_fields + [
        _ref("patient.don_vi_tuoi", "hanhChinh.donViTuoi", 1, 2, "hanhChinh"),
        _ref("patient.father_name", "hanhChinh.hoTenBo", 1, 2, "hanhChinh"),
        _ref("patient.father_occupation", "hanhChinh.ngheNghiepBo", 1, 3, "hanhChinh"),
        _ref("patient.father_edu", "hanhChinh.trinhDoVHBo", 1, 3, "hanhChinh"),
        _ref("patient.mother_name", "hanhChinh.hoTenMe", 1, 2, "hanhChinh"),
        _ref("patient.mother_occupation", "hanhChinh.ngheNghiepMe", 1, 3, "hanhChinh"),
        _ref("patient.mother_edu", "hanhChinh.trinhDoVHMe", 1, 3, "hanhChinh"),
    ])
    blocks["admin_outpatient"] = _block("admin_outpatient", "I. Hành chính (Ngoại trú)", admin_common_fields + [
        _ref("patient.occupation", "hanhChinh.ngheNghiep", 1, 2, "hanhChinh"),
        _ref("patient.occupation_code", "hanhChinh.maNgheNghiep", 1, 3, "hanhChinh"),
        _ref("patient.workplace", "hanhChinh.noiLamViec", 1, 2, "hanhChinh"),
        _ref("outpatient.visit_hour", "hanhChinh.denKhamLuc.gio", 1, 2, "hanhChinh"),
        _ref("outpatient.visit_minute", "hanhChinh.denKhamLuc.phut", 1, 2, "hanhChinh"),
        _ref("outpatient.visit_date", "hanhChinh.denKhamLuc.ngay", 1, 2, "hanhChinh"),
        _ref("outpatient.referral_source", "hanhChinh.noiGioiThieu", 1, 3, "hanhChinh"),
        _ref("outpatient.referral_diagnosis", "hanhChinh.chanDoanNoiGioiThieu", 1, 2, "hanhChinh"),
    ])

    blocks["management_inpatient"] = _block("management_inpatient", "II. Quản lý người bệnh", [
        _ref("mgmt.admit_hour", "quanLyNguoiBenh.vaoVien.gio", 1, 3, "quanLyNguoiBenh"),
        _ref("mgmt.admit_minute", "quanLyNguoiBenh.vaoVien.phut", 1, 3, "quanLyNguoiBenh"),
        _ref("mgmt.admit_date", "quanLyNguoiBenh.vaoVien.ngay", 1, 2, "quanLyNguoiBenh"),
        _ref("mgmt.direct_admit_type", "quanLyNguoiBenh.trucTiepVao", 1, 3, "quanLyNguoiBenh"),
        _ref("mgmt.referral_type", "quanLyNguoiBenh.noiGioiThieu", 1, 3, "quanLyNguoiBenh"),
        _ref("mgmt.admit_count", "quanLyNguoiBenh.vaoVienLanThu", 1, 3, "quanLyNguoiBenh"),
        _ref("mgmt.dept_name", "quanLyNguoiBenh.vaoKhoa.khoa", 1, 3, "quanLyNguoiBenh"),
        _ref("mgmt.dept_hour", "quanLyNguoiBenh.vaoKhoa.gio", 1, 3, "quanLyNguoiBenh"),
        _ref("mgmt.dept_minute", "quanLyNguoiBenh.vaoKhoa.phut", 1, 3, "quanLyNguoiBenh"),
        _ref("mgmt.dept_date", "quanLyNguoiBenh.vaoKhoa.ngay", 1, 3, "quanLyNguoiBenh"),
        _ref("mgmt.dept_days", "quanLyNguoiBenh.vaoKhoa.soNgayDT", 1, 3, "quanLyNguoiBenh"),
        _ref("mgmt.transfer_hospital_type", "quanLyNguoiBenh.chuyenVien.loai", 1, 3, "quanLyNguoiBenh"),
        _ref("mgmt.transfer_hospital_name", "quanLyNguoiBenh.chuyenVien.chuyenDen", 1, 3, "quanLyNguoiBenh"),
        _ref("mgmt.discharge_hour", "quanLyNguoiBenh.raVien.gio", 1, 3, "quanLyNguoiBenh"),
        _ref("mgmt.discharge_minute", "quanLyNguoiBenh.raVien.phut", 1, 3, "quanLyNguoiBenh"),
        _ref("mgmt.discharge_date", "quanLyNguoiBenh.raVien.ngay", 1, 3, "quanLyNguoiBenh"),
        _ref("mgmt.discharge_type", "quanLyNguoiBenh.raVien.hinhThuc", 1, 3, "quanLyNguoiBenh"),
        _ref("mgmt.total_days", "quanLyNguoiBenh.tongSoNgayDieuTri", 1, 3, "quanLyNguoiBenh"),
    ])

    diag_base = [
        _ref("diag.referral_text", "chanDoan.noiChuyenDen.ten", 1, 2, "chanDoan"),
        _ref("diag.referral_icd", "chanDoan.noiChuyenDen.ma", 1, 3, "chanDoan"),
        _ref("diag.kkb_text", "chanDoan.kkbCapCuu.ten", 1, 2, "chanDoan"),
        _ref("diag.kkb_icd", "chanDoan.kkbCapCuu.ma", 1, 3, "chanDoan"),
        _ref("diag.admit_dept_text", "chanDoan.khiVaoKhoaDieuTri.ten", 1, 2, "chanDoan"),
        _ref("diag.admit_dept_icd", "chanDoan.khiVaoKhoaDieuTri.ma", 1, 3, "chanDoan"),
        _ref("diag.has_procedure", "chanDoan.thuThuat", 1, 3, "chanDoan"),
        _ref("diag.has_surgery", "chanDoan.phauThuat", 1, 3, "chanDoan"),
        _ref("diag.discharge_main", "chanDoan.raVien.benhChinh", 1, 2, "chanDoan"),
        _ref("diag.discharge_main_icd", "chanDoan.raVien.maBenhChinh", 1, 3, "chanDoan"),
        _ref("diag.discharge_comorbid", "chanDoan.raVien.benhKemTheo", 1, 2, "chanDoan"),
        _ref("diag.discharge_comorbid_icd", "chanDoan.raVien.maBenhKemTheo", 1, 3, "chanDoan"),
        _ref("diag.has_complication_tai_bien", "chanDoan.raVien.taiBien", 1, 3, "chanDoan"),
        _ref("diag.has_complication_bien_chung", "chanDoan.raVien.bienChung", 1, 3, "chanDoan"),
    ]
    blocks["diagnosis_internal"] = _block("diagnosis_internal", "III. Chẩn đoán (Hệ Nội)", diag_base)
    blocks["diagnosis_surgical"] = _block("diagnosis_surgical", "III. Chẩn đoán (Hệ Ngoại / Phẫu thuật)", diag_base + [
        _ref("diag.pre_op", "chanDoan.raVien.chanDoanTruocPhauThuat", 1, 2, "chanDoan"),
        _ref("diag.pre_op_icd", "chanDoan.raVien.maTruocPhauThuat", 1, 3, "chanDoan"),
        _ref("diag.post_op", "chanDoan.raVien.chanDoanSauPhauThuat", 1, 2, "chanDoan"),
        _ref("diag.post_op_icd", "chanDoan.raVien.maSauPhauThuat", 1, 3, "chanDoan"),
        _ref("diag.surgery_cause", "chanDoan.raVien.nguyenNhan", 1, 3, "chanDoan"),
        _ref("diag.surgery_cause_icd", "chanDoan.raVien.maNguyenNhan", 1, 3, "chanDoan"),
        _ref("diag.surgery_count", "chanDoan.tongSoLanPhauThuat", 1, 3, "chanDoan"),
        _ref("diag.days_post_op", "chanDoan.tongSoNgaySauPhauThuat", 1, 3, "chanDoan"),
    ])
    blocks["diagnosis_yhct_dual"] = _block("diagnosis_yhct_dual", "III. Chẩn đoán song song (YHHĐ & YHCT)", diag_base + [
        _ref("diag.referral_yhct_text", "chanDoan.noiChuyenDen.tenYHCT", 1, 3, "chanDoan"),
        _ref("diag.referral_yhct_icd", "chanDoan.noiChuyenDen.maYHCT", 1, 3, "chanDoan"),
        _ref("diag.kkb_yhct_text", "chanDoan.kkbCapCuu.tenYHCT", 1, 3, "chanDoan"),
        _ref("diag.kkb_yhct_icd", "chanDoan.kkbCapCuu.maYHCT", 1, 3, "chanDoan"),
        _ref("diag.admit_yhct_text", "chanDoan.khiVaoKhoaDieuTri.tenYHCT", 1, 2, "chanDoan"),
        _ref("diag.admit_yhct_icd", "chanDoan.khiVaoKhoaDieuTri.maYHCT", 1, 3, "chanDoan"),
        _ref("diag.admit_comorbid", "chanDoan.khiVaoKhoaDieuTri.benhKemTheo", 1, 3, "chanDoan"),
        _ref("diag.admit_comorbid_icd", "chanDoan.khiVaoKhoaDieuTri.maKemTheo", 1, 3, "chanDoan"),
        _ref("diag.admit_comorbid_yhct", "chanDoan.khiVaoKhoaDieuTri.benhKemTheoYHCT", 1, 3, "chanDoan"),
        _ref("diag.admit_comorbid_yhct_icd", "chanDoan.khiVaoKhoaDieuTri.maKemTheoYHCT", 1, 3, "chanDoan"),
        _ref("diag.discharge_main_yhct", "chanDoan.raVien.benhChinhYHCT", 1, 2, "chanDoan"),
        _ref("diag.discharge_main_yhct_icd", "chanDoan.raVien.maBenhChinhYHCT", 1, 3, "chanDoan"),
        _ref("diag.discharge_comorbid_yhct", "chanDoan.raVien.benhKemTheoYHCT", 1, 3, "chanDoan"),
        _ref("diag.discharge_comorbid_yhct_icd", "chanDoan.raVien.maBenhKemTheoYHCT", 1, 3, "chanDoan"),
    ])

    blocks["discharge_standard"] = _block("discharge_standard", "IV. Tình trạng ra viện", [
        _ref("discharge.outcome", "tinhTrangRaVien.ketQuaDieuTri", 1, 2, "tinhTrangRaVien"),
        _ref("discharge.pathology", "tinhTrangRaVien.giaiPhauBenh", 1, 3, "tinhTrangRaVien"),
        _ref("discharge.death_hour", "tinhTrangRaVien.tuVong.gio", 1, 3, "tinhTrangRaVien"),
        _ref("discharge.death_minute", "tinhTrangRaVien.tuVong.phut", 1, 3, "tinhTrangRaVien"),
        _ref("discharge.death_date", "tinhTrangRaVien.tuVong.ngay", 1, 3, "tinhTrangRaVien"),
        _ref("discharge.death_cause", "tinhTrangRaVien.tuVong.nguyenNhanChinh", 1, 3, "tinhTrangRaVien"),
        _ref("discharge.death_cause_icd", "tinhTrangRaVien.tuVong.maNguyenNhanChinh", 1, 3, "tinhTrangRaVien"),
        _ref("discharge.autopsy", "tinhTrangRaVien.tuVong.khamNghiemTuThi", 1, 3, "tinhTrangRaVien"),
        _ref("discharge.autopsy_diag", "tinhTrangRaVien.tuVong.chanDoanGiaiPhauTuThi", 1, 3, "tinhTrangRaVien"),
        _ref("discharge.autopsy_icd", "tinhTrangRaVien.tuVong.maGiaiPhauTuThi", 1, 3, "tinhTrangRaVien"),
        _ref("discharge.director_name", "tinhTrangRaVien.giamDocBenhVien", 1, 3, "tinhTrangRaVien"),
        _ref("discharge.dept_head_name", "tinhTrangRaVien.truongKhoa", 1, 3, "tinhTrangRaVien"),
        _ref("discharge.sign_day", "tinhTrangRaVien.ngayKy", 1, 3, "tinhTrangRaVien"),
        _ref("discharge.sign_month", "tinhTrangRaVien.thangKy", 1, 3, "tinhTrangRaVien"),
        _ref("discharge.sign_year", "tinhTrangRaVien.namKy", 1, 3, "tinhTrangRaVien"),
    ])

    blocks["history_common"] = _block("history_common", "A.I–II. Lý do vào viện & Hỏi bệnh", [
        _ref("clinical.chief_complaint", "benhAn.lyDoVaoVien", 2, 1, "benhAn"),
        _ref("clinical.disease_day", "benhAn.vaoNgayThu", 2, 2, "benhAn"),
        _ref("clinical.illness_history", "benhAn.hoiBenh.quaTrinhBenhLy", 2, 1, "benhAn"),
        _ref("clinical.personal_history", "benhAn.hoiBenh.tienSuBanThan", 2, 1, "benhAn"),
        _ref("clinical.family_history", "benhAn.hoiBenh.tienSuGiaDinh", 2, 2, "benhAn"),
    ])

    blocks["history_related_table"] = _block("history_related_table", "Đặc điểm liên quan bệnh (Dị ứng, Rượu bia, Thuốc lá...)", [
        _ref("related.allergy_checked", "benhAn.hoiBenh.dacDiemLienQuan.diUng.checked", 2, 1, "dacDiemLienQuan"),
        _ref("related.allergy_duration", "benhAn.hoiBenh.dacDiemLienQuan.diUng.thoiGian", 2, 2, "dacDiemLienQuan"),
        _ref("related.drugs_checked", "benhAn.hoiBenh.dacDiemLienQuan.maTuy.checked", 2, 3, "dacDiemLienQuan"),
        _ref("related.drugs_duration", "benhAn.hoiBenh.dacDiemLienQuan.maTuy.thoiGian", 2, 3, "dacDiemLienQuan"),
        _ref("related.alcohol_checked", "benhAn.hoiBenh.dacDiemLienQuan.ruouBia.checked", 2, 2, "dacDiemLienQuan"),
        _ref("related.alcohol_duration", "benhAn.hoiBenh.dacDiemLienQuan.ruouBia.thoiGian", 2, 3, "dacDiemLienQuan"),
        _ref("related.tobacco_checked", "benhAn.hoiBenh.dacDiemLienQuan.thuocLa.checked", 2, 2, "dacDiemLienQuan"),
        _ref("related.tobacco_duration", "benhAn.hoiBenh.dacDiemLienQuan.thuocLa.thoiGian", 2, 3, "dacDiemLienQuan"),
        _ref("related.pipe_tobacco_checked", "benhAn.hoiBenh.dacDiemLienQuan.thuocLao.checked", 2, 3, "dacDiemLienQuan"),
        _ref("related.pipe_tobacco_duration", "benhAn.hoiBenh.dacDiemLienQuan.thuocLao.thoiGian", 2, 3, "dacDiemLienQuan"),
        _ref("related.other_checked", "benhAn.hoiBenh.dacDiemLienQuan.khac.checked", 2, 3, "dacDiemLienQuan"),
        _ref("related.other_duration", "benhAn.hoiBenh.dacDiemLienQuan.khac.thoiGian", 2, 3, "dacDiemLienQuan"),
    ])

    blocks["history_growth_pediatric"] = _block("history_growth_pediatric", "Quá trình sinh trưởng & Tiêm chủng (Nhi khoa)", [
        _ref("ped.child_order", "benhAn.hoiBenh.quaTrinhSinhTruong.conThuMay", 2, 2, "sinhTruong"),
        _ref("ped.para", "benhAn.hoiBenh.quaTrinhSinhTruong.para", 2, 2, "sinhTruong"),
        _ref("ped.birth_status", "benhAn.hoiBenh.quaTrinhSinhTruong.tinhTrangKhiSinh", 2, 2, "sinhTruong"),
        _ref("ped.birth_weight", "benhAn.hoiBenh.quaTrinhSinhTruong.canNangLucSinh", 2, 2, "sinhTruong"),
        _ref("ped.congenital_defect", "benhAn.hoiBenh.quaTrinhSinhTruong.diTatBamSinh", 2, 3, "sinhTruong"),
        _ref("ped.congenital_defect_detail", "benhAn.hoiBenh.quaTrinhSinhTruong.cuTheTatBamSinh", 2, 3, "sinhTruong"),
        _ref("ped.motor_dev", "benhAn.hoiBenh.quaTrinhSinhTruong.phatTrienVanDong", 2, 2, "sinhTruong"),
        _ref("ped.mental_dev", "benhAn.hoiBenh.quaTrinhSinhTruong.phatTrienTinhThan", 2, 2, "sinhTruong"),
        _ref("ped.other_history", "benhAn.hoiBenh.quaTrinhSinhTruong.cacBenhLyKhac", 2, 3, "sinhTruong"),
        _ref("ped.feeding_type", "benhAn.hoiBenh.quaTrinhSinhTruong.nuoiDuong", 2, 2, "sinhTruong"),
        _ref("ped.weaning_month", "benhAn.hoiBenh.quaTrinhSinhTruong.caiSuaThangThu", 2, 3, "sinhTruong"),
        _ref("ped.care_type", "benhAn.hoiBenh.quaTrinhSinhTruong.chamSoc", 2, 3, "sinhTruong"),
        _ref("ped.other_vaccines", "benhAn.hoiBenh.quaTrinhSinhTruong.tiemChungKhac", 2, 3, "sinhTruong"),
        _ref("ped.height_cm", "benhAn.khamBenh.chieuCao", 2, 2, "sinhTruong"),
        _ref("ped.chest_circ", "benhAn.khamBenh.vongNguc", 2, 3, "sinhTruong"),
        _ref("ped.head_circ", "benhAn.khamBenh.vongDau", 2, 3, "sinhTruong"),
    ])

    blocks["vitals_basic"] = _block("vitals_basic", "Dấu hiệu sinh tồn", [
        _ref("vitals.pulse", "benhAn.khamBenh.sinhHieu.mach", 2, 1, "sinhHieu"),
        _ref("vitals.temperature", "benhAn.khamBenh.sinhHieu.nhietDo", 2, 1, "sinhHieu"),
        _ref("vitals.bp", "benhAn.khamBenh.sinhHieu.huyetAp", 2, 1, "sinhHieu"),
        _ref("vitals.respiratory_rate", "benhAn.khamBenh.sinhHieu.nhipTho", 2, 1, "sinhHieu"),
        _ref("vitals.weight", "benhAn.khamBenh.sinhHieu.canNang", 2, 1, "sinhHieu"),
    ], rules=["Chỉ điền các chỉ số sinh hiệu được đọc rõ con số thực tế; không tự ước lượng."])

    blocks["vitals_extended"] = _block("vitals_extended", "Chiều cao & BMI", [
        _ref("vitals.height", "benhAn.khamBenh.sinhHieu.chieuCao", 2, 2, "sinhHieu"),
        _ref("vitals.bmi", "benhAn.khamBenh.sinhHieu.bmi", 2, 2, "sinhHieu"),
    ])

    blocks["exam_organs_standard"] = _block("exam_organs_standard", "A.III. Khám bệnh & Các cơ quan (Chuẩn 10 cơ quan)", [
        _ref("exam.general", "benhAn.khamBenh.toanThan", 2, 1, "benhAn"),
        _ref("exam.organ_cardio", "benhAn.khamBenh.coQuan.tuanHoan", 2, 2, "coQuan"),
        _ref("exam.organ_resp", "benhAn.khamBenh.coQuan.hoHap", 2, 2, "coQuan"),
        _ref("exam.organ_gi", "benhAn.khamBenh.coQuan.tieuHoa", 2, 2, "coQuan"),
        _ref("exam.organ_uro", "benhAn.khamBenh.coQuan.thanTietNieuSinhDuc", 2, 2, "coQuan"),
        _ref("exam.organ_neuro", "benhAn.khamBenh.coQuan.thanKinh", 2, 2, "coQuan"),
        _ref("exam.organ_msk", "benhAn.khamBenh.coQuan.coXuongKhop", 2, 2, "coQuan"),
        _ref("exam.organ_ent", "benhAn.khamBenh.coQuan.taiMuiHong", 2, 3, "coQuan"),
        _ref("exam.organ_dental", "benhAn.khamBenh.coQuan.rangHamMat", 2, 3, "coQuan"),
        _ref("exam.organ_eye", "benhAn.khamBenh.coQuan.mat", 2, 3, "coQuan"),
        _ref("exam.organ_endo", "benhAn.khamBenh.coQuan.noiTietDinhDuongKhac", 2, 3, "coQuan"),
        _ref("exam.paraclinical_needed", "benhAn.khamBenh.xetNghiemCanLam", 2, 2, "benhAn"),
        _ref("exam.record_summary", "benhAn.khamBenh.tomTatBenhAn", 2, 2, "benhAn"),
        _ref("dept_diag.main", "benhAn.chanDoanKhoa.benhChinh", 2, 1, "chanDoanKhoa"),
        _ref("dept_diag.comorbid", "benhAn.chanDoanKhoa.benhKemTheo", 2, 2, "chanDoanKhoa"),
        _ref("dept_diag.differential", "benhAn.chanDoanKhoa.phanBiet", 2, 2, "chanDoanKhoa"),
        _ref("clinical.prognosis", "benhAn.tienLuong", 2, 2, "benhAn"),
        _ref("clinical.treatment_plan", "benhAn.huongDieuTri", 2, 1, "benhAn"),
        _ref("clinical.exam_day", "benhAn.ngayLamBenhAn", 2, 3, "benhAn"),
        _ref("clinical.exam_month", "benhAn.thangLamBenhAn", 2, 3, "benhAn"),
        _ref("clinical.exam_year", "benhAn.namLamBenhAn", 2, 3, "benhAn"),
        _ref("clinical.doctor_name", "benhAn.bacSyLamBenhAn", 2, 2, "benhAn"),
    ])

    blocks["exam_organs_pediatric"] = _block("exam_organs_pediatric", "A.III. Khám bệnh & Các cơ quan (Nhi khoa - 7 cơ quan)", [
        _ref("exam.general", "benhAn.khamBenh.toanThan", 2, 1, "benhAn"),
        _ref("exam.organ_cardio", "benhAn.khamBenh.coQuan.tuanHoan", 2, 2, "coQuan"),
        _ref("exam.organ_resp", "benhAn.khamBenh.coQuan.hoHap", 2, 2, "coQuan"),
        _ref("exam.organ_gi", "benhAn.khamBenh.coQuan.tieuHoa", 2, 2, "coQuan"),
        _ref("exam.organ_uro", "benhAn.khamBenh.coQuan.thanTietNieuSinhDuc", 2, 2, "coQuan"),
        _ref("exam.organ_neuro", "benhAn.khamBenh.coQuan.thanKinh", 2, 2, "coQuan"),
        _ref("exam.organ_msk", "benhAn.khamBenh.coQuan.coXuongKhop", 2, 2, "coQuan"),
        _ref("exam.organ_ent_dental_eye_endo_pediatric", "benhAn.khamBenh.coQuan.taiMuiHongRangHamMatMatDinhDuong", 2, 2, "coQuan"),
        _ref("exam.paraclinical_needed", "benhAn.khamBenh.xetNghiemCanLam", 2, 2, "benhAn"),
        _ref("exam.record_summary", "benhAn.khamBenh.tomTatBenhAn", 2, 2, "benhAn"),
        _ref("dept_diag.main", "benhAn.chanDoanKhoa.benhChinh", 2, 1, "chanDoanKhoa"),
        _ref("dept_diag.comorbid", "benhAn.chanDoanKhoa.benhKemTheo", 2, 2, "chanDoanKhoa"),
        _ref("dept_diag.differential", "benhAn.chanDoanKhoa.phanBiet", 2, 2, "chanDoanKhoa"),
        _ref("clinical.prognosis", "benhAn.tienLuong", 2, 2, "benhAn"),
        _ref("clinical.treatment_plan", "benhAn.huongDieuTri", 2, 1, "benhAn"),
        _ref("clinical.exam_day", "benhAn.ngayLamBenhAn", 2, 3, "benhAn"),
        _ref("clinical.exam_month", "benhAn.thangLamBenhAn", 2, 3, "benhAn"),
        _ref("clinical.exam_year", "benhAn.namLamBenhAn", 2, 3, "benhAn"),
        _ref("clinical.doctor_name", "benhAn.bacSyLamBenhAn", 2, 2, "benhAn"),
    ])

    blocks["exam_surgical"] = _block("exam_surgical", "Khám bệnh Ngoại khoa / Chuyên khoa tại chỗ", [
        _ref("exam.surgical_local", "benhAn.khamBenh.benhNgoaiKhoa", 2, 1, "benhAn"),
    ])

    blocks["exam_yhct"] = _block("exam_yhct", "Khám Tứ chẩn & Biện chứng YHCT", [
        _ref("yhct.vong_chan", "benhAn.yhct.vongChan", 2, 2, "yhct"),
        _ref("yhct.van_chan", "benhAn.yhct.vanChan", 2, 2, "yhct"),
        _ref("yhct.van_chan_hoi", "benhAn.yhct.vanChanHoi", 2, 2, "yhct"),
        _ref("yhct.thiet_chan", "benhAn.yhct.thietChan", 2, 2, "yhct"),
        _ref("yhct.tom_tat_tu_chan", "benhAn.yhct.tomTatTuChan", 2, 2, "yhct"),
        _ref("yhct.bien_chung", "benhAn.yhct.bienChungLuanTri", 2, 2, "yhct"),
        _ref("yhct.bat_cuong", "benhAn.yhct.chanDoanYHCT.batCuong", 2, 2, "yhct"),
        _ref("yhct.benh_danh", "benhAn.yhct.chanDoanYHCT.benhDanh", 2, 1, "yhct"),
        _ref("yhct.tang_phu", "benhAn.yhct.chanDoanYHCT.tangPhu", 2, 2, "yhct"),
        _ref("yhct.kinh_mach", "benhAn.yhct.chanDoanYHCT.kinhMach", 2, 2, "yhct"),
        _ref("yhct.dinh_vi_benh", "benhAn.yhct.chanDoanYHCT.dinhViBenh", 2, 2, "yhct"),
        _ref("yhct.nguyen_nhan", "benhAn.yhct.chanDoanYHCT.nguyenNhan", 2, 2, "yhct"),
        _ref("yhct.phap_dieu_tri", "benhAn.yhct.dieuTriYHCT.phapDieuTri", 2, 1, "yhct"),
        _ref("yhct.phuong_duoc", "benhAn.yhct.dieuTriYHCT.phuongDuoc", 2, 1, "yhct"),
        _ref("yhct.khong_dung_thuoc", "benhAn.yhct.dieuTriYHCT.khongDungThuoc", 2, 2, "yhct"),
    ])

    blocks["outpatient_exam"] = _block("outpatient_exam", "II–IV. Khám bệnh & Xử trí Ngoại trú", [
        _ref("clinical.chief_complaint", "benhAn.lyDoVaoVien", 1, 1, "benhAn"),
        _ref("clinical.illness_history", "benhAn.hoiBenh.quaTrinhBenhLy", 1, 1, "benhAn"),
        _ref("clinical.personal_history", "benhAn.hoiBenh.tienSuBanThan", 1, 1, "benhAn"),
        _ref("clinical.family_history", "benhAn.hoiBenh.tienSuGiaDinh", 1, 2, "benhAn"),
        _ref("exam.general", "benhAn.khamBenh.toanThan", 1, 1, "benhAn"),
        _ref("outpatient.exam_parts", "benhAn.khamBenh.cacBoPhan", 1, 1, "benhAn"),
        _ref("outpatient.paraclinical_summary", "benhAn.khamBenh.tomTatKetQuaCanLamSang", 1, 2, "benhAn"),
        _ref("outpatient.initial_diagnosis", "benhAn.khamBenh.chanDoanBanDau", 1, 1, "benhAn"),
        _ref("outpatient.treatment_given", "benhAn.khamBenh.daXuLy", 1, 1, "benhAn"),
        _ref("outpatient.discharge_diagnosis", "benhAn.khamBenh.chanDoanKhiRaVien", 1, 2, "benhAn"),
        _ref("outpatient.discharge_diagnosis_icd", "benhAn.khamBenh.maChanDoanRaVien", 1, 3, "benhAn"),
        _ref("outpatient.treat_from", "benhAn.khamBenh.dieuTriNgoaiTruTuNgay", 1, 3, "benhAn"),
        _ref("outpatient.treat_to", "benhAn.khamBenh.dieuTriNgoaiTruDenNgay", 1, 3, "benhAn"),
        _ref("clinical.doctor_name", "benhAn.bacSyKhamBenh", 1, 2, "benhAn"),
        _ref("discharge.director_name", "benhAn.giamDocBenhVien", 1, 3, "benhAn"),
        _ref("clinical.exam_day", "benhAn.ngayLamBenhAn", 1, 3, "benhAn"),
        _ref("clinical.exam_month", "benhAn.thangLamBenhAn", 1, 3, "benhAn"),
        _ref("clinical.exam_year", "benhAn.namLamBenhAn", 1, 3, "benhAn"),
    ])

    summary_common = [
        _ref("summary.clinical_course", "tongKet.quaTrinhBenhLyVaDienBien", 3, 2, "tongKet"),
        _ref("summary.lab_results", "tongKet.tomTatKetQuaXetNghiem", 3, 2, "tongKet"),
        _ref("summary.treatment_methods", "tongKet.phuongPhapDieuTri", 3, 2, "tongKet"),
        _ref("summary.discharge_status", "tongKet.tinhTrangRaVien", 3, 2, "tongKet"),
        _ref("summary.next_plan", "tongKet.huongDieuTriTiep", 3, 1, "tongKet"),
        _ref("summary.xray_count", "tongKet.hoSoPhimAnh.xQuang", 3, 3, "tongKet"),
        _ref("summary.ct_count", "tongKet.hoSoPhimAnh.ctScanner", 3, 3, "tongKet"),
        _ref("summary.ultrasound_count", "tongKet.hoSoPhimAnh.sieuAm", 3, 3, "tongKet"),
        _ref("summary.lab_count", "tongKet.hoSoPhimAnh.xetNghiem", 3, 3, "tongKet"),
        _ref("summary.other_doc_type", "tongKet.hoSoPhimAnh.khacLoai", 3, 3, "tongKet"),
        _ref("summary.other_doc_count", "tongKet.hoSoPhimAnh.khacSoTo", 3, 3, "tongKet"),
        _ref("summary.total_docs", "tongKet.hoSoPhimAnh.toanBoHoSo", 3, 3, "tongKet"),
        _ref("summary.deliverer_name", "tongKet.nguoiGiaoHoSo", 3, 3, "tongKet"),
        _ref("summary.receiver_name", "tongKet.nguoiNhanHoSo", 3, 3, "tongKet"),
        _ref("summary.treating_doctor", "tongKet.bacSyDieuTri", 3, 2, "tongKet"),
        _ref("summary.day", "tongKet.ngayTongKet", 3, 3, "tongKet"),
        _ref("summary.month", "tongKet.thangTongKet", 3, 3, "tongKet"),
        _ref("summary.year", "tongKet.namTongKet", 3, 3, "tongKet"),
    ]
    blocks["summary_inpatient"] = _block("summary_inpatient", "B. Tổng kết bệnh án (Nội trú)", summary_common)
    blocks["summary_outpatient"] = _block("summary_outpatient", "Tổng kết bệnh án Ngoại trú", [
        _ref("outpatient.sum_diag_main", "tongKet.chanDoanRaVien.benhChinh", 2, 2, "tongKet"),
        _ref("outpatient.sum_diag_main_icd", "tongKet.chanDoanRaVien.maBenhChinh", 2, 3, "tongKet"),
        _ref("outpatient.sum_diag_comorbid", "tongKet.chanDoanRaVien.benhKemTheo", 2, 2, "tongKet"),
        _ref("outpatient.sum_diag_comorbid_icd", "tongKet.chanDoanRaVien.maBenhKemTheo", 2, 3, "tongKet"),
    ] + [{**f, "page": 2} for f in summary_common])

    # ── Khối chuyên biệt cho 30_benh_an_dau (Tái sử dụng field_catalog với flat target_key) ──
    blocks["pain_record/p1_p2_admin_history"] = _block(
        "pain_record/p1_p2_admin_history",
        "Trang 1–2: Hành chính, Nhân thân, Tiền sử & Thuốc",
        [
            _ref("clinical.doctor_name", "physician_name", 1, 2),
            _ref("patient.full_name", "patient_name", 1, 1),
            _ref("header.ma_nguoi_benh", "pid", 1, 2),
            _ref("pain.main_syndrome", "main_syndrome", 1, 1),
            _ref("header.ngay_kham_dau", "date_of_first_visit", 1, 2),
            _ref("pain.nurse_name", "nurse_name", 1, 3),
            _ref("patient.dob", "dob", 1, 1),
            _ref("patient.age", "age", 1, 1),
            _ref("patient.gender_text", "gender", 1, 1),
            _ref("patient.address_full", "address", 1, 1),
            _ref("patient.foreign_country", "country", 1, 3),
            _ref("patient.nationality", "nationality", 1, 3),
            _ref("patient.email", "email", 1, 3),
            _ref("patient.phone_home", "home_phone", 1, 3),
            _ref("patient.phone_work", "work_phone", 1, 3),
            _ref("patient.phone_mobile", "mobile_phone", 1, 1),
            _ref("patient.occupation", "job", 1, 2),
            _ref("clinical.seen_doctor_before", "seen_doctor_before", 1, 1),
            _ref("clinical.doctor_name_specialty", "doctor_name_specialty", 1, 1),
            _ref("patient.marital_status", "marital_status", 1, 1),
            _ref("patient.num_kids", "num_kids", 1, 1),
            _ref("patient.is_working", "is_working", 1, 1),
            _ref("patient.occupation", "occupation", 1, 2),
            _ref("patient.stop_working_due_to_pain", "stop_working_due_to_pain", 1, 1),
            _ref("clinical.chronic_diseases", "chronic_diseases", 1, 1),
            _ref("patient.physical_disability", "physical_disability", 1, 1),
            _ref("clinical.allergies", "allergies", 2, 1),
            _ref("clinical.past_surgical_interventions", "past_surgical_interventions", 2, 1),
            _ref("clinical.surgical_complications", "surgical_complications", 2, 1),
            _ref("clinical.non_childhood_diseases", "non_childhood_diseases", 2, 1),
            _ref("clinical.current_treated_diseases", "current_treated_diseases", 2, 1),
            _ref("clinical.current_medications", "medications_and_dosage", 2, 1),
            _ref("pain.under_anticoagulants", "under_anticoagulants", 2, 3),
            _ref("pain.anticoagulant_name", "anticoagulant_name", 2, 3),
            _ref("pain.anticoagulant_dosage", "anticoagulant_dosage", 2, 3),
            _ref("pain.anticoagulant_reason", "anticoagulant_reason", 2, 3),
            _ref("pain.under_antiplatelet", "under_antiplatelet", 2, 3),
            _ref("pain.antiplatelet_name", "antiplatelet_name", 2, 3),
            _ref("pain.antiplatelet_dosage", "antiplatelet_dosage", 2, 3),
            _ref("pain.antiplatelet_reason", "antiplatelet_reason", 2, 3),
            _ref("pain.patient_causes", "patient_causes", 2, 1),
            _ref("clinical.benefited_treatments", "benefited_treatments", 2, 1),
            _ref("clinical.explorations_and_results", "explorations_and_results", 2, 1),
        ],
        rules=[
            "LUÔN rà soát kỹ seen_doctor_before và doctor_name_specialty dù hội thoại nhắc gián tiếp.",
            "medications_and_dosage: chỉ ghi thuốc ĐANG dùng hiện tại; thuốc đã ngừng chuyển vào bảng Trang 15 và ghi rõ 'Hiện không dùng thuốc'.",
            "explorations_and_results: ghi rõ nơi làm, năm, kết luận (kể cả kết quả cũ bị phủ định sau này).",
        ],
    )

    p3_checkboxes_onset = ["suddenly", "spontaneously", "progressive", "trigger"]
    p3_checkboxes_desc = [
        "beating", "crushed", "burning", "tingling", "stabbing", "radiating",
        "cramps", "electric_shock", "scratching", "clenching", "slenderness", "pins_and_needles",
    ]
    p3_checkboxes_pattern = ["continuous_pain", "intermittent_pain", "pain_by_crisis"]
    p3_checkboxes_aggr = [
        "mechanical", "movement", "walking", "distance", "positional", "standing", "lying", "sitting",
        "skin_contact", "simple_contact", "local_cold", "local_heat", "other_factors", "fatigue", "stress", "others",
    ]
    p3_num_fields = [
        "continuous_pain_min", "continuous_pain_max", "intermittent_pain_min",
        "intermittent_pain_max", "pain_by_crisis_min", "pain_by_crisis_max",
    ]
    p4_items = [
        ("family_activities", "Gia đình / việc nhà"), ("personal_leisure", "Giải trí / sở thích"),
        ("social_relations", "Quan hệ xã hội"), ("work", "Công việc"),
        ("character_irritability", "Tính cách / dễ cáu"), ("cognitive_concentration", "Nhận thức / tập trung"),
        ("sleep", "Giấc ngủ"), ("mood", "Tâm trạng"),
        ("loss_of_body_function", "Suy giảm chức năng cơ thể"), ("loss_of_autonomy", "Mất tự chủ / lái xe"),
        ("loss_of_social_participation", "Mất tham gia xã hội"), ("patient_environment", "Môi trường sống"),
        ("work_conditions_aggravate", "Điều kiện làm việc làm nặng đau"), ("financial_compensation", "Bồi thường / tài chính"),
    ]
    p3_p4_fields: List[Dict[str, Any]] = [
        _ref("pain.start_date", "start_date", 3, 2),
        _ref("pain.aggravation_date", "aggravation_date", 3, 2),
        _ref("pain.primary_location", "primary_location", 3, 1),
        _ref("pain.extension", "extension", 3, 2),
        _ref("pain.evolution", "evolution", 3, 2),
        _ref("pain.provocated_cause", "provocated_cause", 3, 2),
        _ref("pain.spontaneous_daytime", "spontaneous_daytime", 3, 2),
        _ref("pain.type_of_activity", "type_of_activity", 3, 2),
    ]
    for fid in p3_num_fields:
        p3_p4_fields.append(_inline(fid, "text", f"Điểm cường độ ({fid})", 3, 3))
    for fid in p3_checkboxes_onset + p3_checkboxes_desc + p3_checkboxes_pattern + p3_checkboxes_aggr:
        p3_p4_fields.append(_inline(fid, "checkbox", fid, 3, 2, scope="present", infer=True))
    for fid, lbl in p4_items:
        p3_p4_fields.append(_inline(fid, "text", f"Ảnh hưởng cuộc sống: {lbl}", 4, 2, scope="present", infer=True))
        # checkbox trùng field_id nên PromptBuilder không thêm key mới mà ghi chú quy tắc cặp text+checkbox
    blocks["pain_record/p3_p4_pain_history_life"] = _block(
        "pain_record/p3_p4_pain_history_life",
        "Trang 3–4: Bệnh sử đau, Tính chất đau & Ảnh hưởng cuộc sống",
        p3_p4_fields,
        rules=[
            "Trang 4: mỗi mục có ảnh hưởng xuất CẢ 2 phần tử cùng field_id: 1 cái type='text' (mô tả) và 1 cái type='checkbox' (checked: true).",
            "Nếu bệnh nhân phủ nhận yếu tố kích thích -> provocated_cause ghi rõ lý do phủ nhận và spontaneously=true.",
        ],
        mapping_hints=[
            "Mô tả đau Trang 3 (checkbox): 'nóng rát/bỏng rát'->burning; 'châm chích/râm ran'->tingling; 'dao đâm/nhói/buốt'->stabbing; 'điện giật'->electric_shock; 'giật theo nhịp'->beating; 'nhức âm ỉ'->slenderness; 'tê bì/kim châm'->pins_and_needles; 'lan tỏa'->radiating; 'bóp nghẹt/thắt'->crushed; 'chuột rút'->cramps; 'ngứa'->scratching; 'co thắt'->clenching.",
            "Khởi phát/Dạng đau: 'đột ngột'->suddenly; 'từ từ'->progressive; 'tự phát'->spontaneously; 'liên tục'->continuous_pain; 'từng cơn'->pain_by_crisis; 'ngắt quãng'->intermittent_pain.",
            "Trang 4: 'mất ngủ/khó ngủ'->sleep; 'nghỉ việc/giảm năng suất'->work; 'chán nản/buồn/ý nghĩ tiêu cực (ghi nguyên lời)'->mood; 'giải trí'->personal_leisure.",
        ],
    )

    p5_p7_fields: List[Dict[str, Any]] = [
        _ref("pain.vas_current", "vas_current", 5, 1),
        _ref("pain.vas_max", "vas_max", 5, 2),
        _ref("pain.vas_min", "vas_min", 5, 2),
        _inline("p6_q1", "rating_level", "Bỏng rát (0-5)", 6, 3, value_range=[0, 5]),
        _inline("p6_q2", "rating_level", "Râm ran (0-5)", 6, 3, value_range=[0, 5]),
        _inline("p6_q3", "rating_level", "Chạm nhẹ quần áo (0-5)", 6, 3, value_range=[0, 5]),
        _inline("p6_q4", "rating_level", "Điện giật (0-5)", 6, 3, value_range=[0, 5]),
        _inline("p6_q5", "rating_level", "Nóng lạnh khi tắm (0-5)", 6, 3, value_range=[0, 5]),
        _inline("p6_q6", "rating_level", "Tê bì (0-5)", 6, 3, value_range=[0, 5]),
        _inline("p6_q7", "rating_level", "Ấn ngón tay nhẹ (0-5)", 6, 3, value_range=[0, 5]),
        _inline("p6_score", "text", "Tổng điểm P6", 6, 3),
        _inline("course_1", "checkbox", "Diễn tiến: Đau liên tục nền sóng nhẹ", 7, 2, infer=True),
        _inline("course_2", "checkbox", "Diễn tiến: Sóng nhọn trên nền liên tục", 7, 2, infer=True),
        _inline("course_3", "checkbox", "Diễn tiến: Từng cơn rời rạc", 7, 2, infer=True),
        _inline("course_4", "checkbox", "Diễn tiến: Dao động lên xuống", 7, 2, infer=True),
        _inline("pain_scale_score", "text", "Thước phân loại (0-38)", 7, 3),
    ]
    blocks["pain_record/p5_p7_scales_course"] = _block(
        "pain_record/p5_p7_scales_course",
        "Trang 5–7: Thang điểm VAS, Đặc tính P6 & Diễn tiến cơn đau",
        p5_p7_fields,
        mapping_hints=[
            "VAS (0-10): 'đau lúc này/hiện tại'->vas_current; 'đau nhất 4 tuần'->vas_max; 'trung bình 4 tuần'->vas_min. KHÔNG dùng vas_now/vas_score.",
            "P6 (0-5): 0=không bao giờ, 1=hiếm, 2=nhẹ/ít, 3=vừa/thường xuyên, 4=nhiều/mạnh, 5=rất mạnh.",
            "Diễn tiến T7 (chọn tối đa 1): liên tục nhẹ->course_1; nền liên tục+cơn nhọn->course_2; từng cơn hết thì bình thường->course_3; dao động->course_4.",
        ],
    )

    dn4_ids = [
        "dn4_burning", "dn4_painful_cold", "dn4_electric_shocks", "dn4_pins_needles",
        "dn4_tingling", "dn4_numbness", "dn4_itching",
        "dn4_hypoesthesia_touch", "dn4_hypoesthesia_prick", "dn4_brushing",
    ]
    crps_ids = [
        "crps_allodynia", "crps_hyperalgesia", "crps_skin_temp_diff", "crps_skin_colour_diff",
        "crps_swelling_asymmetry", "crps_sweating_asymmetry", "crps_decreased_movement",
        "crps_motor_symptoms", "crps_trophic_changes", "budapest_yes", "budapest_no",
    ]
    p8_p11_fields: List[Dict[str, Any]] = [_inline(f, "checkbox", f, 8, 2) for f in dn4_ids] + [
        _inline("dn4_score", "text", "Điểm DN4 (/10)", 8, 3),
    ] + [_inline(f, "checkbox", f, 9, 3) for f in crps_ids] + [
        _inline("budapest_result", "text", "Kết luận Budapest CRPS", 9, 3),
    ] + [_inline(f"beck_group_{c}", "beck_score", f"Beck BDI nhóm {c.upper()} (0-3)", 10 if c <= "g" else 11, 3, value_range=[0, 3]) for c in "abcdefghijklm"] + [
        _inline("beck_score", "text", "Tổng điểm Beck BDI (0-39)", 11, 3),
        _inline("beck_level", "text", "Mức độ trầm cảm Beck", 11, 3),
    ]
    blocks["pain_record/p8_p11_dn4_budapest_beck"] = _block(
        "pain_record/p8_p11_dn4_budapest_beck",
        "Trang 8–11: DN4, Budapest CRPS & Thang trầm cảm Beck BDI (A–M)",
        p8_p11_fields,
        mapping_hints=[
            "DN4: 'nóng rát'->dn4_burning; 'lạnh buốt'->dn4_painful_cold; 'như điện giật'->dn4_electric_shocks; 'kim châm/tê bì'->dn4_pins_needles; 'châm chích/ngứa ran'->dn4_tingling; 'tê mất cảm giác'->dn4_numbness; 'ngứa'->dn4_itching; 'giảm cảm giác chạm'->dn4_hypoesthesia_touch; 'giảm châm kim'->dn4_hypoesthesia_prick; 'đau khi cọ xát'->dn4_brushing.",
            "Beck BDI nhóm A-M: A=buồn, B=bi quan, C=thất bại, D=mất hứng thú, E=tội lỗi, F=bị trừng phạt, G=thất vọng bản thân, H=tự trách, I=khó quyết định, J=ngoại hình, K=khó làm việc, L=mệt mỏi, M=chán ăn. Mức độ: 0-3 không có, 4-7 nhẹ, 8-15 vừa, 16-39 nặng.",
        ],
    )

    p12_p15_fields: List[Dict[str, Any]] = [
        _inline("p12_physician", "text", "Bác sĩ khám cảm giác", 12, 3),
        _inline("p12_date", "date", "Ngày khám cảm giác", 12, 3),
        _inline("exam_time_p12", "text", "Giờ khám cảm giác", 12, 3),
        _inline("dermatome_desc", "text", "Mô tả sơ đồ Dermatome toàn thân", 12, 3),
        _inline("lateral_desc", "text", "Mô tả sơ đồ mặt nghiêng", 13, 3),
        _inline("focal_desc", "text", "Mô tả sơ đồ cảm giác cục bộ", 14, 3),
        _ref("pain.clinical_synthesis", "clinical_synthesis", 15, 2),
    ]
    for i in range(1, 9):
        p12_p15_fields.extend([
            _inline(f"treatment_name_{i}", "text", f"Phương pháp điều trị dòng {i}", 15, 2, scope="past"),
            _inline(f"treatment_date_{i}", "text", f"Thời điểm điều trị dòng {i}", 15, 2, scope="past"),
            _inline(f"treatment_duration_{i}", "text", f"Thời gian điều trị dòng {i}", 15, 2, scope="past"),
            _inline(f"treatment_tolerability_{i}", "text", f"Dung nạp / tác dụng phụ dòng {i}", 15, 3, scope="past"),
            _inline(f"treatment_effect_{i}", "text", f"Hiệu quả điều trị dòng {i}", 15, 2, scope="past"),
        ])
    blocks["pain_record/p12_p15_sensory_treatment_log"] = _block(
        "pain_record/p12_p15_sensory_treatment_log",
        "Trang 12–15: Sơ đồ cảm giác, Tóm tắt lâm sàng & Bảng điều trị (8 dòng)",
        p12_p15_fields,
        rules=["Bảng điều trị Trang 15: ghi MỌI phương pháp giảm đau đã thử (thuốc, mổ, VLTL, tiêm, châm cứu) dù có đỡ hay không, theo thứ tự thời gian."],
    )

    p16_p19_fields: List[Dict[str, Any]] = [
        _ref("pain.topographic_diagnostic", "topographic_diagnostic", 16, 2),
        _ref("pain.diagnostic_etiology", "diagnostic_etiology", 16, 2),
        _ref("pain.target_pain_location", "target_pain_location", 16, 2),
        _ref("pain.etiological_factors", "etiological_factors", 16, 2),
        _inline("etio_infectious", "text", "Căn nguyên nhiễm trùng", 16, 3),
        _inline("etio_traumatic", "text", "Căn nguyên chấn thương", 16, 3),
        _inline("etio_vascular", "text", "Căn nguyên mạch máu", 16, 3),
        _inline("etio_metabolic", "text", "Căn nguyên chuyển hóa", 16, 3),
        _inline("etio_inflammatory", "text", "Căn nguyên viêm nhiễm", 16, 3),
        _inline("etio_toxic", "text", "Căn nguyên nhiễm độc", 16, 3),
        _inline("etio_other", "text", "Căn nguyên khác", 16, 3),
        _inline("procedure_type", "text", "Tên thủ thuật can thiệp chỉ định", 17, 2, scope="plan"),
        _inline("procedure_level", "text", "Tầng / vị trí can thiệp (L4-L5...)", 17, 2, scope="plan"),
        _inline("block_type", "text", "Loại phong bế / Block", 17, 2, scope="plan"),
        _inline("procedure_side", "text", "Bên thực hiện (Trái/Phải/Hai bên)", 17, 2, scope="plan"),
        _inline("icd10_code", "text", "Mã ICD-10 thủ thuật", 17, 3, scope="present"),
        _inline("cpt_code", "text", "Mã CPT", 17, 3, scope="plan"),
        _inline("procedure_date", "date", "Ngày thực hiện thủ thuật (chỉ khi đã làm)", 17, 3, scope="present"),
        _inline("procedure_time", "text", "Giờ thực hiện thủ thuật", 17, 3, scope="present"),
        _inline("procedure_report", "text", "Tường trình thủ thuật", 17, 3, scope="present"),
        _inline("oral_benefits_risks", "checkbox", "Đã tư vấn lợi ích/nguy cơ", 17, 2, scope="plan"),
        _inline("admission_instructions", "checkbox", "Hướng dẫn nhập viện", 17, 3, scope="plan"),
        _inline("price_information", "checkbox", "Thông tin chi phí", 17, 3, scope="plan"),
        _inline("written_information", "checkbox", "Thông tin bằng văn bản", 17, 3, scope="plan"),
        _inline("neuro_superficial_skin", "checkbox", "Đau TK ngoại biên dưới da", 18, 2),
        _inline("neuro_troncular", "checkbox", "Đau thân/trục thần kinh", 18, 2),
        _inline("neuro_radicular", "checkbox", "Đau rễ thần kinh", 18, 2),
        _inline("neuro_medullar", "checkbox", "Đau trung ương tủy sống", 18, 2),
        _inline("neuro_supra_medullar", "checkbox", "Đau trên tủy / não", 18, 2),
        _inline("diag_patient_priority", "text", "Ưu tiên/mong muốn của bệnh nhân", 18, 2),
        _inline("diag_amelioration_rate", "text", "Mức độ cải thiện mong đợi", 18, 2),
        _inline("diag_specific_attitude", "text", "Thái độ với thuốc/điều trị đặc biệt", 18, 2),
        _ref("clinical.treatment_plan", "treatment_plan", 18, 1),
        _inline("diag_benefits", "text", "Lợi ích điều trị", 18, 2, scope="plan"),
        _inline("diag_success_rate", "text", "Tỷ lệ thành công đã tư vấn", 18, 2, scope="plan"),
        _inline("diag_risks", "text", "Nguy cơ/tai biến đã tư vấn", 18, 2, scope="plan"),
        _inline("patient_acceptance_yes", "checkbox", "Người bệnh đồng ý điều trị", 18, 2, scope="plan"),
        _inline("patient_acceptance_no", "checkbox", "Người bệnh từ chối", 18, 2, scope="plan"),
        _inline("doctor_signature_date", "date", "Ngày bác sĩ ký", 18, 3),
        _inline("doctor_sign_name", "text", "Họ tên bác sĩ ký", 18, 3),
    ]
    for n in range(1, 7):
        p16_p19_fields.extend([
            _inline(f"followup_{n}_date", "date", f"Tái khám lần {n}: Ngày khám", 19, 3, scope="plan"),
            _inline(f"followup_{n}_physician", "text", f"Tái khám lần {n}: Bác sĩ", 19, 3, scope="plan"),
            _inline(f"followup_{n}_next_step", "text", f"Tái khám lần {n}: Bước tiếp theo", 19, 3, scope="plan"),
            _inline(f"followup_{n}_next_app", "date", f"Tái khám lần {n}: Ngày hẹn tiếp", 19, 2 if n == 1 else 3, scope="plan"),
        ])
    blocks["pain_record/p16_p19_synthesis_plan_followup"] = _block(
        "pain_record/p16_p19_synthesis_plan_followup",
        "Trang 16–19: Căn nguyên, Thủ thuật, Định hướng & Tái khám",
        p16_p19_fields,
        rules=[
            "Thủ thuật MỚI CHỈ ĐỊNH (chưa thực hiện): chỉ điền procedure_type/level/block_type/side/treatment_plan/oral_benefits_risks; KHÔNG điền procedure_date, procedure_time, procedure_report.",
            "neuro_* (Trang 18): chỉ tích khi bác sĩ nêu rõ cấu trúc tổn thương thần kinh tương ứng.",
        ],
    )

    return blocks


SPECIALTY_EXTRA_RULES: Dict[str, List[str]] = {
    "03_truyen_nhiem": [
        "Chú ý bóc tách yếu tố dịch tễ: vùng dịch lưu hành, nguồn lây tiếp xúc, thời gian ủ bệnh và tiền sử tiêm phòng vào quá trình bệnh lý / tiền sử."
    ],
    "04_phu_khoa": [
        "Chú ý tiền sử kinh nguyệt, sản phụ khoa (PARA, chu kỳ kinh, khí hư, ra máu bất thường) và khám chuyên khoa phụ khoa vào mục bệnh ngoại khoa / tiền sử."
    ],
    "05_san_khoa": [
        "Chú ý tuổi thai, ngày dự kiến sinh, PARA, cơn co tử cung, tim thai, độ mở cổ tử cung và chỉ số Bishop vào quá trình bệnh lý / khám chuyên khoa."
    ],
    "06_so_sinh": [
        "Chú ý tuổi thai lúc sinh, chỉ số Apgar (1 phút, 5 phút), cân nặng lúc sinh, tình trạng khóc/thở ngay sau sinh và hồi sức sơ sinh."
    ],
    "07_tam_than": [
        "Chú ý biểu hiện tâm thần (định hướng lực, cảm xúc, tri giác, ảo giác, hoang tưởng, giấc ngủ, hành vi) khi ghi vào mục khám thần kinh / toàn thân."
    ],
    "08_da_lieu": [
        "Chú ý mô tả thương tổn căn bản da (sẩn, mụn nước, mảng hồng ban, vảy, vị trí phân bố) và triệu chứng cơ năng (ngứa, rát)."
    ],
    "09_huyet_hoc": [
        "Chú ý triệu chứng thiếu máu, xuất huyết, gan - lách - hạch to và tiền sử truyền máu / xét nghiệm huyết học."
    ],
    "11_bong": [
        "Chú ý tác nhân gây bỏng, thời điểm bị bỏng, diện tích (%) và độ sâu vết bỏng vào lý do vào viện / khám bệnh ngoại khoa."
    ],
    "12_ung_buou": [
        "Chú ý giai đoạn T-N-M, giải phẫu bệnh, tiền sử hóa trị / xạ trị / phẫu thuật u."
    ],
    "13_rang_ham_mat": [
        "Chú ý vị trí răng tổn thương, khớp cắn, vùng hàm mặt và xử trí nha khoa/phẫu thuật hàm mặt."
    ],
    "14_tai_mui_hong": [
        "Chú ý tổn thương màng nhĩ, hốc mũi, họng, thanh quản và vùng cổ."
    ],
    "16_ngoai_tru_rhm": [
        "Chú ý tổn thương răng - hàm - mặt cụ thể trong mục khám các bộ phận và xử trí nha khoa ngoại trú."
    ],
    "27_phcn": [
        "Chú ý mức độ khiếm khuyết vận động/ngôn ngữ/sinh hoạt hàng ngày (ADL), dụng cụ trợ giúp và mục tiêu/kế hoạch phục hồi chức năng."
    ],
    "28_phcn_nhi": [
        "Chú ý mốc phát triển vận động/tinh thần theo tuổi, khiếm khuyết chức năng và kế hoạch tập phục hồi chức năng cho trẻ."
    ],
    "29_ngoai_tru_phcn": [
        "Chú ý lượng giá chức năng vận động và bài tập/phác đồ phục hồi chức năng ngoại trú."
    ],
}


def select_blocks_for_moh_template(tid: str, tpl: Dict[str, Any]) -> List[Dict[str, Any]]:
    cfg = tpl.get("config", {})
    header_v = cfg.get("headerVariant", "standard")
    admin_v = cfg.get("adminVariant", "adult")
    mgmt_v = cfg.get("managementVariant", "inpatient")
    diag_v = cfg.get("diagnosisVariant", "internal")
    disch_v = cfg.get("dischargeVariant", "standard")
    summary_v = cfg.get("summaryVariant", "internal")

    selected: List[Dict[str, Any]] = []
    if header_v == "outpatient":
        selected.append({"block_id": "header_outpatient", "page": 1})
    elif header_v == "yhct":
        selected.append({"block_id": "header_yhct", "page": 1})
    else:
        selected.append({"block_id": "header_standard", "page": 1})

    if admin_v == "pediatric":
        selected.append({"block_id": "admin_pediatric", "page": 1})
    elif admin_v == "outpatient":
        selected.append({"block_id": "admin_outpatient", "page": 1})
    elif admin_v == "yhct":
        selected.append({"block_id": "admin_yhct", "page": 1})
    else:
        selected.append({"block_id": "admin_adult", "page": 1})

    if mgmt_v == "inpatient":
        selected.append({"block_id": "management_inpatient", "page": 1})

    if diag_v == "surgical":
        selected.append({"block_id": "diagnosis_surgical", "page": 1})
    elif diag_v == "yhct_dual":
        selected.append({"block_id": "diagnosis_yhct_dual", "page": 1})
    elif diag_v == "internal":
        selected.append({"block_id": "diagnosis_internal", "page": 1})

    if disch_v != "none":
        selected.append({"block_id": "discharge_standard", "page": 1})

    if summary_v == "outpatient":
        selected.append({"block_id": "outpatient_exam", "page": 1})
        selected.append({"block_id": "vitals_basic", "page": 1})
        selected.append({"block_id": "summary_outpatient", "page": 2})
    else:
        selected.append({"block_id": "history_common", "page": 2})
        if cfg.get("hasRelatedCharacteristicsTable"):
            selected.append({"block_id": "history_related_table", "page": 2})
        if cfg.get("hasGrowthHistory"):
            selected.append({"block_id": "history_growth_pediatric", "page": 2})
        selected.append({"block_id": "vitals_basic", "page": 2})
        vitals_fields = cfg.get("vitalsFields", [])
        if "chieuCao" in vitals_fields or "bmi" in vitals_fields:
            selected.append({"block_id": "vitals_extended", "page": 2})
        if admin_v == "pediatric" or tid in ("02_nhi_khoa", "06_so_sinh", "28_phcn_nhi"):
            selected.append({"block_id": "exam_organs_pediatric", "page": 2})
        else:
            selected.append({"block_id": "exam_organs_standard", "page": 2})
        if cfg.get("hasSurgicalBlock") or diag_v == "surgical":
            selected.append({"block_id": "exam_surgical", "page": 2})
        if cfg.get("hasTraditionalMedicine"):
            selected.append({"block_id": "exam_yhct", "page": 2})
        selected.append({"block_id": "summary_inpatient", "page": 3})

    return selected


def main() -> None:
    if not FG_REGISTRY_PATH.exists():
        raise FileNotFoundError(f"Không tìm thấy {FG_REGISTRY_PATH}")

    # 1. Core field catalog
    _write_json(CORE_DIR / "field_catalog.json", build_field_catalog())

    # 2. Reusable blocks
    blocks = build_all_blocks()
    for bid, bdata in blocks.items():
        _write_json(BLOCKS_DIR / f"{bid}.json", bdata)

    # 3. Templates & Registry from D:\Form Generating
    fg_reg = json.loads(FG_REGISTRY_PATH.read_text(encoding="utf-8"))
    new_registry_items: List[Dict[str, Any]] = []

    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    for item in fg_reg.get("templates", []):
        tid = item["id"]
        fg_tpl_path = FG_SCHEMAS_DIR / item["schemaFile"]
        fg_tpl = json.loads(fg_tpl_path.read_text(encoding="utf-8"))

        # Copy sample JSON to local src/forms/samples/
        fg_sample_path = FG_SCHEMAS_DIR / item["sampleFile"]
        local_sample_rel = f"samples/{tid}.sample.json"
        if fg_sample_path.exists():
            shutil.copy2(fg_sample_path, FORMS_DIR / local_sample_rel)

        layout_group = item.get("layoutGroup", "internal_standard")
        is_pain = tid == "30_benh_an_dau"
        is_yhct = bool(fg_tpl.get("config", {}).get("hasTraditionalMedicine"))

        policies = ["output_contract", "temporal_axis", "grounding_and_inference", "asr_error_handling"]
        if is_pain:
            policies.append("pain_scales_strict_scoring")
        if is_yhct:
            policies.append("yhct_terminology")

        if is_pain:
            block_refs = [
                {"block_id": "pain_record/p1_p2_admin_history"},
                {"block_id": "pain_record/p3_p4_pain_history_life"},
                {"block_id": "pain_record/p5_p7_scales_course"},
                {"block_id": "pain_record/p8_p11_dn4_budapest_beck"},
                {"block_id": "pain_record/p12_p15_sensory_treatment_log"},
                {"block_id": "pain_record/p16_p19_synthesis_plan_followup"},
            ]
        else:
            block_refs = select_blocks_for_moh_template(tid, fg_tpl)

        extra_rules = list(SPECIALTY_EXTRA_RULES.get(tid, []))
        if tid in ("21_mat_chan_thuong", "22_mat_ban_phan_truoc", "23_mat_day_mat", "24_mat_glocom", "25_mat_lac", "26_mat_tre_em"):
            extra_rules.append("Chú ý phân biệt mắt phải (MP) và mắt trái (MT), thị lực, nhãn áp và tổn thương nhãn cầu trong mục khám bệnh ngoại khoa / mắt.")

        tpl_v2: Dict[str, Any] = {
            "$schema": "MediAIFormTemplate/v2",
            "form_id": tid,
            "code": item.get("code", ""),
            "official_code": item.get("officialCode", ""),
            "title_vi": item.get("title", ""),
            "category": item.get("category", ""),
            "layout_group": layout_group,
            "render_engine": "pain_record_19p" if is_pain else "moh_standard",
            "data_shape": "flat" if is_pain else "nested",
            "prompt_profile": {
                "role_persona": f"Trợ lý AI Y tế Chuyên gia phụ trách biểu mẫu {item.get('title', tid)}",
                "policies": policies,
                "extra_rules": extra_rules,
                "few_shot_group": layout_group,
            },
            "blocks": block_refs,
            "custom_fields": [],
            "render_config": fg_tpl.get("config", {}),
        }
        if item.get("titleEn") or fg_tpl.get("titleEn"):
            tpl_v2["title_en"] = item.get("titleEn") or fg_tpl.get("titleEn")

        _write_json(TEMPLATES_DIR / f"{tid}.json", tpl_v2)

        new_registry_items.append({
            "id": tid,
            "code": item.get("code", ""),
            "officialCode": item.get("officialCode", ""),
            "title": item.get("title", ""),
            "category": item.get("category", ""),
            "layoutGroup": layout_group,
            "renderEngine": tpl_v2["render_engine"],
            "dataShape": tpl_v2["data_shape"],
            "featured": bool(item.get("featured", False)),
            "templateFile": f"templates/{tid}.json",
            "sampleFile": local_sample_rel,
            "description": item.get("description", ""),
        })

    _write_json(FORMS_DIR / "registry.json", {
        "$schema": "MediAIFormRegistry/v2",
        "version": "2.0.0",
        "circular": fg_reg.get("circular", ""),
        "templates": new_registry_items,
    })

    print(f"Generated spec in {FORMS_DIR}:")
    print(f"  - field_catalog fields: {len(build_field_catalog()['fields'])}")
    print(f"  - blocks: {len(blocks)}")
    print(f"  - templates: {len(new_registry_items)}")


if __name__ == "__main__":
    main()
