"""LaTeX layouts for the Pain Record and the shared K-SOAP summary."""

import json
from pathlib import Path
from typing import Any

from src.services.form_preview_service import KSOAP_KEYWORD_GROUPS
from src.services.moh_latex_service import _safe_dict, _tex_escape


ASSET_DIR = Path(__file__).resolve().parents[1] / "static" / "assets" / "medical_images"
DIAGRAMS = {
    "body_map_diagram": ("body_map_page7", "83mm"),
    "dermatome_sensory_map_fullbody": ("dermatome_page12", "155mm"),
    "dermatome_sensory_map_lateral": ("lateral_page13", "167mm"),
    "focal_sensory_map": ("focal_page14", "167mm"),
}


def _document(body: str, code: str, numbered: bool = True) -> str:
    preamble = r"""
\documentclass[a4paper,10pt]{article}
\usepackage[left=15mm,right=15mm,top=15mm,bottom=18mm]{geometry}
\usepackage{iftex}
\ifPDFTeX
  \usepackage[T5]{fontenc}
  \usepackage[utf8]{inputenc}
\else
  \usepackage{fontspec}
  \IfFontExistsTF{Times New Roman}{\setmainfont{Times New Roman}}{
    \IfFontExistsTF{Liberation Serif}{\setmainfont{Liberation Serif}}{\setmainfont{Latin Modern Roman}}}
\fi
\usepackage{array,graphicx,longtable,xcolor}
\definecolor{clinicalblue}{HTML}{1E3A68}
\setlength{\parindent}{0pt}
\setlength{\parskip}{2pt}
\setlength{\emergencystretch}{2em}
\raggedbottom
\newcommand{\clinicaltitle}[1]{\par\medskip{\Large\bfseries\color{clinicalblue}#1}\par\smallskip}
\newcommand{\clinicalsection}[1]{\par\medskip\noindent
  \colorbox{clinicalblue!9}{\parbox{\dimexpr\linewidth-2\fboxsep}{\bfseries\color{clinicalblue}#1}}\par\nopagebreak}
\newcommand{\clinicalcheck}[1]{\framebox[1.15em][c]{\rule{0pt}{1.15ex}#1}}
"""
    if numbered:
        preamble += rf"""
\makeatletter
\def\ps@clinical{{%
  \let\@oddhead\@empty \let\@evenhead\@empty
  \def\@oddfoot{{\normalfont\small {_tex_escape(code)}\hfil Trang \thepage}}%
  \let\@evenfoot\@oddfoot}}
\makeatother
\pagestyle{{clinical}}
"""
    else:
        preamble += "\\pagestyle{empty}\n"
    return preamble + "\\begin{document}\n" + body + "\n\\end{document}\n"


def _value(data: dict, *keys: str) -> Any:
    for key in keys:
        for name in (key, f"inp_{key}", f"chk_{key}"):
            value = data.get(name)
            if value is not None and value != "":
                return value
    return ""


def _selected(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes", "on", "x"}


def _label(title: str, value: Any, *, blank: bool = False) -> str:
    if value is None or value == "":
        return rf"\textbf{{{_tex_escape(title)}}}: \dotfill\par" if blank else ""
    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False)
    # Separate paragraphs allow long notes to flow over page boundaries.
    value_tex = "\n\\par\n".join(_tex_escape(line) for line in str(value).splitlines() if line.strip())
    return rf"\textbf{{{_tex_escape(title)}}}: {value_tex}\par"


def _section(title: str) -> str:
    return rf"\clinicalsection{{{_tex_escape(title)}}}"


def _checkbox(label: str, selected: bool) -> str:
    return rf"\clinicalcheck{{{'X' if selected else ''}}} {_tex_escape(label)}"


def _patient_line(data: dict) -> str:
    header = _safe_dict(data.get("header"))
    patient = _safe_dict(data.get("hanhChinh"))
    name = _value(data, "patient_name") or patient.get("hoVaTen")
    pid = _value(data, "pid") or next(
        (header[key] for key in ("maNguoiBenh", "maYT", "soLuuTru", "soNgoaiTru") if header.get(key)), ""
    )
    dob = _value(data, "dob") or patient.get("sinhNgay")
    age = _value(data, "age") or patient.get("tuoi")
    gender = _value(data, "gender") or {"1": "Nam", "2": "Nữ"}.get(str(patient.get("gioi")), patient.get("gioi"))
    return " | ".join(part for part in (
        f"Người bệnh: {name}" if name else "",
        f"PID: {pid}" if pid else "",
        f"{age} tuổi" if age else (f"Sinh: {dob}" if dob else ""),
        str(gender) if gender else "",
    ) if part)


def build_ksoap_body(summary: dict, data: dict, *, hospital: str, subtitle: str = "") -> str:
    body = [
        rf"\textbf{{{_tex_escape(hospital)}}}\par",
        rf"\clinicaltitle{{TÓM TẮT K-SOAP}}",
    ]
    for detail in (subtitle, _patient_line(data)):
        if detail:
            body.append(rf"{_tex_escape(detail)}\par")
    if not summary:
        return "\n".join([*body, "Chưa có tóm tắt K-SOAP.\\par"])

    keywords = _safe_dict(summary.get("keywords"))
    subjective = _safe_dict(summary.get("subjective"))
    assessment = _safe_dict(summary.get("assessment"))
    keyword_rows = [
        _label(label, "; ".join(str(item) for item in keywords[key] if str(item).strip()))
        for key, label, _, _ in KSOAP_KEYWORD_GROUPS if isinstance(keywords.get(key), list)
    ]
    body += [_section("I. Triệu chứng & bệnh"), *keyword_rows]
    if not any(keyword_rows):
        body.append("Chưa trích được từ khóa.\\par")

    body += [_section("II. Lời kể của người bệnh"), _label("Lý do khám", subjective.get("chief_complaint"))]
    for row in subjective.get("timeline") or []:
        if isinstance(row, dict):
            body.append(_label(str(row.get("when") or "Diễn biến"), row.get("event")))
    body += [_label(label, subjective.get(key)) for key, label in (
        ("past_history", "Tiền sử khác"), ("current_status", "Tình trạng hiện tại"),
        ("current_medications", "Thuốc đang dùng"), ("life_impact", "Ảnh hưởng sinh hoạt"),
    )]
    body.append(_section("III. Thăm khám & cận lâm sàng"))
    objective = summary.get("objective") or "Chưa ghi nhận dữ kiện thăm khám khách quan trong buổi khám."
    body.append(_tex_escape(objective, allow_newlines=True) + r"\par")

    body.append(_section("IV. Nhận định của bác sĩ"))
    assessment_rows = [_label(label, assessment.get(key)) for key, label in (
        ("diagnosis", "Chẩn đoán"), ("reasoning", "Căn cứ"), ("ruled_out", "Đã loại trừ"),
    )]
    body.extend(assessment_rows if any(assessment_rows) else ["Chưa ghi nhận nhận định của bác sĩ.\\par"])
    body.append(_section("V. Kế hoạch"))
    steps = [step for step in summary.get("plan") or [] if isinstance(step, dict) and step.get("step")]
    for index, step in enumerate(steps, 1):
        body.extend([_label(str(index), step["step"]), _label("Điều kiện", step.get("condition"))])
    if not steps:
        body.append("Chưa ghi nhận kế hoạch điều trị.\\par")

    note = "Trang tổng hợp do AI sinh từ hội thoại và bệnh án, chưa thay thế nhận định của bác sĩ. Cần rà soát trước khi sử dụng."
    if summary.get("generated_at"):
        note += f" Sinh lúc: {str(summary['generated_at']).replace('T', ' ')}."
    body.append(rf"\par\medskip{{\small\itshape {_tex_escape(note)}\par}}")
    return "\n".join(body)


def build_ksoap_latex(
    summary: dict, data: dict, *, code: str, hospital: str, subtitle: str = "", numbered: bool = True,
) -> str:
    return _document(build_ksoap_body(summary, data, hospital=hospital, subtitle=subtitle), code, numbered)


def _table(headers: tuple, rows: list, widths: tuple = ()) -> str:
    # Fixed relative widths let LaTeX wrap each cell while keeping rows aligned.
    widths = widths or (1 / len(headers),) * len(headers)
    columns = "".join(
        rf">{{\raggedright\arraybackslash}}p{{\dimexpr{width:.5f}\linewidth-2\tabcolsep-2\arrayrulewidth\relax}}|"
        for width in widths
    )
    header = " & ".join(rf"\textbf{{{_tex_escape(title)}}}" for title in headers)
    lines = [rf"\begin{{longtable}}{{|{columns}}}", rf"\hline {header} \\ \hline\endhead"]
    for row in rows:
        lines.append(" & ".join(_tex_escape(cell, allow_newlines=True) for cell in row) + r" \\ \hline")
    return "\n".join([*lines, r"\end{longtable}"])


def _pain_section(section: dict, data: dict, assets: set[Path]) -> list[str]:
    component = section["component"]
    lines = [_section(section["section_title_vi"])]

    def image(name: str, dimensions: str) -> str:
        path = ASSET_DIR / f"{name}.png.png"
        if not path.is_file():
            return ""
        assets.add(path)
        return rf"\includegraphics[{dimensions}]{{{path.name}}}"

    for field in section.get("fields", []):
        key, label = field["id"], field["label_vi"]
        value = _value(data, key)
        if field.get("type") == "checkbox":
            lines.append(_checkbox(label, _selected(value)) + r"\hspace{1em}")
        else:
            # End any consecutive checkbox row before the next text field.
            lines.append(r"\par" + _label(label, value, blank=True))
    lines.append(r"\par")

    vas_aliases = {
        "vas_now": ("vas_current", "vas_score"),
        "vas_strongest_4weeks": ("vas_max",),
        "vas_average_4weeks": ("vas_min",),
    }
    for bar in section.get("vas_bars", []):
        key = bar["id"]
        value = _value(data, key, *vas_aliases.get(key, ()))
        lines.append(_label(bar["question_vi"] + " (0–10)", value, blank=True))

    if section.get("rows"):
        columns = section["columns"]
        rows = [
            [row["question_vi"], *(
                "X" if str(_value(data, f"p6_q{index}", row["id"])) == str(col["level"]) else ""
                for col in columns
            )]
            for index, row in enumerate(section["rows"], 1)
        ]
        lines.append(_table(
            ("Đặc tính cơn đau", *(f"{col['level']} – {col['label_vi']}" for col in columns)),
            rows, (0.40, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10),
        ))
        lines.append(_label("Tổng điểm", _value(data, "p6_score"), blank=True))

    for index, option in enumerate(section.get("options", []), 1):
        key = option["id"]
        chosen = str(_value(data, "pain_course_option", "pain_course"))
        graphic = image(f"pain_course_{index}", "width=23mm,height=12mm,keepaspectratio")
        lines.append(
            _checkbox(option["label_vi"], chosen in {key, str(index)} or _selected(_value(data, key)))
            + r"\quad " + graphic + r"\par"
        )

    for group_key in ("patient_interrogation", "physician_examination"):
        for question in section.get(group_key, {}).values():
            lines.append(rf"\textbf{{{_tex_escape(question['title_vi'])}}}\par")
            lines.extend(
                _checkbox(item["label_vi"], _selected(_value(data, item["id"]))) + r"\par"
                for item in question["items"]
            )
    for category in section.get("categories", []):
        lines.append(rf"\textbf{{{_tex_escape(category['category_vi'])}}}\par")
        lines.extend(
            _checkbox(item["label_vi"], _selected(_value(data, item["id"]))) + r"\par"
            for item in category["items"]
        )
    groups = section.get("groups", [])
    if groups:
        lines.append(r"{\small\setlength{\parskip}{1pt}")
    for group in groups:
        letter = group["group_id"]
        picked = str(_value(data, f"beck_group_{letter.lower()}", f"beck_{letter.lower()}"))
        lines.append(rf"\textbf{{{_tex_escape(letter + '. ' + group['title_vi'])}}}\par")
        lines.extend(
            _checkbox(f"{option['score']}. {option['text_vi']}", picked == str(option["score"])) + r"\par"
            for option in group["options"]
        )
    if groups:
        lines.append("}")
    if component == "beck_depression_inventory_part2":
        lines += [_label("Tổng điểm Beck", _value(data, "beck_score"), blank=True),
                  _label("Mức độ", _value(data, "beck_level"), blank=True)]

    for option in section.get("etiological_factors", []):
        lines.append(_checkbox(option["label_vi"], _selected(_value(data, option["id"]))) + r"\par")
    if component in DIAGRAMS:
        name, height = DIAGRAMS[component]
        graphic = image(name, f"width=.95\\linewidth,height={height},keepaspectratio")
        lines.append(r"{\centering " + graphic + r"\par}")
    if component == "treatment_history_table":
        keys = ("name", "date", "duration", "tolerability", "effect")
        lines.append(_table(
            ("Điều trị", "Ngày", "Thời gian", "Dung nạp", "Hiệu quả"),
            [[_value(data, f"treatment_{key}_{index}") for key in keys] for index in range(1, 9)],
        ))
    if component == "follow_up_log_table":
        keys = ("date", "physician", "next_step", "next_app")
        lines.append(_table(
            ("Ngày", "Bác sĩ", "Xử trí tiếp theo", "Hẹn tái khám"),
            [[_value(data, f"followup_{index}_{key}") for key in keys] for index in range(1, 7)],
        ))
    return lines


def build_pain_record_latex(schema: dict, data: dict, *, summary: dict | None = None) -> tuple[str, tuple[Path, ...]]:
    meta = schema["meta"]
    facility = meta.get("facility", {})
    hospital = facility.get("hospital_name_vi", "BỆNH VIỆN ĐA KHOA QUỐC TẾ VINMEC")
    code = meta["form_code"]
    assets: set[Path] = set()
    sheets = []
    for page in schema["pages"]:
        sheet = [
            rf"\textbf{{{_tex_escape(hospital)}}}\par",
            rf"\clinicaltitle{{{_tex_escape(page['page_title_vi'])}}}",
        ]
        if page["page_number"] != 1 and _patient_line(data):
            sheet.append(rf"{_tex_escape(_patient_line(data))}\par")
        for section in page["sections"]:
            sheet.extend(_pain_section(section, data, assets))
        sheets.append("\n".join(sheet))
    if summary is not None:
        sheets.insert(1, build_ksoap_body(summary, data, hospital=hospital, subtitle=meta["form_title_vi"]))
    return _document("\n\\clearpage\n".join(sheets), code), tuple(sorted(assets))
