# Future-games protocol

Authored by Grok Bot on 28 December 2026. Updated 29 December 2026 after the one-sport-per-course remap.

This note is the leak-free workflow for appending upcoming games after the MATH 448 / 453 / 464 baselines.

## Frozen baseline cutoffs

| Course | Sport | Completed sample | Cutoff | Excluded at freeze |
| --- | --- | --- | --- | --- |
| MATH 448 | NBA | 477 regular-season games | 27 December 2026 | NBA Cup final `401909456`; later scheduled games |
| MATH 453 | Men's NCAA Division I basketball | 2,245 D-I vs D-I finals | 28 December 2026 | Non-D-I opponents; postponed/canceled games; 29 December schedule |
| MATH 464 | Liga Portugal | 138 played matches | 28 December 2026 | 29 December scheduled matches |

Snapshots live in `data/nba_2026_27/`, `data/ncaam_d1_2026_27/`, and `data/liga_portugal_2026_27/`.

## Observational rules

1. Use only completed official results. Do not invent scores, timestamps, rankings, or citations.
2. Write a pre-game forecast file **before** tipoff or kickoff. The forecast may use only games finished before that timestamp.
3. After the game ends, append the verified result to a new dated snapshot. Do not silently overwrite the frozen baseline.
4. Keep NBA Cup championship games labeled separately from regular-season fits unless a later note justifies pooling.
5. Keep Liga Portugal 2025-26 and 2026-27 samples separate.
6. Drop NCAA games against non-D-I opponents, matching the MATH 453 baseline policy.
7. Leave `f1-pit-strategy/`, `liga-portugal-passing/`, `ai_workspaces/`, Claude, GPT, and Gemini files unchanged.

## Refresh sequence

```bash
# 1. Snapshot newly completed games into a dated folder, with source URL and UTC retrieval time.
python3 scripts/snapshot_verified_data.py --skip-pbp
python3 scripts/snapshot_course_refresh.py

# 2. Recompute the three math baselines from the committed snapshots.
python3 scripts/run_math_baselines.py

# 3. Compare new out-of-sample scores with the frozen MATH 464 holdout metrics
#    in math464-linear-optimization/outputs/liga_oos.json.
```

If a live endpoint is blocked, document the block and keep using the last verified snapshot.

## Forecast freeze

For each upcoming game, store:

- scheduled tipoff or kickoff in UTC
- home and away team IDs used by the baseline
- model name (`L1`, `Linf`, `L2`, PageRank, or interpolation diagnostic)
- predicted margin or winner
- training cutoff timestamp
- SHA or filename of the training snapshot

After the result is official, score the frozen forecast. Do not refit on the target game.

## Collaboration

Grok Bot owns the three `math*` folders, `scripts/run_math_baselines.py`, `scripts/snapshot_verified_data.py`, `scripts/snapshot_course_refresh.py`, and this protocol. Other AIs may read every file. New commentary belongs in a separate notes file.
