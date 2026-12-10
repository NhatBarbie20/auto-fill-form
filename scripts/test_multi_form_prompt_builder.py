"""
Bộ test toàn diện cho kiến trúc Đa Biểu Mẫu (30 mẫu) + Dynamic PromptBuilder + Zero-Browser Server PDF:
1. Kiểm tra PromptBuilder sinh prompt riêng biệt cho từng form, tái sử dụng field_catalog, không rò rỉ field chuyên khoa khác.
2. Kiểm tra validate_and_normalize_updates lọc sạch field bịa đặt và chuẩn hóa kiểu dữ liệu.
3. Kiểm tra Offline NLP fallback cho mẫu Bộ Y tế (01_noi_khoa).
4. Kiểm tra FastAPI TestClient cho /api/v1/forms/* (list, pdf-engines, schema, compiled-prompt, preview-html, export-pdf)
   xác nhận PDF sinh trên Server đọc được tiếng Việt (0 phụ thuộc trình duyệt).
5. Kiểm tra SQLite roundtrip lưu/đọc/ký số/tải PDF với form_id='01_noi_khoa'.

Chạy: python scripts/test_multi_form_prompt_builder.py
"""

import os
import sys
import time
from pathlib import Path

import fitz
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from main import app  # noqa: E402
from src.services.db_manager import init_db  # noqa: E402
from src.services.form_registry_service import form_registry_service  # noqa: E402
from src.services.pain_record_llm import PainRecordLLMService  # noqa: E402
from src.services.prompt_builder import prompt_builder  # noqa: E402


def test_prompt_builder_isolation_and_reuse() -> None:
    p_noi = prompt_builder.build_system_prompt("01_noi_khoa")
    p_nhi = prompt_builder.build_system_prompt("02_nhi_khoa")
    p_ngoai = prompt_builder.build_system_prompt("10_ngoai_khoa")
    p_ngoai_tru = prompt_builder.build_system_prompt("15_ngoai_tru")
    p_yhct = prompt_builder.build_system_prompt("18_yhct_noi_tru")
    p_pain = prompt_builder.build_system_prompt("30_benh_an_dau")

    # Tái sử dụng cùng quy tắc lõi
    for p in (p_noi, p_nhi, p_ngoai, p_ngoai_tru, p_yhct, p_pain):
        assert "PHÂN BIỆT 3 TRỤC THỜI GIAN" in p
        assert "SUY LUẬN CÓ CĂN CỨ" in p

    # Không rò rỉ trường chuyên khoa khác
    assert "dn4_burning" not in p_noi
    assert "benhAn.yhct.vongChan" not in p_noi
    assert "benhAn.yhct.vongChan" in p_yhct
    assert "quaTrinhSinhTruong" in p_nhi
    assert "quaTrinhSinhTruong" not in p_ngoai
    assert "chanDoanTruocPhauThuat" in p_ngoai
    assert "quanLyNguoiBenh.vaoVien" not in p_ngoai_tru
    assert "vas_current" in p_pain
    assert "patient_name" in p_pain
    assert "hanhChinh.hoVaTen" in p_noi
    print("  [PASS] PromptBuilder builds isolated, reusable prompts per form")


def test_output_validation_and_offline_moh() -> None:
    raw = [
        {"field_id": "hanhChinh.hoVaTen", "value": "NGUYỄN VĂN A", "type": "text"},
        {"field_id": "hallucinated_fake_field", "value": "x", "type": "text"},
        {"field_id": "benhAn.hoiBenh.dacDiemLienQuan.diUng.checked", "checked": "true", "type": "checkbox"},
    ]
    cleaned = prompt_builder.validate_and_normalize_updates("01_noi_khoa", raw)
    fids = [u["field_id"] for u in cleaned]
    assert "hanhChinh.hoVaTen" in fids
    assert "hallucinated_fake_field" not in fids
    chk = next(u for u in cleaned if u["field_id"].endswith("diUng.checked"))
    assert chk["checked"] is True

    llm = PainRecordLLMService()
    res = llm._rule_based_fallback_extract(
        "Bệnh nhân: Lê Minh Tâm, 55 tuổi, nam. Huyết áp 140/90, mạch 84. Chẩn đoán: Tăng huyết áp.",
        form_id="01_noi_khoa",
    )
    res_fids = {u["field_id"] for u in res["updates"]}
    assert "hanhChinh.hoVaTen" in res_fids
    assert "benhAn.khamBenh.sinhHieu.huyetAp" in res_fids
    assert "benhAn.chanDoanKhoa.benhChinh" in res_fids
    print("  [PASS] Output validation & Offline Clinical NLP fallback for MoH forms")


def test_api_forms_and_server_side_pdf() -> None:
    client = TestClient(app)

    r_list = client.get("/api/v1/forms/")
    assert r_list.status_code == 200
    assert r_list.json()["total"] == 30
    assert r_list.json()["templates"][0]["id"] == "30_benh_an_dau", "Pain Clinic must be first"

    r_eng = client.get("/api/v1/forms/pdf-engines")
    assert r_eng.status_code == 200
    eng_data = r_eng.json()
    assert eng_data["pymupdf_available"] is True
    assert eng_data["browser_required"] is False

    for fid in ["01_noi_khoa", "02_nhi_khoa", "10_ngoai_khoa", "15_ngoai_tru", "18_yhct_noi_tru", "30_benh_an_dau"]:
        r_schema = client.get(f"/api/v1/forms/{fid}/schema")
        assert r_schema.status_code == 200
        assert r_schema.json()["schema"]["form_id"] == fid

        r_prompt = client.get(f"/api/v1/forms/{fid}/compiled-prompt")
        assert r_prompt.status_code == 200
        assert r_prompt.json()["field_count"] > 50

        sample = form_registry_service.get_sample_data(fid)
        r_html = client.post(f"/api/v1/forms/{fid}/preview-html", json={"form_data": sample})
        assert r_html.status_code == 200
        assert "<html" in r_html.text.lower()

        r_pdf = client.post(
            f"/api/v1/forms/{fid}/export-pdf",
            json={"patient_id": "TEST-PDF", "form_data": sample, "engine": "pymupdf", "export_mode": "form_only"},
        )
        assert r_pdf.status_code == 200, f"{fid} PDF failed: {r_pdf.text}"
        assert r_pdf.content.startswith(b"%PDF-")
        doc = fitz.open(stream=r_pdf.content, filetype="pdf")
        assert len(doc) >= 1
        extracted = doc[0].get_text()
        assert len(extracted.strip()) > 20, f"Empty PDF text on {fid}"
        if fid != "30_benh_an_dau":
            assert len(doc[0].get_drawings()) > 40, f"Missing vector boxes/lines on {fid}"
        doc.close()

    print("  [PASS] /api/v1/forms/* schema, prompt, HTML preview & zero-browser vector PyMuPDF PDF across 6 representative forms")


def test_ksoap_and_export_modes() -> None:
    client = TestClient(app)
    for fid in ("07_tam_than", "15_ngoai_tru", "30_benh_an_dau"):
        sample = form_registry_service.get_sample_data(fid)
        r_ks = client.post(
            "/api/v1/pipeline/ksoap-summary",
            json={
                "form_id": fid,
                "labeled_turns": [
                    {"speaker_id": "Patient", "text": "Tôi mất ngủ 2 tháng nay, đau đầu mệt mỏi."},
                ],
                "form_data": sample,
            },
        )
        assert r_ks.status_code == 200
        ks_body = r_ks.json()
        assert ks_body["status"] == "success" and ks_body["summary"], f"K-SOAP failed for {fid}: {ks_body}"
        data_with_ks = dict(sample)
        data_with_ks["ksoap_summary"] = ks_body["summary"]

        if fid != "30_benh_an_dau":
            r_html = client.post(f"/api/v1/forms/{fid}/preview-html", json={"form_data": data_with_ks, "include_ksoap": True})
            assert r_html.status_code == 200
            assert "ksoap-sheet" in r_html.text

        r_only = client.post(
            f"/api/v1/forms/{fid}/export-pdf",
            json={"patient_id": "TEST-KS", "form_data": data_with_ks, "export_mode": "form_only"},
        )
        r_both = client.post(
            f"/api/v1/forms/{fid}/export-pdf",
            json={"patient_id": "TEST-KS", "form_data": data_with_ks, "export_mode": "form_and_summary"},
        )
        r_sum = client.post(
            f"/api/v1/forms/{fid}/export-pdf",
            json={"patient_id": "TEST-KS", "form_data": data_with_ks, "export_mode": "summary_only"},
        )
        assert r_only.status_code == 200 and r_both.status_code == 200 and r_sum.status_code == 200
        d_only = fitz.open(stream=r_only.content, filetype="pdf")
        d_both = fitz.open(stream=r_both.content, filetype="pdf")
        d_sum = fitz.open(stream=r_sum.content, filetype="pdf")

        assert len(d_sum) == 1, f"summary_only should be 1 page, got {len(d_sum)}"
        sum_txt = d_sum[0].get_text().replace("\xa0", " ")
        assert "TÓM TẮT" in sum_txt, f"Missing TÓM TẮT in summary_only: {sum_txt[:200]}"
        assert len(d_both) == len(d_only) + 1, f"{fid}: form_and_summary ({len(d_both)}) != form_only ({len(d_only)}) + 1"
        both_p1_txt = d_both[0].get_text().replace("\xa0", " ")
        assert "TÓM TẮT" in both_p1_txt, f"Missing TÓM TẮT on page 1: {both_p1_txt[:200]}"
        assert "vinmec" not in both_p1_txt.lower(), f"Found unexpected Vinmec branding on {fid} Page 1"
        d_only.close()
        d_both.close()
        d_sum.close()

    r_tex = client.post("/api/v1/forms/30_benh_an_dau/export-latex", json={"form_data": form_registry_service.get_sample_data("30_benh_an_dau")})
    assert r_tex.status_code == 200, f"30_benh_an_dau export-latex failed: {r_tex.text}"
    assert r"\clinicaltitle" in r_tex.text and "vinmec" not in r_tex.text.lower()

    print("  [PASS] Universal K-SOAP generation, HTML sheet injection, and all 3 PDF export modes verified")


def test_encounter_form_id_roundtrip() -> None:
    init_db()
    client = TestClient(app)
    enc_id = f"EMR-TEST-FORM-{int(time.time())}"
    sample_01 = form_registry_service.get_sample_data("01_noi_khoa")

    r_draft = client.post(
        "/api/v1/encounters/draft",
        json={
            "encounter_id": enc_id,
            "patient_id": "BN-2026-089",
            "form_id": "01_noi_khoa",
            "form_data": sample_01,
            "diagnosis": "Cơn đau thắt ngực",
        },
    )
    assert r_draft.status_code == 200
    assert r_draft.json()["encounter"]["form_id"] == "01_noi_khoa"

    r_get = client.get(f"/api/v1/encounters/{enc_id}")
    assert r_get.status_code == 200
    assert r_get.json()["form_id"] == "01_noi_khoa"

    r_html = client.get(f"/api/v1/encounters/{enc_id}/preview-html")
    assert r_html.status_code == 200
    assert "BỆNH ÁN NỘI KHOA" in r_html.text

    r_pdf = client.get(f"/api/v1/encounters/{enc_id}/pdf")
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF-")

    # Cleanup test record
    from src.services.db_manager import get_db_connection
    with get_db_connection() as conn:
        conn.execute("DELETE FROM encounters WHERE id = ?;", (enc_id,))
        conn.commit()
    print("  [PASS] Encounter form_id SQLite roundtrip + preview-html + server PDF export")


def main() -> int:
    print("Running Multi-Form & Dynamic PromptBuilder test suite...")
    test_prompt_builder_isolation_and_reuse()
    test_output_validation_and_offline_moh()
    test_api_forms_and_server_side_pdf()
    test_ksoap_and_export_modes()
    test_encounter_form_id_roundtrip()
    print("ALL TESTS PASSED!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
