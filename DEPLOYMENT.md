# Deployment guide

Total cost: ₹0. GitHub private repository (free) and one private Streamlit Community Cloud app (free).

## How the online app gets its data (updated 7 December 2026)

The app no longer stops when Yahoo is off. Each company uses the first source that is available:

| Order | Source | Covers | Type | Online |
|---|---|---|---|---|
| 1 | Yahoo Finance (yfinance) | Any NSE company, statements and delayed prices | Automatic | **Off** until the owner sets `ETM_YAHOO = "1"` |
| 2 | The visitor's own file | Any company | Uploaded, this session only, never saved | On |
| 3 | Stored annual-report figures (`company_filings/`) | 29 companies, to March 2026 | Historical | On |
| 4 | US SEC EDGAR (Form 20-F) | Infosys and Dr. Reddy's; also fills gaps for Wipro | Automatic, checked daily | On |
| 5 | **The company's own website** (`auto_filings.py`) | Any company whose annual report can be found, downloaded and verified. 102 stored in `company_auto/`; others are fetched when opened | Retrieved automatically | On |
| 6 | None | Every other company | Shown as unavailable, with the reason. Nothing is estimated | - |

An upload replaces any other source for that visitor. Every screen carries a label: Automatically updated, Historical, Retrieved automatically, Uploaded by you, or Unavailable.

## Automatic retrieval

When a visitor opens a company with no accounts, the app looks for them by itself:

1. It finds the company's own website (hints in `references/company_sites.json`, checked against the page).
2. It looks for the annual report there. Public web indexes help with addresses only; the file comes from the company.
3. It reads the statements by rule, without AI.
4. It keeps them only if the report is the company's own and the accounts add up.

Rules it keeps: it obeys robots.txt, names itself, stops when a site refuses, never visits NSE, BSE, Yahoo or data vendors, and stores figures with a link and page, not the PDF.
Switch it off with the setting `ETM_AUTO = "0"`.

**To fetch many companies at once (free):** on GitHub open **Actions > Fetch annual reports > Run workflow**. It saves the results to the repository. It runs only when you press the button, and it
has not been run on GitHub yet.

**Works for every visitor without Yahoo:** search, back-test, methodology, uploads, and a delayed price chart (TradingView's free widget, for viewing only).
**Works for a company with statements:** analysis, forensic scores, peers, scenarios, AI and Excel.

## Permissions

| Source | Position |
|---|---|
| NSE | Terms of Use prohibit systematic or automated collection. **Always off online, no override** |
| Yahoo Finance | The library says the data is for personal use. Academic use does not by itself give permission to show it online. **Unresolved: off** |
| US SEC EDGAR | Official free API. The SEC treats its site content as public information and asks for credit. Limit 10 requests a second; the app makes one per company per day |
| Company websites (automatic) | Public reports, fetched one at a time under each site's robots.txt. Sites that refuse are left alone. Each site's own terms were not read |
| Annual reports | Published by the companies. The repository stores figures with document link and page, not the PDFs |
| TradingView widget | Free to embed with its branding kept. Delayed prices only |
| European Central Bank | Reference exchange rates, used to translate Infosys from US dollars. Credit the source |
| World Bank | Open data |
| Upstox instruments file | Company names and symbols only. Terms not reviewed in full |
| Google Gemini free tier | Google may use free-tier prompts to improve its products. Only company data and the question are sent |

**No free source was found that permits showing statements or prices for all NSE companies on a public site.** BharatStock, DalalOS, Tapetide, FinancialReports, Upstox and AMFI
were checked against their own terms and rejected: see docs/IMPLEMENTATION_REPORT.md.

## What differs online

| Company | On your computer (Yahoo + NSE) | Online (annual reports) |
|---|---|---|
| Kaynes | 39, Exit (K1, K4) | 25, Exit (K1, K4) |
| **Dixon** | **73, Add** | **67, Hold at half weight** |
| Syrma SGS | 64, Hold at half weight | 57, Hold at half weight |
| Amber | 53, Exit (K1, K2) | 46, Exit (K1, K2, **K3**) |
| Avalon | 61, Exit (K1) | 51, Exit (K1) |

Why: no pledge or NSE data (Governance pillar has too little data), no Benford test, SG&A is taken as employee plus other expenses, and valuation uses the market value at
31 March 2026. The underlying figures agree closely: Kaynes' M-score is -0.70 and its Altman Z 7.88 both ways.

- Amber's K3 comes from its annual report: the FY26 consolidated audit opinion is **qualified** (PDF p. 424).
- Prices: a visitor can type a dated price under Data sources. It is never called live.
- The AI prompt log is hidden online, because it would hold every visitor's questions.

## Settings (Streamlit secrets or environment variables)

| Name | Needed | Meaning |
|---|---|---|
| `GEMINI_API_KEY` | For AI only | Free key from aistudio.google.com/apikey. Everything else works without it |
| `GEMINI_MODEL` | Optional | Forces one free model |
| `ETM_SEC_CONTACT` | Optional | Contact text sent to the SEC with each request, as it asks of automated users |
| `ETM_YAHOO` | Cloud only | `"1"` = the owner confirms permission for Yahoo data |
| `ETM_AUTO` | Optional | `"0"` = do not look for annual reports automatically |
| `ETM_PUBLIC` | Testing only | `"1"` = behave like the cloud on your own computer |

Never put a key in a code file. `.streamlit/secrets.toml` is git-ignored.

## Python

Use **Python 3.11** (3.12 should also work but is not tested). Older versions fail on Streamlit and scikit-learn; 3.13 and later fail on the pinned numpy.

## Updating the live app

The app is already deployed. Any push to `main` updates the same web address in a minute or two. If it does not, open share.streamlit.io, then **Manage app > Reboot app**.

To switch the AI on, add this under **Settings > Secrets**: `GEMINI_API_KEY = "your-key"`.

## Known limits on the free server

- If Yahoo is switched on later, it may block cloud servers. The app then falls back to sources 3 and 4.
- AI requests are limited to 15 per visitor session and 120 a day for the whole app (`config.py`).
- Reading an uploaded annual report takes 5 to 60 seconds. The limit is 60 MB.
- The SEC's data service had not loaded the FY26 Form 20-F figures on 7 December 2026, so Infosys and Dr. Reddy's show FY25.
- Files the app writes (cache, Excel, logs) are lost when the app restarts. That is expected.
- The app sleeps after a spell without visitors. Open it a few minutes before a demonstration.
- The keep-awake job in `.github/workflows` is switched off. It cannot open a private app.
