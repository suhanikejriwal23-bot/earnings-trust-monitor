"""
sector_engine.py - sector-aware analysis (Stage 7), driven by references/financial_methodology/sector_metric_registry.json.

The registry is configuration: 16 sectors, 174 metrics, 13 models, each with an applicability code per sector. This module
  resolve()      company -> registry sector (override table, then Yahoo industry; Yahoo-only = low confidence)
  scorecard()    the sector's metrics that the available data can support, with prior year, peer median and status
  models()       Altman Z'' (S7-8, non-manufacturing / emerging market), Zmijewski and naive distance to default (beyond course)
  flags()        the registry red flags that annual statements can test
  manual_checks() the sector's remaining red flags and KPIs, as DATA NEEDED items
Expressions are evaluated by an AST whitelist (INTEGRATION_GUIDE section 5), never eval(). Nothing is imputed: a missing input
gives status 'missing input'. No composite score is built: the Earnings Trust Score stays on the EMS case study.
"""

from __future__ import annotations

import ast
import functools
import json
import math
from statistics import NormalDist

import numpy as np
import pandas as pd

import config as C


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def registry() -> dict:
    raw = json.loads(C.SECTOR_REGISTRY.read_text(encoding="utf-8"))
    return {k: {x["id"]: x for x in raw[k]} for k in ("sectors", "metrics", "models", "red_flags", "inputs")}


NON_FIN = ["electronics_mfg", "automobile", "pharma", "fmcg", "it_services", "metals_mining", "cement", "oil_gas",
           "power_utilities", "infrastructure", "real_estate", "telecom", "retail_discretionary"]


def resolve(ticker: str, info: dict, sc=None) -> dict:
    """{id, name, confidence, how, financial}. id None = no registry sector (generic treatment)."""
    R = registry()["sectors"]
    if ticker in C.SECTOR_OVERRIDES:
        sid, how = C.SECTOR_OVERRIDES[ticker]
        return {"id": sid, "name": R[sid]["name"], "confidence": "analyst override", "how": how, "financial": R[sid]["is_financial"]}
    if info.get("sector_id") in R:
        sid = info["sector_id"]
        return {"id": sid, "name": R[sid]["name"], "confidence": "medium" if info.get("sector_how") else "high",
                "how": info.get("sector_how") or "assigned from the company's main business", "financial": R[sid]["is_financial"]}
    sector, ind = info.get("sector"), (info.get("industry") or "").replace("—", " - ")
    who = info.get("classified_by", "Yahoo")
    sid = C.YAHOO_SECTOR_MAP.get(ind)
    if sid:
        return {"id": sid, "name": R[sid]["name"], "confidence": f"low ({who} industry only)", "how": f"{who} industry: {ind}",
                "financial": R[sid]["is_financial"]}
    if sector == "Financial Services":
        return {"id": None, "name": "Other financial services", "confidence": "low (Yahoo industry only)",
                "how": f"Yahoo: {sector} / {ind}; no registry sector", "financial": True}
    if sc is not None and sc.years:
        has = lambda f: any(pd.notna(sc.v(f, y)) for y in sc.years)  # noqa: E731
        if has("total_assets") and not has("current_assets"):
            return {"id": None, "name": "Financial-format statements", "confidence": "low", "financial": True,
                    "how": "balance sheet has no current assets line (bank / NBFC / insurer format)"}
    if not ind:
        return {"id": None, "name": "Not classified", "confidence": "none", "how": "no industry on Yahoo", "financial": None}
    kind = "manufacturing" if ind in C.MANUFACTURING_INDUSTRIES or info.get("makes_goods") else "non-financial"
    return {"id": None, "name": f"Other {kind}", "confidence": "low" if who != "Yahoo" else "low (Yahoo industry only)", "financial": False,
            "how": (f"Yahoo industry: {ind}; no registry sector" if who == "Yahoo" else ind) + ", so only metrics common to all non-financial sectors",
            "manufacturing": kind == "manufacturing"}


def metric_code(mid: str, sec: dict) -> str:
    app = registry()["metrics"][mid]["applicability"]
    if sec["id"]:
        return app[sec["id"]]
    if sec["financial"] is False:
        return "supplementary" if all(app[s] != "not_applicable" for s in NON_FIN) else "not_applicable"
    if sec["financial"]:
        return "supplementary" if mid in ("roa", "roe", "dividend_payout", "effective_tax_rate") else "not_applicable"
    return "not_applicable"


def model_row(model: str, sec: dict) -> dict:
    """Applicability row for a model. No registry sector -> generic rule."""
    if sec["id"]:
        return next(r for r in registry()["models"][model]["sector_applicability"] if r["sector_id"] == sec["id"])
    if sec["financial"] is False:
        ok = model != "altman_z_1968" or sec.get("manufacturing")
        return {"applicability": "interpret_with_caution" if ok else "not_applicable", "required_adjustments": "",
                "rationale": "no registry sector" if ok else "Altman Z (1968) is for listed manufacturing (S7-8); Z'' is used instead"}
    return {"applicability": "not_applicable", "required_adjustments": "",
            "rationale": "built on non-financial firms; not meaningful for financial or unclassified companies (Beneish exclusion, S7-8)"}


# ---------------------------------------------------------------------------
# Safe evaluator (INTEGRATION_GUIDE section 5)
# ---------------------------------------------------------------------------
class MissingInput(Exception):
    pass


_ALLOWED = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name, ast.Load, ast.Constant, ast.Add, ast.Sub, ast.Mult,
            ast.Div, ast.Pow, ast.USub, ast.UAdd, ast.Compare, ast.Gt, ast.GtE, ast.Lt, ast.LtE, ast.Eq, ast.NotEq, ast.IfExp,
            ast.BoolOp, ast.And, ast.Or)
_FUNCS = {"prev", "prev2", "avg", "abs", "log", "sqrt", "min", "max"}


class Evaluator:
    def __init__(self, data: dict, offset: int = 0, used: set | None = None):
        self.data, self.offset, self.used = data, offset, used if used is not None else set()

    def value(self, name, lag=0):
        if name in self.data:
            s, i = self.data[name], self.offset + lag
            if i < len(s) and s[i] is not None:
                self.used.add(name)
                return s[i]
            raise MissingInput(name)
        m = registry()["metrics"].get(name)
        if m and m["expression"]:
            return Evaluator(self.data, self.offset + lag, self.used).eval(m["expression"])
        raise MissingInput(name)

    def eval(self, expr):
        tree = ast.parse(expr, mode="eval")
        for n in ast.walk(tree):
            if not isinstance(n, _ALLOWED) or (isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and n.func.id in _FUNCS)):
                raise ValueError(f"disallowed syntax in registry expression: {expr}")
        return self._ev(tree.body, 0)

    def _ev(self, n, lag):
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.Name):
            return self.value(n.id, lag)
        if isinstance(n, ast.UnaryOp):
            v = self._ev(n.operand, lag)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.BinOp):
            a, b = self._ev(n.left, lag), self._ev(n.right, lag)
            return {ast.Add: lambda: a + b, ast.Sub: lambda: a - b, ast.Mult: lambda: a * b, ast.Div: lambda: a / b,
                    ast.Pow: lambda: a ** b}[type(n.op)]()
        if isinstance(n, ast.Compare):
            left = self._ev(n.left, lag)
            for op, comp in zip(n.ops, n.comparators):
                right = self._ev(comp, lag)
                if not {ast.Gt: left > right, ast.GtE: left >= right, ast.Lt: left < right, ast.LtE: left <= right,
                        ast.Eq: left == right, ast.NotEq: left != right}[type(op)]:
                    return False
                left = right
            return True
        if isinstance(n, ast.BoolOp):
            vals = [self._ev(v, lag) for v in n.values]
            return all(vals) if isinstance(n.op, ast.And) else any(vals)
        if isinstance(n, ast.IfExp):
            return self._ev(n.body, lag) if self._ev(n.test, lag) else self._ev(n.orelse, lag)
        f, args = n.func.id, n.args
        if f in ("prev", "prev2"):
            return self._ev(args[0], lag + (1 if f == "prev" else 2))
        if f == "avg":
            return (self._ev(args[0], lag) + self._ev(args[0], lag + 1)) / 2
        return {"abs": abs, "log": math.log, "sqrt": math.sqrt, "min": min, "max": max}[f](*[self._ev(a, lag) for a in args])


# ---------------------------------------------------------------------------
# Inputs: the standardised statements first (Rs crore, source-tagged), then raw Yahoo labels named in the registry
# ---------------------------------------------------------------------------
STD_MAP = {"revenue": "revenue", "cogs": "cogs", "sga": "sga", "ebitda": "ebitda", "ebit": "ebit", "depreciation": "da",
           "interest_expense": "interest", "other_income": "other_income", "exceptional_items": "unusual_items",
           "pretax_income": "pbt", "tax_expense": "tax", "net_income": "net_income", "net_income_cont_ops": "ni_cont",
           "total_assets": "total_assets", "current_assets": "current_assets", "current_liabilities": "current_liab",
           "total_liabilities": "total_liab", "total_equity": "equity", "retained_earnings": "retained", "cash": "cash",
           "st_investments": "st_investments", "receivables": "receivables", "inventory": "inventory",
           "other_current_assets": "other_ca", "net_ppe": "net_ppe", "gross_ppe": "gross_ppe", "payables": "payables",
           "total_debt": "total_debt", "long_term_debt": "lt_debt", "current_debt": "current_debt", "cfo": "cfo",
           "capex": "capex", "dividends_paid": "dividends", "interest_paid": "interest_paid"}
# Left out on purpose: lease metrics double-count Yahoo's debt (leases already inside), premium and rent are Yahoo proxies
SKIP = {"roic", "lease_adj_net_debt_to_ebitda", "ebitda_margin_pre_ind_as_116", "rent_to_revenue", "premium_growth",
        "market_cap_fye", "implied_yield_on_cash", "accruals_bs_sloan",
        "employee_cost_ratio"}      # Yahoo's salary line covers only part of staff cost (Infosys showed 5.7%)
# Same idea as a course metric: the course formula and number win (rule 1), so the page never shows two versions
COURSE = {"dso": "dso", "dio": "dio", "dpo": "dpo", "cash_conversion_cycle": "ccc", "cfo_to_ebitda": "cce",
          "accruals_cf_based": "sloan", "revenue_growth_yoy": "rev_growth"}
TIMES = {"current_ratio", "quick_ratio", "cash_ratio", "debt_to_equity", "net_debt_to_ebitda", "interest_coverage", "asset_turnover",
         "fixed_asset_turnover", "cfo_to_net_income", "capex_to_depreciation", "book_to_market", "ffo_to_debt", "credit_deposit_ratio"}


def inputs_for(sc, fy: str) -> tuple[dict, dict]:
    """(data, source): data[input_id] = [t, t-1, t-2, ...] for consecutive fiscal years ending fy."""
    yrs = [fy]
    while sc.prior(yrs[-1]):
        yrs.append(sc.prior(yrs[-1]))
    data, src = {}, {}
    for iid, fld in STD_MAP.items():
        if fld in sc.values.index:
            v = [None if pd.isna(sc.v(fld, y)) else sc.v(fld, y) for y in yrs]
            if any(x is not None for x in v):
                data[iid], src[iid] = v, sc.src(fld, yrs[0])
    import standardise as S
    frames = {"income_statement": "is", "balance_sheet": "bs", "cash_flow": "cf"}
    for iid, i in registry()["inputs"].items():
        if iid in data or i["statement"] not in frames or iid in ("st_investments", "gross_premium", "raw_material_cost"):
            continue
        k = frames[i["statement"]]
        df = sc.raw.get(f"inr_{k}", sc.raw.get(f"annual_{k}"))
        if not isinstance(df, pd.DataFrame) or df.empty:
            continue
        col = {S.fy_label(c): c for c in df.columns}
        for lab in i["yfinance_candidates"]:
            if lab in df.index:
                v = [None if y not in col or pd.isna(df.at[lab, col[y]]) else float(df.at[lab, col[y]]) / C.RUPEES_PER_CRORE for y in yrs]
                if any(x is not None for x in v):
                    data[iid], src[iid] = v, f"yfinance.{S.ATTR[k]}['{lab}']"
                    break
    other = (sc.nse or {}).get("manual_other") or {}          # extra lines from filings, e.g. deposits, advances, employee cost
    for iid in registry()["inputs"]:
        if iid not in data:
            v = [(other.get(y, {}).get(iid) or {}).get("value") for y in yrs]
            v = [None if x is None or pd.isna(x) else x for x in v]
            if any(x is not None for x in v):
                data[iid], src[iid] = v, next(other[y][iid]["source"] for y in yrs if iid in other.get(y, {}))
    px = sc.market.get("price_fy_end", {})
    data["share_price_fye"] = [px.get(y) for y in yrs]
    data["shares_outstanding"] = [None if pd.isna(sc.v("shares", y)) else sc.v("shares", y) / C.RUPEES_PER_CRORE for y in yrs]
    src.update(share_price_fye="FY-end close (yfinance.history)", shares_outstanding="shares / 1e7")
    return data, src


def _metric(m: dict, data: dict, offset: int = 0):
    """(value, status, reason, inputs used)"""
    used: set = set()
    ev = Evaluator(data, offset, used)
    for g in m["do_not_calculate_when"]:
        cond = g["condition"]
        try:
            if " is None" in cond:
                ev.eval(cond.replace(" is None", ""))
            elif ev.eval(cond):
                return None, "not meaningful", g["reason"], used
        except MissingInput:
            if " is None" in cond:
                return None, "missing input", g["reason"], used
        except (ZeroDivisionError, ValueError, SyntaxError):
            pass
    try:
        v = float(ev.eval(m["expression"]))
        return (v, "computed", "", used) if math.isfinite(v) else (None, "not meaningful", "not finite", used)
    except MissingInput as e:
        return None, "missing input", f"DATA NEEDED: {e}", used
    except (ZeroDivisionError, ValueError, OverflowError):
        return None, "not meaningful", "zero or negative denominator", used


def show(mid: str, v) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "-"
    u = registry()["metrics"].get(mid, {}).get("unit")
    if mid in TIMES or u == "times":
        return f"{v:.2f}x"
    if u == "INR":
        return f"Rs {v:,.0f} cr"
    if u == "days":
        return f"{v:.0f} days"
    return f"{100 * v:.2f}%" if mid in ("gnpa_ratio", "nnpa_ratio", "nim", "slippage_ratio", "credit_cost", "roa", "gs3_ratio") else f"{100 * v:.1f}%"


def values(sc, an: dict, sec: dict, fy: str | None = None) -> dict:
    """{metric id: record} for one company. Only metrics the registry allows for the sector and the data can support."""
    fy = fy or an["fy"]
    data, src = inputs_for(sc, fy)
    years, out = an["years"], {}
    kpi = (sc.nse or {}).get("manual_other") or {}
    filed = sc.raw.get("data_kind") in ("filed", "found", "upload", "auto") and bool(sc.pulls_meta.get("filing"))
    skip = SKIP - {"employee_cost_ratio", "premium_growth"} if filed else SKIP      # those two are left out only because Yahoo's lines are unreliable
    for mid, m in registry()["metrics"].items():
        code = metric_code(mid, sec)
        k_, p_ = f"kpi.{mid}", sc.prior(fy)
        if k_ in kpi.get(fy, {}) and code != "not_applicable":
            d = kpi[fy][k_]
            out[mid] = {"id": mid, "name": m["name"], "category": m["category"], "role": code, "value": d["value"],
                        "prior": (kpi.get(p_, {}).get(k_) or {}).get("value") if p_ else None, "status": "reported", "reason": "",
                        "direction": m["direction"], "formula": m["formula_text"], "basis": "reported by the company", "inputs": d["source"]}
            continue
        if code == "not_applicable" or mid in skip or (not m["expression"] and mid not in COURSE):
            continue
        if mid in COURSE and not sec["financial"]:
            r, p = years[fy].get(COURSE[mid]), sc.prior(fy)
            r0 = years.get(p, {}).get(COURSE[mid]) if p else None
            v, st, why, used = (r.value if r else None), ("computed" if r and r.value is not None else "missing input"), (r.note if r else ""), set()
            prior, formula, basis = (r0.value if r0 else None), (r.formula if r else ""), (r.deck if r else "")
            inp = "; ".join(f"{k} = {d['value']:,.4g} [{d['source']}]" if isinstance(d.get("value"), (int, float)) else f"{k} [{d.get('source')}]"
                            for k, d in (r.inputs.items() if r else []))
        else:
            v, st, why, used = _metric(m, data)
            prior = _metric(m, data, 1)[0]
            formula, basis = m["formula_text"], f"registry ({m['evidence_level'].replace('_', ' ')}), beyond course unless taught"
            inp = "; ".join(f"{k} = {data[k][0]:,.4g} [{src.get(k, '')}]" for k in sorted(used) if data[k][0] is not None)
        if st == "missing input" and not used and mid not in COURSE:
            continue                                   # nothing to show: listed under manual_checks when it is a core KPI
        out[mid] = {"id": mid, "name": m["name"], "category": m["category"], "role": code, "value": v, "prior": prior, "status": st,
                    "reason": why, "direction": m["direction"], "formula": formula, "basis": basis, "inputs": inp}
    return out


def scorecard(tk: str, std: dict, analyses: dict, sec: dict, fy: str | None = None) -> pd.DataFrame:
    """The sector table: value, prior year, peer median (peers measured with the same sector's metric list)."""
    own = values(std[tk], analyses[tk], sec, fy)
    peers = [values(std[t], a, sec) for t, a in analyses.items() if t != tk and "latest" in a]
    rows = []
    for mid, d in own.items():
        pv = [p[mid]["value"] for p in peers if mid in p and p[mid]["value"] is not None]
        # rupee amounts are not comparable across companies of different size
        med = float(np.median(pv)) if len(pv) >= 2 and registry()["metrics"][mid]["unit"] != "INR" else None
        v, pos = d["value"], "-"
        if v is not None and med is not None and d["direction"] in ("higher_better", "lower_better") and abs(v - med) > 1e-9:
            pos = "better" if (v > med) == (d["direction"] == "higher_better") else "weaker"
        chg = "-" if v is None or d["prior"] is None else "up" if v > d["prior"] else "down" if v < d["prior"] else "flat"
        rows.append({**d, "peer_median": med, "n_peers": len(pv), "vs_peers": pos, "trend": chg,
                     "show": show(mid, v) if v is not None else d["status"], "show_prior": show(mid, d["prior"]), "show_median": show(mid, med)})
    df = pd.DataFrame(rows)
    if len(df):
        df = df.sort_values(["role", "category", "name"], key=lambda s: s.map({"core": 0, "supplementary": 1, "conditional": 2}) if s.name == "role" else s)
    return df


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
def models(sc, an: dict, sec: dict, fy: str | None = None) -> list[dict]:
    fy = fy or an["fy"]
    data, _ = inputs_for(sc, fy)
    R, out = registry()["models"], []

    def add(mid, name, deck, value, text, zone, tone, row, why=""):
        out.append({"id": mid, "name": name, "deck": deck, "value": value, "text": text, "zone": zone, "tone": tone,
                    "applicability": row["applicability"], "note": why or row.get("required_adjustments") or row.get("rationale") or ""})

    for mid, name, deck in (("altman_z_double_prime", "Altman Z'' (non-manufacturing / emerging market)", "S7-8 Altman Z''"),
                            ("zmijewski_1984", "Zmijewski distress probability", "beyond course")):
        row = model_row(mid, sec)
        if row["applicability"] == "not_applicable":
            add(mid, name, deck, None, "N/A", "not applicable", "muted", row, row["rationale"])
            continue
        try:
            t = (R[mid]["intercept"] or 0) + sum(c["coefficient"] * float(Evaluator(data).eval(c["expression"])) for c in R[mid]["components"])
        except MissingInput as e:
            add(mid, name, deck, None, "missing", f"DATA NEEDED: {e}", "muted", row)
            continue
        except ZeroDivisionError:
            add(mid, name, deck, None, "n.m.", "zero denominator", "muted", row)
            continue
        if mid.startswith("altman"):
            z = ("safe", "green") if t > 2.60 else ("grey", "amber") if t >= 1.10 else ("distress", "red")
            add(mid, name, deck, t, f"{t:.2f}", z[0], z[1], row)
        else:
            p = NormalDist().cdf(t)
            add(mid, name, deck, p, f"{100 * p:.1f}%", "above 50%" if p > 0.5 else "below 50%", "red" if p > 0.5 else "green", row)
    # naive distance to default (Bharath and Shumway 2008)
    row = model_row("naive_dd", sec)
    nm, dk = "Naive distance to default", "beyond course"
    h, E = sc.raw.get("price_history"), sc.market.get("mcap_live")
    d = lambda k: (data.get(k) or [None])[0]  # noqa: E731
    if fy != an["fy"]:
        pass
    elif sec["financial"] is not False:
        add("naive_dd", nm, dk, None, "N/A", "not applicable", "muted", row, "a lender's debt is its raw material; market-based default distance needs bank-specific inputs")
    elif h is None or len(h) < 240 or not E or d("total_debt") is None:
        add("naive_dd", nm, dk, None, "missing", "needs a year of prices and debt", "muted", row)
    else:
        F = (d("current_debt") or 0) + 0.5 * (d("long_term_debt") or 0)
        c = h["Close"].iloc[-252:]
        s, r = float(np.log(c / c.shift(1)).std() * math.sqrt(252)), float(c.iloc[-1] / c.iloc[0] - 1)
        if F <= 0:
            add("naive_dd", nm, dk, None, "n.m.", "no borrowings", "green", row)
        else:
            V = E + F
            sv = E / V * s + F / V * (0.05 + 0.25 * s)
            dd = (math.log(V / F) + r - 0.5 * sv ** 2) / sv
            add("naive_dd", nm, dk, dd, f"{dd:.1f} SD", "no published cut-off: compare with peers", "muted", row)
    return out


# ---------------------------------------------------------------------------
# Red flags the statements can test
# ---------------------------------------------------------------------------
def flags(sc, an: dict, sec: dict, fy: str | None = None) -> list[dict]:
    """[{id, name, state True/False/None, evidence, rationale}] for a non-financial company."""
    fy = fy or an["fy"]
    if sec["financial"] is not False:
        return []
    data, _ = inputs_for(sc, fy)
    M, RF, out = registry()["metrics"], registry()["red_flags"], []

    def g(name, k=0):
        s = data.get(name) or []
        return s[k] if k < len(s) else None

    def put(fid, state, evidence):
        x = RF[fid]
        out.append({"id": fid, "name": x["name"], "state": state, "evidence": evidence, "rationale": x["rationale"], "test": x["test"]})

    two = lambda a, b: None if a is None or b is None else bool(a and b)  # noqa: E731
    lt = lambda x, y: None if x is None or y is None else x < y  # noqa: E731
    n = lambda x: "-" if x is None else f"{x:,.0f}"  # noqa: E731
    p = lambda x: "-" if x is None else f"{100 * x:+.1f}%"  # noqa: E731
    put("rf_profit_cash_divergence", two(lt(g("cfo"), g("net_income")), lt(g("cfo", 1), g("net_income", 1))),
        f"CFO {n(g('cfo'))} vs PAT {n(g('net_income'))} Rs cr; prior year {n(g('cfo', 1))} vs {n(g('net_income', 1))}")
    for fid, mid, lab, inp in (("rf_receivables_outpace_revenue", "receivables_vs_revenue_growth", "receivables growth minus revenue growth", "receivables"),
                               ("rf_inventory_build", "inventory_vs_cogs_growth", "inventory growth minus cost growth", "inventory")):
        if sec["id"] and M[mid]["applicability"][sec["id"]] == "not_applicable":
            continue
        a, b = _metric(M[mid], data)[0], _metric(M[mid], data, 1)[0]
        put(fid, two(None if a is None else a > 0, None if b is None else b > 0), f"{lab}: {p(a)}, prior year {p(b)}")
    fcf = [None if g("cfo", k) is None or g("capex", k) is None else g("cfo", k) - abs(g("capex", k)) for k in (0, 1)]
    up = [lt(g("net_income", k + 1), g("net_income", k)) for k in (0, 1)]
    put("rf_negative_fcf_with_growth", two(two(lt(fcf[0], 0), up[0]), two(lt(fcf[1], 0), up[1])),
        f"free cash flow {n(fcf[0])} Rs cr, prior {n(fcf[1])}; PAT {n(g('net_income', 2))} -> {n(g('net_income', 1))} -> {n(g('net_income'))}")
    sh = [None if g("exceptional_items", k) is None or not g("pretax_income", k) else abs(g("exceptional_items", k) / g("pretax_income", k)) for k in (0, 1, 2)]
    kn = [x for x in sh if x is not None]
    put("rf_recurring_exceptionals", (sum(x > C.EXCEPTIONAL_SHARE for x in kn) >= 2) if len(kn) >= 2 else None,
        "unusual items / PBT, latest three years: " + ", ".join(p(x) for x in sh) + f" (flag: above {C.EXCEPTIONAL_SHARE:.0%} in two, OURS)")
    res = an["years"][fy]
    m = res["m_score"].value if "m_score" in res else None
    put("rf_beneish_flag", None if m is None else m > C.ALERT["m_cutoff"], f"M-score {'-' if m is None else f'{m:.2f}'} against the course cut-off -2.22 (S7-8)")
    z1 = res["altman_z"].value if "altman_z" in res else None
    z2 = next((x["value"] for x in models(sc, an, sec, fy) if x["id"] == "altman_z_double_prime"), None)
    hit = [z1 < 1.81] if z1 is not None else [z2 < 1.10] if z2 is not None else []
    put("rf_altman_distress_zone", hit[0] if hit else None,
        f"Altman Z {z1:.2f} (distress below 1.81)" if z1 is not None else f"Altman Z'' {z2:.2f} (distress below 1.10)" if z2 is not None else "no Altman score")
    return out


def manual_checks(sec: dict, tested: set) -> tuple[list[dict], list[dict]]:
    """(red flags to check by hand, core KPIs Yahoo does not carry) for the sector."""
    if not sec["id"]:
        return [], []
    R = registry()
    rf = [{"check": x["name"], "what to look for": x["test"], "why": x["rationale"]} for x in R["red_flags"].values()
          if x["id"] not in tested and isinstance(x["sectors"], list) and sec["id"] in x["sectors"]]
    kpi = [{"KPI": m["name"], "formula": m["formula_text"], "status": "DATA NEEDED: annual report / investor presentation"}
           for m in R["metrics"].values() if m["applicability"][sec["id"]] == "core" and m["data_availability"]["inputs_not_in_yfinance"]
           and m["category"] not in ("governance",)]
    return rf, kpi


def pack(tk: str, std: dict, analyses: dict, sec: dict) -> dict:
    """Sector block for the AI pack (display strings only)."""
    df = scorecard(tk, std, analyses, sec)
    fl = flags(std[tk], analyses[tk], sec)
    return {"sector": sec["name"], "classification": sec["how"], "confidence": sec["confidence"],
            "metrics": [{"id": r["id"], "name": r["name"], "display": r["show"], "prior_year": r["show_prior"], "peer_median": r["show_median"],
                         "vs_peers": r["vs_peers"]} for _, r in df.iterrows() if r["role"] == "core" and r["value"] is not None][:20] if len(df) else [],
            "models": [{"name": m["name"], "display": m["text"], "reading": m["zone"], "basis": m["deck"]} for m in models(std[tk], analyses[tk], sec)],
            "red_flags_triggered": [{"name": f["name"], "evidence": f["evidence"]} for f in fl if f["state"]],
            "red_flags_clear": [f["name"] for f in fl if f["state"] is False],
            "kpis_not_in_free_data": [k["KPI"] for k in manual_checks(sec, set())[1]][:10]}
