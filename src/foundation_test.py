"""Zero-shot time-series foundation models on the same 687 test days as the thesis (29 Dec 2023 - 24 Aug 2026).

Each model sees only the USD/EUR history up to the forecast origin (at most 1024 trading days) and forecasts the
next trading day. Two series are forecast:
  mid  = (Upper + Lower) / 2, the thesis target, compared with the hybrid, ARIMA, LSTM and random walks;
  last = the last price, so that direction is measured from the price at which a trade can be entered.
No model is trained or tuned here. Every origin is forecast in a call of its own, so that no model can read a later
origin's context (which holds the next day) when it forecasts an earlier one. Results go to results/foundation/.
usage: python src/foundation_test.py
"""
import json, time, traceback
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/foundation"
CTX = 1024
PIP = 1e-4

d = pd.read_csv(ROOT / "dataset/USD_EUR_Dataset_v9_open.csv", parse_dates=["Date"]).set_index("Date").sort_index()
series = {"mid": ((d["USD/EUR_Upper price level"] + d["USD/EUR_Lower price level"]) / 2).astype(float),
          "last": d["USD/EUR_Last price"].astype(float)}
base = pd.read_csv(OUT / "baselines_h1.csv", parse_dates=["origin", "target"])
pos = d.index.get_indexer(base.origin)
assert (pos >= 0).all() and d.index.get_indexer(base.target).min() >= 0
assert np.allclose(series["mid"].to_numpy()[pos], base["mid"].to_numpy())
contexts = {k: [v.to_numpy()[max(0, p - CTX + 1):p + 1].astype(np.float32) for p in pos] for k, v in series.items()}


def chronos(name):
    import torch
    from chronos import BaseChronosPipeline
    pipe = BaseChronosPipeline.from_pretrained(name, device_map="cpu", torch_dtype=torch.float32)
    def one(c):                                         # one series per call: Chronos-2/3 can share information between the
        q, _ = pipe.predict_quantiles([torch.tensor(c)], prediction_length=1, quantile_levels=[0.1, 0.5, 0.9])
        q = q[0] if isinstance(q, (list, tuple)) else q   # series of one batch, which would leak the next day across origins
        return np.asarray(q, dtype=float).reshape(-1, 3)[0]
    def run(ctx):
        return np.stack([one(c) for c in ctx])
    return run


def timesfm25():
    import timesfm
    m = timesfm.TimesFM_2p5_200M_torch.from_pretrained("google/timesfm-2.5-200m-pytorch")
    m.compile(timesfm.ForecastConfig(max_context=CTX, max_horizon=128, normalize_inputs=True,
                                     use_continuous_quantile_head=True, fix_quantile_crossing=True))
    def run(ctx):
        _, q = m.forecast(horizon=1, inputs=list(ctx))
        q = np.asarray(q)[:, 0, :]                      # mean, then deciles 0.1 ... 0.9
        return np.stack([q[:, 1], q[:, 5], q[:, 9]], 1)
    return run


def timesfm3():
    from timesfm3 import TimesFM3Evaluator, ModelConfig
    f = TimesFM3Evaluator(ModelConfig(checkpoint_path="google/timesfm-3.0-pytorch", per_core_batch_size=32, device="cpu"))
    def run(ctx):
        o = list(f.predict_batch(list(ctx), horizon=1, return_quantiles=True, use_symmetric_averaging=False))
        return np.array([[x.quantiles[0][0], x.quantiles[0][4], x.quantiles[0][8]] for x in o])
    return run


MODELS = {"chronos-3-small": lambda: chronos("amazon/chronos-3-small"),
          "chronos-2": lambda: chronos("amazon/chronos-2"),
          "chronos-bolt-small": lambda: chronos("amazon/chronos-bolt-small"),
          "timesfm-2.5": timesfm25,
          "timesfm-3.0": timesfm3}

pred, log = pd.DataFrame({"origin": base.origin, "target": base.target, "regime": base.regime}), {}
for name, make in MODELS.items():
    t0 = time.time()
    try:
        run = make()
        for k, ctx in contexts.items():
            q = np.concatenate([run(ctx[i:i + 64]) for i in range(0, len(ctx), 64)])
            pred[f"{name}|{k}|lo"], pred[f"{name}|{k}|med"], pred[f"{name}|{k}|hi"] = q[:, 0], q[:, 1], q[:, 2]
        log[name] = dict(ok=True, seconds=round(time.time() - t0, 1))
    except Exception as e:
        log[name] = dict(ok=False, error=f"{type(e).__name__}: {e}"[:600], trace=traceback.format_exc()[-1500:])
    print(name, log[name].get("ok"), log[name].get("seconds", log[name].get("error")), flush=True)

OUT.mkdir(exist_ok=True)
pred.to_csv(OUT / "foundation_forecasts_h1.csv", index=False)

# ---- scores
mid_now, last_now = series["mid"].to_numpy()[pos], series["last"].to_numpy()[pos]
mid_next, last_next = series["mid"].reindex(base.target).to_numpy(), series["last"].reindex(base.target).to_numpy()
assert np.allclose(mid_next, base.actual_h1)
s = np.sign
rows = []
def add(name, f_mid, lo=None, hi=None, f_last=None, mask=slice(None), regime="all"):
    f_mid = np.asarray(f_mid, float); lo = None if lo is None else np.asarray(lo, float); hi = None if hi is None else np.asarray(hi, float)
    r = dict(model=name, regime=regime, days=int(np.ones(len(base))[mask].sum()),
             rmse_mid_pips=float(np.sqrt(np.mean((f_mid - mid_next)[mask] ** 2)) / PIP),
             rmse_vs_rw_last=float(np.sqrt(np.mean((f_mid - mid_next)[mask] ** 2)) / np.sqrt(np.mean((last_now - mid_next)[mask] ** 2))),
             dir_mid_vs_prev_mid=float(np.mean((s(f_mid - mid_now) == s(mid_next - mid_now))[mask])),
             dir_mid_vs_entry=float(np.mean((s(f_mid - last_now) == s(mid_next - last_now))[mask])))
    if f_last is not None:
        r["dir_close_to_close"] = float(np.mean((s(f_last - last_now) == s(last_next - last_now))[mask]))
    if lo is not None:
        r["cover80_mid"] = float(np.mean(((mid_next >= lo) & (mid_next <= hi))[mask]))
        r["width80_pips"] = float(np.mean((hi - lo)[mask]) / PIP)
    rows.append(r)

for reg in ["all", "pre", "war", "post"]:
    m = slice(None) if reg == "all" else (base.regime == reg).to_numpy()
    add("RW last price", last_now, base.rw_last_lo, base.rw_last_hi, mask=m, regime=reg)
    add("RW last midpoint", base.rw_mid_h1.to_numpy(), mask=m, regime=reg)
    add("ARIMA", base.arima_h1.to_numpy(), mask=m, regime=reg)
    add("LSTM", base.lstm_h1.to_numpy(), mask=m, regime=reg)
    add("Hybrid (thesis)", base.hybrid_h1.to_numpy(), base.hybrid_lo.to_numpy(), base.hybrid_hi.to_numpy(), mask=m, regime=reg)
    add("Anchored hybrid", base.anchored_h1.to_numpy(), base.anchored_lo.to_numpy(), base.anchored_hi.to_numpy(), mask=m, regime=reg)
    for name in MODELS:
        if log[name]["ok"]:
            add(name, pred[f"{name}|mid|med"].to_numpy(), pred[f"{name}|mid|lo"].to_numpy(), pred[f"{name}|mid|hi"].to_numpy(),
                f_last=pred[f"{name}|last|med"].to_numpy(), mask=m, regime=reg)

S = pd.DataFrame(rows)
S.to_csv(OUT / "foundation_scores.csv", index=False)
(OUT / "foundation_log.json").write_text(json.dumps(log, indent=1))
print(S[S.regime == "all"].round(4).to_string(index=False))
