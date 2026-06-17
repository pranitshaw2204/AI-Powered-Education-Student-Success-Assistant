import os

main_py = r"d:\AI-Powered Education Student Success Assistant\backend\app\main.py"
with open(main_py, "r", encoding="utf-8") as f:
    content = f.read()

# 1. Comment out HTTPSRedirectMiddleware
content = content.replace("app.add_middleware(HTTPSRedirectMiddleware)", "# app.add_middleware(HTTPSRedirectMiddleware)")

# 2. Fix CORSMiddleware allow_origins
content = content.replace('allow_origins=["https://localhost:5173", "https://127.0.0.1:5173", "https://localhost:3000"]',
                          'allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000"]')

# 3. Fix ALLOWED_ORIGINS array
content = content.replace('ALLOWED_ORIGINS = ["https://localhost:5173", "https://127.0.0.1:5173", "https://localhost:3000"]',
                          'ALLOWED_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000"]')

# 4. We should also check for strict cookies since they might fail without HTTPS
content = content.replace('secure=True, samesite="strict"', 'secure=False, samesite="lax"')

with open(main_py, "w", encoding="utf-8") as f:
    f.write(content)

print("Fixed main.py")
