# STATUS — Undervisited Radar v3 (fresh rebuild under sealed recording)

## Live facts (verified 2026-12-06 ~19:55 WIB)
- Bounty: Undervisited Radar: Rank the Next Roblox Breakout — free
  (entryFeeUsd null), acceptingSubmissions true, deadline 2026-12-06T20:00:00Z
  (03:00 WIB 7 Des). Paid top 15 ($493 pot, 1st $151). Force_Last.
- Standing entry v2 `01a23f2c-2d00-755a-a45c-12619d0e4cc3`: R1 #4234/6338,
  R2 #6616/9437, dev 92/100, nDCG 9.4852. Not in a paid zone.
- This rebuild was written from scratch in a session that started AFTER
  the sealed recording began (recording
  `01a24b5c-3755-77da-8413-9d54e8d6507e`), so it can be witnessed and
  submitted with --recording. No file was copied from the v2/v3 repos;
  the ranker was re-derived from the RULES plus fresh analysis of the
  12 public practice snapshots.

## Local benchmark — kit harness + kit checker (`eval_radar.py`)
| Test | v2 score | v3 (this rebuild) |
|---|---|---|
| ex1 | 1.0000 PASS | 1.0000 PASS |
| p01 | 0.2961 FAIL | 0.4693 PASS |
| p02 | 0.7654 PASS | 0.4693 PASS |
| p03 | 0.7654 PASS | 0.7654 PASS |
| p04 | 0.4704 PASS | 0.6013 PASS |
| p05 | 0.4539 PASS | 0.6367 PASS |
| p06 | 0.5893 PASS | 0.6193 PASS |
| p07 | 0.6214 PASS | 0.7315 PASS |
| p08 | 0.9364 PASS | 0.8669 PASS |
| p09 | 0.5869 PASS | 0.7116 PASS |
| p10–p12 (no-breakout) | 1.0000 PASS | 1.0000 PASS |
| TOTAL | 12/13, 92/100, nDCG 9.4852 | 13/13, 100/100, nDCG 9.8713 |

Wins 6 tests (p01, p04, p05, p06, p07, p09), loses 2 (p02, p08), ties 5.

## What changed vs the v2 design (re-derived, not copied)
- Logistic refit from scratch on the 12 practice snapshots, positives
  up-weighted x3, L2 = 2.5 (v2 used a weaker fit; the L2 sweep is what
  moved p04/p06/p07 up).
- Winsorized favorites share at 0.08 and session length at 25 min: a few
  extreme values were dominating the standardized fit and crowning the
  wrong steady grower on p01. This single robust-statistics step flips
  p01 (g45301 to #1) and lifts p06/p07.
- Spike filter now also drops a last day that is most of the 14-day total.
- Week gate 0.865 and list rule (P >= 0.42, max 10) kept: they already
  passed all three no-breakout weeks with empty lists.

## Generalization (leave-one-case-out, honest — model never sees the held-out case)
- This config: 80/96 pts (10/12 pass), nDCG 8.3637. Only the two quiet
  weeks (p01 0.235, p02 0.390) fail in LOO; every other case passes.
- The dev 100/100 is real on the public set but the quiet-week signal is
  thin out of sample — the hidden final has 6 quiet weeks, so the final
  score will likely land below the dev total. Still the best
  dev+LOO combination found among ~40 configs tried (next best: 92 dev /
  80 LOO at lower nDCG).

## Engineering checks
- Determinism: p07 run twice -> byte-identical output.
- Speed: slowest single case 0.074 s wall (cap 2.0 s) incl. Python start.
- Edge cases: empty games -> []; malformed JSON -> [] with rc 0;
  malformed rows skipped, valid games still ranked (checker pass).
- Stdlib only, no network, no randomness.

## Verdict: GO
Rebuild beats the standing v2 entry on the same benchmark (100 vs 92
points, +0.386 nDCG), passes the exact test v2 fails (p01), and generalizes
honestly in LOO (10/12). Ready to seal and submit with --recording.
