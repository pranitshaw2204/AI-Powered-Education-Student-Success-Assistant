import os

frontend_dir = r"d:\AI-Powered Education Student Success Assistant\frontend\src\components"

for file in os.listdir(frontend_dir):
    if file.endswith(".tsx") or file.endswith(".ts"):
        path = os.path.join(frontend_dir, file)
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        
        # In my last regex, I replaced "localhost:8000" with "${API_BASE.replace('http://', '')}"
        # Some URLs look like "http://${API_BASE.replace('http://', '')}/api/users"
        # We want them to just be `${API_BASE}/api/users`
        # OR if it's inside `import.meta.env.VITE_API_BASE_URL || 'http://${API_BASE.replace('http://', '')}'` we just want `API_BASE` there too... actually, if it's `API_BASE` definition, it was already fixed to `window.location.hostname`.
        # Let's fix the specific broken strings.
        
        # Replace: 'http://${API_BASE.replace('http://', '')}'
        # With: 'http://' + window.location.hostname + ':8000'
        content = content.replace("'http://${API_BASE.replace('http://', '')}'", "`http://${window.location.hostname}:8000`")
        
        # And if there are any: "http://${API_BASE.replace('http://', '')}/api/..."
        # Replace with `${API_BASE}/api/...`
        content = content.replace("\"http://${API_BASE.replace('http://', '')}", "`${API_BASE}")
        content = content.replace("http://${API_BASE.replace('http://', '')}", "${API_BASE}")
        
        # Clean up any duplicate backticks like `${API_BASE}` inside a template literal.
        
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

print("Syntax fixed")
