"""
Bộ Render HTML / PDF Preview cao cấp cho form BỆNH ÁN ĐAU / PAIN RECORD (Vinmec 19 trang).
Tối ưu:
1. Trang 7: 4 ô ảnh & chữ mô tả căn chỉnh THẲNG HÀNG 100% theo 3 tầng độc lập.
2. Trang 7: Thước đo thang điểm 0 - 38 bằng SVG Vector NÉT LIỀN (Solid Axis Line), trọn vẹn 1 dòng không bị rớt hàng.
3. Đầy đủ 9 hình ảnh y khoa thực tế (Base64 Data URI) cho các trang 1, 7, 12, 13, 14.
4. Đường nét chấm thẳng hàng 100% (Single Unified Baseline Container).
5. Nhãn câu hỏi dài ngắt dòng chuẩn xác theo mẫu scan gốc Vinmec.
6. Hỗ trợ bộ điều khiển Thu Phóng (Zoom/Fit-Width) và Đổi màu mực.
"""

import os
import json
import base64
import html as html_lib
from pathlib import Path
from typing import Dict, Any, Optional

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "static" / "assets" / "medical_images"
FALLBACK_ASSETS_DIR = BASE_DIR.parent / "test_pdf_preview" / "assets"

def get_asset_base64(name: str) -> str:
    """Tự động tìm kiếm file ảnh trong thư mục assets và chuyển sang base64 data URI."""
    dirs_to_check = [ASSETS_DIR, FALLBACK_ASSETS_DIR]
    candidates = [
        name,
        f"{name}.png",
        f"{name}.png.png",
        f"{name}.jpg",
        f"{name}.jpeg"
    ]
    for c in candidates:
        p = None
        for d in dirs_to_check:
            if d.exists() and (d / c).exists():
                p = d / c
                break
        if p is None:
            continue
        if p.exists() and p.is_file():
            try:
                with open(p, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode("utf-8")
                    mime = "image/png" if c.endswith(".png") or c.endswith(".png.png") else "image/jpeg"
                    return f"data:{mime};base64,{b64}"
            except Exception:
                pass
    return ""

KSOAP_KEY = "ksoap_summary"
KSOAP_KEYWORD_GROUPS = [
    ("present", "Đang có", "#1e293b", "#f1f5f9"),
    ("absent", "Phủ nhận", "#475569", "#f8fafc"),
    ("past", "Đã từng", "#334155", "#f8fafc"),
    ("family", "Gia đình", "#334155", "#f8fafc"),
    ("unknown", "Chưa rõ", "#475569", "#f8fafc"),
]


def extract_ksoap_summary(data: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Lấy bản tổng hợp K-SOAP hợp lệ từ form_data (chấp nhận cả dạng chuỗi JSON); không có nội dung → None."""
    summary = (data or {}).get(KSOAP_KEY)
    if isinstance(summary, str):
        try:
            summary = json.loads(summary)
        except Exception:
            return None
    if not isinstance(summary, dict):
        return None
    has_content = (
        any((summary.get("patient_info") or {}).values())
        or any((summary.get("keywords") or {}).values())
        or any(v for v in (summary.get("subjective") or {}).values())
        or summary.get("objective")
        or any((summary.get("assessment") or {}).values())
        or summary.get("plan")
    )
    return summary if has_content else None


def render_ksoap_sheet(summary: Dict[str, Any], data: Dict[str, Any], page_no: int, total_pages: int) -> str:
    """Render trang A4 TỔNG HỢP K-SOAP tối giản (I. Thông tin người bệnh -> VI. Kế hoạch)."""

    def esc(v: Any) -> str:
        return html_lib.escape(str(v if v is not None else "").strip())

    pinfo = summary.get("patient_info") if isinstance(summary.get("patient_info"), dict) else {}
    kw = summary.get("keywords") or {}
    subj = summary.get("subjective") or {}
    assess = summary.get("assessment") or {}
    timeline = [r for r in (subj.get("timeline") or []) if isinstance(r, dict) and r.get("event")]
    steps = [s for s in (summary.get("plan") or []) if isinstance(s, dict) and s.get("step")]

    # Thu nhỏ cỡ chữ theo lượng nội dung để luôn vừa một trang A4
    n_chars = len(json.dumps({k: summary.get(k) for k in ("patient_info", "keywords", "subjective", "objective", "assessment", "plan")}, ensure_ascii=False))
    font_px = 12.2 if n_chars < 2200 else 11.2 if n_chars < 3000 else 10.4 if n_chars < 3900 else 9.5

    header_d = data.get("header") if isinstance(data.get("header"), dict) else {}
    hc_d = data.get("hanhChinh") if isinstance(data.get("hanhChinh"), dict) else {}

    def fv(key: str) -> str:
        for cand in (key, f"inp_{key}"):
            v = data.get(cand)
            if v not in (None, "", False) and not isinstance(v, (dict, list)) and str(v).strip():
                return str(v).strip()
        return ""

    pat_name = str(pinfo.get("full_name") or "").strip() or fv("patient_name") or str(hc_d.get("hoVaTen") or "").strip()
    pat_pid = str(pinfo.get("pid") or "").strip() or fv("pid") or str(header_d.get("maNguoiBenh") or header_d.get("maYT") or header_d.get("soLuuTru") or header_d.get("soNgoaiTru") or "").strip()
    pat_age = str(pinfo.get("age") or "").strip() or fv("age") or str(hc_d.get("tuoi") or "").strip()
    pat_dob = str(pinfo.get("dob") or "").strip() or fv("dob") or str(hc_d.get("sinhNgay") or "").strip()
    pat_phone = str(pinfo.get("phone") or "").strip() or fv("mobile_phone") or fv("phone") or str(hc_d.get("dienThoai") or "").strip()
    pat_addr = str(pinfo.get("address") or "").strip() or fv("address") or str(hc_d.get("diaChi") or "").strip()
    pat_job = str(pinfo.get("occupation") or "").strip() or fv("occupation") or fv("job") or str(hc_d.get("ngheNghiep") or "").strip()
    pat_gender = str(pinfo.get("gender") or "").strip() or fv("gender")
    if not pat_gender:
        gioi = hc_d.get("gioi")
        if gioi in (1, "1"):
            pat_gender = "Nam"
        elif gioi in (2, "2"):
            pat_gender = "Nữ"
        elif isinstance(gioi, str) and gioi.strip():
            pat_gender = gioi.strip()

    def bar(title: str) -> str:
        return f'<div class="ks-bar"><span class="ks-title">{title}</span></div>'

    def sec_body(inner: str) -> str:
        return f'<div class="ks-body">{inner}</div>'

    def row(label: str, text: Any) -> str:
        if not str(text or "").strip():
            return ""
        return f'<div class="ks-row"><div class="ks-label">{label}</div><div class="ks-val">{esc(text)}</div></div>'

    def band(label: str) -> str:
        return f'<div class="ks-band"><span>{label}</span></div>'

    css = """
            .ksoap-sheet .ks { font-family: "Times New Roman", Times, "Liberation Serif", serif; font-size: __FONT__px; line-height: 1.42; color: #0f172a; }
            .ksoap-sheet .ks-h1 { border-bottom: 1.5px solid #0f172a; color: #0f172a; font-weight: 700; font-size: 1.18em; padding: 4px 2px 6px; letter-spacing: .3px; }
            .ksoap-sheet .ks-bar { display: block; color: #0f172a; margin: 11px 0 3px; }
            .ksoap-sheet .ks-title { display: block; font-weight: 700; font-size: 1.06em; padding: 0 2px; }
            .ksoap-sheet .ks-body { padding-left: 14px; font-size: .90em; color: #1e293b; }
            .ksoap-sheet .ks-kwrow { display: flex; align-items: flex-start; margin: 3px 0; }
            .ksoap-sheet .ks-kwlabel { width: 6.2em; flex: none; font-weight: 600; font-size: .92em; padding-top: 2px; color: #475569; }
            .ksoap-sheet .ks-chips { display: flex; flex-wrap: wrap; gap: 3px 5px; }
            .ksoap-sheet .ks-chip { border: 1px solid #cbd5e1; border-radius: 4px; padding: 1px 6px; font-size: .92em; white-space: nowrap; }
            .ksoap-sheet .ks-row { display: flex; margin: 2px 0 3px; }
            .ksoap-sheet .ks-label { width: 8.4em; flex: none; font-weight: 600; color: #475569; }
            .ksoap-sheet .ks-val { flex: 1; color: #0f172a; }
            .ksoap-sheet .ks-band { display: flex; align-items: center; gap: 6px; margin: 5px 0 3px; }
            .ksoap-sheet .ks-band span { color: #475569; font-weight: 700; font-size: .85em; text-transform: uppercase; letter-spacing: .3px; white-space: nowrap; }
            .ksoap-sheet .ks-band::after { content: ""; flex: 1; border-top: 1px solid #e2e8f0; }
            .ksoap-sheet .ks-tl { border-left: 1.5px solid #cbd5e1; margin: 2px 0 4px 6px; }
            .ksoap-sheet .ks-tlrow { display: flex; position: relative; margin: 0 0 3px; padding-left: 9px; }
            .ksoap-sheet .ks-tlrow::before { content: ""; position: absolute; left: -3.5px; top: .45em; width: 5px; height: 5px; border-radius: 50%; background: #475569; }
            .ksoap-sheet .ks-when { width: 7.4em; flex: none; font-weight: 600; color: #334155; padding-right: 6px; }
            .ksoap-sheet .ks-muted { color: #64748b; }
            .ksoap-sheet .ks-steps { margin: 2px 0 0 0; padding-left: 1.5em; }
            .ksoap-sheet .ks-steps li { margin-bottom: 3px; }
            .ksoap-sheet .ks-steps li::marker { font-weight: 600; color: #334155; }
            .ksoap-sheet .ks-cond { color: #64748b; font-size: .93em; font-style: italic; }
            .ksoap-sheet .ks-note { color: #64748b; font-size: .78em; margin-top: 9px; border-top: 1px dashed #cbd5e1; padding-top: 4px; }
    """.replace("__FONT__", str(font_px))

    out = [
        f'<div class="a4-sheet ksoap-sheet" id="sheet_page_{page_no}">\n<div>\n<style>{css}</style>\n<div class="ks">',
        '<div class="ks-h1">TÓM TẮT</div>',
    ]

    def footer_html() -> str:
        return (
            '<!-- Page Footer -->\n<div class="page-footer-block">\n<div class="footer-line">\n'
            f'<span>VM - BS - V1 - 012</span>\n<span>Trang {page_no} / Page {total_pages}</span>\n</div>\n'
            f'<div class="page-num-center">{page_no}</div>\n</div>\n</div>\n'
        )

    if not extract_ksoap_summary({"ksoap_summary": summary}):
        out.append(
            '<div class="ks-muted" style="margin-top:26px;text-align:center;line-height:1.7;">'
            'Chưa có tóm tắt.</div>\n</div>\n</div>\n'
            + footer_html()
        )
        return "\n".join(out)

    # I. Thông tin người bệnh
    out.append(bar("I. Thông tin người bệnh"))
    info_html = "".join([
        row("Họ và tên:", pat_name),
        row("Ngày sinh:", pat_dob),
        row("Tuổi:", pat_age),
        row("Giới tính:", pat_gender),
        row("Số điện thoại:", pat_phone),
        row("Địa chỉ:", pat_addr),
        row("Nghề nghiệp:", pat_job),
        row("Mã bệnh nhân:", pat_pid),
    ])
    out.append(sec_body(info_html or '<div class="ks-muted">Chưa ghi nhận thông tin hành chính.</div>'))

    # II. Triệu chứng & bệnh
    out.append(bar("II. Triệu chứng &amp; bệnh"))
    kw_rows = []
    for key, label, fg, bg in KSOAP_KEYWORD_GROUPS:
        items = [str(x).strip() for x in (kw.get(key) or []) if str(x).strip()]
        if items:
            chips = "".join(f'<span class="ks-chip" style="color:{fg};background:{bg};">{esc(x)}</span>' for x in items)
            kw_rows.append(f'<div class="ks-kwrow"><div class="ks-kwlabel">{label}:</div><div class="ks-chips">{chips}</div></div>')
    out.append(sec_body("".join(kw_rows) or '<div class="ks-muted">Chưa trích được từ khóa.</div>'))

    # III. Lời kể của người bệnh
    out.append(bar("III. Lời kể của người bệnh"))
    subj_parts = [row("Lý do khám:", subj.get("chief_complaint"))]
    if timeline or subj.get("past_history"):
        subj_parts.append(band("Quá khứ"))
        if timeline:
            rows_html = "".join(
                f'<div class="ks-tlrow"><div class="ks-when">{esc(r.get("when") or "—")}</div><div class="ks-val">{esc(r.get("event"))}</div></div>'
                for r in timeline
            )
            subj_parts.append(f'<div class="ks-tl">{rows_html}</div>')
        subj_parts.append(row("Tiền sử khác:", subj.get("past_history")))
    if subj.get("current_status") or subj.get("current_medications") or subj.get("life_impact"):
        subj_parts.append(band("Hiện tại"))
        subj_parts.append(row("Tình trạng đau:", subj.get("current_status")))
        subj_parts.append(row("Thuốc đang dùng:", subj.get("current_medications")))
        subj_parts.append(row("Ảnh hưởng sống:", subj.get("life_impact")))
    out.append(sec_body("".join(subj_parts) or '<div class="ks-muted">Chưa ghi nhận lời kể của người bệnh.</div>'))

    # IV. Thăm khám & cận lâm sàng
    out.append(bar("IV. Thăm khám &amp; cận lâm sàng"))
    if str(summary.get("objective") or "").strip():
        out.append(sec_body(f'<div class="ks-val">{esc(summary.get("objective"))}</div>'))
    else:
        out.append(sec_body('<div class="ks-muted">Chưa ghi nhận dữ kiện thăm khám khách quan trong buổi khám.</div>'))

    # V. Nhận định của bác sĩ
    out.append(bar("V. Nhận định của bác sĩ"))
    a_html = row("Chẩn đoán:", assess.get("diagnosis")) + row("Căn cứ:", assess.get("reasoning")) + row("Đã loại trừ:", assess.get("ruled_out"))
    out.append(sec_body(a_html or '<div class="ks-muted">Chưa ghi nhận nhận định của bác sĩ.</div>'))

    # VI. Kế hoạch
    out.append(bar("VI. Kế hoạch"))
    if steps:
        items = []
        for s in steps:
            cond = str(s.get("condition") or "").strip()
            cond_html = f'<div class="ks-cond">Điều kiện: {esc(cond)}</div>' if cond else ""
            items.append(f"<li>{esc(s.get('step'))}{cond_html}</li>")
        out.append(sec_body(f'<ol class="ks-steps">{"".join(items)}</ol>'))
    else:
        out.append(sec_body('<div class="ks-muted">Chưa ghi nhận kế hoạch điều trị.</div>'))

    generated = esc(str(summary.get("generated_at", "")).replace("T", " "))
    gen_note = f" Sinh lúc: {generated}." if generated else ""
    out.append(
        '<div class="ks-note">Trang tổng hợp do AI sinh từ hội thoại và bệnh án, chưa thay thế nhận định của bác sĩ — '
        f'cần rà soát trước khi sử dụng.{gen_note}</div>\n</div>\n</div>\n'
        '<!-- Page Footer -->\n<div class="page-footer-block">\n<div class="footer-line">\n'
        f'<span>VM - BS - V1 - 012</span>\n<span>Trang {page_no} / Page {total_pages}</span>\n</div>\n'
        f'<div class="page-num-center">{page_no}</div>\n</div>\n</div>\n'
    )
    return "\n".join(out)


def render_schema_to_html(schema: Dict[str, Any], filled_data: Optional[Dict[str, Any]] = None, selected_page: Optional[int] = None) -> str:
    data = filled_data or {}

    # Trang tổng hợp K-SOAP luôn chiếm vị trí Trang 1 (chưa có nội dung thì in trang chờ)
    # → 19 trang biểu mẫu phía sau lùi một số (2..20), tổng cộng 20 trang
    ksoap = extract_ksoap_summary(data)
    total_pages = 20

    def disp(form_page: int) -> int:
        return form_page + 1

    # Load ảnh sơ đồ y khoa vào bộ nhớ cache
    img_pc1 = get_asset_base64("pain_course_1")
    img_pc2 = get_asset_base64("pain_course_2")
    img_pc3 = get_asset_base64("pain_course_3")
    img_pc4 = get_asset_base64("pain_course_4")
    img_body_map = get_asset_base64("body_map_page7")
    img_dermatome = get_asset_base64("dermatome_page12")
    img_lateral = get_asset_base64("lateral_page13")
    img_focal = get_asset_base64("focal_page14")

    ALIASES = {
        "dn4_brushing": ["dn4_rubbing", "chk_dn4_rubbing", "chk_dn4_brushing"],
        "dn4_rubbing": ["dn4_brushing", "chk_dn4_brushing"],
        "dn4_pins_needles": ["dn4_pins_and_needles", "chk_dn4_pins_and_needles"],
        "dn4_electric_shocks": ["dn4_electric_shock", "chk_dn4_electric_shock"],
        "dn4_hypoesthesia_touch": ["dn4_tact_hypoesthesia", "chk_dn4_tact_hypoesthesia"],
        "dn4_hypoesthesia_prick": ["dn4_prick_hypoesthesia", "chk_dn4_prick_hypoesthesia"],
        "vas_score": ["vas_now", "vas_current", "inp_vas_now", "inp_vas_current", "inp_vas_score"],
        "vas_now": ["vas_current", "vas_score", "inp_vas_now", "inp_vas_current", "inp_vas_score"],
        "vas_current": ["vas_now", "vas_score", "inp_vas_current", "inp_vas_now", "inp_vas_score"],
        "vas_max": ["vas_strongest_4weeks", "inp_vas_max", "inp_vas_strongest_4weeks"],
        "vas_strongest_4weeks": ["vas_max", "inp_vas_strongest_4weeks", "inp_vas_max"],
        "vas_min": ["vas_average_4weeks", "inp_vas_min", "inp_vas_average_4weeks"],
        "vas_average_4weeks": ["vas_min", "inp_vas_average_4weeks", "inp_vas_min"],
        "pain_scale_score": ["pain_scale", "inp_pain_scale_score", "inp_pain_scale"],
        "clinical_synthesis": ["observation_content", "inp_observation_content"],
        "observation_content": ["clinical_synthesis", "inp_clinical_synthesis"],
        "diag_strategy": ["treatment_plan", "inp_treatment_plan"],
        "treatment_plan": ["diag_strategy", "inp_diag_strategy"],
        "doctor_name_specialty": ["seen_doctor_before_name"],
        "exam_time_p12": ["exam_time", "inp_exam_time_p12", "inp_exam_time"],
        "exam_time": ["exam_time_p12", "inp_exam_time_p12", "inp_exam_time"],
        "etiological_factors": ["etiology_factors", "inp_etiological_factors"],
        "neuro_troncular": ["neuro_trunk", "chk_neuro_trunk"],
        "neuro_medullar": ["central_medullary", "chk_central_medullary"],
        "neuro_supra_medullar": ["central_brain", "chk_central_brain"],
        "patient_acceptance_yes": ["patient_agreed", "chk_patient_agreed", "patient_acceptance"],
        "under_antiplatelet": ["antiplatelet_medications", "inp_under_antiplatelet"],
        "doctor_signature_date": ["signature_date", "inp_doctor_signature_date", "inp_signature_date"],
        "doctor_sign_name": ["doctor_signature", "inp_doctor_sign_name", "doctor_name"],
    }

    def val(k: str, default: str = "") -> str:
        candidates = [k, f"inp_{k}"]
        if k in ALIASES:
            candidates.extend(c for c in ALIASES[k] if not c.startswith("chk_"))
        for cand in candidates:
            v = data.get(cand)
            if isinstance(v, bool) or v is None:
                continue
            s = str(v).strip()
            if s and s.lower() not in ("false", "true"):
                return s
        return default

    def chk(k: str) -> str:
        candidates = [k, f"chk_{k}", f"inp_{k}"]
        if k in ALIASES:
            candidates.extend(ALIASES[k])
        for cand in candidates:
            v = data.get(cand)
            if isinstance(v, bool) and v:
                return "■"
            if isinstance(v, str) and v.lower() in ("true", "1", "yes", "có", "x"):
                return "■"
        return "□"

    # Helper tạo dòng có đường nét chấm thẳng hàng tuyệt đối (Unified Baseline)
    def dot_row(label_vi: str, label_en: str, key: str = "", width_pct: int = 100, is_bold_lbl: bool = True) -> str:
        v = val(key) if key else ""
        b_tag_open = "<strong>" if is_bold_lbl else ""
        b_tag_close = "</strong>" if is_bold_lbl else ""
        en_part = f" <em>{label_en}</em>:" if label_en else ":"
        
        val_content = f'<span class="filled-val">{v}</span>' if v else '&nbsp;'

        return f"""
        <div class="field-row-smart" style="width: {width_pct}%;">
            <span class="field-label-smart">{b_tag_open}{label_vi}{b_tag_close}/{en_part}</span>
            <div class="field-dots-container">
                {val_content}
            </div>
        </div>
        """

    html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Benh_An_Dau</title>
    <style>
        @page {{
            size: A4 portrait;
            margin: 0 !important;
        }}
        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
            -webkit-print-color-adjust: exact !important;
            print-color-adjust: exact !important;
        }}
        html {{
            overflow-x: auto;
            overflow-y: auto;
            scrollbar-gutter: stable;
            overscroll-behavior: contain;
        }}
        body {{
            font-family: "Times New Roman", Times, "Liberation Serif", serif;
            font-size: 13px;
            color: #000;
            line-height: 1.45;
            background-color: #1e293b;
            padding: 40px 12px;
            min-height: 100vh;
        }}

        /* KHUNG CHỨA TOÀN BỘ TRANG */
        .workspace-viewport {{
            width: 100%;
            display: flex;
            justify-content: center;
            align-items: flex-start;
        }}
        .zoom-stage {{
            margin: 0 auto;
            position: relative;
        }}

        .preview-wrapper {{
            width: 210mm;
            max-width: 210mm;
            display: flex;
            flex-direction: column;
            gap: 30px;
            transform-origin: top left;
        }}

        /* TỪNG TRANG A4 */
        .a4-sheet {{
            width: 210mm;
            min-height: 297mm;
            padding: 16mm 18mm 14mm 18mm;
            background: #ffffff;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.45);
            position: relative;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            page-break-after: always;
            break-after: page;
            border-radius: 3px;
            overflow: hidden;
        }}
        
        /* HEADER TRANG 1 */
        .page-header-logo {{
            margin-bottom: 5px;
            min-height: 45px;
            display: flex;
            align-items: center;
        }}
        .page-header-logo img {{
            max-height: 48px;
            object-fit: contain;
        }}

        .form-main-title {{
            text-align: center;
            margin-bottom: 20px;
        }}
        .form-main-title h1 {{
            font-size: 17.5px;
            font-weight: bold;
            letter-spacing: 0.5px;
            margin-bottom: 2px;
        }}
        .form-main-title h2 {{
            font-size: 13.5px;
            font-weight: bold;
            letter-spacing: 0.5px;
        }}

        /* SECTION TITLES */
        .section-header-title {{
            font-size: 13.5px;
            font-weight: bold;
            margin-top: 12px;
            margin-bottom: 5px;
        }}
        .section-header-title em {{
            font-style: italic;
            font-weight: bold;
        }}

        /* SMART RESPONSIVE DOTTED LEADER SYSTEM - UNIFIED STRAIGHT BASELINE */
        .field-row-smart {{
            display: flex;
            align-items: baseline;
            margin-bottom: 4px;
            min-height: 20px;
            width: 100%;
            max-width: 100%;
            line-height: 1.45;
        }}
        
        .field-label-smart {{
            margin-right: 5px;
            flex-shrink: 0;
            line-height: 1.45;
        }}
        .field-label-smart strong {{
            font-weight: bold;
        }}
        .field-label-smart em {{
            font-style: italic;
            font-weight: normal;
        }}
        
        /* Container mang duy nhất một đường viền chấm phẳng, liền mạch từ đầu tới cuối */
        .field-dots-container {{
            flex-grow: 1;
            flex-shrink: 1;
            min-width: 60px;
            border-bottom: 1px dotted #222;
            min-height: 17px;
            display: flex;
            align-items: baseline;
            position: relative;
            padding-bottom: 1px;
            line-height: 1.45;
            overflow: hidden;
        }}

        /* Chữ điền nằm phẳng trên đường chấm, không có border riêng gây lệch cao độ */
        .filled-val {{
            color: #1e3a8a; /* Xanh y tế */
            font-weight: 600;
            font-style: italic;
            background: transparent !important;
            padding-right: 6px;
            word-break: break-word;
            line-height: 1.45;
            white-space: normal;
        }}

        /* HÀNG NHIỀU CỘT CO GIÃN */
        .flex-row-dots {{
            display: flex;
            justify-content: space-between;
            gap: 14px;
            align-items: baseline;
            width: 100%;
        }}

        /* KHỐI DÒNG CHẤM NHIỀU HÀNG */
        .multi-dot-lines {{
            margin-bottom: 8px;
            width: 100%;
        }}
        .dot-empty-line {{
            min-height: 22px;
            border-bottom: 1px dotted #222;
            width: 100%;
            margin-bottom: 3px;
            line-height: 1.45;
            word-break: break-word;
            display: flex;
            align-items: baseline;
            padding-bottom: 1px;
        }}

        /* CHECKBOXES */
        .chk-box {{
            font-size: 13px;
            font-weight: normal;
            display: inline-flex;
            align-items: center;
            gap: 4px;
            margin-right: 12px;
            margin-bottom: 4px;
        }}
        .chk-box em {{
            font-style: italic;
        }}

        /* TABLES */
        .form-table {{
            width: 100%;
            border-collapse: collapse;
            margin: 8px 0;
            font-size: 12px;
        }}
        .form-table th, .form-table td {{
            border: 1px solid #000;
            padding: 4px 6px;
            text-align: center;
        }}
        .form-table th {{
            font-weight: bold;
        }}

        /* TRANG 7: 4 Ô BIỂU ĐỒ SÓNG ĐAU THẲNG HÀNG 100% */
        .pain-course-grid-4 {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 8px;
            width: 100%;
            margin-top: 4px;
        }}
        .pain-course-box {{
            border: 1px solid #000;
            padding: 6px 4px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            align-items: center;
            text-align: center;
            height: 155px;
            box-sizing: border-box;
            background: #fff;
        }}
        .pain-course-chk {{
            height: 20px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: bold;
            font-size: 12px;
        }}
        .pain-course-img-wrap {{
            height: 52px;
            display: flex;
            align-items: center;
            justify-content: center;
            width: 100%;
        }}
        .pain-course-img-wrap img {{
            max-height: 48px;
            max-width: 95%;
            object-fit: contain;
        }}
        .pain-course-desc {{
            height: 60px;
            display: flex;
            flex-direction: column;
            justify-content: flex-start;
            align-items: center;
            font-size: 10.5px;
            line-height: 1.35;
        }}
        .pain-course-desc strong {{
            font-size: 10.5px;
            font-weight: bold;
        }}
        .pain-course-desc em {{
            font-style: italic;
            font-size: 9.5px;
            color: #222;
        }}

        /* TRANG 7: THƯỚC ĐO NÉT LIỀN VECTOR 0-38 */
        .ruler-scale-container {{
            width: 100%;
            border: 1px solid #000;
            padding: 8px;
            margin-top: 8px;
            box-sizing: border-box;
            background: #fff;
        }}
        .ruler-categories-header {{
            display: grid;
            grid-template-columns: 31.6% 42.1% 26.3%;
            border: 1px solid #000;
            margin-bottom: 6px;
        }}
        .ruler-cat-cell {{
            padding: 4px 2px;
            text-align: center;
            font-weight: bold;
            font-size: 11.5px;
            border-right: 1px solid #000;
            background: #fafafa;
        }}
        .ruler-cat-cell:last-child {{
            border-right: none;
        }}
        .ruler-cat-cell em {{
            font-style: italic;
            font-weight: normal;
        }}
        .ruler-svg-wrap {{
            width: 100%;
            overflow: hidden;
            margin: 4px 0;
        }}
        .ruler-desc-footer {{
            display: grid;
            grid-template-columns: 31.6% 42.1% 26.3%;
            font-size: 10px;
            line-height: 1.3;
            margin-top: 4px;
            gap: 4px;
        }}
        .ruler-desc-cell {{
            padding: 0 3px;
        }}
        .ruler-desc-cell em {{
            font-style: italic;
        }}

        /* HÌNH ẢNH Y KHOA */
        .medical-image-center {{
            display: flex;
            justify-content: center;
            align-items: center;
            width: 100%;
            margin: 6px 0;
        }}
        .medical-image-center img {{
            max-width: 100%;
            object-fit: contain;
        }}

        /* FOOTER */
        .page-footer-block {{
            margin-top: auto;
            padding-top: 12px;
        }}
        .footer-line {{
            display: flex;
            justify-content: space-between;
            font-size: 11px;
            color: #666;
            border-top: 1px solid #ddd;
            padding-top: 4px;
        }}
        .page-num-center {{
            text-align: center;
            font-size: 12px;
            font-weight: bold;
            margin-top: 3px;
            color: #333;
        }}

        /* FLOATING TOOLBAR CAO CẤP SIÊU GỌN NHẸ */
        .top-toolbar {{
            position: fixed;
            top: 8px;
            right: 10px;
            background: rgba(15, 23, 42, 0.9);
            backdrop-filter: blur(8px);
            border: 1px solid rgba(255, 255, 255, 0.12);
            color: #f1f5f9;
            padding: 3px 6px;
            border-radius: 6px;
            display: flex;
            align-items: center;
            gap: 6px;
            z-index: 99999;
            box-shadow: 0 4px 12px rgba(0,0,0,0.35);
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            font-size: 11px;
        }}
        .top-toolbar select {{
            background: #334155;
            color: white;
            border: 1px solid #475569;
            padding: 2px 6px;
            border-radius: 4px;
            font-size: 11px;
            height: 23px;
            outline: none;
            cursor: pointer;
        }}
        .mode-toggle-btn {{
            background: #0f766e !important;
            color: white;
            border: none;
            padding: 2px 7px;
            border-radius: 4px;
            cursor: pointer;
            font-weight: 500;
            font-size: 11px;
            height: 23px;
            display: flex;
            align-items: center;
            gap: 3px;
            transition: all 0.15s;
        }}
        .mode-toggle-btn:hover {{
            background: #115e59 !important;
        }}

        /* CHẾ ĐỘ MỰC IN ĐEN (REAL PRINT MODE) */
        body.real-print-mode .filled-val {{
            color: #000000 !important;
            font-style: normal !important;
            font-weight: 500 !important;
        }}

        /* PRINT STYLES - CHUẨN A4 100% KHÔNG TRANG TRẮNG THỪA */
        @media print {{
            html, body {{
                background: #ffffff !important;
                margin: 0 !important;
                padding: 0 !important;
                width: 210mm !important;
                height: auto !important;
                min-height: 0 !important;
            }}
            .top-toolbar {{
                display: none !important;
            }}
            .workspace-viewport {{
                transform: none !important;
                display: block !important;
                width: 100% !important;
                margin: 0 !important;
                padding: 0 !important;
            }}
            .zoom-stage {{
                width: 100% !important;
                height: auto !important;
            }}
            .preview-wrapper {{
                width: 100% !important;
                transform: none !important;
                gap: 0 !important;
                margin: 0 !important;
                padding: 0 !important;
            }}
            .a4-sheet {{
                box-shadow: none !important;
                width: 210mm !important;
                height: 297mm !important;
                max-height: 297mm !important;
                margin: 0 !important;
                padding: 14mm 16mm 12mm 16mm !important;
                box-sizing: border-box !important;
                overflow: hidden !important;
                page-break-inside: avoid !important;
                break-inside: avoid !important;
                page-break-after: always !important;
                break-after: page !important;
                border-radius: 0 !important;
            }}
            .a4-sheet:last-of-type,
            .a4-sheet:last-child {{
                page-break-after: avoid !important;
                break-after: avoid !important;
            }}
            .filled-val {{
                color: #000000 !important;
                font-style: normal !important;
            }}
        }}
    </style>
</head>
<body>

    <!-- Floating Controller -->
    <div class="top-toolbar">
        <select onchange="showPage(this.value)" title="Chọn trang hiển thị">
"""
    html += f'            <option value="all">Tất cả {total_pages} trang</option>\n'
    selected_display = disp(selected_page) if selected_page else None
    for i in range(1, total_pages + 1):
        sel = "selected" if selected_display == i else ""
        label = f"Trang {i} / {total_pages}" + (" — Tóm tắt" if i == 1 else "")
        html += f'<option value="{i}" {sel}>{label}</option>'

    html += """        </select>

        <select id="zoomSelector" onchange="applyZoom(this.value)" title="Thu phóng (Zoom)">
            <option value="fit" selected>Vừa khung</option>
            <option value="1">100%</option>
            <option value="0.85">85%</option>
            <option value="0.75">75%</option>
            <option value="1.15">115%</option>
        </select>

        <button class="mode-toggle-btn" onclick="toggleInkMode(this)" title="Chuyển đổi màu mực in">
            🎨 <span id="inkModeTxt">Mực xanh</span>
        </button>
    </div>

    <div class="workspace-viewport" id="viewport">
        <div class="zoom-stage" id="zoomStage">
        <div class="preview-wrapper" id="previewContainer">
    """

    # Helper tạo SVG Thước đo 0-38 nét liền sắc nét kèm kim chỉ thị điểm
    def generate_ruler_svg(score_val: str = "") -> str:
        svg_w = 640
        margin_x = 10
        usable_w = svg_w - 2 * margin_x
        num_ticks = 38
        step = usable_w / num_ticks

        svg_parts = [f'<svg width="100%" height="32" viewBox="0 0 {svg_w} 32" xmlns="http://www.w3.org/2000/svg" style="display:block;">']
        
        # Đường trục ngang nét liền (Solid Axis Line)
        svg_parts.append(f'<line x1="{margin_x}" y1="10" x2="{margin_x + usable_w}" y2="10" stroke="#000000" stroke-width="1.2"/>')

        # 39 vạch chia đứng và số từ 0 đến 38
        for i in range(39):
            x = margin_x + i * step
            # Vạch chia đứng
            svg_parts.append(f'<line x1="{x:.1f}" y1="4" x2="{x:.1f}" y2="16" stroke="#000000" stroke-width="1"/>')
            # Chữ số bên dưới
            svg_parts.append(f'<text x="{x:.1f}" y="27" font-family="Times New Roman, serif" font-size="8.5" text-anchor="middle" fill="#000000">{i}</text>')

        # Nếu có điểm số được chọn, vẽ điểm chỉ thị và mũi tên
        if score_val:
            try:
                score_num = min(38.0, max(0.0, float(score_val)))
                marker_x = margin_x + score_num * step
                svg_parts.append(f'<polygon points="{marker_x-4:.1f},1 {marker_x+4:.1f},1 {marker_x:.1f},7" fill="#1e3a8a"/>')
                svg_parts.append(f'<circle cx="{marker_x:.1f}" cy="10" r="3.5" fill="#dc2626" stroke="#ffffff" stroke-width="1"/>')
            except ValueError:
                pass

        svg_parts.append('</svg>')
        return "".join(svg_parts)

    # Chèn trang tổng hợp K-SOAP lên ĐẦU TIÊN (Trang 1) ở chế độ xem toàn bộ
    if not selected_page:
        html += render_ksoap_sheet(ksoap or {}, data, 1, total_pages)

    # --- RENDER 19 TRANG CHUẨN XÁC VỚI RESPONSIVE VALUES ---
    target_pages = [selected_page] if selected_page and selected_page in range(1, 20) else list(range(1, 20))

    for p in target_pages:
        dp = disp(p)
        html += f"""<div class="a4-sheet" id="sheet_page_{dp}">
        <div>
        """

        # ================= TRANG 1 =================
        if p == 1:
            html += f"""
            <div class="form-main-title">
                <h1>BỆNH ÁN ĐAU</h1>
                <h2>PAIN RECORD</h2>
            </div>

            {dot_row("Bác sỹ điều trị đau", "Pain Clinic Physian", "physician_name")}
            {dot_row("Người bệnh", "Patient", "patient_name")}
            {dot_row("Mã người bệnh", "PID", "pid")}
            {dot_row("Hội chứng chính", "Main syndrome", "main_syndrome")}
            
            <div class="flex-row-dots">
                {dot_row("Ngày khám đầu", "Date of first Visit", "date_of_first_visit", 50)}
                {dot_row("Điều dưỡng", "Nurse", "nurse_name", 48)}
            </div>

            <div class="section-header-title">THÔNG TIN NGƯỜI BỆNH/ <em>PATIENT INFORMATION</em>:</div>

            <div class="flex-row-dots">
                {dot_row("Ngày sinh", "Date of Birth", "dob", 34)}
                {dot_row("Tuổi", "Age", "age", 28)}
                {dot_row("Giới tính", "Gender", "gender", 34)}
            </div>

            {dot_row("Địa chỉ", "Address", "address")}

            <div class="flex-row-dots">
                {dot_row("Đất nước", "Country", "country", 48)}
                {dot_row("Quốc tịch", "Nationality", "nationality", 48)}
            </div>

            <div class="flex-row-dots">
                {dot_row("Email", "", "email", 48)}
                {dot_row("ĐT nhà", "Home No", "home_phone", 48)}
            </div>

            <div class="flex-row-dots">
                {dot_row("ĐT nơi làm việc", "Work No", "work_phone", 48)}
                {dot_row("Di động", "Mobile No", "mobile_phone", 48)}
            </div>

            {dot_row("Nghề nghiệp", "Job", "job")}

            {dot_row("Bạn đã khám bác sĩ bao giờ chưa", "Have you seen/ seeing a doctor?", "seen_doctor_before")}
            {dot_row("Nếu có, tên và chuyên ngành của bác sĩ", "If yes, Name of Doctor and Specialt", "doctor_name_specialty")}
            {dot_row("Tình trạng hôn nhân", "Marital Status", "marital_status")}
            {dot_row("Bạn có bao nhiêu người con", "How many kids do you have?", "num_kids")}
            {dot_row("Bạn có đang công tác không", "Are you working?", "is_working")}
            {dot_row("Nghề nghiệp", "Occupation", "occupation")}
            
            <!-- CÂU HỎI DÀI NGẮT DÒNG CHUẨN XÁC THEO MẪU GỐC VINMEC -->
            <div style="margin-bottom: 4px;">
                <div><strong>Nếu không còn công tác, bạn đã ngừng công tác vì lý do đau hay bệnh lý nào không/ <em>If not working, did you stop</em></strong></div>
                <div class="field-row-smart">
                    <span class="field-label-smart"><em>because of your pain/illness?</em>:</span>
                    <div class="field-dots-container">
                        <span class="filled-val">{val('stop_working_due_to_pain')}</span>
                    </div>
                </div>
            </div>

            {dot_row("Bạn có bệnh lý mạn tính nào không", "Do you have any chronic diseases?", "chronic_diseases")}
            {dot_row("Bạn có bị khuyết tật không", "Any physical disability?", "physical_disability")}
            """

        # ================= TRANG 2 =================
        elif p == 2:
            html += f"""
            <div class="section-header-title" style="margin-top:0;">TIỀN SỬ BỆNH/ <em>ANTECEDENTS/ASSOCIATED DISEASES</em></div>
            
            <div class="section-header-title">DỊ ỨNG/ <em>ALLERGIES</em></div>
            <div><strong>Bạn có bị dị ứng không? (Thuốc, nhựa cao su, i-ốt...)</strong></div>
            {dot_row("Do you have any allergies? (Medicines, latex, iodine...)", "", "allergies", is_bold_lbl=False)}

            <div class="section-header-title">PHẪU THUẬT/ <em>SURGERY</em></div>
            <div><strong>Những can thiệp phẫu thuật bạn đã từng làm, thời gian nào?</strong></div>
            {dot_row("List the surgical interventions you had in the past with the date?", "", "past_surgical_interventions", is_bold_lbl=False)}
            <div style="margin-top:4px;"><strong>Biến chứng trong và sau phẫu thuật</strong></div>
            {dot_row("Any complication during or after surgery", "", "surgical_complications", is_bold_lbl=False)}

            <div class="section-header-title">THUỐC/ <em>MEDICAL</em></div>
            <div><strong>Liệt kê những bệnh lý khác đã từng mắc phải ngoài những bệnh lý từ nhỏ (trầm cảm, bệnh khác ...)</strong></div>
            <div><em>List the different diseases you have had outside of childhood illnesses: (depression, others...)</em></div>
            <div class="dot-empty-line"><span class="filled-val">{val('non_childhood_diseases')}</span></div>

            <div style="margin-top:8px;"><strong>Liệt kê tất cả các bệnh lý đang điều trị (hen, tiểu đường, tăng huyết áp ...)</strong></div>
            <div><em>List all the illnesses/disease you are treated for :(asthma, diabetes, hypertension...)</em></div>
            <div class="dot-empty-line"><span class="filled-val">{val('current_treated_diseases')}</span></div>

            <div class="section-header-title">ĐIỀU TRỊ/ <em>TREATMENTS</em></div>
            <div><strong>Tên thuốc và liều dùng/ <em>List and dosage</em>:</strong></div>
            <div class="dot-empty-line"><span class="filled-val">{val('medications_and_dosage')}</span></div>

            <div style="margin-top:6px;"><strong>Bạn có đang dùng thuốc chống đông không? (Đường uống hay tiêm)</strong></div>
            {dot_row("Are you under anti coagulants? (Oral or injectable)", "", "under_anticoagulants", is_bold_lbl=False)}
            <div class="flex-row-dots">
                {dot_row("Thuốc", "Medication", "anticoagulant_name", 48)}
                {dot_row("Liều dùng", "Dosage", "anticoagulant_dosage", 48)}
            </div>
            {dot_row("Lý do điều trị", "Reason of this treatment", "anticoagulant_reason")}

            <div style="margin-top:6px;"><strong>Bạn có đang dùng thuốc chống ngưng tập tiểu cầu không?</strong></div>
            {dot_row("Are you under anti platelet?", "", "under_antiplatelet", is_bold_lbl=False)}
            <div class="flex-row-dots">
                {dot_row("Thuốc", "Medication", "antiplatelet_name", 48)}
                {dot_row("Liều dùng", "Dosage", "antiplatelet_dosage", 48)}
            </div>
            {dot_row("Lý do điều trị", "Reason of this treatment", "antiplatelet_reason")}

            <div class="section-header-title">CƠN ĐAU/ <em>PAIN</em></div>
            <div><strong>Theo bạn, những nguyên nhân dẫn đến cơn đau của bạn là gì ?</strong></div>
            {dot_row("List according to you the cause(s) of your pain?", "", "patient_causes", is_bold_lbl=False)}

            <div style="margin-top:6px;"><strong>Liệt kê các phương pháp điều trị đau hiệu quả bạn từng sử dụng, thời gian và hiệu quả như thế nào</strong></div>
            <div><em>List all the treatments you have benefited for you pain with date and effect:</em></div>
            <div class="dot-empty-line"><span class="filled-val">{val('benefited_treatments')}</span></div>

            <div style="margin-top:6px;"><strong>Liệt kê những xét nghiệm cận lâm sàng bạn từng làm liên quan đến cơn đau (chụp cộng hưởng từ, chụp CT, xét nghiệm máu ...) và kết quả/ <em>List all the explorations you already made for your pain :(MRI, scanner, blood tests...) and results:</em></strong></div>
            <div class="dot-empty-line"><span class="filled-val">{val('explorations_and_results')}</span></div>
            """

        # ================= TRANG 3 =================
        elif p == 3:
            html += f"""
            <div class="section-header-title" style="margin-top:0;">BỆNH SỬ ĐAU/ <em>HISTORY OF THE PAIN</em></div>
            <div class="flex-row-dots">
                {dot_row("Ngày bắt đầu", "Start Date", "start_date", 48)}
                {dot_row("Ngày bắt đầu tăng đau", "Aggravation Date", "aggravation_date", 48)}
            </div>
            <div class="flex-row-dots">
                {dot_row("Vị trí ban đầu", "Primary Location", "primary_location", 48)}
                {dot_row("Vị trí lan tỏa", "Extension", "extension", 48)}
            </div>
            <div style="margin: 6px 0;">
                <span class="chk-box">{chk('suddenly')} Đột ngột/ <em>Suddenly</em></span>
                <span class="chk-box">{chk('spontaneously')} Tự phát/ <em>Spontaneously</em></span>
                <span class="chk-box">{chk('progressive')} Từ từ/ <em>Progressive</em></span>
                <span class="chk-box">{chk('trigger')} Nhói/ <em>Trigger</em></span>
            </div>
            {dot_row("Sự tiến triển", "Evolution", "evolution")}

            <div class="section-header-title" style="margin-top:16px;">MIÊU TẢ CƠN ĐAU HIỆN TẠI/ <em>DESCRIPTION OF THE CURRENT PAIN</em></div>
            <div style="font-size:12.5px; margin-bottom:6px;"><strong>Từ dành cho người bệnh/ <em>Terms used by the patient</em>:</strong></div>
            <div style="display:grid; grid-template-columns: 1fr 1fr 1fr; gap: 4px 10px; font-size:12.5px;">
                <span class="chk-box">{chk('beating')} Đau như cú đấm/ <em>Beating</em></span>
                <span class="chk-box">{chk('crushed')} Đau thắt/ <em>Crushed</em></span>
                <span class="chk-box">{chk('burning')} Đau bỏng rát/ <em>Burning</em></span>
                <span class="chk-box">{chk('tingling')} Đau râm ran/ <em>Tingling</em></span>
                <span class="chk-box">{chk('stabbing')} Đau như dao đâm/ <em>Stabbing</em></span>
                <span class="chk-box">{chk('radiating')} Đau lan tỏa/ <em>Radiating</em></span>
                <span class="chk-box">{chk('cramps')} Đau như chuột rút/ <em>Cramps</em></span>
                <span class="chk-box">{chk('electric_shock')} Cảm giác điện giật/ <em>Electric shock</em></span>
                <span class="chk-box">{chk('scratching')} Ngứa/ <em>Scratching</em></span>
                <span class="chk-box">{chk('clenching')} Đau thắt/ <em>Clenching</em></span>
                <span class="chk-box">{chk('slenderness')} Đau âm ỉ/ <em>Slenderness</em></span>
                <span class="chk-box">{chk('pins_and_needles')} Đau như kim châm/ <em>Pins and needles</em></span>
            </div>

            <div style="margin-top:14px; font-size:12px;"><strong>Sự xuất hiện và cường độ đau (đánh giá thang đau từ 0 đến 10, 0 = không đau, 10 = đau nhiều nhất)/ <em>Terms of appearance and intensity of the pain: (rated from 0 to 10, 0=no pain, 10=worse pain)</em></strong></div>
            <div style="margin-top: 6px;">
                <div style="display:flex; justify-content:space-between; margin-bottom:3px;">
                    <span class="chk-box">{chk('continuous_pain')} Đau liên tục/ <em>Continuous pain</em>:</span>
                    <span>nhỏ nhất/ <em>minimal</em>: [ <span class="filled-val">{val('continuous_pain_min')}</span> ] &nbsp; lớn nhất/ <em>maximal</em>: [ <span class="filled-val">{val('continuous_pain_max')}</span> ]</span>
                </div>
                <div style="display:flex; justify-content:space-between; margin-bottom:3px;">
                    <span class="chk-box">{chk('intermittent_pain')} Đau từng hồi/ <em>Intermittent pain</em>:</span>
                    <span>nhỏ nhất/ <em>minimal</em>: [ <span class="filled-val">{val('intermittent_pain_min')}</span> ] &nbsp; lớn nhất/ <em>maximal</em>: [ <span class="filled-val">{val('intermittent_pain_max')}</span> ]</span>
                </div>
                <div style="display:flex; justify-content:space-between; margin-bottom:3px;">
                    <span class="chk-box">{chk('pain_by_crisis')} Đau theo cơn/ <em>Pain by crisis</em>:</span>
                    <span>nhỏ nhất/ <em>minimal</em>: [ <span class="filled-val">{val('pain_by_crisis_min')}</span> ] &nbsp; lớn nhất/ <em>maximal</em>: [ <span class="filled-val">{val('pain_by_crisis_max')}</span> ]</span>
                </div>
                {dot_row(f"{chk('provocated_pain')} Đau do kích thích/ Provocated pain -Nguyên nhân", "Cause", "provocated_cause", is_bold_lbl=False)}
                {dot_row(f"{chk('spontaneous_pain')} Cơn đau tự phát/ Spontaneous pain -Ban ngày", "Day time", "spontaneous_daytime", is_bold_lbl=False)}
                {dot_row("Loại hoạt động", "Type of activity", "type_of_activity")}
            </div>

            <div style="margin-top:12px; font-size:12.5px;"><strong>Loại hoạt động/ <em>Factors aggravating pain</em>:</strong></div>
            <div style="display:grid; grid-template-columns: repeat(4, 1fr); gap: 4px 6px; font-size:12px; margin-top:4px;">
                <span class="chk-box">{chk('mechanical')} Cơ học/ <em>Mechanical</em></span>
                <span class="chk-box">{chk('movement')} Cử động/ <em>Movement</em></span>
                <span class="chk-box">{chk('walking')} Đi bộ/ <em>Walking</em></span>
                <span class="chk-box">{chk('distance')} Khoảng cách/ <em>Distance</em></span>
                <span class="chk-box">{chk('positional')} Tư thế/ <em>Positional</em></span>
                <span class="chk-box">{chk('standing')} Đứng/ <em>Standing</em></span>
                <span class="chk-box">{chk('lying')} Nằm/ <em>Lying</em></span>
                <span class="chk-box">{chk('sitting')} Ngồi/ <em>Sitting</em></span>
                <span class="chk-box">{chk('skin_contact')} Tiếp xúc da/ <em>Skin contact</em></span>
                <span class="chk-box">{chk('simple_contact')} Tiếp xúc đơn thuần/ <em>Simple contact</em></span>
                <span class="chk-box">{chk('local_cold')} Tiếp xúc lạnh/ <em>Local cold</em></span>
                <span class="chk-box">{chk('local_heat')} Tiếp xúc nóng/ <em>Local heat</em></span>
                <span class="chk-box">{chk('other_factors')} Các yếu tố khác/ <em>Other factors</em></span>
                <span class="chk-box">{chk('fatigue')} Mệt mỏi/ <em>Fatigue</em></span>
                <span class="chk-box">{chk('stress')} Căng thẳng/ <em>Stress</em></span>
                <span class="chk-box">{chk('others')} Khác/ <em>Others</em></span>
            </div>
            """

        # ================= TRANG 4 =================
        elif p == 4:
            html += f"""
            <div class="section-header-title" style="margin-top:0;">CUỘC SỐNG HÀNG NGÀY/ <em>DAILY LIFE</em></div>
            <div style="margin-bottom:10px;"><strong>Tác động của cơn đau lên/ <em>Impact of pain on</em>:</strong></div>
            
            <div style="display:flex; flex-direction:column; gap:4px;">
                <div class="field-row-smart"><span class="field-label-smart"><strong>Sinh hoạt gia đình/ <em>Family activities</em>:</strong></span><div class="field-dots-container"><span class="filled-val">{val('family_activities')}</span></div> <span style="margin-left:8px;">{chk('family_activities')}</span></div>
                <div class="field-row-smart"><span class="field-label-smart"><strong>Sinh hoạt cá nhân/ <em>Personal leisure activities</em>:</strong></span><div class="field-dots-container"><span class="filled-val">{val('personal_leisure')}</span></div> <span style="margin-left:8px;">{chk('personal_leisure')}</span></div>
                <div class="field-row-smart"><span class="field-label-smart"><strong>Hoạt động xã hội và các mối quan hệ/ <em>Social and relational activities</em>:</strong></span><div class="field-dots-container"><span class="filled-val">{val('social_relations')}</span></div> <span style="margin-left:8px;">{chk('social_relations')}</span></div>
                <div class="field-row-smart"><span class="field-label-smart"><strong>Công việc/ <em>Work</em>:</strong></span><div class="field-dots-container"><span class="filled-val">{val('work')}</span></div> <span style="margin-left:8px;">{chk('work')}</span></div>
                <div class="field-row-smart"><span class="field-label-smart"><strong>Tính cách (dễ bị kích động)/ <em>Character (irritability)</em>:</strong></span><div class="field-dots-container"><span class="filled-val">{val('character_irritability')}</span></div> <span style="margin-left:8px;">{chk('character_irritability')}</span></div>
                <div class="field-row-smart"><span class="field-label-smart"><strong>Chức năng nhận thức (sự tập trung)/ <em>Cognitive functions (concentration)</em>:</strong></span><div class="field-dots-container"><span class="filled-val">{val('cognitive_concentration')}</span></div> <span style="margin-left:8px;">{chk('cognitive_concentration')}</span></div>
            <div class="field-row-smart"><span class="field-label-smart"><strong>Giấc ngủ/ <em>Sleep</em>:</strong></span><div class="field-dots-container"><span class="filled-val">{val('sleep')}</span></div> <span style="margin-left:8px;">{chk('sleep')}</span></div>
                <div class="field-row-smart"><span class="field-label-smart"><strong>Tâm trạng/ <em>Mood</em>:</strong></span><div class="field-dots-container"><span class="filled-val">{val('mood')}</span></div> <span style="margin-left:8px;">{chk('mood')}</span></div>
                <div class="field-row-smart"><span class="field-label-smart"><strong>Có suy giảm chức năng nào của cơ thể không/ <em>Is there a loss of body function</em>:</strong></span><div class="field-dots-container"><span class="filled-val">{val('loss_of_body_function')}</span></div> <span style="margin-left:8px;">{chk('loss_of_body_function')}</span></div>
                <div class="field-row-smart"><span class="field-label-smart"><strong>Có mất tự chủ không (không thể lái xe?)/ <em>Is there a loss of autonomy (cannot drive?)</em>:</strong></span><div class="field-dots-container"><span class="filled-val">{val('loss_of_autonomy')}</span></div> <span style="margin-left:8px;">{chk('loss_of_autonomy')}</span></div>
                <div class="field-row-smart"><span class="field-label-smart"><strong>Có mất khả năng tham gia các hoạt động xã hội không?/ <em>Is there a loss of participation in social life?</em>:</strong></span><div class="field-dots-container"><span class="filled-val">{val('loss_of_social_participation')}</span></div> <span style="margin-left:8px;">{chk('loss_of_social_participation')}</span></div>
                <div class="field-row-smart"><span class="field-label-smart"><strong>Môi trường của người bệnh/ <em>Environment of the patient</em>:</strong></span><div class="field-dots-container"><span class="filled-val">{val('patient_environment')}</span></div> <span style="margin-left:8px;">{chk('patient_environment')}</span></div>
                
                <!-- CÂU HỎI DÀI TRANG 4 NGẮT DÒNG CHUẨN XÁC -->
                <div style="margin-bottom: 4px;">
                    <div><strong>Điều kiện làm việc có làm cơn đau trầm trọng hơn không?/ <em>Does working conditions have an influence on aggravating</em></strong></div>
                    <div class="field-row-smart">
                        <span class="field-label-smart"><em>pain?</em>:</span>
                        <div class="field-dots-container"><span class="filled-val">{val('work_conditions_aggravate')}</span></div>
                        <span style="margin-left:8px;">{chk('work_conditions_aggravate')}</span>
                    </div>
                </div>

                <div class="field-row-smart">
                    <span class="field-label-smart"><strong>Điều trị đau có được bồi thường về tài chính không?/ <em>Is there any financial procedure compensation with the pain:</em></strong></span>
                    <div class="field-dots-container"><span class="filled-val">{val('financial_compensation')}</span></div>
                    <span style="margin-left:8px;">{chk('financial_compensation')}</span>
                </div>
            </div>
            """

        # ================= TRANG 5 =================
        elif p == 5:
            vas_v = val("vas_score")
            vas_indicator = ""
            if vas_v:
                try:
                    vas_num = float(vas_v)
                    left_pct = min(max(vas_num * 10, 0), 100)
                except ValueError:
                    left_pct = 50
                vas_indicator = f'<span style="position:absolute; left:{left_pct:.1f}%; top:-12px; font-weight:bold; color:#1e3a8a; transform:translateX(-50%);">✕ ({vas_v})</span>'

            def render_vas_table(curr_val: str) -> str:
                cells = []
                for n in range(11):
                    if curr_val != "" and str(curr_val) == str(n):
                        cells.append(f'<td style="background:#1e3a8a; color:#ffffff; font-weight:bold; font-size:13.5px; border:1.5px solid #1e3a8a;">{n}</td>')
                    else:
                        cells.append(f'<td>{n}</td>')
                return "".join(cells)

            html += f"""
            <div class="form-main-title">
                <h1>ĐO CƯỜNG ĐỘ ĐAU</h1>
                <h2>MEASURING THE INTENSITY OF PAIN</h2>
            </div>
            <div style="text-align:center; font-weight:bold; font-size:13px; margin-bottom:12px;">
                Thước đo/ <em>Scale 1</em>: Thang điểm cường độ đau dạng nhìn (VAS)/ <em>Visual Analog Scale (VAS)</em>
            </div>

            <div style="border: 1px solid #000; padding: 12px; margin-bottom: 20px; font-size:12.5px;">
                <div>Chúng tôi khuyên bạn nên sử dụng thang điểm để giúp bạn đo mức độ đau</div>
                <div><em>We advise you to use a pain thermometer to help you measure the intensity of the pain:</em></div>
                <div style="margin-top:4px;">Cường độ đau có thể xác định bằng đường thẳng như ví dụ dưới đây</div>
                <div><em>Pain intensity can be defined with a line like the one in the example below:</em></div>
                <div style="margin-top:4px;">Một đầu thể hiện «mức đau cao nhất có thể», điểm đau càng lệch về đầu này cơn đau càng nhiều</div>
                <div><em>One extremity shows the «maximum imaginable pain», more the line is near to the end, your pain is worse.</em></div>
                <div style="margin-top:4px;">Một đầu khác thể hiện mức «không đau», nếu điểm đau càng lệch về đầu này cơn đau càng ít</div>
                <div><em>The other extremity shows that there is «no pain», if the line is near to the start, it means you do not feel any pain.</em></div>

                <div style="display:flex; justify-content:space-between; align-items:flex-end; margin-top:20px; padding: 0 10px;">
                    <div><strong>Không đau</strong><br><em>No pain</em></div>
                    <div style="flex-grow:1; height:1px; background:#000; margin: 0 15px 6px 15px; position:relative;">
                        {vas_indicator}
                    </div>
                    <div style="text-align:right;"><strong>Mức đau cao nhất có thể</strong><br><em>Maximum imaginable pain</em></div>
                </div>
            </div>

            <div style="margin-bottom:15px;">
                <div><strong>Bạn cảm thấy cơn đau hiện tại như thế nào?</strong></div>
                <div><em>How would you assess your pain now, at this moment?</em></div>
                <table class="form-table">
                    <tr>{render_vas_table(vas_v)}</tr>
                    <tr><td colspan="5" style="text-align:left; border-top:none;">Không đau/ <em>None</em></td><td></td><td colspan="5" style="text-align:right; border-top:none;">Đau nhiều nhất/ <em>Max</em></td></tr>
                </table>
            </div>

            <div style="margin-bottom:15px;">
                <div><strong>Cơn đau nhiều nhất trong 4 tuần qua như thế nào?</strong></div>
                <div><em>How strong was the strongest pain during the past 4 weeks?</em></div>
                <table class="form-table">
                    <tr>{render_vas_table(val('vas_strongest_4weeks', ''))}</tr>
                    <tr><td colspan="5" style="text-align:left; border-top:none;">Không đau/ <em>None</em></td><td></td><td colspan="5" style="text-align:right; border-top:none;">Đau nhiều nhất/ <em>Max</em></td></tr>
                </table>
            </div>

            <div style="margin-bottom:15px;">
                <div><strong>Trung bình các cơn đau trong 4 tuần qua như thế nào?</strong></div>
                <div><em>How strong was the pain during the past 4 weeks on average?</em></div>
                <table class="form-table">
                    <tr>{render_vas_table(val('vas_average_4weeks', ''))}</tr>
                    <tr><td colspan="5" style="text-align:left; border-top:none;">Không đau/ <em>None</em></td><td></td><td colspan="5" style="text-align:right; border-top:none;">Đau nhiều nhất/ <em>Max</em></td></tr>
                </table>
            </div>
            """

        # ================= TRANG 6 =================
        elif p == 6:
            questions_p6 = [
                ("Bạn có đau bỏng rát (đau nhức) tại vị trí đánh dấu không?", "Do you suffer from a burning sensation (e.g., stinging nettles) in the marked areas?"),
                ("Bạn có cảm giác râm ran ở vị trí đau không (như kiến bò hay tê điện)?", "Do you have a tingling or prickling sensation in the area of your pain (like crawling ants or electrical tingling)?"),
                ("Đau khi dùng miếng vải hay khăn chạm nhẹ vào vùng đau?", "Is light touching with a cloth or towel painful?"),
                ("Bạn có cơn đau đột ngột nào như điện giật ở khu vực đau không?", "Do you have sudden pain attacks in the area of your pain, like electric shocks?"),
                ("Khu vực bị đau cảm thấy nóng hay lạnh khi tắm?", "Is cold or heat (bath water) in this area occasionally painful?"),
                ("Bạn có bị tê bì tại vị trí đánh dấu không?", "Do you suffer from a sensation of numbness in the areas that you marked?"),
                ("Bạn có bị tức nhẹ tại vị trí đau không (khi ấn ngón tay, khi chạm vào điểm đau kích thích)", "Does slight pressure in this area, e.g., with a finger, trigger pain?")
            ]
            
            p6_counts = [0, 0, 0, 0, 0, 0]
            has_p6_data = False
            
            html += """<div style="font-size:12.5px;">"""
            for q_idx, (q_vi, q_en) in enumerate(questions_p6, 1):
                q_val_str = val(f"p6_q{q_idx}", "")
                selected_col = -1
                if q_val_str != "":
                    try:
                        selected_col = int(q_val_str)
                        if 0 <= selected_col <= 5:
                            p6_counts[selected_col] += 1
                            has_p6_data = True
                    except ValueError:
                        pass
                
                row_cells = []
                for col in range(6):
                    if col == selected_col:
                        row_cells.append('<td style="font-weight:bold; color:#1e3a8a; font-size:14px;">■</td>')
                    else:
                        row_cells.append('<td>□</td>')
                        
                html += f"""
                <div style="margin-bottom:10px;">
                    <div><strong>{q_vi}</strong></div>
                    <div><em>{q_en}</em></div>
                    <table class="form-table" style="margin-top:3px;">
                        <tr style="background:#fafafa;">
                            <th>Không bao giờ<br><em>Never</em></th>
                            <th>Không rõ<br><em>Hardly noticed</em></th>
                            <th>Ít khi<br><em>Slightly</em></th>
                            <th>Thường xuyên<br><em>Moderately</em></th>
                            <th>Nhiều<br><em>Strongly</em></th>
                            <th>Rất nhiều<br><em>Very strongly</em></th>
                        </tr>
                        <tr>
                            {"".join(row_cells)}
                        </tr>
                    </table>
                </div>
                """
            
            p6_total = sum(p6_counts[c] * c for c in range(6))
            score_p6_val = val("p6_score", str(p6_total) if has_p6_data else "")
            score_p6_display = f'<strong style="color:#1e3a8a; font-size:14px;">{score_p6_val}</strong>' if score_p6_val else '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;'
            
            mult_items = []
            for c in range(6):
                count_str = str(p6_counts[c]) if has_p6_data else ""
                prod_str = str(p6_counts[c] * c) if has_p6_data else ""
                mult_items.append(f'<span>{count_str} × {c} = {prod_str}</span>')
            
            html += f"""
                <div style="margin-top:15px; font-weight:bold;">
                    Bác sỹ điền/ <em>To be filled out by the phycian</em>
                </div>
                <div style="display:flex; justify-content:space-between; align-items:center; border:1px solid #000; padding:6px 12px; margin-top:4px;">
                    {"".join(mult_items)}
                    <span style="border-left:1px solid #000; padding-left:15px;"><strong>Điểm/Score:</strong> [ {score_p6_display} ]</span>
                </div>
            </div>
            """

        # ================= TRANG 7 =================
        elif p == 7:
            img_c1_tag = f'<img src="{img_pc1}">' if img_pc1 else '[ Sóng nhẹ ]'
            img_c2_tag = f'<img src="{img_pc2}">' if img_pc2 else '[ Sóng nhọn ]'
            img_c3_tag = f'<img src="{img_pc3}">' if img_pc3 else '[ Cột rời ]'
            img_c4_tag = f'<img src="{img_pc4}">' if img_pc4 else '[ Sóng dao động ]'
            
            body_map_tag = f'<img src="{img_body_map}" style="max-height:260px; object-fit:contain;">' if img_body_map else '<div style="font-weight:bold; color:#555;">[ Sơ đồ hình vẽ cơ thể người (Mặt trước / Mặt sau) ]</div>'

            p7_score = val("pain_scale_score", "")
            score_p7_display = f'<strong style="color:#1e3a8a; font-size:14px;">{p7_score}</strong>' if p7_score else '_________'
            
            html += f"""
            <div style="font-size:13px; font-weight:bold; margin-bottom:8px;">
                Chọn bức ảnh miêu tả chính xác nhất cảm giác đau của bạn:/ <em>Mark the picture that best describes the course of your pain</em>
            </div>
            
            <div class="pain-course-grid-4">
                <div class="pain-course-box">
                    <div class="pain-course-chk">{chk('course_1')} +0</div>
                    <div class="pain-course-img-wrap">{img_c1_tag}</div>
                    <div class="pain-course-desc">
                        <strong>Đau từng cơn nhẹ, trên nền đau liên tục</strong>
                        <em>Persistent pain with slight fluctuations</em>
                    </div>
                </div>
                <div class="pain-course-box">
                    <div class="pain-course-chk">{chk('course_2')} -1</div>
                    <div class="pain-course-img-wrap">{img_c2_tag}</div>
                    <div class="pain-course-desc">
                        <strong>Đau từng cơn rõ rệt, trên nền đau liên tục</strong>
                        <em>Persistent pain with pain attacks</em>
                    </div>
                </div>
                <div class="pain-course-box">
                    <div class="pain-course-chk">{chk('course_3')} +1</div>
                    <div class="pain-course-img-wrap">{img_c3_tag}</div>
                    <div class="pain-course-desc">
                        <strong>Đau từng cơn rõ rệt, trên nền không đau</strong>
                        <em>Pain attacks without pain between them</em>
                    </div>
                </div>
                <div class="pain-course-box">
                    <div class="pain-course-chk">{chk('course_4')} +1</div>
                    <div class="pain-course-img-wrap">{img_c4_tag}</div>
                    <div class="pain-course-desc">
                        <strong>Đau tăng giảm liên tục</strong>
                        <em>Pain attacks with pain between</em>
                    </div>
                </div>
            </div>

            <div style="margin-top:10px; text-align:center; font-size:12.5px;">
                <strong>Điểm/Score:</strong> {score_p7_display}
            </div>

            <div class="ruler-scale-container">
                <div class="ruler-categories-header">
                    <div class="ruler-cat-cell">Đau cảm thụ/ <em>Nociceptive</em></div>
                    <div class="ruler-cat-cell">Chưa xác định/ <em>Unclear</em></div>
                    <div class="ruler-cat-cell">Đau thần kinh/ <em>Neuropathic</em></div>
                </div>

                <div class="ruler-svg-wrap">
                    {generate_ruler_svg(p7_score)}
                </div>

                <div class="ruler-desc-footer">
                    <div class="ruler-desc-cell">
                        Không có yếu tố đau thần kinh (&lt; 15%) / <em>A neuropathic pain component is unlikely</em>
                    </div>
                    <div class="ruler-desc-cell" style="text-align:center;">
                        Kết quả không rõ ràng. Có thể có đau thần kinh / <em>Result is ambiguous, however a neuropathic pain component can be present</em>
                    </div>
                    <div class="ruler-desc-cell" style="text-align:right;">
                        Có yếu tố đau thần kinh (&gt; 90%) / <em>A neuropathic pain component is likely</em>
                    </div>
                </div>
            </div>

            <div class="medical-image-center" style="margin-top:8px;">
                {body_map_tag}
            </div>
            """

        # ================= TRANG 8 =================
        elif p == 8:
            html += f"""
            <div class="form-main-title">
                <h1>CÂU HỎI DN4/ <em>QUESTIONNAIRE DN4</em></h1>
                <div style="font-size:12px; font-weight:normal; margin-top:2px;">(Chọn 1 câu trả lời cho mỗi câu hỏi dưới đây/ <em>Choose one answer for each of these questions</em>)</div>
            </div>

            <div class="section-header-title">Thu thập thông tin người bệnh/ <em>Patient Interrogation</em>:</div>
            
            <div style="margin-top:8px;">
                <div><strong>Câu hỏi 1: Cơn đau hiện tại giống một hay nhiều tính chất nào dưới đây?</strong></div>
                <div><em>Question 1: Does the pain present one or more of these characteristics?</em></div>
                <div style="margin: 4px 0 0 15px;">
                    <div>{chk('dn4_burning')} Nóng rát/ <em>Burning</em></div>
                    <div>{chk('dn4_painful_cold')} Cảm giác đau lạnh/ <em>Painful cold feeling</em></div>
                    <div>{chk('dn4_electric_shocks')} Cảm giác điện giật/ <em>Electric shock</em></div>
                </div>
            </div>

            <div style="margin-top:14px;">
                <div><strong>Câu hỏi 2: Cơn đau cùng vị trí có liên quan đến những cảm giác dưới đây không?</strong></div>
                <div><em>Question 2: Is the pain in the same area related to one or of the following?</em></div>
                <div style="margin: 4px 0 0 15px;">
                    <div>{chk('dn4_pins_needles')} Đau như kim châm/ <em>Pins and needles</em></div>
                    <div>{chk('dn4_tingling')} Đau râm ran/ <em>Tingling</em></div>
                    <div>{chk('dn4_numbness')} Tê bì/ <em>Numbness</em></div>
                    <div>{chk('dn4_itching')} Ngứa/ <em>Itching</em></div>
                </div>
            </div>

            <div class="section-header-title" style="margin-top:16px;">Kiểm tra người bệnh: bác sĩ đánh giá/ <em>Examination of the patient: feel by the physician</em></div>

            <div style="margin-top:8px;">
                <div><strong>Câu hỏi 3: Đau nhiều tại vị trí được kiểm tra hay không?</strong></div>
                <div><em>Question 3: Is the pain located to an area where the exam is evident?</em></div>
                <div style="margin: 4px 0 0 15px;">
                    <div>{chk('dn4_hypoesthesia_touch')} Tact hypoesthesia/ Mất cảm giác khi tiếp xúc</div>
                    <div>{chk('dn4_hypoesthesia_prick')} Prick hypoesthesia/ Mất cảm giác khi chích kim</div>
                </div>
            </div>

            <div style="margin-top:14px;">
                <div><strong>Câu hỏi 4: Cơn đau có tăng lên khi?</strong></div>
                <div><em>Question 4: Does the pain increase by?</em></div>
                <div style="margin: 4px 0 0 15px;">
                    <div>{chk('dn4_brushing')} Cọ xát/ <em>The rubbing</em></div>
                </div>
            </div>

            <div style="margin-top:35px; font-size:14px; font-weight:bold; display:flex; justify-content:space-between; border-top:1px solid #000; padding-top:8px;">
                <span>Tổng điểm/ Patient Score:</span>
                <span><strong style="color:#1e3a8a;">{val('dn4_score')}</strong> / 10</span>
            </div>
            """

        # ================= TRANG 9 =================
        elif p == 9:
            html += f"""
            <div class="form-main-title">
                <h1 style="font-size:15px;">TIÊU CHUẨN CHẨN ĐOÁN HỘI CHỨNG ĐAU VÙNG PHỨC TẠP BUDAPEST</h1>
                <h2 style="font-size:12.5px;">BUDAPEST CRITERIA FOR COMPLEX REGIONAL PAIN SYNDROME DIAGNOSIS</h2>
            </div>

            <div style="font-size:12px; margin-bottom:12px;">
                Hội chứng đau vùng phức tạp là đau liên tục không bị ảnh hưởng bởi với các tác nhân kích thích. Người bệnh cần có ít nhất 1 triệu chứng ở 3 trong 4 mục dưới đây:<br>
                <em>CRPS is defined as continuing pain disproportionate to any inciting event. A patient must have at least 1 symptom in 3 of the 4 following categories:</em>
            </div>

            <div style="margin-bottom:12px;">
                <strong>1. Cảm giác - <em>Sensory</em>:</strong>
                <div style="margin-left:15px; margin-top:3px;">
                    <div>{chk('crps_allodynia')} Loạn cảm đau/ <em>Allodynia</em></div>
                    <div style="font-size:11.5px; color:#444;">(khi chạm nhẹ và/hoặc nhạy cảm với nhiệt độ và/hoặc áp lực cơ thể sâu và/hoặc vận động khớp)<br><em>(to light touch and/or temperature sensation and/or deep somatic pressure and/or joint movement)</em></div>
                    <div style="margin-top:4px;"><strong>Và/ hoặc - <em>and/ or</em></strong></div>
                    <div>{chk('crps_hyperalgesia')} Tăng cảm giác đau (châm kim)/ <em>Hyperalgesia (to pinprick)</em></div>
                </div>
            </div>

            <div style="margin-bottom:12px;">
                <strong>2. Vasomotor - <em>Vận mạch</em>:</strong>
                <div style="margin-left:15px; margin-top:3px;">
                    <div>{chk('crps_skin_temp_diff')} Nhiệt độ da khác nhau (hơn 1 độ C) và/hoặc thay đổi màu sắc da không đồng nhất<br><em>Differences in skin temperature (more than 1 degree Celsius.) and/or skin colour changes</em></div>
                    <div>{chk('crps_skin_colour_diff')} Khác biệt màu da ở các bên cơ thể khác nhau/ <em>Differences in skin colouration between different sides</em></div>
                    <div>{chk('crps_skin_colour_diff')} Thay đổi màu da/ <em>Skin colour changes</em></div>
                </div>
            </div>

            <div style="margin-bottom:12px;">
                <strong>3. Bài tiết mồ hôi/ Phù nề - <em>Sudomotor/ Oedema</em>:</strong>
                <div style="margin-left:15px; margin-top:3px;">
                    <div>{chk('crps_swelling_asymmetry')} Hai bên cơ thể sưng nề khác nhau/ <em>Changes of Asymmetry in swelling</em></div>
                    <div>{chk('crps_sweating_asymmetry')} Hai bên cơ thể toát mồ hôi khác nhau/ <em>Changes of Asymmetry in sweating</em></div>
                </div>
            </div>

            <div style="margin-bottom:15px;">
                <strong>4. Vận động/ Dinh dưỡng - <em>Motor/ Trophic</em>:</strong>
                <div style="margin-left:15px; margin-top:3px;">
                    <div>{chk('crps_decreased_movement')} Hạn chế vận động/ <em>Decreased range of movment</em></div>
                    <div>{chk('crps_motor_symptoms')} Triệu chứng vận động (rùng mình, yếu ớt, rối loạn trương lực,...)/ <em>Motor symptoms</em></div>
                    <div>{chk('crps_trophic_changes')} Thay đổi về tóc, da, móng tay chân (dinh dưỡng)/ <em>Changes in hair, skin, nails (Trophic)</em></div>
                </div>
            </div>

            <div style="margin-top:25px; font-weight:bold; font-size:13.5px; border-top:1px solid #000; padding-top:8px; display:flex; justify-content:space-between;">
                <span>Tiêu chuẩn Budapest/ Budapest criteria:</span>
                <span>{chk('budapest_yes')} CÓ/ YES &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; {chk('budapest_no')} KHÔNG/ NO</span>
            </div>
            """

        # ================= TRANG 10 & 11 (BECK) =================
        elif p in (10, 11):
            html += f"""
            <div class="form-main-title">
                <h1 style="font-size:15px;">THANG ĐÁNH GIÁ TRẦM CẢM BECK/ <em>ECHELLE DE BECK (BDI: BECK DEPRESSION INVENTORY)</em></h1>
                <div style="font-size:12px; font-weight:normal;">Chọn câu trả lời đúng nhất/ <em>Please select the best answer</em></div>
            </div>
            <div style="font-size:12px;">
            """
            
            def render_beck_group(letter: str, opt0: str, opt1: str, opt2: str, opt3: str) -> str:
                curr_sel = str(val(f"beck_group_{letter.lower()}", val(f"beck_{letter.lower()}", "")))
                m0 = "■" if curr_sel == "0" else "□"
                m1 = "■" if curr_sel == "1" else "□"
                m2 = "■" if curr_sel == "2" else "□"
                m3 = "■" if curr_sel == "3" else "□"
                return f"""
                <div style="margin-bottom:8px;">
                    <strong>{letter}</strong><br>
                    0 {m0} {opt0}<br>
                    1 {m1} {opt1}<br>
                    2 {m2} {opt2}<br>
                    3 {m3} {opt3}
                </div>
                """

            if p == 10:
                html += render_beck_group("A", "Tôi không cảm thấy buồn/ <em>I don’t feel sad</em>", "Tôi cảm thấy buồn/ <em>I feel sad</em>", "Tôi luôn cảm thấy buồn và không thể loại bỏ nó/ <em>I always feel sad and I can’t sort it out</em>", "Tôi rất buồn và không vui, tôi không thể chịu đựng được nó/ <em>I am so sad and unhappy and I can’t bear it</em>")
                html += render_beck_group("B", "Tôi không thấy bi quan về tương lai/ <em>I don’t feel pessimistic about the future</em>", "Tôi có cảm giác không tốt về tương lai/ <em>I have a bad feeling about the future</em>", "Tôi không có hy vọng gì về tương lai/ <em>I don’t have any hope about my future</em>", "Tôi không có hy vọng gì về tương lai và tình trạng này sẽ không khá hơn")
                html += render_beck_group("C", "Tôi không có cảm giác thất bại trong cuộc sống của mình/ <em>I have no sense of failure in my life</em>", "Tôi có cảm giác cuộc sống của mình có nhiều thứ hơn những người khác", "Khi tôi nhìn lại quá khứ, tất cả những gì tôi thấy là sự thất bại", "Tôi cảm thấy rằng mình đã thất bại trong chính cuộc sống của mình")
                html += render_beck_group("D", "Tôi không cảm thấy thỏa mãn chút nào/ <em>I don’t feel particularly satisfied</em>", "Tôi không biết làm thế nào để thích nghi với hoàn cảnh", "Tôi không thấy thỏa mãn với bất cứ điều gì", "Tôi thấy không vui với tất cả mọi thứ")
                html += render_beck_group("E", "Tôi không cảm thấy tội lỗi/ <em>I don’t feel guilty</em>", "Tôi cảm thấy rất tệ ở mọi lúc", "Tôi cảm thấy tội lỗi/ <em>I feel guilty</em>", "Tôi thấy rất tệ và tôi nghĩ rằng tôi không xứng đáng")
                html += render_beck_group("F", "Tôi không thất vọng về bản thân mình/ <em>I am not disappointed with myself</em>", "Tôi thất vọng về bản thân mình", "Tôi cảm thấy ghê tởm bản thân mình", "Tôi ghét bản thân mình/ <em>I hate myself</em>")
                html += render_beck_group("G", "Tôi không nghĩ rằng sẽ làm tổn thương bản thân/ <em>I don’t think to hurt myself</em>", "Tôi nghĩ rằng cái chết sẽ giải thoát cho tôi", "Tôi có những kế hoạch tỉ mỉ để tự tử", "Nếu có thể, tôi sẽ tự tử/ <em>If I can, I will kill myself</em>")
            else:
                html += render_beck_group("H", "Tôi vẫn thích những người khác/ <em>I am still interested in other people</em>", "Hiện nay tôi ít hứng thú với những người khác", "Tôi mất hết cảm giác với những người khác và tôi không cảm thấy gì về họ cả", "Tôi mất hết cảm giác với những người khác và tôi không quan tâm về nó")
                html += render_beck_group("I", "Tôi vẫn có thể đưa ra quyết định/ <em>I am still capable to take decisions</em>", "Tôi đang cố tránh đưa ra quyết định", "Thật khó để đưa ra quyết định", "Tôi không thể đưa ra quyết định")
                html += render_beck_group("J", "Tôi không cảm thấy mình xấu xí/ <em>I don’t have the feeling that I look ugly</em>", "Tôi sợ già/ <em>I am afraid to look old</em>", "Tôi cảm thấy có gì đó về ngoại hình khiến tôi trở nên thật xấu xí", "Tôi cảm thấy mình trông thật tệ")
                html += render_beck_group("K", "Tôi làm việc dễ dàng như trước/ <em>I work as easy as before</em>", "Tôi cần một chút nỗ lực", "Tôi cần rất nhiều nỗ lực mà không làm được gì", "Tôi không thể làm gì kể cả việc nhỏ nhất")
                html += render_beck_group("L", "Tôi không mệt mỏi như mọi khi/ <em>I am not so tired like usual</em>", "Tôi thấy mệt mỏi rất dễ dàng", "Không làm gì cũng khiến tôi mệt mỏi", "Tôi không thể làm bất cứ công việc gì")
                html += render_beck_group("M", "Tôi ăn ngon miệng/ <em>I have a good appetite</em>", "Tôi không thấy ngon miệng như mọi khi", "Bữa ăn của tôi tệ hơn trước rất nhiều", "Tôi không cảm thấy ngon miệng chút nào")
                
                b_score = val('beck_score', '')
                b_level = val('beck_level', '')
                if not b_score:
                    # Tự động tính điểm nếu chưa có sẵn
                    total_calc = 0
                    has_val = False
                    for l in ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm']:
                        grp_v = val(f"beck_group_{l}", val(f"beck_{l}", ""))
                        if grp_v != "":
                            try:
                                total_calc += int(grp_v)
                                has_val = True
                            except ValueError:
                                pass
                    if has_val:
                        b_score = str(total_calc)
                        if total_calc <= 3:
                            b_level = "Không có biểu hiện trầm cảm hoặc ở mức tối thiểu"
                        elif total_calc <= 7:
                            b_level = "Trầm cảm mức độ nhẹ"
                        elif total_calc <= 15:
                            b_level = "Trầm cảm mức độ vừa"
                        else:
                            b_level = "Trầm cảm mức độ nặng"
                    else:
                        b_score = "0"
                        b_level = "Không có biểu hiện trầm cảm hoặc ở mức tối thiểu"

                html += f"""
                <div style="margin-top:15px; border-top:1px solid #000; padding-top:8px; text-align:right;">
                    <strong>KẾT QUẢ/ RESULTS:</strong> Điểm: <strong style="color:#1e3a8a;">{b_score}</strong> ({b_level})<br>
                    <span style="font-size:11px; color:#555;">0 đến 3: không có trầm cảm | 4 đến 7: trầm cảm nhẹ | 8 đến 15: trầm cảm vừa | ≥16: trầm cảm nặng</span>
                </div>
                """
            html += "</div>"

        # ================= TRANG 12 (SƠ ĐỒ DERMATOME BÁC SĨ KHÁM) =================
        elif p == 12:
            dermatome_tag = f'<img src="{img_dermatome}" style="max-height:580px; width:auto; object-fit:contain;">' if img_dermatome else '<div style="font-weight:bold; font-size:14px; margin-bottom:10px;">[ SƠ ĐỒ DERMATOME CẢM GIÁC TOÀN THÂN - MẶT TRƯỚC VÀ SAU ]</div>'
            html += f"""
            <div class="form-main-title">
                <h1>Phần bác sỹ điền</h1>
                <h2>Part to be field by the physician</h2>
            </div>
            <div class="flex-row-dots" style="margin-bottom:10px;">
                {dot_row("Bác sỹ điều trị", "Physician", "physician_name", 45)}
                {dot_row("Ngày", "Date", "date_of_first_visit", 25)}
                {dot_row("Giờ", "Time", "exam_time_p12", 25)}
            </div>
            <div class="medical-image-center" style="min-height:500px;">
                {dermatome_tag}
            </div>
            """

        # ================= TRANG 13 (SƠ ĐỒ TOÀN THÂN TƯ THẾ NGHIÊNG) =================
        elif p == 13:
            lateral_tag = f'<img src="{img_lateral}" style="max-height:620px; width:auto; object-fit:contain;">' if img_lateral else '<div style="font-weight:bold; font-size:14px; margin-bottom:10px;">[ SƠ ĐỒ CẢM GIÁC TOÀN THÂN TƯ THẾ NGHIÊNG T/P ]</div>'
            html += f"""
            <div class="form-main-title">
                <h1>Sơ đồ cảm giác toàn thân (Tư thế nghiêng)</h1>
                <h2>Full Body Sensory Profile (Lateral View)</h2>
            </div>
            <div class="medical-image-center" style="min-height:550px;">
                {lateral_tag}
            </div>
            """

        # ================= TRANG 14 (SƠ ĐỒ CẢM GIÁC CỤC BỘ) =================
        elif p == 14:
            focal_tag = f'<img src="{img_focal}" style="max-height:620px; width:auto; object-fit:contain;">' if img_focal else '<div style="font-weight:bold; font-size:14px; margin-bottom:10px;">[ SƠ ĐỒ KHÁM CẢM GIÁC: MẶT, BÀN TAY, TẦNG SINH MÔN ]</div>'
            html += f"""
            <div class="form-main-title">
                <h1>Sơ đồ khám cảm giác cục bộ</h1>
                <h2>Focal Sensory Examination Maps (Face, Hands, Perineal)</h2>
            </div>
            <div class="medical-image-center" style="min-height:550px;">
                {focal_tag}
            </div>
            """

        # ================= TRANG 15 =================
        elif p == 15:
            treatment_rows = "".join(f'''<tr>
                <td style="height:28px; padding:3px 6px; font-weight:500;"><span class="filled-val">{val(f"treatment_name_{i}")}</span></td>
                <td style="padding:3px 6px; text-align:center;"><span class="filled-val">{val(f"treatment_date_{i}")}</span></td>
                <td style="padding:3px 6px; text-align:center;"><span class="filled-val">{val(f"treatment_duration_{i}")}</span></td>
                <td style="padding:3px 6px;"><span class="filled-val">{val(f"treatment_tolerability_{i}")}</span></td>
                <td style="padding:3px 6px;"><span class="filled-val">{val(f"treatment_effect_{i}")}</span></td>
            </tr>''' for i in range(1, 9))

            html += f"""
            <div class="section-header-title" style="margin-top:0;">Observation/ <em>Thông tin quan sát</em> :/</div>
            <div class="multi-dot-lines">
                <div class="dot-empty-line"><span class="filled-val">{val('clinical_synthesis')}</span></div>
                <div class="dot-empty-line">&nbsp;</div>
                <div class="dot-empty-line">&nbsp;</div>
                <div class="dot-empty-line">&nbsp;</div>
            </div>

            <table class="form-table" style="margin-top:30px;">
                <tr style="background:#f3f4f6;">
                    <th style="width:25%;">Điều trị<br><em>Treatments</em></th>
                    <th style="width:15%;">Ngày<br><em>Date</em></th>
                    <th style="width:15%;">Thời gian<br><em>Duration</em></th>
                    <th style="width:25%;">Khả năng thích ứng của NB<br><em>Tolerability</em></th>
                    <th style="width:20%;">Tác dụng<br><em>Effect</em></th>
                </tr>
                {treatment_rows}
            </table>
            """

        # ================= TRANG 16 =================
        elif p == 16:
            html += f"""
            <div class="section-header-title" style="margin-top:0;">TỔNG HỢP KẾT QUẢ/ <em>SYNTHESIS</em>:</div>
            
            <div style="margin-top:10px;"><strong>Chẩn đoán mức độ tổn thương dựa trên đo lường/ <em>Topographic diagnostic of the lesion level:</em></strong></div>
            <div class="dot-empty-line"><span class="filled-val">{val('main_syndrome')}</span></div>
            <div class="dot-empty-line">&nbsp;</div>

            <div style="margin-top:15px;"><strong>Chẩn đoán căn nguyên/ <em>Diagnostic Etiology:</em></strong></div>
            <div class="dot-empty-line"><span class="filled-val">{val('diagnostic_etiology', val('etiology_diag'))}</span></div>
            <div class="dot-empty-line">&nbsp;</div>

            <div style="margin-top:15px;"><strong>Đau khó chịu nhất hoặc vị trí đau xác định là/ <em>The most annoying pain or target pain:</em></strong></div>
            <div class="dot-empty-line"><span class="filled-val">{val('primary_location')}</span></div>
            <div class="dot-empty-line">&nbsp;</div>

            <div class="section-header-title" style="margin-top:20px;">Yếu tố căn nguyên/ <em>Etiological factor:</em></div>
            {dot_row("Yếu tố căn nguyên", "Etiological factor", "etiological_factors")}
            {dot_row("Nhiễm trùng", "Infectious", "etio_infectious")}
            {dot_row("Chấn thương", "Traumatic", "etio_traumatic")}
            {dot_row("Mạch máu", "Vascular", "etio_vascular")}
            {dot_row("Chuyển hóa", "Metabolic", "etio_metabolic")}
            {dot_row("Viêm nhiễm", "Inflammatory", "etio_inflammatory")}
            {dot_row("Nhiễm độc", "Toxic", "etio_toxic")}
            {dot_row("Khác", "Other", "etio_other")}
            """

        # ================= TRANG 17 =================
        elif p == 17:
            html += f"""
            <div class="section-header-title" style="margin-top:0;">ĐIỀU TRỊ CÓ XÂM LẤN/ <em>INVASIVE TREATMENT</em></div>
            <div style="font-style:italic; margin-bottom:10px;">Nếu thủ thuật có xâm lấn được đề xuất/ <em>If an invasive procedure is proposed</em></div>
            
            {dot_row("Loại thủ thuật", "Type of procedure", "procedure_type")}
            {dot_row("Mức độ", "Level", "procedure_level")}
            {dot_row("Loại block", "Type of block", "block_type")}
            {dot_row("Side", "", "procedure_side")}
            {dot_row("Mã ICD 10", "", "icd10_code")}
            {dot_row("Mã CPT", "", "cpt_code")}
            
            <div class="flex-row-dots">
                {dot_row("Ngày", "Date", "procedure_date", 50)}
                {dot_row("Giờ", "Time", "procedure_time", 48)}
            </div>

            <div style="margin-top:15px;">
                <div>{chk('oral_benefits_risks')} <strong>Thông tin về lợi ích và nguy cơ đã được giải thích cho người bệnh</strong><br><em>Oral Information Benefits risks</em></div>
                <div style="margin-top:6px;">{chk('admission_instructions')} <strong>Hướng dẫn người bệnh về thủ tục nhập viện</strong><br><em>Patient instructions for the admission</em></div>
                <div style="margin-top:6px;">{chk('price_information')} <strong>Hướng dẫn người bệnh về giá Information concerning price</strong><br><em>Information concerning price</em></div>
                <div style="margin-top:6px;">{chk('written_information')} <strong>Thông tin đã được ghi chép</strong><br><em>Written information</em></div>
            </div>

            <div style="text-align:center; font-weight:bold; margin-top:30px; margin-bottom:15px;">
                PHIẾU CAM KẾT ĐƯỢC KÝ VÀO NGÀY LÀM THỦ THUẬT<br>
                <em>CONSENT WILL BE SIGN THE DAY OF THE PROCEDURE</em>
            </div>

            <div style="margin-top:15px;"><strong>Báo cáo thủ thuật/ <em>Procedure Report:</em></strong></div>
            <div class="multi-dot-lines">
                <div class="dot-empty-line"><span class="filled-val">{val('procedure_report')}</span></div>
                <div class="dot-empty-line">&nbsp;</div>
                <div class="dot-empty-line">&nbsp;</div>
            </div>
            """

        # ================= TRANG 18 =================
        elif p == 18:
            html += f"""
            <div class="section-header-title" style="margin-top:0;">CHẨN ĐOÁN ĐỊNH HƯỚNG/ <em>DIAGNOSTIC ORIENTATION:</em></div>
            <div style="margin-bottom:8px;">
                <div><strong>- Đau TK ngoại biên/ <em>Peripheral neuropathic pain:</em></strong></div>
                <div style="margin-left:15px; margin-top:3px;">
                    <span class="chk-box">{chk('neuro_superficial_skin')} TK dưới da/ <em>Superficial shoot skin</em></span>
                    <span class="chk-box">{chk('neuro_troncular')} Trục TK/ <em>Troncular</em></span>
                    <span class="chk-box">{chk('neuro_radicular')} Rễ TK/ <em>Radicular</em></span>
                </div>
            </div>
            <div style="margin-bottom:14px;">
                <div><strong>- Đau TK trung ương/ <em>Central Neuropathic pain:</em></strong></div>
                <div style="margin-left:15px; margin-top:3px;">
                    <span class="chk-box">{chk('neuro_medullar')} Tủy sống/ <em>Medullar</em></span>
                    <span class="chk-box">{chk('neuro_supra_medullar')} Cạnh tủy sống/ <em>Supra-medullar</em></span>
                </div>
            </div>

            <div class="section-header-title">TỔNG HỢP/ <em>SYNTHESIS:</em></div>
            <div><strong>Đánh giá yêu cầu của người bệnh/ <em>Evaluation of the patient request</em></strong></div>
            
            <div style="margin-top:8px;">- Ưu tiên của người bệnh là gì? <em>What is the patient priority?</em></div>
            <div class="dot-empty-line"><span class="filled-val">{val('diag_patient_priority')}</span></div>

            <div style="margin-top:8px;">- Mức độ cải thiện chung mà người bệnh có thể chấp nhận? Tỷ lệ cải thiện<br><em>What level of overall improvement is he ready to accept? Percentage of amelioration:</em></div>
            <div class="dot-empty-line"><span class="filled-val">{val('diag_amelioration_rate')}</span></div>

            <div style="margin-top:8px;">- Thái độ của NB đối với các phương pháp điều trị đặc biệt? (Thuốc chống trầm cảm hoặc suy nhược):<br><em>What is his attitude regarding a specific treatment? (Antiepileptic or antidepressant):</em></div>
            <div class="dot-empty-line"><span class="filled-val">{val('diag_specific_attitude')}</span></div>

            <div style="margin-top:12px;"><strong>Đề xuất kế hoạch/ <em>Strategy proposed:</em></strong></div>
            <div class="dot-empty-line"><span class="filled-val">{val('diag_strategy', val('treatment_plan'))}</span></div>
            <div class="dot-empty-line">&nbsp;</div>

            {dot_row("Lợi ích", "Benefits", "diag_benefits")}
            {dot_row("Tỷ lệ thành công", "Success rate", "diag_success_rate", 100)}
            {dot_row("Nguy cơ", "Risks", "diag_risks")}

            <div style="margin-top:15px; font-weight:bold; display:flex; justify-content:space-between;">
                <span>Người bệnh đồng ý/ <em>Patient acceptance:</em></span>
                <span>{chk('patient_acceptance_yes')} Có/ <em>Yes</em> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; {chk('patient_acceptance_no')} Không/ <em>No</em></span>
            </div>

            <div class="flex-row-dots" style="margin-top:15px;">
                {dot_row("Ngày ký", "Date", "doctor_signature_date", 48)}
                {dot_row("Bác sỹ điều trị ký tên", "Doctor signature", "doctor_sign_name", 48)}
            </div>
            """


        # ================= TRANG 19 =================
        elif p == 19:
            html += f"""
            <div class="section-header-title" style="margin-top:0; margin-bottom:15px;">THEO DÕI/ <em>FOLLOW UP</em></div>
            """
            for i in range(1, 7):
                html += f"""
                <div style="margin-bottom:12px; border-bottom: 1px dashed #ccc; padding-bottom:6px;">
                    {dot_row("Ngày", "Date", f"followup_{i}_date")}
                    {dot_row("Bác sỹ điều trị", "Physician", f"followup_{i}_physician")}
                    {dot_row("Bước tiếp theo", "Next step", f"followup_{i}_next_step")}
                    {dot_row("Lần khám tiếp theo", "Next appointment", f"followup_{i}_next_app")}
                </div>
                """

        # Footer của mỗi trang
        html += f"""
        </div>
        <!-- Page Footer -->
        <div class="page-footer-block">
            <div class="footer-line">
                <span>VM - BS - V1 - 012</span>
                <span>Trang {dp} / Page {total_pages}</span>
            </div>
            <div class="page-num-center">{dp}</div>
        </div>
        </div>
        """

    html += """
        </div>
        </div>
    </div>

    <script>
        function showPage(num) {
            if (num === 'all') {
                document.querySelectorAll('.a4-sheet').forEach(el => el.style.display = 'flex');
            } else {
                document.querySelectorAll('.a4-sheet').forEach(el => el.style.display = 'none');
                const target = document.getElementById('sheet_page_' + num);
                if (target) target.style.display = 'flex';
            }
            const zoomEl = document.getElementById('zoomSelector');
            applyZoom(zoomEl ? zoomEl.value : 'fit');
        }

        function applyZoom(scaleVal) {
            const stage = document.getElementById('zoomStage');
            const container = document.getElementById('previewContainer');
            if (!stage || !container) return;

            container.style.transform = 'none';
            const sheetW = container.offsetWidth || 794;
            const availW = Math.max(document.documentElement.clientWidth - 28, 280);
            const ratio = scaleVal === 'fit'
                ? Math.min(availW / sheetW, 1.0)
                : (parseFloat(scaleVal) || 1.0);

            container.style.transform = 'scale(' + ratio + ')';
            stage.style.width = Math.round(sheetW * ratio) + 'px';
            stage.style.height = Math.round(container.scrollHeight * ratio) + 'px';
        }

        function toggleInkMode(btn) {
            const body = document.body;
            body.classList.toggle('real-print-mode');
            const isReal = body.classList.contains('real-print-mode');
            const label = document.getElementById('inkModeTxt');
            label.innerText = isReal ? 'Mực đen' : 'Mực xanh';
        }

        document.addEventListener('DOMContentLoaded', () => applyZoom('fit'));
        window.addEventListener('load', () => applyZoom(document.getElementById('zoomSelector')?.value || 'fit'));
        if (typeof ResizeObserver !== 'undefined') {
            new ResizeObserver(() => {
                const z = document.getElementById('zoomSelector')?.value || 'fit';
                if (z === 'fit') applyZoom('fit');
            }).observe(document.documentElement);
        } else {
            window.addEventListener('resize', () => {
                const z = document.getElementById('zoomSelector')?.value || 'fit';
                if (z === 'fit') applyZoom('fit');
            });
        }
    </script>
</body>
</html>
"""
    return html


class FormPreviewService:
    """Service render Form Preview A4 chuẩn 19 trang Vinmec cho Doctor Portal."""
    def __init__(self):
        self.schema_path = BASE_DIR / "form-template" / "schema_pain_record.json"

    def get_schema(self) -> dict:
        if not self.schema_path.exists():
            return {"meta": {}, "pages": []}
        with open(self.schema_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def render_html(self, filled_data: dict | None = None, selected_page: int | None = None) -> str:
        schema = self.get_schema()
        return render_schema_to_html(schema=schema, filled_data=filled_data, selected_page=selected_page)
