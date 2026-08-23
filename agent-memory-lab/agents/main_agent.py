"""The orchestrator agent: wires together
  - short-term memory  -> `messages` list, thread-scoped via the checkpointer
  - long-term memory   -> facts about a user, cross-thread via the store
  - parallel subagents -> Send() fan-out to `researcher`, plus a nested-subgraph critic
"""
import re
from typing import Any, Dict, Optional

from agent_lab.graph import NodeContext, StateGraph
from agent_lab.llm import BaseLLM, MockLLM
from agent_lab.state import StateSchema, add, overwrite
from agent_lab.types import END, Command, Send

from .subagents import critic_subagent_node, researcher_node, synthesizer_node


def build_main_agent(llm: Optional[BaseLLM] = None, checkpointer=None, store=None):
    llm = llm or MockLLM()

    schema = StateSchema({
        "messages": add,
        "research_results": add,
        "summary": overwrite,
        "critique": overwrite,
    })
    g = StateGraph(schema)

    def agent_node(state: Dict[str, Any], ctx: NodeContext):
        user_id = ctx.config["configurable"].get("user_id", "anon")
        ns = ("user", user_id, "facts")
        messages = state.get("messages", [])
        last_user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")

        reply = llm.complete(system="You are a helpful assistant.", messages=messages)

        if reply == "__FANOUT__":
            topics = [t.strip() for t in re.split(r"\band\b|,", last_user.split("research", 1)[-1]) if t.strip()]
            ack = f"Researching {len(topics)} topics in parallel: {topics}"
            return Command(
                update={"messages": [{"role": "assistant", "content": ack}]},
                goto=[Send("researcher", {"topic": t}) for t in topics],
            )

        if reply == "__RECALL__":
            remembered = ctx.store.search(ns) if ctx.store else []
            if remembered:
                facts = "; ".join(f"{r['key']}={r['value']}" for r in remembered)
                reply = f"Here's what I remember about you: {facts}"
            else:
                reply = "I don't have any long-term memories about you yet."

        # naive long-term-memory extraction -- a stand-in for a real "memory writer"
        # LLM step. Runs regardless of which branch produced `reply` above.
        name_match = re.search(r"my name is (\w+)", last_user.lower())
        if name_match and ctx.store:
            ctx.store.put(ns, "name", name_match.group(1).title())
        like_match = re.search(r"i (?:like|love|prefer) ([\w\s]+)", last_user.lower())
        if like_match and ctx.store:
            ctx.store.put(ns, "likes", like_match.group(1).strip())

        return {"messages": [{"role": "assistant", "content": reply}]}

    g.add_node("agent", agent_node)
    g.add_node("researcher", researcher_node)
    g.add_node("synthesizer", synthesizer_node)
    g.add_node("critic", critic_subagent_node)

    g.set_entry_point("agent")
    g.add_edge("agent", END)          # normal turn: one reply, done
    g.add_edge("researcher", "synthesizer")  # fan-in: runs once after all researchers finish
    g.add_edge("synthesizer", "critic")
    g.add_edge("critic", END)

    return g.compile(checkpointer=checkpointer, store=store)
