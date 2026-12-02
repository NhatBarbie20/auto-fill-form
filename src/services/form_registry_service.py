"""
FormRegistryService: Nạp và resolve bộ chuẩn JSON 3 tầng trong `src/forms/`.
Hỗ trợ liệt kê 30+ biểu mẫu, resolve block + field_catalog + custom_fields
thành schema thống nhất cho cả PromptBuilder và Frontend GenericFormRenderer.
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional


class FormRegistryService:
    def __init__(self, forms_dir: Optional[Path] = None):
        base_dir = Path(__file__).resolve().parent.parent
        self.forms_dir = forms_dir or (base_dir / "forms")
        self._registry_cache: Optional[Dict[str, Any]] = None
        self._policies_cache: Optional[Dict[str, Any]] = None
        self._catalog_cache: Optional[Dict[str, Any]] = None
        self._blocks_cache: Dict[str, Dict[str, Any]] = {}
        self._templates_cache: Dict[str, Dict[str, Any]] = {}
        self._examples_cache: Dict[str, Dict[str, Any]] = {}
        self._resolved_cache: Dict[str, Dict[str, Any]] = {}

    def reload(self) -> None:
        self._registry_cache = None
        self._policies_cache = None
        self._catalog_cache = None
        self._blocks_cache.clear()
        self._templates_cache.clear()
        self._examples_cache.clear()
        self._resolved_cache.clear()

    def _load_json(self, path: Path) -> Dict[str, Any]:
        return json.loads(path.read_text(encoding="utf-8"))

    def get_registry(self) -> Dict[str, Any]:
        if self._registry_cache is None:
            self._registry_cache = self._load_json(self.forms_dir / "registry.json")
        return self._registry_cache

    def list_forms(self) -> List[Dict[str, Any]]:
        return list(self.get_registry().get("templates", []))

    def get_policies(self) -> Dict[str, Dict[str, Any]]:
        if self._policies_cache is None:
            data = self._load_json(self.forms_dir / "core" / "prompt_policies.json")
            self._policies_cache = data.get("policies", {})
        return self._policies_cache

    def get_field_catalog(self) -> Dict[str, Dict[str, Any]]:
        if self._catalog_cache is None:
            data = self._load_json(self.forms_dir / "core" / "field_catalog.json")
            self._catalog_cache = data.get("fields", {})
        return self._catalog_cache

    def get_block(self, block_id: str) -> Dict[str, Any]:
        if block_id not in self._blocks_cache:
            path = self.forms_dir / "blocks" / f"{block_id}.json"
            if not path.exists():
                raise FileNotFoundError(f"Không tìm thấy block '{block_id}' tại {path}")
            self._blocks_cache[block_id] = self._load_json(path)
        return self._blocks_cache[block_id]

    def get_examples(self, group: str) -> List[Dict[str, Any]]:
        if not group:
            return []
        if group not in self._examples_cache:
            path = self.forms_dir / "examples" / f"{group}.json"
            if path.exists():
                self._examples_cache[group] = self._load_json(path)
            else:
                self._examples_cache[group] = {"examples": []}
        return self._examples_cache[group].get("examples", [])

    @staticmethod
    def _normalize_id(val: str) -> str:
        return re.sub(r"[^a-zA-Z0-9]", "", str(val or "")).lower()

    def resolve_form_id(self, form_id: Optional[str], fallback: str = "30_benh_an_dau") -> str:
        if not form_id:
            return fallback
        templates = self.list_forms()
        exact = next((t["id"] for t in templates if t["id"] == form_id or t.get("code") == form_id), None)
        if exact:
            return exact
        norm = self._normalize_id(form_id)
        fuzzy = next(
            (
                t["id"]
                for t in templates
                if self._normalize_id(t["id"]) == norm
                or self._normalize_id(t.get("code", "")) == norm
                or self._normalize_id(t.get("officialCode", "")) == norm
                or (len(norm) == 2 and t["id"].startswith(f"{norm}_"))
            ),
            None,
        )
        return fuzzy or fallback

    def get_registry_entry(self, form_id: str) -> Dict[str, Any]:
        canonical = self.resolve_form_id(form_id, fallback="")
        if not canonical:
            raise KeyError(f"Không tìm thấy mẫu biểu mẫu '{form_id}' trong registry.")
        return next(t for t in self.list_forms() if t["id"] == canonical)

    def get_template(self, form_id: str) -> Dict[str, Any]:
        canonical = self.resolve_form_id(form_id, fallback="")
        if not canonical:
            raise KeyError(f"Không tìm thấy mẫu biểu mẫu '{form_id}'.")
        if canonical not in self._templates_cache:
            entry = self.get_registry_entry(canonical)
            tpath = self.forms_dir / entry["templateFile"]
            self._templates_cache[canonical] = self._load_json(tpath)
        return self._templates_cache[canonical]

    def get_sample_data(self, form_id: str) -> Dict[str, Any]:
        entry = self.get_registry_entry(form_id)
        sample_rel = entry.get("sampleFile")
        if not sample_rel:
            return {}
        spath = self.forms_dir / sample_rel
        if not spath.exists():
            return {}
        return self._load_json(spath)

    def resolve_form_schema(self, form_id: str) -> Dict[str, Any]:
        """
        Bung toàn bộ template = blocks + field_catalog + custom_fields thành schema chuẩn
        phục vụ cả PromptBuilder và GenericFormRenderer trên trình duyệt.
        """
        canonical = self.resolve_form_id(form_id, fallback="")
        if not canonical:
            raise KeyError(f"Không tìm thấy mẫu biểu mẫu '{form_id}'.")
        if canonical in self._resolved_cache:
            return self._resolved_cache[canonical]

        tpl = self.get_template(canonical)
        catalog = self.get_field_catalog()
        overrides = tpl.get("field_overrides", {})

        sections: List[Dict[str, Any]] = []
        flat_fields: List[Dict[str, Any]] = []
        block_rules: List[str] = []
        mapping_hints: List[str] = []
        seen_keys: set[str] = set()

        for bref in tpl.get("blocks", []):
            bid = bref["block_id"]
            block = self.get_block(bid)
            default_page = bref.get("page")

            for rule in block.get("block_rules", []):
                if rule not in block_rules:
                    block_rules.append(rule)
            for hint in block.get("mapping_hints", []):
                if hint not in mapping_hints:
                    mapping_hints.append(hint)

            section_fields: List[Dict[str, Any]] = []
            for raw_f in block.get("fields", []):
                if "ref" in raw_f:
                    cat = catalog.get(raw_f["ref"])
                    if not cat:
                        raise KeyError(f"Catalog key '{raw_f['ref']}' không tồn tại (block '{bid}').")
                    tkey = raw_f["target_key"]
                    resolved_f = {
                        "field_id": tkey,
                        "catalog_ref": raw_f["ref"],
                        "page": raw_f.get("page") or default_page or 1,
                        "section": raw_f.get("section") or bid,
                        "priority": raw_f.get("priority", 2),
                        "type": cat.get("type", "text"),
                        "label_vi": raw_f.get("label_vi") or cat.get("label_vi", tkey),
                        "temporal_scope": cat.get("temporal_scope", "present"),
                        "allow_inference": bool(cat.get("allow_inference", False)),
                    }
                    for opt in ("format", "enum_values", "range", "extraction_hint", "synonyms"):
                        if opt in cat:
                            resolved_f[opt] = cat[opt]
                else:
                    tkey = raw_f["field_id"]
                    resolved_f = {
                        "field_id": tkey,
                        "page": raw_f.get("page") or default_page or 1,
                        "section": raw_f.get("section") or bid,
                        "priority": raw_f.get("priority", 3),
                        "type": raw_f.get("type", "text"),
                        "label_vi": raw_f.get("label_vi", tkey),
                        "temporal_scope": raw_f.get("temporal_scope", "present"),
                        "allow_inference": bool(raw_f.get("allow_inference", False)),
                    }
                    for opt in ("format", "enum_values", "range", "extraction_hint", "synonyms"):
                        if opt in raw_f:
                            resolved_f[opt] = raw_f[opt]

                if tkey in overrides:
                    resolved_f.update(overrides[tkey])

                if tkey in seen_keys:
                    continue
                seen_keys.add(tkey)
                section_fields.append(resolved_f)
                flat_fields.append(resolved_f)

            sections.append({
                "block_id": bid,
                "title_vi": bref.get("title_vi") or block.get("title_vi", bid),
                "page": default_page or (section_fields[0]["page"] if section_fields else 1),
                "fields": section_fields,
            })

        custom_fields = tpl.get("custom_fields", [])
        if custom_fields:
            custom_section_fields: List[Dict[str, Any]] = []
            for cf in custom_fields:
                tkey = cf.get("target_key") or cf["field_id"]
                if tkey in seen_keys:
                    continue
                seen_keys.add(tkey)
                resolved_cf = {
                    "field_id": tkey,
                    "page": cf.get("page", 1),
                    "section": cf.get("section", "custom"),
                    "priority": cf.get("priority", 2),
                    "type": cf.get("type", "text"),
                    "label_vi": cf.get("label_vi", tkey),
                    "temporal_scope": cf.get("temporal_scope", "present"),
                    "allow_inference": bool(cf.get("allow_inference", False)),
                }
                for opt in ("format", "enum_values", "range", "extraction_hint", "synonyms"):
                    if opt in cf:
                        resolved_cf[opt] = cf[opt]
                custom_section_fields.append(resolved_cf)
                flat_fields.append(resolved_cf)

            if custom_section_fields:
                sections.append({
                    "block_id": "custom_fields",
                    "title_vi": "Thông tin chuyên khoa bổ sung",
                    "page": custom_section_fields[0]["page"],
                    "fields": custom_section_fields,
                })

        result = {
            "form_id": tpl["form_id"],
            "code": tpl.get("code", ""),
            "official_code": tpl.get("official_code", ""),
            "title_vi": tpl.get("title_vi", ""),
            "title_en": tpl.get("title_en", ""),
            "category": tpl.get("category", ""),
            "layout_group": tpl.get("layout_group", ""),
            "render_engine": tpl.get("render_engine", "moh_standard"),
            "data_shape": tpl.get("data_shape", "nested"),
            "prompt_profile": tpl.get("prompt_profile", {}),
            "render_config": tpl.get("render_config", {}),
            "block_rules": block_rules,
            "mapping_hints": mapping_hints,
            "sections": sections,
            "fields": flat_fields,
        }
        self._resolved_cache[canonical] = result
        return result


form_registry_service = FormRegistryService()
