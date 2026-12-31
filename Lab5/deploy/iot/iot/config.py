import json
import os
from dataclasses import dataclass, asdict

CONFIG_PATH = os.getenv("IOT_CONFIG", "config.json")
DEFAULT_SERVER_URL = os.getenv("IOT_SERVER_URL", "http://127.0.0.1:8000")


@dataclass
class Config:
    server_url: str = DEFAULT_SERVER_URL
    api_key: str = ""
    session_id: str = ""
    interval_sec: float = 5.0
    batch_size: int = 5
    max_buffer: int = 500
    power_mode: str = "normal"
    retry_max: int = 3
    retry_pause_sec: float = 2.0


DEFAULTS = Config()
VALID_POWER = ("normal", "eco")


def load(path: str = None) -> Config:
    path = path or CONFIG_PATH
    if not os.path.exists(path):
        return Config()
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    allowed = {k: v for k, v in data.items() if k in asdict(DEFAULTS)}
    return Config(**allowed)


def save(cfg: Config, path: str = None) -> None:
    target = path or CONFIG_PATH
    parent = os.path.dirname(target)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(target, "w", encoding="utf-8") as f:
        json.dump(asdict(cfg), f, ensure_ascii=False, indent=2)


def set_param(cfg: Config, key: str, value: str) -> Config:
    """Змінює параметр із перевіркою типу та меж."""
    if not hasattr(cfg, key):
        raise ValueError(f"Невідомий параметр: {key}")
    current = getattr(cfg, key)
    if isinstance(current, bool):
        raise ValueError("Непідтримуваний тип")
    if isinstance(current, int):
        value = int(value)
    elif isinstance(current, float):
        value = float(value)
    if key == "interval_sec" and not (0.1 <= value <= 3600):
        raise ValueError("interval_sec має бути від 0.1 до 3600")
    if key == "batch_size" and not (1 <= value <= 100):
        raise ValueError("batch_size має бути від 1 до 100")
    if key == "power_mode" and value not in VALID_POWER:
        raise ValueError("power_mode: normal або eco")
    setattr(cfg, key, value)
    return cfg


def reset(path: str = None) -> Config:
    """Відновлення параметрів за замовчуванням (зберігає ключ і сесію)."""
    old = load(path)
    cfg = Config(api_key=old.api_key, session_id=old.session_id)
    save(cfg, path)
    return cfg