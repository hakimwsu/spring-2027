"""Offline checks with synthetic scores in disposable folders."""
from contextlib import redirect_stderr, redirect_stdout
import csv
import io
import math
from pathlib import Path
import tempfile
import unittest

if __package__:
    from . import score_results as sr
else:
    import score_results as sr


class ResultsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "finals.csv"
        self.board = sr.archive()
        self.first = "11607,Santa Clara,Estrela,"

    def check_rows(self, *rows):
        self.path.write_text("\n".join([",".join(sr.NAMES + sr.GOALS), *rows]), encoding="utf-8-sig")
        return sr.evaluate(self.board, self.path)

    def test_empty_and_template(self):
        for rows in [(), (self.first + ",",)]:
            status, matches, scores = self.check_rows(*rows)
            self.assertEqual(len(status), 28)
            self.assertFalse(matches or scores)
        self.path.unlink()
        sr.main(["--template", str(self.path)])
        status, matches, scores = sr.evaluate(self.board, self.path)
        self.assertTrue(all(r["status"] == "pending" for r in status))
        self.assertFalse(matches or scores)

    def test_partial_results_with_postponement_and_zeros(self):
        status, matches, scores = self.check_rows(
            "11103,Estoril,Marítimo,0,1", self.first + "0,0", "11604,Marítimo,Sporting Braga,,",
            "11709,Sporting CP,Santa Clara,2,0")
        self.assertEqual(sum(r["status"] == "pending" for r in status), 25)
        self.assertEqual([r["actual"] for r in matches], ["D", "H", "A"])
        self.assertEqual([s["n"] for s in scores], [3]*4)
        self.assertEqual([s["model"] for s in scores], sr.MODELS)
        self.assertEqual(self.board["11103"]["status"], "rescheduled")

    def test_single_match_metrics(self):
        _, _, scores = self.check_rows(self.first + "1,1")
        h, d, a = [float(self.board["11607"]["form_" + c]) for c in "HDA"]
        self.assertAlmostEqual(scores[1]["log_loss"], -math.log(d))
        self.assertAlmostEqual(scores[1]["brier"], h*h + (d-1)**2 + a*a)
        self.assertEqual(scores[1]["accuracy"], 0)

    def test_reject_bad_data_before_output(self):
        good = self.first + "1,0"
        for bad in [good, "99999,Benfica,Estrela,1,0", "11604,Sporting Braga,Marítimo,1,0",
                    "11604,Marítimo,Braga,,", *["11604,Marítimo,Sporting Braga," + goals
                    for goals in [",1", "1,", "2.5,1", "-1,0", "NaN,1", "0", "0,0,extra"]]]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.check_rows(good, bad)
        out = self.path.parent / "new"
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            sr.main([str(self.path), "--out", str(out)])
        self.assertFalse(out.exists())

    def test_full_batch_and_no_overwrites(self):
        original = sr.ARCHIVE.read_bytes()
        self.check_rows(*[f"{k},{v['home']},{v['away']},0,1" for k, v in self.board.items()])
        out = self.path.parent / "check"
        args = [str(self.path), "--out", str(out)]
        with redirect_stdout(io.StringIO()):
            sr.main(args)
        for name, count in [("status", 28), ("matches", 28), ("scores", 4)]:
            with (out / f"{name}.csv").open(encoding="utf-8", newline="") as f:
                self.assertEqual(len(list(csv.DictReader(f))), count)
        for command in [args, ["--template", str(self.path)]]:
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                sr.main(command)
        self.assertEqual(original, sr.ARCHIVE.read_bytes())


if __name__ == "__main__":
    unittest.main()
