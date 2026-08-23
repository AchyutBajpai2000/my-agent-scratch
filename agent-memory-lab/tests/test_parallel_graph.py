import time
import unittest

from agent_lab.checkpoint import MemorySaver
from agent_lab.graph import StateGraph
from agent_lab.state import StateSchema, add, overwrite
from agent_lab.types import END, Command, Send

SLEEP = 0.2


def slow_leaf(state, ctx):
    time.sleep(SLEEP)
    return {"results": [f"{ctx.node_name}:{state.get('n')}"]}


def fanout_node(state, ctx):
    return Command(update={}, goto=[Send("leaf", {"n": i}) for i in range(4)])


def join_node(state, ctx):
    return {"joined": True, "count": len(state.get("results", []))}


class TestParallelExecution(unittest.TestCase):
    def test_sibling_entry_nodes_run_concurrently(self):
        """Two nodes scheduled in the same superstep should take ~1x SLEEP total,
        not ~2x -- proving they actually run in parallel, not sequentially."""
        schema = StateSchema({"results": add})
        g = StateGraph(schema)
        g.add_node("a", slow_leaf)
        g.add_node("b", slow_leaf)
        g.set_entry_point("a")
        g.set_entry_point("b")
        g.add_edge("a", END)
        g.add_edge("b", END)
        compiled = g.compile(checkpointer=MemorySaver())

        start = time.time()
        result = compiled.invoke({"n": 1}, config={"configurable": {"thread_id": "t"}})
        elapsed = time.time() - start

        self.assertLess(elapsed, SLEEP * 1.8)
        self.assertEqual(len(result["results"]), 2)

    def test_send_fanout_runs_concurrently_and_reducer_merges(self):
        """4 Send()-dispatched leaves should also run concurrently, and their
        writes should merge into one list via the `add` reducer (map-reduce)."""
        schema = StateSchema({"results": add, "joined": overwrite, "count": overwrite})
        g = StateGraph(schema)
        g.add_node("fanout", fanout_node)
        g.add_node("leaf", slow_leaf)
        g.add_node("join", join_node)
        g.set_entry_point("fanout")
        g.add_edge("leaf", "join")
        g.add_edge("join", END)
        compiled = g.compile(checkpointer=MemorySaver())

        start = time.time()
        result = compiled.invoke({}, config={"configurable": {"thread_id": "t2"}})
        elapsed = time.time() - start

        self.assertEqual(result["count"], 4)
        self.assertTrue(result["joined"])
        self.assertLess(elapsed, SLEEP * 3)  # 4-way parallel, nowhere near 4x sequential

    def test_fanin_join_runs_exactly_once(self):
        """Two independent static edges both pointing at the same join node must
        not cause it to run twice in one superstep."""
        calls = []

        def a(state, ctx):
            return {}

        def b(state, ctx):
            return {}

        def join(state, ctx):
            calls.append(1)
            return {"done": True}

        schema = StateSchema({"done": overwrite})
        g = StateGraph(schema)
        g.add_node("a", a)
        g.add_node("b", b)
        g.add_node("join", join)
        g.set_entry_point("a")
        g.set_entry_point("b")
        g.add_edge("a", "join")
        g.add_edge("b", "join")
        g.add_edge("join", END)
        compiled = g.compile(checkpointer=MemorySaver())

        compiled.invoke({}, config={"configurable": {"thread_id": "t3"}})
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
