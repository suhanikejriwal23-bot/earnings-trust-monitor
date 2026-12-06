"""
probe_data.py  -  Stage 1 data-availability probe
FSA & Forensic Auditing WAI (IIM Ranchi, Term V)

What it does
  1. Pulls annual + quarterly statements, price history and info from yfinance (live).
  2. Calls NSE endpoints (via nsepython.nsefetch, fallback: plain requests session)
     for quote, shareholding, promoter pledge, results and announcements (live).
  3. Pulls India's GDP deflator from the World Bank API (needed for Ohlson's size term).
  4. Maps every raw field to the course metrics and reports which metric can be
     computed for which fiscal year.

Nothing is estimated. A missing field is reported as missing.

Run
  pip install yfinance nsepython pandas requests
  python probe_data.py                      # default tickers
  python probe_data.py TATASTEEL.NS LT.NS   # your own list

Output (written next to this script, inside ./probe_out/)
  probe_report.txt      -> paste this back into the chat
  raw/<SYMBOL>_*.json   -> raw NSE responses, kept for audit trail
"""

import json
import sys
import traceback
from datetime import datetime
from pathlib import Path
from urllib.parse import quote as urlquote
from zoneinfo import ZoneInfo

import pandas as pd
import requests

IST = ZoneInfo("Asia/Kolkata")
OUT = Path(__file__).resolve().parent / "probe_out"
RAW = OUT / "raw"
RAW.mkdir(parents=True, exist_ok=True)

# Proposed universe: focal = Kaynes; peers = listed EMS (electronics manufacturing services) firms
DEFAULT_TICKERS = ["KAYNES.NS", "DIXON.NS", "SYRMA.NS", "AMBER.NS",
                   "AVALON.NS", "PGEL.NS", "CYIENTDLM.NS"]

# ---------------------------------------------------------------------------
# 1. Field map: our internal name -> list of yfinance row labels to try in order
# ---------------------------------------------------------------------------
FIELD_MAP = {
    # Income statement
    "revenue":        ("is", ["Total Revenue", "Operating Revenue"]),
    "cogs":           ("is", ["Cost Of Revenue", "Reconciled Cost Of Revenue"]),
    "sga":            ("is", ["Selling General And Administration",
                              "General And Administrative Expense",
                              "Selling And Marketing Expense"]),
    "ebit":           ("is", ["EBIT", "Operating Income"]),
    "ebitda":         ("is", ["EBITDA", "Normalized EBITDA"]),
    "interest_exp":   ("is", ["Interest Expense", "Interest Expense Non Operating"]),
    "pbt":            ("is", ["Pretax Income"]),
    "net_income":     ("is", ["Net Income", "Net Income Common Stockholders"]),
    "ni_cont_ops":    ("is", ["Net Income From Continuing Operation Net Minority Interest",
                              "Net Income Continuous Operations"]),
    "dep_is":         ("is", ["Reconciled Depreciation",
                              "Depreciation And Amortization In Income Statement"]),
    "other_income":   ("is", ["Other Non Operating Income Expenses",
                              "Other Income Expense"]),
    "unusual_items":  ("is", ["Total Unusual Items", "Special Income Charges"]),
    # Balance sheet
    "total_assets":   ("bs", ["Total Assets"]),
    "current_assets": ("bs", ["Current Assets"]),
    "current_liab":   ("bs", ["Current Liabilities"]),
    "receivables":    ("bs", ["Accounts Receivable", "Receivables",
                              "Gross Accounts Receivable"]),
    "inventory":      ("bs", ["Inventory"]),
    "other_ca":       ("bs", ["Other Current Assets", "Prepaid Assets"]),
    "net_ppe":        ("bs", ["Net PPE"]),
    "gross_ppe":      ("bs", ["Gross PPE"]),
    "acc_dep":        ("bs", ["Accumulated Depreciation"]),
    "securities":     ("bs", ["Other Short Term Investments",
                              "Available For Sale Securities",
                              "Investmentin Financial Assets",
                              "Investments And Advances"]),
    "cash":           ("bs", ["Cash And Cash Equivalents"]),
    "cash_sti":       ("bs", ["Cash Cash Equivalents And Short Term Investments"]),
    "retained_earn":  ("bs", ["Retained Earnings"]),
    "equity":         ("bs", ["Stockholders Equity", "Common Stock Equity"]),
    "total_liab":     ("bs", ["Total Liabilities Net Minority Interest"]),
    "total_debt":     ("bs", ["Total Debt"]),
    "lt_debt":        ("bs", ["Long Term Debt",
                              "Long Term Debt And Capital Lease Obligation"]),
    "current_debt":   ("bs", ["Current Debt",
                              "Current Debt And Capital Lease Obligation"]),
    "payables":       ("bs", ["Accounts Payable", "Payables"]),
    "shares":         ("bs", ["Ordinary Shares Number", "Share Issued"]),
    "working_cap":    ("bs", ["Working Capital"]),
    # Cash flow
    "cfo":            ("cf", ["Operating Cash Flow",
                              "Cash Flow From Continuing Operating Activities"]),
    "cfi":            ("cf", ["Investing Cash Flow"]),
    "capex":          ("cf", ["Capital Expenditure", "Purchase Of PPE"]),
    "dep_cf":         ("cf", ["Depreciation And Amortization",
                              "Depreciation Amortization Depletion"]),
    "dividends":      ("cf", ["Cash Dividends Paid", "Common Stock Dividend Paid"]),
    "equity_issued":  ("cf", ["Issuance Of Capital Stock", "Common Stock Issuance"]),
    "gain_sale_ppe":  ("cf", ["Gain Loss On Sale Of PPE", "Gain On Sale Of PPE"]),
    "interest_paid":  ("cf", ["Interest Paid Cff", "Interest Paid Cfo"]),
    "debt_repaid":    ("cf", ["Repayment Of Debt", "Long Term Debt Payments"]),
}

# ---------------------------------------------------------------------------
# 2. Course metric -> fields needed (t = current year, p = prior year also needed)
#    Deck reference in the label so the report reads back to the course.
# ---------------------------------------------------------------------------
METRIC_NEEDS = {
    "Sloan ratio (S7-8)":                {"t": ["net_income", "cfo", "total_assets"], "p": ["total_assets"]},
    "CF accrual ratio (S7-8)":           {"t": ["net_income", "cfo", "cfi"], "p": []},
    "Cash Conversion Efficiency (S3-4)": {"t": ["cfo", "ebitda"], "p": []},
    "OCF ratio (S3-4)":                  {"t": ["cfo", "current_liab"], "p": []},
    "Working-capital days (S3-4)":       {"t": ["current_assets", "current_liab", "revenue"], "p": []},
    "DIR (S3-4)":                        {"t": ["cash", "receivables", "revenue", "ebitda"], "p": []},
    "CCC (S1-2)":                        {"t": ["receivables", "inventory", "payables", "revenue", "cogs"], "p": []},
    "Interest coverage (S5-6)":          {"t": ["ebit", "interest_exp"], "p": []},
    "Beneish M-score (S7-8)":            {"t": ["receivables", "revenue", "cogs", "current_assets", "net_ppe",
                                                "total_assets", "dep_cf", "sga", "current_liab", "lt_debt",
                                                "ni_cont_ops", "cfo"],
                                          "p": ["receivables", "revenue", "cogs", "current_assets", "net_ppe",
                                                "total_assets", "dep_cf", "sga", "current_liab", "lt_debt"]},
    "Altman Z / Z'' (S7-8)":             {"t": ["current_assets", "current_liab", "retained_earn", "ebit",
                                                "total_assets", "total_liab", "revenue", "equity"], "p": []},
    "Ohlson O-score (S9-10)":            {"t": ["total_assets", "total_liab", "current_assets", "current_liab",
                                                "net_income", "dep_cf"], "p": ["net_income"]},
    "Piotroski F-score (S7-8)":          {"t": ["net_income", "total_assets", "cfo", "lt_debt", "current_assets",
                                                "current_liab", "revenue", "cogs", "shares"],
                                          "p": ["net_income", "total_assets", "lt_debt", "current_assets",
                                                "current_liab", "revenue", "cogs", "shares"]},
    "Montier C-score (S7-8)":            {"t": ["net_income", "cfo", "receivables", "inventory", "revenue", "cogs",
                                                "other_ca", "dep_cf", "gross_ppe", "total_assets"],
                                          "p": ["net_income", "cfo", "receivables", "inventory", "revenue", "cogs",
                                                "other_ca", "dep_cf", "gross_ppe", "total_assets"]},
    "Zmijewski (S9-10)":                 {"t": ["net_income", "total_assets", "total_liab", "current_assets",
                                                "current_liab"], "p": []},
    "Springate (S9-10)":                 {"t": ["current_assets", "current_liab", "total_assets", "ebit", "pbt",
                                                "revenue"], "p": []},
    "ROIC / ROIIC (S7-8)":               {"t": ["ebit", "pbt", "equity", "total_debt", "cash"],
                                          "p": ["equity", "total_debt", "cash"]},
    "KZ index (S9-10)":                  {"t": ["net_income", "dep_cf", "equity", "total_debt", "dividends",
                                                "cash"], "p": ["net_ppe"]},
}


def now_ist():
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def pick(df, labels):
    """Return (series, label_used) for the first label present in df.index, else (None, None)."""
    if df is None or df.empty:
        return None, None
    for lab in labels:
        if lab in df.index:
            return df.loc[lab], lab
    return None, None


# ---------------------------------------------------------------------------
# yfinance probe
# ---------------------------------------------------------------------------
def probe_yf(ticker, log):
    import yfinance as yf

    log(f"\n{'=' * 78}\nYFINANCE  {ticker}   fetched {now_ist()}   yfinance {yf.__version__}\n{'=' * 78}")
    t = yf.Ticker(ticker)
    frames = {}
    for key, attr in [("is", "income_stmt"), ("bs", "balance_sheet"), ("cf", "cashflow"),
                      ("qis", "quarterly_income_stmt"), ("qbs", "quarterly_balance_sheet"),
                      ("qcf", "quarterly_cashflow")]:
        try:
            frames[key] = getattr(t, attr)
        except Exception as e:  # noqa: BLE001
            frames[key] = pd.DataFrame()
            log(f"  ! {attr}: {type(e).__name__}: {e}")

    # info block
    try:
        info = t.info or {}
    except Exception as e:  # noqa: BLE001
        info = {}
        log(f"  ! info: {type(e).__name__}: {e}")
    for k in ["longName", "sector", "industry", "currency", "financialCurrency",
              "marketCap", "sharesOutstanding", "heldPercentInsiders", "auditRisk"]:
        log(f"  info.{k:<22} = {info.get(k)}")

    # price history
    try:
        h = t.history(period="5y", auto_adjust=False)
        log(f"  price history rows = {len(h)}; first = {h.index.min().date() if len(h) else None}; "
            f"last = {h.index.max().date() if len(h) else None}; last close = "
            f"{round(float(h['Close'].iloc[-1]), 2) if len(h) else None}")
    except Exception as e:  # noqa: BLE001
        log(f"  ! history: {type(e).__name__}: {e}")

    # periods
    for key in ["is", "bs", "cf", "qis", "qbs", "qcf"]:
        df = frames[key]
        cols = [c.date().isoformat() if hasattr(c, "date") else str(c) for c in df.columns] if not df.empty else []
        log(f"  {key:<4} periods ({len(cols)}): {', '.join(cols)}  | rows: {len(df.index) if not df.empty else 0}")

    # field coverage on annual frames
    annual_cols = sorted(set().union(*[set(frames[k].columns) for k in ["is", "bs", "cf"]
                                       if not frames[k].empty]), reverse=True)
    col_lbl = [c.date().isoformat() if hasattr(c, "date") else str(c) for c in annual_cols]
    log("\n  FIELD COVERAGE (annual)  Y = value present, . = missing/NaN")
    log(f"  {'field':<16}{'source label':<58}" + "".join(f"{c[:7]:>9}" for c in col_lbl))
    have = {}  # field -> set of columns with non-null data
    for fld, (src, labels) in FIELD_MAP.items():
        s, lab = pick(frames[src], labels)
        present = set()
        marks = []
        for c in annual_cols:
            ok = s is not None and c in s.index and pd.notna(s[c])
            if ok:
                present.add(c)
            marks.append("Y" if ok else ".")
        have[fld] = present
        log(f"  {fld:<16}{(lab or '-- NOT FOUND --')[:57]:<58}" + "".join(f"{m:>9}" for m in marks))

    # metric computability
    log("\n  METRIC COMPUTABILITY (fiscal-year ends where every input exists)")
    for metric, need in METRIC_NEEDS.items():
        ok_years = []
        for i, c in enumerate(annual_cols):
            prior = annual_cols[i + 1] if i + 1 < len(annual_cols) else None
            cur_ok = all(c in have[f] for f in need["t"])
            pri_ok = (not need["p"]) or (prior is not None and all(prior in have[f] for f in need["p"]))
            if cur_ok and pri_ok:
                ok_years.append(c.date().isoformat() if hasattr(c, "date") else str(c))
        missing_now = [f for f in need["t"] if not have[f]]
        log(f"  {metric:<36} years: {', '.join(ok_years) if ok_years else 'NONE'}"
            + (f"   | never present: {', '.join(missing_now)}" if missing_now else ""))

    # dump full row-label list so we can remap anything we missed
    log("\n  ALL RAW ROW LABELS (for remapping)")
    for key in ["is", "bs", "cf"]:
        df = frames[key]
        log(f"  [{key}] " + (" | ".join(map(str, df.index)) if not df.empty else "EMPTY"))


# ---------------------------------------------------------------------------
# NSE probe
# ---------------------------------------------------------------------------
_session = None


def nse_get(url):
    """Try nsepython.nsefetch first; fall back to a cookie-primed requests session."""
    try:
        from nsepython import nsefetch
        data = nsefetch(url)
        if data not in (None, {}, []):
            return data, "nsepython.nsefetch"
    except Exception:  # noqa: BLE001
        pass
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
            "Accept": "application/json,text/plain,*/*",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://www.nseindia.com/",
        })
        _session.get("https://www.nseindia.com/", timeout=15)
    r = _session.get(url, timeout=20)
    r.raise_for_status()
    return r.json(), "requests fallback"


def shape(obj, depth=0):
    """Short structural summary of a JSON payload."""
    pad = "      " + "  " * depth
    if isinstance(obj, dict):
        lines = [f"{pad}dict keys: {list(obj.keys())[:25]}"]
        for k, v in list(obj.items())[:6]:
            if isinstance(v, (list, dict)) and depth < 1:
                lines.append(f"{pad}  [{k}] ->")
                lines.extend(shape(v, depth + 1))
        return lines
    if isinstance(obj, list):
        lines = [f"{pad}list len={len(obj)}"]
        if obj and isinstance(obj[0], dict):
            lines.append(f"{pad}  first record keys: {list(obj[0].keys())[:30]}")
            lines.append(f"{pad}  first record: {json.dumps(obj[0], default=str)[:400]}")
        return lines
    return [f"{pad}{type(obj).__name__}: {str(obj)[:200]}"]


def probe_nse(symbol, log):
    s = urlquote(symbol, safe="")
    endpoints = {
        "quote":           f"https://www.nseindia.com/api/quote-equity?symbol={s}",
        "shareholding":    f"https://www.nseindia.com/api/corporate-share-holdings-master?index=equities&symbol={s}",
        "pledge":          f"https://www.nseindia.com/api/corporate-pledgedata?index=equities&symbol={s}",
        "results_compare": f"https://www.nseindia.com/api/results-comparision?symbol={s}",
        "announcements":   f"https://www.nseindia.com/api/corporate-announcements?index=equities&symbol={s}",
    }
    log(f"\n{'-' * 78}\nNSE  {symbol}\n{'-' * 78}")
    for name, url in endpoints.items():
        ts = now_ist()
        try:
            data, via = nse_get(url)
            (RAW / f"{symbol}_{name}.json").write_text(json.dumps(data, default=str, indent=1))
            log(f"  OK   {name:<16} via {via}  @ {ts}\n       {url}")
            log("\n".join(shape(data)))
        except Exception as e:  # noqa: BLE001
            log(f"  FAIL {name:<16} @ {ts}  {type(e).__name__}: {str(e)[:200]}\n       {url}")


# ---------------------------------------------------------------------------
# World Bank deflator (Ohlson size term uses a price-level index)
# ---------------------------------------------------------------------------
def probe_worldbank(log):
    url = "https://api.worldbank.org/v2/country/IND/indicator/NY.GDP.DEFL.ZS?format=json&per_page=12"
    log(f"\n{'-' * 78}\nWORLD BANK  India GDP deflator  @ {now_ist()}\n  {url}")
    try:
        r = requests.get(url, timeout=20)
        r.raise_for_status()
        rows = r.json()[1]
        for row in rows:
            log(f"  {row['date']}: {row['value']}")
    except Exception as e:  # noqa: BLE001
        log(f"  FAIL {type(e).__name__}: {e}")


def main():
    tickers = sys.argv[1:] or DEFAULT_TICKERS
    lines = []

    def log(msg=""):
        print(msg)
        lines.append(str(msg))

    log(f"PROBE RUN  {now_ist()}   python {sys.version.split()[0]}   pandas {pd.__version__}")
    log(f"Tickers: {', '.join(tickers)}")
    for tk in tickers:
        try:
            probe_yf(tk, log)
        except Exception:  # noqa: BLE001
            log(f"  ! yfinance probe crashed for {tk}\n{traceback.format_exc()}")
        try:
            probe_nse(tk.replace(".NS", "").replace(".BO", ""), log)
        except Exception:  # noqa: BLE001
            log(f"  ! NSE probe crashed for {tk}\n{traceback.format_exc()}")
    probe_worldbank(log)

    (OUT / "probe_report.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nSaved: {OUT / 'probe_report.txt'}  (paste this file back into the chat)")


if __name__ == "__main__":
    main()
