import math
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_admin
from app.schemas import ActiveUpdate, RoleUpdate, SettingUpdate
from app.services import get_setting, log_action

router = APIRouter(prefix="/admin", tags=["Адміністрування"])

SETTING_BOUNDS = {
    "max_batch_size": (1, 10000),
    "reminder_window_minutes": (1, 1440),
    "humidity_low_threshold": (0, 100),
    "temp_min": (-40, 85),
    "temp_max": (-40, 85),
}


@router.get("/users")
def list_users(admin: dict = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT u.user_id, u.email, u.display_name, u.role, u.is_active, u.created_at,
               (SELECT count(*) FROM device d WHERE d.user_id = u.user_id) AS devices
        FROM users u ORDER BY u.created_at""")).mappings().all()
    return [dict(r) for r in rows]


@router.patch("/users/{user_id}/role")
def set_role(user_id: UUID, data: RoleUpdate, admin: dict = Depends(require_admin),
             db: Session = Depends(get_db)):
    if str(user_id) == str(admin["user_id"]):
        raise HTTPException(400, "Не можна змінити власну роль")
    res = db.execute(text("UPDATE users SET role=:r WHERE user_id=:u"),
                     {"r": data.role, "u": str(user_id)})
    if res.rowcount == 0:
        raise HTTPException(404, "Користувача не знайдено")
    log_action(db, admin["user_id"], "role_changed", f"user={user_id} role={data.role}")
    db.commit()
    return {"user_id": user_id, "role": data.role}


@router.patch("/users/{user_id}/active")
def set_active(user_id: UUID, data: ActiveUpdate, admin: dict = Depends(require_admin),
               db: Session = Depends(get_db)):
    if str(user_id) == str(admin["user_id"]):
        raise HTTPException(400, "Не можна заблокувати власний обліковий запис")
    res = db.execute(text("UPDATE users SET is_active=:a WHERE user_id=:u"),
                     {"a": data.is_active, "u": str(user_id)})
    if res.rowcount == 0:
        raise HTTPException(404, "Користувача не знайдено")
    log_action(db, admin["user_id"], "user_unblocked" if data.is_active else "user_blocked",
               f"user={user_id}")
    db.commit()
    return {"user_id": user_id, "is_active": data.is_active}


@router.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: UUID, admin: dict = Depends(require_admin),
                db: Session = Depends(get_db)):
    if str(user_id) == str(admin["user_id"]):
        raise HTTPException(400, "Не можна видалити власний обліковий запис")
    res = db.execute(text("DELETE FROM users WHERE user_id=:u"), {"u": str(user_id)})
    if res.rowcount == 0:
        db.rollback()
        raise HTTPException(404, "Користувача не знайдено")
    log_action(db, admin["user_id"], "user_deleted", f"user={user_id}")
    db.commit()


@router.get("/settings")
def list_settings(admin: dict = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.execute(text(
        "SELECT key, value, description, updated_at FROM system_setting ORDER BY key")
    ).mappings().all()
    return [dict(r) for r in rows]


@router.put("/settings/{key}")
def update_setting(key: str, data: SettingUpdate, admin: dict = Depends(require_admin),
                   db: Session = Depends(get_db)):
    try:
        numeric_value = float(data.value)
    except ValueError:
        raise HTTPException(422, "Значення параметра має бути числом")
    if not math.isfinite(numeric_value):
        raise HTTPException(422, "Значення параметра має бути скінченним числом")
    if key in SETTING_BOUNDS:
        lo, hi = SETTING_BOUNDS[key]
        if not (lo <= numeric_value <= hi):
            raise HTTPException(422, f"Значення {key} має бути в діапазоні [{lo}, {hi}]")
    if key == "temp_min" and numeric_value >= get_setting(db, "temp_max", 85):
        raise HTTPException(422, "temp_min має бути меншим за temp_max")
    if key == "temp_max" and numeric_value <= get_setting(db, "temp_min", -40):
        raise HTTPException(422, "temp_max має бути більшим за temp_min")
    res = db.execute(text("""
        UPDATE system_setting SET value=:v, updated_at=now(), updated_by=:a WHERE key=:k
    """), {"v": data.value, "a": str(admin["user_id"]), "k": key})
    if res.rowcount == 0:
        raise HTTPException(404, "Параметр не знайдено")
    log_action(db, admin["user_id"], "setting_changed", f"{key}={data.value}")
    db.commit()
    return {"key": key, "value": data.value}


@router.get("/logs")
def get_logs(limit: int = Query(50, ge=1, le=500), action: Optional[str] = None,
             admin: dict = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT l.log_id, l.created_at, u.email, l.action, l.details
        FROM activity_log l LEFT JOIN users u ON u.user_id = l.user_id
        WHERE (CAST(:a AS text) IS NULL OR l.action = :a)
        ORDER BY l.created_at DESC LIMIT :n"""), {"a": action, "n": limit}).mappings().all()
    return [dict(r) for r in rows]


@router.get("/stats")
def stats(admin: dict = Depends(require_admin), db: Session = Depends(get_db)):
    """Моніторинг активності системи."""
    row = db.execute(text("""
        SELECT (SELECT count(*) FROM users) AS users,
               (SELECT count(*) FROM users WHERE is_active) AS active_users,
               (SELECT count(*) FROM device) AS devices,
               (SELECT count(*) FROM measurement_session WHERE status='active') AS active_sessions,
               (SELECT count(*) FROM measurement) AS measurements,
               (SELECT count(*) FROM activity_log WHERE created_at > now() - interval '24 hours')
                    AS events_24h,
               (SELECT max(last_seen_at) FROM device) AS last_device_activity
    """)).mappings().first()
    return dict(row)
