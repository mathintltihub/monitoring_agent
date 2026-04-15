from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any


class JsonFileStore:
    def __init__(self, path: Path, default_payload: Any):
        self.path = path
        self.default_payload = default_payload
        self.lock = threading.Lock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.write(default_payload)

    def read(self) -> Any:
        with self.lock:
            if not self.path.exists():
                return self.default_payload
            try:
                return json.loads(self.path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return self.default_payload

    def write(self, payload: Any) -> None:
        with self.lock:
            self.path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")

    def append(self, record: Any) -> None:
        with self.lock:
            if not self.path.exists():
                payload = self.default_payload
            else:
                try:
                    payload = json.loads(self.path.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    payload = self.default_payload
            if not isinstance(payload, list):
                payload = []
            payload.append(record)
            self.path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
