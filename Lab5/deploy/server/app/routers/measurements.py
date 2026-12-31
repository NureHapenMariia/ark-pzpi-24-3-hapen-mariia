from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import MeasurementBatch
from app.security import hash_secret
from app.services import get_setting, log_action

router = APIRouter(tags=["Вимірювання"])
MAX_LUX = 9_999_999.9


@router.post("/measurements/batch")
def post_measurements(batch: MeasurementBatch,
                      x_api_key: str = Header(...),
                      db: Session = Depends(get_db)):
    """Приймає пакет вимірювань від IoT-клієнта (або емулятора).
    Правила беруться з системних параметрів."""
    dev = db.execute(text("""
        SELECT d.device_id FROM measurement_session s
        JOIN device d ON d.device_id = s.device_id
        WHERE s.session_id=:s AND s.status='active' AND d.api_key_hash=:k
    """), {"s": str(batch.session_id), "k": hash_secret(x_api_key)}).first()
    if not dev:
        raise HTTPException(401, "Невірний API-ключ або сесія не активна")
    device_id = dev[0]

    max_batch = max(1, int(get_setting(db, "max_batch_size", 100)))
    if len(batch.items) > max_batch:
        raise HTTPException(413, f"Пакет завеликий: максимум {max_batch} вимірювань")
    t_min = get_setting(db, "temp_min", -40)
    t_max = get_setting(db, "temp_max", 85)

    saved, duplicates, rejected = 0, 0, 0
    for m in batch.items:
        if not (t_min <= m.temperature_c <= t_max and 0 <= m.humidity_pct <= 100
                and 0 <= m.illuminance_lux <= MAX_LUX):
            rejected += 1
            continue
        res = db.execute(text("""
            INSERT INTO measurement (session_id, measured_at, temperature_c, humidity_pct, illuminance_lux)
            VALUES (:s, :t, :temp, :hum, :lux)
            ON CONFLICT (session_id, measured_at) DO NOTHING
        """), {"s": str(batch.session_id), "t": m.measured_at,
               "temp": m.temperature_c, "hum": m.humidity_pct, "lux": m.illuminance_lux})
        if res.rowcount == 1:
            saved += 1
        else:
            duplicates += 1

    db.execute(text("UPDATE device SET last_seen_at=now() WHERE device_id=:d"), {"d": str(device_id)})
    log_action(db, None, "measurements_received",
               f"device={device_id} saved={saved} duplicates={duplicates} rejected={rejected}")
    db.commit()
    return {"saved": saved, "duplicates": duplicates, "rejected": rejected}


@router.get("/measurements")
def list_measurements(session_id: UUID, limit: int = Query(100, ge=1, le=1000),
                      db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT measured_at, temperature_c, humidity_pct, illuminance_lux
        FROM measurement WHERE session_id=:s ORDER BY measured_at DESC LIMIT :l
    """), {"s": str(session_id), "l": limit}).mappings().all()
    return [dict(r) for r in rows]
