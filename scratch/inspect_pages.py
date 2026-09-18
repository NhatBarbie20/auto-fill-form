import re

with open('src/static/js/pain_record_renderer.js', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

# Split by pages
pages = re.split(r'//\s*={5,}\s*TRANG\s+(\d+)', text)
print(f"Found {len(pages)} chunks")

for i in range(1, len(pages), 2):
    p_num = pages[i]
    content = pages[i+1][:1000] # preview
    
    # search for checkbox, radio, button in this page
    inputs = re.findall(r'<input[^>]+(?:checkbox|radio)[^>]*>|<div[^>]+(?:card|option|btn)[^>]*onclick=[^>]*>', pages[i+1])
    if inputs:
        print(f"\n--- TRANG {p_num} (has {len(inputs)} interactive elements) ---")
        for inp in inputs[:10]:
            print("  ", inp.strip()[:100])
