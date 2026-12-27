"""Offline unit checks. Examples here are artificial arithmetic, not race data."""
import unittest
import numpy as np
import pandas as pd

if __package__:
    from . import pit
else:
    import pit


class PitTest(unittest.TestCase):
    def test_caution_no_message_gaps(self):
        control = pd.DataFrame({"date": [1, 2, 3, 4], "lap_number": [3, 8, 14, 14],
                                "message": ["SAFETY CAR DEPLOYED", "SAFETY CAR IN THIS LAP",
                                            "VSC DEPLOYED", "VSC ENDING"]})
        self.assertEqual(pit.caution_laps(control), set(range(3, 9)) | {14})
        self.assertEqual(pit.window([3, 4, 6]), "3-4 | 6")

    def test_stints_and_inventory(self):
        # Three eight-lap stints exactly fit. One spare of each type
        # forbids 0-1-1. A used alternate needs age support up to 8.
        plans = list(pit.enumerate_plans(24, (8, 8), 0, 1))
        self.assertEqual({p[3] for p in plans}, {(0, 0, 1), (0, 1, 0)})
        self.assertEqual(plans, list(pit.enumerate_plans(24, (8, 8), 0, 2, 1)))
        used = [p for p in pit.enumerate_plans(24, (8, 9), 0, 2, 1) if p[3] == (0, 1, 1)]
        self.assertEqual({p[5] for p in used}, {(0, 1, 0), (0, 0, 1)})
        self.assertTrue(all(p[4] == (16, 28, 64) for p in used))

    def test_break_even_and_regret(self):
        # Cost per lap is tyre age. Best 12+12 costs 132 before stops,
        # best 8+8+8 costs 84. A 48 s extra stop is break-even.
        plans = list(pit.enumerate_plans(24, (12, 12), 0, 2))
        result = pit.decide(plans, np.array([[0., 1., 1.]]),
                            np.array([47., 48., 51.]), ("MEDIUM", "HARD"))
        self.assertEqual(result["comparison"], "sensitive")
        self.assertEqual(result["crossover_s"], 48.)
        self.assertEqual(result["max_regret_s"], 1.)
        self.assertEqual((result["pit1"], result["pit2"]), (12, ""))


if __name__ == "__main__":
    unittest.main()
