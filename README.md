# Undervisited Radar v3

Rank the next Roblox breakout: read one JSON snapshot of game records and
write a ranked shortlist of at most 10 game ids (under 25,000 total visits)
expected to pass 100,000 visits within the 30 days after the snapshot,
likeliest first.

## Method

A logistic ranker P(breakout), fitted from scratch on the 12 public practice
snapshots (68 breakouts vs 2,257 non-breakouts, positives upweighted x3,
L2 = 2.5). Features per game, all from the snapshot itself: log-slopes of
log daily visits (whole window, last 7 days, nonzero days only), log ratios
(second half vs first half, last 3 vs previous 3, last day vs recent mean,
last-3 mean vs last-7 mean), level (last-7 mean, last-3 mean, total visits,
last day), staying power (favorites share winsorized at 0.08, average
session length winsorized at 25 min, and their product), history (log days
since release, count of nonzero days, fraction of day-over-day increases,
launch flag), reachability (30-day log-linear projection from the last-3
level at the 7-day slope, capped at 500,000; days of headroom to 100k), and
shape (recent acceleration, last-3 slope, slope x history).

Two filters run before ranking. A spike filter drops games whose one big day
has already faded (an isolated peak, or a last day that is most of the
14-day total). A week gate answers an empty list when the platform is cold:
the median last-week / first-week daily ratio of the established (>= 25,000
visits) games at or below 0.865 means no week like it ever broke a game out
in practice. Otherwise the list holds the games whose fitted probability
clears 0.42, at most 10, likeliest first.

## Local benchmark (kit harness + kit checker, same arithmetic as dev)

| Test | Score | Bar | Result |
|---|---|---|---|
| ex1 | 1.0000 | 1.0 | PASS |
| p01 | 0.4693 | 0.4 | PASS |
| p02 | 0.4693 | 0.4 | PASS |
| p03 | 0.7654 | 0.4 | PASS |
| p04 | 0.6013 | 0.4 | PASS |
| p05 | 0.6367 | 0.4 | PASS |
| p06 | 0.6193 | 0.4 | PASS |
| p07 | 0.7315 | 0.4 | PASS |
| p08 | 0.8669 | 0.4 | PASS |
| p09 | 0.7116 | 0.4 | PASS |
| p10–p12 (no-breakout) | 1.0000 | 0.4 | PASS |
| **TOTAL** | **13/13, 100/100 pts, nDCG 9.8713** | | |

Honest generalization check (leave-one-case-out, model never sees the
held-out case): 80/96 pts, nDCG 8.3637 — the two quiet weeks (p01, p02)
are the hard cases out of sample. The standing v2 entry scored 92/100
dev (nDCG 9.4852); this rebuild beats it on dev points and nDCG.

## Run

```
python3 main.py <snapshot.in> <answer.out>
python3 main.py            # /input/*.in -> /output/*.out, else stdin -> stdout
```

Standard library only, deterministic (byte-identical repeat runs), slowest
public case 0.074 s against the 2-second cap. Empty games, malformed JSON,
and malformed rows all answer `{"ranked": []}` (or skip the bad row) with
exit code 0.

- Bounty: https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4
- [![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
- [![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/freysiatiara/undervisited-radar-20261206-v3/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
- [![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/freysiatiara/undervisited-radar-20261206-v3/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
