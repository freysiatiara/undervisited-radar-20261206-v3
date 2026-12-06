#!/usr/bin/env python3
"""Undervisited Radar v3 — rank the next Roblox breakout.

Reads one JSON snapshot of game records and writes a ranked shortlist of at
most 10 game ids (under 25,000 total visits) expected to pass 100,000 visits
within the 30 days after the snapshot, likeliest first.

Method: a logistic P(breakout) ranker fitted from scratch on the 12 public
practice snapshots (68 breakouts vs 2,257 non-breakouts, positives
up-weighted x3, L2 = 2.5). Features per game, all from the snapshot itself:

  - log-slopes of log daily visits: whole window, last 7 days, nonzero days
  - log ratios: second half vs first half, last 3 days vs previous 3,
    last day vs recent mean, last-3 mean vs last-7 mean
  - level: log of last-7 mean, last-3 mean, total visits, last day
  - staying power: favorites share (winsorized at 0.08) and average
    session length (winsorized at 25 min), plus their product
  - history: log days since release, count of nonzero days, fraction of
    day-over-day increases, launch flag (<= 4 nonzero days)
  - reachability: 30-day log-linear projection from the last-3 level at
    the 7-day slope (capped at 500,000), and days of headroom to 100k
  - shape: recent acceleration, last-3 slope, slope x history

Two filters run before ranking: a spike filter drops games whose one big
day has already faded (an isolated peak, or a last day that is most of the
14-day total), and a week gate answers an empty list when the platform is
cold — the median last-week / first-week daily ratio of the established
(>= 25,000 visits) games at or below 0.865 means no week like it ever
broke a game out in practice. Otherwise the list holds the games whose
fitted probability clears 0.42, at most 10, likeliest first.

Standard library only, deterministic, no network, no randomness.

Usage:
  python3 main.py <snapshot.in> <answer.out>
  python3 main.py            (reads /input/*.in, writes /output/*.out;
                              falls back to stdin -> stdout)
"""

import glob
import json
import math
import os
import sys

# Fitted weights: logistic regression on the 12 public practice snapshots.
# Order matches FEATURES below; MU/SD standardize each feature.
FEATURES = [
    "s14", "s7", "snz", "ratio", "l3r", "last1", "logm7", "logm3",
    "logvis", "fav", "sess", "logage", "hist", "cons", "proj",
    "head", "favsess", "loglast", "accel", "s3", "m3m7", "launch",
    "s7hist",
]
W = [
    0.017080, -0.118565, 0.691711, 0.510913, -0.978755, 0.813507,
    0.303524, 0.258309, 0.150324, 0.663141, 0.363178, -0.279452,
    1.032009, 0.321610, 1.185374, -0.194255, -0.133210, 0.450075,
    -0.174716, -0.726703, -0.108155, 0.581285, -0.499557,
]
B = -4.487339
MU = [
    0.143999, 0.155091, 0.031447, 0.777647, 0.432245, 0.215239,
    4.446079, 4.645741, 7.919379, 0.048728, 13.299369, 3.632510,
    11.743380, 0.504573, 10.197845, 6.809003, 0.862716, 4.663596,
    0.076484, 0.064122, 0.197657, 0.146280, 0.071981,
]
SD = [
    0.197153, 0.234033, 0.085835, 0.991151, 0.710941, 0.393670,
    1.565065, 1.675758, 1.297949, 0.022091, 6.654827, 1.606329,
    4.126664, 0.188538, 2.176812, 1.702317, 0.837564, 1.690528,
    0.257680, 0.253780, 0.295714, 0.353387, 0.111141,
]

WEEK_GATE = 0.865
MIN_PROB = 0.42
MAX_PICKS = 10


def clip(x, lo, hi):
    return lo if x < lo else (hi if x > hi else x)


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def log_slope(xs, ys):
    """Least-squares slope of ys on xs (both plain lists, len >= 2)."""
    n = len(xs)
    if n < 2:
        return 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den


def game_features(g):
    """Return (feature dict, is_spike). Raises on a malformed game row."""
    d = g["daily_visits"]
    if not isinstance(d, list) or not d:
        raise ValueError("no daily visits")
    d = [float(x) for x in d]
    n = len(d)
    visits = float(g["visits"])
    fav_raw = float(g["favorites"]) / max(1.0, visits)
    sess_raw = float(g["avg_session_min"])
    m7 = mean(d[-7:])
    m0 = mean(d[:7])
    m3 = mean(d[-3:])
    mprev = mean(d[-6:-3]) if n >= 6 else m0
    logs = [math.log(x + 1.0) for x in d]
    s14 = log_slope(list(range(n)), logs)
    s7 = log_slope(list(range(7)), [math.log(x + 1.0) for x in d[-7:]])
    nz_idx = [i for i, x in enumerate(d) if x > 0]
    if len(nz_idx) >= 2:
        snz = log_slope(nz_idx, [math.log(d[i] + 1.0) for i in nz_idx])
    else:
        snz = 0.0
    s_first = (
        log_slope(list(range(7)), [math.log(x + 1.0) for x in d[:7]])
        if n >= 7
        else 0.0
    )
    s3 = log_slope(list(range(3)), [math.log(x + 1.0) for x in d[-3:]])
    inc = 0
    tot = 0
    for a, b in zip(d, d[1:]):
        if a > 0 and b > 0:
            tot += 1
            if b > a:
                inc += 1
    cons = inc / tot if tot else 0.0
    hist = len(nz_idx)
    mxd = max(d)
    spike = bool(mxd > 0 and d.index(mxd) < n - 3 and m3 < 0.6 * mxd)
    spike2 = bool(mxd > 0 and d[-1] > 0.6 * sum(d))
    # 30-day projection from the last-3 level at the 7-day slope.
    s = max(0.0, min(0.30, s7))
    proj = visits + sum(m3 * math.exp(s * k) for k in range(1, 31))
    head = (100000.0 - visits) / max(1.0, m3)
    fav = min(fav_raw, 0.08)
    sess = min(sess_raw, 25.0)
    f = {
        "s14": clip(s14, -0.2, 0.6),
        "s7": clip(s7, -0.2, 0.6),
        "snz": clip(snz, -0.2, 0.6),
        "ratio": clip(math.log((m7 + 1.0) / (m0 + 1.0)), -1.0, 2.5),
        "l3r": clip(math.log((m3 + 1.0) / (mprev + 1.0)), -1.0, 2.0),
        "last1": clip(math.log((d[-1] + 1.0) / (m7 + 1.0)), -1.5, 1.5),
        "logm7": math.log(max(1.0, m7)),
        "logm3": math.log(max(1.0, m3)),
        "logvis": math.log(max(1.0, visits)),
        "fav": fav,
        "sess": sess,
        "logage": math.log(max(1.0, float(g["days_since_release"]))),
        "hist": float(hist),
        "cons": cons,
        "proj": math.log(max(1.0, min(proj, 500000.0))),
        "head": math.log(max(1.0, head)),
        "favsess": fav_raw * sess_raw,
        "loglast": math.log(max(1.0, d[-1])),
        "accel": clip(s7 - s_first, -0.5, 0.5),
        "s3": clip(s3, -0.5, 0.8),
        "m3m7": clip(math.log((m3 + 1.0) / (m7 + 1.0)), -1.0, 1.5),
        "launch": 1.0 if hist <= 4 else 0.0,
        "s7hist": clip(s7, -0.2, 0.6) * min(hist, 14) / 14.0,
    }
    return f, (spike or spike2)


def predict_prob(f):
    z = B
    for w, name, mu, sd in zip(W, FEATURES, MU, SD):
        z += w * (f[name] - mu) / sd
    if z > 30.0:
        return 1.0
    if z < -30.0:
        return 0.0
    return 1.0 / (1.0 + math.exp(-z))


def week_strength(games):
    """Median last-week / first-week ratio over established games."""
    ratios = []
    for g in games:
        try:
            if float(g["visits"]) < 25000:
                continue
            d = [float(x) for x in g["daily_visits"]]
        except (KeyError, TypeError, ValueError):
            continue
        if not d:
            continue
        ratios.append(sum(d[-7:]) / max(1.0, sum(d[:7])))
    if not ratios:
        return 1.0
    ratios.sort()
    m = len(ratios) // 2
    if len(ratios) % 2:
        return ratios[m]
    return (ratios[m - 1] + ratios[m]) / 2.0


def rank(snapshot):
    games = snapshot.get("games") if isinstance(snapshot, dict) else None
    if not isinstance(games, list):
        return []
    if week_strength(games) <= WEEK_GATE:
        return []
    scored = []
    for g in games:
        try:
            if not isinstance(g, dict):
                continue
            if float(g["visits"]) >= 25000:
                continue
            gid = g["id"]
            if not isinstance(gid, str):
                continue
            f, spike = game_features(g)
        except (KeyError, TypeError, ValueError):
            continue
        if spike:
            continue
        scored.append((predict_prob(f), gid))
    scored.sort(key=lambda t: (-t[0], t[1]))
    strong = [gid for p, gid in scored if p >= MIN_PROB]
    return [gid for p, gid in scored[: min(MAX_PICKS, len(strong))]]


def answer_text(snapshot):
    return json.dumps({"ranked": rank(snapshot)}, separators=(",", ":"))


def run_one(in_path, out_path):
    try:
        with open(in_path, "r", encoding="utf-8") as fh:
            snapshot = json.load(fh)
    except (OSError, ValueError):
        snapshot = None
    text = answer_text(snapshot) if snapshot is not None else '{"ranked": []}'
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(text + "\n")


def main(argv):
    if len(argv) >= 3:
        run_one(argv[1], argv[2])
        return 0
    in_dir = "/input"
    out_dir = "/output"
    inputs = sorted(glob.glob(os.path.join(in_dir, "*.in")))
    if inputs:
        os.makedirs(out_dir, exist_ok=True)
        for in_path in inputs:
            base = os.path.splitext(os.path.basename(in_path))[0]
            run_one(in_path, os.path.join(out_dir, base + ".out"))
        return 0
    data = sys.stdin.read()
    try:
        snapshot = json.loads(data) if data.strip() else None
    except ValueError:
        snapshot = None
    sys.stdout.write(
        (answer_text(snapshot) if snapshot is not None else '{"ranked": []}')
        + "\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
