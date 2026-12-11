import json
import tempfile
import unittest
from pathlib import Path

import har_inspect_mcp as m


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = temp.name

    def file(self, name, text):
        path = Path(self.folder) / name
        path.write_text(text)
        return str(path)


def entry(url, status, ms, size):
    return {"time": ms, "request": {"method": "GET", "url": url},
            "response": {"status": status, "bodySize": -1,
                         "content": {"size": size, "mimeType": "text/html; charset=utf-8"}}}


HAR = json.dumps({"log": {"entries": [
    entry("https://a.com/x?token=secret", 200, 10, 500),
    entry("https://a.com/x", 200, 20, 600),
    entry("https://b.com/y", 404, 900, 5),
    entry("https://c.com/z", 0, 1, 0),
]}})


class HarTest(Base):
    def setUp(self):
        super().setUp()
        self.har = self.file("page.har", HAR)

    def test_summary(self):
        result = m.har_summary(self.har)
        self.assertEqual((result["requests"], result["bytes"]), (4, 1105))
        self.assertEqual(result["hosts"]["a.com"], 2)

    def test_slow_and_large(self):
        self.assertEqual(m.slow_requests(self.har, 1)[0]["url"], "https://b.com/y")
        self.assertEqual(m.large_responses(self.har, 1)[0]["bytes"], 600)

    def test_failed(self):
        self.assertEqual([r["status"] for r in m.failed_requests(self.har)], [404, 0])

    def test_repeated(self):
        self.assertEqual(m.repeated_requests(self.har),
                         [{"method": "GET", "url": "https://a.com/x", "times": 2}])

    def test_query_strings_are_hidden(self):
        self.assertNotIn("secret", json.dumps(m.slow_requests(self.har)))

    def test_other_json(self):
        with self.assertRaises(ValueError):
            m.har_summary(self.file("other.json", "[]"))


class ProtocolTest(unittest.TestCase):
    def test_tools_are_listed(self):
        tools = m.handle({"id": 1, "method": "tools/list"})["result"]["tools"]
        self.assertEqual({tool["name"] for tool in tools}, set(m.TOOLS))

    def test_bad_arguments_are_reported(self):
        for name in m.TOOLS:
            result = m.handle({"id": 1, "method": "tools/call",
                               "params": {"name": name}})["result"]
            self.assertTrue(result["isError"])


if __name__ == "__main__":
    unittest.main()
