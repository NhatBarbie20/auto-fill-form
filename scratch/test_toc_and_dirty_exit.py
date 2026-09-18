import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

class TestTocAndDirtyExit(unittest.TestCase):
    def test_pain_record_renderer_scoped_queries(self):
        js_file = BASE_DIR / "src" / "static" / "js" / "pain_record_renderer.js"
        content = js_file.read_text(encoding="utf-8")
        
        # Check that scrollToPage scopes to this.container
        self.assertIn("this.container.querySelector", content)
        self.assertIn("this.navContainer.querySelector", content)
        
        # Ensure targetEl.scrollIntoView is called without offsetParent null-check blocking
        self.assertNotIn("targetEl.offsetParent !== null", content)

    def test_modal_historical_form_markup(self):
        modal_file = BASE_DIR / "src" / "templates" / "doctor" / "modals" / "modal_historical_form.html"
        content = modal_file.read_text(encoding="utf-8")
        
        self.assertIn("requestCloseHistoricalForm()", content)
        self.assertIn('id="modalConfirmCloseHistForm"', content)
        self.assertIn("resolveCloseHistoricalForm('discard')", content)
        self.assertIn("resolveCloseHistoricalForm('cancel')", content)
        self.assertIn("resolveCloseHistoricalForm('save')", content)
        self.assertIn('id="confirmCloseHistEmrId"', content)
        self.assertIn('id="confirmCloseHistEmrId"', content)
        self.assertIn('id="confirmCloseHistPatName"', content)
        # Ensure z-index is set to 10000 so it is never hidden behind modalHistoricalFormViewer (z-50)
        self.assertIn("z-[10000]", content)
        self.assertIn("z-index: 10000", content)
        self.assertNotIn("z-60", content)

    def test_css_z_index_rule(self):
        css_file = BASE_DIR / "src" / "static" / "css" / "doctor_dashboard.css"
        content = css_file.read_text(encoding="utf-8")
        self.assertIn("#modalConfirmCloseHistForm", content)
        self.assertIn("z-index: 10000 !important", content)

    def test_doctor_history_dirty_tracking(self):
        js_file = BASE_DIR / "src" / "static" / "js" / "doctor" / "doctor_history.js"
        content = js_file.read_text(encoding="utf-8")
        
        self.assertIn("isHistoricalFormDirty", content)
        self.assertIn("markHistFormDirty", content)
        self.assertIn("markHistFormClean", content)
        self.assertIn("requestCloseHistoricalForm", content)
        self.assertIn("confirmModal.style.zIndex = '10000'", content)
        self.assertIn("resolveCloseHistoricalForm", content)
        self.assertIn("forceCloseHistoricalForm", content)
        self.assertIn("Escape", content)

    def test_mobile_doctor_dirty_tracking(self):
        js_file = BASE_DIR / "src" / "static" / "js" / "mobile" / "mobile_doctor.js"
        content = js_file.read_text(encoding="utf-8")
        
        self.assertIn("this.isHistDirty", content)
        self.assertIn("closeHistoricalViewer", content)

if __name__ == "__main__":
    unittest.main()
