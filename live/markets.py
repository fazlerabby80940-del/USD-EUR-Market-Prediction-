"""The seven dollar markets. Every price is units of the other currency per US dollar, as at Yahoo Finance (EUR=X, JPY=X ...), so a rise always means a stronger dollar."""
import numpy as np
import pandas as pd

MARKETS = {  # pip: smallest usual step; digits: decimals shown; flip: brokers quote the pair the other way round
    "EUR": dict(ticker="EUR=X", pip=1e-4, digits=4, flip="EURUSD"), "GBP": dict(ticker="GBP=X", pip=1e-4, digits=4, flip="GBPUSD"), "JPY": dict(ticker="JPY=X", pip=1e-2, digits=2, flip=""), "CHF": dict(ticker="CHF=X", pip=1e-4, digits=4, flip=""),
    "CAD": dict(ticker="CAD=X", pip=1e-4, digits=4, flip=""), "AUD": dict(ticker="AUD=X", pip=1e-4, digits=4, flip="AUDUSD"), "NZD": dict(ticker="NZD=X", pip=1e-4, digits=4, flip="NZDUSD")}
FEATURES = ["r", "v5", "v20", "gap", "rng", "dir", "streak", "dow_s", "dow_c", "all_r", "all_gap"]


def parts(d):
    mid = (d.high + d.low) / 2
    r = np.log(mid).diff()
    ew = np.sqrt((r.fillna(0) ** 2).ewm(alpha=.06).mean())
    return mid, r, ew


def basket(bars):
    """Average move and average end-of-day gap of the dollar against all the other currencies."""
    a = {m: (p[1] / p[2], np.log(d["last"] / p[0]) / p[2]) for m, d in bars.items() for p in [parts(d)]}
    return pd.DataFrame({"all_r": pd.DataFrame({m: v[0] for m, v in a.items()}).mean(axis=1), "all_gap": pd.DataFrame({m: v[1] for m, v in a.items()}).mean(axis=1)})


def features(d, B):
    """d: finished days with open, high, low and last (the first price of the next day)."""
    mid, r, ew = parts(d)
    X = pd.DataFrame({"r": r / ew, "v5": r.rolling(5).std() / ew, "v20": r.rolling(20).std() / ew, "gap": np.log(d["last"] / mid) / ew, "rng": np.log(d.high / d.low) / ew, "dir": np.sign(r)}, index=d.index)
    s = np.sign(r)
    X["streak"] = ((s.groupby((s != s.shift()).cumsum()).cumcount() + 1) * s).clip(-8, 8)
    X["dow_s"], X["dow_c"] = np.sin(2 * np.pi * d.index.day_of_week / 5), np.cos(2 * np.pi * d.index.day_of_week / 5)
    return X.join(B).reindex(columns=FEATURES), ew, mid


# ---------- downloads (Yahoo Finance) ----------
def _utc(q):
    q.index = (q.index.tz_localize("UTC") if q.index.tz is None else q.index).tz_convert("UTC")
    return q[["Open", "High", "Low", "Close"]].dropna()


def _history(m, **k):
    import yfinance as yf
    q = yf.Ticker(MARKETS[m]["ticker"]).history(auto_adjust=False, **k)
    if q.empty:
        raise RuntimeError(f"No data for USD/{m}. Check the internet connection.")
    return q


def daily(m, period="2y"):
    """Finished days with the first price of the next day, and today's unfinished bar."""
    q = _history(m, period=period, interval="1d")
    q.index = pd.to_datetime(q.index.date)
    return split(q[q.index.day_of_week < 5][["Open", "High", "Low", "Close"]].dropna().rename(columns=str.lower))


def split(q):
    d = q[~q.index.duplicated(keep="last")].sort_index()
    day = d.iloc[:-1].assign(last=d.open.shift(-1).iloc[:-1])
    return day.dropna(), d.index[-1], {k: float(d[k].iloc[-1]) for k in ("open", "high", "low", "close")}


def quotes():
    """Latest one-minute price of every market: {market: (price, unix time)}."""
    import yfinance as yf
    T = {v["ticker"]: k for k, v in MARKETS.items()}
    q = yf.download(list(T), period="1d", interval="1m", progress=False, auto_adjust=False, threads=True)["Close"]
    q.index = q.index.tz_localize("UTC") if q.index.tz is None else q.index.tz_convert("UTC")
    out = {}
    for t, m in T.items():
        s = q[t].dropna() if t in q else q.iloc[:0, 0]
        if len(s):
            out[m] = (float(s.iloc[-1]), s.index[-1].timestamp())
    if not out:
        raise RuntimeError("No prices. Check the internet connection.")
    return out


def quote(m):
    """Latest price of one market and its unix time."""
    q = _utc(_history(m, period="1d", interval="1m"))
    return float(q.Close.iloc[-1]), q.index[-1].timestamp()


def bars(m, since):
    """Bars from a moment (unix milliseconds) until now: one-minute bars for the last days, hourly bars for anything older."""
    import time
    old = time.time() - since / 1000 > 5 * 86400
    q = _utc(_history(m, period="3mo" if old else "5d", interval="1h" if old else "1m"))
    t = (q.index - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(milliseconds=1)
    return [(int(a), *map(float, r)) for a, r in zip(t, q.to_numpy()) if a >= since], 3600000 if old else 60000


def candles(m, tf, period):
    return _history(m, period=period, interval=tf)[["Open", "High", "Low", "Close"]].dropna() if tf == "1d" else _utc(_history(m, period=period, interval=tf))


def hours(m, period="1y"):
    """Hourly bars of each London day, to see whether the stop or the target came first."""
    q = _utc(_history(m, period=period, interval="1h"))
    q.index = q.index.tz_convert("Europe/London")
    return {k: g.to_numpy() for k, g in q.groupby(q.index.tz_localize(None).normalize())}


def hourly(m, period="6mo"):
    """Hourly bars of the trading week (London time), the last one may still be running."""
    q = _utc(_history(m, period=period, interval="1h")).rename(columns=str.lower)
    return q[(q.index.tz_convert("Europe/London").day_of_week < 5) & ~q.index.duplicated(keep="last")]
