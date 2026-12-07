# FSA & Forensic Auditing WAI: EMS Earnings Trust Monitor

> Continuing in Claude Code? Start with `CLAUDE.md` and `docs/HANDOVER.md`.

This is a live data engine for an equity PM deciding **Add / Hold at half weight / Exit** on Kaynes Technology (KAYNES), compared with DIXON, SYRMA, AMBER and AVALON.

- **Live data:** yfinance (statements, prices, dividends), NSE (shareholding pattern and its XBRL filings for promoter pledge, announcements) and the World Bank (GDP deflator).
- **Only stored data:** `backtest_history.csv`, for the Café Coffee Day back-test (every figure page-referenced to the annual reports).
- **Cost:** zero. Every source is free, the AI uses the Google Gemini free tier (no billing account), and hosting is Streamlit Community Cloud (free).

## 1. Set up and run

### Windows (PowerShell)

```powershell
cd path\to\fsa-wai
py -3.11 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python test_run.py --deck-check
python test_run.py
```

### macOS / Linux

```bash
cd path/to/fsa-wai
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python test_run.py --deck-check
python test_run.py
```

The commands above use Python 3.11. Python 3.10 or 3.12 also works: change `3.11` to your version.

### What to send back after a run

Paste `test_run_output.txt` into the chat. It is written next to `test_run.py` on every run. The Excel file is saved in `exports/`.

### Useful flags

| Flag | Use it when |
| --- | --- |
| `--refresh` | You want to ignore the 6-hour cache and pull everything again |
| `--no-nse` | NSE blocks your network. The pledge and governance pillar will then show "insufficient data" |
| `--no-export` | You don't need a new Excel file |
| `--all-peers` | You want full workings for every company, not just Kaynes |

### Check data access first (`diagnose.py`)

```powershell
python diagnose.py            # hosts, package versions, Yahoo frames + field mapping, NSE, World Bank, key present?
python diagnose.py --quick    # hosts, versions and secrets only
```

It writes `diagnostic_report.txt` and `.json` (git-ignored) and ends with recommendations. It never prints the API key. The dashboard runs the same check from **Data & sources → Run data diagnostics**, which is how to see what Streamlit Cloud can reach.

## 1b. Run the dashboard

1. Activate the virtual environment from section 1, then install the new packages:

    ```bash
    pip install -r requirements.txt
    ```

2. Get a free Gemini API key (no card, no billing):
    1. Open https://aistudio.google.com/apikey and sign in with a Google account.
    2. Accept the terms if asked, then click **Create API key**. If it asks for a project, let it create one.
    3. Copy the key (a long string starting with `AIza`). Do **not** click anything about billing or "Upgrade".

    Then create the file `.streamlit/secrets.toml` inside the `fsa-wai` folder, next to `config.toml`:
    - Windows: `copy .streamlit\secrets.toml.example .streamlit\secrets.toml`
    - macOS/Linux: `cp .streamlit/secrets.toml.example .streamlit/secrets.toml`

    Open it in VS Code and replace `REPLACE-ME` with your key:

    ```toml
    GEMINI_API_KEY = "paste-your-key-here"
    # optional: GEMINI_MODEL = "gemini-2.5-flash"   (default: first free Flash model the key can use)
    ```

    The file is git-ignored. Never put the key in `config.py`. Check it works with `python diagnose.py --quick` (it lists the free models the key can see, without using quota).

    Free-tier notes: requests per minute and per day are capped; if the cap is hit the app shows the error and tries the next free Flash model. Nothing is ever charged. Google may use free-tier prompts to improve its products, so the app sends only the JSON of public market data and computed metrics.

3. Start the app:

    ```bash
    streamlit run app.py
    ```

    It opens at http://localhost:8501. The first load pulls live data, which takes 1-2 minutes for 5 companies. After that it uses the 6-hour cache until you click **Refresh live data**.

4. The app works without a key. Only the memo and Q&A buttons stay disabled; anomaly detection and what-if are pure Python.

5. Prices refresh by themselves: the sidebar checks the live quote every 15 minutes (5-minute Yahoo bars) and reruns the page only if a price moved. Statements are not re-fetched (6-hour cache). The header shows three separate times: **price set at** (exchange time of the last bar), **price fetched at** (when the app pulled it) and **statements fetched at**.

6. Every AI call is appended to `logs/ai_calls.jsonl` (time, provider, model, system prompt, the JSON sent, response, verification result, tokens). The AI Analyst tab can download it as JSONL or CSV for your prompt-log appendix.

## 2. Files

| File | Role |
| --- | --- |
| `config.py` | Universe, ETS weights, scoring bands, alert thresholds, method switches, NSE field overrides. **Edit settings here.** |
| `data_fetch.py` | Live pulls, 6-hour cache (`st.cache_data` in the app, disk cache elsewhere), fallback to the last good pull with a "stale since" warning |
| `standardise.py` | Maps raw labels to one Ind AS layout in Rs crore; coverage report; back-test loader |
| `metrics.py` | Course formulas from the design spec. Each returns its value, inputs with sources, and an Excel template |
| `scores.py` | Beneish M, Montier C, Piotroski F, Altman Z, Ohlson O, Benford KS, the Earnings Trust Score, knock-outs, the action |
| `alerts.py` | Rules A1–A12: triggered, severity, evidence, what to verify next |
| `export.py` | Excel data and calculation file (the submission file) |
| `test_run.py` | Deck checks, then the live run, printing all workings |
| `validation.py` | Weight and threshold sensitivity, point-in-time run, false-positive table (V4), redundancy check (V7), case-match sheet |
| `cases.py` | Case matcher: today's flags vs the course cases (Kore Digital, Dhenu, CCD, ZEEL, Wirecard) and the fraud triangle |
| `diagnose.py` | Data-access check for the laptop or the cloud (hosts, Yahoo field mapping, NSE, World Bank, free Gemini models) |
| `qa_checks.py` | Pre-submission QA: offline banner, missing fields, 20 known-answer AI questions, dashboard vs Excel |
| `probe_data.py` | Stage 1 probe: dumps raw NSE JSON to check field names |
| `app.py` | Streamlit dashboard (Stage 5) |
| `ai_layer.py` | Anomaly detection (peer z-score with leave-one-peer-out, Isolation Forest beyond course), JSON pack, number verifier, Gemini memo and Q&A, what-if engine, prompt log |
| `.streamlit/config.toml` | Warm theme (claret, cream, charcoal; no navy) |
| `.streamlit/secrets.toml.example` | Template for your API key |

## 3. How freshness is shown

Every pull has a status:

| Status | Meaning |
| --- | --- |
| `live` | Fetched now |
| `cached` | Fetched within the last 6 hours and reused |
| `stale` | **Fetch failed**, so the last good pull from `cache/` is used. Printed as `STALE ... stale since <time>` |
| `failed` | Fetch failed and there is no earlier pull |

Stale and failed pulls are printed in a "DATA NOT FRESH" banner, listed in the Excel `Fetch_log` sheet, and will appear as a banner in the dashboard. Nothing falls back silently.

## 4. The Excel file (data and calculation file)

`exports/FSA_WAI_data_and_calculations_<time>.xlsx` contains:

- **Raw data:** the yfinance frames exactly as received (rupees).
- **Standardised data:** the statements in Rs crore, with the exact source label for every cell.
- **Freshness and sources:** the fetch log with timestamps, plus market and NSE data.
- **Calc sheet:** every calculation, with its inputs and their sources. Each formula row also gets a live Excel formula that recomputes the value from the input cells. A **Match** column shows OK when Excel and Python agree. Logic-based tests (C-score, F-score, life cycle, governance) are listed in the Tests sheet instead.
- **Results:** ETS, decision and alerts.
- **Validation:** Sens_* (weights, thresholds), PointInTime, Backtest_sens, FalsePositive (V4), Redundancy and Redundancy_pairs (V7), Case_match, Context.

When you open the file in Excel, make sure the Match column shows only OK.

## 5. Method choices (decided 6 Dec 2026: both course defaults kept; disclose in the report)

1. **CF accrual sign (`config.CF_ACCRUAL_CFI_SIGN`).**
    - The S7-8 slide formula is [NI − (CFO + CFI)] / avg NOA. The deck's worked example adds the investment *outflow* as +500, which gives 3.3%.
    - yfinance prints outflows as negative. With the reported sign, the same example gives 6.7%.
    - The default is `"reported"`, the standard reading. `"deck_example"` reproduces the deck's arithmetic.
    - The deck's Healthy and Growth Pharma examples (−1.6% and 11.0%) leave CFI out entirely. The report should mention this.
2. **Montier test 4 (`config.MONTIER_OCA_SCALED`).** The deck says "increasing other current assets", so the default is literal. `True` uses other current assets as a % of revenue (Montier's original; beyond course).
3. **Ohlson size term.** It uses ln(TA in Rs crore ÷ India GDP deflator). Ohlson calibrated the model on US$ millions and a 1968 = 100 GNP index, so the probability is sensitive to units (beyond course). Report it as a limitation.

## 6. NSE field names

Promoter pledge: NSE's pledge dataset is empty site-wide, so pledge comes from each quarter's shareholding-pattern XBRL filing (the latest 6 quarters). If the filing declares no pledge, the app shows 0% and cites the filing.

NSE's JSON keys are not documented. `standardise.py` detects them by name, and the coverage report prints which keys it used, for example `NSE pledge fields used: pct_of_promoter=...`.

If a key is wrong or missing:

1. Run `python probe_data.py KAYNES.NS`.
2. Open `probe_out/raw/KAYNES_pledge.json`.
3. Put the correct key in `config.NSE_FIELD_OVERRIDES`.

## 7. The Café Coffee Day back-test (`backtest_history.csv`)

**Status: filled** (242 figures, FY14-FY19), each with the document, PDF page and printed page, and a note showing the printed line items and the sum. Extracted by Claude from the annual reports; **spot-check the 10 rows below before submission.**

**Rules followed**

- Consolidated statements, Rs crore to 2 decimals (FY14-FY18 reports are in Rs million: divided by 10). Shares are a count; percentages in %.
- Each year comes from **its own report as first published** (no look-ahead). FY14 is the comparative column of the FY15 report (the FY14 report is not public). Later restatements are noted, not used: FY16 profit (IGAAP -7.53 cr; Ind AS restated -42.46 cr) and FY17 CFO (486.70 cr first published; 368.48 cr restated, -24%).
- Cash-flow signs as printed. `price_fy_end` left blank: taken live from `COFFEEDAY.NS` (listed Nov 2015, so no price for FY14-FY15).
- `cogs` includes the cost of (integrated) logistics services, the direct cost of the logistics segment. `net_ppe`, `gross_ppe`, `capex` include investment property from FY17 (IGAAP held it in tangible assets). `securities` = non-current investments only.
- Pledge and promoter % from the MGT-9 extract in each annual report. FY19 cross-check: NSE SHP XBRL gives 69.11% vs 72.34% in MGT-9 (disclosed). FY14-FY15 left blank: unlisted.
- `rpt_advances` (manual exhibit, not scored) = land/property advances and loans to promoter-group entities (Sivan Securities, Mysore Amalgamated Coffee Estates, Smt. Vasanthi Hegde).

| FY | Document (all on bseindia.com) | Standard |
| --- | --- | --- |
| FY19 | Annual Report 2018-19 (Rs crore) | Ind AS |
| FY18 | Annual Report 2017-18 | Ind AS |
| FY17 | Annual Report 2016-17 | Ind AS |
| FY16 | Annual Report 2015-16 | IGAAP |
| FY15 | Annual Report 2014-15 | IGAAP |
| FY14 | Annual Report 2014-15, comparative column | IGAAP |

**Spot-check list (open the PDF, go to the page, compare):**

| # | FY | Field | Value (Rs cr) | Where |
| --- | --- | --- | --- | --- |
| 1 | FY14 | revenue | 2,287.01 | AR 2014-15, PDF p.45 (printed 44): 22,870.08 Rs mn |
| 2 | FY15 | cfo | 469.10 | AR 2014-15, PDF p.46 (printed 45): 4,690.96 Rs mn |
| 3 | FY15 | total_assets | 6,013.57 | AR 2014-15, PDF p.44 (printed 43): 60,135.69 Rs mn |
| 4 | FY16 | net_income | -7.53 | AR 2015-16, PDF p.151 (printed 150): (75.29) Rs mn |
| 5 | FY16 | current_debt | 952.69 | AR 2015-16, PDF p.148 + notes p.177-179: 5,218.61 + 4,308.33 Rs mn |
| 6 | FY17 | cfo | 486.70 | AR 2016-17, PDF p.150 (printed 147): 4,866.97 Rs mn |
| 7 | FY17 | pledge_pct_of_promoter | 58.22% | AR 2016-17, PDF p.64 (printed 61): 30.64 / 52.63 |
| 8 | FY18 | rpt_advances | 415.00 | AR 2017-18, PDF p.227 (printed 225): 1,400 + 2,750 Rs mn |
| 9 | FY18 | audit_opinion | unmodified, emphasis of matter | AR 2017-18, PDF p.141 (printed 139) |
| 10 | FY19 | current_debt | 4,556.54 | AR 2018-19, PDF p.137 + p.206: 3,889.63 + 666.91 Rs cr |

**Result (live run, 6 Dec 2026):** ETS FY15 75 → FY16 63 → FY17 61 → FY18 59 → FY19 53. Knock-out K2 (Ohlson P > 0.5 confirmed by Altman Z < 2.99) fires in FY15, FY16, FY18 and FY19. **V2 = PASS** (FY18 knock-out), under all 1,017 weight sets. First flag on listed data: FY16, about 38 months before the July 2019 collapse. Accrual tests stayed clean (Sloan negative, M about -2.5); the signals were distress, promoter pledge (0% → 58% → 60% → 72%) and related-party advances (4.9% of revenue in FY16 → 29.8% in FY19).

## 8. Pre-submission checks

```bash
python qa_checks.py            # A offline, B missing fields, C 20 known-answer AI questions (needs the Gemini key), D dashboard vs Excel
python qa_checks.py --skip-ai  # without API calls
```

Paste `qa_report.txt` back. Also do the manual offline test:

1. Start the app.
2. Switch Wi-Fi off.
3. Click **Refresh live data**.
4. You should see the amber "Some data is not fresh ... stale since" banner. Take a screenshot.

## 9. Deploy (free)

See **[DEPLOYMENT.md](DEPLOYMENT.md)**. Online, Yahoo and NSE are off; the app uses SEC filings, stored annual-report figures, reports it finds on company websites, and uploads. What was fixed and tested: [docs/IMPLEMENTATION_REPORT.md](docs/IMPLEMENTATION_REPORT.md) and [WEBSITE_FIX_TRACKER.md](WEBSITE_FIX_TRACKER.md).

## 10. What to send for the report (Stage 7)

`.gitignore` keeps outputs out of Git, so a zip of the repo has no data. Send these files directly:

1. **The newest Excel export** from `exports/`. Create it with `python test_run.py` or the app's **Build Excel export** button. It now includes the Sens_weights, Sens_summary, Sens_thresholds, PointInTime, Backtest_sens and Context sheets.
2. **The two text outputs:** `test_run_output.txt` and `qa_report.txt`.
3. **The prompt log:** `logs/ai_calls.jsonl`.
4. **The filled `backtest_history.csv`** (already in the repo).
5. **The five screenshots** (PNG).
6. **The app URL and the GitHub repo link.**

## Any NSE company (Stage 6)

Sidebar > **Company**: click the box and type a name or NSE symbol. The five EMS case-study companies come first and keep the
full Earnings Trust Score. Every other company shows prices, statements, ratios, peers and the models that fit its sector, and is
marked **Not rated** until the sector methodology is added. Peers are picked automatically (same Yahoo industry, nearest market
cap); change them in **Peers**. **Load NSE filings** fetches shareholding, pledge and announcements for that one company.
Prices are delayed, not real time. The company list is Upstox's public instruments file (no financial data).
