"""
ai_layer.py - the AI Analyst and the scenario engine.

Who does what
  Python (this file, no LLM):
    detect_anomalies()   metrics more than 2 SD from the peer median or from the firm's own trend
    build_pack()         the ONLY data the model sees: computed metrics, alerts, anomalies, decision
    verify_numbers()     every number in a model answer must exist in the pack, or it is flagged
    run_whatif()         re-states the year under new debtor days / interest rate / EBITDA margin and
                         recomputes every metric, the ETS, the action and DSCR
  LLM (Google Gemini API free tier by default, key GEMINI_API_KEY from st.secrets; config.AI_PROVIDER):
    write_memo()         memo for the PM, ending in the code's decision + 3 conditions
    answer_question()    Q&A from the pack only; says "Not in the data" otherwise
    read_filing()        AI-6 (optional): auditor's report in an NSE results PDF -> opinion + verbatim quotes;
                         Python checks every quote is in the PDF text and runs its own keyword scan
Verified, error-free replies are cached on disk (cache/ai, 24 h) keyed by a hash of the exact prompt, so the same
question on the same data spends no free-tier quota. A 429 puts that model on cooldown; a timeout moves on.
Every API call is appended to logs/ai_calls.jsonl (time, provider, model, prompts, response, verification,
tokens, models tried). The key is never logged.
"""

from __future__ import annotations

import copy
import json
import math
import re
import time

import numpy as np
import pandas as pd

import config as C
from standardise import LABEL as S_LABEL
import data_fetch as D
import metrics as M
import scores as SC


# ===========================================================================
# Formatting
# ===========================================================================
def display(r) -> str | None:
    if r is None or r.value is None:
        return None
    return fmt_value(r.value, r.unit)


ABS_SD_FLOOR = {"%": 0.01, "x": 0.05, "days": 2.0, "score": 0.1, "pp": 1.0, "Rs cr": 1.0}


def fmt_value(v, u) -> str | None:
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return None
    if u == "%":
        return f"{v * 100:.1f}%"
    if u == "x":
        return f"{v:.2f}x"
    if u == "days":
        return f"{v:.0f} days"
    if u == "pp":
        return f"{v:+.1f} pp"
    if u == "Rs cr":
        return f"Rs {v:,.1f} cr"
    if u == "% pts":
        return f"{v:.1f}%"
    if u in ("score", "KS"):
        return f"{v:.3f}" if abs(v) < 10 else f"{v:.2f}"
    if u in ("points", "level"):
        return f"{v:.0f}"
    if u == "Rs":
        return f"Rs {v:,.2f}"
    return f"{v:.3f}"


def _r(x, nd=4):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return None
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return float(f"{x:.{nd}g}")
    return x


# ===========================================================================
# 1. Anomaly detection (Python)
# ===========================================================================
def detect_anomalies(ticker: str, analyses: dict, z_cut: float | None = None) -> list[dict]:
    """Flag a metric when |z| > z_cut (default 2) against
       (a) peers: z = (x - peer median) / peer SD   (peers at their own analysis year, need >= 3)
       (b) own trend: z = (x - mean of up to 3 prior years) / SD of those years (need >= 2).
    SD floor = max(SD, 10% of |reference|, a unit floor: 1 pp for %, 0.05x, 2 days, 0.1 score points)
    so near-identical peers or history do not explode z.
    Small samples (n <= 4): indicative only, says so in the output."""
    z_cut = z_cut or C.ANOMALY_Z
    an = analyses[ticker]
    if "latest" not in an:
        return []
    fy, cur = an["fy"], an["latest"]
    out = []
    for mid in C.ANOMALY_METRICS:
        r = cur.get(mid)
        if r is None or r.value is None:
            continue
        x = r.value
        peers = [o["latest"][mid].value for t, o in analyses.items()
                 if t != ticker and "latest" in o and mid in o["latest"] and o["latest"][mid].value is not None]
        if len(peers) >= 3:
            z = _peer_z(x, peers, r.unit)
            med = float(np.median(peers))
            sd = max(float(np.std(peers, ddof=1)), 0.10 * abs(med), ABS_SD_FLOOR.get(r.unit, 1e-6))
            if abs(z) > z_cut:
                # leave-one-peer-out: is the flag still there when any single peer is dropped?
                runs = [_peer_z(x, peers[:i] + peers[i + 1:], r.unit) for i in range(len(peers))] if len(peers) >= 4 else []
                kept = sum(abs(zz) > z_cut for zz in runs)
                persist = f"{kept}/{len(runs)}" if runs else "n/a (needs 4 peers)"
                out.append({"metric": mid, "name": r.name, "test": "vs peer median", "value": _r(x),
                            "display": display(r), "reference": fmt_value(med, r.unit), "sd": _r(sd), "z": round(z, 2),
                            "n": len(peers), "deck": r.deck, "leave_one_out": persist,
                            "note": f"indicative: {len(peers)} peers" + ("; persists when any peer is dropped"
                                                                          if runs and kept == len(runs) else
                                                                          "; driven by one peer" if runs else "")})
        yrs = [y for y in an["years"] if int(y[2:]) < int(fy[2:])]
        yrs = sorted(yrs, key=lambda s: int(s[2:]), reverse=True)[:3]
        hist = [an["years"][y][mid].value for y in yrs if mid in an["years"][y] and an["years"][y][mid].value is not None]
        if len(hist) >= 2:
            mu, sd = float(np.mean(hist)), float(np.std(hist, ddof=1))
            sd = max(sd, 0.10 * abs(mu), ABS_SD_FLOOR.get(r.unit, 1e-6))
            z = (x - mu) / sd
            if abs(z) > z_cut:
                out.append({"metric": mid, "name": r.name, "test": "vs own trend", "value": _r(x),
                            "display": display(r), "reference": fmt_value(mu, r.unit), "sd": _r(sd), "z": round(z, 2),
                            "n": len(hist), "deck": r.deck, "note": f"indicative: {len(hist)} prior years"})
    return sorted(out, key=lambda a: -abs(a["z"]))


def _peer_z(x, peers, unit):
    med, sd = float(np.median(peers)), float(np.std(peers, ddof=1))
    sd = max(sd, 0.10 * abs(med), ABS_SD_FLOOR.get(unit, 1e-6))
    return (x - med) / sd


def isolation_forest(ticker: str, analyses: dict, seed: int = 42) -> dict:
    """AI-1 extra (BEYOND COURSE). Isolation Forest over every firm-year in the universe on the anomaly metrics.
    Firm-years with < 50% of the metrics are dropped, then metrics with > 30% missing; remaining gaps take
    the column median (stated in the output).
    Each column is scaled robustly: (x - median) / IQR. Output: the focal year's rank (1 = most unusual) and
    the metrics that sit furthest from the panel median. A pointer only: the panel is small (~20 rows)."""
    try:
        from sklearn.ensemble import IsolationForest
    except Exception as e:  # noqa: BLE001
        return {"status": "unavailable", "note": f"scikit-learn not installed ({type(e).__name__})"}
    rows, idx = [], []
    for t, an in analyses.items():
        for fy, res in an.get("years", {}).items():
            rows.append({m: (res[m].value if m in res and res[m].value is not None else np.nan) for m in C.ANOMALY_METRICS})
            idx.append((t, fy))
    panel = pd.DataFrame(rows, index=pd.MultiIndex.from_tuples(idx, names=["ticker", "FY"])).astype(float)
    rows_dropped = int((panel.notna().mean(axis=1) < 0.50).sum())   # early years with few metrics
    panel = panel[panel.notna().mean(axis=1) >= 0.50]
    keep = panel.columns[panel.notna().mean() >= 0.70]
    dropped = [c for c in panel.columns if c not in keep]
    panel = panel[keep].dropna(how="all")
    fy = analyses[ticker].get("fy")
    if (ticker, fy) not in panel.index or len(panel) < 10 or len(keep) < 3:
        return {"status": "insufficient data", "note": f"{len(panel)} firm-years, {len(keep)} usable metrics"}
    imputed = int(panel.isna().sum().sum())
    panel = panel.fillna(panel.median())
    iqr = (panel.quantile(0.75) - panel.quantile(0.25)).replace(0, np.nan)
    scaled = ((panel - panel.median()) / iqr).fillna(0.0)
    model = IsolationForest(n_estimators=500, random_state=seed, contamination="auto").fit(scaled.values)
    score = pd.Series(-model.score_samples(scaled.values), index=scaled.index)   # higher = more unusual
    rank = int(score.rank(ascending=False, method="min")[(ticker, fy)])
    row = scaled.loc[(ticker, fy)].abs().sort_values(ascending=False)
    drivers = [{"metric": m, "robust_z": round(float(scaled.loc[(ticker, fy), m]), 2)} for m in row.index[:3]]
    return {"status": "ok", "method": "Isolation Forest, 500 trees, seed 42 (beyond course)",
            "firm_years": int(len(scaled)), "firm_years_dropped_sparse": rows_dropped,
            "metrics_used": list(keep), "metrics_dropped": dropped,
            "cells_imputed_with_median": imputed, "rank": rank, "of": int(len(scaled)),
            "top_decile": rank <= max(1, round(0.1 * len(scaled))), "drivers": drivers,
            "ranking": [{"ticker": t, "FY": f, "score": round(float(v), 3)}
                        for (t, f), v in score.sort_values(ascending=False).items()]}


# ===========================================================================
# 2. The JSON pack (the only thing the model sees)
# ===========================================================================
PACK_METRICS = ["sloan", "bs_accrual", "cf_accrual", "cce", "cfo_pat_3y", "dso", "dio", "dpo", "ccc", "roic",
                "roiic", "cost_of_debt", "sgr", "rev_growth", "sgr_gap", "eps_cagr", "pe", "pocf", "cv_pe", "peg",
                "m_score", "beneish_dsri", "beneish_gmi", "beneish_aqi", "beneish_sgi", "beneish_depi",
                "beneish_sgai", "beneish_lvgi", "beneish_tata", "c_score", "f_score", "altman_z", "ohlson_p",
                "pb", "ev_ebitda", "div_yield", "benford", "dscr", "ffo", "net_debt", "pledge_pct", "pledge_change", "promoter_change", "gov_events"]
HISTORY_METRICS = ["sloan", "cce", "dso", "roic", "m_score", "altman_z", "dscr", "rev_growth"]


def build_pack(sc, an, analyses, anomalies, universe=None, std=None) -> dict:
    fy, cur = an["fy"], an["latest"]
    e = an["ets"]
    metrics = []
    for mid in PACK_METRICS:
        r = cur.get(mid)
        if r is None:
            continue
        item = {"id": mid, "name": r.name, "value": _r(r.value), "display": display(r), "unit": r.unit,
                "formula": r.formula, "deck": r.deck, "status": r.status}
        if r.note:
            item["note"] = r.note
        if mid in ("c_score", "f_score") and r.extra.get("tests"):
            item["tests"] = [{"test": n, "point": (None if ok is None else int(ok))} for n, ok in r.extra["tests"]]
        if mid == "gov_events" and r.extra.get("matches"):
            item["matches"] = r.extra["matches"][:5]
        metrics.append(item)
    history = {}
    for mid in HISTORY_METRICS:
        row = {y: display(an["years"][y].get(mid)) for y in sorted(an["years"], key=lambda s: int(s[2:]))
               if an["years"][y].get(mid) is not None and an["years"][y][mid].value is not None}
        if row:
            history[mid] = row
    alerts = [{"id": a["id"], "rule": a["name"], "severity": a["severity"], "deck": a["deck"],
               "evidence": {k: (_r(v) if not isinstance(v, str) else v) for k, v in a["evidence"].items()},
               "verify_next": a["verify_next"]} for a in an["alerts"] if a["triggered"]]
    peers = []
    for t, o in analyses.items():
        if "latest" in o:
            peers.append({"ticker": t, "fy": o["fy"], "ets": _r(o["ets"]["ets"], 3),
                          "cash_verified_pe": display(o["latest"]["cv_pe"]), "pe": display(o["latest"]["pe"]),
                          "cfo_pat_3y": display(o["latest"]["cfo_pat_3y"]), "sloan": display(o["latest"]["sloan"]),
                          "action": o.get("decision", {}).get("action")})
    fresh = []
    for k, m in sc.pulls_meta.items():
        fresh.append({"pull": k, "status": m.get("status"), "fetched_at": m.get("fetched_at"), "stale_since": m.get("stale_since")})
    pack = {
        "stakeholder": C.STAKEHOLDER,
        "company": {"ticker": sc.ticker, "name": sc.name, "industry": sc.scope.get("label") or C.INDUSTRY_LABEL, "analysis_year": fy,
                    "fiscal_year_note": "FY26 = April 2025 to March 2026", "units": "Rs crore unless stated"},
        "decision": {"action": an["decision"]["action"], "reason": an["decision"]["reason"],
                     "ets": _r(e["ets"], 3), "ets_band": SC.band_of(e["ets"]), "coverage": f"{e['coverage']:.0%}",
                     "provisional": e["provisional"],
                     "knockouts": [{"id": k["id"], "why": k["why"]} for k in an["knockouts"]]},
        "pillars": {p: {"name": d["name"], "weight": d["weight"], "score": _r(d["score"], 3), "status": d["status"]}
                    for p, d in e["pillars"].items()},
        "metrics": metrics,
        "history": history,
        "alerts_triggered": alerts,
        "alerts_clear": [a["id"] for a in an["alerts"] if a["triggered"] is False],
        "alerts_insufficient_data": [a["id"] for a in an["alerts"] if a["triggered"] is None and not a.get("not_applicable")],
        "alerts_not_applicable_to_sector": [a["id"] for a in an["alerts"] if a.get("not_applicable")],
        "anomalies": anomalies,
        "case_matches": _cases(sc, an),
        "isolation_forest_beyond_course": _iso_summary(sc.ticker, analyses),
        "peers": peers,
        "peer_medians": {"cash_verified_pe": _r(an["peer"]["cv_pe_median"]), "pe": _r(an["peer"]["pe_median"])},
        "course_cutoffs": {"beneish_m": -2.22, "altman_z_safe": 2.99, "altman_z_distress": 1.81,
                           "ohlson_probability": 0.5, "sloan_bands_pct": [5, 10, 20],
                           "cce_bands_pct": [40, 60, 80, 100], "piotroski_zones": "0-3 weak, 4-6 stable, 7-9 strong",
                           "peg_fair": 1, "dscr_floor": 1.0, "benford_ks_cutoff": "1.36/sqrt(n)",
                           "ets_add": C.ETS_ADD, "ets_hold": C.ETS_HOLD, "cash_verified_pe_limit_vs_peers": C.CVPE_PREMIUM_LIMIT},
        "data_freshness": fresh,
        "market": {"price_rs": _r(sc.market.get("price_live")), "price_set_at": sc.market.get("price_time") or sc.market.get("price_live_date"),
                   "market_cap_rs_cr": _r(sc.market.get("mcap_live")), "note": "entered by the visitor" if sc.market.get("price_manual") else f"historical market value at {sc.market['valued_at']}, not a current price"
                   if sc.market.get("valued_at") else "delayed quote, not real time" if sc.market.get("price_live") else "no price available"},
        "statements_source": {"kind": sc.raw.get("data_kind", "auto"), "latest_year_end": str(sc.fy_end.get(fy, ""))[:10]},
    }
    if sc.pulls_meta.get("filing"):          # where the main figures come from, so answers can cite the document
        pack["sources"] = {S_LABEL[f]: {"rs_crore": _r(sc.v(f, fy)), "from": sc.src(f, fy)[:220]} for f in ("revenue", "net_income", "cfo", "total_assets", "total_debt", "receivables")
                           if sc.v(f, fy) == sc.v(f, fy)}
    import ratios as RT
    rt = RT.table(sc, an, fy)
    pack["key_ratios"] = {r["name"]: r["show"] if r["status"] == RT.OK else f"not available: {r['status']}" for _, r in rt.iterrows()}
    pack["not_available"] = sorted({f"{r['name']} ({r['status']})" for _, r in rt.iterrows() if r["status"] != RT.OK})
    import universe as U
    checks = U.data_checks(sc, an)
    if checks:
        pack["data_checks"] = checks
    if std:
        import sector_engine as SE
        pack["sector_analysis"] = SE.pack(sc.ticker, std, analyses, U.sector_of(sc.ticker, sc))
    if sc.scope:
        pack["scope"] = {"rated": False, "reason": sc.scope["unrated"], "sector_family": sc.scope["family_label"],
                         "classification": sc.scope["why"], "currency_note": sc.currency_note or None,
                         "not_applicable": sorted({r.name for r in cur.values() if r.status == "N/A"})}
    return json.loads(json.dumps(pack, default=_jsonable, ensure_ascii=False))


def _cases(sc, an):
    if sc.scope:
        return {"note": "case matching is not used for a company that is not rated", "cases": []}
    import cases as CS
    m = CS.match(an, sc)
    return {"note": "pointer only, not a finding of fraud", "closest": m["summary"], "cases": CS.pack_view(m),
            "fraud_triangle_signals_on": {k: v["on"] for k, v in m["fraud_triangle"].items()}}


def _iso_summary(ticker, analyses):
    r = isolation_forest(ticker, analyses)
    if r.get("status") != "ok":
        return {"status": r.get("status"), "note": r.get("note")}
    return {"rank_most_unusual": r["rank"], "of_firm_years": r["of"], "drivers": r["drivers"],
            "note": "beyond course; small panel; pointer only"}


def _jsonable(o):
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not math.isfinite(float(o)) else float(o)
    return str(o)


# ===========================================================================
# 3. Number verifier
# ===========================================================================
_NUM = re.compile(r"(?<![A-Za-z_\d.])[-−]?\d[\d,]*(?:\.\d+)?")
_SKIP = [re.compile(p) for p in (r"\bS\d{1,2}\s*[-–]\s*\d{1,2}\b", r"\bSessions?\s+\d+(\s*[-–]\s*\d+)?",
                                 r"\bFY\s?\d{2,4}\b", r"\b[AKP]\d{1,2}\b", r"\bQ[1-4]\b", r"^\s*\d+[.)]\s", r"\n\s*\d+[.)]\s",
                                 r"\b(19|20)\d{2}-\d{2}-\d{2}\b")]


def _numbers(text: str) -> list[tuple[str, float, int]]:
    t = text
    for p in _SKIP:
        t = p.sub(" ", t)
    out = []
    for m in _NUM.finditer(t):
        tok = m.group(0).replace("−", "-")
        try:
            v = float(tok.replace(",", ""))
        except ValueError:
            continue
        dec = len(tok.split(".")[1]) if "." in tok else 0
        out.append((tok, v, dec))
    return out


def _allowed(pack: dict) -> list[float]:
    vals = set()

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, bool):
            return
        elif isinstance(x, (int, float)):
            vals.update({float(x), float(x) * 100, abs(float(x)), abs(float(x)) * 100})
        elif isinstance(x, str):
            for _, v, _ in _numbers(x):
                vals.update({v, abs(v)})
    walk(pack)
    return sorted(vals)


def verify_numbers(text: str, pack: dict) -> dict:
    """Every number in the text must equal a number in the pack at the precision written
    (|written - pack value| <= half a unit in the last digit written; 12.3 matches 0.12345 x 100).
    Integers 0-10 are allowed (counts, list items). Session refs (S7-8), FY labels, alert/pillar ids are skipped."""
    allowed = _allowed(pack)
    arr = np.array(allowed) if allowed else np.array([0.0])
    found, bad = [], []
    for tok, v, dec in _numbers(text):
        if float(v).is_integer() and 0 <= abs(v) <= 10 and dec == 0:
            continue
        tol = 0.5 * 10 ** (-dec) + 1e-9
        ok = bool(np.any(np.abs(arr - v) <= tol) or np.any(np.abs(arr - abs(v)) <= tol))
        (found if ok else bad).append(tok)
    return {"numbers_checked": len(found) + len(bad), "unmatched": bad, "verified": not bad}


# ===========================================================================
# 4. LLM calls (Gemini free tier / Anthropic) + log
# ===========================================================================
MEMO_SYSTEM = """You are a buy-side equity analyst. You write for a {stakeholder}.

Rules (follow all of them):
1. Use ONLY the JSON the user sends. No outside knowledge about the company, sector or market.
2. Every number you write must appear in the JSON. Prefer the "display" strings exactly as given. Do not compute new numbers.
3. The decision is already made by the model's rules: decision.action in the JSON. State it; do not change it.
4. If something you need is missing, write "DATA NEEDED: <item>".
5. After each metric you use, cite its deck in square brackets, e.g. [S7-8 Sloan ratio].
6. Plain analyst English. Short sentences. No filler words such as "delve", "robust", "comprehensive".

Structure (markdown, max 350 words):
**Verdict** - one line: action, ETS and band.
**Why** - three bullets, each tied to a metric or an alert id.
**Main risks** - three bullets.
**Anomalies worth a look** - from "anomalies"; write "none flagged" if empty. Then one line naming the closest
course case from "case_matches" with its overlap, stated as a pointer, never as a finding of fraud.
**What would change the call** - two bullets, each naming a threshold from "course_cutoffs" or the ETS bands.
**Decision** - restate decision.action, then exactly three numbered conditions the PM should require or monitor.
Each condition names a metric from the JSON, its current value and the threshold that would trigger a review."""

QA_SYSTEM = """You answer questions for a {stakeholder}.
Use ONLY the JSON the user sends. No outside knowledge.
If the JSON does not contain what is needed, reply exactly:
"Not in the data: <what is missing>. DATA NEEDED: <item and where to find it>."
Every number you write must appear in the JSON (prefer the "display" strings). Do not compute new numbers.
If a ratio is listed under "not_available", say why it is not available; never estimate it.
When you use a figure listed under "sources", name its document and page.
Cite metric ids or alert ids in brackets. Maximum 150 words. Plain English, short sentences."""


def _log(record: dict) -> None:
    C.AI_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(C.AI_LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, default=str, ensure_ascii=False) + "\n")


def read_log() -> pd.DataFrame:
    if not C.AI_LOG.exists():
        return pd.DataFrame()
    rows = [json.loads(line) for line in C.AI_LOG.read_text(encoding="utf-8").splitlines() if line.strip()]
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Gemini (REST, no extra package). Free tier only: the key's Google Cloud project has no billing account,
# so Google cannot charge it; when a model's free quota is used up it answers 429 and we try the next
# free model. Pro models are never tried.
# ---------------------------------------------------------------------------
_GEMINI_MODELS: dict = {}          # {key fingerprint: (time, [model ids])}


def _key_fp(api_key: str) -> str:
    import hashlib
    return hashlib.sha256(api_key.encode()).hexdigest()[:12]


def _scrub(text: str, api_key: str | None) -> str:
    return text.replace(api_key, "***") if api_key else text


def gemini_models(api_key: str, refresh: bool = False) -> tuple[list[str], str | None]:
    """Free-tier text models this key can call, best first. Returns (models, error)."""
    import requests
    fp = _key_fp(api_key)
    hit = _GEMINI_MODELS.get(fp)
    if hit and not refresh and time.time() - hit[0] < 6 * 3600:
        return hit[1], None
    try:
        r = requests.get(f"{C.GEMINI_API_BASE}/models", params={"pageSize": 1000},
                         headers={"x-goog-api-key": api_key}, timeout=30)
        if r.status_code != 200:
            return [], _scrub(f"HTTP {r.status_code}: {_gemini_err(r)}", api_key)
        rows = r.json().get("models", [])
    except Exception as e:  # noqa: BLE001
        return [], _scrub(f"{type(e).__name__}: {str(e)[:200]}", api_key)
    avail = []
    for m in rows:
        mid = m.get("name", "").split("/")[-1]
        if not mid.startswith("gemini") or "generateContent" not in m.get("supportedGenerationMethods", []):
            continue
        if "flash" not in mid or any(x in mid for x in C.GEMINI_EXCLUDE):
            continue
        avail.append(mid)
    pref = [m for m in C.GEMINI_MODEL_PREFERENCE if m in avail]

    def ver(mid):
        nums = re.findall(r"\d+(?:\.\d+)?", mid)
        return float(nums[0]) if nums else 0.0
    # other Flash models: newest first; stable before preview/experimental; Flash before Flash-Lite
    rest = sorted([m for m in avail if m not in pref],
                  key=lambda m: (-ver(m), ("preview" in m) or ("exp" in m), "lite" in m, m))
    models = pref + rest
    _GEMINI_MODELS[fp] = (time.time(), models)
    return models, None


def _gemini_err(r) -> str:
    try:
        e = r.json().get("error", {})
        return f"{e.get('status', '')} {e.get('message', '')}".strip()[:300]
    except Exception:  # noqa: BLE001
        return r.text[:300]


def _gemini_once(system: str, user: str, model: str, api_key: str,
                 json_mode: bool = False) -> tuple[int, dict | None, str | None]:
    """One request. HTTP status, or 0 for a timeout / network error (treated like 'busy': try the next model)."""
    import requests
    gen = {"maxOutputTokens": C.AI_MAX_TOKENS}
    if json_mode:
        gen["responseMimeType"] = "application/json"
    body = {"systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": gen}
    try:
        r = requests.post(f"{C.GEMINI_API_BASE}/models/{model}:generateContent", json=body,
                          headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                          timeout=C.GEMINI_TIMEOUT_S)
    except (requests.Timeout, requests.ConnectionError) as e:
        return 0, None, _scrub(f"{type(e).__name__} after {C.GEMINI_TIMEOUT_S}s", api_key)
    if r.status_code == 200:
        return 200, r.json(), None
    err = _scrub(_gemini_err(r), api_key)
    if r.status_code == 429:
        _cooldown(model, r)
    return r.status_code, None, err


_COOLDOWN: dict = {}               # {model: unix time until which we skip it (free-tier 429)}


def _cooldown(model: str, r) -> None:
    """Remember a 429 for Google's retryDelay (e.g. '37s') or the default, so later calls skip that model."""
    secs = C.GEMINI_COOLDOWN_DEFAULT_S
    try:
        for d in (r.json().get("error", {}).get("details") or []):
            if str(d.get("@type", "")).endswith("RetryInfo") and d.get("retryDelay"):
                secs = float(str(d["retryDelay"]).rstrip("s"))
    except Exception:  # noqa: BLE001
        pass
    _COOLDOWN[model] = time.time() + secs


def _order_by_cooldown(models: list[str]) -> list[str]:
    now = time.time()
    ready = [m for m in models if _COOLDOWN.get(m, 0) <= now]
    cooling = sorted((m for m in models if _COOLDOWN.get(m, 0) > now), key=lambda m: _COOLDOWN[m])
    return ready + cooling             # cooling models only if nothing else is left


def call_gemini(system: str, user: str, kind: str, api_key: str, model: str | None = None,
                meta: dict | None = None, json_mode: bool = False) -> dict:
    """One generateContent call, moving down the free-model list on 429/404/5xx/timeout. Always returns a log record."""
    rec = {"time": D.ts(D.now_ist()), "kind": kind, "provider": "gemini", "model": model, "system": system,
           "user": user, "response": None, "usage": None, "latency_s": None, "error": None, "tried": [],
           **(meta or {})}
    t0 = time.time()
    data = None
    try:
        if model:
            models = [model]
        else:
            models, err = gemini_models(api_key)
            if err:
                rec["error"] = f"Model list failed: {err}"
            models = _order_by_cooldown(models[:C.GEMINI_MAX_MODEL_TRIES] or C.GEMINI_MODEL_PREFERENCE[:2])
        for m in models:
            if rec["tried"] and time.time() - t0 > C.GEMINI_TOTAL_BUDGET_S:
                rec["tried"].append({"model": m, "http": None, "error": f"skipped: {C.GEMINI_TOTAL_BUDGET_S}s budget used"})
                break
            code, data, err = _gemini_once(system, user, m, api_key, json_mode)
            if code in (500, 503):                       # busy: one more try on the same model
                time.sleep(3)
                code, data, err = _gemini_once(system, user, m, api_key, json_mode)
            rec["tried"].append({"model": m, "http": code, **({"error": err} if err else {})})
            if code == 200:
                rec["model"], rec["error"] = m, None
                break
            if code == 404 or (code == 400 and "not found" in (err or "").lower()):
                _COOLDOWN[m] = time.time() + 86400        # not offered to this key: skip it for a day
                continue
            if code in (0, 429, 500, 503):
                continue                                  # timeout / no free quota / busy: next free model
            rec["error"] = f"HTTP {code}: {err}"           # 400 bad key, 403 API not enabled: stop
            break
        else:
            last = rec["tried"][-1] if rec["tried"] else {}
            codes = {t.get("http") for t in rec["tried"]}
            why = ("Free-tier quota reached on every model tried (HTTP 429); nothing is charged. Try again later."
                   if codes == {429} else
                   "Every model timed out or the network failed; check the connection and try again."
                   if codes <= {0, None} else
                   "No free model answered (quota, availability or timeout; see 'tried'). Nothing is charged.")
            rec["error"] = (f"{why} Last: {last.get('model')} HTTP {last.get('http')}: {str(last.get('error', ''))[:160]}")
        if data is not None and rec["error"] is None:
            cands = data.get("candidates") or []
            if not cands:
                block = (data.get("promptFeedback") or {}).get("blockReason")
                rec["error"] = f"Refusal: no answer returned (blockReason {block})"
            else:
                c0 = cands[0]
                parts = (c0.get("content") or {}).get("parts") or []
                rec["response"] = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                rec["stop_reason"] = c0.get("finishReason")
                rec["served_by"] = data.get("modelVersion") or rec["model"]
                rec["request_id"] = data.get("responseId")
                u = data.get("usageMetadata") or {}
                rec["usage"] = {"input_tokens": u.get("promptTokenCount"), "output_tokens": u.get("candidatesTokenCount"),
                                "thinking_tokens": u.get("thoughtsTokenCount")}
                if rec["stop_reason"] == "MAX_TOKENS":
                    rec["error"] = f"TruncatedOutput: reply hit maxOutputTokens ({C.AI_MAX_TOKENS}); not shown"
                elif rec["stop_reason"] not in (None, "STOP"):
                    rec["error"] = f"Refusal: the model stopped ({rec['stop_reason']})"
                elif not rec["response"].strip():
                    rec["error"] = "EmptyReply: the model returned no text"
    except Exception as e:  # noqa: BLE001
        rec["error"] = _scrub(f"{type(e).__name__}: {str(e)[:300]}", api_key)
    rec["latency_s"] = round(time.time() - t0, 2)
    return rec


def call_llm(system: str, user: str, kind: str, api_key: str, model: str | None = None, meta: dict | None = None,
             json_mode: bool = False) -> dict:
    if C.AI_PROVIDER == "anthropic":
        return call_claude(system, user, kind, api_key, model, meta)
    return call_gemini(system, user, kind, api_key, model, meta, json_mode)


# ---------------------------------------------------------------------------
# Response cache (disk). Only verified, error-free replies are stored. The key covers provider, kind, the
# forced model (if any) and the exact system + user prompt (which embeds the JSON pack, so new data = new key).
# A hit is logged with cache_hit = True and no API call.
# ---------------------------------------------------------------------------
_CLOCK = re.compile(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2}(\.\d+)?)?( ?IST|[+-]\d{2}:?\d{2}|Z)?")


def _cache_key(kind: str, system: str, user: str, model: str | None) -> str:
    """Retrieval clock times (fetched_at etc.) are blanked so a re-pull with identical figures still hits;
    any changed number, price, date-only field or question gives a new key."""
    import hashlib
    user = _CLOCK.sub("<time>", user)
    h = hashlib.sha256("\x1f".join([C.AI_PROVIDER, kind, model or "auto", system, user]).encode("utf-8"))
    return f"{kind}_{h.hexdigest()[:32]}"


def _cache_get(key: str) -> dict | None:
    f = C.AI_CACHE_DIR / f"{key}.json"
    if not f.exists() or (time.time() - f.stat().st_mtime) > C.AI_CACHE_TTL_H * 3600:
        return None
    try:
        rec = json.loads(f.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    rec.update(cache_hit=True, cached_at=rec.get("time"), time=D.ts(D.now_ist()), latency_s=0.0, tried=[])
    return rec


def _cache_put(key: str, rec: dict) -> None:
    if rec.get("error") or not (rec.get("verification") or {}).get("verified"):
        return
    C.AI_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    (C.AI_CACHE_DIR / f"{key}.json").write_text(json.dumps(rec, default=str, ensure_ascii=False), encoding="utf-8")


def call_claude(system: str, user: str, kind: str, api_key: str, model: str | None = None, meta: dict | None = None) -> dict:
    """One Messages API call. Returns {"text", "usage", "error"}; always logged."""
    model = model or C.AI_MODEL
    rec = {"time": D.ts(D.now_ist()), "kind": kind, "provider": "anthropic", "model": model, "system": system, "user": user,
           "response": None, "usage": None, "latency_s": None, "error": None, **(meta or {})}
    t0 = time.time()
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        kw = dict(model=model, max_tokens=C.AI_MAX_TOKENS, system=system,
                  messages=[{"role": "user", "content": user}])
        if C.AI_FALLBACKS:
            # if the model declines for policy reasons, the API re-runs the request on its default fallback
            resp = client.beta.messages.create(**kw, betas=["server-side-fallback-2026-07-01"], fallbacks=C.AI_FALLBACKS)
        else:
            resp = client.messages.create(**kw)
        text = "".join(getattr(b, "text", "") for b in resp.content if getattr(b, "type", "") == "text")
        rec["response"] = text
        rec["stop_reason"] = getattr(resp, "stop_reason", None)
        rec["served_by"] = getattr(resp, "model", None)
        rec["request_id"] = getattr(resp, "_request_id", None)
        rec["usage"] = {"input_tokens": getattr(resp.usage, "input_tokens", None),
                        "output_tokens": getattr(resp.usage, "output_tokens", None)}
        if rec["stop_reason"] == "max_tokens":
            rec["error"] = f"TruncatedOutput: reply hit max_tokens ({C.AI_MAX_TOKENS}); not shown"
        elif rec["stop_reason"] == "refusal":
            sd = getattr(resp, "stop_details", None)
            rec["error"] = f"Refusal: the model declined ({getattr(sd, 'category', None)})"
    except Exception as e:  # noqa: BLE001
        rec["error"] = f"{type(e).__name__}: {str(e)[:300]}"
    rec["latency_s"] = round(time.time() - t0, 2)
    return rec


def _pack_message(pack: dict, task: str) -> str:
    return f"{task}\n\nJSON:\n```json\n{json.dumps(pack, ensure_ascii=False, default=str, indent=1)}\n```"


UNRATED_RULES = """

This company is NOT RATED (see "scope" in the JSON). These rules override the ones above where they differ:
- Never write Add, Hold or Exit as advice. Verdict: "Not rated" plus scope.reason. Do not mention a score or a band.
- A metric with status "N/A" does not apply to this sector. Say so; never call it missing data or a red flag.
- Lead with "sector_analysis": its metrics, models and red_flags_triggered are chosen for this company's sector. KPIs in
  kpis_not_in_free_data are DATA NEEDED items, not weaknesses.
- Read every metric in the context of company.industry as named in the JSON. Compare with "peers" where values exist.
- "What would change the call" becomes **What to check next**. **Decision** becomes: "Not rated", then three numbered
  things to monitor, each naming a metric and its current value from the JSON."""


def _unrated(pack: dict) -> str:
    return UNRATED_RULES if pack.get("scope") else ""


def write_memo(pack: dict, api_key: str, model: str | None = None) -> dict:
    """Memo with one automatic retry if any number is not in the pack. Both calls are logged."""
    system = MEMO_SYSTEM.format(stakeholder=C.STAKEHOLDER) + _unrated(pack)
    user = _pack_message(pack, f"Write the memo on {pack['company']['name']} ({pack['company']['ticker']}).")
    ck = _cache_key("memo", system, user, model)
    hit = _cache_get(ck)
    if hit:
        hit["verification"] = verify_numbers(hit["response"], pack)     # re-check against today's pack
        _log(hit)
        if hit["verification"]["verified"]:
            return hit
    rec = call_llm(system, user, "memo", api_key, model)
    if rec["error"]:
        _log(rec)
        return rec
    rec["verification"] = verify_numbers(rec["response"], pack)
    _log(rec)
    if not rec["verification"]["verified"]:
        fix = (user + "\n\nYour previous draft used numbers that are NOT in the JSON: "
               + ", ".join(rec["verification"]["unmatched"]) + ". Rewrite the memo using only numbers from the JSON."
               + "\n\nPrevious draft:\n" + rec["response"])
        rec2 = call_llm(system, fix, "memo_retry", api_key, model)
        if not rec2["error"]:
            rec2["verification"] = verify_numbers(rec2["response"], pack)
            rec2["first_draft_unmatched"] = rec["verification"]["unmatched"]
        _log(rec2)
        out = rec2 if not rec2["error"] else rec
        _cache_put(ck, out)
        return out
    _cache_put(ck, rec)
    return rec


def answer_question(question: str, pack: dict, api_key: str, model: str | None = None) -> dict:
    system = QA_SYSTEM.format(stakeholder=C.STAKEHOLDER) + (
        "\nThe company is NOT RATED (see scope): never give Add, Hold or Exit. Status N/A means the metric does not "
        "apply to this sector." if pack.get("scope") else "")
    user = _pack_message(pack, f"Question: {question}")
    ck = _cache_key("qa", system, user, model)
    hit = _cache_get(ck)
    if hit:
        hit["verification"] = verify_numbers(hit["response"], pack)     # re-check against today's pack
        _log(hit)
        if hit["verification"]["verified"]:
            return hit
    rec = call_llm(system, user, "qa", api_key, model, {"question": question})
    if not rec["error"]:
        rec["verification"] = verify_numbers(rec["response"], pack)
    _log(rec)
    _cache_put(ck, rec)
    return rec


# ===========================================================================
# AI-6 Filing reader (optional). The model only READS the PDF text and quotes it; Python checks every quote
# against the text and runs its own keyword scan. Shown as a pointer; it never changes the score or the action.
# Course link: audit opinions and auditor changes as red flags (S9-10).
# ===========================================================================
FILING_SYSTEM = """You read Indian listed-company exchange filings (SEBI LODR Regulation 33 results packs).
Find every Independent Auditor's Report (or Limited Review Report) in the text and report, for each one:
scope (standalone / consolidated), report type (audit report / limited review), the audit firm, the report date,
the opinion or conclusion (one of: unmodified, qualified, adverse, disclaimer, not stated), and any Emphasis of
Matter, Material Uncertainty Related to Going Concern, Basis for Qualified Opinion, or Other Matter paragraphs.
Also list any sentences in the whole filing that mention related-party transactions, restatement of earlier
periods, or auditor resignation / change.
Rules:
- Use ONLY the text given. Every item needs a verbatim quote of at most 40 words copied exactly from the text, and
  the page number from the nearest [[PAGE n]] marker before it. Never paraphrase inside "quote".
- If something is not in the text, return an empty list or "not stated". Do not guess.
- Return JSON only, with this shape:
{"reports":[{"scope":"","report_type":"","auditor":"","report_date":"","opinion":"",
  "opinion_quote":{"page":0,"quote":""},
  "emphasis_of_matter":[{"page":0,"quote":""}],"going_concern":[{"page":0,"quote":""}],
  "qualification_basis":[{"page":0,"quote":""}],"other_matter":[{"page":0,"quote":""}]}],
 "related_party":[{"page":0,"quote":""}],"restatement":[{"page":0,"quote":""}],"auditor_change":[{"page":0,"quote":""}]}"""

_RESULT_WORDS = ("financial result", "revised outcome", "audited result")


def results_filings(sc, n: int | None = None) -> list[dict]:
    """Latest NSE results filings (PDF) for the company, newest first. Annual = period ended March 31."""
    if not C.ALLOW_NSE:
        return []
    out = []
    for a in (sc.nse or {}).get("announcements") or []:
        t, f = str(a.get("text") or ""), a.get("file")
        tl = t.lower()
        if not f or not str(f).lower().endswith(".pdf") or not any(w in tl for w in _RESULT_WORDS):
            continue
        m = re.search(r"period ended ([A-Za-z]+\.? ?\d{1,2},? ?\d{4})", t)
        out.append({"date": a.get("date"), "text": t, "url": f, "period": m.group(1) if m else None,
                    "revised": "revised" in tl})
    out.sort(key=lambda x: (pd.Timestamp(x["date"]) if pd.notna(x["date"]) else pd.Timestamp(0)), reverse=True)
    # a 'Revised outcome' filed the same day inherits the period of the original
    for x in out:
        if x["period"] is None:
            same = [y for y in out if y["period"] and pd.notna(x["date"]) and pd.notna(y["date"])
                    and pd.Timestamp(y["date"]).date() == pd.Timestamp(x["date"]).date()]
            x["period"] = same[0]["period"] if same else None
        x["annual"] = bool(x["period"] and re.search(r"mar", x["period"], re.I))
    seen, uniq = set(), []
    for x in out:                       # NSE often lists the same PDF twice (results + board meeting)
        if x["url"] in seen:
            continue
        seen.add(x["url"]); uniq.append(x)
    return uniq[: n or C.FILING_LIST_N]


def fetch_filing_text(url: str) -> dict:
    """Download the PDF and extract its text page by page (pypdf). Returns pages, sha256, error."""
    import hashlib
    import io

    import requests
    out = {"url": url, "pages": [], "sha256": None, "error": None, "fetched_at": D.ts(D.now_ist())}
    if not C.ALLOW_NSE:
        out["error"] = "NSE is off on a server (DEPLOYMENT.md)"
        return out
    try:
        r = requests.get(url, timeout=60, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                                                 "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"})
        r.raise_for_status()
        out["sha256"] = hashlib.sha256(r.content).hexdigest()
        import pypdf
        rd = pypdf.PdfReader(io.BytesIO(r.content))
        out["pages"] = [(pg.extract_text() or "") for pg in rd.pages]
        if sum(len(t) for t in out["pages"]) < 500:
            out["error"] = "PDF has no text layer (scanned image); OCR is not used. DATA NEEDED: read the auditor's report manually"
    except Exception as e:  # noqa: BLE001
        out["error"] = f"{type(e).__name__}: {str(e)[:200]}"
    return out


def _norm(t: str) -> str:
    t = t.lower()
    for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'), ("\u201d", '"'), ("\u2013", "-"), ("\u2014", "-"),
                 ("`", "'"), ("\ufb01", "fi"), ("\ufb02", "fl")):
        t = t.replace(a, b)
    return re.sub(r"[\s\"']+", "", t)


def _check_quote(q: dict, pages_norm: list[str]) -> dict:
    """Is the quote in the PDF text? On the page claimed, or elsewhere (page corrected)."""
    qt = (q or {}).get("quote") or ""
    n = _norm(qt)
    if len(n) < 12:
        return {**(q or {}), "verified": False, "why": "quote too short or empty"}
    pg = (q or {}).get("page")
    if isinstance(pg, int) and 1 <= pg <= len(pages_norm) and n in pages_norm[pg - 1]:
        return {**q, "verified": True, "found_page": pg}
    for i, t in enumerate(pages_norm, start=1):
        if n in t:
            return {**q, "verified": True, "found_page": i, "why": f"found on page {i}, not page {pg}"}
    joined = "".join(pages_norm)
    if n in joined:
        return {**q, "verified": True, "found_page": None, "why": "spans a page break"}
    return {**q, "verified": False, "why": "NOT found in the PDF text"}


_SCAN = {"qualified opinion": r"basis for qualified opinion|qualified opinion|except for the (effects|possible effects)",
         "adverse opinion": r"adverse opinion|do(es)? not give a true and fair view",
         "disclaimer of opinion": r"disclaimer of opinion|we do not express an opinion",
         "emphasis of matter": r"emphasis of matter|we draw attention to",
         "going concern uncertainty": r"material uncertainty related to going concern",
         "other matter": r"other matter",
         "restatement": r"restat",
         "auditor resignation": r"resign\w* .{0,40}auditor|auditor.{0,40}resign"}


def python_audit_scan(pages: list[str]) -> dict:
    """Keyword scan of the whole filing, independent of the LLM: {label: [pages]}."""
    out = {}
    for lab, pat in _SCAN.items():
        hits = [i for i, t in enumerate(pages, start=1) if re.search(pat, t, re.I | re.S)]
        out[lab] = hits
    return out


_OPINION_WORDS = {"unmodified": r"true and fair|in our opinion|nothing has come to our attention",
                  "qualified": r"except for|qualified",
                  "adverse": r"do(es)? not give|adverse",
                  "disclaimer": r"do not express|disclaim"}


def _python_opinion(pages: list[str], page: int | None) -> str | None:
    """Python's own reading of one report: the opinion page and the next one, strongest wording wins."""
    if not page or not (1 <= page <= len(pages)):
        return None
    t = " ".join(pages[page - 1: page + 1])
    if re.search(_SCAN["disclaimer of opinion"], t, re.I | re.S):
        return "disclaimer"
    if re.search(_SCAN["adverse opinion"], t, re.I | re.S):
        return "adverse"
    if re.search(_SCAN["qualified opinion"], t, re.I | re.S):
        return "qualified"
    if re.search(_OPINION_WORDS["unmodified"], t, re.I):
        return "unmodified"
    return None


def verify_filing(parsed: dict, pages: list[str]) -> dict:
    """Check every quote; check each opinion label against its own quote and the Python scan; list conflicts."""
    pn = [_norm(t) for t in pages]
    scan = python_audit_scan(pages)
    n_q = n_ok = 0
    conflicts = []
    reports = []
    for r in parsed.get("reports") or []:
        r = dict(r)
        oq = _check_quote(r.get("opinion_quote") or {}, pn)
        r["opinion_quote"] = oq
        n_q += 1; n_ok += oq["verified"]
        op = str(r.get("opinion") or "not stated").lower().strip()
        words = _OPINION_WORDS.get(op)
        r["opinion_consistent"] = bool(oq["verified"] and words and re.search(words, oq.get("quote", ""), re.I))
        r["python_opinion"] = _python_opinion(pages, oq.get("found_page"))
        if r["python_opinion"] and r["python_opinion"] != op:
            conflicts.append(f"{r.get('scope')} {r.get('report_type') or 'report'}: model says '{op}', Python reads "
                             f"'{r['python_opinion']}' on page(s) {oq.get('found_page')}-{oq.get('found_page') + 1}")
            r["opinion_consistent"] = False
        for k in ("emphasis_of_matter", "going_concern", "qualification_basis", "other_matter"):
            items = [_check_quote(q, pn) for q in (r.get(k) or [])]
            r[k] = items
            n_q += len(items); n_ok += sum(i["verified"] for i in items)
        reports.append(r)
    extra = {}
    for k in ("related_party", "restatement", "auditor_change"):
        items = [_check_quote(q, pn) for q in (parsed.get(k) or [])]
        extra[k] = items
        n_q += len(items); n_ok += sum(i["verified"] for i in items)
    if scan["emphasis of matter"] and not any(r["emphasis_of_matter"] for r in reports):
        conflicts.append(f"Python finds 'emphasis of matter' on page(s) {scan['emphasis of matter']} but the model listed none")
    if any(r["emphasis_of_matter"] for r in reports) and not scan["emphasis of matter"]:
        conflicts.append("model lists an emphasis of matter but the words do not appear in the filing")
    pages_read = {p for r in reports for p in ((r["opinion_quote"].get("found_page") or 0),
                                                 (r["opinion_quote"].get("found_page") or 0) + 1)}
    stray = [p for p in scan["qualified opinion"] + scan["adverse opinion"] + scan["disclaimer of opinion"] if p not in pages_read]
    if stray:
        conflicts.append(f"modified-opinion wording on page(s) {sorted(set(stray))} not linked to any report the model listed")
    ops = {str(r.get("opinion")).lower() for r in reports if r["opinion_quote"]["verified"] and r["opinion_consistent"]}
    return {"reports": reports, **extra, "python_scan": scan, "conflicts": conflicts,
            "quotes_checked": n_q, "quotes_verified": n_ok,
            "verified": bool(reports) and n_q == n_ok and not conflicts and all(r["opinion_consistent"] for r in reports),
            "opinions_confirmed": sorted(ops)}


def _parse_json(text: str) -> dict | None:
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        return json.loads(t)
    except Exception:  # noqa: BLE001
        m = re.search(r"\{.*\}", t, re.S)
        try:
            return json.loads(m.group(0)) if m else None
        except Exception:  # noqa: BLE001
            return None


def read_filing(filing: dict, api_key: str, model: str | None = None) -> dict:
    """AI-6. filing = one item of results_filings(). Cached by PDF hash + prompt version (one call per filing)."""
    doc = fetch_filing_text(filing["url"])
    base = {"time": D.ts(D.now_ist()), "kind": "filing_reader", "provider": C.AI_PROVIDER, "filing": filing.get("url"),
            "filing_date": str(filing.get("date")), "period": filing.get("period"), "pdf_sha256": doc["sha256"],
            "pages": len(doc["pages"]), "error": doc["error"]}
    if doc["error"]:
        _log(base)
        return {**base, "result": None}
    text = "".join(f"\n[[PAGE {i}]]\n{t}" for i, t in enumerate(doc["pages"], start=1))[: C.FILING_MAX_CHARS]
    user = f"Filing: {filing.get('text', '')[:300]}\nURL: {filing['url']}\n\nTEXT:\n{text}"
    ck = _cache_key("filing", FILING_SYSTEM, f"{C.FILING_PROMPT_VERSION}|{doc['sha256']}", model)
    hit = _cache_get(ck)
    if hit:
        parsed = _parse_json(hit.get("response"))
        if parsed is not None:
            hit["result"] = verify_filing(parsed, doc["pages"])
            hit["verification"] = {"verified": hit["result"]["verified"], "quotes_checked": hit["result"]["quotes_checked"],
                                   "quotes_verified": hit["result"]["quotes_verified"], "conflicts": hit["result"]["conflicts"]}
        _log(hit)
        hit["pages_text"] = doc["pages"]
        return hit
    rec = call_llm(FILING_SYSTEM, user, "filing_reader", api_key, model, json_mode=True)
    rec.update({k: v for k, v in base.items() if k not in ("time", "kind", "provider", "error")})
    rec["user"] = (user[:1500] + f"\n... [filing text truncated in the log: {len(user):,} chars sent, "
                   f"PDF sha256 {doc['sha256']}]")                  # keep the log small; the PDF is public
    if not rec["error"]:
        parsed = _parse_json(rec["response"])
        if parsed is None:
            rec["error"] = "BadJSON: the model reply was not valid JSON"
        else:
            rec["result"] = verify_filing(parsed, doc["pages"])
            rec["verification"] = {"verified": rec["result"]["verified"],
                                   "quotes_checked": rec["result"]["quotes_checked"],
                                   "quotes_verified": rec["result"]["quotes_verified"],
                                   "conflicts": rec["result"]["conflicts"]}
    _log(rec)
    if rec.get("result") is not None and not rec["error"]:
        # cache even if some quotes failed: the verification travels with it and the PDF will not change
        C.AI_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        (C.AI_CACHE_DIR / f"{ck}.json").write_text(json.dumps(rec, default=str, ensure_ascii=False), encoding="utf-8")
    rec["pages_text"] = doc["pages"]
    return rec


# ===========================================================================
# 5. What-if engine (Python)
# ===========================================================================
def _add(sc, f, fy, delta, why):
    v = sc.v(f, fy)
    if not (v is None or (isinstance(v, float) and math.isnan(v))):
        sc.values.at[f, fy] = v + delta
        sc.prov[(f, fy)] = sc.prov.get((f, fy), "") + f" | WHAT-IF: {why}"


def apply_whatif(sc, fy, dso_days=None, interest_rate=None, ebitda_margin=None):
    """Return (scenario StdCompany, list of assumption notes). The balance sheet stays balanced.
      EBITDA margin m: cost of revenue falls by the EBITDA change; tax at the effective rate;
                       after-tax gain lands in cash, CFO and equity.
      Interest rate r: finance costs = r x average total debt; tax shield at the effective rate;
                       CFO moves only by the tax effect (Ind AS practice: interest paid sits in financing).
      Debtor days d:   receivables = d / 365 x revenue; cash and CFO move the other way;
                       any cash shortfall is funded by current borrowings."""
    s = copy.deepcopy(sc)
    notes = []
    v = s.v
    t = v("tax_rate", fy)
    if t is None or math.isnan(t) or not (0 <= t < 1):
        t = 0.0
        notes.append("effective tax rate unavailable: tax effects set to zero")
    p = s.prior(fy)

    if ebitda_margin is not None and not math.isnan(v("revenue", fy)) and not math.isnan(v("ebitda", fy)):
        d = ebitda_margin * v("revenue", fy) - v("ebitda", fy)
        at = d * (1 - t)
        for f in ("ebitda", "ebit", "operating_income", "pbt"):
            _add(s, f, fy, d, f"EBITDA margin {ebitda_margin:.1%}")
        _add(s, "cogs", fy, -d, "cost saving assumed in cost of revenue")
        _add(s, "gross_profit", fy, d, "EBITDA margin")
        _add(s, "tax", fy, d * t, "tax at effective rate")
        for f in ("net_income", "ni_cont", "cfo", "cash", "cash_sti", "current_assets", "total_assets",
                  "equity", "total_equity_gross", "retained"):
            _add(s, f, fy, at, "after-tax EBITDA change")
        notes.append(f"EBITDA margin set to {ebitda_margin:.1%}: EBITDA change Rs {d:,.1f} cr, after tax Rs {at:,.1f} cr")

    if interest_rate is not None and p and not any(math.isnan(x) for x in (v("total_debt", fy), v("total_debt", p), v("interest", fy))):
        new_int = interest_rate * (v("total_debt", fy) + v("total_debt", p)) / 2
        d = new_int - abs(v("interest", fy))
        _add(s, "interest", fy, d, f"interest rate {interest_rate:.1%}")
        _add(s, "pbt", fy, -d, "interest change")
        _add(s, "tax", fy, -d * t, "tax shield")
        for f in ("net_income", "ni_cont"):
            _add(s, f, fy, -d * (1 - t), "after-tax interest change")
        _add(s, "cfo", fy, d * t, "tax effect only (interest paid in financing)")
        for f in ("cash", "cash_sti", "current_assets", "total_assets", "equity", "total_equity_gross", "retained"):
            _add(s, f, fy, -d * (1 - t), "after-tax interest paid")
        notes.append(f"Interest rate set to {interest_rate:.1%} on average debt: finance costs change Rs {d:,.1f} cr")

    if dso_days is not None and not math.isnan(v("revenue", fy)) and not math.isnan(v("receivables", fy)):
        d = dso_days / 365 * v("revenue", fy) - v("receivables", fy)
        cash = v("cash_sti", fy)
        cash = 0.0 if math.isnan(cash) else cash
        cash_drop = min(d, cash) if d > 0 else d
        borrow = max(d - cash, 0.0) if d > 0 else 0.0
        _add(s, "receivables", fy, d, f"debtor days {dso_days:.0f}")
        _add(s, "cfo", fy, -d, "working-capital change")
        for f in ("cash", "cash_sti"):
            _add(s, f, fy, -cash_drop, "collections change")
        for f in ("current_assets", "total_assets"):
            _add(s, f, fy, d - cash_drop, "receivables less cash")
        if borrow > 0:
            for f in ("current_debt", "total_debt", "current_liab", "total_liab"):
                _add(s, f, fy, borrow, "cash shortfall funded by current borrowings")
            notes.append(f"cash shortfall of Rs {borrow:,.1f} cr funded by current borrowings")
        notes.append(f"Debtor days set to {dso_days:.0f}: receivables change Rs {d:,.1f} cr, CFO change Rs {-d:,.1f} cr")
    return s, notes


def run_whatif(sc, an, deflator_fn, dso_days=None, interest_rate=None, ebitda_margin=None) -> dict:
    fy = an["fy"]
    s, notes = apply_whatif(sc, fy, dso_days, interest_rate, ebitda_margin)
    res = SC.compute_year(s, fy, deflator_fn(fy))
    pe, pocf = M.m_valuation(s, fy, live=True)
    res["pe"], res["pocf"] = pe, pocf
    res["cv_pe"] = M.m_cash_verified_pe(s, fy, res["cfo_pat_3y"])
    SC.apply_scope(s, res)
    e = SC.ets(res, unrated=s.scope.get("unrated"))
    scen = {**an, "latest": res, "ets": e, "years": {**an["years"], fy: res}}
    scen["knockouts"] = SC.knockouts(s, scen)
    scen["decision"] = SC.decide(scen, an["peer"]["cv_pe_median"])
    rows = []
    for mid in ("dscr", "cfo_pat_3y", "cce", "sloan", "dso", "cost_of_debt", "m_score", "altman_z", "ohlson_p", "cv_pe"):
        b, n = an["latest"].get(mid), res.get(mid)
        rows.append({"metric": (b or n).name, "base": display(b) or (b.status if b else "-"),
                     "scenario": display(n) or n.status, "deck": (b or n).deck})
    return {"ets_base": an["ets"]["ets"], "ets_scen": e["ets"], "action_base": an["decision"]["action"],
            "action_scen": scen["decision"]["action"], "reason_scen": scen["decision"]["reason"],
            "dscr_base": an["latest"]["dscr"].value if "dscr" in an["latest"] else None,
            "dscr_scen": res["dscr"].value, "table": pd.DataFrame(rows), "notes": notes,
            "knockouts": scen["knockouts"], "pillars": e["pillars"]}
