# agent-memory-lab

A from-scratch, zero-dependency reimplementation of the two things people usually mean
by "LangGraph": its **Pregel-style parallel execution engine** and its **two-tier
memory model** (thread-scoped short-term memory + cross-thread long-term memory).
Built to understand *how* it works internally, not to use the real library.

Pure stdlib (`concurrent.futures`, `dataclasses`, `json`, `uuid`) — no `pip install`
needed. Python 3.9+.

```
agent-memory-lab/
├── agent_lab/              # the reusable framework
│   ├── types.py            # START/END, Send (dynamic fan-out), Command
│   ├── state.py            # reducers (overwrite/add/merge_dict) + StateSchema
│   ├── checkpoint.py        # short-term memory: MemorySaver, FileCheckpointer
│   ├── store.py             # long-term memory: InMemoryStore, FileStore
│   └── graph.py             # StateGraph / CompiledGraph -- the BSP executor
├── agents/                  # an example agent built on the framework
│   ├── subagents.py         # a parallel-Send subagent + a nested-subgraph subagent
│   └── main_agent.py        # orchestrator wiring memory + parallel subagents together
├── demo.py                  # runnable walkthrough of all four concepts
└── tests/                   # prove reducers, checkpoints, and parallelism are correct
```

Run it:
```bash
python3 demo.py
python3 -m unittest discover -s tests -v
```

## The execution model: BSP supersteps

LangGraph's runtime is a [Pregel](https://research.google/pubs/pub37252/)-style
bulk-synchronous-parallel (BSP) graph executor, not a plain call stack. `graph.py`
reimplements that loop:

1. Start with a **frontier** of node names scheduled to run this round.
2. Run every node in the frontier **concurrently** (`ThreadPoolExecutor`), all
   reading the *same* state snapshot from before the round started.
3. Collect everyone's writes, merge them into state through each key's **reducer**
   (`overwrite`, `add`, `merge_dict` — the equivalent of `Annotated[list, operator.add]`
   in real LangGraph), and persist a checkpoint.
4. Compute the *next* frontier from static edges, conditional edges, and any `Send()`
   objects nodes returned — then repeat.

This is why "parallel subagents" needs no special case: it's just "more than one node
in the same frontier." Two nodes on independent static edges run in parallel
automatically; `Send(node, arg)` additionally lets a node **dynamically** fan out to N
parallel invocations of a target node, each with its own input (map-reduce). Multiple
edges converging on the same node are de-duplicated so a fan-in join runs exactly once
per superstep — see `test_fanin_join_runs_exactly_once`.

Subagents are either siblings in a fan-out (`researcher` in `subagents.py`, dispatched
3x in parallel via `Send`) or **nested subgraphs** invoked as a single node
(`critic_subagent_node` compiles and calls its own independent `CompiledGraph`,
with its own thread-scoped checkpoint history, from inside the parent graph).

## The memory model: two tiers, two different keys

| | Checkpointer (`checkpoint.py`) | Store (`store.py`) |
|---|---|---|
| Scope | one `thread_id` | a namespace tuple, e.g. `("user", user_id, "facts")` |
| Answers | "what happened in *this* conversation so far?" | "what do I know about *this user*, across every conversation?" |
| Analogy | short-term / working memory | long-term memory |
| Real LangGraph | `MemorySaver`, `SqliteSaver`, `PostgresSaver` | `InMemoryStore`, vector-backed stores |

A `CompiledGraph.invoke()` call always resumes from the **latest checkpoint** for the
`thread_id` in its config, merging fresh input over persisted state through the
reducers (so a new chat message *appends* to history instead of replacing it) — that's
short-term memory, and it's why `demo.py` step 1 works across three turns on
`thread-1`.

The `Store` isn't addressed by thread at all — it's addressed by whatever namespace
you choose (here, the user). So `demo.py` step 2 opens a **brand new** `thread-2`
(zero checkpoint history, zero short-term memory) and the agent still recalls Alice's
name and preferences, because the `agent_node` in `agents/main_agent.py` reads from
`ctx.store.search(("user", "alice", "facts"))` regardless of which thread is asking.

## Time travel

`CompiledGraph.get_state_history(config)` returns every checkpoint for a thread in
order. `CompiledGraph.fork(config, checkpoint_id, new_thread_id)` seeds a brand-new
thread from an arbitrary point in another thread's history — `demo.py` step 4 forks
`thread-1` right after its first turn and continues from there, independently of the
original thread. Real LangGraph keeps branch lineage inside one thread's checkpoint
tree (`checkpoint_ns`); this is a simplified stand-in that gets the *concept* across
without the tree bookkeeping.

## Where this deliberately simplifies vs. the real thing

- **Threads over processes, not machines.** Real LangGraph deployments distribute
  supersteps across workers/processes for durable execution that survives a crash
  mid-superstep. This uses `ThreadPoolExecutor` in one process — real concurrency
  (the GIL releases during I/O like `time.sleep` or a network call), but not
  distributed durability.
- **Resume re-enters at the entry point, not mid-superstep.** Each `invoke()` is a
  fresh pass through the graph from `START`, seeded with persisted state — it doesn't
  resume a crashed superstep partway through.
- **Concurrent writes to the same `overwrite`-reducer key are last-write-wins,
  nondeterministically ordered** by whichever thread's future completes first. This
  is a real, documented caveat in LangGraph too, not a shortcut unique to this repo —
  it's why fan-out results should almost always use an accumulating reducer like
  `add` rather than `overwrite`.
- **No persistence layer for production use.** `FileCheckpointer`/`FileStore` are
  JSON-on-disk toys to demonstrate "durable beyond the process," not something to
  point at real traffic (no locking, no concurrent-writer safety).
