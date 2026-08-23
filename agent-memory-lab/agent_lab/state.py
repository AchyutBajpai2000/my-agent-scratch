"""State channels: how per-key reducers merge concurrent writes from parallel nodes.

Mirrors LangGraph's Annotated[type, reducer] channel model. Each state key has a
reducer function (old_value, new_value) -> merged_value. Nodes running in the same
superstep never see each other's writes -- they all read the state as of the start
of the superstep, write independently, and the engine merges everything through the
reducers once the superstep finishes. This is what makes N parallel branches that all
append to the same list safe: each branch's write is reduced in, not raced.
"""
from typing import Any, Callable, Dict, List, Tuple

Reducer = Callable[[Any, Any], Any]


def overwrite(_old: Any, new: Any) -> Any:
    return new


def add(old: Any, new: Any) -> Any:
    old = old or []
    new = new if isinstance(new, list) else [new]
    return [*old, *new]


def merge_dict(old: Any, new: Any) -> Any:
    merged = dict(old or {})
    merged.update(new or {})
    return merged


class StateSchema:
    """Declares the reducer for each key a graph's state can contain."""

    def __init__(self, reducers: Dict[str, Reducer]):
        self.reducers = reducers

    def reducer_for(self, key: str) -> Reducer:
        return self.reducers.get(key, overwrite)

    def apply(self, state: Dict[str, Any], writes: List[Tuple[str, Any]]) -> Dict[str, Any]:
        """writes: (key, value) pairs collected from one superstep, applied in order."""
        new_state = dict(state)
        for key, value in writes:
            reducer = self.reducer_for(key)
            new_state[key] = reducer(new_state.get(key), value)
        return new_state
