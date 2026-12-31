from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.routers import (users, devices, sessions, measurements, analytics,
                         care, auth, business, admin)

app = FastAPI(title="Lada API", version="2.0",
              description="Серверна частина системи моніторингу умов догляду за шкірою")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (users, devices, sessions, measurements, analytics, care, auth, business, admin):
    app.include_router(r.router)


@app.get("/health", tags=["Система"])
def health(db: Session = Depends(get_db)):
    """Перевірка стану API та підключення до бази даних."""
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
