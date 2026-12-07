"""
app.py - Earnings Trust Monitor (Streamlit). Any NSE-listed company, on demand; EMS case study by default.

Run:   streamlit run app.py
Key:   .streamlit/secrets.toml  ->  GEMINI_API_KEY = "..."   (free key from aistudio.google.com, no billing)

Layout follows the brief's five questions:
  1 What am I looking at?        header strip
  2 How is it performing?        KPI tiles with sparklines and peer rank
  3 Where are the risks?         verdict card, red-flag panel, forensic strip, peer comparison
  4 What needs investigation?    investigate-next checklist (+ anomalies)
  5 What should I do?            verdict card action and reasons; AI memo with three conditions
"""

from __future__ import annotations

import io
import json
import math
import re
import sys
from datetime import timedelta
from html import escape
from pathlib import Path
from urllib.parse import quote

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# After an update Streamlit Cloud can rerun this file with old copies of the other modules still in memory. Reload them once.
_HERE = Path(__file__).resolve().parent
_SIG = tuple(sorted((f.name, f.stat().st_mtime_ns) for f in _HERE.glob("*.py")))
if "config" in sys.modules and getattr(sys, "_etm_sig", None) != _SIG:
    for _m in [f.stem for f in _HERE.glob("*.py") if f.stem != "app"]:
        sys.modules.pop(_m, None)
    st.cache_data.clear()
    for _k in ("pipe_key", "universe_key"):
        st.session_state.pop(_k, None)

import ai_layer as AI
import alerts as A
import auto_filings as AF
import cases as CS
import config as C
import data_fetch as D
import filing_parser as FP
import providers as P
import quality as Q
import ratios as RT
import scores as SC
import standardise as S
import sector_engine as SE
import universe as U

st.set_page_config(page_title="Earnings Trust Monitor", page_icon=None, layout="wide")
K = C.COLORS

st.markdown("""
<style>
  .block-container {padding-top: 1.1rem; padding-bottom: 3rem; max-width: 1480px;}
  header[data-testid="stHeader"] {background: transparent; height: 2.2rem;}
  h1 {font-size: 2rem !important; font-weight: 500 !important; letter-spacing: -.012em; padding: .2rem 0 .1rem 0 !important;}
  h2, h3 {font-weight: 500 !important; letter-spacing: -.01em;} h3 {font-size: 1.28rem !important;}
  h5, h6 {font-family: 'Instrument Sans', sans-serif !important; font-size: .95rem !important; font-weight: 600 !important;}
  td, .kpi-v {font-variant-numeric: tabular-nums lining-nums;}
  .card {background:#fff; border:1px solid #E2E6E1; border-radius:14px; padding:16px 18px; height:100%;}
  .kpi-label {font-size:12.5px; color:#6B757D; font-weight:500;}
  .kpi-value {font-family:Newsreader,Georgia,serif; font-size:1.7rem; font-weight:500; color:#161B1F; line-height:1.15;}
  .kpi-sub, .small {font-size:12.5px; color:#6B757D;}
  .kpis {display:grid; grid-template-columns:repeat(var(--n,6),minmax(0,1fr)); background:#fff; border:1px solid #E2E6E1;
         border-radius:14px; overflow:hidden; margin:6px 0 14px 0;}
  .kpi {padding:16px 18px 14px; border-left:1px solid #ECEFEB; position:relative; min-width:0;} .kpi:first-child {border-left:0;}
  .kpi-v {font-family:Newsreader,Georgia,serif; font-size:28px; line-height:1.1; font-weight:500; margin-top:6px; white-space:nowrap;}
  .kpi-s {font-size:12px; margin-top:6px; color:#6B757D;} .kpi svg {position:absolute; right:12px; top:8px;}
  .up {color:#2F8A4E; font-weight:600;} .dn {color:#B8372A; font-weight:600;}
  .chip {display:inline-block; padding:2px 10px; border-radius:999px; font-size:12px; font-weight:600; color:#fff;}
  .pill {display:inline-flex; align-items:center; min-height:24px; padding:2px 11px; border-radius:999px; font-size:12px; font-weight:600;}
  .verdict-action {font-family:Newsreader,Georgia,serif; font-size:1.7rem; font-weight:500; margin:2px 0 4px 0;}
  .co {display:flex; justify-content:space-between; align-items:center; gap:20px; flex-wrap:wrap; margin:6px 0 10px 0;}
  .co-id {display:flex; gap:14px; align-items:center;} .co-n {font-family:Newsreader,Georgia,serif; font-size:30px; font-weight:500; line-height:1.1;}
  .mono {width:50px; height:50px; border-radius:12px; background:#1C2024; color:#fff; display:flex; align-items:center;
         justify-content:center; font-weight:700; font-size:14px; flex:none;}
  .px {font-family:Newsreader,Georgia,serif; font-size:28px; font-weight:500; text-align:right; line-height:1.1;}
  .flag {background:#fff; border:1px solid #E2E6E1; border-left:4px solid var(--c); border-radius:10px; padding:10px 14px; margin:8px 0;}
  .flag b {font-size:14px;} .flag div {font-size:13px; color:#4B555D; margin-top:2px;}
  [class*="st-key-card"] {background:#fff; border:1px solid #E2E6E1; border-radius:14px; padding:16px 18px;}
  .st-key-topbar {background:#fff; border:1px solid #E2E6E1; border-radius:14px; padding:10px 14px;}
  div[data-testid="stExpander"] details {background:#fff; border-radius:12px;} div[data-testid="stExpander"] summary p {font-size:.92rem;}
  div[data-testid="stMetric"] {background:#fff; border:1px solid #E2E6E1; border-radius:14px; padding:14px 18px;}
  div[data-testid="stMetricValue"] {font-family:Newsreader,Georgia,serif; font-weight:500;}
  section[data-testid="stSidebar"] {width:258px !important; min-width:258px !important;}
  section[data-testid="stSidebar"][aria-expanded="false"] {width:0 !important; min-width:0 !important;}
  section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap:.16rem;}
  section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {margin-bottom:0 !important;}
  section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] {height:1.6rem; padding:0;}
  section[data-testid="stSidebar"] .stButton button {justify-content:flex-start; background:transparent; border:0; color:#C4CBD0;
     min-height:36px; border-radius:8px; font-weight:500; padding-left:12px;}
  section[data-testid="stSidebar"] .stButton button > div {justify-content:flex-start;}
  section[data-testid="stSidebar"] .stButton button p {font-size:13.5px;}
  section[data-testid="stSidebar"] .stButton button:hover {background:#252A2F; color:#fff;}
  section[data-testid="stSidebar"] .stButton button[kind="primary"] {background:#30363C; color:#fff; box-shadow:inset 3px 0 0 #34C08E;}
  section[data-testid="stSidebar"] .stButton button[kind="primary"] [data-testid="stIconMaterial"] {color:#34C08E;}
  .brand {display:flex; align-items:center; gap:11px; padding:0 6px 12px; border-bottom:1px solid #30363C;}
  .brand-mark {width:36px; height:36px; border-radius:9px; background:#0A8F66; display:grid; place-items:center; color:#fff; font-weight:700;}
  .brand-n {font-family:Newsreader,Georgia,serif; font-size:18px; line-height:1.1; color:#fff; font-weight:500;}
  .nav-group {font-size:11.5px; color:#9AA3A9; padding:9px 10px 1px; font-weight:500;}
  .side-card {border:1px solid #30363C; border-radius:10px; padding:10px 12px; font-size:12px; line-height:1.5; color:#9AA3A9; margin-top:10px;}
  .side-card b {color:#E6EAEC;} section[data-testid="stSidebar"] .small {color:#9AA3A9;}
  .user {display:flex; align-items:center; gap:10px; padding:10px 6px 4px;}
  .av {width:32px; height:32px; border-radius:50%; background:#30363C; color:#fff; display:grid; place-items:center; font-size:12px; font-weight:600;}
  @media (max-width: 1100px) {.kpis {grid-template-columns:repeat(3,minmax(0,1fr));}}
  @media (max-width: 640px) {.kpis {grid-template-columns:repeat(2,minmax(0,1fr));} .kpi svg {display:none;} .px {text-align:left;}}
</style>
""", unsafe_allow_html=True)


# ===========================================================================
# Helpers
# ===========================================================================
def note(html):
    st.markdown(f"<div class='card' style='border-left:4px solid {K['claret']};font-size:0.9rem'>{html}</div>",
                unsafe_allow_html=True)


def chip(text, color):
    return f"<span class='chip' style='background:{color}'>{text}</span>"


def sev_color(sev):
    return {"Critical": K["red"], "High": K["amber"], "Watch": K["muted"]}.get(sev, K["muted"])


def action_color(action):
    a = (action or "").lower()
    return K["green"] if a.startswith("add") else K["red"] if a.startswith("exit") else K["muted"] if a.startswith("not rated") else K["amber"]


def show_fig(fig, key=None):
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key=key)


def show_df(df, **kw):
    st.dataframe(df, width="stretch", hide_index=True, **kw)


def base_layout(fig, h=260, **kw):
    kw.setdefault("margin", dict(l=8, r=8, t=28, b=8))
    fig.update_layout(height=h, paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(color=K["ink"], size=12), **kw)
    fig.update_xaxes(gridcolor=K["grid"], zerolinecolor=K["grid"])
    fig.update_yaxes(gridcolor=K["grid"], zerolinecolor=K["grid"])
    return fig


def crore(x, lead=""):
    return f"{lead}₹{x:,.0f} cr" if x else "-"


EMPTY = {"missing": "–", "n.m.": "n.m.", "N/A": "N/A"}


def fmt(r):
    return AI.display(r) if r is not None and r.value is not None else (EMPTY.get(r.status, "–") if r is not None else "–")


@st.cache_resource
def _ai_counter():
    return {"day": None, "n": 0}


def ai_budget() -> str | None:
    """Counts one AI request. Returns a message instead when the visitor or the whole app has used its share of the free quota."""
    c_, today = _ai_counter(), D.now_ist().date()
    if c_["day"] != today:
        c_.update(day=today, n=0)
    mine = st.session_state.get("ai_n", 0)
    if mine >= C.AI_SESSION_LIMIT:
        return f"This session has used its {C.AI_SESSION_LIMIT} AI requests. Everything else keeps working."
    if c_["n"] >= C.AI_DAILY_LIMIT:
        return "The app has used today's free AI requests. Try again tomorrow. Everything else keeps working."
    st.session_state["ai_n"], c_["n"] = mine + 1, c_["n"] + 1
    return None


def secret(name):
    try:
        return st.secrets[name]
    except Exception:  # noqa: BLE001
        return None


# ===========================================================================
# Data
# ===========================================================================
def load_universe(tickers, nse_for, refresh=False):
    """The selected company and its peers only. The case study keeps its own cached pull (with NSE for all five).
    Reloads when the selection changes, when 'Refresh live data' is pressed, or after CACHE_TTL_HOURS."""
    key = (tuple(tickers), tuple(nse_for))
    ss = st.session_state
    aged = ss.get("universe_at") is None or D.now_ist() - ss["universe_at"] > timedelta(hours=C.CACHE_TTL_HOURS)
    if refresh or aged or ss.get("universe_key") != key:
        with st.spinner(f"Loading data for {', '.join(t.split('.')[0] for t in tickers)}..."):
            if U.is_case_study(tickers[0]):
                if refresh:
                    try:
                        D.cached_universe.clear()
                    except AttributeError:
                        pass
                ss["universe"] = D.fetch_universe(U.CASE_STUDY, refresh=True) if refresh else D.cached_universe(tuple(U.CASE_STUDY))
            else:
                ss["universe"] = D.fetch_selection(tickers, nse_for, refresh)
        ss["universe_key"], ss["universe_at"] = key, D.now_ist()
        ss.pop("pipe_key", None)
    own = ss.get("uploads", {})
    if any(t in own for t in tickers):           # this visitor's files, never written to the shared cache
        uni_ = {**ss["universe"], "companies": dict(ss["universe"]["companies"])}
        for t in tickers:
            if t in own:
                uni_["companies"][t] = {**uni_["companies"].get(t, {}), "filing": own[t]}
        return uni_
    return ss["universe"]


def quote_sig(quotes):
    """What the page was built with: price and bar time per ticker (fetch time alone does not trigger a rerun)."""
    return tuple((t, (r.get("payload") or {}).get("price"), (r.get("payload") or {}).get("price_time"))
                 for t, r in sorted(quotes.items()))


def load_quotes(tickers, refresh=False):
    if refresh:
        try:
            D.cached_quotes.clear()
        except AttributeError:
            pass
        return D.fetch_quotes(tickers, refresh=True)
    return D.cached_quotes(tuple(tickers))


def pipeline(uni, quotes):
    key = (st.session_state.get("universe_key"), uni["run_at"], quote_sig(quotes), st.session_state.get("own_data_n", 0))
    if st.session_state.get("pipe_key") != key:
        std = S.standardise_universe(uni)
        for t_, v_ in st.session_state.get("own_prices", {}).items():
            if t_ in std:
                P.apply_price(std[t_], *v_)
        for t_, sc_ in std.items():
            S.apply_quote(sc_, quotes.get(t_))   # 15-min live price over the 6-h statement snapshot
        U.apply_scopes(std, CASE_VIEW)           # which models may be used for each company
        defl = lambda fy: S.deflator_for(uni, fy)  # noqa: E731
        an = SC.analyse_universe(std, uni, defl)
        hist = D.fetch_price_history(C.BACKTEST_TICKER)
        bt = S.load_backtest(price_pull=hist)
        ban = None
        if bt is not None:
            ban = SC.analyse_company(bt, defl)
            if "latest" in ban:
                ban["peer"] = {"cv_pe_median": None, "n_cv_pe": 0, "pe_median": None, "n_pe": 0}
                ban["knockouts"] = SC.knockouts(bt, ban)
                ban["decision"] = SC.decide(ban, None)
                ban["alerts"] = A.run_alerts(bt, ban)
        st.session_state.update(pipe_key=key, std=std, an=an, bt=bt, ban=ban, defl=defl, quote_sig=quote_sig(quotes))
    s = st.session_state
    return s["std"], s["an"], s["bt"], s["ban"], s["defl"]


@st.cache_data(show_spinner=False)
def sector_panel(tickers, _v):
    uni_ = {"companies": {t_: P.filing_for(t_) for t_ in tickers}, "deflator": D.fetch_deflator()}
    std_ = S.standardise_universe(uni_)
    U.apply_scopes(std_, True)
    return Q.panel(std_, SC.analyse_universe(std_, uni_, lambda fy_: S.deflator_for(uni_, fy_)))


# ===========================================================================
# Navigation, search and data for the selection
# ===========================================================================
f_ = lambda x, d=0: "-" if x is None else f"{x:.{d}f}"  # noqa: E731
NAV = [("Markets", [("Overview", "space_dashboard"), ("Company explorer", "travel_explore"), ("Market data", "show_chart"),
                     ("Data sources", "database")]),
       ("Analysis", [("Financial analysis", "bar_chart"), ("Forensic analysis", "policy"), ("Peer comparison", "groups"),
                     ("Scenario analysis", "tune")]),
       ("Research", [("Historical backtesting", "history"), ("AI analyst", "forum"), ("Export centre", "download"),
                     ("Methodology", "menu_book")])]
page = st.session_state.setdefault("page", "Overview")


def go_to(p_):
    st.session_state["page"] = p_


with st.sidebar:
    st.markdown("<div class='brand'><div class='brand-mark'>ET</div><div class='brand-n'>Earnings Trust<br>Monitor</div></div>",
                unsafe_allow_html=True)
    for grp_, items_n in NAV:
        st.markdown(f"<div class='nav-group'>{grp_}</div>", unsafe_allow_html=True)
        for lab_n, ic_ in items_n:
            st.button(lab_n, icon=f":material/{ic_}:", key=f"nav_{lab_n}", width="stretch", on_click=go_to, args=(lab_n,),
                      type="primary" if lab_n == page else "secondary")

# ---------------- Top bar: global search ----------------
if st.session_state.get("open_company"):                 # a row picked in the Company explorer
    st.session_state["company"] = st.session_state.pop("open_company")
master = U.fetch_master()
NAMES = U.names_from(master)
for t_, m_ in C.SEC_FILERS.items():
    NAMES.setdefault(t_, f"{m_['name']} ({U.symbol_of(t_)})")
HAVE = P.available(st.session_state.get("uploads", {}))       # companies with statements that do not need Yahoo
HAVE_TXT = {}
# The list uses short names (SBI, TCS). Show the registered name too, so either can be typed in the search box.
LEGAL = {f"{r_['symbol']}.NS": r_["legal_name"].title() for r_ in (master.get("payload") or []) if r_.get("legal_name")}
LEGAL_ALL = dict(LEGAL)
LEGAL = {t_: x_ for t_, x_ in LEGAL.items() if len(NAMES.get(t_, "").split(" (")[0]) <= 6}
LEGAL.update({"TCS.NS": "Tata Consultancy Services", "LICI.NS": "Life Insurance Corporation of India"})      # cut short in the list
if not C.ALLOW_YAHOO:
    NAMES = {**{t_: NAMES.get(t_, U.symbol_of(t_)) for t_ in U.CASE_STUDY if t_ in HAVE},
             **{t_: NAMES.get(t_, U.symbol_of(t_)) for t_ in HAVE}, **NAMES}
    HAVE_TXT = {t_: "  - statements ready" for t_ in HAVE if not U.is_case_study(t_)}
nm = lambda t: NAMES.get(t, U.symbol_of(t))  # noqa: E731
with st.container(key="topbar"):
    b1, b2, b3 = st.columns([5, 1.6, 1.4], vertical_alignment="bottom")
with b1:
    # The case study comes first; every other NSE company follows. Type to search.
    picked = st.selectbox(f"Search {len(NAMES):,} NSE companies by name or symbol", list(NAMES), index=0, key="company",
                          format_func=lambda t: nm(t) + (f"  · {LEGAL[t]}" if LEGAL.get(t) else "") + ("  - case study" if U.is_case_study(t) else "") + HAVE_TXT.get(t, ""),
                          accept_new_options=not master["payload"])   # free typing only if the list failed to load
settings = b2.popover("Year and peers", icon=":material/settings:", width="stretch")
refresh = b3.button("Refresh data", icon=":material/refresh:", type="primary", width="stretch",
                    help="Ignore the cache and pull this company and its peers again")
tk = picked if picked in NAMES else U.yahoo_ticker(picked)
if tk is None:
    st.error(f"'{picked}' is not an NSE symbol. Pick a company from the list.")
    st.stop()
if master["status"] in ("stale", "failed"):
    st.caption(f"Company list {master['status']}" + (f" since {master['stale_since']}" if master["stale_since"] else "")
               + ". You can still type an NSE symbol.")
CASE_VIEW = U.is_case_study(tk)
if CASE_VIEW:
    TICKERS, peer_how, nse_for = [tk] + [t for t in U.CASE_STUDY if t != tk], "validated EMS case-study peers", U.CASE_STUDY
    settings.caption("Case-study company: full models, fixed EMS peers.")
else:
    if (not C.ALLOW_YAHOO and C.AUTO_ON and tk not in HAVE and page not in ("Company explorer", "Historical backtesting", "Methodology", "Data sources")
            and AF.cached(tk) is None and not (tk in AF.JOBS and AF.JOBS[tk]["done"])):
        AF.start(tk, [nm(tk).rsplit(" (", 1)[0], LEGAL_ALL.get(tk, "")], secret("GEMINI_API_KEY"))
    nse_on = C.ALLOW_NSE and st.session_state.get(f"nse_{tk}", False)
    nse_for = [tk] if nse_on else []
    with st.spinner(f"Fetching {nm(tk)}..."):
        first = D.fetch_on_demand(tk, include_nse=nse_on)
    info_ = (first.get("yf_info") or {}).get("payload") or C.SEC_FILERS.get(tk, {})
    auto, peer_how = U.suggest_peers(tk, info_, set(NAMES)) if info_ or not C.ALLOW_YAHOO else ([], "no data")
    with settings:
        pool_ = [t for t in (NAMES if C.ALLOW_YAHOO else HAVE) if t != tk]
        peers_ = st.multiselect("Peers", pool_ + [t for t in auto if t not in pool_], default=auto,
                                format_func=nm, max_selections=C.PEER_MAX, key=f"peers_{tk}",
                                help=f"Automatic: {peer_how}. Change as you like."
                                + ("" if C.ALLOW_YAHOO else " Only companies with accounts are listed."))
        if set(peers_) != set(auto):
            peer_how = "picked by hand"
        st.caption(f"Peers: {peer_how}.")
        if C.ALLOW_NSE:
            st.toggle("Load NSE filings", key=f"nse_{tk}", help="Shareholding, promoter pledge and announcements for this "
                      "one company (about 15 s). Off by default: fetched only when you ask.")
    TICKERS = [tk] + peers_
uni = load_universe(TICKERS, nse_for, refresh=refresh)
quotes = load_quotes(TICKERS, refresh=refresh)
std, analyses, bt, ban, defl = pipeline(uni, quotes)
SEL = (tk, tuple(sorted(TICKERS[1:])))          # memo, answers and the Excel file belong to one selection
an, sc = analyses[tk], std[tk]
years = sorted(an.get("years", {}), key=lambda s: int(s[2:]), reverse=True)
fy = settings.selectbox("Year", years, index=0, key=f"fy_{tk}",
                        format_func=lambda y: y + (("  (latest, live valuation)" if C.ALLOW_YAHOO else "  (latest)") if y == an.get("fy") else "")) if years else None

with st.sidebar:
    @st.fragment(run_every=timedelta(minutes=C.PRICE_TTL_MIN))
    def price_watch():
        """Every PRICE_TTL_MIN minutes: re-read the quote cache (one light call per ticker when it has expired).
        If any price moved, rerun the whole page so P/E, Cash-Verified P/E, ETS and the action use it."""
        q = D.cached_quotes(tuple(TICKERS))
        if quote_sig(q) != st.session_state.get("quote_sig"):
            st.rerun()
        r_ = q.get(tk) or {}
        p_ = r_.get("payload") or {}
        if p_:
            st.markdown(f"<div class='side-card'><b>₹{p_['price']:,.2f}</b> "
                        f"{ {'live': 'just fetched', 'cached': 'recent', 'stale': 'stale'}.get(r_.get('status'), '') }"
                        f"<br>Delayed, not real time. Price set {p_.get('price_time_txt')}; fetched {(r_.get('fetched_at') or '')[11:16]}. "
                        f"Checked every {C.PRICE_TTL_MIN} min, statements every {C.CACHE_TTL_HOURS} h.</div>", unsafe_allow_html=True)
        elif not C.ALLOW_YAHOO:
            st.markdown("<div class='side-card'><b>Prices</b><br>Public display of exchange prices needs a licence, so none load by themselves. "
                        "See the delayed chart under Market data, or add a price under Data sources.</div>", unsafe_allow_html=True)
        else:
            st.markdown(f"<div class='side-card'><b>Live quote failed.</b> {r_.get('error') or ''} Valuation uses the 6-hour snapshot price.</div>",
                        unsafe_allow_html=True)

    price_watch()

    rows = []
    for k, m in sc.pulls_meta.items():
        rows.append({"source": m.get("source") if k == "filing" else k.replace("yf_", "yfinance ").replace("nse_", "NSE ").replace("_", " "),
                     "status": m.get("status"), "time": (m.get("fetched_at") or "-").replace(" IST", "")})
    dp = uni.get("deflator") or {}
    rows.append({"source": "World Bank deflator", "status": dp.get("status"), "time": (dp.get("fetched_at") or "-").replace(" IST", "")})
    stat_col = {"live": K["green"], "cached": K["green"], "stale": K["amber"], "failed": K["red"]}
    cnt = pd.Series([r_["status"] for r_ in rows]).value_counts().to_dict()
    ok_n = cnt.get("live", 0) + cnt.get("cached", 0)
    KIND = sc.raw.get("data_kind", "none") if years else "none"
    kind_meta = sc.pulls_meta.get("filing", {})
    newest = max((r_["time"] for r_ in rows if r_["time"][:2] == "20"), default="-")
    st.markdown((f"<div class='side-card'><b>{ok_n} of {len(rows)} sources fresh</b>"
                 + (f", {cnt['stale']} stale" if cnt.get("stale") else "") + (f", {cnt['failed']} failed" if cnt.get("failed") else "")
                 + f"<br>Real data only. Latest pull {newest}." if KIND == "auto" and C.ALLOW_YAHOO else
                 f"<div class='side-card'><b>{P.KINDS[KIND]}</b><br>"
                 + {"auto": "From US SEC filings, checked daily.", "filed": f"From annual reports, {kind_meta.get('fetched_at')}. Not live.",
                    "found": f"From {kind_meta.get('endpoint') or 'its website'}, {kind_meta.get('fetched_at')}. Not live.",
                    "upload": "Your file. Kept for this session only.", "none": "No permitted statements for this company yet."}[KIND])
                + "</div>"
                f"<div class='user'><div class='av'>{''.join(w[0] for w in C.PROFILE_NAME.split())}</div><div>"
                f"<div style='font-size:13px;color:#fff;font-weight:500'>{C.PROFILE_NAME}</div>"
                f"<div class='small'>{C.PROFILE_ROLE}</div></div></div>", unsafe_allow_html=True)

# Freshness banner: never silent
warn = D.stale_warnings(uni)
if warn:
    fails = [w for w in warn if w.startswith("FAILED")]
    stales = [w for w in warn if w.startswith("STALE")]
    if stales:
        st.warning("**Some data is not fresh.** " + " · ".join(w.replace("STALE  ", "") for w in stales[:6])
                   + (f" (+{len(stales) - 6} more)" if len(stales) > 6 else ""))
    if fails:
        st.error("**Some sources returned nothing.** " + " · ".join(w.replace("FAILED ", "") for w in fails[:6])
                 + (f" (+{len(fails) - 6} more)" if len(fails) > 6 else ""))

# ===========================================================================
# Pages that work even when the selected company has no accounts
# ===========================================================================
def spark(vals):
    v_ = [x for x in vals if x is not None]
    if len(v_) < 2:
        return ""
    lo_, hi_ = min(v_), max(v_)
    xy = [(i * 46 / (len(v_) - 1) + 4, 25 - (x - lo_) / ((hi_ - lo_) or 1) * 20) for i, x in enumerate(v_)]
    pts_ = " ".join(f"{a:.1f},{b:.1f}" for a, b in xy)
    return (f"<svg width='54' height='30'><polyline points='{pts_}' fill='none' stroke='{K['claret']}' stroke-width='2'/>"
            f"<circle cx='{xy[-1][0]:.1f}' cy='{xy[-1][1]:.1f}' r='3' fill='{K['claret']}'/></svg>")


def kpi_strip(cells):
    """cells: (label, value, sub html, sparkline values)"""
    st.markdown(f"<div class='kpis' style='--n:{len(cells)}'>" + "".join(
        f"<div class='kpi'><div class='kpi-label'>{l_}</div><div class='kpi-v'>{v_}</div><div class='kpi-s'>{s_ or '&nbsp;'}</div>{spark(sp_)}</div>"
        for l_, v_, s_, sp_ in cells) + "</div>", unsafe_allow_html=True)


def open_company(t_):
    st.session_state["open_company"] = t_


def delayed_chart(t_):
    """TradingView's free embeddable widget. It loads in the visitor's browser and shows delayed BSE prices, with TradingView's credit."""
    sym = U.symbol_of(t_)
    cfg = json.dumps({"symbols": [[sym, f"BSE:{sym}|12M"]], "chartOnly": False, "width": "100%", "height": 370, "locale": "en", "colorTheme": "light",
                      "autosize": False, "chartType": "area", "lineColor": K["claret"], "topColor": "rgba(10,143,102,.15)",
                      "bottomColor": "rgba(10,143,102,0)"})
    # TradingView's own page in a sandboxed cross-origin frame: no third-party script runs inside this app
    st.iframe("https://s.tradingview.com/embed-widget/symbol-overview/?locale=en#" + quote(cfg), height=380)
    st.markdown(f"<a class='small' href='https://www.tradingview.com/symbols/BSE-{sym}/' rel='noopener nofollow' target='_blank'>"
                f"{sym} chart by TradingView</a>", unsafe_allow_html=True)
    st.caption("Delayed BSE price, shown by TradingView's free widget. For viewing only: the app's calculations do not use it. "
               "Some smaller companies are not on it.")


def use_figures(df_, filename, done):
    st.session_state.setdefault("uploads", {})[tk] = P.upload_record(tk, df_, filename)
    st.session_state["own_data_n"] = st.session_state.get("own_data_n", 0) + 1
    st.session_state["up_done"] = done
    st.session_state["own_msg"] = f"Loaded {len(df_)} figures for {nm(tk)}. Every page now uses them."
    st.rerun()


def upload_box():
    if msg := st.session_state.pop("own_msg", None):
        st.success(msg)
    st.caption(f"For **{nm(tk)}**. Your file is used in this browser session only and is not saved.")
    u_pdf, u_tab = st.tabs(["Annual report (PDF)", "Template (CSV or Excel)"])
    with u_pdf:
        st.caption("Upload the company's annual report. The app finds the consolidated statements, reads two years and checks them. "
                   "It works on most Ind AS reports, not on scanned pages, banks or insurers.")
        up = st.file_uploader("Annual report, PDF", type=["pdf"], key=f"pdf_{tk}", max_upload_size=C.PDF_MAX_MB)
        if up is not None and st.session_state.get("up_done") != (tk, up.file_id):
            ck = f"parsed_{up.file_id}"
            if ck not in st.session_state:
                bar = st.progress(0.0, "Reading the report. A 400-page report takes about a minute.")
                try:
                    pgs = FP.pdf_pages(up.getvalue(), C.PDF_MAX_PAGES, bar.progress)
                    o_ = FP.parse(pgs)
                    op_ = FP.audit_opinion(pgs, o_.pages["BS"][0]) if o_.pages else None
                except Exception as e_:  # noqa: BLE001  a damaged or locked PDF
                    o_, op_ = FP.Parsed(problems=[f"The PDF could not be opened ({type(e_).__name__})."]), None
                bar.empty()
                st.session_state[ck] = (o_, op_)
            o_, op_ = st.session_state[ck]
            for x_ in o_.problems:
                st.error(x_)
            if o_.rows and not o_.problems:
                rows_ = FP.to_long(o_, tk, nm(tk).rsplit(" (", 1)[0], f"uploaded report {up.name[:60]}")
                if op_:
                    rows_.append({**rows_[0], "fiscal_year": o_.years[0], "field": "audit_opinion", "value": op_[0], "page": f"PDF p.{op_[1]}",
                                  "note": "Auditor's report on the consolidated accounts, read by rule"})
                df_ = pd.DataFrame(rows_, columns=P.COLUMNS)
                good_ = sum(c_["ok"] for c_ in o_.checks)
                st.markdown(f"**{o_.years[0]} and {o_.years[1]}**, in ₹ {o_.unit}, from pages "
                            f"{', '.join(str(x_) for v_ in o_.pages.values() for x_ in v_)}. {good_} of {len(o_.checks)} accounting checks passed.")
                for c_ in o_.checks:
                    if not c_["ok"]:
                        (st.error if c_["hard"] else st.warning)(f"{c_['check']}: {c_['detail']}")
                show_df(pd.DataFrame([{"line": S.LABEL.get(f_, f_.replace("_", " ")), **{y_: (df_[(df_.field == f_) & (df_.fiscal_year == y_)]["value"].tolist() or [""])[0] for y_ in o_.years},
                                       "page": df_[df_.field == f_]["page"].iloc[0], "read from": df_[df_.field == f_]["note"].iloc[0]} for f_ in df_["field"].unique()]), height=300)
                if o_.ok:
                    st.caption("Compare a few lines with the report before you rely on them.")
                    if st.button("Use these figures", type="primary", key="pdf_use"):
                        use_figures(df_, up.name, (tk, up.file_id))
                else:
                    st.caption("A check failed, so these figures cannot be used. Fill the template instead.")
    with u_tab:
        st.caption("Fill the template from the annual report (consolidated, ₹ crore). Blank cells stay missing.")
        u1, u2 = st.columns([1, 2], gap="medium")
        u1.download_button("Download the template (CSV)", P.template(), file_name="statements_template.csv", mime="text/csv", width="stretch",
                           icon=":material/download:")
        up2 = u2.file_uploader("Filled template, CSV or Excel", type=["csv", "xlsx"], key=f"up_{tk}", max_upload_size=C.UPLOAD_MAX_MB)
        if up2 is not None and st.session_state.get("up_done") != (tk, up2.file_id):
            df_, errs, warns = P.parse_upload(up2.getvalue(), up2.name, tk, nm(tk).rsplit(" (", 1)[0])
            for w_ in warns:
                st.warning(w_)
            for e_ in errs:
                st.error(e_)
            if df_ is not None:
                show_df(df_.pivot_table(index="field", columns="fiscal_year", values="value", aggfunc="first").reset_index())
                if st.button("Use these figures", type="primary", key="up_use"):
                    use_figures(df_, up2.name, (tk, up2.file_id))
    if tk in st.session_state.get("uploads", {}) and st.button("Remove my file", key="up_del"):
        st.session_state["uploads"].pop(tk)
        st.session_state["own_data_n"] = st.session_state.get("own_data_n", 0) + 1
        st.rerun()


def page_sources():
    st.markdown("### Data sources")
    st.caption("Where each kind of data comes from, and whether it updates by itself.")
    stored = [t_ for t_, k_ in HAVE.items() if k_ == "filed"]
    n_auto = sum(k_ == "auto" for k_ in HAVE.values())
    kpi_strip([("Companies you can search", f"{len(NAMES):,}", "names and symbols", []),
               ("With accounts in the app", f"{len(NAMES):,}" if C.ALLOW_YAHOO else f"{len(HAVE)}",
                "fetched on demand" if C.ALLOW_YAHOO else f"others are fetched when opened", []),
               ("With automatic prices", f"{len(NAMES):,}" if C.ALLOW_YAHOO else "0", "delayed" if C.ALLOW_YAHOO else "needs an exchange licence", []),
               ("Ratios tested", f"{len(RT.IDS)}", "plus sector metrics", []),
               ("Forensic models", "8", "by sector", []),
               ("Trust Score", "5", "validated companies", [])])
    show_df(pd.DataFrame([
        {"source": "Yahoo Finance", "gives": "Statements and delayed prices, any NSE company", "type": P.KINDS["auto"],
         "here": "On" if C.ALLOW_YAHOO else "Off: personal-use data, permission needed"},
        {"source": "US SEC EDGAR", "gives": "Statements: " + ", ".join(U.symbol_of(t_) for t_ in C.SEC_FILERS), "type": P.KINDS["auto"],
         "here": "On (backup)" if C.ALLOW_YAHOO else "On, checked daily"},
        {"source": "Company annual reports", "gives": "Statements: " + (", ".join(U.symbol_of(t_) for t_ in stored) or "none yet")
         + "; Coffee Day FY14 to FY19 (back-test)", "type": P.KINDS["filed"], "here": "On, with document and page"},
        {"source": "Company websites", "gives": "Latest annual report of any company, found and read when you open it. Ready now: "
         + str(sum(k_ == "found" for k_ in HAVE.values())), "type": P.KINDS["found"], "here": "On" if C.AUTO_ON and not C.ALLOW_YAHOO else "Not needed (Yahoo is on)"},
        {"source": "Your file", "gives": "Statements for any company you choose", "type": P.KINDS["upload"], "here": "On, this session only"},
        {"source": "TradingView widget", "gives": "Delayed price chart, for viewing only", "type": P.KINDS["auto"], "here": "On, under Market data"},
        {"source": "NSE filings", "gives": "Shareholding, pledge, announcements", "type": P.KINDS["auto"],
         "here": "On" if C.ALLOW_NSE else "Off: NSE does not allow automated collection"},
        {"source": "World Bank", "gives": "India GDP deflator (Ohlson score)", "type": P.KINDS["auto"], "here": "On"},
    ]))
    st.markdown("##### Add a company's statements")
    upload_box()
    st.markdown("##### Add share prices")
    st.caption("P/E, Cash-Verified P/E and the Add test need a price. Read it from any source you may use and give its date. "
               "It is never treated as live" + ("; a company with an automatic price ignores it." if C.ALLOW_YAHOO else "."))
    own = st.session_state.setdefault("own_prices", {})
    base_ = pd.DataFrame([{"ticker": t_, "company": nm(t_), "price": own.get(t_, (None, None))[0],
                           "date": pd.Timestamp(own.get(t_, (None, D.now_ist().date()))[1])} for t_ in TICKERS])
    base_["price"] = base_["price"].astype(float)
    pf1, pf2 = st.columns([2, 1], vertical_alignment="bottom")
    pf = pf1.file_uploader("Or load a price file for many companies (CSV or Excel with symbol and price or close)", type=["csv", "xlsx"], key="px_file",
                           max_upload_size=C.PRICE_FILE_MAX_MB)
    pd_ = pf2.date_input("Date, if the file has none", value=D.now_ist().date(), max_value=D.now_ist().date(), key="px_file_date")
    if pf is not None and st.session_state.get("px_done") != pf.file_id:
        got_, bad_ = P.parse_prices(pf.getvalue(), pf.name, set(NAMES), pd_)
        for b_ in bad_:
            st.error(b_)
        if got_:
            st.session_state["own_prices"] = {**own, **got_}
            st.session_state["own_data_n"] = st.session_state.get("own_data_n", 0) + 1
            st.session_state["px_done"] = pf.file_id
            st.session_state["own_msg"] = f"Loaded {len(got_):,} prices for this session."
            st.rerun()
    with st.form("own_price_form", border=False):
        ed = st.data_editor(base_, hide_index=True, width="stretch", disabled=["ticker", "company"], key=f"px_ed_{tk}", column_config={
            "ticker": None, "price": st.column_config.NumberColumn("price, ₹", min_value=0.01, max_value=1e7, format="%.2f"),
            "date": st.column_config.DateColumn("price date", max_value=D.now_ist().date())})
        if st.form_submit_button("Use these prices"):
            st.session_state["own_prices"] = {**own, **{r_.ticker: (float(r_.price), pd.Timestamp(r_.date).date()) for r_ in ed.itertuples()
                                                        if pd.notna(r_.price) and r_.price > 0 and pd.notna(r_.date)}}
            for r_ in ed.itertuples():
                if pd.isna(r_.price):
                    st.session_state["own_prices"].pop(r_.ticker, None)
            st.session_state["own_data_n"] = st.session_state.get("own_data_n", 0) + 1
            st.rerun()
    st.markdown("##### Stored figures")
    for t_ in stored:
        st.download_button(f"{nm(t_)}: figures with page references (CSV)", (C.FILINGS_DIR / f"{U.symbol_of(t_)}.csv").read_bytes(),
                           file_name=f"{U.symbol_of(t_)}_filings.csv", mime="text/csv", key=f"dl_{t_}")
    st.download_button("Coffee Day FY14 to FY19 (CSV)", C.BACKTEST_CSV.read_bytes(), file_name="backtest_history.csv", mime="text/csv")


def page_explorer():
    st.markdown("### Company explorer")
    st.caption(f"{len(NAMES):,} NSE main-board companies. Names and symbols only: financial data is fetched when you open a company.")
    flt = st.text_input("Filter by name, symbol or ISIN", key="explore_q")
    tbl_m = pd.DataFrame(master.get("payload") or [])
    if len(tbl_m):
        if flt:
            tbl_m = tbl_m[tbl_m[["symbol", "name", "legal_name", "isin"]].apply(
                lambda c_: c_.str.contains(flt, case=False, regex=False, na=False)).any(axis=1)]
        tbl_m = tbl_m.reset_index(drop=True)
        ev_ = st.dataframe(tbl_m[["symbol", "name", "isin", "series"]], hide_index=True, width="stretch", height=460,
                           on_select="rerun", selection_mode="single-row", key=f"explore_{flt}")
        sel_ = ev_.selection.rows if ev_ else []
        st.caption(f"{len(tbl_m):,} shown. Tick a row, then open it.")
        if sel_ and st.button(f"Open {tbl_m.loc[sel_[0], 'name']}", type="primary", icon=":material/open_in_new:"):
            st.session_state["open_company"] = tbl_m.loc[sel_[0], "symbol"] + ".NS"
            st.session_state["page"] = "Overview"
            st.rerun()


def page_backtest():
    st.markdown("### Back-test: Coffee Day Enterprises (stored history)")
    note("Source: <b>backtest_history.csv</b>, a stored file. Each figure carries an "
         "annual-report page reference. "
         + ("FY-end prices come live from yfinance history." if C.ALLOW_YAHOO else
            "Year-end prices are not available on this server, so Altman Z and other price-based tests are missing here."))
    if ban is None or "latest" not in (ban or {}):
        filled = 0
        try:
            raw = pd.read_csv(C.BACKTEST_CSV, dtype=str).fillna("")
            filled = int((raw["value"].str.strip() != "").sum())
            total = len(raw)
        except Exception:  # noqa: BLE001
            total = 0
        st.warning(f"The template is not filled yet ({filled} of {total} figures). See README section 7.")
    else:
        ys = sorted(ban["ets_by_year"], key=lambda s: int(s[2:]))
        e_ = [ban["ets_by_year"][y]["ets"] for y in ys]
        f5 = go.Figure()
        for lo, hi, col in ((0, 50, K["t_red"]), (50, 70, K["t_amber"]), (70, 100, K["t_green"])):
            f5.add_hrect(y0=lo, y1=hi, fillcolor=col, opacity=0.55, line_width=0, layer="below")
        f5.add_trace(go.Scatter(x=ys, y=e_, mode="lines+markers+text", text=[f_(v) for v in e_], textposition="top center",
                                line=dict(color=K["claret"], width=2), marker=dict(size=9), showlegend=False,
                                hovertemplate="%{x}: ETS %{y:.0f}<extra></extra>"))
        f5.add_shape(type="line", x0=ys[-1], x1=ys[-1], y0=0, y1=100, line=dict(color=K["ink"], dash="dot"))
        f5.add_annotation(x=ys[-1], y=97, text="last FY before Jul 2019 collapse", showarrow=False, xanchor="right",
                          font=dict(size=11, color=K["muted"]))
        f5 = base_layout(f5, h=320, title=dict(text="Earnings Trust Score by year", font=dict(size=13)))
        f5.update_yaxes(range=[0, 100])
        show_fig(f5, key="bt")
        rows, kos = [], {}
        for y in ys:
            ks = SC.knockouts(bt, {**ban, "fy": y, "latest": ban["years"][y]})
            kos[y] = [k["id"] for k in ks]
            e = ban["ets_by_year"][y]
            rows.append({"FY": y, "ETS": "-" if e["ets"] is None else f"{e['ets']:.0f}", "coverage": f"{e['coverage']:.0%}",
                         **{p: ("-" if d["score"] is None else f"{d['score']:.0f}") for p, d in e["pillars"].items()},
                         "knock-outs": ", ".join(kos[y]) or "none"})
        # V2 verdict + lead time (computed, not typed)
        ets_ = {y: ban["ets_by_year"][y]["ets"] for y in ys}
        flagged = {y: bool(kos[y]) or (ets_[y] is not None and ets_[y] < C.ETS_HOLD) for y in ys}
        e16, e18 = ets_.get("FY16"), ets_.get("FY18")
        drop_ok = e16 is not None and e18 is not None and e16 - e18 >= C.BACKTEST_PASS_DROP
        v2 = ("FY18" in flagged) and (flagged["FY18"] or drop_ok)
        listed = [y for y in ys if pd.Timestamp(bt.fy_end[y]) >= pd.Timestamp(C.BACKTEST_LISTED)]       # listed years
        first = next((y for y in listed if flagged[y]), None)
        event = pd.Timestamp(C.BACKTEST_EVENT_DATE)
        if first:
            avail = pd.Timestamp(bt.fy_end[first]) + pd.Timedelta(days=C.RESULTS_LAG_DAYS)
            lead = (event - avail).days / 30.44
            lead_txt = (f"First flag on data a listed investor could see: <b>{first}</b> "
                        f"({', '.join(kos[first]) or 'ETS < ' + str(C.ETS_HOLD)}), usable from about {avail:%d %b %Y} "
                        f"(year-end + {C.RESULTS_LAG_DAYS} days), <b>{lead:.0f} months</b> before the {event:%b %Y} collapse.")
        else:
            lead_txt = "No listed year was flagged before the collapse."
        tone = K["green"] if v2 else K["red"]
        st.markdown(f"<div style='border-left:4px solid {tone};padding:6px 12px;background:{K['card']};margin:6px 0'>"
                    f"<b>V2 back-test: {'PASS' if v2 else 'FAIL'}.</b> FY18: ETS {f_(e18)}, knock-outs "
                    f"{', '.join(kos.get('FY18', [])) or 'none'}; ETS change FY16 to FY18 {f_(None if e16 is None or e18 is None else e18 - e16)} pts. "
                    f"{lead_txt}</div>", unsafe_allow_html=True)
        show_df(pd.DataFrame(rows))
        st.caption(f"Pass test (Design Spec 3): FY18 data gives ETS < {C.ETS_HOLD} or a knock-out, or ETS falls "
                   f"{C.BACKTEST_PASS_DROP}+ points FY16 -> FY18. FY14-FY16 are IGAAP and FY17 onward Ind AS: a known break. "
                   "FY14-FY15 are pre-listing (IPO Nov 2015): no price, so no market-based tests.")
        # what drove the flags (computed metric values, per year)
        drv = [("altman_z", "Altman Z"), ("ohlson_p", "Ohlson P"), ("pledge_pct", "Pledge % of promoter"),
               ("cce", "CFO / EBITDA"), ("sloan", "Sloan ratio"), ("m_score", "Beneish M"), ("c_score", "Montier C"),
               ("f_score", "Piotroski F"), ("gov_events", "Audit / governance level")]
        other_ = (bt.nse.get("manual_other") or {})
        fx = lambda v: f"{v:.2f}" if abs(v) < 10 else f"{v:.1f}"  # noqa: E731
        drows = []
        for mid, lab in drv:
            row = {"metric": lab}
            for y in ys:
                r_ = ban["years"][y].get(mid)
                row[y] = "-" if r_ is None or r_.value is None or pd.isna(r_.value) else fx(r_.value)
            drows.append(row)
        row = {"metric": "RPT advances / revenue (S7-8, manual)"}
        for y in ys:
            a_, rv = (other_.get(y, {}).get("rpt_advances") or {}).get("value"), bt.v("revenue", y)
            row[y] = "-" if a_ is None or pd.isna(a_) or pd.isna(rv) or not rv else f"{100 * a_ / rv:.1f}%"
        drows.append(row)
        st.markdown("**What the tool saw, year by year**")
        show_df(pd.DataFrame(drows))
        st.caption("Reading: accrual tests (Sloan, CFO/EBITDA, Beneish M) stayed clean because the cash left through "
                   "related-party loans, not through booked profit. The flags came from distress (Altman Z with Ohlson P, K2), "
                   "rising promoter pledge and related-party advances. Pointers for diligence, not proof of fraud.")
        other = (bt.nse.get("manual_other") or {})
        if other:
            st.markdown("**Manual exhibits (not scored)**")
            show_df(pd.DataFrame([{"FY": y, "item": k, "value": d["value"], "source": d["source"]}
                                  for y, dd in other.items() for k, d in dd.items()]))


def page_methodology():
    st.markdown("### Who, what problem, what decision")
    st.markdown(f"**User:** {C.STAKEHOLDER}.  \n**Problem:** EMS stocks are priced on reported earnings growth; the fund's "
                "screens do not test whether earnings are backed by cash or whether disclosures are reliable.  \n"
                "**Decision:** Add / Hold at half weight / Exit, re-run after each result and shareholding filing.")
    if sc.scope and "latest" in an:
        st.markdown(f"### What applies to {sc.name}")
        st.caption(f"{sc.scope['family_label']}: {sc.scope['why']}. {sc.scope['unrated']}.")
        show_df(U.scope_table(sc.scope, an["latest"]))
    st.markdown("### Earnings Trust Score (EMS case study)")
    show_df(pd.DataFrame([{"pillar": p, "name": C.PILLAR_NAMES[p], "weight": w,
                           "metrics (weight in pillar)": ", ".join(f"{m} ({mw})" for m, (pp, mw) in C.METRIC_WEIGHTS.items() if pp == p)}
                          for p, w in C.PILLAR_WEIGHTS.items()]))
    st.markdown("**Scoring bands** (first matching band gives the points; COURSE vs OURS cut-offs are marked in config.py)")
    show_df(pd.DataFrame([{"metric": k, "bands": " · ".join(f"{op} {b} -> {pts}" if op != "else" else f"else -> {pts}" for op, b, pts in v)}
                          for k, v in C.BANDS.items()]))
    st.markdown(f"**Actions.** Knock-outs first (any one -> Exit): K1 M > -2.22 and C >= 4; K2 Ohlson P > 0.5"
                f"{' confirmed by Altman Z < 2.99 (OURS)' if C.K2_REQUIRE_ALTMAN_CONFIRM else ''}, or Z < 1.81 with F <= 3; "
                f"K3 auditor resignation or modified opinion; K4 CFO < 0 two years with rising net debt "
                f"({'Introduction-stage exemption only if PAT <= 0, OURS' if C.K4_INTRO_EXEMPT_ONLY_IF_LOSS else 'not introduction stage'}). "
                f"Then ETS >= {C.ETS_ADD} and Cash-Verified P/E <= {C.CVPE_PREMIUM_LIMIT}x peer median -> Add; "
                f"ETS >= {C.ETS_ADD} but expensive, or {C.ETS_HOLD}-{C.ETS_ADD - 1} -> Hold at half weight; below {C.ETS_HOLD} -> Exit. "
                f"Coverage below {C.COVERAGE_MIN_FOR_ADD:.0%} blocks Add.")
    st.markdown("### Formulas used (from the session decks)")
    seen, frows = set(), []
    for mid, r in (an.get("latest") or (ban or {}).get("latest") or {}).items():
        if r.name in seen:
            continue
        seen.add(r.name)
        frows.append({"metric": r.name, "formula": r.formula, "deck": r.deck})
    show_df(pd.DataFrame(frows).sort_values("deck"))
    st.markdown("### Validation checks")
    if not CASE_VIEW or "latest" not in an:
        st.caption("Validation covers the EMS case study only. Pick one of those five companies to see it.")
    else:
        import validation as VAL
        fp_ = VAL.false_positive_table(std, analyses, U.CASE_STUDY)
        st.markdown(f"**V4 false positives:** {fp_.attrs.get('summary', 'n/a')} across the five firms. The tool separates "
                    "firms; it does not flag everyone.")
        show_df(fp_)
        _, pairs_ = VAL.redundancy(analyses, U.CASE_STUDY)
        st.markdown("**V7 redundancy:** scored metrics with |r| > 0.8 across all firm-years (Pearson, n >= 8).")
        if len(pairs_):
            show_df(pairs_)
        else:
            st.caption("No pair above 0.8.")
        st.caption("Not testable (too few firm-years or constant): " + ", ".join(pairs_.attrs.get("excluded", [])) +
                   ". Weights were not changed after this check; the overlap is disclosed instead. Weight and threshold "
                   "sensitivity, point-in-time and back-test results are in the Excel export (Sens_*, PointInTime, Backtest_sens).")
    st.markdown("### Experimental earnings-quality score (other sectors)")
    st.markdown("The same course tests and bands as the Earnings Trust Score. Tests that do not suit a sector are removed and the weights are spread over the rest. "
                f"It needs data for at least {Q.MIN_COVERAGE:.0%} of the weight. The range comes from {Q.DRAWS} random pillar weights. "
                "It gives no Add, Hold or Exit, and it does not cover banks, NBFCs or insurers.")
    pn_ = sector_panel(tuple(sorted(P.available())), _SIG)
    if pn_["rho"] is not None:
        st.markdown(f"**Historical check.** Across {pn_['n']} company-years with stored accounts, the rank correlation between the score and the next year's CFO/PAT is "
                    f"**{pn_['rho']:+.2f}**. " + ("The sign is right but the sample is small, so the score stays experimental."
                                                  if pn_["rho"] > 0 else "The score does not line up with later cash conversion here, so read it with caution."))
    st.markdown("### Data permissions")
    for b_ in C.DATA_RULES:
        st.markdown(f"- {b_}")
    st.markdown("### Data")
    st.markdown("- Company list: Upstox public instruments file (names and symbols only, no prices), cached 24 h. Peers: "
                "Yahoo industry screen, nearest market cap. Only the selected company and its peers are fetched.\n"
                "- yfinance: annual and quarterly statements, price history, market cap (live, cached 6 h); "
                f"live quote every {C.PRICE_TTL_MIN} min.\n"
                "- NSE: shareholding and announcements (live, cached 6 h). Promoter pledge from each quarter's "
                "shareholding-pattern XBRL filed with NSE, because NSE's pledge dataset is empty.\n"
                "- World Bank: India GDP deflator for Ohlson's size term (beyond course adaptation).\n"
                "- Without Yahoo: US SEC filings (automatic), stored annual-report figures (historical) and your own uploads. See Data sources.\n"
                "- Stored: backtest_history.csv and company_filings. Any failed fetch shows the last good pull with 'stale since'.")
    st.markdown("### AI use and reliability checks")
    st.markdown("- Python computes every number; anomaly detection is Python.\n"
                "- The LLM (Google Gemini, free tier) sees only the JSON pack; the system prompts are in ai_layer.py and in the prompt log.\n"
                "- A verifier checks every number in a memo or answer against the JSON; one automatic rewrite on failure. "
                "It confirms a number exists in the JSON, not that it is attached to the right metric: read the memo against the JSON.\n"
                "- The decision comes from the score rules; the model may explain it but not change it.\n"
                "- Every call is logged to logs/ai_calls.jsonl (time, prompt, response, verification, tokens).")
    st.markdown("### Limitations")
    st.markdown(f"- About 4 years of annual data from yfinance; two-year scores give 3 data points.\n"
                f"- Cash-flow accrual: the deck's worked example adds the investment outflow as positive; this app uses "
                f"`{C.CF_ACCRUAL_CFI_SIGN}` (config.CF_ACCRUAL_CFI_SIGN).\n"
                "- Ohlson's probability is sensitive to units (Rs crore and India deflator vs Ohlson's US$ million and 1968 index). "
                "Its 6.03 x TL/TA term also penalises the supplier-credit funding common in EMS, so K2 asks Altman Z to agree.\n"
                "- DSCR is a historical proxy; Indian cash-flow statements can include loan roll-overs in repayments.\n"
                "- Regression-based AEM/REM models were left out: 5 firms x 4 years is too small.\n"
                "- Benford on published statements has a small n; it points where to look, nothing more.")
    if "xlsx" in st.session_state and st.session_state["xlsx"][2] == SEL:
        data, name, _ = st.session_state["xlsx"]
        st.download_button("Download data & calculations (Excel)", data, file_name=name, key="dl2",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    else:
        st.caption("Use 'Build Excel export' in the sidebar to create the data & calculation file.")


OPEN_PAGES = ("Company explorer", "Historical backtesting", "Methodology", "Data sources")     # work without a selected company's accounts
if not fy or "latest" not in an:
    if page in OPEN_PAGES:
        {"Company explorer": page_explorer, "Historical backtesting": page_backtest, "Methodology": page_methodology,
         "Data sources": page_sources}[page]()
        st.stop()
    st.title(nm(tk))
    failed_ = {k: p_ for k, p_ in uni["companies"].get(tk, {}).items() if p_["status"] == "failed"}
    job_ = AF.JOBS.get(tk)
    if job_ and not job_["done"]:
        @st.fragment(run_every=2)
        def waiting():
            j_ = AF.JOBS.get(tk)
            if not j_ or j_["done"]:
                st.session_state.pop("universe_key", None)
                st.rerun()
            secs = int(D.now_ist().timestamp() - j_["t0"])
            note(f"<b>Getting {escape(nm(tk))}'s accounts.</b> Finding its latest annual report on its own website, then reading and checking it. "
                 f"This usually takes one to three minutes, once per company. {secs} seconds so far."
                 + "".join(f"<br><span class='small'>{'✓' if k_ < len(j_['log'][-4:]) - 1 else '…'} {escape(str(x_))}</span>" for k_, x_ in enumerate(j_["log"][-4:])))
        waiting()
    else:
        hit_ = AF.cached(tk) or (job_ or {}).get("result") or {}
        msg_ = (f"Yahoo has no data for this symbol ({failed_['yf_history'].get('error')})." if "yf_history" in failed_ else
                f"The source did not answer ({failed_['filing'].get('error')}). Press Refresh data to try again." if "filing" in failed_ else
                "No usable year was found." if C.ALLOW_YAHOO else
                f"The app looked for its annual report by itself. {hit_.get('why') or 'None could be verified.'}" if hit_ else
                "Its accounts are not in the app yet.")
        note(f"<b>No statements for {escape(nm(tk))}.</b> {escape(msg_)} Nothing is estimated.")
        if hit_ and not C.ALLOW_YAHOO:
            st.button("Try again", icon=":material/refresh:", key="auto_again", on_click=AF.forget, args=(tk,))
            if hit_.get("reports"):
                with st.expander("What was tried"):
                    show_df(pd.DataFrame([{"document": r_["url"], "result": r_["result"]} for r_ in hit_["reports"]]))
    if page == "Market data":
        delayed_chart(tk)
    ready = [t_ for t_ in HAVE if t_ != tk][:8]
    if ready:
        st.markdown("##### Open a company that is ready")
        cols_ = st.columns(min(4, len(ready)))
        for i_, t_ in enumerate(ready):
            cols_[i_ % len(cols_)].button(nm(t_), key=f"open_{t_}", width="stretch", on_click=open_company, args=(t_,))
    if not (job_ and not job_["done"]):
        st.markdown("##### Or add this company yourself")
        upload_box()
    st.stop()

V = SC.view_year(sc, an, fy)
res, ets_d, dec = V["res"], V["ets"], V["decision"]
mkt = sc.market

# ===========================================================================
# Company header: what am I looking at?
# ===========================================================================
SECTOR = U.sector_of(tk, sc)
QA = Q.assess(sc, an, fy)
ph_ = sc.raw.get("price_history")
px_, prev_ = mkt.get("price_live"), None
if mkt.get("price_manual"):
    prev_ = mkt.get("price_prev")
elif ph_ is not None and len(ph_) > 1 and px_:
    before = ph_.loc[ph_.index.normalize() < pd.Timestamp(mkt.get("price_live_date"))]
    prev_ = float(before["Close"].iloc[-1]) if len(before) else None
day = "" if not (px_ and prev_) else (f"<span class='{'up' if px_ >= prev_ else 'dn'}'>{'▲' if px_ >= prev_ else '▼'} "
                                      f"{abs(px_ / prev_ - 1):.2%}</span> <span class='small'>vs previous close</span>")


def pill(text, tone):
    fg, bg = {"green": (K["green"], K["t_green"]), "amber": ("#8A5A10", K["t_amber"]), "red": (K["red"], K["t_red"]),
              "muted": ("#4B555D", "#EEF1EE")}[tone]
    return f"<span class='pill' style='color:{fg};background:{bg}'>{text}</span>"


MC_LABEL = f"Market cap at {mkt['valued_at']}: " if mkt.get("valued_at") else "Market cap "
data_pill = pill({"auto": "↻ ", "found": "↻ ", "filed": "▤ ", "upload": "↑ "}.get(KIND, "") + P.KINDS[KIND], "muted")
tone_ = "muted" if sc.scope else {"Add": "green", "Exi": "red"}.get(dec["action"][:3], "amber")
trust = (pill(f"◐ Experimental earnings quality {QA['score']:.0f}", "muted") if QA and QA["score"] is not None else
         pill("○ Not rated: sector analysis", "muted")) if sc.scope else pill(
    f"{'✓' if tone_ == 'green' else '▲' if tone_ == 'red' else '●'} Earnings Trust Score {f_(ets_d['ets'])} · {dec['action']}", tone_)
st.markdown(
    f"<div class='co'><div class='co-id'><div class='mono'>{U.symbol_of(tk)[:3]}</div><div><div class='co-n'>{sc.name}</div>"
    f"<div class='small'>NSE: {U.symbol_of(tk)} &nbsp;·&nbsp; {SECTOR['name']} &nbsp;·&nbsp; "
    f"{crore(mkt.get('mcap_live'), MC_LABEL) + ' &nbsp;·&nbsp; ' if mkt.get('mcap_live') else ''}{fy}{' (past year)' if V['historical'] else ''}</div>"
    f"<div style='margin-top:6px'>{trust} {data_pill}</div></div></div>"
    + (f"<div><div class='px'>₹{px_:,.2f}</div><div style='text-align:right;font-size:12.5px'>{day}</div>"
       f"<div class='small' style='text-align:right'>{'Price' if mkt.get('price_manual') else 'Delayed price, set'} "
       f"{mkt.get('price_time') or mkt.get('price_live_date')}</div></div>" if px_ else
       "<div class='small' style='text-align:right'>" + (f"Valued at {mkt['valued_at']}, not today." if mkt.get("valued_at") else "No share price loaded.")
       + "<br>Add a newer price under Data sources.</div>")
    + "</div>", unsafe_allow_html=True)
if page == "Overview" and KIND in ("filed", "found", "upload"):
    st.caption({"found": f"Read automatically from the annual report on {kind_meta.get('endpoint') or 'the company website'}, {kind_meta.get('fetched_at')}. It passed the accounting "
                         "checks but no person has reviewed it. Every figure's document and page are in the Export centre.",
                "filed": f"Historical data: company annual reports, {kind_meta.get('fetched_at')}. It does not update by itself. Every figure's "
                         "document and page are in the Export centre.",
                "upload": "Figures come from the file you uploaded. They have not been checked."}[KIND])
if sc.scope and page in ("Overview", "Forensic analysis"):
    st.caption(f"{sc.scope['unrated']}. Sector: {sc.scope['why']}. {sc.currency_note}")
for c_ in U.data_checks(sc, an):
    st.warning(c_)


RATIOS = RT.table(sc, an, fy)
ratio = {r_["id"]: r_ for _, r_ in RATIOS.iterrows()}
SCORE = SE.scorecard(tk, std, analyses, SECTOR, fy)
SCORE = SCORE[SCORE["value"].notna()] if len(SCORE) else pd.DataFrame(columns=["id", "role", "value", "name", "show", "vs_peers"])
REG = Q.regulatory(SECTOR["id"], dict(zip(SCORE["id"], SCORE["value"]))) if SECTOR["financial"] else []
SFLAGS = SE.flags(sc, an, SECTOR, fy)
SMODELS = SE.models(sc, an, SECTOR, fy)
s_hit, s_tested = [f for f in SFLAGS if f["state"]], [f for f in SFLAGS if f["state"] is not None]
VS = {"better": "▲ better", "weaker": "▼ weaker"}

# Shared inputs for the glance strip and the detail panels
alerts_v = an["alerts"] if not V["historical"] else A.run_alerts(sc, {**an, "fy": fy, "latest": res})
tested_ = sum(a["triggered"] is not None for a in alerts_v)      # an untested rule is not a clean rule
NO_ALERT = (chip(f"no alert in {tested_} tested", K["green"]) if tested_ >= 6
            else chip(f"{tested_} of {len(alerts_v)} alerts apply", K["muted"]))
SEV_ORDER = {"Critical": 0, "High": 1, "Watch": 2}
trig = sorted([a for a in alerts_v if a["triggered"]], key=lambda a: SEV_ORDER.get(a["severity"], 3))
anoms_dash = AI.detect_anomalies(tk, analyses) if not V["historical"] else []


def short(text, n=95):
    t = text.split(";")[0].split(" (")[0]
    return t if len(t) <= n else t[: n - 1] + "…"


checklist = []
for k in V["knockouts"]:
    checklist.append((f"ko_{k['id']}", f"[{k['id']} knock-out] {k['why']}", f"{k['id']}: {short(k['why'], 70)}"))
for a in trig:
    checklist.append((f"al_{a['id']}", f"[{a['id']} {a['severity']}] {a['verify_next']}", f"{a['id']}: {short(a['verify_next'], 70)}"))
for x in anoms_dash[:5]:
    checklist.append((f"an_{x['metric']}_{x['test']}",
                      f"[Anomaly] {x['name']} {x['display']} is {x['z']:+.1f} SD {x['test']} ({x['reference']}); explain the driver.",
                      f"Anomaly: {x['name']} {x['z']:+.1f} SD {x['test']}"))
_b = res.get("benford")
if _b is not None and _b.extra.get("ratio") and _b.extra["ratio"] > 1:
    checklist.append(("benford", "[Benford] KS above cut-off: compare digit table (Data & sources tab) and check which statement lines drive it.",
                      "Benford: digit pattern off"))
for _, m in ets_d["metrics"].iterrows():
    if m["points"] is None or (isinstance(m["points"], float) and math.isnan(m["points"])):
        r_ = res.get("beneish_dsri" if m["metric"] == "dsri" else m["metric"])
        why = (r_.note if r_ is not None else "") or "not computable"
        if "DATA NEEDED" in why or m["metric"] in ("pledge_pct", "gov_events"):
            checklist.append((f"dn_{m['metric']}", f"[Data] {m['metric']}: {why}", f"Data gap: {m['metric']}"))


def delta_html(mid, hi):
    """Year-on-year change with an arrow coloured good/bad."""
    p_ = sc.prior(fy)
    if not p_ or p_ not in an["years"] or mid not in an["years"][p_]:
        return ""
    cur_, old_ = (res.get(mid) or an["latest"].get(mid)), an["years"][p_][mid]
    if cur_ is None or cur_.value is None or old_.value is None:
        return ""
    d_ = cur_.value - old_.value
    if abs(d_) < 1e-12:
        return f"<span class='small'>flat vs {p_}</span>"
    good = (d_ > 0) == hi
    unit = cur_.unit
    txt = (f"{d_ * 100:+.1f} pp" if unit == "%" else f"{d_:+.0f} days" if unit == "days"
           else f"{d_:+.2f}x" if unit == "x" else f"{d_:+.2f}")
    return (f"<span style='color:{K['green'] if good else K['red']};font-weight:600'>{'▲' if d_ > 0 else '▼'} {txt}</span>"
            f"<span class='small'> vs {p_}</span>")

# ===========================================================================
# OVERVIEW
# ===========================================================================
if page == "Overview":
    asc = sorted(an["years"], key=lambda s: int(s[2:]))
    cells = []
    if SECTOR["financial"]:
        have_ = {w_["id"]: w_ for _, w_ in SCORE.iterrows()}
        for mid_ in ("gnpa_ratio", "nim", "crar", "casa_ratio", "solvency_ratio_ins", "persistency_13m", "roe", "roa", "loan_growth", "cost_to_income", "credit_cost",
                     "premium_growth", "debt_to_equity"):
            if mid_ in have_:
                w_ = have_[mid_]
                sub_ = [f"{w_['show_prior']} a year ago" if w_["show_prior"] not in ("-", "–") else "", f"peers {w_['show_median']}" if w_["show_median"] not in ("-", "–") else ""]
                cells.append((w_["name"], w_["show"], " · ".join(x_ for x_ in sub_ if x_), []))
        cells = cells[:6]
    else:
        for mid_, l_, hi_ in (("rev_growth", "Revenue growth", True), ("cce", "CFO / EBITDA", True),
                              ("cfo_pat_3y", "CFO / PAT, 3 years", True), ("dso", "Debtor days", False), ("roic", "ROIC", True)):
            alt = {"cfo_pat_3y": ("cfo_pat", "CFO / PAT, this year"), "roic": ("roe", "ROE")}.get(mid_)
            if ratio[mid_]["status"] != RT.OK and alt and ratio[alt[0]]["status"] == RT.OK:      # show the closest ratio that can be computed
                cells.append((alt[1], ratio[alt[0]]["show"], f"{ratio[alt[0]]['show_prior']} a year ago" if ratio[alt[0]]["prior"] is not None else "", []))
            elif ratio[mid_]["status"] != RT.OK:
                cells.append((l_, "–", ratio[mid_]["status"], []))
            else:
                cells.append((l_, fmt(res.get(mid_)), delta_html(mid_, hi_), [an["years"][y][mid_].value for y in asc if mid_ in an["years"][y]]))
        if ratio["pe"]["status"] == RT.OK:
            cells.append(("P/E", ratio["pe"]["show"], " · ".join(([f"Cash-Verified {ratio['cv_pe']['show'] if ratio['cv_pe']['status'] == RT.OK else 'n.m.'}"] if ratio["cv_pe"]["status"] in (RT.OK, RT.NM) else [])
                                                           + ([f"at {mkt['valued_at']}"] if mkt.get("valued_at") else [])), []))
        elif ratio["pe"]["status"] == RT.NM:
            cells.append(("P/E", "n.m.", "loss-making", []))
        else:
            cells.append(("Debt / equity", ratio["de"]["show"], f"{ratio['de']['show_prior']} a year ago" if ratio["de"]["prior"] is not None else ratio["de"]["status"], []))
    kpi_strip(cells)
    # ---------------- At a glance: the brief's five questions ----------------
    g = st.columns(5, gap="small")
    fresh_bad = [w for w in D.stale_warnings(uni) if w.split()[1] == tk or w.split()[1] == "-"]
    g_items = []
    g_items.append(("1 · What am I looking at?",
                    f"<b>{tk.split('.')[0]}</b>, {fy}, " + (f"vs {len(TICKERS) - 1} {'EMS' if CASE_VIEW else 'industry'} peer{'s' if len(TICKERS) > 2 else ''}" if len(TICKERS) > 1 else "no peer loaded") + "<br>"
                    + (chip({"auto": "data fresh", "found": "annual report", "filed": "historical filings", "upload": "your upload"}.get(KIND, "data"),
                            K["green"] if KIND == "auto" else K["muted"]) if not fresh_bad else chip(f"{len(fresh_bad)} source(s) stale/failed", K["amber"]))
                    + ("" if sc.scope else f" <span class='small'>coverage {ets_d['coverage']:.0%}</span>")))
    perf = []
    for mid_, lab_, hi_ in (("rev_growth", "Revenue", True), ("cfo_pat_3y", "CFO/PAT", True), ("roic", "ROIC", True)):
        r_ = res.get(mid_)
        if r_ is None or r_.value is None:
            continue
        perf.append(f"{lab_} <b>{fmt(r_)}</b> {delta_html(mid_, hi_).split('<span class')[0] if delta_html(mid_, hi_) else ''}")
    if len(perf) < 3:
        perf += [f"{l_} <b>{ratio[m_]['show']}</b>" for m_, l_ in (("pat_margin", "PAT margin"), ("roe", "ROE"), ("cfo_pat", "CFO/PAT")) if ratio[m_]["status"] == RT.OK][:3 - len(perf)]
    if SECTOR["financial"]:
        perf = [f"{w_['name']} <b>{w_['show']}</b>" for _, w_ in SCORE[SCORE["id"].isin(["roe", "roa", "loan_growth", "debt_to_equity"])].iterrows()]
        perf = perf or [f"EPS growth <b>{fmt(an['latest'].get('eps_cagr'))}</b>"]
    g_items.append(("2 · How is it performing?", "<br>".join(perf)))
    best = max(((p_, d_) for p_, d_ in ets_d["pillars"].items() if d_["score"] is not None), key=lambda x: x[1]["score"], default=None)
    cv_rel = (an["latest"]["cv_pe"].value / an["peer"]["cv_pe_median"]) if (an["latest"]["cv_pe"].value and an["peer"].get("cv_pe_median")) else None
    opp = ("quality on sale: Cash-Verified P/E " + f"{cv_rel:.2f}x peers" if (cv_rel is not None and cv_rel <= C.CVPE_PREMIUM_LIMIT
                                                                             and (ets_d["ets"] or 0) >= C.ETS_ADD)
           else f"strongest: {best[1]['name']} {best[1]['score']:.0f}" if best else "none scored")
    if sc.scope:
        cmp_ = SCORE[SCORE["vs_peers"].isin(list(VS))]
        opp = (f"better than peers on {int((cmp_['vs_peers'] == 'better').sum())} of {len(cmp_)} sector metrics" if len(cmp_)
               else "no peer comparison available")
    risk = (chip(trig[0]["severity"], sev_color(trig[0]["severity"])) + f" {trig[0]['name']}"
            + (f" <span class='small'>+{len(trig) - 1} more</span>" if len(trig) > 1 else "")) if trig else NO_ALERT
    g_items.append(("3 · Risks & opportunities", f"{risk}<br><span class='small'>Opportunity:</span> {opp}"))
    todo_ = [c_[2] for c_ in checklist]
    if SECTOR["financial"]:
        todo_ = [f"{k_['KPI']}: read the filing" for k_ in SE.manual_checks(SECTOR, set())[1] if k_["KPI"] not in set(SCORE["name"])][:3] or todo_
    g_items.append(("4 · Investigate first", "<br>".join(f"• {c_}" for c_ in todo_[:2]) or chip("nothing flagged", K["green"])))
    g_items.append(("5 · What should I do?",
                    f"<span class='verdict-action' style='color:{action_color(dec['action'])};font-size:1.25rem'>{dec['action']}</span>"
                    f"<br><span class='small'>ETS {ets_d['ets']:.0f} · {short(dec['reason'], 60)}</span>" if ets_d["ets"] is not None
                    else f"<span class='verdict-action' style='font-size:1.25rem'>{dec['action']}</span><br><span class='small'>"
                    + (f"Sector screen: {len(s_hit)} of {len(s_tested)} red flags. Use as a research pointer, not a call."
                       if s_tested else "Read the sector ratios against peers. Check the filings listed under Forensic analysis.") + "</span>"))
    for col_, (h_, body_) in zip(g, g_items):
        with col_:
            st.markdown(f"<div class='card' style='min-height:172px'><div class='kpi-label'>{h_}</div>"
                        f"<div style='font-size:0.86rem;line-height:1.45;margin-top:4px'>{body_}</div></div>", unsafe_allow_html=True)
    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)

    left, right = st.columns([1.9, 1], gap="medium")
    with left:
        with st.container(key="card_pat"):
            ys_ = list(reversed(sc.years))
            fb = go.Figure()
            for fld_, lab_, col_c in (("net_income", "Profit after tax", K["c3"]),) + (
                    () if SECTOR["financial"] else (("cfo", "Cash from operations", K["claret"]),)):
                fb.add_trace(go.Bar(x=ys_, y=[None if math.isnan(sc.v(fld_, y)) else sc.v(fld_, y) for y in ys_], name=lab_,
                                    marker=dict(color=col_c, cornerradius=4), hovertemplate=lab_ + " %{x}: ₹%{y:,.0f} cr<extra></extra>"))
            st.markdown("##### " + ("Profit after tax, ₹ crore" if SECTOR["financial"] else "Is profit turning into cash? ₹ crore"))
            show_fig(base_layout(fb, h=255, barmode="group", bargap=0.45, showlegend=not SECTOR["financial"],
                                 legend=dict(orientation="h", y=-0.14, x=0), margin=dict(l=8, r=8, t=8, b=8)), key="pat_cfo")
        st.markdown(f"##### How it compares: {SECTOR['name']}")
        core = SCORE[SCORE["role"] == "core"] if (SCORE["role"] == "core").any() else SCORE
        if len(core):
            show_df(pd.DataFrame({"metric": core["name"], fy: core["show"], "prior year": core["show_prior"], "peer median": core["show_median"],
                                  "against peers": core["vs_peers"].map(VS).fillna("-")}).head(10))
            st.caption("Sector metric list from the methodology registry. A peer median needs two or more peers. Full list: Financial analysis.")
        else:
            st.caption("No sector metrics can be computed from the available data.")
    # ---------------- Verdict card ----------------
    def reasons(view):
        out = []
        for k in view["knockouts"][:3]:
            out.append(f"Knock-out {k['id']}: {short(k['why'], 80)}")
        m = view["ets"]["metrics"].dropna(subset=["points"])
        if len(out) < 3 and len(m):
            asc = not view["decision"]["action"].lower().startswith("add")
            for _, row in m.sort_values("points", ascending=asc).head(3 - len(out)).iterrows():
                r = view["res"].get("beneish_dsri" if row["metric"] == "dsri" else row["metric"])
                val = fmt(r) if r is not None else f"{row['value']:.2f}"
                out.append(f"{r.name if r is not None else row['metric']} {val} <span class='small'>"
                           f"({row['points']:.0f}/100 · {r.deck.split(' (')[0] if r is not None else ''})</span>")
        return out[:3]

    with right:
        e = ets_d["ets"]
        band = SC.band_of(e)
        st.markdown(
            f"<div class='card'><div class='kpi-label'>Recommended action</div>"
            f"<div class='verdict-action' style='color:{action_color(dec['action'])}'>{dec['action']}</div>"
            f"<div class='small'>{dec['reason']}</div>"
            f"<div style='margin-top:6px'>{'' if sc.scope else chip(band, action_color('add' if e and e >= 70 else 'hold' if e and e >= 50 else 'exit'))}"
            f"{'  ' + chip('PROVISIONAL: coverage < 70%', K['muted']) if ets_d['provisional'] and not sc.scope else ''}</div>"
            f"<div class='kpi-label' style='margin-top:10px'>{'Use instead' if sc.scope else 'Three reasons'}</div>"
            + ("<div style='font-size:0.86rem'>The sector scorecard, red-flag screen and peer comparison.</div>" if sc.scope else "")
            + "".join(f"<div style='font-size:0.86rem;margin:3px 0'>{i + 1}. {r}</div>" for i, r in enumerate(reasons(V)))
            + "</div>", unsafe_allow_html=True)
        if not sc.scope:
            fig = go.Figure(go.Indicator(
                mode="gauge+number", value=e if e is not None else 0,
                number={"font": {"size": 40, "color": K["ink"]}, "valueformat": ".0f"},
                gauge={"axis": {"range": [0, 100], "tickvals": [0, 50, 70, 100], "tickcolor": K["muted"]},
                       "bar": {"color": K["ink"], "thickness": 0.22},
                       "steps": [{"range": [0, 50], "color": K["t_red"]}, {"range": [50, 70], "color": K["t_amber"]},
                                 {"range": [70, 100], "color": K["t_green"]}],
                       "threshold": {"line": {"color": K["claret"], "width": 3}, "value": e if e is not None else 0}},
                title={"text": "Earnings Trust Score", "font": {"size": 14, "color": K["muted"]}}))
            show_fig(base_layout(fig, h=190, margin=dict(l=30, r=38, t=36, b=0)), key="gauge")
            html = "<div class='card'><div class='kpi-label'>Pillars (weight)</div>"
            for p, d in ets_d["pillars"].items():
                sc_ = d["score"]
                col = K["muted"] if sc_ is None else K["green"] if sc_ >= 70 else K["amber"] if sc_ >= 50 else K["red"]
                w = 0 if sc_ is None else max(2, sc_)
                lab = "insufficient data" if sc_ is None else f"{sc_:.0f}"
                html += (f"<div style='font-size:0.82rem;margin-top:6px'>{p} {d['name']} ({d['weight']})"
                         f"<span style='float:right;font-weight:600'>{lab}</span></div>"
                         f"<div style='background:{K['grid']};border-radius:4px;height:8px'>"
                         f"<div style='width:{w}%;background:{col};height:8px;border-radius:4px'></div></div>")
            st.markdown(html + "</div>", unsafe_allow_html=True)
        if QA:
            good_, poor_ = Q.findings(sc, an, QA)
            st.markdown("<div style='height:10px'></div><div class='card' style='height:auto'><div class='kpi-label'>Earnings quality, experimental</div>"
                        + (f"<div class='verdict-action'>{QA['score']:.0f} <span class='small'>of 100 · range {QA['low']:.0f} to {QA['high']:.0f}</span></div>" if QA["score"] is not None
                           else "<div class='verdict-action'>No score</div>")
                        + f"<div class='small'>Confidence: {QA['confidence']}. {QA['why']}</div>"
                        + "".join(f"<div style='font-size:0.86rem;margin:3px 0'>{pill('✓', 'green')} {x_}</div>" for x_ in good_)
                        + "".join(f"<div style='font-size:0.86rem;margin:3px 0'>{pill('▲', 'amber')} {x_}</div>" for x_ in poor_)
                        + "<div class='small' style='margin-top:6px'>The course tests that suit this sector. Not a buy or sell call.</div></div>", unsafe_allow_html=True)
        if REG:
            st.markdown("<div style='height:10px'></div><div class='card' style='height:auto'><div class='kpi-label'>Regulator's minimums (beyond course)</div>" + "".join(
                "<div style='font-size:0.86rem;margin:5px 0'>" + {True: pill("✓ Met", "green"), False: pill("▲ Not met", "red"), None: pill("Not loaded", "muted")}[x_["state"]]
                + f" {x_['name']}" + (f" {x_['value']:.2%}" if x_["value"] is not None else "") + f"<br><span class='small'>{x_['source']}</span></div>" for x_ in REG) + "</div>",
                unsafe_allow_html=True)
        if sc.scope:
            st.markdown("<div style='height:10px'></div><div class='card'><div class='kpi-label'>Sector red-flag screen</div>"
                        + (f"<div class='verdict-action'>{len(s_hit)} of {len(s_tested)} flagged</div>" if s_tested else
                           "<div class='verdict-action'>N/A</div><div class='small'>These tests are built for non-financial companies. "
                           "Asset-quality and capital checks need regulatory filings: see Forensic analysis.</div>")
                        + "".join(f"<div style='margin:5px 0'>{pill('▲ ' + f['name'], 'amber')}</div>" for f in s_hit)
                        + ("<div class='small' style='margin-top:6px'>A count of tests, not a score. Nothing is weighted.</div>" if s_tested else "")
                        + "</div>", unsafe_allow_html=True)

# ===========================================================================
# COMPANY EXPLORER
# ===========================================================================
if page == "Company explorer":
    page_explorer()

# ===========================================================================
# MARKET DATA
# ===========================================================================
if page == "Market data":
    m1, m2 = st.columns([2, 1], gap="medium")
    with m1, st.container(key="card_px"):
        if ph_ is not None and not ph_.empty:
            rng = st.segmented_control("Range", ["6M", "1Y", "3Y", "5Y"], default="1Y", key="px_rng", label_visibility="collapsed") or "1Y"
            ma = ph_["Close"].rolling(50).mean()
            back = {"6M": {"months": 6}, "1Y": {"years": 1}, "3Y": {"years": 3}, "5Y": {"years": 5}}[rng]
            pv = ph_.loc[ph_.index > ph_.index[-1] - pd.DateOffset(**back)]
            fp = go.Figure()
            fp.add_trace(go.Scatter(x=pv.index, y=pv["Close"], mode="lines", name="Close", line=dict(color=K["claret"], width=2),
                                    hovertemplate="₹%{y:,.2f}<extra>Close</extra>"))
            fp.add_trace(go.Scatter(x=pv.index, y=ma.loc[pv.index], mode="lines", name="50-day average",
                                    line=dict(color="#A3ACA6", width=1.5, dash="dash"), hovertemplate="₹%{y:,.2f}<extra>50-day average</extra>"))
            fp = base_layout(fp, h=360, hovermode="x unified", legend=dict(orientation="h", y=-0.12, x=0), margin=dict(l=8, r=8, t=8, b=8))
            fp.update_xaxes(showgrid=False)
            show_fig(fp, key="price_hist")
            st.caption(f"Daily closes to {ph_.index[-1]:%d %b %Y}, {mkt.get('price_history_source')}. Delayed, not real time.")
        else:
            delayed_chart(tk)
    with m2:
        st.markdown("##### Key statistics")
        stats = [{"statistic": "Market cap", "value": crore(mkt.get("mcap_live"))}]
        if mkt.get("high_52w"):
            stats.append({"statistic": "52-week range (closes)", "value": f"₹{mkt['low_52w']:,.0f} to ₹{mkt['high_52w']:,.0f}"})
        for k_ in ("pe", "cv_pe", "pb", "ev_ebitda", "pocf", "peg", "div_yield", "eps"):
            if k_ in ratio and ratio[k_]["status"] in (RT.OK, RT.NM):
                stats.append({"statistic": ratio[k_]["name"], "value": ratio[k_]["show"] if ratio[k_]["status"] == RT.OK else "not meaningful"})
        stats = [x_ for x_ in stats if x_["value"] not in ("-", "–")]
        if sc.market.get("price_live"):
            stats.insert(0, {"statistic": "Share price", "value": f"₹{sc.market['price_live']:,.2f}"})
        y_sh = next((y_ for y_ in sc.years if not math.isnan(sc.v("shares", y_))), None)
        if y_sh:
            stats.append({"statistic": f"Shares ({y_sh})", "value": f"{sc.v('shares', y_sh) / 1e7:,.2f} crore"})
        show_df(pd.DataFrame(stats))
        st.caption(f"Multiples use {an['fy']} statements and "
                   + ("the price you entered." if mkt.get("price_manual") else "the delayed price." if px_ else
                      f"the market value at {mkt['valued_at']} in the annual report." if mkt.get("valued_at") else
                      "a share price. None is loaded: add one under Data sources."))
        prom = (sc.nse or {}).get("promoter")
        if prom is not None and len(prom):
            st.markdown("##### Promoter holding, %")
            pr_ = prom.sort_values("date").tail(8)
            show_fig(base_layout(go.Figure(go.Bar(x=[f"{d_:%b %y}" for d_ in pr_["date"]], y=pr_["promoter_pct"],
                                 marker=dict(color=K["claret"], cornerradius=4))), h=200, margin=dict(l=8, r=8, t=8, b=8)), key="prom")
        elif not CASE_VIEW:
            st.caption("Shareholding is off. " + ("Turn on 'Load NSE filings' under Year and peers." if C.ALLOW_NSE
                                                  else "NSE sources are off in public mode."))

# ===========================================================================
# DATA SOURCES
# ===========================================================================
if page == "Data sources":
    page_sources()

# ===========================================================================
# FINANCIAL ANALYSIS
# ===========================================================================
if page == "Financial analysis":
    t_k, t_s, t_i, t_b, t_c = st.tabs(["Key ratios", "Sector scorecard", "Income statement", "Balance sheet", "Cash flow"])
    with t_k:
        n_ = RT.counts(RATIOS)
        st.caption(f"{n_['computed']} of {n_['total']} ratios computed for {fy}"
                   + (f"; {n_['price']} need a share price" if n_["price"] else "") + (f"; {n_['na']} do not apply to this sector" if n_["na"] else "")
                   + (f". Valuation uses the market value at {mkt['valued_at']}." if mkt.get("valued_at") else "."))
        ok_ = RATIOS[RATIOS["status"] == RT.OK]
        kc_ = st.columns(2, gap="medium")
        for i_, (grp_, _) in enumerate([g_ for g_ in RT.ORDER if (ok_["group"] == g_[0]).any()]):
            with kc_[i_ % 2]:
                st.markdown(f"**{grp_}**")
                sub_ = ok_[ok_["group"] == grp_]
                show_df(pd.DataFrame({"ratio": sub_["name"], fy: sub_["show"], "year before": sub_["show_prior"], "formula": sub_["formula"]}))
        gap_ = RATIOS[RATIOS["status"] != RT.OK]
        if len(gap_):
            with st.expander(f"{len(gap_)} ratios without a number, and why"):
                show_df(pd.DataFrame({"ratio": gap_["name"], "reason": gap_["status"], "detail": gap_["why"]}))
    with t_s:
        st.caption(f"{SECTOR['name']}. Classified by {SECTOR['how']} (confidence: {SECTOR['confidence']}). {len(SCORE)} metrics computed for {fy}. "
                   "Course formulas are used where the course defines the ratio; the rest follow the registry and are beyond course.")
        for role_ in ("core", "supplementary", "conditional"):
            sub_ = SCORE[SCORE["role"] == role_]
            if len(sub_):
                st.markdown(f"**{role_.capitalize()} metrics**")
                show_df(pd.DataFrame({"metric": sub_["name"], "group": sub_["category"].str.replace("_", " "), fy: sub_["show"],
                                      "prior year": sub_["show_prior"], "peer median": sub_["show_median"],
                                      "against peers": sub_["vs_peers"].map(VS).fillna("-"), "formula": sub_["formula"],
                                      "inputs and source": sub_["inputs"]}))
        kpi_need = [k_ for k_ in SE.manual_checks(SECTOR, set())[1] if k_["KPI"] not in set(SCORE["name"])]
        if kpi_need:
            with st.expander(f"{len(kpi_need)} sector KPIs that free data does not carry (DATA NEEDED)"):
                show_df(pd.DataFrame(kpi_need))
    for tab_, flds, chart in (
            (t_i, ["revenue", "other_income", "cogs", "gross_profit", "sga", "ebitda", "da", "ebit", "interest", "unusual_items", "pbt", "tax",
                   "net_income"], ["revenue", "ebitda", "net_income"]),
            (t_b, ["total_assets", "current_assets", "cash_sti", "receivables", "inventory", "net_ppe", "current_liab", "payables", "total_debt",
                   "total_liab", "equity"], ["total_assets", "total_debt", "equity"]),
            (t_c, ["cfo", "cfi", "cff", "capex", "dividends"], ["cfo", "cfi", "cff"])):
        with tab_:
            ys_ = list(reversed(sc.years))
            fc = go.Figure()
            for k_, c_ in zip(chart, [K["claret"], K["c2"], K["c3"]]):
                v_ = [None if math.isnan(sc.v(k_, y)) else sc.v(k_, y) for y in ys_]
                if any(x is not None for x in v_):
                    fc.add_trace(go.Bar(x=ys_, y=v_, name=S.LABEL[k_], marker=dict(color=c_, cornerradius=4),
                                        hovertemplate="%{x}: ₹%{y:,.0f} cr<extra></extra>"))
            if fc.data:
                show_fig(base_layout(fc, h=280, barmode="group", bargap=0.4, legend=dict(orientation="h", y=-0.14, x=0),
                                 margin=dict(l=8, r=8, t=8, b=8)), key=f"st_{chart[0]}")
            have = [f for f in flds if any(not math.isnan(sc.v(f, y)) for y in sc.years)]
            show_df(pd.DataFrame([{"₹ crore": S.LABEL[f], **{y: ("-" if math.isnan(sc.v(f, y)) else f"{sc.v(f, y):,.0f}")
                                                             for y in sc.years}} for f in have]))
            st.caption(("Source: Yahoo Finance annual statements" if not sc.pulls_meta.get("filing") else f"Source: {sc.pulls_meta['filing']['source']}") + ". Every cell's source is in the Export centre. " + sc.currency_note)

# ===========================================================================
# FORENSIC ANALYSIS
# ===========================================================================
if page == "Forensic analysis":
    st.markdown("### Where are the risks?")
    c1, c2 = st.columns([1.25, 1], gap="medium")

    # ---------------- Red-flag panel ----------------
    ALERT_METRICS = {"A1": ["cfo_pat_3y", "cce"], "A2": ["dso", "rev_growth"], "A3": ["m_score", "sloan", "c_score"],
                     "A4": ["net_debt", "dscr"], "A5": ["pledge_pct", "pledge_change"], "A6": ["dio"],
                     "A7": ["roiic", "cost_of_debt"], "A8": ["sgr_gap", "sgr"], "A9": [], "A10": ["pe", "pocf"],
                     "A11": ["altman_z", "ohlson_p"], "A12": ["gov_events"]}
    with c1:
        st.markdown("##### Red flags")
        if not trig:
            st.markdown(NO_ALERT, unsafe_allow_html=True)
        for a in trig:
            with st.expander(f"{a['severity'].upper()}  ·  {a['id']}  {a['name']}"):
                st.markdown(chip(a["severity"], sev_color(a["severity"])) + f"  <span class='small'>{a['deck']}</span>",
                            unsafe_allow_html=True)
                ev = pd.DataFrame([{"evidence": k, "value": (f"{v:,.4g}" if isinstance(v, (int, float)) and v is not None
                                                             and not (isinstance(v, float) and math.isnan(v)) else v)}
                                   for k, v in a["evidence"].items()])
                show_df(ev)
                for mid in ALERT_METRICS.get(a["id"], []):
                    r = res.get(mid) or an["latest"].get(mid)
                    if r is None:
                        continue
                    st.markdown(f"**{r.name}** = {fmt(r)} · formula `{r.formula}` · {r.deck}")
                    trend = {y: fmt(an["years"][y].get(mid)) for y in sorted(an["years"], key=lambda s: int(s[2:]))
                             if an["years"][y].get(mid) is not None}
                    if trend:
                        st.caption("Years: " + " · ".join(f"{y} {v}" for y, v in trend.items()))
                    if r.inputs:
                        show_df(pd.DataFrame([{"input": k, "value": d.get("value"), "source": d.get("source")}
                                              for k, d in r.inputs.items()]))
                st.markdown(f"**Verify next:** {a['verify_next']}")
        other = [a for a in alerts_v if a["triggered"] is None]
        if other:
            st.caption("Not testable (insufficient data, or not applicable to this sector): " + ", ".join(f"{a['id']} {a['name']}" for a in other))

    # ---------------- Forensic strip ----------------
    def zone(mid, r):
        if r is None or r.value is None:
            return None, "n/a", ""
        v = r.value
        if mid == "m_score":
            return (K["red"], "above cut-off: flagged", "cut-off -2.22 (S7-8)") if v > -2.22 else (K["green"], "below cut-off", "cut-off -2.22 (S7-8)")
        if mid == "c_score":
            q = r.extra.get("equivalent", v)
            return ((K["red"], "many flags", "") if q >= 4 else (K["amber"], "some flags", "") if q >= 2 else (K["green"], "few flags", ""))[:2] + ("0-6 scale; bands ours (S7-8)",)
        if mid == "f_score":
            return ((K["green"], "strong") if v >= 7 else (K["amber"], "stable") if v >= 4 else (K["red"], "weak")) + ("0-3 / 4-6 / 7-9 (S7-8)",)
        if mid == "altman_z":
            return ((K["green"], "safe") if v > 2.99 else (K["amber"], "grey") if v >= 1.81 else (K["red"], "distress")) + ("1.81 / 2.99 (S7-8)",)
        if mid == "ohlson_p":
            return ((K["red"], "default risk > 0.5") if v > 0.5 else (K["amber"], "elevated") if v >= 0.25 else (K["green"], "low")) + ("0.5 course; 0.25 ours (S9-10)",)
        if mid == "benford":
            ratio = r.extra.get("ratio") or 0
            return ((K["amber"], "look closer") if ratio > 1 else (K["green"], "conforms")) + ("KS vs 1.36/sqrt n (S9-10)",)
        if mid == "dscr":
            lo, hi = C.DSCR_BANDS
            return ((K["red"], "below 1.0") if v < lo else (K["amber"], "thin") if v < hi else (K["green"], "covered")) + ("1.0 course; 1.25 ours (S5-6)",)
        return None, "", ""

    with c2:
        st.markdown("##### Forensic scores")
        fs = [("m_score", "Beneish M"), ("c_score", "Montier C"), ("f_score", "Piotroski F"),
              ("altman_z", "Altman Z"), ("ohlson_p", "Ohlson P"), ("benford", "Benford KS"), ("dscr", "DSCR (proxy)")]
        for row_i in range(0, len(fs), 2):
            cc = st.columns(2)
            for j, (mid, label) in enumerate(fs[row_i:row_i + 2]):
                r = res.get(mid)
                col, zlabel, cut = zone(mid, r)
                val = fmt(r) if mid != "ohlson_p" else (f"{r.value:.2f}" if r is not None and r.value is not None else fmt(r))
                extra = ""
                if mid in ("c_score", "f_score") and r is not None and r.extra.get("testable") is not None:
                    extra = f" ({r.extra['testable']} testable)"
                with cc[j]:
                    st.markdown(f"<div class='card'><div class='kpi-label'>{label}</div>"
                                f"<div class='kpi-value' style='font-size:1.25rem'>{val}{extra}</div>"
                                + (chip(zlabel, col) if col else f"<span class='small'>{r.note if r is not None else ''}</span>")
                                + f"<div class='kpi-sub'>{cut}</div></div>", unsafe_allow_html=True)
            st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)

    # ---------------- Sector layer (registry) ----------------
    x1, x2 = st.columns([1.25, 1], gap="medium")
    with x1:
        st.markdown(f"##### Sector red-flag screen: {len(s_hit)} of {len(s_tested)} flagged" if s_tested else "##### Sector red-flag screen")
        if not SFLAGS:
            st.caption("N/A: these tests are built for non-financial companies.")
        for f in sorted(SFLAGS, key=lambda f: {True: 0, None: 1, False: 2}[f["state"]]):
            col_f, word = {True: (K["red"], "▲ Flagged"), False: (K["green"], "✓ Clear"), None: (K["muted"], "Not testable")}[f["state"]]
            st.markdown(f"<div class='flag' style='--c:{col_f}'><b>{f['name']}</b> "
                        f"<span style='color:{col_f};font-size:12px;font-weight:600;float:right'>{word}</span>"
                        f"<div>{f['evidence']}</div></div>", unsafe_allow_html=True)
    with x2:
        st.markdown("##### Distress models by sector")
        for m_ in SMODELS:
            extra_ = "" if m_["applicability"] == "applicable" else (
                f"<div class='small' style='margin-top:4px'>{m_['applicability'].replace('_', ' ').capitalize()}. {m_['note']}</div>")
            st.markdown(f"<div class='card' style='margin-bottom:8px;height:auto'><div class='kpi-label'>{m_['name']} ({m_['deck']})</div>"
                        f"<div class='kpi-value' style='font-size:1.4rem'>{m_['text']}</div>{pill(m_['zone'], m_['tone'])}{extra_}</div>",
                        unsafe_allow_html=True)
    rf_m, kpi_m = SE.manual_checks(SECTOR, {f["id"] for f in SFLAGS})
    kpi_m = [k_ for k_ in kpi_m if k_["KPI"] not in set(SCORE["name"])]
    if rf_m or kpi_m:
        with st.expander(f"Checks to do by hand for {SECTOR['name']} ({len(rf_m)} red flags, {len(kpi_m)} KPIs need filings)"):
            for t_ in (rf_m, kpi_m):
                if t_:
                    show_df(pd.DataFrame(t_))

    # ---------------- Investigate next ----------------
    st.markdown("### What needs investigation?")
    items = [(c_[0], c_[1]) for c_ in checklist]
    if not items:
        st.markdown(chip("Nothing flagged for follow-up", K["green"]), unsafe_allow_html=True)
    for key, text in items:
        st.checkbox(text, key=f"chk_{tk}_{fy}_{key}")

# ===========================================================================
# PEERS
# ===========================================================================
if page == "Peer comparison" and len([t_ for t_ in TICKERS if "latest" in analyses[t_]]) < 2:
    note(f"<b>No peer with accounts yet.</b> {escape(peer_how).capitalize()}. Pick peers under Year and peers, or open Data sources to add a company.")
elif page == "Peer comparison":
    # ---------------- Peer comparison ----------------
    st.markdown("##### Peers on the decision metrics")
    p1, p2 = st.columns([1.2, 1], gap="medium")
    prow = []
    for t in TICKERS:
        o = analyses[t]
        if "latest" not in o:
            continue
        prow.append({"ticker": t.split(".")[0], "focal": t == tk, "ETS": o["ets"]["ets"],
                     "CV-P/E": o["latest"]["cv_pe"].value, "CFO/PAT 3y": o["latest"]["cfo_pat_3y"].value,
                     "Sloan": o["latest"]["sloan"].value, "action": o["decision"]["action"]})
    pdf = pd.DataFrame(prow)
    with p1:
        if sc.scope:
            v_ = [(t.split(".")[0], t == tk, analyses[t]["latest"]["pe"].value) for t in TICKERS if "latest" in analyses[t]]
            v_ = [x_ for x_ in v_ if x_[2] is not None]
            p3_t, p3_s = ("P/E on the delayed price" if C.ALLOW_YAHOO else "P/E"), "x"
            if len(v_) < 2 and not SECTOR["financial"]:      # without prices compare margins instead of an empty chart
                v_ = [(t.split(".")[0], t == tk, 100 * RT.table(std[t], analyses[t], analyses[t]["fy"]).set_index("id")["value"].get("pat_margin")) for t in TICKERS if "latest" in analyses[t]]
                p3_t, p3_s = "PAT margin", "%"
            f3 = go.Figure(go.Bar(x=[x_[0] for x_ in v_], y=[x_[2] for x_ in v_], text=[f"{x_[2]:.1f}{p3_s}" for x_ in v_],
                                  textposition="outside", cliponaxis=False, hovertemplate="%{x}: %{y:.1f}" + p3_s + "<extra></extra>",
                                  marker=dict(color=[K["claret"] if x_[1] else K["peer"] for x_ in v_], cornerradius=4)))
            show_fig(base_layout(f3, h=300, title=dict(text=p3_t, font=dict(size=13)), showlegend=False), key="quad")
        else:
            q = pdf.dropna(subset=["ETS"])
            f3 = go.Figure()
            for focal, color, size in ((False, K["peer"], 13), (True, K["claret"], 17)):
                sub = q[q["focal"] == focal]
                sub_x = sub["CV-P/E"].where(sub["CV-P/E"].notna(), None)
                f3.add_trace(go.Scatter(x=sub_x, y=sub["ETS"], mode="markers+text", text=sub["ticker"],
                                        textposition=["top center", "bottom center", "middle right", "middle left"][:1] * len(sub) if focal
                                        else [["top center", "bottom center", "top right", "bottom right"][i % 4] for i in range(len(sub))], marker=dict(size=size, color=color, line=dict(color="#fff", width=2)),
                                        hovertemplate="%{text}: ETS %{y:.0f}, CV-P/E %{x:.1f}x<extra></extra>", showlegend=False))
            med = an["peer"]["cv_pe_median"]
            f3.add_hline(y=C.ETS_ADD, line=dict(color=K["green"], dash="dot", width=1), annotation_text="ETS 70: Add zone",
                         annotation_position="top left", annotation_font=dict(size=11, color=K["muted"]))
            f3.add_hline(y=C.ETS_HOLD, line=dict(color=K["red"], dash="dot", width=1), annotation_text="ETS 50: Exit below",
                         annotation_position="bottom left", annotation_font=dict(size=11, color=K["muted"]))
            if med:
                f3.add_shape(type="line", x0=med * C.CVPE_PREMIUM_LIMIT, x1=med * C.CVPE_PREMIUM_LIMIT, y0=0, y1=100,
                             line=dict(color=K["muted"], dash="dot", width=1))
                f3.add_annotation(x=med * C.CVPE_PREMIUM_LIMIT, y=4, text="1.2x peer median", showarrow=False,
                                  xanchor="left", font=dict(size=11, color=K["muted"]))
            f3 = base_layout(f3, h=300, title=dict(text="Trust vs price: top-left = quality on sale", font=dict(size=13)))
            f3.update_xaxes(title="Cash-Verified P/E (x, live)" if C.ALLOW_YAHOO else "Cash-Verified P/E (x)")
            f3.update_yaxes(title="Earnings Trust Score", range=[0, 100])
            show_fig(f3, key="quad")
            if pdf["CV-P/E"].isna().any():
                st.caption("Firms without a Cash-Verified P/E (3-year CFO <= 0 or PAT <= 0) cannot be placed on the x-axis: "
                           + ", ".join(pdf[pdf['CV-P/E'].isna()]['ticker']))
    fin_v = {t_: SE.values(std[t_], analyses[t_], SECTOR) for t_ in TICKERS if "latest" in analyses[t_]} if SECTOR["financial"] else {}
    fv = lambda t_, k_: (fin_v.get(t_, {}).get(k_) or {}).get("value")  # noqa: E731
    with p2:
        if SECTOR["financial"]:
            r_b = [(t_.split(".")[0], t_ == tk, 100 * fv(t_, "roe")) for t_ in fin_v if fv(t_, "roe") is not None]
            f4 = go.Figure(go.Bar(x=[x_[0] for x_ in r_b], y=[x_[2] for x_ in r_b], text=[f"{x_[2]:.1f}%" for x_ in r_b], textposition="outside",
                                  cliponaxis=False, hovertemplate="%{x}: %{y:.1f}%<extra></extra>",
                                  marker=dict(color=[K["claret"] if x_[1] else K["peer"] for x_ in r_b], cornerradius=4)))
            show_fig(base_layout(f4, h=300, title=dict(text="Return on equity", font=dict(size=13)), showlegend=False), key="cfopat")
        else:
            b = pdf.dropna(subset=["CFO/PAT 3y"])
            f4 = go.Figure(go.Bar(x=b["ticker"], y=b["CFO/PAT 3y"],
                                  marker=dict(color=[K["claret"] if f else K["peer"] for f in b["focal"]], cornerradius=4),
                                  text=[f"{v:.2f}x" for v in b["CFO/PAT 3y"]], textposition="outside",
                                  hovertemplate="%{x}: %{y:.2f}x<extra></extra>"))
            f4.add_hline(y=1.0, line=dict(color=K["ink"], dash="dash", width=1))
            f4 = base_layout(f4, h=300, title=dict(text="CFO / PAT over 3 years", font=dict(size=13)), showlegend=False)
            top = max([1.0] + [v for v in b["CFO/PAT 3y"] if v is not None]) * 1.25
            f4.update_yaxes(range=[min(0, min(b["CFO/PAT 3y"]) * 1.25) if len(b) else 0, top])
            show_fig(f4, key="cfopat")
            st.caption("Dashed line at 1.0x: below it, profit is not turning into cash (P/OCF > P/E, S11-12).")
    tbl = pdf.copy()
    for c_ in ("ETS",):
        tbl[c_] = tbl[c_].map(lambda v: None if v is None or (isinstance(v, float) and math.isnan(v)) else round(v))
    tbl["CV-P/E"] = tbl["CV-P/E"].map(lambda v: "n.m." if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v:.1f}x")
    tbl["CFO/PAT 3y"] = tbl["CFO/PAT 3y"].map(lambda v: "-" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v:.2f}x")
    tbl["Sloan"] = tbl["Sloan"].map(lambda v: "-" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v * 100:.1f}%")
    if sc.scope:       # no score outside the case study: show multiples instead
        g_ = lambda t_, k_: fmt(analyses[t_]["latest"].get(k_))  # noqa: E731
        tbl = pd.DataFrame([{"company": nm(t_), "FY": analyses[t_]["fy"], "Mkt cap Rs cr": crore(std[t_].market.get("mcap_live")),
                             "P/E": g_(t_, "pe"), "P/B": g_(t_, "pb"), "EV/EBITDA": g_(t_, "ev_ebitda"), "Revenue growth": g_(t_, "rev_growth"),
                             "ROIC": g_(t_, "roic"), "CFO/PAT 3y": g_(t_, "cfo_pat_3y"), "Sloan": g_(t_, "sloan")}
                            for t_ in TICKERS if "latest" in analyses[t_]])
        if not SECTOR["financial"]:
            rt_ = {t_: {x_["id"]: x_ for _, x_ in RT.table(std[t_], analyses[t_], analyses[t_]["fy"]).iterrows()} for t_ in TICKERS if "latest" in analyses[t_]}
            for m_, l_ in (("ebitda_margin", "EBITDA margin"), ("pat_margin", "PAT margin"), ("roe", "ROE"), ("cfo_pat", "CFO/PAT"), ("de", "Debt/equity"), ("icov", "Interest cover")):
                tbl[l_] = [rt_[t_][m_]["show"] for t_ in rt_]
            qs_ = {t_: Q.assess(std[t_], analyses[t_]) for t_ in rt_}
            tbl["Quality (exp.)"] = [f"{qs_[t_]['score']:.0f}" if qs_[t_] and qs_[t_]["score"] is not None else "–" for t_ in rt_]
            for m_, l_ in (("m_score", "Beneish M"), ("f_score", "Piotroski F")):
                tbl[l_] = [fmt(analyses[t_]["latest"].get(m_)) for t_ in rt_]
            tbl = tbl[[c_ for c_ in tbl.columns if c_ in ("company", "FY") or not tbl[c_].isin(["–", "-", "N/A"]).all()]]
        if SECTOR["financial"]:
            tbl = tbl.drop(columns=["EV/EBITDA", "Revenue growth", "ROIC", "CFO/PAT 3y", "Sloan"])
            for k_, l_ in (("roe", "Return on equity"), ("roa", "Return on assets"), ("loan_growth", "Loan growth"), ("debt_to_equity", "Debt / equity")):
                col_v = [SE.show(k_, fv(t_, k_)) for t_ in fin_v]
                if any(x_ != "-" for x_ in col_v):
                    tbl[l_] = col_v
        show_df(tbl)
        st.caption(f"Peers: {peer_how}. N/A = not applicable to the sector; missing = not in the data.")
    else:
        show_df(tbl.drop(columns=["focal"]))

# ===========================================================================
# SCENARIO
# ===========================================================================
if page == "Scenario analysis":
    st.markdown("### Scenario analysis")
    st.caption("Python re-states the latest year and recomputes every metric, the ETS, the action and DSCR. No LLM involved.")
    if sc.scope.get("family") in ("financial", "unknown"):
        st.caption("N/A: debtor days, EBITDA margin and DSCR are not meaningful for this company's sector.")
    else:
        L = an["latest"]
        dso0 = L["dso"].value
        kd0 = L["cost_of_debt"].value
        rev0, e0 = sc.v("revenue", an["fy"]), sc.v("ebitda", an["fy"])
        m0 = e0 / rev0 if rev0 and not (math.isnan(rev0) or math.isnan(e0)) else None
        w1, w2, w3 = st.columns(3)
        with w1:
            dso_new = st.slider("Debtor days", 0, int(max(200, (dso0 or 60) * 2)), int(round(dso0)) if dso0 else 60,
                                disabled=dso0 is None, help=f"Now {dso0:.0f} days" if dso0 else "DSO not available")
        with w2:
            rate_new = st.slider("Interest rate on average debt (%)", 0.0, max(20.0, math.ceil((kd0 or 0) * 150) * 1.0), round((kd0 or 0.09) * 100, 1), 0.1,
                                 disabled=kd0 is None, help=f"Now {kd0 * 100:.1f}%" if kd0 else "cost of debt not available")
        with w3:
            mg_new = st.slider("EBITDA margin (%)", min(0.0, math.floor((m0 or 0) * 150) * 1.0), max(40.0, min(100.0, math.ceil((m0 or 0) * 150) * 1.0), math.ceil((m0 or 0) * 100) * 1.0), round((m0 or 0.1) * 100, 1), 0.1,
                               disabled=m0 is None, help=f"Now {m0 * 100:.1f}%" if m0 else "EBITDA margin not available")
        wi = AI.run_whatif(sc, an, defl,
                           dso_days=dso_new if dso0 is not None and abs(dso_new - dso0) > 0.5 else None,
                           interest_rate=rate_new / 100 if kd0 is not None and abs(rate_new / 100 - kd0) > 0.0005 else None,
                           ebitda_margin=mg_new / 100 if m0 is not None and abs(mg_new / 100 - m0) > 0.0005 else None)
        k1, k2, k3 = st.columns(3)
        d_e = None if wi["ets_scen"] is None or wi["ets_base"] is None else wi["ets_scen"] - wi["ets_base"]
        k1.metric("Earnings Trust Score", f_(wi["ets_scen"]), None if d_e is None or abs(d_e) < 0.05 else f"{d_e:+.1f} vs base")
        k2.metric("Action", wi["action_scen"], None if wi["action_scen"] == wi["action_base"] else f"was {wi['action_base']}",
                  delta_color="off")
        d_d = None if wi["dscr_scen"] is None or wi["dscr_base"] is None else wi["dscr_scen"] - wi["dscr_base"]
        k3.metric("DSCR (proxy)", f_(wi["dscr_scen"], 2) if wi["dscr_scen"] is not None else "DATA NEEDED",
                  None if d_d is None or abs(d_d) < 0.005 else f"{d_d:+.2f} vs base")
        st.caption(wi["reason_scen"] + ("" if wi["reason_scen"].startswith("knock-out") or not wi["knockouts"]
                                        else " · knock-outs: " + ", ".join(k["id"] for k in wi["knockouts"])))
        show_df(wi["table"])
        if wi["notes"]:
            st.caption("Assumptions: " + " · ".join(wi["notes"]))

# ===========================================================================
# AI ANALYST
# ===========================================================================
if page == "AI analyst":
    if C.AI_PROVIDER == "anthropic":
        api_key, model, key_name = secret("ANTHROPIC_API_KEY"), secret("ANTHROPIC_MODEL") or C.AI_MODEL, "ANTHROPIC_API_KEY"
    else:
        api_key, model, key_name = secret("GEMINI_API_KEY"), secret("GEMINI_MODEL"), "GEMINI_API_KEY"
    if V["historical"]:
        note(f"The AI Analyst works on the latest year ({an['fy']}). Switch the year in the sidebar to use it.")
    anoms = AI.detect_anomalies(tk, analyses)
    pack = AI.build_pack(sc, an, analyses, anoms, uni, std)

    t_q, t_m, t_a, t_f, t_l = st.tabs(["Ask", "Analyst memo", "Anomalies and cases", "Filing reader", "Prompt log"])
    with t_q:
        st.caption("Answers come only from the JSON pack for this company. Every number is checked against it.")
        asked = None
        for col_, q_ in zip(st.columns(3), ("What are the main risks in these accounts?", "How does it compare with its peers?",
                                            "What should I verify next?")):
            if col_.button(q_, disabled=not api_key, width="stretch", key=f"sug_{q_}"):
                asked = q_
        DATA_V = (SEL, st.session_state.get("own_data_n", 0))       # answers belong to one company, peer set and version of the data
        hist_c = st.session_state.setdefault(f"chat_{DATA_V}", [])
        with st.form("ask_form", clear_on_submit=True, border=False):
            fq, fb_ = st.columns([6, 1], vertical_alignment="bottom")
            q = fq.text_input("Question", placeholder=f"Ask about {sc.name}", label_visibility="collapsed", key="ask_q")
            if fb_.form_submit_button("Ask", type="primary", disabled=not api_key, width="stretch") and q:
                asked = q
        if asked and (why_ := ai_budget()):
            st.warning(why_)
        elif asked:
            with st.spinner("Answering from the JSON..."):
                hist_c.append({**AI.answer_question(asked, pack, api_key, model), "question": asked})
        for qa in reversed(hist_c):
            with st.chat_message("user", avatar=":material/person:"):
                st.markdown(qa["question"])
            with st.chat_message("assistant", avatar=":material/neurology:"):
                if qa.get("error"):
                    st.error(f"API error: {qa['error']}")
                    continue
                st.markdown(qa["response"])
                v = qa.get("verification", {})
                st.markdown(pill("✓ Numbers verified", "green") if v.get("verified") else pill("Check: " + ", ".join(v.get("unmatched", [])), "red"),
                            unsafe_allow_html=True)
                if qa.get("cache_hit"):
                    st.caption(f"From cache (first answered {qa.get('cached_at')}); no API call, no quota used.")
        if not hist_c:
            st.caption("No questions yet." if api_key else f"The AI needs a key. Owner: add {key_name} to the app's secrets.")
    with t_m:
        st.markdown("### Analyst memo")
        if not api_key:
            st.warning(f"No API key found. Add {key_name} to .streamlit/secrets.toml (see README) and restart the app. "
                       "Everything else on this page works without it.")
        model_txt = model or "first free Gemini Flash model the key can use (auto, free tier only)"
        st.caption(f"Model: {model_txt}. The model receives ONLY the JSON shown under the memo. "
                   "Every number it writes is checked against that JSON; one automatic rewrite if any number is not found."
                   + (" Free tier: Google may use prompts to improve its products, so the JSON holds only public market data. "
                      "If the free daily quota is used up, the call fails with a message; nothing is charged."
                      if C.AI_PROVIDER == "gemini" else ""))
        if st.button("Write memo", disabled=not api_key, type="primary"):
            with st.spinner("Writing memo from the computed metrics..."):
                if why_ := ai_budget():
                    st.warning(why_)
                else:
                    st.session_state[f"memo_{SEL}"] = AI.write_memo(pack, api_key, model)
        rec = st.session_state.get(f"memo_{SEL}")
        if rec:
            if rec.get("error"):
                st.error(f"API error: {rec['error']}")
            else:
                v = rec.get("verification", {})
                if v.get("verified"):
                    st.markdown(chip(f"Verified: all {v['numbers_checked']} numbers found in the JSON", K["green"]), unsafe_allow_html=True)
                else:
                    st.markdown(chip("NOT verified: numbers not in the JSON: " + ", ".join(v.get("unmatched", [])), K["red"]),
                                unsafe_allow_html=True)
                st.markdown(rec["response"])
                st.caption((f"From cache: same data and prompt answered at {rec.get('cached_at')}; no API call, no quota used. · "
                            if rec.get("cache_hit") else "")
                           + f"{rec['time']} · {rec.get('served_by') or rec['model']} · tokens {rec.get('usage')} · {rec['latency_s']} s · logged to {C.AI_LOG.name}")
            with st.expander("JSON sent to the model"):
                st.json(pack)
    with t_a:
        st.markdown("### Anomaly detection (Python, not the LLM)")
        st.caption(f"Flags a metric more than {C.ANOMALY_Z:.0f} SD from the peer median or from the firm's own prior years. "
                   f"Samples are small ({len(TICKERS) - 1} peers, up to 3 prior years), so treat flags as pointers. These flags are fed to the memo.")
        if anoms:
            adf = pd.DataFrame(anoms)
            adf["leave_one_out"] = adf.get("leave_one_out", pd.Series(dtype=object)).fillna("-")
            show_df(adf[["name", "test", "display", "reference", "z", "n", "leave_one_out", "deck", "note"]])
            st.caption("leave_one_out: how many times the peer flag survives when each peer is dropped in turn "
                       "(4/4 = not driven by one peer).")
        else:
            st.markdown(chip("No metric beyond 2 SD", K["green"]), unsafe_allow_html=True)
        with st.expander("Isolation Forest across all firm-years (beyond course)"):
            iso = AI.isolation_forest(tk, analyses)
            if iso.get("status") != "ok":
                st.caption(f"Not run: {iso.get('note')}")
            else:
                st.markdown(f"**{tk.split('.')[0]} {an['fy']} ranks {iso['rank']} of {iso['of']}** firm-years by unusualness "
                            f"(1 = most unusual). Furthest from the panel median: "
                            + ", ".join(f"{d['metric']} ({d['robust_z']:+.2f} IQR)" for d in iso["drivers"]) + ".")
                st.caption(f"{iso['method']}. Metrics used: {', '.join(iso['metrics_used'])}. Dropped (too sparse): "
                           f"{', '.join(iso['metrics_dropped']) or 'none'}. {iso['cells_imputed_with_median']} cells filled "
                           f"with the column median; {iso['firm_years_dropped_sparse']} sparse early firm-years left out. "
                           "Small panel: a pointer, not a test.")
                show_df(pd.DataFrame(iso["ranking"]))

        st.markdown("### Which course case does this look like? (Python, not the LLM)")
        if sc.scope:
            st.caption("N/A: case signatures are used only for the validated EMS case study until the sector methodology is integrated.")
        else:
            cm = CS.match(an, sc)
            st.caption("Overlap of today's red flags with the signatures of the cases taught in the course. "
                       "Items the public data cannot test are listed with DATA NEEDED. A pointer for the analyst, not a finding of fraud.")
            st.markdown(f"**{cm['summary']}**")
            cc = st.columns(len(cm["cases"]))
            for col_, c in zip(cc, cm["cases"]):
                col_.metric(c["case"], c["overlap"], help=f"{c['question']} ({c['deck']})")
            with st.expander("Flag-by-flag detail and fraud triangle"):
                show_df(pd.DataFrame([{"case": c["case"], "flag": i["flag"], "status": i["status"], "evidence": i["evidence"],
                                       "deck": i["deck"]} for c in cm["cases"] for i in c["items"]]))
                show_df(pd.DataFrame([{"element": el, "signal": s_["signal"], "status": s_["status"], "deck": d["deck"]}
                                      for el, d in cm["fraud_triangle"].items() for s_ in d["signals"]]))
    with t_f:
        st.markdown("### Filing reader: auditor's report (AI-6, optional)")
        st.caption("Reads the auditor's report in an NSE results filing (PDF, live). The model only quotes the text; Python "
                   "checks that every quote is in the PDF and runs its own keyword scan. A pointer for diligence (S9-10 audit "
                   "opinions); it does not change the score or the action. One free-tier call per filing, then cached.")
        fl = AI.results_filings(sc)
        if not fl:
            st.caption("No results filings with a PDF link in the NSE announcements pull."
                       + ("" if CASE_VIEW else " Turn on 'Load NSE filings' in the sidebar to fetch them for this company."))
        else:
            lab_ = lambda f: (f"{pd.Timestamp(f['date']):%d %b %Y} · period ended {f['period'] or '?'}"  # noqa: E731
                              + (" · annual" if f["annual"] else "") + (" · revised" if f["revised"] else ""))
            default_ = next((i for i, f in enumerate(fl) if f["annual"]), 0)
            pick = st.selectbox("Results filing", range(len(fl)), index=default_, format_func=lambda i: lab_(fl[i]),
                                key=f"filing_{tk}")
            st.caption(f"Source: [{fl[pick]['url'].rsplit('/', 1)[-1]}]({fl[pick]['url']})")
            if st.button("Read auditor's report", disabled=not api_key, key=f"read_{tk}"):
                with st.spinner("Downloading the PDF and reading the auditor's report..."):
                    if why_ := ai_budget():
                        st.warning(why_)
                    else:
                        st.session_state[f"filing_{tk}_{pick}"] = AI.read_filing(fl[pick], api_key, model)
            fr = st.session_state.get(f"filing_{tk}_{pick}")
            if fr:
                if fr.get("error"):
                    st.error(f"Filing reader: {fr['error']}")
                else:
                    fres = fr["result"]
                    ok_ = fres["verified"]
                    st.markdown(chip(("Verified: " if ok_ else "Check: ") + f"{fres['quotes_verified']} of {fres['quotes_checked']} "
                                     "quotes found in the PDF" + ("" if not fres["conflicts"] else f"; {len(fres['conflicts'])} conflict(s)"),
                                     K["green"] if ok_ else K["red"]), unsafe_allow_html=True)
                    rows_ = []
                    for r_ in fres["reports"]:
                        q_ = r_["opinion_quote"]
                        rows_.append({"scope": r_.get("scope"), "type": r_.get("report_type"), "auditor": r_.get("auditor"),
                                      "date": r_.get("report_date"), "opinion (model)": r_.get("opinion"),
                                      "opinion (Python reading)": r_.get("python_opinion") or "-",
                                      "quote check": "found" if q_.get("verified") else "NOT FOUND",
                                      "label matches quote": "yes" if r_.get("opinion_consistent") else "no",
                                      "page": q_.get("found_page") or q_.get("page"),
                                      "emphasis of matter": len(r_.get("emphasis_of_matter") or []),
                                      "going concern": len(r_.get("going_concern") or []),
                                      "qualification": len(r_.get("qualification_basis") or [])})
                    show_df(pd.DataFrame(rows_))
                    items_ = [(k, r_.get("scope"), q) for r_ in fres["reports"]
                              for k in ("emphasis_of_matter", "going_concern", "qualification_basis", "other_matter")
                              for q in r_.get(k) or []] + \
                             [(k, "filing", q) for k in ("related_party", "restatement", "auditor_change") for q in fres.get(k) or []]
                    if items_:
                        show_df(pd.DataFrame([{"item": k.replace("_", " "), "where": w, "page": q.get("found_page") or q.get("page"),
                                               "check": "found" if q.get("verified") else "NOT FOUND", "quote": q.get("quote")}
                                              for k, w, q in items_]))
                    scan_ = {k: v for k, v in fres["python_scan"].items() if v}
                    st.caption("Python keyword scan (no LLM), pages: "
                               + (", ".join(f"{k} {v}" for k, v in scan_.items()) or "none of the warning phrases found")
                               + (" · Conflicts: " + "; ".join(fres["conflicts"]) if fres["conflicts"] else "")
                               + (f" · From cache (read {fr.get('cached_at')}), no API call." if fr.get("cache_hit") else
                                  f" · {fr.get('served_by') or fr.get('model')} · {fr.get('latency_s')} s · tokens {fr.get('usage')}"))
    with t_l:
        st.markdown("### Prompt log")
        # on a server the log holds every visitor's questions, so it is shown only on the owner's own computer
        log = pd.DataFrame() if C.PUBLIC_MODE else AI.read_log()
        if log.empty:
            st.caption("Hidden on a server: it holds other visitors' questions." if C.PUBLIC_MODE else "No AI calls yet.")
        else:
            cols_ = [c for c in ("time", "kind", "provider", "model", "question", "latency_s", "usage", "error") if c in log.columns]
            show_df(log[cols_].iloc[::-1])
            st.download_button("Download prompt log (JSONL)", C.AI_LOG.read_bytes(), file_name="ai_calls.jsonl")
            st.download_button("Download prompt log (CSV)", log.to_csv(index=False).encode("utf-8"), file_name="ai_calls.csv")

# ===========================================================================
# BACK-TEST
# ===========================================================================
if page == "Historical backtesting":
    page_backtest()

# ===========================================================================
# METHODOLOGY
# ===========================================================================
if page == "Methodology":
    page_methodology()

# ===========================================================================
# EXPORT CENTRE
# ===========================================================================
if page == "Export centre":
    st.markdown("### Export centre")
    st.caption(f"One Excel file for {sc.name}: raw pulls, standardised statements, every calculation with a live check formula, and sources.")
    if st.button("Build Excel export"):
        from export import export_workbook
        all_an, all_std = dict(analyses), dict(std)
        if CASE_VIEW and ban is not None and bt is not None:
            all_an[bt.ticker + " (back-test)"], all_std[bt.ticker + " (back-test)"] = ban, bt
        import validation as VAL
        if CASE_VIEW:
            with st.spinner("Running sensitivity and point-in-time checks..."):
                extras = VAL.all_sheets(std, analyses, defl, U.CASE_STUDY, bt, ban)
        else:       # the validation sheets test the ETS, which is not issued outside the case study
            extras = {"Scope": U.scope_table(sc.scope, an["latest"])} if "latest" in an else {}
            dc_ = [{"ticker": t_, "check": c_} for t_ in TICKERS if "latest" in analyses[t_] for c_ in U.data_checks(std[t_], analyses[t_])]
            if dc_:
                extras["Data_checks"] = pd.DataFrame(dc_)
        sm_ = SE.scorecard(tk, std, analyses, SECTOR)
        if len(sm_):
            extras["Sector_metrics"] = sm_[["id", "name", "role", "status", "value", "prior", "peer_median", "n_peers", "vs_peers", "formula",
                                            "basis", "inputs", "reason"]]
        extras["Sector_models"] = pd.DataFrame(SE.models(sc, an, SECTOR))
        rx_ = RT.table(sc, an, an["fy"])
        extras["Key_ratios"] = rx_[["group", "name", "value", "prior", "unit", "status", "why", "formula", "basis"]]
        qx_ = Q.assess(sc, an)
        if qx_ and qx_["score"] is not None:
            extras["Quality_experimental"] = pd.DataFrame([{"item": "score", "value": qx_["score"]}, {"item": "range low", "value": qx_["low"]}, {"item": "range high", "value": qx_["high"]},
                                                           {"item": "coverage", "value": qx_["coverage"]}, {"item": "confidence", "value": qx_["confidence"]}]
                                                          + [{"item": f"pillar {p_} {d_['name']}", "value": d_["score"]} for p_, d_ in qx_["pillars"].items()])
        if SFLAGS:
            extras["Sector_flags"] = pd.DataFrame(SE.flags(sc, an, SECTOR))
        path = export_workbook(uni, all_std, all_an, extras=extras, focal=tk, peers=TICKERS[1:], peer_how=peer_how)
        st.session_state["xlsx"] = (open(path, "rb").read(), path.split("/")[-1].split("\\")[-1], SEL)
    if "xlsx" in st.session_state and st.session_state["xlsx"][2] == SEL:
        data, name, _ = st.session_state["xlsx"]
        st.download_button("Download data & calculations (Excel)", data, file_name=name,
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    st.markdown("### Fetch log")
    show_df(D.fetch_log(uni))
    with st.expander("Run data diagnostics (what this server can reach)"):
        st.caption("Fresh calls from the machine running this app: hosts, package versions, Yahoo frames and field "
                   "mapping, NSE endpoints, World Bank, and whether an API key is present (never its value). "
                   "Does not touch the data cache. The full check takes 1-2 minutes.")
        c1, c2 = st.columns(2)
        quick = c1.button("Quick check (hosts and secrets)", key="diag_quick", width="stretch")
        full = c2.button("Full check (all companies)", key="diag_full", width="stretch")
        if quick or full:
            import diagnose as DG
            with st.spinner("Running diagnostics..."):
                st.session_state["diag_report"] = DG.run_diagnostics(quick=quick)
                st.session_state["diag_text"] = DG.to_text(st.session_state["diag_report"])
        if "diag_text" in st.session_state:
            st.code(st.session_state["diag_text"], language=None)
            st.download_button("Download diagnostic report (JSON)", key="diag_dl",
                               data=json.dumps(st.session_state["diag_report"], indent=2, default=str),
                               file_name="diagnostic_report.json", mime="application/json")
    st.markdown(f"### Standardised statements: {tk} (Rs crore)")
    yrs = sc.years
    view = pd.DataFrame([{"field": f, "Ind AS line": S.LABEL[f], **{y: sc.v(f, y) for y in yrs},
                          **{f"src {y}": sc.src(f, y) for y in yrs}} for f in S.FIELDS])
    show_src = st.toggle("Show source of every cell", value=False)
    show_df(view if show_src else view[["field", "Ind AS line"] + yrs], height=520)
    st.markdown("### Coverage report")
    st.code(S.coverage_report(sc), language=None)
    b = res.get("benford")
    if b is not None and isinstance(b.extra.get("table"), pd.DataFrame):
        st.markdown(f"### Benford digit table (n = {b.inputs['n']['value']}, KS = {fmt(b)}, cut-off = {b.inputs['cutoff']['value']:.4f})")
        t = b.extra["table"]
        f6 = go.Figure()
        f6.add_trace(go.Bar(x=t["digit"], y=t["actual"], name="actual", marker=dict(color=K["claret"], cornerradius=4)))
        f6.add_trace(go.Scatter(x=t["digit"], y=t["expected"], name="Benford expected", mode="lines+markers",
                                line=dict(color=K["ink"], width=2)))
        show_fig(base_layout(f6, h=280, legend=dict(orientation="h", y=1.12)), key="benford")
