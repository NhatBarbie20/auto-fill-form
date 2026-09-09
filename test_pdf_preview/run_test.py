"""
CLI Test Runner & Generator cho PDF Preview của schema_pain_record.json

Cách sử dụng:
1. Tạo file HTML Preview chuẩn A4 và mở trình duyệt:
   python -m test_pdf_preview.run_test --html

2. Tạo file PDF chuẩn bằng PyMuPDF (fitz):
   python -m test_pdf_preview.run_test --pdf

3. Chạy Live Preview Web Server:
   python -m test_pdf_preview.run_test --serve
"""

import os
import sys
import json
import argparse
import webbrowser
from pathlib import Path

# Đảm bảo terminal Windows không bị lỗi Unicode khi print
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Đảm bảo root directory được thêm vào sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from test_pdf_preview.mock_data import get_mock_data_for_schema
from test_pdf_preview.html_renderer import render_schema_to_html
from test_pdf_preview.pdf_generator import PainRecordPdfGenerator

SCHEMA_PATH = BASE_DIR / "src" / "form-template" / "schema_pain_record.json"
OUTPUT_DIR = BASE_DIR / "test_pdf_preview" / "outputs"


def load_schema():
    if not SCHEMA_PATH.exists():
        print(f"[ERROR] Khong tim thay schema tai: {SCHEMA_PATH}")
        sys.exit(1)
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def generate_html(selected_page=None, open_browser=True):
    print("[...] Dang render HTML Print-Ready Preview...")
    schema = load_schema()
    mock_data = get_mock_data_for_schema(schema)
    
    html_content = render_schema_to_html(schema, filled_data=mock_data, selected_page=selected_page)
    
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_file = OUTPUT_DIR / "preview_pain_record.html"
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(html_content)
    
    print(f"[OK] Da tao thanh cong file HTML: {out_file}")
    if open_browser:
        print("[*] Dang mo file trong trinh duyet...")
        webbrowser.open(out_file.as_uri())
    return out_file


def generate_pdf():
    print("[...] Dang tao file PDF truc tiep bang PyMuPDF...")
    schema = load_schema()
    mock_data = get_mock_data_for_schema(schema)
    
    generator = PainRecordPdfGenerator(output_dir=str(OUTPUT_DIR))
    pdf_path = generator.generate_pdf(schema, mock_data, filename="preview_pain_record.pdf")
    
    print(f"[OK] Da tao thanh cong file PDF: {pdf_path}")
    return pdf_path


def start_server(port=8088):
    import uvicorn
    from test_pdf_preview.server import app
    print(f"[SERVER] Dang khoi chay Live Preview Server tai: http://localhost:{port}")
    webbrowser.open(f"http://localhost:{port}")
    uvicorn.run(app, host="127.0.0.1", port=port)


def main():
    parser = argparse.ArgumentParser(description="Test & Preview Tool cho Benh An Dau (schema_pain_record.json)")
    parser.add_argument("--html", action="store_true", help="Tao file HTML A4 Print-ready va mo trinh duyet")
    parser.add_argument("--pdf", action="store_true", help="Tao truc tiep file .pdf bang PyMuPDF")
    parser.add_argument("--serve", action="store_true", help="Chay may chu web preview tuong tac (FastAPI)")
    parser.add_argument("--page", type=int, default=None, help="Chi dinh trang cu the (1-19)")
    parser.add_argument("--port", type=int, default=8088, help="Cong cho may chu web (mac dinh 8088)")

    args = parser.parse_args()

    # Mac dinh neu khong truyen co gi thi tao ca HTML va PDF
    if not (args.html or args.pdf or args.serve):
        print("[INFO] Khong chi dinh tuy chon, thuc hien ca render HTML va tao PDF...")
        generate_html(selected_page=args.page, open_browser=True)
        generate_pdf()
        print("\n[DONE] Hoan thanh! Ban co the chay them lenh sau de xem Live Server:")
        print(">> python test_pdf_preview/run_test.py --serve")
        return

    if args.html:
        generate_html(selected_page=args.page, open_browser=True)

    if args.pdf:
        generate_pdf()

    if args.serve:
        start_server(port=args.port)


if __name__ == "__main__":
    main()

