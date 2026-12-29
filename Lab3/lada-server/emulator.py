import random
import sys
import time
from datetime import datetime, timezone

import requests

API = "http://127.0.0.1:8000"

if len(sys.argv) < 3:
    print("Використання: python emulator.py <session_id> <api_key> [кількість_пакетів]")
    sys.exit(1)

session_id, api_key = sys.argv[1], sys.argv[2]
batches = int(sys.argv[3]) if len(sys.argv) > 3 else 5

temp, hum, lux = 22.0, 45.0, 300.0

for i in range(batches):
    items = []
    for _ in range(3):  
        temp += random.uniform(-0.3, 0.3)
        hum += random.uniform(-1, 1)
        lux += random.uniform(-20, 20)
        items.append({
            "measured_at": datetime.now(timezone.utc).isoformat(),
            "temperature_c": round(temp, 1),
            "humidity_pct": round(min(max(hum, 0), 100), 1),
            "illuminance_lux": round(max(lux, 0), 1),
        })
        time.sleep(0.01)  

    r = requests.post(
        f"{API}/measurements/batch",
        json={"session_id": session_id, "items": items},
        headers={"x-api-key": api_key},
        timeout=10,
    )
    print(f"Пакет {i + 1}/{batches}: {r.status_code} {r.json()}")
    time.sleep(1)