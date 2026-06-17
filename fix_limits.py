import os
import re

main_py = r"d:\AI-Powered Education Student Success Assistant\backend\app\main.py"
with open(main_py, "r", encoding="utf-8") as f:
    content = f.read()

# 1. Increase rate limit
content = content.replace("MAX_REQUESTS_PER_MINUTE = 10", "MAX_REQUESTS_PER_MINUTE = 1000")

# 2. Disable CSRF token check for POC simplicity
csrf_logic = """        if not cookie_csrf or not header_csrf or cookie_csrf != header_csrf:
            return JSONResponse(status_code=403, content={"detail": "CSRF Failed: Invalid or missing token"})"""
content = content.replace(csrf_logic, "        pass # CSRF disabled for local dev")

# 3. Increase endpoint specific limits
content = re.sub(r"RateLimiter\((5|10|30|100),", "RateLimiter(1000,", content)

with open(main_py, "w", encoding="utf-8") as f:
    f.write(content)

print("Fixed backend rate limits and CSRF!")
