"""
PromptBuilder: Biên dịch MỘT System Prompt thống nhất cho từng biểu mẫu (`form_id`)
từ các chính sách dùng chung, khối trường tái sử dụng và ví dụ few-shot.
Không dùng prompt riêng lẻ cho từng trường; khử trùng lặp hoàn toàn và kiểm định output LLM.
"""

from collections import defaultdict
import json
from typing import Any, Dict, List, Optional

from src.services.form_registry_service import FormRegistryService, form_registry_service


class PromptBuilder:
    def __init__(self, registry: Optional[FormRegistryService] = None):
        self.registry = registry or form_registry_service
        self._prompt_cache: Dict[str, str] = {}
        self._allowed_cache: Dict[str, Dict[str, Dict[str, Any]]] = {}

    def clear_cache(self) -> None:
        self._prompt_cache.clear()
        self._allowed_cache.clear()

    def get_allowed_fields(self, form_id: str) -> Dict[str, Dict[str, Any]]:
        canonical = self.registry.resolve_form_id(form_id)
        if canonical not in self._allowed_cache:
            schema = self.registry.resolve_form_schema(canonical)
            self._allowed_cache[canonical] = {f["field_id"]: f for f in schema["fields"]}
        return self._allowed_cache[canonical]

    @staticmethod
    def _format_field_spec(f: Dict[str, Any]) -> str:
        meta_parts: List[str] = [f["type"]]
        meta_parts.append("infer" if f.get("allow_inference") else "no-infer")
        if f.get("temporal_scope"):
            meta_parts.append(f["temporal_scope"])
        if f.get("enum_values"):
            meta_parts.append("enum=" + "/".join(str(x) for x in f["enum_values"]))
        if f.get("range"):
            r = f["range"]
            meta_parts.append(f"range={r[0]}..{r[1]}")
        if f.get("format"):
            meta_parts.append(f"fmt={f['format']}")

        line = f"  - {f['field_id']} [{', '.join(meta_parts)}]: {f['label_vi']}"
        if f.get("extraction_hint"):
            line += f" — {f['extraction_hint']}"
        if f.get("synonyms"):
            line += f" (từ khóa: {', '.join(f['synonyms'])})"
        return line

    def build_system_prompt(self, form_id: str = "30_benh_an_dau") -> str:
        canonical = self.registry.resolve_form_id(form_id)
        if canonical in self._prompt_cache:
            return self._prompt_cache[canonical]

        schema = self.registry.resolve_form_schema(canonical)
        policies = self.registry.get_policies()
        profile = schema.get("prompt_profile", {})
        role_persona = profile.get(
            "role_persona",
            f"Trợ lý AI Y tế Chuyên gia phụ trách biểu mẫu {schema['title_vi']}",
        )

        sections_txt: List[str] = []
        sections_txt.append(
            f"{role_persona}.\n"
            f"BIỂU MẪU ĐANG CHỌN: {schema['title_vi']} (Mã: {schema['code']} | {schema['official_code']}).\n"
            f"NHIỆM VỤ: Đọc hội thoại khám bệnh hoặc ghi chú lâm sàng, trích xuất tối đa thông tin có căn cứ "
            f"và trả về DUY NHẤT JSON cập nhật các trường thuộc danh mục chuẩn của biểu mẫu này."
        )

        # 1. Global policies được form kích hoạt
        for pid in profile.get("policies", []):
            pol = policies.get(pid)
            if not pol:
                continue
            block = [f"═══ {pol['title']} ═══"]
            block.extend(f"• {r}" for r in pol.get("rules", []))
            sections_txt.append("\n".join(block))

        # 2. Quy tắc tổng hợp từ các khối được lắp ghép + quy tắc riêng chuyên khoa
        combined_rules: List[str] = []
        for r in schema.get("block_rules", []) + profile.get("extra_rules", []):
            if r not in combined_rules:
                combined_rules.append(r)
        if combined_rules:
            sections_txt.append(
                "═══ QUY TẮC NGHIỆP VỤ CỦA BIỂU MẪU ═══\n"
                + "\n".join(f"• {r}" for r in combined_rules)
            )

        # 3. Nhóm ưu tiên trích xuất động
        p1 = [f["field_id"] for f in schema["fields"] if f.get("priority") == 1]
        p2 = [f["field_id"] for f in schema["fields"] if f.get("priority") == 2]
        sections_txt.append(
            "═══ THỨ TỰ ƯU TIÊN TRÍCH XUẤT ═══\n"
            f"• ƯU TIÊN 1 (rà soát kỹ nhất, đặt đầu mảng updates): {', '.join(p1[:35])}\n"
            f"• ƯU TIÊN 2 (thông tin lâm sàng chính): {', '.join(p2[:35])}\n"
            "• ƯU TIÊN 3 (các trường còn lại): CHỈ điền khi hội thoại nêu rõ trực tiếp, không suy diễn."
        )

        # 4. Danh mục trường chuẩn nhóm theo Trang & Khối (chỉ gồm trường của form này)
        by_page: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
        for sec in schema["sections"]:
            for f in sec["fields"]:
                by_page[int(f.get("page", 1))].append(f)

        catalog_lines = ["═══ DANH MỤC TRƯỜNG CHUẨN CỦA BIỂU MẪU (KHÔNG TỰ ĐẶT FIELD_ID KHÁC) ═══"]
        for page_no in sorted(by_page.keys()):
            catalog_lines.append(f"\n[TRANG {page_no}]")
            for f in by_page[page_no]:
                catalog_lines.append(self._format_field_spec(f))
        sections_txt.append("\n".join(catalog_lines))

        # 5. Bảng ánh xạ ngữ cảnh từ các khối đang gắn
        if schema.get("mapping_hints"):
            sections_txt.append(
                "═══ BẢNG ÁNH XẠ NGỮ CẢNH LÂM SÀNG ═══\n"
                + "\n".join(f"• {h}" for h in schema["mapping_hints"])
            )

        # 6. Ví dụ mẫu theo few_shot_group
        examples = self.registry.get_examples(profile.get("few_shot_group", ""))
        if examples:
            ex_lines = ["═══ VÍ DỤ MẪU ═══"]
            for idx, ex in enumerate(examples[:2], 1):
                ex_lines.append(f"Ví dụ {idx} — {ex.get('title', '')}:")
                ex_lines.append(f"INPUT: {ex.get('input', '')}")
                ex_lines.append("OUTPUT:\n" + json.dumps(ex.get("output", {}), ensure_ascii=False))
            sections_txt.append("\n".join(ex_lines))

        compiled = "\n\n".join(sections_txt)
        self._prompt_cache[canonical] = compiled
        return compiled

    def validate_and_normalize_updates(self, form_id: str, updates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Hậu kiểm JSON từ LLM:
        - Loại bỏ field_id không nằm trong danh mục của form hiện tại (chống hallucination).
        - Chuẩn hóa type, page, section, boolean checked và giới hạn numeric range.
        """
        if not isinstance(updates, list):
            return []
        allowed = self.get_allowed_fields(form_id)
        normalized: List[Dict[str, Any]] = []

        for item in updates:
            if not isinstance(item, dict):
                continue
            fid = str(item.get("field_id") or "").strip()
            if not fid or fid not in allowed:
                continue

            meta = allowed[fid]
            expected_type = meta.get("type", "text")
            req_type = item.get("type") or expected_type

            clean: Dict[str, Any] = {
                "page": int(item.get("page") or meta.get("page", 1)),
                "section": item.get("section") or meta.get("section", ""),
                "field_id": fid,
                "type": req_type if req_type in ("text", "number", "date", "enum", "checkbox", "vas", "rating_level", "beck_score") else expected_type,
            }

            if clean["type"] == "checkbox":
                raw_chk = item.get("checked")
                if raw_chk is None and "value" in item:
                    raw_chk = item["value"]
                if isinstance(raw_chk, str):
                    chk = raw_chk.strip().lower() in ("true", "1", "yes", "có", "x")
                else:
                    chk = bool(raw_chk)
                clean["checked"] = chk
            else:
                val = item.get("value")
                if val is None or str(val).strip() == "":
                    continue
                if clean["type"] in ("vas", "rating_level", "beck_score"):
                    try:
                        num = int(round(float(val)))
                        rng = meta.get("range")
                        if rng and len(rng) == 2:
                            num = max(rng[0], min(rng[1], num))
                        val = num
                    except Exception:
                        continue
                elif clean["type"] == "enum" and meta.get("enum_values"):
                    allowed_enums = meta["enum_values"]
                    if val not in allowed_enums:
                        # Thử ép int cho enum số (VD: "1" -> 1)
                        try:
                            ival = int(val)
                            if ival in allowed_enums:
                                val = ival
                        except Exception:
                            pass
                clean["value"] = val

            normalized.append(clean)
        return normalized

    def inspect_compiled_prompt(self, form_id: str) -> Dict[str, Any]:
        canonical = self.registry.resolve_form_id(form_id)
        schema = self.registry.resolve_form_schema(canonical)
        prompt = self.build_system_prompt(canonical)
        return {
            "form_id": canonical,
            "title_vi": schema["title_vi"],
            "blocks": [s["block_id"] for s in schema["sections"]],
            "field_count": len(schema["fields"]),
            "char_count": len(prompt),
            "approx_tokens": max(1, len(prompt) // 4),
            "system_prompt": prompt,
        }


prompt_builder = PromptBuilder()
