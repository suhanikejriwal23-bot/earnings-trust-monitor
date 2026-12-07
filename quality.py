"""
quality.py - earnings-quality assessment outside the validated EMS case study.

1. assess()      EXPERIMENTAL sector score for non-financial companies. Same course tests and bands as the Earnings Trust Score, with the
                 tests that do not suit the sector removed (registry applicability rules) and the weights re-spread over what is left.
                 It gives no Add / Hold / Exit. A range (5th to 95th percentile over 500 random weight sets) and a confidence level go with it.
2. regulatory()  banks, NBFCs and insurers: reported ratios against the regulator's own thresholds (no score).
3. panel()       historical check: does the score in year t line up with cash conversion in year t+1? Reported whatever it shows.

The validated ETS (scores.py) is not touched by anything here.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import config as C
import scores as SC

MIN_COVERAGE = 0.45          # OURS: below this no number is shown
DRAWS, SEED = 500, 42
# Regulator thresholds (beyond course). (metric id, name, test, limit, source)
RULES = {
    "banking": [("crar", "Capital adequacy (CRAR)", "ge", 0.115, "RBI Basel III minimum with conservation buffer, 11.5%"),
                ("cet1_ratio", "CET1 ratio", "ge", 0.08, "RBI Basel III minimum with conservation buffer, 8.0%"),
                ("nnpa_ratio", "Net NPA ratio", "lt", 0.06, "RBI Prompt Corrective Action trigger, 6%"),
                ("basel_leverage_ratio", "Leverage ratio", "ge", 0.04, "RBI minimum 4% for systemically important banks")],
    "nbfc": [("crar", "Capital adequacy (CRAR)", "ge", 0.15, "RBI minimum for NBFCs, 15%"), ("nnpa_ratio", "Net NPA ratio", "lt", 0.06, "RBI PCA trigger for NBFCs, 6%")],
    "insurance": [("solvency_ratio_ins", "Solvency ratio", "ge", 1.5, "IRDAI minimum, 150%")],
}


def _score(res: dict) -> dict:
    return SC.ets(res)          # same engine; blocked tests carry no value, so they drop out


def assess(sc, an: dict, fy: str | None = None) -> dict | None:
    """None for the EMS case study, financial companies and unclassified companies."""
    if not sc.scope or sc.scope.get("family") != "non_financial" or "latest" not in an:
        return None
    fy = fy or an["fy"]
    res = an["latest"] if fy == an["fy"] else an["years"].get(fy)
    if not res:
        return None
    e = _score(res)
    pill = {p: d for p, d in e["pillars"].items()}
    cov = e["coverage"]
    out = {"fy": fy, "score": e["ets"], "coverage": cov, "pillars": pill, "metrics": e["metrics"], "low": None, "high": None, "label": "Experimental", "why": ""}
    if e["ets"] is None or cov < MIN_COVERAGE:
        out.update(score=None, confidence="none", why=f"Only {cov:.0%} of the test weight has data (at least {MIN_COVERAGE:.0%} is needed).")
        return out
    used = [p for p, d in pill.items() if d["score"] is not None]
    rng = np.random.default_rng(SEED)
    w = rng.dirichlet(np.ones(len(used)), DRAWS)
    x = w @ np.array([pill[p]["score"] for p in used])
    out["low"], out["high"] = float(np.percentile(x, 5)), float(np.percentile(x, 95))
    out["confidence"] = "medium" if cov >= 0.7 and len(sc.years) >= 3 else "low"
    out["why"] = f"{cov:.0%} of the test weight has data, {len(sc.years)} years of accounts. Not validated for {sc.scope['family_label']}."
    return out


def findings(sc, an: dict, a: dict | None) -> tuple[list[str], list[str]]:
    """(strengths, concerns): the best and worst scored tests in words."""
    if not a or a.get("score") is None:
        return [], []
    m = a["metrics"].dropna(subset=["points"])
    res = an["latest"]

    def say(row):
        r = res.get("beneish_dsri" if row["metric"] == "dsri" else row["metric"])
        import ai_layer as AI
        return f"{r.name}: {AI.display(r)}" if r is not None and r.value is not None else row["metric"]
    good = [say(r) for _, r in m[m["points"] >= 70].sort_values("points", ascending=False).head(3).iterrows()]
    poor = [say(r) for _, r in m[m["points"] < 50].sort_values("points").head(3).iterrows()]
    return good, poor


def regulatory(sector_id: str | None, kpis: dict) -> list[dict]:
    """kpis: {registry metric id: value}. One row per threshold; state None = not disclosed in the data loaded."""
    out = []
    for mid, name, op, lim, src in RULES.get(sector_id or "", []):
        v = kpis.get(mid)
        state = None if v is None else (v >= lim if op == "ge" else v < lim)
        out.append({"id": mid, "name": name, "value": v, "limit": lim, "op": op, "state": state, "source": src})
    return out


def panel(std: dict, analyses: dict) -> dict:
    """Spearman rank correlation between the score in year t and CFO/PAT in year t+1 over every company-year that has both."""
    rows = []
    for t, an in analyses.items():
        sc = std[t]
        if "years" not in an or (sc.scope or {}).get("family") in ("financial", "unknown"):
            continue
        for y, res in an["years"].items():
            nxt = f"FY{int(y[2:]) + 1:02d}"
            if nxt not in an["years"]:
                continue
            e = _score(res)
            ni, cfo = sc.v("net_income", nxt), sc.v("cfo", nxt)
            if e["ets"] is None or e["coverage"] < MIN_COVERAGE or np.isnan(ni) or np.isnan(cfo) or ni <= 0:
                continue
            rows.append({"company": sc.name, "score year": y, "score": e["ets"], "next year CFO/PAT": cfo / ni})
    df = pd.DataFrame(rows)
    n = len(df)
    rho = float(df["score"].rank().corr(df["next year CFO/PAT"].rank())) if n >= 8 else None
    return {"n": n, "rho": rho, "rows": df}


_ = C
