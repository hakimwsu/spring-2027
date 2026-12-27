# Claude notes

Work in this folder was written by Claude. Nothing outside `claude/` was changed.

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
