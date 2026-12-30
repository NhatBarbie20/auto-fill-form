"""
FormDataValidator: Hậu kiểm Pydantic v2 và JSON Schema rút gọn cho output AI.
- Không gọi `pydantic.create_model` theo từng request (độ trễ < 1 ms).
- Ép kiểu mềm (soft coercion), lọc trường sai/không hợp lệ và ghi nhận `validation_warnings`.
- Kiểm tra chéo (cross-field) ở mức cảnh báo (không tự ý xóa dữ liệu đã trích xuất).
"""

from __future__ import annotations

from datetime import date, datetime
import difflib
from functools import lru_cache
import math
import re
from typing import Any, Dict, List, Literal, Optional, Set, Tuple

from pydantic import BaseModel, Field

FieldType = Literal[
    "text",
    "number",
    "date",
    "enum",
    "checkbox",
    "vas",
    "rating_level",
    "beck_score",
]

SeverityLevel = Literal["info", "warning", "dropped"]

_VALID_FIELD_TYPES: Set[str] = {
    "text",
    "number",
    "date",
    "enum",
    "checkbox",
    "vas",
    "rating_level",
    "beck_score",
}

_SCALE_DEFAULT_RANGES: Dict[str, Tuple[int, int]] = {
    "vas": (0, 10),
    "rating_level": (0, 5),
    "beck_score": (0, 3),
}

_CHECKBOX_TRUE = {"true", "1", "yes", "có", "co", "x", "checked"}
_CHECKBOX_FALSE = {"false", "0", "no", "không", "khong", "unchecked"}

_DN4_CHECKBOX_FIELDS = (
    "dn4_burning",
    "dn4_painful_cold",
    "dn4_electric_shocks",
    "dn4_pins_needles",
    "dn4_tingling",
    "dn4_numbness",
    "dn4_itching",
    "dn4_hypoesthesia_touch",
    "dn4_hypoesthesia_prick",
    "dn4_brushing",
)

_BECK_GROUP_FIELDS = tuple(f"beck_group_{ch}" for ch in "abcdefghijklm")

_FIELD_ID_ALIASES: Dict[str, str] = {
    "provated_cause": "provocated_cause",
    "provoked_cause": "provocated_cause",
    "provated_pain": "provocated_pain",
    "provoked_pain": "provocated_pain",
}

_RE_ICD10_CHUNK = re.compile(r"^([A-TV-Z]\d{2}(?:\.[0-9A-Z]{1,4})?)(?:\s*[-:(].*)?$", re.IGNORECASE)
_RE_ICD10_SPLIT = re.compile(r"[;,]+")
_RE_TIME_HM = re.compile(r"^(\d{1,2})\s*(?::|h|g|giờ|gio)\s*(\d{1,2})\s*(?:p|phút|phut)?$", re.IGNORECASE)
_RE_TIME_H = re.compile(r"^(\d{1,2})\s*(?:h|g|giờ|gio)?$", re.IGNORECASE)
_RE_NUM = re.compile(
    r"^\s*(-?\d+(?:[.,]\d+)?)\s*(?:tuổi|tuoi|kg|cm|mmhg|lần/phút|lan/phut|l/p|nhịp/phút|°c|độ\s*c|độ|c|tháng|ngày|năm)?\s*$",
    re.IGNORECASE,
)
_RE_SCALE = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*(?:/\s*\d+|điểm|diem)?\s*$", re.IGNORECASE)
_RE_BP = re.compile(r"^\s*(\d{2,3})\s*/\s*(\d{2,3})\s*(?:mmhg)?\s*$", re.IGNORECASE)
_RE_BHYT_10 = re.compile(r"^\d{10}$")
_RE_BHYT_15 = re.compile(r"^[A-Z]{2}[1-5]\d{12}$")
_RE_PHONE = re.compile(r"^(?:\+84|0)\d{8,10}$")
_RE_PARA = re.compile(r"^\d{4}$")
_RE_DATE_UNCERTAIN = re.compile(r"\s*\(\?\)\s*$")
_RE_DATE_YEAR = re.compile(r"^(?:(năm)\s+)?(\d{4})$", re.IGNORECASE)
_RE_DATE_MY = re.compile(r"^(\d{1,2})\s*[/\-\.]\s*(\d{4})$")
_RE_DATE_ISO = re.compile(r"^(\d{4})\s*[/\-\.]\s*(\d{1,2})\s*[/\-\.]\s*(\d{1,2})$")
_RE_DATE_DMY = re.compile(r"^(\d{1,2})\s*[/\-\.]\s*(\d{1,2})\s*[/\-\.]\s*(\d{4})$")
_RE_FULL_DMY = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")
_RE_ENUM_LABEL = re.compile(r"(\d+)\s*:\s*([^,)]+)")
_RE_ENUM_SPLIT = re.compile(r"[/|;]+")
_RE_ENUM_PREFIX = re.compile(r"^(\d+)\s*[\.\-:]\s*.+$")
_RE_MULTI_SPACE = re.compile(r"\s+")
_RE_STRIP_BHYT = re.compile(r"[\s.\-]+")
_RE_STRIP_PHONE = re.compile(r"[\s.\-()]+")
_RE_STRIP_PARA = re.compile(r"[\s\-/]+")

_COMPACT_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "updates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "page": {"type": "integer"},
                    "section": {"type": ["string", "null"]},
                    "field_id": {"type": "string"},
                    "source_turns": {"type": "array", "items": {"type": "string"}},
                    "type": {
                        "type": "string",
                        "enum": [
                            "text",
                            "number",
                            "date",
                            "enum",
                            "checkbox",
                            "vas",
                            "rating_level",
                            "beck_score",
                        ],
                    },
                    "value": {"type": ["string", "number", "boolean", "null"]},
                    "checked": {"type": ["boolean", "null"]},
                },
                "required": ["page", "section", "field_id", "source_turns", "type", "value", "checked"],
                "additionalProperties": False,
            },
        },
        "message": {"type": "string"},
    },
    "required": ["updates", "message"],
    "additionalProperties": False,
}


def get_compact_json_schema() -> Dict[str, Any]:
    """Trả về JSON Schema khung gọn chuẩn OpenAI Strict Mode / Gemini."""
    return _COMPACT_JSON_SCHEMA


def get_gemini_response_json_schema() -> Dict[str, Any]:
    """Trả về JSON Schema cho Gemini `responseJsonSchema`."""
    return _COMPACT_JSON_SCHEMA


class ValidationWarning(BaseModel):
    field_id: str
    code: str
    severity: SeverityLevel
    raw_value: Any = None
    normalized_value: Any = None
    message: str


class ValidatedUpdate(BaseModel):
    page: int = Field(default=1)
    section: str = Field(default="")
    field_id: str
    type: FieldType
    value: Optional[Any] = None
    checked: Optional[bool] = None

    def to_dict(self) -> Dict[str, Any]:
        if self.type == "checkbox":
            return {
                "page": self.page,
                "section": self.section,
                "field_id": self.field_id,
                "type": "checkbox",
                "checked": bool(self.checked),
            }
        return {
            "page": self.page,
            "section": self.section,
            "field_id": self.field_id,
            "type": self.type,
            "value": self.value,
        }


class ValidationReport(BaseModel):
    updates: List[Dict[str, Any]]
    warnings: List[Dict[str, Any]]
    stats: Dict[str, int]


class FormDataValidator:
    """Bộ kiểm định & chuẩn hóa output LLM theo schema động của từng biểu mẫu."""

    @staticmethod
    def _flatten_form_data(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Làm phẳng current_form_data (hỗ trợ cả dạng lồng MOH và inp_/chk_ trên Form 30)."""
        if not isinstance(data, dict):
            return {}
        flat: Dict[str, Any] = {}

        def _walk(node: Any, prefix: str) -> None:
            if not isinstance(node, dict):
                return
            for raw_k, val in node.items():
                key = str(raw_k)
                clean_k = re.sub(r"^(inp_|chk_)", "", key)
                full_k = f"{prefix}.{clean_k}" if prefix else clean_k
                if isinstance(val, dict):
                    _walk(val, full_k)
                elif not isinstance(val, list):
                    if val is not None and str(val).strip() != "":
                        flat[full_k] = val

        _walk(data, "")
        return flat

    @staticmethod
    def _safe_int_page(raw_page: Any, default_page: Any) -> int:
        try:
            if raw_page is not None and not isinstance(raw_page, bool):
                p = int(raw_page)
                if p >= 1:
                    return p
        except Exception:
            pass
        try:
            return max(1, int(default_page or 1))
        except Exception:
            return 1

    @staticmethod
    @lru_cache(maxsize=64)
    def _parse_enum_label_map(label_vi: str) -> Dict[str, int]:
        """Trích xuất ánh xạ nhãn -> mã số từ label_vi dạng '(1: Nam, 2: Nữ)' hoặc '(1:Đỡ/giảm)'."""
        mapping: Dict[str, int] = {}
        if not label_vi:
            return mapping
        for code_str, desc in _RE_ENUM_LABEL.findall(label_vi):
            code = int(code_str)
            clean_desc = desc.strip().lower()
            if clean_desc:
                mapping[clean_desc] = code
                for alias in _RE_ENUM_SPLIT.split(clean_desc):
                    a = alias.strip()
                    if a:
                        mapping[a] = code
        return mapping

    @staticmethod
    def _extract_scale_number(val: Any) -> Optional[int]:
        if isinstance(val, bool):
            return None
        if isinstance(val, (int, float)):
            if val < 0:
                return None
            return int(round(float(val)))
        if isinstance(val, str):
            s = val.strip()
            if not s or s.startswith("-"):
                return None
            m = _RE_SCALE.match(s)
            if not m:
                return None
            num_val = float(m.group(1).replace(",", "."))
            if num_val < 0:
                return None
            return int(round(num_val))
        return None

    @staticmethod
    def _extract_number(val: Any) -> Tuple[Optional[int | float], bool]:
        """Trả về (số đã parse, có phải ép kiểu từ string hay không)."""
        if isinstance(val, bool):
            return None, False
        if isinstance(val, int):
            return val, False
        if isinstance(val, float):
            if math.isnan(val) or math.isinf(val):
                return None, False
            if val.is_integer():
                return int(val), True
            return val, False
        if isinstance(val, str):
            s = val.strip()
            if not s:
                return None, False
            m = _RE_NUM.match(s)
            if not m:
                return None, False
            num_f = float(m.group(1).replace(",", "."))
            if math.isnan(num_f) or math.isinf(num_f):
                return None, False
            if num_f.is_integer():
                return int(num_f), True
            return num_f, True
        return None, False

    @staticmethod
    def _normalize_date(val: Any) -> Tuple[Optional[str], bool]:
        """
        Chuẩn hóa ngày y khoa:
        - Ngày đầy đủ -> DD/MM/YYYY (kiểm tra ngày có thật trên lịch).
        - Giữ nguyên năm đơn lẻ / tháng-năm (YYYY, 'năm YYYY', MM/YYYY) và dấu '(?)'.
        """
        if isinstance(val, bool):
            return None, False
        raw = str(val).strip()
        if not raw:
            return None, False

        uncertain_suffix = ""
        work = raw
        if _RE_DATE_UNCERTAIN.search(work):
            uncertain_suffix = " (?)"
            work = _RE_DATE_UNCERTAIN.sub("", work).strip()

        # 1. Năm đơn lẻ: "1962" hoặc "năm 1962"
        m_year = _RE_DATE_YEAR.match(work)
        if m_year:
            yr = int(m_year.group(2))
            if 1900 <= yr <= 2100:
                prefix = "năm " if m_year.group(1) else ""
                normalized = f"{prefix}{yr}{uncertain_suffix}"
                return normalized, (normalized != raw)
            return None, False

        # 2. Tháng/Năm: M/YYYY hoặc MM/YYYY (hoặc - / .)
        m_my = _RE_DATE_MY.match(work)
        if m_my:
            mon, yr = int(m_my.group(1)), int(m_my.group(2))
            if 1 <= mon <= 12 and 1900 <= yr <= 2100:
                normalized = f"{mon:02d}/{yr}{uncertain_suffix}"
                return normalized, (normalized != raw)
            return None, False

        # 3. YYYY-MM-DD hoặc YYYY/MM/DD
        m_iso = _RE_DATE_ISO.match(work)
        if m_iso:
            yr, mon, day = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
            if 1900 <= yr <= 2100:
                try:
                    dt = datetime(yr, mon, day)
                    normalized = f"{dt.strftime('%d/%m/%Y')}{uncertain_suffix}"
                    return normalized, (normalized != raw)
                except ValueError:
                    return None, False
            return None, False

        # 4. DD/MM/YYYY hoặc D/M/YYYY (hoặc - / .)
        m_dmy = _RE_DATE_DMY.match(work)
        if m_dmy:
            day, mon, yr = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
            if 1900 <= yr <= 2100:
                try:
                    dt = datetime(yr, mon, day)
                    normalized = f"{dt.strftime('%d/%m/%Y')}{uncertain_suffix}"
                    return normalized, (normalized != raw)
                except ValueError:
                    return None, False
            return None, False

        return None, False

    @staticmethod
    def _parse_full_date(val: Any) -> Optional[date]:
        if not val or isinstance(val, bool):
            return None
        s = _RE_DATE_UNCERTAIN.sub("", str(val).strip())
        m = _RE_FULL_DMY.match(s)
        if not m:
            return None
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            return None

    @staticmethod
    def _normalize_icd10_list(text_val: str) -> Optional[str]:
        chunks = [c.strip() for c in _RE_ICD10_SPLIT.split(text_val) if c.strip()]
        if not chunks:
            return None
        codes: List[str] = []
        for chunk in chunks:
            m = _RE_ICD10_CHUNK.match(chunk)
            if not m:
                return None
            codes.append(m.group(1).upper())
        return "; ".join(codes)

    @staticmethod
    def _normalize_time_or_hour(text_val: str) -> Optional[str]:
        s = text_val.strip()
        if not s:
            return None
        m_hm = _RE_TIME_HM.match(s)
        if m_hm:
            hh, mm = int(m_hm.group(1)), int(m_hm.group(2))
            if 0 <= hh <= 23 and 0 <= mm <= 59:
                return f"{hh:02d}:{mm:02d}"
            return None
        m_h = _RE_TIME_H.match(s)
        if m_h:
            hh = int(m_h.group(1))
            if 0 <= hh <= 23:
                return f"{hh:02d}"
            return None
        return None
    @staticmethod
    def _extract_birth_year(dob_val: Any) -> Optional[int]:
        if not dob_val:
            return None
        s = str(dob_val).strip()
        m = re.search(r"\b(19\d{2}|20\d{2})\b", s)
        if not m:
            return None
        yr = int(m.group(1))
        if 1900 <= yr <= date.today().year:
            return yr
        return None

    @staticmethod
    def _recover_field_id(
        fid: str,
        allowed_fields: Dict[str, Dict[str, Any]],
    ) -> Tuple[Optional[str], Optional[str]]:
        """Khôi phục an toàn field_id bị LLM gõ nhầm nhẹ qua alias hoặc fuzzy match chặt."""
        alias_target = _FIELD_ID_ALIASES.get(fid.lower())
        if alias_target and alias_target in allowed_fields:
            return alias_target, "alias"

        if len(fid) < 6 or any(ch.isdigit() for ch in fid):
            return None, None

        if "." in fid:
            prefix, leaf = fid.rsplit(".", 1)
            prefix_dot = prefix + "."
            if len(leaf) < 5:
                return None, None
            candidates = [
                k for k in allowed_fields
                if k.startswith(prefix_dot) and not any(ch.isdigit() for ch in k)
            ]
            target_low = leaf.lower()
            cand_pairs = [(k, k.rsplit(".", 1)[1].lower()) for k in candidates]
        else:
            candidates = [
                k for k in allowed_fields
                if "." not in k and not any(ch.isdigit() for ch in k)
            ]
            target_low = fid.lower()
            cand_pairs = [(k, k.lower()) for k in candidates]

        if not cand_pairs:
            return None, None

        matches: List[Tuple[float, str]] = []
        for full_k, cmp_k in cand_pairs:
            ratio = difflib.SequenceMatcher(None, target_low, cmp_k).ratio()
            if ratio >= 0.88:
                matches.append((ratio, full_k))

        if not matches:
            return None, None

        matches.sort(key=lambda x: x[0], reverse=True)
        if len(matches) == 1 or (matches[0][0] - matches[1][0] >= 0.05):
            return matches[0][1], "fuzzy"
        return None, None

    def _validate_single_item(
        self,
        form_id: str,
        item: Any,
        allowed_fields: Dict[str, Dict[str, Any]],
    ) -> Tuple[Optional[ValidatedUpdate], List[ValidationWarning], bool]:
        """Trả về (ValidatedUpdate hoặc None nếu skip/drop, list warnings, was_coerced)."""
        warnings: List[ValidationWarning] = []
        if not isinstance(item, dict):
            warnings.append(
                ValidationWarning(
                    field_id="",
                    code="invalid_item_format",
                    severity="dropped",
                    raw_value=item,
                    message="Phần tử trong updates không phải JSON object nên bị loại bỏ.",
                )
            )
            return None, warnings, False

        fid = str(item.get("field_id") or "").strip()
        coerced = False
        if not fid:
            warnings.append(
                ValidationWarning(
                    field_id="<empty>",
                    code="unknown_field",
                    severity="dropped",
                    raw_value=item.get("value", item.get("checked")),
                    message=f"Trường '{fid}' không nằm trong danh mục chuẩn của biểu mẫu '{form_id}'.",
                )
            )
            return None, warnings, False

        if fid not in allowed_fields:
            recovered_fid, method = self._recover_field_id(fid, allowed_fields)
            if recovered_fid:
                warnings.append(
                    ValidationWarning(
                        field_id=recovered_fid,
                        code="field_id_recovered",
                        severity="info",
                        raw_value=fid,
                        normalized_value=recovered_fid,
                        message=f"Tự khôi phục tên trường ({method}): '{fid}' -> '{recovered_fid}'.",
                    )
                )
                fid = recovered_fid
                coerced = True
            else:
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="unknown_field",
                        severity="dropped",
                        raw_value=item.get("value", item.get("checked")),
                        message=f"Trường '{fid}' không nằm trong danh mục chuẩn của biểu mẫu '{form_id}'.",
                    )
                )
                return None, warnings, False

        meta = allowed_fields[fid]
        expected_type = str(meta.get("type", "text"))
        if expected_type not in _VALID_FIELD_TYPES:
            expected_type = "text"

        meta_page = self._safe_int_page(meta.get("page", 1), 1)
        is_pain_p4_dual = (
            form_id == "30_benh_an_dau"
            and meta_page == 4
            and (
                item.get("type") == "checkbox"
                or ("checked" in item and item.get("checked") is not None and item.get("value") is None)
            )
        )

        effective_type: FieldType = "checkbox" if is_pain_p4_dual else expected_type  # type: ignore[assignment]
        req_type = item.get("type")
        if req_type and req_type != effective_type:
            warnings.append(
                ValidationWarning(
                    field_id=fid,
                    code="type_overridden",
                    severity="info",
                    raw_value=req_type,
                    normalized_value=effective_type,
                    message=f"Ép kiểu trường '{fid}' theo schema từ '{req_type}' về '{effective_type}'.",
                )
            )

        page = self._safe_int_page(item.get("page"), meta_page)
        section = str(item.get("section") or meta.get("section", ""))

        if effective_type == "checkbox":
            raw_chk = item.get("checked")
            if raw_chk is None and "value" in item:
                raw_chk = item["value"]

            if isinstance(raw_chk, bool):
                chk_val = raw_chk
            elif isinstance(raw_chk, (int, float)) and raw_chk in (0, 1):
                chk_val = bool(raw_chk)
                coerced = True
            elif isinstance(raw_chk, str):
                low = raw_chk.strip().lower()
                if low in _CHECKBOX_TRUE:
                    chk_val = True
                    coerced = True
                elif low in _CHECKBOX_FALSE:
                    chk_val = False
                    coerced = True
                else:
                    warnings.append(
                        ValidationWarning(
                            field_id=fid,
                            code="invalid_checkbox",
                            severity="dropped",
                            raw_value=raw_chk,
                            message=f"Giá trị checkbox '{raw_chk}' cho '{fid}' không hợp lệ.",
                        )
                    )
                    return None, warnings, False
            else:
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="invalid_checkbox",
                        severity="dropped",
                        raw_value=raw_chk,
                        message=f"Giá trị checkbox '{raw_chk}' cho '{fid}' không hợp lệ.",
                    )
                )
                return None, warnings, False

            return (
                ValidatedUpdate(
                    page=page,
                    section=section,
                    field_id=fid,
                    type="checkbox",
                    checked=chk_val,
                ),
                warnings,
                coerced,
            )

        raw_val = item.get("value")
        if raw_val is None or (isinstance(raw_val, str) and not raw_val.strip()):
            return None, warnings, False

        if effective_type in ("vas", "rating_level", "beck_score"):
            parsed_scale = self._extract_scale_number(raw_val)
            if parsed_scale is None:
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="invalid_scale_value",
                        severity="dropped",
                        raw_value=raw_val,
                        message=f"Giá trị thang điểm '{raw_val}' cho '{fid}' ({effective_type}) không hợp lệ.",
                    )
                )
                return None, warnings, False

            rng = meta.get("range")
            if isinstance(rng, (list, tuple)) and len(rng) == 2:
                lo, hi = int(rng[0]), int(rng[1])
            else:
                lo, hi = _SCALE_DEFAULT_RANGES[effective_type]

            if not isinstance(raw_val, int) or isinstance(raw_val, bool):
                coerced = True

            if parsed_scale < lo or parsed_scale > hi:
                clamped = max(lo, min(hi, parsed_scale))
                coerced = True
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="range_clamped",
                        severity="warning",
                        raw_value=raw_val,
                        normalized_value=clamped,
                        message=f"Giá trị '{fid}' ({parsed_scale}) nằm ngoài [{lo}, {hi}], đã kẹp về {clamped}.",
                    )
                )
                parsed_scale = clamped

            return (
                ValidatedUpdate(
                    page=page,
                    section=section,
                    field_id=fid,
                    type=effective_type,
                    value=parsed_scale,
                ),
                warnings,
                coerced,
            )

        if effective_type == "number":
            parsed_num, num_coerced = self._extract_number(raw_val)
            if parsed_num is None:
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="invalid_number",
                        severity="dropped",
                        raw_value=raw_val,
                        message=f"Không thể chuyển '{raw_val}' thành số cho '{fid}'.",
                    )
                )
                return None, warnings, False

            rng = meta.get("range")
            if isinstance(rng, (list, tuple)) and len(rng) == 2:
                lo, hi = float(rng[0]), float(rng[1])
                if parsed_num < lo or parsed_num > hi:
                    warnings.append(
                        ValidationWarning(
                            field_id=fid,
                            code="out_of_range",
                            severity="dropped",
                            raw_value=raw_val,
                            message=f"Giá trị số '{fid}' ({parsed_num}) ngoài miền [{rng[0]}, {rng[1]}].",
                        )
                    )
                    return None, warnings, False
            elif fid in ("age", "hanhChinh.tuoi") or meta.get("catalog_ref") == "patient.age":
                if parsed_num < 0 or parsed_num > 130:
                    warnings.append(
                        ValidationWarning(
                            field_id=fid,
                            code="out_of_range",
                            severity="dropped",
                            raw_value=raw_val,
                            message=f"Tuổi '{parsed_num}' cho '{fid}' ngoài khoảng sinh lý [0, 130].",
                        )
                    )
                    return None, warnings, False

            if num_coerced:
                coerced = True
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="coerced_number",
                        severity="info",
                        raw_value=raw_val,
                        normalized_value=parsed_num,
                        message=f"Chuẩn hóa số '{fid}': '{raw_val}' -> {parsed_num}.",
                    )
                )

            return (
                ValidatedUpdate(
                    page=page,
                    section=section,
                    field_id=fid,
                    type="number",
                    value=parsed_num,
                ),
                warnings,
                coerced,
            )

        if effective_type == "enum":
            allowed_enums = meta.get("enum_values") or []
            norm_val: Any = raw_val
            if allowed_enums:
                if raw_val in allowed_enums:
                    pass
                else:
                    matched = False
                    # 1. Thử khớp không phân biệt hoa thường với enum dạng chuỗi
                    if isinstance(raw_val, str):
                        low_raw = raw_val.strip().lower()
                        for av in allowed_enums:
                            if isinstance(av, str) and av.strip().lower() == low_raw:
                                norm_val = av
                                matched = True
                                coerced = True
                                break

                    # 2. Thử ép int trực tiếp ("1" -> 1)
                    if not matched and not isinstance(raw_val, bool):
                        try:
                            ival = int(str(raw_val).strip())
                            if ival in allowed_enums:
                                norm_val = ival
                                matched = True
                                coerced = True
                        except Exception:
                            pass

                    # 3. Thử tách tiền tố "1. Nam" / "1 - Nam" hoặc map theo label_vi
                    if not matched and isinstance(raw_val, str):
                        s_raw = raw_val.strip()
                        lead = re.match(r"^(\d+)\s*[\.\-:]\s*.+$", s_raw)
                        if lead:
                            code_num = int(lead.group(1))
                            if code_num in allowed_enums:
                                norm_val = code_num
                                matched = True
                                coerced = True

                    if not matched and isinstance(raw_val, str):
                        label_map = self._parse_enum_label_map(str(meta.get("label_vi") or ""))
                        low_raw = raw_val.strip().lower()
                        if low_raw in label_map and label_map[low_raw] in allowed_enums:
                            norm_val = label_map[low_raw]
                            matched = True
                            coerced = True

                    if not matched:
                        warnings.append(
                            ValidationWarning(
                                field_id=fid,
                                code="invalid_enum",
                                severity="dropped",
                                raw_value=raw_val,
                                message=f"Giá trị '{raw_val}' cho '{fid}' không thuộc tập enum {allowed_enums}.",
                            )
                        )
                        return None, warnings, False

                    if coerced:
                        warnings.append(
                            ValidationWarning(
                                field_id=fid,
                                code="coerced_enum",
                                severity="info",
                                raw_value=raw_val,
                                normalized_value=norm_val,
                                message=f"Chuẩn hóa enum '{fid}': '{raw_val}' -> {norm_val!r}.",
                            )
                        )

            return (
                ValidatedUpdate(
                    page=page,
                    section=section,
                    field_id=fid,
                    type="enum",
                    value=norm_val,
                ),
                warnings,
                coerced,
            )

        if effective_type == "date":
            norm_date, date_coerced = self._normalize_date(raw_val)
            if norm_date is None:
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="invalid_date",
                        severity="dropped",
                        raw_value=raw_val,
                        message=f"Ngày tháng '{raw_val}' cho '{fid}' không hợp lệ.",
                    )
                )
                return None, warnings, False

            if date_coerced:
                coerced = True
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="coerced_date",
                        severity="info",
                        raw_value=raw_val,
                        normalized_value=norm_date,
                        message=f"Chuẩn hóa ngày '{fid}': '{raw_val}' -> '{norm_date}'.",
                    )
                )

            return (
                ValidatedUpdate(
                    page=page,
                    section=section,
                    field_id=fid,
                    type="date",
                    value=norm_date,
                ),
                warnings,
                coerced,
            )

        # effective_type == "text"
        if isinstance(raw_val, (dict, list)):
            warnings.append(
                ValidationWarning(
                    field_id=fid,
                    code="invalid_text",
                    severity="dropped",
                    raw_value=raw_val,
                    message=f"Trường text '{fid}' nhận giá trị cấu trúc không hợp lệ.",
                )
            )
            return None, warnings, False

        text_val = str(raw_val).strip()
        fmt = str(meta.get("format") or "")
        fmt_upper = fmt.upper()

        if "IN HOA" in fmt_upper:
            collapsed = re.sub(r"\s+", " ", text_val).strip().upper()
            if collapsed != text_val:
                coerced = True
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="coerced_format",
                        severity="info",
                        raw_value=text_val,
                        normalized_value=collapsed,
                        message=f"Chuẩn hóa chữ in hoa cho '{fid}'.",
                    )
                )
                text_val = collapsed
        elif "SYS/DIA" in fmt_upper:
            m_bp = re.match(r"^\s*(\d{2,3})\s*/\s*(\d{2,3})\s*(?:mmhg)?\s*$", text_val, re.IGNORECASE)
            if not m_bp:
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="invalid_bp",
                        severity="dropped",
                        raw_value=text_val,
                        message=f"Huyết áp '{text_val}' cho '{fid}' không đúng định dạng SYS/DIA.",
                    )
                )
                return None, warnings, False
            sys_v, dia_v = int(m_bp.group(1)), int(m_bp.group(2))
            if not (30 <= dia_v < sys_v <= 300):
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="invalid_bp",
                        severity="dropped",
                        raw_value=text_val,
                        message=f"Chỉ số huyết áp '{sys_v}/{dia_v}' cho '{fid}' bất hợp lý.",
                    )
                )
                return None, warnings, False
            norm_bp = f"{sys_v}/{dia_v}"
            if norm_bp != text_val:
                coerced = True
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="coerced_format",
                        severity="info",
                        raw_value=text_val,
                        normalized_value=norm_bp,
                        message=f"Chuẩn hóa huyết áp '{fid}': '{text_val}' -> '{norm_bp}'.",
                    )
                )
                text_val = norm_bp
        elif fmt_upper == "ICD-10":
            norm_icd = self._normalize_icd10_list(text_val)
            if norm_icd is None:
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="invalid_icd10",
                        severity="dropped",
                        raw_value=text_val,
                        message=f"Mã ICD-10 '{text_val}' cho '{fid}' không hợp lệ.",
                    )
                )
                return None, warnings, False
            if norm_icd != text_val:
                coerced = True
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="coerced_format",
                        severity="info",
                        raw_value=text_val,
                        normalized_value=norm_icd,
                        message=f"Chuẩn hóa mã ICD-10 '{fid}': '{text_val}' -> '{norm_icd}'.",
                    )
                )
                text_val = norm_icd
        elif fmt_upper == "TIME_OR_HOUR":
            norm_time = self._normalize_time_or_hour(text_val)
            if norm_time is None:
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="invalid_time",
                        severity="dropped",
                        raw_value=text_val,
                        message=f"Giờ '{text_val}' cho '{fid}' không hợp lệ.",
                    )
                )
                return None, warnings, False
            if norm_time != text_val:
                coerced = True
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="coerced_format",
                        severity="info",
                        raw_value=text_val,
                        normalized_value=norm_time,
                        message=f"Chuẩn hóa giờ '{fid}': '{text_val}' -> '{norm_time}'.",
                    )
                )
                text_val = norm_time
        elif fmt_upper == "BHYT":
            norm_bhyt = re.sub(r"[\s.\-]+", "", text_val).upper()
            if not (re.match(r"^\d{10}$", norm_bhyt) or re.match(r"^[A-Z]{2}[1-5]\d{12}$", norm_bhyt)):
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="invalid_bhyt",
                        severity="dropped",
                        raw_value=text_val,
                        message=f"Số thẻ BHYT '{text_val}' cho '{fid}' không đúng chuẩn 10 số hoặc 15 ký tự.",
                    )
                )
                return None, warnings, False
            if norm_bhyt != text_val:
                coerced = True
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="coerced_format",
                        severity="info",
                        raw_value=text_val,
                        normalized_value=norm_bhyt,
                        message=f"Chuẩn hóa số thẻ BHYT '{fid}'.",
                    )
                )
                text_val = norm_bhyt
        elif fmt_upper == "VN_PHONE":
            norm_phone = re.sub(r"[\s.\-()]+", "", text_val)
            if not re.match(r"^(?:\+84|0)\d{8,10}$", norm_phone):
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="invalid_phone",
                        severity="dropped",
                        raw_value=text_val,
                        message=f"Số điện thoại '{text_val}' cho '{fid}' không hợp lệ.",
                    )
                )
                return None, warnings, False
            if norm_phone != text_val:
                coerced = True
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="coerced_format",
                        severity="info",
                        raw_value=text_val,
                        normalized_value=norm_phone,
                        message=f"Chuẩn hóa SĐT '{fid}': '{text_val}' -> '{norm_phone}'.",
                    )
                )
                text_val = norm_phone
        elif fmt_upper == "PARA":
            norm_para = re.sub(r"[\s\-/]+", "", text_val)
            if not re.match(r"^\d{4}$", norm_para):
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="invalid_para",
                        severity="dropped",
                        raw_value=text_val,
                        message=f"Chỉ số PARA '{text_val}' cho '{fid}' phải gồm đúng 4 chữ số.",
                    )
                )
                return None, warnings, False
            if norm_para != text_val:
                coerced = True
                warnings.append(
                    ValidationWarning(
                        field_id=fid,
                        code="coerced_format",
                        severity="info",
                        raw_value=text_val,
                        normalized_value=norm_para,
                        message=f"Chuẩn hóa PARA '{fid}': '{text_val}' -> '{norm_para}'.",
                    )
                )
                text_val = norm_para

        return (
            ValidatedUpdate(
                page=page,
                section=section,
                field_id=fid,
                type="text",
                value=text_val,
            ),
            warnings,
            coerced,
        )

    def _run_cross_field_checks(
        self,
        form_id: str,
        validated_updates: List[Dict[str, Any]],
        current_form_data: Optional[Dict[str, Any]],
    ) -> List[ValidationWarning]:
        """Kiểm tra logic chéo cơ bản (chỉ cảnh báo, không tự ý xóa dữ liệu)."""
        if not validated_updates:
            return []

        warnings: List[ValidationWarning] = []
        touched: Set[str] = {u["field_id"] for u in validated_updates if u.get("field_id")}
        combined = self._flatten_form_data(current_form_data)

        for u in validated_updates:
            fid = u["field_id"]
            if u.get("type") == "checkbox":
                combined[fid] = bool(u.get("checked"))
            else:
                combined[fid] = u.get("value")

        today = date.today()

        # 1. Tuổi <-> Năm sinh (có xét đơn vị tuổi Tháng / Ngày cho 02_nhi_khoa, 06_so_sinh, 28_phcn_nhi)
        for age_key, dob_key in (("age", "dob"), ("hanhChinh.tuoi", "hanhChinh.sinhNgay")):
            extra_touch = age_key == "hanhChinh.tuoi" and "hanhChinh.donViTuoi" in touched
            if (age_key in touched or dob_key in touched or extra_touch) and age_key in combined and dob_key in combined:
                parsed_age, _ = self._extract_number(combined[age_key])
                dob_dt = self._parse_full_date(combined[dob_key])
                birth_year = self._extract_birth_year(combined[dob_key])
                if parsed_age is not None and (dob_dt is not None or birth_year is not None):
                    age_int = int(round(float(parsed_age)))
                    unit = str(combined.get("hanhChinh.donViTuoi") or "").strip().lower() if age_key == "hanhChinh.tuoi" else ""
                    if "tháng" in unit or "thang" in unit:
                        if dob_dt is not None:
                            expected_months = (today.year - dob_dt.year) * 12 + (today.month - dob_dt.month)
                            if abs(expected_months - age_int) > 6:
                                warnings.append(
                                    ValidationWarning(
                                        field_id=age_key,
                                        code="age_dob_mismatch",
                                        severity="warning",
                                        raw_value={"age": combined[age_key], "unit": combined.get("hanhChinh.donViTuoi"), "dob": combined[dob_key]},
                                        message=f"Tuổi ({age_int} tháng) và ngày sinh ({combined[dob_key]}) chênh lệch đáng kể (ước tính ~{expected_months} tháng).",
                                    )
                                )
                        elif birth_year is not None:
                            expected_months = (today.year - birth_year) * 12
                            if abs(expected_months - age_int) > 12:
                                warnings.append(
                                    ValidationWarning(
                                        field_id=age_key,
                                        code="age_dob_mismatch",
                                        severity="warning",
                                        raw_value={"age": combined[age_key], "unit": combined.get("hanhChinh.donViTuoi"), "dob": combined[dob_key]},
                                        message=f"Tuổi ({age_int} tháng) không khớp năm sinh ({combined[dob_key]}).",
                                    )
                                )
                    elif "ngày" in unit or "ngay" in unit:
                        if dob_dt is not None:
                            expected_days = (today - dob_dt).days
                            if abs(expected_days - age_int) > 30:
                                warnings.append(
                                    ValidationWarning(
                                        field_id=age_key,
                                        code="age_dob_mismatch",
                                        severity="warning",
                                        raw_value={"age": combined[age_key], "unit": combined.get("hanhChinh.donViTuoi"), "dob": combined[dob_key]},
                                        message=f"Tuổi ({age_int} ngày) không khớp ngày sinh ({combined[dob_key]}).",
                                    )
                                )
                        elif birth_year is not None and (today.year - birth_year) > 1:
                            warnings.append(
                                ValidationWarning(
                                    field_id=age_key,
                                    code="age_dob_mismatch",
                                    severity="warning",
                                    raw_value={"age": combined[age_key], "unit": combined.get("hanhChinh.donViTuoi"), "dob": combined[dob_key]},
                                    message=f"Tuổi theo ngày ({age_int} ngày) không khớp năm sinh ({combined[dob_key]}).",
                                )
                            )
                    elif birth_year is not None:
                        expected_age = today.year - birth_year
                        if abs(expected_age - age_int) > 2:
                            warnings.append(
                                ValidationWarning(
                                    field_id=age_key,
                                    code="age_dob_mismatch",
                                    severity="warning",
                                    raw_value={"age": combined[age_key], "dob": combined[dob_key]},
                                    message=(
                                        f"Tuổi ({combined[age_key]}) và năm sinh ({combined[dob_key]}) "
                                        f"chênh lệch quá 2 năm (ước tính theo năm sinh: ~{expected_age} tuổi)."
                                    ),
                                )
                            )

        # 2. Thứ tự VAS: vas_max >= vas_current và vas_max >= vas_min
        if any(k in touched for k in ("vas_current", "vas_max", "vas_min")) and "vas_max" in combined:
            vas_max = self._extract_scale_number(combined.get("vas_max"))
            vas_cur = self._extract_scale_number(combined.get("vas_current"))
            vas_min = self._extract_scale_number(combined.get("vas_min"))
            if vas_max is not None:
                if (vas_cur is not None and vas_max < vas_cur) or (vas_min is not None and vas_max < vas_min):
                    warnings.append(
                        ValidationWarning(
                            field_id="vas_max",
                            code="vas_order_inconsistent",
                            severity="warning",
                            raw_value={"vas_current": vas_cur, "vas_min": vas_min, "vas_max": vas_max},
                            message=(
                                f"Điểm đau mạnh nhất (vas_max={vas_max}) đang nhỏ hơn "
                                f"vas_current ({vas_cur}) hoặc vas_min ({vas_min})."
                            ),
                        )
                    )

        # 3. Tổng điểm DN4 so với các mục dn4_* đã tích
        if ("dn4_score" in touched or any(k in touched for k in _DN4_CHECKBOX_FIELDS)) and "dn4_score" in combined:
            dn4_score = self._extract_scale_number(combined.get("dn4_score"))
            present_dn4 = [k for k in _DN4_CHECKBOX_FIELDS if k in combined]
            if dn4_score is not None and present_dn4:
                checked_count = sum(1 for k in present_dn4 if bool(combined.get(k)))
                if dn4_score != checked_count:
                    warnings.append(
                        ValidationWarning(
                            field_id="dn4_score",
                            code="dn4_score_mismatch",
                            severity="warning",
                            raw_value={"dn4_score": dn4_score, "checked_count": checked_count},
                            message=f"Tổng điểm DN4 ({dn4_score}) chưa khớp số mục DN4 được tích ({checked_count}).",
                        )
                    )

        # 4. Tổng điểm Beck BDI so với các nhóm beck_group_a..m
        if ("beck_score" in touched or any(k in touched for k in _BECK_GROUP_FIELDS)) and "beck_score" in combined:
            beck_score = self._extract_scale_number(combined.get("beck_score"))
            group_scores: List[int] = []
            for k in _BECK_GROUP_FIELDS:
                if k in combined:
                    g_val = self._extract_scale_number(combined.get(k))
                    if g_val is not None:
                        group_scores.append(g_val)
            if beck_score is not None and group_scores:
                sum_groups = sum(group_scores)
                if sum_groups > beck_score or (len(group_scores) == len(_BECK_GROUP_FIELDS) and sum_groups != beck_score):
                    warnings.append(
                        ValidationWarning(
                            field_id="beck_score",
                            code="beck_score_mismatch",
                            severity="warning",
                            raw_value={"beck_score": beck_score, "sum_groups": sum_groups, "num_groups": len(group_scores)},
                            message=(
                                f"Tổng điểm Beck ({beck_score}) không khớp tổng điểm các nhóm A-M "
                                f"đã ghi nhận ({sum_groups} trên {len(group_scores)} nhóm)."
                            ),
                        )
                    )

        # 5. MOH: Trình tự thời gian giữa các mốc ngày
        ordered_date_pairs = (
            ("hanhChinh.sinhNgay", "quanLyNguoiBenh.vaoVien.ngay"),
            ("hanhChinh.sinhNgay", "hanhChinh.denKhamLuc.ngay"),
            ("quanLyNguoiBenh.vaoVien.ngay", "quanLyNguoiBenh.vaoKhoa.ngay"),
            ("quanLyNguoiBenh.vaoKhoa.ngay", "quanLyNguoiBenh.raVien.ngay"),
            ("quanLyNguoiBenh.vaoVien.ngay", "quanLyNguoiBenh.raVien.ngay"),
            ("quanLyNguoiBenh.vaoVien.ngay", "tinhTrangRaVien.tuVong.ngay"),
            ("benhAn.khamBenh.dieuTriNgoaiTruTuNgay", "benhAn.khamBenh.dieuTriNgoaiTruDenNgay"),
        )
        for k1, k2 in ordered_date_pairs:
            if (k1 in touched or k2 in touched) and k1 in combined and k2 in combined:
                d1 = self._parse_full_date(combined[k1])
                d2 = self._parse_full_date(combined[k2])
                if d1 is not None and d2 is not None and d1 > d2:
                    warnings.append(
                        ValidationWarning(
                            field_id=k2,
                            code="date_order_inconsistent",
                            severity="warning",
                            raw_value={k1: combined[k1], k2: combined[k2]},
                            message=f"Mốc ngày '{k2}' ({combined[k2]}) đang sớm hơn '{k1}' ({combined[k1]}).",
                        )
                    )

        # 6. MOH: Tổng số ngày điều trị vs (raVien - vaoVien) và số ngày tại khoa
        total_k = "quanLyNguoiBenh.tongSoNgayDieuTri"
        dept_k = "quanLyNguoiBenh.vaoKhoa.soNgayDT"
        in_k = "quanLyNguoiBenh.vaoVien.ngay"
        out_k = "quanLyNguoiBenh.raVien.ngay"
        if any(k in touched for k in (total_k, dept_k, in_k, out_k)) and total_k in combined:
            total_days, _ = self._extract_number(combined.get(total_k))
            if total_days is not None:
                td_int = int(round(float(total_days)))
                mismatch_msg: Optional[str] = None
                d_in = self._parse_full_date(combined.get(in_k))
                d_out = self._parse_full_date(combined.get(out_k))
                if d_in is not None and d_out is not None and d_out >= d_in:
                    diff = (d_out - d_in).days
                    valid_ok = (0 <= td_int <= 1) if diff == 0 else (diff <= td_int <= diff + 1)
                    if not valid_ok:
                        mismatch_msg = (
                            f"Tổng số ngày điều trị ({td_int}) chưa khớp khoảng thời gian "
                            f"từ vào viện ({combined.get(in_k)}) đến ra viện ({combined.get(out_k)})."
                        )
                if mismatch_msg is None and dept_k in combined:
                    dept_days, _ = self._extract_number(combined.get(dept_k))
                    if dept_days is not None and td_int < int(round(float(dept_days))):
                        mismatch_msg = (
                            f"Tổng số ngày điều trị ({td_int}) nhỏ hơn số ngày điều trị tại khoa ({dept_days})."
                        )
                if mismatch_msg:
                    warnings.append(
                        ValidationWarning(
                            field_id=total_k,
                            code="treatment_days_mismatch",
                            severity="warning",
                            raw_value={"tongSoNgayDieuTri": td_int, "soNgayDT": combined.get(dept_k)},
                            message=mismatch_msg,
                        )
                    )

        # 7. MOH: BMI vs Cân nặng & Chiều cao
        w_k = "benhAn.khamBenh.sinhHieu.canNang"
        h_k = "benhAn.khamBenh.sinhHieu.chieuCao"
        b_k = "benhAn.khamBenh.sinhHieu.bmi"
        if any(k in touched for k in (w_k, h_k, b_k)) and w_k in combined and h_k in combined and b_k in combined:
            w_val, _ = self._extract_number(combined.get(w_k))
            h_val, _ = self._extract_number(combined.get(h_k))
            b_val, _ = self._extract_number(combined.get(b_k))
            if w_val is not None and h_val is not None and b_val is not None and float(h_val) > 0:
                calc_bmi = float(w_val) / ((float(h_val) / 100.0) ** 2)
                if abs(calc_bmi - float(b_val)) > 1.5:
                    warnings.append(
                        ValidationWarning(
                            field_id=b_k,
                            code="bmi_mismatch",
                            severity="warning",
                            raw_value={"weight": w_val, "height": h_val, "bmi": b_val},
                            message=f"Chỉ số BMI ({b_val}) chênh lệch so với tính từ cân nặng/chiều cao (~{calc_bmi:.1f}).",
                        )
                    )

        # 8. MOH: Trạng thái tử vong vs Hình thức ra viện / Kết quả điều trị
        res_k = "tinhTrangRaVien.ketQuaDieuTri"
        form_k = "quanLyNguoiBenh.raVien.hinhThuc"
        death_k = "tinhTrangRaVien.tuVong.ngay"
        if any(k in touched for k in (res_k, form_k, death_k)):
            res_val = combined.get(res_k)
            form_val = combined.get(form_k)
            death_val = combined.get(death_k)
            if res_val == 5 and form_val == 1:
                warnings.append(
                    ValidationWarning(
                        field_id=form_k,
                        code="discharge_death_inconsistent",
                        severity="warning",
                        raw_value={"ketQuaDieuTri": res_val, "hinhThuc": form_val},
                        message="Kết quả điều trị là 'Tử vong' (5) nhưng hình thức ra viện lại là 'Ra viện' (1).",
                    )
                )
            elif death_val is not None and str(death_val).strip() != "" and res_val is not None and res_val != 5:
                warnings.append(
                    ValidationWarning(
                        field_id=res_k,
                        code="discharge_death_inconsistent",
                        severity="warning",
                        raw_value={"tuVong": death_val, "ketQuaDieuTri": res_val},
                        message="Đã ghi nhận ngày tử vong nhưng kết quả điều trị không phải 'Tử vong' (5).",
                    )
                )

        # 9. MOH: Giới tính Nam trên chuyên khoa Phụ / Sản khoa
        if form_id in ("04_phu_khoa", "05_san_khoa") and "hanhChinh.gioi" in touched and combined.get("hanhChinh.gioi") == 1:
            warnings.append(
                ValidationWarning(
                    field_id="hanhChinh.gioi",
                    code="gender_specialty_mismatch",
                    severity="warning",
                    raw_value={"form_id": form_id, "gioi": 1},
                    message=f"Giới tính 'Nam' (1) trên biểu mẫu chuyên khoa '{form_id}'.",
                )
            )

        return warnings

    def validate_updates(
        self,
        form_id: str,
        updates: Any,
        allowed_fields: Dict[str, Dict[str, Any]],
        current_form_data: Optional[Dict[str, Any]] = None,
    ) -> ValidationReport:
        if not isinstance(updates, list):
            return ValidationReport(
                updates=[],
                warnings=[
                    ValidationWarning(
                        field_id="",
                        code="invalid_updates_list",
                        severity="dropped",
                        raw_value=type(updates).__name__,
                        message="Trường 'updates' từ LLM không phải danh sách hợp lệ.",
                    ).model_dump()
                ],
                stats={
                    "total_raw": 0,
                    "accepted": 0,
                    "coerced": 0,
                    "dropped": 0,
                    "cross_field_warnings": 0,
                },
            )

        clean_updates: List[Dict[str, Any]] = []
        warnings: List[Dict[str, Any]] = []
        coerced_count = 0
        dropped_count = 0

        for item in updates:
            validated, item_warnings, was_coerced = self._validate_single_item(form_id, item, allowed_fields)
            for w in item_warnings:
                warnings.append(w.model_dump())
            if validated is not None:
                clean = validated.to_dict()
                if isinstance(item.get("source_turns"), list):
                    clean["source_turns"] = item["source_turns"]
                clean_updates.append(clean)
                if was_coerced:
                    coerced_count += 1
            elif any(w.severity == "dropped" for w in item_warnings):
                dropped_count += 1

        cross_warnings = self._run_cross_field_checks(form_id, clean_updates, current_form_data)
        for cw in cross_warnings:
            warnings.append(cw.model_dump())

        return ValidationReport.model_construct(
            updates=clean_updates,
            warnings=warnings,
            stats={
                "total_raw": len(updates),
                "accepted": len(clean_updates),
                "coerced": coerced_count,
                "dropped": dropped_count,
                "cross_field_warnings": len(cross_warnings),
            },
        )


form_data_validator = FormDataValidator()
