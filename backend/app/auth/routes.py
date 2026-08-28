"""
Auth routes: register, login, user info, admin-only user listing.
"""
from fastapi import APIRouter, HTTPException, Depends
from app.auth.utils import create_user, authenticate_user, create_access_token, get_current_user, require_role
from app.auth.schemas import Token, UserCreate, UserOut, LoginRequest

router = APIRouter()


@router.post("/register", response_model=UserOut)
def register(user: UserCreate):
    created = create_user(user.username, user.email, user.password, user.role)
    if not created:
        raise HTTPException(status_code=400, detail="User already exists")
    return UserOut(id=created["id"], username=created["username"], email=created["email"], role=created["role"])


@router.post("/login", response_model=Token)
def login(form_data: LoginRequest):
    try:
        user = authenticate_user(form_data.username, form_data.password)
        if not user:
            raise HTTPException(status_code=401, detail="No account found with that username")
    except ValueError:
        raise HTTPException(status_code=401, detail="Incorrect password")
    token = create_access_token({"sub": str(user["id"]), "role": user.get("role", "user")})
    return Token(access_token=token, token_type="bearer")


@router.get("/me", response_model=UserOut)
def me(current_user=Depends(get_current_user)):
    return UserOut(id=current_user["id"], username=current_user["username"], email=current_user["email"], role=current_user["role"])


@router.get("/users")
def list_users(current_user=Depends(require_role(["admin"]))):
    """Admin-only: list all registered users."""
    from app.db.connection import get_engine
    from sqlalchemy import text
    engine = get_engine()
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT id, username, email, role, created_at FROM users ORDER BY created_at DESC")).fetchall()
    return [{"id": r[0], "username": r[1], "email": r[2], "role": r[3], "created_at": str(r[4])} for r in rows]
