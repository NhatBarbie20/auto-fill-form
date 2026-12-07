"""Server-side LaTeX PDF export for the 19-page Pain Record."""

import json
from pathlib import Path

from src.services.clinical_latex_service import build_ksoap_latex, build_pain_record_latex
from src.services.form_preview_service import KSOAP_KEY as KSOAP_KEY
from src.services.form_preview_service import extract_ksoap_summary
from src.services.moh_latex_service import compile_latex_to_pdf_bytes


class PdfExportService:
    def __init__(self, output_dir: str = "outputs/pdf"):
        base_dir = Path(__file__).resolve().parents[2]
        self.output_dir = base_dir / output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.schema_path = base_dir / "src" / "form-template" / "schema_pain_record.json"

    def get_schema(self) -> dict:
        return json.loads(self.schema_path.read_text(encoding="utf-8"))

    extract_ksoap = staticmethod(extract_ksoap_summary)

    def generate_summary_only_pdf(
        self,
        filled_data: dict,
        filename: str = "tom_tat_ksoap.pdf",
        form_code: str = "VM - BS - V1 - 012",
        hospital_name: str | None = None,
        subtitle: str | None = None,
    ) -> str:
        source = build_ksoap_latex(
            self.extract_ksoap(filled_data) or {},
            filled_data or {},
            code=form_code,
            hospital=hospital_name or "BỆNH VIỆN ĐA KHOA QUỐC TẾ VINMEC",
            subtitle=subtitle or "",
        )
        output = self.output_dir / filename
        output.write_bytes(compile_latex_to_pdf_bytes(source, filename_prefix="ksoap"))
        return str(output)

    def generate_pdf(
        self,
        filled_data: dict,
        filename: str = "benh_an_dau_vinmec.pdf",
        export_mode: str = "form_and_summary",
    ) -> str:
        mode = (export_mode or "form_and_summary").strip().lower()
        filled_data = filled_data or {}
        schema = self.get_schema()
        if mode == "summary_only":
            return self.generate_summary_only_pdf(
                filled_data, filename, schema["meta"]["form_code"],
                subtitle=schema["meta"]["form_title_vi"],
            )

        summary = None if mode == "form_only" else (self.extract_ksoap(filled_data) or {})
        source, assets = build_pain_record_latex(schema, filled_data, summary=summary)
        output = self.output_dir / filename
        output.write_bytes(compile_latex_to_pdf_bytes(source, filename_prefix="pain_record", assets=assets))
        return str(output)
