# Preparation checklist

## When the other AIs finish

Give each one the same two questions, and don't show it this folder first. Then compare:

| | Grok | GPT | Claude |
| --- | --- | --- | --- |
| Is the data real and checked against a second source? | | | |
| Does the code run again and give the same answer? | | | |
| Does it say how sure it is? | | | |
| Did it test itself on data it had not seen? | | | |
| What did it get wrong? | | | |
| What will the final version keep? | | | |

Hakim should fill this in. Claude is one of the entries, so it should not be the judge.

After that, build one combined version with the best parts of each and the known mistakes fixed.

## When the 2027 season starts

| When | What to do |
| --- | --- |
| Before 14 March 2027 | Nothing to rebuild. The forecast is frozen in `f1/results/forecast_2027.csv` |
| After the Bahrain race on 14 March | Run `python claude/f1/season_2027.py update` |
| After every race | Run it again. It adds new races and scores the forecast |
| After the Hungarian race on 1 August | Compare it with the four Hungarian races in the report |
| When the Portuguese season ends in May | Run `soccer/get_data.py`, then `soccer/analyze.py`, to finish the 2026-27 check |

The update was rehearsed on 2026 races and worked. It could still break if the data source changes its format.

## Only Hakim can do these

- [ ] Check what the course allows. This work was written by an AI, and the notes say so.
- [ ] Rewrite the main findings in your own words.
- [ ] Make one decision of your own and defend it, such as a different way to handle traffic or to define the top passer.
- [ ] Fill in the comparison table above.

## Be ready to explain

**Why not just average the lap times?** Cars get faster as fuel burns off and slower as tires wear. In Hungary the two nearly cancel, so the raw average looks flat.

**Where do the cut-offs 2, 6 and 12 come from?** With k stops the cost is S/(k+1) + k. Set the cost of k stops equal to the cost of k+1 stops and solve. You get S = (k+1)(k+2).

**Why resample drivers and not laps?** One driver's laps are related, so treating them as separate evidence makes the answer look more certain than it is.

**Why does tire wear hold steady in the model when tires really fall off a cliff?** A curved line was tested on held-out stints and predicted no better. Teams usually stop before the cliff.

**What is Simpson's paradox here?** Better clubs pass more, so passing and winning rise together across clubs. Within a club, passing goes up when it is losing, so the link flips.

**Why compare a club with itself?** It removes everything that stays the same about the club, such as its budget, coach and squad.

**Does losing the top passer matter or not?** It costs about 0.19 points a match. Losing another regular costs about 0.13. The gap could be luck.

**What is the weakest part?** For F1, drivers save their tires, so true wear is hidden. For soccer, players do not miss matches at random.
