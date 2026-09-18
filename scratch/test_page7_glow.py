"""
Test verification script: Page 7 Course of Pain AI auto-fill and glow animation.
"""
from pathlib import Path

BASE_DIR = Path(r"c:\Users\loidi\my_code\auto-fill-form")

def test_page7_apply_form_updates_logic():
    renderer_js = (BASE_DIR / "src" / "static" / "js" / "pain_record_renderer.js").read_text(encoding="utf-8")
    
    # 1. Verify course_ handling is placed BEFORE generic checkbox handling
    idx_course = renderer_js.find("cleanId.startsWith('course_') || cleanId === 'pain_course_option'")
    idx_chk = renderer_js.find("else if (up.type === 'checkbox' || typeof up.checked === 'boolean')")
    
    assert idx_course != -1, "Missing course_ check in applyFormUpdates"
    assert idx_chk != -1, "Missing checkbox check in applyFormUpdates"
    assert idx_course < idx_chk, "course_ check MUST come BEFORE generic checkbox check"
    print("[OK] Verified: course_ check is placed before generic checkbox branch.")
    
    # 2. Verify selectPainCourse is called
    assert "this.selectPainCourse(cNum);" in renderer_js
    print("[OK] Verified: this.selectPainCourse(cNum) is called.")
    
    # 3. Verify card is retrieved and triggerGlow(card) is called
    assert "const card = document.getElementById(`card_course_${cNum}`);" in renderer_js
    assert "this.triggerGlow(card);" in renderer_js
    print("[OK] Verified: triggerGlow(card) is called on card_course_${cNum}.")
    
    # 4. Verify triggerGlow recognizes .p7-course-card
    assert "element.classList.contains('p7-course-card')" in renderer_js
    assert "element.closest('.p7-course-card')" in renderer_js
    print("[OK] Verified: triggerGlow recognizes .p7-course-card directly.")

def test_css_rules():
    doc_css = (BASE_DIR / "src" / "static" / "css" / "doctor_dashboard.css").read_text(encoding="utf-8")
    mob_css = (BASE_DIR / "src" / "static" / "css" / "mobile_doctor.css").read_text(encoding="utf-8")
    doc_html = (BASE_DIR / "src" / "templates" / "doctor_dashboard.html").read_text(encoding="utf-8")
    
    assert ".p7-course-card.ai-glow-active" in doc_css
    assert "aiGlowPulseCard" in doc_css
    print("[OK] Verified: doctor_dashboard.css contains .p7-course-card.ai-glow-active and aiGlowPulseCard.")

    assert ".p7-course-card.ai-glow-active" in mob_css
    assert "aiGlowPulseCard" in mob_css
    print("[OK] Verified: mobile_doctor.css contains .p7-course-card.ai-glow-active and aiGlowPulseCard.")

    assert ".p7-course-card.ai-glow-active" in doc_html
    print("[OK] Verified: doctor_dashboard.html contains .p7-course-card.ai-glow-active.")

if __name__ == "__main__":
    test_page7_apply_form_updates_logic()
    test_css_rules()
    print("\nALL PAGE 7 GLOW TESTS PASSED!")
