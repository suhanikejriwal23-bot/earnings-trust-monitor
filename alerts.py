"""
alerts.py - rule engine for alerts A1-A12 (Design Spec, Section 4).

Each rule returns:
  {"id", "name", "deck", "triggered": True | False | None (None = not enough data),
   "severity": "Critical" | "High" | "Watch" | None,
   "evidence": {label: number}, "verify_next": "what the analyst should check next"}
Thresholds live in config.ALERT.
"""

from __future__ import annotations

import config as C
from metrics import _nan

T = C.ALERT


def _v(an, fy, k):
    if fy is None or fy not in an["years"] or k not in an["years"][fy]:
        return None
    return an["years"][fy][k].value


def _rule(id_, name, deck, triggered, severity, evidence, verify):
    return {"id": id_, "name": name, "deck": deck, "triggered": triggered,
            "severity": severity if triggered else None, "evidence": evidence, "verify_next": verify}


def run_alerts(sc, an) -> list[dict]:
    fy = an["fy"]
    p1, p2 = sc.prior(fy, 1), sc.prior(fy, 2)
    v = sc.v
    out = []

    # A1 PAT up and CFO down, two years running
    vals = [v(f, y) if y else None for y in (fy, p1, p2) for f in ("net_income", "cfo")]
    if any(x is None or _nan(x) for x in vals):
        trig = None
    else:
        ni0, c0, ni1, c1, ni2, c2 = vals
        trig = (ni0 > ni1 and c0 < c1) and (ni1 > ni2 and c1 < c2)
    sev = "Critical" if trig and v("cfo", fy) < 0 else "High"
    out.append(_rule("A1", "PAT up, CFO down two years running", "S1-2 red flags; S5-6 Apex", trig, sev,
                     {f"PAT {y}": v("net_income", y) for y in (fy, p1, p2) if y} | {f"CFO {y}": v("cfo", y) for y in (fy, p1, p2) if y},
                     "Receivables ageing and top-customer collections (annual report trade-receivables note); "
                     "check whether revenue recognition policy changed."))

    # A2 Revenue up, DSO up > 20%
    g, dso, dso_p = _v(an, fy, "rev_growth"), _v(an, fy, "dso"), _v(an, p1, "dso")
    trig = None if None in (g, dso, dso_p) or not dso_p else (g > 0 and dso / dso_p - 1 > T["dso_jump"])
    out.append(_rule("A2", "Revenue up but debtor days up > 20%", "S1-2; Kore Digital (S3-4)", trig, "High",
                     {"revenue growth": g, f"DSO {fy}": dso, f"DSO {p1}": dso_p},
                     "Customer concentration and related-party customers (RPT note); unbilled revenue; GST-to-revenue match."))

    # A3 M-score above cut-off and (Sloan > 10% or C >= 4)
    m, sl = _v(an, fy, "m_score"), _v(an, fy, "sloan")
    c = an["years"][fy]["c_score"].extra.get("equivalent") if an["years"][fy]["c_score"].value is not None else None
    trig = None if m is None or (sl is None and c is None) else \
        (m > T["m_cutoff"] and ((sl is not None and sl > T["sloan_high"]) or (c is not None and c >= T["c_high"])))
    out.append(_rule("A3", "M-score above -2.22 with high accruals or C-score", "S7-8 Beneish, Sloan, Montier", trig, "Critical",
                     {"M-score": m, "Sloan": sl, "C-score (equiv.)": c} | (an["years"][fy]["m_score"].extra.get("components") or {}),
                     "Open the Beneish components: the largest index points to the account (DSRI receivables, "
                     "AQI capitalised costs, TATA accruals). Read the matching annual-report note."))

    # A4 CFO negative and net debt rising; runway
    cfo, nd, nd_p, cash = v("cfo", fy), _v(an, fy, "net_debt"), _v(an, p1, "net_debt"), v("cash_sti", fy)
    trig = None if _nan(cfo) or nd is None or nd_p is None else (cfo < 0 and nd > nd_p)
    runway = (cash / (-cfo / 12)) if (trig and not _nan(cash) and cfo < 0) else None
    out.append(_rule("A4", "Negative CFO with rising net debt", "S1-2; S3-4 burn and runway; S5-6 Byju's", trig, "Critical",
                     {"CFO": cfo, f"net debt {fy}": nd, f"net debt {p1}": nd_p, "cash runway (months)": runway},
                     "Debt maturity profile and undrawn limits (borrowings note); any equity raise approved in NSE announcements."))

    # A5 Pledge > 25% or up > 5pp q-o-q
    pl, plc = _v(an, fy, "pledge_pct"), _v(an, fy, "pledge_change")
    hi = pl is not None and pl > T["pledge_high_pct"]
    jump = plc is not None and plc > T["pledge_jump_pp"]
    trig = None if pl is None and plc is None else (hi or jump)
    out.append(_rule("A5", "Promoter pledge high or rising fast", "ZEEL (S1-2); S11-12 BVS, CPS", trig,
                     "Critical" if (hi and jump) else "High", {"pledge % of promoter": pl, "change q-o-q (pp)": plc},
                     "Lender and purpose of pledge (SAST disclosures); margin-call price levels; promoter group debt."))

    # A6 Inventory build-up
    dio, dio_p = _v(an, fy, "dio"), _v(an, p1, "dio")
    inv, inv_p, rev, rev_p = v("inventory", fy), v("inventory", p1) if p1 else None, v("revenue", fy), v("revenue", p1) if p1 else None
    if None in (dio, dio_p) or any(x is None or _nan(x) for x in (inv, inv_p, rev, rev_p)) or not (dio_p and inv_p and rev_p):
        trig = None
    else:
        trig = dio / dio_p - 1 > T["dio_jump"] and (inv / inv_p) > (rev / rev_p)
    out.append(_rule("A6", "Inventory build-up", "S1-2; REM overproduction (S9-10)", trig, "High",
                     {f"DIO {fy}": dio, f"DIO {p1}": dio_p, "inventory growth": (inv / inv_p - 1) if trig is not None else None,
                      "revenue growth": (rev / rev_p - 1) if trig is not None else None},
                     "Inventory note: raw material vs finished goods split, write-downs, order book cover."))

    # A7 Asset growth > 10% and ROIIC below cost of debt
    ta, ta_p = v("total_assets", fy), v("total_assets", p1) if p1 else None
    ro, kd = _v(an, fy, "roiic"), _v(an, fy, "cost_of_debt")
    trig = None if ro is None or kd is None or _nan(ta) or not ta_p or _nan(ta_p) else \
        ((ta / ta_p - 1) > T["ta_growth"] and ro < kd)
    out.append(_rule("A7", "Fast asset growth earning below cost of debt", "S7-8 ROIIC example; Montier test 6", trig, "High",
                     {"asset growth": (ta / ta_p - 1) if ta_p and not _nan(ta_p) and not _nan(ta) else None, "ROIIC": ro, "cost of debt": kd},
                     "Capex note: projects not yet commissioned (CWIP), capitalised borrowing cost, intangibles capitalised."))

    # A8 Growth above SGR with debt growing faster than revenue
    gap = _v(an, fy, "sgr_gap")
    d, d_p = v("total_debt", fy), v("total_debt", p1) if p1 else None
    dg = (d / d_p - 1) if (not _nan(d) and d_p and not _nan(d_p) and d_p > 0) else None
    trig = None if gap is None or dg is None or g is None else (gap > T["sgr_excess_pp"] and dg > g)
    out.append(_rule("A8", "Growth beyond SGR funded by debt", "S11-12 SGR; S1-2 excess debt growth", trig, "High",
                     {"growth above SGR (pp)": gap, "debt growth": dg, "revenue growth": g},
                     "Funding plan: board approvals for QIP / preferential issue (NSE announcements); covenant headroom."))

    # A9 Other income / unusual items large relative to PBT
    oi, un, pbt = v("other_income", fy), v("unusual_items", fy), v("pbt", fy)
    if _nan(pbt) or pbt <= 0 or (_nan(oi) and _nan(un)):
        trig = None
    else:
        trig = ((not _nan(oi) and oi / pbt > T["other_income_share"]) or (not _nan(un) and abs(un) / pbt > T["unusual_share"]))
    op, op_p = v("operating_income", fy), v("operating_income", p1) if p1 else None
    core_fell = not _nan(op) and op_p is not None and not _nan(op_p) and op < op_p
    out.append(_rule("A9", "Other income or one-offs propping up profit", "Classification shifting (S3-4, S11-12); S1-2",
                     trig, "High" if core_fell else "Watch",
                     {"other income / PBT": (oi / pbt) if (trig is not None and not _nan(oi)) else None,
                      "unusual / PBT": (abs(un) / pbt) if (trig is not None and not _nan(un)) else None,
                      "core operating profit fell": core_fell},
                     "Other-income note: treasury income vs one-offs; segment results; any expense moved below EBIT."))

    # A10 P/OCF > P/E and P/E above peer median
    L = an["latest"]
    pe_r, pocf_r = L.get("pe") or L.get("pe_fy"), L.get("pocf") or L.get("pocf_fy")   # past years: FY-end prices
    pe, pocf = (pe_r.value if pe_r else None), (pocf_r.value if pocf_r else None)
    pe_med = (an.get("peer") or {}).get("pe_median")
    cfo_lt_pat = (not _nan(v("cfo", fy)) and not _nan(v("net_income", fy)) and v("cfo", fy) < v("net_income", fy))
    trig = None if pe is None or pe_med is None else ((pocf is None and cfo_lt_pat) or (pocf is not None and pocf > pe)) and pe > pe_med
    out.append(_rule("A10", "Paying a premium for profit that is not cash", "S11-12, S15-16 P/OCF vs P/E", trig, "High",
                     {"P/E": pe, "P/OCF": pocf, "peer median P/E": pe_med},
                     "Bridge PAT to CFO for the year (cash-flow statement): which working-capital line absorbed the cash."))

    # A11 Distress
    z, o = _v(an, fy, "altman_z"), _v(an, fy, "ohlson_p")
    trig = None if z is None and o is None else ((z is not None and z < T["z_distress"]) or (o is not None and o > T["o_prob"]))
    out.append(_rule("A11", "Distress zone", "S7-8 Altman Z; S9-10 Ohlson O", trig, "Critical",
                     {"Altman Z": z, "Ohlson P": o},
                     "Debt maturities within 12 months vs cash + undrawn lines; credit-rating actions (CRISIL/ICRA/CARE)."))

    # A12 Governance events from NSE announcements
    ge = an["years"][fy]["gov_events"]
    lvl = ge.value
    trig = None if lvl is None else lvl > 0
    out.append(_rule("A12", "Audit or disclosure event", "S9-10 audit opinions; S11-12 auditor traits", trig,
                     "Critical" if lvl == 2 else "High", {"level (1 high, 2 critical)": lvl,
                                                          "matches": "; ".join(ge.extra.get("matches", [])[:3])},
                     "Read the filing itself; for a restatement, compare restated vs first-reported figures line by line."))
    allowed = sc.scope.get("alerts")           # sector gate (universe.py): None = every rule applies
    if allowed is not None:
        for a in out:
            if a["id"] not in allowed:
                a.update(triggered=None, severity=None, evidence={}, not_applicable=True)
    return out
