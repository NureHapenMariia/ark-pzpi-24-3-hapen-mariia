import json
import os


class Buffer:
    """Буфер вимірювань у файлі: дані не губляться при втраті зв'язку чи перезапуску."""

    def __init__(self, path="buffer.json", limit=500):
        self.path, self.limit = path, limit
        self.items = []
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                self.items = json.load(f)

    def _flush(self):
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