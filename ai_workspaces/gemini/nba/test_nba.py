"""Offline checks for the published snapshot and Gemini's pregame model."""

import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from nba_data import CUPS
from nba_model import build_features, predict_fold
from nba_evaluate import evaluate


class PregameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parent / "data" / "games.csv"
        cls.games = pd.read_csv(path, dtype={"game_id": str})
        cls.features = build_features(cls.games)

    def test_snapshot(self):
        g = self.games
        self.assertEqual(g.groupby("season").size().to_dict(),
                         {2023: 1230, 2024: 1230, 2025: 1230, 2026: 1230, 2027: 465})
        self.assertEqual(g.date.max(), "2026-12-26")
        self.assertTrue(g.game_id.is_unique)
        self.assertFalse(g.game_id.isin(CUPS.values()).any())
        for season, rows in g.groupby("season"):
            counts = pd.concat([rows.home, rows.away]).value_counts()
            self.assertEqual(len(counts), 30)
            if season < 2027:
                self.assertTrue(counts.eq(82).all())

    def test_days_off_including_unscored_cup_finals(self):
        # Reconstruct every rest interval independently, with all eight finalists.
        dates = {"2023-12-09": ("LAL", "IND"), "2024-12-17": ("OKC", "MIL"),
                 "2025-12-16": ("NY", "SA"), "2026-12-11": ("BOS", "SA")}
        g = self.games
        sides = [g[["date", "season", s, s + "_rest_days"]].rename(
            columns={s: "team", s + "_rest_days": "days"}) for s in ("home", "away")]
        finals = pd.DataFrame([dict(date=d, season=int(d[:4]) + 1, team=t)
                               for d, teams in dates.items() for t in teams])
        events = pd.concat([*sides, finals], ignore_index=True).sort_values("date")
        regular = events.index < 2 * len(g)  # The final eight rows were appended above.
        events["date"] = pd.to_datetime(events.date)
        gaps = events.groupby(["season", "team"]).date.diff().dt.days - 1
        pd.testing.assert_series_equal(gaps[regular], events.days[regular], check_names=False)

    def test_malformed_games(self):
        sample = self.games.head(2)
        for bad in (sample.assign(home_pts=sample.away_pts), sample.assign(game_id="dup"),
                    sample.assign(away_rest_days=-1), sample.assign(home="BOS"),
                    sample.drop(columns="home_rest_days")):
            with self.assertRaises(ValueError):
                build_features(bad)

    def test_opening_elo_and_offseason(self):
        openers = self.games.drop_duplicates("season").head(2).copy()
        openers["home"], openers["away"] = "BOS", "PHI"
        f = build_features(openers.drop(columns=["home_rest_days", "away_rest_days"]))
        p = 1 / (1 + 10 ** (-60 / 400))  # Boston won the first game.
        self.assertEqual(f.elo_diff.iloc[0], 0)
        self.assertAlmostEqual(f.elo_diff.iloc[1], 2 * 20 * (1 - p) * (2 / 3))
        self.assertTrue(f[["home_rest", "away_rest"]].eq(1).all().all())

    def test_order_independence(self):
        pd.testing.assert_frame_equal(build_features(self.games.iloc[::-1]), self.features)

    def test_future_and_current_scores_cannot_change_pregame_features(self):
        g = self.games.copy()
        i = 1230
        scores = ["home_pts", "away_pts"]
        g.loc[i:, scores] = g.loc[i:, scores[::-1]].to_numpy(copy=True)
        altered = build_features(g)
        cols = self.features.columns.difference(self.games.columns)
        pd.testing.assert_frame_equal(altered.loc[:i, cols], self.features.loc[:i, cols])
        self.assertFalse(altered.elo_diff.equals(self.features.elo_diff))

    def test_same_day_cannot_span_train_and_test(self):
        f = self.features
        with self.assertRaisesRegex(ValueError, "strictly precede"):
            predict_fold(f.iloc[:1231], f.iloc[1231:1232])

    def test_forecast_does_not_require_outcomes(self):
        f = self.features
        train, test = f[f.season < 2027], f[f.season == 2027]
        scored, _ = predict_fold(train, test)
        blind, _ = predict_fold(train, test.drop(columns=["home_pts", "away_pts"]))
        cols = ["p_home", "p_elo", "p_rest"]
        pd.testing.assert_frame_equal(scored[cols], blind[cols])
        self.assertTrue(((blind[cols] > 0) & (blind[cols] < 1)).all().all())
        self.assertAlmostEqual(blind.p_home.iloc[0], (train.home_pts > train.away_pts).mean())


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parent
        games = pd.read_csv(cls.root / "data/games.csv", dtype={"game_id": str})
        cls.tables = evaluate(games)
        cls.p = cls.tables["predictions"]

    def test_expanding_folds(self):
        self.assertTrue(self.p.game_id.is_unique)
        self.assertEqual(self.p.groupby("season").size().to_dict(),
                         {2024: 1230, 2025: 1230, 2026: 1230, 2027: 465})
        for y, rows in self.p.groupby("season"):
            prev = self.p.loc[self.p.season < y, "home_win"]
            # 714 home wins in 1,230 games in the initial training year.
            expected = (714 + prev.sum()) / (1230 + len(prev))
            np.testing.assert_allclose(rows.p_home, expected)

    def test_game_weighting_and_partial_season(self):
        complete = self.p[self.p.season < 2027]
        self.assertEqual(len(complete), 3690)
        def loss(p):
            return -np.log(np.where(complete.home_win, p, 1 - p)).mean()
        delta = loss(complete.p_rest) - loss(complete.p_elo)
        comp = self.tables["comparisons"].set_index("season").loc["complete"]
        self.assertEqual(comp.n, len(complete))
        self.assertAlmostEqual(comp.delta_log_loss, delta)
        self.assertLess(comp.ci_low, delta)
        self.assertGreater(comp.ci_high, delta)
        variants = self.tables["sensitivity"].query("season == 'complete'")
        self.assertEqual(len(variants), 7)
        self.assertAlmostEqual(variants.delta_log_loss.iloc[0], delta)

    def test_published_numbers(self):
        for name, actual in self.tables.items():
            with self.subTest(table=name):
                path = self.root / "results" / f"{name}.csv"
                saved = pd.read_csv(path, dtype={"game_id": str})
                for column in ("season", "model", "term", "game_id", "home", "away", "date"):
                    if column in actual:
                        self.assertEqual(saved[column].astype(str).tolist(),
                                         actual[column].astype(str).tolist())
                numeric = actual.select_dtypes("number").columns
                np.testing.assert_allclose(saved[numeric], actual[numeric], rtol=1e-5,
                                           atol=2e-7, equal_nan=True)


if __name__ == "__main__":
    unittest.main()
