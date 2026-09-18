import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(r"c:\Users\loidi\my_code\auto-fill-form")

# 1. Read schema_pain_record.json
schema_file = ROOT / "src" / "form-template" / "schema_pain_record.json"
with open(schema_file, "r", encoding="utf-8") as f:
    schema = json.load(f)

schema_fields_by_page = {}
all_schema_fields = {}
for page in schema.get("pages", []):
    p_num = page.get("page_number")
    fields = []
    for sec in page.get("sections", []):
        for f in sec.get("fields", []):
            fid = f.get("id")
            fields.append((fid, f.get("type"), f.get("label_vi", "")))
            all_schema_fields[fid] = {
                "page": p_num,
                "type": f.get("type"),
                "label": f.get("label_vi", ""),
                "options": f.get("options", [])
            }
    schema_fields_by_page[p_num] = fields

# 2. Read SYSTEM_PROMPT from pain_record_llm.py
llm_file = ROOT / "src" / "services" / "pain_record_llm.py"
llm_code = llm_file.read_text(encoding="utf-8")

# Extract SYSTEM_PROMPT
sys_prompt_m = re.search(r'SYSTEM_PROMPT\s*=\s*"""(.*?)"""', llm_code, re.DOTALL)
sys_prompt = sys_prompt_m.group(1) if sys_prompt_m else ""

# Extract catalog section
catalog_m = re.search(r'DANH MỤC FIELD ID CHUẨN XÁC 19 TRANG(.*?)═══════════════════════════════════════════════════\s*\n\s*BẢNG ÁNH XẠ', sys_prompt, re.DOTALL)
catalog_text = catalog_m.group(1) if catalog_m else ""

# Parse page by page in SYSTEM_PROMPT
prompt_pages = {}
current_p = None
for line in catalog_text.splitlines():
    line = line.strip()
    p_header = re.match(r'TRANG\s+(\d+)', line)
    if p_header:
        current_p = int(p_header.group(1))
        prompt_pages[current_p] = []
    elif current_p:
        # find potential field names (alphanumeric with underscores)
        # ignore bracketed texts like [Checkbox], [Text], etc.
        cleaned_line = re.sub(r'\[.*?\]', '', line)
        cleaned_line = re.sub(r'\(.*?\)', '', line)
        cleaned_line = re.sub(r'→.*', '', cleaned_line)
        cleaned_line = re.sub(r':.*', '', cleaned_line)
        tokens = re.findall(r'\b[a-zA-Z][a-zA-Z0-9_]{2,}\b', cleaned_line)
        for t in tokens:
            if t not in {"Checkbox", "Text", "type", "checked", "value", "rating_level", "beck_score", "vas"}:
                prompt_pages[current_p].append(t)

# Compare page by page
print("="*80)
print("AUDIT KẾT QUẢ SO SÁNH SCHEMA 19 TRANG VS SYSTEM_PROMPT CỦA LLM")
print("="*80)

for p in range(1, 20):
    s_fields = schema_fields_by_page.get(p, [])
    p_fields = prompt_pages.get(p, [])
    
    s_fids = {f[0] for f in s_fields}
    p_fids = set(p_fields)
    
    missing_in_prompt = s_fids - p_fids
    extra_in_prompt = p_fids - s_fids
    
    print(f"\n--- TRANG {p} --- (Schema có {len(s_fids)} trường, Prompt có {len(p_fids)} trường)")
    if missing_in_prompt:
        print(f"  [!] Có trong Schema nhưng KHÔNG THẤY trong Prompt catalog ({len(missing_in_prompt)}):")
        for m in sorted(missing_in_prompt):
            f_info = all_schema_fields.get(m, {})
            print(f"      - {m} ({f_info.get('type')}: {f_info.get('label')})")
    if extra_in_prompt:
        print(f"  [+] Có trong Prompt catalog nhưng KHÔNG CÓ trong Schema ({len(extra_in_prompt)}):")
        for e in sorted(extra_in_prompt):
            print(f"      - {e}")
    if not missing_in_prompt and not extra_in_prompt:
        print("  [OK] Khớp hoàn toàn 100%!")

