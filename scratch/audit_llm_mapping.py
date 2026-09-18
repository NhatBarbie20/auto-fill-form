import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(r"c:\Users\loidi\my_code\auto-fill-form")
JS_RENDERER = ROOT / "src" / "static" / "js" / "pain_record_renderer.js"
PREVIEW_SERVICE = ROOT / "src" / "services" / "form_preview_service.py"
LLM_SERVICE = ROOT / "src" / "services" / "pain_record_llm.py"

renderer_text = JS_RENDERER.read_text(encoding="utf-8")
preview_text = PREVIEW_SERVICE.read_text(encoding="utf-8")
llm_text = LLM_SERVICE.read_text(encoding="utf-8")

# Extract ALIAS_MAP from JS
js_alias_match = re.search(r"ALIAS_MAP\s*=\s*\{([^}]+)\}", renderer_text)
js_aliases = {}
if js_alias_match:
    for line in js_alias_match.group(1).splitlines():
        m = re.search(r"['\"]([a-zA-Z0-9_]+)['\"]\s*:\s*['\"]([a-zA-Z0-9_]+)['\"]", line)
        if m:
            js_aliases[m.group(1)] = m.group(2)

# Extract ALIASES from Preview
py_alias_match = re.search(r"ALIASES = \{([^}]+)\}", preview_text)
py_aliases = {}
if py_alias_match:
    for line in py_alias_match.group(1).splitlines():
        m = re.search(r"['\"]([a-zA-Z0-9_]+)['\"]\s*:\s*\[([^\]]+)\]", line)
        if m:
            key = m.group(1)
            targets = re.findall(r"['\"]([a-zA-Z0-9_]+)['\"]", m.group(2))
            py_aliases[key] = targets

# Extract all input and checkbox IDs from JS
dom_inputs = set(re.findall(r'id=["\']inp_([a-zA-Z0-9_]+)["\']', renderer_text))
dom_chks = set(re.findall(r'id=["\']chk_([a-zA-Z0-9_]+)["\']', renderer_text))
dom_names = set(re.findall(r'name=["\']([a-zA-Z0-9_]+)["\']', renderer_text))
all_dom_ids = dom_inputs | dom_chks | dom_names

# Add special interactive fields that JS renderer handles
for i in range(1, 8):
    all_dom_ids.add(f"p6_q{i}")
all_dom_ids.add("p6_score")
for i in range(1, 5):
    all_dom_ids.add(f"course_{i}")
all_dom_ids.add("pain_scale_score")
all_dom_ids.update(["vas_current", "vas_max", "vas_min", "vas_score", "vas_strongest_4weeks", "vas_average_4weeks"])
for l in ["a","b","c","d","e","f","g","h","i","j","k","l","m"]:
    all_dom_ids.add(f"beck_group_{l}")
    all_dom_ids.add(f"beck_{l}")
all_dom_ids.update(["beck_score", "beck_level"])

for i in range(1, 9):
    all_dom_ids.add(f"treatment_name_{i}")
    all_dom_ids.add(f"treatment_date_{i}")
    all_dom_ids.add(f"treatment_duration_{i}")
    all_dom_ids.add(f"treatment_tolerability_{i}")
    all_dom_ids.add(f"treatment_effect_{i}")

for i in range(1, 7):
    all_dom_ids.add(f"followup_{i}_date")
    all_dom_ids.add(f"followup_{i}_physician")
    all_dom_ids.add(f"followup_{i}_next_step")
    all_dom_ids.add(f"followup_{i}_next_app")

# Extract exact field IDs from LLM SYSTEM_PROMPT catalog
# Match lines starting with specific fields or listed after TRANG X
prompt_catalog = re.search(r"DANH MỤC FIELD ID CHUẨN XÁC 19 TRANG(.*?)═══════════════════════════════════════════════════\s*\n\s*BẢNG ÁNH XẠ", llm_text, re.DOTALL)
catalog_text = prompt_catalog.group(1) if prompt_catalog else ""

# Extract every field token from catalog
raw_tokens = re.findall(r"\b([a-z][a-z0-9_]{2,})\b", catalog_text)
# filter out non-fields
ignore_words = {"giá", "trị", "chọn", "nguyên", "dưới", "dạng", "mỗi", "mục", "dòng", "lần", "string", "boolean", "true", "false", "text", "checkbox", "vas", "rating_level", "beck_score", "type", "checked", "value", "sát", "toán", "nhất", "toàn", "bộ", "thực", "tế", "sau", "đây", "theo", "dõi"}

llm_catalog_fields = []
for tok in raw_tokens:
    if tok not in ignore_words and not tok.startswith("followup_n_"):
        llm_catalog_fields.append(tok)

# Deduplicate preserving order
seen = set()
unique_llm_fields = []
for f in llm_catalog_fields:
    if f not in seen:
        seen.add(f)
        unique_llm_fields.append(f)

print(f"Tổng số field IDs định nghĩa trong System Prompt LLM: {len(unique_llm_fields)}")

unmatched_llm_to_form = []
unmatched_llm_to_preview = []

def check_field_in_preview(f):
    if f"'{f}'" in preview_text or f'"{f}"' in preview_text or f'val("{f}")' in preview_text or f"val('{f}')" in preview_text:
        return True
    if f in py_aliases:
        return True
    for pk, plist in py_aliases.items():
        if f in plist:
            return True
    # dynamic patterns
    if re.match(r"treatment_[a-z]+_\d", f) or re.match(r"followup_\d_[a-z]+", f):
        return True
    return False

for f in unique_llm_fields:
    # 1. Check in Form (DOM or JS alias)
    resolved_f = js_aliases.get(f, f)
    in_form = (resolved_f in all_dom_ids) or (f in all_dom_ids)
    if not in_form:
        unmatched_llm_to_form.append(f)
    
    # 2. Check in Preview A4
    in_prev = check_field_in_preview(f) or check_field_in_preview(resolved_f)
    if not in_prev:
        unmatched_llm_to_preview.append(f)

print("\n" + "="*70)
print("1. ĐỐI SOÁT: LLM FIELD ID -> FORM NHẬP LIỆU (pain_record_renderer.js)")
print("="*70)
if unmatched_llm_to_form:
    print(f"Có {len(unmatched_llm_to_form)} trường LLM chưa có trong Form:")
    for uf in unmatched_llm_to_form:
        print(f"  - {uf}")
else:
    print("✅ 100% trường LLM định nghĩa đều có trong Form DOM / ALIAS_MAP!")

print("\n" + "="*70)
print("2. ĐỐI SOÁT: LLM FIELD ID -> PREVIEW A4 (form_preview_service.py)")
print("="*70)
if unmatched_llm_to_preview:
    print(f"Có {len(unmatched_llm_to_preview)} trường LLM chưa có trong Preview A4:")
    for uf in unmatched_llm_to_preview:
        print(f"  - {uf}")
else:
    print("✅ 100% trường LLM định nghĩa đều được map vào Preview A4!")
