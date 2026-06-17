import os

frontend_dir = r"d:\AI-Powered Education Student Success Assistant\frontend\src\components"

for file in os.listdir(frontend_dir):
    if file.endswith(".tsx") or file.endswith(".ts"):
        path = os.path.join(frontend_dir, file)
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        
        # Replace hardcoded localhost:8000 with dynamic API_BASE
        content = content.replace("localhost:8000", "${API_BASE.replace('http://', '')}")
        
        # Update the API_BASE definition
        if "import.meta.env.VITE_API_BASE_URL" in content:
            import re
            content = re.sub(
                r"const API_BASE = import\.meta\.env\.VITE_API_BASE_URL \|\| '[^']+';",
                "const API_BASE = `http://${window.location.hostname}:8000`;",
                content
            )
        
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

print("Dynamic API_BASE updated!")
