import re

with open('src/static/js/pain_record_renderer.js', 'r', encoding='utf-8', errors='ignore') as f:
    content = f.read()

# Find all input checkbox and radio
inputs = re.findall(r'<input[^>]+type=["\'](?:checkbox|radio)["\'][^>]*>', content)
print(f"Total checkbox/radio inputs found: {len(inputs)}")

# Check their ids, names, labels, onclick, onchange
for inp in inputs:
    print(inp)
