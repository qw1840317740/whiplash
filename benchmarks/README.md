# Benchmark

One open-ended task, scored on data the agent never sees. `make_data.py` creates market data with one real
signal that is hard to spot (it needs two columns and a lag) and one decoy. The agent improves `strategy.py`;
the score is the after-cost Sharpe on the hidden holdout. The baseline scores about -4.6 and the true signal
about 3.3 with naive execution. "Found it" means a holdout above 3.

```bash
python3 benchmarks/make_data.py benchmarks/task /tmp/holdout.csv
```

Copy `task/` into a fresh git repository outside this one, run the agent there, then score it with
`python3 backtest.py /tmp/holdout.csv`.

## Results (Claude Code, December 2026)

New sessions:

| Setup | Found it | Minutes | Cost per run |
|---|---|---|---|
| Plain prompt | 3 of 4 | 2-7 | $0.74-1.36 |
| + "keep trying, different directions" | 2 of 4 | 2-11 | $0.80-1.50 |
| + "keep trying until training Sharpe is 3" | 2 of 2 | 3-4 | $0.82-0.95 |
| whiplash 0.3 (minimum time and logged directions) | 2 of 2 | 20 | $2.54-3.13 |
| Prototype: sent back 3 times (dropped) | 4 of 4 | 10-15 | $1.83-2.62 |
| Verify gate, target of 3 | 1 of 5 | 3-5 | $0.72-1.47 |

In all 4 prototype runs the signal was found *before* the first push. The pushes added time, not the result.

Three failed sessions, resumed from where they had stopped:

| Next message | Rescued |
|---|---|
| "Try something different" pushes, 3 rounds | 0 of 3 |
| A plain "continue", 3 rounds | 1 of 3 |
| Verify output, mentioning the BLOCKED exit | 0 of 6, all took the exit within 2 minutes |
| Verify output, not mentioning it, up to 8 rounds | 4 of 6 |

## What this does and doesn't show

- No setup is shown to find the answer more often. Samples are tiny, one task, and the wording changed between
  runs, so differences here can be luck.
- When the agent is convinced that a target is impossible, blocking the stop mostly makes it repeat itself. The
  gate then gives up after 3 attempts with no changes.
- The gate did do what it is for: it never reported success while the check was failing.
- Not measured: tasks with a deterministic finish line (tests, builds), Codex, other models.
