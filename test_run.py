"""
test_run.py - run the live engine end to end and print the workings.

  python test_run.py                 deck checks, live pull (6h cache), coverage, scores, alerts, Excel export
  python test_run.py --refresh       ignore the 6h cache and pull everything again
  python test_run.py --no-nse        skip NSE (if NSE blocks your network)
  python test_run.py --no-export     skip the Excel file
  python test_run.py --deck-check    only the offline deck worked-example checks
  python test_run.py --all-peers     print the full workings for every company, not just the focal one

Paste the console output (or test_run_output.txt) back into the chat.
"""

from __future__ import annotations

import argparse
import io
import math
import sys
from contextlib import redirect_stdout

import config as C
import data_fetch as D
import metrics as M
import scores as SC
import standardise as S


# ---------------------------------------------------------------------------
# Deck worked examples: every formula must reproduce the deck before live data is trusted
# ---------------------------------------------------------------------------
def deck_checks() -> bool:
    print("=" * 96 + "\nDECK CHECKS (offline): formulas must reproduce the decks' own worked examples\n" + "=" * 96)
    ok_all = True

    def chk(label, got, want, tol, deck):
        nonlocal ok_all
        ok = got is not None and abs(got - want) <= tol
        ok_all &= ok
        print(f"  {'PASS' if ok else 'FAIL'}  {label:<58} got {got:>10.4f}  deck {want:>9.4f}   [{deck}]")

    # Ohlson worked example (S9-10): TA 1000, GNP 100, TL 600, WC 150, CA 400, CL 250, NI 80/60, FFO 120
    t = SC.ohlson_t(ta=1000, gnp=100, tl=600, wc=150, cl=250, ca=400, ni=80, ni_p=60, ffo=120)
    chk("Ohlson T, worked example", t, 0.564, 0.001, "S9-10")
    chk("Ohlson probability, worked example", M.ohlson_prob(t), 0.637, 0.001, "S9-10")
    for tt, p in ((-3, 0.0474), (-2.5, 0.0759), (0.5, 0.6225), (0, 0.5)):
        chk(f"Ohlson probability table, T = {tt}", M.ohlson_prob(tt), p, 0.0001, "S9-10")
    # Apex Auto FY2026 (S5-6)
    chk("Apex CCE = CFO/EBITDA = 45/225", M.cce(45, 225), 0.20, 1e-9, "S5-6")
    chk("Apex OCF ratio = 45/450", M.ocf_ratio(45, 450), 0.10, 1e-9, "S5-6")
    chk("Apex WC days = (810-450)/1800 x 365", M.wc_days(810, 450, 1800), 73.0, 0.01, "S5-6")
    chk("Apex DIR = (30+10+390)/(1350/365)", M.dir_days(30, 10, 390, 1350), 116.3, 0.1, "S5-6")
    chk("Apex accrual (Sloan) = (105-45)/avg(1500,1200)", M.sloan_ratio(105, 45, 1500, 1200), 0.044, 0.0005, "S5-6")
    # Balance-sheet accrual example (S7-8): NOA 12,000 vs 10,000
    chk("BS accrual = (12000-10000)/11000", M.bs_accrual(12000, 10000), 0.18, 0.002, "S7-8")
    # Cash-flow accrual example (S7-8) as the deck computes it (outflow added as +500)
    chk("CF accrual, deck arithmetic: [10000-(8500+500)]/30000", M.cf_accrual(10000, 8500, 500, 30000, 30000), 0.033, 0.0005, "S7-8")
    print("        note: the deck adds the 500 outflow as positive. yfinance prints outflows negative; "
          f"config.CF_ACCRUAL_CFI_SIGN = '{C.CF_ACCRUAL_CFI_SIGN}'")
    # Healthy vs Growth Pharma (S7-8): deck reports (NI - CFO) / avg NOA
    chk("Healthy Pharma (200-220)/avg(1250,1320), as printed", (200 - 220) / ((1250 + 1320) / 2), -0.016, 0.0005, "S7-8")
    chk("Growth Pharma (200-20)/avg(1250,2030), as printed", (200 - 20) / ((1250 + 2030) / 2), 0.110, 0.0005, "S7-8")
    print("        note: these two deck examples leave CFI (-90) out; the slide formula includes it. "
          f"With CFI: Healthy {M.cf_accrual(200, 220, -90, 1320, 1250):.3f}, Growth {M.cf_accrual(200, 20, -90, 2030, 1250):.3f}")
    # SGR (S11-12): ROE 15%, retention 60% -> 9%
    chk("SGR = 15% x 60%", M.sgr(0.15, 0.60), 0.09, 1e-9, "S11-12")
    # Benford expected frequencies (S9-10)
    chk("Benford P(1) = log10(2)", math.log10(2), 0.301, 0.0005, "S9-10")
    chk("Benford P(9) = log10(10/9)", math.log10(10 / 9), 0.046, 0.0005, "S9-10")
    # Beneish: neutral firm (all indices 1, TATA 0) -> -4.84 + 0.92 + 0.528 + 0.404 + 0.892 + 0.115 - 0.172 - 0.327
    chk("Beneish M with all indices = 1, TATA = 0", SC.beneish_m(1, 1, 1, 1, 1, 1, 0, 1), -2.48, 0.0005, "S7-8 coefficients")
    # Dickinson life cycle (S3-4)
    stages = [M.life_cycle_stage(*s) for s in ((-1, -1, 1), (1, -1, 1), (1, -1, -1), (-1, 1, 1), (1, 1, 1))]
    good = stages == ["Introduction", "Growth", "Mature", "Decline", "Shake-out"]
    ok_all &= good
    print(f"  {'PASS' if good else 'FAIL'}  Life-cycle sign table (S3-4): {stages}")
    print(f"\nDECK CHECKS: {'ALL PASS' if ok_all else 'SOME FAILED'}\n")
    return ok_all


# ---------------------------------------------------------------------------
# Printing helpers
# ---------------------------------------------------------------------------
def fmtv(x):
    if x is None:
        return "-"
    if isinstance(x, float):
        if not math.isfinite(x):
            return "-"
        return f"{x:,.4f}" if abs(x) < 10 else f"{x:,.1f}"
    return str(x)


def print_workings(an, ids):
    for k in ids:
        r = an["latest"].get(k) if k in an["latest"] else None
        if r is None:
            continue
        print(f"\n  {r.name}  [{r.deck}]")
        print(f"    formula : {r.formula}")
        for name, d in r.inputs.items():
            print(f"    input   : {name:<14} = {fmtv(d.get('value')):>14}   <- {d.get('source')}")
        print(f"    result  : {r.fmt()}   status {r.status}{('  | ' + r.note) if r.note else ''}")
        if r.extra.get("components"):
            print("    parts   : " + ", ".join(f"{k.upper()} {fmtv(v)}" for k, v in r.extra["components"].items()))
        if r.extra.get("tests"):
            for name, ok in r.extra["tests"]:
                print(f"    test    : {name:<52} {'untestable' if ok is None else ('1' if ok else '0')}")
        if r.extra.get("matches"):
            for m in r.extra["matches"][:5]:
                print(f"    match   : {m}")


def print_company(an, std_c, full=True):
    tk = an["ticker"]
    print("\n" + "=" * 96)
    print(f"{tk}  {an['name']}   analysis year {an.get('fy')}")
    print("=" * 96)
    if "latest" not in an:
        print("  " + an.get("error", "no analysis"))
        return
    d, e = an["decision"], an["ets"]
    print(f"  ACTION: {d['action']}  ({d['reason']})")
    print(f"  ETS {fmtv(e['ets'])} / 100   coverage {e['coverage']:.0%}{'  PROVISIONAL' if e['provisional'] else ''}")
    for pil, p in e["pillars"].items():
        print(f"    {pil} {p['name']:<36} weight {p['weight']:>3}   score {fmtv(p['score']):>7}   "
              f"metric coverage {p['metric_share']:.0%}  {p['status']}")
    print("  Knock-outs: " + ("; ".join(f"{k['id']} {k['why']}" for k in an["knockouts"]) or "none"))
    print(f"  Peers: median Cash-Verified P/E {fmtv(an['peer']['cv_pe_median'])} (n={an['peer']['n_cv_pe']}), "
          f"median P/E {fmtv(an['peer']['pe_median'])} (n={an['peer']['n_pe']})")
    print("\n  ETS by year: " + ", ".join(f"{y} {fmtv(x['ets'])} (cov {x['coverage']:.0%})" for y, x in an["ets_by_year"].items()))
    print("\n  METRIC POINTS (latest year)")
    for _, m in e["metrics"].iterrows():
        pts = "-" if m["points"] is None or m["points"] != m["points"] else f"{m['points']:.0f}"
        print(f"    {m['pillar']} {m['metric']:<16} value {fmtv(m['value']):>12}   points {pts:>4}   {m['note'] or ''}")
    if full:
        print("\n  WORKINGS (formula -> inputs with source -> result)")
        print_workings(an, ["sloan", "bs_accrual", "cf_accrual", "cce", "cfo_pat_3y", "pe", "pocf", "cv_pe", "peg",
                            "eps_cagr", "m_score", "c_score", "dso", "dio", "dpo", "ccc", "roic", "roiic",
                            "cost_of_debt", "sgr", "rev_growth", "sgr_gap", "f_score", "altman_z", "ffo",
                            "ohlson_t", "ohlson_p", "benford", "pledge_pct", "pledge_change", "promoter_change",
                            "gov_events", "life_cycle", "net_debt"])
    print("\n  ALERTS")
    for a in an["alerts"]:
        state = {True: "TRIGGERED", False: "clear", None: "insufficient data"}[a["triggered"]]
        print(f"    {a['id']:<4} {state:<17} {a['severity'] or '':<9} {a['name']}")
        if a["triggered"]:
            ev = ", ".join(f"{k}={fmtv(v)}" for k, v in a["evidence"].items())
            print(f"         evidence: {ev}\n         verify next: {a['verify_next']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--no-nse", action="store_true")
    ap.add_argument("--no-export", action="store_true")
    ap.add_argument("--deck-check", action="store_true")
    ap.add_argument("--all-peers", action="store_true")
    a = ap.parse_args()

    ok = deck_checks()
    if a.deck_check:
        sys.exit(0 if ok else 1)

    tickers = [C.FOCAL] + C.PEERS
    print(f"LIVE PULL  {D.ts(D.now_ist())}   tickers: {', '.join(tickers)}   cache TTL {C.CACHE_TTL_HOURS}h"
          f"{'  (refresh forced)' if a.refresh else ''}")
    uni = D.fetch_universe(tickers, refresh=a.refresh, include_nse=not a.no_nse)
    log = D.fetch_log(uni)
    print(log[["ticker", "pull", "status", "fetched_at", "stale_since", "error"]].to_string(index=False, max_colwidth=60))
    warn = D.stale_warnings(uni)
    if warn:
        print("\n!!! DATA NOT FRESH !!!\n  " + "\n  ".join(warn))

    std = S.standardise_universe(uni)
    print("\n" + S.coverage_report(std[C.FOCAL]))
    print("\nPEER COVERAGE (share of schema cells filled, latest 4 years)")
    for tk in C.PEERS:
        sc = std[tk]
        yrs = sc.years[:4]
        tot = len(S.FIELDS) * max(len(yrs), 1)
        have = sum(1 for f in S.FIELDS for y in yrs if (f, y) in sc.code)
        print(f"  {tk:<14} years {yrs}  filled {have}/{tot} ({100 * have / tot:.0f}%)")

    defl = lambda fy: S.deflator_for(uni, fy)  # noqa: E731
    analyses = SC.analyse_universe(std, uni, defl)
    for tk in tickers:
        print_company(analyses[tk], std[tk], full=(tk == C.FOCAL or a.all_peers))

    print("\n" + "=" * 96 + "\nPEER TABLE (latest year)\n" + "=" * 96)
    print(f"  {'ticker':<14}{'FY':<6}{'action':<22}{'ETS':>6}{'cov':>6}{'Sloan':>8}{'CCE':>8}{'M':>8}{'C':>5}{'F':>5}{'Z':>7}{'O-P':>7}{'CV-P/E':>9}")
    for tk in tickers:
        an = analyses[tk]
        if "latest" not in an:
            print(f"  {tk:<14}no analysis")
            continue
        L = an["latest"]
        g = lambda k: L[k].value if k in L else None  # noqa: E731
        print(f"  {tk:<14}{an['fy']:<6}{an['decision']['action']:<22}{fmtv(an['ets']['ets']):>6}{an['ets']['coverage']:>6.0%}"
              f"{fmtv(g('sloan')):>8}{fmtv(g('cce')):>8}{fmtv(g('m_score')):>8}{fmtv(g('c_score')):>5}{fmtv(g('f_score')):>5}"
              f"{fmtv(g('altman_z')):>7}{fmtv(g('ohlson_p')):>7}{fmtv(g('cv_pe')):>9}")

    # Back-test (stored file)
    hist = D.fetch_price_history(C.BACKTEST_TICKER, refresh=a.refresh)
    bt = S.load_backtest(price_pull=hist)
    if bt is None:
        print("\nBACK-TEST: backtest_history.csv has no values yet (fill the template; see README).")
    else:
        print("\n" + S.coverage_report(bt))
        ban = SC.analyse_company(bt, defl)
        if "latest" in ban:
            ban["peer"] = {"cv_pe_median": None, "n_cv_pe": 0, "pe_median": None, "n_pe": 0}
            ban["knockouts"] = SC.knockouts(bt, ban)
            ban["decision"] = SC.decide(ban, None)
            import alerts as A
            ban["alerts"] = A.run_alerts(bt, ban)
            print("\nBACK-TEST ETS BY YEAR (did the score fall 1-3 years before the July 2019 collapse?)")
            for y, x in sorted(ban["ets_by_year"].items(), key=lambda kv: int(kv[0][2:])):
                ks = SC.knockouts(bt, {**ban, "fy": y, "latest": ban["years"][y]}) if y != ban["fy"] else ban["knockouts"]
                print(f"  {y}: ETS {fmtv(x['ets'])} (coverage {x['coverage']:.0%})  knock-outs: "
                      + (", ".join(k["id"] for k in ks) or "none"))
            analyses[bt.ticker + " (back-test)"] = ban
            std[bt.ticker + " (back-test)"] = bt

    import validation as VAL
    bt_ = std.get(bt.ticker + " (back-test)") if bt is not None else None
    ban_ = analyses.get(bt.ticker + " (back-test)") if bt is not None else None
    extras = VAL.all_sheets(std, analyses, defl, tickers, bt_, ban_)
    print("\n" + "=" * 96 + "\nVALIDATION\n" + "=" * 96)
    print("Weight sensitivity (1,000 random weight sets + named scenarios):")
    print(extras["Sens_summary"].to_string(index=False))
    th = extras["Sens_thresholds"]
    print("\nThreshold sensitivity, focal company:")
    print(th[th["ticker"] == C.FOCAL][["case", "ETS", "action", "same_action_as_base"]].to_string(index=False))
    print(f"\nPoint-in-time ({C.POINT_IN_TIME_DATE}):")
    pit = extras["PointInTime"]
    print(pit[["ticker", "statements_used", "price_date", "ETS", "knockouts", "action"]].to_string(index=False) if len(pit) else "  no data")
    if "Backtest_sens" in extras:
        print("\nBack-test under weight sets:")
        print(extras["Backtest_sens"].tail(1).to_string(index=False))

    if not a.no_export:
        from export import export_workbook
        path = export_workbook(uni, std, analyses, extras=extras)
        print(f"\nEXCEL EXPORT: {path}")


if __name__ == "__main__":
    buf = io.StringIO()

    class Tee(io.TextIOBase):
        def write(self, s):
            sys.__stdout__.write(s)
            buf.write(s)
            return len(s)

    with redirect_stdout(Tee()):
        try:
            main()
        finally:
            (C.ROOT / "test_run_output.txt").write_text(buf.getvalue(), encoding="utf-8")
