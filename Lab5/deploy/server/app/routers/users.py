from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import UserCreate
from app.security import hash_secret
from app.services import log_action

router = APIRouter(tags=["Користувачі"])


@router.post("/users", status_code=201)
def create_user(data: UserCreate, db: Session = Depends(get_db)):
    email = data.email.strip().lower()
    exists = db.execute(text("SELECT 1 FROM users WHERE email=:e"), {"e": email}).first()
    if exists:
        raise HTTPException(409, "Користувач із таким email уже існує")
    row = db.execute(text("""
        INSERT INTO users (email, password_hash, display_name, consent_data_at, consent_photo)
        VALUES (:e, :p, :n, now(), :c) RETURNING user_id
    """), {"e": email, "p": hash_secret(data.password),
           "n": data.display_name, "c": data.consent_photo}).first()
    log_action(db, row[0], "user_registered", email)
    db.commit()
    return {"user_id": row[0]}


@router.get("/users/{user_id}")
def get_user(user_id: UUID, db: Session = Depends(get_db)):
    row = db.execute(text("""
        SELECT user_id, email, display_name, role, is_active, consent_photo, created_at
        FROM users WHERE user_id=:u"""), {"u": str(user_id)}).mappings().first()
    if not row:
        raise HTTPException(404, "Користувача не знайдено")
    return dict(row)


@router.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: UUID, db: Session = Depends(get_db)):
    """Видалення даних на вимогу користувача (каскадно)."""
    res = db.execute(text("DELETE FROM users WHERE user_id=:u"), {"u": str(user_id)})
    db.commit()
    if res.rowcount == 0:
        raise HTTPException(404, "Користувача не знайдено")
