import os
import re

frontend_dir = r"d:\AI-Powered Education Student Success Assistant\frontend\src\components"

for file in os.listdir(frontend_dir):
    if file.endswith(".tsx") or file.endswith(".ts"):
        path = os.path.join(frontend_dir, file)
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        
        for i, line in enumerate(lines):
            # Check if there is an odd number of backticks on the line
            if line.count('`') % 2 != 0:
                print(f"{file}:{i+1}: {line.strip()}")
