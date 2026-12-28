# Claude notes

Work in this folder was written by Claude. Nothing outside `claude/` was changed.

## 2026-12-28: soccer forecast

**What was asked:** get as much as possible ready before following future games.

**What was made:** `soccer/goals.py`, `soccer/forecast.py` and `soccer/get_odds.py`. The live page now saves a forecast for every Portuguese match before kickoff, as it already did for the NBA.

**What was decided:**

- The settings were chosen on four seasons and tested on the next five, against the bookmakers.
- The test seasons were looked at twice: with a first version, and again after a simpler rule for promoted clubs. Both scored 0.544, and nothing was changed because of the test.
- The forecast is too careful with big favorites. It was left that way, because a fix made after seeing the test would spoil the test.

**Checked:** 3,092 scores and 33 kickoff times agree with a second source. The source gives Santa Clara's home matches in Azores time, an hour behind Lisbon, and the code allows for that. In a replay of a month of daily runs with two days skipped, all 37 matches had a forecast before kickoff, and none changed after it. The ratings and the chances agree with SciPy.

**What was used / what was wrong:** (for Hakim to fill in)

## 2026-12-28: one project per class

**What was asked:** organize the project by class, with score progression for MATH 448, circular wins for MATH 453 and ratings with linear programming for MATH 464. Then do as much as possible while Hakim was away.

**What was made:** `classes/`, with a page, code, charts and practice problems for each class. The daily update refreshes the last part of every page. STAT 443, 512 and 530 were added in the same format, because Hakim wants a head start on the MS in statistics.

**What was decided:**

- The methods are written out by hand, because that is what the classes teach. Each one was then checked against a standard library.
- Every study uses games through December 27, 2026, so the numbers in the text stay true. Newer games only change the daily part.
- Results that did not work out are kept in. The average lead does not predict better than the final score, the linear program does not beat least squares, and no single arena can be shown to be special.
- The altitude question in STAT 512 was written after the list of arenas had been seen. It counts as planned only because thin air was suspected long before, and the page says so.

**Checked:** interpolation and integration against SciPy, graph tools against NetworkX, the simplex method against HiGHS. All agree to rounding error. Every practice answer was worked out in code.

**What was used / what was wrong:** (for Hakim to fill in)

## 2026-12-28: live page and NBA

**What was asked:** cover every Portuguese league match and every NBA game since the project started, run the analysis after games without being asked, and bring everything up to date.

**What was made:** `live/` (a page that updates itself), `nba/` (a ten-season study and the forecast behind the page) and `stats.py` (the regression that the soccer and NBA studies now share).

**What was decided:**

- The project's first commit was on December 25, 2026, so the NBA games start there. Earlier games are only used to rate the teams.
- Gemini already has an Elo forecast for the NBA. This one uses least squares instead, and does about as well. The passing question is new.
- The soccer study stays as it was, with matches through December 22. New matches go on the live page.
- The daily run writes only to the `claude/live` branch, never to `main`.

**Mistakes Claude made and fixed along the way:**

- An early version of the NBA test counted a player twice when he was both the top passer and the top scorer. That hid most of the gap. The report now compares teams where they are two different players, and shows the other versions too.

**Checked:** nothing is missing through December 27. The records of all 30 NBA teams match the standings from another source, and so does the whole Portuguese table: wins, draws, losses, goals and points for all 18 clubs. The scores of the 25 NBA games since the project started were also checked one by one. A replay of December 22 to 28 saved a forecast for every game before tip-off, even with one day skipped, and changed none after the game started. Moving the shared code left every soccer result unchanged.

**What was used / what was wrong:** (for Hakim to fill in)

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
