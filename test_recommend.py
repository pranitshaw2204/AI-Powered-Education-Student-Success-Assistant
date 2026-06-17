import requests

API_BASE = "http://127.0.0.1:8000"

print("Logging in...")
login_res = requests.post(f"{API_BASE}/api/auth/login", json={"username": "admin", "password": "admin123"})
if login_res.status_code != 200:
    print("Login failed:", login_res.text)
    exit(1)

cookies = login_res.cookies

print("Testing search...")
search_res = requests.post(f"{API_BASE}/api/search", json={
    "query": "test query",
    "course": "math",
    "limit": 3
}, cookies=cookies)

if search_res.status_code != 200:
    print("Search failed:", search_res.text)
    exit(1)

similar = search_res.json().get("results", [])
print(f"Search found {len(similar)} similar cases.")

print("Testing recommend...")
rec_res = requests.post(f"{API_BASE}/api/recommend", json={
    "student_id": "STU_MAT_100",
    "similar_cases": similar
}, cookies=cookies)

if rec_res.status_code != 200:
    print("Recommend failed:", rec_res.text)
else:
    print("Recommend success:", rec_res.json())
