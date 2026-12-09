# USD/EUR daily dataset, version 9

Daily data for forecasting the US dollar against the euro: 2,516 trading days from 4 January 2016 to 31 August 2026. The year 2020 is left out on purpose (pandemic).
Collected by the author from public market sources, then checked against independent sources; every corrected or filled cell is listed.

## Files

This public folder holds the open columns only. The full file with all 29 columns is kept by the author until the owners of the restricted columns give permission.

| File | Content |
|---|---|
| `USD_EUR_Dataset_v9_open.csv` | The 17 columns without the red ones. **For a public release** |
| `fetch_restricted.py` | Adds close substitutes of the red columns from Yahoo Finance, for the user's own use |
| `columns.csv` | Meaning, unit, source and licence status of every column |
| `changes_v9.csv` | Cells of the open columns corrected or filled in version 9: date, column, old value, new value, source |
| `filled_cells.csv` | Holidays and single missing days carried forward from the previous day, or volume 0 on stock market holidays |
| `CITATION.cff` | How to cite |

## Licence status of the columns

| Status | Columns | What to do |
|---|---|---|
| RESTRICTED (red) | Gold, Silver (LBMA / ICE Benchmark Administration); DXY, 5 columns (ICE); S&P 500, 5 columns (S&P Dow Jones Indices) | Publish only with permission of the owner. Otherwise publish the open file with `fetch_restricted.py` |
| CHECK TERMS (yellow) | USD/EUR, 4 columns (Yahoo Finance, Investing.com, hourly EUR/USD); news, 3 columns (Forex Factory calendar) | Read the terms of each provider before publishing |
| OPEN (green) | Date, oil (EIA), US and German 10-year yields, inflation, unemployment, policy rate, source columns | Publish with the source named |

## How the data were checked

- USD/EUR: against the Federal Reserve H.10 noon rate on 2,400 days; inside the daily range (2 pips tolerance) on 95–100% of days in each year. The last price of a day is the first price of the next day.
- Oil: equal to EIA. Gold and silver: replaced by LBMA prices (2016–2025) and spot prices (2026).
- S&P 500: Yahoo Finance for 2016–2018 and two sites for March–August 2023; later years checked by monthly averages only.
- German yield: 72 days from the Deutsche Bundesbank. News: 1,177 of 1,183 entries found in a public copy of the calendar.
- Inflation and unemployment hold only the figure already published on that day, so the data do not leak the future.

## Licence

The author's own work (selection, structure, checks, change lists) is released under CC BY 4.0. The values of each column remain under the terms of their source (see above).
