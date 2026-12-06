"""
diagnose.py - check, on THIS machine, whether every live source the dashboard needs can be reached and
whether the raw fields map onto the schema. Makes fresh calls; never reads or writes the data cache.

    python diagnose.py                    # all five companies, NSE included
    python diagnose.py --tickers KAYNES.NS --no-nse
    python diagnose.py --quick            # hosts, versions and secrets only

Writes diagnostic_report.txt and diagnostic_report.json next to this file (both git-ignored).
The API key is never printed: only whether it is present.

The app calls run_diagnostics() from the Data & sources tab, which is how to see what
Streamlit Cloud's servers can reach.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import platform
import ssl
import sys
import time
import traceback
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import requests

import config as C
import standardise as S

HOSTS = [
    "https://query1.finance.yahoo.com",
    "https://query2.finance.yahoo.com",
    "https://fc.yahoo.com",
    "https://www.nseindia.in",
    "https://www.nseindia.com",
    "https://nsearchives.nseindia.in",
    "https://api.worldbank.org",
    "https://generativelanguage.googleapis.com",
]
PACKAGES = ["yfinance", "curl_cffi", "nsepython", "pandas", "numpy", "pyarrow", "requests", "openpyxl",
            "plotly", "streamlit"]
PROXY_VARS = ["HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy",
              "REQUESTS_CA_BUNDLE", "SSL_CERT_FILE", "CURL_CA_BUNDLE"]
YF_FRAMES = {"income_stmt": "is", "balance_sheet": "bs", "cashflow": "cf",
             "quarterly_income_stmt": None, "quarterly_balance_sheet": None, "quarterly_cashflow": None}

# Fields that standardise fills by derivation when Yahoo has no direct label (not a gap by themselves)
DERIVED_FIELDS = {
    "tax_rate": "always derived: tax expense / PBT",
    "securities": "derived: sum of non-current investment lines (standardise.NONCURRENT_INV_LABELS)",
    "dividends": "derived from Yahoo dividend events (Ticker.dividends) when the cash-flow line is absent",
}

# Schema fields each headline metric needs (fallback derivations in standardise._derive can fill some)
METRIC_FIELDS = {
    "Sloan ratio (S7-8)": ["net_income", "cfo", "total_assets"],
    "CF accrual (S7-8)": ["net_income", "cfo", "cfi", "total_assets", "cash_sti", "total_liab", "total_debt"],
    "CCE (S3-4)": ["cfo", "ebitda"],
    "DSO / DIO / DPO (S1-2)": ["receivables", "inventory", "payables", "revenue", "cogs"],
    "ROIC (S7-8)": ["operating_income", "tax_rate", "equity", "total_debt", "cash_sti"],
    "SGR (S11-12)": ["net_income", "equity", "dividends"],
    "Beneish M (S7-8)": ["receivables", "revenue", "cogs", "current_assets", "net_ppe", "securities",
                         "total_assets", "da", "sga", "current_liab", "lt_debt", "ni_cont", "cfo"],
    "Montier C (S7-8)": ["net_income", "cfo", "receivables", "inventory", "other_ca", "da", "gross_ppe", "total_assets"],
    "Piotroski F (S7-8)": ["net_income", "total_assets", "cfo", "lt_debt", "current_assets", "current_liab",
                           "shares", "revenue", "cogs"],
    "Altman Z (S7-8)": ["current_assets", "current_liab", "retained", "ebit", "total_liab", "revenue", "total_assets", "shares"],
    "Ohlson O (S9-10)": ["total_assets", "total_liab", "current_assets", "current_liab", "net_income", "da"],
    "DSCR proxy (beyond course)": ["ebitda", "tax", "interest", "debt_repaid"],
    "A9 other income": ["other_income", "unusual_items", "pbt"],
}


def _now():
    return datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d %H:%M:%S IST")


def _err(e):
    return f"{type(e).__name__}: {str(e)[:160]}"


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------
def check_environment() -> dict:
    vers = {}
    for p in PACKAGES:
        try:
            m = importlib.import_module(p)
            vers[p] = getattr(m, "__version__", "installed (no __version__)")
        except Exception as e:  # noqa: BLE001
            vers[p] = f"NOT IMPORTABLE ({type(e).__name__}: {str(e)[:120]})"
    return {
        "python": sys.version.split()[0],
        "python_ok_for_cloud": sys.version_info[:2] in ((3, 11), (3, 12)),
        "os": f"{platform.system()} {platform.release()}",
        "packages": vers,
        "proxy_env": {k: ("set" if os.environ.get(k) else "-") for k in PROXY_VARS if os.environ.get(k)},
        "openssl": ssl.OPENSSL_VERSION,
    }


def check_hosts() -> list[dict]:
    out = []
    for h in [h for h in HOSTS if (C.ALLOW_NSE or "nse" not in h) and (C.ALLOW_YAHOO or "yahoo" not in h)]:
        t0 = time.time()
        try:
            r = requests.get(h + "/", timeout=12, headers={"User-Agent": "Mozilla/5.0"}, allow_redirects=True)
            out.append({"host": h, "reachable": True, "http": r.status_code, "final_url": r.url,
                        "ms": int((time.time() - t0) * 1000)})
        except requests.exceptions.SSLError as e:
            out.append({"host": h, "reachable": False, "error": "SSL: " + _err(e)})
        except Exception as e:  # noqa: BLE001
            out.append({"host": h, "reachable": False, "error": _err(e)})
    return out


KEY_NAME = "ANTHROPIC_API_KEY" if C.AI_PROVIDER == "anthropic" else "GEMINI_API_KEY"


def check_secrets() -> dict:
    """Only presence, never the value. With a Gemini key, also lists the free models it can call
    (GET /models: no text is generated, so no quota is used)."""
    res = {"key_name": KEY_NAME, "env_key": bool(os.environ.get(KEY_NAME)), "secrets_toml": False,
           "secrets_toml_has_key": False, "streamlit_secrets_has_key": None}
    p = C.ROOT / ".streamlit" / "secrets.toml"
    if p.exists():
        res["secrets_toml"] = True
        try:
            import tomllib
            res["secrets_toml_has_key"] = bool(tomllib.loads(p.read_text(encoding="utf-8")).get(KEY_NAME))
        except Exception as e:  # noqa: BLE001
            res["secrets_toml_error"] = type(e).__name__
    try:
        from streamlit.runtime import exists
        if exists():
            import streamlit as st
            res["streamlit_secrets_has_key"] = KEY_NAME in st.secrets
    except Exception:  # noqa: BLE001
        pass
    key_txt = ""
    if res["secrets_toml_has_key"]:
        try:
            import tomllib
            key_txt = str(tomllib.loads(p.read_text(encoding="utf-8")).get(KEY_NAME, ""))
        except Exception:  # noqa: BLE001
            key_txt = ""
    if not key_txt:
        key_txt = os.environ.get(KEY_NAME, "")
    if not key_txt and res["streamlit_secrets_has_key"]:
        try:
            import streamlit as st
            key_txt = str(st.secrets[KEY_NAME])
        except Exception:  # noqa: BLE001
            key_txt = ""
    res["key_looks_like_placeholder"] = "REPLACE" in key_txt.upper() if key_txt else None
    if key_txt and not res["key_looks_like_placeholder"] and C.AI_PROVIDER == "gemini":
        import ai_layer as AI
        models, err = AI.gemini_models(key_txt, refresh=True)
        res["gemini_models_ok"] = err is None
        res["gemini_models"] = models[:8]
        if err:
            res["gemini_models_error"] = err
    return res


# ---------------------------------------------------------------------------
# yfinance per ticker
# ---------------------------------------------------------------------------
def _fy_range(df: pd.DataFrame):
    if df is None or df.empty:
        return []
    return sorted({S.fy_label(c) for c in df.columns}, key=lambda s: int(s[2:]))


def _field_map(frames: dict) -> dict:
    """For each schema field: which label hit, and how many fiscal years carry a value."""
    out = {}
    for fld, _lab, _unit, cands in S.SCHEMA:
        hit, years = None, 0
        for fr, lab in cands:
            df = frames.get(fr)
            if df is None or df.empty:
                continue
            labs = lab if isinstance(lab, tuple) else (lab,)
            if all(x in df.index for x in labs):
                sub = df.loc[list(labs)]
                n = int(sub.notna().all(axis=0).sum())
                if n:
                    hit, years = " + ".join(labs), n
                    break
        out[fld] = {"label": hit, "years": years}
    return out


def check_ticker(ticker: str) -> dict:
    import yfinance as yf
    res = {"ticker": ticker, "frames": {}, "errors": []}
    try:
        t = yf.Ticker(ticker)
    except Exception as e:  # noqa: BLE001
        res["errors"].append("Ticker(): " + _err(e))
        return res
    frames = {}
    for attr, short in YF_FRAMES.items():
        try:
            df = getattr(t, attr)
            ok = isinstance(df, pd.DataFrame) and not df.empty
            fys = _fy_range(df) if ok else []
            res["frames"][attr] = {"rows": int(df.shape[0]) if ok else 0, "cols": int(df.shape[1]) if ok else 0,
                                   "first_FY": fys[0] if fys else None, "last_FY": fys[-1] if fys else None}
            if short and ok:
                frames[short] = df
        except Exception as e:  # noqa: BLE001
            res["frames"][attr] = {"error": _err(e)}
    fmap = _field_map(frames)
    bs = frames.get("bs")
    for fld, how in DERIVED_FIELDS.items():
        if not fmap.get(fld, {}).get("label"):
            ok = fld != "securities" or (bs is not None and any(l in bs.index for l in S.NONCURRENT_INV_LABELS))
            fmap[fld] = {"label": f"[{how}]" if ok else None, "years": None}
    res["fields"] = fmap
    res["fields_hit"] = sum(1 for v in fmap.values() if v["label"])
    res["fields_total"] = len(fmap)
    res["fields_missing"] = [k for k, v in fmap.items() if not v["label"] and S.UNIT.get(k) != "ratio"]
    res["metrics"] = {m: {"missing_fields": [f for f in fs if not fmap.get(f, {}).get("label")]}
                      for m, fs in METRIC_FIELDS.items()}
    try:
        h = t.history(period=C.PRICE_HISTORY_PERIOD, auto_adjust=False)
        res["history"] = {"rows": len(h), "first": str(h.index.min().date()) if len(h) else None,
                          "last": str(h.index.max().date()) if len(h) else None}
    except Exception as e:  # noqa: BLE001
        res["history"] = {"error": _err(e)}
    try:
        fi = t.fast_info
        res["fast_info"] = {k: (fi[k] is not None) for k in ("last_price", "market_cap", "shares")}
    except Exception as e:  # noqa: BLE001
        res["fast_info"] = {"error": _err(e)}
    try:
        d = t.dividends
        res["dividends"] = {"events": int(len(d)), "last": str(d.index.max().date()) if len(d) else None}
    except Exception as e:  # noqa: BLE001
        res["dividends"] = {"error": _err(e)}
    return res


# ---------------------------------------------------------------------------
# NSE and World Bank
# ---------------------------------------------------------------------------
def check_nse(symbols: list[str]) -> dict:
    import data_fetch as D
    out = {"endpoints": [], "pledge_site_check": None}
    for sym in symbols:
        for key, path in D.nse_endpoints(sym).items():
            try:
                data, url = D._nse_get(path)
                recs = data.get("data") if isinstance(data, dict) else data
                keys = sorted(recs[0].keys())[:12] if isinstance(recs, list) and recs and isinstance(recs[0], dict) else []
                out["endpoints"].append({"symbol": sym, "endpoint": key, "ok": True, "url": url,
                                         "records": len(recs) if isinstance(recs, list) else None, "keys": keys})
            except Exception as e:  # noqa: BLE001
                out["endpoints"].append({"symbol": sym, "endpoint": key, "ok": False, "error": _err(e)})
            time.sleep(C.NSE_PAUSE_SECONDS)
    try:
        out["pledge_site_check"] = D._pledge_site_check()
    except Exception as e:  # noqa: BLE001
        out["pledge_site_check"] = {"error": _err(e)}
    return out


def check_worldbank() -> dict:
    try:
        r = requests.get(C.WORLD_BANK_DEFLATOR_URL, timeout=20)
        r.raise_for_status()
        rows = [x for x in (r.json()[1] or []) if x.get("value") is not None]
        yrs = sorted(int(x["date"]) for x in rows)
        return {"ok": True, "years": f"{yrs[0]}-{yrs[-1]}" if yrs else None, "n": len(yrs)}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": _err(e)}


# ---------------------------------------------------------------------------
# Recommendations
# ---------------------------------------------------------------------------
def recommend(rep: dict) -> list[str]:
    rec = []
    env = rep["environment"]
    if not env["python_ok_for_cloud"]:
        rec.append(f"Python {env['python']}: use 3.11 (Streamlit Cloud: Advanced settings). numpy 1.26.4 has no 3.13 wheels.")
    bad = [p for p, v in env["packages"].items() if str(v).startswith("NOT")]
    if bad:
        rec.append(f"Install missing packages: pip install -r requirements.txt (missing: {', '.join(bad)}).")
    if env["proxy_env"]:
        rec.append(f"Proxy variables set ({', '.join(env['proxy_env'])}). If hosts fail, the proxy may block them.")
    hosts = {h["host"]: h for h in rep["hosts"]}
    if not any(hosts.get(h, {}).get("reachable") for h in ("https://query1.finance.yahoo.com", "https://query2.finance.yahoo.com")):
        rec.append("Yahoo Finance unreachable: environment/network block, not a code issue. Statements and prices will fail.")
    if not hosts.get("https://generativelanguage.googleapis.com", {}).get("reachable"):
        rec.append("generativelanguage.googleapis.com unreachable: the AI Analyst tab cannot work from this network.")
    for t in rep.get("tickers", []):
        fr = t.get("frames", {})
        if not fr.get("income_stmt", {}).get("rows"):
            rec.append(f"{t['ticker']}: no annual income statement. Check the ticker, or Yahoo rate limiting (wait and retry).")
        elif t.get("fields_missing"):
            rec.append(f"{t['ticker']}: schema fields with no Yahoo label: {', '.join(t['fields_missing'])} "
                       "(some are filled by standardise._derive; the rest show DATA NEEDED).")
        if t.get("history", {}).get("rows", 0) == 0:
            rec.append(f"{t['ticker']}: no price history; the NSE historicalOR fallback will be used if NSE is reachable.")
    nse = rep.get("nse")
    if nse:
        failed = [e for e in nse["endpoints"] if not e["ok"]]
        if failed and len(failed) == len(nse["endpoints"]):
            rec.append("All NSE calls failed: NSE blocks this network (common for cloud IPs). Pillar P5 will show "
                       "'insufficient data' and a banner. Disclose this for the deployed app.")
        elif failed:
            rec.append(f"{len(failed)} NSE call(s) failed: " + "; ".join(f"{e['symbol']} {e['endpoint']}" for e in failed[:5]))
        sc = nse.get("pledge_site_check") or {}
        if sc.get("unavailable_site_wide"):
            rec.append("NSE pledge dataset is empty site-wide (NUMBER_OF_COMPANY = 0): pledge % shows DATA NEEDED, never 0.")
    if not rep["worldbank"].get("ok"):
        rec.append("World Bank deflator failed: the Ohlson size term (and Ohlson P) will be missing.")
    s = rep["secrets"]
    if not (s["secrets_toml_has_key"] or s["env_key"] or s.get("streamlit_secrets_has_key")):
        rec.append(f"No {s['key_name']}: copy .streamlit\\secrets.toml.example to secrets.toml and paste the key. "
                   "Memo and Q&A stay disabled until then.")
    elif s.get("key_looks_like_placeholder"):
        rec.append("secrets.toml still holds the placeholder key: paste the real key.")
    elif s.get("gemini_models_ok") is False:
        rec.append(f"The Gemini key was rejected or the API is off: {s.get('gemini_models_error')}")
    elif s.get("gemini_models_ok") and not s.get("gemini_models"):
        rec.append("The Gemini key works but no free Flash text model is listed for it.")
    return rec or ["No problems found."]


# ---------------------------------------------------------------------------
# Run + report
# ---------------------------------------------------------------------------
def run_diagnostics(tickers=None, include_nse=True, quick=False, progress=None) -> dict:
    tickers = tickers or [C.FOCAL] + C.PEERS
    say = progress or (lambda m: None)
    rep = {"run_at": _now(), "environment": check_environment()}
    say("hosts")
    rep["hosts"] = check_hosts()
    rep["secrets"] = check_secrets()
    say("World Bank")
    rep["worldbank"] = check_worldbank()
    if not quick:
        rep["tickers"] = []
        for tk in tickers if C.ALLOW_YAHOO else []:
            say(f"yfinance {tk}")
            try:
                rep["tickers"].append(check_ticker(tk))
            except Exception as e:  # noqa: BLE001
                rep["tickers"].append({"ticker": tk, "errors": [_err(e), traceback.format_exc(limit=2)]})
        if include_nse and C.ALLOW_NSE:
            say("NSE")
            rep["nse"] = check_nse([t.split(".")[0] for t in tickers])
    rep["recommendations"] = recommend(rep)
    return rep


def to_text(rep: dict) -> str:
    L = [f"DIAGNOSTIC REPORT  {rep['run_at']}", "=" * 96]
    e = rep["environment"]
    L += [f"Python {e['python']} on {e['os']}  ({e['openssl']})",
          "Packages: " + ", ".join(f"{k} {v}" for k, v in e["packages"].items()),
          "Proxy env vars: " + (", ".join(e["proxy_env"]) or "none"), "", "HOSTS"]
    for h in rep["hosts"]:
        L.append(f"  {'OK  ' if h['reachable'] else 'FAIL'} {h['host']:<38} "
                 + (f"HTTP {h['http']} {h['ms']} ms -> {h['final_url']}" if h["reachable"] else h["error"]))
    s = rep["secrets"]
    L += ["", "SECRETS (presence only)",
          f"  .streamlit/secrets.toml exists: {s['secrets_toml']}; has {s['key_name']}: {s['secrets_toml_has_key']}"
          f"{' (placeholder!)' if s.get('key_looks_like_placeholder') else ''}; env var: {s['env_key']}"]
    if "gemini_models_ok" in s:
        L.append(f"  Gemini key check: {'OK, free models: ' + ', '.join(s['gemini_models']) if s['gemini_models_ok'] else 'FAIL ' + str(s.get('gemini_models_error'))}")
    wb = rep["worldbank"]
    L += ["", f"WORLD BANK deflator: {'OK years ' + str(wb.get('years')) if wb.get('ok') else 'FAIL ' + wb.get('error', '')}"]
    for t in rep.get("tickers", []):
        L += ["", f"TICKER {t['ticker']}" + (f"  errors: {t['errors']}" if t.get("errors") else "")]
        for attr, f in t.get("frames", {}).items():
            L.append(f"  {attr:<26} " + (f"{f['rows']:>3} rows x {f['cols']} cols  {f['first_FY']}..{f['last_FY']}"
                                         if "rows" in f else f["error"]))
        if "fields" in t:
            L.append(f"  schema fields mapped: {t['fields_hit']}/{t['fields_total']}"
                     + (f"   missing: {', '.join(t['fields_missing'])}" if t["fields_missing"] else ""))
            gaps = {m: v["missing_fields"] for m, v in t["metrics"].items() if v["missing_fields"]}
            for m, fs in gaps.items():
                L.append(f"    metric {m:<28} needs {', '.join(fs)}")
        L.append(f"  history: {t.get('history')}")
        L.append(f"  fast_info present: {t.get('fast_info')}")
        L.append(f"  dividend events: {t.get('dividends')}")
    if rep.get("nse"):
        L += ["", "NSE"]
        for x in rep["nse"]["endpoints"]:
            L.append(f"  {'OK  ' if x['ok'] else 'FAIL'} {x['symbol']:<8} {x['endpoint']:<18} "
                     + (f"records {x['records']}  via {x['url'].split('/api')[0]}  keys {x['keys'][:6]}" if x["ok"]
                        else x["error"]))
        L.append(f"  pledge site check: {rep['nse']['pledge_site_check']}")
    L += ["", "RECOMMENDATIONS"] + [f"  - {r}" for r in rep["recommendations"]]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description="Check live data sources and field mappings on this machine.")
    ap.add_argument("--tickers", nargs="*", help="default: focal + peers from config.py")
    ap.add_argument("--no-nse", action="store_true")
    ap.add_argument("--quick", action="store_true", help="hosts, versions and secrets only")
    a = ap.parse_args()
    rep = run_diagnostics(a.tickers, include_nse=not a.no_nse, quick=a.quick,
                          progress=lambda m: print(f"  checking {m} ...", flush=True))
    txt = to_text(rep)
    (C.ROOT / "diagnostic_report.txt").write_text(txt, encoding="utf-8")
    (C.ROOT / "diagnostic_report.json").write_text(json.dumps(rep, indent=2, default=str), encoding="utf-8")
    print(txt)
    print(f"\nWritten: {C.ROOT / 'diagnostic_report.txt'} and .json")


if __name__ == "__main__":
    main()
