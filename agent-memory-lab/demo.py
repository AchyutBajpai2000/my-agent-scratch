#!/usr/bin/env python3
"""Run: python3 demo.py

Walks through every concept end to end:
  1. Short-term memory  -- two turns on the same thread_id; the agent recalls
     earlier turns within the thread via the checkpointer.
  2. Long-term memory   -- a brand-new thread_id (fresh short-term memory) still
     recalls facts about the same user_id, pulled from the cross-thread Store.
  3. Parallel subagents -- one user turn fans out to N `researcher` subagents
     running concurrently (Send), joins in `synthesizer`, then a nested-subgraph
     `critic` subagent runs as its own node.
  4. Time travel         -- inspect checkpoint history for a thread and fork a new
     thread from an earlier checkpoint.
"""
import time

from agent_lab.checkpoint import MemorySaver
from agent_lab.store import InMemoryStore
from agents.main_agent import build_main_agent


def turn(graph, thread_id, user_id, text):
    config = {"configurable": {"thread_id": thread_id, "user_id": user_id}}
    state = graph.invoke({"messages": [{"role": "user", "content": text}]}, config=config)
    reply = state["messages"][-1]["content"]
    print(f"[{thread_id}] user:  {text}")
    print(f"[{thread_id}] agent: {reply}\n")
    return state


def main():
    checkpointer = MemorySaver()
    store = InMemoryStore()
    graph = build_main_agent(checkpointer=checkpointer, store=store)

    print("=" * 78)
    print("1) SHORT-TERM MEMORY -- same thread_id, multi-turn (checkpointer)")
    print("=" * 78)
    turn(graph, "thread-1", "alice", "Hi, my name is Alice")
    turn(graph, "thread-1", "alice", "I like distributed systems")
    turn(graph, "thread-1", "alice", "What do you know about me?")

    print("=" * 78)
    print("2) LONG-TERM MEMORY -- brand new thread_id, same user_id (store)")
    print("=" * 78)
    turn(graph, "thread-2", "alice", "What do you know about me?")

    print("=" * 78)
    print("3) PARALLEL SUBAGENTS -- Send() fan-out + fan-in + nested subgraph critic")
    print("=" * 78)
    start = time.time()
    state = turn(graph, "thread-3", "bob", "please research quantum computing and graph databases and rust")
    elapsed = time.time() - start
    print(f"(fan-out + join wall time: {elapsed:.2f}s -- this beats sum-of-sequential")
    print(" because the 3 researcher branches ran concurrently, not one after another)")
    print("Summary:\n" + state.get("summary", ""))
    print("\n" + state.get("critique", ""))
    print()

    print("=" * 78)
    print("4) TIME TRAVEL -- checkpoint history + fork into a new thread")
    print("=" * 78)
    history = graph.get_state_history({"configurable": {"thread_id": "thread-1"}})
    for c in history:
        print(f"  step={c.step}  checkpoint={c.id[:8]}  #messages={len(c.state.get('messages', []))}")
    forked_thread = graph.fork(
        {"configurable": {"thread_id": "thread-1"}},
        checkpoint_id=history[0].id,  # fork right after turn 1 -- before "likes" was known
        new_thread_id="thread-1-forked",
    )
    turn(graph, forked_thread, "alice", "Do you remember my name?")


if __name__ == "__main__":
    main()
