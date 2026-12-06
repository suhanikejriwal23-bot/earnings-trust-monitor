"""
scores.py - forensic scores (M, C, F, Z, O, Benford) and the Earnings Trust Score (ETS).

Every score returns a metrics.Result with its inputs and an Excel template, so the export
can rebuild it in a live cell. analyse_universe() runs the whole pipeline:
metrics for every year -> scores -> ETS -> peer context -> knock-outs -> action -> alerts.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

import config as C
import metrics as M
from metrics import Result, _inp, _make, _nan


# ===========================================================================
# Pure formulas (deck-check targets)
# ===========================================================================
def beneish_m(dsri, gmi, aqi, sgi, depi, sgai, tata, lvgi):
    """Beneish M-score (S7-8):
    M = -4.84 + 0.92 DSRI + 0.528 GMI + 0.404 AQI + 0.892 SGI + 0.115 DEPI - 0.172 SGAI + 4.679 TATA - 0.327 LVGI.
    M > -2.22 -> likely manipulator (course cut-off). Not for banks or insurers."""
    return (-4.84 + 0.92 * dsri + 0.528 * gmi + 0.404 * aqi + 0.892 * sgi + 0.115 * depi
            - 0.172 * sgai + 4.679 * tata - 0.327 * lvgi)


def altman_z(x1, x2, x3, x4, x5):
    """Altman Z, listed manufacturing (S7-8): 1.2 X1 + 1.4 X2 + 3.3 X3 + 0.6 X4 + 1.0 X5.
    X1 WC/TA, X2 RE/TA, X3 EBIT/TA, X4 MVE/TL, X5 Sales/TA. Safe > 2.99, grey 1.81-2.99, distress < 1.81."""
    return 1.2 * x1 + 1.4 * x2 + 3.3 * x3 + 0.6 * x4 + 1.0 * x5


def ohlson_t(ta, gnp, tl, wc, cl, ca, ni, ni_p, ffo):
    """Ohlson O-score T (S9-10), natural log:
    T = -1.32 - 0.407 ln(TA/GNP) + 6.03 TL/TA - 1.43 WC/TA + 0.0757 CL/CA - 1.72 X - 2.37 NI/TA
        - 1.83 FFO/TL + 0.285 Y - 0.521 (NI_t - NI_t-1)/(|NI_t| + |NI_t-1|)
    X = 1 if TL > TA; Y = 1 if net loss in both years. P = e^T/(1+e^T); P > 0.5 = default within 2 years."""
    x = 1 if tl > ta else 0
    y = 1 if (ni < 0 and ni_p < 0) else 0
    chg = (ni - ni_p) / (abs(ni) + abs(ni_p)) if (abs(ni) + abs(ni_p)) else 0.0
    return (-1.32 - 0.407 * math.log(ta / gnp) + 6.03 * tl / ta - 1.43 * wc / ta + 0.0757 * cl / ca
            - 1.72 * x - 2.37 * ni / ta - 1.83 * ffo / tl + 0.285 * y - 0.521 * chg)


def benford(numbers):
    """Benford first-digit test with KS (S9-10).
    Expected P(d) = log10(1 + 1/d); KS = max |cumulative actual - cumulative expected|;
    cut-off = 1.36 / sqrt(n); KS > cut-off -> anomaly (points where to look; not proof)."""
    digits = [int(f"{abs(x):e}"[0]) for x in numbers if x and math.isfinite(x) and abs(x) > 0]
    n = len(digits)
    rows, cum_a, cum_e, ks = [], 0.0, 0.0, 0.0
    for d in range(1, 10):
        a = digits.count(d) / n if n else 0.0
        e = math.log10(1 + 1 / d)
        cum_a += a
        cum_e += e
        ks = max(ks, abs(cum_a - cum_e))
        rows.append({"digit": d, "count": digits.count(d), "actual": a, "expected": e,
                     "cum_actual": cum_a, "cum_expected": cum_e, "abs_cum_diff": abs(cum_a - cum_e)})
    cutoff = 1.36 / math.sqrt(n) if n else float("nan")
    return {"n": n, "ks": ks, "cutoff": cutoff, "table": pd.DataFrame(rows)}


# ===========================================================================
# Company wrappers
# ===========================================================================
_B_FIELDS = [("receivables", "rec"), ("revenue", "sales"), ("cogs", "cogs"), ("current_assets", "ca"),
             ("net_ppe", "ppe"), ("securities", "sec"), ("total_assets", "ta"), ("da", "dep"),
             ("sga", "sga"), ("current_liab", "cl"), ("lt_debt", "ltd")]
_B_COMP = {
    "dsri": ("({rec}/{sales})/({rec_p}/{sales_p})", "Days Sales in Receivables Index"),
    "gmi":  ("(({sales_p}-{cogs_p})/{sales_p})/(({sales}-{cogs})/{sales})", "Gross Margin Index"),
    "aqi":  ("(1-({ca}+{ppe}+{sec})/{ta})/(1-({ca_p}+{ppe_p}+{sec_p})/{ta_p})", "Asset Quality Index"),
    "sgi":  ("{sales}/{sales_p}", "Sales Growth Index"),
    "depi": ("({dep_p}/({ppe_p}+{dep_p}))/({dep}/({ppe}+{dep}))", "Depreciation Index"),
    "sgai": ("({sga}/{sales})/({sga_p}/{sales_p})", "SG&A Index"),
    "lvgi": ("(({cl}+{ltd})/{ta})/(({cl_p}+{ltd_p})/{ta_p})", "Leverage Index"),
    "tata": ("({nico}-{cfo})/{ta}", "Total Accruals to Total Assets"),
}


def _aqi(d):
    """AQI with a guard: the soft-asset share 1 - (CA + PPE + Sec)/TA must be positive in both years,
    otherwise the ratio flips sign and means nothing (raise -> status n.m., M-score n.m.)."""
    cur = 1 - (d["ca"] + d["ppe"] + d["sec"]) / d["ta"]
    pri = 1 - (d["ca_p"] + d["ppe_p"] + d["sec_p"]) / d["ta_p"]
    if cur <= 0 or pri <= 0:
        raise ZeroDivisionError("AQI soft-asset share <= 0")
    return cur / pri


def _bcomp(k):
    return {
        "dsri": lambda d: (d["rec"] / d["sales"]) / (d["rec_p"] / d["sales_p"]),
        "gmi": lambda d: ((d["sales_p"] - d["cogs_p"]) / d["sales_p"]) / ((d["sales"] - d["cogs"]) / d["sales"]),
        "aqi": _aqi,
        "sgi": lambda d: d["sales"] / d["sales_p"],
        "depi": lambda d: (d["dep_p"] / (d["ppe_p"] + d["dep_p"])) / (d["dep"] / (d["ppe"] + d["dep"])),
        "sgai": lambda d: (d["sga"] / d["sales"]) / (d["sga_p"] / d["sales_p"]),
        "lvgi": lambda d: ((d["cl"] + d["ltd"]) / d["ta"]) / ((d["cl_p"] + d["ltd_p"]) / d["ta_p"]),
        "tata": lambda d: (d["nico"] - d["cfo"]) / d["ta"],
    }[k]


def s_beneish(sc, fy):
    """Beneish M-score (S7-8) with its 8 components. Returns (M Result, {component: Result})."""
    p = sc.prior(fy)
    inps = []
    for f, a in _B_FIELDS:
        absv = f in ("cogs", "da")
        inps.append(_inp(sc, f, fy, a, absval=absv))
        inps.append(_inp(sc, f, p, f"{a}_p", absval=absv))
    inps += [_inp(sc, "ni_cont", fy, "nico"), _inp(sc, "cfo", fy, "cfo")]
    comps = {}
    for k, (tmpl, name) in _B_COMP.items():
        need = sorted(set(x.strip("{}") for x in __import__("re").findall(r"\{[a-z_]+\}", tmpl)))
        sub = [i for i in inps if i[0] in need]
        comps[k] = _make(f"beneish_{k}", f"Beneish {k.upper()}", sc, fy, "x", name, "S7-8 Beneish M-score",
                         sub, lambda **d: _bcomp(k)(d), "=" + tmpl)
    excel = ("=-4.84+0.92*" + _B_COMP["dsri"][0] + "+0.528*" + _B_COMP["gmi"][0] + "+0.404*" + _B_COMP["aqi"][0]
             + "+0.892*" + _B_COMP["sgi"][0] + "+0.115*" + _B_COMP["depi"][0] + "-0.172*" + _B_COMP["sgai"][0]
             + "+4.679*" + _B_COMP["tata"][0] + "-0.327*" + _B_COMP["lvgi"][0])
    note = "; ".join(f"{k}: {sc.src(f, fy)}" for f, k in (("securities", "sec"), ("sga", "sga"))
                     if sc.code.get((f, fy)) in ("A", "D"))
    m = _make("m_score", "Beneish M-score", sc, fy, "score", "-4.84 + 0.92 DSRI + ... - 0.327 LVGI (8 variables)",
              "S7-8 Beneish M-score (> -2.22 = likely manipulator)", inps,
              lambda **d: beneish_m(*(_bcomp(k)(d) for k in ("dsri", "gmi", "aqi", "sgi", "depi", "sgai", "tata", "lvgi"))),
              excel, note)
    m.extra["components"] = {k: r.value for k, r in comps.items()}
    return m, comps


def s_montier(sc, fy):
    """Montier C-score (S7-8), 0-6, one point each:
    1 growing divergence NI vs CFO: (NI-CFO)_t > (NI-CFO)_t-1
    2 receivable days up            3 inventory days up
    4 other current assets up (literal deck test; config.MONTIER_OCA_SCALED switches to % of revenue)
    5 depreciation / gross PPE down 6 total-asset growth > 10%
    Untestable items are reported; scoring uses points x 6 / testable (spec 7b)."""
    p = sc.prior(fy)
    v = sc.v
    tests, inputs = [], {}

    def add(name, ok, used):
        tests.append((name, ok))
        for k, (val, src) in used.items():
            inputs[k] = {"value": val, "source": src}

    def pair(f, y, a):
        return a, v(f, y), sc.src(f, y)

    if p is None:
        return Result("c_score", "Montier C-score", sc.ticker, fy, None, "points", "6 binary tests", "S7-8 Montier C-score",
                      status="missing", note="DATA NEEDED: prior year")
    ni, cfo, ni_p, cfo_p = v("net_income", fy), v("cfo", fy), v("net_income", p), v("cfo", p)
    add("1 NI-CFO gap widening", None if any(map(_nan, (ni, cfo, ni_p, cfo_p))) else (ni - cfo) > (ni_p - cfo_p),
        {"ni": (ni, sc.src("net_income", fy)), "cfo": (cfo, sc.src("cfo", fy)),
         "ni_p": (ni_p, sc.src("net_income", p)), "cfo_p": (cfo_p, sc.src("cfo", p))})

    def dd(bal, flow, y):
        b, f = v(bal, y), v(flow, y)
        return None if _nan(b) or _nan(f) or f == 0 else b / abs(f) * 365
    dso, dso_p = dd("receivables", "revenue", fy), dd("receivables", "revenue", p)
    add("2 receivable days up", None if dso is None or dso_p is None else dso > dso_p,
        {"dso": (dso, "receivables/revenue x 365"), "dso_p": (dso_p, "prior year")})
    dio, dio_p = dd("inventory", "cogs", fy), dd("inventory", "cogs", p)
    add("3 inventory days up", None if dio is None or dio_p is None else dio > dio_p,
        {"dio": (dio, "inventory/COGS x 365"), "dio_p": (dio_p, "prior year")})
    oca, oca_p, rev, rev_p = v("other_ca", fy), v("other_ca", p), v("revenue", fy), v("revenue", p)
    if C.MONTIER_OCA_SCALED:
        ok = None if any(map(_nan, (oca, oca_p, rev, rev_p))) else (oca / rev) > (oca_p / rev_p)
        lab = "4 other current assets / revenue up (beyond course: Montier original)"
    else:
        ok = None if _nan(oca) or _nan(oca_p) else oca > oca_p
        lab = "4 other current assets up (deck wording)"
    add(lab, ok, {"oca": (oca, sc.src("other_ca", fy)), "oca_p": (oca_p, sc.src("other_ca", p))})
    dep, dep_p, g, g_p = abs(v("da", fy)), abs(v("da", p)), v("gross_ppe", fy), v("gross_ppe", p)
    add("5 depreciation / gross PPE down", None if any(map(_nan, (dep, dep_p, g, g_p))) or 0 in (g, g_p)
        else (dep / g) < (dep_p / g_p),
        {"dep": (dep, sc.src("da", fy)), "gross_ppe": (g, sc.src("gross_ppe", fy)),
         "dep_p": (dep_p, sc.src("da", p)), "gross_ppe_p": (g_p, sc.src("gross_ppe", p))})
    ta, ta_p = v("total_assets", fy), v("total_assets", p)
    add("6 total-asset growth > 10%", None if _nan(ta) or _nan(ta_p) else (ta / ta_p - 1) > 0.10,
        {"ta": (ta, sc.src("total_assets", fy)), "ta_p": (ta_p, sc.src("total_assets", p))})

    testable = [t for t in tests if t[1] is not None]
    pts = sum(1 for t in testable if t[1])
    r = Result("c_score", "Montier C-score", sc.ticker, fy, float(pts) if testable else None, "points",
               "sum of 6 binary tests", "S7-8 Montier C-score", inputs)
    r.extra = {"tests": tests, "testable": len(testable),
               "equivalent": pts * 6 / len(testable) if testable else None}
    if not testable:
        r.status, r.note = "missing", "no test computable"
    elif len(testable) < 6:
        r.note = f"{len(testable)} of 6 testable; scored on {pts}/{len(testable)} x 6"
    return r


def s_piotroski(sc, fy):
    """Piotroski F-score (S7-8), 0-9: NI>0; ROA>0; CFO>0; CFO>NI; lower LT debt; higher current ratio;
    no new shares; higher gross margin; higher asset turnover. 0-3 weak, 4-6 stable, 7-9 strong.
    ROA = NI / avg TA (S11-12 slide); asset turnover = revenue / TA (year-end, OURS for coverage).
    Debt-free both years earns the leverage point (OURS)."""
    p = sc.prior(fy)
    v = sc.v
    if p is None:
        return Result("f_score", "Piotroski F-score", sc.ticker, fy, None, "points", "9 binary tests",
                      "S7-8 Piotroski F-score", status="missing", note="DATA NEEDED: prior year")
    g = lambda f, y=fy: v(f, y)  # noqa: E731
    tests = []

    def t(name, cond_inputs, fn):
        vals = cond_inputs
        tests.append((name, None if any(_nan(x) for x in vals) else bool(fn(*vals))))

    t("1 NI > 0", [g("net_income")], lambda a: a > 0)
    t("2 ROA > 0", [g("net_income"), g("total_assets"), g("total_assets", p)], lambda a, b, c: a / ((b + c) / 2) > 0)
    t("3 CFO > 0", [g("cfo")], lambda a: a > 0)
    t("4 CFO > NI", [g("cfo"), g("net_income")], lambda a, b: a > b)
    t("5 LT debt lower", [g("lt_debt"), g("lt_debt", p)], lambda a, b: (a < b) or (a == 0 and b == 0))
    t("6 current ratio higher", [g("current_assets"), g("current_liab"), g("current_assets", p), g("current_liab", p)],
      lambda a, b, c, d: a / b > c / d)
    sh, sh_p = g("shares"), g("shares", p)
    if not (_nan(sh) or _nan(sh_p)):
        t("7 no new shares", [sh, sh_p], lambda a, b: a <= b)
    else:
        t("7 no new shares (equity issued)", [g("equity_issued")], lambda a: abs(a) == 0)
    t("8 gross margin higher", [g("revenue"), g("cogs"), g("revenue", p), g("cogs", p)],
      lambda a, b, c, d: (a - abs(b)) / a > (c - abs(d)) / c)
    t("9 asset turnover higher", [g("revenue"), g("total_assets"), g("revenue", p), g("total_assets", p)],
      lambda a, b, c, d: a / b > c / d)
    testable = [x for x in tests if x[1] is not None]
    pts = sum(1 for x in testable if x[1])
    ins = {f"{f}_{y}": {"value": v(f, y), "source": sc.src(f, y)} for y in (fy, p)
           for f in ("net_income", "cfo", "total_assets", "lt_debt", "current_assets", "current_liab",
                     "shares", "revenue", "cogs")}
    r = Result("f_score", "Piotroski F-score", sc.ticker, fy, float(pts) if testable else None, "points",
               "sum of 9 binary tests", "S7-8 Piotroski F-score", ins)
    r.extra = {"tests": tests, "testable": len(testable), "equivalent": pts * 9 / len(testable) if testable else None}
    if len(testable) < 9:
        r.note = f"{len(testable)} of 9 testable"
    return r


def s_altman(sc, fy):
    """Altman Z for listed manufacturers (S7-8), FY-end market value of equity."""
    mve = sc.market.get("mcap_fy_end", {}).get(fy, np.nan)
    inps = [_inp(sc, "current_assets", fy, "ca"), _inp(sc, "current_liab", fy, "cl"), _inp(sc, "retained", fy, "re"),
            _inp(sc, "ebit", fy, "ebit"), _inp(sc, "total_assets", fy, "ta"),
            ("mve", mve, f"FY-end close x shares ({sc.market.get('price_fy_end_date', {}).get(fy)})"),
            _inp(sc, "total_liab", fy, "tl"), _inp(sc, "revenue", fy, "sales")]
    note = "RE = other-equity proxy" if sc.code.get(("retained", fy)) == "D" else ""
    return _make("altman_z", "Altman Z (listed manufacturing)", sc, fy, "score",
                 "1.2 WC/TA + 1.4 RE/TA + 3.3 EBIT/TA + 0.6 MVE/TL + 1.0 Sales/TA", "S7-8 Altman Z", inps,
                 lambda ca, cl, re, ebit, ta, mve, tl, sales: altman_z((ca - cl) / ta, re / ta, ebit / ta, mve / tl, sales / ta),
                 "=1.2*({ca}-{cl})/{ta}+1.4*{re}/{ta}+3.3*{ebit}/{ta}+0.6*{mve}/{tl}+1*{sales}/{ta}", note)


def s_ohlson(sc, fy, deflator):
    """Ohlson O-score (S9-10). deflator = (value, source) for the GNP price index substitute
    (World Bank India GDP deflator: beyond course adaptation). Returns (T Result, probability Result)."""
    p = sc.prior(fy)
    ffo = M.m_ffo(sc, fy)
    gnp, gsrc = deflator
    inps = [_inp(sc, "total_assets", fy, "ta"), ("gnp", gnp, gsrc), _inp(sc, "total_liab", fy, "tl"),
            _inp(sc, "current_assets", fy, "ca"), _inp(sc, "current_liab", fy, "cl"),
            _inp(sc, "net_income", fy, "ni"), _inp(sc, "net_income", p, "ni_p"),
            ("ffo", ffo.value if ffo.value is not None else np.nan, f"metric ffo ({ffo.note or 'NI + D&A +/- sale adj.'})")]
    t = _make("ohlson_t", "Ohlson O-score (T)", sc, fy, "score", "9-factor logit (deck coefficients)", "S9-10 Ohlson O-score",
              inps, lambda ta, gnp, tl, ca, cl, ni, ni_p, ffo: ohlson_t(ta, gnp, tl, ca - cl, cl, ca, ni, ni_p, ffo),
              "=-1.32-0.407*LN({ta}/{gnp})+6.03*{tl}/{ta}-1.43*({ca}-{cl})/{ta}+0.0757*{cl}/{ca}"
              "-1.72*IF({tl}>{ta},1,0)-2.37*{ni}/{ta}-1.83*{ffo}/{tl}+0.285*IF(AND({ni}<0,{ni_p}<0),1,0)"
              "-0.521*({ni}-{ni_p})/(ABS({ni})+ABS({ni_p}))",
              "size term uses TA (Rs cr) / India GDP deflator: beyond course adaptation")
    pr = Result("ohlson_p", "Ohlson distress probability", sc.ticker, fy, None, "%", "e^T / (1 + e^T)",
                "S9-10 Ohlson (P > 0.5 = default within 2 years)",
                {"t": {"value": t.value, "source": "metric ohlson_t"}}, "=EXP({t})/(1+EXP({t}))")
    if t.value is None:
        pr.status, pr.note = t.status, t.note
    else:
        pr.value = M.ohlson_prob(t.value)
    return t, pr


def s_benford(sc, fy):
    """Benford first-digit + KS on every number in the raw statements (S9-10)."""
    b = benford(sc.benford_numbers)
    r = Result("benford", "Benford KS", sc.ticker, fy, b["ks"] if b["n"] else None, "KS", "max |cum actual - cum expected|",
               "S9-10 Benford's Law (cut-off 1.36/sqrt n)",
               {"n": {"value": b["n"], "source": "all non-zero numbers in raw annual IS/BS/CF + quarterly IS (deduplicated per period)"},
                "cutoff": {"value": b["cutoff"], "source": "1.36 / sqrt(n)"}})
    r.extra = {"table": b["table"], "ratio": (b["ks"] / b["cutoff"]) if b["n"] else None}
    if b["n"] < 100:
        r.status, r.value = "missing", None
        r.note = f"too few numbers (n={b['n']}); no pointer"
    else:
        r.note = "pointer only: where to look, not proof (S9-10)"
    return r


# ===========================================================================
# Earnings Trust Score
# ===========================================================================
def band_points(metric_id, value, bands=None):
    for op, bound, pts in (bands or C.BANDS)[metric_id]:
        if op == "else" or (op == "le" and value <= bound) or (op == "lt" and value < bound) \
                or (op == "ge" and value >= bound) or (op == "gt" and value > bound):
            return pts
    return None


def _roiic_points(roiic, roic, kd):
    if roiic >= roic:
        return 100
    if kd is None:                      # debt-free: no cost-of-debt hurdle
        return 60 if roiic >= 0 else 0
    if roiic >= kd:
        return 60
    return 25 if roiic >= 0 else 0


def apply_scope(sc, res: dict) -> dict:
    """Blank every metric whose applicability to this company is not established (universe.scope_for). N/A, never 0."""
    if sc.scope:
        import universe as U
        for mid, r in res.items():
            why = U.blocked_reason(sc.scope, mid)
            if why:
                r.value, r.status, r.note, r.inputs, r.extra = None, "N/A", why, {}, {}
    return res


def ets(res: dict, pillar_weights: dict | None = None, bands: dict | None = None, unrated: str | None = None) -> dict:
    """Earnings Trust Score (Design Spec 3). res = {metric_id: Result} for one company-year.
    Pillar score = weighted mean of available metric points; ETS = weighted mean of available pillars.
    Coverage = share of total weight with data. Coverage < 70% -> provisional (Add blocked)."""
    val = lambda k: (res.get(k).value if res.get(k) is not None else None)  # noqa: E731
    pw = pillar_weights or C.PILLAR_WEIGHTS
    band_points_ = lambda m, v: band_points(m, v, bands)  # noqa: E731
    rows = []

    def put(mid, raw, pts, how=""):
        pil, w = C.METRIC_WEIGHTS[mid]
        rows.append({"metric": mid, "pillar": pil, "weight_in_pillar": w, "value": raw, "points": pts, "note": how})

    for mid in ("sloan", "cf_accrual", "cce", "cfo_pat_3y", "m_score", "altman_z", "ohlson_p", "pledge_pct",
                "pledge_change", "promoter_change"):
        x = val(mid)
        put(mid, x, band_points_(mid, x) if x is not None else None)
    c = res.get("c_score")
    ceq = c.extra.get("equivalent") if c is not None and c.value is not None else None
    put("c_score", ceq, band_points_("c_score", round(ceq)) if ceq is not None else None,
        c.note if c is not None else "")
    put("dsri", val("beneish_dsri"), band_points_("dsri", val("beneish_dsri")) if val("beneish_dsri") is not None else None)
    b = res.get("benford")
    ratio = b.extra.get("ratio") if b is not None and b.value is not None else None
    put("benford", ratio, band_points_("benford", ratio) if ratio is not None else None, "value = KS / cut-off")
    ro, roic, kd = val("roiic"), val("roic"), val("cost_of_debt")
    put("roiic", ro, _roiic_points(ro, roic, kd) if (ro is not None and roic is not None) else None,
        "vs ROIC and cost of debt")
    put("roic_vs_kd", (roic / kd) if (roic is not None and kd) else None,
        band_points_("roic_vs_kd", roic / kd) if (roic is not None and kd) else None,
        "debt-free: not meaningful" if kd is None else "value = ROIC / cost of debt")
    put("sgr_gap", val("sgr_gap"), band_points_("sgr_gap", val("sgr_gap")) if val("sgr_gap") is not None else None)
    f = res.get("f_score")
    feq = f.extra.get("equivalent") if f is not None and f.value is not None else None
    put("f_score", feq, band_points_("f_score", round(feq)) if feq is not None else None, f.note if f is not None else "")
    g = val("gov_events")
    put("gov_events", g, {0.0: 100, 1.0: 30, 2.0: 0}.get(g) if g is not None else None, "0 none, 1 high, 2 critical")

    df = pd.DataFrame(rows)
    pillars, total_cov = {}, 0.0
    wsum = sum(pw.values()) or 1
    for pil, w in pw.items():
        sub = df[df["pillar"] == pil]
        avail = sub[sub["points"].notna()]
        share = avail["weight_in_pillar"].sum() / sub["weight_in_pillar"].sum()
        score = (avail["points"] * avail["weight_in_pillar"]).sum() / avail["weight_in_pillar"].sum() if len(avail) else None
        ok = share >= C.PILLAR_MIN_METRIC_SHARE and score is not None
        pillars[pil] = {"name": C.PILLAR_NAMES[pil], "weight": w, "score": score if ok else None,
                        "metric_share": share, "status": "ok" if ok else "insufficient data"}
        total_cov += w * share / wsum
    used = {p: d for p, d in pillars.items() if d["score"] is not None and d["weight"] > 0}
    score = (sum(d["weight"] * d["score"] for d in used.values()) / sum(d["weight"] for d in used.values())) if used else None
    out = {"ets": score, "coverage": total_cov, "provisional": total_cov < C.COVERAGE_MIN_FOR_ADD,
           "pillars": pillars, "metrics": df}
    if unrated:             # outside the validated case study: no score, no points (universe.py)
        for d in pillars.values():
            d["score"], d["status"] = None, "not rated"
        out.update(ets=None, provisional=True, unrated=unrated, metrics=df.assign(points=np.nan))
    return out


# ===========================================================================
# Pipeline
# ===========================================================================
def analysis_year(sc) -> str | None:
    """Latest FY with revenue, PAT, CFO and total assets all present (CFO not required where CFO metrics are N/A)."""
    need = ("revenue", "net_income", "total_assets") if sc.scope.get("only") else ("revenue", "net_income", "cfo", "total_assets")
    for fy in sc.years:
        if all(not _nan(sc.v(f, fy)) for f in need):
            return fy
    return None


def compute_year(sc, fy, deflator, asof=None) -> dict:
    """Every spec metric and score for one company-year. Returns {id: Result}."""
    r = {}
    for fn in (M.m_sloan, M.m_noa, M.m_bs_accrual, M.m_cf_accrual, M.m_cce, M.m_cfo_pat_3y, M.m_ccc,
               M.m_roic, M.m_roiic, M.m_cost_of_debt, M.m_sgr, M.m_revenue_growth, M.m_eps, M.m_eps_cagr,
               M.m_ffo, M.m_net_debt, M.m_life_cycle, M.m_dscr):
        x = fn(sc, fy)
        r[x.id] = x
    for k in ("dso", "dio", "dpo"):
        r[k] = M.m_days(sc, fy, k)
    r["sgr_gap"] = M.m_sgr_gap(sc, fy, r["sgr"], r["rev_growth"])
    m, comps = s_beneish(sc, fy)
    r["m_score"] = m
    r.update({f"beneish_{k}": v for k, v in comps.items()})
    r["c_score"] = s_montier(sc, fy)
    r["f_score"] = s_piotroski(sc, fy)
    r["altman_z"] = s_altman(sc, fy)
    t, pr = s_ohlson(sc, fy, deflator)
    r["ohlson_t"], r["ohlson_p"] = t, pr
    r["benford"] = s_benford(sc, fy)
    asof = asof if asof is not None else (None if fy == analysis_year(sc) else sc.fy_end.get(fy))
    for x in M.m_pledge(sc, fy, asof):
        r[x.id] = x
    r["gov_events"] = M.m_gov_events(sc, fy, asof)
    pe_fy, pocf_fy = M.m_valuation(sc, fy, live=False)
    r[pe_fy.id], r[pocf_fy.id] = pe_fy, pocf_fy
    return apply_scope(sc, r)


def analyse_company(sc, deflator_fn) -> dict:
    fy = analysis_year(sc)
    out = {"ticker": sc.ticker, "name": sc.name, "fy": fy, "years": {}, "ets_by_year": {}}
    if fy is None:
        out["error"] = "no year with revenue, PAT, CFO and total assets"
        return out
    for y in sc.years:
        out["years"][y] = compute_year(sc, y, deflator_fn(y))
        out["ets_by_year"][y] = ets(out["years"][y], unrated=sc.scope.get("unrated"))
    cur = out["years"][fy]
    pe, pocf = M.m_valuation(sc, fy, live=True)
    cur["pe"], cur["pocf"] = pe, pocf
    cur["cv_pe"] = M.m_cash_verified_pe(sc, fy, cur["cfo_pat_3y"])
    cur["peg"] = M.m_peg(sc, fy, pe, cur["eps_cagr"])
    for x in M.m_multiples(sc, fy):
        cur[x.id] = x
    apply_scope(sc, cur)
    out["latest"] = cur
    out["ets"] = out["ets_by_year"][fy]
    return out


def knockouts(sc, an) -> list[dict]:
    """K1-K4 (Design Spec 3). Any one -> Exit regardless of ETS. None for a company that is not rated."""
    if sc.scope.get("unrated"):
        return []
    fy, cur = an["fy"], an["latest"]
    v = lambda k: cur[k].value if k in cur else None  # noqa: E731
    ks = []
    m, c = v("m_score"), cur["c_score"].extra.get("equivalent") if cur["c_score"].value is not None else None
    if m is not None and c is not None and m > C.ALERT["m_cutoff"] and c >= C.ALERT["c_high"]:
        ks.append({"id": "K1", "why": f"M-score {m:.2f} > -2.22 and C-score {c:.1f} >= 4 (S7-8)"})
    o, z, f = v("ohlson_p"), v("altman_z"), cur["f_score"].extra.get("equivalent") if cur["f_score"].value is not None else None
    ohlson_hit = o is not None and o > C.ALERT["o_prob"]
    if ohlson_hit and C.K2_REQUIRE_ALTMAN_CONFIRM:
        # OURS: Ohlson needs Altman to agree (Z below the safe zone). Missing Z -> Ohlson stands alone.
        ohlson_hit = z is None or z < C.K2_ALTMAN_SAFE
    if ohlson_hit or (z is not None and f is not None and z < C.ALERT["z_distress"] and f <= 3):
        rule = " (Ohlson counted only with Z < 2.99, OURS)" if C.K2_REQUIRE_ALTMAN_CONFIRM else ""
        ks.append({"id": "K2", "why": f"Ohlson P {o if o is None else round(o, 3)}, Altman Z {z if z is None else round(z, 2)}, F {f} (S7-8, S9-10){rule}"})
    if v("gov_events") == 2.0:
        ks.append({"id": "K3", "why": "auditor resignation or modified audit opinion: " + "; ".join(cur["gov_events"].extra.get("matches", [])[:2])})
    p = sc.prior(fy)
    stage = cur["life_cycle"].extra.get("stage")
    if p and all(not _nan(sc.v("cfo", y)) for y in (fy, p)) and sc.v("cfo", fy) < 0 and sc.v("cfo", p) < 0:
        nd, nd_p = an["years"][fy]["net_debt"].value, an["years"][p]["net_debt"].value if p in an["years"] else None
        exempt = stage == "Introduction"
        if exempt and C.K4_INTRO_EXEMPT_ONLY_IF_LOSS:
            ni = sc.v("net_income", fy)
            exempt = not _nan(ni) and ni <= 0          # OURS: a profitable firm burning cash gets no pass
        if nd is not None and nd_p is not None and nd > nd_p and not exempt:
            extra = " (Introduction exemption not applied: PAT > 0, OURS)" if stage == "Introduction" else ""
            ks.append({"id": "K4", "why": f"CFO < 0 in {fy} and {p}, net debt up ({nd_p:,.0f} -> {nd:,.0f} cr), stage {stage} (S3-4){extra}"})
    return ks


def decide(an, peer_cvpe_median, ets_add=None, ets_hold=None, cvpe_limit=None) -> dict:
    """Action from knock-outs, ETS band and Cash-Verified P/E vs peer median (Design Spec 3)."""
    e = an["ets"]
    if e.get("unrated"):
        return {"action": "Not rated", "reason": e["unrated"]}
    ets_add = C.ETS_ADD if ets_add is None else ets_add
    ets_hold = C.ETS_HOLD if ets_hold is None else ets_hold
    cvpe_limit = C.CVPE_PREMIUM_LIMIT if cvpe_limit is None else cvpe_limit
    cv = an["latest"]["cv_pe"].value
    ks = an["knockouts"]
    if ks:
        return {"action": "Exit", "reason": "knock-out " + ", ".join(k["id"] for k in ks)}
    if e["ets"] is None:
        return {"action": "No call", "reason": "ETS not computable"}
    rel = (cv / peer_cvpe_median) if (cv is not None and peer_cvpe_median) else None
    if e["ets"] >= ets_add:
        if e["provisional"]:
            return {"action": "Hold at half weight", "reason": f"ETS {e['ets']:.0f} but coverage {e['coverage']:.0%} < 70%: Add blocked"}
        if rel is not None and rel <= cvpe_limit:
            return {"action": "Add", "reason": f"ETS {e['ets']:.0f} >= {ets_add:.0f} and Cash-Verified P/E {rel:.2f}x peer median"}
        return {"action": "Hold at half weight",
                "reason": f"ETS {e['ets']:.0f} >= {ets_add:.0f} but Cash-Verified P/E "
                          + (f"{rel:.2f}x peer median (> {cvpe_limit}x)" if rel is not None else "not meaningful")}
    if e["ets"] >= ets_hold:
        return {"action": "Hold at half weight", "reason": f"ETS {e['ets']:.0f} in {ets_hold:.0f}-{ets_add - 1:.0f}: hold, run named checks"}
    return {"action": "Exit", "reason": f"ETS {e['ets']:.0f} < {ets_hold:.0f}"}


def analyse_universe(std: dict, universe: dict, deflator_lookup) -> dict:
    """std = {ticker: StdCompany}; deflator_lookup(fy) -> (value, source). Returns {ticker: analysis}."""
    import alerts as A
    res = {tk: analyse_company(sc, deflator_lookup) for tk, sc in std.items()}
    for tk, an in res.items():
        if "latest" not in an:
            continue
        others = [o for t, o in res.items() if t != tk and "latest" in o]
        cvs = [o["latest"]["cv_pe"].value for o in others if o["latest"]["cv_pe"].value is not None]
        pes = [o["latest"]["pe"].value for o in others if o["latest"]["pe"].value is not None]
        an["peer"] = {"cv_pe_median": float(np.median(cvs)) if cvs else None, "n_cv_pe": len(cvs),
                      "pe_median": float(np.median(pes)) if pes else None, "n_pe": len(pes)}
        an["knockouts"] = knockouts(std[tk], an)
        an["decision"] = decide(an, an["peer"]["cv_pe_median"])
        an["alerts"] = A.run_alerts(std[tk], an)
    return res


def view_year(sc, an, fy) -> dict:
    """What the dashboard shows for a chosen year. The latest year uses the live decision;
    earlier years show the ETS band and that year's knock-outs (no live valuation test)."""
    if fy == an["fy"]:
        return {"fy": fy, "res": an["latest"], "ets": an["ets"], "knockouts": an["knockouts"],
                "decision": an["decision"], "historical": False}
    res = an["years"][fy]
    e = an["ets_by_year"][fy]
    ks = knockouts(sc, {**an, "fy": fy, "latest": res})
    if e.get("unrated"):
        d = {"action": "Not rated", "reason": e["unrated"]}
    elif ks:
        d = {"action": "Exit", "reason": "knock-out " + ", ".join(k["id"] for k in ks)}
    elif e["ets"] is None:
        d = {"action": "No call", "reason": "ETS not computable"}
    elif e["ets"] >= C.ETS_ADD:
        d = {"action": "Add (ETS band only)", "reason": f"ETS {e['ets']:.0f} >= 70; no live valuation test for past years"}
    elif e["ets"] >= C.ETS_HOLD:
        d = {"action": "Hold at half weight", "reason": f"ETS {e['ets']:.0f} in 50-69"}
    else:
        d = {"action": "Exit", "reason": f"ETS {e['ets']:.0f} < 50"}
    return {"fy": fy, "res": res, "ets": e, "knockouts": ks, "decision": d, "historical": True}


def band_of(ets_value):
    if ets_value is None:
        return "n/a"
    return "Trusted (70+)" if ets_value >= C.ETS_ADD else "Watch (50-69)" if ets_value >= C.ETS_HOLD else "Low trust (<50)"
