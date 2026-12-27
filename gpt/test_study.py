"""GPT | Unit checks and integration tests against the pinned sports archive."""
import json
import os
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd

if __package__:
    from . import forecast_lap, inputs, laps, liga, pit, score_liga
else:
    import forecast_lap, inputs, laps, liga, pit, score_liga

ROOT = Path(os.getenv("GPT_CACHE", inputs.HERE / ".inputs"))
SAVED = inputs.HERE / "results"


class ForecastTests(unittest.TestCase):
    def test_sakhir_reference(self):
        # FIA Bahrain 2025 race lap analysis p.7, car 81, laps 2–5.
        w = json.loads((SAVED / "lap_weights.json").read_text())
        out = forecast_lap.calculate([97.492, 98.083, 98.133], w)
        self.assertAlmostEqual(out["robust"], 98.026957, places=5)
        self.assertAlmostEqual(out["last"] - 98.043, .090)
        self.assertAlmostEqual(out["median3"], 98.083)
        with self.assertRaises(ValueError):
            forecast_lap.calculate([0, 1, 2], w)

    def test_saved_predictions(self):
        board = pd.read_csv(SAVED / "liga_fixtures.csv")
        self.assertEqual(board.official_id.nunique(), 28)
        self.assertEqual(board.match_id.nunique(), 28)
        self.assertTrue((board.through <= "2026-12-22").all())
        for m in ["prior", *liga.SPECS]:
            v = board[[m+"_"+k for k in liga.ORDER]].values
            np.testing.assert_allclose(v.sum(axis=1), 1, atol=1e-7)
            self.assertTrue(((v >= 0) & (v <= 1)).all())
        self.assertTrue(board.kickoff_utc.is_monotonic_increasing)
        self.assertFalse(board["round"].is_monotonic_increasing)
        self.assertEqual(board.status.eq("provisional").sum(), 7)

    def test_forecast_inputs_have_preceded_games(self):
        m = pd.read_csv(SAVED / "liga_replay.csv")
        t = pd.read_csv(SAVED / "liga_team_replay.csv")
        self.assertTrue((m.through < m.date).all() and (t.through < t.date).all())
        self.assertEqual((len(m), len(t)), (88, 176))
        self.assertTrue(t.groupby("match_id").size().eq(2).all())


@unittest.skipUnless((ROOT / "f1-pit-strategy").is_dir(), "Run inputs.py or set GPT_CACHE for source checks")
class SourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = inputs.resolve(ROOT)
        cls.races = root / "f1-pit-strategy/data/benchmark"
        cls.current = liga.load(root / "liga-portugal-passing/data/2026_2027", "2026_2027")

    def test_no_target_in_lag_features(self):
        d = laps.prepare(self.races / "2025_hungary")
        before = laps.windows(d)
        ix = d.index[d.driver_number.eq(81) & d.lap_number.eq(5)][0]
        d.loc[ix, ["lap_duration", "observed_ok", "eligible"]] = [160., False, False]
        after = laps.windows(d)
        cols = ["last", "mean3", "median3", "issued", *laps.FEATURES]
        pd.testing.assert_series_equal(before.loc[ix, cols], after.loc[ix, cols])
        w = json.loads((SAVED / "lap_weights.json").read_text())
        cli = forecast_lap.calculate([83.242, 83.102, 82.757], w)
        self.assertAlmostEqual(laps.predict(before, w)[ix], cli["robust"])

    def test_audit_holds_and_cautions(self):
        a, _, _ = pit.screen(self.races / "2026_australia")
        self.assertEqual((a["status"], a["paired"]), ("hold_pit_alignment", 17))
        for name, driver in [("2026_hungary", 11), ("2026_spain", 87)]:
            a, clean, _ = pit.screen(self.races / name)
            self.assertNotIn(driver, clean.driver_number.values)
            self.assertFalse(clean.blocked.any())
        d = laps.prepare(self.races / "2025_spain")
        self.assertGreater(d.added_caution.sum(), 0)
        self.assertFalse(d[d.blocked].eligible.any())

    def test_fixtures_and_scores(self):
        f, _ = self.current
        seen = f[f.match_status == "Played"]
        self.assertEqual((len(seen), seen.home_score.sum(), seen.away_score.sum()), (134, 185, 190))
        self.assertEqual((seen.home_score == seen.away_score).sum(), 32)
        self.assertTrue(score_liga.evaluate(SAVED, self.current)["status"].status.eq("pending").all())

    def test_changes_to_result_do_not_change_its_features(self):
        f, s = self.current
        m, _ = liga.features(f, s)
        key = m.loc[m.played, "match_id"].iloc[0]
        changed = f.copy()
        changed.loc[changed.match_id == key, "home_score"] += 2
        modified, _ = liga.features(changed, s)
        cols = liga.SPECS["concentration"]
        pd.testing.assert_frame_equal(m.loc[m.match_id == key, cols],
                                      modified.loc[modified.match_id == key, cols])

    def test_scorer_on_played_games(self):
        # Exercise the scoring path using real match results with shifted
        # calendar dates in memory only. Never publish a mock forward score.
        f, s = self.current
        m = pd.read_csv(SAVED / "liga_replay.csv").head(28)
        t = pd.read_csv(SAVED / "liga_team_replay.csv")
        t = t[t.match_id.isin(m.match_id)].copy()
        m["official_id"] = range(len(m))
        f = f.copy()
        f.date += pd.Timedelta(days=365)
        with tempfile.TemporaryDirectory() as path:
            m.drop(columns="actual").to_csv(Path(path) / "liga_fixtures.csv", index=False)
            t.drop(columns=liga.TARGETS+["hit", "appeared"]).to_csv(Path(path) / "liga_passing.csv", index=False)
            result = score_liga.evaluate(Path(path), (f,s))
            self.assertEqual(len(result["teams"]), 56)
            pd.testing.assert_frame_equal(result["scores"], liga.metrics(m,t))


if __name__ == "__main__":
    unittest.main()
