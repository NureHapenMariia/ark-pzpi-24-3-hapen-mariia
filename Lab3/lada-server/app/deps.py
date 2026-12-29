from uuid import UUID

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import decode_token

bearer = HTTPBearer()


def get_current_user(cred: HTTPAuthorizationCredentials = Depends(bearer),
                     db: Session = Depends(get_db)) -> dict:
    try:
        payload = decode_token(cred.credentials)
        user_id = str(UUID(payload["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        raise HTTPException(401, "Недійсний або прострочений токен")
    row = db.execute(text("""
        SELECT user_id, email, role, is_active FROM users WHERE user_id=:u
    """), {"u": user_id}).mappings().first()
    if not row or not row["is_active"]:
        raise HTTPException(401, "Користувача не знайдено або заблоковано")
    return dict(row)


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(403, "Потрібні права адміністратора")
    return user
