from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import SessionCreate

router = APIRouter(tags=["Сесії вимірювань"])


@router.post("/sessions", status_code=201)
def start_session(data: SessionCreate, db: Session = Depends(get_db)):
    if not db.execute(text("SELECT 1 FROM device WHERE device_id=:d"), {"d": str(data.device_id)}).first():
        raise HTTPException(404, "Пристрій не знайдено")
    row = db.execute(text("""
        INSERT INTO measurement_session (device_id) VALUES (:d)
        RETURNING session_id, started_at, status
    """), {"d": str(data.device_id)}).mappings().first()
    db.commit()
    return dict(row)


@router.patch("/sessions/{session_id}/close")
def close_session(session_id: UUID, db: Session = Depends(get_db)):
    row = db.execute(text("""
        UPDATE measurement_session SET status='closed', ended_at=now()
        WHERE session_id=:s AND status='active'
        RETURNING session_id, status, ended_at"""), {"s": str(session_id)}).mappings().first()
    db.commit()
    if not row:
        raise HTTPException(404, "Активну сесію не знайдено")
    return dict(row)