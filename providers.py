"""
providers.py - where a company's statements may come from, in order.

  1 Yahoo Finance (data_fetch.py)     only if config.ALLOW_YAHOO (always on the owner's computer; on a server only with permission)
  2 Uploaded by the visitor           this browser session only, never saved on the server
  3 US SEC EDGAR                      automatic; NSE companies that also file a Form 20-F (config.SEC_FILERS)
  4 Stored company filings            company_filings/<SYMBOL>.csv: figures typed from annual reports, each with document and page
  5 Nothing                           the app says so. No figure is estimated

2-4 all produce the long table used by the Coffee Day back-test (one figure per row with its source), so the calculation
engine (metrics, scores, alerts, sector_engine) is the same for every source.
"""

from __future__ import annotations

import io
import re

import pandas as pd
import requests

import config as C
import data_fetch as D
import standardise as S

KINDS = {"auto": "Automatically updated", "found": "Retrieved automatically: annual report", "filed": "Historical: company filings", "upload": "Uploaded by you", "none": "Unavailable"}
COLUMNS = ["company", "ticker", "fiscal_year", "period_end", "field", "value", "unit", "basis", "accounting_standard",
           "source_document", "page", "note"]
EXTRA_FIELDS = ["price_fy_end", "mcap_fy_end", "promoter_pct", "pledge_pct_of_promoter", "audit_opinion", "auditor_resigned"]
MUST = ["revenue", "net_income", "cfo", "total_assets"]      # scores.analysis_year needs these in one year
_SIGNED_OUT = {"capex", "dividends"}


def _sym(ticker: str) -> str:
    return ticker.rsplit(".", 1)[0]


def _record(ticker, kind, source, endpoint, status, payload, as_of, error=None) -> dict:
    return {"key": f"{ticker}__filing", "ticker": ticker, "source": source, "endpoint": endpoint, "status": status, "fetched_at": as_of,
            "fetched_at_iso": None, "stale_since": None, "error": error, "payload": payload, "empty": False, "kind": kind}


def has_frames(pulls: dict) -> bool:
    """True if the Yahoo pulls hold all three annual statements."""
    return all((pulls.get(k) or {}).get("payload") is not None for k in ("yf_income_annual", "yf_balance_annual", "yf_cashflow_annual"))


# ---------------------------------------------------------------------------
# Stored company filings
# ---------------------------------------------------------------------------
def stored_symbols() -> list[str]:
    return sorted(p.stem for p in C.FILINGS_DIR.glob("*.csv")) if C.FILINGS_DIR.exists() else []


def stored_filing(ticker: str) -> dict | None:
    p = C.FILINGS_DIR / f"{re.sub(r'[^A-Z0-9&-]', '', _sym(ticker))}.csv"
    if not p.exists():
        return None
    df = pd.read_csv(p, dtype=str).fillna("")
    df = df[df["value"].str.strip() != ""]
    if df.empty:
        return None
    return _record(ticker, "filed", "Company annual reports (stored, page-referenced)", f"company_filings/{p.name}", "stored", df,
                   "accounts to " + pd.to_datetime(df["period_end"]).max().strftime("%d %b %Y"))


# ---------------------------------------------------------------------------
# US SEC EDGAR (XBRL "company facts"). Free; up to 10 requests a second; we make one per company per day.
# ---------------------------------------------------------------------------
IFRS = {
    "revenue": ["Revenue", "RevenueFromContractsWithCustomers"], "cogs": ["CostOfSales"], "gross_profit": ["GrossProfit"],
    "sga": ["SellingGeneralAndAdministrativeExpense", ("SalesAndMarketingExpense", "AdministrativeExpense"),
            ("SalesAndMarketingExpense", "GeneralAndAdministrativeExpense")],
    "da": ["DepreciationAndAmortisationExpense", "AdjustmentsForDepreciationAndAmortisationExpense"],
    "operating_income": ["ProfitLossFromOperatingActivities"], "interest": ["FinanceCosts", "InterestExpense"],
    "pbt": ["ProfitLossBeforeTax"], "tax": ["IncomeTaxExpenseContinuingOperations"],
    "net_income": ["ProfitLossAttributableToOwnersOfParent", "ProfitLoss"],
    "total_assets": ["Assets"], "current_assets": ["CurrentAssets"], "receivables": ["CurrentTradeReceivables", "TradeAndOtherCurrentReceivables"],
    "inventory": ["Inventories"], "cash": ["CashAndCashEquivalents"], "st_investments": ["CurrentInvestments"],
    "net_ppe": ["PropertyPlantAndEquipment"], "securities": ["NoncurrentInvestmentsOtherThanInvestmentsAccountedForUsingEquityMethod"],
    "current_liab": ["CurrentLiabilities"], "payables": ["TradeAndOtherCurrentPayables"], "lt_debt": ["LongtermBorrowings"],
    "current_debt": ["CurrentBorrowingsAndCurrentPortionOfNoncurrentBorrowings", "ShorttermBorrowings"],
    "total_liab": ["Liabilities"], "total_equity_gross": ["Equity"], "equity": ["EquityAttributableToOwnersOfParent"],
    "capital_stock": ["IssuedCapital"], "retained": ["RetainedEarnings"],
    "shares": ["NumberOfSharesOutstanding", "NumberOfSharesIssuedAndFullyPaid", "NumberOfSharesIssued",
               "EntityCommonStockSharesOutstanding"],
    "cfo": ["CashFlowsFromUsedInOperatingActivities"], "cfi": ["CashFlowsFromUsedInInvestingActivities"],
    "cff": ["CashFlowsFromUsedInFinancingActivities"],
    "capex": ["PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
              "PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwillInvestmentPropertyAndOtherNoncurrentAssets"],
    "dividends": ["DividendsPaidClassifiedAsFinancingActivities", "DividendsPaid"],
    "debt_repaid": ["RepaymentsOfBorrowingsClassifiedAsFinancingActivities"],
    "lease_liabilities": ["LeaseLiabilities", ("CurrentLeaseLiabilities", "NoncurrentLeaseLiabilities")], "goodwill": ["Goodwill"],
    "employee_cost": ["EmployeeBenefitsExpense"],
}
US_GAAP = {
    "revenue": ["Revenues"], "pbt": ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                                     "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"],
    "tax": ["IncomeTaxExpenseBenefit"], "net_income": ["NetIncomeLoss", "ProfitLoss"], "interest": ["InterestExpense"],
    "total_assets": ["Assets"], "total_liab": ["Liabilities"], "equity": ["StockholdersEquity"],
    "total_equity_gross": ["StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"], "capital_stock": ["CommonStockValue"],
    "retained": ["RetainedEarningsAccumulatedDeficit"], "shares": ["CommonStockSharesOutstanding", "CommonStockSharesIssued", "EntityCommonStockSharesOutstanding"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities"], "cfi": ["NetCashProvidedByUsedInInvestingActivities"],
    "cff": ["NetCashProvidedByUsedInFinancingActivities"], "dividends": ["PaymentsOfDividends"],
}


def _annual(fact: dict, unit: str) -> dict:
    """{year-end: (value, accession, filed)} from Form 20-F. The latest filing wins, so a restated comparative replaces the first figure."""
    out = {}
    for x in fact.get("units", {}).get(unit, []):
        if not str(x.get("form", "")).startswith("20-F"):
            continue
        if x.get("start") and not 350 <= (pd.Timestamp(x["end"]) - pd.Timestamp(x["start"])).days <= 380:
            continue
        if x["end"] not in out or x["filed"] >= out[x["end"]][2]:
            out[x["end"]] = (float(x["val"]), x["accn"], x["filed"])
    return out


def _inr_rates() -> pd.Series:
    """Rupees per US dollar from the European Central Bank's euro reference rates (free reuse with attribution)."""
    r = requests.get(C.ECB_URL, timeout=60, headers={"Accept": "text/csv"})
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    p = df.pivot_table(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE")
    s = (p["INR"] / p["USD"]).dropna()
    s.index = pd.to_datetime(s.index)
    return s


def sec_facts_to_long(ticker: str, facts: dict, rates: pd.Series | None = None) -> pd.DataFrame:
    meta = C.SEC_FILERS[ticker]
    tax = "ifrs-full" if "ifrs-full" in facts["facts"] else "us-gaap"
    F, table = {**facts["facts"].get("dei", {}), **facts["facts"][tax]}, IFRS if tax == "ifrs-full" else US_GAAP
    assets = F["Assets"]["units"]
    cur = "INR" if "INR" in assets else "USD"
    ends = sorted(e for e in _annual(F["Assets"], cur) if e.endswith("-03-31"))[-C.SEC_YEARS:]
    rows = []
    for fld, cands in table.items():
        unit = "shares" if fld == "shares" else cur
        for end in ends:
            for cand in cands:
                parts = cand if isinstance(cand, tuple) else (cand,)
                got = [_annual(F.get(t, {}), unit).get(end) for t in parts]
                if any(g is None for g in got):
                    continue
                v, note = sum(g[0] for g in got), ""
                if fld != "shares":
                    if cur != "INR":
                        e = pd.Timestamp(end)
                        yr = rates[(rates.index > e - pd.DateOffset(years=1)) & (rates.index <= e)] if rates is not None else []
                        if len(yr) < 200:
                            break                    # no rate: leave missing, never mix currencies
                        stock = fld in BALANCE
                        rate = float(yr.iloc[-1]) if stock else float(yr.mean())
                        v, note = v * rate, f"{cur} x {rate:.4f} ({'closing' if stock else 'year average'}, ECB reference rates)"
                    v /= C.RUPEES_PER_CRORE
                    if fld in _SIGNED_OUT:
                        v = -abs(v)
                rows.append({"company": meta["name"], "ticker": ticker, "fiscal_year": S.fy_label(end), "period_end": end, "field": fld,
                             "value": repr(v), "unit": "count" if fld == "shares" else "Rs crore", "basis": "consolidated",
                             "accounting_standard": "IFRS" if tax == "ifrs-full" else "US GAAP",
                             "source_document": f"SEC Form 20-F {got[0][1]} (filed {got[0][2]})", "page": f"XBRL {' + '.join(parts)}", "note": note})
                break
    for end in ends:                 # a company with no borrowings tag at all: its debt is its lease liabilities
        fy = S.fy_label(end)
        mine = {r["field"]: r for r in rows if r["fiscal_year"] == fy}
        if not {"lt_debt", "current_debt", "total_debt"} & set(mine) and "lease_liabilities" in mine:
            rows.append({**mine["lease_liabilities"], "field": "total_debt", "note": "No borrowings reported: lease liabilities only. " + mine["lease_liabilities"]["note"]})
    return pd.DataFrame(rows, columns=COLUMNS)


BALANCE = {"total_assets", "current_assets", "receivables", "inventory", "cash", "st_investments", "net_ppe", "securities", "current_liab",
           "payables", "lt_debt", "current_debt", "total_liab", "total_equity_gross", "equity", "capital_stock", "retained", "lease_liabilities", "goodwill"}


def sec_filing(ticker: str, refresh: bool = False) -> dict | None:
    meta = C.SEC_FILERS.get(ticker)
    if not meta:
        return None
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{meta['cik']:010d}.json"

    def _get():
        r = requests.get(url, timeout=60, headers={"User-Agent": C.SEC_USER_AGENT})
        r.raise_for_status()
        facts = r.json()
        tax = facts["facts"].get("ifrs-full") or facts["facts"].get("us-gaap")
        rates = None if "INR" in tax["Assets"]["units"] else _inr_rates()
        df = sec_facts_to_long(ticker, facts, rates)
        if df.empty:
            raise D.EmptyData("no annual 20-F figures")
        return df
    rec = D._run(f"{ticker}__filing_v2", ticker, "US SEC EDGAR (Form 20-F XBRL)", url, _get, refresh, ttl_hours=C.SEC_TTL_HOURS)
    rec["kind"] = "auto"
    return rec


def filing_for(ticker: str, refresh: bool = False) -> dict:
    """Permitted statements for a company when Yahoo is off or failed: {"filing": record} or {}."""
    sec, own = sec_filing(ticker, refresh), stored_filing(ticker)
    if sec is None and own is None:          # already retrieved from the company's own website (auto_filings.py); never starts a search here
        import auto_filings as A
        rec = A.record(ticker, A.cached(ticker))
        return {"filing": rec} if rec else {}
    if sec is not None and sec["payload"] is None:
        return {"filing": own or sec}
    if sec is None or own is None:
        rec = own or sec
        return {"filing": rec} if rec is not None else {}
    last = lambda r: max(r["payload"]["fiscal_year"], key=lambda y: int(y[2:]))  # noqa: E731
    first, second = (own, sec) if int(last(own)[2:]) >= int(last(sec)[2:]) else (sec, own)
    return {"filing": merge(first, second)}


def merge(first: dict, second: dict) -> dict:
    """Fill the gaps in `first` from `second`, line by line. A year is used only if the two sources agree on revenue, profit and total
    assets within 1% (same company, period, basis and currency); otherwise nothing is mixed."""
    a, b = first["payload"], second["payload"]
    num = lambda d: {(r.fiscal_year, r.field): S._num(r.value) for r in d.itertuples()}  # noqa: E731
    na, nb = num(a), num(b)
    same = [y for y in set(a["fiscal_year"]) & set(b["fiscal_year"])
            if all((y, f) in na and (y, f) in nb and abs(na[(y, f)] - nb[(y, f)]) <= 0.01 * abs(na[(y, f)]) for f in ("revenue", "net_income", "total_assets"))]
    add = b[[r.fiscal_year in same and (r.fiscal_year, r.field) not in na for r in b.itertuples()]]
    if add.empty:
        return first
    return {**first, "payload": pd.concat([a, add.assign(source_document=second["source"] + ": " + add["source_document"])], ignore_index=True),
            "filled": f"{len(add)} gaps filled from {second['source']} ({', '.join(sorted(same))}); the two sources agree on revenue, profit and assets"}


def available(uploads=()) -> dict:
    """{ticker: kind} for every company that has statements without Yahoo."""
    out = {f"{s}.NS": "filed" for s in stored_symbols()}
    import auto_filings as A
    out = {**{f"{s}.NS": "found" for s in A.found()}, **{t: "auto" for t in C.SEC_FILERS}, **out}
    out.update({t: "upload" for t in uploads})
    return out


# ---------------------------------------------------------------------------
# Uploads: a small table, one row per line item and one column per financial year
# ---------------------------------------------------------------------------
TEMPLATE_FIELDS = [f for f in S.FIELDS if f != "tax_rate"]


def template() -> bytes:
    """Blank CSV: field, what it is, unit, then one column per year."""
    last = D.now_ist().year - (0 if D.now_ist().month >= 6 else 1)
    yrs = [f"FY{y % 100:02d}" for y in range(last - 3, last + 1)]
    rows = [{"field": f, "line item": S.LABEL[f], "unit": "number of shares" if f == "shares" else "Rs crore"} for f in TEMPLATE_FIELDS]
    rows += [{"field": "price_fy_end", "line item": "Share price at year-end (optional)", "unit": "Rs"},
             {"field": "promoter_pct", "line item": "Promoter holding at year-end (optional)", "unit": "%"},
             {"field": "pledge_pct_of_promoter", "line item": "Promoter shares pledged (optional)", "unit": "%"},
             {"field": "audit_opinion", "line item": "Audit opinion (optional)", "unit": "unmodified, qualified, adverse or disclaimer"},
             {"field": "auditor_resigned", "line item": "Auditor resigned in the year (optional)", "unit": "yes or no"},
             {"field": "source_document", "line item": "Where the figures come from", "unit": "e.g. Annual Report 2025-26, p. 210"}]
    return pd.DataFrame([{**r, **{y: "" for y in yrs}} for r in rows]).to_csv(index=False).encode("utf-8-sig")


def parse_upload(data: bytes, filename: str, ticker: str, name: str) -> tuple[pd.DataFrame | None, list[str], list[str]]:
    """(long table or None, errors, warnings). Nothing is filled in: a blank cell stays missing."""
    if len(data) > C.UPLOAD_MAX_MB * 1024 * 1024:
        return None, [f"The file is larger than {C.UPLOAD_MAX_MB} MB."], []
    try:
        if filename.lower().endswith((".xlsx", ".xlsm")):
            raw = pd.read_excel(io.BytesIO(data), dtype=str, nrows=2000)
        else:
            raw = pd.read_csv(io.BytesIO(data), dtype=str, encoding="utf-8-sig", nrows=2000)
    except Exception as e:  # noqa: BLE001
        return None, [f"The file could not be read ({type(e).__name__}). Use the template, saved as CSV or Excel."], []
    raw = raw.fillna("")
    raw.columns = [str(c).strip() for c in raw.columns]
    years = [c for c in raw.columns if re.fullmatch(r"FY\d{2}", c)]
    if "field" not in raw.columns or not years:
        return None, ["The file needs a 'field' column and year columns such as FY25 and FY26. Download the template."], []
    errs, warns, rows, seen = [], [], [], set()
    body = {str(r["field"]).strip(): r for _, r in raw.iterrows()}
    for f, r in body.items():
        if f in ("", "source_document"):
            continue
        if f not in S.FIELDS + EXTRA_FIELDS:
            warns.append(f"Row '{f[:40]}' is not a known field and was skipped.")
            continue
        for y in years:
            v = str(r[y]).strip()
            if not v:
                continue
            if f not in ("audit_opinion", "auditor_resigned"):
                x = S._num(v.replace("(", "-").replace(")", ""))
                if pd.isna(x):
                    errs.append(f"{f}, {y}: '{v[:20]}' is not a number.")
                    continue
                v = repr(x)
            doc = str(body["source_document"][y]).strip() if "source_document" in body else ""
            rows.append({"company": name, "ticker": ticker, "fiscal_year": y, "period_end": f"20{y[2:]}-03-31", "field": f, "value": v,
                         "unit": "", "basis": "as uploaded", "accounting_standard": "as uploaded",
                         "source_document": f"uploaded file {filename[:60]}" + (f", {doc[:80]}" if doc else ""), "page": "-", "note": ""})
            seen.add((f, y))
    if errs:
        return None, errs[:8], warns
    if not any(all((m, y) in seen for m in MUST) for y in years):
        return None, ["At least one year needs all of: revenue, net_income, cfo and total_assets."], warns
    df = pd.DataFrame(rows, columns=COLUMNS)
    num = {(r.field, r.fiscal_year): S._num(r.value) for r in df.itertuples()}
    for y in years:
        ta, tl, eq = (num.get((k, y)) for k in ("total_assets", "total_liab", "total_equity_gross"))
        if None not in (ta, tl, eq) and abs(ta - tl - eq) > max(1.0, 0.01 * abs(ta)):
            warns.append(f"{y}: total assets {ta:,.0f} do not equal liabilities plus equity {tl + eq:,.0f}. Check the figures.")
        sh = num.get(("shares", y))
        if sh is not None and sh < 100000:
            warns.append(f"{y}: shares should be a count (for example 64000000), not crore. Per-share figures will be wrong.")
    if len(years) < 2:
        warns.append("One year only: growth and most forensic scores need two or more years.")
    return df, [], warns


def upload_record(ticker: str, df: pd.DataFrame, filename: str) -> dict:
    return _record(ticker, "upload", "Uploaded by the visitor (this session only)", filename[:60], "uploaded", df, D.ts(D.now_ist()))


_SYM_COL = ("symbol", "tckrsymb", "ticker", "nse symbol", "security", "scrip")
_PX_COL = ("close", "clspric", "close_price", "closing price", "price", "last", "ltp", "lastpric")
_PV_COL = ("prevclose", "prvsclsgpric", "prev_close", "previous close")
_DT_COL = ("timestamp", "traddt", "date", "bizdt", "date1")


def parse_prices(data: bytes, filename: str, known: set, default_date) -> tuple[dict, list[str]]:
    """A file of prices the visitor may use: one row per company with a symbol and a price (an exchange end-of-day file also works).
    -> ({ticker: (price, date, previous close or None)}, problems)"""
    if len(data) > C.PRICE_FILE_MAX_MB * 1024 * 1024:
        return {}, [f"The file is larger than {C.PRICE_FILE_MAX_MB} MB."]
    try:
        raw = (pd.read_excel(io.BytesIO(data), dtype=str, nrows=20000) if filename.lower().endswith((".xlsx", ".xlsm"))
               else pd.read_csv(io.BytesIO(data), dtype=str, encoding="utf-8-sig", nrows=20000, skipinitialspace=True))
    except Exception as e:  # noqa: BLE001
        return {}, [f"The file could not be read ({type(e).__name__})."]
    low = {str(c).strip().lower(): c for c in raw.columns}
    col = lambda names: next((low[n] for n in names if n in low), None)  # noqa: E731
    cs, cp, cv, cd = col(_SYM_COL), col(_PX_COL), col(_PV_COL), col(_DT_COL)
    if cs is None or cp is None:
        return {}, ["The file needs a 'symbol' column and a 'price' (or 'close') column."]
    ser = next((low[n] for n in ("series", "sctysrs") if n in low), None)
    out, today = {}, pd.Timestamp(D.now_ist().date())
    for _, r in raw.iterrows():
        if ser is not None and str(r[ser]).strip().upper() not in ("EQ", "BE", "BZ"):
            continue
        t = _sym(str(r[cs]).strip().upper()) + ".NS"
        x = S._num(r[cp])
        if t not in known or pd.isna(x) or not 0 < x < 1e7:
            continue
        when = pd.to_datetime(r[cd], errors="coerce") if cd is not None else pd.NaT
        when = pd.Timestamp(default_date) if pd.isna(when) else pd.Timestamp(when).tz_localize(None)
        if when > today:
            return {}, [f"{t}: the price date {when:%d %b %Y} is in the future."]
        pv = S._num(r[cv]) if cv is not None else float("nan")
        out[t] = (float(x), when.date(), None if pd.isna(pv) or pv <= 0 else float(pv))
    return out, [] if out else ["No row matched an NSE symbol in the company list."]


def apply_price(sc, price: float, when, prev: float | None = None) -> None:
    """A price supplied by the visitor, used only if no price feed is available. Labelled with its date; never called live."""
    if sc.market.get("price_live") and not sc.market.get("price_manual"):
        return
    m = sc.market
    m.pop("valued_at", None)
    m["price_prev"] = prev
    m.update(price_manual=True, price_live=float(price), price_live_date=str(when), price_time=f"{pd.Timestamp(when):%d %b %Y}, entered by you",
             price_source=f"entered by the visitor, dated {when}", live_fetched_at=str(when), live_status="entered")
    y = next((y for y in sc.years if pd.notna(sc.v("shares", y))), None)
    if y:
        m["mcap_live"] = float(price) * sc.v("shares", y) / C.RUPEES_PER_CRORE
        m["mcap_source"] = f"derived: price entered by the visitor x shares ({y})"
