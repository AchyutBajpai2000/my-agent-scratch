"""Example subagents: plain node functions (used as parallel Send() targets) and one
implemented as a fully independent compiled subgraph, invoked as a single node of the
parent graph -- the "subagent as nested subgraph" composition pattern."""
import random
import time

from agent_lab.checkpoint import MemorySaver
from agent_lab.graph import NodeContext, StateGraph
from agent_lab.state import StateSchema, overwrite


def researcher_node(state, ctx: NodeContext):
    """One parallel branch of a Send() fan-out. Each invocation gets its own `topic`
    via Send(arg=...); `ctx.node_name` is the same for all of them ("researcher") --
    they're N concurrent instances of one node, not N different nodes."""
    topic = state.get("topic", "unknown")
    time.sleep(0.3 + random.random() * 0.2)  # simulate tool/LLM call latency
    finding = f"'{topic}': {len(topic) * 7} relevant docs found, top insight is X."
    return {"research_results": [{"topic": topic, "finding": finding}]}


def synthesizer_node(state, ctx: NodeContext):
    """Fan-in: runs once after every parallel `researcher` branch has merged its
    write into `research_results` (via the `add` reducer)."""
    results = state.get("research_results", [])
    summary = "Synthesis:\n" + "\n".join(f"- {r['finding']}" for r in results)
    return {"summary": summary}


# --- a subagent expressed as its own compiled subgraph (nested Pregel run) --------

def _critic_reflect(state, ctx):
    draft = state.get("draft", "")
    verdict = "looks solid" if len(draft) > 20 else "too short, needs more detail"
    return {"critique": f"Critic: {verdict}"}


def build_critic_subgraph():
    schema = StateSchema({"draft": overwrite, "critique": overwrite})
    g = StateGraph(schema)
    g.add_node("reflect", _critic_reflect)
    g.set_entry_point("reflect")
    g.add_edge("reflect", "__end__")
    return g.compile(checkpointer=MemorySaver())


_critic_graph = build_critic_subgraph()


def critic_subagent_node(state, ctx: NodeContext):
    """Invokes an entire nested subgraph as a single node of the parent graph. The
    subgraph gets its own thread_id (namespaced under the parent's) so it keeps its
    own independent checkpoint history -- a subagent with its own short-term memory,
    composed inside the parent agent."""
    sub_thread = f"{ctx.thread_id}::critic"
    result = _critic_graph.invoke(
        {"draft": state.get("summary", "")},
        config={"configurable": {"thread_id": sub_thread}},
    )
    return {"critique": result["critique"]}
