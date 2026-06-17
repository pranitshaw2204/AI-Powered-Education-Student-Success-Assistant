import os
import re

frontend_dir = r"d:\AI-Powered Education Student Success Assistant\frontend\src\components"

for file in os.listdir(frontend_dir):
    if file.endswith(".tsx") or file.endswith(".ts"):
        path = os.path.join(frontend_dir, file)
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        
        # Replace broken HTTP methods
        methods = ["GET", "POST", "PUT", "DELETE", "PATCH"]
        for method in methods:
            bad_string = f"`{method}\""
            good_string = f"\"{method}\""
            if bad_string in content:
                content = content.replace(bad_string, good_string)
                print(f"Fixed {bad_string} in {file}")

        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

print("Syntax fixed")
