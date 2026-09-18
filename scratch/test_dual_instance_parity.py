import re
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

class TestDualInstanceLogic(unittest.TestCase):
    def setUp(self):
        self.js_path = BASE_DIR / "src" / "static" / "js" / "pain_record_renderer.js"
        self.hist_js_path = BASE_DIR / "src" / "static" / "js" / "doctor" / "doctor_history.js"
        self.js_content = self.js_path.read_text(encoding="utf-8")
        self.hist_js_content = self.hist_js_path.read_text(encoding="utf-8")

    def test_renderer_constructor_supports_instance_name(self):
        """Kiểm tra PainRecordRenderer hỗ trợ instanceName và onChangeCallback"""
        self.assertIn("constructor(containerId = 'formContentArea', navContainerId = 'pageNavList', maxPages = 19, instanceName = 'painRecordApp', onChangeCallback = null)", self.js_content)
        self.assertIn("this.instanceName = instanceName", self.js_content)
        self.assertIn("this.onChangeCallback = onChangeCallback", self.js_content)
        self.assertIn("getScopedEl(id)", self.js_content)
        self.assertIn("setupInteractiveDelegation()", self.js_content)

    def test_dynamic_instance_calls_in_html_render(self):
        """Kiểm tra các template string trong renderer sử dụng ${this.instanceName} thay vì hardcode painRecordApp"""
        self.assertIn('${this.instanceName}.selectVasLevel', self.js_content)
        self.assertIn('${this.instanceName}.selectP6Option', self.js_content)
        self.assertIn('${this.instanceName}.selectPainCourse', self.js_content)
        self.assertIn('${this.instanceName}.calculateDN4Score(true)', self.js_content)
        self.assertIn('${this.instanceName}.selectBeckOption', self.js_content)
        # Kiểm tra collectCurrentFormData không gọi notifyChange
        self.assertIn("data['dn4_score'] = this.calculateDN4Score(false);", self.js_content)

    def test_scoped_element_lookups(self):
        """Kiểm tra các hàm tương tác dùng getScopedEl"""
        self.assertIn("const el = this.getScopedEl(inputId);", self.js_content)
        self.assertIn("const inputEl = this.getScopedEl(`inp_p6_q${qIdx}`)", self.js_content)
        self.assertIn("const hiddenOpt = this.getScopedEl('inp_pain_course_option');", self.js_content)
        self.assertIn("const hiddenInp = this.getScopedEl(`inp_beck_group_${groupId}`);", self.js_content)

    def test_page4_name_separation(self):
        """Kiểm tra Trang 4 checkbox có name='chk_${id}' để không đè text input"""
        self.assertIn('<input type="checkbox" id="chk_${id}" name="chk_${id}">', self.js_content)

    def test_doctor_history_initializes_modal_instance(self):
        """Kiểm tra doctor_history.js khởi tạo histPainRecordApp độc lập với dirty callback"""
        self.assertIn("new PainRecordRenderer('histFormContentArea', 'histPageNavList', 19, 'histPainRecordApp'", self.hist_js_content)
        self.assertIn("window.histPainRecordApp = histPainRecordApp;", self.hist_js_content)

if __name__ == "__main__":
    unittest.main()
