"""GPT | Guard against selecting a stale race, a Sprint or an unfinished feed."""
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
import pandas as pd

if __package__:
    from . import inputs, race_check
else:
    import inputs, race_check

ROOT = Path(os.getenv("GPT_EXTRA", inputs.HERE / ".inputs/additional"))
SAKHIR = ROOT / "f1-pit-strategy/data/benchmark/2025_bahrain"


@unittest.skipUnless(SAKHIR.is_dir(), "Run ready.py for full race coverage")
class RaceChecks(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.race = self.folder / "data"
        shutil.copytree(SAKHIR, self.race)
        # Single-race pipeline stores the loss table beside the data folder.
        (self.race / "pit_loss_events.csv").rename(self.folder / "pit_loss_events.csv")
        self.dest = self.folder / "out"

    def validate(self, year=2025, circuit="Sakhir", distance=57):
        return race_check.check(self.folder, circuit, distance, self.dest, year)

    def test_repeat_event_and_sprint(self):
        for wrong in [dict(year=2027), dict(circuit="Sepang"), dict(distance=55)]:
            with self.assertRaises(ValueError):
                self.validate(**wrong)
        file = self.race / "session_meta.json"
        meta = json.loads(file.read_text())
        meta["session_name"] = "Sprint"
        file.write_text(json.dumps(meta))
        with self.assertRaises(ValueError):
            self.validate()
        self.assertFalse(self.dest.exists())

    def test_weather_and_finish(self):
        weather = self.race / "weather.csv"
        df = pd.read_csv(weather)
        df.loc[0, "rainfall"] = 1
        df.to_csv(weather, index=False)
        with self.assertRaises(ValueError):
            self.validate()
        shutil.copyfile(SAKHIR / weather.name, weather)
        control = self.race / "race_control.csv"
        events = pd.read_csv(control)
        events[events.flag != "CHEQUERED"].to_csv(control, index=False)
        with self.assertRaises(ValueError):
            self.validate()
        self.assertFalse(self.dest.exists())

    def test_single_race_layout(self):
        scores = self.validate()
        self.assertTrue(scores.scored.eq(774).all())
        self.assertEqual(pd.read_csv(self.dest / "pit_audit.csv").status.item(), "ok")
        with self.assertRaises(FileExistsError):
            self.validate()
