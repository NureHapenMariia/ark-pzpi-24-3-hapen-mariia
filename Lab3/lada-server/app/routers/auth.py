from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import LoginIn
from app.security import create_token, hash_secret
from app.services import log_action

router = APIRouter(tags=["Автентифікація"])


@router.post("/auth/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    email = data.email.strip().lower()
    row = db.execute(text("""
        SELECT user_id, role, is_active FROM users
        WHERE email=:e AND password_hash=:p"""),
        {"e": email, "p": hash_secret(data.password)}).mappings().first()
    if not row:
        log_action(db, None, "login_failed", email)
        db.commit()
        raise HTTPException(401, "Невірний email або пароль")
    if not row["is_active"]:
        log_action(db, row["user_id"], "login_blocked", email)
        db.commit()
        raise HTTPException(403, "Обліковий запис заблоковано")
    log_action(db, row["user_id"], "login")
    db.commit()
    return {"access_token": create_token(str(row["user_id"]), row["role"]),
            "token_type": "bearer", "role": row["role"]}
