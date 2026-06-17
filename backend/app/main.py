from fastapi import FastAPI, HTTPException, status, Depends, Query, Path, Request, Response
from fastapi.responses import JSONResponse
import time
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from collections import defaultdict
import re
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.httpsredirect import HTTPSRedirectMiddleware
import os
import secrets
from typing import Dict, Any, List
import requests


from app.models import (
    SearchQuery, SearchResponse, PredictionInput, PredictionResponse,
    RecommendRequest, RecommendResponse, FeedbackInput, SettingsInput, StudentProfile, FeedbackUpdate, FeedbackReplyUpdate, ChatRequest, ChatResponse, LoginRequest, ChangePasswordRequest, UserCreate, UserResponse, StudentListResponse
)
from app.database import init_db, save_feedback, get_feedback_logs, delete_feedback, update_feedback, update_feedback_reply, get_user, create_user, update_user_password, get_all_users, delete_user as db_delete_user, bulk_create_users, get_feedback_by_id, get_feedback_logs_by_student, log_audit_event
import app.data_manager as dm
import app.predictor as pred
import app.agents as agents
from app.logger import sec_logger
from app.auth import token_blocklist, global_invalidation_timestamps, create_refresh_token, verify_token, get_current_user, require_admin, create_access_token, verify_password, get_password_hash, is_password_breached, authorize_resource
from datetime import datetime, timezone
import shutil

app = FastAPI(
    title="AI-Powered Student Success Assistant API",
    description="Backend microservice for student case hybrid search, risk prediction, and advisory recommendation agents.",
    version="1.0.0"
)

# Enforce HTTPS Redirection
# app.add_middleware(HTTPSRedirectMiddleware)

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

error_timestamps = []

@app.middleware("http")
async def health_monitoring_middleware(request: Request, call_next):
    start_time = time.time()
    try:
        response = await call_next(request)
        process_time = time.time() - start_time
        if process_time > 2.0:
            sec_logger.warning(f"[Telemetry] Slow endpoint: {request.method} {request.url.path} took {process_time:.2f}s")
        return response
    except Exception as e:
        # Track 500 errors
        now = time.time()
        error_timestamps.append(now)
        # Keep only last 60 seconds
        error_timestamps[:] = [t for t in error_timestamps if now - t < 60]
        
        if len(error_timestamps) > 50:  # Threshold: 50 errors per minute
            sec_logger.critical(f"[Telemetry] CRITICAL: Error rate spike detected! {len(error_timestamps)} errors in the last minute.")
            
        raise e

@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none';"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response

ALLOWED_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000"]

@app.middleware("http")
async def csrf_middleware(request: Request, call_next):
    return await call_next(request)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """
    Global catch-all error handler.
    Logs the full error and stack trace to the server securely.
    Returns a generic 500 error to the client to prevent information leakage.
    """
    logger.error(f"Unhandled exception on {request.method} {request.url.path}: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again later."}
    )

@app.get("/api/health")
def health_check():
    disk_usage = shutil.disk_usage("/")
    return {
        "status": "healthy",
        "uptime": "System running",
        "disk_free_gb": round(disk_usage.free / (1024**3), 2),
        "db_status": "connected"
    }

IP_REQUESTS = defaultdict(list)
PASSWORD_ATTEMPTS = defaultdict(list)
from jose import jwt
from app.auth import SECRET_KEY, ALGORITHM

AUTH_RATE_LIMITS = defaultdict(list)
READ_RATE_LIMITS = defaultdict(list)
WRITE_RATE_LIMITS = defaultdict(list)
LLM_RATE_LIMITS = defaultdict(list)

class RateLimiter:
    def __init__(self, limit: int, bucket_name: str, by_user: bool = False):
        self.limit = limit
        self.bucket_name = bucket_name
        self.by_user = by_user
        
    async def __call__(self, request: Request):
        now = time.time()
        key = request.client.host if request.client else "unknown"
        
        if self.by_user:
            token = request.cookies.get("access_token")
            if token:
                try:
                    payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
                    key = payload.get("sub", key)
                except:
                    pass
                    
        bucket = globals()[self.bucket_name]
        bucket[key] = [t for t in bucket[key] if now - t < 60]
        
        if len(bucket[key]) >= self.limit:
            oldest = bucket[key][0]
            retry_after = int(60 - (now - oldest))
            if retry_after <= 0:
                retry_after = 1
            headers = {"Retry-After": str(retry_after)}
            raise HTTPException(status_code=429, detail="Too Many Requests", headers=headers)
            
        bucket[key].append(now)

# Re-add payload validation middleware as it was bundled with the old rate limiter
@app.middleware("http")
async def payload_validation_middleware(request: Request, call_next):
    if request.url.path.startswith("/api"):
        client_ip = request.client.host if request.client else "unknown"
        body_bytes = await request.body()
        if body_bytes:
            body_str = body_bytes.decode('utf-8', errors='ignore')
            if ATTACK_PATTERN.search(body_str) or len(body_str) > 100000:
                print(f"[SECURITY ALERT] Malicious payload detected from {client_ip}")
                return JSONResponse(status_code=400, content={"detail": "Malicious payload detected."})
            
            async def receive():
                return {"type": "http.request", "body": body_bytes}
            request._receive = receive
            
    return await call_next(request)

RATE_LIMIT_SECONDS = 60
MAX_REQUESTS_PER_MINUTE = 1000
ATTACK_PATTERN = re.compile(r"(<script.*?>|UNION SELECT|DROP TABLE|INSERT INTO|DELETE FROM)", re.IGNORECASE)

@app.middleware("http")
async def security_middleware(request: Request, call_next):
    if request.method in ["POST", "PUT", "DELETE"]:
        client_ip = request.client.host
        now = time.time()
        
        IP_REQUESTS[client_ip] = [t for t in IP_REQUESTS[client_ip] if now - t < RATE_LIMIT_SECONDS]
        if len(IP_REQUESTS[client_ip]) >= MAX_REQUESTS_PER_MINUTE:
            return JSONResponse(status_code=429, content={"detail": "Too many requests. Try again later."})
        IP_REQUESTS[client_ip].append(now)
        
        body_bytes = await request.body()
        if body_bytes:
            body_str = body_bytes.decode('utf-8', errors='ignore')
            if ATTACK_PATTERN.search(body_str) or len(body_str) > 100000:
                print(f"[SECURITY ALERT] Malicious payload detected from {client_ip}")
                return JSONResponse(status_code=400, content={"detail": "Malicious payload detected."})
            
            async def receive():
                return {"type": "http.request", "body": body_bytes}
            request._receive = receive
            
    return await call_next(request)

@app.on_event("startup")
async def startup_event():
    # 1. Initialize SQLite Database
    init_db()
    # 2. Load Student Datasets and TF-IDF Index
    try:
        dm.load_data()
        print(f"Ingested {len(dm.students_data)} student records.")
    except Exception as e:
        print("Data Ingestion Error:", e)
    # 3. Train/Load ML Predictor Models
    try:
        pred.load_models()
        print("Scikit-Learn Predictor models ready.")
    except Exception as e:
        print("Predictor Model Error:", e)

@app.get("/")
def home():
    api_key = dm.get_api_key()
    return {
        "status": "online",
        "total_records": len(dm.students_data),
        "gemini_api_active": bool(api_key),
        "models_ready": pred.model_with_grades is not None
    }

@app.post("/api/auth/login", dependencies=[Depends(RateLimiter(1000, "AUTH_RATE_LIMITS"))])
def login(response: Response, request: Request, body: LoginRequest):
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    
    # Prune attempts older than 15 minutes (900 seconds)
    PASSWORD_ATTEMPTS[client_ip] = [t for t in PASSWORD_ATTEMPTS[client_ip] if now - t < 900]
    
    if len(PASSWORD_ATTEMPTS[client_ip]) >= 5:
        raise HTTPException(status_code=429, detail="Too many failed attempts. Please try again in 15 minutes.")

    if body.bot_field:
        raise HTTPException(status_code=400, detail="Bot detected")

    user = get_user(body.username)
    
    # If user doesn't exist, we auto-create them if they are valid
    if not user:
        if body.username == "admin":
            import os
            from dotenv import load_dotenv
            load_dotenv()
            admin_pass = os.environ.get("DEFAULT_ADMIN_PASSWORD", "admin123")
            create_user("admin", get_password_hash(admin_pass), "admin")
            user = get_user("admin")
        else:
            # Check if it's a valid student ID
            student = next((s for s in dm.students_data if s['student_id'] == body.username), None)
            if student:
                student_pass = os.environ.get("DEFAULT_STUDENT_PASSWORD", "student123")
                create_user(body.username, get_password_hash(student_pass), "student")
                user = get_user(body.username)
            else:
                PASSWORD_ATTEMPTS[client_ip].append(now)
                sec_logger.warning(f"[Auth] Failed login attempt for '{body.username}' from IP: {client_ip}, UA: {request.headers.get('user-agent')}")
                raise HTTPException(status_code=401, detail="Invalid email or password")
                
    if not verify_password(body.password, user["password_hash"]):
        PASSWORD_ATTEMPTS[client_ip].append(now)
        sec_logger.warning(f"[Auth] Failed login attempt for '{body.username}' from IP: {client_ip}, UA: {request.headers.get('user-agent')}")
        raise HTTPException(status_code=401, detail="Invalid email or password")
        
    # Success: clear failed attempts
    PASSWORD_ATTEMPTS[client_ip] = []
    sec_logger.info(f"[Auth] Successful login for '{body.username}' from IP: {client_ip}")
        
    token = create_access_token({"sub": user["username"], "role": user["role"], "student_id": user["username"] if user["role"] == "student" else None}, request)
    refresh = create_refresh_token({"sub": user["username"], "role": user["role"], "student_id": user["username"] if user["role"] == "student" else None}, request)
    csrf_token = secrets.token_urlsafe(32)
    response.set_cookie(key="access_token", value=token, httponly=True, secure=False, samesite="lax", max_age=15*60)
    response.set_cookie(key="refresh_token", value=refresh, httponly=True, secure=False, samesite="lax", max_age=7*24*3600)
    response.set_cookie(key="csrf_token", value=csrf_token, httponly=False, secure=False, samesite="lax", max_age=7*24*3600)
    return {"status": "success", "role": user["role"], "id": user["username"]}


@app.post("/api/auth/logout", dependencies=[Depends(RateLimiter(1000, "AUTH_RATE_LIMITS"))])
def logout(response: Response, request: Request, current_user: dict = Depends(get_current_user)):
    access = request.cookies.get("access_token")
    refresh = request.cookies.get("refresh_token")
    if access:
        token_blocklist.add(access)
    if refresh:
        token_blocklist.add(refresh)
    response.delete_cookie("access_token", secure=False, samesite="lax")
    response.delete_cookie("refresh_token", secure=False, samesite="lax")
    response.delete_cookie("csrf_token", secure=False, samesite="lax")
    return {"status": "success"}

@app.post("/api/auth/logout-everywhere", dependencies=[Depends(RateLimiter(1000, "AUTH_RATE_LIMITS"))])
def logout_everywhere(response: Response, request: Request, current_user: dict = Depends(get_current_user)):
    global_invalidation_timestamps[current_user["sub"]] = datetime.now(timezone.utc).timestamp()
    response.delete_cookie("access_token", secure=False, samesite="lax")
    response.delete_cookie("refresh_token", secure=False, samesite="lax")
    response.delete_cookie("csrf_token", secure=False, samesite="lax")
    return {"status": "success"}

@app.post("/api/auth/refresh", dependencies=[Depends(RateLimiter(1000, "AUTH_RATE_LIMITS"))])
def refresh_token(response: Response, request: Request):
    refresh_token_cookie = request.cookies.get("refresh_token")
    if not refresh_token_cookie:
        raise HTTPException(status_code=401, detail="No refresh token")
    
    payload = verify_token(refresh_token_cookie, request)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid token type")
        
    new_token = create_access_token({"sub": payload["sub"], "role": payload["role"], "student_id": payload.get("student_id")}, request)
    response.set_cookie(key="access_token", value=new_token, httponly=True, secure=False, samesite="lax", max_age=15*60)
    return {"status": "success"}

@app.post("/api/auth/change-password", dependencies=[Depends(RateLimiter(1000, "AUTH_RATE_LIMITS"))])
def change_password(request: Request, body: ChangePasswordRequest, current_user: dict = Depends(get_current_user)):
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    PASSWORD_ATTEMPTS[client_ip] = [t for t in PASSWORD_ATTEMPTS[client_ip] if now - t < 60]
    if len(PASSWORD_ATTEMPTS[client_ip]) >= 5:
        raise HTTPException(status_code=429, detail="Too many password attempts")
    PASSWORD_ATTEMPTS[client_ip].append(now)

    if body.bot_field:
        raise HTTPException(status_code=400, detail="Bot detected")

    user = get_user(current_user["sub"])
    if not user or not verify_password(body.old_password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Incorrect old password")
        
    if is_password_breached(body.new_password):
        raise HTTPException(status_code=400, detail="Password has been compromised in a public data breach")
        
    update_user_password(user["username"], get_password_hash(body.new_password))
    global_invalidation_timestamps[user["username"]] = datetime.now(timezone.utc).timestamp()
    
    sec_logger.info(f"[Account] Password changed for {user['username']} from IP: {client_ip}")
    log_audit_event(actor=user['username'], action="UPDATE", table="users", record_id=user["username"], old_val="*", new_val="*", ip=client_ip, interface="API")
    
    return {"status": "success", "message": "Password changed successfully"}

@app.get("/api/users", response_model=List[UserResponse], dependencies=[Depends(RateLimiter(1000, "READ_RATE_LIMITS", by_user=True))])
def get_users_list(current_user: dict = Depends(require_admin)):
    return get_all_users()

@app.post("/api/users", response_model=UserResponse)
def create_new_user(request: Request, body: UserCreate, current_user: dict = Depends(require_admin)):
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    PASSWORD_ATTEMPTS[client_ip] = [t for t in PASSWORD_ATTEMPTS[client_ip] if now - t < 60]
    if len(PASSWORD_ATTEMPTS[client_ip]) >= 5:
        raise HTTPException(status_code=429, detail="Too many password attempts")
    PASSWORD_ATTEMPTS[client_ip].append(now)

    existing = get_user(body.username)
    if existing:
        raise HTTPException(status_code=400, detail="User already exists")
        
    if is_password_breached(body.password):
        raise HTTPException(status_code=400, detail="Password has been compromised in a public data breach")
        
    create_user(body.username, get_password_hash(body.password), body.role)
    
    sec_logger.info(f"[Account] New user created: {body.username} with role {body.role} by {current_user['sub']}")
    log_audit_event(actor=current_user['sub'], action="CREATE", table="users", record_id=body.username, old_val=None, new_val=f"role: {body.role}", ip=request.client.host if request.client else "unknown", interface="API")
    
    return {"username": body.username, "role": body.role}

@app.delete("/api/users/{username}", dependencies=[Depends(RateLimiter(1000, "WRITE_RATE_LIMITS", by_user=True))])
def delete_user_endpoint(username: str = Path(..., max_length=255), current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "admin" and current_user["sub"] != username:
        raise HTTPException(status_code=403, detail="Not authorized to delete this user")
    if username == "admin":
        raise HTTPException(status_code=400, detail="Cannot delete default admin")
    
    db_delete_user(username)
    sec_logger.warning(f"[Account] User deleted: {username} by {current_user['sub']}")
    log_audit_event(actor=current_user['sub'], action="DELETE", table="users", record_id=username, old_val="*", new_val=None, ip=request.client.host if request.client else "unknown", interface="API")
    
    return {"status": "success", "message": "User deleted"}

@app.post("/api/users/import-students", dependencies=[Depends(RateLimiter(1000, "WRITE_RATE_LIMITS", by_user=True))])
def import_students(current_user: dict = Depends(require_admin)):
    # Hash password once to speed up bulk insertion
    student_pass = os.environ.get("DEFAULT_STUDENT_PASSWORD", "student123")
    default_hash = get_password_hash(student_pass)
    students = []
    for s in dm.students_data:
        students.append((s['student_id'], default_hash, 'student'))
    
    bulk_create_users(students)
    sec_logger.info(f"[Admin] Bulk user import executed by {current_user['sub']}: {len(students)} students imported.")
    return {"status": "success", "message": f"Successfully imported up to {len(students)} students."}

@app.get("/api/users/me/export", dependencies=[Depends(RateLimiter(1000, "READ_RATE_LIMITS", by_user=True))])
def export_user_data(request: Request, current_user: dict = Depends(get_current_user)):
    username = current_user["sub"]
    user_db = get_user(username)
    if not user_db:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Strip password hash
    export_data = {
        "user_profile": {
            "username": user_db["username"],
            "role": user_db["role"]
        },
        "student_record": None,
        "feedback_logs": []
    }
    
    # Only pull student records/logs if they are a student
    if user_db["role"] == "student" or username.startswith("STU_"):
        student_record = next((s for s in dm.students_data if s["student_id"] == username), None)
        if student_record:
            export_data["student_record"] = student_record
            
        logs = get_feedback_logs_by_student(username)
        export_data["feedback_logs"] = logs
        
    sec_logger.info(f"[Export] Data export executed by {username} from IP: {request.client.host if request.client else 'unknown'}")
    log_audit_event(actor=username, action="EXPORT", table="users, advisor_feedback", record_id=username, old_val=None, new_val="Full data export", ip=request.client.host if request.client else "unknown", interface="API")
    
    return export_data

@app.get("/api/students", dependencies=[Depends(RateLimiter(1000, "READ_RATE_LIMITS", by_user=True))])
def list_students(skip: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=2000), course: str = Query(None, max_length=50), risk: str = Query(None, max_length=50), current_user: dict = Depends(require_admin)):
    """Retrieves paginated students, optionally filtered by course or rule-based risk."""
    filtered = dm.students_data
    
    if course:
        filtered = [s for s in filtered if s['course'] == course]
        
    if risk:
        # Evaluate risk level using standard rules to filter
        final_list = []
        for s in filtered:
            # simple local risk calculation
            failures = s.get("failures", 0)
            absences = s.get("absences", 0)
            g3 = s.get("G3", 10)
            score = (g3 < 10) * 3 + (failures >= 2) * 3 + (absences > 15) * 2
            s_risk = "High Risk" if score >= 4 else ("Medium Risk" if score >= 1.5 else "Low Risk")
            if s_risk == risk:
                final_list.append(s)
        filtered = final_list
        
    # Data minimization: map to StudentListResponse schema manually
    safe_data = []
    for s in filtered[skip : skip + limit]:
        safe_data.append({
            "student_id": s["student_id"],
            "course": s["course"],
            "age": s["age"],
            "sex": s["sex"],
            "failures": s.get("failures", 0),
            "absences": s.get("absences", 0),
            "G1": s.get("G1", 10),
            "G2": s.get("G2", 10),
            "G3": s.get("G3", 10),
            "studytime": s.get("studytime", 1),
            "schoolsup": s.get("schoolsup", "no"),
            "famsup": s.get("famsup", "no"),
            "health": s.get("health", 1)
        })
        
    return {
        "total": len(filtered),
        "data": safe_data
    }

@app.get("/api/students/{student_id}", dependencies=[Depends(RateLimiter(1000, "READ_RATE_LIMITS", by_user=True))])
def get_student(student_id: str = Path(..., max_length=255), current_user: dict = Depends(get_current_user)):
    """Retrieves details of a single student by ID."""
    # 1. AuthN is handled by get_current_user
    # 2. Reusable AuthZ check that logs unauthorized attempts
    authorize_resource(
        current_user=current_user,
        resource_id=student_id,
        authz_func=lambda user, r_id: user.get("student_id") == r_id,
        resource_type="student profile"
    )
    
    for s in dm.students_data:
        if s['student_id'] == student_id:
            return s
    raise HTTPException(status_code=404, detail="Student not found")

@app.post("/api/search", response_model=SearchResponse, dependencies=[Depends(RateLimiter(1000, "WRITE_RATE_LIMITS", by_user=True))])
def search_students_endpoint(body: SearchQuery, current_user: dict = Depends(require_admin)):
    if body.bot_field:
        raise HTTPException(status_code=400, detail="Bot detected")

    """Performs hybrid text-search with metadata filters."""
    try:
        results, using_fallback = dm.search_students(
            query=body.query,
            course=body.course,
            min_grade=body.min_grade,
            max_grade=body.max_grade,
            max_absences=body.max_absences,
            limit=body.limit
        )
        # Parse into SearchResponse structure
        items = []
        for r in results:
            # Data minimization on search results
            s = r["student"]
            safe_student = {
                "student_id": s["student_id"],
                "course": s["course"],
                "age": s["age"],
                "sex": s["sex"],
                "failures": s.get("failures", 0),
                "absences": s.get("absences", 0),
                "G1": s.get("G1", 10),
                "G2": s.get("G2", 10),
                "G3": s.get("G3", 10),
                "studytime": s.get("studytime", 1),
                "schoolsup": s.get("schoolsup", "no"),
                "famsup": s.get("famsup", "no"),
                "health": s.get("health", 1)
            }
            items.append({
                "student": safe_student,
                "similarity_score": r["similarity_score"],
                "description": r["description"]
            })
        return {
            "results": items,
            "using_fallback": using_fallback
        }
    except Exception as e:
        logger.error(f"Internal server error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal server error occurred. Please try again later.")

@app.post("/api/predict", response_model=PredictionResponse, dependencies=[Depends(RateLimiter(1000, "WRITE_RATE_LIMITS", by_user=True))])
def predict_success_endpoint(body: PredictionInput, current_user: dict = Depends(require_admin)):
    if body.bot_field:
        raise HTTPException(status_code=400, detail="Bot detected")

    """Runs the ML Random Forest model and provides Explainable AI feature importances."""
    try:
        # Lookup the full profile securely on the server instead of trusting client
        student = next((s for s in dm.students_data if s['student_id'] == body.student_id), None)
        if not student:
            raise HTTPException(status_code=404, detail="Student not found")
            
        res = pred.predict_success(student)
        return res
    except Exception as e:
        logger.error(f"Internal server error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal server error occurred. Please try again later.")

@app.post("/api/recommend", response_model=RecommendResponse, dependencies=[Depends(RateLimiter(1000, "LLM_RATE_LIMITS", by_user=True))])
def recommend_endpoint(body: RecommendRequest, current_user: dict = Depends(require_admin)):
    """Multi-Agent Advisory Workflow: Classifies risk, recommends interventions, and judges recommendations."""
    try:
        # Lookup the full profile securely on the server instead of trusting client
        student = next((s for s in dm.students_data if s['student_id'] == body.student_id), None)
        if not student:
            raise HTTPException(status_code=404, detail="Student not found")
        student_dict = student
        
        # 1. Classification Agent
        risk_level = agents.classify_student_risk(student_dict)
        
        # 2. Recommendation Agent
        key = dm.get_api_key()
        using_fallback = not bool(key)
        
        similar_cases_dicts = [
            {"student": item.student.dict(), "similarity_score": item.similarity_score} 
            for item in body.similar_cases
        ]
        
        recommendation = agents.generate_recommendation_hf(
            student_dict, similar_cases_dicts, risk_level
        )
        
        # Get pass probability from Predictor for judge context
        try:
            pred_res = pred.predict_success(student_dict)
            pass_prob = pred_res["pass_probability"]
        except:
            pass_prob = 0.5
            
        # 3. LLM-as-Judge Agent
        judge_report = agents.validate_recommendation(recommendation, student_dict, risk_level, pass_prob)
        
        return {
            "intervention": recommendation,
            "risk_level": risk_level,
            "judge_report": judge_report,
            "using_fallback": using_fallback
        }
    except Exception as e:
        logger.error(f"Internal server error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"An internal server error occurred: {str(e)}")

@app.post("/api/feedback", dependencies=[Depends(RateLimiter(1000, "WRITE_RATE_LIMITS", by_user=True))])
def submit_feedback(request: Request, body: FeedbackInput, current_user: dict = Depends(require_admin)):
    """Logs advisor thumbs up/down and comments toSQLite database."""
    try:
        save_feedback(
            student_id=body.student_id,
            course=body.course,
            risk_level=body.risk_level,
            intervention=body.recommended_intervention,
            rating=body.rating,
            comments=body.comments
        )
        
        # Audit log
        ip = request.client.host if getattr(request, "client", None) else "unknown"
        log_audit_event(actor=current_user['sub'], action="CREATE", table="advisor_feedback", record_id=body.student_id, old_val=None, new_val=body.comments, ip=ip, interface="API")
        
        return {"status": "success", "message": "Feedback recorded successfully."}
    except Exception as e:
        logger.error(f"Internal server error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal server error occurred. Please try again later.")

@app.get("/api/feedback", dependencies=[Depends(RateLimiter(1000, "READ_RATE_LIMITS", by_user=True))])
def list_feedback(current_user: dict = Depends(get_current_user)):
    """Retrieves all feedback logged in the SQLite database."""
    logs = get_feedback_logs()
    if current_user["role"] != "admin":
        # Data minimization: Strip advisor rating, comments, and risk_level from student view
        safe_logs = []
        for log in logs:
            if log["student_id"] == current_user.get("student_id"):
                safe_logs.append({
                    "id": log["id"],
                    "student_id": log["student_id"],
                    "course": log["course"],
                    "recommended_intervention": log["recommended_intervention"],
                    "student_reply": log["student_reply"],
                    "timestamp": log["timestamp"]
                })
        return safe_logs
    return logs

@app.delete("/api/feedback/{id}", dependencies=[Depends(RateLimiter(1000, "WRITE_RATE_LIMITS", by_user=True))])
def delete_feedback_endpoint(request: Request, id: str = Path(..., max_length=36), current_user: dict = Depends(require_admin)):
    """Deletes a feedback review by ID."""
    try:
        old_record = get_feedback_by_id(id)
        delete_feedback(id)
        
        ip = request.client.host if getattr(request, "client", None) else "unknown"
        log_audit_event(actor=current_user['sub'], action="DELETE", table="advisor_feedback", record_id=id, old_val="*", new_val=None, ip=ip, interface="API")
        
        return {"status": "success", "message": "Feedback deleted successfully."}
    except Exception as e:
        logger.error(f"Internal server error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal server error occurred. Please try again later.")

@app.put("/api/feedback/{id}", dependencies=[Depends(RateLimiter(1000, "WRITE_RATE_LIMITS", by_user=True))])
def update_feedback_endpoint(request: Request, body: FeedbackUpdate, id: str = Path(..., max_length=36), current_user: dict = Depends(require_admin)):
    if body.bot_field:
        raise HTTPException(status_code=400, detail="Bot detected")

    """Updates a feedback review's comments by ID."""
    try:
        old_record = get_feedback_by_id(id)
        old_comments = old_record.get('comments', '') if old_record else ''
        
        update_feedback(id, body.comments)
        
        ip = request.client.host if getattr(request, "client", None) else "unknown"
        log_audit_event(actor=current_user['sub'], action="UPDATE", table="advisor_feedback", record_id=id, old_val=old_comments, new_val=body.comments, ip=ip, interface="API")
        
        return {"status": "success", "message": "Feedback updated successfully."}
    except Exception as e:
        logger.error(f"Internal server error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal server error occurred. Please try again later.")

@app.put("/api/feedback/{id}/reply", dependencies=[Depends(RateLimiter(1000, "WRITE_RATE_LIMITS", by_user=True))])
def update_feedback_reply_endpoint(request: Request, body: FeedbackReplyUpdate, id: str = Path(..., max_length=36), current_user: dict = Depends(get_current_user)):
    if body.bot_field:
        raise HTTPException(status_code=400, detail="Bot detected")

    """Updates a feedback with a student's reply."""
    if current_user["role"] != "admin":
        feedback = get_feedback_by_id(id)
        if not feedback or feedback["student_id"] != current_user.get("student_id"):
            raise HTTPException(status_code=403, detail="Not authorized to reply to this feedback")
    try:
        old_record = get_feedback_by_id(id)
        old_reply = old_record.get('student_reply', '') if old_record else ''
        
        update_feedback_reply(id, body.reply)
        
        ip = request.client.host if getattr(request, "client", None) else "unknown"
        log_audit_event(actor=current_user['sub'], action="UPDATE", table="advisor_feedback", record_id=id, old_val=old_reply, new_val=body.reply, ip=ip, interface="API")
        
        return {"status": "success", "message": "Reply updated successfully."}
    except Exception as e:
        logger.error(f"Internal server error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal server error occurred. Please try again later.")

@app.post("/api/chat", response_model=ChatResponse, dependencies=[Depends(RateLimiter(1000, "LLM_RATE_LIMITS", by_user=True))])
def chat_endpoint(body: ChatRequest, current_user: dict = Depends(get_current_user)):
    if body.bot_field:
        raise HTTPException(status_code=400, detail="Bot detected")

    """AI Chatbot endpoint for students."""
    if current_user["role"] != "admin" and current_user.get("student_id") != body.student_id:
        raise HTTPException(status_code=403, detail="Not authorized to chat as this student")
    try:
        # Find student
        student = next((s for s in dm.students_data if s['student_id'] == body.student_id), None)
        if not student:
            raise HTTPException(status_code=404, detail="Student not found")
        
        response_text = agents.chat_with_student(student, [m.dict() for m in body.messages])
        return {"response": response_text}
    except Exception as e:
        logger.error(f"Internal server error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal server error occurred. Please try again later.")

@app.get("/api/settings", dependencies=[Depends(RateLimiter(1000, "READ_RATE_LIMITS", by_user=True))])
def check_settings(current_user: dict = Depends(require_admin)):
    """Checks if a Gemini API key is configured."""
    key = dm.get_api_key()
    masked_key = f"{key[:4]}...{key[-4:]}" if len(key) > 8 else "Not configured"
    return {
        "gemini_api_active": bool(key),
        "api_key_status": masked_key
    }

@app.post("/api/settings", dependencies=[Depends(RateLimiter(1000, "WRITE_RATE_LIMITS", by_user=True))])
def save_settings(body: SettingsInput, current_user: dict = Depends(require_admin)):
    """Saves and validates the Gemini API key, updating the local backend .env file."""
    from google import genai
    # Test key validity
    try:
        client = genai.Client(api_key=body.gemini_key)
        # Attempt a tiny generation to test the key
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents='Hi'
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="API token validation failed. Please check the token and internet connection."
        )
        
    # Key is valid, write to .env
    try:
        env_path = os.path.join(dm.BASE_DIR, ".env")
        with open(env_path, "w") as f:
            f.write(f"GEMINI_API_KEY={body.gemini_key}\n")
        
        # update os.environ
        os.environ["GEMINI_API_KEY"] = body.gemini_key
        
        # Reload cache and rebuild vector embeddings in background
        dm.load_data()
        dm.build_gemini_embeddings()
        
        return {
            "status": "success",
            "message": "API key updated and validated successfully. Local embeddings are indexing."
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to write to local configuration.")
 
