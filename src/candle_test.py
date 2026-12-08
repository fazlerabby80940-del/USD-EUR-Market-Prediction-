"""Can candles say who moves the hour ahead? Candle shapes, named patterns, buying and selling pressure, and the clock, on hourly USD/EUR.
Every year is predicted by a model trained only on earlier years; the confidence needed is chosen on 2016-2023 and 2024-2026 is the test. Hours 21:00-01:00 London are left out of the direction test, because bid prices there move with the spread. Entry at the next open, cost 1 pip.
There is no volume in the spot data, so pressure is measured from where each candle closes inside its range.
Usage: python src/candle_test.py USDEUR_H1_2010-2026.csv"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier as HGB, HistGradientBoostingRegressor as HGR
from sklearn.metrics import roc_auc_score
OUT = Path(__file__).resolve().parents[1] / "results/candles"; OUT.mkdir(parents=True, exist_ok=True)
H = pd.read_csv(sys.argv[1], parse_dates=["time_utc"]).set_index("time_utc").sort_index()
H = H[H.index.day_of_week < 5]
o, h, l, c = H.open, H.high, H.low, H.close
R = (h - l).clip(lower=1e-6); A = (h - l).rolling(120).mean().shift(1)
body, up, dn = c - o, h - np.maximum(o, c), np.minimum(o, c) - l
press = ((c - l) - (h - c)) / R
lon = H.index.tz_localize("UTC").tz_convert("Europe/London")
F = pd.DataFrame(index=H.index)
for k in range(6):
    F[f"body{k}"], F[f"up{k}"], F[f"dn{k}"], F[f"size{k}"] = (body / A).shift(k), (up / A).shift(k), (dn / A).shift(k), (R / A).shift(k)
for k in (3, 6, 12, 24):
    F[f"press{k}"] = (press * R).rolling(k).sum() / R.rolling(k).sum()
    F[f"move{k}"] = (c - o.shift(k - 1)) / A
    F[f"pos{k}"] = (c - l.rolling(k).min()) / (h.rolling(k).max() - l.rolling(k).min()).clip(lower=1e-6)
F["hour"], F["day"] = lon.hour, lon.dayofweek
b1, o1, c1 = body.shift(1), o.shift(1), c.shift(1)
small = body.abs() < .3 * R; down6, up6 = c1 < c.shift(7), c1 > c.shift(7)
P = {"Bullish engulfing": (1, (b1 < 0) & (body > 0) & (c >= o1) & (o <= c1) & (body.abs() > b1.abs())),
     "Bearish engulfing": (-1, (b1 > 0) & (body < 0) & (c <= o1) & (o >= c1) & (body.abs() > b1.abs())),
     "Hammer": (1, small & (dn > 2 * body.abs()) & (dn > .6 * R) & down6),
     "Shooting star": (-1, small & (up > 2 * body.abs()) & (up > .6 * R) & up6),
     "Morning star": (1, (body.shift(2) < -.5 * A) & (b1.abs() < .3 * A) & (body > .5 * A)),
     "Evening star": (-1, (body.shift(2) > .5 * A) & (b1.abs() < .3 * A) & (body < -.5 * A)),
     "Three white soldiers": (1, (body > .3 * A) & (b1 > .3 * A) & (body.shift(2) > .3 * A)),
     "Three black crows": (-1, (body < -.3 * A) & (b1 < -.3 * A) & (body.shift(2) < -.3 * A)),
     "Strong buying candle": (1, (press > .8) & (R > 1.5 * A)),
     "Strong selling candle": (-1, (press < -.8) & (R > 1.5 * A))}
for k, (s, m) in P.items():
    F[k] = m.astype(float)
pip = 1e4; yr = H.index.year
rows = []
for n in (1, 4):
    f = (c.shift(-n) - o.shift(-1)) * pip
    for k, (s, m) in P.items():
        for t, q in (("2010-2023", yr < 2024), ("2024-2026", yr >= 2024)):
            z = (s * f)[m & q].dropna(); z = z[z != 0]
            rows.append([n, k, t, len(z), (z > 0).mean() * 100, z.mean(), z.mean() - 1])
pat = pd.DataFrame(rows, columns=["hours", "pattern", "period", "cases", "right_%", "pips", "pips_after_cost"]); pat.round(2).to_csv(OUT / "patterns.csv", index=False)
print(pat[pat.hours == 1].round(2).to_string()); print(pat[(pat.hours == 4) & (pat.period == "2024-2026")].round(2).to_string())
ok = F.notna().all(axis=1) & A.notna(); res = []
for n in (1, 4):
    f = (c.shift(-n) - o.shift(-1)) * pip; pr = pd.Series(np.nan, H.index)
    for y in range(2016, 2027):
        tr, te = ok & (yr < y) & f.notna() & (f != 0), ok & (yr == y) & f.notna()
        tr &= H.index < H.index[yr == y][0] - pd.Timedelta(hours=96)
        pr[te] = np.mean([HGB(max_iter=150, learning_rate=.03, max_leaf_nodes=12, min_samples_leaf=300, l2_regularization=10, random_state=s).fit(F[tr], f[tr] > 0).predict_proba(F[te])[:, 1] for s in range(3)], axis=0)
    conf = (pr - .5).abs(); start = pd.Series(lon.hour, H.index).shift(-1); night = start.isin([21, 22, 23, 0])  # the hour traded; New York closes at 22:00 London and spreads widen
    cut = np.nanquantile(conf[(yr >= 2016) & (yr < 2024)], .99); m = (yr >= 2024) & (conf >= cut)
    print(n, "hours; London hours of the surest 1% in 2024-2026:", start[m].value_counts().head(6).to_dict(), "share 21:00-01:00:", round(night[m].mean() * 100), "%")
    conf = conf.mask(night)
    for t, q in (("2016-2023", (yr >= 2016) & (yr < 2024)), ("2024-2026", yr >= 2024)):
        for top in (100, 20, 5, 1):
            cut = np.nanquantile(conf[(yr >= 2016) & (yr < 2024)], 1 - top / 100)
            m = q & conf.notna() & (conf >= cut) & (f != 0); z = np.sign(pr - .5)[m] * f[m]
            res.append([n, t, top, m.sum(), (z > 0).mean() * 100, z.mean(), z.mean() - 1, roc_auc_score(f[m] > 0, pr[m])])
res = pd.DataFrame(res, columns=["hours", "period", "surest_%", "cases", "right_%", "pips", "pips_after_cost", "auc"]); res.round(3).to_csv(OUT / "direction.csv", index=False); print(res.round(3).to_string())
# how much the next hour moves
g = R.shift(-1) * pip; pr = pd.Series(np.nan, H.index); nh = pd.Series(lon.hour, H.index).shift(-1)
X = F.assign(next=nh, a=A * pip, r24=R.rolling(24).mean() * pip)
for y in range(2016, 2027):
    tr, te = ok & (yr < y) & g.notna(), ok & (yr == y) & g.notna()
    tr &= H.index < H.index[yr == y][0] - pd.Timedelta(hours=96)
    pr[te] = np.exp(HGR(max_iter=200, learning_rate=.05, min_samples_leaf=200, random_state=0).fit(X[tr], np.log(g[tr].clip(lower=.5))).predict(X[te]))
m = (yr >= 2024) & pr.notna(); busy = g > A * pip; e = pr > A * pip
print("activity: busier than usual or not, right %", round((busy[m] == e[m]).mean() * 100, 1), "always the common answer", round(max(busy[m].mean(), 1 - busy[m].mean()) * 100, 1), "rank corr", round(pr[m].corr(g[m], method="spearman"), 3))
q = yr >= 2024; t = pd.DataFrame(dict(h=lon.hour, r=R * pip, up=(body > 0).where(body != 0)))[q].groupby("h").agg(range_pips=("r", "mean"), usd_up=("up", lambda x: x.mean() * 100), n=("r", "size"))
q2 = yr < 2024; t["usd_up_before"] = pd.DataFrame(dict(h=lon.hour, up=(body > 0).where(body != 0)))[q2].groupby("h").up.mean().astype(float) * 100
t.astype(float).round(1).to_csv(OUT / "hours.csv"); print(t.astype(float).round(1).to_string())
