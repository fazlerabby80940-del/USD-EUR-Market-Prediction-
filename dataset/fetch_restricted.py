"""Adds the restricted columns (gold, silver, DXY, S&P 500) to USD_EUR_Dataset_v9_open.csv from Yahoo Finance, for your own use.
These are close substitutes, not the exact values of the full file: gold and silver come from futures (GC=F, SI=F), not the LBMA price.
Usage: pip install yfinance pandas   then   python fetch_restricted.py   ->  USD_EUR_Dataset_v9_rebuilt.csv"""
import pandas as pd
import yfinance as yf

q = pd.read_csv("USD_EUR_Dataset_v9_open.csv")
day = pd.to_datetime(q.Date)
get = lambda t: yf.download(t, start=day.min(), end=day.max() + pd.Timedelta(days=1), progress=False, auto_adjust=False).droplevel(1, axis=1)
fill = lambda s: s.reindex(day).ffill().to_numpy()          # holidays: the previous day, as in the full file
g, s, x, p = get("GC=F"), get("SI=F"), get("DX-Y.NYB"), get("^GSPC")
q["Gold Price"], q["Silver Price"] = fill(g.Close), fill(s.Close)
for k in ("Open", "High", "Low", "Close"):
    q[f"US Dollar Index (DXY)_{k}"] = fill(x[k])
q["US Dollar Index (DXY)_Average"] = q["US Dollar Index (DXY)_Close"].pct_change()
for k in ("Close", "Open", "High", "Low"):
    q[f"S&P500_{k}"] = fill(p[k])
q["S&P500_Volume"] = p.Volume.reindex(day).fillna(0).to_numpy()
order = pd.read_csv("columns.csv").column
q[list(order)].to_csv("USD_EUR_Dataset_v9_rebuilt.csv", index=False)
print("Written USD_EUR_Dataset_v9_rebuilt.csv,", len(q), "days")
