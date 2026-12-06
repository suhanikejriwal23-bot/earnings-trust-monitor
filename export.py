"""
export.py - one-click Excel export of the live pull at this moment.

This workbook is the submission's "data & calculation file". Sheets:
  Index        what is inside, run time, universe, status summary
  Settings     method switches, ETS weights, scoring bands, alert thresholds
  Fetch_log    every pull: source, endpoint, status (live/cached/stale/failed), fetched_at, error
  Coverage     every standardised cell: field, FY, code (Y/D/A), exact source label
  Std_<SYM>    standardised statements in Rs crore, Ind AS order, with a source column per year
  Raw_<SYM>_*  raw yfinance frames exactly as received (rupees)
  Market       FY-end prices and market caps; live price and market cap with source
  NSE          promoter holding, pledge series and announcements as parsed
  Calc         EVERY calculation: value, inputs with sources, and a live Excel formula that
               recomputes the value from the input cells (column "Match" = OK when they agree)
  Tests        each Montier and Piotroski test, pass/fail
  Benford      digit tables
  ETS          metric points and pillar scores, every year
  Decision     action, ETS, coverage, knock-outs, peer medians
  Alerts       A1-A12 with evidence and what to verify next
  Sens_*       ETS weight and threshold sensitivity (base, equal, +/-10 pp, drop-one, 1,000 random sets)
  PointInTime  every company scored with only what was public on 28 Nov 2025
  Backtest_sens  back-test company flagged by FY18 under each weight set
  Scope        (companies outside the case study) which metrics apply and which are N/A, with the reason
  Context      news-reported figures quoted in the report, with URLs (not used in any score)
"""

from __future__ import annotations

import json
import math
import re
from datetime import datetime

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import config as C
import data_fetch as D
import standardise as S

HEAD_FILL = PatternFill("solid", fgColor="7B2D3B")     # claret
HEAD_FONT = Font(bold=True, color="FFFFFF")
NOTE_FONT = Font(italic=True, color="6B6560")
OK_FILL = PatternFill("solid", fgColor="E6EFD9")
BAD_FILL = PatternFill("solid", fgColor="F6DADA")


def _clean(x):
    if x is None:
        return None
    if isinstance(x, (np.floating, float)):
        return None if not math.isfinite(float(x)) else float(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (pd.Timestamp, datetime)):
        return x.tz_localize(None) if getattr(x, "tzinfo", None) else x
    if isinstance(x, (list, dict, tuple)):
        return json.dumps(x, default=str)[:30000]
    return x


def _sheet(wb, name):
    return wb.create_sheet(re.sub(r"[\[\]\*\?/\\:]", "_", name)[:31])


def _write_rows(ws, header, rows, widths=None):
    ws.append(header)
    for c in ws[1]:
        c.fill, c.font = HEAD_FILL, HEAD_FONT
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for r in rows:
        ws.append([_clean(x) for x in r])
    ws.freeze_panes = "A2"
    for i, w in enumerate(widths or [], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _write_df(ws, df, index=True, index_label="row"):
    df = df.copy()
    if index:
        df = df.reset_index()
        df.columns = [index_label] + [str(c) for c in df.columns[1:]]
    _write_rows(ws, [str(c) for c in df.columns], df.values.tolist())


def _sym(tk):
    return tk.split(".")[0][:14]


def _all_results(an):
    """Yield every Result in an analysis (all years + live valuation)."""
    seen = set()
    for fy, res in an.get("years", {}).items():
        for r in res.values():
            if id(r) not in seen:
                seen.add(id(r))
                yield r
    for k in ("pe", "pocf", "cv_pe", "peg"):
        r = an.get("latest", {}).get(k)
        if r is not None and id(r) not in seen:
            seen.add(id(r))
            yield r


def export_workbook(universe: dict, std: dict, analyses: dict, path=None, extras: dict | None = None,
                    focal: str | None = None, peers: list | None = None, peer_how: str = "") -> str:
    C.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = D.now_ist().strftime("%Y%m%d_%H%M")
    focal, peers = focal or C.FOCAL, peers if peers is not None else C.PEERS
    scope = std[focal].scope if focal in std else {}
    tag = f"{_sym(focal).replace('&', 'and')}_" if scope else ""
    path = path or C.EXPORT_DIR / f"FSA_WAI_data_and_calculations_{tag}{stamp}.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Index"

    log = D.fetch_log(universe)
    status_counts = log["status"].value_counts().to_dict()
    ws.append(["FSA & Forensic Auditing WAI: data and calculation file"])
    ws["A1"].font = Font(bold=True, size=14, color="7B2D3B")
    for row in [
        ["Export created", D.ts(D.now_ist())],
        ["Data run started", universe.get("run_at")],
        ["Focal company", focal], ["Peers", ", ".join(peers) + (f" ({peer_how})" if peer_how else "")],
        ["Industry", scope.get("label") or C.INDUSTRY_LABEL],
        ["Rating", f"NOT RATED: {scope['unrated']}. {scope['family_label']} ({scope['why']})" if scope else "Rated (validated EMS case study)"],
        ["Currency", (std[focal].currency_note if focal in std else "") or "Statements reported in rupees"],
        ["Pull status counts", json.dumps(status_counts)],
        ["Stale/failed pulls", "; ".join(D.stale_warnings(universe)) or "none"],
        ["Units", "Rs crore (yfinance rupees / 1e7) unless stated; ratios as decimals; FY26 = Apr 2025-Mar 2026"],
        ["Only stored data", "backtest_history.csv (back-test company); everything else is fetched live"],
        [], ["Sheet", "Contents"],
    ]:
        ws.append(row)
    for line in (__doc__ or "").splitlines():
        m = re.match(r"\s{2}(\S+)\s{2,}(.*)", line)
        if m:
            ws.append([m.group(1), m.group(2)])
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 26, 120

    # Settings
    ws = _sheet(wb, "Settings")
    rows = [["CF_ACCRUAL_CFI_SIGN", C.CF_ACCRUAL_CFI_SIGN], ["MONTIER_OCA_SCALED", C.MONTIER_OCA_SCALED],
            ["EXCESS_CASH_SHARE", C.EXCESS_CASH_SHARE], ["CACHE_TTL_HOURS", C.CACHE_TTL_HOURS],
            ["K2_REQUIRE_ALTMAN_CONFIRM (OURS)", C.K2_REQUIRE_ALTMAN_CONFIRM], ["K2_ALTMAN_SAFE (COURSE)", C.K2_ALTMAN_SAFE],
            ["K4_INTRO_EXEMPT_ONLY_IF_LOSS (OURS)", C.K4_INTRO_EXEMPT_ONLY_IF_LOSS],
            ["PILLAR_WEIGHTS", C.PILLAR_WEIGHTS], ["METRIC_WEIGHTS", C.METRIC_WEIGHTS],
            ["ETS_ADD / ETS_HOLD / CVPE_PREMIUM_LIMIT", [C.ETS_ADD, C.ETS_HOLD, C.CVPE_PREMIUM_LIMIT]],
            ["COVERAGE_MIN_FOR_ADD", C.COVERAGE_MIN_FOR_ADD], ["ALERT thresholds", C.ALERT],
            ["ANNOUNCEMENT_KEYWORDS", C.ANNOUNCEMENT_KEYWORDS], ["NSE_FIELD_OVERRIDES", C.NSE_FIELD_OVERRIDES]]
    rows += [[f"BANDS[{k}]", v] for k, v in C.BANDS.items()]
    _write_rows(ws, ["setting", "value"], rows, [40, 140])

    # Fetch log
    _write_rows(_sheet(wb, "Fetch_log"), list(log.columns), log.values.tolist(), [14, 22, 10, 80, 9, 22, 22, 60, 12, 8])

    # Coverage (long)
    rows = []
    for tk, sc in std.items():
        for f in S.FIELDS:
            for fy in sc.years:
                rows.append([tk, f, S.LABEL[f], fy, sc.code.get((f, fy), "."), sc.v(f, fy), sc.src(f, fy)])
    _write_rows(_sheet(wb, "Coverage"), ["ticker", "field", "Ind AS line", "FY", "code", "value", "source"], rows,
                [14, 18, 36, 7, 6, 14, 80])

    # Standardised + raw per company
    for tk, sc in std.items():
        ws = _sheet(wb, f"Std_{_sym(tk)}")
        yrs = sc.years
        hdr = ["field", "Ind AS line", "unit"] + yrs + [f"source {y}" for y in yrs]
        rows = [[f, S.LABEL[f], S.UNIT[f]] + [sc.v(f, y) for y in yrs] + [sc.src(f, y) for y in yrs] for f in S.FIELDS]
        _write_rows(ws, hdr, rows, [18, 36, 7] + [12] * len(yrs) + [50] * len(yrs))
        for key, lab in (("annual_is", "IS"), ("annual_bs", "BS"), ("annual_cf", "CF"), ("quarterly_is", "QIS")):
            df = sc.raw.get(key)
            if isinstance(df, pd.DataFrame) and not df.empty:
                d = df.copy()
                d.columns = [str(c)[:10] for c in d.columns]
                _write_df(_sheet(wb, f"Raw_{_sym(tk)}_{lab}"), d, index_label="yfinance row label")

    # Market
    rows = []
    for tk, sc in std.items():
        m = sc.market
        for fy in sc.years:
            rows.append([tk, fy, m.get("price_fy_end_date", {}).get(fy), m.get("price_fy_end", {}).get(fy),
                         sc.v("shares", fy), m.get("mcap_fy_end", {}).get(fy), "FY-end close x shares"])
        rows.append([tk, "LIVE", m.get("price_live_date"), m.get("price_live"), None, m.get("mcap_live"),
                     f"{m.get('price_source')} | price set at {m.get('price_time') or m.get('price_live_date')} (exchange time) | "
                     f"{m.get('mcap_source')} | fetched {m.get('live_fetched_at')} [{m.get('live_status')}]"])
    _write_rows(_sheet(wb, "Market"), ["ticker", "FY", "price date", "price (Rs)", "shares", "mcap (Rs cr)", "source"],
                rows, [14, 7, 22, 12, 16, 14, 90])

    # NSE
    rows = []
    for tk, sc in std.items():
        n = sc.nse or {}
        for _, r in (n.get("promoter") if n.get("promoter") is not None else pd.DataFrame()).iterrows():
            rows.append([tk, "promoter %", r["date"], r["promoter_pct"], json.dumps(n.get("fields_used", {}).get("shareholding", {}), default=str)[:300]])
        for _, r in (n.get("pledge") if n.get("pledge") is not None else pd.DataFrame()).iterrows():
            rows.append([tk, "pledge % of promoter", r["date"], r["pledge_pct_of_promoter"], r.get("how")])
        for a in (n.get("announcements") or [])[:200]:
            rows.append([tk, "announcement", a.get("date"), None, a.get("text")])
        for note in n.get("notes", []):
            rows.append([tk, "NOTE", None, None, note])
    _write_rows(_sheet(wb, "NSE"), ["ticker", "item", "date", "value", "detail / source"], rows, [14, 22, 20, 12, 120])

    # Calc: every calculation with a live Excel check
    ws = _sheet(wb, "Calc")
    max_in = max([len(r.inputs) for an in analyses.values() for r in _all_results(an)] or [1])
    hdr = ["ticker", "FY", "metric id", "metric", "value (Python)", "Excel check", "Match", "unit", "formula",
           "deck", "status", "note"]
    for i in range(max_in):
        hdr += [f"input {i + 1}", f"value {i + 1}", f"source {i + 1}"]
    _write_rows(ws, hdr, [])
    widths = [12, 7, 16, 30, 14, 14, 8, 7, 44, 30, 8, 50] + [14, 14, 40] * max_in
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    row = 2
    for tk, an in analyses.items():
        for r in _all_results(an):
            vals = [r.ticker, r.fy, r.id, r.name, _clean(r.value), None, None, r.unit, r.formula, r.deck, r.status,
                    (r.note + (f" | stage: {r.extra['stage']}" if 'stage' in r.extra else ""))]
            refs, numeric = {}, True
            for i, (name, d) in enumerate(r.inputs.items()):
                col = 13 + 3 * i
                v = _clean(d.get("value"))
                vals += [name, v, d.get("source")]
                refs[name] = f"{get_column_letter(col + 1)}{row}"
                if not isinstance(v, (int, float)):
                    numeric = False
            ws.append(vals)
            if r.excel and r.status == "ok" and numeric and r.value is not None:
                try:
                    f = r.excel.format(**refs)
                    ws.cell(row=row, column=6, value=f)
                    ws.cell(row=row, column=7, value=f'=IF(ABS(E{row}-F{row})<=0.000001*MAX(1,ABS(E{row})),"OK","CHECK")')
                except KeyError:
                    pass
            row += 1
    ws.freeze_panes = "E2"

    # Tests (Montier, Piotroski)
    rows = []
    for tk, an in analyses.items():
        for fy, res in an.get("years", {}).items():
            for k in ("c_score", "f_score"):
                for name, ok in (res[k].extra.get("tests") or []):
                    rows.append([tk, fy, k, name, "untestable" if ok is None else ("1" if ok else "0")])
    _write_rows(_sheet(wb, "Tests"), ["ticker", "FY", "score", "test", "point"], rows, [14, 7, 10, 60, 10])

    # Benford
    rows = []
    for tk, an in analyses.items():
        fy = an.get("fy")
        if not fy:
            continue
        b = an["years"][fy]["benford"]
        tbl = b.extra.get("table")
        if isinstance(tbl, pd.DataFrame):
            for _, t in tbl.iterrows():
                rows.append([tk, int(t["digit"]), int(t["count"]), t["actual"], t["expected"], t["cum_actual"],
                             t["cum_expected"], t["abs_cum_diff"]])
            rows.append([tk, "n / KS / cut-off", b.inputs["n"]["value"], b.value, b.inputs["cutoff"]["value"], None, None, b.note])
    _write_rows(_sheet(wb, "Benford"), ["ticker", "digit", "count", "actual", "expected (log10(1+1/d))", "cum actual",
                                        "cum expected", "|cum diff|"], rows, [14, 16, 8, 10, 22, 12, 12, 30])

    # ETS
    rows = []
    for tk, an in analyses.items():
        for fy, e in an.get("ets_by_year", {}).items():
            for _, m in e["metrics"].iterrows():
                rows.append([tk, fy, m["pillar"], m["metric"], m["weight_in_pillar"], _clean(m["value"]), _clean(m["points"]), m["note"]])
            for pil, d in e["pillars"].items():
                rows.append([tk, fy, pil, f"PILLAR {d['name']}", d["weight"], d["metric_share"], d["score"], d["status"]])
            rows.append([tk, fy, "ETS", "EARNINGS TRUST SCORE", 100, e["coverage"], e["ets"],
                         "provisional (coverage < 70%)" if e["provisional"] else "ok"])
    _write_rows(_sheet(wb, "ETS"), ["ticker", "FY", "pillar", "metric", "weight", "value / coverage", "points / score", "note"],
                rows, [14, 7, 8, 40, 8, 16, 14, 50])

    # Decision
    rows = []
    for tk, an in analyses.items():
        if "decision" not in an:
            rows.append([tk, an.get("fy"), "No call", an.get("error")])
            continue
        e = an["ets"]
        rows.append([tk, an["fy"], an["decision"]["action"], an["decision"]["reason"], e["ets"], e["coverage"],
                     "; ".join(f"{k['id']}: {k['why']}" for k in an["knockouts"]) or "none",
                     an["latest"]["cv_pe"].value, an["peer"]["cv_pe_median"], an["latest"]["pe"].value, an["peer"]["pe_median"]])
    _write_rows(_sheet(wb, "Decision"), ["ticker", "FY", "action", "reason", "ETS", "coverage", "knock-outs",
                                         "Cash-Verified P/E", "peer median CV-P/E", "P/E (live)", "peer median P/E"],
                rows, [14, 7, 20, 60, 8, 9, 60, 12, 12, 10, 12])

    # Alerts
    rows = []
    for tk, an in analyses.items():
        for a in an.get("alerts", []):
            rows.append([tk, an["fy"], a["id"], a["name"], {True: "TRIGGERED", False: "clear", None: "insufficient data"}[a["triggered"]],
                         a["severity"], json.dumps({k: _clean(v) for k, v in a["evidence"].items()}, default=str),
                         a["verify_next"], a["deck"]])
    _write_rows(_sheet(wb, "Alerts"), ["ticker", "FY", "id", "rule", "state", "severity", "evidence", "verify next", "deck"],
                rows, [14, 7, 5, 44, 16, 9, 80, 80, 30])

    # Validation and context sheets (validation.py): sensitivity, point-in-time, back-test, news context
    for name, df in (extras or {}).items():
        if isinstance(df, pd.DataFrame) and not df.empty:
            ws = _sheet(wb, name)
            _write_rows(ws, [str(c) for c in df.columns], df.values.tolist(), [16] * len(df.columns))

    wb.save(path)
    return str(path)
