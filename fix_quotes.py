import os
import re

frontend_dir = r"d:\AI-Powered Education Student Success Assistant\frontend\src\components"

for file in os.listdir(frontend_dir):
    if file.endswith(".tsx") or file.endswith(".ts"):
        path = os.path.join(frontend_dir, file)
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        
        # We need to replace strings that look like:
        # `${API_BASE}/api/users"
        # with:
        # `${API_BASE}/api/users`
        
        # Regex: match `${API_BASE} followed by anything that isn't a double-quote, followed by a double-quote
        # Then replace the double quote with a backtick
        new_content = re.sub(r"(`\$\{API_BASE\}[^\"]*)\"", r"\1`", content)
        
        if new_content != content:
            with open(path, "w", encoding="utf-8") as f:
                f.write(new_content)
            print(f"Fixed quotes in {file}")

print("Syntax fixed")
