import time

import requests


class NetworkError(Exception):
    pass


def send_batch(cfg, items: list, post=requests.post) -> dict:
    """Надсилає пакет на /measurements/batch з повтором і наростаючою паузою."""
    url = f"{cfg.server_url.rstrip('/')}/measurements/batch"
    body = {"session_id": cfg.session_id, "items": items}
    headers = {"x-api-key": cfg.api_key}
    last = None
    for attempt in range(1, cfg.retry_max + 1):
        try:
            r = post(url, json=body, headers=headers, timeout=10)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (401, 413, 422):    
                raise NetworkError(f"Сервер відхилив пакет: {r.status_code} {r.text}")
            last = f"HTTP {r.status_code}"
        except requests.RequestException as e:
            last = str(e)
        time.sleep(cfg.retry_pause_sec * attempt)
    raise NetworkError(f"Сервер недоступний: {last}")