"""A CNN that looks at pictures of the candles (1 hour, 4 hours and 1 day), alone and together with pressure, support and resistance, patterns and the clock.
It says two things after every hour: the direction of the next 4 and 24 hours, and how much the next hour and the next 4 hours move.
Trained on 2007-2019, stopped on 2020-2021, tested on later prices it never saw. Entry at the next open. Entries are between 01:00 and 16:00 London, because bid prices jump with the spread around the New York close.
Usage: python src/candle_cnn.py USDEUR_H1_2010-2026.csv [seconds for each network]"""
import sys
import time
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from torch import nn
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "live"))
import pulse as pu
from markets import MARKETS
BUDGET = float(sys.argv[2]) if len(sys.argv) > 2 else 600
torch.set_num_threads(2)
HZ = (4, 24)


class Net(nn.Module):
    def __init__(s, nf, pics, nums):
        super().__init__()
        s.pics, s.nums = pics, nums
        if pics:
            L = []
            for a, b, st in ((3, 16, (2, 3)), (16, 32, (2, 2)), (32, 64, (2, 2)), (64, 64, (2, 2))):
                L += [nn.Conv2d(a, b, (5, 3) if a == 3 else 3, st, padding=(2, 0) if a == 3 else 1, bias=False), nn.BatchNorm2d(b), nn.ReLU()]
            s.cnn, s.drop = nn.Sequential(*L), nn.Dropout(.5)
            s.emb = nn.Linear(64 * 3 * 6, 32)
        if nums:
            s.mlp = nn.Sequential(nn.Linear(nf, 64), nn.ReLU(), nn.Dropout(.3), nn.Linear(64, 32), nn.ReLU())
        s.out = nn.Linear(32 * (pics + nums), 4)

    def forward(s, p, x):
        z = []
        if s.pics:
            z.append(torch.relu(s.emb(s.drop(s.cnn((p - .1).contiguous(memory_format=torch.channels_last)).flatten(1)))))
        if s.nums:
            z.append(s.mlp(x))
        return s.out(torch.cat(z, 1))


def load():
    q = pd.read_csv(ROOT / "data/usd_markets_hourly.csv.gz", parse_dates=["time_utc"])
    S = [(m, src, g.set_index("time_utc")[["open", "high", "low", "close"]]) for (m, src), g in q.groupby(["m", "src"]) if not (m == "EUR" and src == "2026")]
    e = pd.read_csv(sys.argv[1], parse_dates=["time_utc"]).set_index("time_utc").tz_localize("UTC")
    e = e[(e.index >= "2022-10-01") & (e.index.tz_convert("Europe/London").day_of_week < 5)]
    S.append(("EUR", "2023-2026", e))
    out = []
    for m, src, d in S:
        d = d[~d.index.duplicated()].sort_index(); pip = MARKETS[m]["pip"]
        F, A, _ = pu.features(d, pip)
        o, h, l, c = (d[k].to_numpy() for k in ("open", "high", "low", "close")); a, t = A.to_numpy(), d.index
        n, i = len(d), np.arange(len(d)); lon = t.tz_convert("Europe/London")
        ent = np.r_[lon.hour[1:], 0]; Y, G = np.full((n, 2), np.nan), np.full((n, 2), np.nan)
        sec = t.to_numpy().astype("datetime64[s]").astype(np.int64) / 3600
        for j, k in enumerate(HZ):
            f = np.full(n, np.nan); f[:n-k] = c[k:] - o[1:n-k+1]
            gap = np.full(n, 1e9); gap[:n-k] = sec[k:] - sec[:n-k]
            good = (gap == k) if k == 4 else ((gap >= 24) & (gap <= 74)); good &= (ent >= 1) & (ent <= 16)
            Y[:, j] = np.where(good, f, np.nan)
        for j, k in enumerate((1, 4)):
            hi = pd.Series(h).rolling(k).max().shift(-k).to_numpy(); lo = pd.Series(l).rolling(k).min().shift(-k).to_numpy()
            gap = np.full(n, 1e9); gap[:n-k] = sec[k:] - sec[:n-k]
            G[:, j] = np.where(gap <= k + 50, np.log(np.clip((hi - lo) / a, .05, 20)), np.nan)
        ok = (i >= pu.NEED) & np.isfinite(F.to_numpy()).all(1) & (np.isfinite(Y).any(1) | np.isfinite(G).any(1)) & (np.r_[0, np.diff(sec)] < 80)
        if src == "2023-2026":
            ok &= t >= "2023-04-01"                                 # the other source covers the time before
        out.append(dict(m=m, src=src, roll=pu.rolled(o, h, l, c), X=F.to_numpy(np.float32), cols=list(F), Y=Y, G=G, a=a, t=t, idx=np.flatnonzero(ok), pip=pip))
    return out


D = load()
part = lambda t: np.where(t < pd.Timestamp("2019-12-20", tz="UTC"), 0, np.where(t < pd.Timestamp("2020-01-01", tz="UTC"), -1, np.where(t < pd.Timestamp("2021-12-20", tz="UTC"), 1, np.where(t < pd.Timestamp("2022-01-01", tz="UTC"), -1, 2))))
R = pd.concat([pd.DataFrame(dict(s=k, i=d["idx"], t=d["t"][d["idx"]], m=d["m"], part=part(d["t"][d["idx"]]))) for k, d in enumerate(D)], ignore_index=True)
X = np.concatenate([d["X"][d["idx"]] for d in D]); Y = np.concatenate([d["Y"][d["idx"]] for d in D]); G = np.concatenate([d["G"][d["idx"]] for d in D]); PIP = np.array([D[s]["pip"] for s in R.s])
tr, va, te = (np.flatnonzero(R.part == k) for k in (0, 1, 2)); mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-6
Z = np.clip((X - mu) / sd, -6, 6).astype(np.float32); print("readings", len(tr), len(va), len(te), "numbers", X.shape[1], flush=True)


def pic(rows):
    out = np.empty((len(rows), 3, pu.H, 3 * pu.N), np.float32); s, i = R.s.to_numpy()[rows], R.i.to_numpy()[rows]
    for k in np.unique(s):
        q = s == k; out[q] = pu.pictures(D[k]["roll"], i[q])
    return out


def loss(out, rows, rw=.5):
    y, g = torch.tensor(Y[rows], dtype=torch.float32), torch.tensor(G[rows], dtype=torch.float32)
    a, b = torch.isfinite(y) & (y != 0), torch.isfinite(g)
    return nn.functional.binary_cross_entropy_with_logits(out[:, :2][a], (y[a] > 0).float()), rw * nn.functional.smooth_l1_loss(out[:, 2:][b], g[b])


def predict(net, rows, flip=True):
    net.eval(); o = []
    with torch.no_grad():
        for k in range(0, len(rows), 512):
            q = rows[k:k+512]; o.append(net(torch.tensor(pic(q)) if net.pics else None, torch.tensor(Z[q])).numpy())
    return np.concatenate(o)


def fit(pics, nums, seed):
    torch.manual_seed(seed); rng = np.random.default_rng(seed); net = Net(Z.shape[1], pics, nums); opt = torch.optim.AdamW(net.parameters(), 7e-4 if pics else 1e-3, weight_decay=.02)
    v = rng.choice(va, 12000, replace=False); best, keep, bad, t0, step, n = 9, None, 0, time.time(), 0, 0
    while time.time() - t0 < BUDGET and bad < 6:
        net.train(); s = 0
        for _ in range(150 if pics else 600):
            q = rng.choice(tr, 256); opt.zero_grad(); a, b = loss(net(torch.tensor(pic(q)) if pics else None, torch.tensor(Z[q])), q); (a + b).backward(); nn.utils.clip_grad_norm_(net.parameters(), 1.); opt.step(); s += a.item()
        a, b = loss(torch.tensor(predict(net, v)), v); w = (a + b).item(); n += 1
        if w < best - 1e-5: best, keep, bad = w, {k: x.clone() for k, x in net.state_dict().items()}, 0
        else: bad += 1
        if n % 4 == 0: print(f"  {n} train {s / (150 if pics else 600):.4f} check dir {a:.4f} move {b:.4f} {time.time() - t0:.0f}s", flush=True)
    net.load_state_dict(keep); return net


if __name__ == "__main__":
    P = {}
    for name, pics, nums in (("numbers", 0, 1), ("pictures", 1, 0), ("both", 1, 1)):
        nets = [fit(pics, nums, s) for s in range(3)]
        torch.save([n.state_dict() for n in nets], f"/tmp/cnn_{name}.pt"); al = np.r_[va, te]
        P[name] = np.mean([predict(n, al) for n in nets], 0); np.save(f"/tmp/cnn_{name}.npy", P[name]); print(name, "done", flush=True)
