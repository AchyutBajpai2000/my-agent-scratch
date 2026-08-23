import unittest

from agent_lab.checkpoint import MemorySaver


class TestMemorySaver(unittest.TestCase):
    def test_put_and_latest(self):
        cp = MemorySaver()
        self.assertIsNone(cp.latest("t1"))
        c0 = cp.next_checkpoint("t1", 0, {"a": 1}, [])
        cp.put(c0)
        self.assertEqual(cp.latest("t1").state, {"a": 1})

        c1 = cp.next_checkpoint("t1", 1, {"a": 2}, [])
        cp.put(c1)
        self.assertEqual(cp.latest("t1").state, {"a": 2})
        self.assertEqual(c1.parent_id, c0.id)
        self.assertEqual(len(cp.history("t1")), 2)

    def test_threads_isolated(self):
        cp = MemorySaver()
        cp.put(cp.next_checkpoint("t1", 0, {"x": 1}, []))
        cp.put(cp.next_checkpoint("t2", 0, {"x": 2}, []))
        self.assertEqual(cp.latest("t1").state["x"], 1)
        self.assertEqual(cp.latest("t2").state["x"], 2)


if __name__ == "__main__":
    unittest.main()
