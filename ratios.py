"""
ratios.py - one table of the ratios an analyst expects, for any company, each with its formula, inputs and, when there is no
number, the reason why.

Course metrics come straight from the engine (metrics.py) and are never recomputed. The rest are standard ratios, marked
"beyond course". A missing input is never replaced by zero.

Status words (the only ones shown):
  ok | needs a share price | not applicable | not meaningful | not in the accounts | needs more years
"""

from __future__ import annotations

import math

import pandas as pd

import config as C

OK, PRICE, NA, NM, GAP, YEARS = "ok", "needs a share price", "not applicable", "not meaningful", "not in the accounts", "needs more years"
PRICE_IDS = {"pe", "pb", "ev_ebitda", "pocf", "peg", "cv_pe", "mcap", "ev", "div_yield"}
COURSE = {     # ratio id -> engine metric id
    "pe": "pe", "pb": "pb", "ev_ebitda": "ev_ebitda", "pocf": "pocf", "peg": "peg", "cv_pe": "cv_pe", "eps": "eps", "roic": "roic", "roiic": "roiic",
    "rev_growth": "rev_growth", "cce": "cce", "cfo_pat_3y": "cfo_pat_3y", "dso": "dso", "dio": "dio", "dpo": "dpo", "ccc": "ccc", "sloan": "sloan",
    "bs_accrual": "bs_accrual", "cf_accrual": "cf_accrual"}
FIN_NA = {"ev", "ev_ebitda", "pocf", "peg", "cv_pe", "roce", "roic", "roiic", "ebitda_margin", "gross_margin", "fcf", "fcf_margin", "cce", "cfo_pat", "cfo_pat_3y",
          "de", "nd_ebitda", "icov", "current", "quick", "dso", "dio", "dpo", "ccc", "wc_sales", "sloan", "bs_accrual", "cf_accrual"}
NEEDS_YEARS = {"rev_growth", "pat_growth", "roiic", "cfo_pat_3y", "sloan", "bs_accrual", "cf_accrual", "peg"}

ORDER = [
    ("Valuation", [("mcap", "Market capitalisation", "Rs cr"), ("ev", "Enterprise value", "Rs cr"), ("pe", "P/E", "x"), ("cv_pe", "Cash-Verified P/E", "x"), ("pb", "P/B", "x"),
                   ("ev_ebitda", "EV/EBITDA", "x"), ("pocf", "P/OCF", "x"), ("peg", "PEG", "x"), ("div_yield", "Dividend yield", "%"), ("eps", "EPS", "Rs")]),
    ("Profitability", [("ebitda_margin", "EBITDA margin", "%"), ("pat_margin", "PAT margin", "%"), ("gross_margin", "Gross margin", "%"), ("roe", "ROE", "%"), ("roa", "ROA", "%"),
                       ("roce", "ROCE", "%"), ("roic", "ROIC", "%"), ("roiic", "ROIIC", "%")]),
    ("Growth", [("rev_growth", "Revenue growth", "%"), ("pat_growth", "PAT growth", "%")]),
    ("Cash", [("fcf", "Free cash flow", "Rs cr"), ("fcf_margin", "Free cash flow margin", "%"), ("cce", "CFO / EBITDA", "%"), ("cfo_pat", "CFO / PAT, this year", "x"),
              ("cfo_pat_3y", "CFO / PAT, three years", "x")]),
    ("Leverage and liquidity", [("de", "Debt / equity", "x"), ("nd_ebitda", "Net debt / EBITDA", "x"), ("icov", "Interest cover", "x"), ("current", "Current ratio", "x"),
                                ("quick", "Quick ratio", "x")]),
    ("Working capital", [("dso", "Debtor days", "days"), ("dio", "Inventory days", "days"), ("dpo", "Creditor days", "days"), ("ccc", "Cash conversion cycle", "days"),
                         ("wc_sales", "Working capital / sales", "%")]),
    ("Earnings quality", [("sloan", "Sloan ratio", "%"), ("bs_accrual", "Balance-sheet accrual ratio", "%"), ("cf_accrual", "Cash-flow accrual ratio", "%")]),
]
IDS = [m[0] for _, ms in ORDER for m in ms]


class _Miss(Exception):
    pass


def _simple(sc, fy: str) -> dict:
    """{id: (formula, function)}; the function raises _Miss(line item) when an input is absent."""
    p = sc.prior(fy)

    def v(f, y=fy):
        if y is None:
            raise _Miss("the year before")
        x = sc.v(f, y)
        if x is None or math.isnan(x):
            import standardise as S
            raise _Miss(S.LABEL.get(f, f).lower())
        return x

    def avg(f):
        return (v(f) + v(f, p)) / 2 if p else v(f)

    def mcap():
        x = sc.market.get("mcap_live")
        if not x:
            raise _Miss("share price")
        return x

    def soft(f):
        x = sc.v(f, fy)
        return 0.0 if x is None or math.isnan(x) else x

    cash = lambda: v("cash_sti")  # noqa: E731
    return {
        "mcap": ("price x shares", mcap),
        "ev": ("market cap + total debt - cash and current investments + minority interest",
               lambda: mcap() + v("total_debt") - cash() + max(0.0, soft("total_equity_gross") - soft("equity"))),
        "div_yield": ("dividends paid in the year / market cap", lambda: abs(v("dividends")) / mcap()),
        "ebitda_margin": ("EBITDA / revenue", lambda: v("ebitda") / v("revenue")),
        "pat_margin": ("PAT / revenue", lambda: v("net_income") / v("revenue")),
        "gross_margin": ("(revenue - cost of materials) / revenue", lambda: (v("revenue") - v("cogs")) / v("revenue")),
        "roe": ("PAT / average equity", lambda: None if avg("equity") <= 0 else v("net_income") / avg("equity")),
        "roa": ("PAT / average total assets", lambda: v("net_income") / avg("total_assets")),
        "roce": ("EBIT / (total assets - current liabilities)", lambda: v("ebit") / (v("total_assets") - v("current_liab"))),
        "pat_growth": ("PAT / last year's PAT - 1", lambda: None if v("net_income", p) <= 0 else v("net_income") / v("net_income", p) - 1),
        "fcf": ("cash from operations - capex", lambda: v("cfo") - abs(v("capex"))),
        "fcf_margin": ("free cash flow / revenue", lambda: (v("cfo") - abs(v("capex"))) / v("revenue")),
        "cfo_pat": ("cash from operations / PAT", lambda: None if v("net_income") <= 0 else v("cfo") / v("net_income")),
        "de": ("total debt / equity", lambda: None if v("equity") <= 0 else v("total_debt") / v("equity")),
        "nd_ebitda": ("(total debt - cash and current investments) / EBITDA", lambda: None if v("ebitda") <= 0 else (v("total_debt") - cash()) / v("ebitda")),
        "icov": ("EBIT / finance costs", lambda: None if abs(v("interest")) < 0.005 else v("ebit") / abs(v("interest"))),
        "current": ("current assets / current liabilities", lambda: v("current_assets") / v("current_liab")),
        "quick": ("(current assets - inventories) / current liabilities", lambda: (v("current_assets") - v("inventory")) / v("current_liab")),
        "wc_sales": ("(receivables + inventories - payables) / revenue", lambda: (v("receivables") + v("inventory") - v("payables")) / v("revenue")),
    }


def show(v, unit: str) -> str:
    if v is None:
        return "–"
    return {"%": f"{v * 100:,.1f}%", "x": f"{v:,.2f}x", "days": f"{v:,.0f} days", "Rs cr": f"₹{v:,.0f} cr", "Rs": f"₹{v:,.2f}"}.get(unit, f"{v:,.2f}")


NO_COGS = {"gross_margin", "dio", "dpo", "ccc"}


def _one(mid, unit, sc, an, fy, simple):
    v, st, why, formula, basis = _raw(mid, unit, sc, an, fy, simple)
    if v is None and st == GAP and mid in NO_COGS and all(math.isnan(sc.v("cogs", y)) for y in sc.years):
        return None, NA, "No cost-of-materials line: a service or network business", formula, basis
    if v is None and st == GAP and mid == "quick" and math.isnan(sc.v("inventory", fy)):
        return None, NA, "No inventories line: same as the current ratio", formula, basis
    return v, st, why, formula, basis


def _raw(mid, unit, sc, an, fy, simple):
    """(value, status, why, formula, basis)"""
    fin = sc.scope.get("family") in ("financial",)
    latest = fy == an["fy"]
    if fin and mid in FIN_NA:
        return None, NA, "Lenders and insurers: debt is raw material, so this ratio does not carry its usual meaning", "", ""
    if mid in COURSE:
        r = (an["latest"] if latest else an["years"].get(fy, {})).get(COURSE[mid])
        if mid in PRICE_IDS and not latest:
            return None, PRICE, "Shown for the latest year only", r.formula if r else "", ""
        if r is None:
            return None, GAP, "", "", ""
        basis = r.deck if "S" in (r.deck or "") else "beyond course"
        if r.value is not None:
            return r.value, OK, "", r.formula, basis
        if r.status == "N/A":
            return None, NA, r.note, r.formula, basis
        if mid in PRICE_IDS and not sc.market.get("mcap_live"):
            return None, PRICE, "Add a share price under Data sources", r.formula, basis
        if r.status == "n.m.":
            return None, NM, "Zero or negative denominator (for example a loss or negative cash flow)", r.formula, basis
        if mid in NEEDS_YEARS and len(sc.years) < (3 if mid in ("cfo_pat_3y", "roiic", "peg") else 2):
            return None, YEARS, f"{len(sc.years)} year(s) of accounts loaded", r.formula, basis
        return None, GAP, _tidy(r.note), r.formula, basis
    formula, fn = simple[mid]
    if mid in PRICE_IDS and not latest:
        return None, PRICE, "Shown for the latest year only", formula, "beyond course"
    try:
        x = fn()
        return (x, OK, "", formula, "beyond course") if x is not None and math.isfinite(x) else (None, NM, "Zero or negative denominator", formula, "beyond course")
    except _Miss as e:
        what = str(e)
        st = PRICE if what == "share price" else YEARS if what == "the year before" else GAP
        return None, st, f"Needs {what}", formula, "beyond course"
    except ZeroDivisionError:
        return None, NM, "Zero denominator", formula, "beyond course"


def _tidy(note: str) -> str:
    return (note or "").replace("DATA NEEDED: ", "Needs ").split(";")[0][:110]


def table(sc, an: dict, fy: str) -> pd.DataFrame:
    """One row per ratio for year fy, with the year before."""
    simple, p = _simple(sc, fy), sc.prior(fy)
    before = _simple(sc, p) if p else None
    rows = []
    for group, ms in ORDER:
        for mid, name, unit in ms:
            v, st, why, formula, basis = _one(mid, unit, sc, an, fy, simple)
            pv = _one(mid, unit, sc, an, p, before)[0] if p and p in an["years"] and mid not in PRICE_IDS else None
            rows.append({"id": mid, "group": group, "name": name, "unit": unit, "value": v, "prior": pv, "status": st, "why": why, "formula": formula, "basis": basis,
                         "show": show(v, unit), "show_prior": show(pv, unit)})
    return pd.DataFrame(rows)


def counts(t: pd.DataFrame) -> dict:
    return {"computed": int((t["status"] == OK).sum()), "total": len(t), "price": int((t["status"] == PRICE).sum()), "na": int((t["status"] == NA).sum())}


_ = C
