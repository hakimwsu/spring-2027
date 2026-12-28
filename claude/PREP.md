# Preparation checklist

## What runs by itself

`live/update.py` runs once a day. It adds new NBA games and Portuguese league matches, saves the next NBA forecasts, and picks up each Formula 1 race once the season opens on 14 March 2027. The F1 forecast is frozen in `f1/results/forecast_2027.csv`, so there is nothing to rebuild before then.

Two things still need a person:

| When | What to do |
| --- | --- |
| After the Hungarian race on 1 August | Compare it with the four Hungarian races in the F1 report |
| When the Portuguese season ends in May | Run `soccer/get_data.py`, then `soccer/analyze.py`, to finish the 2026-27 check |

The F1 update was rehearsed on 2026 races and the NBA one on last week's games. Either could still break if a data source changes its format.

## Only Hakim can do these

- [ ] Check what the course allows. This work was written by an AI, and the notes say so.
- [ ] Rewrite the main findings in your own words.
- [ ] Make one decision of your own and defend it, such as a different way to handle traffic or to define the top passer.

## Be ready to explain

**Why not just average the lap times?** Cars get faster as fuel burns off and slower as tires wear. In Hungary the two nearly cancel, so the raw average looks flat.

**Where do the cut-offs 2, 6 and 12 come from?** With k stops the cost is S/(k+1) + k. Set the cost of k stops equal to the cost of k+1 stops and solve. You get S = (k+1)(k+2).

**Why resample drivers and not laps?** One driver's laps are related, so treating them as separate evidence makes the answer look more certain than it is.

**Why does tire wear hold steady in the model when tires really fall off a cliff?** A curved line was tested on held-out stints and predicted no better. Teams usually stop before the cliff.

**What is Simpson's paradox here?** Better clubs pass more, so passing and winning rise together across clubs. Within a club, passing goes up when it is losing, so the link flips.

**Why compare a club with itself?** It removes everything that stays the same about the club, such as its budget, coach and squad.

**Does losing the top passer matter or not?** In soccer it costs about 0.19 points a match, against 0.13 for another regular, and the gap could be luck. In the NBA it costs 2.2 points on the scoreboard against 1.4, and most versions of the test say that gap is real.

**Why use QR for the NBA ratings?** There are far more games than teams, so no ratings fit every score. Least squares picks the closest fit. QR turns that into a triangular system that is easy to solve, and new games can be added without starting over.

**Why does the NBA forecast get a third of its games wrong?** A typical game lands 11 points away from what was expected, and about half of all games are decided by less than that. Always picking the home team is right only 55.5% of the time.

**What is the weakest part?** For F1, drivers save their tires, so true wear is hidden. For soccer and the NBA, players do not miss games at random.
