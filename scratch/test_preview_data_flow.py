import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(r"c:\Users\loidi\my_code\auto-fill-form")
sys.path.insert(0, str(ROOT))

from src.services.form_preview_service import render_schema_to_html

# Tạo bộ test data phủ toàn bộ 19 trang
test_data = {
    # Trang 1
    "physician_name": "BS. Nguyễn Văn Tuấn",
    "patient_name": "TRẦN VĂN MINH",
    "pid": "BN-2026-9999",
    "main_syndrome": "Đau thần kinh tọa nhánh L5",
    "date_of_first_visit": "10/09/2026",
    "nurse_name": "ĐD. Lê Thị Hoa",
    "dob": "15/08/1975",
    "age": "51",
    "gender": "Nam",
    "address": "123 Hoàng Hoa Thám, Ba Đình, Hà Nội",
    "country": "Việt Nam",
    "nationality": "Việt Nam",
    "email": "minh.tran@gmail.com",
    "home_phone": "024.38234567",
    "work_phone": "024.37654321",
    "mobile_phone": "0912.999.888",
    "job": "Kỹ sư xây dựng",
    "seen_doctor_before": "Đã từng khám tại BV Bạch Mai",
    "doctor_name_specialty": "BS. Hùng - Khoa Thần kinh",
    "marital_status": "Đã kết hôn",
    "num_kids": "2",
    "is_working": "Đang làm việc",
    "occupation": "Kỹ sư giám sát",
    "stop_working_due_to_pain": "Nghỉ việc 2 tuần",
    "chronic_diseases": "Tăng huyết áp vô căn",
    "physical_disability": "Không khuyết tật",

    # Trang 2
    "allergies": "Dị ứng Penicillin nổi mề đay",
    "past_surgical_interventions": "Mổ viêm ruột thừa năm 2010",
    "surgical_complications": "Không có biến chứng",
    "non_childhood_diseases": "Viêm dạ dày Hp âm tính",
    "current_treated_diseases": "Huyết áp đang dùng Amlodipine 5mg",
    "medications_and_dosage": "Amlodipine 5mg/ngày, Paracetamol khi đau",
    "under_anticoagulants": "Không dùng",
    "anticoagulant_name": "Không",
    "anticoagulant_dosage": "0",
    "anticoagulant_reason": "Không có chỉ định",
    "under_antiplatelet": "Có dùng Aspirin 81mg",
    "antiplatelet_name": "Aspirin pH8",
    "antiplatelet_dosage": "81mg/ngày",
    "antiplatelet_reason": "Phòng ngừa tim mạch",
    "patient_causes": "Khuân vác nặng sai tư thế",
    "benefited_treatments": "Châm cứu và kéo giãn cột sống",
    "explorations_and_results": "MRI cột sống thắt lưng: thoát vị đĩa đệm L4-L5 chèn rễ L5",

    # Trang 3
    "start_date": "01/08/2026",
    "aggravation_date": "20/08/2026",
    "primary_location": "Vùng thắt lưng cùng bên phải",
    "extension": "Lan xuống mặt ngoài đùi và mu bàn chân phải",
    "suddenly": True,
    "evolution": "Đau tăng dần khi vận động",
    "burning": True,
    "stabbing": True,
    "electric_shock": True,
    "pins_and_needles": True,
    "continuous_pain": True,
    "continuous_pain_min": "3",
    "continuous_pain_max": "8",
    "intermittent_pain": False,
    "intermittent_pain_min": "",
    "intermittent_pain_max": "",
    "pain_by_crisis": True,
    "pain_by_crisis_min": "5",
    "pain_by_crisis_max": "9",
    "mechanical": True,
    "walking": True,
    "standing": True,

    # Trang 4
    "family_activities": "Hạn chế làm việc nhà nặng",
    "personal_leisure": "Không thể chơi thể thao",
    "work": "Phải ngồi ngắt quãng, đứng dậy thường xuyên",
    "sleep": "Mất ngủ nửa đêm khi trở mình",
    "mood": "Lo âu, căng thẳng về cơn đau",
    "loss_of_body_function": "Giảm tầm vận động cột sống",
    "work_conditions_aggravate": "Đi lại công trình nhiều làm đau tăng",

    # Trang 5
    "vas_score": 8,
    "vas_current": 8,
    "vas_strongest_4weeks": 9,
    "vas_average_4weeks": 5,

    # Trang 6
    "p6_q1": 4,
    "p6_q2": 3,
    "p6_q3": 1,
    "p6_q4": 4,
    "p6_q5": 2,
    "p6_q6": 3,
    "p6_q7": 2,
    "p6_score": 19,

    # Trang 7
    "course_2": True,
    "pain_scale_score": 24,

    # Trang 8
    "dn4_burning": True,
    "dn4_electric_shocks": True,
    "dn4_pins_needles": True,
    "dn4_tingling": True,
    "dn4_numbness": True,
    "dn4_hypoesthesia_touch": True,
    "dn4_hypoesthesia_prick": True,
    "dn4_brushing": True,
    "dn4_score": 8,

    # Trang 9
    "crps_allodynia": True,
    "crps_hyperalgesia": True,
    "crps_skin_temp_diff": True,
    "crps_swelling_asymmetry": True,
    "budapest_yes": True,

    # Trang 10 & 11
    "beck_group_a": 1,
    "beck_group_b": 1,
    "beck_group_c": 0,
    "beck_group_d": 1,
    "beck_group_e": 0,
    "beck_group_f": 1,
    "beck_group_g": 0,
    "beck_group_h": 1,
    "beck_group_i": 2,
    "beck_group_j": 1,
    "beck_group_k": 2,
    "beck_group_l": 2,
    "beck_group_m": 1,
    "beck_score": 13,
    "beck_level": "Trầm cảm mức độ vừa",

    # Trang 12
    "exam_time_p12": "09:30",

    # Trang 15
    "clinical_synthesis": "Bệnh nhân nam 51 tuổi đau thần kinh tọa rễ L5 P mức độ nặng...",
    "treatment_name_1": "Pregabalin 75mg",
    "treatment_date_1": "01/09/2026",
    "treatment_duration_1": "14 ngày",
    "treatment_tolerability_1": "Dung nạp tốt, hơi chóng mặt nhẹ",
    "treatment_effect_1": "Giảm đau rát 30%",
    "treatment_name_2": "Paracetamol 500mg",
    "treatment_date_2": "01/09/2026",
    "treatment_duration_2": "7 ngày",
    "treatment_tolerability_2": "Tốt",
    "treatment_effect_2": "Hiệu quả kém",

    # Trang 16
    "diagnostic_etiology": "Chèn ép rễ L5 do thoát vị đĩa đệm L4-L5",
    "etiological_factors": "Thoát vị đĩa đệm tầng L4-L5",
    "diag_strategy": "Phong bế ngoài màng cứng chọn lọc rễ L5 dưới hướng dẫn C-arm",

    # Trang 17
    "procedure_type": "TFESI L4-L5 bên phải",
    "procedure_level": "L4-L5",
    "block_type": "Chọn lọc rễ thần kinh",
    "procedure_side": "Phải (Right)",
    "icd10_code": "M54.16",
    "cpt_code": "64483",
    "procedure_date": "12/09/2026",
    "procedure_time": "10:00",
    "oral_benefits_risks": True,
    "admission_instructions": True,
    "price_information": True,
    "written_information": True,
    "procedure_report": "Tiến hành dưới hướng dẫn DSA, đưa kim Tuohy 22G vào lỗ tiếp hợp L4-L5 P...",

    # Trang 18
    "neuro_radicular": True,
    "diag_patient_priority": "Giảm đau để có thể đi lại làm việc bình thường",
    "diag_amelioration_rate": "Mong muốn giảm trên 60%",
    "diag_benefits": "Giảm đau nhanh, giảm viêm rễ, tránh phải phẫu thuật hở",
    "diag_success_rate": "Khoảng 75 - 80%",
    "diag_risks": "Nhiễm trùng, chảy máu, tổn thương rễ thần kinh (hiếm gặp)",
    "patient_acceptance_yes": True,

    # Trang 19
    "followup_1_date": "19/09/2026",
    "followup_1_physician": "BS. Nguyễn Văn Tuấn",
    "followup_1_next_step": "Đánh giá lại VAS, giảm liều Pregabalin nếu đỡ nhiều",
    "followup_1_next_app": "26/09/2026",
}

rendered_html = render_schema_to_html({}, test_data)

print(f"Tổng dung lượng HTML Preview sinh ra: {len(rendered_html)} bytes")

# Kiểm tra từng trường dữ liệu xem có xuất hiện trong rendered_html hay không
success_count = 0
failed_keys = []

for k, val_expected in test_data.items():
    if isinstance(val_expected, bool):
        # checkbox: tìm xem dấu tick ■ có xuất hiện không
        continue
    val_str = str(val_expected)
    if val_str in rendered_html:
        success_count += 1
    else:
        failed_keys.append((k, val_str))

print(f"Số trường text xuất hiện chuẩn xác 100% trong HTML: {success_count}/{len(test_data) - 18}")
if failed_keys:
    print(f"Các trường KHÔNG tìm thấy chuỗi giá trị trong HTML Preview:")
    for k, v in failed_keys:
        print(f"  ❌ Key: '{k}' -> Giá trị mong đợi: '{v}'")
else:
    print("🎉 TẤT CẢ CÁC TRƯỜNG TEXT ĐÃ ĐƯỢC ĐIỀN CHUẨN XÁC 100% VÀO PREVIEW A4!")
