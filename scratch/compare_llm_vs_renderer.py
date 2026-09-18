import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(r"c:\Users\loidi\my_code\auto-fill-form")
JS_FILE = ROOT / "src" / "static" / "js" / "pain_record_renderer.js"
LLM_FILE = ROOT / "src" / "services" / "pain_record_llm.py"
PREVIEW_FILE = ROOT / "src" / "services" / "form_preview_service.py"

js_text = JS_FILE.read_text(encoding="utf-8")
llm_text = LLM_FILE.read_text(encoding="utf-8")
prev_text = PREVIEW_FILE.read_text(encoding="utf-8")

# 1. Parse ALIAS_MAP in JS
alias_map = {}
m = re.search(r"ALIAS_MAP\s*=\s*\{([^}]+)\}", js_text)
if m:
    for line in m.group(1).splitlines():
        al = re.search(r"['\"]([a-zA-Z0-9_]+)['\"]\s*:\s*['\"]([a-zA-Z0-9_]+)['\"]", line)
        if al:
            alias_map[al.group(1)] = al.group(2)

# 2. Extract DOM IDs by Page from pain_record_renderer.js
# Split pain_record_renderer.js by `else if (p === ` or `if (p === `
page_blocks = re.split(r"(?:else\s+if|if)\s*\(\s*p\s*===\s*(\d+)\s*\)", js_text)
ui_fields_by_page = {}

# The page_blocks list has: [before, page_num1, code1, page_num2, code2, ...]
for i in range(1, len(page_blocks), 2):
    p_num = int(page_blocks[i])
    p_code = page_blocks[i+1]
    
    # find all id="inp_...", id="chk_...", id="sel_...", name="..."
    inps = set(re.findall(r'id=["\'](?:inp|chk|sel)_([a-zA-Z0-9_]+)["\']', p_code))
    names = set(re.findall(r'name=["\']([a-zA-Z0-9_]+)["\']', p_code))
    
    # Specific page dynamic loops:
    if p_num == 4:
        # itemsP4 list
        p4_items = re.findall(r'\["[^"]*",\s*"[^"]*",\s*"([a-zA-Z0-9_]+)"\]', p_code)
        inps.update(p4_items)
    elif p_num == 5:
        inps.update(["vas_current", "vas_max", "vas_min"])
    elif p_num == 6:
        for q in range(1, 8):
            inps.add(f"p6_q{q}")
        inps.add("p6_score")
    elif p_num == 7:
        for c in range(1, 5):
            inps.add(f"course_{c}")
        inps.add("pain_scale_score")
    elif p_num == 10:
        for g in ["a","b","c","d","e","f","g"]:
            inps.add(f"beck_group_{g}")
    elif p_num == 11:
        for g in ["h","i","j","k","l","m"]:
            inps.add(f"beck_group_{g}")
        inps.update(["beck_score", "beck_level"])
    elif p_num == 15:
        inps.add("clinical_synthesis")
        for t in range(1, 9):
            inps.add(f"treatment_name_{t}")
            inps.add(f"treatment_date_{t}")
            inps.add(f"treatment_duration_{t}")
            inps.add(f"treatment_tolerability_{t}")
            inps.add(f"treatment_effect_{t}")
    elif p_num == 19:
        for f in range(1, 7):
            inps.add(f"followup_{f}_date")
            inps.add(f"followup_{f}_physician")
            inps.add(f"followup_{f}_next_step")
            inps.add(f"followup_{f}_next_app")
            
    ui_fields_by_page[p_num] = inps | names

# 3. Extract LLM SYSTEM_PROMPT catalog by Page
catalog_m = re.search(r"DANH MỤC FIELD ID CHUẨN XÁC 19 TRANG(.*?)═══════════════════════════════════════════════════\s*\n\s*BẢNG ÁNH XẠ", llm_text, re.DOTALL)
catalog_text = catalog_m.group(1) if catalog_m else ""

llm_fields_by_page = {}
current_p = None
for line in catalog_text.splitlines():
    line = line.strip()
    m_p = re.match(r"TRANG\s+(\d+)", line)
    if m_p:
        current_p = int(m_p.group(1))
        llm_fields_by_page[current_p] = set()
    elif current_p:
        # strip comments / descriptions
        line = re.sub(r'\[.*?\]', '', line)
        line = re.sub(r'\(.*?\)', '', line)
        line = re.sub(r'→.*', '', line)
        tokens = re.findall(r'\b[a-zA-Z][a-zA-Z0-9_]{2,}\b', line)
        for tok in tokens:
            if tok not in {"Checkbox", "Text", "type", "checked", "value", "rating_level", "beck_score", "vas"}:
                if tok.startswith("followup_N_"):
                    for n in range(1, 7):
                        llm_fields_by_page[current_p].add(tok.replace("followup_N_", f"followup_{n}_"))
                elif "1..8" in line:
                    prefix = tok.replace("_1", "")
                    for n in range(1, 9):
                        llm_fields_by_page[current_p].add(f"{prefix}_{n}")
                else:
                    llm_fields_by_page[current_p].add(tok)

print("="*80)
print("AUDIT ĐỐI SOÁT: LLM SYSTEM_PROMPT VS GIAO DIỆN FORM 19 TRANG (JS)")
print("="*80)

total_ui = 0
total_llm = 0
total_matched = 0

for p in range(1, 20):
    ui_f = ui_fields_by_page.get(p, set())
    llm_f = llm_fields_by_page.get(p, set())
    
    # Resolve aliases
    # If llm has field X, check if X is in ui_f or alias_map[X] in ui_f
    matched = set()
    llm_missing_in_ui = set()
    for lf in llm_f:
        real_id = alias_map.get(lf, lf)
        if real_id in ui_f or lf in ui_f:
            matched.add(lf)
        else:
            llm_missing_in_ui.add(lf)
            
    ui_not_in_llm = set()
    for uf in ui_f:
        # check if uf or any reverse alias in llm_f
        rev_aliases = [k for k, v in alias_map.items() if v == uf]
        if uf in llm_f or any(r in llm_f for r in rev_aliases):
            pass
        else:
            ui_not_in_llm.add(uf)

    total_ui += len(ui_f)
    total_llm += len(llm_f)
    total_matched += len(matched)
    
    print(f"\n📄 TRANG {p:2d}: UI có {len(ui_f):2d} trường | LLM prompt có {len(llm_f):2d} trường | Khớp: {len(matched):2d}")
    if llm_missing_in_ui:
        print(f"   ⚠️ LLM có nhắc nhưng UI KHÔNG TÌM THẤY ID ({len(llm_missing_in_ui)}): {sorted(list(llm_missing_in_ui))}")
    if ui_not_in_llm:
        print(f"   ℹ️ UI có trường nhưng LLM Prompt CHƯA LIỆT KÊ ({len(ui_not_in_llm)}): {sorted(list(ui_not_in_llm))}")
    if not llm_missing_in_ui and not ui_not_in_llm:
        print("   ✅ Khớp hoàn hảo 100%!")

print("\n" + "="*80)
print(f"TỔNG KẾT: Form UI có {total_ui} trường | LLM Prompt định nghĩa {total_llm} trường | Khớp thành công: {total_matched}")
print("="*80)
