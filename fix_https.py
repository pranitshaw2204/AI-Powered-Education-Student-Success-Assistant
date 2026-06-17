import os
import glob

frontend_dir = r"d:\AI-Powered Education Student Success Assistant\frontend\src"

for root, _, files in os.walk(frontend_dir):
    for file in files:
        if file.endswith(".tsx") or file.endswith(".ts"):
            path = os.path.join(root, file)
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            if "https://127.0.0.1:8000" in content:
                content = content.replace("https://127.0.0.1:8000", "http://127.0.0.1:8000")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)
                print(f"Fixed {path}")
