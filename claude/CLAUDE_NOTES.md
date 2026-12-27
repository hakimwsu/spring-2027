# Claude notes

Work in this folder was written by Claude. Nothing outside `claude/` was changed.

## 2026-12-26: both projects, rebuilt

**What was asked:** use Grok's work where it helps, build new files on top of it, and make the project as strong as possible. Then prepare for the 2027 season.

**What was seen first:** Grok's work in the main folders. No other AI's work.

**What was made:** `f1/`, `soccer/`, `README.md`, `PREP.md` and `run_all.py`.

**What was kept from Grok:** the two questions, the Hungary 2025 case, the form of the lap-time model and the definitions of a pass. Its data was checked against a second source and is sound.

**What was changed:** each report ends with a table of the differences.

**Mistakes Claude made and fixed along the way:**

- An early result linked cooler tracks to lower tire wear. It disappeared once more races were added, so it was dropped.
- An early version of the missing-player test found no difference at all between the busiest passer and other regulars. It wrongly counted matches from before a player joined or after he left. The corrected version shows a small gap that could be luck.
- Races were first matched from year to year by name. In 2026 the "Spanish" and "Bahrain" races moved to other tracks, so they are now matched by circuit.
- Some error ranges in the soccer results were too narrow, because each match appears twice in the data. They are now slightly wider.

**Checked:** both analyses were rerun from a fresh copy of the repo and gave the same results. The 2027 update was rehearsed on 2026 races.

**What was used / what was wrong:** (for Hakim to fill in)

## 2026-12-26: browser games

**What was asked:** a soccer passing game with bots, then larger and different games.

**What was made** (each is one HTML file; download it and open it in a browser):

| File | What it is |
| --- | --- |
| `games/passing-game.html` | 10-match soccer season against bots, with pass share per player and a pass network |
| `games/pit-strategy.html` | 40-lap race: choose tires and pit laps, and try to beat the best planned one-stop or two-stop strategy |
| `games/chaos-gp.html` | Arcade racer with traffic, nitro, rain and tire wear |

**Checked:** an automated script played each game to the end in Chromium with no errors. No person has judged the difficulty or feel.

**Limits:** all numbers in the games are invented for play. The tire wear, pit loss and player names are not real data and should not be used in the analysis in `f1-pit-strategy/` or `liga-portugal-passing/`.

**What was used / what was wrong:** (for Hakim to fill in)
