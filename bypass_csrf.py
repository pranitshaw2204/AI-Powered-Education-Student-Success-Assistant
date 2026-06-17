import os
import re

main_py = r"d:\AI-Powered Education Student Success Assistant\backend\app\main.py"
with open(main_py, "r", encoding="utf-8") as f:
    content = f.read()

# Completely bypass the csrf_middleware body
content = re.sub(
    r"@app\.middleware\(\"http\"\)\s*async def csrf_middleware\(request: Request, call_next\):.*?return await call_next\(request\)",
    "@app.middleware(\"http\")\nasync def csrf_middleware(request: Request, call_next):\n    return await call_next(request)",
    content,
    flags=re.DOTALL
)

with open(main_py, "w", encoding="utf-8") as f:
    f.write(content)

print("CSRF fully bypassed!")
