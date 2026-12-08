"""Keeps the record on GitHub: the 1D signal of every market and the reading of every hour, with what really happened later. GitHub runs it every trading day (.github/workflows/record.yml); each change is a dated commit."""
import pandas as pd
import server as sv

F = sv.ROOT / "record"
F.mkdir(exist_ok=True)
sv.KEPT = [F / "market_now.csv", F / "market_now.csv"]
rows = sv.record(days=20)
print("hours kept:", {m: len(q) for m, q in rows.items()})

f = F / "signals_1d.csv"
old = pd.read_csv(f, dtype={"day": str}) if f.exists() else pd.DataFrame(columns=["day", "m", "signal", "first", "forecast", "low", "high", "real_midpoint", "next_first", "written"])
new = []
for m, v in sv.model_output().items():
    q = old[old.m == m]
    if v["today"] not in set(q.day) and sv.clock()["state"] in ("go", "late"):
        new.append(dict(day=v["today"], m=m, signal={1: "BUY", -1: "SELL", 0: "none"}[v["side"]], first=v["first"], forecast=v["centre"], low=v["lo"], high=v["hi"], written=sv.clock_now().strftime("%Y-%m-%dT%H:%MZ")))
    t = v["track"].set_index("day")
    for i in q.index[q.real_midpoint.isna()]:
        if old.at[i, "day"] in t.index:
            old.loc[i, ["real_midpoint", "next_first"]] = t.loc[old.at[i, "day"], ["actual", "next"]].astype(float).to_numpy()
out = pd.concat([old, pd.DataFrame(new)]) if len(old) and new else (pd.DataFrame(new, columns=old.columns) if new else old)
out.to_csv(f, index=False, float_format="%.6g")
print("signals kept:", len(out), "new:", len(new))
