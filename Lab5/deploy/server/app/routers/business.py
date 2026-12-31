from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_admin
from app.schemas import ReminderCreate
from app.services import get_setting, log_action

router = APIRouter(tags=["Бізнес-логіка"])


@router.post("/reminders", status_code=201)
def create_reminder(data: ReminderCreate, user: dict = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    if any(d < 1 or d > 7 for d in data.weekdays):
        raise HTTPException(422, "Дні тижня мають бути від 1 до 7")
    rem = db.execute(text("""
        INSERT INTO reminder (user_id, title, remind_time) VALUES (:u, :t, :r)
        RETURNING reminder_id"""),
        {"u": str(user["user_id"]), "t": data.title, "r": data.remind_time}).first()
    for d in set(data.weekdays):
        db.execute(text("INSERT INTO reminder_day (reminder_id, weekday) VALUES (:r, :d)"),
                   {"r": rem[0], "d": d})
    log_action(db, user["user_id"], "reminder_created", data.title)
    db.commit()
    return {"reminder_id": rem[0]}


@router.get("/reminders")
def list_reminders(user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT r.reminder_id, r.title, r.remind_time, r.is_active,
               COALESCE(array_agg(rd.weekday ORDER BY rd.weekday)
                        FILTER (WHERE rd.weekday IS NOT NULL), '{}') AS weekdays
        FROM reminder r LEFT JOIN reminder_day rd ON rd.reminder_id = r.reminder_id
        WHERE r.user_id=:u GROUP BY r.reminder_id ORDER BY r.remind_time"""),
        {"u": str(user["user_id"])}).mappings().all()
    return [dict(r) for r in rows]


@router.post("/reminders/dispatch")
def dispatch_reminders(admin: dict = Depends(require_admin), db: Session = Depends(get_db)):
    """Розсилання нагадувань (доставку через FCM імітуємо записом у notification)."""
    window = max(1, int(get_setting(db, "reminder_window_minutes", 10)))
    due = db.execute(text("""
        SELECT DISTINCT r.reminder_id, r.title FROM reminder r
        JOIN reminder_day rd ON rd.reminder_id = r.reminder_id
        WHERE r.is_active
          AND (
              (rd.weekday = extract(isodow FROM localtimestamp)::int
               AND (current_date + r.remind_time)
                   BETWEEN localtimestamp - make_interval(mins => :m) AND localtimestamp)
              OR
              (rd.weekday = extract(isodow FROM localtimestamp - interval '1 day')::int
               AND (current_date - 1 + r.remind_time)
                   BETWEEN localtimestamp - make_interval(mins => :m) AND localtimestamp)
          )
          AND NOT EXISTS (
              SELECT 1 FROM notification n
              WHERE n.reminder_id = r.reminder_id
                AND (n.sent_at::date = current_date
                     OR n.sent_at >= now() - make_interval(mins => :m))
          )
    """), {"m": window}).mappings().all()
    for r in due:
        db.execute(text("INSERT INTO notification (reminder_id, status) VALUES (:r, 'sent')"),
                   {"r": r["reminder_id"]})
    log_action(db, admin["user_id"], "reminders_dispatched", f"sent={len(due)}")
    db.commit()
    return {"sent": len(due), "reminders": [r["title"] for r in due]}


@router.get("/analytics/insights")
def insights(user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    """Порівнює середню оцінку шкіри в дні з низькою та нормальною вологістю."""
    low = get_setting(db, "humidity_low_threshold", 35)
    rows = db.execute(text("""
        WITH daily_obs AS (
            SELECT observed_at::date AS day, avg(skin_rating) AS rating
            FROM observation
            WHERE user_id = :u
            GROUP BY observed_at::date
        ),
        daily_hum AS (
            SELECT a.day, avg(a.avg_humidity_pct) AS humidity
            FROM daily_aggregate a
            JOIN device d ON d.device_id = a.device_id
            WHERE d.user_id = :u AND a.avg_humidity_pct IS NOT NULL
            GROUP BY a.day
        )
        SELECT o.day, o.rating, h.humidity
        FROM daily_obs o
        JOIN daily_hum h ON h.day = o.day
        ORDER BY o.day
    """), {"u": str(user["user_id"])}).mappings().all()

    dry = [float(r["rating"]) for r in rows if float(r["humidity"]) < low]
    normal = [float(r["rating"]) for r in rows if float(r["humidity"]) >= low]
    messages = []
    if not dry or not normal:
        messages.append("Недостатньо даних: потрібні спостереження в дні з низькою "
                        "та нормальною вологістю.")
    else:
        d, n = sum(dry) / len(dry), sum(normal) / len(normal)
        if d <= n - 0.5:
            messages.append(f"У дні з вологістю нижче {low:.0f}% оцінка шкіри нижча "
                            f"({d:.1f} проти {n:.1f}). Варто розглянути зволоження повітря.")
        else:
            messages.append("Помітного впливу низької вологості на оцінку шкіри не виявлено.")
    messages.append("Це не медична рекомендація.")
    return {"days_analyzed": len(rows), "dry_days": len(dry),
            "normal_days": len(normal), "messages": messages}
