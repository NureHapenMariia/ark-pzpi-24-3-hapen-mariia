from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import CareEntryCreate, ObservationCreate

router = APIRouter(tags=["Журнал догляду"])


@router.get("/products")
def list_products(db: Session = Depends(get_db)):
    rows = db.execute(text(
        "SELECT product_id, name, category FROM care_product WHERE user_id IS NULL ORDER BY name"
    )).mappings().all()
    return [dict(r) for r in rows]


@router.post("/care-entries", status_code=201)
def create_care_entry(data: CareEntryCreate, db: Session = Depends(get_db)):
    if not db.execute(text("SELECT 1 FROM users WHERE user_id=:u"), {"u": str(data.user_id)}).first():
        raise HTTPException(404, "Користувача не знайдено")
    unique_ids = list(dict.fromkeys(str(pid) for pid in data.product_ids))
    if unique_ids:
        found = db.execute(
            text("SELECT product_id::text FROM care_product WHERE product_id = ANY(CAST(:ids AS uuid[]))"),
            {"ids": unique_ids},
        ).scalars().all()
        if len(found) != len(unique_ids):
            raise HTTPException(404, "Один або кілька засобів догляду не знайдено")
    entry = db.execute(text("""
        INSERT INTO care_entry (user_id, performed_at, note) VALUES (:u, :p, :n) RETURNING entry_id
    """), {"u": str(data.user_id), "p": data.performed_at, "n": data.note}).first()
    for pid in unique_ids:
        db.execute(text("INSERT INTO care_entry_product (entry_id, product_id) VALUES (:e, :p)"),
                   {"e": entry[0], "p": pid})
    db.commit()
    return {"entry_id": entry[0]}


@router.get("/care-entries")
def list_care_entries(user_id: UUID, db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT e.entry_id, e.performed_at, e.note,
               COALESCE(array_agg(p.name) FILTER (WHERE p.name IS NOT NULL), '{}') AS products
        FROM care_entry e
        LEFT JOIN care_entry_product ep ON ep.entry_id = e.entry_id
        LEFT JOIN care_product p ON p.product_id = ep.product_id
        WHERE e.user_id=:u GROUP BY e.entry_id ORDER BY e.performed_at DESC
    """), {"u": str(user_id)}).mappings().all()
    return [dict(r) for r in rows]


@router.post("/observations", status_code=201)
def create_observation(data: ObservationCreate, db: Session = Depends(get_db)):
    if not db.execute(text("SELECT 1 FROM users WHERE user_id=:u"), {"u": str(data.user_id)}).first():
        raise HTTPException(404, "Користувача не знайдено")
    row = db.execute(text("""
        INSERT INTO observation (user_id, observed_at, skin_rating, note)
        VALUES (:u, :o, :r, :n) RETURNING observation_id
    """), {"u": str(data.user_id), "o": data.observed_at,
           "r": data.skin_rating, "n": data.note}).first()
    db.commit()
    return {"observation_id": row[0]}


@router.get("/observations")
def list_observations(user_id: UUID, db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT observation_id, observed_at, skin_rating, note
        FROM observation WHERE user_id=:u ORDER BY observed_at DESC
    """), {"u": str(user_id)}).mappings().all()
    return [dict(r) for r in rows]