# USD dashboard

৭টা USD market-এর live দাম, 1D প্রেডিকশন, সিগন্যাল আর demo trading (EUR, GBP, JPY, CHF, CAD, AUD, NZD)।
Demo only: no order is ever sent to a real broker. Not investment advice.

## ১. GitHub থেকে চালানো (Mac-এ কিছু install লাগে না)

1. এই repository-র পাতায় সবুজ **Code** বোতাম, তারপর **Codespaces**, তারপর **Create codespace on main**।
2. প্রথমবার ২–৩ মিনিট লাগে, তারপর dashboard নিজে খোলে। না খুললে নিচে **Ports** পাতায় 8600-এর পাশের globe চাপুন।
3. কাজ শেষে github.com/codespaces-এ গিয়ে **Stop codespace** চাপুন, যাতে বিনামূল্যের সময় নষ্ট না হয়।

Dashboard চালু হওয়ার সময় GitHub থেকে নতুন code নিজে নিয়ে নেয়।

Port-টা **Private** রাখুন। Demo account ওই codespace-এ জমা থাকে।

## ২. নিজের কম্পিউটারে

**Mac:** `bash ~/Documents/USD-EUR-Market-Prediction/start_dashboard.command`   **Windows:** `start_dashboard.bat`
Browser-এ http://localhost:8600 খুলবে।

## ৩. Telegram-এ প্রতিদিনের সিগন্যাল

1. Telegram-এ **@BotFather** খুলে `/newbot` লিখুন। শেষে একটা token পাবেন। এটা পাসওয়ার্ডের মতো, কাউকে দেবেন না, কোনো ফাইলে লিখবেন না।
2. নিজের নতুন bot-কে একটা message পাঠান। তারপর **@userinfobot**-এ গিয়ে নিজের Id সংখ্যাটা নিন।
3. Repository-র **Settings → Secrets and variables → Actions → New repository secret**: `TELEGRAM_TOKEN` (token) আর `TELEGRAM_CHAT` (Id)।
4. **Actions → Daily signals to Telegram → Run workflow** চেপে পরীক্ষা করুন।

এরপর সোম থেকে শুক্র সকাল ৬টার পরপর (গ্রীষ্মে ৫টা) message আসবে। GitHub-এর timer মাঝেমধ্যে দেরি করে।

## ৪. Market এখন, CNN আর রেকর্ড

“Market এখন” পাতায় প্রতি ঘণ্টায় হিসাব হয়: buyer-seller চাপ, support-resistance, candle pattern, trend, আর একটা CNN যা 1H, 4H ও 1D candle-এর ছবি দেখে।

| না-দেখা candle-এ পরীক্ষা, ২০২২–২০২৬ | ঠিক |
|---|---|
| পরের ঘণ্টায় বেশি না কম নড়বে | 75.0% (শুধু ঘড়ি দেখে বললে 72.8%) |
| পরের ৪ ঘণ্টার দিক | 50.7% |
| পরের ২৪ ঘণ্টার দিক | 50.1% |

দিক প্রায় কয়েন টসের মতো, তাই CNN থেকে BUY বা SELL সিগন্যাল দেওয়া হয় না।

**রেকর্ড:** GitHub প্রতি ট্রেডিং দিনে দুইবার `record/` folder-এ লিখে রাখে: `signals_1d.csv` (প্রতিদিনের সিগন্যাল) আর `market_now.csv` (প্রতি ঘণ্টার হিসাব, পরে আসলে কী হয়েছে সেটাও)।

## ফাইল

| ফাইল | কাজ |
|---|---|
| `live/server.py` | দাম আনে, মডেল চালায়, সব পাতার উত্তর দেয় |
| `live/broker.py` | demo broker: market, limit, stop order, stop loss, take profit, trailing, margin |
| `live/markets.py`, `live/market.py` | Yahoo Finance-এর ডেটা আর মডেলের input |
| `live/model.npz`, `live/model_usd.npz` | থিসিসের USD/EUR মডেল, বাকি ৬টা market-এর মডেল |
| `live/pulse.py`, `live/pulse.npz` | candle-এর ছবি, চাপ, support-resistance, pattern, CNN |
| `live/record.py`, `record/` | রেকর্ড |
| `src/` | CNN শেখানো আর পরীক্ষার code (ডেটা ফাইল এখানে নেই) |
| `live/web/` | dashboard-এর চেহারা |
| `telegram/` | Telegram-এ সিগন্যাল |
| `results/` | পরীক্ষার ফল |

Chart library: TradingView Lightweight Charts (Apache 2.0). Font: Anek Bangla (SIL OFL 1.1).
