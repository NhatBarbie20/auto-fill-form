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

# Extract ALIASES in Preview
alias_match = re.search(r"ALIASES = \{([^}]+)\}", preview_text)
preview_aliases = {}
if alias_match:
    for line in alias_match.group(1).splitlines():
        m = re.search(r"['\"]([a-zA-Z0-9_]+)['\"]\s*:\s*\[([^\]]+)\]", line)
        if m:
            key = m.group(1)
            targets = re.findall(r"['\"]([a-zA-Z0-9_]+)['\"]", m.group(2))
            preview_aliases[key] = targets

# Extract ALIASES in JS
js_alias_match = re.search(r"ALIAS_MAP\s*=\s*\{([^}]+)\}", renderer_text)
js_aliases = {}
if js_alias_match:
    for line in js_alias_match.group(1).splitlines():
        m = re.search(r"['\"]([a-zA-Z0-9_]+)['\"]\s*:\s*['\"]([a-zA-Z0-9_]+)['\"]", line)
        if m:
            js_aliases[m.group(1)] = m.group(2)

print("="*75)
print("CHI TIẾT ĐỐI SOÁT TỪNG TRANG (1 ĐẾN 19): FORM NHẬP LIỆU vs PREVIEW A4")
print("="*75)

# Split renderPageContent by page
page_sections_js = {}
for p in range(1, 20):
    pattern = rf"if\s*\(\s*p\s*===\s*{p}\s*\)\s*\{{(.*?)(?:else\s+if|\n\s*if\s*\(\s*p\s*===|\n\s*return\s+h;)"
    m = re.search(pattern, renderer_text, re.DOTALL)
    if m:
        page_sections_js[p] = m.group(1)
    else:
        # try last page
        pattern_last = rf"if\s*\(\s*p\s*===\s*{p}\s*\)\s*\{{(.*)"
        m2 = re.search(pattern_last, renderer_text, re.DOTALL)
        if m2:
            page_sections_js[p] = m2.group(1)[:4000]

# Split preview service by page
page_sections_py = {}
for p in range(1, 20):
    if p in (10, 11):
        pattern = r"#\s*={5,}\s*TRANG 10 & 11.*?\n(.*?)#\s*={5,}\s*TRANG 12"
        m = re.search(pattern, preview_text, re.DOTALL)
        if m:
            page_sections_py[10] = m.group(1)
            page_sections_py[11] = m.group(1)
    elif p < 19:
        pattern = rf"#\s*={5,}\s*TRANG {p}\b.*?\n(.*?)#\s*={5,}\s*TRANG {p+1}\b"
        m = re.search(pattern, preview_text, re.DOTALL)
        if m:
            page_sections_py[p] = m.group(1)
    else:
        pattern = r"#\s*={5,}\s*TRANG 19\b.*?\n(.*?)# Footer"
        m = re.search(pattern, preview_text, re.DOTALL)
        if m:
            page_sections_py[19] = m.group(1)

total_form_fields = 0
total_matched = 0
discrepancies = []

for p in range(1, 20):
    js_content = page_sections_js.get(p, "")
    py_content = page_sections_py.get(p, "")
    
    # Extract IDs in JS
    js_inputs = set(re.findall(r'id=["\']inp_([a-zA-Z0-9_]+)["\']', js_content))
    js_chks = set(re.findall(r'id=["\']chk_([a-zA-Z0-9_]+)["\']', js_content))
    js_radios = set(re.findall(r'name=["\']([a-zA-Z0-9_]+)["\']', js_content))
    
    # special cases
    if p == 5:
        js_inputs.update(["vas_current", "vas_max", "vas_min", "vas_score"])
    if p == 6:
        for i in range(1, 8):
            js_inputs.add(f"p6_q{i}")
        js_inputs.add("p6_score")
    if p == 7:
        js_chks.update(["course_1", "course_2", "course_3", "course_4"])
        js_inputs.add("pain_scale_score")
    if p == 8:
        for f in ["dn4_burning", "dn4_painful_cold", "dn4_electric_shocks", "dn4_pins_needles", "dn4_tingling", "dn4_numbness", "dn4_itching", "dn4_hypoesthesia_touch", "dn4_hypoesthesia_prick", "dn4_brushing", "dn4_score"]:
            if f.endswith("_score"):
                js_inputs.add(f)
            else:
                js_chks.add(f)
    if p in (10, 11):
        letters = ["a","b","c","d","e","f","g"] if p == 10 else ["h","i","j","k","l","m"]
        for l in letters:
            js_inputs.add(f"beck_group_{l}")
        if p == 11:
            js_inputs.add("beck_score")
            js_inputs.add("beck_level")
    if p == 15:
        for i in range(1, 9):
            js_inputs.add(f"treatment_name_{i}")
            js_inputs.add(f"treatment_date_{i}")
            js_inputs.add(f"treatment_duration_{i}")
            js_inputs.add(f"treatment_tolerability_{i}")
            js_inputs.add(f"treatment_effect_{i}")
    if p == 19:
        for i in range(1, 7):
            js_inputs.add(f"followup_{i}_date")
            js_inputs.add(f"followup_{i}_physician")
            js_inputs.add(f"followup_{i}_next_step")
            js_inputs.add(f"followup_{i}_next_app")

    all_js_fields = sorted(list(js_inputs | js_chks))
    total_form_fields += len(all_js_fields)
    
    # Check each in py_content or preview_aliases or preview_text
    page_missing = []
    for f in all_js_fields:
        # check if f is consumed in py
        found = False
        # direct lookup
        if f"'{f}'" in py_content or f'"{f}"' in py_content or f'f"{f}"' in py_content:
            found = True
        elif f in py_content:
            found = True
        elif f in preview_aliases:
            found = True
        else:
            # check if an alias of f is in py_content
            for ak, alist in preview_aliases.items():
                if f in alist and (f"'{ak}'" in py_content or f'"{ak}"' in py_content or ak in py_content):
                    found = True
                    break
        
        # also check if f is in whole preview_text (some fields might be on another page or header)
        if not found:
            if f"'{f}'" in preview_text or f'"{f}"' in preview_text:
                found = True

        if found:
            total_matched += 1
        else:
            page_missing.append(f)
            discrepancies.append((p, f))

    status_icon = "✅" if not page_missing else "⚠️"
    print(f"Trang {p:2d}: {status_icon} Form có {len(all_js_fields):2d} trường | Khớp Preview: {len(all_js_fields) - len(page_missing):2d} | Chưa khớp: {len(page_missing)}")
    if page_missing:
        print(f"         Chưa khớp Preview: {', '.join(page_missing)}")

print("\n" + "="*75)
print(f"TỔNG KẾT FORM -> PREVIEW A4:")
print(f"- Tổng số trường kiểm tra trên Form: {total_form_fields}")
print(f"- Số trường khớp hoàn toàn trong Preview A4: {total_matched} ({total_matched/total_form_fields*100:.1f}%)")
print(f"- Số trường cần lưu ý/chưa khớp: {len(discrepancies)}")
print("="*75)
