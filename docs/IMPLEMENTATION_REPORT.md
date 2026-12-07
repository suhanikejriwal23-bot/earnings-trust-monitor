# Implementation report: online version

7 December 2026. Website: https://earnings-trust-monitor.streamlit.app/ (address unchanged). Extra cost: ₹0.

## In short

- Companies with accounts online: **31, up from 9**. All 2,649 NSE companies can be searched; the rest need an upload.
- **Automatic share prices: none.** Showing NSE or BSE prices on a public site needs an exchange licence. Every free feed checked forbids it.
- 37 companies tested through all 12 pages in online mode: 31 have accounts, 0 had errors. The live site was also tested in a browser.
- The original EMS results on your own computer are unchanged.

## Problems found and fixed

See [WEBSITE_FIX_TRACKER.md](../WEBSITE_FIX_TRACKER.md).

## Financial statement coverage

| Source | Companies | Years |
|---|---|---|
| Stored annual-report figures | 29 | FY26 for all; two to four years each |
| US SEC EDGAR, automatic | 2 more (Infosys, Dr. Reddy's) | FY21 to FY25 |
| Visitor's upload | Any company | Two years per annual report |

- 3,416 stored figures from 44 reports. Each has its document, page and the printed line it came from.
- **Read by rule, not by AI.** A parser finds the consolidated statements, reads both years and tests the balance sheet, profit and cash flow. A report that fails a hard test is rejected.
- **Accuracy tests:** against 790 figures verified by hand earlier, 785 agreed; two of the five differences are restated figures. Against Yahoo, on your computer only, the remaining gaps were
  mostly definitions, such as a bank's standalone against group accounts. Real misreads found this way were fixed.
- **A person should still spot-check** a few lines of any company quoted in the report.
- Quarterly statements and general accounting notes are not loaded online.

## Market prices

| Wanted | Result |
|---|---|
| Automatic price, previous close, volume, history | Not available for free with permission to display |
| Delayed chart | Yes, TradingView widget, for viewing only. Calculations do not use it |
| Dated price | Yes. Type it, or load one file for many companies under Data sources. With a previous close the daily change is shown |
| Market value at year-end | Eight companies state it in their report. It is used for P/E and shown with its date |

## Data sources checked

| Source | Verdict | Reason in its own terms |
|---|---|---|
| BharatStock API | Rejected | Free tier gives no right to show data to others. Exchange prices need an exchange licence on every plan |
| DalalOS | Rejected | Public display only on the top paid plan, and never for prices |
| Tapetide | Rejected | No redistribution without permission |
| FinancialReports.eu | Rejected | Public display of raw data needs written consent |
| Upstox market data | Rejected | Showing its data to third parties is prohibited, free or paid |
| AMFI market-cap list | Rejected | Personal, non-commercial use only |
| Alpha Vantage | Not adopted | Display rights could not be confirmed |
| Yahoo Finance | Off online | Personal use; permission not confirmed |
| NSE | Off online | Automated collection prohibited |
| RBI statistics | Not needed | Reuse is allowed with credit, but the bank-wise files could not be downloaded automatically |
| Company annual reports, SEC EDGAR, ECB, World Bank | Used | Published filings or open data, credited |

## Metrics and models

- **38 key ratios** for every company (Financial analysis, Key ratios tab). A ratio without a number shows why: needs a share price, not applicable, not meaningful, not in the accounts, or needs more years.
- **60 sector metrics** computed for at least one company online, across 14 sectors.
- **Banks, NBFC, insurer:** reported GNPA, NNPA, NIM, CASA, CRAR, CET1, provision cover and solvency where found, tested against RBI and IRDAI minimums (beyond course).
- **Models:** Beneish M, Montier C, Piotroski F, Altman Z and Ohlson O on the case study; other sectors get those the registry allows. Not used on lenders or insurers.

## Earnings Trust Score

| Group | What it gets |
|---|---|
| Five EMS companies | The validated score, knock-outs and Add / Hold / Exit. Unchanged |
| Other non-financial companies | An **experimental** quality score with a range and a confidence level. No Add / Hold / Exit |
| Banks, NBFCs, insurers | No score. Reported ratios against the regulator's minimums |

Historical check on the experimental score: over 31 company-years from 16 companies, its rank correlation with the next year's CFO/PAT is **+0.33**. The sign is right, but the sample is small,
the years overlap, and it includes EMS companies. It is not validation.

## Test results

Online mode, every page, Excel export and the AI's data, per company:

| Company | Statements | Source | Price | Ratios | Sector metrics | Models | Peers | AI data | Excel | Errors |
|---|---|---|---|---|---|---|---|---|---|---|
| RELIANCE | FY26 FY25 FY24 FY23 | annual report | none | 29/38 | 38 | 4 of 5 | 1 | ready | ok | none |
| TCS | FY26 FY25 | annual report | none | 24/38 | 31 | 3 of 5 | 2 | ready | ok | none |
| INFY | FY25 FY24 FY23 FY22 FY21 | SEC, automatic | none | 23/38 | 23 | 3 of 5 | 2 | ready | ok | none |
| WIPRO | FY26 FY25 FY24 FY23 | annual report | none | 24/38 | 32 | 3 of 5 | 2 | ready | ok | none |
| HDFCBANK | FY26 FY25 | annual report | none | 5/38 | 17 | 0 of 5 | 3 | ready | ok | none |
| ICICIBANK | FY26 FY25 | annual report | none | 5/38 | 12 | 0 of 5 | 3 | ready | ok | none |
| SBIN | FY26 FY25 | annual report | none | 5/38 | 15 | 0 of 5 | 3 | ready | ok | none |
| AXISBANK | FY26 FY25 | annual report | none | 5/38 | 13 | 0 of 5 | 3 | ready | ok | none |
| BAJFINANCE | FY26 FY25 | annual report | none | 5/38 | 12 | 0 of 5 | 0 | ready | ok | none |
| LICI | none, upload needed | - | - | - | - | - | - | - | - | none |
| HDFCLIFE | FY26 FY25 | annual report | none | 5/38 | 7 | 0 of 5 | 0 | ready | ok | none |
| TATASTEEL | FY26 FY25 | annual report | none | 28/38 | 37 | 4 of 5 | 2 | ready | ok | none |
| JSWSTEEL | FY26 FY25 FY24 FY23 | annual report | year-end value | 38/38 | 37 | 5 of 5 | 2 | ready | ok | none |
| MARUTI | FY26 FY25 FY24 FY23 | annual report | none | 29/38 | 35 | 3 of 5 | 0 | ready | ok | none |
| M&M | none, upload needed | - | - | - | - | - | - | - | - | none |
| SUNPHARMA | FY26 FY25 FY24 FY23 | annual report | none | 29/38 | 38 | 3 of 5 | 2 | ready | ok | none |
| DRREDDY | FY25 FY24 FY23 FY22 FY21 | SEC, automatic | none | 28/38 | 35 | 4 of 5 | 2 | ready | ok | none |
| CIPLA | FY26 FY25 | annual report | none | 28/38 | 38 | 4 of 5 | 2 | ready | ok | none |
| HINDUNILVR | none, upload needed | - | - | - | - | - | - | - | - | none |
| ITC | FY26 FY25 | annual report | none | 28/38 | 38 | 4 of 5 | 2 | ready | ok | none |
| NESTLEIND | none, upload needed | - | - | - | - | - | - | - | - | none |
| BHARTIARTL | FY26 FY25 | annual report | year-end value | 32/38 | 33 | 4 of 5 | 1 | ready | ok | none |
| NTPC | none, upload needed | - | - | - | - | - | - | - | - | none |
| POWERGRID | FY26 FY25 FY24 FY23 | annual report | year-end value | 32/38 | 30 | 3 of 5 | 0 | ready | ok | none |
| ULTRACEMCO | FY26 FY25 FY24 | annual report | year-end value | 38/38 | 37 | 5 of 5 | 0 | ready | ok | none |
| LT | none, upload needed | - | - | - | - | - | - | - | - | none |
| DLF | FY26 FY25 FY24 FY23 | annual report | none | 23/38 | 26 | 3 of 5 | 0 | ready | ok | none |
| KAYNES | FY26 FY25 FY24 FY23 | annual report | year-end value | 36/38 | 36 | 5 of 5 | 4 | ready | ok | none |
| DIXON | FY26 FY25 FY24 FY23 | annual report | year-end value | 38/38 | 36 | 5 of 5 | 4 | ready | ok | none |
| AMBER | FY26 FY25 FY24 FY23 | annual report | year-end value | 38/38 | 36 | 5 of 5 | 4 | ready | ok | none |
| ONGC | FY26 FY25 | annual report | none | 28/38 | 36 | 3 of 5 | 1 | ready | ok | none |
| HINDALCO | FY26 FY25 | annual report | none | 28/38 | 37 | 4 of 5 | 2 | ready | ok | none |
| DABUR | FY26 FY25 | annual report | none | 28/38 | 38 | 4 of 5 | 2 | ready | ok | none |
| BRITANNIA | FY26 FY25 | annual report | none | 27/38 | 38 | 4 of 5 | 2 | ready | ok | none |
| IDEA | FY26 FY25 FY24 | annual report | none | 20/38 | 29 | 3 of 5 | 1 | ready | ok | none |
| SYRMA | FY26 FY25 FY24 FY23 | annual report | year-end value | 38/38 | 36 | 5 of 5 | 4 | ready | ok | none |
| AVALON | FY26 FY25 FY24 | annual report | none | 29/38 | 36 | 4 of 5 | 4 | ready | ok | none |

"AI data ready" means the data the AI reads was built without error. Real AI answers were checked on Amber and, on the live site, Reliance.

| Other test | Result |
|---|---|
| Live site in a real browser, all 12 pages on Kaynes, plus Reliance, HDFC Bank, Infosys and Hindustan Unilever | No errors |
| Live AI question on Reliance | Answered, numbers verified, annual-report pages cited |
| Excel recalculated in Excel: Kaynes, JSW Steel, SBI | 911 match, 0 mismatch |
| Course worked examples | All 20 pass |
| Offline, missing-data and dashboard-against-Excel checks | 6/6, 11/11, 11/11 |
| EMS results on your computer | Unchanged: Kaynes 39, Dixon 73, Syrma 64, Amber 53, Avalon 61 |
| Damaged PDF, scanned PDF, wrong file, future price date, negative price | Rejected with a clear message |
| SEC switched off | Wipro falls back to its annual report; Infosys shows a message. No crash |
| AI limit reached | Clear message; other features work |

## Remaining limitations

1. 6 of the 37 test companies have no accounts online: LICI, M&M, HINDUNILVR, NESTLEIND, NTPC, LT. Their sites block automated downloads, were unavailable, or their files could not be read reliably.
2. Most companies need a price before P/E and similar ratios appear.
3. Many companies have two years only, so three-year tests are missing.
4. Ten companies have no same-sector peer or only one.
5. Bank figures are for the bank alone, not the group.
6. Infosys and Dr. Reddy's stop at FY25: the SEC's data service had not loaded FY26.
7. The PDF reader does not handle scanned reports, banks or insurers.
8. Governance data (pledge, shareholding, announcements) is off online, apart from audit opinions and some promoter holdings read from reports.
