"""
Authentication utilities: create user, authenticate, JWT create/verify, RBAC.
"""
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, List
from jose import jwt, JWTError
from passlib.context import CryptContext
from sqlalchemy import text
from app.config import settings
from app.db.connection import get_engine
from fastapi import Depends, Header, HTTPException, status

logger = logging.getLogger("smartid")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_user(username: str, email: str, password: str, role: str = "user") -> Optional[Dict]:
    engine = get_engine()
    with engine.connect() as conn:
        res = conn.execute(text("SELECT id FROM users WHERE username=:u OR email=:e"), {"u": username, "e": email}).fetchone()
        if res:
            return None
        hashed = hash_password(password)
        r = conn.execute(text("INSERT INTO users (username, email, hashed_password, role) VALUES (:u, :e, :h, :r)"),
                         {"u": username, "e": email, "h": hashed, "r": role})
        conn.commit()
        user_id = r.lastrowid if hasattr(r, "lastrowid") else None
        if user_id is None:
            row = conn.execute(text("SELECT id FROM users WHERE username=:u"), {"u": username}).fetchone()
            user_id = row[0]
        return {"id": user_id, "username": username, "email": email, "role": role}


def authenticate_user(username_or_email: str, password: str) -> Optional[Dict]:
    engine = get_engine()
    with engine.connect() as conn:
        row = conn.execute(text("SELECT id, username, email, hashed_password, role FROM users WHERE username=:u OR email=:u"),
                           {"u": username_or_email}).fetchone()
        if not row:
            return None  # user not found
        user = {"id": row[0], "username": row[1], "email": row[2], "hashed_password": row[3], "role": row[4]}
        if not verify_password(password, user["hashed_password"]):
            raise ValueError("wrong_password")
        return user


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded = jwt.encode(to_encode, settings.SECRET_KEY, algorithm="HS256")
    return encoded


def decode_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        return payload
    except JWTError as e:
        logger.warning("Token decode failed: %s", e)
        raise


def _fetch_user_by_id(user_id: int) -> Optional[Dict]:
    engine = get_engine()
    with engine.connect() as conn:
        row = conn.execute(text("SELECT id, username, email, role FROM users WHERE id=:id"), {"id": user_id}).fetchone()
        if not row:
            return None
        return {"id": row[0], "username": row[1], "email": row[2], "role": row[3]}


# ---- FastAPI dependencies ----
async def get_current_user(authorization: str = Header(None)):
    if authorization is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authorization header missing")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authorization format")
    try:
        payload = decode_token(token)
        user_id = int(payload.get("sub"))
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    user = _fetch_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


def require_role(allowed_roles: List[str]):
    """Dependency factory: require current user to have one of the given roles."""
    async def role_checker(current_user=Depends(get_current_user)):
        if current_user.get("role") not in allowed_roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return current_user
    return role_checker
