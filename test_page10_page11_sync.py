import unittest
import json
from pathlib import Path
from src.services.form_preview_service import FormPreviewService, render_schema_to_html

BASE_DIR = Path(__file__).resolve().parent

class TestPage10Page11BeckSync(unittest.TestCase):
    def setUp(self):
        self.service = FormPreviewService()
        self.schema_path = BASE_DIR / "src" / "form-template" / "schema_pain_record.json"
        with open(self.schema_path, "r", encoding="utf-8") as f:
            self.schema = json.load(f)

    def test_page10_render_selected_options(self):
        """Kiểm tra Trang 10 render đúng dấu ■ cho các phương án Beck được chọn (Nhóm A-G)"""
        filled_data = {
            "beck_group_a": "2",  # Group A chọn mức 2
            "beck_group_b": "1",  # Group B chọn mức 1
            "beck_group_c": "0",  # Group C chọn mức 0
            "beck_group_d": "3",  # Group D chọn mức 3
            "beck_group_e": "1",  # Group E chọn mức 1
            "beck_group_f": "2",  # Group F chọn mức 2
            "beck_group_g": "0",  # Group G chọn mức 0
        }
        html_p10 = render_schema_to_html(self.schema, filled_data=filled_data, selected_page=10)
        
        # Nhóm A: 2 ■, các mức khác □
        self.assertIn("0 □ Tôi không cảm thấy buồn", html_p10)
        self.assertIn("1 □ Tôi cảm thấy buồn", html_p10)
        self.assertIn("2 ■ Tôi luôn cảm thấy buồn", html_p10)
        self.assertIn("3 □ Tôi rất buồn", html_p10)

        # Nhóm B: 1 ■
        self.assertIn("0 □ Tôi không thấy bi quan", html_p10)
        self.assertIn("1 ■ Tôi có cảm giác không tốt", html_p10)

        # Nhóm D: 3 ■
        self.assertIn("3 ■ Tôi thấy không vui với tất cả mọi thứ", html_p10)

    def test_page11_render_selected_options_and_results(self):
        """Kiểm tra Trang 11 render đúng dấu ■ (Nhóm H-M) và hiển thị kết quả tổng điểm / phân mức"""
        filled_data = {
            "beck_group_h": "1",
            "beck_group_i": "2",
            "beck_group_j": "1",
            "beck_group_k": "2",
            "beck_group_l": "3",
            "beck_group_m": "3",
            "beck_score": "18",
            "beck_level": "Trầm cảm mức độ nặng"
        }
        html_p11 = render_schema_to_html(self.schema, filled_data=filled_data, selected_page=11)
        
        # Nhóm H: 1 ■
        self.assertIn("1 ■ Hiện nay tôi ít hứng thú với những người khác", html_p11)
        # Nhóm L: 3 ■
        self.assertIn("3 ■ Tôi không thể làm bất cứ công việc gì", html_p11)
        # Nhóm M: 3 ■
        self.assertIn("3 ■ Tôi không cảm thấy ngon miệng chút nào", html_p11)

        # Footer kết quả
        self.assertIn("KẾT QUẢ/ RESULTS:", html_p11)
        self.assertIn("Điểm: <strong style=\"color:#1e3a8a;\">18</strong> (Trầm cảm mức độ nặng)", html_p11)

    def test_auto_calculation_of_beck_score_if_not_explicit(self):
        """Kiểm tra nếu beck_score chưa được truyền sẵn, hệ thống tự động tổng hợp từ beck_group_{a..m}"""
        filled_data = {
            "beck_group_a": "1",
            "beck_group_b": "1",
            "beck_group_c": "1",
            "beck_group_d": "1",
            "beck_group_e": "1",
            "beck_group_f": "1",
            "beck_group_g": "0",
            "beck_group_h": "0",
            "beck_group_i": "0",
            "beck_group_j": "0",
            "beck_group_k": "0",
            "beck_group_l": "0",
            "beck_group_m": "0",
        }
        # Tổng điểm = 6 => Trầm cảm mức độ nhẹ (4-7)
        html_p11 = self.service.render_html(filled_data=filled_data, selected_page=11)
        self.assertIn("Điểm: <strong style=\"color:#1e3a8a;\">6</strong> (Trầm cảm mức độ nhẹ)", html_p11)

if __name__ == "__main__":
    unittest.main()
