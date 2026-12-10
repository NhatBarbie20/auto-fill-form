"""LaTeX layouts for the 19-page Pain Record and shared K-SOAP summary.

Designed for 1:1 visual parity with the A4 HTML preview (`form_preview_service.py`)
while compiling cleanly 100% server-side via XeLaTeX with zero browser dependency.
"""

import json
from pathlib import Path
from typing import Any, Callable

from src.services.form_preview_service import KSOAP_KEYWORD_GROUPS
from src.services.moh_latex_service import _safe_dict, _tex_escape


ASSET_DIR = Path(__file__).resolve().parents[1] / "static" / "assets" / "medical_images"

DIAGRAMS = {
    "body_map_diagram": ("body_map_page7", "62mm"),
    "dermatome_sensory_map_fullbody": ("dermatome_page12", "145mm"),
    "dermatome_sensory_map_lateral": ("lateral_page13", "158mm"),
    "focal_sensory_map": ("focal_page14", "158mm"),
}

ALIASES: dict[str, tuple[str, ...]] = {
    "dn4_brushing": ("dn4_rubbing",),
    "dn4_rubbing": ("dn4_brushing",),
    "dn4_pins_needles": ("dn4_pins_and_needles",),
    "dn4_electric_shocks": ("dn4_electric_shock",),
    "dn4_hypoesthesia_touch": ("dn4_tact_hypoesthesia",),
    "dn4_hypoesthesia_prick": ("dn4_prick_hypoesthesia",),
    "vas_now": ("vas_current", "vas_score"),
    "vas_current": ("vas_now", "vas_score"),
    "vas_score": ("vas_now", "vas_current"),
    "vas_strongest_4weeks": ("vas_max",),
    "vas_max": ("vas_strongest_4weeks",),
    "vas_average_4weeks": ("vas_min",),
    "vas_min": ("vas_average_4weeks",),
    "pain_scale_score": ("pain_scale", "ruler_score"),
    "clinical_synthesis": ("observation_content",),
    "observation_content": ("clinical_synthesis",),
    "diag_strategy": ("treatment_plan",),
    "treatment_plan": ("diag_strategy",),
    "doctor_name_specialty": ("seen_doctor_before_name",),
    "exam_time_p12": ("exam_time",),
    "exam_time": ("exam_time_p12",),
    "etiological_factors": ("etiology_factors",),
    "neuro_troncular": ("neuro_trunk",),
    "neuro_medullar": ("central_medullary",),
    "neuro_supra_medullar": ("central_brain",),
    "patient_acceptance_yes": ("patient_agreed", "patient_acceptance"),
    "under_antiplatelet": ("antiplatelet_medications",),
    "doctor_signature_date": ("signature_date",),
    "doctor_sign_name": ("doctor_signature", "doctor_name"),
}

KSOAP_PILL_STYLES: dict[str, tuple[str, str]] = {
    "present": ("kwpresentfg", "kwpresentbg"),
    "absent": ("kwabsentfg", "kwabsentbg"),
    "past": ("kwpastfg", "kwpastbg"),
    "family": ("kwfamilyfg", "kwfamilybg"),
    "unknown": ("kwunknownfg", "kwunknownbg"),
}

P6_QUESTIONS: tuple[tuple[str, str], ...] = (
    (
        "Bạn có đau bỏng rát (đau nhức) tại vị trí đánh dấu không?",
        "Do you suffer from a burning sensation (e.g., stinging nettles) in the marked areas?",
    ),
    (
        "Bạn có cảm giác râm ran ở vị trí đau không (như kiến bò hay tê điện)?",
        "Do you have a tingling or prickling sensation in the area of your pain (like crawling ants or electrical tingling)?",
    ),
    (
        "Đau khi dùng miếng vải hay khăn chạm nhẹ vào vùng đau?",
        "Is light touching with a cloth or towel painful?",
    ),
    (
        "Bạn có cơn đau đột ngột nào như điện giật ở khu vực đau không?",
        "Do you have sudden pain attacks in the area of your pain, like electric shocks?",
    ),
    (
        "Khu vực bị đau cảm thấy nóng hay lạnh khi tắm?",
        "Is cold or heat (bath water) in this area occasionally painful?",
    ),
    (
        "Bạn có bị tê bì tại vị trí đánh dấu không?",
        "Do you suffer from a sensation of numbness in the areas that you marked?",
    ),
    (
        "Bạn có bị tức nhẹ tại vị trí đau không (khi ấn ngón tay, khi chạm vào điểm đau kích thích)?",
        "Does slight pressure in this area, e.g., with a finger, trigger pain?",
    ),
)

P6_HEADERS: tuple[tuple[str, str], ...] = (
    ("Không bao giờ", "Never"),
    ("Không rõ", "Hardly noticed"),
    ("Ít khi", "Slightly"),
    ("Thường xuyên", "Moderately"),
    ("Nhiều", "Strongly"),
    ("Rất nhiều", "Very strongly"),
)

BECK_PART1: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    (
        "A",
        (
            ("Tôi không cảm thấy buồn", "I don't feel sad"),
            ("Tôi cảm thấy buồn", "I feel sad"),
            ("Tôi luôn cảm thấy buồn và không thể loại bỏ nó", "I always feel sad and I can't sort it out"),
            ("Tôi rất buồn và không vui, tôi không thể chịu đựng được nó", "I am so sad and unhappy and I can't bear it"),
        ),
    ),
    (
        "B",
        (
            ("Tôi không thấy bi quan về tương lai", "I don't feel pessimistic about the future"),
            ("Tôi có cảm giác không tốt về tương lai", "I have a bad feeling about the future"),
            ("Tôi không có hy vọng gì về tương lai", "I don't have any hope about my future"),
            ("Tôi không có hy vọng gì về tương lai và tình trạng này sẽ không khá hơn", ""),
        ),
    ),
    (
        "C",
        (
            ("Tôi không có cảm giác thất bại trong cuộc sống của mình", "I have no sense of failure in my life"),
            ("Tôi có cảm giác cuộc sống của mình có nhiều thứ hơn những người khác", ""),
            ("Khi tôi nhìn lại quá khứ, tất cả những gì tôi thấy là sự thất bại", ""),
            ("Tôi cảm thấy rằng mình đã thất bại trong chính cuộc sống của mình", ""),
        ),
    ),
    (
        "D",
        (
            ("Tôi không cảm thấy thỏa mãn chút nào", "I don't feel particularly satisfied"),
            ("Tôi không biết làm thế nào để thích nghi với hoàn cảnh", ""),
            ("Tôi không thấy thỏa mãn với bất cứ điều gì", ""),
            ("Tôi thấy không vui với tất cả mọi thứ", ""),
        ),
    ),
    (
        "E",
        (
            ("Tôi không cảm thấy tội lỗi", "I don't feel guilty"),
            ("Tôi cảm thấy rất tệ ở mọi lúc", ""),
            ("Tôi cảm thấy tội lỗi", "I feel guilty"),
            ("Tôi thấy rất tệ và tôi nghĩ rằng tôi không xứng đáng", ""),
        ),
    ),
    (
        "F",
        (
            ("Tôi không thất vọng về bản thân mình", "I am not disappointed with myself"),
            ("Tôi thất vọng về bản thân mình", ""),
            ("Tôi cảm thấy ghê tởm bản thân mình", ""),
            ("Tôi ghét bản thân mình", "I hate myself"),
        ),
    ),
    (
        "G",
        (
            ("Tôi không nghĩ rằng sẽ làm tổn thương bản thân", "I don't think to hurt myself"),
            ("Tôi nghĩ rằng cái chết sẽ giải thoát cho tôi", ""),
            ("Tôi có những kế hoạch tỉ mỉ để tự tử", ""),
            ("Nếu có thể, tôi sẽ tự tử", "If I can, I will kill myself"),
        ),
    ),
)

BECK_PART2: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    (
        "H",
        (
            ("Tôi vẫn thích những người khác", "I am still interested in other people"),
            ("Hiện nay tôi ít hứng thú với những người khác", ""),
            ("Tôi mất hết cảm giác với những người khác và tôi không cảm thấy gì về họ cả", ""),
            ("Tôi mất hết cảm giác với những người khác và tôi không quan tâm về nó", ""),
        ),
    ),
    (
        "I",
        (
            ("Tôi vẫn có thể đưa ra quyết định", "I am still capable to take decisions"),
            ("Tôi đang cố tránh đưa ra quyết định", ""),
            ("Thật khó để đưa ra quyết định", ""),
            ("Tôi không thể đưa ra quyết định", ""),
        ),
    ),
    (
        "J",
        (
            ("Tôi không cảm thấy mình xấu xí", "I don't have the feeling that I look ugly"),
            ("Tôi sợ già", "I am afraid to look old"),
            ("Tôi cảm thấy có gì đó về ngoại hình khiến tôi trở nên thật xấu xí", ""),
            ("Tôi cảm thấy mình trông thật tệ", ""),
        ),
    ),
    (
        "K",
        (
            ("Tôi làm việc dễ dàng như trước", "I work as easy as before"),
            ("Tôi cần một chút nỗ lực", ""),
            ("Tôi cần rất nhiều nỗ lực mà không làm được gì", ""),
            ("Tôi không thể làm gì kể cả việc nhỏ nhất", ""),
        ),
    ),
    (
        "L",
        (
            ("Tôi không mệt mỏi như mọi khi", "I am not so tired like usual"),
            ("Tôi thấy mệt mỏi rất dễ dàng", ""),
            ("Không làm gì cũng khiến tôi mệt mỏi", ""),
            ("Tôi không thể làm bất cứ công việc gì", ""),
        ),
    ),
    (
        "M",
        (
            ("Tôi ăn ngon miệng", "I have a good appetite"),
            ("Tôi không thấy ngon miệng như mọi khi", ""),
            ("Bữa ăn của tôi tệ hơn trước rất nhiều", ""),
            ("Tôi không cảm thấy ngon miệng chút nào", ""),
        ),
    ),
)


def _document(body: str, code: str, numbered: bool = True) -> str:
    preamble = r"""
\documentclass[a4paper,10pt]{article}
\usepackage[left=15mm,right=15mm,top=13mm,bottom=19mm,footskip=8mm]{geometry}
\usepackage{iftex}
\ifPDFTeX
  \usepackage[T5]{fontenc}
  \usepackage[utf8]{inputenc}
\else
  \usepackage{fontspec}
  \IfFontExistsTF{Times New Roman}{\setmainfont{Times New Roman}}{
    \IfFontExistsTF{Liberation Serif}{\setmainfont{Liberation Serif}}{\setmainfont{Latin Modern Roman}}}
\fi
\usepackage{array,colortbl,graphicx,lastpage,longtable,tabularx,tikz,xcolor}
\definecolor{inkblue}{HTML}{1E3A8A}
\definecolor{ksoapbandbg}{HTML}{EDF2FA}
\definecolor{ksoapbandbd}{HTML}{CCD8EC}
\definecolor{ksoaprail}{HTML}{B3C2E0}
\definecolor{ksoapmuted}{HTML}{5B6570}
\definecolor{ksoapcond}{HTML}{9E6105}
\definecolor{footgray}{HTML}{666666}
\definecolor{footrule}{HTML}{DDDDDD}
\definecolor{tbltint}{HTML}{FAFAFA}
\definecolor{tblgray}{HTML}{F3F4F6}
\definecolor{kwpresentfg}{HTML}{1E293B}
\definecolor{kwpresentbg}{HTML}{F1F5F9}
\definecolor{kwabsentfg}{HTML}{475569}
\definecolor{kwabsentbg}{HTML}{F8FAFC}
\definecolor{kwpastfg}{HTML}{334155}
\definecolor{kwpastbg}{HTML}{F8FAFC}
\definecolor{kwfamilyfg}{HTML}{334155}
\definecolor{kwfamilybg}{HTML}{F8FAFC}
\definecolor{kwunknownfg}{HTML}{475569}
\definecolor{kwunknownbg}{HTML}{F8FAFC}
\setlength{\parindent}{0pt}
\setlength{\parskip}{1.8pt}
\setlength{\emergencystretch}{2em}
\raggedbottom
\newcommand{\filledval}[1]{{\color{inkblue}\bfseries\itshape #1}}
\newcommand{\chkhollow}{\raisebox{-0.15ex}{\framebox[1.45ex][c]{\rule{0pt}{1.05ex}}}}
\newcommand{\chkfilled}{\raisebox{-0.15ex}{\rule{1.45ex}{1.45ex}}}
\newcommand{\aformtitle}[2]{\par{\centering{\fontsize{13}{15}\selectfont\bfseries #1}\par
  \if\relax\detokenize{#2}\relax\else{\fontsize{10.5}{12.5}\selectfont\bfseries #2}\par\fi}\vspace{8pt}}
\newcommand{\asection}[2]{\par\vspace{5pt}\noindent{\fontsize{10.5}{12.5}\selectfont\bfseries #1%
  \if\relax\detokenize{#2}\relax\else / \textit{#2}\fi}\par\vspace{2pt}}
"""
    if numbered:
        preamble += rf"""
\makeatletter
\def\ps@clinical{{%
  \let\@oddhead\@empty \let\@evenhead\@empty
  \def\@oddfoot{{\parbox{{\linewidth}}{{\color{{footrule}}\hrule height 0.5pt\vspace{{3pt}}%
    \normalfont\fontsize{{8.5}}{{10}}\selectfont\color{{footgray}}%
    {_tex_escape(code)}\hfill Trang \thepage\ / Page \pageref{{LastPage}}\par
    \vspace{{1pt}}\centering\normalfont\fontsize{{9}}{{10.5}}\selectfont\bfseries\color{{black}}\thepage}}}}%
  \let\@evenfoot\@oddfoot}}
\makeatother
\pagestyle{{clinical}}
"""
    else:
        preamble += "\\pagestyle{empty}\n"
    return preamble + "\\begin{document}\n" + body + "\n\\end{document}\n"


def _candidate_keys(keys: tuple[str, ...], include_chk: bool) -> list[str]:
    ordered: list[str] = []
    seen: set[str] = set()

    def add(name: str) -> None:
        if name and name not in seen:
            seen.add(name)
            ordered.append(name)

    for key in keys:
        names = (key, *ALIASES.get(key, ()))
        for name in names:
            if include_chk:
                add(f"chk_{name}")
                add(name)
                add(f"inp_{name}")
            else:
                add(name)
                add(f"inp_{name}")
    return ordered


def _text_value(data: dict, *keys: str) -> str:
    """Return non-boolean text value so unchecked booleans never leak 'False'."""
    for name in _candidate_keys(keys, include_chk=False):
        value = data.get(name)
        if isinstance(value, bool) or value is None:
            continue
        if isinstance(value, (dict, list)):
            text = json.dumps(value, ensure_ascii=False).strip()
        else:
            text = str(value).strip()
        if text and text.lower() not in {"false", "true"}:
            return text
    return ""


def _value(data: dict, *keys: str) -> str:
    return _text_value(data, *keys)


def _bool_value(data: dict, *keys: str) -> bool:
    for name in _candidate_keys(keys, include_chk=True):
        value = data.get(name)
        if isinstance(value, bool):
            return value
        if value is not None:
            s = str(value).strip().lower()
            if s in {"true", "1", "yes", "có", "on", "x"}:
                return True
            if s in {"false", "0", "no", "không", "off"}:
                return False
    return False


def _bi(vi: str, en: str = "", bold_vi: bool = True) -> str:
    vi_tex = rf"\textbf{{{_tex_escape(vi)}}}" if bold_vi else _tex_escape(vi)
    if en:
        return rf"{vi_tex}/ \textit{{{_tex_escape(en)}}}:"
    return rf"{vi_tex}:"


def _dot_val(value: str) -> str:
    if not value:
        return r"\dotfill"
    parts = [_tex_escape(line) for line in value.splitlines() if line.strip()]
    return rf"\filledval{{{' '.join(parts)}}}"


def _dot_row(data: dict, key: str, vi: str, en: str = "", *aliases: str, bold_vi: bool = True) -> str:
    val = _text_value(data, key, *aliases)
    return rf"{_bi(vi, en, bold_vi=bold_vi)} {_dot_val(val)}\par"


def _dot_lines(value: str, count: int = 2) -> str:
    lines = []
    if value:
        escaped = " ".join(_tex_escape(line) for line in value.splitlines() if line.strip())
        lines.append(rf"\noindent\filledval{{{escaped}}}\par")
        remaining = max(0, count - 1)
    else:
        remaining = count
    for _ in range(remaining):
        lines.append(r"\noindent\hbox to \linewidth{\dotfill}\par")
    return "\n".join(lines)


def _pair_row(items: list[tuple[str, str, str]]) -> str:
    cols = " ".join("X" for _ in items)
    cells = [rf"{_bi(vi, en)} {_dot_val(val)}" for vi, en, val in items]
    return (
        r"\noindent\begin{tabularx}{\linewidth}{@{}" + cols + r"@{}}" + "\n"
        + " & ".join(cells) + r" \\" + "\n"
        + r"\end{tabularx}\par"
    )


def _asection(vi: str, en: str = "") -> str:
    return rf"\asection{{{_tex_escape(vi)}}}{{{_tex_escape(en)}}}"


def _chk_box(checked: bool) -> str:
    return r"\chkfilled" if checked else r"\chkhollow"


def _chk_item(vi: str, en: str, checked: bool) -> str:
    en_part = rf"/ \textit{{{_tex_escape(en)}}}" if en else ""
    return rf"{_chk_box(checked)} {_tex_escape(vi)}{en_part}"


def _grid_checkboxes(items: list[tuple[str, str, str]], data: dict, cols: int = 3, font_cmd: str = r"\small") -> str:
    col_spec = " ".join("X" for _ in range(cols))
    lines = [rf"{{{font_cmd}\noindent\begin{{tabularx}}{{\linewidth}}{{@{{}}{col_spec}@{{}}}}"]
    for start in range(0, len(items), cols):
        chunk = items[start : start + cols]
        cells = [_chk_item(vi, en, _bool_value(data, key)) for key, vi, en in chunk]
        while len(cells) < cols:
            cells.append("")
        lines.append(" & ".join(cells) + r" \\")
    lines.append(r"\end{tabularx}}\par")
    return "\n".join(lines)


def _asset(assets: set[Path], name: str, dimensions: str) -> str:
    path = ASSET_DIR / f"{name}.png.png"
    if not path.is_file():
        return ""
    assets.add(path)
    return rf"\includegraphics[{dimensions}]{{{path.name}}}"


def _patient_line(data: dict) -> str:
    header = _safe_dict(data.get("header"))
    patient = _safe_dict(data.get("hanhChinh"))
    name = _text_value(data, "patient_name") or str(patient.get("hoVaTen") or "").strip()
    pid = _text_value(data, "pid") or next(
        (str(header[key]).strip() for key in ("maNguoiBenh", "maYT", "soLuuTru", "soNgoaiTru") if header.get(key)), ""
    )
    dob = _text_value(data, "dob") or str(patient.get("sinhNgay") or "").strip()
    age = _text_value(data, "age") or str(patient.get("tuoi") or "").strip()
    raw_gender = _text_value(data, "gender") or str(patient.get("gioi") or "").strip()
    gender = {"1": "Nam", "2": "Nữ"}.get(raw_gender, raw_gender)
    return " • ".join(
        part
        for part in (
            rf"Người bệnh: \textbf{{{_tex_escape(name)}}}" if name else "",
            f"PID: {_tex_escape(pid)}" if pid else "",
            f"{_tex_escape(age)} tuổi" if age else (f"Sinh: {_tex_escape(dob)}" if dob else ""),
            _tex_escape(gender) if gender else "",
        )
        if part
    )


def _ksoap_pill(text: str, fg: str, bg: str) -> str:
    return (
        rf"\tikz[baseline=(p.base)]\node(p)[draw=footrule,fill={bg},rounded corners=2pt,"
        rf"inner xsep=3.5pt,inner ysep=1.2pt,line width=0.4pt]{{\fontsize{{8}}{{9.5}}\selectfont\color{{{fg}}}{_tex_escape(text)}}};"
    )


def _ksoap_band(label: str) -> str:
    return (
        r"\par\vspace{3pt}\noindent\hspace{12pt}"
        rf"{{\fontsize{{8}}{{9.5}}\selectfont\bfseries\color{{ksoapmuted}} {_tex_escape(label.upper())}}}\hspace{{4pt}}"
        r"{\color{footrule}\leaders\hrule height 0.5pt\hfill\kern0pt}\par\vspace{2pt}"
    )


def _ksoap_row(label: str, text: Any) -> str:
    s = str(text or "").strip()
    if not s:
        return ""
    return (
        r"\noindent\hspace{12pt}\begin{tabularx}{\dimexpr\linewidth-12pt}{@{}p{27mm}@{\hspace{4pt}}X@{}}"
        rf"{{\fontsize{{9}}{{11.5}}\selectfont\bfseries\color{{ksoapmuted}}{_tex_escape(label)}}} & "
        rf"{{\fontsize{{9}}{{11.5}}\selectfont {_tex_escape(s, allow_newlines=True)}}} \\"
        r"\end{tabularx}\par"
    )


def build_ksoap_body(summary: dict, data: dict, *, hospital: str = "", subtitle: str = "") -> str:
    body: list[str] = []
    if hospital and "vinmec" not in hospital.lower():
        body.append(rf"\textbf{{{_tex_escape(hospital)}}}\par")
    body.append(
        r"\noindent{\fontsize{12}{14}\selectfont\bfseries TÓM TẮT}\par\vspace{2pt}"
        r"\noindent{\color{black}\rule{\linewidth}{0.8pt}}\par\vspace{4pt}"
    )

    if not summary:
        return "\n".join([*body, r"\par\bigskip{\centering\color{ksoapmuted} Chưa có tóm tắt.\par}"])

    pinfo = _safe_dict(summary.get("patient_info"))
    keywords = _safe_dict(summary.get("keywords"))
    subjective = _safe_dict(summary.get("subjective"))
    assessment = _safe_dict(summary.get("assessment"))

    header_d = _safe_dict(data.get("header"))
    hc_d = _safe_dict(data.get("hanhChinh"))

    def _fv(key: str) -> str:
        for cand in (key, f"inp_{key}"):
            v = data.get(cand)
            if v not in (None, "", False) and not isinstance(v, (dict, list)) and str(v).strip():
                return str(v).strip()
        return ""

    pat_gender = str(pinfo.get("gender") or "").strip() or _fv("gender")
    if not pat_gender:
        gioi = hc_d.get("gioi")
        pat_gender = "Nam" if gioi in (1, "1") else ("Nữ" if gioi in (2, "2") else str(gioi or "").strip())

    # I. Thông tin người bệnh
    body.append(r"\par\vspace{4pt}{\fontsize{10.5}{12.5}\selectfont\bfseries I. Thông tin người bệnh}\par\vspace{2pt}")
    info_rows = [
        _ksoap_row("Họ và tên:", str(pinfo.get("full_name") or "").strip() or _fv("patient_name") or hc_d.get("hoVaTen")),
        _ksoap_row("Ngày sinh:", str(pinfo.get("dob") or "").strip() or _fv("dob") or hc_d.get("sinhNgay")),
        _ksoap_row("Tuổi:", str(pinfo.get("age") or "").strip() or _fv("age") or hc_d.get("tuoi")),
        _ksoap_row("Giới tính:", pat_gender),
        _ksoap_row("Số điện thoại:", str(pinfo.get("phone") or "").strip() or _fv("mobile_phone") or _fv("phone") or hc_d.get("dienThoai")),
        _ksoap_row("Địa chỉ:", str(pinfo.get("address") or "").strip() or _fv("address") or hc_d.get("diaChi")),
        _ksoap_row("Nghề nghiệp:", str(pinfo.get("occupation") or "").strip() or _fv("occupation") or _fv("job") or hc_d.get("ngheNghiep")),
        _ksoap_row("Mã bệnh nhân:", str(pinfo.get("pid") or "").strip() or _fv("pid") or header_d.get("maNguoiBenh") or header_d.get("maYT")),
    ]
    body.extend(info_rows if any(info_rows) else [r"\hspace{12pt}{\fontsize{9}{11.5}\selectfont\color{ksoapmuted} Chưa ghi nhận thông tin hành chính.}\par"])

    # II. Triệu chứng & bệnh
    body.append(r"\par\vspace{4pt}{\fontsize{10.5}{12.5}\selectfont\bfseries II. Triệu chứng \& bệnh}\par\vspace{2pt}")
    kw_rows: list[str] = []
    for key, label, _, _ in KSOAP_KEYWORD_GROUPS:
        items = [str(item).strip() for item in (keywords.get(key) or []) if str(item).strip()]
        if not items:
            continue
        fg, bg = KSOAP_PILL_STYLES.get(key, ("kwpresentfg", "kwpresentbg"))
        pills = " ".join(_ksoap_pill(item, fg, bg) for item in items)
        kw_rows.append(
            r"\noindent\hspace{12pt}\begin{tabularx}{\dimexpr\linewidth-12pt}{@{}p{20mm}@{\hspace{4pt}}X@{}}"
            rf"{{\fontsize{{8.5}}{{10.5}}\selectfont\bfseries\color{{ksoapmuted}}{_tex_escape(label)}:}} & {pills} \\"
            r"\end{tabularx}\par\vspace{1pt}"
        )
    body.extend(kw_rows or [r"\hspace{12pt}{\fontsize{9}{11.5}\selectfont\color{ksoapmuted} Chưa trích được từ khóa.}\par"])

    # III. Lời kể của người bệnh
    body.append(r"\par\vspace{5pt}{\fontsize{10.5}{12.5}\selectfont\bfseries III. Lời kể của người bệnh}\par\vspace{2pt}")
    body.append(_ksoap_row("Lý do khám:", subjective.get("chief_complaint")))

    timeline = [r for r in (subjective.get("timeline") or []) if isinstance(r, dict) and r.get("event")]
    if timeline or subjective.get("past_history"):
        body.append(_ksoap_band("Quá khứ"))
        if timeline:
            tl_rows = [r"\hspace{16pt}\begin{tabularx}{\dimexpr\linewidth-18pt}{|@{\hspace{-2.8pt}}l@{\hspace{4pt}}p{24mm}@{\hspace{4pt}}X@{}}"]
            for row in timeline:
                when = _tex_escape(str(row.get("when") or "—"))
                evt = _tex_escape(str(row.get("event") or ""))
                tl_rows.append(
                    rf"{{\fontsize{{8}}{{10}}\selectfont\color{{ksoapmuted}}$\bullet$}} & "
                    rf"{{\fontsize{{9}}{{11.5}}\selectfont\bfseries\color{{ksoapmuted}}{when}}} & "
                    rf"{{\fontsize{{9}}{{11.5}}\selectfont {evt}}} \\"
                )
            tl_rows.append(r"\end{tabularx}\par\vspace{2pt}")
            body.append("\n".join(tl_rows))
        body.append(_ksoap_row("Tiền sử khác:", subjective.get("past_history")))

    if any(subjective.get(k) for k in ("current_status", "current_medications", "life_impact")):
        body.append(_ksoap_band("Hiện tại"))
        body.append(_ksoap_row("Tình trạng đau:", subjective.get("current_status")))
        body.append(_ksoap_row("Thuốc đang dùng:", subjective.get("current_medications")))
        body.append(_ksoap_row("Ảnh hưởng sống:", subjective.get("life_impact")))

    # IV. Thăm khám & cận lâm sàng
    body.append(r"\par\vspace{5pt}{\fontsize{10.5}{12.5}\selectfont\bfseries IV. Thăm khám \& cận lâm sàng}\par\vspace{2pt}")
    objective = str(summary.get("objective") or "").strip()
    if objective:
        body.append(
            r"\noindent\hspace{12pt}\parbox{\dimexpr\linewidth-12pt}"
            rf"{{\fontsize{{9}}{{11.5}}\selectfont {_tex_escape(objective, allow_newlines=True)}}}\par"
        )
    else:
        body.append(r"\hspace{12pt}{\fontsize{9}{11.5}\selectfont\color{ksoapmuted} Chưa ghi nhận dữ kiện thăm khám khách quan trong buổi khám.}\par")

    # V. Nhận định của bác sĩ
    body.append(r"\par\vspace{5pt}{\fontsize{10.5}{12.5}\selectfont\bfseries V. Nhận định của bác sĩ}\par\vspace{2pt}")
    a_rows = [
        _ksoap_row(label, assessment.get(key))
        for key, label in (("diagnosis", "Chẩn đoán:"), ("reasoning", "Căn cứ:"), ("ruled_out", "Đã loại trừ:"))
    ]
    body.extend(a_rows if any(a_rows) else [r"\hspace{12pt}{\fontsize{9}{11.5}\selectfont\color{ksoapmuted} Chưa ghi nhận nhận định của bác sĩ.}\par"])

    # VI. Kế hoạch
    body.append(r"\par\vspace{5pt}{\fontsize{10.5}{12.5}\selectfont\bfseries VI. Kế hoạch}\par\vspace{2pt}")
    steps = [step for step in (summary.get("plan") or []) if isinstance(step, dict) and step.get("step")]
    if steps:
        for index, step in enumerate(steps, 1):
            cond = str(step.get("condition") or "").strip()
            cond_tex = rf"\par{{\fontsize{{8.5}}{{10.5}}\selectfont\itshape\color{{ksoapmuted}} Điều kiện: {_tex_escape(cond)}}}" if cond else ""
            body.append(
                r"\noindent\hspace{12pt}\begin{tabularx}{\dimexpr\linewidth-12pt}{@{}p{5mm}@{\hspace{2pt}}X@{}}"
                rf"{{\fontsize{{9}}{{11.5}}\selectfont\bfseries {index}.}} & "
                rf"{{\fontsize{{9}}{{11.5}}\selectfont {_tex_escape(step['step'])}{cond_tex}}} \\"
                r"\end{tabularx}\par\vspace{1pt}"
            )
    else:
        body.append(r"\hspace{12pt}{\fontsize{9}{11.5}\selectfont\color{ksoapmuted} Chưa ghi nhận kế hoạch điều trị.}\par")

    note = "Trang tổng hợp do AI sinh từ hội thoại và bệnh án, chưa thay thế nhận định của bác sĩ — cần rà soát trước khi sử dụng."
    if summary.get("generated_at"):
        note += f" Sinh lúc: {str(summary['generated_at']).replace('T', ' ')}."
    body.append(
        r"\par\vspace{6pt}\noindent{\color{ksoapbandbd}\hrule height 0.5pt\vspace{3pt}}"
        rf"{{\fontsize{{8}}{{9.5}}\selectfont\itshape\color{{ksoapmuted}} {_tex_escape(note)}\par}}"
    )
    return "\n".join(part for part in body if part)


def build_ksoap_latex(
    summary: dict, data: dict, *, code: str, hospital: str, subtitle: str = "", numbered: bool = True,
) -> str:
    return _document(build_ksoap_body(summary, data, hospital=hospital, subtitle=subtitle), code, numbered)


def _table(headers: tuple, rows: list, widths: tuple = ()) -> str:
    widths = widths or (1 / len(headers),) * len(headers)
    columns = "".join(
        rf">{{\raggedright\arraybackslash}}p{{\dimexpr{width:.5f}\linewidth-2\tabcolsep-2\arrayrulewidth\relax}}|"
        for width in widths
    )
    header = " & ".join(rf"\textbf{{{_tex_escape(title)}}}" for title in headers)
    lines = [rf"\begin{{longtable}}{{|{columns}}}", rf"\hline\rowcolor{{tblgray}} {header} \\ \hline\endhead"]
    for row in rows:
        lines.append(" & ".join(_tex_escape(cell, allow_newlines=True) for cell in row) + r" \\ \hline")
    return "\n".join([*lines, r"\end{longtable}"])


def _build_page_1(data: dict, _: set[Path]) -> list[str]:
    return [
        r"\aformtitle{BỆNH ÁN ĐAU}{PAIN RECORD}",
        _dot_row(data, "physician_name", "Bác sỹ điều trị đau", "Pain Clinic Physician"),
        _dot_row(data, "patient_name", "Người bệnh", "Patient"),
        _dot_row(data, "pid", "Mã người bệnh", "PID"),
        _dot_row(data, "main_syndrome", "Hội chứng chính", "Main syndrome"),
        _pair_row([
            ("Ngày khám đầu", "Date of first Visit", _text_value(data, "date_of_first_visit")),
            ("Điều dưỡng", "Nurse", _text_value(data, "nurse_name")),
        ]),
        _asection("THÔNG TIN NGƯỜI BỆNH", "PATIENT INFORMATION:"),
        _pair_row([
            ("Ngày sinh", "Date of Birth", _text_value(data, "dob")),
            ("Tuổi", "Age", _text_value(data, "age")),
            ("Giới tính", "Gender", _text_value(data, "gender")),
        ]),
        _dot_row(data, "address", "Địa chỉ", "Address"),
        _pair_row([
            ("Đất nước", "Country", _text_value(data, "country")),
            ("Quốc tịch", "Nationality", _text_value(data, "nationality")),
        ]),
        _pair_row([
            ("Email", "", _text_value(data, "email")),
            ("ĐT nhà", "Home No", _text_value(data, "home_phone")),
        ]),
        _pair_row([
            ("ĐT nơi làm việc", "Work No", _text_value(data, "work_phone")),
            ("Di động", "Mobile No", _text_value(data, "mobile_phone")),
        ]),
        _dot_row(data, "job", "Nghề nghiệp", "Job"),
        _dot_row(data, "seen_doctor_before", "Bạn đã khám bác sĩ bao giờ chưa", "Have you seen/ seeing a doctor?"),
        _dot_row(data, "doctor_name_specialty", "Nếu có, tên và chuyên ngành của bác sĩ", "If yes, Name of Doctor and Specialty"),
        _dot_row(data, "marital_status", "Tình trạng hôn nhân", "Marital Status"),
        _dot_row(data, "num_kids", "Bạn có bao nhiêu người con", "How many kids do you have?"),
        _dot_row(data, "is_working", "Bạn có đang công tác không", "Are you working?"),
        _dot_row(data, "occupation", "Nghề nghiệp", "Occupation"),
        _dot_row(
            data,
            "stop_working_due_to_pain",
            "Nếu không còn công tác, bạn đã ngừng công tác vì lý do đau hay bệnh lý nào không",
            "If not working, did you stop because of your pain/illness?",
        ),
        _dot_row(data, "chronic_diseases", "Bạn có bệnh lý mạn tính nào không", "Do you have any chronic diseases?"),
        _dot_row(data, "physical_disability", "Bạn có bị khuyết tật không", "Any physical disability?"),
    ]


def _build_page_2(data: dict, _: set[Path]) -> list[str]:
    return [
        _asection("TIỀN SỬ BỆNH", "ANTECEDENTS/ASSOCIATED DISEASES"),
        _asection("DỊ ỨNG", "ALLERGIES"),
        r"\textbf{Bạn có bị dị ứng không? (Thuốc, nhựa cao su, i-ốt...)}\par",
        _dot_row(data, "allergies", "Do you have any allergies? (Medicines, latex, iodine...)", "", bold_vi=False),
        _asection("PHẪU THUẬT", "SURGERY"),
        r"\textbf{Những can thiệp phẫu thuật bạn đã từng làm, thời gian nào?}\par",
        _dot_row(data, "past_surgical_interventions", "List the surgical interventions you had in the past with the date?", "", bold_vi=False),
        r"\textbf{Biến chứng trong và sau phẫu thuật}\par",
        _dot_row(data, "surgical_complications", "Any complication during or after surgery", "", bold_vi=False),
        _asection("THUỐC", "MEDICAL"),
        r"\textbf{Liệt kê những bệnh lý khác đã từng mắc phải ngoài những bệnh lý từ nhỏ (trầm cảm, bệnh khác ...)}\par",
        r"\textit{List the different diseases you have had outside of childhood illnesses: (depression, others...)}\par",
        _dot_lines(_text_value(data, "non_childhood_diseases"), 1),
        r"\vspace{3pt}\textbf{Liệt kê tất cả các bệnh lý đang điều trị (hen, tiểu đường, tăng huyết áp ...)}\par",
        r"\textit{List all the illnesses/disease you are treated for: (asthma, diabetes, hypertension...)}\par",
        _dot_lines(_text_value(data, "current_treated_diseases"), 1),
        _asection("ĐIỀU TRỊ", "TREATMENTS"),
        r"\textbf{Tên thuốc và liều dùng/ \textit{List and dosage}:}\par",
        _dot_lines(_text_value(data, "medications_and_dosage"), 1),
        r"\vspace{2pt}\textbf{Bạn có đang dùng thuốc chống đông không? (Đường uống hay tiêm)}\par",
        _dot_row(data, "under_anticoagulants", "Are you under anti coagulants? (Oral or injectable)", "", bold_vi=False),
        _pair_row([
            ("Thuốc", "Medication", _text_value(data, "anticoagulant_name")),
            ("Liều dùng", "Dosage", _text_value(data, "anticoagulant_dosage")),
        ]),
        _dot_row(data, "anticoagulant_reason", "Lý do điều trị", "Reason of this treatment"),
        r"\vspace{2pt}\textbf{Bạn có đang dùng thuốc chống ngưng tập tiểu cầu không?}\par",
        _dot_row(data, "under_antiplatelet", "Are you under anti platelet?", "", bold_vi=False),
        _pair_row([
            ("Thuốc", "Medication", _text_value(data, "antiplatelet_name")),
            ("Liều dùng", "Dosage", _text_value(data, "antiplatelet_dosage")),
        ]),
        _dot_row(data, "antiplatelet_reason", "Lý do điều trị", "Reason of this treatment"),
        _asection("CƠN ĐAU", "PAIN"),
        r"\textbf{Theo bạn, những nguyên nhân dẫn đến cơn đau của bạn là gì ?}\par",
        _dot_row(data, "patient_causes", "List according to you the cause(s) of your pain?", "", bold_vi=False),
        r"\vspace{2pt}\textbf{Liệt kê các phương pháp điều trị đau hiệu quả bạn từng sử dụng, thời gian và hiệu quả như thế nào}\par",
        r"\textit{List all the treatments you have benefited for your pain with date and effect:}\par",
        _dot_lines(_text_value(data, "benefited_treatments"), 1),
        r"\vspace{2pt}\textbf{Liệt kê những xét nghiệm cận lâm sàng bạn từng làm liên quan đến cơn đau và kết quả}/ "
        r"\textit{List all the explorations you already made for your pain (MRI, scanner, blood tests...) and results:}\par",
        _dot_lines(_text_value(data, "explorations_and_results"), 1),
    ]


def _build_page_3(data: dict, _: set[Path]) -> list[str]:
    onset_items = [
        ("suddenly", "Đột ngột", "Suddenly"),
        ("spontaneously", "Tự phát", "Spontaneously"),
        ("progressive", "Từ từ", "Progressive"),
        ("trigger", "Nhói", "Trigger"),
    ]
    desc_items = [
        ("beating", "Đau như cú đấm", "Beating"),
        ("crushed", "Đau thắt", "Crushed"),
        ("burning", "Đau bỏng rát", "Burning"),
        ("tingling", "Đau râm ran", "Tingling"),
        ("stabbing", "Đau như dao đâm", "Stabbing"),
        ("radiating", "Đau lan tỏa", "Radiating"),
        ("cramps", "Đau như chuột rút", "Cramps"),
        ("electric_shock", "Cảm giác điện giật", "Electric shock"),
        ("scratching", "Ngứa", "Scratching"),
        ("clenching", "Đau thắt", "Clenching"),
        ("slenderness", "Đau âm ỉ", "Slenderness"),
        ("pins_and_needles", "Đau như kim châm", "Pins and needles"),
    ]
    aggravating_items = [
        ("mechanical", "Cơ học", "Mechanical"),
        ("movement", "Cử động", "Movement"),
        ("walking", "Đi bộ", "Walking"),
        ("distance", "Khoảng cách", "Distance"),
        ("positional", "Tư thế", "Positional"),
        ("standing", "Đứng", "Standing"),
        ("lying", "Nằm", "Lying"),
        ("sitting", "Ngồi", "Sitting"),
        ("skin_contact", "Tiếp xúc da", "Skin contact"),
        ("simple_contact", "Tiếp xúc đơn thuần", "Simple contact"),
        ("local_cold", "Tiếp xúc lạnh", "Local cold"),
        ("local_heat", "Tiếp xúc nóng", "Local heat"),
        ("other_factors", "Các yếu tố khác", "Other factors"),
        ("fatigue", "Mệt mỏi", "Fatigue"),
        ("stress", "Căng thẳng", "Stress"),
        ("others", "Khác", "Others"),
    ]

    def intensity_row(chk_key: str, vi: str, en: str, min_k: str, max_k: str) -> str:
        min_v = _text_value(data, min_k)
        max_v = _text_value(data, max_k)
        min_tex = rf"\filledval{{{_tex_escape(min_v)}}}" if min_v else r"\hspace{1.2em}"
        max_tex = rf"\filledval{{{_tex_escape(max_v)}}}" if max_v else r"\hspace{1.2em}"
        return (
            rf"{_chk_item(vi, en, _bool_value(data, chk_key))}: \hfill "
            rf"nhỏ nhất/ \textit{{minimal}}: [ {min_tex} ] \quad lớn nhất/ \textit{{maximal}}: [ {max_tex} ]\par"
        )

    prov_v = _dot_val(_text_value(data, "provocated_cause"))
    spon_v = _dot_val(_text_value(data, "spontaneous_daytime"))
    return [
        _asection("BỆNH SỬ ĐAU", "HISTORY OF THE PAIN"),
        _pair_row([
            ("Ngày bắt đầu", "Start Date", _text_value(data, "start_date")),
            ("Ngày bắt đầu tăng đau", "Aggravation Date", _text_value(data, "aggravation_date")),
        ]),
        _pair_row([
            ("Vị trí ban đầu", "Primary Location", _text_value(data, "primary_location")),
            ("Vị trí lan tỏa", "Extension", _text_value(data, "extension")),
        ]),
        r"\vspace{3pt}" + _grid_checkboxes(onset_items, data, cols=4),
        _dot_row(data, "evolution", "Sự tiến triển", "Evolution"),
        _asection("MIÊU TẢ CƠN ĐAU HIỆN TẠI", "DESCRIPTION OF THE CURRENT PAIN"),
        r"\textbf{Từ dành cho người bệnh/ \textit{Terms used by the patient}:}\par\vspace{2pt}",
        _grid_checkboxes(desc_items, data, cols=3, font_cmd=r"\footnotesize"),
        r"\par\vspace{6pt}{\small\textbf{Sự xuất hiện và cường độ đau (0 đến 10, 0 = không đau, 10 = đau nhiều nhất)}/ "
        r"\textit{Terms of appearance and intensity of the pain (0=no pain, 10=worst pain)}}\par\vspace{3pt}",
        intensity_row("continuous_pain", "Đau liên tục", "Continuous pain", "continuous_pain_min", "continuous_pain_max"),
        intensity_row("intermittent_pain", "Đau từng hồi", "Intermittent pain", "intermittent_pain_min", "intermittent_pain_max"),
        intensity_row("pain_by_crisis", "Đau theo cơn", "Pain by crisis", "pain_by_crisis_min", "pain_by_crisis_max"),
        rf"{_chk_item('Đau do kích thích', 'Provocated pain', _bool_value(data, 'provocated_pain'))} - Nguyên nhân/ \textit{{Cause}}: {prov_v}\par",
        rf"{_chk_item('Cơn đau tự phát', 'Spontaneous pain', _bool_value(data, 'spontaneous_pain'))} - Ban ngày/ \textit{{Day time}}: {spon_v}\par",
        _dot_row(data, "type_of_activity", "Loại hoạt động", "Type of activity"),
        r"\par\vspace{6pt}\textbf{Loại hoạt động/ \textit{Factors aggravating pain}:}\par\vspace{3pt}",
        _grid_checkboxes(aggravating_items, data, cols=4, font_cmd=r"\footnotesize"),
    ]


def _build_page_4(data: dict, _: set[Path]) -> list[str]:
    rows = [
        ("family_activities", "Sinh hoạt gia đình", "Family activities"),
        ("personal_leisure", "Sinh hoạt cá nhân", "Personal leisure activities"),
        ("social_relations", "Hoạt động xã hội và các mối quan hệ", "Social and relational activities"),
        ("work", "Công việc", "Work"),
        ("character_irritability", "Tính cách (dễ bị kích động)", "Character (irritability)"),
        ("cognitive_concentration", "Chức năng nhận thức (sự tập trung)", "Cognitive functions (concentration)"),
        ("sleep", "Giấc ngủ", "Sleep"),
        ("mood", "Tâm trạng", "Mood"),
        ("loss_of_body_function", "Có suy giảm chức năng nào của cơ thể không", "Is there a loss of body function"),
        ("loss_of_autonomy", "Có mất tự chủ không (không thể lái xe?)", "Is there a loss of autonomy (cannot drive?)"),
        ("loss_of_social_participation", "Có mất khả năng tham gia các hoạt động xã hội không?", "Is there a loss of participation in social life?"),
        ("patient_environment", "Môi trường của người bệnh", "Environment of the patient"),
        ("work_conditions_aggravate", "Điều kiện làm việc có làm cơn đau trầm trọng hơn không?", "Does working conditions influence aggravating pain?"),
        ("financial_compensation", "Điều trị đau có được bồi thường về tài chính không?", "Is there any financial procedure compensation?"),
    ]
    lines = [
        _asection("CUỘC SỐNG HÀNG NGÀY", "DAILY LIFE"),
        r"\textbf{Tác động của cơn đau lên/ \textit{Impact of pain on}:}\par\vspace{4pt}",
        r"{\renewcommand{\arraystretch}{1.42}\noindent\begin{tabularx}{\linewidth}{@{}X c@{}}",
    ]
    for key, vi, en in rows:
        val_tex = _dot_val(_text_value(data, key))
        box = _chk_box(_bool_value(data, key))
        lines.append(rf"{_bi(vi, en)} {val_tex} & {box} \\")
    lines.append(r"\end{tabularx}}\par")
    return lines


def _vas_scale_table(selected_val: str) -> str:
    try:
        chosen = int(float(selected_val)) if selected_val != "" else -1
    except ValueError:
        chosen = -1
    cells = []
    for n in range(11):
        if n == chosen:
            cells.append(rf"\cellcolor{{inkblue}}\textcolor{{white}}{{\textbf{{{n}}}}}")
        else:
            cells.append(str(n))
    col_spec = "|".join([r">{\centering\arraybackslash}X"] * 11)
    return (
        r"\noindent\begin{tabularx}{\linewidth}{|" + col_spec + r"|}" + "\n"
        r"\hline" + "\n"
        + " & ".join(cells) + r" \\ \hline" + "\n"
        r"\multicolumn{5}{|l}{\small Không đau/ \textit{None}} & & \multicolumn{5}{r|}{\small Đau nhiều nhất/ \textit{Max}} \\ \hline" + "\n"
        r"\end{tabularx}\par\medskip"
    )


def _build_page_5(data: dict, _: set[Path]) -> list[str]:
    v_now = _text_value(data, "vas_now", "vas_current", "vas_score")
    v_max = _text_value(data, "vas_strongest_4weeks", "vas_max")
    v_avg = _text_value(data, "vas_average_4weeks", "vas_min")

    marker_tex = ""
    try:
        if v_now != "":
            ratio = min(max(float(v_now) / 10.0, 0.0), 1.0)
            marker_tex = rf"\node[inkblue,font=\small\bfseries,above] at ({ratio:.3f}*7.5cm, 0.05) {{$\times$ ({_tex_escape(v_now)})}};"
    except ValueError:
        pass

    scale_line = (
        r"\par\vspace{10pt}\noindent\begin{tabularx}{\linewidth}{@{}p{24mm} >{\centering\arraybackslash}X p{36mm}@{}}"
        r"\textbf{Không đau}\newline \textit{No pain} & "
        r"\begin{tikzpicture}[baseline=-0.3ex]"
        r"\draw[line width=0.8pt] (0,0) -- (7.5,0);"
        + marker_tex
        + r"\end{tikzpicture} & "
        r"\raggedleft\textbf{Mức đau cao nhất có thể}\newline \textit{Maximum imaginable pain}"
        r"\end{tabularx}"
    )

    return [
        r"\aformtitle{ĐO CƯỜNG ĐỘ ĐAU}{MEASURING THE INTENSITY OF PAIN}",
        r"{\centering\textbf{Thước đo/ \textit{Scale 1}: Thang điểm cường độ đau dạng nhìn (VAS)/ \textit{Visual Analog Scale (VAS)}}\par}\vspace{6pt}",
        r"\noindent\fbox{\parbox{\dimexpr\linewidth-2\fboxsep-2\fboxrule}{\small "
        r"Chúng tôi khuyên bạn nên sử dụng thang điểm để giúp bạn đo mức độ đau\par"
        r"\textit{We advise you to use a pain thermometer to help you measure the intensity of the pain:}\par\vspace{2pt}"
        r"Cường độ đau có thể xác định bằng đường thẳng như ví dụ dưới đây\par"
        r"\textit{Pain intensity can be defined with a line like the one in the example below:}\par\vspace{2pt}"
        r"Một đầu thể hiện «mức đau cao nhất có thể», điểm đau càng lệch về đầu này cơn đau càng nhiều\par"
        r"\textit{One extremity shows the «maximum imaginable pain», more the line is near to the end, your pain is worse.}\par\vspace{2pt}"
        r"Một đầu khác thể hiện mức «không đau», nếu điểm đau càng lệch về đầu này cơn đau càng ít\par"
        r"\textit{The other extremity shows that there is «no pain», if the line is near to the start, it means you do not feel any pain.}"
        + scale_line
        + r"}}\par\bigskip",
        r"\textbf{Bạn cảm thấy cơn đau hiện tại như thế nào?}\par\textit{How would you assess your pain now, at this moment?}\par\vspace{3pt}",
        _vas_scale_table(v_now),
        r"\textbf{Cơn đau nhiều nhất trong 4 tuần qua như thế nào?}\par\textit{How strong was the strongest pain during the past 4 weeks?}\par\vspace{3pt}",
        _vas_scale_table(v_max),
        r"\textbf{Trung bình các cơn đau trong 4 tuần qua như thế nào?}\par\textit{How strong was the pain during the past 4 weeks on average?}\par\vspace{3pt}",
        _vas_scale_table(v_avg),
    ]


def _build_page_6(data: dict, _: set[Path]) -> list[str]:
    counts = [0] * 6
    has_data = False
    blocks: list[str] = [
        r"{\fontsize{7.8}{9.2}\selectfont\renewcommand{\arraystretch}{1.0}\setlength{\tabcolsep}{3pt}\setlength{\parskip}{0.5pt}",
    ]
    col_headers = " & ".join(
        rf"\textbf{{{_tex_escape(vi)}}}\newline \textit{{{_tex_escape(en)}}}" for vi, en in P6_HEADERS
    )
    col_spec = "|".join([r">{\centering\arraybackslash}X"] * 6)

    for q_idx, (q_vi, q_en) in enumerate(P6_QUESTIONS, 1):
        val_str = _text_value(data, f"p6_q{q_idx}")
        sel = -1
        if val_str != "":
            try:
                sel = int(float(val_str))
                if 0 <= sel <= 5:
                    counts[sel] += 1
                    has_data = True
            except ValueError:
                pass
        row_cells = [
            r"\color{inkblue}\chkfilled" if col == sel else r"\chkhollow"
            for col in range(6)
        ]
        blocks.append(
            rf"\noindent\textbf{{{_tex_escape(q_vi)}}} / \textit{{{_tex_escape(q_en)}}}\par\vspace{{1pt}}"
            r"\noindent\begin{tabularx}{\linewidth}{|" + col_spec + r"|}\hline"
            r"\rowcolor{tbltint} " + col_headers + r" \\ \hline "
            + " & ".join(row_cells) + r" \\ \hline\end{tabularx}\par\vspace{2pt}"
        )

    total_calc = sum(counts[c] * c for c in range(6))
    p6_score = _text_value(data, "p6_score") or (str(total_calc) if has_data else "")
    blank_slot = r"\hspace{0.7em}"
    mult_parts = [
        f"{counts[c] if has_data else blank_slot} $\\times$ {c} = {counts[c] * c if has_data else blank_slot}"
        for c in range(6)
    ]
    score_display = rf"\filledval{{{_tex_escape(p6_score)}}}" if p6_score else r"\hspace{1.8em}"
    blocks.append(
        r"\vspace{2pt}\noindent\textbf{Bác sỹ điền/ \textit{To be filled out by the physician}}\par\vspace{2pt}"
        r"\noindent\fbox{\parbox{\dimexpr\linewidth-2\fboxsep-2\fboxrule}{\footnotesize "
        + r" \hfill ".join(mult_parts)
        + rf" \hfill \vrule width 0.5pt \hspace{{6pt}}\textbf{{Điểm/Score:}} [ {score_display} ]"
        r"}}"
        r"}\par"
    )
    return blocks


def _build_page_7(data: dict, assets: set[Path]) -> list[str]:
    chosen = _text_value(data, "pain_course_option", "pain_course")
    courses = [
        ("course_1", "1", "+0", "Đau từng cơn nhẹ, trên nền đau liên tục", "Persistent pain with slight fluctuations"),
        ("course_2", "2", "-1", "Đau từng cơn rõ rệt, trên nền đau liên tục", "Persistent pain with pain attacks"),
        ("course_3", "3", "+1", "Đau từng cơn rõ rệt, trên nền không đau", "Pain attacks without pain between them"),
        ("course_4", "4", "+1", "Đau tăng giảm liên tục", "Pain attacks with pain between"),
    ]
    course_cells = []
    for key, idx, pts, vi, en in courses:
        is_sel = chosen in {key, idx} or _bool_value(data, key)
        img = _asset(assets, f"pain_course_{idx}", "width=24mm,height=11mm,keepaspectratio")
        course_cells.append(
            rf"{{\centering {_chk_box(is_sel)} \textbf{{{pts}}}\par\vspace{{3pt}}"
            rf"{img}\par\vspace{{3pt}}"
            rf"\textbf{{{_tex_escape(vi)}}}\par\textit{{\color{{ksoapmuted}} {_tex_escape(en)}}}\par}}"
        )

    score_str = _text_value(data, "pain_scale_score")
    score_display = rf"\filledval{{{_tex_escape(score_str)}}}" if score_str else r"\underline{\hspace{2.5em}}"
    marker_tikz = ""
    try:
        if score_str != "":
            s_val = min(38.0, max(0.0, float(score_str)))
            marker_tikz = (
                rf"\fill[inkblue] ([xshift=-3pt,yshift=8pt]{s_val:.2f}, 0) -- "
                rf"([xshift=3pt,yshift=8pt]{s_val:.2f}, 0) -- ([yshift=2pt]{s_val:.2f}, 0) -- cycle;"
                rf"\filldraw[fill=kwpresentfg,draw=white,line width=0.5pt] ({s_val:.2f}, 0) circle (2.4pt);"
            )
    except ValueError:
        pass

    ruler_tikz = (
        r"\begin{tikzpicture}[x=\dimexpr(\linewidth-5mm)/38\relax, y=1cm]"
        r"\draw[line width=0.9pt] (0,0) -- (38, 0);"
        r"\foreach \i in {0,1,...,38} {"
        r"  \draw[line width=0.6pt] (\i, -0.13) -- (\i, 0.13);"
        r"  \node[font=\fontsize{6.2}{7}\selectfont, below] at (\i, -0.14) {\i};"
        r"}"
        + marker_tikz
        + r"\end{tikzpicture}"
    )

    body_img = _asset(assets, "body_map_page7", "width=.95\\linewidth,height=62mm,keepaspectratio")
    return [
        r"\noindent\textbf{Chọn bức ảnh miêu tả chính xác nhất cảm giác đau của bạn:/ \textit{Mark the picture that best describes the course of your pain}}\par\vspace{4pt}",
        r"{\fontsize{7.5}{9}\selectfont\renewcommand{\arraystretch}{1.2}\noindent\begin{tabularx}{\linewidth}{|X|X|X|X|}\hline",
        " & ".join(course_cells) + r" \\ \hline",
        r"\end{tabularx}}\par\vspace{6pt}",
        rf"{{\centering \textbf{{Điểm/Score:}} {score_display}\par}}\vspace{{4pt}}",
        r"\noindent\fbox{\parbox{\dimexpr\linewidth-2\fboxsep-2\fboxrule}{"
        r"{\fontsize{8}{9.5}\selectfont\noindent\begin{tabularx}{\linewidth}{|p{0.29\linewidth}|>{\centering\arraybackslash}p{0.38\linewidth}|>{\centering\arraybackslash}X|}\hline"
        r"\rowcolor{tbltint}\centering \textbf{Đau cảm thụ}/ \textit{Nociceptive} & \textbf{Chưa xác định}/ \textit{Unclear} & \textbf{Đau thần kinh}/ \textit{Neuropathic} \\ \hline"
        r"\end{tabularx}}\par\vspace{4pt}"
        r"{\centering " + ruler_tikz + r"\par}\vspace{2pt}"
        r"{\fontsize{7.2}{8.5}\selectfont\noindent\begin{tabularx}{\linewidth}{@{}p{0.31\linewidth} >{\centering\arraybackslash}p{0.39\linewidth} >{\raggedleft\arraybackslash}X@{}}"
        r"Không có yếu tố đau thần kinh (< 15\%)/ \textit{A neuropathic pain component is unlikely} & "
        r"Kết quả không rõ ràng. Có thể có đau thần kinh/ \textit{Result is ambiguous, component can be present} & "
        r"Có yếu tố đau thần kinh (> 90\%)/ \textit{A neuropathic pain component is likely} \\"
        r"\end{tabularx}}"
        r"}}\par\vspace{6pt}",
        r"{\centering " + body_img + r"\par}" if body_img else "",
    ]


def _build_page_8(data: dict, _: set[Path]) -> list[str]:
    def dn4_row(key: str, vi: str, en: str) -> str:
        return rf"\hspace{{10pt}}{_chk_item(vi, en, _bool_value(data, key))}\par"

    dn4_score = _text_value(data, "dn4_score")
    score_tex = rf"\filledval{{{_tex_escape(dn4_score)}}}" if dn4_score else r"\hspace{1.5em}"
    return [
        r"\aformtitle{CÂU HỎI DN4/ \textit{QUESTIONNAIRE DN4}}{(Chọn 1 câu trả lời cho mỗi câu hỏi dưới đây/ \textit{Choose one answer for each of these questions})}",
        _asection("Thu thập thông tin người bệnh", "Patient Interrogation:"),
        r"\textbf{Câu hỏi 1: Cơn đau hiện tại giống một hay nhiều tính chất nào dưới đây?}\par"
        r"\textit{Question 1: Does the pain present one or more of these characteristics?}\par\vspace{2pt}",
        dn4_row("dn4_burning", "Nóng rát", "Burning"),
        dn4_row("dn4_painful_cold", "Cảm giác đau lạnh", "Painful cold feeling"),
        dn4_row("dn4_electric_shocks", "Cảm giác điện giật", "Electric shock"),
        r"\vspace{6pt}\textbf{Câu hỏi 2: Cơn đau cùng vị trí có liên quan đến những cảm giác dưới đây không?}\par"
        r"\textit{Question 2: Is the pain in the same area related to one or more of the following?}\par\vspace{2pt}",
        dn4_row("dn4_pins_needles", "Đau như kim châm", "Pins and needles"),
        dn4_row("dn4_tingling", "Đau râm ran", "Tingling"),
        dn4_row("dn4_numbness", "Tê bì", "Numbness"),
        dn4_row("dn4_itching", "Ngứa", "Itching"),
        _asection("Kiểm tra người bệnh: bác sĩ đánh giá", "Examination of the patient: feel by the physician"),
        r"\textbf{Câu hỏi 3: Đau nhiều tại vị trí được kiểm tra hay không?}\par"
        r"\textit{Question 3: Is the pain located to an area where the exam is evident?}\par\vspace{2pt}",
        dn4_row("dn4_hypoesthesia_touch", "Tact hypoesthesia / Mất cảm giác khi tiếp xúc", ""),
        dn4_row("dn4_hypoesthesia_prick", "Prick hypoesthesia / Mất cảm giác khi chích kim", ""),
        r"\vspace{6pt}\textbf{Câu hỏi 4: Cơn đau có tăng lên khi?}\par"
        r"\textit{Question 4: Does the pain increase by?}\par\vspace{2pt}",
        dn4_row("dn4_brushing", "Cọ xát", "The rubbing"),
        r"\par\vspace{16pt}\noindent\hrule height 0.7pt\vspace{6pt}"
        rf"\noindent\textbf{{Tổng điểm/ Patient Score:}}\hfill \textbf{{{score_tex} / 10}}\par",
    ]


def _build_page_9(data: dict, _: set[Path]) -> list[str]:
    return [
        r"\aformtitle{TIÊU CHUẨN CHẨN ĐOÁN HỘI CHỨNG ĐAU VÙNG PHỨC TẠP BUDAPEST}{BUDAPEST CRITERIA FOR COMPLEX REGIONAL PAIN SYNDROME DIAGNOSIS}",
        r"{\small Hội chứng đau vùng phức tạp là đau liên tục không bị ảnh hưởng bởi các tác nhân kích thích. "
        r"Người bệnh cần có ít nhất 1 triệu chứng ở 3 trong 4 mục dưới đây:\par"
        r"\textit{CRPS is defined as continuing pain disproportionate to any inciting event. A patient must have at least 1 symptom in 3 of the 4 following categories:}}\par\vspace{6pt}",
        r"\textbf{1. Cảm giác - \textit{Sensory}:}\par\vspace{2pt}",
        rf"\hspace{{10pt}}{_chk_item('Loạn cảm đau', 'Allodynia', _bool_value(data, 'crps_allodynia'))}\par",
        r"\hspace{10pt}{\small\color{ksoapmuted}(khi chạm nhẹ và/hoặc nhạy cảm với nhiệt độ và/hoặc áp lực cơ thể sâu và/hoặc vận động khớp)\\"
        r"\hspace*{10pt}\textit{(to light touch and/or temperature sensation and/or deep somatic pressure and/or joint movement)}}\par",
        r"\hspace{10pt}\textbf{Và/ hoặc - \textit{and/ or}}\par",
        rf"\hspace{{10pt}}{_chk_item('Tăng cảm giác đau (châm kim)', 'Hyperalgesia (to pinprick)', _bool_value(data, 'crps_hyperalgesia'))}\par\vspace{{6pt}}",
        r"\textbf{2. Vasomotor - \textit{Vận mạch}:}\par\vspace{2pt}",
        rf"\hspace{{10pt}}{_chk_item('Nhiệt độ da khác nhau (> 1°C) và/hoặc thay đổi màu sắc da không đồng nhất', 'Differences in skin temperature (> 1°C) and/or skin colour changes', _bool_value(data, 'crps_skin_temp_diff'))}\par",
        rf"\hspace{{10pt}}{_chk_item('Khác biệt màu da ở các bên cơ thể khác nhau', 'Differences in skin colouration between different sides', _bool_value(data, 'crps_skin_colour_diff'))}\par",
        rf"\hspace{{10pt}}{_chk_item('Thay đổi màu da', 'Skin colour changes', _bool_value(data, 'crps_skin_colour_diff'))}\par\vspace{{6pt}}",
        r"\textbf{3. Bài tiết mồ hôi/ Phù nề - \textit{Sudomotor/ Oedema}:}\par\vspace{2pt}",
        rf"\hspace{{10pt}}{_chk_item('Hai bên cơ thể sưng nề khác nhau', 'Changes of Asymmetry in swelling', _bool_value(data, 'crps_swelling_asymmetry'))}\par",
        rf"\hspace{{10pt}}{_chk_item('Hai bên cơ thể toát mồ hôi khác nhau', 'Changes of Asymmetry in sweating', _bool_value(data, 'crps_sweating_asymmetry'))}\par\vspace{{6pt}}",
        r"\textbf{4. Vận động/ Dinh dưỡng - \textit{Motor/ Trophic}:}\par\vspace{2pt}",
        rf"\hspace{{10pt}}{_chk_item('Hạn chế vận động', 'Decreased range of movement', _bool_value(data, 'crps_decreased_movement'))}\par",
        rf"\hspace{{10pt}}{_chk_item('Triệu chứng vận động (rùng mình, yếu ớt, rối loạn trương lực,...)', 'Motor symptoms', _bool_value(data, 'crps_motor_symptoms'))}\par",
        rf"\hspace{{10pt}}{_chk_item('Thay đổi về tóc, da, móng tay chân (dinh dưỡng)', 'Changes in hair, skin, nails (Trophic)', _bool_value(data, 'crps_trophic_changes'))}\par",
        r"\par\vspace{16pt}\noindent\hrule height 0.7pt\vspace{6pt}"
        rf"\noindent\textbf{{Tiêu chuẩn Budapest/ \textit{{Budapest criteria}}:}}\hfill "
        + _chk_item("CÓ", "YES", _bool_value(data, "budapest_yes"))
        + r"\qquad "
        + _chk_item("KHÔNG", "NO", _bool_value(data, "budapest_no"))
        + r"\par",
    ]


def _render_beck_groups(data: dict, groups: tuple[tuple[str, tuple[tuple[str, str], ...]], ...]) -> list[str]:
    lines = [r"{\fontsize{8.5}{10}\selectfont\setlength{\parskip}{0.8pt}"]
    for letter, options in groups:
        picked = _text_value(data, f"beck_group_{letter.lower()}", f"beck_{letter.lower()}")
        lines.append(rf"\vspace{{2pt}}\textbf{{{letter}}}\par")
        for score, (vi, en) in enumerate(options):
            en_part = rf"/ \textit{{{_tex_escape(en)}}}" if en else ""
            lines.append(rf"{score} {_chk_box(picked == str(score))} {_tex_escape(vi)}{en_part}\par")
    lines.append("}")
    return lines


def _build_page_10(data: dict, _: set[Path]) -> list[str]:
    return [
        r"\aformtitle{THANG ĐÁNH GIÁ TRẦM CẢM BECK/ \textit{ECHELLE DE BECK (BDI)}}{Chọn câu trả lời đúng nhất/ \textit{Please select the best answer}}",
        *_render_beck_groups(data, BECK_PART1),
    ]


def _build_page_11(data: dict, _: set[Path]) -> list[str]:
    total_calc = 0
    has_val = False
    for letter in "abcdefghijklm":
        v = _text_value(data, f"beck_group_{letter}", f"beck_{letter}")
        if v != "":
            try:
                total_calc += int(float(v))
                has_val = True
            except ValueError:
                pass
    b_score = _text_value(data, "beck_score") or (str(total_calc) if has_val else "0")
    b_level = _text_value(data, "beck_level")
    if not b_level:
        t = total_calc if has_val else 0
        if t <= 3:
            b_level = "Không có biểu hiện trầm cảm hoặc ở mức tối thiểu"
        elif t <= 7:
            b_level = "Trầm cảm mức độ nhẹ"
        elif t <= 15:
            b_level = "Trầm cảm mức độ vừa"
        else:
            b_level = "Trầm cảm mức độ nặng"

    return [
        r"\aformtitle{THANG ĐÁNH GIÁ TRẦM CẢM BECK/ \textit{ECHELLE DE BECK (BDI)}}{Chọn câu trả lời đúng nhất/ \textit{Please select the best answer}}",
        *_render_beck_groups(data, BECK_PART2),
        r"\par\vspace{8pt}\noindent\hrule height 0.7pt\vspace{5pt}"
        rf"\noindent\hfill \textbf{{KẾT QUẢ/ RESULTS:}} Điểm: \filledval{{{_tex_escape(b_score)}}} ({_tex_escape(b_level)})\par"
        r"\noindent\hfill {\fontsize{8}{9.5}\selectfont\color{ksoapmuted} 0 đến 3: không có trầm cảm | 4 đến 7: trầm cảm nhẹ | 8 đến 15: trầm cảm vừa | $\geq$ 16: trầm cảm nặng}\par",
    ]


def _build_page_12(data: dict, assets: set[Path]) -> list[str]:
    img = _asset(assets, "dermatome_page12", "width=.95\\linewidth,height=145mm,keepaspectratio")
    return [
        r"\aformtitle{Phần bác sỹ điền}{Part to be filled by the physician}",
        _pair_row([
            ("Bác sỹ điều trị", "Physician", _text_value(data, "exam_physician", "physician_name")),
            ("Ngày", "Date", _text_value(data, "exam_date", "date_of_first_visit")),
            ("Giờ", "Time", _text_value(data, "exam_time_p12", "exam_time")),
        ]),
        r"\vspace{4pt}{\centering " + img + r"\par}" if img else "",
    ]


def _build_page_13(data: dict, assets: set[Path]) -> list[str]:
    img = _asset(assets, "lateral_page13", "width=.95\\linewidth,height=158mm,keepaspectratio")
    return [
        r"\aformtitle{Sơ đồ cảm giác toàn thân (Tư thế nghiêng)}{Full Body Sensory Profile (Lateral View)}",
        r"\vspace{4pt}{\centering " + img + r"\par}" if img else "",
    ]


def _build_page_14(data: dict, assets: set[Path]) -> list[str]:
    img = _asset(assets, "focal_page14", "width=.95\\linewidth,height=158mm,keepaspectratio")
    return [
        r"\aformtitle{Sơ đồ khám cảm giác cục bộ}{Focal Sensory Examination Maps (Face, Hands, Perineal)}",
        r"\vspace{4pt}{\centering " + img + r"\par}" if img else "",
    ]


def _build_page_15(data: dict, _: set[Path]) -> list[str]:
    keys = ("name", "date", "duration", "tolerability", "effect")
    rows = [[_text_value(data, f"treatment_{key}_{index}") for key in keys] for index in range(1, 9)]
    for r in rows:
        if all(not cell for cell in r):
            r[0] = " "
    return [
        r"\textbf{Observation/ \textit{Thông tin quan sát} :/}\par\vspace{4pt}",
        _dot_lines(_text_value(data, "clinical_synthesis", "observation_content"), 4),
        r"\par\vspace{14pt}{\small\renewcommand{\arraystretch}{1.45}"
        + _table(
            ("Điều trị / Treatments", "Ngày / Date", "Thời gian / Duration", "Khả năng thích ứng / Tolerability", "Hiệu quả / Effect"),
            rows,
            (0.24, 0.14, 0.14, 0.25, 0.23),
        )
        + "}",
    ]


def _build_page_16(data: dict, _: set[Path]) -> list[str]:
    return [
        _asection("TỔNG HỢP KẾT QUẢ", "SYNTHESIS:"),
        r"\vspace{4pt}\textbf{Chẩn đoán mức độ tổn thương dựa trên đo lường/ \textit{Topographic diagnostic of the lesion level:}}\par",
        _dot_lines(_text_value(data, "main_syndrome", "topographic_diagnostic"), 2),
        r"\vspace{6pt}\textbf{Chẩn đoán căn nguyên/ \textit{Diagnostic Etiology:}}\par",
        _dot_lines(_text_value(data, "diagnostic_etiology", "etiology_diag"), 2),
        r"\vspace{6pt}\textbf{Đau khó chịu nhất hoặc vị trí đau xác định là/ \textit{The most annoying pain or target pain:}}\par",
        _dot_lines(_text_value(data, "primary_location", "target_pain_location", "target_pain"), 2),
        _asection("Yếu tố căn nguyên", "Etiological factor:"),
        _dot_row(data, "etiological_factors", "Yếu tố căn nguyên", "Etiological factor"),
        _dot_row(data, "etio_infectious", "Nhiễm trùng", "Infectious"),
        _dot_row(data, "etio_traumatic", "Chấn thương", "Traumatic"),
        _dot_row(data, "etio_vascular", "Mạch máu", "Vascular"),
        _dot_row(data, "etio_metabolic", "Chuyển hóa", "Metabolic"),
        _dot_row(data, "etio_inflammatory", "Viêm nhiễm", "Inflammatory"),
        _dot_row(data, "etio_toxic", "Nhiễm độc", "Toxic"),
        _dot_row(data, "etio_other", "Khác", "Other"),
    ]


def _build_page_17(data: dict, _: set[Path]) -> list[str]:
    return [
        _asection("ĐIỀU TRỊ CÓ XÂM LẤN", "INVASIVE TREATMENT"),
        r"\textit{Nếu thủ thuật có xâm lấn được đề xuất/ If an invasive procedure is proposed}\par\vspace{6pt}",
        _dot_row(data, "procedure_type", "Loại thủ thuật", "Type of procedure"),
        _dot_row(data, "procedure_level", "Mức độ", "Level"),
        _dot_row(data, "block_type", "Loại block", "Type of block"),
        _dot_row(data, "procedure_side", "Side", ""),
        _dot_row(data, "icd10_code", "Mã ICD 10", ""),
        _dot_row(data, "cpt_code", "Mã CPT", ""),
        _pair_row([
            ("Ngày", "Date", _text_value(data, "procedure_date")),
            ("Giờ", "Time", _text_value(data, "procedure_time")),
        ]),
        r"\par\vspace{8pt}"
        rf"{_chk_item('Thông tin về lợi ích và nguy cơ đã được giải thích cho người bệnh', '', _bool_value(data, 'oral_benefits_risks'))}\\\textit{{\small Oral Information Benefits risks}}\par\vspace{{4pt}}"
        rf"{_chk_item('Hướng dẫn người bệnh về thủ tục nhập viện', '', _bool_value(data, 'admission_instructions'))}\\\textit{{\small Patient instructions for the admission}}\par\vspace{{4pt}}"
        rf"{_chk_item('Hướng dẫn người bệnh về giá', '', _bool_value(data, 'price_information'))}\\\textit{{\small Information concerning price}}\par\vspace{{4pt}}"
        rf"{_chk_item('Thông tin đã được ghi chép', '', _bool_value(data, 'written_information'))}\\\textit{{\small Written information}}\par",
        r"\par\vspace{16pt}{\centering\textbf{PHIẾU CAM KẾT ĐƯỢC KÝ VÀO NGÀY LÀM THỦ THUẬT}\\\textit{CONSENT WILL BE SIGNED THE DAY OF THE PROCEDURE}\par}\vspace{10pt}",
        r"\textbf{Báo cáo thủ thuật/ \textit{Procedure Report:}}\par",
        _dot_lines(_text_value(data, "procedure_report"), 3),
    ]


def _build_page_18(data: dict, _: set[Path]) -> list[str]:
    return [
        _asection("CHẨN ĐOÁN ĐỊNH HƯỚNG", "DIAGNOSTIC ORIENTATION:"),
        r"\textbf{- Đau TK ngoại biên/ \textit{Peripheral neuropathic pain:}}\par",
        rf"\hspace{{10pt}}{_chk_item('TK dưới da', 'Superficial shoot skin', _bool_value(data, 'neuro_superficial_skin'))}\quad "
        + _chk_item("Trục TK", "Troncular", _bool_value(data, "neuro_troncular")) + r"\quad "
        + _chk_item("Rễ TK", "Radicular", _bool_value(data, "neuro_radicular")) + r"\par\vspace{4pt}",
        r"\textbf{- Đau TK trung ương/ \textit{Central Neuropathic pain:}}\par",
        rf"\hspace{{10pt}}{_chk_item('Tủy sống', 'Medullar', _bool_value(data, 'neuro_medullar'))}\quad "
        + _chk_item("Cạnh tủy sống", "Supra-medullar", _bool_value(data, "neuro_supra_medullar")) + r"\par\vspace{6pt}",
        _asection("TỔNG HỢP", "SYNTHESIS:"),
        r"\textbf{Đánh giá yêu cầu của người bệnh/ \textit{Evaluation of the patient request}}\par\vspace{3pt}",
        r"- Ưu tiên của người bệnh là gì? \textit{What is the patient priority?}\par",
        _dot_lines(_text_value(data, "diag_patient_priority"), 1),
        r"\vspace{3pt}- Mức độ cải thiện chung mà người bệnh có thể chấp nhận? Tỷ lệ cải thiện\\ \textit{What level of overall improvement is he ready to accept? Percentage of amelioration:}\par",
        _dot_lines(_text_value(data, "diag_amelioration_rate"), 1),
        r"\vspace{3pt}- Thái độ của NB đối với các phương pháp điều trị đặc biệt? (Thuốc chống trầm cảm hoặc suy nhược):\\ \textit{What is his attitude regarding a specific treatment? (Antiepileptic or antidepressant):}\par",
        _dot_lines(_text_value(data, "diag_specific_attitude"), 1),
        r"\vspace{5pt}\textbf{Đề xuất kế hoạch/ \textit{Strategy proposed:}}\par",
        _dot_lines(_text_value(data, "diag_strategy", "treatment_plan"), 2),
        _dot_row(data, "diag_benefits", "Lợi ích", "Benefits"),
        _dot_row(data, "diag_success_rate", "Tỷ lệ thành công", "Success rate"),
        _dot_row(data, "diag_risks", "Nguy cơ", "Risks"),
        r"\par\vspace{8pt}\noindent\textbf{Người bệnh đồng ý/ \textit{Patient acceptance:}}\hfill "
        + _chk_item("Có", "Yes", _bool_value(data, "patient_acceptance_yes"))
        + r"\qquad "
        + _chk_item("Không", "No", _bool_value(data, "patient_acceptance_no"))
        + r"\par\vspace{10pt}",
        _pair_row([
            ("Ngày ký", "Date", _text_value(data, "doctor_signature_date")),
            ("Bác sỹ điều trị ký tên", "Doctor signature", _text_value(data, "doctor_sign_name")),
        ]),
    ]


def _build_page_19(data: dict, _: set[Path]) -> list[str]:
    lines = [
        _asection("THEO DÕI", "FOLLOW UP"),
        r"{\small\setlength{\parskip}{1.2pt}",
    ]
    for i in range(1, 7):
        lines.extend([
            _dot_row(data, f"followup_{i}_date", "Ngày", "Date"),
            _dot_row(data, f"followup_{i}_physician", "Bác sỹ điều trị", "Physician"),
            _dot_row(data, f"followup_{i}_next_step", "Bước tiếp theo", "Next step"),
            _dot_row(data, f"followup_{i}_next_app", "Lần khám tiếp theo", "Next appointment"),
            r"\vspace{2pt}\noindent{\color{footrule}\leaders\hbox to 4pt{\hss.\hss}\hfill}\par\vspace{3pt}",
        ])
    lines.append("}")
    return lines


PAGE_BUILDERS: dict[int, Callable[[dict, set[Path]], list[str]]] = {
    1: _build_page_1,
    2: _build_page_2,
    3: _build_page_3,
    4: _build_page_4,
    5: _build_page_5,
    6: _build_page_6,
    7: _build_page_7,
    8: _build_page_8,
    9: _build_page_9,
    10: _build_page_10,
    11: _build_page_11,
    12: _build_page_12,
    13: _build_page_13,
    14: _build_page_14,
    15: _build_page_15,
    16: _build_page_16,
    17: _build_page_17,
    18: _build_page_18,
    19: _build_page_19,
}


def _build_generic_pain_page(page: dict, data: dict, assets: set[Path]) -> list[str]:
    lines = [rf"\aformtitle{{{_tex_escape(page.get('page_title_vi', ''))}}}{{{_tex_escape(page.get('page_title_en', ''))}}}"]
    for section in page.get("sections", []):
        lines.append(_asection(section.get("section_title_vi", ""), section.get("section_title_en", "")))
        for field in section.get("fields", []):
            key, label = field["id"], field["label_vi"]
            if field.get("type") == "checkbox":
                lines.append(_chk_item(label, field.get("label_en", ""), _bool_value(data, key)) + r"\hspace{1em}")
            else:
                lines.append(_dot_row(data, key, label, field.get("label_en", "")))
        component = section.get("component")
        if component in DIAGRAMS:
            name, height = DIAGRAMS[component]
            graphic = _asset(assets, name, f"width=.95\\linewidth,height={height},keepaspectratio")
            if graphic:
                lines.append(r"{\centering " + graphic + r"\par}")
    return lines


def build_pain_record_latex(schema: dict, data: dict, *, summary: dict | None = None) -> tuple[str, tuple[Path, ...]]:
    meta = schema["meta"]
    facility = meta.get("facility", {})
    raw_hospital = str(facility.get("hospital_name_vi") or "").strip()
    hospital = "" if "vinmec" in raw_hospital.lower() else raw_hospital
    code = meta["form_code"]
    assets: set[Path] = set()
    sheets = []
    for page in schema["pages"]:
        pno = int(page.get("page_number") or 0)
        sheet: list[str] = []
        if hospital:
            sheet.append(rf"\textbf{{{_tex_escape(hospital)}}}\par")
        builder = PAGE_BUILDERS.get(pno)
        if builder:
            sheet.extend(builder(data, assets))
        else:
            sheet.extend(_build_generic_pain_page(page, data, assets))
        sheets.append("\n".join(part for part in sheet if part))
    if summary is not None:
        sheets.insert(0, build_ksoap_body(summary, data, hospital=hospital, subtitle=meta["form_title_vi"]))
    return _document("\n\\clearpage\n".join(sheets), code), tuple(sorted(assets))
