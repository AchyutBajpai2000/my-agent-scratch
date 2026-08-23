"""Checkpointing: thread-scoped short-term memory + time-travel.

A `thread_id` identifies one continuous conversation/run. Every superstep the engine
executes gets persisted as a Checkpoint keyed to that thread. That's what lets you:
  - resume a thread later (a fresh `invoke()` reloads the last checkpoint instead of
    starting cold -- this is exactly how a chat agent "remembers" earlier turns)
  - inspect history / time-travel (`get_state_history`)
  - fork from an older checkpoint into a new, independent thread

Mirrors langgraph.checkpoint.base.BaseCheckpointSaver / MemorySaver / SqliteSaver.
"""
from __future__ import annotations

import json
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class Checkpoint:
    id: str
    thread_id: str
    step: int
    state: Dict[str, Any]
    writes: List[Any]
    parent_id: Optional[str]
    created_at: float = field(default_factory=time.time)


class BaseCheckpointer(ABC):
    @abstractmethod
    def put(self, checkpoint: Checkpoint) -> None:
        ...

    @abstractmethod
    def latest(self, thread_id: str) -> Optional[Checkpoint]:
        ...

    @abstractmethod
    def history(self, thread_id: str) -> List[Checkpoint]:
        ...

    def next_checkpoint(self, thread_id: str, step: int, state: dict, writes: list) -> Checkpoint:
        parent = self.latest(thread_id)
        return Checkpoint(
            id=str(uuid.uuid4()),
            thread_id=thread_id,
            step=step,
            state=state,
            writes=writes,
            parent_id=parent.id if parent else None,
        )


class MemorySaver(BaseCheckpointer):
    """Pure in-process memory -- gone when the interpreter exits."""

    def __init__(self):
        self._by_thread: Dict[str, List[Checkpoint]] = {}

    def put(self, checkpoint: Checkpoint) -> None:
        self._by_thread.setdefault(checkpoint.thread_id, []).append(checkpoint)

    def latest(self, thread_id: str) -> Optional[Checkpoint]:
        history = self._by_thread.get(thread_id) or []
        return history[-1] if history else None

    def history(self, thread_id: str) -> List[Checkpoint]:
        return list(self._by_thread.get(thread_id, []))


class FileCheckpointer(BaseCheckpointer):
    """JSON-file backed -- survives process restarts, one file per thread.

    Stand-in for a durable backend (LangGraph ships Sqlite/Postgres savers for this).
    """

    def __init__(self, directory: str):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)

    def _path(self, thread_id: str) -> Path:
        return self.dir / f"{thread_id}.json"

    def put(self, checkpoint: Checkpoint) -> None:
        history = self.history(checkpoint.thread_id)
        history.append(checkpoint)
        payload = [asdict(c) for c in history]
        self._path(checkpoint.thread_id).write_text(json.dumps(payload, indent=2))

    def latest(self, thread_id: str) -> Optional[Checkpoint]:
        history = self.history(thread_id)
        return history[-1] if history else None

    def history(self, thread_id: str) -> List[Checkpoint]:
        path = self._path(thread_id)
        if not path.exists():
            return []
        raw = json.loads(path.read_text())
        return [Checkpoint(**item) for item in raw]
