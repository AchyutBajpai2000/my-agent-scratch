"""A minimal Pregel-style (bulk-synchronous-parallel) graph executor.

This is, concretely, what LangGraph's runtime is built on: execution proceeds in
"supersteps". Within a superstep, every node scheduled to run this round executes
concurrently against the *same* read-only snapshot of state; none of them see each
other's writes. At the end of the superstep, all writes are merged into state through
each key's reducer, a checkpoint is persisted, and the engine figures out which nodes
are scheduled for the next superstep -- via static edges, conditional edges, or
dynamic Send() fan-out returned by a node. "Parallel subagents" are just "more than
one node scheduled in the same superstep": no special-casing required.

    superstep 0: [agent]                              (thread's entry point)
    superstep 1: [researcher(a), researcher(b), ...]   (Send() fan-out, runs concurrently)
    superstep 2: [synthesizer]                         (fan-in: all researcher edges converge here)
    superstep 3: [critic]                              (a nested subgraph, invoked as one node)

Each superstep boundary is a checkpoint. That's the same boundary LangGraph persists
at, which is what makes "resume this thread from where it left off" possible.
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Union

from .checkpoint import BaseCheckpointer, MemorySaver
from .state import StateSchema
from .store import BaseStore
from .types import END, START, Command, Send

NodeFn = Callable[[Dict[str, Any], "NodeContext"], Any]
Condition = Callable[[Dict[str, Any]], Union[str, List[str]]]


@dataclass
class NodeContext:
    """Handed to every node function: identity + access to both memory tiers."""
    thread_id: str
    config: Dict[str, Any]
    store: Optional[BaseStore]
    node_name: str = ""


@dataclass
class StepResult:
    step: int
    state: Dict[str, Any]
    active_nodes: List[str]
    writes: List[Any]
    duration_s: float


class StateGraph:
    def __init__(self, schema: Union[StateSchema, Dict[str, Callable]]):
        self.schema = schema if isinstance(schema, StateSchema) else StateSchema(schema)
        self.nodes: Dict[str, NodeFn] = {}
        self.edges: Dict[str, List[str]] = {START: []}
        self.conditional_edges: Dict[str, List[tuple]] = {}  # from -> [(condition_fn, path_map)]

    def add_node(self, name: str, fn: NodeFn) -> "StateGraph":
        if name in (START, END):
            raise ValueError(f"{name!r} is a reserved node name")
        self.nodes[name] = fn
        self.edges.setdefault(name, [])
        return self

    def add_edge(self, start: str, end: str) -> "StateGraph":
        self.edges.setdefault(start, []).append(end)
        return self

    def set_entry_point(self, name: str) -> "StateGraph":
        """Call once per node that should run in the graph's first superstep.
        Calling it more than once creates multiple parallel entry points."""
        self.edges[START].append(name)
        return self

    def add_conditional_edges(
        self, start: str, condition: Condition, path_map: Optional[Dict[str, str]] = None
    ) -> "StateGraph":
        self.conditional_edges.setdefault(start, []).append((condition, path_map))
        return self

    def compile(
        self,
        checkpointer: Optional[BaseCheckpointer] = None,
        store: Optional[BaseStore] = None,
        max_workers: int = 8,
    ) -> "CompiledGraph":
        return CompiledGraph(self, checkpointer or MemorySaver(), store, max_workers)


class CompiledGraph:
    def __init__(self, graph: StateGraph, checkpointer: BaseCheckpointer, store: Optional[BaseStore], max_workers: int):
        self.graph = graph
        self.checkpointer = checkpointer
        self.store = store
        self.max_workers = max_workers

    # -- scheduling ----------------------------------------------------
    def _next_targets(self, frm: str, state: Dict[str, Any]) -> List[Union[str, Send]]:
        targets: List[Union[str, Send]] = list(self.graph.edges.get(frm, []))
        for condition, path_map in self.graph.conditional_edges.get(frm, []):
            result = condition(state)
            results = result if isinstance(result, list) else [result]
            for r in results:
                if isinstance(r, Send) or not path_map:
                    targets.append(r)
                else:
                    targets.append(path_map[r])
        return targets

    def _run_node(self, name: str, node_input: Dict[str, Any], ctx: NodeContext) -> Any:
        fn = self.graph.nodes[name]
        ctx.node_name = name
        return fn(node_input, ctx)

    # -- execution -------------------------------------------------------
    def invoke(self, input: Dict[str, Any], config: Dict[str, Any]) -> Dict[str, Any]:
        last = None
        for last in self._run(input, config):
            pass
        return last.state if last else {}

    def stream(self, input: Dict[str, Any], config: Dict[str, Any]):
        """Yields a StepResult per superstep -- lets you watch parallel fan-out happen."""
        for step_result in self._run(input, config):
            yield step_result

    def _run(self, input: Dict[str, Any], config: Dict[str, Any]):
        thread_id = config["configurable"]["thread_id"]
        checkpoint = self.checkpointer.latest(thread_id)
        base_state = checkpoint.state if checkpoint else {}
        # reducers apply here too: e.g. a new user message APPENDS to persisted
        # history rather than overwriting it -- this is short-term memory.
        state = self.graph.schema.apply(base_state, list(input.items()))
        step = (checkpoint.step + 1) if checkpoint else 0
        frontier: List[Union[str, Send]] = list(self.graph.edges.get(START, []))

        while frontier:
            frontier = [f for f in frontier if f != END]
            if not frontier:
                break

            start_t = time.time()
            writes: List[tuple] = []
            send_targets: List[Send] = []

            with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
                futures = {}
                for target in frontier:
                    if isinstance(target, Send):
                        node_name, node_input = target.node, {**state, **(target.arg or {})}
                    else:
                        node_name, node_input = target, state
                    ctx = NodeContext(thread_id=thread_id, config=config, store=self.store)
                    futures[pool.submit(self._run_node, node_name, node_input, ctx)] = node_name

                for fut in as_completed(futures):
                    result = fut.result()  # re-raises node exceptions here, on the main thread
                    if isinstance(result, Command):
                        writes.extend((k, v) for k, v in (result.update or {}).items())
                        if result.goto:
                            goto = result.goto if isinstance(result.goto, list) else [result.goto]
                            send_targets.extend(goto)
                    elif isinstance(result, list) and result and all(isinstance(r, Send) for r in result):
                        send_targets.extend(result)
                    elif isinstance(result, dict):
                        writes.extend(result.items())
                    # None -> node ran for side effects only, no state write

            state = self.graph.schema.apply(state, writes)
            ckpt = self.checkpointer.next_checkpoint(thread_id, step, state, writes)
            self.checkpointer.put(ckpt)

            ran_nodes = [f.node if isinstance(f, Send) else f for f in frontier]
            yield StepResult(step=step, state=state, active_nodes=ran_nodes, writes=writes, duration_s=time.time() - start_t)

            # Static/conditional edges from nodes that just ran are de-duplicated by
            # target name -- if two parallel branches both point at "join", it still
            # only runs once next superstep (classic fan-in). Send()s are NOT
            # de-duplicated: that's the whole point of map-reduce fan-out, multiple
            # invocations of the same node with different args are intentional.
            next_names = set()
            for node_name in set(ran_nodes):
                for t in self._next_targets(node_name, state):
                    if isinstance(t, Send):
                        send_targets.append(t)
                    else:
                        next_names.add(t)
            frontier = list(next_names) + send_targets
            step += 1

    # -- introspection / time travel --------------------------------------
    def get_state(self, config: Dict[str, Any]):
        thread_id = config["configurable"]["thread_id"]
        return self.checkpointer.latest(thread_id)

    def get_state_history(self, config: Dict[str, Any]):
        thread_id = config["configurable"]["thread_id"]
        return self.checkpointer.history(thread_id)

    def fork(self, config: Dict[str, Any], checkpoint_id: str, new_thread_id: str) -> str:
        """Branch a new, independent thread off an earlier checkpoint of an existing
        thread. A simplification of LangGraph's real checkpoint tree (which keeps
        branch lineage within one thread's namespace) -- here a fork is just a new
        thread seeded from the chosen checkpoint's state, with parent_id pointing
        back at the checkpoint it was forked from for introspection."""
        thread_id = config["configurable"]["thread_id"]
        target = next(c for c in self.checkpointer.history(thread_id) if c.id == checkpoint_id)
        seed = self.checkpointer.next_checkpoint(new_thread_id, 0, target.state, [])
        seed.parent_id = target.id
        self.checkpointer.put(seed)
        return new_thread_id
