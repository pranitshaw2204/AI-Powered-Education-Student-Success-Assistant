import os
import jwt
import hashlib
import requests
from datetime import datetime, timedelta, timezone
from passlib.context import CryptContext
from fastapi import HTTPException, Request, Depends
from typing import Dict, Any, Callable
from app.logger import sec_logger

from dotenv import load_dotenv
load_dotenv()
SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "super-secret-educational-key")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 15 # 15 minutes
REFRESH_TOKEN_EXPIRE_DAYS = 7 # 7 days

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

token_blocklist = set()
global_invalidation_timestamps: Dict[str, float] = {}

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def is_password_breached(password: str) -> bool:
    sha1_hash = hashlib.sha1(password.encode('utf-8')).hexdigest().upper()
    prefix, suffix = sha1_hash[:5], sha1_hash[5:]
    try:
        response = requests.get(f"https://api.pwnedpasswords.com/range/{prefix}", timeout=5)
        if response.status_code == 200:
            hashes = (line.split(':')[0] for line in response.text.splitlines())
            return suffix in hashes
    except requests.RequestException:
        pass # Fail open if API is down to not block users, or log it
    return False

def generate_fingerprint(request: Request) -> str:
    ip = request.client.host if request.client else "unknown"
    ua = request.headers.get("user-agent", "unknown")
    return hashlib.sha256(f"{ip}:{ua}:{SECRET_KEY}".encode('utf-8')).hexdigest()

def create_access_token(data: dict, request: Request) -> str:
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    to_encode.update({
        "exp": now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES), 
        "iat": now.timestamp(),
        "fingerprint": generate_fingerprint(request)
    })
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def create_refresh_token(data: dict, request: Request) -> str:
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    to_encode.update({
        "exp": now + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS), 
        "iat": now.timestamp(), 
        "type": "refresh",
        "fingerprint": generate_fingerprint(request)
    })
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def verify_token(token: str, request: Request) -> Dict[str, Any]:
    if token in token_blocklist:
        raise HTTPException(status_code=401, detail="Token revoked")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        
        # Check global invalidation
        iat = payload.get("iat", 0)
        sub = payload.get("sub", "")
        last_change = global_invalidation_timestamps.get(sub, 0)
        if iat < last_change:
            raise HTTPException(status_code=401, detail="Session expired due to global invalidation")
            
        # Check fingerprint
        expected_fp = generate_fingerprint(request)
        if payload.get("fingerprint") != expected_fp:
            raise HTTPException(status_code=401, detail="Session invalid: Client mismatch")
            
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

def get_current_user(request: Request):
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    payload = verify_token(token, request)
    if payload.get("type") == "refresh":
        raise HTTPException(status_code=401, detail="Cannot use refresh token as access token")
    return payload

def require_admin(request: Request, current_user: dict = Depends(get_current_user)):
    from app.database import get_user
    user = get_user(current_user.get("sub"))
    if not user or user.get("role") != "admin":
        ip = request.client.host if request and getattr(request, "client", None) else "unknown"
        sec_logger.warning(f"[AuthZ] Failed admin authorization attempt by {current_user.get('sub')} from IP: {ip}")
        raise HTTPException(status_code=403, detail="Admin privileges required")
    return current_user

def authorize_resource(current_user: dict, resource_id: Any, authz_func: Callable[[dict, Any], bool], resource_type: str = "resource"):
    """
    Reusable helper to verify resource ownership. 
    1. Authentication is implicitly verified by receiving current_user.
    2. Accepts an authz_func to check authorization.
    3. Logs unauthorized attempts.
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Not authenticated")
        
    if current_user.get("role") == "admin":
        return True # Admins have global bypass
        
    if not authz_func(current_user, resource_id):
        sec_logger.warning(f"[AuthZ] User '{current_user.get('sub')}' attempted to access {resource_type} '{resource_id}'")
        raise HTTPException(status_code=403, detail=f"Forbidden: You are not authorized to access this {resource_type}")
    
    return True
