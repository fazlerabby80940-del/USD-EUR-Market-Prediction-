"""Dashboard for seven dollar markets. Start it with start_dashboard, or:  python live/server.py
A small local web server: it loads prices from Yahoo Finance, runs the models and keeps the demo account. No order is ever sent to a real broker."""
import json
import os
import sys
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT, WEB = HERE.parent, HERE / "web"
sys.path.insert(0, str(HERE))
import broker as bk
import market as mk
import markets as ms
from markets import MARKETS
from model import Anchored, network

STOP = 0.75                                                         # stop distance as a share of the average daily range
STYLES = {"win": 0.2, "big": 1.125, "run": 0.0}                     # target distance as a share of the average daily range
FRAMES = {"1m": ("1d", 20), "5m": ("5d", 30), "15m": ("5d", 60), "1h": ("3mo", 120), "1d": ("2y", 600)}
FILE = Path(os.environ.get("DEMO_FILE", HERE / "demo_account_v2.json"))
THESIS, USD = Anchored(), Anchored(HERE / "model_usd.npz")
LOCK, CACHE, KEYS, TICKS, REV = threading.RLock(), {}, {}, {}, [0]
NOW = os.environ.get("THESIS_NOW")                                  # only for testing
CLOUD = os.environ.get("CODESPACES") == "true"
stamp = lambda t: int(pd.Timestamp(t).timestamp() * 1000)
now_ms = lambda: stamp(NOW) if NOW else int(time.time() * 1000)


def cached(key, ttl, load):
    """Keep a result for ttl seconds. If a new download fails, the last good result is used again."""
    v = CACHE.get(key)
    if v and time.time() - v[0] < ttl:
        return v[1]
    with KEYS.setdefault(key, threading.Lock()):
        v = CACHE.get(key)
        if v and time.time() - v[0] < ttl:
            return v[1]
        try:
            r = load()
            CACHE[key] = (time.time(), r)
            return r
        except Exception:
            if not v:
                raise
            CACHE[key] = (time.time() - ttl + min(ttl, 15), v[1])    # try again in 15 seconds
            return v[1]


# ---------- prices ----------
STREAM = "wss://streamer.finance.yahoo.com/?version=2"


def stream():
    """Live ticks from Yahoo. Where the stream is silent, the one-minute prices are used."""
    import logging
    logging.getLogger("yfinance").setLevel(logging.CRITICAL)
    names = {v["ticker"]: k for k, v in MARKETS.items()}

    def tick(x):
        m = names.get(x.get("id"))
        if m and x.get("price"):
            TICKS[m] = (float(x["price"]), time.time())
    while True:
        try:
            from websockets.sync.client import connect
            from yfinance.live import BaseWebSocket
            decode = BaseWebSocket(verbose=False)._decode_message
            with connect(STREAM) as w:
                asked = 0
                while True:
                    if time.time() - asked > 15:
                        w.send(json.dumps({"subscribe": list(names)}))
                        asked = time.time()
                    try:
                        tick(decode(json.loads(w.recv(timeout=15)).get("message", "")))
                    except TimeoutError:
                        pass
        except Exception:
            pass
        time.sleep(20)


def prices(look=None):
    """{market: (price, unix time, live tick?)}. The market on the screen (look) is asked more often than the others."""
    t, out = time.time(), {}
    fast = {m: v for m, v in list(TICKS.items()) if t - v[1] < 45}
    try:
        slow = cached("quotes", 12, ms.quotes) if len(fast) < len(MARKETS) else {}
    except Exception:
        slow = {}
    if look in MARKETS and look not in fast:
        try:
            q = cached("now" + look, 4, lambda: ms.quote(look))
            if look not in slow or q[1] >= slow[look][1]:
                slow = slow | {look: q}
        except Exception:
            pass
    for m in MARKETS:
        if m in fast:
            out[m] = (*fast[m], True)
        elif m in slow:
            out[m] = (*slow[m], False)
        elif "data" in CACHE and m in CACHE["data"][1]["bars"]:
            out[m] = (CACHE["data"][1]["bars"][m][2]["close"], CACHE["data"][0], False)
    return out


# ---------- model ----------
def run(model, X, ew, last, idx):
    """Forecasts for the midpoint of the next five days, made after each row in idx: centre, low and high."""
    A = np.clip((X[model.cols].to_numpy(float) - model.z["mean"]) / model.z["std"], -8, 8)
    W = np.stack([A[i-59:i+1] for i in idx])
    o = np.stack([network(W, w) for w in model.w])
    cm = np.cumsum(o[..., 0], 2)
    s, m = np.sqrt(np.cumsum(np.exp(np.clip(o[..., 1], -8, 4)), 2).mean(0) + cm.var(0)), cm.mean(0)
    f = lambda k: last[idx, None] * np.exp(ew[idx, None] * (m + k * model.z["q80"] * s))
    return f(0), f(-1), f(1)


def data():
    def load():
        with ThreadPoolExecutor(4) as ex:
            job = {m: ex.submit(ms.daily, m) for m in MARKETS if m != "EUR"}
            day, quote, today, bar = mk.fetch("2y")                    # USD/EUR with oil, shares, dollar index and interest rate, for the thesis model
            got = {"EUR": (day, today, bar | {"close": quote})}
            for m, j in job.items():
                try:
                    got[m] = j.result()
                except Exception:
                    pass                                               # a market without data is left out until the next try
        return {"bars": {m: got[m] for m in MARKETS if m in got}}
    return cached("data", 600, load)


def model_output():
    """Forecasts, signals and the record of the last 250 days. Recomputed only when new daily prices arrive."""
    d = data()
    at = CACHE["data"][0]
    if CACHE.get("model", (0,))[0] == at:
        return CACHE["model"][1]
    with KEYS.setdefault("model", threading.Lock()):
        if CACHE.get("model", (0,))[0] == at:
            return CACHE["model"][1]
        B, out = ms.basket({m: v[0] for m, v in d["bars"].items()}), {}
        for m, (day, today, bar) in d["bars"].items():
            if m == "EUR":
                X, ew, mid = mk.features(day, THESIS.z["arma"])
                model = THESIS
            else:
                X, ew, mid = ms.features(day, B)
                model = USD
            ok = X[model.cols].notna().all(axis=1).to_numpy()
            idx = np.array([i for i in range(60, len(day)) if ok[i-59:i+1].all()][-251:])
            if not len(idx) or idx[-1] != len(day) - 1:
                continue
            last, mv, pip = day["last"].to_numpy(), mid.to_numpy(), MARKETS[m]["pip"]
            c, lo, hi = run(model, X, ew.to_numpy(), last, idx)
            avg = ((day.high - day.low).rolling(20).mean()).to_numpy()
            side = np.where(np.abs(c[:, 0] - last[idx]) >= bk.SPREAD[m] * pip, np.sign(c[:, 0] - last[idx]), 0).astype(int)     # no signal when the expected move does not pay the spread
            i, j = idx[:-1], idx[:-1] + 1
            T = pd.DataFrame({"day": day.index[j].strftime("%Y-%m-%d"), "side": side[:-1], "first": last[i], "prev": mv[i], "forecast": c[:-1, 0], "low": lo[:-1, 0], "high": hi[:-1, 0], "actual": mv[j], "next": last[j], "avg": avg[i]})
            nxt = pd.bdate_range(day.index[-1] + pd.Timedelta(days=1), periods=5)
            out[m] = dict(first=float(last[-1]), prev=float(mv[-1]), side=int(side[-1]), centre=float(c[-1, 0]), lo=float(lo[-1, 0]), hi=float(hi[-1, 0]), avg=float(avg[-1]), bar=bar, today=str(pd.Timestamp(today).date()),
                          forecast=[dict(day=str(q.date()), v=float(a), lo=float(b), hi=float(e)) for q, a, b, e in zip(nxt, c[-1], lo[-1], hi[-1])], track=T, model="thesis" if m == "EUR" else "usd")
        CACHE["model"] = (at, out)
        return out


def accuracy():
    """How often the forecast was right in the last 250 days, for each market and together."""
    rows, parts = [], []
    for m, v in model_output().items():
        t = v["track"]
        s = np.sign
        q = pd.DataFrame({"mid": s(t.forecast - t.prev) == s(t.actual - t.prev), "simple": s(t["first"] - t.prev) == s(t.actual - t.prev), "first": s(t.forecast - t["first"]) == s(t.actual - t["first"]), "inside": (t.actual >= t.low) & (t.actual <= t.high)})
        parts.append(q)
        rows.append(dict(m=m, days=len(q), **q.mean().to_dict()))
    q = pd.concat(parts)
    return rows + [dict(m="ALL", days=len(q), **q.mean().to_dict())]


def result(side, b, nxt, avg, target, cost):
    """One signal: enter at the first price of the day, leave at the stop, the target or the first price of the next trading day."""
    p = b[0, 0]
    up, dn = (b[:, 1] - p, p - b[:, 2]) if side > 0 else (p - b[:, 2], b[:, 1] - p)
    x, y = (up >= target * avg) if target else np.zeros(len(b), bool), dn >= STOP * avg
    i, j = (int(v.argmax()) if v.any() else 99999 for v in (x, y))
    if i == j == 99999:
        return side * (nxt - p) - cost, "time"
    return (-STOP * avg - cost, "stop") if j <= i else (target * avg - cost, "target")


def signals():
    """Result of every signal of the last 250 days at real hourly prices."""
    def load():
        M = model_output()
        with ThreadPoolExecutor(3) as ex:
            H = {m: ex.submit(ms.hours, m) for m in M}
        out = {}
        for m, v in M.items():
            try:
                h = H[m].result()
            except Exception:
                continue
            pip, L = MARKETS[m]["pip"], []
            for r in v["track"].itertuples():
                b = h.get(pd.Timestamp(r.day))
                if r.side and b is not None and len(b) > 8 and np.isfinite(r.avg):
                    L.append({"day": r.day, "side": r.side, **{k: (lambda g: dict(pips=g[0] / pip, why=g[1], pct=g[0] / b[0, 0] * 100))(result(r.side, b, r.next, r.avg, t, bk.SPREAD[m] * pip)) for k, t in STYLES.items()}})
            out[m] = L
        return out
    return cached(f"signals{max(v['today'] for v in model_output().values())}", 6 * 3600, load)


# ---------- demo account ----------
def need(a):
    return {x["m"] for x in a["positions"] + a["orders"]}


def advance():
    """Move the account forward: every price bar since the last look, also the ones while the dashboard was off, then the price now."""
    with LOCK:
        a = bk.load(FILE)
        before = json.dumps(a)
        if need(a):
            P, t = prices(), now_ms()
            mid, done = {m: v[0] for m, v in P.items()}, a.setdefault("done", {})
            for m in need(a):
                try:
                    q, step = cached(f"bars{m}", 20, lambda m=m: ms.bars(m, done.get(m, t) - 60000))
                    for b in q:
                        if b[0] > done.get(m, t) and b[0] + step <= t:
                            bk.bar(a, m, *b, mid=mid)
                            done[m] = b[0]
                except Exception:
                    pass
                if m in P and (NOW or time.time() - P[m][1] < 120):
                    bk.bar(a, m, t, *[mid[m]] * 4, mid=mid)
            if need(a) and all(p["m"] in mid for p in a["positions"]):
                bk.stop_out(a, mid, t)
        if json.dumps(a) != before:
            bk.save(FILE, a)
            REV[0] += 1
        return a


def act(what, q):
    with LOCK:
        a = advance()
        mid, t = {m: v[0] for m, v in prices().items()}, now_ms()
        if what == "order":
            if q.get("m") not in mid:
                raise bk.Refused("no_quote")
            if clock()["state"] == "closed" and q.get("type", "market") == "market":
                raise bk.Refused("closed")
            if q.get("until") == "day":
                c = clock()
                q["until"] = stamp(c["exit"] if c["state"] in ("go", "late") else c["next"] + pd.Timedelta(days=1))
            if q["m"] not in need(a):
                a.setdefault("done", {})[q["m"]] = t
                CACHE.pop(f"bars{q['m']}", None)
            bk.place(a, q, mid, t)
        elif what == "close":
            if clock()["state"] == "closed":
                raise bk.Refused("closed")
            bk.close(a, q["id"], mid, t, q.get("usd"))
        elif what == "modify":
            bk.modify(a, q["id"], q, mid)
        elif what == "cancel":
            bk.cancel(a, q["id"])
        elif what == "reset":
            b, l = float(q.get("balance", 10000)), int(q.get("leverage", 30))
            if not 100 <= b <= 1e6 or l not in (10, 30, 50, 100, 200, 500):
                raise bk.Refused("bad_number")
            a = bk.fresh(b, l)
        bk.save(FILE, a)
        REV[0] += 1
        return account(a)


def account(a=None):
    a = a or advance()
    mid = {m: v[0] for m, v in prices().items()}
    return a | {"summary": bk.summary(a, mid), "stats": bk.statistics(a), "rev": REV[0]}


def keeper():
    while True:
        time.sleep(5)
        try:
            advance()
        except Exception:
            pass


# ---------- answers ----------
def clock():
    return mk.clock(data()["bars"]["EUR"][1], pd.Timestamp(NOW) if NOW else None)


def state():
    M = model_output()
    c = clock()
    if c["state"] == "wait" and time.time() - CACHE["data"][0] > 60:      # a new day has started: look for its first price every minute
        CACHE["data"] = (0, CACHE["data"][1])
        M = model_output()
        c = clock()
    P = prices()
    out = {}
    for m, v in M.items():
        g = MARKETS[m]
        stop = max(10, round(STOP * v["avg"] / g["pip"]))
        out[m] = {k: v[k] for k in ("first", "prev", "side", "centre", "lo", "hi", "bar", "today", "forecast", "model")} | dict(avg=v["avg"] / g["pip"], stop=stop, pip=g["pip"], digits=g["digits"], flip=g["flip"], spread=bk.SPREAD[m], price=P[m][0], at=P[m][1] * 1000, live=P[m][2])
    return dict(markets=out, clock={k: (v if k == "state" else stamp(v)) for k, v in c.items()}, fetched=CACHE["data"][0] * 1000, account=account(), styles=STYLES, stop_share=STOP, trained={"thesis": THESIS.trained_to, "usd": USD.trained_to}, cloud=CLOUD)


def tick(m=None):
    P = prices(m)
    return dict(p={m: [v[0], v[1] * 1000, v[2]] for m, v in P.items()}, rev=REV[0])


def chart(m, tf):
    def load():
        q = ms.candles(m, tf, FRAMES[tf][0])
        if tf == "1d":                                                   # Yahoo's daily close of a currency is almost its open, so the candles would have no body: a day ends where the next one starts
            q = q[(q.index.day_of_week < 5)].copy()
            q["Close"] = q.Open.shift(-1).fillna(q.Close)
            q["High"], q["Low"] = q[["High", "Close"]].max(axis=1), q[["Low", "Close"]].min(axis=1)
        t = [str(i.date()) for i in q.index] if tf == "1d" else [int(i.timestamp()) + 6 * 3600 for i in q.index]       # the chart shows Dhaka time
        return [dict(time=a, open=o, high=h, low=l, close=c) for a, o, h, l, c in zip(t, q.Open, q.High, q.Low, q.Close)]
    return cached(f"candles{m}{tf}", FRAMES[tf][1], load)


def track(m):
    v = model_output()[m]
    d = data()["bars"][m][0].tail(60)
    return dict(track=json.loads(v["track"].tail(120).to_json(orient="records")), past=[dict(day=str(i.date()), o=r.open, h=r.high, l=r.low, c=r["last"]) for i, r in d.iterrows()])


def research():
    R = ROOT / "results"
    rec = lambda f, **k: json.loads(pd.read_csv(R / f, dtype={"period": str}, **k).to_json(orient="records"))
    return dict(grid=rec("trading/win_rate_grid.csv"), luck=rec("trading/against_random.csv"), strategies=rec("trading/strategies_site.csv"), usd=rec("usd/accuracy.csv"), usd_trades=rec("usd/trades.csv"), horizon=rec("v9/results_by_horizon.csv", usecols=["h", "model", "rmse", "dir", "dir_vs_last", "cover"]))


TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".woff2": "font/woff2", ".svg": "image/svg+xml"}
GET = {"tick": lambda q: tick(q.get("m")), "state": lambda q: state(), "account": lambda q: account(), "accuracy": lambda q: accuracy(), "signals": lambda q: signals(), "research": lambda q: research(), "track": lambda q: track(q["m"]), "candles": lambda q: chart(q["m"], q["tf"])}


class Handler(BaseHTTPRequestHandler):
    def send(self, body, kind="application/json; charset=utf-8", code=200):
        if not isinstance(body, bytes):
            body = json.dumps(body, default=float).encode()
        self.send_response(code)
        for k, v in (("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-store")):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def answer(self, f):
        try:
            self.send(f())
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            try:
                self.send({"error": str(e) if isinstance(e, bk.Refused) else f"{type(e).__name__}: {e}", "refused": isinstance(e, bk.Refused)}, code=409 if isinstance(e, bk.Refused) else 503)
            except OSError:
                pass

    def local(self):
        """Only pages of this dashboard may use it, not other websites. In a GitHub codespace the private address of the codespace is allowed too."""
        ok = lambda h: h.split(":")[0] in ("localhost", "127.0.0.1") or (CLOUD and h.split(":")[0].endswith(".app.github.dev"))
        host, origin = self.headers.get("Host", ""), self.headers.get("Origin")
        return ok(host) and (origin is None or origin.split("//")[-1] == host or (CLOUD and ok(origin.split("//")[-1])))

    def do_GET(self):
        path, _, query = self.path.partition("?")
        if not self.local():
            return self.send({"error": "local only"}, code=403)
        if path.startswith("/api/"):
            q = dict(x.split("=", 1) for x in query.split("&") if "=" in x)
            f = GET.get(path[5:])
            if not f or ("m" in q and q["m"] not in MARKETS) or ("tf" in q and q["tf"] not in FRAMES):
                return self.send({"error": "not found"}, code=404)
            return self.answer(lambda: f(q))
        f = WEB / ("index.html" if path == "/" else path.lstrip("/"))
        if f.parent == WEB and f.is_file() and f.suffix in TYPES:
            return self.send(f.read_bytes(), TYPES[f.suffix])
        self.send({"error": "not found"}, code=404)

    def do_POST(self):
        what = self.path.removeprefix("/api/")
        if not self.local() or self.headers.get("Content-Type") != "application/json" or what not in ("order", "close", "modify", "cancel", "reset", "refresh"):
            return self.send({"error": "not allowed"}, code=403)
        try:
            q = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 10000)) or b"{}")
        except ValueError:
            return self.send({"error": "not allowed"}, code=400)
        if what == "refresh":
            for k in list(CACHE):
                CACHE[k] = (0, CACHE[k][1])
            return self.answer(state)
        self.answer(lambda: act(what, q))

    def log_message(self, *a):
        pass


def main():
    if not NOW:
        threading.Thread(target=stream, daemon=True).start()
    threading.Thread(target=keeper, daemon=True).start()
    first = int(os.environ.get("PORT", 8600))
    for port in range(first, first + 10):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    else:
        sys.exit("No free port. Close other copies of the dashboard and start again.")
    url = f"http://localhost:{port}"
    print(f"\n  Dashboard: {url}\n  Keep this window open. To stop: Control + C\n", flush=True)
    if not os.environ.get("NO_BROWSER") and not CLOUD:
        threading.Timer(.8, webbrowser.open, [url]).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n  Stopped.")


if __name__ == "__main__":
    main()
