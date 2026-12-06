# Deployment guide

Total cost: ₹0. GitHub private repository (free) and one private Streamlit Community Cloud app (free).

## Deployment blocker: data permissions are NOT resolved

Do not share a public link until this is settled. Uploading the code to a **private** GitHub repository is not affected: the repository holds code, page-referenced
Coffee Day figures from annual reports, and no Yahoo or NSE data files.

| Source | Used for | Position | On a server |
|---|---|---|---|
| NSE (nseindia) | Shareholding, pledge, announcements, filings | Terms of Use prohibit systematic or automated data collection | **Off. No override** |
| Yahoo Finance (yfinance) | All statements and prices | The library says the data is for personal use. Redistribution permission not confirmed | **Off until the owner sets `ETM_YAHOO = "1"`** |
| Upstox instruments file | Company names and symbols only | Published for developers to download. Terms not reviewed in full | On |
| World Bank | GDP deflator | Open data (World Bank terms, credit the source) | On |
| Coffee Day annual reports | Back-test figures | Public filings; figures extracted and cited by page | On (stored CSV) |
| Google Gemini free tier | AI memo and answers | Google may use free-tier prompts to improve its products. Only public company data and the user's question are sent | On if a key is set |

**Who can clear it:** the faculty, or written permission from the data owner. A private app limited to the course faculty lowers the risk. It does not remove it.

## What changes on a server

The app detects Streamlit Cloud (folder `/mount/src`) and switches to public mode.

1. Without `ETM_YAHOO = "1"` it shows **Deployment blocked** and fetches nothing from Yahoo.
2. NSE stays off, so the Governance pillar (P5) has no data and the EMS scores change. Tested 6 December 2026:

| Company | On your computer (report figures) | On a server |
|---|---|---|
| Kaynes | 39, Exit | 30, Exit |
| **Dixon** | **73, Add** | **69, Hold at half weight** |
| Syrma SGS | 64, Hold at half weight | 59, Hold at half weight |
| Amber | 53, Exit | 49, Exit |
| Avalon | 61, Exit | 56, Exit |

If you demonstrate the cloud version, say this out loud or the examiner will see Dixon disagree with the report. Running on your own computer gives the report figures.

3. The AI prompt log is hidden, because it would hold every visitor's questions.

## Settings (Streamlit secrets or environment variables)

| Name | Needed | Meaning |
|---|---|---|
| `GEMINI_API_KEY` | For AI only | Free key from aistudio.google.com/apikey. Everything else works without it |
| `GEMINI_MODEL` | Optional | Forces one free model |
| `ETM_YAHOO` | Cloud only | `"1"` = the owner confirms permission for Yahoo data |
| `ETM_PUBLIC` | Testing only | `"1"` = behave like the cloud on your own computer |

Never put a key in a code file. `.streamlit/secrets.toml` is git-ignored.

## Python

Use **Python 3.11** (3.12 should also work but is not tested). Older versions fail on Streamlit and scikit-learn; 3.13 and later fail on the pinned numpy.

## Deploy steps (only after the blocker is cleared)

1. Open https://share.streamlit.io and sign in with GitHub. Allow access to private repositories when asked.
2. **Create app** → deploy from GitHub → repository `earnings-trust-monitor`, branch `main`, main file `app.py`.
3. **Advanced settings** → Python **3.11**. In **Secrets** paste these two lines, with your own key:

   ```
   GEMINI_API_KEY = "paste-your-key-here"
   ETM_YAHOO = "1"
   ```

4. **Deploy.** The first build takes about 5 minutes.
5. Keep the app **private**: an app from a private repository starts private. Use **Share** to add the faculty member's email.
   The free plan allows one private app.

## Known limits on the free server

- Yahoo may block or slow requests from cloud servers. Not tested.
- Files the app writes (cache, Excel, logs) are lost when the app restarts. That is expected.
- The app sleeps after a spell without visitors. Open it a few minutes before a demonstration.
- The keep-awake job in `.github/workflows` is switched off. It cannot open a private app.
