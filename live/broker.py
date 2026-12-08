"""Demo broker: market, limit and stop orders, stop loss, take profit, trailing stop, margin and spread, at real prices. Nothing is ever sent to a real broker.
Prices are units of the other currency per US dollar. Size is in dollars, the account is in dollars. Bars hold the middle price; buying costs half the spread more, selling half the spread less."""
import json
import time
from pathlib import Path

from markets import MARKETS

SPREAD = {"EUR": 1.0, "GBP": 1.2, "JPY": 1.2, "CHF": 1.5, "CAD": 1.5, "AUD": 1.2, "NZD": 1.8}          # pips; usual sizes at retail brokers, fixed here
WARN, STOP_OUT = 100, 50                                                                             # margin level in %


class Refused(Exception):
    """An order that cannot be placed. The text is a code that the page translates."""


def fresh(balance=10000.0, leverage=30):
    return {"v": 2, "balance": float(balance), "start": float(balance), "leverage": leverage, "positions": [], "orders": [], "history": [], "seq": 0, "seen": int(time.time() * 1000)}


def half(m):
    return SPREAD[m] * MARKETS[m]["pip"] / 2


def out_price(p, mid):
    return mid - p["side"] * half(p["m"])


def profit(p, out, usd=None):
    return p["side"] * (out - p["entry"]) * (usd or p["usd"]) / out


def pips(p, out):
    return p["side"] * (out - p["entry"]) / MARKETS[p["m"]]["pip"]


def summary(a, mid):
    pl = sum(profit(p, out_price(p, mid[p["m"]])) for p in a["positions"] if p["m"] in mid)
    used = sum(p["usd"] for p in a["positions"]) / a["leverage"]
    eq = a["balance"] + pl
    return {"equity": eq, "open": pl, "margin": used, "free": eq - used, "level": eq / used * 100 if used else None}


def check_levels(side, ref, sl, tp):
    if sl is not None and side * (ref - sl) <= 0:
        raise Refused("sl_side")
    if tp is not None and side * (tp - ref) <= 0:
        raise Refused("tp_side")


def number(x, lo, hi):
    if x is None or x == "":
        return None
    x = float(x)
    if not lo <= x <= hi:
        raise Refused("bad_number")
    return x


def place(a, q, mid, now):
    m, side, kind = q["m"], 1 if q["side"] > 0 else -1, q.get("type", "market")
    if m not in MARKETS or kind not in ("market", "limit", "stop"):
        raise Refused("bad_number")
    usd = number(q["usd"], 1000, 1e7)
    sl, tp, trail = (number(q.get(k), 0, 1e6) for k in ("sl", "tp", "trail"))
    if usd is None or (trail is not None and trail <= 0):
        raise Refused("bad_number")
    a["seq"] += 1
    o = dict(id=a["seq"], m=m, side=side, usd=round(usd), sl=sl, tp=tp, trail=trail, until=q.get("until"), signal=bool(q.get("signal")), note=str(q.get("note", ""))[:300])
    ask = mid[m] + side * half(m)
    if kind == "market":
        check_levels(side, out_price(o, mid[m]), sl, tp)
        if usd / a["leverage"] > summary(a, mid)["free"]:
            raise Refused("margin")
        a["positions"].append(o | {"entry": ask, "opened": now, "best": mid[m]})
        return
    price = number(q.get("price"), 1e-6, 1e6)
    if price is None:
        raise Refused("no_price")
    if (kind == "limit") == (side * (price - ask) >= 0):                       # a limit waits for a better price, a stop for a worse one
        raise Refused("limit_side" if kind == "limit" else "stop_side")
    check_levels(side, price, sl, tp)
    a["orders"].append(o | {"type": kind, "price": price, "placed": now})


def finish(a, p, out, why, now, usd=None):
    usd = min(usd or p["usd"], p["usd"])
    g = profit(p, out, usd)
    a["balance"] += g
    a["history"].append({k: p[k] for k in ("id", "m", "side", "entry", "opened", "sl", "tp", "signal", "note")} | {"usd": usd, "exit": out, "closed": now, "why": why, "pnl": g, "pips": pips(p, out), "balance": a["balance"]})
    if usd >= p["usd"]:
        a["positions"].remove(p)
    else:
        p["usd"] -= usd


def close(a, i, mid, now, usd=None):
    p = next((p for p in a["positions"] if p["id"] == i), None)
    if not p:
        raise Refused("gone")
    finish(a, p, out_price(p, mid[p["m"]]), "hand", now, number(usd, 1000, 1e7))


def modify(a, i, q, mid):
    for p in a["positions"] + a["orders"]:
        if p["id"] == i:
            sl, tp, trail = (number(q[k], 0, 1e6) if k in q else p[k] for k in ("sl", "tp", "trail"))
            check_levels(p["side"], p["price"] if "price" in p else out_price(p, mid[p["m"]]), sl, tp)
            p |= {"sl": sl, "tp": tp, "trail": trail, "note": str(q.get("note", p["note"]))[:300]}
            return
    for p in a["history"]:
        if p["id"] == i and "note" in q:
            p["note"] = str(q["note"])[:300]
            return
    raise Refused("gone")


def cancel(a, i):
    n = len(a["orders"])
    a["orders"] = [o for o in a["orders"] if o["id"] != i]
    if len(a["orders"]) == n:
        raise Refused("gone")


def bar(a, m, t, o, h, l, c, mid=None):
    """One price bar of one market that started at t (milliseconds). Orders are filled first, then stops and targets are checked.
    If a bar touches both the stop and the target, the stop counts. A jump over a level is filled at the price after the jump."""
    s, pip = half(m), MARKETS[m]["pip"]
    for q in [q for q in a["orders"] if q["m"] == m and t >= q["placed"]]:
        d = q["side"]
        if q["until"] and t >= q["until"]:
            a["orders"].remove(q)
            continue
        lo, hi, op = l + d * s, h + d * s, o + d * s
        up = (q["type"] == "stop") == (d > 0)                                     # filled when the price rises to it
        if (hi >= q["price"]) if up else (lo <= q["price"]):
            a["orders"].remove(q)
            fill = max(op, q["price"]) if up else min(op, q["price"])
            if q["usd"] / a["leverage"] > summary(a, {**(mid or {}), m: c})["free"]:
                a["history"].append({k: q[k] for k in ("id", "m", "side", "sl", "tp", "signal", "note", "usd")} | {"entry": fill, "exit": fill, "opened": t, "closed": t, "why": "no_margin", "pnl": 0.0, "pips": 0.0, "balance": a["balance"]})
                continue
            a["positions"].append({k: q[k] for k in ("id", "m", "side", "usd", "sl", "tp", "trail", "until", "signal", "note")} | {"entry": fill, "opened": t, "best": fill, "fresh": True})
    for p in [p for p in a["positions"] if p["m"] == m and t >= p["opened"]]:
        d, new = p["side"], p.pop("fresh", False)
        op, hi, lo = o - d * s, h - d * s, l - d * s
        if p.get("until") and t >= p["until"]:
            finish(a, p, op, "time", t)
            continue
        bad, good = (lo, hi) if d > 0 else (hi, lo)
        if p["sl"] is not None and d * (bad - p["sl"]) <= 0:
            finish(a, p, p["sl"] if new or d * (op - p["sl"]) > 0 else op, "stop", t)
        elif not new and p["tp"] is not None and d * (good - p["tp"]) >= 0:
            finish(a, p, p["tp"] if d * (op - p["tp"]) < 0 else op, "target", t)
        elif p["trail"]:
            p["best"] = max(p["best"], h) if d > 0 else min(p["best"], l)
            x = p["best"] - d * p["trail"] * pip
            if p["sl"] is None or d * (x - p["sl"]) > 0:
                p["sl"] = x


def stop_out(a, mid, now):
    """Like a broker: when the equity falls below half of the margin, the largest loser is closed, until the level is fine again."""
    while a["positions"]:
        s = summary(a, mid)
        if s["level"] is None or s["level"] >= STOP_OUT:
            return
        p = min(a["positions"], key=lambda p: profit(p, out_price(p, mid[p["m"]])))
        finish(a, p, out_price(p, mid[p["m"]]), "stop_out", now)


def statistics(a):
    h = [x for x in a["history"] if x["why"] != "no_margin"]
    g = [x["pnl"] for x in h]
    win, lose = [x for x in g if x > 0], [x for x in g if x <= 0]
    top = run = a["start"]
    dd = 0.0
    for x in g:
        run += x
        top = max(top, run)
        dd = max(dd, (top - run) / top * 100)
    return {"n": len(g), "wins": len(win), "total": sum(g), "mean": sum(g) / len(g) if g else 0, "avg_win": sum(win) / len(win) if win else 0, "avg_loss": sum(lose) / len(lose) if lose else 0,
            "factor": sum(win) / -sum(lose) if lose and sum(lose) < 0 else None, "drawdown": dd, "best": max(g, default=0), "worst": min(g, default=0)}


def load(f):
    f = Path(f)
    if f.exists():
        try:
            a = json.loads(f.read_text())
            if a.get("v") == 2:
                return a
        except ValueError:
            f.replace(f.with_suffix(".broken"))
    return fresh()


def save(f, a):
    t = Path(f).with_suffix(".tmp")
    t.write_text(json.dumps(a))
    t.replace(f)
