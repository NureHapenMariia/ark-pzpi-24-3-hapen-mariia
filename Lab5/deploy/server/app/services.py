from sqlalchemy import text
from sqlalchemy.orm import Session


def log_action(db: Session, user_id, action: str, details: str = None):
    """Запис події в журнал активності."""
    db.execute(text("INSERT INTO activity_log (user_id, action, details) VALUES (:u, :a, :d)"),
               {"u": str(user_id) if user_id else None, "a": action, "d": details})


def get_setting(db: Session, key: str, default: float) -> float:
    """Читає числовий системний параметр, інакше повертає значення за замовчуванням."""
    row = db.execute(text("SELECT value FROM system_setting WHERE key=:k"), {"k": key}).first()
    try:
        return float(row[0]) if row else default
    except ValueError:
        return default