"""
universe.py - any NSE-listed equity, on demand (Stage 6).

  fetch_master()     list of NSE equities: symbol, name, ISIN, series (no financial data)
  yahoo_ticker()     NSE symbol -> Yahoo ticker (RELIANCE -> RELIANCE.NS)
  suggest_peers()    same Yahoo industry on NSE, nearest market cap
  scope_for()        which models may be used for this company, and why

Only the selected company and its peers are ever fetched. The five EMS companies (config.FOCAL + PEERS)
are the validated case study: they keep every model, the Earnings Trust Score and the action. Every other
company is "Not rated" until the sector methodology is integrated: metrics whose applicability is
established are shown, the rest are N/A with the reason.
"""

from __future__ import annotations

import gzip
import json
import math
import re

import pandas as pd
import requests

import config as C
import data_fetch as D
import sector_engine as SE

CASE_STUDY = [C.FOCAL] + C.PEERS
_SYMBOL = re.compile(r"^[A-Z0-9&\-]{1,20}$")


def is_case_study(ticker: str) -> bool:
    return ticker in CASE_STUDY


def symbol_of(ticker: str) -> str:
    return ticker.rsplit(".", 1)[0] if ticker.endswith(".NS") else ticker


def yahoo_ticker(text: str) -> str | None:
    """NSE symbol (or Yahoo ticker) typed by the user -> Yahoo ticker. None if it cannot be a symbol."""
    s = symbol_of(str(text or "").strip().upper())
    return f"{s}.NS" if _SYMBOL.match(s) else None


# ---------------------------------------------------------------------------
# Company master list
# ---------------------------------------------------------------------------
def fetch_master(refresh: bool = False) -> dict:
    """Pull record; payload = [{symbol, name, isin, series}]. Cached 24 h. Company shares only: series in
    config.MASTER_SERIES and ISIN starting INE (drops ETFs, bonds, government paper, REIT/InvIT units)."""
    def _m():
        r = requests.get(C.MASTER_URL, timeout=60)
        r.raise_for_status()
        rows, seen = [], set()
        for x in json.loads(gzip.decompress(r.content)):
            sym = str(x.get("trading_symbol") or "").strip()
            if (x.get("segment") != "NSE_EQ" or x.get("instrument_type") not in C.MASTER_SERIES
                    or not str(x.get("isin") or "").startswith("INE") or not _SYMBOL.match(sym) or sym in seen):
                continue
            seen.add(sym)
            rows.append({"symbol": sym, "name": (x.get("short_name") or x.get("name") or sym).strip(),
                         "legal_name": (x.get("name") or "").strip(), "isin": x["isin"], "series": x["instrument_type"]})
        if len(rows) < C.MASTER_MIN_ROWS:
            raise D.EmptyData(f"only {len(rows)} equities in the master file")
        return sorted(rows, key=lambda r_: r_["name"].upper())
    return D._run("MASTER__nse_equities", "-", "Upstox instruments file", C.MASTER_URL, _m, refresh,
                  ttl_hours=C.MASTER_TTL_HOURS)


def names_from(master: dict) -> dict:
    """{yahoo ticker: 'Reliance Industries (RELIANCE)'}; the case study first."""
    rows = master.get("payload") or []
    out = {t: f"{C.CASE_STUDY_NAMES[t]} ({symbol_of(t)})" for t in CASE_STUDY}
    for r in rows:
        out.setdefault(f"{r['symbol']}.NS", f"{r['name']} ({r['symbol']})")
    return out


# ---------------------------------------------------------------------------
# Peers
# ---------------------------------------------------------------------------
def _yahoo_industry(info: dict) -> str | None:
    ind = info.get("industry")
    return ind.replace(" - ", "\u2014") if ind else None      # the screener spells 'Banks - Regional' with an em dash


def suggest_peers(ticker: str, info: dict, known: set | None = None, n: int | None = None) -> tuple[list[str], str]:
    """(tickers, how). Same Yahoo industry, NSE-listed, nearest market cap (log distance). One screener call,
    cached 24 h per industry. Returns ([], reason) rather than guessing."""
    n = n or C.PEER_COUNT
    if is_case_study(ticker):
        return [t for t in CASE_STUDY if t != ticker], "validated EMS case-study peers"
    if not C.ALLOW_YAHOO:
        import providers as P
        import auto_filings as A
        sec = {**A.sector_ids(), **C.FILING_SECTORS}
        sid = sec.get(ticker)
        same = [t for t in P.available() if t != ticker and sid and sec.get(t) == sid]
        same.sort(key=lambda t: t not in C.FILING_SECTORS)          # hand-checked accounts first
        same = same[:n]
        return same, ("same sector, with accounts in the app" if same else "no other company of this sector has accounts in the app: add one under Data sources")
    ind = _yahoo_industry(info)
    if not ind:
        return [], "no industry classification on Yahoo: pick peers by hand"

    def _s():
        import yfinance as yf
        Q = yf.EquityQuery
        q = Q("and", [Q("eq", ["region", "in"]), Q("eq", ["exchange", "NSI"]), Q("eq", ["industry", ind])])
        r = yf.screen(q, size=250, sortField="intradaymarketcap", sortAsc=False)
        return [{"ticker": x["symbol"], "mcap": x.get("marketCap")} for x in r.get("quotes", []) if x.get("symbol")]

    key = "SCREEN__" + re.sub(r"[^A-Za-z0-9]+", "_", ind)
    p = D._run(key, "-", "yfinance", f"yf.screen(region=in, exchange=NSI, industry='{ind}')", _s, False,
               ttl_hours=C.MASTER_TTL_HOURS)
    rows = [r for r in (p["payload"] or []) if r["mcap"]]
    if not rows:
        return [], f"peer screen returned nothing for '{ind}' ({p.get('error') or 'no rows'}): pick peers by hand"
    me = info.get("marketCap") or next((r["mcap"] for r in rows if r["ticker"] == ticker), None)
    rows = [r for r in rows if r["ticker"] != ticker and (not known or r["ticker"] in known)]
    if me:
        rows.sort(key=lambda r: abs(math.log(r["mcap"] / me)))
    out = [r["ticker"] for r in rows[:n]]
    return out, (f"same Yahoo industry ({info.get('industry')}), nearest market cap" if out
                 else f"no other NSE company in Yahoo industry '{info.get('industry')}'")


# ---------------------------------------------------------------------------
# Applicability (sector gate from the methodology registry, sector_engine.py)
# ---------------------------------------------------------------------------
NOT_RATED = "Earnings Trust Score and Add / Hold / Exit are validated only on the EMS case study. Sector analysis below"
# engine metric -> registry model that decides whether it may be used
MODEL_GATE = {"altman_z": "altman_z_1968", "ohlson_t": "ohlson_o_1980", "ohlson_p": "ohlson_o_1980", "m_score": "beneish_m_8",
              "c_score": "montier_c", "f_score": "piotroski_f",
              **{f"beneish_{k}": "beneish_m_8" for k in ("dsri", "gmi", "aqi", "sgi", "depi", "sgai", "lvgi", "tata")}}


def scope_for(ticker: str, sc, case_study_view: bool) -> dict:
    """{} = full models (the EMS case study in its own peer set). Otherwise the sector gate from the methodology registry."""
    if case_study_view and is_case_study(ticker):
        return {}
    info = sc.raw.get("info") or {}
    sec = SE.resolve(ticker, info, sc)
    fin = sec["financial"] is not False
    out = {"sec": sec, "family": "financial" if sec["financial"] else "unknown" if fin else "non_financial", "family_label": sec["name"],
           "why": f"{sec['how']}; confidence: {sec['confidence']}", "unrated": NOT_RATED, "sector": info.get("sector"),
           "industry": info.get("industry"), "only": None, "blocked": {}, "caution": {}, "alerts": None,
           "label": sec["name"] + (f" ({info['industry']})" if info.get("industry") else "")}
    if fin:
        out["only"] = C.SECTOR_NEUTRAL_METRICS
        out["only_reason"] = ("N/A: built for non-financial companies (Beneish excludes financials, S7-8)" if sec["financial"]
                              else "N/A: sector not classified, so applicability is not established")
        out["alerts"] = ["A5", "A12"]
    else:
        for mid, model in MODEL_GATE.items():
            row = SE.model_row(model, sec)
            if row["applicability"] == "not_applicable":
                out["blocked"][mid] = f"N/A for {sec['name']}: {row['rationale']}"
            elif row["applicability"] != "applicable":
                out["caution"][mid] = row["required_adjustments"] or row["rationale"]
    return out


def sector_of(ticker: str, sc) -> dict:
    return sc.scope["sec"] if sc.scope else SE.resolve(ticker, sc.raw.get("info") or {}, sc)


def data_checks(sc, an: dict) -> list[str]:
    """Does Yahoo agree with itself? Its annual statements can be on another accounting basis (e.g. a US filing) or
    sit oddly with its own quarterly balance sheet. Flagged, never corrected."""
    out = []
    pb = (an.get("latest") or {}).get("pb")
    own = (sc.raw.get("info") or {}).get("priceToBook")
    if pb is not None and pb.value and own and own > 0 and abs(pb.value / own - 1) > C.DATA_CHECK_GAP:
        out.append(f"DATA CHECK: P/B from Yahoo's annual statements is {pb.value:.2f}x but Yahoo's own P/B is {own:.2f}x. "
                   "Book value may have moved since year-end, or the annual figures may be on another accounting basis. "
                   "Check the annual report before using them.")
    return out


def apply_scopes(std: dict, case_study_view: bool) -> None:
    for t, sc in std.items():
        sc.scope = scope_for(t, sc, case_study_view)


def blocked_reason(scope: dict, mid: str) -> str | None:
    if not scope:
        return None
    if scope.get("only") is not None and mid not in scope["only"]:
        return scope["only_reason"]
    return scope["blocked"].get(mid)


def scope_table(scope: dict, res: dict) -> pd.DataFrame:
    """One row per metric: available / N/A and why (Methodology tab, Excel sheet 'Scope')."""
    rows = []
    for mid, r in res.items():
        why = blocked_reason(scope, mid)
        caution = scope.get("caution", {}).get(mid)
        rows.append({"metric": r.name, "id": mid, "state": "N/A (sector)" if why else
                     ("available" if r.value is not None or r.status == "ok" else r.status) + (", use with caution" if caution else ""),
                     "why": why or caution or r.note, "deck": r.deck})
    return pd.DataFrame(rows).sort_values(["state", "metric"])
