import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tokest import cli, heuristics, report


class EstimateTest(unittest.TestCase):
    def test_empty_text_is_zero(self):
        self.assertEqual(heuristics.estimate(""), 0)

    def test_words_and_newlines(self):
        self.assertEqual(heuristics.estimate("one two\nthree", "heuristic-v1"), 4)

    def test_model_costs_differ(self):
        text = "alpha beta gamma\n"
        self.assertLess(
            heuristics.estimate(text, "heuristic-v1"),
            heuristics.estimate(text, "code-v1"),
        )

    def test_inline_model_table(self):
        table = {"word": 2.0, "char": 0.0, "newline": 0.0}
        self.assertEqual(heuristics.estimate("a b c", table), 6)

    def test_unknown_model(self):
        with self.assertRaises(heuristics.UnknownModel):
            heuristics.resolve_model("nope")


class RegisterTest(unittest.TestCase):
    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            heuristics.register_model("heuristic-v1", word=1, char=1, newline=1)

    def test_negative_rejected(self):
        with self.assertRaises(ValueError):
            heuristics.register_model("neg", word=-1, char=0, newline=0)


class ReportTest(unittest.TestCase):
    def test_summary_totals(self):
        rows = [{"path": "a", "tokens": 3}, {"path": "b", "tokens": 9}]
        summary = report.summarize(rows, "heuristic-v1")
        self.assertEqual(summary["tokens"], 12)
        self.assertEqual(summary["largest"], "b")

    def test_table_clips_long_paths(self):
        rows = [{"path": "x" * 60, "tokens": 1}]
        line = report.format_table(rows, width=20)
        self.assertTrue(line.startswith("..."))
        self.assertTrue(line.endswith("1"))


class CacheTest(unittest.TestCase):
    def test_second_run_reuses_rows(self):
        with tempfile.TemporaryDirectory() as work, tempfile.TemporaryDirectory() as store:
            root = Path(work)
            (root / "a.md").write_text("alpha beta\n", encoding="utf-8")
            cache = Path(store) / "cache.sqlite3"
            first = cli.collect([root], "heuristic-v1", cache)
            second = cli.collect([root], "heuristic-v1", cache)
            self.assertEqual(
                [row["tokens"] for row in first],
                [row["tokens"] for row in second],
            )


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "a.md").write_text("hello world\n", encoding="utf-8")
        (self.root / "skip.png").write_bytes(b"\x89PNG")

    def tearDown(self):
        self.tmp.cleanup()

    def test_collect_skips_binaries(self):
        rows = cli.collect([self.root], "heuristic-v1", None)
        self.assertEqual([Path(row["path"]).name for row in rows], ["a.md"])

    def test_json_output(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main([str(self.root), "--json", "--no-cache"])
        self.assertEqual(code, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["summary"]["files"], 1)

    def test_top_limits_rows(self):
        (self.root / "b.md").write_text("more words here\n" * 4, encoding="utf-8")
        buf = io.StringIO()
        with redirect_stdout(buf):
            cli.main([str(self.root), "--json", "--top", "1", "--no-cache"])
        payload = json.loads(buf.getvalue())
        self.assertEqual(len(payload["files"]), 1)


if __name__ == "__main__":
    unittest.main()
