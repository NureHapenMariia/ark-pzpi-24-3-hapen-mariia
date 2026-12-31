import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import DeviceCreate
from app.security import hash_secret

router = APIRouter(tags=["Пристрої"])


@router.post("/devices", status_code=201)
def create_device(data: DeviceCreate, db: Session = Depends(get_db)):
    if not db.execute(text("SELECT 1 FROM users WHERE user_id=:u"), {"u": str(data.user_id)}).first():
        raise HTTPException(404, "Користувача не знайдено")
    if db.execute(text("SELECT 1 FROM device WHERE hw_id=:h"), {"h": data.hw_id}).first():
        raise HTTPException(409, "Пристрій із таким hw_id уже існує")
    api_key = secrets.token_urlsafe(24)
    row = db.execute(text("""
        INSERT INTO device (user_id, name, hw_id, kind, api_key_hash)
        VALUES (:u, :n, :h, :k, :a) RETURNING device_id
    """), {"u": str(data.user_id), "n": data.name, "h": data.hw_id,
           "k": data.kind, "a": hash_secret(api_key)}).first()
    db.commit()
    return {"device_id": row[0], "api_key": api_key}


@router.get("/devices")
def list_devices(user_id: UUID, db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT device_id, name, hw_id, kind, registered_at, last_seen_at
        FROM device WHERE user_id=:u"""), {"u": str(user_id)}).mappings().all()
    return [dict(r) for r in rows]