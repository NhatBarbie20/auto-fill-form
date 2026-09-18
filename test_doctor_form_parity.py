import os
import re
import json
import unittest
from pathlib import Path
from src.services.form_preview_service import render_schema_to_html

BASE_DIR = Path(__file__).resolve().parent

class TestDoctorFormParity(unittest.TestCase):
    def setUp(self):
        css_file = BASE_DIR / "src" / "static" / "css" / "doctor_dashboard.css"
        self.css_path = css_file if css_file.exists() else (BASE_DIR / "src" / "templates" / "doctor_dashboard.html")
        self.js_path = BASE_DIR / "src" / "static" / "js" / "pain_record_renderer.js"
        self.img_dir = BASE_DIR / "src" / "static" / "assets" / "medical_images"

    def test_css_rules_exist(self):
        """Kiểm tra CSS chuyên biệt đã được inject đầy đủ trong doctor_dashboard.html"""
        self.assertTrue(self.css_path.exists())
        css_content = self.css_path.read_text(encoding="utf-8")
        
        required_classes = [
            ".vas-instruction-box",
            ".vas-line-example",
            ".vas-line-track",
            ".vas-line-pointer",
            ".vas-rating-card",
            ".vas-rating-header",
            ".vas-btn-grid",
            ".vas-num-btn",
            ".p6-question-card",
            ".p6-options-grid",
            ".p6-option-btn",
            ".p6-score-calc-box",
            ".p7-course-grid",
            ".p7-course-card",
            ".p7-ruler-scale-card",
            ".p7-num-grid-38",
            ".p7-num-btn",
            ".checkbox-pill-grid",
            ".checkbox-pill",
            ".beck-group-card",
            ".beck-group-title",
            ".beck-options-list",
            ".beck-option-item",
            ".beck-option-num",
            ".beck-option-content",
            ".beck-score-bar"
        ]
        for cls in required_classes:
            self.assertIn(cls, css_content, f"Missing CSS class: {cls}")

    def test_js_renderer_parity_pages_1_to_10(self):
        """Kiểm tra pain_record_renderer.js có đầy đủ các trường và phương thức Trang 1-10"""
        self.assertTrue(self.js_path.exists())
        js_content = self.js_path.read_text(encoding="utf-8")
        
        # 1. Page 1 & 2 fields
        self.assertIn("allergies", js_content)
        self.assertIn("past_surgical_interventions", js_content)
        self.assertIn("anticoagulant_name", js_content)
        self.assertIn("antiplatelet_name", js_content)
        self.assertIn("explorations_and_results", js_content)

        # 2. Page 3 & 4 fields
        self.assertIn("continuous_pain_min", js_content)
        self.assertIn("continuous_pain_max", js_content)
        self.assertIn("intermittent_pain_min", js_content)
        self.assertIn("intermittent_pain_max", js_content)
        self.assertIn("pain_by_crisis_min", js_content)
        self.assertIn("pain_by_crisis_max", js_content)
        self.assertIn("provocated_cause", js_content)
        self.assertIn("spontaneous_daytime", js_content)
        self.assertIn("family_activities", js_content)
        self.assertIn("work_conditions_aggravate", js_content)
        self.assertIn("financial_compensation", js_content)

        # 3. Page 5 VAS components
        self.assertIn("vasPointer", js_content)
        self.assertIn("vas_now", js_content)
        self.assertIn("vas_strongest_4weeks", js_content)
        self.assertIn("vas_average_4weeks", js_content)
        self.assertIn("selectVasLevel", js_content)

        # 4. Page 6 7-question grid & physician multiplier
        self.assertIn("p6-question-card", js_content)
        self.assertIn("p6-options-grid", js_content)
        self.assertIn("p6-option-btn", js_content)
        self.assertIn("selectP6Option", js_content)
        self.assertIn("calculateP6Score", js_content)
        self.assertIn("p6_score", js_content)

        # 5. Page 7 waveform cards, 0-38 ruler, and body map
        self.assertIn("p7-course-grid", js_content)
        self.assertIn("p7-course-card", js_content)
        self.assertTrue("pain_course_1" in js_content)
        self.assertTrue("pain_course_2" in js_content)
        self.assertTrue("pain_course_3" in js_content)
        self.assertTrue("pain_course_4" in js_content)
        self.assertTrue("body_map_page7" in js_content)
        self.assertIn("p7-ruler-scale-card", js_content)
        self.assertIn("selectPainCourse", js_content)
        self.assertIn("selectPainScaleScore", js_content)

        # 6. Page 8 DN4 questionnaire
        self.assertIn("chk_dn4_burning", js_content)
        self.assertIn("chk_dn4_painful_cold", js_content)
        self.assertIn("chk_dn4_electric_shocks", js_content)
        self.assertIn("chk_dn4_pins_needles", js_content)
        self.assertIn("calculateDN4Score", js_content)

        # 7. Page 9 Budapest CRPS
        self.assertIn("chk_crps_allodynia", js_content)
        self.assertIn("chk_crps_hyperalgesia", js_content)
        self.assertIn("chk_crps_skin_temp_diff", js_content)
        self.assertIn("chk_crps_skin_colour_diff", js_content)
        self.assertIn("chk_budapest_yes", js_content)
        self.assertIn("chk_budapest_no", js_content)

        # 8. Page 10 & 11 Beck Inventory (Parity with interactive studio & light theme)
        self.assertIn("calculateBeckScore", js_content)
        self.assertIn("selectBeckOption", js_content)
        self.assertIn("inp_beck_score", js_content)
        self.assertIn("inp_beck_level", js_content)
        self.assertIn("inp_beck_group_", js_content)
        self.assertIn("beck-group-card", js_content)
        self.assertIn("beck-options-list", js_content)
        self.assertIn("beck-option-item", js_content)
        self.assertIn("beck-option-num", js_content)
        self.assertIn("beck-option-content", js_content)
        self.assertIn("beck-score-bar", js_content)
        for letter in ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm']:
            self.assertIn(f"beck_card_${{g.id}}", js_content)
            self.assertIn(f"inp_beck_group_${{g.id}}", js_content)

    def test_page7_10_11_default_empty_values(self):
        """Kiểm tra Trang 7, Trang 10 và Trang 11 có giá trị mặc định là trống (chưa chọn)"""
        js_content = self.js_path.read_text(encoding="utf-8")
        
        # Trang 7: course_1 không được active hay checked mặc định, hidden input rỗng, slider & score trống/chưa đánh giá
        self.assertNotIn('<div class="p7-course-card active" id="card_course_1"', js_content)
        self.assertNotIn('id="chk_course_1" name="course_1" checked', js_content)
        self.assertIn('id="inp_pain_course_option" name="pain_course_option" value=""', js_content)
        self.assertIn('id="inp_pain_scale_score" name="pain_scale_score" value=""', js_content)
        self.assertIn('Chưa đánh giá / Unrated', js_content)
        # Trang 7: Đã bỏ hoàn toàn chữ Mẫu 1..4 và nhãn Đã chọn / Chưa chọn
        self.assertNotIn('Mẫu 1 (', js_content)
        self.assertNotIn('Mẫu 2 (', js_content)
        self.assertNotIn('Mẫu 3 (', js_content)
        self.assertNotIn('Mẫu 4 (', js_content)
        self.assertNotIn('Đã chọn', js_content)
        self.assertNotIn('Chưa chọn', js_content)
        # Trang 7: Đã bỏ các chữ phụ (Cảm thụ), (Không rõ), (Thần kinh) trên slider ticks
        self.assertNotIn('<span class="tick-major">12 (Cảm thụ)</span>', js_content)
        self.assertNotIn('<span class="tick-major">28 (Không rõ)</span>', js_content)
        self.assertNotIn('<span class="tick-major">38 (Thần kinh)</span>', js_content)
        self.assertIn('<span class="tick-major">12</span>', js_content)
        self.assertIn('<span class="tick-major">28</span>', js_content)
        self.assertIn('<span class="tick-major">38</span>', js_content)
        
        # Trang 10 & 11: Beck BDI không chọn trước mức 0 (không active, không checked, value rỗng)
        self.assertNotIn("const isAct = o.l === 0 ? 'active selected' : '';", js_content)
        self.assertNotIn("${o.l === 0 ? 'checked' : ''}", js_content)
        self.assertIn('id="inp_beck_group_${g.id}" name="beck_group_${g.id}" value=""', js_content)
        self.assertIn('id="inp_beck_score" name="beck_score" value=""', js_content)
        self.assertIn('id="inp_beck_level" name="beck_level" value=""', js_content)
        self.assertIn('id="beckScoreDisplay">-- / 39<', js_content)

    def test_pages_5_6_7_preview_sync(self):
        """Kiểm tra form_preview_service render đúng dữ liệu được chọn trên Trang 5, 6, 7"""
        from src.services.form_preview_service import render_schema_to_html
        
        test_data = {
            "vas_now": "8",
            "vas_strongest_4weeks": "9",
            "vas_average_4weeks": "4",
            "p6_q1": "3",
            "p6_q2": "4",
            "p6_q3": "0",
            "pain_scale_score": "28"
        }
        
        html_p5 = render_schema_to_html({}, test_data, selected_page=5)
        # Trang 5: Phải tô sáng ô 8 (cơn đau hiện tại), ô 9 (đau nhất), ô 4 (trung bình)
        self.assertIn('<td style="background:#1e3a8a; color:#ffffff; font-weight:bold; font-size:13.5px; border:1.5px solid #1e3a8a;">8</td>', html_p5)
        self.assertIn('<td style="background:#1e3a8a; color:#ffffff; font-weight:bold; font-size:13.5px; border:1.5px solid #1e3a8a;">9</td>', html_p5)
        self.assertIn('<td style="background:#1e3a8a; color:#ffffff; font-weight:bold; font-size:13.5px; border:1.5px solid #1e3a8a;">4</td>', html_p5)
        
        html_p6 = render_schema_to_html({}, test_data, selected_page=6)
        # Trang 6: Phải có dấu ■ cho các option đã chọn và bảng điểm Bác sĩ
        self.assertIn('■', html_p6)
        self.assertIn('Điểm/Score:', html_p6)
        
        html_p7 = render_schema_to_html({}, test_data, selected_page=7)
        # Trang 7: Phải hiển thị điểm 28 và marker trên thước SVG
        self.assertIn('<strong>Điểm/Score:</strong> <strong style="color:#1e3a8a; font-size:14px;">28</strong>', html_p7)
        self.assertIn('<polygon points=', html_p7)

    def test_no_placeholders_in_form_renderer(self):
        """Xác nhận không còn bất kỳ thuộc tính placeholder nào trong pain_record_renderer.js"""
        js_content = self.js_path.read_text(encoding="utf-8")
        placeholders = re.findall(r'placeholder="[^"]*"', js_content, re.IGNORECASE)
        self.assertEqual(len(placeholders), 0, f"Found unexpected placeholders in renderer: {placeholders}")

    def test_mock_data_19_pages(self):
        """Kiểm tra demo_mock_form.json chứa dữ liệu đầy đủ từ Trang 1 đến Trang 19"""
        mock_path = BASE_DIR / "src" / "mock" / "demo_mock_form.json"
        self.assertTrue(mock_path.exists(), "demo_mock_form.json must exist")
        with open(mock_path, "r", encoding="utf-8") as f:
            mock_data = json.load(f)
        
        self.assertIn("updates", mock_data)
        updates = mock_data["updates"]
        self.assertGreater(len(updates), 50)
        
        # Check that all pages 1..19 have at least one field update
        pages_present = {u.get("page") for u in updates if u.get("page") is not None}
        for p in range(1, 20):
            self.assertIn(p, pages_present, f"Page {p} missing in mock updates")

    def test_render_all_19_pages_with_mock_data(self):
        """Xác nhận render_schema_to_html render thành công không lỗi cho cả 19 trang với mock data"""
        mock_path = BASE_DIR / "src" / "mock" / "demo_mock_form.json"
        with open(mock_path, "r", encoding="utf-8") as f:
            mock_data = json.load(f)
        
        filled_dict = {}
        for u in mock_data.get("updates", []):
            fid = u.get("field_id")
            if fid:
                if u.get("type") == "checkbox":
                    filled_dict[fid] = u.get("checked", False)
                elif "value" in u:
                    filled_dict[fid] = u.get("value")
                elif "level" in u:
                    filled_dict[fid] = u.get("level")
        
        for p in range(1, 20):
            html = render_schema_to_html({}, filled_dict, selected_page=p)
            self.assertIsInstance(html, str)
            self.assertGreater(len(html), 100, f"Page {p} rendered empty or truncated")

    def test_page_19_followup_preview_sync(self):
        """Xác nhận dữ liệu 6 lần tái khám ở Trang 19 được hiển thị chính xác trên PDF preview"""
        sample_followup = {
            "followup_1_date": "04/09/2026",
            "followup_1_physician": "BS. Nguyễn Minh Tuấn",
            "followup_1_next_step": "VAS 2/10, giảm liều thuốc",
            "followup_1_next_app": "18/09/2026",
            "followup_6_date": "18/04/2027",
            "followup_6_physician": "BS. Nguyễn Minh Tuấn",
            "followup_6_next_step": "VAS 0/10, hồi phục hoàn toàn",
            "followup_6_next_app": "Khám định kỳ 1 năm"
        }
        html_p19 = render_schema_to_html({}, sample_followup, selected_page=19)
        self.assertIn("04/09/2026", html_p19)
        self.assertIn("BS. Nguyễn Minh Tuấn", html_p19)
        self.assertIn("VAS 2/10, giảm liều thuốc", html_p19)
        self.assertIn("18/09/2026", html_p19)
        self.assertIn("18/04/2027", html_p19)
        self.assertIn("VAS 0/10, hồi phục hoàn toàn", html_p19)

    def test_page_15_treatments_table_preview_sync(self):
        """Xác nhận dữ liệu bảng điều trị 8 dòng ở Trang 15 được hiển thị chính xác trên PDF preview"""
        sample_treatments = {
            "clinical_synthesis": "Bệnh nhân đáp ứng tốt với phác đồ can thiệp",
            "treatment_name_1": "Pregabalin 75mg",
            "treatment_date_1": "01/04/2026",
            "treatment_duration_1": "30 ngày",
            "treatment_tolerability_1": "Dung nạp tốt",
            "treatment_effect_1": "Giảm đau 40%",
            "treatment_name_5": "Phong bế thần kinh L5",
            "treatment_effect_5": "Giảm đau 70%"
        }
        html_p15 = render_schema_to_html({}, sample_treatments, selected_page=15)
        self.assertIn("Bệnh nhân đáp ứng tốt", html_p15)
        self.assertIn("Pregabalin 75mg", html_p15)
        self.assertIn("01/04/2026", html_p15)
        self.assertIn("Dung nạp tốt", html_p15)
        self.assertIn("Giảm đau 40%", html_p15)
        self.assertIn("Phong bế thần kinh L5", html_p15)
        self.assertIn("Giảm đau 70%", html_p15)

    def test_page_12_and_16_sync(self):
        """Xác nhận giờ khám Trang 12 và yếu tố căn nguyên Trang 16 được hiển thị chính xác"""
        sample_p12_p16 = {
            "exam_time_p12": "09:15",
            "etiological_factors": "Tổn thương rễ thần kinh L5 mạn tính"
        }
        html_p12 = render_schema_to_html({}, sample_p12_p16, selected_page=12)
        self.assertIn("09:15", html_p12)

        html_p16 = render_schema_to_html({}, sample_p12_p16, selected_page=16)
        self.assertIn("Tổn thương rễ thần kinh L5 mạn tính", html_p16)

    def test_llm_system_prompt_and_fallback_coverage(self):
        """Xác nhận SYSTEM_PROMPT và fallback NLP bóc tách đầy đủ các trang y khoa"""
        from src.services.pain_record_llm import SYSTEM_PROMPT, PainRecordLLMService
        
        # Kiểm tra System Prompt bao phủ đủ 19 trang
        for p_num in range(1, 20):
            self.assertIn(f"TRANG {p_num}", SYSTEM_PROMPT, f"SYSTEM_PROMPT thiếu hướng dẫn cho TRANG {p_num}")

        # Kiểm tra Rule-based NLP trích xuất đa dạng
        service = PainRecordLLMService()
        sample_transcript = """
        Bệnh nhân Nguyễn Văn An, nam, 45 tuổi, SĐT 0912345678, địa chỉ Cầu Giấy Hà Nội.
        Bác sĩ điều trị: BS. Nguyễn Minh Tuấn.
        Khám vì đau thắt lưng lan mông và chân trái. Đau nóng rát, điện giật, tê bì.
        Thang điểm VAS hiện tại 7/10. Cơn đau từng cơn.
        Khám DN4: có cảm giác nóng rát, đau lạnh, điện giật, tê bì, châm chích, mất cảm giác chạm và mất cảm giác chích kim, tăng đau khi cọ xát.
        Thang trầm cảm Beck: điểm beck 18. Bệnh nhân hay buồn, mệt mỏi và bi quan về tương lai.
        Đang dùng thuốc Pregabalin 75mg và Paracetamol 500mg.
        Chỉ định thủ thuật: Phong bế thần kinh L4-L5. Mã ICD10: M54.5.
        Hẹn khám lại: 18/09/2026.
        """
        extracted = service._rule_based_fallback_extract(sample_transcript)
        self.assertTrue(extracted.get("success"))
        updates = extracted.get("updates", [])
        self.assertGreater(len(updates), 20)
        
        field_ids = {u.get("field_id") for u in updates}
        self.assertIn("patient_name", field_ids)
        self.assertIn("vas_now", field_ids)
        self.assertIn("p6_q1", field_ids)
        self.assertIn("course_3", field_ids)
        self.assertIn("dn4_burning", field_ids)
        self.assertIn("dn4_hypoesthesia_touch", field_ids)
        self.assertIn("beck_score", field_ids)
        self.assertIn("treatment_name_1", field_ids)
        self.assertIn("procedure_type", field_ids)
        self.assertIn("followup_1_next_app", field_ids)

        # Kiểm tra procedure_type được gán đúng Trang 17
        proc_update = next(u for u in updates if u.get("field_id") == "procedure_type")
        self.assertEqual(proc_update.get("page"), 17, "procedure_type phải thuộc Trang 17")

        # Kiểm tra System Prompt định nghĩa chính xác Trang 17 và Trang 18
        self.assertIn("TRANG 17 — Điều trị có xâm lấn & Thủ thuật can thiệp", SYSTEM_PROMPT)
        self.assertIn("procedure_type", SYSTEM_PROMPT)
        self.assertIn("TRANG 18 — Chẩn đoán định hướng & Kế hoạch", SYSTEM_PROMPT)
        self.assertIn("neuro_troncular", SYSTEM_PROMPT)
        self.assertIn("treatment_plan", SYSTEM_PROMPT)

if __name__ == "__main__":
    unittest.main()
