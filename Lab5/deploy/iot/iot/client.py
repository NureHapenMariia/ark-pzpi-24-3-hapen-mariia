import time

from iot import config as cfgmod
from iot.buffer import Buffer
from iot.network import NetworkError, send_batch
from iot.sensors import SensorSimulator, is_valid


class IoTClient:
    def __init__(self, cfg, sensor=None, buffer=None, sender=send_batch):
        self.cfg = cfg
        self.sensor = sensor if sensor is not None else SensorSimulator()
        self.buffer = buffer if buffer is not None else Buffer(limit=cfg.max_buffer)
        self.sender = sender
        self.stats = {"read": 0, "invalid": 0, "sent": 0, "failed_sends": 0}

    def tick(self) -> None:
        """Один цикл: зчитати, перевірити, буферизувати, за потреби відправити."""
        m = self.sensor.read()
        self.stats["read"] += 1
        if is_valid(m):
            self.buffer.add(m)
        else:
            self.stats["invalid"] += 1
        if len(self.buffer) >= self.cfg.batch_size:
            self.flush()

    def flush(self) -> bool:
        """Відправляє пакет; при невдачі дані лишаються в буфері."""
        batch = self.buffer.peek(self.cfg.batch_size)
        if not batch:
            return True
        try:
            result = self.sender(self.cfg, batch)
        except NetworkError as e:
            self.stats["failed_sends"] += 1
            print(f"[!] {e}; у буфері {len(self.buffer)}")
            return False
        self.buffer.remove(len(batch))
        self.stats["sent"] += len(batch)
        print(f"[ok] відправлено {len(batch)}: {result}")
        return True

    def pause(self) -> float:
        """Режим eco подвоює період зчитування (економія енергії)."""
        return self.cfg.interval_sec * (2 if self.cfg.power_mode == "eco" else 1)

    def run(self, cycles=None):
        i = 0
        while cycles is None or i < cycles:
            self.tick()
            i += 1
            time.sleep(self.pause())
        self.flush()