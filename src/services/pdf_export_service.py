"""
Direct PDF Generator sử dụng PyMuPDF (fitz)
Tạo trực tiếp file .PDF chất lượng cao từ schema_pain_record.json cho Doctor Portal
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False


class PdfExportService:
    def __init__(self, output_dir: str = "outputs/pdf"):
        self.base_dir = Path(__file__).resolve().parent.parent.parent
        self.output_dir = self.base_dir / output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.schema_path = self.base_dir / "src" / "form-template" / "schema_pain_record.json"

    def get_schema(self) -> Dict[str, Any]:
        if not self.schema_path.exists():
            return {"meta": {}, "pages": []}
        with open(self.schema_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def generate_pdf(self, filled_data: Dict[str, Any], filename: str = "benh_an_dau_vinmec.pdf") -> str:
        """Tạo file PDF thực tế và lưu vào thư mục outputs/pdf."""
        if not PYMUPDF_AVAILABLE:
            raise RuntimeError("PyMuPDF (fitz) chưa được cài đặt. Hãy chạy: pip install pymupdf")

        schema = self.get_schema()
        output_path = self.output_dir / filename
        doc = fitz.open()

        meta = schema.get("meta", {})
        pages = schema.get("pages", [])

        # Kích thước chuẩn A4 (595.28 x 841.89 points)
        PAGE_WIDTH = 595.3
        PAGE_HEIGHT = 841.9
        MARGIN_X = 40
        MARGIN_Y = 40

        for page_data in pages:
            pnum = page_data.get("page_number", 1)
            ptitle_vi = page_data.get("page_title_vi", "BỆNH ÁN ĐAU")
            ptitle_en = page_data.get("page_title_en", "PAIN RECORD")
            pcode = page_data.get("form_code", meta.get("form_code", "VM - BS - V1 - 012"))

            page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
            
            # --- 1. HEADER BỆNH VIỆN ---
            page.draw_rect(fitz.Rect(MARGIN_X, MARGIN_Y, PAGE_WIDTH - MARGIN_X, MARGIN_Y + 45), color=(0.12, 0.23, 0.54), fill=(0.95, 0.97, 1.0), width=1)
            
            page.insert_text(fitz.Point(MARGIN_X + 10, MARGIN_Y + 18), "BỆNH VIỆN ĐA KHOA QUỐC TẾ VINMEC", fontsize=11, fontname="helv", color=(0.12, 0.23, 0.54))
            page.insert_text(fitz.Point(MARGIN_X + 10, MARGIN_Y + 30), "TRUNG TÂM QUẢN LÝ VÀ ĐIỀU TRỊ ĐAU CHUYÊN SÂU", fontsize=8.5, fontname="helv", color=(0.28, 0.35, 0.44))
            page.insert_text(fitz.Point(MARGIN_X + 10, MARGIN_Y + 40), "Địa chỉ: 458 Minh Khai, Hà Nội | Hotline: 1900 232389", fontsize=7.5, fontname="helv", color=(0.4, 0.45, 0.5))

            # Mã code & Trang
            page.insert_text(fitz.Point(PAGE_WIDTH - MARGIN_X - 120, MARGIN_Y + 18), f"Mã form: {pcode}", fontsize=8.5, fontname="helv", color=(0.12, 0.23, 0.54))
            page.insert_text(fitz.Point(PAGE_WIDTH - MARGIN_X - 120, MARGIN_Y + 32), f"Trang: {pnum} / {meta.get('total_pages', 19)}", fontsize=8.5, fontname="helv", color=(0.3, 0.3, 0.3))

            # --- 2. TIÊU ĐỀ TRANG ---
            title_top = MARGIN_Y + 55
            page.draw_rect(fitz.Rect(MARGIN_X, title_top, PAGE_WIDTH - MARGIN_X, title_top + 26), color=(0.12, 0.23, 0.54), fill=(0.12, 0.23, 0.54))
            page.insert_text(fitz.Point(MARGIN_X + 15, title_top + 16), f"{pnum}. {ptitle_vi.upper()}", fontsize=10, fontname="helv", color=(1, 1, 1))

            # --- 3. CÁC SECTION VÀ TRƯỜNG DỮ LIỆU ---
            curr_y = title_top + 38
            for sec in page_data.get("sections", []):
                stitle_vi = sec.get("section_title_vi", "")
                stitle_en = sec.get("section_title_en", "")
                
                # Section title bar
                if stitle_vi:
                    page.draw_rect(fitz.Rect(MARGIN_X, curr_y, PAGE_WIDTH - MARGIN_X, curr_y + 18), color=(0.8, 0.85, 0.9), fill=(0.93, 0.95, 0.98))
                    page.insert_text(fitz.Point(MARGIN_X + 8, curr_y + 13), f"• {stitle_vi} ({stitle_en})", fontsize=8.5, fontname="helv", color=(0.12, 0.23, 0.54))
                    curr_y += 24

                # Fields
                fields = sec.get("fields", [])
                for i in range(0, len(fields), 2):
                    f1 = fields[i]
                    f2 = fields[i+1] if i+1 < len(fields) else None

                    # Cột trái
                    f1_id = f1.get("id", "")
                    f1_val = str(filled_data.get(f1_id, filled_data.get(f"inp_{f1_id}", f1.get("value", ""))))
                    f1_label = f1.get("label_vi", "")
                    
                    page.insert_text(fitz.Point(MARGIN_X + 10, curr_y), f"{f1_label}:", fontsize=8, fontname="helv", color=(0.2, 0.2, 0.2))
                    page.insert_text(fitz.Point(MARGIN_X + 120, curr_y), f1_val or "...", fontsize=8, fontname="helv", color=(0.1, 0.2, 0.5))
                    page.draw_line(fitz.Point(MARGIN_X + 120, curr_y + 2), fitz.Point(MARGIN_X + 240, curr_y + 2), color=(0.8, 0.8, 0.8), width=0.5)

                    # Cột phải
                    if f2:
                        f2_id = f2.get("id", "")
                        f2_val = str(filled_data.get(f2_id, filled_data.get(f"inp_{f2_id}", f2.get("value", ""))))
                        f2_label = f2.get("label_vi", "")

                        page.insert_text(fitz.Point(MARGIN_X + 260, curr_y), f"{f2_label}:", fontsize=8, fontname="helv", color=(0.2, 0.2, 0.2))
                        page.insert_text(fitz.Point(MARGIN_X + 370, curr_y), f2_val or "...", fontsize=8, fontname="helv", color=(0.1, 0.2, 0.5))
                        page.draw_line(fitz.Point(MARGIN_X + 370, curr_y + 2), fitz.Point(PAGE_WIDTH - MARGIN_X - 10, curr_y + 2), color=(0.8, 0.8, 0.8), width=0.5)

                    curr_y += 16
                    if curr_y > PAGE_HEIGHT - 80:
                        break

                # Checkboxes & Options
                options = sec.get("options", sec.get("onset_types", sec.get("factors", [])))
                if options:
                    col_w = (PAGE_WIDTH - 2 * MARGIN_X) / 3
                    for idx, opt in enumerate(options):
                        col_idx = idx % 3
                        if col_idx == 0 and idx > 0:
                            curr_y += 15
                        if curr_y > PAGE_HEIGHT - 80:
                            break

                        opt_id = opt.get("id", "")
                        opt_checked = filled_data.get(opt_id, opt.get("checked", False))
                        box_x = MARGIN_X + 10 + col_idx * col_w
                        
                        # Vẽ ô checkbox
                        page.draw_rect(fitz.Rect(box_x, curr_y - 7, box_x + 9, curr_y + 2), color=(0.4, 0.4, 0.4), width=1)
                        if opt_checked:
                            page.insert_text(fitz.Point(box_x + 1.5, curr_y), "X", fontsize=8, fontname="helv", color=(0.12, 0.23, 0.54))

                        opt_label = opt.get("label_vi", "")[:25]
                        page.insert_text(fitz.Point(box_x + 14, curr_y), opt_label, fontsize=7.5, fontname="helv", color=(0.2, 0.2, 0.2))

                    curr_y += 20

                curr_y += 8
                if curr_y > PAGE_HEIGHT - 90:
                    break

            # --- 4. FOOTER ---
            footer_y = PAGE_HEIGHT - MARGIN_Y
            page.draw_line(fitz.Point(MARGIN_X, footer_y - 12), fitz.Point(PAGE_WIDTH - MARGIN_X, footer_y - 12), color=(0.8, 0.8, 0.8), width=0.8)
            page.insert_text(fitz.Point(MARGIN_X, footer_y), "Bệnh viện Đa khoa Quốc tế Vinmec - Hồ sơ bệnh án bảo mật y tế", fontsize=7.5, fontname="helv", color=(0.5, 0.5, 0.5))
            page.insert_text(fitz.Point(PAGE_WIDTH - MARGIN_X - 100, footer_y), f"Trang {pnum} / {meta.get('total_pages', 19)}", fontsize=7.5, fontname="helv", color=(0.5, 0.5, 0.5))

        doc.save(str(output_path))
        doc.close()
        return str(output_path)
