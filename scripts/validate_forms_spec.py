"""
Kiểm định toàn vẹn chuẩn JSON 3 tầng trong `src/forms/`.
- Kiểm tra mọi ref -> field_catalog.json
- Kiểm tra mọi block_id -> blocks/*.json
- Kiểm tra mọi policy -> prompt_policies.json
- Kiểm tra không trùng lặp target_key trong cùng một form
- Thống kê số lượng trường & kích thước prompt cho cả 30 mẫu.

Chạy: python scripts/validate_forms_spec.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORMS_DIR = ROOT / "src" / "forms"


def main() -> int:
    registry = json.loads((FORMS_DIR / "registry.json").read_text(encoding="utf-8"))
    policies = json.loads((FORMS_DIR / "core" / "prompt_policies.json").read_text(encoding="utf-8"))["policies"]
    catalog = json.loads((FORMS_DIR / "core" / "field_catalog.json").read_text(encoding="utf-8"))["fields"]

    errors: list[str] = []
    templates = registry.get("templates", [])
    print(f"Validating {len(templates)} form templates in {FORMS_DIR}...\n")

    for entry in templates:
        fid = entry["id"]
        tpl_path = FORMS_DIR / entry["templateFile"]
        if not tpl_path.exists():
            errors.append(f"[{fid}] Missing templateFile: {tpl_path}")
            continue
        tpl = json.loads(tpl_path.read_text(encoding="utf-8"))

        # Check policies
        for pid in tpl.get("prompt_profile", {}).get("policies", []):
            if pid not in policies:
                errors.append(f"[{fid}] Unknown policy '{pid}'")

        # Check few-shot group
        fg = tpl.get("prompt_profile", {}).get("few_shot_group", "")
        if fg and not (FORMS_DIR / "examples" / f"{fg}.json").exists():
            errors.append(f"[{fid}] Missing examples file: examples/{fg}.json")

        # Check blocks & field refs & duplicate target_keys
        seen_keys: dict[str, str] = {}
        total_fields = 0
        for bref in tpl.get("blocks", []):
            bid = bref["block_id"]
            bpath = FORMS_DIR / "blocks" / f"{bid}.json"
            if not bpath.exists():
                errors.append(f"[{fid}] Missing block '{bid}' at {bpath}")
                continue
            blk = json.loads(bpath.read_text(encoding="utf-8"))
            for f in blk.get("fields", []):
                if "ref" in f:
                    if f["ref"] not in catalog:
                        errors.append(f"[{fid}] Block '{bid}' references unknown catalog key '{f['ref']}'")
                    tkey = f["target_key"]
                else:
                    tkey = f["field_id"]
                if tkey in seen_keys:
                    errors.append(f"[{fid}] Duplicate target_key '{tkey}' in block '{bid}' (already in '{seen_keys[tkey]}')")
                else:
                    seen_keys[tkey] = bid
                total_fields += 1

        for cf in tpl.get("custom_fields", []):
            tkey = cf.get("target_key") or cf.get("field_id")
            if tkey in seen_keys:
                errors.append(f"[{fid}] Duplicate custom field '{tkey}'")
            else:
                seen_keys[tkey] = "custom_fields"
            total_fields += 1

        sample_path = FORMS_DIR / entry.get("sampleFile", "")
        if entry.get("sampleFile") and not sample_path.exists():
            errors.append(f"[{fid}] Missing sampleFile: {sample_path}")

        print(f"  OK {fid:24s} | blocks={len(tpl.get('blocks', [])):2d} | fields={total_fields:3d} | engine={tpl.get('render_engine')}")

    print()
    if errors:
        print(f"FAILED with {len(errors)} error(s):")
        for e in errors:
            print("  -", e)
        return 1

    print(f"SUCCESS: All {len(templates)} form templates passed validation with 0 errors.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
