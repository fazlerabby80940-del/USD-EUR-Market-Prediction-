"""Results of src/candle_cnn.py on prices the networks never saw. How sure the model must be is set on 2020-2021 only.  Usage: the same arguments as candle_cnn.py, after it has run."""
import json
from candle_cnn import *
from broker import SPREAD
OUT = ROOT / "results/candles"; OUT.mkdir(parents=True, exist_ok=True)
al = np.r_[va, te]; Q = R.iloc[al].reset_index(drop=True); y, g = Y[al], G[al]; cost = np.array([SPREAD[m] for m in Q.m]); pip = PIP[al]
Q["period"] = np.where(Q.part == 1, "check", np.where(Q.t < pd.Timestamp("2023-04-01", tz="UTC"), "2022-2023", np.where(Q.m == "EUR", "EUR 2023-2026", "2026")))
P = {k: np.load(f"/tmp/cnn_{k}.npy") for k in ("numbers", "pictures", "both")}; P["all"] = np.mean([P[k] for k in ("numbers", "pictures", "both")], 0)
day = Q.t.dt.floor("D"); rows = []; rng = np.random.default_rng(0)
def ci(ok, d):
    s = pd.DataFrame(dict(a=ok, d=d)).groupby("d").a.agg(["sum", "size"]).to_numpy(); b = [(lambda q: q[:, 0].sum() / q[:, 1].sum())(s[rng.integers(0, len(s), len(s))]) for _ in range(500)]; return np.quantile(b, [.025, .975])
for k, p in P.items():
    for j, n in enumerate(HZ):
        conf = np.abs(p[:, j]); v = np.isfinite(y[:, j]) & (y[:, j] != 0); chk = (Q.part == 1).to_numpy()
        for top in (100, 20, 5):
            cut = np.quantile(conf[chk & v], 1 - top / 100)
            for per in ("check", "2022-2023", "EUR 2023-2026", "2026", "test"):
                m = v & (conf >= cut) & ((~chk) if per == "test" else (Q.period == per).to_numpy())
                if m.sum() < 30: continue
                side = np.sign(p[m, j]); r = side * y[m, j] / pip[m]; lo, hi = ci(r > 0, day[m].to_numpy())
                rows.append([k, n, top, per, m.sum(), (r > 0).mean(), lo, hi, r.mean(), (r - cost[m]).mean(), (p[m, j] > 0).mean(), (y[m, j] > 0).mean()])
D1 = pd.DataFrame(rows, columns=["model", "hours", "surest", "period", "n", "right", "lo", "hi", "pips", "net", "says_up", "was_up"]); D1.round(4).to_csv(OUT / "cnn_direction.csv", index=False)
pd.set_option("display.width", 200); print(D1[D1.period.isin(["test", "check"])].round(3).to_string())
print(D1[(D1.model == "all")].round(3).to_string())
# movement: is the next stretch busier than the average hour of the last week, and how large is the error
hr = Q.t.dt.tz_convert("Europe/London").dt.hour.to_numpy(); trh = R.t.iloc[tr].dt.tz_convert("Europe/London").dt.hour.to_numpy(); rows = []
for j, n in enumerate((1, 4)):
    base = pd.Series(G[tr, j]).groupby(trh).mean().reindex(range(24)).to_numpy()[hr]; mid = np.nanmedian(G[tr, j])
    for k, p in {**{k: v[:, 2 + j] for k, v in P.items()}, "clock": base}.items():
        for per in ("2022-2023", "EUR 2023-2026", "2026", "test"):
            m = np.isfinite(g[:, j]) & ((Q.part == 2).to_numpy() if per == "test" else (Q.period == per).to_numpy())
            rows.append([k, n, per, m.sum(), ((p[m] > mid) == (g[m, j] > mid)).mean(), pd.Series(p[m]).corr(pd.Series(g[m, j]), method="spearman")])
D2 = pd.DataFrame(rows, columns=["model", "hours", "period", "n", "right", "rank_corr"]); D2.round(4).to_csv(OUT / "cnn_movement.csv", index=False); print(D2.round(3).to_string())
# named patterns, seven markets, 2007-2026: did the next 4 hours go the way the books say
rows = []
for d0 in D:
    P0 = pd.DataFrame(d0["X"][:, [d0["cols"].index(k) for k in pu.PATTERNS]], columns=pu.PATTERNS); rows.append(P0.assign(y=d0["Y"][:, 0] / d0["pip"], cost=SPREAD[d0["m"]]).iloc[d0["idx"]])
W = pd.concat(rows).dropna(); W = W[W.y != 0]; rows = []
for k in pu.PATTERNS:
    q = W[W[k] > 0]; r = q.y * pu.SIDE[k]; rows.append([k, len(q), (r > 0).mean(), r.mean(), (r - q.cost).mean()])
pd.DataFrame(rows, columns=["pattern", "n", "right", "pips", "net"]).round(4).to_csv(OUT / "patterns_7_markets.csv", index=False); print(pd.DataFrame(rows).round(3).to_string())
# the networks for the dashboard: plain arrays, with the scale of the answers set on 2020-2021
chk = (Q.part == 1).to_numpy(); z = {"mean": mu, "std": sd, "cols": np.array(D[0]["cols"])}; i = 0
use = {"numbers": ("numbers",), "all": ("numbers", "pictures", "both")}[sys.argv[3] if len(sys.argv) > 3 else "all"]; p = np.mean([P[k] for k in use], 0)
from scipy.optimize import minimize_scalar
z["slope"] = np.array([max(0., minimize_scalar(lambda a: np.logaddexp(0, -np.sign(y[v, j]) * a * p[v, j]).mean(), bounds=(0, 3), method="bounded").x) for j in (0, 1) for v in [chk & np.isfinite(y[:, j]) & (y[:, j] != 0)]])
z["shift"] = np.array([np.log(np.exp(g[v, j]).mean() / np.exp(p[v, 2 + j]).mean()) for j in (0, 1) for v in [chk & np.isfinite(g[:, j])]]); print("slope", z["slope"], "shift", z["shift"])
for name in use:
    for sdict in torch.load(f"/tmp/cnn_{name}.pt"):
        q = {k: v.numpy() for k, v in sdict.items()}
        if "emb.weight" in q:
            for j in range(4):
                w, b = q[f"cnn.{3*j}.weight"], f"cnn.{3*j+1}."; s = q[b + "weight"] / np.sqrt(q[b + "running_var"] + 1e-5); z[f"{i}.c{j}w"], z[f"{i}.c{j}b"] = w * s[:, None, None, None], q[b + "bias"] - s * q[b + "running_mean"]
            z[f"{i}.ew"], z[f"{i}.eb"] = q["emb.weight"], q["emb.bias"]
        if "mlp.0.weight" in q:
            z[f"{i}.aw"], z[f"{i}.ab"], z[f"{i}.bw"], z[f"{i}.bb"] = q["mlp.0.weight"], q["mlp.0.bias"], q["mlp.3.weight"], q["mlp.3.bias"]
        z[f"{i}.ow"], z[f"{i}.ob"] = q["out.weight"], q["out.bias"]; i += 1
z["n"] = np.array(i); np.savez_compressed(ROOT / "live/pulse.npz", **{k: v.astype(np.float32) if v.dtype == np.float64 else v for k, v in z.items()})
t = te[:200]; a, b = pu.Reader()(pic(t), X[t]); w = np.isin(al, t); u = p[w][:200]; print("numpy against torch, largest difference", np.abs(a - 1 / (1 + np.exp(-u[:, :2] * z["slope"]))).max(), np.abs(np.log(b) - u[:, 2:] - z["shift"]).max(), "size KB", (ROOT / "live/pulse.npz").stat().st_size // 1024)
