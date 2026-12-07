"""
metrics.py - course formulas used in the Design Spec (Section 2), nothing else.

Two layers
  1. Pure functions on numbers (sloan_ratio, cce, ...). These are what the deck worked
     examples are tested against (test_run.py --deck-check).
  2. Company wrappers (m_sloan(sc, fy), ...). They pull inputs from a StdCompany and return
     a Result that carries the workings: formula, deck, every input with its source, the
     value, and an Excel template so export.py can rebuild the number in a live cell.

Units: Rs crore unless stated; ratios as decimals (0.12 = 12%); days as days.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

import config as C


# ---------------------------------------------------------------------------
# Result object (shared with scores.py and alerts.py)
# ---------------------------------------------------------------------------
@dataclass
class Result:
    id: str
    name: str
    ticker: str
    fy: str
    value: float | None
    unit: str
    formula: str
    deck: str
    inputs: dict = field(default_factory=dict)      # name -> {"value": x, "source": str}
    excel: str | None = None                         # template with {input_name} placeholders
    status: str = "ok"                               # ok | missing | n.m.
    note: str = ""
    extra: dict = field(default_factory=dict)        # sub-results (e.g. Beneish components)

    def fmt(self) -> str:
        if self.value is None or (isinstance(self.value, float) and not math.isfinite(self.value)):
            return self.status
        if self.unit == "%":
            return f"{100 * self.value:.1f}%"
        if self.unit == "x":
            return f"{self.value:.2f}x"
        if self.unit == "days":
            return f"{self.value:.0f} days"
        if self.unit == "pp":
            return f"{self.value:+.1f} pp"
        if self.unit == "Rs cr":
            return f"Rs {self.value:,.1f} cr"
        return f"{self.value:.3f}" if isinstance(self.value, float) else str(self.value)


def _nan(x) -> bool:
    return x is None or (isinstance(x, float) and not math.isfinite(x))


def _inp(sc, fld, fy, alias=None, absval=False):
    """(alias, value, source) for one standardised field."""
    if fy is None:
        return alias or fld, np.nan, "year not in data"
    v = sc.v(fld, fy)
    if absval and not _nan(v):
        v = abs(v)
    return alias or f"{fld}_{fy}", v, sc.src(fld, fy)


def _make(id_, name, sc, fy, unit, formula, deck, inps, fn, excel=None, note=""):
    """Build a Result. inps = list of (alias, value, source). fn(**values) -> value."""
    inputs = {a: {"value": v, "source": s} for a, v, s in inps}
    missing = [a for a, v, _ in inps if _nan(v)]
    r = Result(id_, name, sc.ticker, fy, None, unit, formula, deck, inputs, excel, note=note)
    if missing:
        r.status, r.note = "missing", (note + " " if note else "") + "DATA NEEDED: " + ", ".join(missing)
        return r
    try:
        val = fn(**{a: v for a, v, _ in inps})
    except ZeroDivisionError:
        val = None
    if _nan(val):
        r.status = "n.m."
        r.note = (note + " " if note else "") + "not meaningful (zero/negative denominator)"
    else:
        r.value = float(val)
    return r


def _div(a, b):
    if b == 0 or _nan(b):
        raise ZeroDivisionError
    return a / b


# ===========================================================================
# 1. Pure formulas (deck-check targets)
# ===========================================================================
def sloan_ratio(ni, cfo, ta, ta_prev):
    """Sloan ratio (S7-8): (Net income - CFO) / average total assets."""
    return _div(ni - cfo, (ta + ta_prev) / 2)


def noa(ta, cash_sti, tl, debt):
    """Net operating assets (S7-8 slide): (Total assets - cash & ST inv.) - (Total liabilities - total debt)."""
    return (ta - cash_sti) - (tl - debt)


def bs_accrual(noa_t, noa_p):
    """Balance-sheet accrual ratio (S7-8): (NOA_t - NOA_t-1) / ((NOA_t + NOA_t-1)/2)."""
    return _div(noa_t - noa_p, (noa_t + noa_p) / 2)


def cf_accrual(ni, cfo, cfi, noa_t, noa_p):
    """Cash-flow accrual ratio (S7-8): [NI - (CFO + CFI)] / ((NOA_t + NOA_t-1)/2).
    cfi must already carry the sign convention chosen in config.CF_ACCRUAL_CFI_SIGN."""
    return _div(ni - (cfo + cfi), (noa_t + noa_p) / 2)


def cce(cfo, ebitda):
    """Cash Conversion Efficiency (S3-4): CFO / EBITDA. Not meaningful if EBITDA <= 0."""
    if ebitda <= 0:
        raise ZeroDivisionError
    return cfo / ebitda


def ocf_ratio(cfo, cl):
    """Operating cash flow ratio (S3-4, S5-6): CFO / current liabilities. (Deck-check only.)"""
    return _div(cfo, cl)


def wc_days(ca, cl, sales):
    """Working-capital days (S3-4, S5-6): (CA - CL) / sales x 365. (Deck-check only.)"""
    return _div(ca - cl, sales) * 365


def dir_days(cash, securities, receivables, annual_cash_opex):
    """Defensive Interval Ratio (S3-4, S5-6): (cash + marketable securities + receivables) / (cash opex / 365).
    (Deck-check only.)"""
    return _div(cash + securities + receivables, annual_cash_opex / 365)


def days(balance, flow):
    """Days measure (S1-2 velocity): balance / annual flow x 365."""
    return _div(balance, flow) * 365


def ohlson_prob(t):
    """Ohlson probability (S9-10): P = e^T / (1 + e^T)."""
    return math.exp(t) / (1 + math.exp(t))


def sgr(roe, retention):
    """Sustainable growth rate (S11-12): ROE x retention ratio."""
    return roe * retention


def life_cycle_stage(cfo, cfi, cff):
    """Cash-flow life cycle (S3-4 slide, Dickinson 2011): signs of CFO, CFI, CFF."""
    s = tuple("+" if x >= 0 else "-" for x in (cfo, cfi, cff))
    return {("-", "-", "+"): "Introduction", ("+", "-", "+"): "Growth", ("+", "-", "-"): "Mature",
            ("-", "+", "+"): "Decline", ("-", "+", "-"): "Decline"}.get(s, "Shake-out")


# ===========================================================================
# 2. Company wrappers
# ===========================================================================
def m_sloan(sc, fy):
    """Sloan ratio (S7-8). Formula: (NI - CFO) / ((TA_t + TA_t-1)/2).
    Zones (course): 0-5% low, 5-10% moderate, 10-20% high, >20% very high."""
    p = sc.prior(fy)
    return _make("sloan", "Sloan ratio", sc, fy, "%", "(NI - CFO) / avg total assets", "S7-8 Sloan ratio",
                 [_inp(sc, "net_income", fy, "ni"), _inp(sc, "cfo", fy, "cfo"),
                  _inp(sc, "total_assets", fy, "ta"), _inp(sc, "total_assets", p, "ta_prev")],
                 sloan_ratio, "=({ni}-{cfo})/(({ta}+{ta_prev})/2)")


def _noa_inputs(sc, fy, sfx):
    return [_inp(sc, "total_assets", fy, f"ta{sfx}"), _inp(sc, "cash_sti", fy, f"cash_sti{sfx}"),
            _inp(sc, "total_liab", fy, f"tl{sfx}"), _inp(sc, "total_debt", fy, f"debt{sfx}")]


_NOA_X = "(({ta}-{cash_sti})-({tl}-{debt}))"
_NOA_XP = "(({ta_p}-{cash_sti_p})-({tl_p}-{debt_p}))"


def m_noa(sc, fy):
    """Net operating assets (S7-8): (TA - cash & ST investments) - (TL - total debt)."""
    return _make("noa", "Net operating assets", sc, fy, "Rs cr", "(TA - cash&STI) - (TL - debt)", "S7-8 NOA",
                 _noa_inputs(sc, fy, ""), lambda ta, cash_sti, tl, debt: noa(ta, cash_sti, tl, debt), "=" + _NOA_X)


def m_bs_accrual(sc, fy):
    """Balance-sheet accrual ratio (S7-8): (NOA_t - NOA_t-1) / average NOA. "Where did the profits go?" """
    p = sc.prior(fy)
    return _make("bs_accrual", "Balance-sheet accrual ratio", sc, fy, "%", "(NOA_t - NOA_t-1) / avg NOA",
                 "S7-8 balance-sheet accrual ratio", _noa_inputs(sc, fy, "") + _noa_inputs(sc, p, "_p"),
                 lambda ta, cash_sti, tl, debt, ta_p, cash_sti_p, tl_p, debt_p:
                 bs_accrual(noa(ta, cash_sti, tl, debt), noa(ta_p, cash_sti_p, tl_p, debt_p)),
                 f"=({_NOA_X}-{_NOA_XP})/(({_NOA_X}+{_NOA_XP})/2)")


def m_cf_accrual(sc, fy):
    """Cash-flow accrual ratio (S7-8): [NI - (CFO + CFI)] / average NOA. "Why didn't profits become cash?"
    CFI sign follows config.CF_ACCRUAL_CFI_SIGN (see README: the deck's example adds the outflow)."""
    p = sc.prior(fy)
    flip = C.CF_ACCRUAL_CFI_SIGN == "deck_example"
    a, cfi, s = _inp(sc, "cfi", fy, "cfi")
    if flip and not _nan(cfi):
        cfi, s = -cfi, s + " (sign flipped: deck_example convention)"
    return _make("cf_accrual", "Cash-flow accrual ratio", sc, fy, "%", "[NI - (CFO + CFI)] / avg NOA",
                 "S7-8 cash-flow accrual ratio",
                 [_inp(sc, "net_income", fy, "ni"), _inp(sc, "cfo", fy, "cfo"), (a, cfi, s)]
                 + _noa_inputs(sc, fy, "") + _noa_inputs(sc, p, "_p"),
                 lambda ni, cfo, cfi, ta, cash_sti, tl, debt, ta_p, cash_sti_p, tl_p, debt_p:
                 cf_accrual(ni, cfo, cfi, noa(ta, cash_sti, tl, debt), noa(ta_p, cash_sti_p, tl_p, debt_p)),
                 f"=({{ni}}-({{cfo}}+{{cfi}}))/(({_NOA_X}+{_NOA_XP})/2)",
                 note=f"CFI convention: {C.CF_ACCRUAL_CFI_SIGN}")


def m_cce(sc, fy):
    """Cash Conversion Efficiency (S3-4): CFO / EBITDA.
    Bands (course): >100% outstanding, 80-100 strong, 60-80 acceptable, 40-60 weak, <40 major concern."""
    return _make("cce", "Cash Conversion Efficiency", sc, fy, "%", "CFO / EBITDA", "S3-4 CCE",
                 [_inp(sc, "cfo", fy, "cfo"), _inp(sc, "ebitda", fy, "ebitda")], cce, "={cfo}/{ebitda}")


def m_cfo_pat_3y(sc, fy):
    """CFO / PAT over three years (S11-12 logic: P/OCF > P/E means CFO < PAT).
    Formula: (CFO_t + CFO_t-1 + CFO_t-2) / (NI_t + NI_t-1 + NI_t-2). Needs at least 2 years."""
    yrs = [y for y in (fy, sc.prior(fy, 1), sc.prior(fy, 2)) if y]
    inps = []
    for i, y in enumerate(yrs):
        inps += [_inp(sc, "cfo", y, f"cfo_{i}"), _inp(sc, "net_income", y, f"ni_{i}")]
    n = len(yrs)
    note = "" if n == 3 else f"only {n} year(s) available"

    def f(**k):
        s_cfo = sum(k[f"cfo_{i}"] for i in range(n))
        s_ni = sum(k[f"ni_{i}"] for i in range(n))
        if s_ni <= 0:
            raise ZeroDivisionError
        return s_cfo / s_ni
    ex = "=(" + "+".join(f"{{cfo_{i}}}" for i in range(n)) + ")/(" + "+".join(f"{{ni_{i}}}" for i in range(n)) + ")"
    if n < 2:
        return Result("cfo_pat_3y", "CFO / PAT (3-yr)", sc.ticker, fy, None, "x", "sum CFO / sum PAT",
                      "S11-12 P/OCF vs P/E", status="missing", note="DATA NEEDED: at least 2 years")
    return _make("cfo_pat_3y", "CFO / PAT (3-yr sums)", sc, fy, "x", "sum CFO(3y) / sum PAT(3y)",
                 "S11-12 P/OCF vs P/E (CFO < PAT = red flag)", inps, f, ex, note)


def m_days(sc, fy, kind):
    """DSO = receivables / revenue x 365; DIO = inventory / COGS x 365; DPO = payables / COGS x 365 (S1-2)."""
    bal, flow, name = {"dso": ("receivables", "revenue", "Debtor days (DSO)"),
                       "dio": ("inventory", "cogs", "Inventory days (DIO)"),
                       "dpo": ("payables", "cogs", "Creditor days (DPO)")}[kind]
    return _make(kind, name, sc, fy, "days", f"{bal} / {flow} x 365", "S1-2 debtors/stock/creditors velocity",
                 [_inp(sc, bal, fy, "bal"), _inp(sc, flow, fy, "flow", absval=True)],
                 lambda bal, flow: days(bal, flow), "={bal}/{flow}*365")


def m_ccc(sc, fy):
    """Cash conversion cycle (S1-2): DIO + DSO - DPO."""
    return _make("ccc", "Cash conversion cycle", sc, fy, "days", "DIO + DSO - DPO", "S1-2 CCC",
                 [_inp(sc, "inventory", fy, "inv"), _inp(sc, "receivables", fy, "rec"),
                  _inp(sc, "payables", fy, "pay"), _inp(sc, "revenue", fy, "rev"), _inp(sc, "cogs", fy, "cogs", absval=True)],
                 lambda inv, rec, pay, rev, cogs: days(inv, cogs) + days(rec, rev) - days(pay, cogs),
                 "={inv}/{cogs}*365+{rec}/{rev}*365-{pay}/{cogs}*365")


def _nopat_ic(sc, y, sfx):
    return [_inp(sc, "ebit", y, f"ebit{sfx}"), _inp(sc, "tax_rate", y, f"tax{sfx}"),
            _inp(sc, "equity", y, f"eq{sfx}"), _inp(sc, "total_debt", y, f"debt{sfx}"),
            _inp(sc, "cash_sti", y, f"cash{sfx}")]


def nopat(ebit, tax):
    return ebit * (1 - tax)


def invested_capital(eq, debt, cash):
    """Invested capital (S7-8): equity + debt - excess cash. Excess share in config (OURS: all cash)."""
    return eq + debt - C.EXCESS_CASH_SHARE * cash


def m_roic(sc, fy):
    """ROIC (S7-8): NOPAT / average invested capital; NOPAT = EBIT x (1 - tax rate);
    invested capital = equity + debt - excess cash."""
    p = sc.prior(fy)
    inps = _nopat_ic(sc, fy, "") + [_inp(sc, f, p, f"{a}_p") for f, a in
                                     (("equity", "eq"), ("total_debt", "debt"), ("cash_sti", "cash"))]
    return _make("roic", "ROIC", sc, fy, "%", "EBIT(1-t) / avg(equity + debt - cash)", "S7-8 ROIC", inps,
                 lambda ebit, tax, eq, debt, cash, eq_p, debt_p, cash_p:
                 _div(nopat(ebit, tax), (invested_capital(eq, debt, cash) + invested_capital(eq_p, debt_p, cash_p)) / 2),
                 f"={{ebit}}*(1-{{tax}})/((({{eq}}+{{debt}}-{C.EXCESS_CASH_SHARE}*{{cash}})"
                 f"+({{eq_p}}+{{debt_p}}-{C.EXCESS_CASH_SHARE}*{{cash_p}}))/2)")


def m_roiic(sc, fy):
    """ROIIC (S7-8, return on NEW invested capital):
    (NOPAT_t - NOPAT_t-2) / (IC_t-1 - IC_t-3)   [window is OURS; fits 4 years of data].
    Falls back to (NOPAT_t - NOPAT_t-1) / (IC_t-1 - IC_t-2) when only 3 years exist (labelled)."""
    y1, y2, y3 = sc.prior(fy, 1), sc.prior(fy, 2), sc.prior(fy, 3)
    if y3:
        a, b, c, note = y2, y1, y3, ""
        inps = (_nopat_ic(sc, fy, "_t")[:2] + _nopat_ic(sc, a, "_a")[:2]
                + _nopat_ic(sc, b, "_b")[2:] + _nopat_ic(sc, c, "_c")[2:])
    elif y2:
        a, b, c, note = y1, y1, y2, "one-year ROIIC (only 3 years of data)"
        inps = (_nopat_ic(sc, fy, "_t")[:2] + _nopat_ic(sc, a, "_a")[:2]
                + _nopat_ic(sc, b, "_b")[2:] + _nopat_ic(sc, c, "_c")[2:])
    else:
        return Result("roiic", "ROIIC", sc.ticker, fy, None, "%", "dNOPAT / dIC", "S7-8 ROIIC",
                      status="missing", note="DATA NEEDED: at least 3 years")

    def f(ebit_t, tax_t, ebit_a, tax_a, eq_b, debt_b, cash_b, eq_c, debt_c, cash_c):
        d_ic = invested_capital(eq_b, debt_b, cash_b) - invested_capital(eq_c, debt_c, cash_c)
        if d_ic <= 0:
            raise ZeroDivisionError
        return (nopat(ebit_t, tax_t) - nopat(ebit_a, tax_a)) / d_ic
    k = C.EXCESS_CASH_SHARE
    ex = (f"=({{ebit_t}}*(1-{{tax_t}})-{{ebit_a}}*(1-{{tax_a}}))/(({{eq_b}}+{{debt_b}}-{k}*{{cash_b}})"
          f"-({{eq_c}}+{{debt_c}}-{k}*{{cash_c}}))")
    return _make("roiic", "ROIIC", sc, fy, "%", "(NOPAT_t - NOPAT_t-2) / (IC_t-1 - IC_t-3)", "S7-8 ROIIC",
                 inps, f, ex, note)


def m_cost_of_debt(sc, fy):
    """Pre-tax cost of debt = finance costs / average total debt. Used as the hurdle in the deck's
    ROIIC example (S7-8: ROIIC 5% vs debt cost 9% = warning). Not meaningful if the firm has no debt."""
    p = sc.prior(fy)
    r = _make("cost_of_debt", "Pre-tax cost of debt", sc, fy, "%", "finance costs / avg total debt",
                 "S7-8 ROIIC example (debt cost hurdle)",
                 [_inp(sc, "interest", fy, "fin", absval=True), _inp(sc, "total_debt", fy, "debt"),
                  _inp(sc, "total_debt", p, "debt_p")],
                 lambda fin, debt, debt_p: _div(fin, (debt + debt_p) / 2) if (debt + debt_p) > 0 else None,
                 "={fin}/(({debt}+{debt_p})/2)")
    if r.value is not None and r.value > C.COST_OF_DEBT_MAX:
        r.note = f"not meaningful: finance costs / average debt = {100 * r.value:.0f}%, so year-end debt is too small to explain the charge"
        r.value, r.status = None, "n.m."
    return r


def m_sgr(sc, fy):
    """SGR (S11-12): ROE x retention; ROE = NI / average equity; retention = (NI - dividends) / NI.
    Dividends: cash-flow line; if absent and info['dividendRate'] is 0, taken as 0 (labelled);
    otherwise DATA NEEDED."""
    p = sc.prior(fy)
    a, div, s = _inp(sc, "dividends", fy, "div", absval=True)
    if _nan(div):
        rate = (sc.raw.get("info") or {}).get("dividendRate")
        if rate == 0:
            div, s = 0.0, "taken as 0: no dividend line and info['dividendRate'] = 0"
    return _make("sgr", "Sustainable growth rate", sc, fy, "%", "ROE x (NI - Div)/NI", "S11-12 SGR",
                 [_inp(sc, "net_income", fy, "ni"), (a, div, s), _inp(sc, "equity", fy, "eq"),
                  _inp(sc, "equity", p, "eq_p")],
                 lambda ni, div, eq, eq_p: sgr(_div(ni, (eq + eq_p) / 2), _div(ni - div, ni)) if ni > 0 else None,
                 "=({ni}/(({eq}+{eq_p})/2))*(({ni}-{div})/{ni})")


def m_revenue_growth(sc, fy):
    """Revenue growth: revenue_t / revenue_t-1 - 1."""
    return _make("rev_growth", "Revenue growth", sc, fy, "%", "rev_t / rev_t-1 - 1", "S11-12 (growth vs SGR)",
                 [_inp(sc, "revenue", fy, "rev"), _inp(sc, "revenue", sc.prior(fy), "rev_p")],
                 lambda rev, rev_p: _div(rev, rev_p) - 1, "={rev}/{rev_p}-1")


def m_sgr_gap(sc, fy, sgr_r: Result, g_r: Result):
    """SGR gap (S11-12): revenue growth - SGR, in percentage points. Positive = needs outside funding."""
    r = Result("sgr_gap", "Growth above SGR", sc.ticker, fy, None, "pp", "(revenue growth - SGR) x 100",
               "S11-12 SGR", {"rev_growth": {"value": g_r.value, "source": "metric rev_growth"},
                              "sgr": {"value": sgr_r.value, "source": "metric sgr"}},
               "=({rev_growth}-{sgr})*100")
    if g_r.value is None or sgr_r.value is None:
        r.status, r.note = "missing", "needs revenue growth and SGR"
    else:
        r.value = (g_r.value - sgr_r.value) * 100
    return r


def m_eps(sc, fy):
    """EPS = PAT (Rs cr x 1e7) / shares outstanding."""
    return _make("eps", "EPS (Rs/share)", sc, fy, "Rs", "PAT x 1e7 / shares", "S11-12 P/E inputs",
                 [_inp(sc, "net_income", fy, "ni"), _inp(sc, "shares", fy, "shares")],
                 lambda ni, shares: _div(ni * C.RUPEES_PER_CRORE, shares), "={ni}*10000000/{shares}")


def m_eps_cagr(sc, fy):
    """EPS growth for PEG: 3-year CAGR = (EPS_t / EPS_t-3)^(1/3) - 1 (historical; consensus not used).
    Falls back to 2 years if t-3 is missing. Not meaningful if either EPS <= 0."""
    k = 3 if sc.prior(fy, 3) else 2 if sc.prior(fy, 2) else 1
    y0 = sc.prior(fy, k)
    inps = [_inp(sc, "net_income", fy, "ni"), _inp(sc, "shares", fy, "sh"),
            _inp(sc, "net_income", y0, "ni_0"), _inp(sc, "shares", y0, "sh_0")]

    def f(ni, sh, ni_0, sh_0):
        e1, e0 = ni / sh, ni_0 / sh_0
        if e1 <= 0 or e0 <= 0:
            return None
        return (e1 / e0) ** (1 / k) - 1
    return _make("eps_cagr", f"EPS CAGR ({k}y)", sc, fy, "%", f"(EPS_t / EPS_t-{k})^(1/{k}) - 1",
                 "S11-12 PEG growth input", inps, f, f"=(({{ni}}/{{sh}})/({{ni_0}}/{{sh_0}}))^(1/{k})-1",
                 "" if k == 3 else f"only {k}-year window available")


def m_valuation(sc, fy, live=True):
    """P/E = market cap / PAT; P/OCF = market cap / CFO (S11-12, S15-16). Red flag when P/OCF > P/E.
    live=True uses live market cap with the latest FY statements; False uses the FY-end market cap."""
    if live:
        mc, src = sc.market.get("mcap_live", np.nan), f"{sc.market.get('mcap_source')} @ {sc.market.get('live_fetched_at')}"
    else:
        mc, src = sc.market.get("mcap_fy_end", {}).get(fy, np.nan), f"FY-end close x shares ({sc.market.get('price_fy_end_date', {}).get(fy)})"
    mcap = ("mcap", mc if mc is not None else np.nan, src)
    sfx = "" if live else "_fy"
    pe = _make("pe" + sfx, "P/E" + ("" if live else " (FY-end)"), sc, fy, "x", "market cap / PAT", "S11-12 P/E",
               [mcap, _inp(sc, "net_income", fy, "ni")], lambda mcap, ni: _div(mcap, ni) if ni > 0 else None,
               "={mcap}/{ni}")
    pocf = _make("pocf" + sfx, "P/OCF" + ("" if live else " (FY-end)"), sc, fy, "x", "market cap / CFO",
                 "S11-12 P/OCF", [mcap, _inp(sc, "cfo", fy, "cfo")],
                 lambda mcap, cfo: _div(mcap, cfo) if cfo > 0 else None, "={mcap}/{cfo}")
    return pe, pocf


def m_multiples(sc, fy) -> list:
    """Market multiples on the live (delayed) price. Display only: not in the ETS."""
    m = sc.market
    stamp = f"{m.get('mcap_source')} @ {m.get('live_fetched_at')}"
    g = lambda k: m.get(k) if m.get(k) is not None else np.nan  # noqa: E731
    mcap = ("mcap", g("mcap_live"), stamp)
    pb = _make("pb", "P/B", sc, fy, "x", "market cap / equity", "beyond course", [mcap, _inp(sc, "equity", fy, "equity")],
               lambda mcap, equity: _div(mcap, equity) if equity > 0 else None, "={mcap}/{equity}")
    ev = _make("ev_ebitda", "EV/EBITDA", sc, fy, "x", "(market cap + total debt - cash&STI) / EBITDA",
               "named in S11-12; formula beyond course",
               [mcap, _inp(sc, "total_debt", fy, "debt"), _inp(sc, "cash_sti", fy, "cash"), _inp(sc, "ebitda", fy, "ebitda")],
               lambda mcap, debt, cash, ebitda: _div(mcap + debt - cash, ebitda) if ebitda > 0 else None,
               "=({mcap}+{debt}-{cash})/{ebitda}")
    dy = _make("div_yield", "Dividend yield (12 months)", sc, fy, "%", "dividends per share, last 12 months / price",
               "S11-12 PEGY (yield input)",
               [("dps", g("dps_ttm"), "yfinance.history Dividends, last 365 days"), ("price", g("price_live"), m.get("price_source"))],
               lambda dps, price: _div(dps, price), "={dps}/{price}")
    return [pb, ev, dy]


def m_cash_verified_pe(sc, fy, cfo_pat: Result):
    """Cash-Verified P/E (OURS, beyond course; built on S7-8 Sloan logic and S11-12 P/OCF):
    market cap / [PAT_t x min(1, sum CFO(3y) / sum PAT(3y))]. Not meaningful if 3-yr CFO <= 0 or PAT <= 0."""
    mc = sc.market.get("mcap_live", np.nan)
    ratio = cfo_pat.value
    inps = [("mcap", mc if mc is not None else np.nan, f"{sc.market.get('mcap_source')} @ {sc.market.get('live_fetched_at')}"),
            _inp(sc, "net_income", fy, "ni"), ("cfo_pat_3y", ratio if ratio is not None else np.nan, "metric cfo_pat_3y")]
    return _make("cv_pe", "Cash-Verified P/E", sc, fy, "x", "mcap / [PAT x min(1, CFO3y/PAT3y)]",
                 "OURS (beyond course)", inps,
                 lambda mcap, ni, cfo_pat_3y: _div(mcap, ni * min(1.0, cfo_pat_3y)) if (ni > 0 and cfo_pat_3y > 0) else None,
                 "={mcap}/({ni}*MIN(1,{cfo_pat_3y}))")


def m_peg(sc, fy, pe: Result, g: Result):
    """PEG (S11-12) = P/E / (EPS growth in %). 1 fair, >1 overvalued, <1 undervalued."""
    r = Result("peg", "PEG", sc.ticker, fy, None, "x", "P/E / (EPS growth x 100)", "S11-12 PEG",
               {"pe": {"value": pe.value, "source": "metric pe"}, "eps_growth": {"value": g.value, "source": "metric eps_cagr"}},
               "={pe}/({eps_growth}*100)")
    if pe.value is None or g.value is None:
        r.status, r.note = "missing", "needs P/E and EPS growth"
    elif g.value <= 0:
        r.status, r.note = "n.m.", "EPS growth <= 0"
    else:
        r.value = pe.value / (g.value * 100)
    return r


def m_ffo(sc, fy):
    """FFO (S9-10) = PAT + depreciation & amortisation + loss on sale - profit on sale.
    The cash-flow line '(Gain)/loss on sale of PPE' is an adjustment that already carries that sign,
    so FFO = NI + D&A + adjustment. If the line is absent, FFO = NI + D&A (labelled)."""
    a, adj, s = _inp(sc, "gain_sale_adj", fy, "sale_adj")
    note = ""
    if _nan(adj):
        adj, s, note = 0.0, "line absent: FFO = NI + D&A", "no gain/loss-on-sale line"
    return _make("ffo", "Funds from operations", sc, fy, "Rs cr", "NI + D&A +/- (gain)/loss on sale", "S9-10 FFO",
                 [_inp(sc, "net_income", fy, "ni"), _inp(sc, "da", fy, "da", absval=True), (a, adj, s)],
                 lambda ni, da, sale_adj: ni + da + sale_adj, "={ni}+{da}+{sale_adj}", note)


def m_net_debt(sc, fy):
    """Net debt = total debt - cash & current investments."""
    return _make("net_debt", "Net debt", sc, fy, "Rs cr", "total debt - cash&STI", "S5-6 leverage",
                 [_inp(sc, "total_debt", fy, "debt"), _inp(sc, "cash_sti", fy, "cash")],
                 lambda debt, cash: debt - cash, "={debt}-{cash}")


def m_life_cycle(sc, fy):
    """Cash-flow life-cycle stage (S3-4 slide, Dickinson 2011) from the signs of CFO, CFI, CFF."""
    inps = [_inp(sc, "cfo", fy, "cfo"), _inp(sc, "cfi", fy, "cfi"), _inp(sc, "cff", fy, "cff")]
    r = _make("life_cycle", "Life-cycle stage", sc, fy, "stage", "signs of (CFO, CFI, CFF)",
              "S3-4 life cycle through CFS", inps, lambda cfo, cfi, cff: 0.0)
    if r.status == "ok":
        r.value = None
        r.extra["stage"] = life_cycle_stage(*(v for _, v, _ in inps))
        r.note = r.extra["stage"]
    return r


# ---------------------------------------------------------------------------
# Promoter behaviour and governance (NSE)
# ---------------------------------------------------------------------------
def _asof(df, col, asof):
    """Rows known on `asof`: filtered on the filing date when the data has one (no look-ahead), else the period date."""
    if df is None or len(df) == 0:
        return pd.DataFrame(columns=["date", col])
    if asof is None:
        return df.sort_values("date")
    key = "filed" if "filed" in df.columns and df["filed"].notna().all() else "date"
    return df[df[key] <= pd.Timestamp(asof)].sort_values("date")


def m_pledge(sc, fy, asof=None):
    """Promoter pledge (S1-2 ZEEL; S11-12 Collateral Propensity / Behavioral Velocity).
    Returns three Results: pledged % of promoter shares (latest), quarter-on-quarter change (pp),
    promoter holding change over ~4 quarters (pp)."""
    st = (sc.nse.get("status") or {})
    if sc.nse.get("pledge_source") == "NSE shareholding-pattern XBRL":
        src_p = "NSE shareholding-pattern XBRL" + (f" @ {st['nse_shp_xbrl'][1]} [{st['nse_shp_xbrl'][0]}]"
                                                   if "nse_shp_xbrl" in st else "")
    else:
        src_p = "NSE corporate-pledgedata" + (f" @ {st['nse_pledge'][1]} [{st['nse_pledge'][0]}]" if "nse_pledge" in st else "")
    src_s = "NSE corporate-share-holdings-master" + (f" @ {st['nse_shareholding'][1]} [{st['nse_shareholding'][0]}]"
                                                      if "nse_shareholding" in st else "")
    pl = _asof(sc.nse.get("pledge"), "pledge_pct_of_promoter", asof)
    pr = _asof(sc.nse.get("promoter"), "promoter_pct", asof)
    pl_need = (sc.nse.get("pledge_status", "NSE pledge data missing") + ". " + C.PLEDGE_DATA_NEEDED)
    out = []
    r = Result("pledge_pct", "Promoter shares pledged", sc.ticker, fy, None, "% pts", "pledged / promoter shares x 100",
               "S1-2 ZEEL; S11-12 CPS")
    if len(pl):
        last = pl.iloc[-1]
        r.value = float(last["pledge_pct_of_promoter"])
        r.inputs = {"pledge_pct": {"value": r.value, "source": f"{src_p}, quarter {last['date'].date()}"
                                   + (f"; {last['how']}" if isinstance(last.get("how"), str) else "")}}
    else:
        r.status, r.note = "missing", pl_need
    out.append(r)

    r = Result("pledge_change", "Pledge change q-o-q", sc.ticker, fy, None, "pp", "pledge%_latest - pledge%_previous",
               "S11-12 Behavioral Velocity", excel="={now}-{prev}")
    if len(pl) >= 2:
        a, b = pl.iloc[-1], pl.iloc[-2]
        r.value = float(a["pledge_pct_of_promoter"] - b["pledge_pct_of_promoter"])
        r.inputs = {"now": {"value": float(a["pledge_pct_of_promoter"]), "source": f"{src_p} {a['date'].date()}"},
                    "prev": {"value": float(b["pledge_pct_of_promoter"]), "source": f"{src_p} {b['date'].date()}"}}
    elif len(pl) == 1:
        r.status, r.note = "missing", "only one pledge filing"
    else:
        r.status, r.note = "missing", pl_need
    out.append(r)

    r = Result("promoter_change", "Promoter holding change (4Q)", sc.ticker, fy, None, "pp",
               "promoter%_latest - promoter% ~4 quarters earlier", "S11-12 Behavioral Velocity", excel="={now}-{prev}")
    if len(pr) >= 2:
        a = pr.iloc[-1]
        target = a["date"] - pd.Timedelta(days=365)
        cand = pr[(pr["date"] <= a["date"] - pd.Timedelta(days=270))]
        if len(cand):
            b = cand.iloc[(cand["date"] - target).abs().argsort().iloc[0]]
            r.value = float(a["promoter_pct"] - b["promoter_pct"])
            r.inputs = {"now": {"value": float(a["promoter_pct"]), "source": f"{src_s} {a['date'].date()}"},
                        "prev": {"value": float(b["promoter_pct"]), "source": f"{src_s} {b['date'].date()}"}}
        else:
            r.status, r.note = "missing", "no filing ~4 quarters earlier"
    else:
        r.status, r.note = "missing", "DATA NEEDED: NSE shareholding data"
    out.append(r)
    return out


def m_gov_events(sc, fy, asof=None):
    """Governance events (S9-10 audit opinions; S11-12 auditor traits, Byju's/Deloitte).
    Scans NSE announcements in the look-back window for config.ANNOUNCEMENT_KEYWORDS.
    value: 0 = none, 1 = high (restatement, auditor change, EoM, forensic, SEBI), 2 = critical
    (auditor resignation, modified opinion). Back-test companies use the manual fields instead."""
    r = Result("gov_events", "Governance events", sc.ticker, fy, None, "level", "keyword scan of NSE announcements",
               "S9-10 audit opinions; S11-12 auditor traits")
    manual = (sc.nse.get("manual_gov") or {}).get(fy)
    if manual is not None:
        op = manual.get("audit_opinion", "")
        res = manual.get("auditor_resigned", "")
        gsrc = (sc.nse.get("gov_src") or {}).get(fy, {})
        # same scale as the announcement scan: modified opinion / auditor resignation = 2, emphasis of matter = 1
        lvl = 2 if (op in ("qualified", "adverse", "disclaimer") or res == "yes") else 1 if "emphasis" in op else 0
        r.value, r.inputs = float(lvl), {"audit_opinion": {"value": op, "source": gsrc.get("audit_opinion", "not stated")},
                                         "auditor_resigned": {"value": res, "source": gsrc.get("auditor_resigned", "not stated")}}
        r.extra["matches"] = [f"audit_opinion={op}", f"auditor_resigned={res}"]
        return r
    ann = sc.nse.get("announcements") or []
    st = (sc.nse.get("status") or {}).get("nse_announcements")
    if not ann:
        r.status, r.note = "missing", "DATA NEEDED: NSE announcements"
        return r
    end = pd.Timestamp(asof) if asof is not None else pd.Timestamp.now()
    start = end - pd.Timedelta(days=C.ALERT["announcement_lookback_days"])
    hits = {"critical": [], "high": []}
    for a in ann:
        d = a.get("date")
        if pd.isna(d) or not (start <= d <= end):
            continue
        t = (a.get("text") or "").lower()
        for lvl, words in C.ANNOUNCEMENT_KEYWORDS.items():
            for w in words:
                if w in t:
                    hits[lvl].append(f"{d.date()}: [{w}] {a.get('text')[:160]}")
                    break
    r.value = 2.0 if hits["critical"] else 1.0 if hits["high"] else 0.0
    r.extra["matches"] = hits["critical"] + hits["high"]
    r.inputs = {"announcements_scanned": {"value": len(ann),
                                          "source": f"NSE corporate-announcements @ {st[1] if st else '?'} [{st[0] if st else '?'}]"}}
    return r


def m_dscr(sc, fy):
    """DSCR (S5-6): CFADS / debt service, debt service = interest + principal. DSCR < 1 means CFADS
    cannot cover debt service. The deck defines DSCR for projects (forward-looking); for a listed company
    we use a historical proxy (OURS, beyond course):
        CFADS = EBITDA - tax expense - change in (receivables + inventory - payables)
        principal = |repayment of borrowings| from the cash-flow statement.
    Caveat: Indian cash-flow statements often report short-term loan roll-overs inside repayments,
    which overstates principal and understates DSCR."""
    p = sc.prior(fy)
    inps = [_inp(sc, "ebitda", fy, "ebitda"), _inp(sc, "tax", fy, "tax"),
            _inp(sc, "receivables", fy, "rec"), _inp(sc, "inventory", fy, "inv"), _inp(sc, "payables", fy, "pay"),
            _inp(sc, "receivables", p, "rec_p"), _inp(sc, "inventory", p, "inv_p"), _inp(sc, "payables", p, "pay_p"),
            _inp(sc, "interest", fy, "fin", absval=True), _inp(sc, "debt_repaid", fy, "principal", absval=True)]

    def f(ebitda, tax, rec, inv, pay, rec_p, inv_p, pay_p, fin, principal):
        cfads = ebitda - tax - ((rec + inv - pay) - (rec_p + inv_p - pay_p))
        ds = fin + principal
        return _div(cfads, ds) if ds > 0 else None
    return _make("dscr", "DSCR (historical proxy)", sc, fy, "x",
                 "[EBITDA - tax - change in NWC] / (interest + principal repaid)",
                 "S5-6 DSCR = CFADS / (interest + principal); CFADS proxy OURS", inps, f,
                 "=({ebitda}-{tax}-(({rec}+{inv}-{pay})-({rec_p}+{inv_p}-{pay_p})))/({fin}+{principal})",
                 "proxy: CFADS built from EBITDA, tax and working capital")
