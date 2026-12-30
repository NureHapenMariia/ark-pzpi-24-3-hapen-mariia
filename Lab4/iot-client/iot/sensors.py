import random
from datetime import datetime, timezone


class SensorSimulator:
    """Імітація датчиків SHT31/BH1750: плавний дрейф значень."""

    def __init__(self, seed=None):
        self._rnd = random.Random(seed)
        self.temp, self.hum, self.lux = 22.0, 45.0, 300.0

    def read(self) -> dict:
        self.temp += self._rnd.uniform(-0.3, 0.3)
        self.hum += self._rnd.uniform(-1, 1)
        self.lux += self._rnd.uniform(-20, 20)
        return {
            "measured_at": datetime.now(timezone.utc).isoformat(),
            "temperature_c": round(self.temp, 1),
            "humidity_pct": round(min(max(self.hum, 0), 100), 1),
            "illuminance_lux": round(max(self.lux, 0), 1),
        }


def is_valid(m: dict) -> bool:
    """Локальна перевірка діапазонів перед буферизацією."""
    return (-40 <= m["temperature_c"] <= 85
            and 0 <= m["humidity_pct"] <= 100
            and 0 <= m["illuminance_lux"] <= 200000)