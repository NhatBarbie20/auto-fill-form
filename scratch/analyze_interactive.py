import re
import sys

# Set utf-8 output
sys.stdout.reconfigure(encoding='utf-8')

renderer_path = 'src/static/js/pain_record_renderer.js'
with open(renderer_path, 'r', encoding='utf-8', errors='ignore') as f:
    lines = f.readlines()

patterns = [
    r'type=["\']checkbox["\']',
    r'type=["\']radio["\']',
    r'checkbox-pill',
    r'doc-chk',
    r'rating-btn',
    r'btn-rating',
    r'onclick=',
    r'ratingLevels',
    r'beckScores',
    r'calculateP6Score',
    r'calculateDN4Score',
    r'calculateBeckScore',
    r'populateFormData',
    r'collectCurrentFormData'
]

matches = []
for i, line in enumerate(lines, 1):
    for pat in patterns:
        if re.search(pat, line, re.IGNORECASE):
            matches.append((i, line.strip()))
            break

with open('scratch/interactive_analysis.txt', 'w', encoding='utf-8') as out:
    out.write(f"Total lines: {len(lines)}\n")
    out.write(f"Found {len(matches)} matching lines:\n\n")
    for line_num, content in matches:
        out.write(f"{line_num:4d}: {content}\n")

print(f"Saved {len(matches)} lines to scratch/interactive_analysis.txt")
