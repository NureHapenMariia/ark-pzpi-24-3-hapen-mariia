from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database import SessionLocal
from app.main import app
from app.security import ALGORITHM, SECRET_KEY, create_token

client = TestClient(app)


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def test_env():
    """Створює тимчасових користувача та адміністратора і прибирає після тесту."""
    suffix = uuid4().hex[:8]
    user_email = f"test_user_{suffix}@lada.test"
    admin_email = f"test_admin_{suffix}@lada.test"
    password = "test-password-123"
    created_user_ids: list[str] = []

    with SessionLocal() as db:
        orig_settings = {
            row[0]: row[1]
            for row in db.execute(text("SELECT key, value FROM system_setting")).fetchall()
        }
        max_log_id = db.execute(text("SELECT COALESCE(max(log_id), 0) FROM activity_log")).scalar()

    r_user = client.post("/users", json={
        "email": f"  {user_email.upper()}  ",
        "password": password,
        "display_name": "Test User",
        "consent_photo": False,
    })
    assert r_user.status_code == 201, r_user.text
    user_id = r_user.json()["user_id"]
    created_user_ids.append(user_id)

    r_admin = client.post("/users", json={
        "email": admin_email,
        "password": password,
        "display_name": "Test Admin",
        "consent_photo": False,
    })
    assert r_admin.status_code == 201, r_admin.text
    admin_id = r_admin.json()["user_id"]
    created_user_ids.append(admin_id)

    with SessionLocal() as db:
        db.execute(text("UPDATE users SET role='admin' WHERE user_id=:u"), {"u": admin_id})
        db.commit()

    user_token = client.post("/auth/login", json={"email": user_email, "password": password}).json()["access_token"]
    admin_token = client.post("/auth/login", json={"email": admin_email, "password": password}).json()["access_token"]

    try:
        yield {
            "suffix": suffix,
            "password": password,
            "user_id": user_id,
            "user_email": user_email,
            "user_token": user_token,
            "admin_id": admin_id,
            "admin_email": admin_email,
            "admin_token": admin_token,
            "created_user_ids": created_user_ids,
        }
    finally:
        with SessionLocal() as db:
            for k, v in orig_settings.items():
                db.execute(text("UPDATE system_setting SET value=:v WHERE key=:k"), {"k": k, "v": v})
            for uid in created_user_ids:
                db.execute(text("DELETE FROM users WHERE user_id=:u"), {"u": uid})
            db.execute(text("DELETE FROM activity_log WHERE log_id > :m"), {"m": max_log_id})
            db.commit()


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_auth_and_users(test_env):
    # Дублікат email (незалежно від регістру)
    r_dup = client.post("/users", json={
        "email": test_env["user_email"].upper(),
        "password": "password123",
        "display_name": "Dup",
    })
    assert r_dup.status_code == 409

    # Профіль містить is_active
    r_get = client.get(f"/users/{test_env['user_id']}")
    assert r_get.status_code == 200
    assert r_get.json()["is_active"] is True
    assert r_get.json()["email"] == test_env["user_email"]

    # Невірний пароль -> 401
    r_bad = client.post("/auth/login", json={
        "email": test_env["user_email"],
        "password": "wrong-password",
    })
    assert r_bad.status_code == 401

    # Некоректний JWT або JWT без валідного sub -> 401
    assert client.get("/reminders", headers=_auth_header("not-a-jwt")).status_code == 401
    bad_sub = jwt.encode(
        {"sub": "not-a-uuid", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    assert client.get("/reminders", headers=_auth_header(bad_sub)).status_code == 401


def test_devices_sessions_and_measurements_rules(test_env):
    hw_id = f"TEST-{test_env['suffix']}"
    r_dev = client.post("/devices", json={
        "user_id": test_env["user_id"],
        "name": "Test Sensor",
        "hw_id": hw_id,
        "kind": "emulator",
    })
    assert r_dev.status_code == 201
    device_id = r_dev.json()["device_id"]
    api_key = r_dev.json()["api_key"]

    # Дублікат hw_id -> 409
    assert client.post("/devices", json={
        "user_id": test_env["user_id"],
        "name": "Dup Sensor",
        "hw_id": hw_id,
        "kind": "emulator",
    }).status_code == 409

    # Список пристроїв
    devs = client.get("/devices", params={"user_id": test_env["user_id"]}).json()
    assert len(devs) == 1

    # Старт сесії
    r_sess = client.post("/sessions", json={"device_id": device_id})
    assert r_sess.status_code == 201
    session_id = r_sess.json()["session_id"]

    # Невірний API-ключ -> 401
    t0 = datetime.now(timezone.utc).replace(microsecond=0)
    valid_item = {
        "measured_at": t0.isoformat(),
        "temperature_c": 22.5,
        "humidity_pct": 45.0,
        "illuminance_lux": 300.0,
    }
    assert client.post(
        "/measurements/batch",
        json={"session_id": session_id, "items": [valid_item]},
        headers={"x-api-key": "wrong-key"},
    ).status_code == 401

    # Збереження, дублікат, відхилення поза межами та екстремальний lux
    items = [
        valid_item,
        valid_item,  # дублікат у тому ж пакеті
        {"measured_at": (t0 + timedelta(seconds=1)).isoformat(),
         "temperature_c": 99.0, "humidity_pct": 45.0, "illuminance_lux": 100.0},
        {"measured_at": (t0 + timedelta(seconds=2)).isoformat(),
         "temperature_c": 22.0, "humidity_pct": 120.0, "illuminance_lux": 100.0},
        {"measured_at": (t0 + timedelta(seconds=3)).isoformat(),
         "temperature_c": 22.0, "humidity_pct": 50.0, "illuminance_lux": 50_000_000.0},
    ]
    r_batch = client.post(
        "/measurements/batch",
        json={"session_id": session_id, "items": items},
        headers={"x-api-key": api_key},
    )
    assert r_batch.status_code == 200
    assert r_batch.json() == {"saved": 1, "duplicates": 1, "rejected": 3}

    # Зміна max_batch_size через адмінку застосовується одразу
    r_set = client.put(
        "/admin/settings/max_batch_size",
        json={"value": "2"},
        headers=_auth_header(test_env["admin_token"]),
    )
    assert r_set.status_code == 200
    assert client.post(
        "/measurements/batch",
        json={"session_id": session_id, "items": [valid_item] * 3},
        headers={"x-api-key": api_key},
    ).status_code == 413

    # limit валідація -> 422
    assert client.get("/measurements", params={"session_id": session_id, "limit": -5}).status_code == 422
    assert len(client.get("/measurements", params={"session_id": session_id}).json()) == 1

    # Закриття сесії -> повторне закриття 404, новий пакет 401
    assert client.patch(f"/sessions/{session_id}/close").status_code == 200
    assert client.patch(f"/sessions/{session_id}/close").status_code == 404
    assert client.post(
        "/measurements/batch",
        json={"session_id": session_id, "items": [valid_item]},
        headers={"x-api-key": api_key},
    ).status_code == 401

    # Перерахунок агрегатів
    assert client.post("/aggregates/recalculate", params={"device_id": device_id}).status_code == 200
    aggs = client.get("/aggregates", params={"device_id": device_id}).json()
    assert len(aggs) == 1
    assert aggs[0]["samples_count"] == 1


def test_care_entries_validation(test_env):
    products = client.get("/products").json()
    assert isinstance(products, list)

    # Неіснуючий product_id -> 404 (а не 500)
    r_missing = client.post("/care-entries", json={
        "user_id": test_env["user_id"],
        "performed_at": datetime.now(timezone.utc).isoformat(),
        "note": "bad product",
        "product_ids": [str(uuid4())],
    })
    assert r_missing.status_code == 404

    # Дублікати product_ids дедуплікуються
    pids = [products[0]["product_id"], products[0]["product_id"]] if products else []
    r_ok = client.post("/care-entries", json={
        "user_id": test_env["user_id"],
        "performed_at": datetime.now(timezone.utc).isoformat(),
        "note": "Morning routine",
        "product_ids": pids,
    })
    assert r_ok.status_code == 201
    entries = client.get("/care-entries", params={"user_id": test_env["user_id"]}).json()
    assert len(entries) == 1
    if products:
        assert entries[0]["products"] == [products[0]["name"]]


def test_reminders_and_dispatch(test_env):
    # Некоректний день тижня -> 422
    assert client.post(
        "/reminders",
        json={"title": "Bad", "remind_time": "10:00:00", "weekdays": [0, 8]},
        headers=_auth_header(test_env["user_token"]),
    ).status_code == 422

    # Створення нагадування, яке точно потрапляє у поточне вікно (включно з опівніччю)
    with SessionLocal() as db:
        now_local = db.execute(text("SELECT localtimestamp")).scalar()
    target = now_local - timedelta(minutes=1)
    r_create = client.post(
        "/reminders",
        json={
            "title": f"TestRemind_{test_env['suffix']}",
            "remind_time": target.strftime("%H:%M:%S"),
            "weekdays": [target.isoweekday()],
        },
        headers=_auth_header(test_env["user_token"]),
    )
    assert r_create.status_code == 201

    rems = client.get("/reminders", headers=_auth_header(test_env["user_token"])).json()
    assert len(rems) == 1

    # Звичайний користувач не може запускати розсилку
    assert client.post("/reminders/dispatch", headers=_auth_header(test_env["user_token"])).status_code == 403

    # Перша розсилка надсилає нагадування
    d1 = client.post("/reminders/dispatch", headers=_auth_header(test_env["admin_token"]))
    assert d1.status_code == 200
    assert f"TestRemind_{test_env['suffix']}" in d1.json()["reminders"]

    # Повторна розсилка не дублює сповіщення
    d2 = client.post("/reminders/dispatch", headers=_auth_header(test_env["admin_token"]))
    assert d2.status_code == 200
    assert f"TestRemind_{test_env['suffix']}" not in d2.json()["reminders"]


def test_insights_with_multiple_devices(test_env):
    # Без даних -> недостатньо даних
    r_empty = client.get("/analytics/insights", headers=_auth_header(test_env["user_token"]))
    assert r_empty.status_code == 200
    assert r_empty.json()["days_analyzed"] == 0

    # Два пристрої одного користувача НЕ мають подвоювати кількість проаналізованих днів
    dev1 = client.post("/devices", json={
        "user_id": test_env["user_id"], "name": "D1",
        "hw_id": f"INS1-{test_env['suffix']}", "kind": "emulator",
    }).json()["device_id"]
    dev2 = client.post("/devices", json={
        "user_id": test_env["user_id"], "name": "D2",
        "hw_id": f"INS2-{test_env['suffix']}", "kind": "emulator",
    }).json()["device_id"]

    with SessionLocal() as db:
        # День 1: низька вологість (25%, 27%), низька оцінка шкіри (2)
        for dev in (dev1, dev2):
            db.execute(text("""
                INSERT INTO daily_aggregate (device_id, day, avg_humidity_pct, samples_count)
                VALUES (:d, '2026-12-01', :h, 5)
            """), {"d": dev, "h": 25.0 if dev == dev1 else 27.0})
        db.execute(text("""
            INSERT INTO observation (user_id, observed_at, skin_rating)
            VALUES (:u, '2026-12-01T12:00:00Z', 2)
        """), {"u": test_env["user_id"]})

        # День 2: нормальна вологість (50%, 52%), висока оцінка шкіри (5)
        for dev in (dev1, dev2):
            db.execute(text("""
                INSERT INTO daily_aggregate (device_id, day, avg_humidity_pct, samples_count)
                VALUES (:d, '2026-12-02', :h, 5)
            """), {"d": dev, "h": 50.0 if dev == dev1 else 52.0})
        db.execute(text("""
            INSERT INTO observation (user_id, observed_at, skin_rating)
            VALUES (:u, '2026-12-02T12:00:00Z', 5)
        """), {"u": test_env["user_id"]})
        db.commit()

    r_ins = client.get("/analytics/insights", headers=_auth_header(test_env["user_token"]))
    assert r_ins.status_code == 200
    body = r_ins.json()
    assert body["days_analyzed"] == 2
    assert body["dry_days"] == 1
    assert body["normal_days"] == 1
    assert any("оцінка шкіри нижча" in m for m in body["messages"])


def test_admin_endpoints(test_env):
    admin_h = _auth_header(test_env["admin_token"])
    user_h = _auth_header(test_env["user_token"])

    # Захист прав доступу
    assert client.get("/admin/users", headers=user_h).status_code == 403
    assert client.get("/admin/settings", headers=user_h).status_code == 403
    assert client.get("/admin/logs", headers=user_h).status_code == 403
    assert client.get("/admin/stats", headers=user_h).status_code == 403

    # Список користувачів
    users = client.get("/admin/users", headers=admin_h).json()
    assert any(u["user_id"] == test_env["user_id"] for u in users)

    # Самозміна ролі / самоблокування / самовидалення -> 400
    assert client.patch(f"/admin/users/{test_env['admin_id']}/role", json={"role": "user"}, headers=admin_h).status_code == 400
    assert client.patch(f"/admin/users/{test_env['admin_id']}/active", json={"is_active": False}, headers=admin_h).status_code == 400
    assert client.delete(f"/admin/users/{test_env['admin_id']}", headers=admin_h).status_code == 400

    # Зміна ролі користувача
    assert client.patch(f"/admin/users/{test_env['user_id']}/role", json={"role": "admin"}, headers=admin_h).status_code == 200
    assert client.patch(f"/admin/users/{test_env['user_id']}/role", json={"role": "user"}, headers=admin_h).status_code == 200

    # Блокування користувача -> існуючий токен 401, повторний логін 403
    assert client.patch(f"/admin/users/{test_env['user_id']}/active", json={"is_active": False}, headers=admin_h).status_code == 200
    assert client.get("/reminders", headers=user_h).status_code == 401
    assert client.post("/auth/login", json={"email": test_env["user_email"], "password": test_env["password"]}).status_code == 403
    assert client.patch(f"/admin/users/{test_env['user_id']}/active", json={"is_active": True}, headers=admin_h).status_code == 200

    # Налаштування: валідація значень
    assert client.get("/admin/settings", headers=admin_h).status_code == 200
    assert client.put("/admin/settings/max_batch_size", json={"value": "abc"}, headers=admin_h).status_code == 422
    assert client.put("/admin/settings/max_batch_size", json={"value": "nan"}, headers=admin_h).status_code == 422
    assert client.put("/admin/settings/max_batch_size", json={"value": "inf"}, headers=admin_h).status_code == 422
    assert client.put("/admin/settings/max_batch_size", json={"value": "-5"}, headers=admin_h).status_code == 422
    assert client.put("/admin/settings/temp_min", json={"value": "90"}, headers=admin_h).status_code == 422
    assert client.put("/admin/settings/unknown_key", json={"value": "10"}, headers=admin_h).status_code == 404

    # Логи: фільтрація та limit bounds
    assert client.get("/admin/logs", params={"limit": -1}, headers=admin_h).status_code == 422
    logs = client.get("/admin/logs", params={"action": "user_blocked", "limit": 10}, headers=admin_h).json()
    assert len(logs) >= 1

    # Статистика
    stats = client.get("/admin/stats", headers=admin_h).json()
    for field in ("users", "active_users", "devices", "active_sessions", "measurements", "events_24h"):
        assert field in stats
        assert isinstance(stats[field], int)

    # Видалення користувача -> 204, неіснуючий -> 404, лог збережено
    assert client.delete(f"/admin/users/{uuid4()}", headers=admin_h).status_code == 404
    assert client.delete(f"/admin/users/{test_env['user_id']}", headers=admin_h).status_code == 204
    del_logs = client.get("/admin/logs", params={"action": "user_deleted", "limit": 5}, headers=admin_h).json()
    assert any(test_env["user_id"] in (l["details"] or "") for l in del_logs)
