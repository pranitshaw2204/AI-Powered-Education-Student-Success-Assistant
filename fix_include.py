import os

frontend_dir = r"d:\AI-Powered Education Student Success Assistant\frontend\src\components"

for file in os.listdir(frontend_dir):
    if file.endswith(".tsx") or file.endswith(".ts"):
        path = os.path.join(frontend_dir, file)
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        
        # Replace the broken syntax
        content = content.replace("credentials: `include\"", "credentials: \"include\"")
        
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

print("Syntax fixed")
