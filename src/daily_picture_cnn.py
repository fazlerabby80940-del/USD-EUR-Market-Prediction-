"""Pictures of daily charts, like a TradingView screen of 60 daily candles, and a CNN that says if the next daily candle will be green or red.
Every trading day from 2016 gives one picture per market. Trained on 2016-2021, stopped on 2022, tested on 2023-2026 which it never saw.
Days run from midnight to midnight in London, Monday to Friday. Usage: python src/daily_picture_cnn.py [first training year]"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from torch import nn
ROOT = Path(__file__).resolve().parents[1]; OUT = ROOT / "results/candles"; OUT.mkdir(parents=True, exist_ok=True)
FIRST = int(sys.argv[1]) if len(sys.argv) > 1 else 2016
N, H = 60, 64; torch.set_num_threads(4)
q = pd.read_csv(ROOT / "data/usd_markets_hourly.csv.gz", parse_dates=["time_utc"])
e = pd.read_csv(ROOT.parent / "USDEUR_H1_2010-2026.csv", parse_dates=["time_utc"]); e = e[e.time_utc >= "2023-03-01"].assign(m="EUR", src="new")
q = pd.concat([q[~((q.m == "EUR") & (q.src == "2026"))], e])
q["time_utc"] = pd.to_datetime(q.time_utc, utc=True); q["day"] = q.time_utc.dt.tz_convert("Europe/London").dt.date
q = q[pd.to_datetime(q.day).dt.dayofweek < 5].sort_values("time_utc")
D = q.groupby(["m", "day"]).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"), hours=("open", "size")).reset_index()
D = D[D.hours >= 18]; D["day"] = pd.to_datetime(D.day)


def draw(o, h, l, c):
    """2 x H x 3N: green candles in the first layer, red in the second; body 3 pixels wide, wick in the middle."""
    lo, hi = l.min(), h.max(); s = lambda a: np.rint((a - lo) / max(hi - lo, 1e-9) * (H - 1)).astype(int)
    p = np.zeros((2, H, 3 * N), np.uint8)
    for i in range(N):
        k = 0 if c[i] >= o[i] else 1
        p[k, s(l[i]):s(h[i]) + 1, 3 * i + 1] = 1
        a, b = sorted((s(o[i]), s(c[i]))); p[k, a:b + 1, 3 * i:3 * i + 3] = 1
    return p[:, ::-1].copy()


P, Y, T, M, SAME = [], [], [], [], []
for m, g in D.groupby("m"):
    g = g.reset_index(drop=True); o, h, l, c, d = (g[k].to_numpy() for k in ("open", "high", "low", "close", "day"))
    gap = np.r_[0, np.diff(d).astype("timedelta64[D]").astype(int)]
    for t in range(N - 1, len(g) - 1):
        if d[t].astype("datetime64[Y]").astype(int) + 1970 < FIRST or gap[t - N + 2:t + 2].max() > 5 or c[t + 1] == o[t + 1]:
            continue
        P.append(draw(o[t-N+1:t+1], h[t-N+1:t+1], l[t-N+1:t+1], c[t-N+1:t+1])); Y.append(c[t + 1] > o[t + 1]); T.append(d[t + 1]); M.append(m); SAME.append(c[t] > o[t])
P, Y, T, M, SAME = np.stack(P), np.array(Y, np.float32), pd.to_datetime(np.array(T)), np.array(M), np.array(SAME)
tr, va, te = np.flatnonzero(T.year <= 2021), np.flatnonzero(T.year == 2022), np.flatnonzero(T.year >= 2023)
print("pictures", len(tr), len(va), len(te), "test markets", pd.Series(M[te]).value_counts().to_dict(), flush=True)
np.save(OUT / "daily_picture_example.npy", P[te[-1]])


def net():
    c = lambda a, b, st: [nn.Conv2d(a, b, 3, st, 1, bias=False), nn.BatchNorm2d(b), nn.ReLU()]
    return nn.Sequential(*c(2, 16, (2, 3)), *c(16, 32, 2), *c(32, 64, 2), *c(64, 64, 2), nn.AdaptiveAvgPool2d((2, 4)), nn.Flatten(), nn.Dropout(.5), nn.Linear(512, 1))


def fit(seed):
    torch.manual_seed(seed); rng = np.random.default_rng(seed); f = net(); opt = torch.optim.AdamW(f.parameters(), 5e-4, weight_decay=.05)
    X, best, keep, bad = torch.from_numpy(P), 9, None, 0
    run = lambda idx: torch.cat([f(X[idx[i:i+512]].float()).squeeze(1) for i in range(0, len(idx), 512)])
    for ep in range(60):
        f.train()
        for b in np.array_split(rng.permutation(tr), len(tr) // 128):
            opt.zero_grad(); nn.functional.binary_cross_entropy_with_logits(f(X[b].float()).squeeze(1), torch.tensor(Y[b])).backward(); opt.step()
        f.eval()
        with torch.no_grad(): v = nn.functional.binary_cross_entropy_with_logits(run(va), torch.tensor(Y[va])).item()
        if v < best - 1e-4: best, keep, bad = v, {k: x.clone() for k, x in f.state_dict().items()}, 0
        else: bad += 1
        if bad >= 8: break
    f.load_state_dict(keep); f.eval()
    with torch.no_grad(): return torch.sigmoid(run(np.arange(len(P)))).numpy(), ep


pr = []
for s in range(5):
    p, ep = fit(s); pr.append(p); print(" network", s + 1, "stopped after", ep + 1, "rounds", flush=True)
pr = np.mean(pr, 0); rows = []; rng = np.random.default_rng(0)
def ci(ok):
    b = [ok[rng.integers(0, len(ok), len(ok))].mean() for _ in range(2000)]; return np.quantile(b, [.025, .975])
for name, idx in (("2022 (check)", va), ("2023-2026 (test)", te)):
    conf = np.abs(pr - .5)
    for top in (100, 20):
        cut = np.quantile(conf[va], 1 - top / 100); k = idx[conf[idx] >= cut]; ok = (pr[k] > .5) == Y[k]; lo, hi = ci(ok)
        rows.append([name, f"surest {top}%", len(k), ok.mean(), lo, hi, (pr[k] > .5).mean()])
    for b, guess in (("same colour as today", SAME[idx]), ("always green", np.ones(len(idx), bool))):
        rows.append([name, b, len(idx), (guess == Y[idx]).mean(), np.nan, np.nan, guess.mean()])
R = pd.DataFrame(rows, columns=["period", "rule", "days", "right", "lo95", "hi95", "says_green"]); R.round(4).to_csv(OUT / f"daily_picture_cnn_from{FIRST}.csv", index=False)
print(R.round(3).to_string())
k = te; print("test by market:", pd.DataFrame(dict(m=M[k], ok=(pr[k] > .5) == Y[k])).groupby("m").ok.agg(["mean", "size"]).round(3).to_dict())
