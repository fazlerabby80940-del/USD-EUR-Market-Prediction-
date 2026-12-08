"""What the candles say now: candle pictures for the CNN, buying and selling pressure, support and resistance, named patterns and the clock.
The training (src/candle_cnn.py) and the dashboard both use these functions, so the model sees the same thing in both places. Only numpy and pandas are needed."""
from pathlib import Path
import numpy as np
import pandas as pd

N, H = 48, 48                                                     # candles in a picture, height of a picture in pixels
FRAMES = (1, 4, 24)                                               # hours in one candle of the three pictures
NEED = N * 24 + 24                                                # hours of history needed before the first reading
PATTERNS = ["bull_engulf", "bear_engulf", "hammer", "star", "morning", "evening", "soldiers", "crows", "strong_buy", "strong_sell"]
SIDE = dict(zip(PATTERNS, (1, -1, 1, -1, 1, -1, 1, -1, 1, -1)))


def rolled(o, h, l, c):
    """For every hour the candle of the last 1, 4 and 24 hours that ends with it."""
    out = []
    for k in FRAMES:
        first = np.r_[np.full(k - 1, np.nan), o[:len(o)-k+1]]
        out.append((first, pd.Series(h).rolling(k).max().to_numpy(), pd.Series(l).rolling(k).min().to_numpy(), c))
    return out


def pictures(roll, idx):
    """Black and white candle pictures (len(idx), 3, H, 3N) ending with each hour in idx: a candle is three pixels wide, open on the left, high to low in the middle, close on the right."""
    out = np.zeros((len(idx), len(FRAMES), H, 3 * N), np.float32)
    y = np.arange(H)[None, :, None]
    for j, k in enumerate(FRAMES):
        O, Hi, Lo, C = (a[idx[:, None] - k * np.arange(N)[::-1]] for a in roll[j])
        lo, hi = Lo.min(1, keepdims=True), Hi.max(1, keepdims=True)
        s = lambda a: np.rint((a - lo) / np.maximum(hi - lo, 1e-9) * (H - 1)).astype(int)[:, None]
        a, b = s(Lo), s(Hi)
        out[:, j, :, 0::3] = y == s(O)
        out[:, j, :, 1::3] = (y >= a) & (y <= b)
        out[:, j, :, 2::3] = y == s(C)
    return out


def patterns(d, A):
    o, h, l, c = d.open, d.high, d.low, d.close
    R, body = (h - l).clip(lower=1e-9), c - o
    up, dn, b1, b2, o1, c1 = h - np.maximum(o, c), np.minimum(o, c) - l, body.shift(1), body.shift(2), o.shift(1), c.shift(1)
    small, size, press = body.abs() < .3 * R, body.abs(), ((c - l) - (h - c)) / R
    return pd.DataFrame({
        "bull_engulf": (b1 < 0) & (body > 0) & (c >= o1) & (o <= c1) & (size > b1.abs()) & (size > .3 * A), "bear_engulf": (b1 > 0) & (body < 0) & (c <= o1) & (o >= c1) & (size > b1.abs()) & (size > .3 * A),
        "hammer": small & (dn > 2 * size) & (dn > .6 * R) & (R > .6 * A) & (c1 < c.shift(7)), "star": small & (up > 2 * size) & (up > .6 * R) & (R > .6 * A) & (c1 > c.shift(7)),
        "morning": (b2 < -.5 * A) & (b1.abs() < .3 * A) & (body > .5 * A), "evening": (b2 > .5 * A) & (b1.abs() < .3 * A) & (body < -.5 * A),
        "soldiers": (body > .3 * A) & (b1 > .3 * A) & (b2 > .3 * A), "crows": (body < -.3 * A) & (b1 < -.3 * A) & (b2 < -.3 * A),
        "strong_buy": (press > .8) & (R > 1.5 * A), "strong_sell": (press < -.8) & (R > 1.5 * A)}, index=d.index)


def pressure(d, k):
    """Share of the movement of the last k hours that ended in the buyers' favour, 0 to 1. Spot currencies have no volume, so it comes from where each candle closed inside its range."""
    R = d.high - d.low
    return (d.close - d.low).rolling(k).sum() / R.rolling(k).sum().clip(lower=1e-9)


def features(d, pip):
    """Numbers beside the pictures, known when each hour has closed. d: hourly open, high, low, close with a UTC index."""
    o, h, l, c = d.open, d.high, d.low, d.close
    A = (h - l).rolling(120).mean()
    A = A.clip(lower=pip)
    F = pd.DataFrame(index=d.index)
    for k in (1, 3, 6, 12, 24, 72):
        F[f"press{k}"] = pressure(d, k) - .5
        F[f"move{k}"] = (c - c.shift(k)) / (A * k ** .5)
    for k in (24, 120, 480):                                      # support and resistance: the lows and highs of the last day, week and month
        F[f"res{k}"], F[f"sup{k}"] = ((h.rolling(k).max() - c) / A).clip(0, 30), ((c - l.rolling(k).min()) / A).clip(0, 30)
    step = 100 * pip
    F["round"] = (c / step - np.rint(c / step)) * step / A        # distance to the nearest round price
    for k in (20, 50, 200):
        F[f"ma{k}"] = (c - c.rolling(k).mean()) / (A * k ** .5)
    g = c.diff()
    u, v = g.clip(lower=0).ewm(alpha=1 / 14).mean(), (-g).clip(lower=0).ewm(alpha=1 / 14).mean()
    F["rsi"] = u / (u + v).clip(lower=1e-12) - .5
    F["busy1"], F["busy6"], F["busy24"] = np.log(((h - l) / A).clip(lower=.05)), np.log((h - l).rolling(6).mean() / A), np.log((h - l).rolling(24).mean() / A)
    nxt = (d.index + pd.Timedelta(hours=1)).tz_convert("Europe/London")       # the hour that comes next
    for k in (1, 2, 3):
        F[f"hs{k}"], F[f"hc{k}"] = np.sin(2 * np.pi * k * nxt.hour / 24), np.cos(2 * np.pi * k * nxt.hour / 24)
    F["fri"], F["mon"] = (nxt.dayofweek == 4).astype(float), (nxt.dayofweek == 0).astype(float)
    P = patterns(d, A)
    for k in PATTERNS:
        F[k] = P[k].astype(float)
    return F.astype(float), A, P


# ---------- the networks, in numpy ----------
def conv(x, w, b, stride, pad):
    x = np.pad(x, ((0, 0), (0, 0), (pad[0], pad[0]), (pad[1], pad[1])))
    v = np.lib.stride_tricks.sliding_window_view(x, w.shape[2:], (2, 3))[:, :, ::stride[0], ::stride[1]]
    n, c, a, d = v.shape[:4]
    y = v.transpose(0, 2, 3, 1, 4, 5).reshape(n * a * d, -1) @ w.reshape(len(w), -1).T + b
    return np.maximum(y, 0).reshape(n, a, d, -1).transpose(0, 3, 1, 2)


class Reader:
    """Six small networks: three look at the pictures only, three at the pictures and the numbers; three more use the numbers only. The answer is their average."""
    def __init__(s, f=Path(__file__).with_name("pulse.npz")):
        z = np.load(f, allow_pickle=False)
        s.z = {k: z[k] for k in z.files}
        s.n, s.cols = int(s.z["n"]), [str(c) for c in s.z["cols"]]

    def __call__(s, pics, F):
        """-> (chance that the next 4 and 24 hours rise, size of the next hour and the next 4 hours as a multiple of the average hour)"""
        Z = np.clip((F - s.z["mean"]) / s.z["std"], -6, 6).astype(np.float32)
        out = 0
        for i in range(s.n):
            g, e = (lambda k, i=i: s.z.get(f"{i}.{k}")), []
            if g("c0w") is not None:
                x = pics - np.float32(.1)
                for j in range(4):
                    x = conv(x, g(f"c{j}w"), g(f"c{j}b"), (2, 3) if j == 0 else (2, 2), (2, 0) if j == 0 else (1, 1))
                e.append(np.maximum(x.reshape(len(x), -1) @ g("ew").T + g("eb"), 0))
            if g("aw") is not None:
                e.append(np.maximum(np.maximum(Z @ g("aw").T + g("ab"), 0) @ g("bw").T + g("bb"), 0))
            out = out + np.concatenate(e, 1) @ g("ow").T + g("ob")
        out = out / s.n
        return 1 / (1 + np.exp(-out[:, :2] * s.z["slope"])), np.exp(out[:, 2:] + s.z["shift"])


# ---------- one market ----------
def levels(d, A, k=480, w=6):
    """Support and resistance: turning points of the last k hours, joined when they are close. [(price, touches, hours since the last touch)]"""
    q = d.iloc[-k:]
    hi, lo = q.high.to_numpy(), q.low.to_numpy()
    n = len(q)
    P = [(hi[i], i) for i in range(w, n - w) if hi[i] == hi[i-w:i+w+1].max()] + [(lo[i], i) for i in range(w, n - w) if lo[i] == lo[i-w:i+w+1].min()]
    out = []
    for p, i in sorted(P):
        if out and p - np.mean([x[0] for x in out[-1]]) < .6 * A:
            out[-1].append((p, i))
        else:
            out.append([(p, i)])
    return [(float(np.mean([x[0] for x in g])), len(g), int(n - 1 - max(x[1] for x in g))) for g in out]


def near(L, price, n=2):
    """The strongest near levels below and above the price."""
    up, dn = [x for x in L if x[0] > price], [x for x in L if x[0] < price][::-1]
    f = lambda q: sorted(sorted(q[:5], key=lambda x: -x[1])[:n], key=lambda x: abs(x[0] - price))
    return f(dn), f(up)


ENTRY = range(1, 17)                                              # London hours in which the direction was trained and tested
OUTCOME = ["real4", "real24", "range1", "range4"]
COLUMNS = ["time", "m", "price", "buyers", "up4", "up24", "move1", "move4", "support", "resistance", "patterns"] + OUTCOME + ["made"]


def readings(R, d, m, pip, idx):
    """The reading after each finished hour in idx (rows of d). Nothing after that hour is used."""
    F, A, P = features(d, pip)
    roll = rolled(*(d[k].to_numpy() for k in ("open", "high", "low", "close")))
    up, mv = np.empty((len(idx), 2)), np.empty((len(idx), 2))
    for k in range(0, len(idx), 64):
        up[k:k+64], mv[k:k+64] = R(pictures(roll, idx[k:k+64]), F[R.cols].to_numpy(np.float32)[idx[k:k+64]])
    press, rows = pressure(d, 6).to_numpy(), []
    hour = (d.index + pd.Timedelta(hours=1)).tz_convert("Europe/London").hour
    for j, i in enumerate(idx):
        c, a = float(d.close.iloc[i]), float(A.iloc[i])
        s, r = near(levels(d.iloc[:i+1], a), c, 1)
        ok = hour[i] in ENTRY
        rows.append(dict(time=d.index[i] + pd.Timedelta(hours=1), m=m, price=c, buyers=press[i], up4=up[j, 0] if ok else np.nan, up24=up[j, 1] if ok else np.nan, move1=mv[j, 0] * a / pip, move4=mv[j, 1] * a / pip,
                         support=s[0][0] if s else np.nan, resistance=r[0][0] if r else np.nan, patterns=" ".join(k for k in PATTERNS if P[k].iloc[i])))
    return pd.DataFrame(rows, columns=COLUMNS)


def outcomes(rec, d, pip):
    """Fill in what really happened, in pips: the move from the next open to the close 4 and 24 trading hours later, and the size of the next hour and the next 4 hours."""
    at = pd.Series(np.arange(len(d)), d.index + pd.Timedelta(hours=1))
    o, h, l, c = (d[k].to_numpy() for k in ("open", "high", "low", "close"))
    for x in rec.index[rec[OUTCOME].isna().any(axis=1)]:
        i = at.get(rec.at[x, "time"])
        if i is None:
            continue
        for k in (4, 24):
            if i + k < len(d) and (d.index[i+k] - d.index[i]) <= pd.Timedelta(hours=k + 50):
                rec.at[x, f"real{k}"] = (c[i+k] - o[i+1]) / pip
        for k in (1, 4):
            if i + k < len(d) and (d.index[i+k] - d.index[i]) <= pd.Timedelta(hours=k + 50):
                rec.at[x, f"range{k}"] = (h[i+1:i+k+1].max() - l[i+1:i+k+1].min()) / pip
    return rec
