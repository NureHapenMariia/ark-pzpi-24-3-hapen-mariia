from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db

router = APIRouter(tags=["Аналітика"])


@router.post("/aggregates/recalculate")
def recalculate(device_id: UUID, db: Session = Depends(get_db)):
    """Перераховує добові агрегати з таблиці вимірювань."""
    db.execute(text("""
        INSERT INTO daily_aggregate
          (device_id, day, avg_temperature_c, min_temperature_c, max_temperature_c,
           avg_humidity_pct, avg_illuminance_lux, samples_count)
        SELECT s.device_id, m.measured_at::date,
               round(avg(m.temperature_c),1), min(m.temperature_c), max(m.temperature_c),
               round(avg(m.humidity_pct),1), round(avg(m.illuminance_lux),1), count(*)
        FROM measurement m JOIN measurement_session s ON s.session_id = m.session_id
        WHERE s.device_id=:d
        GROUP BY s.device_id, m.measured_at::date
        ON CONFLICT (device_id, day) DO UPDATE SET
          avg_temperature_c=EXCLUDED.avg_temperature_c,
          min_temperature_c=EXCLUDED.min_temperature_c,
          max_temperature_c=EXCLUDED.max_temperature_c,
          avg_humidity_pct=EXCLUDED.avg_humidity_pct,
          avg_illuminance_lux=EXCLUDED.avg_illuminance_lux,
          samples_count=EXCLUDED.samples_count
    """), {"d": str(device_id)})
    db.commit()
    return {"status": "ok"}


@router.get("/aggregates")
def get_aggregates(device_id: UUID, date_from: Optional[date] = None,
                   date_to: Optional[date] = None, db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT day, avg_temperature_c, min_temperature_c, max_temperature_c,
               avg_humidity_pct, avg_illuminance_lux, samples_count
        FROM daily_aggregate
        WHERE device_id=:d
          AND (CAST(:f AS date) IS NULL OR day >= :f)
          AND (CAST(:t AS date) IS NULL OR day <= :t)
        ORDER BY day"""), {"d": str(device_id), "f": date_from, "t": date_to}).mappings().all()
    return [dict(r) for r in rows]