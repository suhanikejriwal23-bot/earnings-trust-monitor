"""
validation.py - tests of the Earnings Trust Score (Design Spec 3, V3-V6). All outputs go to the Excel export.

  weight_sensitivity()     base, equal weights, each pillar +/-10 pp, drop one pillar, 1,000 random weight sets
  threshold_sensitivity()  our band cut-offs x0.8 / x1.2 (course cut-offs never move); decision thresholds +/-
  backtest_sensitivity()   back-test company: is it still flagged by FY18 under every weight set?
  point_in_time()          score every company as an investor could have on a past date (default 28 Nov 2025)
  context_table()          news-reported figures used for context, with URLs
  false_positive_table()   V4: every firm's ETS, knock-outs and action for each year (is the tool flagging everyone?)
  redundancy()             V7: correlation of the scored metrics across firm-years; review |r| > 0.8
  case_match_table()       AI-2: course-case signature overlap per firm (cases.py)
"""

from __future__ import annotations

import copy

import numpy as np
import pandas as pd

import config as C
import metrics as M
import scores as SC

PILLARS = list(C.PILLAR_WEIGHTS)


def _reweight(base_e: dict, w: dict) -> dict:
    """ETS under new pillar weights. Pillar scores do not depend on pillar weights, so only the
    aggregation is redone (identical to scores.ets with pillar_weights=w, much faster)."""
    wsum = sum(w.values()) or 1
    used = {p: d for p, d in base_e["pillars"].items() if d["score"] is not None and w[p] > 0}
    score = (sum(w[p] * d["score"] for p, d in used.items()) / sum(w[p] for p in used)) if used else None
    cov = sum(w[p] * d["metric_share"] for p, d in base_e["pillars"].items()) / wsum
    return {"ets": score, "coverage": cov, "provisional": cov < C.COVERAGE_MIN_FOR_ADD, "pillars": base_e["pillars"]}


def _action(an, e, **thr):
    return SC.decide({**an, "ets": e}, (an.get("peer") or {}).get("cv_pe_median"), **thr)["action"]


def _rescale(base, pillar, delta):
    """Move one pillar by delta pp and rescale the others so the total stays 100."""
    w = dict(base)
    new = max(0.0, w[pillar] + delta)
    rest = sum(v for k, v in w.items() if k != pillar)
    for k in w:
        w[k] = new if k == pillar else w[k] * (100 - new) / rest
    return w


def weight_scenarios(seed=None, n=None):
    base = dict(C.PILLAR_WEIGHTS)
    out = [("base", base), ("equal weights", {p: 20.0 for p in PILLARS})]
    for p in PILLARS:
        out.append((f"{p} +10 pp", _rescale(base, p, +10)))
        out.append((f"{p} -10 pp", _rescale(base, p, -10)))
    for p in PILLARS:
        out.append((f"drop {p}", {k: (0.0 if k == p else v) for k, v in base.items()}))
    rng = np.random.default_rng(C.SENSITIVITY_SEED if seed is None else seed)
    for i, d in enumerate(rng.dirichlet(np.ones(len(PILLARS)), size=C.SENSITIVITY_DRAWS if n is None else n)):
        out.append((f"random #{i + 1}", dict(zip(PILLARS, d * 100))))
    return out


def weight_sensitivity(analyses: dict, tickers: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (detail for named scenarios, summary per company incl. random draws)."""
    detail, summary = [], []
    scen = weight_scenarios()
    for tk in tickers:
        an = analyses.get(tk)
        if not an or "latest" not in an:
            continue
        base_action = an["decision"]["action"]
        etss, same = [], 0
        for name, w in scen:
            e = _reweight(an["ets"], w)
            act = _action(an, e)
            if not name.startswith("random"):
                detail.append({"ticker": tk, "scenario": name, **{f"w_{p}": round(w[p], 1) for p in PILLARS},
                               "ETS": e["ets"], "action": act, "same_action_as_base": act == base_action})
            else:
                etss.append(e["ets"])
                same += act == base_action
        n = len(etss)
        arr = np.array([x for x in etss if x is not None], dtype=float)
        summary.append({"ticker": tk, "base_ETS": an["ets"]["ets"], "base_action": base_action,
                        "random_draws": n, "share_same_action": same / n if n else None,
                        "ETS_p5": float(np.percentile(arr, 5)) if len(arr) else None,
                        "ETS_median": float(np.median(arr)) if len(arr) else None,
                        "ETS_p95": float(np.percentile(arr, 95)) if len(arr) else None,
                        "knockouts_fix_action": bool(an["knockouts"]),
                        "pass_80pct_rule": (same / n >= 0.80) if n else None})
    return pd.DataFrame(detail), pd.DataFrame(summary)


def _scaled_bands(f):
    bands = copy.deepcopy(C.BANDS)
    for mid, lst in bands.items():
        if mid in C.BAND_SCALE_SKIP:
            continue
        course = C.BAND_COURSE_BOUNDS.get(mid, [])
        new = [(op, (b * f if (b is not None and b not in course and b != 0) else b), pts) for op, b, pts in lst]
        bounds = [b for _, b, _ in new if b is not None]
        if bounds == sorted(bounds) or bounds == sorted(bounds, reverse=True):
            bands[mid] = new
    return bands


def threshold_sensitivity(analyses: dict, tickers: list[str]) -> pd.DataFrame:
    rows = []
    cases = [("our band cut-offs x0.8", {"bands": _scaled_bands(0.8)}, {}),
             ("our band cut-offs x1.2", {"bands": _scaled_bands(1.2)}, {}),
             (f"Add threshold {C.ETS_ADD - 5}", {}, {"ets_add": C.ETS_ADD - 5}),
             (f"Add threshold {C.ETS_ADD + 5}", {}, {"ets_add": C.ETS_ADD + 5}),
             (f"Exit threshold {C.ETS_HOLD - 5}", {}, {"ets_hold": C.ETS_HOLD - 5}),
             (f"Exit threshold {C.ETS_HOLD + 5}", {}, {"ets_hold": C.ETS_HOLD + 5}),
             ("Cash-Verified P/E limit 1.0x", {}, {"cvpe_limit": 1.0}),
             ("Cash-Verified P/E limit 1.4x", {}, {"cvpe_limit": 1.4})]
    for tk in tickers:
        an = analyses.get(tk)
        if not an or "latest" not in an:
            continue
        for name, ets_kw, dec_kw in cases:
            e = SC.ets(an["latest"], **ets_kw)
            act = _action(an, e, **dec_kw)
            rows.append({"ticker": tk, "case": name, "base_ETS": an["ets"]["ets"], "ETS": e["ets"],
                         "base_action": an["decision"]["action"], "action": act,
                         "same_action_as_base": act == an["decision"]["action"]})
    return pd.DataFrame(rows)


def backtest_sensitivity(sc, ban, by_fy="FY18") -> pd.DataFrame:
    """Back-test company: flagged (ETS < Exit threshold or any knock-out) in each year, per weight set."""
    if ban is None or "years" not in ban:
        return pd.DataFrame()
    years = sorted(ban["years"], key=lambda s: int(s[2:]))
    ks = {y: SC.knockouts(sc, {**ban, "fy": y, "latest": ban["years"][y]}) for y in years}
    base_e = {y: ban["ets_by_year"][y] for y in years}
    rows, flagged_by = [], 0
    scen = weight_scenarios()
    for name, w in scen:
        flags = {}
        for y in years:
            e = _reweight(base_e[y], w)
            flags[y] = bool(ks[y]) or (e["ets"] is not None and e["ets"] < C.ETS_HOLD)
        ok = any(flags[y] for y in years if int(y[2:]) <= int(by_fy[2:]))
        flagged_by += ok
        if not name.startswith("random"):
            rows.append({"scenario": name, **{f"flag_{y}": flags[y] for y in years}, f"flagged_by_{by_fy}": ok})
    rows.append({"scenario": f"share of {len(scen)} weight sets flagged by {by_fy}", f"flagged_by_{by_fy}": flagged_by / len(scen)})
    return pd.DataFrame(rows)


def point_in_time(std: dict, analyses: dict, defl, asof: str | None = None) -> pd.DataFrame:
    """Score each company with only what was public on `asof`: the latest annual results filed by then
    (FY end + 60 days), the close on that date, pledge/announcements up to that date.
    Caveat: statements are as yfinance shows them today (restatements included)."""
    asof = pd.Timestamp(asof or C.POINT_IN_TIME_DATE)
    tmp = {}
    for tk, sc in std.items():
        fys = [fy for fy, end in sc.fy_end.items() if pd.Timestamp(end) + pd.Timedelta(days=C.RESULTS_LAG_DAYS) <= asof]
        fys = [fy for fy in fys if all(not np.isnan(sc.v(f, fy)) for f in ("revenue", "net_income", "cfo", "total_assets"))]
        if not fys:
            continue
        fy = max(fys, key=lambda s: int(s[2:]))
        h = sc.raw.get("price_history")
        if h is None or h.empty:
            continue
        sub = h.loc[h.index <= asof]
        if sub.empty:
            continue
        px, px_date = float(sub["Close"].iloc[-1]), sub.index[-1].date().isoformat()
        sc2 = copy.deepcopy(sc)
        sh = sc2.v("shares", fy)
        sc2.market["mcap_live"] = px * sh / C.RUPEES_PER_CRORE if not np.isnan(sh) else None
        sc2.market["mcap_source"] = f"close {px_date} x shares {fy}"
        sc2.market["live_fetched_at"] = f"point-in-time {asof.date()}"
        res = SC.compute_year(sc2, fy, defl(fy), asof=asof)
        pe, pocf = M.m_valuation(sc2, fy, live=True)
        res["pe"], res["pocf"] = pe, pocf
        res["cv_pe"] = M.m_cash_verified_pe(sc2, fy, res["cfo_pat_3y"])
        an = {"fy": fy, "years": {**analyses[tk]["years"], fy: res}, "latest": res}
        an["ets"] = SC.ets(res)
        an["knockouts"] = SC.knockouts(sc2, an)
        tmp[tk] = (an, px, px_date)
    rows = []
    for tk, (an, px, px_date) in tmp.items():
        cvs = [o[0]["latest"]["cv_pe"].value for t, o in tmp.items() if t != tk and o[0]["latest"]["cv_pe"].value is not None]
        med = float(np.median(cvs)) if cvs else None
        an["peer"] = {"cv_pe_median": med}
        d = SC.decide(an, med)
        L = an["latest"]
        g = lambda k: L[k].value if k in L else None  # noqa: E731
        rows.append({"ticker": tk, "as_of": asof.date().isoformat(), "statements_used": an["fy"], "price_date": px_date,
                     "price": px, "ETS": an["ets"]["ets"], "coverage": an["ets"]["coverage"],
                     "knockouts": ", ".join(k["id"] for k in an["knockouts"]) or "none", "action": d["action"],
                     "reason": d["reason"], "sloan": g("sloan"), "cce": g("cce"), "cfo_pat_3y": g("cfo_pat_3y"),
                     "m_score": g("m_score"), "altman_z": g("altman_z"), "ohlson_p": g("ohlson_p"),
                     "cv_pe": g("cv_pe"), "peer_median_cv_pe": med,
                     "caveat": "statements as yfinance shows them now; restated figures may differ from first-reported"})
    return pd.DataFrame(rows)


def context_table() -> pd.DataFrame:
    df = pd.DataFrame(C.CONTEXT_FACTS)
    df["status"] = "news-reported; unaudited; context only (not used in any score)"
    return df


def false_positive_table(std, analyses, tickers) -> pd.DataFrame:
    """V4. For every firm and year: ETS, band, knock-outs, action (past years use the ETS band rule,
    scores.view_year). If every firm is flagged every year, the tool does not discriminate."""
    rows = []
    for t in tickers:
        an = analyses.get(t) or {}
        for fy in sorted(an.get("years", {}), key=lambda s: int(s[2:])):
            if fy not in an.get("ets_by_year", {}) and fy != an.get("fy"):
                continue
            v = SC.view_year(std[t], an, fy)
            e = v["ets"]["ets"]
            rows.append({"ticker": t, "FY": fy, "ETS": None if e is None else round(e, 1), "band": SC.band_of(e),
                         "coverage": round(v["ets"]["coverage"], 2),
                         "knockouts": ", ".join(k["id"] for k in v["knockouts"]) or "none",
                         "action": v["decision"]["action"], "live_valuation": not v["historical"]})
    df = pd.DataFrame(rows)
    if not df.empty:
        flagged = df["action"].str.startswith("Exit")
        df.attrs["summary"] = f"{int(flagged.sum())} of {len(df)} firm-years flagged Exit"
    return df


DISCRETE = {"gov_events", "c_score", "f_score", "pledge_pct", "pledge_change"}   # integer or near-constant scales


def redundancy(analyses, tickers, cut=0.8) -> tuple[pd.DataFrame, pd.DataFrame]:
    """V7. Pearson r between the ETS metrics over all firm-years with both values (n >= 8).
    Returns (matrix, pairs with |r| > cut). Small panel (5 firms x ~4 years): read as a pointer."""
    mids = list(C.METRIC_WEIGHTS)
    rows = []
    for t in tickers:
        an = analyses.get(t) or {}
        for fy, res in an.get("years", {}).items():
            rows.append({m: (res[m].value if m in res and res[m].value is not None else np.nan) for m in mids})
    panel = pd.DataFrame(rows, columns=mids).astype(float)
    panel = panel.loc[:, panel.notna().sum() >= 8]
    panel = panel.loc[:, panel.std(ddof=1) > 0]            # constant columns (e.g. pledge 0 everywhere) have no r
    mat = panel.corr(method="pearson", min_periods=8)
    pairs = []
    cols = list(mat.columns)
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            r = mat.loc[a, b]
            if pd.notna(r) and abs(r) > cut:
                n = int(panel[[a, b]].dropna().shape[0])
                pa, pb = C.METRIC_WEIGHTS[a][0], C.METRIC_WEIGHTS[b][0]
                discrete = [x for x in (a, b) if x in DISCRETE]
                review = ("double-counts one signal inside a pillar: consider one weight"
                          if pa == pb else "same signal in two pillars: the ETS counts it twice")
                if discrete:
                    review = (f"{', '.join(discrete)} takes only a few values and n is small: likely a spurious r, "
                              "no economic link; keep both")
                pairs.append({"metric_a": a, "metric_b": b, "r": round(float(r), 3), "n": n,
                              "same_pillar": pa == pb, "pillars": f"{pa}/{pb}", "review": review})
    excluded = [m for m in mids if m not in panel.columns]
    pairs_df = pd.DataFrame(pairs, columns=["metric_a", "metric_b", "r", "n", "same_pillar", "pillars", "review"])
    pairs_df.attrs["excluded"] = excluded
    return mat.round(3), pairs_df


def case_match_table(std, analyses, tickers) -> pd.DataFrame:
    import cases as CS
    rows = []
    for t in tickers:
        an = analyses.get(t) or {}
        if "latest" not in an:
            continue
        m = CS.match(an, std.get(t))
        for c in m["cases"]:
            for i in c["items"]:
                rows.append({"ticker": t, "FY": an["fy"], "case": c["case"], "overlap": c["overlap"],
                             "flag": i["flag"], "deck": i["deck"], "status": i["status"], "evidence": i["evidence"]})
    return pd.DataFrame(rows)


def all_sheets(std, analyses, defl, tickers, bt=None, ban=None) -> dict:
    det, summ = weight_sensitivity(analyses, tickers)
    mat, pairs = redundancy(analyses, tickers)
    out = {"Sens_weights": det, "Sens_summary": summ, "Sens_thresholds": threshold_sensitivity(analyses, tickers),
           "PointInTime": point_in_time({t: std[t] for t in tickers if t in std}, analyses, defl),
           "FalsePositive": false_positive_table(std, analyses, tickers),
           "Redundancy": mat.reset_index().rename(columns={"index": "metric"}),
           "Redundancy_pairs": pairs,
           "Case_match": case_match_table(std, analyses, tickers),
           "Context": context_table()}
    if bt is not None and ban is not None and "years" in ban:
        out["Backtest_sens"] = backtest_sensitivity(bt, ban)
    return out
