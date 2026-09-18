import glob
import re

files = glob.glob("src/**/*.js", recursive=True) + glob.glob("src/**/*.html", recursive=True) + glob.glob("src/**/*.py", recursive=True)

print("Searching for openPatientExamHistory / view historical form...")
for f in files:
    try:
        with open(f, 'r', encoding='utf-8') as fp:
            content = fp.read()
            if "openPatientExamHistory" in content or "openHistoricalFormModal" in content or "modal_historical_form" in content or "mHistContainer" in content:
                print(f"Match in: {f}")
    except Exception:
        pass
