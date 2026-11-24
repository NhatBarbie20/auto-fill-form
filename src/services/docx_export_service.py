import json
import re
import uuid
from pathlib import Path
from typing import Dict, Any, Optional

try:
    from docx import Document
    from docx.shared import Pt, Inches, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
    from docx.oxml import OxmlElement, parse_xml
    from docx.oxml.ns import qn, nsdecls
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False


def _set_cell_background(cell, fill_hex: str):
    """Đặt màu nền cho cell trong bảng."""
    if not DOCX_AVAILABLE:
        return
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def _set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    """Cài đặt padding cho cell."""
    if not DOCX_AVAILABLE:
        return
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)


class DocxExportService:
    def __init__(self, output_dir: str = "outputs/docx"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export_medical_record(self, patient_id: str, doctor: str, filled_form: Dict[str, Any]) -> str:
        """Tạo file Word (.docx) chuẩn hồ sơ bệnh án Vinmec."""
        if not DOCX_AVAILABLE:
            raise RuntimeError("Thư viện python-docx chưa được cài đặt. Vui lòng chạy: pip install python-docx")

        filename = f"benh_an_{patient_id.replace('-', '_')}_{uuid.uuid4().hex[:6]}.docx"
        filepath = self.output_dir / filename

        doc = Document()

        # Lề trang A4 chuẩn y khoa
        for section in doc.sections:
            section.top_margin = Inches(0.7)
            section.bottom_margin = Inches(0.7)
            section.left_margin = Inches(0.8)
            section.right_margin = Inches(0.8)

        # 1. HEADER BỆNH VIỆN
        p_header = doc.add_paragraph()
        r_clinic = p_header.add_run("BỆNH VIỆN ĐA KHOA QUỐC TẾ VINMEC\n")
        r_clinic.bold = True
        r_clinic.font.name = 'Arial'
        r_clinic.font.size = Pt(11)
        r_clinic.font.color.rgb = RGBColor(30, 58, 138)

        r_sub = p_header.add_run("TRUNG TÂM QUẢN LÝ VÀ ĐIỀU TRỊ ĐAU CHUYÊN SÂU\nĐịa chỉ: 458 Minh Khai, Hai Bà Trưng, Hà Nội | Hotline: 1900 232389\n")
        r_sub.font.name = 'Arial'
        r_sub.font.size = Pt(8.5)
        r_sub.font.color.rgb = RGBColor(100, 116, 139)
        p_header.paragraph_format.space_after = Pt(10)

        # 2. TIÊU ĐỀ BIÊN BẢN
        p_title = doc.add_paragraph()
        p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_title = p_title.add_run("PHIẾU KẾT QUẢ KHÁM BỆNH & BỆNH ÁN ĐAU LÂM SÀNG")
        r_title.bold = True
        r_title.font.name = 'Arial'
        r_title.font.size = Pt(14)
        r_title.font.color.rgb = RGBColor(30, 58, 138)
        p_title.paragraph_format.space_after = Pt(14)

        # 3. BẢNG DỮ LIỆU CHÍNH
        table = doc.add_table(rows=0, cols=2)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False

        # Helper getter supporting both with and without inp_ prefix
        def get_v(*keys, default="--"):
            for k in keys:
                if k in filled_form and filled_form[k] not in [None, ""]:
                    return filled_form[k]
                k_inp = f"inp_{k}"
                if k_inp in filled_form and filled_form[k_inp] not in [None, ""]:
                    return filled_form[k_inp]
            return default

        sections = [
            ("I. THÔNG TIN HÀNH CHÍNH BỆNH NHÂN", [
                ("Họ và tên", get_v("patient_name", default="Lê Văn A")),
                ("Mã bệnh nhân (PID)", get_v("pid", default=patient_id)),
                ("Tuổi / Giới tính", f"{get_v('age', default='48')} tuổi • {get_v('gender', default='Nam')}"),
                ("Số điện thoại", get_v("mobile_phone", "phone", default="0912.345.678")),
                ("Nghề nghiệp", get_v("job", default="Kỹ sư")),
                ("Địa chỉ", get_v("address", default="Hà Nội")),
                ("Tiền sử dị ứng", get_v("allergies", default="Không có"))
            ]),
            ("II. CHỈ SỐ SINH HIỆU & THỂ TRẠNG", [
                ("Huyết áp (BP)", get_v("blood_pressure", "bp", default="120/80 mmHg")),
                ("Mạch / Nhịp tim (HR)", str(get_v("heart_rate", "hr", default="75")) + " bpm"),
                ("Thân nhiệt", str(get_v("temperature", "temp", default="36.8")) + " °C"),
                ("Nồng độ SpO2", str(get_v("spo2", default="98")) + " %")
            ]),
            ("III. ĐẶC TÍNH CƠN ĐAU & THANG ĐO LƯỢNG GIÁ", [
                ("Lý do khám / Hội chứng chính", get_v("main_syndrome", "exam_reason", default="Đau nửa đầu và giật nhói má phải")),
                ("Thang điểm đau VAS (0-10)", str(get_v("vas_now", default="8")) + " / 10 điểm"),
                ("Thang đau thần kinh DN4", get_v("dn4_summary", default="Đạt tiêu chuẩn đau thần kinh")),
                ("Tiêu chuẩn Budapest CRPS", get_v("crps_summary", default="Theo dõi đáp ứng điều trị"))
            ]),
            ("IV. KẾT QUẢ CHẨN ĐOÁN & PHÁC ĐỒ ĐIỀU TRỊ", [
                ("Chẩn đoán xác định", get_v("preliminary_diagnosis", "observation_content", default="Đau dây thần kinh sinh ba (Trigeminal Neuralgia)")),
                ("Thuốc & Chỉ định", get_v("medications_and_dosage", "treatment_1", default="Carbamazepine 200mg uống 1 viên x 2 lần/ngày sau ăn, Vitamin 3B")),
                ("Lời dặn của bác sĩ", get_v("doctor_advice", "observation_content", default="Tránh rửa mặt bằng nước quá lạnh, tái khám sau 7 ngày."))
            ])
        ]

        for sec_title, items in sections:
            row_sec = table.add_row()
            cell_sec = row_sec.cells[0]
            cell_sec.merge(row_sec.cells[1])
            _set_cell_background(cell_sec, "1E3A8A")
            _set_cell_margins(cell_sec, top=80, bottom=80, left=120, right=120)
            
            p_sec = cell_sec.paragraphs[0]
            r_sec = p_sec.add_run(sec_title)
            r_sec.bold = True
            r_sec.font.name = 'Arial'
            r_sec.font.size = Pt(10)
            r_sec.font.color.rgb = RGBColor(255, 255, 255)

            for label, val in items:
                row_field = table.add_row()
                cell_k, cell_v = row_field.cells[0], row_field.cells[1]
                cell_k.width = Inches(2.2)
                cell_v.width = Inches(4.5)

                _set_cell_background(cell_k, "F8FAFC")
                _set_cell_background(cell_v, "FFFFFF")
                _set_cell_margins(cell_k, top=60, bottom=60, left=100, right=100)
                _set_cell_margins(cell_v, top=60, bottom=60, left=100, right=100)

                pK = cell_k.paragraphs[0]
                rK = pK.add_run(label)
                rK.bold = True
                rK.font.name = 'Arial'
                rK.font.size = Pt(9.5)
                rK.font.color.rgb = RGBColor(51, 65, 85)

                pV = cell_v.paragraphs[0]
                rV = pV.add_run(str(val))
                rV.font.name = 'Arial'
                rV.font.size = Pt(9.5)
                rV.font.color.rgb = RGBColor(15, 23, 42)

        # 4. CHỮ KÝ BÁC SĨ
        p_sig = doc.add_paragraph()
        p_sig.paragraph_format.space_before = Pt(24)
        p_sig.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r_doc_title = p_sig.add_run("BÁC SĨ ĐIỀU TRỊ\n\n\n\n")
        r_doc_title.bold = True
        r_doc_title.font.name = 'Arial'
        r_doc_title.font.size = Pt(10)
        
        r_doc_name = p_sig.add_run(f"{doctor.upper()}\n")
        r_doc_name.bold = True
        r_doc_name.font.name = 'Arial'
        r_doc_name.font.size = Pt(10.5)
        r_doc_name.font.color.rgb = RGBColor(30, 58, 138)

        doc.save(str(filepath))
        return str(filepath)

    def export_meeting_summary(self, summary_data: Dict[str, Any], turns: Optional[list] = None) -> str:
        """Tạo file Word (.docx) Bản Tóm Tắt Cuộc Họp."""
        if not DOCX_AVAILABLE:
            raise RuntimeError("Thư viện python-docx chưa được cài đặt.")

        filename = f"tom_tat_cuoc_hop_{uuid.uuid4().hex[:6]}.docx"
        filepath = self.output_dir / filename

        doc = Document()
        for section in doc.sections:
            section.top_margin = Inches(0.7)
            section.bottom_margin = Inches(0.7)
            section.left_margin = Inches(0.8)
            section.right_margin = Inches(0.8)

        title = summary_data.get("title") or "BẢN TÓM TẮT CUỘC HỌP"
        p_title = doc.add_paragraph()
        p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_title = p_title.add_run(title.upper())
        r_title.bold = True
        r_title.font.name = "Arial"
        r_title.font.size = Pt(14)
        r_title.font.color.rgb = RGBColor(0, 74, 198)
        p_title.paragraph_format.space_after = Pt(12)

        def add_sec(heading: str, lines: list[str]):
            if not lines:
                return
            p_h = doc.add_paragraph()
            r_h = p_h.add_run(heading)
            r_h.bold = True
            r_h.font.name = "Arial"
            r_h.font.size = Pt(11)
            r_h.font.color.rgb = RGBColor(0, 74, 198)
            p_h.paragraph_format.space_before = Pt(8)
            p_h.paragraph_format.space_after = Pt(4)

            for line in lines:
                p_item = doc.add_paragraph()
                r_item = p_item.add_run(f"• {line}")
                r_item.font.name = "Arial"
                r_item.font.size = Pt(10)
                r_item.font.color.rgb = RGBColor(15, 23, 42)
                p_item.paragraph_format.space_after = Pt(3)

        overview = summary_data.get("overview") or ""
        if overview:
            add_sec("1. TỔNG QUAN", [overview])

        key_points = summary_data.get("key_points") or []
        if key_points:
            kp_lines = [kp.get("text", str(kp)) if isinstance(kp, dict) else str(kp) for kp in key_points]
            add_sec("2. NỘI DUNG CHÍNH", kp_lines)

        decisions = summary_data.get("decisions") or []
        if decisions:
            add_sec("3. KẾT LUẬN / QUYẾT ĐỊNH", [str(d) for d in decisions])

        action_items = summary_data.get("action_items") or []
        if action_items:
            ai_lines = []
            for item in action_items:
                if isinstance(item, dict):
                    owner = item.get("owner") or "Thành viên"
                    task = item.get("task") or ""
                    due = item.get("due") or ""
                    ai_lines.append(f"[{owner}] {task}" + (f" ({due})" if due else ""))
                else:
                    ai_lines.append(str(item))
            add_sec("4. CÔNG VIỆC CẦN LÀM", ai_lines)

        if turns:
            t_lines = [
                f"[{t.get('start', 0)}s - {t.get('end', 0)}s] {t.get('speaker_id', 'Speaker 1')}: {t.get('text', '')}"
                for t in turns if t.get("text")
            ]
            add_sec("5. NỘI DUNG HỘI THOẠI", t_lines)

        doc.save(str(filepath))
        return str(filepath)
