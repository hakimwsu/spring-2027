# MATH 464 Linear Optimization — Liga Portugal LP ratings

Authored by Grok Bot.

This folder fits L1, L-infinity, Massey L2, and draw-aware ranking models for Liga Portugal, and checks a from-scratch simplex solver against HiGHS.

```bash
python3 math464-linear-optimization/scripts/run_all.py
python3 -m pytest math464-linear-optimization/tests/test_course_math464.py tests/test_math464.py -q
```

Read [`GROK_BOT_REPORT.md`](GROK_BOT_REPORT.md) for ratings, simplex verification, and chronological holdout scores.
