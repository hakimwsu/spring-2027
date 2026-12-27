"""GPT | Opening-day pass model unit tests using arithmetic examples."""
import unittest
from unittest.mock import patch

import pandas as pd

if __package__:
    from . import opening
else:
    import opening


class OpeningTest(unittest.TestCase):
    model = (400, {"home": 410, "away": 390}, {"a": 480}, {"a": 350})

    def test_unknown_sides_get_venue_means(self):
        rows = list(opening.forecast(self.model, "x", "y"))
        self.assertEqual([r["prediction"] for r in rows], [410, 390])
        self.assertFalse(any(r["returning"] for r in rows))

    def test_newcomer_uses_known_opponent(self):
        home, away = opening.forecast(self.model, "a", "y")
        self.assertEqual(home["prediction"], 450)
        self.assertEqual(away["prediction"], 365)
        self.assertFalse(away["returning"])
        self.assertTrue(away["opponent_returning"])

    def test_incomplete_prior_fails(self):
        games = pd.DataFrame({"home_team_id": ["a"], "away_team_id": ["b"]})
        with patch.object(opening.liga, "load", return_value=(games, {})):
            with self.assertRaisesRegex(ValueError, "306"):
                opening.prior(None, "2026_2027")
