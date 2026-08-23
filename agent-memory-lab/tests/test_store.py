import unittest

from agent_lab.store import InMemoryStore


class TestInMemoryStore(unittest.TestCase):
    def test_put_get(self):
        s = InMemoryStore()
        s.put(("user", "u1", "facts"), "name", "Alice")
        self.assertEqual(s.get(("user", "u1", "facts"), "name"), "Alice")

    def test_search_and_query_filter(self):
        s = InMemoryStore()
        s.put(("user", "u1", "facts"), "a", "loves rust")
        s.put(("user", "u1", "facts"), "b", "loves python")
        self.assertEqual(len(s.search(("user", "u1", "facts"))), 2)
        self.assertEqual(len(s.search(("user", "u1", "facts"), query="rust")), 1)

    def test_namespace_isolation(self):
        s = InMemoryStore()
        s.put(("user", "u1", "facts"), "k", "v1")
        s.put(("user", "u2", "facts"), "k", "v2")
        self.assertEqual(s.get(("user", "u1", "facts"), "k"), "v1")
        self.assertEqual(s.get(("user", "u2", "facts"), "k"), "v2")

    def test_delete(self):
        s = InMemoryStore()
        s.put(("ns",), "k", "v")
        s.delete(("ns",), "k")
        self.assertIsNone(s.get(("ns",), "k"))


if __name__ == "__main__":
    unittest.main()
