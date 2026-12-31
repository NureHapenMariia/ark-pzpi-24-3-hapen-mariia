import json
import os


class Buffer:
    """Буфер вимірювань у файлі: дані не губляться при втраті зв'язку чи перезапуску."""

    def __init__(self, path=None, limit=500):
        self.path = path or os.getenv("IOT_BUFFER", "buffer.json")
        self.limit = limit
        self.items = []
        if os.path.exists(self.path) and os.path.getsize(self.path) > 0:
            try:
                with open(self.path, encoding="utf-8") as f:
                    self.items = json.load(f)
            except (json.JSONDecodeError, OSError):
                self.items = []

    def _flush(self):
        parent = os.path.dirname(self.path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.items, f)

    def add(self, m: dict):
        self.items.append(m)
        if len(self.items) > self.limit:    
            self.items = self.items[-self.limit:]
        self._flush()

    def peek(self, n: int):
        return self.items[:n]

    def remove(self, n: int):
        self.items = self.items[n:]
        self._flush()

    def __len__(self):
        return len(self.items)