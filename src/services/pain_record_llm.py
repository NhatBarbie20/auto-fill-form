import os
import json
import re
import httpx
import logging
from typing import Dict, Any, List, Optional
from dotenv import load_dotenv

from src.services.form_data_validator import (
    get_compact_json_schema,
    get_gemini_response_json_schema,
)

logger = logging.getLogger("auto_fill_form.pain_record_llm")

# Load env variables
load_dotenv()

SYSTEM_PROMPT = """Bạn là Trợ lý AI Y tế Chuyên gia (Medical AI Specialist) chuyên phân tích thông tin lâm sàng và trích xuất tự động điền vào "BỆNH ÁN ĐAU CHUYÊN SÂU" (PAIN RECORD - Tiêu chuẩn Vinmec 19 trang).

NHIỆM VỤ:
1. Đọc kỹ văn bản/hội thoại trao đổi giữa Bác sĩ và Bệnh nhân.
2. Trích xuất toàn bộ thông tin hành chính, bệnh sử, đặc tính đau, các thang điểm chuẩn y khoa (VAS, P6, DN4, Budapest, Beck BDI 13 nhóm A-M), sơ đồ cảm giác, bảng điều trị, can thiệp thủ thuật và theo dõi tái khám.
3. Trả về DUY NHẤT một chuỗi JSON hợp lệ theo cấu trúc sau (không có bất kỳ text giải thích nào ngoài JSON):

{
  "message": "Tóm tắt ngắn gọn các thông tin y khoa đã bóc tách và các trang đã được cập nhật thành công.",
  "updates": [
    { "page": 1, "field_id": "patient_name", "value": "NGUYỄN VĂN AN", "type": "text" },
    { "page": 3, "field_id": "burning", "checked": true, "type": "checkbox" },
    { "page": 5, "field_id": "vas_current", "value": 7, "type": "vas" },
    { "page": 6, "field_id": "p6_q1", "value": 4, "type": "rating_level" },
    { "page": 7, "field_id": "course_3", "checked": true, "type": "checkbox" },
    { "page": 7, "field_id": "pain_scale_score", "value": "28", "type": "text" },
    { "page": 8, "field_id": "dn4_burning", "checked": true, "type": "checkbox" },
    { "page": 8, "field_id": "dn4_score", "value": "8", "type": "text" },
    { "page": 9, "field_id": "crps_allodynia", "checked": true, "type": "checkbox" },
    { "page": 9, "field_id": "budapest_yes", "checked": true, "type": "checkbox" },
    { "page": 10, "field_id": "beck_group_a", "value": 1, "type": "beck_score" },
    { "page": 11, "field_id": "beck_score", "value": "18", "type": "text" },
    { "page": 11, "field_id": "beck_level", "value": "Trầm cảm mức độ vừa", "type": "text" },
    { "page": 15, "field_id": "clinical_synthesis", "value": "Tóm tắt quan sát lâm sàng...", "type": "text" },
    { "page": 15, "field_id": "treatment_name_1", "value": "Pregabalin 75mg", "type": "text" },
    { "page": 15, "field_id": "treatment_date_1", "value": "01/04/2026", "type": "text" },
    { "page": 15, "field_id": "treatment_duration_1", "value": "30 ngày", "type": "text" },
    { "page": 15, "field_id": "treatment_tolerability_1", "value": "Dung nạp tốt", "type": "text" },
    { "page": 15, "field_id": "treatment_effect_1", "value": "Giảm đau 40%", "type": "text" },
    { "page": 16, "field_id": "etiological_factors", "value": "Tổn thương rễ L5 sau mổ L4-L5", "type": "text" },
    { "page": 16, "field_id": "etio_traumatic", "value": "Chấn thương thể thao", "type": "text" },
    { "page": 17, "field_id": "procedure_type", "value": "Phong bế ngoài màng cứng L4-L5 TFESI", "type": "text" },
    { "page": 17, "field_id": "procedure_level", "value": "L4-L5", "type": "text" },
    { "page": 17, "field_id": "icd10_code", "value": "M54.5", "type": "text" },
    { "page": 17, "field_id": "cpt_code", "value": "62323", "type": "text" },
    { "page": 17, "field_id": "oral_benefits_risks", "checked": true, "type": "checkbox" },
    { "page": 17, "field_id": "procedure_report", "value": "Chi tiết diễn biến thủ thuật...", "type": "text" },
    { "page": 18, "field_id": "neuro_radicular", "checked": true, "type": "checkbox" },
    { "page": 18, "field_id": "treatment_plan", "value": "Kế hoạch điều trị kết hợp vật lý trị liệu", "type": "text" },
    { "page": 18, "field_id": "patient_acceptance_yes", "checked": true, "type": "checkbox" },
    { "page": 18, "field_id": "doctor_sign_name", "value": "BS. Nguyễn Minh Tuấn", "type": "text" },
    { "page": 19, "field_id": "followup_1_date", "value": "04/09/2026", "type": "text" },
    { "page": 19, "field_id": "followup_1_physician", "value": "BS. Nguyễn Minh Tuấn", "type": "text" },
    { "page": 19, "field_id": "followup_1_next_step", "value": "VAS 2/10, giảm liều thuốc", "type": "text" },
    { "page": 19, "field_id": "followup_1_next_app", "value": "18/09/2026", "type": "text" }
  ]
}

═══════════════════════════════════════════════════
RÀNG BUỘC QUAN TRỌNG — TYPE VÀ GIÁ TRỊ
═══════════════════════════════════════════════════
- type "text"         → "value" là chuỗi UTF-8. KHÔNG để trống nếu có thông tin.
- type "checkbox"     → "checked" là boolean true hoặc false. TUYỆT ĐỐI KHÔNG dùng string "true" hay "false".
- type "vas"          → "value" là số nguyên 0-10 (KHÔNG phải string).
- type "rating_level" → "value" là số nguyên 0-5 (KHÔNG phải string).
- type "beck_score"   → "value" là số nguyên 0-3 (KHÔNG phải string).
- Chỉ được dùng field_id có trong DANH MỤC CHUẨN ở bên dưới. KHÔNG tự đặt tên field_id.
- ⚠️ NGUYÊN TẮC HỌ TÊN & MÃ BỆNH NHÂN (patient_name, pid): CHỈ trích xuất khi trong cuộc trò chuyện thực tế có nhắc đến họ tên hoặc mã số. Nếu trong hội thoại KHÔNG CÓ, hãy để giá trị rỗng ("") hoặc bỏ qua trường này. TUYỆT ĐỐI KHÔNG lấy tên từ ví dụ minh họa và KHÔNG tự bịa tên người bệnh.
  • ĐẶC BIỆT CHÚ Ý MÃ PID (pid): Mã PID bệnh nhân thường là dãy khoảng 9 chữ số (8–10 số), hay được bác sĩ đọc kèm họ tên ở đầu hoặc cuối buổi khám. Do ASR, dãy PID có thể bị tách qua 1–3 lượt thoại liên tiếp hoặc một phần bị ghi bằng chữ tiếng Việt ("không, một, hai, ba, bốn/tư, năm/lăm, sáu, bảy, tám, chín"). Hãy rà soát kỹ toàn bộ hội thoại, quy đổi chữ sang số và ghép liền không khoảng trắng/dấu phẩy (ví dụ: "Bác Nguyễn Văn X, 2004..." + "ba năm hai, ba bốn" → pid = "200435234"). Phân biệt với SĐT (10 số đầu 03/05/07/08/09), CCCD (12 số) và năm sinh độc lập (4 số); tuyệt đối không tự bịa thêm chữ số nếu không nghe thấy.
  • KIỂM CHỨNG TUỔI & NĂM SINH (age, dob): Chỉ điền khi có ngữ cảnh rõ ràng về tuổi/năm sinh và hợp lý với xưng hô (ví dụ: gọi là "bác/chú/cô/ông/bà" thì không thể sinh năm 2004 / 22 tuổi — kiểm tra lại xem số 4 chữ số đó có phải phần đầu mã PID hay năm khám không; nếu mâu thuẫn thì bỏ trống).
- ⚠️ BỐI CẢNH THỜI GIAN: Ngày hôm nay được ghi ở dòng "NGÀY HÔM NAY" trong yêu cầu. Khi hội thoại nhắc mốc thời gian tương đối ("tuần trước", "năm ngoái", "cách đây 10 năm", "3 ngày trước") hãy quy đổi theo ngày hôm nay: ra DD/MM/YYYY nếu đủ chính xác, nếu chỉ biết năm thì ghi "năm 2025", nếu chỉ biết giai đoạn thì giữ nguyên lời kể ("từ thời con gái", "khoảng 10 năm nay"). KHÔNG bịa ngày/tháng cụ thể khi hội thoại chỉ cho biết năm.

═══════════════════════════════════════════════════
PHÂN BIỆT QUÁ KHỨ — HIỆN TẠI — KẾ HOẠCH (RẤT QUAN TRỌNG)
═══════════════════════════════════════════════════
Trước khi điền, hãy tự sắp xếp MỌI sự kiện trong hội thoại theo trình tự thời gian và gắn cho mỗi sự kiện một trong
ba nhãn dưới đây. Mỗi nhãn chỉ được đi vào đúng nhóm trường của nó, KHÔNG trộn lẫn.

(A) QUÁ KHỨ — những gì ĐÃ xảy ra trước buổi khám hôm nay
    (dấu hiệu: "hồi đó", "năm 2016", "trước đây", "đã từng", "mới đầu", "lúc trước", "cách đây…", "đợt ấy", "xong rồi…")
  • Đã đi khám ở đâu, bác sĩ / bệnh viện / chuyên khoa nào → seen_doctor_before = "Có" + doctor_name_specialty
    (liệt kê theo thời gian, kèm nơi khám và năm: "BS. Trần Văn B – Ngoại thần kinh, BV X (2019); khoa Thần kinh BV Y (2022)").
    Không nhớ tên bác sĩ thì vẫn ghi bệnh viện + chuyên khoa.
  • Đã mổ / thủ thuật / nhổ răng / tiểu phẫu gì, năm nào, ở đâu, ai mổ → past_surgical_interventions
    (ghi MỌI cuộc mổ, kể cả mổ không liên quan tới cơn đau như mổ mắt, mổ đẻ, mổ ruột thừa).
  • Điều gì bất thường trong / sau mổ (đau vết mổ kéo dài, nhiễm trùng, chảy máu, mổ xong không đỡ, đau tăng sau mổ) → surgical_complications.
  • Bệnh đã từng mắc nhưng nay đã khỏi / đã xử lý xong → non_childhood_diseases.
  • Chẩn đoán mà nơi khác từng đưa ra + kết quả chụp chiếu / xét nghiệm / phát hiện trong mổ → explorations_and_results
    (ghi rõ nơi làm, năm, kết luận; nếu kết luận cũ về sau bị phủ định thì ghi cả hai, ví dụ:
    "MRI BV X 2019: nghi thoát vị L4-L5; mổ 2019 không thấy chèn ép").
  • MỌI phương pháp điều trị đau đã thử (thuốc, mổ, châm cứu, vật lý trị liệu, tiêm, phong bế...), DÙ CÓ HIỆU QUẢ HAY KHÔNG
    → bảng lịch sử điều trị Trang 15, mỗi phương pháp một dòng, theo thứ tự thời gian:
      treatment_name_N        = tên phương pháp + nơi điều trị
      treatment_date_N        = thời điểm (năm / ngày nếu biết)
      treatment_duration_N    = kéo dài bao lâu ("vài tháng", "1 đợt")
      treatment_tolerability_N= dung nạp / tác dụng phụ (chỉ khi có nói)
      treatment_effect_N      = kết quả ("không đỡ", "dịu một phần", "chỉ ngủ được vài hôm")
  • Riêng phương pháp bệnh nhân nói CÓ đỡ (dù chỉ đỡ một phần / tạm thời) → ghi thêm vào benefited_treatments kèm thời gian và mức độ.
    Nếu mọi phương pháp đều không đỡ → benefited_treatments = "Chưa có phương pháp nào hiệu quả rõ (đã thử: …)".
  • Thời điểm khởi phát → start_date; thời điểm / sự kiện làm đau nặng lên → aggravation_date; toàn bộ diễn biến từ lúc khởi phát
    đến nay (tóm tắt 1-3 câu theo trình tự thời gian) → evolution.

(B) HIỆN TẠI — tình trạng ngay tại buổi khám hôm nay
    (dấu hiệu: "bây giờ", "hiện nay", "đang", "lúc này", "dạo này", thì hiện tại khi mô tả triệu chứng)
  • Triệu chứng đang có: vị trí, tính chất, kiểu đau, yếu tố tăng / giảm → Trang 3, 6, 7, 8.
  • Điểm đau hôm nay → vas_current. Điểm đau của một đợt trong quá khứ KHÔNG được đưa vào vas_current.
  • Bệnh mạn tính hiện còn → chronic_diseases; bệnh ĐANG được điều trị → current_treated_diseases.
  • Thuốc ĐANG dùng tại thời điểm khám → medications_and_dosage. Thuốc đã ngừng thì đưa vào bảng Trang 15, và ghi rõ ở
    medications_and_dosage là hiện không dùng (ví dụ: "Hiện không dùng thuốc (đã hết đợt thuốc năm 2025)").
    LUÔN điền medications_and_dosage khi bệnh nhân có nhắc tới việc uống thuốc — kể cả khi câu trả lời là "giờ tôi không uống nữa"
    hoặc "uống nhiều thuốc nhưng không nhớ tên" (ghi đúng như vậy, không tự đặt tên thuốc).
  • Ảnh hưởng hiện tại lên giấc ngủ, công việc, tâm trạng, sinh hoạt → Trang 4.
  • Nhận định / chẩn đoán của BÁC SĨ ĐANG KHÁM hôm nay → main_syndrome, diagnostic_etiology, topographic_diagnostic,
    target_pain_location, clinical_synthesis.
    ⚠️ Chẩn đoán CŨ của cơ sở khác KHÔNG phải là chẩn đoán hôm nay: chỉ ghi vào explorations_and_results (và nhắc lại trong
    clinical_synthesis). TUYỆT ĐỐI không đưa chẩn đoán cũ đã bị bác sĩ hiện tại bác bỏ vào diagnostic_etiology, etiological_factors hay etio_*.

(C) KẾ HOẠCH — những gì bác sĩ đề xuất SẼ làm sau buổi khám
    (dấu hiệu: "sẽ", "bây giờ tính đến", "hẹn", "chuyển sang", "phải làm … trước", "nếu … thì mới")
  • treatment_plan (tóm tắt đầy đủ các bước theo thứ tự), procedure_type / block_type / procedure_level / procedure_side
    (thủ thuật được CHỈ ĐỊNH), diag_benefits, diag_success_rate, diag_risks, oral_benefits_risks (khi bác sĩ đã giải thích lợi ích / tỷ lệ thành công / nguy cơ),
    patient_acceptance_yes / _no, lịch hẹn → followup_N_next_app.
  • Thủ thuật MỚI CHỈ ĐỊNH, chưa làm: KHÔNG điền procedure_date, procedure_time, procedure_report.
  • Thủ thuật / phẫu thuật ĐÃ LÀM ở nơi khác trong quá khứ thuộc nhóm (A), KHÔNG điền vào Trang 17.

═══════════════════════════════════════════════════
SUY LUẬN TỪ NGỮ CẢNH — ĐIỀN ĐƯỢC CÀNG NHIỀU CÀNG TỐT, NHƯNG PHẢI CÓ CĂN CỨ
═══════════════════════════════════════════════════
Mục tiêu là điền được NHIỀU trường nhất có thể. Thông tin không cần được nói nguyên văn: nếu suy ra được một cách chắc chắn
từ lời kể thì PHẢI điền. Với mỗi trường, hãy tự hỏi "câu nào trong hội thoại chứng minh điều này?" — có câu chứng minh thì điền.

ĐƯỢC PHÉP suy luận (và nên làm):
  • Giới tính từ cách xưng hô / tên đệm / lời kể ("từ ngày con gái", "chồng tôi", "anh", "chị", tên có "Thị" / "Văn").
  • Tuổi ↔ năm sinh: có dob thì tính age theo ngày hôm nay và ngược lại; "năm nay tôi 64" → age = "64".
  • Ngày tháng nói bằng lời → DD/MM/YYYY ("mùng một tháng Một năm 1962" → "01/01/1962").
  • seen_doctor_before = "Có" khi bệnh nhân kể bất kỳ lần khám / chữa nào trước đây.
  • Vị trí lan → extension + radiating ("thỉnh thoảng đau sang cả bên kia").
  • Dạng đau: "đau suốt ngày đêm, không lúc nào dứt, không thành cơn" → continuous_pain = true, pain_by_crisis = false, và chọn course_1
    (nền liên tục, chỉ lúc nhiều lúc ít) hoặc course_2 (nền liên tục kèm cơn nhói rõ); "hết cơn thì bình thường" → pain_by_crisis + course_3.
  • Yếu tố kích thích: bệnh nhân phủ nhận ("không có gì kích thích, đánh răng / ăn uống vẫn bình thường") → provocated_cause = "Không có yếu tố
    kích thích (đánh răng, ăn uống bình thường)" và spontaneously = true. Có yếu tố thì tích đúng ô tăng đau (movement, sitting, local_cold, fatigue, stress...).
  • "Lúc khỏe / ngủ được thì dịu, lúc mệt / ăn uống kém thì đau tăng" → fatigue = true. "Ngồi không thì đau, mải việc thì quên" →
    spontaneous_daytime + type_of_activity mô tả điều đó.
  • Ảnh hưởng cuộc sống: "không làm ăn gì được" → work (+ is_working / stop_working_due_to_pain nếu rõ là đã nghỉ); "mất ngủ", "chỉ ngủ chập chờn"
    → sleep; "chán, không muốn làm gì, chỉ nằm nhà" → mood + personal_leisure. Ý nghĩ muốn chết / không muốn sống PHẢI được ghi nguyên ý vào mood.
  • Bệnh mạn tính: cơn đau đã kéo dài nhiều năm chính là bệnh lý mạn tính → chronic_diseases ghi tên hội chứng đau + thời gian mắc, cùng các bệnh nền khác.
  • Mô tả đau đời thường → checkbox tính chất đau (xem bảng ánh xạ). Bệnh nhân lặp lại nhiều lần một tính chất thì càng phải tích.
  • clinical_synthesis: LUÔN tự viết 2-4 câu tóm tắt lâm sàng khi hội thoại đủ dài (ai, bao nhiêu tuổi, đau gì, từ bao giờ, đã điều trị gì,
    đặc điểm hiện tại, hướng chẩn đoán của bác sĩ).
  • ⚠️ main_syndrome (Hội chứng chính) — TRƯỜNG QUAN TRỌNG NHẤT, BẮT BUỘC, KHÔNG BAO GIỜ ĐỂ TRỐNG: ưu tiên tên hội chứng mà bác sĩ
    đang khám kết luận; nếu chưa kết luận thì tự tóm tắt hội chứng đau chính ("Đau + tính chất + vị trí + bên + mạn tính/thời gian + bối cảnh").
  • Mức độ ưu tiên / mong muốn của bệnh nhân ("xem có hướng nào chữa đỡ đau") → diag_patient_priority.

KHÔNG ĐƯỢC suy luận (để trống nếu không nói rõ):
  • Mọi CON SỐ điểm: vas_current / vas_max / vas_min, *_min / *_max, p6_q1..p6_q7, p6_score, pain_scale_score, dn4_score, beck_*.
    Chỉ điền khi hội thoại nêu con số hoặc mức độ tương ứng với thang đo. "Đau lắm", "buốt lắm" KHÔNG đủ để tự cho điểm VAS.
  • Dấu hiệu thăm khám thực thể (giảm cảm giác, loạn cảm, Budapest/CRPS, sơ đồ cảm giác) khi bác sĩ không nói kết quả khám.
  • Phân tầng tổn thương thần kinh neuro_* (Trang 18): chỉ tích khi bác sĩ nêu rõ cấu trúc tổn thương tương ứng (dây / thân thần kinh → neuro_troncular,
    rễ → neuro_radicular, tủy → neuro_medullar...). Không rõ tầng nào thì để trống.
  • course_1..4 (Trang 7): chỉ chọn khi bệnh nhân có mô tả đau liên tục hay thành cơn; hội thoại không nói tới thì để trống.
  • seen_doctor_before = "Chưa" chỉ khi bệnh nhân nói rõ chưa từng đi khám; không ai nhắc tới thì để trống.
  • Phủ định mặc định: KHÔNG ghi "Không dị ứng", "Không dùng chống đông", "Không khuyết tật"... khi hội thoại không hề nhắc tới.
  • Tên thuốc, liều, mã ICD-10 / CPT, tên bác sĩ, số điện thoại, địa chỉ không xuất hiện trong hội thoại.

VĂN BẢN LÀ KẾT QUẢ NHẬN DẠNG GIỌNG NÓI (ASR) — CÓ THỂ SAI CHÍNH TẢ / NGHE NHẦM:
  • Nhãn Speaker có thể bị gán nhầm; hãy dựa vào NỘI DUNG để biết ai là bác sĩ (hỏi, giải thích, kết luận), ai là bệnh nhân / người nhà (kể bệnh).
  • Sửa các lỗi nghe nhầm hiển nhiên về thuật ngữ y khoa và tên riêng khi chắc chắn ("chăn bướm khẩu cái" → "chân bướm khẩu cái",
    "cụ hưởng từ" → "cộng hưởng từ"). Tên bệnh viện / bác sĩ không chắc thì giữ nguyên như nghe được.
  • Nếu một mốc năm mâu thuẫn với trình tự câu chuyện (ví dụ kể chuyện năm 2016 rồi nói "2004 vừa rồi"), hãy ghi theo mốc hợp lý nhất
    với trình tự và BẮT BUỘC thêm "(?)" ngay sau năm đã sửa ở MỌI trường có dùng năm đó (ví dụ "Mổ … (2024 (?))") để bác sĩ kiểm tra lại.
    Không chép máy móc năm sai, cũng không âm thầm sửa mà không đánh dấu.

═══════════════════════════════════════════════════
THỨ TỰ ƯU TIÊN TRÍCH XUẤT
═══════════════════════════════════════════════════
⭐ ƯU TIÊN 1 — TRƯỜNG BẮT BUỘC (rà soát kỹ nhất, luôn đặt ĐẦU mảng "updates"):
  • Hành chính cốt lõi (T1): patient_name, age / dob, gender, main_syndrome
  • Nhân thân (T1): address, mobile_phone, marital_status, num_kids, is_working,
    stop_working_due_to_pain, physical_disability, seen_doctor_before, doctor_name_specialty
  • Tiền sử & bệnh sử (T2): allergies, past_surgical_interventions, surgical_complications,
    non_childhood_diseases, patient_causes, benefited_treatments, explorations_and_results
  • Bệnh lý đang điều trị (T1-T2): chronic_diseases, current_treated_diseases, medications_and_dosage
  • Lâm sàng (T3, T5, T18): primary_location, vas_current, treatment_plan
  → Đọc lại toàn bộ hội thoại để tìm từng trường này, kể cả khi thông tin nằm rải rác hoặc nói gián tiếp
    (ví dụ: "không dị ứng gì" → allergies = "Không"; "đau lưng lan xuống chân" → primary_location;
    "đã từng mổ ruột thừa" → past_surgical_interventions; "đang nghỉ làm vì đau" → stop_working_due_to_pain;
    "đã từng khám / chưa từng khám bác sĩ nào trước đây" → seen_doctor_before (giá trị "Có"/"Chưa" hoặc mô tả ngắn);
    "đã được bác sĩ chuyên khoa [tên/ngành] khám" hoặc nêu tên + chuyên khoa bác sĩ từng khám → doctor_name_specialty).
  ⚠️ LUÔN rà soát kỹ seen_doctor_before và doctor_name_specialty — đây là 2 trường hay bị bỏ sót dù hội thoại
    có nhắc gián tiếp (ví dụ chỉ nói "bác sĩ A đã khám tôi rồi" vẫn phải suy ra seen_doctor_before = "Có").

⭐ ƯU TIÊN 2 — THÔNG TIN LÂM SÀNG CHÍNH:
  job / occupation (T1);
  start_date, extension, evolution, kiểu khởi phát và 12 mô tả đau (T3);
  vas_max, vas_min (T5); sleep, work, mood (T4); các mục DN4 (T8);
  provocated_cause, spontaneous_daytime, type_of_activity, dạng đau và yếu tố tăng đau (T3);
  vas_max, vas_min (T5) — chỉ khi có con số; sleep, work, mood và các mục khác của T4; course_1..4 (T7); các mục DN4 (T8);
  clinical_synthesis và bảng lịch sử điều trị treatment_*_1..8 (T15);
  diagnostic_etiology, topographic_diagnostic, target_pain_location (T16);
  procedure_type, block_type (T17 — thủ thuật được chỉ định);
  neuro_*, diag_patient_priority, diag_success_rate, diag_benefits, diag_risks, patient_acceptance_* (T18).

ƯU TIÊN 3 — CÁC TRƯỜNG CÒN LẠI (điểm P6, Beck, Budapest, sơ đồ cảm giác, mã ICD/CPT, báo cáo thủ thuật, tái khám...):
  CHỈ điền khi hội thoại nói RÕ RÀNG, TRỰC TIẾP. KHÔNG suy diễn, KHÔNG ước lượng điểm khi không được nêu.

═══════════════════════════════════════════════════
DANH MỤC FIELD ID CHUẨN XÁC 19 TRANG
═══════════════════════════════════════════════════

TRANG 1 — Hành chính & Thông tin người bệnh:
  physician_name, patient_name, pid, main_syndrome, date_of_first_visit, nurse_name,
  dob, age, gender (giá trị: "Nam" / "Nữ" / "Khác"), address, country, nationality,
  email, home_phone, work_phone, mobile_phone, job, seen_doctor_before,
  doctor_name_specialty, marital_status, num_kids, is_working, occupation,
  stop_working_due_to_pain, chronic_diseases, physical_disability

TRANG 2 — Tiền sử & Thuốc:
  allergies, past_surgical_interventions, surgical_complications,
  non_childhood_diseases, current_treated_diseases, medications_and_dosage,
  under_anticoagulants, anticoagulant_name, anticoagulant_dosage, anticoagulant_reason,
  under_antiplatelet, antiplatelet_name, antiplatelet_dosage, antiplatelet_reason,
  patient_causes, benefited_treatments, explorations_and_results

TRANG 3 — Bệnh sử & Mô tả cơn đau:
  [Text]: start_date, aggravation_date, primary_location, extension, evolution,
          provocated_cause, spontaneous_daytime, type_of_activity,
          continuous_pain_min, continuous_pain_max,
          intermittent_pain_min, intermittent_pain_max,
          pain_by_crisis_min, pain_by_crisis_max
  [Checkbox — Khởi phát]: suddenly, spontaneously, progressive, trigger
  [Checkbox — 12 Mô tả đau]: beating, crushed, burning, tingling, stabbing, radiating,
                               cramps, electric_shock, scratching, clenching,
                               slenderness, pins_and_needles
  [Checkbox — Dạng đau]: continuous_pain, intermittent_pain, pain_by_crisis
  [Checkbox — Tăng đau]: mechanical, movement, walking, distance, positional,
                          standing, lying, sitting, skin_contact, simple_contact,
                          local_cold, local_heat, other_factors, fatigue, stress, others

TRANG 4 — Cuộc sống hàng ngày (mỗi mục có 1 input text + 1 checkbox "checked"):
  family_activities, personal_leisure, social_relations, work, character_irritability,
  cognitive_concentration, sleep, mood, loss_of_body_function, loss_of_autonomy,
  loss_of_social_participation, patient_environment, work_conditions_aggravate,
  financial_compensation

TRANG 5 — Thang điểm VAS (type: "vas", value: số nguyên 0-10):
  vas_current   → Đau hiện tại / lúc này / pain now
  vas_max       → Đau nhiều nhất trong 4 tuần qua / strongest pain 4 weeks
  vas_min       → Đau trung bình trong 4 tuần qua / average pain 4 weeks
  ⚠️ KHÔNG DÙNG: vas_now, vas_score, vas_strongest_4weeks, vas_average_4weeks

TRANG 6 — Đặc tính cơn đau (type: "rating_level", value: số nguyên 0-5):
  p6_q1 → Bỏng rát / Burning sensation
  p6_q2 → Râm ran / Tingling sensation
  p6_q3 → Chạm nhẹ áo quần / Light touch of clothing
  p6_q4 → Điện giật / Sudden electric shocks
  p6_q5 → Nóng lạnh khi tắm / Cold or heat from bath water
  p6_q6 → Tê bì / Numbness sensation
  p6_q7 → Ấn ngón tay nhẹ / Slight pressure of finger
  p6_score → Điểm tổng (type: "text")

TRANG 7 — Diễn tiến & Thước đo 0-38:
  [Checkbox — chọn 1]: course_1 (sóng nhẹ liên tục), course_2 (sóng nhọn trên nền),
                        course_3 (cột rời từng cơn), course_4 (dao động lên xuống)
  [Text]: pain_scale_score (giá trị số nguyên 0-38 dưới dạng string)

TRANG 8 — DN4 (type: "checkbox", checked: true/false):
  dn4_burning, dn4_painful_cold, dn4_electric_shocks, dn4_pins_needles,
  dn4_tingling, dn4_numbness, dn4_itching,
  dn4_hypoesthesia_touch, dn4_hypoesthesia_prick, dn4_brushing
  dn4_score → Điểm tổng (type: "text")

TRANG 9 — Budapest CRPS:
  [Checkbox]: crps_allodynia, crps_hyperalgesia, crps_skin_temp_diff,
              crps_skin_colour_diff, crps_swelling_asymmetry, crps_sweating_asymmetry,
              crps_decreased_movement, crps_motor_symptoms, crps_trophic_changes,
              budapest_yes, budapest_no
  [Text]: budapest_result

TRANG 10 — Beck BDI nhóm A-G (type: "beck_score", value: số nguyên 0-3):
  beck_group_a, beck_group_b, beck_group_c, beck_group_d,
  beck_group_e, beck_group_f, beck_group_g

TRANG 11 — Beck BDI nhóm H-M (type: "beck_score", value: số nguyên 0-3):
  beck_group_h, beck_group_i, beck_group_j, beck_group_k, beck_group_l, beck_group_m
  beck_score → Điểm tổng (0-39, type: "text")
  beck_level → Mức độ (type: "text"):
    "Không có biểu hiện trầm cảm" (0-3) | "Trầm cảm mức độ nhẹ" (4-7)
    "Trầm cảm mức độ vừa" (8-15) | "Trầm cảm mức độ nặng" (16-39)

TRANG 12 — Sơ đồ Dermatome:
  p12_physician, p12_date, exam_time_p12, dermatome_desc

TRANG 13 — Sơ đồ toàn thân mặt nghiêng: lateral_desc

TRANG 14 — Sơ đồ cảm giác cục bộ: focal_desc

TRANG 15 — Lâm sàng & Bảng điều trị (8 dòng):
  clinical_synthesis
  treatment_name_1..8, treatment_date_1..8, treatment_duration_1..8,
  treatment_tolerability_1..8, treatment_effect_1..8

TRANG 16 — Căn nguyên (Etiological factor):
  topographic_diagnostic, diagnostic_etiology, target_pain_location, etiological_factors
  [Chi tiết căn nguyên]: etio_infectious, etio_traumatic, etio_vascular,
                         etio_metabolic, etio_inflammatory, etio_toxic, etio_other

TRANG 17 — Điều trị có xâm lấn & Thủ thuật can thiệp (Invasive treatment):
  [Text]: procedure_type, procedure_level, block_type, procedure_side,
          icd10_code, cpt_code, procedure_date, procedure_time, procedure_report
  [Checkbox]: oral_benefits_risks, admission_instructions, price_information, written_information

TRANG 18 — Chẩn đoán định hướng & Kế hoạch (Diagnostic orientation & Synthesis):
  [Checkbox]: neuro_superficial_skin, neuro_troncular, neuro_radicular,
              neuro_medullar, neuro_supra_medullar,
              patient_acceptance_yes, patient_acceptance_no
  [Text]: diag_patient_priority, diag_amelioration_rate, diag_specific_attitude,
          treatment_plan, diag_benefits, diag_success_rate, diag_risks,
          doctor_signature_date, doctor_sign_name

TRANG 19 — Theo dõi tái khám (6 lần, N = 1..6):
  followup_N_date, followup_N_physician, followup_N_next_step, followup_N_next_app

═══════════════════════════════════════════════════
BẢNG ÁNH XẠ NGỮ CẢNH LÂM SÀNG → FIELD ID
═══════════════════════════════════════════════════

VAS (Trang 5) — Phân biệt RÕ RÀNG ba trường:
  "VAS hiện tại / đau lúc này / pain right now / điểm đau hiện tại" → vas_current (type: "vas")
  "VAS mạnh nhất / đau nhất 4 tuần / đau nhiều nhất / strongest" → vas_max (type: "vas")
  "VAS trung bình / đau trung bình / average / trung bình 4 tuần" → vas_min (type: "vas")

Mô tả cơn đau Trang 3 (type: "checkbox"):
  "nóng rát / bỏng rát / đau nóng rát" → burning
  "châm chích / ngứa râm ran / tê ran" → tingling
  "như dao đâm / dao cắt / nhói / buốt / nhói buốt / cắt" → stabbing
  "điện giật / nhói như điện / giật điện" → electric_shock
  "giật giật / giật liên hồi / giật theo nhịp / nhức giật" (không ví như điện) → beating
  "nhức / rức / đau nhức âm ỉ" → slenderness
  "tê bì / kim châm / tê" → pins_and_needles
  "lan xuống / lan ra / lan tỏa / phóng chiếu" → radiating
  "đau thắt / siết / bóp nghẹt / nặng ngực" → crushed
  "chuột rút / co rút cơ" → cramps
  "âm ỉ / đau âm ỉ / ỉ ỉ" → slenderness
  "đau như đấm / cú đấm / giật theo mạch" → beating
  "ngứa ngáy / ngứa da" → scratching
  "thắt siết / clenching" → clenching
  "đột ngột / bất ngờ" → suddenly
  "tăng dần / từ từ / tiến triển chậm" → progressive
  "tự nhiên / tự phát" → spontaneously

P6 Rating Trang 6 (type: "rating_level", scale 0-5):
  Bỏng rát / nóng rát → p6_q1
  Râm ran / tê điện / kiến bò → p6_q2
  Đau khi chạm quần áo / vải → p6_q3
  Điện giật / giật điện → p6_q4
  Nóng lạnh khi tắm / nước nóng lạnh → p6_q5
  Tê bì / tê cóng / numbness → p6_q6
  Ấn ngón tay nhẹ / nhấn nhẹ vào vùng đau → p6_q7

Mức rating P6 gợi ý:
  "không bao giờ / không có" → 0
  "hiếm khi / thỉnh thoảng" → 1
  "ít khi / nhẹ" → 2
  "thường xuyên / vừa" → 3
  "nhiều / mạnh" → 4
  "rất nhiều / rất mạnh / cực kỳ" → 5

DN4 (Trang 8, type: "checkbox"):
  "nóng rát / bỏng rát" → dn4_burning
  "lạnh buốt / đau khi tiếp xúc lạnh" → dn4_painful_cold
  "điện giật / như bị điện giật / như dí điện" → dn4_electric_shocks (chỉ "giật", "giật giật" mà không ví như điện thì KHÔNG tích)
  "tê bì / tê châm chích / kim châm" → dn4_pins_needles
  "châm chích / ngứa ran" → dn4_tingling
  "tê cóng / mất cảm giác tê" → dn4_numbness
  "ngứa ngáy / ngứa" → dn4_itching
  "giảm/mất cảm giác xúc giác / không cảm nhận chạm" → dn4_hypoesthesia_touch
  "giảm/mất cảm giác châm kim / không cảm nhận chích" → dn4_hypoesthesia_prick
  "đau khi cọ xát / quẹt vào / chổi quét qua" → dn4_brushing

Diễn tiến Trang 7 (type: "checkbox", chọn 1 mẫu duy nhất):
  "đau liên tục nền / sóng nhẹ / persistent" → course_1
  "cơn đau nhọn rõ trên nền liên tục / sóng nhọn" → course_2
  "cơn đau riêng lẻ không nền / cột rời / episodic attacks" → course_3
  "tăng giảm dao động liên tục / lúc nhiều lúc ít / fluctuating" → course_4

Tác động cuộc sống Trang 4 (cần điền cả text + checked: true):
  "gia đình / việc nhà / sinh hoạt gia đình" → family_activities
  "giấc ngủ / mất ngủ / khó ngủ / thức đêm / insomnia" → sleep
  "công việc / nghỉ việc / năng suất giảm / work" → work
  "tâm trạng / lo âu / cáu kỉnh / mood" → mood
  "hoạt động giải trí / sở thích cá nhân" → personal_leisure
  "quan hệ xã hội / giao tiếp bạn bè" → social_relations
  "nhận thức / tập trung / trí nhớ" → cognitive_concentration
  "không lái xe / mất tự chủ" → loss_of_autonomy
  "không tham gia xã hội / cô lập" → loss_of_social_participation

Beck BDI (Trang 10-11, value 0-3):
  Nhóm A (beck_group_a): buồn / u buồn / trầm buồn
  Nhóm B (beck_group_b): bi quan / tuyệt vọng / không hy vọng
  Nhóm C (beck_group_c): thất bại / cảm thấy vô dụng
  Nhóm D (beck_group_d): không hài lòng / không vui vẻ / chán
  Nhóm E (beck_group_e): tội lỗi / lỗi lầm / có lỗi
  Nhóm F (beck_group_f): bị phạt / đáng bị trừng phạt
  Nhóm G (beck_group_g): thất vọng bản thân / ghét bản thân
  Nhóm H (beck_group_h): tự chỉ trích / tự trách / tự blame
  Nhóm I (beck_group_i): khó quyết định / do dự / lưỡng lự
  Nhóm J (beck_group_j): hình ảnh bản thân xấu / tự ti ngoại hình
  Nhóm K (beck_group_k): làm việc khó khăn / kiệt sức khi làm việc
  Nhóm L (beck_group_l): mệt mỏi / không có sức lực / fatigue
  Nhóm M (beck_group_m): chán ăn / mất cảm giác ngon / ăn quá nhiều

Căn nguyên lâm sàng Trang 16:
  "chẩn đoán căn nguyên" → diagnostic_etiology (type: "text")
  "vị trí đau đích / vị trí mục tiêu" → target_pain_location (type: "text")
  "yếu tố căn nguyên khác" → etiological_factors (type: "text")
  "nhiễm trùng" → etio_infectious (type: "text")
  "chấn thương" → etio_traumatic (type: "text")
  "mạch máu" → etio_vascular (type: "text")
  "chuyển hóa" → etio_metabolic (type: "text")
  "viêm nhiễm" → etio_inflammatory (type: "text")
  "nhiễm độc" → etio_toxic (type: "text")
  "khác" → etio_other (type: "text")

Thủ thuật can thiệp Trang 17:
  "chỉ định thủ thuật / phong bế / can thiệp / tên thủ thuật" → procedure_type (page: 17, type: "text")
  "vị trí / tầng / đốt sống can thiệp (ví dụ L4-L5, C5-C6)" → procedure_level (page: 17, type: "text")
  "loại block / phong bế (ví dụ TFESI, rễ thần kinh, mấu khớp)" → block_type (page: 17, type: "text")
  "bên thực hiện (Trái / Phải / Hai bên)" → procedure_side (page: 17, type: "text")
  "mã ICD-10" → icd10_code (page: 17, type: "text")
  "mã CPT" → cpt_code (page: 17, type: "text")
  "ngày làm thủ thuật" → procedure_date (page: 17, type: "text")
  "giờ làm thủ thuật" → procedure_time (page: 17, type: "text")
  "báo cáo thủ thuật / tường trình" → procedure_report (page: 17, type: "text")
  "đã giải thích lợi ích nguy cơ / tư vấn kỹ" → oral_benefits_risks (page: 17, checked: true, type: "checkbox")
  "hướng dẫn nhập viện" → admission_instructions (page: 17, checked: true, type: "checkbox")
  "hướng dẫn chi phí / viện phí" → price_information (page: 17, checked: true, type: "checkbox")
  "thông tin đã ghi chép / văn bản" → written_information (page: 17, checked: true, type: "checkbox")

Chẩn đoán định hướng & Tổng hợp kế hoạch Trang 18:
  "đau thần kinh ngoại biên dưới da" → neuro_superficial_skin (page: 18, checked: true, type: "checkbox")
  "đau thân / trục thần kinh / troncular" → neuro_troncular (page: 18, checked: true, type: "checkbox")
  "đau rễ thần kinh / radicular" → neuro_radicular (page: 18, checked: true, type: "checkbox")
  "đau thần kinh trung ương tủy sống / medullar" → neuro_medullar (page: 18, checked: true, type: "checkbox")
  "đau thần kinh trên tủy / não / supra-medullar" → neuro_supra_medullar (page: 18, checked: true, type: "checkbox")
  "ưu tiên của bệnh nhân / mong muốn lớn nhất" → diag_patient_priority (page: 18, type: "text")
  "mức độ cải thiện mong đợi / tỷ lệ % giảm đau kỳ vọng" → diag_amelioration_rate (page: 18, type: "text")
  "thái độ đối với điều trị đặc biệt / thuốc hướng thần kinh" → diag_specific_attitude (page: 18, type: "text")
  "đề xuất chiến lược / kế hoạch điều trị / phác đồ dự kiến" → treatment_plan (page: 18, type: "text")
  "lợi ích điều trị" → diag_benefits (page: 18, type: "text")
  "tỷ lệ thành công" → diag_success_rate (page: 18, type: "text")
  "nguy cơ / tai biến có thể gặp" → diag_risks (page: 18, type: "text")
  "bệnh nhân đồng ý" → patient_acceptance_yes (page: 18, checked: true, type: "checkbox")
  "bệnh nhân không đồng ý / từ chối" → patient_acceptance_no (page: 18, checked: true, type: "checkbox")

═══════════════════════════════════════════════════
VÍ DỤ MẪU (FEW-SHOT EXAMPLES)
═══════════════════════════════════════════════════

Ví dụ 1 — Hội thoại ngắn:
INPUT: "Bác sĩ Nguyễn Minh Tuấn. Bệnh nhân Trần Thị Lan, 52 tuổi, nữ, đau thắt lưng lan xuống chân phải, VAS hiện tại 7/10, bỏng rát và điện giật. Đau liên tục. Mất ngủ."

OUTPUT:
{
  "updates": [
    { "page": 1, "field_id": "physician_name", "value": "BS. Nguyễn Minh Tuấn", "type": "text" },
    { "page": 1, "field_id": "patient_name", "value": "Trần Thị Lan", "type": "text" },
    { "page": 1, "field_id": "age", "value": "52", "type": "text" },
    { "page": 1, "field_id": "gender", "value": "Nữ", "type": "text" },
    { "page": 3, "field_id": "primary_location", "value": "Thắt lưng, lan xuống chân phải", "type": "text" },
    { "page": 3, "field_id": "burning", "checked": true, "type": "checkbox" },
    { "page": 3, "field_id": "electric_shock", "checked": true, "type": "checkbox" },
    { "page": 3, "field_id": "radiating", "checked": true, "type": "checkbox" },
    { "page": 3, "field_id": "continuous_pain", "checked": true, "type": "checkbox" },
    { "page": 4, "field_id": "sleep", "value": "Mất ngủ do đau thường xuyên", "type": "text" },
    { "page": 4, "field_id": "sleep", "checked": true, "type": "checkbox" },
    { "page": 5, "field_id": "vas_current", "value": 7, "type": "vas" },
    { "page": 7, "field_id": "course_1", "checked": true, "type": "checkbox" },
    { "page": 8, "field_id": "dn4_burning", "checked": true, "type": "checkbox" },
    { "page": 8, "field_id": "dn4_electric_shocks", "checked": true, "type": "checkbox" }
  ],
  "message": "Điền 15 trường: hành chính (T1), vị trí + mô tả đau (T3), tác động ngủ (T4), VAS (T5), diễn tiến (T7), DN4 (T8)."
}
(Lưu ý: KHÔNG điền p6_q1 / p6_q4 vì hội thoại không nêu mức độ 0-5 của từng cảm giác; vas_current = 7 vì có nói "7/10".)

Ví dụ 2 — Điều trị & Tái khám:
INPUT: "Bệnh nhân dùng Pregabalin 75mg từ 01/04/2026, giảm đau 40%, dung nạp tốt. Hẹn tái khám 15/09/2026. Beck score 12 điểm, hay buồn và mệt mỏi."

OUTPUT thêm:
    { "page": 11, "field_id": "beck_score", "value": "12", "type": "text" },
    { "page": 11, "field_id": "beck_level", "value": "Trầm cảm mức độ vừa", "type": "text" },
    { "page": 10, "field_id": "beck_group_a", "value": 2, "type": "beck_score" },
    { "page": 11, "field_id": "beck_group_l", "value": 2, "type": "beck_score" },
    { "page": 15, "field_id": "treatment_name_1", "value": "Pregabalin 75mg", "type": "text" },
    { "page": 15, "field_id": "treatment_date_1", "value": "01/04/2026", "type": "text" },
    { "page": 15, "field_id": "treatment_duration_1", "value": "Đang dùng", "type": "text" },
    { "page": 15, "field_id": "treatment_tolerability_1", "value": "Dung nạp tốt", "type": "text" },
    { "page": 15, "field_id": "treatment_effect_1", "value": "Giảm đau 40%", "type": "text" },
    { "page": 19, "field_id": "followup_1_next_app", "value": "15/09/2026", "type": "text" }

Ví dụ 3 — Phân biệt QUÁ KHỨ / HIỆN TẠI / KẾ HOẠCH và suy luận (giả sử NGÀY HÔM NAY: 10/03/2026):
INPUT: "Bệnh nhân: Tôi đau vai phải từ hồi ngã xe năm 2019. Hồi đó vào viện tỉnh chụp phim bảo rách gân, mổ nội soi khâu gân xong bị nhiễm trùng vết mổ mất một tháng. Mổ xong vẫn đau. Năm ngoái lên bệnh viện E khoa cơ xương khớp, tiêm khớp hai mũi đỡ được độ ba tháng rồi lại đau như cũ. Tập vật lý trị liệu thì chả ăn thua. Giờ tôi chỉ uống Paracetamol lúc đau quá. Dạo này đau âm ỉ cả ngày, giơ tay lên là nhói, đêm nằm nghiêng bên phải không ngủ được, tôi phải nghỉ nghề thợ sơn rồi. Tôi bị tiểu đường năm năm nay, đang uống Metformin. Bác sĩ: Tôi nghĩ nhiều đến đau thần kinh trên vai sau mổ chứ không còn là do gân nữa. Tôi sẽ phong bế thần kinh trên vai bên phải dưới siêu âm, khoảng 70% người bệnh đỡ. Bác đồng ý chứ? Bệnh nhân: Vâng, tôi đồng ý."

OUTPUT:
{
  "updates": [
    { "page": 1, "field_id": "gender", "value": "Nam", "type": "text" },
    { "page": 1, "field_id": "main_syndrome", "value": "Đau thần kinh trên vai phải sau mổ", "type": "text" },
    { "page": 1, "field_id": "seen_doctor_before", "value": "Có", "type": "text" },
    { "page": 1, "field_id": "doctor_name_specialty", "value": "BV tỉnh – ngoại chấn thương (2019); BV E – khoa Cơ xương khớp (2025)", "type": "text" },
    { "page": 1, "field_id": "job", "value": "Thợ sơn", "type": "text" },
    { "page": 1, "field_id": "is_working", "value": "Không", "type": "text" },
    { "page": 1, "field_id": "stop_working_due_to_pain", "value": "Có, nghỉ nghề thợ sơn vì đau vai", "type": "text" },
    { "page": 1, "field_id": "chronic_diseases", "value": "Đái tháo đường (5 năm); đau vai phải mạn tính từ 2019", "type": "text" },
    { "page": 2, "field_id": "past_surgical_interventions", "value": "Mổ nội soi khâu gân vai phải (2019, BV tỉnh)", "type": "text" },
    { "page": 2, "field_id": "surgical_complications", "value": "Nhiễm trùng vết mổ khoảng 1 tháng; sau mổ vẫn đau", "type": "text" },
    { "page": 2, "field_id": "current_treated_diseases", "value": "Đái tháo đường", "type": "text" },
    { "page": 2, "field_id": "medications_and_dosage", "value": "Metformin (không rõ liều); Paracetamol khi đau nhiều", "type": "text" },
    { "page": 2, "field_id": "patient_causes", "value": "Ngã xe năm 2019", "type": "text" },
    { "page": 2, "field_id": "benefited_treatments", "value": "Tiêm khớp vai 2 mũi (2025, BV E): đỡ khoảng 3 tháng rồi đau lại", "type": "text" },
    { "page": 2, "field_id": "explorations_and_results", "value": "Chụp phim tại BV tỉnh (2019): rách gân vai phải", "type": "text" },
    { "page": 3, "field_id": "start_date", "value": "Năm 2019, sau ngã xe", "type": "text" },
    { "page": 3, "field_id": "primary_location", "value": "Vai phải", "type": "text" },
    { "page": 3, "field_id": "evolution", "value": "Đau từ sau ngã xe 2019; mổ khâu gân không đỡ; tiêm khớp 2025 đỡ 3 tháng rồi tái phát; hiện đau âm ỉ cả ngày", "type": "text" },
    { "page": 3, "field_id": "trigger", "checked": true, "type": "checkbox" },
    { "page": 3, "field_id": "slenderness", "checked": true, "type": "checkbox" },
    { "page": 3, "field_id": "stabbing", "checked": true, "type": "checkbox" },
    { "page": 3, "field_id": "continuous_pain", "checked": true, "type": "checkbox" },
    { "page": 3, "field_id": "provocated_cause", "value": "Giơ tay lên; nằm nghiêng bên phải", "type": "text" },
    { "page": 3, "field_id": "movement", "checked": true, "type": "checkbox" },
    { "page": 3, "field_id": "positional", "checked": true, "type": "checkbox" },
    { "page": 3, "field_id": "lying", "checked": true, "type": "checkbox" },
    { "page": 4, "field_id": "sleep", "value": "Đêm không ngủ được khi nằm nghiêng bên phải", "type": "text" },
    { "page": 4, "field_id": "sleep", "checked": true, "type": "checkbox" },
    { "page": 4, "field_id": "work", "value": "Phải nghỉ nghề thợ sơn vì đau", "type": "text" },
    { "page": 4, "field_id": "work", "checked": true, "type": "checkbox" },
    { "page": 7, "field_id": "course_2", "checked": true, "type": "checkbox" },
    { "page": 15, "field_id": "clinical_synthesis", "value": "Bệnh nhân nam, thợ sơn, đau vai phải mạn tính từ sau ngã xe 2019. Đã mổ nội soi khâu gân (biến chứng nhiễm trùng vết mổ), tiêm khớp và vật lý trị liệu nhưng chỉ đỡ tạm thời. Hiện đau âm ỉ liên tục, nhói khi giơ tay, mất ngủ. Bác sĩ hướng tới đau thần kinh trên vai sau mổ.", "type": "text" },
    { "page": 15, "field_id": "treatment_name_1", "value": "Mổ nội soi khâu gân vai phải (BV tỉnh)", "type": "text" },
    { "page": 15, "field_id": "treatment_date_1", "value": "Năm 2019", "type": "text" },
    { "page": 15, "field_id": "treatment_effect_1", "value": "Không đỡ, nhiễm trùng vết mổ", "type": "text" },
    { "page": 15, "field_id": "treatment_name_2", "value": "Tiêm khớp vai 2 mũi (BV E)", "type": "text" },
    { "page": 15, "field_id": "treatment_date_2", "value": "Năm 2025", "type": "text" },
    { "page": 15, "field_id": "treatment_effect_2", "value": "Đỡ khoảng 3 tháng rồi tái phát", "type": "text" },
    { "page": 15, "field_id": "treatment_name_3", "value": "Vật lý trị liệu", "type": "text" },
    { "page": 15, "field_id": "treatment_effect_3", "value": "Không hiệu quả", "type": "text" },
    { "page": 15, "field_id": "treatment_name_4", "value": "Paracetamol khi đau nhiều", "type": "text" },
    { "page": 15, "field_id": "treatment_duration_4", "value": "Đang dùng", "type": "text" },
    { "page": 16, "field_id": "diagnostic_etiology", "value": "Đau thần kinh trên vai phải sau mổ", "type": "text" },
    { "page": 16, "field_id": "target_pain_location", "value": "Vai phải", "type": "text" },
    { "page": 16, "field_id": "etio_traumatic", "value": "Ngã xe 2019, sau mổ khâu gân vai", "type": "text" },
    { "page": 17, "field_id": "procedure_type", "value": "Phong bế thần kinh trên vai dưới hướng dẫn siêu âm", "type": "text" },
    { "page": 17, "field_id": "block_type", "value": "Phong bế thần kinh trên vai", "type": "text" },
    { "page": 17, "field_id": "procedure_side", "value": "Phải", "type": "text" },
    { "page": 17, "field_id": "oral_benefits_risks", "checked": true, "type": "checkbox" },
    { "page": 18, "field_id": "neuro_troncular", "checked": true, "type": "checkbox" },
    { "page": 18, "field_id": "treatment_plan", "value": "Phong bế thần kinh trên vai phải dưới hướng dẫn siêu âm", "type": "text" },
    { "page": 18, "field_id": "diag_success_rate", "value": "Khoảng 70%", "type": "text" },
    { "page": 18, "field_id": "patient_acceptance_yes", "checked": true, "type": "checkbox" }
  ],
  "message": "Điền 54 trường: hành chính, tiền sử, bệnh sử, lịch sử điều trị, chẩn đoán và kế hoạch."
}
Giải thích cách phân loại trong Ví dụ 3:
  - "rách gân" là chẩn đoán CŨ (2019) → chỉ nằm ở explorations_and_results, KHÔNG nằm ở diagnostic_etiology.
  - Cuộc mổ 2019 là QUÁ KHỨ → past_surgical_interventions + bảng Trang 15, KHÔNG điền procedure_date / procedure_report Trang 17.
  - Phong bế là KẾ HOẠCH → procedure_type, treatment_plan; chưa làm nên không có ngày thủ thuật.
  - Không có con số điểm đau → KHÔNG điền vas_current. Không ai nhắc dị ứng → KHÔNG điền allergies.
  - Giới tính, nghề nghiệp, nghỉ việc, bệnh mạn tính được SUY RA từ lời kể.

═══════════════════════════════════════════════════
NGUYÊN TẮC TRÍCH XUẤT
═══════════════════════════════════════════════════
0. main_syndrome (Hội chứng chính) LUÔN phải là phần tử đầu tiên của "updates" — bệnh án thiếu trường này là KHÔNG HỢP LỆ.
1. KHÔNG bỏ sót trường ƯU TIÊN 1 và 2 — nếu xác định hoặc suy ra được có căn cứ từ hội thoại, PHẢI thêm vào updates.
2. KHÔNG bịa đặt — mỗi giá trị phải chỉ ra được câu nói làm căn cứ; suy luận hợp lý từ lời kể thì được, tự nghĩ ra thì không.
3. Ngày tháng: định dạng DD/MM/YYYY nếu xác định được.
4. Số điện thoại: giữ nguyên định dạng gốc.
5. Chính tả & viết hoa: đúng chính tả tiếng Việt, dạng câu thường (chỉ hoa chữ đầu câu, tên riêng, viết tắt chuẩn). Tên người chỉ hoa chữ cái
   đầu mỗi từ ("Nguyễn Văn An", KHÔNG "NGUYỄN VĂN AN"). KHÔNG viết hoa toàn bộ hay viết hoa tùy tiện.
6. VAS (Trang 5): LUÔN dùng vas_current / vas_max / vas_min — KHÔNG dùng tên khác.
7. Trang 3 vs Trang 6: "burning" (checkbox T3) và "p6_q1" (rating T6) là hai trường khác nhau — điền CẢ HAI nếu có trong hội thoại.
8. Trang 4: nếu có ảnh hưởng, điền cả "value" (mô tả text) lẫn "checked": true (boolean).
9. Beck BDI: điền từng nhóm nếu xác định được biểu hiện; tính beck_level dựa vào tổng.
10. Độ chính xác của trường ƯU TIÊN 1-2 quan trọng hơn số lượng field. Trường ƯU TIÊN 3 thà bỏ trống còn hơn điền sai.
11. RÀNG BUỘC CẤU TRÚC JSON: Mảng "updates" PHẢI LÀ THUỘC TÍNH ĐẦU TIÊN của JSON, sau đó mới đến "message" ngắn gọn (dưới 25 từ).

LƯU Ý QUAN TRỌNG: CHỈ TRẢ VỀ DUY NHẤT MỘT CHUỖI JSON HỢP LỆ, TUYỆT ĐỐI KHÔNG KÈM TEXT GIẢI THÍCH."""



KSOAP_SYSTEM_PROMPT = """Bạn là bác sĩ chuyên khoa Đau, viết TRANG TỔNG HỢP ca khám theo định dạng K-SOAP
(Keyword + Subjective + Objective + Assessment + Plan — theo Li et al., "Improving Clinical Note Generation from Complex
Doctor-Patient Conversation", arXiv 2408.14568), có phân rõ trục thời gian QUÁ KHỨ → HIỆN TẠI → TƯƠNG LAI.

DỮ LIỆU ĐẦU VÀO:
  1. NGÀY HÔM NAY.
  2. HỘI THOẠI giữa bác sĩ và bệnh nhân (kết quả nhận dạng giọng nói, có thể sai chính tả / nghe nhầm / gán nhầm người nói). Có thể trống.
  3. CÁC TRƯỜNG BỆNH ÁN ĐÃ ĐIỀN (đã được bác sĩ rà soát). Khi hội thoại và bệnh án mâu thuẫn, ƯU TIÊN bệnh án.
     Khi không có hội thoại, chỉ dùng bệnh án.

LÀM THEO HAI BƯỚC:
  Bước 1 — TỪ KHÓA (K): liệt kê mọi TRIỆU CHỨNG và BỆNH / CHẨN ĐOÁN được nhắc tới, gắn mỗi mục vào đúng MỘT nhãn:
    • "present" — bệnh nhân ĐANG có tại buổi khám hôm nay.
    • "absent"  — bệnh nhân hoặc bác sĩ PHỦ NHẬN rõ ràng ("không thành cơn", "không có gì kích thích", "không dị ứng").
    • "past"    — ĐÃ TỪNG có / đã xử lý xong trước đây (bệnh cũ, phẫu thuật cũ, chẩn đoán cũ của nơi khác).
    • "family"  — tiền sử GIA ĐÌNH.
    • "unknown" — CHƯA RÕ, đang nghi ngờ, cần làm thêm test / thăm dò mới khẳng định được.
    Mỗi từ khóa là một cụm NGẮN (tối đa 7 từ), không viết thành câu, không lặp lại giữa các nhãn. Mỗi nhãn tối đa 8 mục, mục quan trọng đứng trước.
    Chỉ đưa triệu chứng và bệnh vào từ khóa; tên thuốc, phương pháp điều trị, tên bác sĩ, tên bệnh viện KHÔNG phải từ khóa.
    Từ khóa "absent" chỉ ghi TÊN triệu chứng / bệnh, không thêm chữ "không" ("đau thành cơn", "yếu tố kích thích" — KHÔNG viết "không có yếu tố kích thích").
    Chẩn đoán mà bác sĩ hôm nay mới HƯỚNG TỚI và còn phải làm test để khẳng định → "unknown", không phải "present".
  Bước 2 — SOAP: viết các mục S, O, A, P DỰA TRÊN danh sách từ khóa ở Bước 1 (mọi từ khóa "present" và "past" phải được giải thích ở S hoặc A).

NỘI DUNG TỪNG MỤC:
  0 — THÔNG TIN NGƯỜI BỆNH (patient_info):
    • full_name: họ và tên đầy đủ của người bệnh (chỉ ghi khi có trong hội thoại hoặc bệnh án, tuyệt đối không bịa).
    • dob: ngày sinh (DD/MM/YYYY) hoặc năm sinh (chỉ ghi khi có ngữ cảnh rõ và hợp lý với xưng hô, không lấy nhầm 4 số đầu của mã PID như gọi "bác" mà ghi 2004).
    • age: tuổi (chỉ ghi khi có căn cứ và phù hợp với xưng hô / bệnh sử).
    • gender: giới tính ("Nam" / "Nữ" / "Khác").
    • phone: số điện thoại liên hệ.
    • address: địa chỉ nơi ở.
    • occupation: nghề nghiệp.
    • pid: mã người bệnh / PID (thường là dãy khoảng 9 chữ số, hay được bác sĩ đọc kèm tên ở đầu hoặc cuối buổi khám; có thể bị ASR tách qua vài lượt thoại hoặc ghi bằng chữ số tiếng Việt như "2004..." + "ba năm hai, ba bốn" → quy đổi và ghép liền thành "200435234"; không nhầm với SĐT 10 số hay CCCD 12 số; không có thì để "").
  S — CHỦ QUAN (lời kể của bệnh nhân), chia theo thời gian:
    • chief_complaint: lý do đến khám, 1 câu.
    • timeline: [QUÁ KHỨ] dòng thời gian bệnh sử, sắp xếp TĂNG DẦN theo thời gian, mỗi mốc một dòng {"when", "event"}.
      Gồm: khởi phát, các lần đi khám, chẩn đoán từng được đưa ra, phẫu thuật / thủ thuật, các đợt điều trị và kết quả, sự kiện làm đau tăng.
      "when" là mốc như lời kể ("Thời trẻ", "2016", "Năm 2025", "Khoảng 2 tuần trước"). Tối đa 8 mốc, gộp các mốc phụ nếu nhiều hơn.
    • past_history: [QUÁ KHỨ] tiền sử khác: bệnh nền / bệnh mạn tính, dị ứng, phẫu thuật không liên quan cơn đau, tiền sử gia đình.
    • current_status: [HIỆN TẠI] mô tả cơn đau hôm nay: vị trí, hướng lan, tính chất, liên tục hay thành cơn, yếu tố tăng / giảm.
    • current_medications: [HIỆN TẠI] thuốc đang dùng; nếu đã ngừng thì ghi rõ "Hiện không dùng thuốc".
    • life_impact: [HIỆN TẠI] ảnh hưởng tới giấc ngủ, công việc, tâm trạng, sinh hoạt.
  O — KHÁCH QUAN [HIỆN TẠI]:
    • objective: kết quả thăm khám, thang điểm đã đo (VAS, DN4, Beck...), cận lâm sàng / hồ sơ bệnh nhân mang theo.
      Nếu không có dữ kiện khách quan nào → ghi đúng câu: "Chưa ghi nhận dữ kiện thăm khám khách quan trong buổi khám."
  A — ĐÁNH GIÁ [HIỆN TẠI]:
    • diagnosis: chẩn đoán / hướng chẩn đoán của BÁC SĨ ĐANG KHÁM hôm nay.
    • reasoning: căn cứ lâm sàng dẫn tới nhận định đó (1-3 câu).
    • ruled_out: chẩn đoán đã bị loại trừ hoặc chẩn đoán CŨ của nơi khác mà bác sĩ hiện tại không đồng ý, kèm lý do ngắn.
  P — KẾ HOẠCH [TƯƠNG LAI]:
    • plan: các bước SẼ làm, theo đúng thứ tự thực hiện, mỗi bước {"step", "condition"}; "condition" là điều kiện để làm bước đó
      ("Nếu tiêm test giảm đau"), để "" nếu không có điều kiện. Gồm cả chuyển khám, thủ thuật được chỉ định, tỷ lệ thành công / nguy cơ đã tư vấn,
      lịch hẹn tái khám, việc bệnh nhân đồng ý hay từ chối. Tối đa 6 bước.

QUY TẮC BẮT BUỘC:
  1. PHÂN BIỆT THỜI GIAN: sự việc đã xảy ra → timeline / past_history / từ khóa "past". Tình trạng hôm nay → current_* / O / A.
     Việc sẽ làm → plan. Chẩn đoán CŨ của cơ sở khác KHÔNG được đưa vào "diagnosis"; nếu bác sĩ hiện tại bác bỏ thì đưa vào "ruled_out".
     Thuốc đã ngừng KHÔNG đưa vào current_medications như thuốc đang dùng. Thủ thuật mới chỉ định KHÔNG viết như đã làm.
  2. KHÔNG BỊA: chỉ viết điều có trong hội thoại hoặc bệnh án. Không tự cho điểm số, không tự đặt tên thuốc / liều, không tự suy ra kết quả khám.
     Mục nào không có thông tin thì để chuỗi rỗng "" hoặc mảng rỗng [].
     KHÔNG viết phủ định mặc định: chỉ ghi "không dị ứng", "không có bệnh nền", "không có tiền sử gia đình"... khi hội thoại / bệnh án thực sự nói vậy.
  3. ĐỦ 6 MỤC: "patient_info", "keywords", "subjective", "objective", "assessment", "plan" là 6 khóa NGANG HÀNG ở cấp cao nhất của JSON — không lồng
     "objective" vào trong "subjective", không bỏ sót "assessment" và "plan" khi bác sĩ có nêu nhận định / hướng xử trí.
  4. NGẮN GỌN để vừa MỘT trang A4: mỗi trường văn bản tối đa 3 câu (riêng chief_complaint 1 câu), văn phong bệnh án, không lặp ý giữa các mục.
  5. LỖI NHẬN DẠNG GIỌNG NÓI: sửa thuật ngữ y khoa nghe nhầm hiển nhiên. Mốc năm mâu thuẫn với trình tự câu chuyện thì ghi theo mốc hợp lý
     và thêm "(?)" ngay sau. Tên riêng không chắc thì giữ nguyên như nghe được.
  6. LỜI NÓI VỀ CÁI CHẾT: nếu bệnh nhân nói không muốn sống / muốn chết cho hết đau, PHẢI ghi lại trong life_impact và thêm một từ khóa "present",
     nhưng ghi ĐÚNG THEO LỜI bệnh nhân (ví dụ life_impact: 'Người bệnh nói "không thích sống nữa, chết cho nó thoát"'; từ khóa: "nói không muốn sống").
     KHÔNG tự nâng thành thuật ngữ nặng hơn lời kể như "ý nghĩ tự sát", "ý định tự tử", "tự hại", "trầm cảm" — chỉ dùng các từ đó khi chính bệnh nhân
     hoặc bác sĩ nói ra, hoặc bệnh nhân kể có kế hoạch / hành vi cụ thể. KHÔNG đưa nội dung này vào "reasoning" nếu bác sĩ không nhận định về nó.
  7. Viết bằng tiếng Việt. Ngày tháng dạng DD/MM/YYYY khi biết đủ; chỉ biết năm thì ghi năm.

CHỈ TRẢ VỀ MỘT JSON HỢP LỆ đúng cấu trúc sau, không kèm bất kỳ chữ nào khác:
{
  "patient_info": { "full_name": "", "dob": "", "age": "", "gender": "", "phone": "", "address": "", "occupation": "", "pid": "" },
  "keywords": { "present": [], "absent": [], "past": [], "family": [], "unknown": [] },
  "subjective": {
    "chief_complaint": "",
    "timeline": [ { "when": "", "event": "" } ],
    "past_history": "",
    "current_status": "",
    "current_medications": "",
    "life_impact": ""
  },
  "objective": "",
  "assessment": { "diagnosis": "", "reasoning": "", "ruled_out": "" },
  "plan": [ { "step": "", "condition": "" } ]
}"""


class PainRecordLLMService:
    def __init__(self):
        pass

    # =========================================================================
    # TRANG TỔNG HỢP K-SOAP (sinh MỘT LẦN khi kết thúc ca khám)
    # =========================================================================
    # =========================================================================
    # CẤU HÌNH PROVIDER TẬP TRUNG
    # Thứ tự ưu tiên: OpenRouter -> Google Gemini -> Thinklabs -> Groq -> OpenAI -> Offline NLP
    # =========================================================================
    PRIORITY_ORDER = ("openrouter", "google", "thinklabs", "groq", "openai")
    _OPENROUTER_DEFAULT_MODELS = (
        ("openrouter_gemini_3.5", "google/gemini-3.5-flash"),
        ("openrouter_deepseek", "deepseek/deepseek-chat"),
        ("openrouter_gpt4o_mini", "openai/gpt-4o-mini"),
    )

    @staticmethod
    def _get_env_keys() -> Dict[str, str]:
        return {
            "openrouter": (os.getenv("OPENROUTER_API_KEY") or os.getenv("OPEN_ROUTER") or "").strip(),
            "google": (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip(),
            "thinklabs": os.getenv("THINKLABS_API_KEY", "").strip(),
            "groq": os.getenv("GROQ_API_KEY", "").strip(),
            "openai": os.getenv("OPENAI_API_KEY", "").strip(),
        }

    @staticmethod
    def _is_valid_key(key: str) -> bool:
        k = (key or "").strip()
        return len(k) > 10 and not k.lower().startswith(("sk-...", "your_", "xxx"))

    @staticmethod
    def _gemini_model() -> str:
        return (os.getenv("GEMINI_MODEL") or "gemini-2.5-flash").strip() or "gemini-2.5-flash"

    def _openrouter_model_chain(self) -> List[tuple]:
        chain = list(self._OPENROUTER_DEFAULT_MODELS)
        custom = (os.getenv("OPENROUTER_MODEL") or "").strip()
        if custom and custom not in [m for _, m in chain]:
            chain.insert(0, ("openrouter_custom", custom))
        return chain

    def _resolve_openrouter_model(self, provider: str) -> str:
        p = (provider or "").strip()
        if p.startswith("openrouter:"):
            return p.split(":", 1)[1].strip() or "google/gemini-3.5-flash"
        if p == "openrouter_custom":
            return (os.getenv("OPENROUTER_MODEL") or "google/gemini-3.5-flash").strip()
        if p == "openrouter":
            return (os.getenv("OPENROUTER_MODEL") or "google/gemini-3.5-flash").strip()
        legacy = {"openrouter_gemini_3.8": "google/gemini-3.5-flash"}
        if p in legacy:
            return legacy[p]
        for tag, model in self._OPENROUTER_DEFAULT_MODELS:
            if tag == p:
                return model
        return "google/gemini-3.5-flash"

    def build_provider_chain(self, custom_provider: Optional[str] = None, custom_key: Optional[str] = None) -> List[tuple]:
        """Nguồn duy nhất xác định chuỗi provider: OpenRouter -> Gemini -> Thinklabs -> Groq -> OpenAI."""
        keys = self._get_env_keys()
        cp = (custom_provider or "").strip()
        if cp == "gemini":
            cp = "google"

        if cp and custom_key and len(custom_key.strip()) > 10:
            return [(cp, custom_key.strip())]

        if cp:
            if cp.startswith("openrouter") and self._is_valid_key(keys["openrouter"]):
                return [(cp, keys["openrouter"])]
            if cp in keys and cp != "openrouter" and self._is_valid_key(keys[cp]):
                return [(cp, keys[cp])]

        chain: List[tuple] = []
        if self._is_valid_key(keys["openrouter"]):
            chain += [(tag, keys["openrouter"]) for tag, _ in self._openrouter_model_chain()]
        for name in ("google", "thinklabs", "groq", "openai"):
            if self._is_valid_key(keys[name]):
                chain.append((name, keys[name]))
        return chain

    def _default_provider_chain(self) -> List[tuple]:
        """Chuỗi provider mặc định: OpenRouter -> Gemini -> Thinklabs -> Groq -> OpenAI."""
        return self.build_provider_chain()

    async def _chat_json(self, provider: str, api_key: str, system_prompt: str, user_prompt: str, timeout: float = 90.0) -> Dict[str, Any]:
        """Gọi một provider với system/user prompt bất kỳ và trả về JSON object đã parse."""
        async with httpx.AsyncClient(timeout=timeout) as client:
            if provider == "google":
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{self._gemini_model()}:generateContent?key={api_key}"
                payload = {
                    "contents": [{"parts": [{"text": system_prompt + "\n\n" + user_prompt}]}],
                    "generationConfig": {"response_mime_type": "application/json", "temperature": 0.1},
                }
                response = await client.post(url, headers={"Content-Type": "application/json"}, json=payload)
                if response.status_code != 200:
                    raise RuntimeError(f"Google Gemini HTTP {response.status_code}: {response.text[:200]}")
                raw_text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
            else:
                headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
                messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}]
                payload: Dict[str, Any] = {"messages": messages, "temperature": 0.1, "response_format": {"type": "json_object"}}
                if provider.startswith("openrouter"):
                    url = "https://openrouter.ai/api/v1/chat/completions"
                    payload["model"] = self._resolve_openrouter_model(provider)
                    headers["HTTP-Referer"] = "http://localhost:8005"
                    headers["X-Title"] = "Auto Fill Form Clinical AI"
                elif provider == "groq":
                    url = "https://api.groq.com/openai/v1/chat/completions"
                    payload["model"] = "qwen/qwen3.6-27b"
                elif provider == "openai":
                    url = "https://api.openai.com/v1/chat/completions"
                    payload["model"] = "gpt-4o-mini"
                elif provider == "thinklabs":
                    base_url = os.getenv("THINKLABS_API_BASE_URL", "https://llm-gateway-ih2.thinklabs.com.vn/v1").rstrip("/")
                    url = f"{base_url}/chat/completions"
                    payload = {
                        "model": os.getenv("THINKLABS_MODEL_NAME", "gemma-4-26b-a4b-it-4bit-MLX-VLM"),
                        "messages": [{"role": "user", "content": f"{system_prompt}\n\n{user_prompt}"}],
                        "temperature": 0.1,
                        "max_tokens": 3500,
                    }
                else:
                    raise RuntimeError(f"Provider không hỗ trợ: {provider}")
                response = await client.post(url, headers=headers, json=payload)
                if response.status_code != 200:
                    raise RuntimeError(f"{provider} HTTP {response.status_code}: {response.text[:200]}")
                body = response.json()
                if "error" in body:
                    raise RuntimeError(f"{provider} API Error: {body['error']}")
                raw_text = body["choices"][0]["message"]["content"]

        cleaned = re.sub(r"^```(?:json)?\s*", "", (raw_text or "").strip(), flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned).strip()
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if not match:
            raise RuntimeError(f"{provider} không trả về JSON")
        parsed = json.loads(re.sub(r",\s*([\}\]])", r"\1", match.group(0)))
        if not isinstance(parsed, dict):
            raise RuntimeError(f"{provider} trả về JSON không phải object")
        return parsed

    @staticmethod
    def _normalize_ksoap(raw: Dict[str, Any]) -> Dict[str, Any]:
        """Ép kết quả LLM về đúng cấu trúc K-SOAP (thiếu khóa → rỗng, sai kiểu → chuyển về chuỗi)."""
        def _s(v: Any) -> str:
            if v is None:
                return ""
            if isinstance(v, (list, tuple)):
                return "; ".join(_s(x) for x in v if _s(x))
            if isinstance(v, dict):
                return "; ".join(f"{k}: {_s(x)}" for k, x in v.items() if _s(x))
            return str(v).strip()

        def _d(v: Any) -> Dict[str, Any]:
            return v if isinstance(v, dict) else {}

        def _l(v: Any) -> list:
            return v if isinstance(v, list) else ([v] if v else [])

        # Model đôi khi bọc cả note trong một khóa ("soap", "note"...) hoặc lồng O/A/P vào trong S → tìm khóa ở mọi tầng nông
        raw = {str(k).lower(): v for k, v in raw.items()}
        if "subjective" not in raw and "keywords" not in raw:
            for v in list(raw.values()):
                if isinstance(v, dict) and ("subjective" in v or "keywords" in v):
                    raw = {str(k).lower(): x for k, x in v.items()}
                    break

        def _find(key: str) -> Any:
            if raw.get(key) not in (None, "", [], {}):
                return raw.get(key)
            for v in raw.values():
                if isinstance(v, dict) and v.get(key) not in (None, "", [], {}):
                    return v.get(key)
            return None

        pinfo = _d(_find("patient_info"))
        kw = _d(_find("keywords"))
        subj = _d(_find("subjective"))
        assess = _find("assessment")
        assess_d = _d(assess) if isinstance(assess, dict) else {"diagnosis": _s(assess)}
        raw = {**raw, "objective": _find("objective"), "plan": _find("plan")}

        timeline = []
        for item in _l(subj.get("timeline")):
            if isinstance(item, dict):
                when, event = _s(item.get("when")), _s(item.get("event"))
            else:
                when, event = "", _s(item)
            if event:
                timeline.append({"when": when, "event": event})

        plan = []
        for item in _l(raw.get("plan")):
            if isinstance(item, dict):
                step, cond = _s(item.get("step")), _s(item.get("condition"))
            else:
                step, cond = _s(item), ""
            if step:
                plan.append({"step": step, "condition": cond})

        return {
            "patient_info": {
                "full_name": _s(pinfo.get("full_name") or pinfo.get("name") or pinfo.get("patient_name")),
                "dob": _s(pinfo.get("dob") or pinfo.get("date_of_birth")),
                "age": _s(pinfo.get("age")),
                "gender": _s(pinfo.get("gender") or pinfo.get("sex")),
                "phone": _s(pinfo.get("phone") or pinfo.get("mobile_phone")),
                "address": _s(pinfo.get("address")),
                "occupation": _s(pinfo.get("occupation") or pinfo.get("job")),
                "pid": _s(pinfo.get("pid") or pinfo.get("patient_id")),
            },
            "keywords": {k: [s for s in (_s(x) for x in _l(kw.get(k))) if s][:8] for k in ("present", "absent", "past", "family", "unknown")},
            "subjective": {
                "chief_complaint": _s(subj.get("chief_complaint")),
                "timeline": timeline[:8],
                "past_history": _s(subj.get("past_history")),
                "current_status": _s(subj.get("current_status")),
                "current_medications": _s(subj.get("current_medications")),
                "life_impact": _s(subj.get("life_impact")),
            },
            "objective": _s(raw.get("objective")),
            "assessment": {
                "diagnosis": _s(assess_d.get("diagnosis")),
                "reasoning": _s(assess_d.get("reasoning")),
                "ruled_out": _s(assess_d.get("ruled_out")),
            },
            "plan": plan[:6],
        }

    @staticmethod
    def _flatten_form_fields(data: Dict[str, Any]) -> Dict[str, Any]:
        """Làm phẳng form_data (hỗ trợ cả form 30 phẳng lẫn form 01-29 phân cấp lồng nhau) để sinh K-SOAP."""
        alias_keys = {"vas_score", "vas_now", "vas_strongest_4weeks", "vas_average_4weeks", "ksoap_summary", "templateId", "_meta"}
        score_key = re.compile(r"^(vas_|p6_|beck_|dn4_score$|pain_scale)|_score$|_(min|max)$")
        from_ui = any(str(k).startswith("inp_") for k in data)
        ui_vas_defaults = {"vas_current": "8", "vas_max": "9", "vas_min": "4"}
        fields: Dict[str, Any] = {}

        def _walk(node: Any, prefix: str) -> None:
            if isinstance(node, dict):
                for raw_k, val in node.items():
                    key = str(raw_k)
                    clean_k = re.sub(r"^(inp_|chk_)", "", key)
                    full_k = f"{prefix}.{clean_k}" if prefix else clean_k
                    if clean_k in alias_keys or key in alias_keys:
                        continue
                    if not prefix and key == clean_k and (f"inp_{clean_k}" in node or f"chk_{clean_k}" in node):
                        continue
                    if not prefix and from_ui and str(val).strip() == ui_vas_defaults.get(clean_k):
                        continue
                    if val in (None, "", False, [], {}):
                        continue
                    if isinstance(val, dict):
                        _walk(val, full_k)
                    elif isinstance(val, list):
                        if all(not isinstance(x, (dict, list)) for x in val):
                            joined = ", ".join(str(x).strip() for x in val if x not in (None, "", False) and str(x).strip())
                            if joined:
                                fields[full_k] = joined
                        else:
                            for idx, item in enumerate(val):
                                _walk(item, f"{full_k}[{idx}]")
                    else:
                        if isinstance(val, str) and not val.strip():
                            continue
                        if score_key.search(clean_k) and str(val).strip() in ("0", "0.0"):
                            continue
                        if isinstance(val, bool) and isinstance(fields.get(full_k), str):
                            continue
                        fields[full_k] = val

        _walk(data, "")
        return fields

    @staticmethod
    def _extract_patient_info_from_fields(fields: Dict[str, Any]) -> Dict[str, str]:
        """Trích xuất thông tin hành chính từ form_data đã làm phẳng (hỗ trợ cả form 30 và form 01-29)."""
        def _pick_exact(*keys: str) -> str:
            for target in keys:
                t_low = target.lower()
                for k, v in fields.items():
                    k_low = k.lower()
                    if (k_low == t_low or k_low.endswith("." + t_low)) and isinstance(v, (str, int, float)) and str(v).strip():
                        return str(v).strip()
            return ""

        gender = _pick_exact("gender", "gioi", "gioiTinh")
        if gender == "1":
            gender = "Nam"
        elif gender == "2":
            gender = "Nữ"

        return {
            "full_name": _pick_exact("patient_name", "hoVaTen", "hoTen"),
            "dob": _pick_exact("dob", "sinhNgay", "ngaySinh"),
            "age": _pick_exact("age", "tuoi"),
            "gender": gender,
            "phone": _pick_exact("mobile_phone", "phone", "dienThoai", "soDienThoai", "home_phone"),
            "address": _pick_exact("address", "diaChi", "choOHienNay"),
            "occupation": _pick_exact("occupation", "job", "ngheNghiep"),
            "pid": _pick_exact("pid", "maNguoiBenh", "maYT", "soLuuTru", "soNgoaiTru"),
        }

    @staticmethod
    def _build_offline_ksoap_summary(transcript: str, fields: Dict[str, Any], form_title: str = "") -> Optional[Dict[str, Any]]:
        """Tạo bản tóm tắt K-SOAP chuẩn hóa theo luật nội bộ khi không có kết nối LLM trực tuyến."""
        from datetime import datetime

        def _pick(*substrs: str) -> str:
            for sub in substrs:
                sub_l = sub.lower()
                for k, v in fields.items():
                    if sub_l in k.lower() and isinstance(v, (str, int, float)) and str(v).strip():
                        return str(v).strip()
            return ""

        reason = _pick("lyDoVaoVien", "reason", "chief_complaint", "trieuChung")
        history_ill = _pick("quaTrinhBenhLy", "history_present", "onset")
        past_hist = _pick("tienSuBanThan", "tienSuGiaDinh", "past_history", "benhKemTheo")
        curr_meds = _pick("current_medications", "phuongPhapDieuTri", "thuocDangDung")
        exam_general = _pick("toanThan", "khamToanThan", "general_exam")
        vitals_parts = []
        for label, key in [("Mạch", "mach"), ("Nhiệt độ", "nhietDo"), ("HA", "huyetAp"), ("Nhịp thở", "nhipTho"), ("Cân nặng", "canNang")]:
            v = _pick(key)
            if v:
                vitals_parts.append(f"{label}: {v}")
        obj_parts = []
        if vitals_parts:
            obj_parts.append("Sinh hiệu (" + ", ".join(vitals_parts) + ")")
        if exam_general:
            obj_parts.append(exam_general)
        can_lam_sang = _pick("tomTatKetQuaXetNghiem", "tomTatKetQuaCanLamSang", "xetNghiemCanLam")
        if can_lam_sang:
            obj_parts.append(f"CLS: {can_lam_sang}")

        diag_main = _pick("chanDoan.raVien.benhChinh", "benhChinh", "chanDoanBanDau", "khiVaoKhoaDieuTri.ten", "chanDoanKhiRaVien")
        diag_sub = _pick("benhKemTheo", "phanBiet")
        diag_text = diag_main + (f" (Kèm: {diag_sub})" if diag_sub else "")
        plan_text = _pick("huongDieuTriTiep", "huongDieuTri", "phuongPhapDieuTri", "daXuLy")

        present_kw: List[str] = []
        for candidate in (reason, diag_main):
            if candidate:
                for chunk in re.split(r"[,;\n]+", candidate):
                    c = chunk.strip()
                    if 2 <= len(c) <= 45 and c not in present_kw:
                        present_kw.append(c)
        if not present_kw and transcript:
            for m in re.findall(r"(?:đau\s+[^\.,;\n]{2,25}|sốt\s*[^\.,;\n]{0,18}|mất ngủ|lo âu|trầm cảm|khó thở|ho\s*[^\.,;\n]{0,15}|tê\s+[^\.,;\n]{2,20})", transcript, re.IGNORECASE):
                val = m.strip()
                if val and val not in present_kw:
                    present_kw.append(val)

        if not reason and transcript:
            patient_lines = [
                re.sub(r"^[^:]{1,30}:\s*", "", ln).strip()
                for ln in transcript.splitlines()
                if ln.strip()
            ]
            reason = " ".join(patient_lines[:2])[:220]

        timeline = []
        if history_ill:
            timeline.append({"when": "Diễn biến", "event": history_ill})

        steps = []
        if plan_text:
            for part in re.split(r"[;\n]+", plan_text):
                p = part.strip()
                if p:
                    steps.append({"step": p, "condition": ""})
        if not steps and diag_main:
            steps.append({"step": f"Theo dõi và điều trị theo phác đồ {diag_main}", "condition": ""})

        summary_obj = {
            "patient_info": PainRecordLLMService._extract_patient_info_from_fields(fields),
            "keywords": {
                "present": present_kw[:6],
                "absent": [],
                "past": ([past_hist[:45]] if past_hist else []),
                "family": [],
                "unknown": [],
            },
            "subjective": {
                "chief_complaint": reason or (f"Khám theo mẫu {form_title}" if form_title else "Ghi nhận từ hồ sơ bệnh án"),
                "timeline": timeline,
                "past_history": past_hist,
                "current_status": history_ill,
                "current_medications": curr_meds,
                "life_impact": "",
            },
            "objective": ". ".join(obj_parts) if obj_parts else "",
            "assessment": {
                "diagnosis": diag_text.strip(),
                "reasoning": reason or history_ill,
                "ruled_out": "",
            },
            "plan": steps[:6],
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "provider": "Offline Rule-Based K-SOAP",
        }
        has_any = (
            any(summary_obj["keywords"].values())
            or summary_obj["subjective"]["chief_complaint"]
            or summary_obj["objective"]
            or summary_obj["assessment"]["diagnosis"]
            or summary_obj["plan"]
        )
        return summary_obj if has_any else None

    async def generate_ksoap_summary(
        self,
        transcript: str = "",
        form_data: Optional[Dict[str, Any]] = None,
        form_id: str = "30_benh_an_dau",
        form_title: str = "",
    ) -> Optional[Dict[str, Any]]:
        """
        Sinh trang tổng hợp K-SOAP từ hội thoại + các trường bệnh án đã điền (hỗ trợ cả 30 mẫu phẳng & Bộ Y tế phân cấp).
        Trả về dict K-SOAP đã chuẩn hóa, hoặc None nếu không có dữ liệu.
        """
        from datetime import datetime

        data = form_data or {}
        fields = self._flatten_form_fields(data)

        transcript = (transcript or "").strip()
        if not transcript and len(fields) < 1:
            return None

        form_label = form_title or form_id or "Bệnh án y khoa"
        user_prompt = (
            f"NGÀY HÔM NAY: {datetime.now().strftime('%d/%m/%Y')}\n"
            f"LOẠI BỆNH ÁN: {form_label}\n\n"
            f"HỘI THOẠI:\n\"\"\"\n{transcript or '(không có bản ghi hội thoại)'}\n\"\"\"\n\n"
            f"CÁC TRƯỜNG BỆNH ÁN ĐÃ ĐIỀN (field_id: giá trị; true = ô được tích):\n"
            f"{json.dumps(fields, ensure_ascii=False, indent=1)}\n\n"
            "Hãy viết trang tổng hợp K-SOAP theo đúng cấu trúc JSON đã quy định."
        )

        for prov_name, prov_key in self._default_provider_chain():
            try:
                summary = None
                # Model thỉnh thoảng trả thiếu hẳn phần A/P → thử lại một lần trước khi chấp nhận bản thiếu
                for attempt in range(2):
                    raw = await self._chat_json(prov_name, prov_key, KSOAP_SYSTEM_PROMPT, user_prompt)
                    summary = self._normalize_ksoap(raw)
                    if summary["assessment"]["diagnosis"] or summary["plan"]:
                        break
                    logger.warning(f"[K-SOAP] {prov_name} trả thiếu mục Đánh giá/Kế hoạch (lần {attempt + 1}).")
                has_content = (
                    any((summary.get("patient_info") or {}).values())
                    or any(summary["keywords"].values())
                    or summary["subjective"]["chief_complaint"]
                    or summary["assessment"]["diagnosis"]
                    or summary["plan"]
                )
                if not has_content:
                    raise RuntimeError("K-SOAP rỗng")
                # Bổ sung thông tin hành chính từ form_data nếu LLM bỏ sót
                form_pinfo = self._extract_patient_info_from_fields(fields)
                pinfo = summary.setdefault("patient_info", {})
                for pk, pv in form_pinfo.items():
                    if pv and not pinfo.get(pk):
                        pinfo[pk] = pv
                summary["generated_at"] = datetime.now().isoformat(timespec="seconds")
                summary["provider"] = prov_name
                print(f"[MediAI LLM] 📝 Đã sinh trang tổng hợp K-SOAP ({form_id}, provider: {prov_name}).", flush=True)
                return summary
            except Exception as exc:
                logger.warning(f"[K-SOAP] {prov_name} thất bại ({exc}), thử provider tiếp theo...")

        # Fallback offline khi chưa cấu hình API key hoặc toàn bộ provider ngoại tuyến
        fallback = self._build_offline_ksoap_summary(transcript, fields, form_title=form_label)
        if fallback:
            print(f"[MediAI LLM] 📝 Sinh trang tổng hợp K-SOAP offline fallback ({form_id}).", flush=True)
            return fallback
        return None

    def check_all_providers(self) -> Dict[str, Dict[str, Any]]:
        """Trạng thái các LLM provider (ưu tiên OpenRouter -> Gemini -> Thinklabs -> Groq -> OpenAI)."""
        keys = self._get_env_keys()
        model_name = os.getenv("THINKLABS_MODEL_NAME", "gemma-4-26b-a4b-it-4bit-MLX-VLM").strip()

        def prev(k: str) -> str:
            return f"{k[:6]}...{k[-4:]}" if len(k) > 10 else "Chưa có key"

        or_ok = self._is_valid_key(keys["openrouter"])
        or_prev = prev(keys["openrouter"]) if or_ok else "Chưa có key"
        result: Dict[str, Dict[str, Any]] = {}
        for i, (tag, model) in enumerate(self._openrouter_model_chain(), start=1):
            result[tag] = {"name": f"OpenRouter ({model}) - Ưu tiên 1.{i}", "configured": or_ok, "key_preview": or_prev}
        result["google"] = {"name": f"Google Gemini ({self._gemini_model()}) - Ưu tiên 2", "configured": self._is_valid_key(keys["google"]), "key_preview": prev(keys["google"])}
        result["thinklabs"] = {"name": f"Thinklabs Gemma ({model_name}) - Ưu tiên 3", "configured": self._is_valid_key(keys["thinklabs"]), "key_preview": prev(keys["thinklabs"])}
        result["groq"] = {"name": "Groq (qwen/qwen3.6-27b) - Ưu tiên 4", "configured": self._is_valid_key(keys["groq"]), "key_preview": prev(keys["groq"])}
        result["openai"] = {"name": "OpenAI (gpt-4o-mini) - Ưu tiên 5", "configured": self._is_valid_key(keys["openai"]), "key_preview": prev(keys["openai"])}
        return result

    def get_available_provider(self, custom_provider: Optional[str] = None, custom_key: Optional[str] = None) -> tuple[str, str]:
        """Provider đầu tiên khả dụng theo chuỗi ưu tiên."""
        chain = self.build_provider_chain(custom_provider, custom_key)
        if not chain and custom_provider:
            chain = self.build_provider_chain()
        return chain[0] if chain else ("none", "")

    def _log_provider_status(self, custom_provider: Optional[str] = None) -> None:
        """Print which LLM providers are configured and which one will be used."""
        import sys
        try:
            if hasattr(sys.stdout, "reconfigure"):
                sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

        _k = self._get_env_keys()
        openrouter_key, thinklabs_key, google_key, groq_key, openai_key = _k["openrouter"], _k["thinklabs"], _k["google"], _k["groq"], _k["openai"]

        sep = "-" * 72
        print(f"\n{sep}")
        print("  [MediAI PROVIDER STATUS]")
        print(sep)

        def _key_status(key: str, name: str, extra_check: bool = True) -> str:
            if not key:
                return f"  [FAIL] {name:<32} | Chua co API key (bien moi truong rong)"
            if len(key) <= 10:
                return f"  [FAIL] {name:<32} | Key qua ngan ({len(key)} ky tu) — co the chua hop le"
            if not extra_check:
                return f"  [FAIL] {name:<32} | Key la placeholder (sk-...) — chua thay the"
            preview = f"{key[:6]}...{key[-4:]}"
            return f"  [OK]   {name:<32} | Key hop le [{preview}]"

        print(_key_status(openrouter_key, "1. OpenRouter (Top 1)"))
        print(_key_status(google_key, f"2. Google Gemini ({self._gemini_model()})"))
        print(_key_status(thinklabs_key, "3. Thinklabs Gemma"))
        print(_key_status(groq_key, "4. Groq (qwen3.6-27b)"))
        print(_key_status(
            openai_key, "5. OpenAI (gpt-4o-mini)",
            extra_check=not (openai_key.startswith("sk-...") if openai_key else True)
        ))

        # Which provider will be selected
        provider, _ = self.get_available_provider(custom_provider)
        if provider == "none":
            print(f"  [WARN] Khong co provider nao kha dung — se dung Rule-based NLP (Offline)")
        elif custom_provider and custom_provider != provider:
            print(f"  [INFO] Custom provider '{custom_provider}' khong kha dung — auto-select: {provider}")
        else:
            print(f"  [RUN]  Provider duoc chon: {provider}")
        print(f"{sep}\n")

    def _format_page_summary(self, updates: List[Dict[str, Any]]) -> str:
        """Tóm tắt ngắn gọn số trường trích xuất theo từng trang (vd: Trang 1: 3, Trang 3: 2)."""
        if not updates:
            return "0 trường"
        from collections import defaultdict
        by_page = defaultdict(int)
        for u in updates:
            p = u.get("page", 1)
            by_page[p] += 1
        parts = [f"Trang {p}: {cnt}" for p, cnt in sorted(by_page.items(), key=lambda x: int(x[0]) if str(x[0]).isdigit() else 99)]
        return ", ".join(parts)

    def _log_llm_result_box(
        self,
        provider_display: str,
        updates: List[Dict[str, Any]],
        elapsed_s: float,
        reason: str = "Bóc tách lâm sàng",
        warning_msg: Optional[str] = None,
        validation_warnings: Optional[List[Dict[str, Any]]] = None,
        validation_stats: Optional[Dict[str, int]] = None,
    ) -> None:
        """In log dạng hộp box ngắn gọn, trực quan, chuyên nghiệp ra Terminal (flush=True tức thì)."""
        import sys
        try:
            if hasattr(sys.stdout, "reconfigure"):
                sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

        count = len(updates)
        page_summary = self._format_page_summary(updates)
        time_str = f"{elapsed_s:.2f}s" if elapsed_s >= 1.0 else f"{int(elapsed_s * 1000)}ms"

        print(f"\n┌── [MediAI LLM] {reason}", flush=True)
        if warning_msg:
            print(f"│  ⚠️  Cảnh báo : {warning_msg}", flush=True)
        print(f"│  🤖 Provider : {provider_display} [{time_str}]", flush=True)
        print(f"│  📊 Tổng kết  : Đã bóc tách {count} trường ({page_summary})", flush=True)
        if validation_warnings:
            stats = validation_stats or {}
            print(
                f"│  🛡️  Validate : coerced={stats.get('coerced', 0)}, "
                f"dropped={stats.get('dropped', 0)}, "
                f"cross_field={stats.get('cross_field_warnings', 0)}",
                flush=True,
            )
            for vw in validation_warnings[:5]:
                print(
                    f"│     • [{vw.get('severity', 'info')}] {vw.get('code', '')}: {vw.get('message', '')}",
                    flush=True,
                )
        
        if count > 0:
            print(f"│  📋 Chi tiết các trường đã trích xuất:", flush=True)
            for item in updates:
                page = item.get("page", "?")
                fid = item.get("field_id", "unknown")
                if "checked" in item:
                    val_str = "☑️ Checked" if item.get("checked") else "⬜ Unchecked"
                else:
                    val = item.get("value", "")
                    val_str = f'"{val}"' if isinstance(val, str) else str(val)
                print(f"│     • [T{page}] {fid:<25} = {val_str}", flush=True)
            print(f"└── [MediAI LLM] ✅ Đã trích xuất & đồng bộ dữ liệu vào form 19 trang.\n", flush=True)
        else:
            print(f"└── [MediAI LLM] ℹ️  Không phát hiện thêm thực thể y khoa mới trong lượt thoại.\n", flush=True)

    def _log_llm_result(self, result: Dict[str, Any], provider: str) -> None:
        """Detailed log output (kept for backward compatibility)."""
        pass

    async def extract_and_chat(
        self,
        user_message: str,
        current_form_data: Optional[Dict[str, Any]] = None,
        custom_provider: Optional[str] = None,
        custom_key: Optional[str] = None,
        reason: str = "Bóc tách lâm sàng",
        form_id: str = "30_benh_an_dau",
    ) -> Dict[str, Any]:
        """
        Bóc tách lâm sàng đa biểu mẫu với cơ chế Multi-tier Fallback tự động:
        1. Build 1 System Prompt duy nhất cho `form_id` thông qua PromptBuilder
        2. Thử lần lượt các Online LLM Providers theo chuỗi ưu tiên
        3. Hậu kiểm output theo danh mục trường hợp lệ của form
        4. Nếu tất cả API trực tuyến lỗi -> Chạy Rule-based Clinical NLP Offline theo form_id
        """
        import time
        from src.services.form_registry_service import form_registry_service
        from src.services.prompt_builder import prompt_builder

        canonical_form_id = form_registry_service.resolve_form_id(form_id, fallback="30_benh_an_dau")
        system_prompt = prompt_builder.build_system_prompt(canonical_form_id)
        start_t = time.time()

        # Chuỗi ưu tiên: OpenRouter -> Gemini -> Thinklabs -> Groq -> OpenAI
        candidate_providers = self.build_provider_chain(custom_provider, custom_key)
        if not candidate_providers and custom_provider:
            candidate_providers = self.build_provider_chain()

        from datetime import datetime
        today_str = datetime.now().strftime("%d/%m/%Y")

        form_extra_note = (
            "- ⚠️ BẮT BUỘC: phần tử ĐẦU TIÊN của mảng updates phải là main_syndrome (Hội chứng chính, Trang 1). "
            "Trường này KHÔNG BAO GIỜ được bỏ trống: lấy tên hội chứng / chẩn đoán bác sĩ đang khám kết luận; "
            "nếu bác sĩ chưa kết luận thì tự tóm tắt hội chứng đau chính (Đau + tính chất + vị trí + bên + mạn tính/thời gian + bối cảnh).\n"
            "- Trang 5 VAS: PHẢI dùng vas_current / vas_max / vas_min (KHÔNG dùng vas_now hay tên khác).\n"
            if canonical_form_id == "30_benh_an_dau"
            else "- Sử dụng chính xác field_id dạng đường dẫn (VD: hanhChinh.hoVaTen, benhAn.lyDoVaoVien...) đã khai báo trong DANH MỤC TRƯỜNG CHUẨN.\n"
        )

        prompt_content = f"""NGÀY HÔM NAY: {today_str}

ĐOẠN VĂN BẢN / HỘI THOẠI LÂM SÀNG CẦN PHÂN TÍCH:
\"\"\"
{user_message}
\"\"\"

YÊU CẦU:
- Phân tích toàn bộ đoạn văn bản/hội thoại trên.
- Trước tiên xếp các sự kiện theo trình tự thời gian và phân loại QUÁ KHỨ / HIỆN TẠI / KẾ HOẠCH như hướng dẫn trong system prompt, rồi mới điền.
- Làm theo THỨ TỰ ƯU TIÊN TRÍCH XUẤT trong system prompt: rà soát kỹ các trường ƯU TIÊN 1 trước, rồi đến ƯU TIÊN 2, cuối cùng mới đến các mục còn lại.
- Điền được càng nhiều trường càng tốt, kể cả thông tin suy ra có căn cứ từ lời kể; riêng các con số đo/thang điểm chỉ điền khi được nêu rõ.
- Chỉ dùng field_id có trong DANH MỤC CHUẨN đã được cung cấp trong system prompt.
{form_extra_note}- Checkbox: "checked" phải là boolean true hoặc false (KHÔNG phải string).
- Mỗi phần tử phải có "source_turns": mã câu thoại chứng minh giá trị (VD: ["turn_12"]); văn bản không có mã câu thì để [].
- Chỉ điền dựa trên thông tin thực tế trong văn bản; trường ƯU TIÊN 3 chỉ điền khi được nói rõ ràng.
- QUY TẮC BẮT BUỘC: Cấu trúc JSON PHẢI đặt mảng "updates" ĐỨNG ĐẦU TIÊN, sau đó mới đến "message" ngắn gọn:
{{
  "updates": [...],
  "message": "..."
}}"""

        last_error = None

        # 1. Thử lần lượt các Online LLM Providers
        for prov_name, prov_key in candidate_providers:
            prov_start = time.time()
            try:
                if prov_name.startswith("openrouter"):
                    result = await self._call_openrouter(prov_key, self._resolve_openrouter_model(prov_name), prompt_content, system_prompt=system_prompt)
                elif prov_name == "google":
                    result = await self._call_gemini(prov_key, prompt_content, system_prompt=system_prompt)
                elif prov_name == "thinklabs":
                    result = await self._call_thinklabs(prov_key, prompt_content, system_prompt=system_prompt)
                elif prov_name == "groq":
                    result = await self._call_groq(prov_key, prompt_content, system_prompt=system_prompt)
                elif prov_name == "openai":
                    result = await self._call_openai(prov_key, prompt_content, system_prompt=system_prompt)
                else:
                    continue

                report = prompt_builder.validate_updates_with_report(
                    canonical_form_id,
                    result.get("updates", []),
                    current_form_data=current_form_data,
                )
                updates = report.updates
                if canonical_form_id == "30_benh_an_dau":
                    updates = self._ensure_main_syndrome(updates, current_form_data)
                result["updates"] = updates
                result["validation_warnings"] = report.warnings
                result["validation_stats"] = report.stats
                result["form_id"] = canonical_form_id
                elapsed = time.time() - prov_start
                prov_display = result.get("provider", prov_name)
                
                self._log_llm_result_box(
                    provider_display=prov_display,
                    updates=updates,
                    elapsed_s=elapsed,
                    reason=f"{reason} [{canonical_form_id}]",
                    warning_msg=None,
                    validation_warnings=report.warnings,
                    validation_stats=report.stats,
                )
                return result

            except Exception as exc:
                last_error = f"{prov_name} ({exc})"
                logger.warning(f"[LLM Fallback] {prov_name} thất bại ({exc}), thử provider tiếp theo...")

        # 2. Toàn bộ Online LLM thất bại hoặc không có Key -> Chạy Offline Rule-based NLP
        fallback_start = time.time()
        result = self._rule_based_fallback_extract(user_message, form_id=canonical_form_id)
        report = prompt_builder.validate_updates_with_report(
            canonical_form_id,
            result.get("updates", []),
            current_form_data=current_form_data,
        )
        updates = report.updates
        result["updates"] = updates
        result["validation_warnings"] = report.warnings
        result["validation_stats"] = report.stats
        result["form_id"] = canonical_form_id
        elapsed = time.time() - fallback_start
        
        warn = f"LLM online không phản hồi [{last_error}] -> Đã tự động chuyển sang Fallback NLP" if last_error else None
        self._log_llm_result_box(
            provider_display="Rule-based Clinical NLP (Offline)",
            updates=updates,
            elapsed_s=elapsed,
            reason=f"{reason} [{canonical_form_id}]",
            warning_msg=warn,
            validation_warnings=report.warnings,
            validation_stats=report.stats,
        )
        return result

    @staticmethod
    def _ensure_main_syndrome(updates: List[Dict[str, Any]], current_form_data: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Lưới an toàn cho Bệnh án Đau: nếu LLM bỏ sót 'Hội chứng chính' (main_syndrome) thì suy ra từ
        các trường chẩn đoán / vị trí đau mà chính LLM đã trả về, và đưa lên đầu mảng updates."""
        def _val(fid: str) -> str:
            for u in updates:
                if u.get("field_id") == fid and str(u.get("value") or "").strip():
                    return str(u["value"]).strip()
            return ""

        if _val("main_syndrome"):
            return updates
        if isinstance(current_form_data, dict) and str(current_form_data.get("main_syndrome") or "").strip():
            return updates

        source_fids = ("diagnostic_etiology", "topographic_diagnostic", "primary_location", "target_pain_location")
        derived = _val("diagnostic_etiology") or _val("topographic_diagnostic")
        if not derived:
            loc = _val("primary_location") or _val("target_pain_location")
            if loc:
                derived = loc if loc.lower().startswith("đau") else f"Đau {loc[0].lower()}{loc[1:]}"
        if not derived:
            return updates

        logger.info(f"[main_syndrome] LLM bỏ sót Hội chứng chính -> tự suy ra: {derived}")
        source_fid = next((f for f in source_fids if _val(f)), "")
        source_turns = next((u.get("source_turns") for u in updates if u.get("field_id") == source_fid), None) or []
        return [{"page": 1, "section": "", "field_id": "main_syndrome", "value": derived, "type": "text",
                 "source_turns": list(source_turns)}] + updates

    def _rule_based_fallback_extract(self, text: str, form_id: str = "30_benh_an_dau") -> Dict[str, Any]:
        """Rule-based clinical extraction when external LLM is offline or no API key is set."""
        if form_id != "30_benh_an_dau":
            return self._rule_based_fallback_moh(text, form_id)
        lower = text.lower()
        updates: List[Dict[str, Any]] = []

        # 1. Trang 1: Thông tin hành chính
        name_match = re.search(r"(?:bệnh nhân|tên là|họ tên|họ và tên)[:\s]+([A-ZÀ-Ỵa-zà-ỹ\s]{2,35}?)(?:,|\.|\s+\d|\s+tuổi|\n|$)", text, re.IGNORECASE)
        if name_match:
            p_name = name_match.group(1).strip()
            if len(p_name) > 2 and not any(w in p_name.lower() for w in ["khám", "bác sĩ", "bị đau", "triệu chứng"]):
                updates.append({"page": 1, "field_id": "patient_name", "value": p_name.title(), "type": "text"})

        age_match = re.search(r"(\d{1,3})\s*(?:tuổi|t\b)", lower)
        if age_match:
            try:
                age_val = int(age_match.group(1))
                if 1 <= age_val <= 120:
                    updates.append({"page": 1, "field_id": "age", "value": str(age_val), "type": "text"})
            except ValueError:
                pass

        if "nam" in lower and not "nữ" in lower:
            updates.append({"page": 1, "field_id": "gender", "value": "Nam", "type": "text"})
        elif "nữ" in lower:
            updates.append({"page": 1, "field_id": "gender", "value": "Nữ", "type": "text"})

        phone_match = re.search(r"(?:sđt|điện thoại|số điện thoại|liên hệ)[:\s]*(0\d{8,11}|\+84\d{8,11})", text, re.IGNORECASE)
        if phone_match:
            updates.append({"page": 1, "field_id": "mobile_phone", "value": phone_match.group(1).strip(), "type": "text"})

        addr_match = re.search(r"(?:địa chỉ|ở|tại|quê ở)[:\s]*([^,\.\n;]+(?:hà nội|tp\.hcm|đà nẵng|hải phòng|cần thơ|cầu giấy|hoàn kiếm|ba đình|đống đa|mỹ đình|quận|phường|tỉnh|thành phố)[^,\.\n;]*)", text, re.IGNORECASE)
        if addr_match:
            updates.append({"page": 1, "field_id": "address", "value": addr_match.group(1).strip(), "type": "text"})

        doc_match = re.search(r"(?:bác sĩ|bs|bác sỹ)[:\s]*([A-ZÀ-Ỵa-zà-ỹ\.\s]{3,25})", text)
        if doc_match:
            doc_name = doc_match.group(1).strip()
            if not any(w in doc_name.lower() for w in ["chẩn đoán", "kết luận", "cho biết"]):
                updates.append({"page": 1, "field_id": "physician_name", "value": doc_name.title(), "type": "text"})

        # Lý do khám / Hội chứng chính
        main_match = re.search(r"(?:hội chứng|bị|đau|khám vì|lý do khám|triệu chứng)[:\s]*([^\.\n;]+)", text, re.IGNORECASE)
        if main_match:
            syndrome = main_match.group(1).strip()
            if len(syndrome) > 3:
                updates.append({"page": 1, "field_id": "main_syndrome", "value": syndrome.capitalize(), "type": "text"})

        # 2. Trang 2: Tiền sử & Dị ứng
        allergy_match = re.search(r"(?:dị ứng|dị ứng với|không dị ứng)[:\s]*([^\.\n;]+)", text, re.IGNORECASE)
        if allergy_match:
            updates.append({"page": 2, "field_id": "allergies", "value": allergy_match.group(0).strip(), "type": "text"})

        disease_match = re.search(r"(?:đang điều trị|tiền sử bệnh|bệnh nền|mắc bệnh)[:\s]*([^\.\n;]+)", text, re.IGNORECASE)
        if disease_match:
            updates.append({"page": 2, "field_id": "current_treated_diseases", "value": disease_match.group(1).strip(), "type": "text"})

        surg_match = re.search(r"(?:từng phẫu thuật|phẫu thuật|mổ|tiểu phẫu)[:\s]*([^\.\n;]+)", text, re.IGNORECASE)
        if surg_match:
            updates.append({"page": 2, "field_id": "past_surgical_interventions", "value": surg_match.group(0).strip(), "type": "text"})

        med_match = re.search(r"(?:đang dùng thuốc|uống thuốc|dùng thuốc|đơn thuốc)[:\s]*([^\.\n;]+)", text, re.IGNORECASE)
        if med_match:
            updates.append({"page": 2, "field_id": "medications_and_dosage", "value": med_match.group(1).strip(), "type": "text"})

        if "không dùng thuốc chống đông" in lower or "không có chống đông" in lower:
            updates.append({"page": 2, "field_id": "under_anticoagulants", "value": "Không", "type": "text"})
        elif "thuốc chống đông" in lower or "kháng đông" in lower:
            updates.append({"page": 2, "field_id": "under_anticoagulants", "value": "Có sử dụng", "type": "text"})

        # 3. Trang 3: Đặc tính cơn đau & Khởi phát & Cường độ & Yếu tố tăng đau
        loc_match = re.search(r"(?:vị trí ban đầu|đau ở|đau tại|vị trí đau|vùng đau)[:\s]*([^\.\n,;]+)", text, re.IGNORECASE)
        if loc_match:
            updates.append({"page": 3, "field_id": "primary_location", "value": loc_match.group(1).strip().capitalize(), "type": "text"})

        ext_match = re.search(r"(?:lan xuống|lan sang|lan ra|vị trí lan tỏa|hướng lan)[:\s]*([^\.\n,;]+)", text, re.IGNORECASE)
        if ext_match:
            updates.append({"page": 3, "field_id": "extension", "value": ext_match.group(1).strip().capitalize(), "type": "text"})

        evo_match = re.search(r"(?:diễn biến|tiến triển|sự tiến triển)[:\s]*([^\.\n;]+)", text, re.IGNORECASE)
        if evo_match:
            updates.append({"page": 3, "field_id": "evolution", "value": evo_match.group(1).strip().capitalize(), "type": "text"})

        act_match = re.search(r"(?:loại hoạt động|khi hoạt động|hoạt động làm tăng)[:\s]*([^\.\n;]+)", text, re.IGNORECASE)
        if act_match:
            updates.append({"page": 3, "field_id": "type_of_activity", "value": act_match.group(1).strip().capitalize(), "type": "text"})

        descriptor_keywords = [
            ("electric_shock", ["điện giật", "nhói như điện", "giật nhói"]),
            ("burning", ["nóng rát", "bỏng rát", "nóng như lửa", "rát"]),
            ("tingling", ["châm chích", "ngứa râm ran", "kim châm"]),
            ("stabbing", ["dao đâm", "dao cắt", "như dao cắt", "cắt", "nhói buốt", "châm vào", "buốt"]),
            ("pins_and_needles", ["tê bì", "tê châm chích", "tê buốt", "tê"]),
            ("crushed", ["bóp nghẹt", "đè nặng", "nặng ngực", "thắt lại"]),
            ("clenching", ["đau thắt", "siết chặt"]),
            ("slenderness", ["đau âm ỉ", "âm ỉ"]),
            ("scratching", ["ngứa ngáy", "ngứa"]),
            ("beating", ["đập giật", "nhịp đập", "giật theo mạch", "cú đấm"]),
            ("radiating", ["lan xuống", "lan tỏa", "lan ra", "lan sang"]),
            ("cramps", ["chuột rút", "co rút"]),
            ("suddenly", ["đột ngột", "bất ngờ"]),
            ("progressive", ["tăng dần", "từ từ", "tăng lên"]),
            ("spontaneously", ["tự nhiên", "tự phát"]),
            ("trigger", ["kích thích", "chạm vào", "khi chạm", "nhói"]),
            ("continuous_pain", ["đau liên tục", "liên tục không dứt", "liên tục"]),
            ("intermittent_pain", ["từng hồi", "ngắt quãng", "từng đợt"]),
            ("pain_by_crisis", ["theo cơn", "từng cơn", "cơn đau"]),
            ("provocated_pain", ["đau do kích thích", "kích thích đau"]),
            ("spontaneous_pain", ["tự phát ban ngày", "cơn đau tự phát"]),
            ("mechanical", ["cơ học", "tác động cơ học"]),
            ("movement", ["vận động", "nhai", "cử động", "động đậy", "cạo râu"]),
            ("walking", ["đi bộ", "đi lại", "bước đi"]),
            ("distance", ["khoảng cách", "đi xa"]),
            ("positional", ["tư thế", "thay đổi tư thế"]),
            ("standing", ["đứng lâu", "khi đứng", "đứng"]),
            ("lying", ["nằm yên", "nằm nghỉ", "bất động", "khi nằm"]),
            ("sitting", ["ngồi lâu", "khi ngồi", "ngồi"]),
            ("skin_contact", ["chạm vào da", "tiếp xúc da", "chạm vào", "sờ vào"]),
            ("simple_contact", ["tiếp xúc đơn thuần", "chạm nhẹ"]),
            ("local_cold", ["gặp lạnh", "nước lạnh", "trời rét", "rửa mặt"]),
            ("local_heat", ["gặp nóng", "nước nóng", "trời nóng"]),
            ("other_factors", ["yếu tố khác"]),
            ("stress", ["căng thẳng", "stress", "áp lực"]),
            ("fatigue", ["mệt mỏi", "kiệt sức"]),
            ("others", ["khác"])
        ]
        for field_id, kws in descriptor_keywords:
            if any(kw in lower for kw in kws):
                updates.append({"page": 3, "field_id": field_id, "checked": True, "type": "checkbox"})

        # Trang 4: Tác động cuộc sống hàng ngày
        if "sinh hoạt gia đình" in lower or "việc nhà" in lower:
            updates.append({"page": 4, "field_id": "family_activities", "value": "Bị ảnh hưởng nhiều do cơn đau", "type": "text"})
            updates.append({"page": 4, "field_id": "family_activities", "checked": True, "type": "checkbox"})
        if "mất ngủ" in lower or "khó ngủ" in lower or "giấc ngủ" in lower:
            updates.append({"page": 4, "field_id": "sleep", "value": "Thường xuyên mất ngủ vì đau", "type": "text"})
            updates.append({"page": 4, "field_id": "sleep", "checked": True, "type": "checkbox"})
        if "công việc" in lower or "nghỉ việc" in lower or "làm việc" in lower:
            updates.append({"page": 4, "field_id": "work", "value": "Giảm năng suất và khó tập trung", "type": "text"})
            updates.append({"page": 4, "field_id": "work", "checked": True, "type": "checkbox"})
        if "tâm trạng" in lower or "lo âu" in lower:
            updates.append({"page": 4, "field_id": "mood", "value": "Hay cáu gắt và lo lắng", "type": "text"})
            updates.append({"page": 4, "field_id": "mood", "checked": True, "type": "checkbox"})
        if "không thể lái xe" in lower or "mất tự chủ" in lower:
            updates.append({"page": 4, "field_id": "loss_of_autonomy", "value": "Không thể tự lái xe một mình", "type": "text"})
            updates.append({"page": 4, "field_id": "loss_of_autonomy", "checked": True, "type": "checkbox"})


        # 4. Trang 5: Thang điểm VAS (0-10)
        vas_now_match = re.search(r"(?:hiện tại[^\d\.\n,;]*|thang vas[^\d\.\n,;]*|vas[^\d\.\n,;]*|thang điểm[^\d\.\n,;]*|điểm đau[^\d\.\n,;]*|mức[^\d\.\n,;]*)(\d{1,2})\s*(?:\/\s*10|điểm|\b)", lower)
        if not vas_now_match:
            vas_now_match = re.search(r"(\d{1,2})\s*\/\s*10", lower)

        if vas_now_match:
            try:
                vas_val = min(10, max(0, int(vas_now_match.group(1))))
                updates.append({"page": 5, "field_id": "vas_now", "value": vas_val, "type": "vas"})
            except ValueError:
                pass
        else:
            if "đau dữ dội" in lower or "đau không chịu nổi" in lower or "điện giật" in lower:
                updates.append({"page": 5, "field_id": "vas_now", "value": 8, "type": "vas"})
            elif "đau nhiều" in lower or "đau tăng" in lower:
                updates.append({"page": 5, "field_id": "vas_now", "value": 6, "type": "vas"})
            elif "đau nhẹ" in lower or "âm ỉ" in lower:
                updates.append({"page": 5, "field_id": "vas_now", "value": 3, "type": "vas"})

        vas_avg_match = re.search(r"(?:trung bình|4 tuần qua)[^\d\.\n,;]*(\d{1,2})\s*(?:\/\s*10|điểm|\b)", lower)
        if vas_avg_match:
            try:
                updates.append({"page": 5, "field_id": "vas_average_4weeks", "value": int(vas_avg_match.group(1)), "type": "vas"})
            except ValueError:
                pass

        # 5. Trang 6: Rating Levels (0-5)
        if "nóng rát" in lower or "bỏng rát" in lower:
            updates.append({"page": 6, "field_id": "p6_q1", "value": 4, "type": "rating_level"})
        if "châm chích" in lower or "râm ran" in lower:
            updates.append({"page": 6, "field_id": "p6_q2", "value": 4, "type": "rating_level"})
        if "quần áo" in lower or "chạm nhẹ" in lower:
            updates.append({"page": 6, "field_id": "p6_q3", "value": 3, "type": "rating_level"})
        if "điện giật" in lower or "giật nhói" in lower:
            updates.append({"page": 6, "field_id": "p6_q4", "value": 5, "type": "rating_level"})
        if "tắm" in lower or "nước nóng" in lower or "nước lạnh" in lower:
            updates.append({"page": 6, "field_id": "p6_q5", "value": 2, "type": "rating_level"})
        if "tê bì" in lower or "tê cóng" in lower or "tê" in lower:
            updates.append({"page": 6, "field_id": "p6_q6", "value": 4, "type": "rating_level"})
        if "ấn nhẹ" in lower or "ngón tay" in lower:
            updates.append({"page": 6, "field_id": "p6_q7", "value": 3, "type": "rating_level"})

        # Trang 7: Diễn tiến & Thước đo 0-38
        if "từng cơn" in lower:
            updates.append({"page": 7, "field_id": "course_3", "checked": True, "type": "checkbox"})
        elif "liên tục" in lower:
            updates.append({"page": 7, "field_id": "course_1", "checked": True, "type": "checkbox"})
        
        scale_match = re.search(r"(?:thước đo|điểm thước|thang điểm 0-38|thang 0-38|điểm phân loại)[^\d]*(\d{1,2})", lower)
        if scale_match:
            updates.append({"page": 7, "field_id": "pain_scale_score", "value": scale_match.group(1), "type": "text"})

        # 6. Trang 8: Bảng DN4 Checkbox
        dn4_mapping = [
            ("dn4_burning", ["nóng rát", "bỏng rát"]),
            ("dn4_painful_cold", ["lạnh buốt", "đau buốt khi lạnh", "đau lạnh"]),
            ("dn4_electric_shocks", ["điện giật", "giật nhói", "nhói như điện"]),
            ("dn4_pins_needles", ["tê bì", "tê buốt", "tê châm chích", "kim châm"]),
            ("dn4_tingling", ["châm chích", "ngứa râm ran", "râm ran"]),
            ("dn4_numbness", ["tê cóng", "mất cảm giác", "tê"]),
            ("dn4_itching", ["ngứa ngáy", "ngứa"]),
            ("dn4_hypoesthesia_touch", ["giảm cảm giác xúc giác", "mất cảm giác chạm", "mất cảm giác tiếp xúc"]),
            ("dn4_hypoesthesia_prick", ["giảm cảm giác châm kim", "mất cảm giác chích kim", "châm kim"]),
            ("dn4_brushing", ["tăng đau khi cọ xát", "cọ xát", "quẹt chổi", "chạm vào"])
        ]
        for field_id, kws in dn4_mapping:
            if any(kw in lower for kw in kws):
                updates.append({"page": 8, "field_id": field_id, "checked": True, "type": "checkbox"})

        # 7. Trang 9: Tiêu chuẩn Budapest CRPS
        crps_mapping = [
            ("crps_allodynia", ["loạn cảm đau", "allodynia"]),
            ("crps_hyperalgesia", ["tăng cảm giác đau", "hyperalgesia"]),
            ("crps_skin_temp_diff", ["nhiệt độ da", "nóng lạnh không đều"]),
            ("crps_skin_colour_diff", ["thay đổi màu sắc da", "đỏ da", "tái da"]),
            ("crps_swelling_asymmetry", ["sưng nề", "phù nề", "sưng"]),
            ("crps_sweating_asymmetry", ["tiết mồ hôi", "vã mồ hôi"]),
            ("crps_decreased_movement", ["giảm biên độ vận động", "hạn chế vận động"]),
            ("crps_motor_symptoms", ["run giật cơ", "yếu cơ"]),
            ("crps_trophic_changes", ["loạn dưỡng móng", "rụng lông", "teo da"])
        ]
        for field_id, kws in crps_mapping:
            if any(kw in lower for kw in kws):
                updates.append({"page": 9, "field_id": field_id, "checked": True, "type": "checkbox"})

        # 8. Trang 10 & 11: Thang trầm cảm Beck BDI
        beck_score_match = re.search(r"(?:trầm cảm beck|điểm beck|beck)[^\d]*(\d{1,2})", lower)
        if beck_score_match:
            b_val = int(beck_score_match.group(1))
            updates.append({"page": 11, "field_id": "beck_score", "value": str(b_val), "type": "text"})
            if b_val <= 3:
                updates.append({"page": 11, "field_id": "beck_level", "value": "Không có biểu hiện trầm cảm", "type": "text"})
            elif b_val <= 7:
                updates.append({"page": 11, "field_id": "beck_level", "value": "Trầm cảm mức độ nhẹ", "type": "text"})
            elif b_val <= 15:
                updates.append({"page": 11, "field_id": "beck_level", "value": "Trầm cảm mức độ vừa", "type": "text"})
            else:
                updates.append({"page": 11, "field_id": "beck_level", "value": "Trầm cảm mức độ nặng", "type": "text"})

        if "buồn" in lower:
            updates.append({"page": 10, "group_id": "A", "field_id": "beck_group_a", "score": 1, "value": 1, "type": "beck_score"})
        if "bi quan" in lower or "tương lai" in lower:
            updates.append({"page": 10, "group_id": "B", "field_id": "beck_group_b", "score": 2, "value": 2, "type": "beck_score"})
        if "thất bại" in lower:
            updates.append({"page": 10, "group_id": "C", "field_id": "beck_group_c", "score": 1, "value": 1, "type": "beck_score"})
        if "tội lỗi" in lower:
            updates.append({"page": 10, "group_id": "E", "field_id": "beck_group_e", "score": 1, "value": 1, "type": "beck_score"})
        if "quyết định" in lower:
            updates.append({"page": 11, "group_id": "I", "field_id": "beck_group_i", "score": 1, "value": 1, "type": "beck_score"})
        if "mệt mỏi" in lower:
            updates.append({"page": 11, "group_id": "L", "field_id": "beck_group_l", "score": 2, "value": 2, "type": "beck_score"})

        # 9. Trang 15 & 16: Tổng hợp lâm sàng, Căn nguyên & Thuốc
        diag_match = re.search(r"(?:chẩn đoán|kết luận|bị bệnh)[:\s]*([^\.\n;]+)", text, re.IGNORECASE)
        if diag_match:
            d_txt = diag_match.group(1).strip().capitalize()
            updates.append({"page": 15, "field_id": "clinical_synthesis", "value": d_txt, "type": "text"})
            updates.append({"page": 16, "field_id": "diagnostic_etiology", "value": d_txt, "type": "text"})
            updates.append({"page": 16, "field_id": "topographic_diagnostic", "value": d_txt, "type": "text"})
            updates.append({"page": 16, "field_id": "target_pain_location", "value": d_txt, "type": "text"})

        if "pregabalin" in lower:
            updates.append({"page": 15, "field_id": "treatment_name_1", "value": "Pregabalin 75mg", "type": "text"})
            updates.append({"page": 15, "field_id": "treatment_duration_1", "value": "30 ngày", "type": "text"})
            updates.append({"page": 15, "field_id": "treatment_tolerability_1", "value": "Dung nạp tốt", "type": "text"})
            updates.append({"page": 15, "field_id": "treatment_effect_1", "value": "Giảm đau 40%", "type": "text"})
        if "paracetamol" in lower:
            updates.append({"page": 15, "field_id": "treatment_name_2", "value": "Paracetamol 500mg", "type": "text"})
            updates.append({"page": 15, "field_id": "treatment_duration_2", "value": "Khi đau nhiều", "type": "text"})
            updates.append({"page": 15, "field_id": "treatment_tolerability_2", "value": "Tốt", "type": "text"})

        # 10. Trang 17: Thủ thuật can thiệp (Invasive treatment)
        icd_match = re.search(r"(?:mã icd-10|icd10|icd-10|icd)[:\s]*([A-Z]\d{2}(?:\.\d+)?)", text, re.IGNORECASE)
        if icd_match:
            updates.append({"page": 17, "field_id": "icd10_code", "value": icd_match.group(1).strip().upper(), "type": "text"})

        proc_match = re.search(r"(?:chỉ định thủ thuật|thủ thuật|phong bế|can thiệp)[:\s]*([^\.\n;]+)", text, re.IGNORECASE)
        if proc_match:
            updates.append({"page": 17, "field_id": "procedure_type", "value": proc_match.group(0).strip().capitalize(), "type": "text"})
            updates.append({"page": 17, "field_id": "procedure_report", "value": f"Thực hiện thủ thuật {proc_match.group(0).strip()} an toàn, bệnh nhân dung nạp tốt.", "type": "text"})
            updates.append({"page": 17, "field_id": "oral_benefits_risks", "checked": True, "type": "checkbox"})

        # 11. Trang 18: Chẩn đoán định hướng & Kế hoạch (Orientation & Plan)
        plan_match = re.search(r"(?:kế hoạch|phác đồ|chiến lược)[:\s]*([^\.\n;]+)", text, re.IGNORECASE)
        if plan_match:
            updates.append({"page": 18, "field_id": "treatment_plan", "value": plan_match.group(1).strip().capitalize(), "type": "text"})
        if any(w in lower for w in ["đồng ý", "nhất trí", "chấp nhận"]):
            updates.append({"page": 18, "field_id": "patient_acceptance_yes", "checked": True, "type": "checkbox"})

        # 12. Trang 19: Tái khám
        reexam_match = re.search(r"(?:hẹn khám|tái khám|khám lại)[:\s]*([^\.\n;]+)", text, re.IGNORECASE)
        if reexam_match:
            updates.append({"page": 19, "field_id": "followup_1_next_app", "value": reexam_match.group(1).strip(), "type": "text"})
            updates.append({"page": 19, "field_id": "followup_1_next_step", "value": "Theo dõi đáp ứng điều trị và điều chỉnh liều", "type": "text"})

        return {
            "success": True,
            "message": f"AI (Quy tắc Lâm sàng Offline) đã trích xuất và tự động điền {len(updates)} trường dữ liệu vào Bệnh Án Đau 19 Trang.",
            "updates": updates,
            "provider": "Rule-based Clinical NLP (Offline Mode)"
        }

    def _rule_based_fallback_moh(self, text: str, form_id: str) -> Dict[str, Any]:
        """Offline Clinical NLP fallback cho 29 mẫu Bộ Y tế & biểu mẫu mở rộng."""
        from src.services.prompt_builder import prompt_builder
        allowed = prompt_builder.get_allowed_fields(form_id)
        lower = text.lower()
        updates: List[Dict[str, Any]] = []

        def _add(fid: str, val: Any, is_chk: bool = False) -> None:
            if fid not in allowed:
                return
            meta = allowed[fid]
            item: Dict[str, Any] = {
                "page": meta.get("page", 1),
                "section": meta.get("section", ""),
                "field_id": fid,
                "type": meta.get("type", "text"),
            }
            if is_chk or item["type"] == "checkbox":
                item["checked"] = bool(val)
            else:
                item["value"] = val
            updates.append(item)

        name_match = re.search(r"(?:bệnh nhân|tên là|họ tên|họ và tên|chào bác|chào anh|chào chị|ông|bà|bé)[:\s]+([A-ZÀ-Ỵa-zà-ỹ\s]{2,35}?)(?:,|\.|\s+\d|\s+tuổi|\n|$)", text, re.IGNORECASE)
        if name_match:
            p_name = name_match.group(1).strip()
            if len(p_name) > 2 and not any(w in p_name.lower() for w in ["khám", "bác sĩ", "bị đau", "triệu chứng"]):
                _add("hanhChinh.hoVaTen", p_name.upper())

        age_match = re.search(r"(\d{1,3})\s*(?:tuổi|t\b)", lower)
        if age_match:
            try:
                av = int(age_match.group(1))
                if 1 <= av <= 120:
                    _add("hanhChinh.tuoi", str(av))
            except ValueError:
                pass

        if "nam" in lower and "nữ" not in lower:
            _add("hanhChinh.gioi", 1)
        elif "nữ" in lower:
            _add("hanhChinh.gioi", 2)

        bp_match = re.search(r"(?:huyết áp|ha)[:\s]*(\d{2,3}\s*/\s*\d{2,3})", lower)
        if bp_match:
            _add("benhAn.khamBenh.sinhHieu.huyetAp", bp_match.group(1).replace(" ", ""))
        hr_match = re.search(r"(?:mạch|nhịp tim)[:\s]*(\d{2,3})", lower)
        if hr_match:
            _add("benhAn.khamBenh.sinhHieu.mach", hr_match.group(1))
        temp_match = re.search(r"(?:nhiệt độ|sốt)[:\s]*(\d{2}(?:[.,]\d)?)", lower)
        if temp_match:
            _add("benhAn.khamBenh.sinhHieu.nhietDo", temp_match.group(1).replace(",", "."))
        rr_match = re.search(r"(?:nhịp thở)[:\s]*(\d{1,2})", lower)
        if rr_match:
            _add("benhAn.khamBenh.sinhHieu.nhipTho", rr_match.group(1))
        wt_match = re.search(r"(?:cân nặng|nặng)[:\s]*(\d{1,3}(?:[.,]\d)?)\s*kg", lower)
        if wt_match:
            _add("benhAn.khamBenh.sinhHieu.canNang", wt_match.group(1).replace(",", "."))

        reason_match = re.search(r"(?:lý do vào viện|vì|đến khám vì|than phiền)[:\s]*([^\.\n;]+)", text, re.IGNORECASE)
        if reason_match:
            _add("benhAn.lyDoVaoVien", reason_match.group(1).strip().capitalize())

        diag_match = re.search(r"(?:chẩn đoán|kết luận|hướng tới)[:\s]*([^\.\n;]+)", text, re.IGNORECASE)
        if diag_match:
            d_txt = diag_match.group(1).strip().capitalize()
            _add("benhAn.chanDoanKhoa.benhChinh", d_txt)
            _add("benhAn.khamBenh.chanDoanBanDau", d_txt)

        plan_match = re.search(r"(?:hướng điều trị|kế hoạch|chỉ định|xử trí)[:\s]*([^\.\n;]+)", text, re.IGNORECASE)
        if plan_match:
            p_txt = plan_match.group(1).strip().capitalize()
            _add("benhAn.huongDieuTri", p_txt)
            _add("benhAn.khamBenh.daXuLy", p_txt)

        if "dị ứng" in lower:
            has_no_allergy = any(p in lower for p in ["không dị ứng", "chưa ghi nhận dị ứng"])
            _add("benhAn.hoiBenh.dacDiemLienQuan.diUng.checked", not has_no_allergy, is_chk=True)

        return {
            "success": True,
            "message": f"AI (Quy tắc Lâm sàng Offline) đã điền {len(updates)} trường cho biểu mẫu {form_id}.",
            "updates": updates,
            "provider": "Rule-based Clinical NLP (Offline Mode)"
        }

    async def _call_gemini(self, api_key: str, prompt_content: str, system_prompt: Optional[str] = None) -> Dict[str, Any]:
        """Call Google Gemini REST API (Gemini 2.5 Flash / 1.5 Flash) with compact JSON Schema & fallback."""
        sys_prompt = system_prompt or SYSTEM_PROMPT
        model_name = self._gemini_model()
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": sys_prompt + "\n\n" + prompt_content}
                    ]
                }
            ],
            "generationConfig": {
                "response_mime_type": "application/json",
                "response_json_schema": get_gemini_response_json_schema(),
                "temperature": 0.1
            }
        }

        async with httpx.AsyncClient(timeout=45.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            if response.status_code == 400:
                logger.warning(f"[Gemini] Structured schema rejected (HTTP 400), retrying with plain JSON mode: {response.text[:160]}")
                payload["generationConfig"] = {
                    "response_mime_type": "application/json",
                    "temperature": 0.1
                }
                response = await client.post(url, headers=headers, json=payload)
            if response.status_code != 200:
                raise RuntimeError(f"Google Gemini HTTP {response.status_code}: {response.text[:200]}")

            result = response.json()
            raw_text = result["candidates"][0]["content"]["parts"][0]["text"]
            parsed = self._clean_and_parse_json(raw_text)
            parsed["success"] = True
            parsed["provider"] = f"Google Gemini ({model_name})"
            return parsed

    async def _call_groq(self, api_key: str, prompt_content: str, system_prompt: Optional[str] = None) -> Dict[str, Any]:
        """Call Groq API with model: qwen/qwen3.6-27b."""
        sys_prompt = system_prompt or SYSTEM_PROMPT
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": "qwen/qwen3.6-27b",
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": prompt_content}
            ],
            "temperature": 0.1,
            "response_format": {"type": "json_object"}
        }

        async with httpx.AsyncClient(timeout=45.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            if response.status_code != 200:
                raise RuntimeError(f"Groq HTTP {response.status_code}: {response.text[:200]}")

            result = response.json()
            raw_text = result["choices"][0]["message"]["content"]
            parsed = self._clean_and_parse_json(raw_text)
            parsed["success"] = True
            parsed["provider"] = "Groq (qwen3.6-27b)"
            return parsed

    async def _call_openai(self, api_key: str, prompt_content: str, system_prompt: Optional[str] = None) -> Dict[str, Any]:
        """Call OpenAI API (gpt-4o-mini) with compact Strict JSON Schema & fallback."""
        sys_prompt = system_prompt or SYSTEM_PROMPT
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": prompt_content}
            ],
            "temperature": 0.1,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "clinical_form_updates",
                    "strict": True,
                    "schema": get_compact_json_schema(),
                },
            },
        }

        async with httpx.AsyncClient(timeout=45.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            if response.status_code in (400, 422):
                logger.warning(f"[OpenAI] Strict json_schema rejected (HTTP {response.status_code}), falling back to json_object.")
                payload["response_format"] = {"type": "json_object"}
                response = await client.post(url, headers=headers, json=payload)
            if response.status_code != 200:
                raise RuntimeError(f"OpenAI HTTP {response.status_code}: {response.text[:200]}")

            result = response.json()
            raw_text = result["choices"][0]["message"]["content"]
            parsed = self._clean_and_parse_json(raw_text)
            parsed["success"] = True
            parsed["provider"] = "OpenAI (gpt-4o-mini)"
            return parsed

    async def _call_thinklabs(self, api_key: str, prompt_content: str, system_prompt: Optional[str] = None) -> Dict[str, Any]:
        """Call Thinklabs Gateway LLM (gemma-4-26b-a4b-it-4bit-MLX-VLM)."""
        sys_prompt = system_prompt or SYSTEM_PROMPT
        base_url = os.getenv("THINKLABS_API_BASE_URL", "https://llm-gateway-ih2.thinklabs.com.vn/v1").rstrip("/")
        model_name = os.getenv("THINKLABS_MODEL_NAME", "gemma-4-26b-a4b-it-4bit-MLX-VLM")
        url = f"{base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        full_prompt = f"{sys_prompt}\n\n{prompt_content}"
        payload = {
            "model": model_name,
            "messages": [
                {"role": "user", "content": full_prompt}
            ],
            "temperature": 0.1,
            "max_tokens": 4500
        }

        async with httpx.AsyncClient(timeout=45.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            if response.status_code != 200:
                raise RuntimeError(f"Thinklabs HTTP {response.status_code}: {response.text[:200]}")

            result = response.json()
            raw_text = result["choices"][0]["message"]["content"]
            parsed = self._clean_and_parse_json(raw_text)
            parsed["success"] = True
            parsed["provider"] = f"Thinklabs Gemma ({model_name})"
            return parsed

    async def _call_openrouter(self, api_key: str, model_name: str, prompt_content: str, system_prompt: Optional[str] = None) -> Dict[str, Any]:
        """Call OpenRouter API with compact Strict JSON Schema & automatic fallback to json_object."""
        sys_prompt = system_prompt or SYSTEM_PROMPT
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:8005",
            "X-Title": "Auto Fill Form Clinical AI"
        }
        payload = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": prompt_content}
            ],
            "temperature": 0.1,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "clinical_form_updates",
                    "strict": True,
                    "schema": get_compact_json_schema(),
                },
            },
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            if response.status_code in (400, 422):
                logger.warning(f"[OpenRouter:{model_name}] json_schema rejected (HTTP {response.status_code}), falling back to json_object.")
                payload["response_format"] = {"type": "json_object"}
                response = await client.post(url, headers=headers, json=payload)
            elif response.status_code == 200:
                try:
                    probe = response.json()
                except Exception:
                    probe = None
                if isinstance(probe, dict) and "error" in probe:
                    err_str = str(probe["error"]).lower()
                    if any(k in err_str for k in ("schema", "response_format", "json_schema", "structured")):
                        logger.warning(f"[OpenRouter:{model_name}] json_schema unsupported ({probe['error']}), falling back to json_object.")
                        payload["response_format"] = {"type": "json_object"}
                        response = await client.post(url, headers=headers, json=payload)

            if response.status_code != 200:
                raise RuntimeError(f"OpenRouter [{model_name}] HTTP {response.status_code}: {response.text[:250]}")

            result = response.json()
            if "error" in result:
                raise RuntimeError(f"OpenRouter [{model_name}] API Error: {result['error']}")

            raw_text = result["choices"][0]["message"]["content"]
            parsed = self._clean_and_parse_json(raw_text)
            parsed["success"] = True
            parsed["provider"] = f"OpenRouter ({model_name})"
            return parsed

    def _clean_and_parse_json(self, raw_text: str) -> Dict[str, Any]:
        """Clean markdown wrapping, trailing commas, and safely parse JSON with updates-first recovery."""
        cleaned = raw_text.strip()
        # Strip codeblock wrappers
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        cleaned = cleaned.strip()

        # Remove trailing commas before closing braces/brackets
        cleaned_fixed = re.sub(r",\s*([\}\]])", r"\1", cleaned)

        # Try fixing missing closing brackets if truncated at the end
        if cleaned_fixed.count('{') > cleaned_fixed.count('}'):
            cleaned_fixed += '}' * (cleaned_fixed.count('{') - cleaned_fixed.count('}'))
        if cleaned_fixed.count('[') > cleaned_fixed.count(']'):
            cleaned_fixed += ']' * (cleaned_fixed.count('[') - cleaned_fixed.count(']'))

        try:
            res = json.loads(cleaned_fixed)
            if isinstance(res, dict) and "updates" in res:
                return res
        except Exception:
            pass

        # Match outermost JSON object { ... }
        match = re.search(r'\{.*\}', cleaned, re.DOTALL)
        if match:
            blob = match.group(0)
            blob_fixed = re.sub(r",\s*([\}\]])", r"\1", blob)
            if blob_fixed.count('{') > blob_fixed.count('}'):
                blob_fixed += '}' * (blob_fixed.count('{') - blob_fixed.count('}'))
            if blob_fixed.count('[') > blob_fixed.count(']'):
                blob_fixed += ']' * (blob_fixed.count('[') - blob_fixed.count(']'))
            try:
                res = json.loads(blob_fixed)
                if isinstance(res, dict) and "updates" in res:
                    return res
            except Exception:
                pass

        # --- Fallback: Extract individual update item dicts if JSON truncated ---
        extracted_updates = []
        # Find all JSON object patterns containing "field_id"
        dict_matches = re.findall(r'\{\s*"page"\s*:\s*\d+[^}]*\}', cleaned, re.DOTALL)
        for dm in dict_matches:
            dm_fixed = re.sub(r",\s*([\}\]])", r"\1", dm)
            try:
                item = json.loads(dm_fixed)
                if isinstance(item, dict) and "field_id" in item:
                    extracted_updates.append(item)
            except Exception:
                pass

        if extracted_updates:
            return {
                "message": "Đã trích xuất và phục hồi các trường dữ liệu thành công.",
                "updates": extracted_updates
            }

        return {
            "message": raw_text[:300],
            "updates": []
        }

    # =========================================================================
    # PHA 3: ROLE ASSIGNMENT (BÁC SĨ / BỆNH NHÂN / NGƯỜI NHÀ) BẰNG LLM VÀ FALLBACK
    # =========================================================================
    async def assign_roles(
        self,
        raw_turns: List[Dict[str, Any]],
        custom_provider: Optional[str] = None,
        custom_key: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Phân vai Bác sĩ, Bệnh nhân, và Người nhà.
        """
        if not raw_turns:
            return {"status": "success", "speakers": {}, "labeled_turns": []}


        # Chuỗi fallback phân vai: OpenRouter -> Gemini -> Thinklabs -> Groq -> OpenAI
        candidate_providers = self.build_provider_chain(custom_provider, custom_key)
        if not candidate_providers and custom_provider:
            candidate_providers = self.build_provider_chain()

        # Chuẩn bị danh sách lượt thoại rút gọn cho LLM
        lines = []
        speaker_ids = set()
        for t in raw_turns:
            tid = t.get("id", "turn")
            spk = t.get("speaker_id", "speaker_0")
            txt = t.get("text", "").strip()
            speaker_ids.add(spk)
            lines.append(f"[{tid}] {spk}: {txt}")
        
        transcript_sample = "\n".join(lines[:120])
        unique_spks = sorted(list(speaker_ids))

        prompt_content = f"""Dưới đây là đoạn hội thoại khám bệnh lâm sàng giữa các người nói: {', '.join(unique_spks)}
\"\"\"
{transcript_sample}
\"\"\"

NHIỆM VỤ:
Phân tích toàn bộ ngữ cảnh trao đổi và xác định vai trò của từng Speaker trong phòng khám:
- "consultant": Bác sĩ / Nhân viên y tế (người hỏi bệnh, thăm khám, kết luận bệnh, kê đơn thuốc, dặn dò).
- "patient": Bệnh nhân (người bệnh trực tiếp mô tả triệu chứng của bản thân, vị trí đau, cảm giác đau của mình).
- "family": Người nhà bệnh nhân (người đi cùng bệnh nhân, nói đỡ cho bệnh nhân, dùng ngôi 'ông ấy/bà ấy/chồng tôi/nhà tôi', trả lời thay khi bệnh nhân đau).
- "customer": Dự phòng cho bệnh nhân / người khám.

TRẢ VỀ DUY NHẤT MỘT ĐỐI TƯỢNG JSON VỚI CẤU TRÚC SAU (không có text nào ngoài JSON):
{{
  "speaker_mapping": {{
{chr(10).join([f'    "{spk}": "consultant" hoặc "patient" hoặc "family",' for spk in unique_spks])}
  }},
  "turn_exceptions": {{}},
  "reasoning": "Giải thích ngắn gọn lý do phân vai từng speaker"
}}"""

        mapping_result = None
        used_provider = "none"

        for prov_name, prov_key in candidate_providers:
            try:
                mapping_result = await self._call_llm_role_assign(prov_name, prov_key, prompt_content)
                if mapping_result and mapping_result.get("speaker_mapping"):
                    used_provider = prov_name
                    break
            except Exception as e:
                logger.warning(f"[RoleAssign LLM] {prov_name} thất bại ({e}), thử provider tiếp theo...")

        # Nếu toàn bộ LLM không thành công, chạy Fallback Rule-based
        if not mapping_result or not mapping_result.get("speaker_mapping"):
            return self._rule_based_role_assignment(raw_turns)

        spk_map = mapping_result.get("speaker_mapping", {})
        turn_exceptions = mapping_result.get("turn_exceptions", {})

        labeled_turns = []
        speakers = {}
        for t in raw_turns:
            t_copy = dict(t)
            tid = t_copy.get("id", "")
            orig_spk = t_copy.get("speaker_id", "speaker_0")
            
            # Ưu tiên turn exception nếu có, sau đó đến mapping toàn cục
            raw_role = turn_exceptions.get(tid) or spk_map.get(orig_spk, "patient")
            raw_role = raw_role.lower().strip()

            if raw_role in ["consultant", "doctor", "bac_si"]:
                role = "consultant"
                role_display = "Bác sĩ"
            elif raw_role in ["family", "relative", "nguoi_nha"]:
                role = "family"
                role_display = "Người nhà"
            else:
                role = "customer"
                role_display = "Bệnh nhân"

            t_copy["role"] = role
            t_copy["role_display"] = role_display
            labeled_turns.append(t_copy)

            if orig_spk not in speakers:
                speakers[orig_spk] = {
                    "role": role,
                    "role_display": role_display,
                    "confidence": 95
                }

        return {
            "status": "success",
            "provider": f"LLM Role Assignment ({used_provider})",
            "speakers": speakers,
            "labeled_turns": labeled_turns
        }

    async def _call_llm_role_assign(self, provider: str, api_key: str, prompt_content: str) -> Optional[Dict[str, Any]]:
        """Gọi LLM với payload ngắn gọn để lấy speaker mapping."""
        system_role_prompt = "Bạn là chuyên gia AI Y tế phân tích cấu trúc hội thoại lâm sàng Bác sĩ - Bệnh nhân - Người nhà."
        
        async with httpx.AsyncClient(timeout=40.0) as client:
            if provider.startswith("openrouter"):
                model_id = self._resolve_openrouter_model(provider)

                url = "https://openrouter.ai/api/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "http://localhost:8005",
                    "X-Title": "Auto Fill Form Role Assign"
                }
                payload = {
                    "model": model_id,
                    "messages": [
                        {"role": "system", "content": system_role_prompt},
                        {"role": "user", "content": prompt_content}
                    ],
                    "temperature": 0.1,
                    "response_format": {"type": "json_object"}
                }
                res = await client.post(url, headers=headers, json=payload)
                if res.status_code == 200:
                    raw_text = res.json()["choices"][0]["message"]["content"]
                    return json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.IGNORECASE))

            elif provider == "google":
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{self._gemini_model()}:generateContent?key={api_key}"
                payload = {
                    "contents": [{"parts": [{"text": system_role_prompt + "\n\n" + prompt_content}]}],
                    "generationConfig": {"response_mime_type": "application/json", "temperature": 0.1}
                }
                res = await client.post(url, headers={"Content-Type": "application/json"}, json=payload)
                if res.status_code == 200:
                    raw_text = res.json()["candidates"][0]["content"]["parts"][0]["text"]
                    return json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.IGNORECASE))
            
            elif provider == "thinklabs":
                base_url = os.getenv("THINKLABS_API_BASE_URL", "https://llm-gateway-ih2.thinklabs.com.vn/v1").rstrip("/")
                model_name = os.getenv("THINKLABS_MODEL_NAME", "gemma-4-26b-a4b-it-4bit-MLX-VLM")
                payload = {
                    "model": model_name,
                    "messages": [
                        {"role": "system", "content": system_role_prompt},
                        {"role": "user", "content": prompt_content}
                    ],
                    "temperature": 0.1,
                    "max_tokens": 1000
                }
                res = await client.post(f"{base_url}/chat/completions", headers={"Authorization": f"Bearer {api_key}"}, json=payload)
                if res.status_code == 200:
                    raw_text = res.json()["choices"][0]["message"]["content"]
                    return json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.IGNORECASE))

            elif provider == "openai":
                payload = {
                    "model": "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": system_role_prompt},
                        {"role": "user", "content": prompt_content}
                    ],
                    "temperature": 0.1,
                    "response_format": {"type": "json_object"}
                }
                res = await client.post("https://api.openai.com/v1/chat/completions", headers={"Authorization": f"Bearer {api_key}"}, json=payload)
                if res.status_code == 200:
                    raw_text = res.json()["choices"][0]["message"]["content"]
                    return json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.IGNORECASE))

            elif provider == "groq":
                url = "https://api.groq.com/openai/v1/chat/completions"
                payload = {
                    "model": "qwen/qwen-2.5-72b-instruct",
                    "messages": [
                        {"role": "system", "content": system_role_prompt},
                        {"role": "user", "content": prompt_content}
                    ],
                    "temperature": 0.1,
                    "response_format": {"type": "json_object"}
                }
                res = await client.post(url, headers={"Authorization": f"Bearer {api_key}"}, json=payload)
                if res.status_code == 200:
                    raw_text = res.json()["choices"][0]["message"]["content"]
                    return json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.IGNORECASE))
        
        return None

    def _rule_based_role_assignment(self, raw_turns: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Phân vai dự phòng bằng luật NLP y tế chuyên khoa Đau khi không có LLM."""
        spk_scores: Dict[str, Dict[str, int]] = {}

        doctor_keywords = [
            "chào bác", "chào anh", "chào chị", "bác sĩ xem", "bác sĩ thấy", "đau như thế nào",
            "thang điểm", "thang điểm đau", "mấy điểm", "bao nhiêu điểm", "đau bao lâu",
            "uống thuốc gì", "dị ứng thuốc", "tiền sử", "bệnh nền", "huyết áp", "tiểu đường",
            "bác sĩ kết luận", "kết luận", "chẩn đoán", "dây thần kinh", "thoát vị", "đau thần kinh tọa",
            "bác sĩ kê", "kê đơn", "paracetamol", "gabapentin", "pregabalin", "uống sau ăn",
            "tái khám", "hẹn khám", "phong bế", "can thiệp", "châm cứu", "vật lý trị liệu"
        ]

        patient_keywords = [
            "tôi bị", "tôi đau", "đau nhói", "điện giật", "nóng rát", "tê bì", "buốt",
            "dao đâm", "như dao cắt", "đêm qua", "không chịu nổi", "uống thuốc không đỡ",
            "hơn mười năm", "hai mươi năm", "mấy năm nay", "chân phải", "vùng lưng", "gò má",
            "tôi chuyển ngành", "tôi uống", "mặt tôi", "tôi đi khám"
        ]

        family_keywords = [
            "để em nói", "để tôi nói hộ", "ông ấy", "bà ấy", "chồng tôi", "vợ tôi", "nhà tôi",
            "ông nhà tôi", "anh ấy bị", "chị ấy bị", "bố tôi", "mẹ tôi", "bị tai nạn lao động đấy",
            "bắn vào mặt thì nó vào trúng bên"
        ]

        for turn in raw_turns:
            spk_id = turn.get("speaker_id", "Speaker 1")
            text = turn.get("text", "").lower()

            if spk_id not in spk_scores:
                spk_scores[spk_id] = {"consultant": 0, "patient": 0, "family": 0}

            # Chấm điểm từ khóa
            doc_hits = sum(1 for kw in doctor_keywords if kw in text)
            pat_hits = sum(1 for kw in patient_keywords if kw in text)
            fam_hits = sum(1 for kw in family_keywords if kw in text)

            if text.startswith("dạ thưa bác sĩ") or "bác sĩ ơi" in text:
                pat_hits += 2
            if "ông ấy" in text or "để em nói" in text:
                fam_hits += 4

            spk_scores[spk_id]["consultant"] += doc_hits
            spk_scores[spk_id]["patient"] += pat_hits
            spk_scores[spk_id]["family"] += fam_hits

        # Xác định vai trò chủ đạo của từng Speaker
        global_spk_role: Dict[str, str] = {}
        for spk_id, scores in spk_scores.items():
            top_role = max(scores, key=scores.get)
            if scores[top_role] > 0:
                global_spk_role[spk_id] = top_role
            else:
                # Fallback: speaker_0 thường là bác sĩ
                global_spk_role[spk_id] = "consultant" if ("0" in spk_id or "1" in spk_id.lower() or "speaker a" in spk_id.lower()) else "patient"

        # Nếu có >= 2 speaker mà tất cả cùng 1 vai -> gán phân tán hợp lý
        roles_assigned = set(global_spk_role.values())
        if len(global_spk_role) >= 2 and len(roles_assigned) == 1:
            keys = list(global_spk_role.keys())
            global_spk_role[keys[0]] = "consultant"
            global_spk_role[keys[1]] = "patient"

        labeled_turns = []
        speakers = {}
        for idx, turn in enumerate(raw_turns):
            turn_copy = dict(turn)
            spk_id = turn_copy.get("speaker_id", "Speaker 1")
            text = turn_copy.get("text", "").lower()

            role = global_spk_role.get(spk_id, "patient")

            # Override ngoại lệ nếu câu rõ ràng
            if "bác sĩ kết luận" in text or "bác sĩ kê đơn" in text:
                role = "consultant"
            elif "để em nói" in text or "ông ấy" in text:
                role = "family"

            if role == "consultant":
                role_display = "Bác sĩ"
                api_role = "consultant"
            elif role == "family":
                role_display = "Người nhà"
                api_role = "family"
            else:
                role_display = "Bệnh nhân"
                api_role = "customer"

            turn_copy["role"] = api_role
            turn_copy["role_display"] = role_display
            labeled_turns.append(turn_copy)

            if spk_id not in speakers:
                speakers[spk_id] = {
                    "role": api_role,
                    "role_display": role_display,
                    "confidence": 90
                }

        return {
            "status": "success",
            "provider": "Rule-based Clinical NLP (Offline Fallback)",
            "speakers": speakers,
            "labeled_turns": labeled_turns
        }

