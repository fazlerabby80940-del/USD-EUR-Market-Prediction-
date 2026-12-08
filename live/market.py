"""Live data, features and the paper-trading ledger. No order is ever sent to a broker."""
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
LEDGER = HERE / "paper_ledger.csv"
TICKERS = {"fx": "EUR=X", "oil": "CL=F", "spx": "^GSPC", "dxy": "DX-Y.NYB", "yield": "^TNX"}


def fetch(period="1y"):
    """Daily bars from Yahoo Finance (free, no key). EUR=X is euros per US dollar, the same quote as the thesis."""
    import yfinance as yf
    raw = {k: yf.Ticker(t).history(period=period, interval="1d", auto_adjust=False) for k, t in TICKERS.items()}
    for k, v in raw.items():
        if v.empty:
            raise RuntimeError(f"No data for {TICKERS[k]}. Check the internet connection and try again.")
        v.index = pd.to_datetime(v.index.date)
    fx = raw["fx"]
    d = pd.DataFrame({"open": fx.Open, "high": fx.High, "low": fx.Low, "quote": fx.Close})
    for k in ("oil", "spx", "dxy", "yield"):
        d[k] = raw[k].Close.reindex(d.index).ffill()
    return prepare(d[d.index.day_of_week < 5])


def price_now():
    """Latest one-minute price and its time."""
    import yfinance as yf
    q = yf.Ticker(TICKERS["fx"]).history(period="1d", interval="1m")
    if q.empty:
        raise RuntimeError("no price")
    t = q.index[-1]
    return float(q.Close.iloc[-1]), (t.tz_localize("UTC") if t.tzinfo is None else t).tz_convert("Asia/Dhaka")


def bars_since(t):
    """Price bars from a moment until now: one-minute bars for the last week, hourly bars for anything older."""
    import yfinance as yf
    old = pd.Timestamp.now(tz="UTC") - t.tz_convert("UTC") > pd.Timedelta(days=5)
    q = yf.Ticker(TICKERS["fx"]).history(period="3mo" if old else "5d", interval="1h" if old else "1m")
    q.index = (q.index.tz_localize("UTC") if q.index.tz is None else q.index).tz_convert("Asia/Dhaka")
    return q[q.index >= t][["Open", "High", "Low", "Close"]]


def intraday(days=2):
    """15-minute candles of the last trading days, Dhaka time."""
    import yfinance as yf
    q = yf.Ticker(TICKERS["fx"]).history(period="5d", interval="15m")
    q.index = (q.index.tz_localize("UTC") if q.index.tz is None else q.index).tz_convert("Asia/Dhaka")
    d = q.index.tz_convert("Europe/London").normalize()
    return q[d >= d.unique()[-min(days, len(d.unique()))]][["Open", "High", "Low", "Close"]]


def candles(interval, period):
    """Price candles for the chart, Dhaka time."""
    import yfinance as yf
    q = yf.Ticker(TICKERS["fx"]).history(period=period, interval=interval, auto_adjust=False)
    if q.empty:
        raise RuntimeError("no candles")
    if interval != "1d":
        q.index = (q.index.tz_localize("UTC") if q.index.tz is None else q.index).tz_convert("Asia/Dhaka")
    return q[["Open", "High", "Low", "Close"]].dropna()


def hourly():
    """Hourly bars of the last three months, grouped by London day. They show whether the stop or the target came first."""
    import yfinance as yf
    q = yf.Ticker(TICKERS["fx"]).history(period="3mo", interval="1h")
    q.index = (q.index.tz_localize("UTC") if q.index.tz is None else q.index).tz_convert("Europe/London")
    return {k: g for k, g in q[["Open", "High", "Low"]].groupby(q.index.tz_localize(None).normalize())}


def settle(side, stop, target, leave, bars):
    """First of: stop loss, take profit, planned exit time. Returns (price, reason, time) or None while the trade is still open.
    If one bar touches both levels the stop counts; a jump over a level is filled at the price after the jump."""
    for t, o, h, l in zip(bars.index, bars.Open, bars.High, bars.Low):
        if leave is not None and t >= leave:
            return float(o), "time", t
        if stop and (l <= stop if side > 0 else h >= stop):
            return float(min(o, stop) if side > 0 else max(o, stop)), "stop", t
        if target and (h >= target if side > 0 else l <= target):
            return float(max(o, target) if side > 0 else min(o, target)), "target", t
    return None


def average_range(day, n=20):
    """Average distance between the high and the low of the last n finished days, in pips."""
    return float(((day.high - day.low).tail(n).mean()) * 1e4)


def plan(side, price, stop_pips, ratio, cash, risk):
    """Levels and size of one trade. risk: share of the account lost if the stop is hit. Size in US dollars, rounded down to 1,000 (0.01 lot)."""
    usd = int(cash * risk / (stop_pips * 1e-4) // 1000 * 1000)
    return {"stop": price - side * stop_pips * 1e-4, "target": price + side * stop_pips * ratio * 1e-4 if ratio else None, "usd": max(usd, 1000),
            "lose": max(usd, 1000) * stop_pips * 1e-4, "gain": max(usd, 1000) * stop_pips * ratio * 1e-4}


def prepare(d):
    """Split off today's unfinished bar. The last price of a finished day is the first quote of the next bar."""
    d = d.sort_index().copy()
    now = float(d["quote"].iloc[-1])
    day = d.iloc[:-1].copy()
    day["last"] = d["open"].shift(-1).iloc[:-1]          # the forecast for today starts from the first price of today and does not change during the day
    day[["oil", "spx", "dxy", "yield"]] = day[["oil", "spx", "dxy", "yield"]].ffill()
    b = d.iloc[-1]
    return day.dropna(), now, d.index[-1], {"open": float(b["open"]), "high": float(b["high"]), "low": float(b["low"])}


def clock(today, now=None, window=3):
    """State of the trading day. The day starts at midnight in London, as in the Yahoo bars (06:00 in Dhaka in winter, 05:00 in summer).
    go: a new signal, enter now; late: the entry window is over; wait: the new day has no price yet; closed: weekend."""
    now = pd.Timestamp.now(tz="Europe/London") if now is None else now.tz_convert("Europe/London")
    date, loc = now.tz_localize(None).normalize(), lambda t: pd.Timestamp(t).tz_localize("Europe/London").tz_convert("Asia/Dhaka")
    today = pd.Timestamp(today)
    start, end = loc(today), loc(today + pd.offsets.BDay(1))
    if date.day_of_week > 4:
        state, following = "closed", loc(date + pd.offsets.BDay(1))
    elif today < date:
        state, following = "wait", loc(date)
    else:
        state, following = ("go" if now < start + pd.Timedelta(hours=window) else "late"), end
    return {"state": state, "now": now.tz_convert("Asia/Dhaka"), "start": start, "enter_until": start + pd.Timedelta(hours=window), "exit": end, "next": following}


def scorecard(day, model, n=30, cost=1.0, min_edge=1.0, stop=.75, ratio=1.5, hours=None):
    """What the daily signal would have earned: enter at the first price of the day, leave at the stop, the target or the first price of the next trading day.
    stop: distance as a share of the average range of the last 20 days; ratio: target distance / stop distance (0: no target)."""
    R = ((day.high - day.low) * 1e4).rolling(20).mean()
    X, ew, mid = features(day, model.z["arma"])
    rows = []
    for i in range(len(day) - n - 1, len(day) - 1):
        c, lo, hi = model.forecast(X[model.cols].iloc[i-59:i+1].values, float(day["last"].iloc[i]), float(ew.iloc[i]))
        p, q, a, m = float(day["last"].iloc[i]), float(day["last"].iloc[i+1]), float(mid.iloc[i+1]), float(mid.iloc[i])
        e = (c[0] - p) * 1e4
        s = int(np.sign(e)) if abs(e) >= min_edge else 0
        why, x = "", q
        if s:
            d = stop * float(R.iloc[i]) * 1e-4
            b = pd.DataFrame({"Open": [p], "High": [float(day.high.iloc[i+1])], "Low": [float(day.low.iloc[i+1])]}, index=[day.index[i+1]])
            b = (hours or {}).get(day.index[i+1], b)
            hit = settle(s, p - s * d, p + s * d * ratio if ratio else None, None, b)
            x, why = (hit[0], hit[1]) if hit else (q, "time")
        rows.append(dict(day=day.index[i+1], side=s, entry=p, exit=x, why=why, move=(q - p) * 1e4, pips=s * (x - p) * 1e4 - cost if s else 0.0, forecast=c[0], low=lo[0], high=hi[0], actual=a,
                         inside=lo[0] <= a <= hi[0], direction_ok=np.sign(c[0]-m) == np.sign(a-m)))
    return pd.DataFrame(rows)


def from_dataset(path):
    """The thesis data in the same shape, for the offline replay."""
    P = "USD/EUR_"
    d = pd.read_csv(path)
    d.index = pd.to_datetime(d["Date"], format="%d-%m-%Y")
    out = pd.DataFrame({"open": d[P + "Starting Price"], "high": d[P + "Upper price level"], "low": d[P + "Lower price level"],
                        "oil": d["Oil Price (WTI Crude Oil, USD per barrel)"],
                        "spx": d["S&P500_Close"], "dxy": d["US Dollar Index (DXY)_Close"], "yield": d["US Treasury Yields"]})
    nxt = d[P + "Starting Price"].shift(-1)
    out["last"] = nxt.where(d.index.year <= 2025, d[P + "Last price"]).fillna(d[P + "Last price"])
    return out


def features(day, arma):
    """The 13 inputs of the anchored hybrid, as defined in src/backtest_v7.py."""
    mid = (day.high + day.low) / 2
    r = np.log(mid).diff()
    X = pd.DataFrame(index=day.index)
    for k in ("oil", "spx", "dxy"):
        X[k] = np.log(day[k]).diff().fillna(0)
    X["dy"] = day["yield"].diff()
    X["v5"], X["v20"] = r.rolling(5).std(), r.rolling(20).std()
    X["dow_s"], X["dow_c"] = np.sin(2 * np.pi * day.index.day_of_week / 5), np.cos(2 * np.pi * day.index.day_of_week / 5)
    s = np.sign(r)
    X["dir"], X["streak"] = s, (s.groupby((s != s.shift()).cumsum()).cumcount() + 1) * s
    c, a1, a2, m1, m2 = arma
    x = r.fillna(c).values - c
    e = np.zeros(len(x))
    for t in range(len(x)):
        e[t] = x[t] - sum(k * v for k, v in ((a1, x[t-1] if t else 0), (a2, x[t-2] if t > 1 else 0), (m1, e[t-1] if t else 0), (m2, e[t-2] if t > 1 else 0)))
    X["resid"], X["gap"], X["rng"] = e, np.log(day["last"] / mid), np.log(day.high / day.low)
    ew = np.sqrt((r.fillna(0) ** 2).ewm(alpha=.06).mean())
    return X, ew, mid


def forecast(day, model, at=-1):
    """Forecast issued after row `at`. Returns a table for the midpoint of the next five trading days."""
    X, ew, mid = features(day, model.z["arma"])
    i = len(day) + at if at < 0 else at
    w = X[model.cols].iloc[i-59:i+1]
    if len(w) < 60 or w.isna().any().any():
        raise ValueError("The model needs 60 complete days of inputs.")
    c, lo, hi = model.forecast(w.values, float(day["last"].iloc[i]), float(ew.iloc[i]))
    t = pd.DataFrame({"target day": pd.bdate_range(day.index[i] + pd.Timedelta(days=1), periods=5), "centre": c, "low": lo, "high": hi})
    t["width (pips)"] = (t.high - t.low) * 1e4
    return t, float(day["last"].iloc[i]), float(mid.iloc[i])


def track_record(day, model, n=30):
    """One-day-ahead forecasts for the last n finished days, each made with the data of the day before, next to what happened."""
    X, ew, mid = features(day, model.z["arma"])
    rows = []
    for i in range(len(day) - n - 1, len(day) - 1):
        w = X[model.cols].iloc[i-59:i+1]
        c, lo, hi = model.forecast(w.values, float(day["last"].iloc[i]), float(ew.iloc[i]))
        a, m, p = float(mid.iloc[i+1]), float(mid.iloc[i]), float(day["last"].iloc[i])
        rows.append(dict(day=day.index[i+1], forecast=c[0], low=lo[0], high=hi[0], actual=a, inside=lo[0] <= a <= hi[0],
                         direction_ok=np.sign(c[0]-m) == np.sign(a-m), direction_vs_price_ok=np.sign(c[0]-p) == np.sign(a-p), error_pips=(c[0]-a)*1e4))
    return pd.DataFrame(rows)


def range_table(day, spec):
    """Expected high and low of the day after each row, and the 80% band for the whole day. Model: src/range_model.py."""
    mid, p = (day.high + day.low) / 2, day["last"]
    lr, r = np.log(day.high / day.low).clip(lower=1e-4), np.log(mid).diff()
    X = pd.DataFrame({f"range{n}": np.log(lr.rolling(n).mean()) for n in (1, 5, 20, 60)})
    X["ew"], X["gap"] = np.sqrt((r.fillna(0) ** 2).ewm(alpha=.06).mean()), np.log(p / mid)
    X["up20"], X["dn20"] = np.log(day.high / p.shift(1)).rolling(20).mean(), np.log(p.shift(1) / day.low).rolling(20).mean()
    nxt = pd.DatetimeIndex(list(day.index[1:]) + [day.index[-1] + pd.offsets.BDay(1)])
    X["first_fri"] = ((nxt.day_of_week == 4) & (nxt.day <= 7)).astype(float)
    h = {}
    for k in ("up", "dn"):
        m = spec[k]
        h[k] = (((X[spec["cols"]] - m["mean"]) / m["scale"]) @ np.array(m["coef"]) + m["b"]) * np.exp(X.range20)
    k, c = spec["k"], lambda s: s.clip(lower=1e-4)
    t = pd.DataFrame({"day": nxt, "price": p.values, "exp_high": (p * np.exp(h["up"])).values, "exp_low": (p * np.exp(-h["dn"])).values,
                      "high80": (p * np.exp(k * c(h["up"]))).values, "low80": (p * np.exp(-k * c(h["dn"]))).values,
                      "real_high": day.high.shift(-1).values, "real_low": day.low.shift(-1).values})
    t["inside"] = (t.real_high <= t.high80) & (t.real_low >= t.low80)
    return t.dropna(subset=["exp_high"])


def read_ledger(path=LEDGER):
    cols = ["date", "price", "forecast", "edge_pips", "position", "pnl_pips", "total_pips"]
    return pd.read_csv(path, parse_dates=["date"]) if Path(path).exists() else pd.DataFrame(columns=cols)


def step_ledger(led, date, price, centre, spread=1.0, min_edge=1.0):
    """One paper-trading step a day: value the old position at the new price, then set the new one.
    position: +1 long USD, -1 short USD, 0 flat. A change of position costs half the spread per unit."""
    date = pd.Timestamp(date)
    if len(led) and date <= led.date.iloc[-1]:
        return led
    old, p0, tot = (led.position.iloc[-1], led.price.iloc[-1], led.total_pips.iloc[-1]) if len(led) else (0, price, 0.0)
    edge = (centre - price) * 1e4
    pos = int(np.sign(edge)) if abs(edge) >= min_edge else 0
    pnl = old * (price - p0) * 1e4 - abs(pos - old) * spread / 2
    row = pd.DataFrame([dict(date=date, price=price, forecast=centre, edge_pips=edge, position=pos, pnl_pips=pnl, total_pips=tot + pnl)])
    return row if led.empty else pd.concat([led, row], ignore_index=True)
