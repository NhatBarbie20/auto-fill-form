import pytest
from fastapi.testclient import TestClient
from pathlib import Path
import json
import sqlite3
import re
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from main import app
from src.services.db_manager import get_db_connection, get_all_encounters, get_encounter_by_id

client = TestClient(app)

def test_mobile_logout_button_exists():
    mobile_html_path = BASE_DIR / "src" / "templates" / "mobile" / "index.html"
    content = mobile_html_path.read_text(encoding="utf-8")
    assert "m-btn-logout" in content, "Nút .m-btn-logout phải có trong mobile/index.html"
    assert "handleLogoutMobile()" in content, "handleLogoutMobile() phải được gọi khi ấn nút"
    assert "Đăng xuất" in content, "Nhãn 'Đăng xuất' phải có trong header"

def test_mobile_historical_viewer_exists():
    mobile_html_path = BASE_DIR / "src" / "templates" / "mobile" / "index.html"
    content = mobile_html_path.read_text(encoding="utf-8")
    assert "mSheetHistoricalViewer" in content, "Modal mSheetHistoricalViewer phải có trong mobile/index.html"
    assert "mHistTabBtnForm" in content, "Tab Bản Nhập Liệu phải có trên mobile"
    assert "mHistTabBtnPdf" in content, "Tab Bản PDF phải có trên mobile"
    assert "mHistFormContainer" in content, "Container 19 trang mHistFormContainer phải có trên mobile"
    assert "mHistPdfFrame" in content, "Iframe mHistPdfFrame phải có trên mobile"

def test_desktop_historical_dual_mode_modal():
    modal_path = BASE_DIR / "src" / "templates" / "doctor" / "modals" / "modal_historical_form.html"
    content = modal_path.read_text(encoding="utf-8")
    assert "btnHistModeInput" in content, "Nút tab Bản Nhập Liệu phải có trong modal"
    assert "btnHistModePdf" in content, "Nút tab Bản PDF phải có trong modal"
    assert "histPageNavList" in content, "Mục lục TOC 19 trang phải có"
    assert "histFormContentArea" in content, "Khu vực form 19 trang phải có"
    assert "histPdfFrame" in content, "Iframe PDF preview phải có"
    assert "histBtnDownloadPdf" in content, "Nút tải file PDF phải có"

def test_encounters_preview_and_pdf_endpoints():
    encs = get_all_encounters()
    assert len(encs) > 0, "Phải có danh sách encounters"
    test_id = encs[0]["id"]
    
    # 1. Preview HTML A4 endpoint
    res_html = client.get(f"/api/v1/encounters/{test_id}/preview-html")
    assert res_html.status_code == 200, f"Preview HTML endpoint failed: {res_html.status_code}"
    assert "BỆNH VIỆN ĐA KHOA QUỐC TẾ VINMEC" in res_html.text or "BỆNH ÁN" in res_html.text
    
    # 2. PDF download endpoint
    res_pdf = client.get(f"/api/v1/encounters/{test_id}/pdf")
    assert res_pdf.status_code == 200, f"PDF download endpoint failed: {res_pdf.status_code}"
    assert res_pdf.headers.get("content-type") == "application/pdf"
    assert res_pdf.content.startswith(b"%PDF"), "Nội dung trả về phải là định dạng file PDF chuẩn"

def test_database_form_data_enriched():
    with get_db_connection() as conn:
        cursor = conn.cursor()
        for eid in ["EMR-2026-068", "EMR-2026-012", "EMR-2026-074", "EMR-2026-079"]:
            row = cursor.execute("SELECT form_data FROM encounters WHERE id = ?", (eid,)).fetchone()
            assert row is not None, f"Ca khám {eid} phải tồn tại trong CSDL"
            data = json.loads(row["form_data"] or "{}")
            assert len(data) > 60, f"Ca khám {eid} phải có dữ liệu 19 trang đầy đủ (> 60 trường), hiện có {len(data)} trường"
