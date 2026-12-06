"""
data_fetch.py - live pulls from yfinance, NSE (via nsepython) and the World Bank API.

Every source is fetched separately and returns a "pull" record:

    {
      "key": "KAYNES.NS__yf_income_annual",
      "ticker": "KAYNES.NS",
      "source": "yfinance",
      "endpoint": "Ticker('KAYNES.NS').income_stmt",
      "status": "live" | "cached" | "stale" | "failed",
      "fetched_at": "2026-12-06 11:45:02 IST",   # when this payload was pulled
      "stale_since": None | "<time of last good pull>",
      "error": None | "<short error text>",
      "payload": <DataFrame / dict / list>,
    }

Status meaning
  live    fetched now
  cached  fetched within CACHE_TTL_HOURS; reused from disk to avoid hammering sources
  stale   this run's fetch FAILED; payload is the last successful pull saved in /cache
  failed  this run's fetch failed and no earlier pull exists

Nothing falls back silently: stale and failed pulls are listed in the fetch log,
printed by test_run.py, shown as a banner by app.py, and written to the Excel export.
"""

from __future__ import annotations

import pickle
import re
import time
from datetime import datetime, timedelta
from urllib.parse import quote as urlquote
from zoneinfo import ZoneInfo

import pandas as pd
import requests

import config as C

IST = ZoneInfo("Asia/Kolkata")
C.CACHE_DIR.mkdir(parents=True, exist_ok=True)


class EmptyData(Exception):
    """Raised when a source answers but returns nothing usable."""


def now_ist() -> datetime:
    return datetime.now(IST)


def ts(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S IST")


# ---------------------------------------------------------------------------
# Disk cache (last successful pull of every source)
# ---------------------------------------------------------------------------
def _path(key: str):
    safe = key.replace("/", "_").replace("&", "and").replace(":", "_")
    return C.CACHE_DIR / f"{safe}.pkl"


def _save(key: str, record: dict) -> None:
    with open(_path(key), "wb") as fh:
        pickle.dump({k: record[k] for k in ("payload", "fetched_at", "fetched_at_iso", "endpoint", "source")}, fh)


def _load(key: str):
    p = _path(key)
    if not p.exists():
        return None
    try:
        with open(p, "rb") as fh:
            return pickle.load(fh)
    except Exception:  # noqa: BLE001  corrupt cache file -> treat as absent
        return None


def _is_empty(payload) -> bool:
    if payload is None:
        return True
    if isinstance(payload, pd.DataFrame):
        return payload.empty or payload.dropna(how="all").empty
    if isinstance(payload, pd.Series):
        return payload.dropna().empty
    if isinstance(payload, (list, dict)):
        return len(payload) == 0 or (isinstance(payload, dict) and isinstance(payload.get("data"), list)
                                     and len(payload["data"]) == 0)
    return False


def _is_rate_limit(e: Exception) -> bool:
    try:
        from yfinance.exceptions import YFRateLimitError
        if isinstance(e, YFRateLimitError):
            return True
    except Exception:  # noqa: BLE001  older yfinance without the class
        pass
    return "rate limit" in str(e).lower() or "too many requests" in str(e).lower()


def _run(key: str, ticker: str, source: str, endpoint: str, fn, refresh: bool, allow_empty: bool = False,
         ttl_hours: float | None = None) -> dict:
    """Fetch with retries; fall back to the disk cache; never hide the fallback.

    allow_empty=True: an empty answer is a valid answer (e.g. a firm with no dividends, or NSE's pledge
    dataset). It is kept as status 'live' with empty=True, so metrics show DATA NEEDED or a labelled 0,
    never a silent failure. fn may return (payload, endpoint_used) to record which host answered."""
    rec = {"key": key, "ticker": ticker, "source": source, "endpoint": endpoint,
           "status": None, "fetched_at": None, "fetched_at_iso": None,
           "stale_since": None, "error": None, "payload": None, "empty": False}
    cached = _load(key)

    # Reuse a fresh disk copy inside the TTL window (unless refresh is forced)
    if cached and not refresh:
        age = now_ist() - datetime.fromisoformat(cached["fetched_at_iso"])
        if age < timedelta(hours=C.CACHE_TTL_HOURS if ttl_hours is None else ttl_hours):
            rec.update(status="cached", payload=cached["payload"], endpoint=cached.get("endpoint") or endpoint,
                       fetched_at=cached["fetched_at"], fetched_at_iso=cached["fetched_at_iso"],
                       empty=_is_empty(cached["payload"]))
            return rec

    last_err, rl_wait = None, list(C.RATE_LIMIT_BACKOFF)
    for attempt in range(C.FETCH_RETRIES + 1):
        try:
            out = fn()
            payload, used = out if (isinstance(out, tuple) and len(out) == 2 and isinstance(out[1], str)) else (out, None)
            empty = _is_empty(payload)
            if empty and not (allow_empty and payload is not None):
                raise EmptyData("source returned no data")
            t = now_ist()
            rec.update(status="live", payload=payload, fetched_at=ts(t), fetched_at_iso=t.isoformat(),
                       empty=empty, endpoint=used or endpoint)
            _save(key, rec)
            return rec
        except Exception as e:  # noqa: BLE001
            last_err = f"{type(e).__name__}: {str(e)[:180]}"
            if attempt < C.FETCH_RETRIES:
                if _is_rate_limit(e) and rl_wait:
                    time.sleep(rl_wait.pop(0))        # Yahoo rate limit: 5 s, then 15 s
                else:
                    time.sleep(1.5 * (attempt + 1))   # simple back-off

    rec["error"] = last_err
    if cached:
        rec.update(status="stale", payload=cached["payload"], fetched_at=cached["fetched_at"],
                   fetched_at_iso=cached["fetched_at_iso"], stale_since=cached["fetched_at"],
                   endpoint=cached.get("endpoint") or endpoint, empty=_is_empty(cached["payload"]))
    else:
        rec["status"] = "failed"
    return rec


# ---------------------------------------------------------------------------
# yfinance
# ---------------------------------------------------------------------------
YF_FRAMES = {
    "yf_income_annual":     "income_stmt",
    "yf_balance_annual":    "balance_sheet",
    "yf_cashflow_annual":   "cashflow",
    "yf_income_quarterly":  "quarterly_income_stmt",
    "yf_balance_quarterly": "quarterly_balance_sheet",
    "yf_cashflow_quarterly": "quarterly_cashflow",
}
INFO_KEYS = ["longName", "sector", "industry", "currency", "financialCurrency", "marketCap",
             "sharesOutstanding", "trailingEps", "dividendRate", "heldPercentInsiders", "priceToBook"]


def fetch_yfinance(ticker: str, refresh: bool = False) -> dict:
    if not C.ALLOW_YAHOO:
        return {}
    import yfinance as yf

    t = yf.Ticker(ticker)
    pulls = {}
    for key, attr in YF_FRAMES.items():
        # Quarterly cash flow: Indian firms file cash flow half-yearly, so Yahoo usually has none.
        # No metric uses it; an empty answer is valid (live, empty), not a failure.
        pulls[key] = _run(f"{ticker}__{key}", ticker, "yfinance", f"Ticker('{ticker}').{attr}",
                          lambda a=attr: getattr(t, a), refresh, allow_empty=(key == "yf_cashflow_quarterly"))

    pulls["yf_history"] = _run(
        f"{ticker}__yf_history", ticker, "yfinance",
        f"Ticker('{ticker}').history(period='{C.PRICE_HISTORY_PERIOD}', auto_adjust=False)",
        lambda: t.history(period=C.PRICE_HISTORY_PERIOD, auto_adjust=False), refresh)

    def _fast():
        fi = t.fast_info
        out = {}
        for k in ("last_price", "market_cap", "shares", "currency"):
            try:
                out[k] = fi[k]
            except Exception:  # noqa: BLE001
                out[k] = None
        if all(v is None for v in out.values()):
            raise EmptyData("fast_info empty")
        return out

    pulls["yf_fast"] = _run(f"{ticker}__yf_fast", ticker, "yfinance", f"Ticker('{ticker}').fast_info", _fast, refresh)

    def _info():
        info = t.info or {}
        out = {k: info.get(k) for k in INFO_KEYS}
        if all(v is None for v in out.values()):
            raise EmptyData("info empty")
        return out

    pulls["yf_info"] = _run(f"{ticker}__yf_info", ticker, "yfinance", f"Ticker('{ticker}').info", _info, refresh)

    # Dividend events (DPS per ex-date). Empty is a valid answer: the firm paid no dividend in the
    # period Yahoo covers. Used only when the cash-flow 'Cash Dividends Paid' line is absent.
    pulls["yf_dividends"] = _run(f"{ticker}__yf_dividends", ticker, "yfinance", f"Ticker('{ticker}').dividends",
                                 lambda: t.dividends, refresh, allow_empty=True)

    # Statements in another currency (Yahoo shows Infosys in USD): the exchange-rate history to translate them
    cur = ((pulls["yf_info"]["payload"] or {}).get("financialCurrency"))
    if cur and cur != "INR":
        pulls["yf_fx"] = _run(f"FX__{cur}INR", ticker, "yfinance", f"Ticker('{cur}INR=X').history(period='10y')",
                              lambda: yf.Ticker(f"{cur}INR=X").history(period="10y", auto_adjust=False), refresh)
    return pulls


# ---------------------------------------------------------------------------
# NSE (nsepython first, then a cookie-primed requests session)
# ---------------------------------------------------------------------------
_sessions: dict = {}          # one cookie-primed session per NSE host
_pledge_site: dict | None = None   # result of the site-wide pledge check, once per process


def _nse_session(host: str) -> requests.Session:
    s = _sessions.get(host)
    if s is None:
        s = requests.Session()
        s.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
            "Accept": "application/json,text/plain,*/*",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": host + "/",
        })
        s.get(host + "/", timeout=15)          # prime cookies on the SAME host as the API call
        _sessions[host] = s
    return s


def _nse_get(path: str):
    """GET an NSE API path. Tries each host in config.NSE_HOSTS: nsepython first, then a cookie-primed
    session. Returns (json, url_used). A JSON answer with no records is still an answer (the caller
    decides whether empty is allowed). Raises the last error if no host answers."""
    if not C.ALLOW_NSE:
        raise PermissionError("NSE is off on a server (DEPLOYMENT.md)")
    errors = []
    for host in C.NSE_HOSTS:
        url = host + path
        try:
            from nsepython import nsefetch
            data = nsefetch(url)
            if isinstance(data, (list, dict)) and data != {}:
                return data, url
            errors.append(f"nsepython {host}: empty/non-JSON")
        except Exception as e:  # noqa: BLE001
            errors.append(f"nsepython {host}: {type(e).__name__}")
        try:
            r = _nse_session(host).get(url, timeout=20)
            r.raise_for_status()
            return r.json(), url
        except Exception as e:  # noqa: BLE001
            errors.append(f"session {host}: {type(e).__name__}: {str(e)[:80]}")
            _sessions.pop(host, None)          # re-prime next time
    raise RuntimeError("; ".join(errors))


def nse_endpoints(symbol: str) -> dict:
    """Paths (host added at call time). quote-equity was removed: Akamai answers 403 and no metric used it."""
    s = urlquote(symbol, safe="")
    return {k: p.format(s=s) for k, p in C.NSE_PATHS.items()}


def _pledge_site_check() -> dict:
    """NSE's pledge dataset has been empty for every symbol tried (6 Dec 2026). Confirm it once per run."""
    global _pledge_site
    if _pledge_site is not None and (now_ist() - _pledge_site["_checked"]) > timedelta(hours=C.CACHE_TTL_HOURS):
        _pledge_site = None                    # re-check after the cache window (long-running Cloud server)
    if _pledge_site is None:
        try:
            data, url = _nse_get(C.NSE_PLEDGE_SITE_CHECK)
            # observed shape: {"data": [{"NUMBER_OF_COMPANY": "0", "VALUE_OF_PLEDGE_HOLDING": null}]}
            row = data.get("data")[0] if isinstance(data, dict) and isinstance(data.get("data"), list) and data["data"]                 else (data if isinstance(data, dict) else {})
            n = str(row.get("NUMBER_OF_COMPANY", "")) if isinstance(row, dict) else ""
            _pledge_site = {"endpoint": url, "NUMBER_OF_COMPANY": n, "unavailable_site_wide": n == "0"}
        except Exception as e:  # noqa: BLE001
            _pledge_site = {"endpoint": C.NSE_PLEDGE_SITE_CHECK, "error": f"{type(e).__name__}: {str(e)[:120]}",
                            "unavailable_site_wide": None}
        _pledge_site["_checked"] = now_ist()
    return {k: v for k, v in _pledge_site.items() if k != "_checked"}


def _fetch_pledge(path: str):
    data, url = _nse_get(path)
    if isinstance(data, dict) and _is_empty(data):
        data = {**data, "_site_check": _pledge_site_check()}
    return data, url


# ---------------------------------------------------------------------------
# Promoter pledge from the shareholding-pattern XBRL filed with NSE (Reg 31 LODR, Table I/II).
# Used because NSE's own pledge dataset (corporate-pledgedata) is empty site-wide.
# Two taxonomies:
#   current (from ~2023):  WhetherAnySharesHeldByPromotersAreEncumberedUnderPledged (declaration) +
#                          NumberOfSharesEncumberedUnderPledged in the promoter-group context
#   older:                 WhetherAnySharesHeldByPromotersArePledgeOrOtherwiseEncumbered +
#                          PledgedOrEncumberedNumberOfShares (pledged OR otherwise encumbered)
# Promoter shares = NumberOfShares in the same promoter-group context. The percentage is computed here
# (pledged / promoter shares x 100); the filing's own % is kept only as a cross-check.
# ---------------------------------------------------------------------------
_PROM_CTX = r'contextRef="(ShareholdingOfPromoterAndPromoterGroup[A-Za-z_]*I)"'


def _xbrl_val(text, element, ctx_pattern):
    m = re.search(rf"<in-bse-shp:{element}\s+[^>]*?{ctx_pattern}[^>]*>\s*([-\d.]+)\s*<", text)
    if not m:  # attribute order varies
        for mm in re.finditer(rf"<in-bse-shp:{element}\s+([^>]*)>\s*([-\d.]+)\s*<", text):
            if re.search(ctx_pattern, mm.group(1)):
                return float(mm.group(2))
        return None
    return float(m.group(m.lastindex))


def _xbrl_flag(text, element):
    m = re.search(rf"<in-bse-shp:{element}\s+[^>]*>\s*(true|false)\s*<", text, re.I)
    return None if not m else m.group(1).lower() == "true"


def parse_shp_pledge(text: str) -> dict:
    """Pledge facts from one shareholding-pattern XBRL document (no network)."""
    out = {"format": None, "declared_pledge": None, "pledged_shares": None, "promoter_shares": None,
           "pledge_pct_of_promoter": None, "filing_pct": None, "basis": None}
    prom = _xbrl_val(text, "NumberOfShares", _PROM_CTX)
    out["promoter_shares"] = prom
    flag = _xbrl_flag(text, "WhetherAnySharesHeldByPromotersAreEncumberedUnderPledged")
    if flag is not None:
        out.update(format="current", declared_pledge=flag, basis="pledged (excl. NDU and other encumbrance)")
        pledged = _xbrl_val(text, "NumberOfSharesEncumberedUnderPledged", _PROM_CTX)
        fpct = _xbrl_val(text, "EncumberedShareUnderPledgedAsPercentageOfTotalNumberOfShares", _PROM_CTX)
        out["filing_pct"] = None if fpct is None else fpct * 100        # stored as a fraction
    else:
        flag = _xbrl_flag(text, "WhetherAnySharesHeldByPromotersArePledgeOrOtherwiseEncumbered")
        if flag is None:
            return out
        out.update(format="older", declared_pledge=flag, basis="pledged or otherwise encumbered (older format)")
        pledged = _xbrl_val(text, "PledgedOrEncumberedNumberOfShares", _PROM_CTX)
        out["filing_pct"] = _xbrl_val(text, "PledgedOrEncumberedSharesHeldAsPercentageOfTotalNumberOfShares", _PROM_CTX)
    if flag is False:
        out["pledged_shares"] = pledged if pledged is not None else 0.0
        out["pledge_pct_of_promoter"] = 0.0          # the company's own declaration: no promoter shares pledged
    elif pledged is not None and prom:
        out["pledged_shares"] = pledged
        out["pledge_pct_of_promoter"] = 100 * pledged / prom
    return out


def _fetch_shp_pledge(shp_payload) -> tuple:
    recs = shp_payload if isinstance(shp_payload, list) else (shp_payload or {}).get("data") or []
    recs = [r for r in recs if r.get("xbrl")][:C.SHP_XBRL_QUARTERS]
    if not recs:
        raise EmptyData("no XBRL links in the shareholding master")
    hdr = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
           "Accept": "application/xml,text/xml,*/*"}
    rows = []
    for r in recs:
        row = {"date": r.get("date"), "filed": r.get("broadcastDate") or r.get("submissionDate"),
               "xbrl": r["xbrl"], "error": None}
        try:
            resp = requests.get(r["xbrl"], headers=hdr, timeout=30)
            resp.raise_for_status()
            row.update(parse_shp_pledge(resp.text))
        except Exception as e:  # noqa: BLE001
            row["error"] = f"{type(e).__name__}: {str(e)[:120]}"
        rows.append(row)
        time.sleep(C.NSE_PAUSE_SECONDS)
    if all(x["error"] for x in rows):
        raise RuntimeError("every XBRL download failed: " + rows[0]["error"])
    return rows, "nsearchives.nseindia.in/corporate/xbrl/SHP_*.xml (links from corporate-share-holdings-master)"


def fetch_nse(ticker: str, refresh: bool = False) -> dict:
    if not C.ALLOW_NSE:                        # public deployment: NSE's terms prohibit automated collection
        return {}
    symbol = ticker.split(".")[0]
    pulls = {}
    for key, path in nse_endpoints(symbol).items():
        fn = (lambda p=path: _fetch_pledge(p)) if key == "nse_pledge" else (lambda p=path: _nse_get(p))
        pulls[key] = _run(f"{ticker}__{key}", ticker, "NSE", C.NSE_HOSTS[0] + path, fn, refresh,
                          allow_empty=(key == "nse_pledge"))
        if pulls[key]["status"] == "live":
            time.sleep(C.NSE_PAUSE_SECONDS)
    shp = pulls.get("nse_shareholding") or {}
    if shp.get("payload"):
        pulls["nse_shp_xbrl"] = _run(f"{ticker}__nse_shp_xbrl", ticker, "NSE",
                                     "shareholding-pattern XBRL (latest filings)",
                                     lambda: _fetch_shp_pledge(shp["payload"]), refresh)
    return pulls


def fetch_nse_prices(ticker: str, fy_ends: list[str] | None = None, refresh: bool = False) -> dict:
    """NSE closing prices, used ONLY when the yfinance price history fails. Pulls a short window before
    each 31 March (FY-end close) and the last 20 days (live price). Returns a DataFrame shaped like
    yfinance history (index = date, column 'Close') with the source in the pull record."""
    symbol = urlquote(ticker.split(".")[0], safe="")
    today = now_ist().date()
    if fy_ends is None:
        fy_ends = [f"{y}-03-31" for y in range(today.year - 5, today.year + 1)]
    windows = [(pd.Timestamp(d) - pd.Timedelta(days=12), pd.Timestamp(d)) for d in fy_ends
               if pd.Timestamp(d).date() <= today]
    windows.append((pd.Timestamp(today) - pd.Timedelta(days=20), pd.Timestamp(today)))

    def _px():
        rows, used = [], None
        for f, t in windows:
            path = C.NSE_PRICE_PATH.format(s=symbol, f=f.strftime("%d-%m-%Y"), t=t.strftime("%d-%m-%Y"))
            data, used = _nse_get(path)
            for r in (data.get("data") if isinstance(data, dict) else data) or []:
                d, c = r.get("CH_TIMESTAMP"), r.get("CH_CLOSING_PRICE")
                if d and c is not None:
                    rows.append((pd.Timestamp(d), float(c)))
            time.sleep(C.NSE_PAUSE_SECONDS)
        if not rows:
            raise EmptyData("no NSE price rows")
        df = pd.DataFrame(rows, columns=["Date", "Close"]).drop_duplicates("Date").set_index("Date").sort_index()
        return df, (used.split("&from=")[0] if used else C.NSE_PRICE_PATH)

    return _run(f"{ticker}__nse_price_fallback", ticker, "NSE",
                C.NSE_HOSTS[0] + C.NSE_PRICE_PATH.format(s=symbol, f="..", t=".."), _px, refresh)


# ---------------------------------------------------------------------------
# World Bank deflator (Ohlson size term; beyond course adaptation)
# ---------------------------------------------------------------------------
def fetch_deflator(refresh: bool = False) -> dict:
    def _wb():
        r = requests.get(C.WORLD_BANK_DEFLATOR_URL, timeout=20)
        r.raise_for_status()
        rows = r.json()[1] or []
        out = {int(x["date"]): float(x["value"]) for x in rows if x.get("value") is not None}
        if not out:
            raise EmptyData("no deflator values")
        return out

    return _run("WORLD_BANK__gdp_deflator_IND", "-", "World Bank", C.WORLD_BANK_DEFLATOR_URL, _wb, refresh)


def fetch_price_history(ticker: str, refresh: bool = False) -> dict:
    """Price history only (used for the back-test company's FY-end prices)."""
    if not C.ALLOW_YAHOO:
        return {"status": "off", "payload": None}
    import yfinance as yf
    t = yf.Ticker(ticker)
    return _run(f"{ticker}__yf_history_max", ticker, "yfinance", f"Ticker('{ticker}').history(period='max')",
                lambda: t.history(period="max", auto_adjust=False), refresh)


# ---------------------------------------------------------------------------
# Universe
# ---------------------------------------------------------------------------
def fetch_company(ticker: str, refresh: bool = False, include_nse: bool = True) -> dict:
    import providers as P
    pulls = fetch_yfinance(ticker, refresh)
    if not P.has_frames(pulls):                # Yahoo is off or failed: permitted sources (SEC EDGAR, stored filings)
        pulls.update(P.filing_for(ticker, refresh))
    if include_nse and pulls:
        pulls.update(fetch_nse(ticker, refresh))
        # Price fallback only if Yahoo history failed outright (a stale copy is still Yahoo data)
        if (pulls.get("yf_history") or {}).get("status") == "failed" and C.ALLOW_NSE:
            pulls["nse_price_fallback"] = fetch_nse_prices(ticker, refresh=refresh)
    return pulls


def fetch_quote(ticker: str, refresh: bool = False) -> dict:
    """Light live quote: last 5-minute bar from yfinance (no statements). Cached PRICE_TTL_MIN minutes.
    payload = {price, price_time (exchange time of the last bar, IST), bar, source}."""
    import yfinance as yf

    def _q():
        h = yf.Ticker(ticker).history(period="5d", interval=C.PRICE_QUOTE_INTERVAL, auto_adjust=False)
        if h is None or h.empty:
            raise EmptyData("no intraday bars")
        h = h.dropna(subset=["Close"])
        ix = h.index[-1]
        ix = ix.tz_convert(IST) if ix.tzinfo else ix.tz_localize(IST)
        return {"price": float(h["Close"].iloc[-1]), "price_time": ix.isoformat(),
                "price_time_txt": ix.strftime("%d %b %Y %H:%M IST"), "bar": C.PRICE_QUOTE_INTERVAL,
                "source": f"yfinance.history(period='5d', interval='{C.PRICE_QUOTE_INTERVAL}') last Close"}
    return _run(f"{ticker}__yf_quote", ticker, "yfinance",
                f"Ticker('{ticker}').history(period='5d', interval='{C.PRICE_QUOTE_INTERVAL}')", _q, refresh,
                ttl_hours=C.PRICE_TTL_MIN / 60)


def fetch_quotes(tickers, refresh: bool = False) -> dict:
    return {tk: fetch_quote(tk, refresh) for tk in tickers} if C.ALLOW_YAHOO else {}


def fetch_universe(tickers: list[str], refresh: bool = False, include_nse: bool = True) -> dict:
    """Returns {"companies": {ticker: {pull_key: pull}}, "deflator": pull, "run_at": str}."""
    out = {"companies": {}, "run_at": ts(now_ist())}
    for tk in tickers:
        out["companies"][tk] = fetch_company(tk, refresh, include_nse)
    out["deflator"] = fetch_deflator(refresh)
    return out


def fetch_on_demand(ticker: str, refresh: bool = False, include_nse: bool = False) -> dict:
    """One company picked by the user. Checks the price history first: an unknown symbol costs one call, not ten."""
    if not C.ALLOW_YAHOO:
        return fetch_company(ticker, refresh, include_nse)
    import yfinance as yf
    p = _run(f"{ticker}__yf_history", ticker, "yfinance",
             f"Ticker('{ticker}').history(period='{C.PRICE_HISTORY_PERIOD}', auto_adjust=False)",
             lambda: yf.Ticker(ticker).history(period=C.PRICE_HISTORY_PERIOD, auto_adjust=False), refresh)
    if p["status"] == "failed":
        import providers as P
        return {"yf_history": p, **P.filing_for(ticker, refresh)}
    return fetch_company(ticker, refresh, include_nse)


def fetch_selection(tickers, nse_for=(), refresh: bool = False) -> dict:
    """The selected company and its peers only (never the whole market). Same shape as fetch_universe. Disk cache and
    statuses as usual; NSE pulls only for tickers in nse_for."""
    from concurrent.futures import ThreadPoolExecutor
    out = {"run_at": ts(now_ist())}
    with ThreadPoolExecutor(max_workers=C.FETCH_WORKERS) as ex:
        got = list(ex.map(lambda t: fetch_on_demand(t, refresh, t in nse_for), tickers))
    out["companies"] = dict(zip(tickers, got))
    out["deflator"] = fetch_deflator(refresh)
    return out


def fetch_log(universe: dict) -> pd.DataFrame:
    """One row per pull: what was fetched, from where, when, and whether it is live."""
    rows = []

    def _row(p):
        payload = p["payload"]
        size = (payload.shape if isinstance(payload, pd.DataFrame)
                else len(payload) if isinstance(payload, (list, dict)) else None)
        rows.append({"ticker": p["ticker"], "pull": p["key"].split("__")[-1], "source": p["source"],
                     "endpoint": p["endpoint"], "status": p["status"], "fetched_at": p["fetched_at"],
                     "stale_since": p["stale_since"], "error": p["error"], "size": str(size),
                     "empty": bool(p.get("empty"))})

    for pulls in universe["companies"].values():
        for p in pulls.values():
            _row(p)
    _row(universe["deflator"])
    return pd.DataFrame(rows)


def stale_warnings(universe: dict) -> list[str]:
    """Human-readable lines for every pull that is not fresh. Used by test_run and app."""
    msgs = []
    log = fetch_log(universe)
    for _, r in log.iterrows():
        if r["status"] == "stale":
            msgs.append(f"STALE  {r['ticker']} {r['pull']}: stale since {r['stale_since']} ({r['error']})")
        elif r["status"] == "failed":
            msgs.append(f"FAILED {r['ticker']} {r['pull']}: no data and no earlier pull ({r['error']})")
    return msgs


# ---------------------------------------------------------------------------
# Streamlit caching (ttl = CACHE_TTL_HOURS). Used by app.py; harmless elsewhere.
# ---------------------------------------------------------------------------
def _streamlit_running() -> bool:
    try:
        from streamlit.runtime import exists
        return exists()
    except Exception:  # noqa: BLE001
        return False


if _streamlit_running():
    import streamlit as st

    @st.cache_data(ttl=timedelta(hours=C.CACHE_TTL_HOURS), show_spinner="Fetching live data...")
    def cached_universe(tickers: tuple, include_nse: bool = True) -> dict:
        return fetch_universe(list(tickers), refresh=False, include_nse=include_nse)

    @st.cache_data(ttl=timedelta(minutes=C.PRICE_TTL_MIN), show_spinner=False)
    def cached_quotes(tickers: tuple) -> dict:
        return fetch_quotes(list(tickers))
else:
    def cached_universe(tickers: tuple, include_nse: bool = True) -> dict:
        return fetch_universe(list(tickers), refresh=False, include_nse=include_nse)

    def cached_quotes(tickers: tuple) -> dict:
        return fetch_quotes(list(tickers))
