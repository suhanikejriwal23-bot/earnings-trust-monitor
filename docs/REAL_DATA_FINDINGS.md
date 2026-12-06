# Real-data findings (6 Dec 2026)

What was learned about the live sources while diagnosing "why no real data". Use it to finish the
real-data hardening task (CLAUDE.md, Pending task 1). The raw INR values below were **observed** in the
user's laptop browser (Claude desktop built-in browser) on 6 Dec 2026 between roughly 15:00 and 17:00 IST.
They are for cross-checking a local run only. They are **not** a data source and must never be typed into
the code, the CSV or the report.

## 1. Root cause: environment, not code

| Test | Result | Meaning |
| --- | --- | --- |
| Claude cloud sandbox → `query1/query2.finance.yahoo.com`, `www.nseindia.com`, `api.worldbank.org` | HTTP 403 `connect_rejected` from the egress proxy | The sandbox's network allowlist blocks these hosts. No code change can fix that. PyPI works. |
| User's laptop browser → Yahoo chart + fundamentals-timeseries endpoints | 200, real data for KAYNES, DIXON, SYRMA, AMBER, AVALON | The data exists and the URL pattern yfinance uses works from an Indian residential connection. |
| User's laptop browser → NSE APIs | Mixed (table below) | Some endpoints moved or are blocked; code must change. |

Conclusion: run the data pull on the laptop (or Streamlit Cloud). In Claude Code on the laptop, the
terminal has normal internet, so `python test_run.py` can be run directly.

## 2. yfinance (checked against yfinance 1.8.0, the latest on PyPI on 6 Dec 2026)

- Same public API as 0.2.x: `Ticker.income_stmt / balance_sheet / cashflow`, `quarterly_*`, `history`,
  `fast_info`, `info`, `dividends`.
- Statements come from
  `https://query2.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/{SYM}?symbol={SYM}&type=annual<Key>,...&period1=...&period2=...`
  (`scrapers/fundamentals.py::_get_financials_time_series`, keys from `const.fundamentals_keys`:
  financials 103, balance-sheet 149, cash-flow 123; chunked fallback 60 keys).
- Index labels come back CamelCase internally and are converted to titles ("Total Revenue"), which is what
  `standardise.SCHEMA` expects.
- New exceptions to catch: `YFRateLimitError`, `YFTickerMissingError` (in `yfinance.exceptions`).
- yfinance ≥1.x uses `curl_cffi` for browser impersonation; pin it.
- Versions seen on PyPI: yfinance 1.8.0, curl_cffi 0.17.0, nsepython 2.101, streamlit 1.68.0, anthropic 2.17.0.

### Field-mapping coverage seen in the browser probe

68–70 of the 77 `type` keys requested returned data per company. Annual history: 4–5 fiscal years.

| Item | KAYNES | Note for the code |
| --- | --- | --- |
| Revenue FY26 | 36,263,540,000 (INR) | → ₹3,626.35 cr |
| Net income FY26 | 3,638,900,000 | → ₹363.89 cr |
| Operating cash flow FY23 / FY24 / FY25 / FY26 | −416,020,000 / 877,090,000 / −823,160,000 / −6,004,040,000 | CFO negative 3 of 4 years → K4/A1/A4 will matter |
| Accounts receivable FY26 | 15,276,150,000 | |
| Total debt FY26 | 9,128,730,000 | |
| Shares (ordinary) | 67,034,654 | |
| RepaymentOfDebt | FY23 only | DSCR principal missing for later years → show DATA NEEDED |
| CashDividendsPaid | absent | Kaynes pays no dividend; `Ticker.dividends` has no events |
| Quarterly operating cash flow | absent | Indian firms report CF half-yearly; expected |

DIXON has `CashDividendsPaid` and dividend events, so the dividend fallback can be tested on it.

## 3. NSE (moved to www.nseindia.in on the user's network)

`www.nseindia.com` redirects to `https://www.nseindia.in`. Attachments sit on `nsearchives.nseindia.in`.
Prime cookies with a GET of the home page on the same host before calling `/api/...`.

| Endpoint (on `https://www.nseindia.in`) | Status | Keys seen | Use |
| --- | --- | --- | --- |
| `/api/corporate-share-holdings-master?index=equities&symbol=X` | Works. List of records | `date` ("30-SEP-2026"), `pr_and_prgrp` ("53.31"), `public_val`, `revisedStatus`, … | Promoter % by quarter (P5 promoter_change) |
| `/api/corporate-announcements?index=equities&symbol=X` | Works. List | `an_dt` ("05-Dec-2026 15:16:36"), `desc`, `attchmntText`, `attchmntFile`, `sort_date`, `hasXbrl` | A12 / gov_events keyword scan |
| `/api/results-comparision?symbol=X` | Works | `resCmpData` with `re_*` fields, e.g. `re_con_pro_loss`, `re_debt_ser_cov`, `re_create_dt` | Optional cross-check source (quarterly P&L, DSCR as filed) |
| `/api/historicalOR/cm/equity?symbol=X&series=["EQ"]&from=dd-mm-yyyy&to=dd-mm-yyyy` | Works | `{"data":[{CH_SYMBOL, CH_SERIES, CH_TIMESTAMP "2026-12-04", CH_CLOSING_PRICE, CH_LAST_TRADED_PRICE, …}]}` | Fallback for FY-end close and last price if Yahoo history fails |
| `/api/corporate-pledgedata?index=equities&symbol=X` | Returns `{"comNameList":[],"data":[]}` for **every** symbol tried | — | Pledge dataset is empty site-wide |
| `/api/corporate-pledge-holding` | `{"NUMBER_OF_COMPANY":"0"}` | — | Confirms the site-wide gap |
| `/api/quote-equity?symbol=X` | 403 (Akamai) | — | Drop it |
| `/api/historical/cm/equity`, `securityArchives` | 503 | — | Do not use |

**Pledge rule:** an empty pledge response is **missing data, not zero pledge**. Show
"DATA NEEDED: promoter pledge %, latest quarter, NSE/BSE shareholding pattern (Table II, 'Shares pledged or
otherwise encumbered') or the SAST Reg 31 disclosures". P5 then runs on the metrics that exist; if under half
of P5's weight is available the pillar shows "insufficient data" (existing rule).
A BSE alternative (`api.bseindia.com` shareholding/pledge) was **not** tested — mark it "beyond course,
untested" if added.

**Resolved (6 Dec 2026, live):** the shareholding-pattern master (`corporate-share-holdings-master`) links each
quarter's XBRL filing on `nsearchives.nseindia.in`. That filing carries the promoter pledge declaration and, if
yes, the pledged share count (current taxonomy `NumberOfSharesEncumberedUnderPledged`; older taxonomy
`PledgedOrEncumberedNumberOfShares`). Parsed for the latest 6 quarters (`data_fetch.parse_shp_pledge`). Tested:
Kaynes declares no pledge (0%, cited to the filing); JPPOWER 72.99%; CCD Mar-2019 69.11%. All five EMS firms: 0%
for 6 quarters. Filings before 2018 have no XBRL (link ends in `/-`); for the CCD back-test the pledge comes from
the MGT-9 extract in each annual report instead.

## 4. World Bank

`https://api.worldbank.org/v2/country/IND/indicator/NY.GDP.DEFL.ZS?format=json&per_page=60` — works from the
laptop (1966–2025); `diagnose.py` checks it.

## 5. Laptop run in Claude Code (6 Dec 2026, ~18:50 IST)

`python diagnose.py` and `python test_run.py --refresh --all-peers` from the laptop:

| Source | Result |
| --- | --- |
| Yahoo (query1/query2, fc) | Reachable. Annual IS/BS/CF for all 5 tickers, 4–5 FYs; quarterly IS/BS; no quarterly CF except DIXON (half-yearly filers) |
| NSE `www.nseindia.in` | Shareholding (15–40 quarters) and announcements (242–1,166) OK. `.com` redirects to `.in` |
| NSE pledge | `corporate-pledgedata` returns `{"comNameList":[],"data":[]}` for every symbol; `corporate-pledge-holding` returns `{"data":[{"NUMBER_OF_COMPANY":"0",...}]}` → shown as DATA NEEDED |
| NSE `quote-equity` | 403; removed from the code (no metric used it) |
| World Bank deflator | OK, 1966–2025, base 2022 = 100 |
| Dividend events | DIXON 9, SYRMA 4, AMBER 2 (last 2020), KAYNES 0, AVALON 0 |
| BSE annual reports (CCD) | FY16–FY19 PDFs download from `bseindia.com/bseplus/AnnualReport/539436/539436{0316..0319}.pdf`; FY20 404. FY15 report: `bseindia.com/HIS_ANN_RPT/HISTANNR/2015/COFFEE_DAY_ENTERPRISES_LTD-539436-MARCH-2015.PDF` |

Mapping fixes made after reading the real frames:
- Beneish "securities": Yahoo's *Other Short Term Investments* is inside current assets; using it made AQI
  negative for Kaynes FY26. Now the non-current lines (*Investmentin Financial Assets*, *Long Term Equity
  Investment*, *Investment Properties*); *Available For Sale Securities* is a subset and is left out.
- Ind AS "Other income": Yahoo splits it into *Interest Income Non Operating* + *Other Non Operating Income
  Expenses*; the old mapping used only the second (Kaynes FY26: 4.66 cr vs 101.47 cr interest income).
