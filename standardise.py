"""
standardise.py - turn raw yfinance / NSE payloads into one Ind AS-style layout.

Output per company: a StdCompany with
  values   DataFrame  field x FY (FY26 = year ending Mar 2026), in Rs crore (shares in count)
  prov     {(field, FY): "where this number came from"}     e.g. "yfinance.income_stmt['Total Revenue']"
  code     {(field, FY): "Y" direct | "D" derived | "A" assumed}
  market   FY-end price and market cap, live price and market cap
  nse      promoter holding series, pledge series, announcements (+ which raw keys were used)

Rules
  * Row labels are tried in the listed order; the first non-empty one wins, per year.
  * A derivation (D) is used only when no direct label exists; its formula is written to prov.
  * "A" (assumed) is used in exactly one case, allowed by the design spec: Beneish
    securities = 0 when the balance sheet has NO investment rows at all.
  * Anything still missing stays NaN and shows as "." in the coverage report.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

import config as C

ATTR = {"is": "income_stmt", "bs": "balance_sheet", "cf": "cashflow"}

# ---------------------------------------------------------------------------
# Schema: (field, Ind AS display label, unit, [(frame, row label or tuple-to-sum), ...])
# Order follows Schedule III: P&L, then balance sheet, then cash flow.
# ---------------------------------------------------------------------------
SCHEMA = [
    # Statement of profit and loss
    ("revenue",        "Revenue from operations",              "cr", [("is", "Total Revenue"), ("is", "Operating Revenue")]),
    # Ind AS "Other income" = interest income + other non-operating income. Yahoo splits it; the residual
    # 'Other Non Operating Income Expenses' alone understates it (Kaynes FY26: 4.7 cr vs 101.5 cr interest income).
    ("other_income",   "Other income (interest + other non-operating income)", "cr",
                       [("is", ("Interest Income Non Operating", "Other Non Operating Income Expenses")),
                        ("is", ("Interest Income", "Other Non Operating Income Expenses"))]),
    ("cogs",           "Cost of materials / cost of revenue",  "cr", [("is", "Cost Of Revenue"), ("is", "Reconciled Cost Of Revenue")]),
    ("gross_profit",   "Gross profit",                         "cr", [("is", "Gross Profit")]),
    ("sga",            "SG&A (selling, general and admin.)",   "cr", [("is", "Selling General And Administration"),
                                                                       ("is", ("General And Administrative Expense", "Selling And Marketing Expense"))]),
    ("total_expenses", "Total expenses",                       "cr", [("is", "Total Expenses")]),
    ("operating_income", "Operating profit (core)",            "cr", [("is", "Operating Income")]),
    ("ebitda",         "EBITDA",                               "cr", [("is", "EBITDA"), ("is", "Normalized EBITDA")]),
    ("da",             "Depreciation and amortisation",        "cr", [("cf", "Depreciation And Amortization"),
                                                                       ("cf", "Depreciation Amortization Depletion"),
                                                                       ("is", "Reconciled Depreciation")]),
    ("ebit",           "EBIT",                                 "cr", [("is", "EBIT")]),
    ("interest",       "Finance costs",                        "cr", [("is", "Interest Expense"), ("is", "Interest Expense Non Operating")]),
    ("unusual_items",  "Exceptional / unusual items",          "cr", [("is", "Total Unusual Items"), ("is", "Special Income Charges")]),
    ("pbt",            "Profit before tax",                    "cr", [("is", "Pretax Income")]),
    ("tax",            "Tax expense",                          "cr", [("is", "Tax Provision")]),
    ("tax_rate",       "Effective tax rate",                   "ratio", []),
    ("net_income",     "Profit after tax (to owners)",         "cr", [("is", "Net Income"), ("is", "Net Income Common Stockholders")]),
    ("ni_cont",        "Profit from continuing operations",    "cr", [("is", "Net Income From Continuing Operation Net Minority Interest"),
                                                                       ("is", "Net Income Continuous Operations")]),
    # Balance sheet
    ("total_assets",   "Total assets",                         "cr", [("bs", "Total Assets")]),
    ("current_assets", "Current assets",                       "cr", [("bs", "Current Assets")]),
    ("receivables",    "Trade receivables",                    "cr", [("bs", "Accounts Receivable"), ("bs", "Receivables"), ("bs", "Gross Accounts Receivable")]),
    ("inventory",      "Inventories",                          "cr", [("bs", "Inventory")]),
    ("other_ca",       "Other current assets",                 "cr", [("bs", "Other Current Assets"), ("bs", "Prepaid Assets")]),
    ("cash",           "Cash and cash equivalents",            "cr", [("bs", "Cash And Cash Equivalents")]),
    ("st_investments", "Current investments",                  "cr", [("bs", "Other Short Term Investments")]),
    ("cash_sti",       "Cash + current investments",           "cr", [("bs", "Cash Cash Equivalents And Short Term Investments")]),
    ("net_ppe",        "Property, plant & equipment (net)",    "cr", [("bs", "Net PPE")]),
    ("gross_ppe",      "PPE gross block",                      "cr", [("bs", "Gross PPE")]),
    ("acc_dep",        "Accumulated depreciation",             "cr", [("bs", "Accumulated Depreciation")]),
    # Beneish AQI 'Securities' = NON-CURRENT investments only. Current investments are already inside current
    # assets; counting them twice made 1 - (CA + PPE + Sec)/TA negative (Kaynes FY25). If the total line is
    # absent, _derive sums the non-current component lines (NONCURRENT_INV_LABELS).
    ("securities",     "Non-current investments (for Beneish AQI)", "cr", [("bs", "Investments And Advances")]),
    ("current_liab",   "Current liabilities",                  "cr", [("bs", "Current Liabilities")]),
    ("payables",       "Trade payables",                       "cr", [("bs", "Accounts Payable"), ("bs", "Payables")]),
    ("lt_debt",        "Non-current borrowings",               "cr", [("bs", "Long Term Debt"), ("bs", "Long Term Debt And Capital Lease Obligation")]),
    ("current_debt",   "Current borrowings",                   "cr", [("bs", "Current Debt"), ("bs", "Current Debt And Capital Lease Obligation")]),
    ("total_debt",     "Total borrowings",                     "cr", [("bs", "Total Debt")]),
    ("total_liab",     "Total liabilities",                    "cr", [("bs", "Total Liabilities Net Minority Interest")]),
    ("total_equity_gross", "Total equity incl. minority",      "cr", [("bs", "Total Equity Gross Minority Interest")]),
    ("equity",         "Equity attributable to owners",        "cr", [("bs", "Stockholders Equity"), ("bs", "Common Stock Equity")]),
    ("capital_stock",  "Equity share capital",                 "cr", [("bs", "Capital Stock"), ("bs", "Common Stock")]),
    ("retained",       "Retained earnings",                    "cr", [("bs", "Retained Earnings")]),
    ("shares",         "Shares outstanding (count)",           "count", [("bs", "Ordinary Shares Number"), ("bs", "Share Issued")]),
    # Cash flow statement
    ("cfo",            "Net cash from operating activities",   "cr", [("cf", "Operating Cash Flow"), ("cf", "Cash Flow From Continuing Operating Activities")]),
    ("cfi",            "Net cash from investing activities",   "cr", [("cf", "Investing Cash Flow"), ("cf", "Cash Flow From Continuing Investing Activities")]),
    ("cff",            "Net cash from financing activities",   "cr", [("cf", "Financing Cash Flow"), ("cf", "Cash Flow From Continuing Financing Activities")]),
    ("capex",          "Purchase of PPE (capex)",              "cr", [("cf", "Capital Expenditure"), ("cf", "Purchase Of PPE")]),
    ("dividends",      "Dividends paid",                       "cr", [("cf", "Cash Dividends Paid"), ("cf", "Common Stock Dividend Paid")]),
    ("gain_sale_adj",  "(Gain)/loss on sale of PPE (CF adj.)", "cr", [("cf", "Gain Loss On Sale Of PPE"), ("cf", "Gain On Sale Of PPE")]),
    ("equity_issued",  "Proceeds from issue of shares",        "cr", [("cf", "Issuance Of Capital Stock"), ("cf", "Common Stock Issuance")]),
    ("interest_paid",  "Interest paid (CF)",                   "cr", [("cf", "Interest Paid Cff"), ("cf", "Interest Paid Cfo")]),
    ("debt_repaid",    "Repayment of borrowings (CF)",         "cr", [("cf", "Repayment Of Debt"), ("cf", "Long Term Debt Payments")]),
]
FIELDS = [s[0] for s in SCHEMA]
LABEL = {s[0]: s[1] for s in SCHEMA}
UNIT = {s[0]: s[2] for s in SCHEMA}
# Components of Yahoo's 'Investments And Advances' (all non-current). 'Available For Sale Securities' is left
# out on purpose: in these frames it is a subset of 'Investmentin Financial Assets' (AVALON: equal values).
NONCURRENT_INV_LABELS = ["Long Term Equity Investment", "Investmentin Financial Assets",
                         "Investment Properties", "Other Investments"]
SECURITY_LABELS = ["Investments And Advances"] + NONCURRENT_INV_LABELS


def fy_label(d: pd.Timestamp) -> str:
    """Indian fiscal label: year ending Mar 2026 -> FY26. Year-ends Apr-Dec fall in the next FY."""
    d = pd.Timestamp(d)
    y = d.year if d.month <= 3 else d.year + 1
    return f"FY{y % 100:02d}"


def _num(x):
    try:
        v = float(str(x).replace(",", "").replace("%", "").strip())
        return v if math.isfinite(v) else np.nan
    except Exception:  # noqa: BLE001
        return np.nan


@dataclass
class StdCompany:
    ticker: str
    name: str = ""
    currency_note: str = ""
    values: pd.DataFrame = field(default_factory=pd.DataFrame)
    prov: dict = field(default_factory=dict)
    code: dict = field(default_factory=dict)
    fy_end: dict = field(default_factory=dict)
    market: dict = field(default_factory=dict)
    nse: dict = field(default_factory=dict)
    raw: dict = field(default_factory=dict)
    pulls_meta: dict = field(default_factory=dict)
    unmapped: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)
    benford_numbers: list = field(default_factory=list)
    scope: dict = field(default_factory=dict)        # universe.scope_for; {} = every model applies

    # -- helpers used by metrics.py ---------------------------------------
    @property
    def years(self) -> list[str]:
        """FY labels, newest first."""
        return sorted(self.values.columns, key=lambda s: int(s[2:]), reverse=True)

    def v(self, fld: str, fy: str):
        try:
            x = self.values.at[fld, fy]
            return float(x) if pd.notna(x) else np.nan
        except KeyError:
            return np.nan

    def src(self, fld: str, fy: str) -> str:
        return self.prov.get((fld, fy), "missing")

    def prior(self, fy: str, k: int = 1):
        """FY label k years before fy (exists only if that year is in the data)."""
        target = f"FY{(int(fy[2:]) - k) % 100:02d}"
        return target if target in self.values.columns else None


# ---------------------------------------------------------------------------
# Annual statements
# ---------------------------------------------------------------------------
def _frame(pulls, key):
    p = pulls.get(key)
    if not p or p["payload"] is None or not isinstance(p["payload"], pd.DataFrame):
        return pd.DataFrame()
    return p["payload"]


def _cell(df, label, col):
    if df.empty or col not in df.columns:
        return np.nan
    if isinstance(label, tuple):
        parts = [_cell(df, lab, col) for lab in label]
        return float(np.sum(parts)) if all(pd.notna(p) for p in parts) else np.nan
    if label not in df.index:
        return np.nan
    x = df.at[label, col]
    if isinstance(x, pd.Series):     # duplicated label
        x = x.dropna().iloc[0] if x.notna().any() else np.nan
    return float(x) if pd.notna(x) else np.nan


def _translate_to_inr(sc: StdCompany, pulls: dict, cur: str) -> dict:
    """Yahoo shows some Indian firms' statements in another currency (Infosys: USD). Translate the annual frames to
    rupees the Ind AS 21 way: income and cash flow at the FY average rate, balance sheet at the closing rate (Yahoo
    <CUR>INR=X daily closes). No rate -> that year is left missing, never mixed with rupee market data."""
    h = _frame(pulls, "yf_fx")
    rates = h["Close"].dropna() if "Close" in getattr(h, "columns", []) else pd.Series(dtype=float)
    if len(rates):
        rates.index = pd.to_datetime(rates.index).tz_localize(None) if rates.index.tz is not None else pd.to_datetime(rates.index)
    out, fx = dict(pulls), {}
    for key in ("yf_income_annual", "yf_balance_annual", "yf_cashflow_annual"):
        df = _frame(pulls, key)
        if df.empty:
            continue
        sc.raw[f"asreported_{key}"] = df
        new = df.copy().astype(object)
        money = [i for i in df.index if not re.search(r"share|tax rate|number", str(i), re.I) or "eps" in str(i).lower()]
        for c in df.columns:
            end = pd.Timestamp(c)
            end = end.tz_localize(None) if end.tzinfo else end
            yr = rates[(rates.index > end - pd.DateOffset(years=1)) & (rates.index <= end)]
            ok = len(yr) >= 200
            r = (float(yr.iloc[-1]) if key == "yf_balance_annual" else float(yr.mean())) if ok else np.nan
            fx[(key, fy_label(c))] = r
            new.loc[money, c] = pd.to_numeric(df.loc[money, c], errors="coerce") * r
        out[key] = {**pulls[key], "payload": new}
    sc.raw["fx"] = fx
    sc.currency_note = (f"Yahoo reports this company's statements in {cur}. Translated to rupees with Yahoo {cur}INR=X: "
                        "FY-average rate for income and cash flow, closing rate for the balance sheet (Ind AS 21 method). "
                        "Figures can differ slightly from the company's own rupee accounts."
                        if len(rates) else f"DATA NEEDED: {cur}/INR rate. Statements are in {cur} and are not shown in rupees.")
    sc.notes.append(sc.currency_note)
    return out


def _label_translation(sc: StdCompany, cur: str) -> None:
    fx = sc.raw.get("fx") or {}
    for key, attr, kind in (("yf_income_annual", "income_stmt", "FY avg"), ("yf_balance_annual", "balance_sheet", "closing"),
                            ("yf_cashflow_annual", "cashflow", "FY avg")):
        for (fld, fy), src in list(sc.prov.items()):
            r = fx.get((key, fy))
            if UNIT.get(fld) == "cr" and src.startswith(f"yfinance.{attr}[") and r:
                sc.prov[(fld, fy)] = f"{src} in {cur} x {r:.4f} ({kind} {cur}INR=X)"


def _build_annual(sc: StdCompany, pulls: dict) -> None:
    frames = {"is": _frame(pulls, "yf_income_annual"), "bs": _frame(pulls, "yf_balance_annual"),
              "cf": _frame(pulls, "yf_cashflow_annual")}
    sc.raw.update({f"annual_{k}": v for k, v in frames.items()})

    # map each frame's date columns to FY labels
    col_for = {k: {} for k in frames}
    for k, df in frames.items():
        for c in df.columns:
            fy = fy_label(c)
            col_for[k][fy] = c
            sc.fy_end[fy] = max(sc.fy_end.get(fy, pd.Timestamp(c)), pd.Timestamp(c))
    fys = sorted(sc.fy_end, key=lambda s: int(s[2:]), reverse=True)
    vals = pd.DataFrame(index=FIELDS, columns=fys, dtype=float)
    used = {k: set() for k in frames}

    for fld, _lab, unit, cands in SCHEMA:
        for fy in fys:
            for fr, lab in cands:
                col = col_for[fr].get(fy)
                if col is None:
                    continue
                x = _cell(frames[fr], lab, col)
                if pd.notna(x):
                    scale = C.RUPEES_PER_CRORE if unit == "cr" else 1.0
                    vals.at[fld, fy] = x / scale
                    labtxt = " + ".join(lab) if isinstance(lab, tuple) else lab
                    sc.prov[(fld, fy)] = f"yfinance.{ATTR[fr]}['{labtxt}']"
                    sc.code[(fld, fy)] = "Y"
                    used[fr].update(lab if isinstance(lab, tuple) else [lab])
                    break
    sc.values = vals

    # raw labels that no schema field used (for remapping)
    for k, df in frames.items():
        sc.unmapped[k] = [str(i) for i in df.index if i not in used[k]]

    _derive(sc, frames, col_for)


def _set(sc, fld, fy, val, how, code="D"):
    if pd.notna(val):
        sc.values.at[fld, fy] = val
        sc.prov[(fld, fy)] = how
        sc.code[(fld, fy)] = code


def _derive(sc: StdCompany, frames: dict, col_for: dict) -> None:
    """Fallbacks from Design Spec 7a. Each is used only when the direct label is missing."""
    v = sc.v
    for fy in sc.values.columns:
        miss = lambda f: pd.isna(v(f, fy))  # noqa: E731
        if miss("cogs") and pd.notna(v("revenue", fy)) and pd.notna(v("gross_profit", fy)):
            _set(sc, "cogs", fy, v("revenue", fy) - v("gross_profit", fy), "derived: revenue - gross_profit")
        if miss("ebit") and pd.notna(v("pbt", fy)) and pd.notna(v("interest", fy)):
            _set(sc, "ebit", fy, v("pbt", fy) + abs(v("interest", fy)), "derived: PBT + finance costs")
        if miss("interest") and pd.notna(v("interest_paid", fy)):
            _set(sc, "interest", fy, abs(v("interest_paid", fy)), "derived: |interest paid| from cash flow")
            if miss("ebit") and pd.notna(v("pbt", fy)):
                _set(sc, "ebit", fy, v("pbt", fy) + v("interest", fy), "derived: PBT + finance costs")
        if miss("ebitda") and pd.notna(v("ebit", fy)) and pd.notna(v("da", fy)):
            _set(sc, "ebitda", fy, v("ebit", fy) + abs(v("da", fy)), "derived: EBIT + D&A")
        if miss("sga") and all(pd.notna(v(f, fy)) for f in ("total_expenses", "cogs", "da", "interest")):
            _set(sc, "sga", fy, v("total_expenses", fy) - v("cogs", fy) - abs(v("da", fy)) - abs(v("interest", fy)),
                 "derived (Ind AS nature-of-expense proxy): total expenses - COGS - D&A - finance costs")
        # tax rate
        if pd.notna(v("tax", fy)) and pd.notna(v("pbt", fy)) and v("pbt", fy) > 0:
            _set(sc, "tax_rate", fy, v("tax", fy) / v("pbt", fy), "derived: tax expense / PBT")
        else:
            col = col_for["is"].get(fy)
            tr = _cell(frames["is"], "Tax Rate For Calcs", col) if col is not None else np.nan
            _set(sc, "tax_rate", fy, tr, "yfinance.income_stmt['Tax Rate For Calcs']", code="Y")
        if miss("ni_cont") and pd.notna(v("net_income", fy)):
            _set(sc, "ni_cont", fy, v("net_income", fy), "derived: = net income (no continuing-ops line)")
        if miss("cash_sti") and pd.notna(v("cash", fy)):
            sti = v("st_investments", fy)
            _set(sc, "cash_sti", fy, v("cash", fy) + (sti if pd.notna(sti) else 0.0),
                 "derived: cash + current investments" + ("" if pd.notna(sti) else " (no current-investment line)"))
        if miss("other_ca") and all(pd.notna(v(f, fy)) for f in ("current_assets", "cash_sti", "receivables", "inventory")):
            _set(sc, "other_ca", fy, v("current_assets", fy) - v("cash_sti", fy) - v("receivables", fy) - v("inventory", fy),
                 "derived (residual): current assets - cash & current inv. - receivables - inventory")
        if miss("gross_ppe") and pd.notna(v("net_ppe", fy)) and pd.notna(v("acc_dep", fy)):
            _set(sc, "gross_ppe", fy, v("net_ppe", fy) + abs(v("acc_dep", fy)), "derived: net PPE + |accumulated depreciation|")
        if miss("lt_debt") and pd.notna(v("total_debt", fy)) and pd.notna(v("current_debt", fy)):
            _set(sc, "lt_debt", fy, v("total_debt", fy) - v("current_debt", fy), "derived: total debt - current borrowings")
        if miss("total_debt") and pd.notna(v("lt_debt", fy)) and pd.notna(v("current_debt", fy)):
            _set(sc, "total_debt", fy, v("lt_debt", fy) + v("current_debt", fy), "derived: non-current + current borrowings")
        if miss("total_liab") and pd.notna(v("total_assets", fy)) and pd.notna(v("total_equity_gross", fy)):
            _set(sc, "total_liab", fy, v("total_assets", fy) - v("total_equity_gross", fy), "derived: total assets - total equity")
        if miss("retained") and pd.notna(v("equity", fy)) and pd.notna(v("capital_stock", fy)):
            _set(sc, "retained", fy, v("equity", fy) - v("capital_stock", fy),
                 "derived (other-equity proxy): equity - share capital")
        if miss("securities"):
            bs = frames["bs"]
            col = col_for["bs"].get(fy)
            parts = {lab: _cell(bs, lab, col) for lab in NONCURRENT_INV_LABELS} if col is not None else {}
            parts = {k: x for k, x in parts.items() if pd.notna(x)}
            if parts:
                _set(sc, "securities", fy, sum(parts.values()) / C.RUPEES_PER_CRORE,
                     "derived: non-current investments = " + " + ".join(f"yfinance.balance_sheet['{k}']" for k in parts))
            elif not bs.empty and not any(lab in bs.index for lab in SECURITY_LABELS):
                _set(sc, "securities", fy, 0.0, "ASSUMED 0: balance sheet has no investment rows (spec 7a)", code="A")


# ---------------------------------------------------------------------------
# Market data
# ---------------------------------------------------------------------------
def _build_market(sc: StdCompany, pulls: dict) -> None:
    hist = pulls.get("yf_history", {}).get("payload")
    fast = pulls.get("yf_fast", {}).get("payload") or {}
    m = {"price_fy_end": {}, "mcap_fy_end": {}, "price_fy_end_date": {}}
    hist_src = "yfinance.history Close"
    nfb = pulls.get("nse_price_fallback") or {}
    if not (isinstance(hist, pd.DataFrame) and not hist.empty) and isinstance(nfb.get("payload"), pd.DataFrame):
        # Yahoo history failed: NSE closing prices (data_fetch.fetch_nse_prices), labelled as such
        hist, hist_src = nfb["payload"], f"NSE {nfb.get('endpoint')} CH_CLOSING_PRICE [{nfb.get('status')}]"
        sc.notes.append("Price history from the NSE fallback (yfinance history failed).")
    if isinstance(hist, pd.DataFrame) and not hist.empty:
        h = hist.copy()
        h.index = pd.to_datetime(h.index).tz_localize(None) if h.index.tz is not None else pd.to_datetime(h.index)
        sc.raw["price_history"] = h[["Close"]]
        for fy, end in sc.fy_end.items():
            endn = pd.Timestamp(end)
            endn = endn.tz_localize(None) if endn.tzinfo else endn
            sub = h.loc[h.index <= endn]
            if not sub.empty and (endn - sub.index[-1]).days <= 10:
                px = float(sub["Close"].iloc[-1])
                m["price_fy_end"][fy] = px
                m["price_fy_end_date"][fy] = sub.index[-1].date().isoformat()
                sh = sc.v("shares", fy)
                if pd.notna(sh):
                    m["mcap_fy_end"][fy] = px * sh / C.RUPEES_PER_CRORE
        m["price_live"] = float(h["Close"].iloc[-1])
        m["price_live_date"] = h.index[-1].date().isoformat()
        m["price_source"] = f"{hist_src} (last row)"
        m["price_history_source"] = hist_src
        yr = h.loc[h.index > h.index[-1] - pd.Timedelta(days=365)]
        m["high_52w"], m["low_52w"] = float(yr["Close"].max()), float(yr["Close"].min())
        if "Dividends" in yr.columns and len(yr) > 200:
            m["dps_ttm"] = float(yr["Dividends"].sum())
    if fast.get("last_price"):
        m["price_live"] = float(fast["last_price"])
        m["price_source"] = "yfinance.fast_info['last_price']"
    if fast.get("market_cap"):
        m["mcap_live"] = float(fast["market_cap"]) / C.RUPEES_PER_CRORE
        m["mcap_source"] = "yfinance.fast_info['market_cap']"
    elif m.get("price_live") and sc.years and pd.notna(sc.v("shares", sc.years[0])):
        m["mcap_live"] = m["price_live"] * sc.v("shares", sc.years[0]) / C.RUPEES_PER_CRORE
        m["mcap_source"] = f"derived: live price x shares ({sc.years[0]})"
    p = pulls.get("yf_fast") or pulls.get("yf_history") or {}
    m["live_fetched_at"] = p.get("fetched_at")
    m["live_status"] = p.get("status")
    sc.market = m


def apply_quote(sc: StdCompany, q: dict | None) -> None:
    """Overlay the 15-minute live quote (data_fetch.fetch_quote) on sc.market, so live P/E, P/OCF and the
    Cash-Verified P/E use the latest traded price without re-pulling statements.
    Market cap = quote price x shares implied by Yahoo's own fast_info (market_cap / last_price), else the
    latest balance-sheet share count. Two timestamps are kept apart:
      price_time       = exchange time of the last 5-minute bar (when the price was set)
      live_fetched_at  = when this app fetched it."""
    if q is not None:
        sc.pulls_meta["yf_quote"] = {x: q.get(x) for x in ("source", "endpoint", "status", "fetched_at", "stale_since", "error")}
    if not q or q.get("status") not in ("live", "cached", "stale") or not q.get("payload"):
        if q is not None:
            sc.market["quote_status"] = q.get("status")
            sc.market["quote_error"] = q.get("error")
        return
    m, p = sc.market, q["payload"]
    old_px, old_mc = m.get("price_live"), m.get("mcap_live")
    if old_px and old_mc and old_px > 0:
        shares, sh_src = old_mc * C.RUPEES_PER_CRORE / old_px, "shares implied by yfinance.fast_info market_cap / last_price"
    elif sc.years and pd.notna(sc.v("shares", sc.years[0])):
        shares, sh_src = sc.v("shares", sc.years[0]), f"shares ({sc.years[0]} balance sheet)"
    else:
        shares, sh_src = None, None
    m["snapshot_price"], m["snapshot_mcap"], m["snapshot_fetched_at"] = old_px, old_mc, m.get("live_fetched_at")
    m["price_live"] = p["price"]
    m["price_live_date"] = p["price_time"][:10]
    m["price_time"] = p.get("price_time_txt") or p["price_time"]
    m["price_source"] = p["source"]
    if shares:
        m["mcap_live"] = p["price"] * shares / C.RUPEES_PER_CRORE
        m["mcap_source"] = f"derived: quote price x {sh_src}"
    m["live_fetched_at"] = q.get("fetched_at")
    m["live_status"] = q.get("status")
    m["quote_status"] = q.get("status")
    if q.get("stale_since"):
        m["quote_stale_since"] = q["stale_since"]


def _derive_dividends(sc: StdCompany, pulls: dict) -> None:
    """Dividends fallback when the cash-flow line 'Cash Dividends Paid' is absent (CLAUDE.md Task 1):
      * Yahoo dividend events with ex-date inside the FY  -> -(sum of DPS x FY-end shares), code D
      * no events, and both the dividend pull and the price history cover the whole FY -> 0, code D
      * otherwise stays missing (DATA NEEDED). Sign follows the cash-flow statement (outflow negative).
    Caveat (stated in provenance): ex-date timing and FY-end share count approximate the cash paid."""
    pull = pulls.get("yf_dividends") or {}
    if pull.get("status") not in ("live", "cached", "stale"):
        return
    ev = pull.get("payload")
    ev = ev if isinstance(ev, pd.Series) else pd.Series(dtype=float)
    if not ev.empty:
        ev = ev.copy()
        ev.index = pd.to_datetime(ev.index)
        ev.index = ev.index.tz_localize(None) if ev.index.tz is not None else ev.index
    ph = sc.raw.get("price_history")
    first_px = ph.index.min() if isinstance(ph, pd.DataFrame) and not ph.empty else None
    tag = f"Yahoo Ticker.dividends @ {pull.get('fetched_at')} [{pull.get('status')}]"
    for fy in sc.values.columns:
        if pd.notna(sc.v("dividends", fy)) or fy not in sc.fy_end:
            continue
        end = pd.Timestamp(sc.fy_end[fy]).tz_localize(None) if pd.Timestamp(sc.fy_end[fy]).tzinfo else pd.Timestamp(sc.fy_end[fy])
        start = end - pd.DateOffset(years=1) + pd.Timedelta(days=1)
        inside = ev[(ev.index >= start) & (ev.index <= end)] if not ev.empty else ev
        sh = sc.v("shares", fy)
        if not inside.empty:
            if pd.notna(sh):
                dps = float(inside.sum())
                _set(sc, "dividends", fy, -dps * sh / C.RUPEES_PER_CRORE,
                     f"derived: -(DPS {dps:g} from {len(inside)} ex-date event(s) in {fy} x FY-end shares), {tag}")
        elif first_px is not None and first_px <= start:
            _set(sc, "dividends", fy, 0.0,
                 f"derived: 0, no dividend events in {fy} and price history starts {first_px.date()}, {tag}")


# ---------------------------------------------------------------------------
# NSE parsing (field names detected by name; overrides in config.NSE_FIELD_OVERRIDES)
# ---------------------------------------------------------------------------
def _records(payload):
    if isinstance(payload, list):
        return [r for r in payload if isinstance(r, dict)]
    if isinstance(payload, dict):
        for k in ("data", "Data", "records"):
            if isinstance(payload.get(k), list):
                return [r for r in payload[k] if isinstance(r, dict)]
    return []


def _pick_key(keys, override, must, any_of=(), exclude=()):
    if override:
        return override if override in keys else None
    for k in keys:
        kl = k.lower()
        if all(m in kl for m in must) and (not any_of or any(a in kl for a in any_of)) \
                and not any(e in kl for e in exclude):
            return k
    return None


def _date_key(keys, override):
    if override:
        return override if override in keys else None
    for k in keys:
        if k.lower() in ("date", "an_dt", "sort_date", "broadcastdt", "broadcastdate", "shp"):
            return k
    for k in keys:
        if "date" in k.lower() or k.lower().endswith("dt"):
            return k
    return None


def _build_nse(sc: StdCompany, pulls: dict) -> None:
    ov = C.NSE_FIELD_OVERRIDES
    out = {"promoter": pd.DataFrame(columns=["date", "promoter_pct"]),
           "pledge": pd.DataFrame(columns=["date", "pledge_pct_of_promoter"]),
           "announcements": [], "fields_used": {}, "notes": []}

    # shareholding
    recs = _records((pulls.get("nse_shareholding") or {}).get("payload"))
    if recs:
        keys = list(recs[0].keys())
        dk = _date_key(keys, ov["shareholding_date"])
        pk = ov["shareholding_promoter_pct"] or ("pr_and_prgrp" if "pr_and_prgrp" in keys else
                                                  _pick_key(keys, None, ["prom"], exclude=("non",)))
        out["fields_used"]["shareholding"] = {"date": dk, "promoter_pct": pk, "keys_seen": keys}
        if dk and pk:
            df = pd.DataFrame({"date": pd.to_datetime([r.get(dk) for r in recs], errors="coerce", dayfirst=True, format="mixed"),
                               "promoter_pct": [_num(r.get(pk)) for r in recs]}).dropna()
            out["promoter"] = df.sort_values("date").drop_duplicates("date", keep="last").reset_index(drop=True)
        else:
            out["notes"].append(f"Shareholding fields not resolved; keys seen: {keys}")

    # pledge
    recs = _records((pulls.get("nse_pledge") or {}).get("payload"))
    if recs:
        keys = list(recs[0].keys())
        dk = _date_key(keys, ov["pledge_date"])
        pct_k = ov["pledge_pct_of_promoter"] or _pick_key(keys, None, ["pledg", "prom"], any_of=("per", "pct")) \
            or next((k for k in C.NSE_PLEDGE_PCT_CANDIDATES if k in keys), None)
        sh_k = ov["pledge_shares"] or _pick_key(keys, None, ["pledg"], any_of=("num", "no", "tot", "shares"),
                                                 exclude=("per", "pct"))
        prom_k = ov["pledge_promoter_shares"] or _pick_key(keys, None, ["prom"], any_of=("share", "hold"),
                                                            exclude=("per", "pct", "pledg"))
        out["fields_used"]["pledge"] = {"date": dk, "pct_of_promoter": pct_k, "pledged_shares": sh_k,
                                        "promoter_shares": prom_k, "keys_seen": keys}
        rows = []
        for r in recs:
            d = pd.to_datetime(r.get(dk), errors="coerce", dayfirst=True, format="mixed") if dk else pd.NaT
            if pct_k:
                pct, how = _num(r.get(pct_k)), f"NSE pledge['{pct_k}']"
            elif sh_k and prom_k and _num(r.get(prom_k)):
                pct, how = 100 * _num(r.get(sh_k)) / _num(r.get(prom_k)), f"NSE pledge: 100 x ['{sh_k}'] / ['{prom_k}']"
            else:
                pct, how = np.nan, None
            rows.append({"date": d, "pledge_pct_of_promoter": pct, "how": how})
        df = pd.DataFrame(rows).dropna(subset=["date", "pledge_pct_of_promoter"])
        out["pledge"] = df.sort_values("date").drop_duplicates("date", keep="last").reset_index(drop=True)
        if df.empty:
            out["notes"].append(f"Pledge fields not resolved; keys seen: {keys}. Set config.NSE_FIELD_OVERRIDES.")
    xb = pulls.get("nse_shp_xbrl") or {}
    if not recs and isinstance(xb.get("payload"), list) and xb["payload"]:   # empty list -> DATA NEEDED path below
        # NSE pledge dataset empty: use the pledge filed in each shareholding-pattern XBRL (Table II)
        rows = []
        for x in xb["payload"]:
            d = pd.to_datetime(x.get("date"), errors="coerce", dayfirst=True, format="mixed")
            f = pd.to_datetime(x.get("filed"), errors="coerce", dayfirst=True, format="mixed")
            pct = x.get("pledge_pct_of_promoter")
            how = (None if pct is None else
                   f"NSE shareholding XBRL ({x.get('format')} format, {x.get('basis')}): "
                   + ("company declares no promoter shares pledged" if x.get("declared_pledge") is False
                      else f"{x.get('pledged_shares'):,.0f} / {x.get('promoter_shares'):,.0f} promoter shares")
                   + f"; {x.get('xbrl')}")
            rows.append({"date": d, "filed": f, "pledge_pct_of_promoter": pct, "how": how, "xbrl": x.get("xbrl"),
                         "error": x.get("error")})
        df = pd.DataFrame(rows, columns=["date", "filed", "pledge_pct_of_promoter", "how", "xbrl", "error"])
        bad = df[df["pledge_pct_of_promoter"].isna()]
        if len(bad):
            out["notes"].append(f"{len(bad)} XBRL filing(s) without a readable pledge figure: "
                                + "; ".join(f"{r.date.date() if pd.notna(r.date) else '?'} {r.error or 'pledge declared, count not found'}"
                                            for r in bad.itertuples()) + ". " + C.PLEDGE_DATA_NEEDED)
        df = df.dropna(subset=["date", "pledge_pct_of_promoter"])
        out["pledge"] = df.sort_values("date").drop_duplicates("date", keep="last").reset_index(drop=True)
        out["pledge_source"] = "NSE shareholding-pattern XBRL"
        out["fields_used"]["pledge"] = {"source": "XBRL", "quarters": len(df), "status": xb.get("status")}
        if df.empty:
            out["pledge_status"] = "NSE pledge dataset empty and no readable XBRL pledge figure"
    if not recs and not len(out["pledge"]):
        # Empty NSE answer = missing data, never zero pledge (docs/REAL_DATA_FINDINGS.md section 3)
        pay = (pulls.get("nse_pledge") or {}).get("payload")
        site = pay.get("_site_check", {}) if isinstance(pay, dict) else {}
        if site.get("unavailable_site_wide"):
            why = (f"NSE pledge dataset unavailable site-wide ({site.get('endpoint')} returned "
                   f"NUMBER_OF_COMPANY = {site.get('NUMBER_OF_COMPANY')})")
        elif pay is not None:
            why = "NSE pledge endpoint returned no records for this symbol"
        else:
            why = "NSE pledge pull failed"
        out["pledge_status"] = why
        out["notes"].append(f"{why}. {C.PLEDGE_DATA_NEEDED}")

    # announcements
    recs = _records((pulls.get("nse_announcements") or {}).get("payload"))
    if recs:
        keys = list(recs[0].keys())
        dk = _date_key(keys, None)
        text_keys = [k for k in keys if k.lower() in ("desc", "attchmnttext", "subject", "sm_name", "headline")] or \
                    [k for k in keys if isinstance(recs[0].get(k), str)]
        out["fields_used"]["announcements"] = {"date": dk, "text": text_keys}
        for r in recs:
            text = " | ".join(str(r.get(k)) for k in text_keys if r.get(k))
            out["announcements"].append({
                "date": pd.to_datetime(r.get(dk), errors="coerce", dayfirst=True, format="mixed") if dk else pd.NaT,
                "text": text,
                # attchmntFile is the PDF link; other *file* keys (attFilePath) are usually empty
                "file": r.get("attchmntFile") or next((r.get(k) for k in keys if "file" in k.lower() and r.get(k)
                                                       and str(r.get(k)).startswith("http")), None),
            })
    for key in ("nse_shareholding", "nse_pledge", "nse_announcements", "nse_shp_xbrl"):
        p = pulls.get(key)
        if p:
            out.setdefault("status", {})[key] = (p["status"], p["fetched_at"], p["stale_since"])
    sc.nse = out


# ---------------------------------------------------------------------------
# Benford sample: every non-zero number in the raw annual statements + quarterly P&L
# ---------------------------------------------------------------------------
def _benford_sample(sc: StdCompany, pulls: dict) -> None:
    nums = set()
    for key in ("yf_income_annual", "yf_balance_annual", "yf_cashflow_annual", "yf_income_quarterly"):
        df = _frame(pulls, key)
        for col in df.columns:
            for x in df[col].values:
                try:
                    x = abs(float(x))
                except Exception:  # noqa: BLE001
                    continue
                if math.isfinite(x) and x >= 10:      # ignore tiny values / ratios
                    nums.add((key, str(col), round(x, 2)))   # de-duplicate repeated subtotals per period
    sc.benford_numbers = [n[2] for n in nums]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def standardise_company(ticker: str, pulls: dict) -> StdCompany:
    frames = all((pulls.get(k) or {}).get("payload") is not None for k in ("yf_income_annual", "yf_balance_annual", "yf_cashflow_annual"))
    filing = pulls.get("filing") or {}
    if filing.get("payload") is not None and (filing.get("kind") == "upload" or not frames):
        return _from_filing(ticker, pulls, filing)
    sc = StdCompany(ticker=ticker)
    sc.raw["data_kind"] = "auto" if frames else "none"
    info = (pulls.get("yf_info") or {}).get("payload") or {}
    sc.name = info.get("longName") or ticker
    fc = info.get("financialCurrency")
    foreign = fc if fc and fc != "INR" else None
    sc.pulls_meta = {k: {x: p.get(x) for x in ("source", "endpoint", "status", "fetched_at", "stale_since", "error")}
                     for k, p in pulls.items()}
    _build_annual(sc, _translate_to_inr(sc, pulls, foreign) if foreign else pulls)
    if foreign:
        _label_translation(sc, foreign)
        sc.raw.update({f"inr_{k}": sc.raw.get(f"annual_{k}") for k in ("is", "bs", "cf")})      # translated frames (sector_engine)
        for k, key in (("is", "yf_income_annual"), ("bs", "yf_balance_annual"), ("cf", "yf_cashflow_annual")):
            sc.raw[f"annual_{k}"] = sc.raw.get(f"asreported_{key}", sc.raw.get(f"annual_{k}"))   # Excel Raw_ sheets: as received
    _build_market(sc, pulls)
    _derive_dividends(sc, pulls)
    _build_nse(sc, pulls)
    _benford_sample(sc, pulls)
    sc.raw["info"] = info
    q = _frame(pulls, "yf_income_quarterly")
    if not q.empty:
        sc.raw["quarterly_is"] = q
    return sc


def _from_filing(ticker: str, pulls: dict, filing: dict) -> StdCompany:
    """Company built from a permitted source (providers.py) instead of Yahoo. Same schema, same engine."""
    df, kind = filing["payload"], filing.get("kind", "filed")
    label = {"auto": "SEC EDGAR", "filed": "Annual report", "found": "Annual report", "upload": "Upload"}[kind]
    sc = from_long(df, df["company"].iloc[0], label, pulls.get("yf_history"), code="U" if kind == "upload" else "F")
    sc.ticker = ticker
    meta = C.SEC_FILERS.get(ticker, {})
    sc.raw.update(data_kind=kind, info={**((pulls.get("yf_info") or {}).get("payload") or {}), "longName": sc.name})
    if meta:
        sc.raw["info"].update(sector=meta["sector"], industry=meta["industry"], classified_by="SEC filing")
    if ticker in C.FILING_SECTORS:
        sc.raw["info"]["sector_id"] = C.FILING_SECTORS[ticker]
    auto_sec = filing.get("sector") or {}
    if auto_sec and not meta and ticker not in C.FILING_SECTORS:          # sector read from the report by rule
        if auto_sec.get("id"):
            sc.raw["info"].update(sector_id=auto_sec["id"], sector_how=auto_sec["how"])
        else:
            sc.raw["info"].update(industry="sector not clear from its report", classified_by="annual report", makes_goods=bool(auto_sec.get("made")))
    if filing.get("filled"):
        sc.notes.append(filing["filled"])
    bases = sorted(set(df["basis"]) - {"consolidated", "as uploaded", ""})
    if bases == ["standalone"]:
        sc.currency_note = "The report has no consolidated accounts, so the company's own (standalone) accounts are shown."
    elif bases:
        sc.currency_note = f"Accounts shown are for the {' / '.join(bases)} only, not the group: its reported ratios are on that basis."
    sc.pulls_meta = {k: {x: p.get(x) for x in ("source", "endpoint", "status", "fetched_at", "stale_since", "error")} for k, p in pulls.items()}
    stds = sorted(set(df["accounting_standard"]))
    fx = df["note"].str.contains("ECB reference rates").any()
    if kind == "auto":
        sc.currency_note = (f"Accounts filed with the US SEC under {', '.join(stds)}"
                            + (", in US dollars, translated with ECB reference rates (year average for income and cash flow, closing for the balance sheet)"
                               if fx else "") + ". They can differ from the Ind AS accounts.")
    y0 = sc.years[0]
    if sc.market["mcap_fy_end"].get(y0):         # no price feed: value the company at its latest year-end, dated, never called live
        when = f"{sc.fy_end[y0]:%d %b %Y}"
        sc.market.update(mcap_live=sc.market["mcap_fy_end"][y0], valued_at=when, live_fetched_at=when, live_status="historical",
                         mcap_source=f"year-end market value, {sc.market['price_fy_end_date'].get(y0)}")
    sc.notes.append(f"Statements: {filing['source']}, {filing['endpoint']}, {filing['fetched_at']}.")
    return sc


def standardise_universe(universe: dict) -> dict:
    return {tk: standardise_company(tk, pulls) for tk, pulls in universe["companies"].items()}


def deflator_for(universe: dict, fy: str):
    """GDP deflator for the calendar year in which the FY starts (FY26 -> 2025). Returns (value, how)."""
    p = universe.get("deflator") or {}
    series = p.get("payload") or {}
    if not series:
        return np.nan, "DATA NEEDED: World Bank GDP deflator (fetch failed)"
    year = 2000 + int(fy[2:]) - 1
    if year in series:
        return series[year], f"World Bank NY.GDP.DEFL.ZS India {year}"
    latest = max(series)
    return series[latest], f"World Bank NY.GDP.DEFL.ZS India {latest} (latest available; {year} not published)"


def load_backtest(path=None, price_pull: dict | None = None) -> StdCompany | None:
    """Build a StdCompany from backtest_history.csv (the ONLY stored data in the project).

    Long format, one figure per row:
      company,ticker,fiscal_year,period_end,field,value,unit,basis,accounting_standard,
      source_document,page,note
    Rows whose value is blank are ignored (the template ships blank).
    Special fields: price_fy_end (Rs/share), promoter_pct, pledge_pct_of_promoter (%),
    audit_opinion (unmodified | qualified | adverse | disclaimer), auditor_resigned (yes | no).
    If price_fy_end is blank, the FY-end close is taken from the live price history (price_pull).
    """
    path = path or C.BACKTEST_CSV
    try:
        df = pd.read_csv(path, dtype=str, comment="#").fillna("")
    except FileNotFoundError:
        return None
    df = df[df["value"].str.strip() != ""]
    if df.empty:
        return None
    sc = from_long(df, df["company"].iloc[0] + " (BACK-TEST, stored file)", "backtest_history.csv", price_pull)
    sc.notes.append("Back-test company: statements from stored file backtest_history.csv, each cell page-referenced.")
    return sc


def from_long(df: pd.DataFrame, name: str, label: str, price_pull: dict | None = None, code: str = "Y") -> StdCompany:
    """StdCompany from a long table, one sourced figure per row (back-test file, stored filings, SEC EDGAR, uploads)."""
    sc = StdCompany(ticker=df["ticker"].iloc[0], name=name)
    fys = sorted(df["fiscal_year"].unique(), key=lambda s: int(s[2:]), reverse=True)
    sc.values = pd.DataFrame(index=FIELDS, columns=fys, dtype=float)
    promoter, pledge, gov, other, mcap, gov_src = [], [], {}, {}, {}, {}
    for _, r in df.iterrows():
        fy, fld, raw = r["fiscal_year"], r["field"].strip(), r["value"].strip()
        end = pd.Timestamp(r["period_end"]) if r["period_end"] else pd.Timestamp(f"20{fy[2:]}-03-31")
        sc.fy_end[fy] = end
        src = f"{label}: {r['source_document']} {'' if str(r['page']).startswith(('PDF', 'XBRL', '-')) else 'p.'}{r['page']} ({r['basis']}, {r['accounting_standard']})"
        if fld in FIELDS:
            sc.values.at[fld, fy] = _num(raw)
            sc.prov[(fld, fy)] = src
            sc.code[(fld, fy)] = code
        elif fld == "price_fy_end":
            sc.market.setdefault("price_fy_end", {})[fy] = _num(raw)
            sc.market.setdefault("price_fy_end_date", {})[fy] = f"{end.date()} ({src})"
        elif fld == "promoter_pct":
            promoter.append({"date": end, "promoter_pct": _num(raw)})
        elif fld == "pledge_pct_of_promoter":
            pledge.append({"date": end, "pledge_pct_of_promoter": _num(raw), "how": src})
        elif fld in ("audit_opinion", "auditor_resigned"):
            gov.setdefault(fy, {})[fld] = raw.lower()
            gov_src.setdefault(fy, {})[fld] = src
        elif fld == "mcap_fy_end":
            mcap[fy] = (_num(raw), src)
        else:   # manual exhibits, e.g. rpt_advances (S7-8 Advance-to-Revenue); kept, not scored
            other.setdefault(fy, {})[fld] = {"value": _num(raw), "source": src}
    _derive(sc, {"is": pd.DataFrame(), "bs": pd.DataFrame(), "cf": pd.DataFrame()},
            {"is": {}, "bs": {}, "cf": {}})
    # FY-end price from live history where the file leaves it blank
    hist = (price_pull or {}).get("payload")
    if isinstance(hist, pd.DataFrame) and not hist.empty:
        h = hist.copy()
        h.index = pd.to_datetime(h.index).tz_localize(None) if h.index.tz is not None else pd.to_datetime(h.index)
        for fy, end in sc.fy_end.items():
            if fy in sc.market.get("price_fy_end", {}):
                continue
            sub = h.loc[h.index <= end]
            if not sub.empty and (end - sub.index[-1]).days <= 10:
                sc.market.setdefault("price_fy_end", {})[fy] = float(sub["Close"].iloc[-1])
                sc.market.setdefault("price_fy_end_date", {})[fy] = f"{sub.index[-1].date()} (yfinance history, live)"
    sc.market.setdefault("price_fy_end", {})
    sc.market["mcap_fy_end"] = {fy: px * sc.v("shares", fy) / C.RUPEES_PER_CRORE
                                for fy, px in sc.market["price_fy_end"].items() if pd.notna(sc.v("shares", fy))}
    for fy, (x, src) in mcap.items():            # the company's own year-end market capitalisation
        sc.market["mcap_fy_end"][fy] = x
        sc.market.setdefault("price_fy_end_date", {})[fy] = f"{sc.fy_end[fy].date()}, {src}"
    sc.nse = {"promoter": pd.DataFrame(promoter or None, columns=["date", "promoter_pct"]),
              "pledge": pd.DataFrame(pledge or None, columns=["date", "pledge_pct_of_promoter", "how"]),
              "announcements": [], "manual_gov": gov, "gov_src": gov_src, "manual_other": other, "fields_used": {}, "notes": []}
    return sc


def coverage_report(sc: StdCompany, fields: list[str] | None = None) -> str:
    """Y = direct label, D = derived, A = assumed (spec 7a), . = missing."""
    fields = fields or FIELDS
    yrs = sc.years
    lines = [f"COVERAGE  {sc.ticker}  ({sc.name})   Y direct  F filing  U upload  D derived  A assumed  . missing",
             f"{'field':<20}{'Ind AS line':<40}" + "".join(f"{y:>6}" for y in yrs)]
    for f in fields:
        marks = [sc.code.get((f, y), ".") for y in yrs]
        lines.append(f"{f:<20}{LABEL[f][:39]:<40}" + "".join(f"{m:>6}" for m in marks))
    tot = len(fields) * max(len(yrs), 1)
    have = sum(1 for f in fields for y in yrs if (f, y) in sc.code)
    lines.append(f"Filled cells: {have}/{tot} ({100 * have / tot:.0f}%)")
    m = sc.market
    lines.append(f"Market: live price {m.get('price_live')} ({m.get('price_source')}), "
                 f"live mcap Rs cr {round(m['mcap_live'], 1) if m.get('mcap_live') else None}, "
                 f"FY-end prices for {sorted(m.get('price_fy_end', {}))}")
    n = sc.nse
    lines.append(f"NSE: promoter rows {len(n.get('promoter', []))}, pledge rows {len(n.get('pledge', []))}, "
                 f"announcements {len(n.get('announcements', []))}")
    for k, used in n.get("fields_used", {}).items():
        lines.append(f"  NSE {k} fields used: " + ", ".join(f"{a}={b}" for a, b in used.items() if a != "keys_seen"))
    for note in n.get("notes", []) + sc.notes:
        lines.append(f"  NOTE: {note}")
    for k, labs in sc.unmapped.items():
        if labs:
            lines.append(f"  Unused raw {ATTR[k]} labels ({len(labs)}): {', '.join(labs[:40])}{' ...' if len(labs) > 40 else ''}")
    return "\n".join(lines)
