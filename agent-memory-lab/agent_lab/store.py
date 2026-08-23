"""Long-term, cross-thread memory: a namespaced key/value store.

Unlike a Checkpointer (scoped to one thread's run history), a Store is addressed by
a namespace tuple -- e.g. ("user", user_id, "facts") -- and survives across every
thread in that namespace. This is where an agent puts things it learned about a user
so a brand-new conversation thread can still recall them. Mirrors
langgraph.store.base.BaseStore / InMemoryStore.
"""
from __future__ import annotations

import json
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

Namespace = Tuple[str, ...]

_NS_SEP = "\x1f"  # unit separator -- safe join char, won't collide with real ids


class BaseStore(ABC):
    @abstractmethod
    def put(self, namespace: Namespace, key: str, value: Any) -> None:
        ...

    @abstractmethod
    def get(self, namespace: Namespace, key: str) -> Optional[Any]:
        ...

    @abstractmethod
    def search(self, namespace: Namespace, query: Optional[str] = None) -> List[Dict[str, Any]]:
        ...

    @abstractmethod
    def delete(self, namespace: Namespace, key: str) -> None:
        ...


class InMemoryStore(BaseStore):
    def __init__(self):
        self._data: Dict[Namespace, Dict[str, Dict[str, Any]]] = {}

    def put(self, namespace: Namespace, key: str, value: Any) -> None:
        bucket = self._data.setdefault(namespace, {})
        bucket[key] = {"value": value, "updated_at": time.time()}

    def get(self, namespace: Namespace, key: str) -> Optional[Any]:
        item = self._data.get(namespace, {}).get(key)
        return item["value"] if item else None

    def search(self, namespace: Namespace, query: Optional[str] = None) -> List[Dict[str, Any]]:
        bucket = self._data.get(namespace, {})
        items = [{"key": k, **v} for k, v in bucket.items()]
        if query:
            q = query.lower()
            items = [i for i in items if q in json.dumps(i["value"]).lower()]
        return sorted(items, key=lambda i: i["updated_at"], reverse=True)

    def delete(self, namespace: Namespace, key: str) -> None:
        self._data.get(namespace, {}).pop(key, None)


class FileStore(InMemoryStore):
    """Same interface, persisted to a single JSON file on every write."""

    def __init__(self, path: str):
        super().__init__()
        self.path = Path(path)
        if self.path.exists():
            raw = json.loads(self.path.read_text())
            self._data = {tuple(ns.split(_NS_SEP)): v for ns, v in raw.items()}

    def _flush(self) -> None:
        raw = {_NS_SEP.join(ns): v for ns, v in self._data.items()}
        self.path.write_text(json.dumps(raw, indent=2))

    def put(self, namespace: Namespace, key: str, value: Any) -> None:
        super().put(namespace, key, value)
        self._flush()

    def delete(self, namespace: Namespace, key: str) -> None:
        super().delete(namespace, key)
        self._flush()
