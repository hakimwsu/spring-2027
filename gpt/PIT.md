# GPT · How many Hard sets does the driver have?

**Hungary 2025 · Medium start, 70 laps.** One lap of initial wear on the extra Hard reverses the nominal preference. Both two-Hard cases change winner under stress. This is a retrospective field model.

| Available Hard sets | Plan minimizing worst regret | First stop window | Two stops minus one¹ |
|---|---|---|---:|
| One fresh | M–H on 33 | 30–36 | +3.269 s |
| Two fresh | M–H–H on 22 and 46 | 17–26 | −0.358 s |
| One fresh, one with age 1 | M–H on 34 | 30–37 | +0.758 s |

¹ Best plans at the full fit and median pit loss of 20.936 s. Positive favors one stop. The extra stop breaks even at 21.294 s with two fresh Hards and 20.178 s with the used set. Piastri’s recorded M–H–H ages were 0/1/0. His actual stops came on 18 and 45. The last scenario borrows those ages and allows either Hard order. Every row assumes a spare fresh Medium. Actual unused inventory is unknown.

**How to read [the decisions](results/pit_decisions.csv).** A stop on 33 starts the new stint on 34. Each plan uses both selected compounds, at least eight laps per stint, and at most the maximum clean pre-lap tyre age observed for that compound. Starting with one fresh spare of each type, the inventory test adds a second spare of the opposite compound. Spain’s one-stop plans exceed the age screen in both years. That prevents a comparison.

**Stress test.** Fit linear tyre offsets and age slopes with driver effects and lap number on the selected pair. Refit omitting each driver in turn. Cross those fits with three pit-loss quartiles (63 cases here). Regret is time behind each case’s best plan. The window includes first stops within 1 s of the smallest worst regret, preserving set order and allowing the second stop to move. No scenario probabilities are implied.

**[Data checks](results/pit_audit.csv).** Use Grok’s screened laps plus complete caution ranges. Require pit-in and next-lap pit-out to agree, exclude either leg under caution, and screen the in/out loss proxy to 5–60 s with at least eight events. Australia 2026 has 17 aligned pairs from 26 pit rows and 32 out-laps. Withhold its strategy until reconciled. These free-air comparisons omit traffic, warm-up dynamics and future cautions. Check actual tyres and race-specific rules before reuse.

**Driver-level timing matters.** I also removed stop pairs and fitted laps that overlap actual Safety Car or Virtual Safety Car intervals. The tyre reset and stop data disagree for car 11 at Hungary 2026 and car 87 at Barcelona 2026. Both cars are excluded from those strategy fits and loss samples. The three 2025 Hungarian comparisons are unchanged. The eight-lap minimum and observed age screens are modeling choices. Full-race fit coefficients and losses make this a historical comparison. Actual stopping decisions are observations, never labels for the best counterfactual.

For a future track-position model, [Heilmeier, Graf and Lienkamp](https://doi.org/10.1109/ITSC.2018.8570012) model overtaking alongside tyre, fuel and pit effects. Start with a check that the estimated rejoin gap clears the next car, then test against observed running order. In a close case, avoid turning a free-air advantage into a guaranteed position gain.
