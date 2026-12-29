# Lada API — Серверна частина (Lab 3)

REST API на базі **FastAPI** та **PostgreSQL** із бізнес-логікою (прийом вимірювань за системними правилами, нагадування, аналітичні підказки) та функціями адміністрування (користувачі, ролі, блокування, параметри системи, журнал активності, статистика).

## Швидкий старт

1. **Активуйте віртуальне середовище та встановіть залежності:**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. **Налаштуйте змінні середовища:**
   ```powershell
   Copy-Item .env.example .env
   ```
   Вкажіть актуальні `DATABASE_URL` і `SECRET_KEY` у файлі `.env`.

3. **Підготуйте базу даних:**
   - Для нової БД:
     ```powershell
     psql "$env:DATABASE_URL" -f sql/schema.sql
     ```
   - Для оновлення існуючої БД з Lab 2:
     ```powershell
     psql "$env:DATABASE_URL" -f sql/migrate_lab3.sql
     ```

4. **Призначте адміністратора (опційно):**
   ```sql
   UPDATE users SET role = 'admin' WHERE email = 'your-email@example.com';
   ```

5. **Запустіть сервер:**
   ```powershell
   uvicorn app.main:app --reload
   ```
   Інтерактивна документація (Swagger UI): `http://127.0.0.1:8000/docs`

6. **Запуск емулятора IoT-пристрою:**
   ```powershell
   python emulator.py <session_id> <api_key> [кількість_пакетів]
   ```

7. **Запуск тестів:**
   ```powershell
   pytest -v
   ```
