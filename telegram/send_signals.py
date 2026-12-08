"""Send the daily signals of the seven dollar markets to Telegram. It only sends a message: it cannot trade.
Needs two settings (GitHub: repository Settings, Secrets and variables, Actions):  TELEGRAM_TOKEN from @BotFather  and  TELEGRAM_CHAT, the number of your chat.
python telegram/send_signals.py          send        |   --show   print the message only   |   --chat   print the chats that wrote to your bot"""
import json
import os
import sys
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "live"))


def call(method, **q):
    token = os.environ.get("TELEGRAM_TOKEN", "")
    if not token:
        sys.exit("TELEGRAM_TOKEN is missing.")
    r = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}", json.dumps(q).encode(), {"Content-Type": "application/json"})
    try:
        return json.load(urllib.request.urlopen(r, timeout=30))
    except urllib.error.HTTPError as e:
        sys.exit(f"Telegram answered {e.code}: {json.load(e).get('description')}")          # never prints the token


def right_time():
    """GitHub knows only UTC. Two timers are set, one for winter and one for summer; only the one that is just after midnight in London may send."""
    timer = os.environ.get("TIMER", "")
    if not timer:
        return True
    summer = pd.Timestamp.now(tz="Europe/London").utcoffset() != pd.Timedelta(0)
    return (timer.split()[1] == "23") == summer


def message():
    import server as s
    M, c = s.model_output(), s.clock()
    if c["state"] == "wait":                                             # the first price of the new day can take a few minutes
        import time
        for _ in range(10):
            time.sleep(60)
            s.CACHE["data"] = (0, s.CACHE["data"][1])
            M, c = s.model_output(), s.clock()
            if c["state"] != "wait":
                break
    if c["state"] not in ("go", "late"):
        return None
    f = lambda t: f"{t:%d %b, %I:%M %p}"
    out, none = [f"USD signals, {c['start']:%A %d %B %Y}", ""], []
    for m, v in M.items():
        g = s.MARKETS[m]
        d, p, side = g["digits"], v["first"], v["side"]
        if not side or v["today"] != M["EUR"]["today"]:
            none.append("USD/" + m)
            continue
        stop = max(10, round(s.STOP * v["avg"] / g["pip"])) * g["pip"]
        out += [f"{'🟢 BUY' if side > 0 else '🔴 SELL'}  USD/{m}" + (f"  (broker: {g['flip']} {'SELL' if side > 0 else 'BUY'})" if g["flip"] else ""),
                f"First price {p:.{d}f}   Stop {p - side * stop:.{d}f}   Target {p + side * stop * s.STYLES['win'] / s.STOP:.{d}f}", ""]
    if none:
        out += ["No signal: " + ", ".join(none), ""]
    return "\n".join(out + [f"Enter until {f(c['enter_until'])}, leave by {f(c['exit'])} (Dhaka).", "From a thesis model. The direction was right on about 51% of days in tests. Not investment advice."])


if __name__ == "__main__":
    if "--chat" in sys.argv:
        for u in call("getUpdates")["result"]:
            c = (u.get("message") or u.get("channel_post") or {}).get("chat")
            if c:
                print(c["id"], c.get("title") or c.get("first_name"))
        sys.exit()
    if not right_time():
        print("The other timer sends today.")
        sys.exit()
    ready = os.environ.get("TELEGRAM_TOKEN") and os.environ.get("TELEGRAM_CHAT")
    if not ready and os.environ.get("TIMER"):
        print("Telegram is not set up yet (see README), nothing to send.")
        sys.exit()
    t = message()
    if not t:
        print("No new trading day, nothing to send.")
    elif "--show" in sys.argv or not ready:
        print(t if ready or "--show" in sys.argv else "Telegram is not set up yet (see README). The message would be:\n\n" + t)
    else:
        call("sendMessage", chat_id=os.environ["TELEGRAM_CHAT"], text=t)
        print("Sent.")
