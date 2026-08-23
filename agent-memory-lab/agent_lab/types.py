"""Core control-flow primitives: Send for dynamic parallel fan-out, START/END sentinels."""
from dataclasses import dataclass, field
from typing import Any

START = "__start__"
END = "__end__"


@dataclass(frozen=True)
class Send:
    """Dynamically dispatch a parallel invocation of `node` with its own input `arg`.

    Returning a list of Send objects from a node fans out N parallel executions of
    (possibly the same) target node within the *same* superstep -- this is how
    map-reduce style parallel subagents are expressed. Mirrors langgraph.types.Send.
    """
    node: str
    arg: Any = None


@dataclass(frozen=True)
class Command:
    """Explicit control transfer + state update, returned instead of a plain dict
    when a node needs to both write state AND decide what runs next (e.g. fan out
    via Send while also appending a message)."""
    goto: Any = None  # str | Send | list[str | Send] | None
    update: dict = field(default_factory=dict)
