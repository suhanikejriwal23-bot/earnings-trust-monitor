"""
cases.py - AI-2 signal linker / case matcher (deterministic Python, no LLM).

Compares the firm's current red-flag vector with the signatures of the forensic cases taught in the course,
and lays the flags out on the fraud triangle. Output is a pointer for the analyst ("which case does this
pattern resemble?"), never a verdict. Each signature item cites the deck that teaches it. Items that the
public data cannot test (customer concentration, bank trail, related-party advances) are listed as
"not testable" with a DATA NEEDED note, so the overlap ratio is always "flags on / flags testable".

Signatures (from the decks):
  Kore Digital   "Is revenue real?"  S1-2, S3-4: cash flow vs revenue, debtor days, customer concentration
  Dhenu Buildcon "Is capital real?"  S1-2, S3-4: source of funds, bank trail, related parties, equity quality
  Cafe Coffee Day                    S7-8, S11-12: debt > Rs 7,000 cr, cash-flow crunch, RPT advances (MACEL),
                                     debt load far above peers (Peer Group Anomaly)
  ZEEL                               S1-2, S7-8, S11-12: promoter pledge, asset used for promoter entities,
                                     velocity spike in short-term borrowing, disclosure failures
  Wirecard                           S1-2: fake cash, round-tripping, fake companies inflating revenue
Fraud triangle (S7-8 CCD/ZEEL slides; S20): pressure, opportunity, rationalisation.
"""

from __future__ import annotations

import math

import config as C


def _val(an, mid):
    r = (an.get("latest") or {}).get(mid)
    if r is None or r.value is None or (isinstance(r.value, float) and math.isnan(r.value)):
        return None
    return r.value


def _alert(an, aid):
    for a in an.get("alerts", []):
        if a["id"] == aid:
            return a["triggered"]
    return None


def _cmp(v, op, bound):
    if v is None:
        return None
    return v < bound if op == "<" else v > bound if op == ">" else v <= bound if op == "<=" else v >= bound


def _fmt(v, unit):
    if v is None:
        return "no data"
    return f"{v * 100:.1f}%" if unit == "%" else f"{v:.2f}x" if unit == "x" else f"{v:.2f}"


# Each item: (label, deck, kind, spec)
#   kind "alert":  spec = alert id                 -> on if the alert is triggered
#   kind "metric": spec = (metric id, op, bound, unit) -> on if value op bound
#   kind "field":  spec = (statement field, op, bound) -> on if the latest-year value (Rs cr) op bound
#   kind "manual": spec = DATA NEEDED text         -> not testable from public data
CASES = [
    {"case": "Kore Digital", "deck": "S1-2; S3-4", "question": "Is revenue real?",
     "items": [
         ("Profit up while operating cash falls (A1)", "S3-4 cash flow vs revenue", "alert", "A1"),
         ("Debtor days up > 20% with revenue up (A2)", "S3-4 debtor days", "alert", "A2"),
         ("Cash conversion (CFO/EBITDA) below 60%", "S3-4 CCE bands", "metric", ("cce", "<", 0.60, "%")),
         ("Sloan ratio above 10% (high accruals)", "S7-8 Sloan bands", "metric", ("sloan", ">", 0.10, "%")),
         ("Large sales to a few questionable customers", "S3-4 customer concentration", "manual",
          "DATA NEEDED: top-customer share of revenue, annual report (segment / concentration note)"),
     ]},
    {"case": "Dhenu Buildcon Infra", "deck": "S1-2; S3-4", "question": "Is capital real?",
     "items": [
         ("Negative CFO with rising net debt (A4)", "S3-4 source of funds", "alert", "A4"),
         ("Growth beyond SGR funded by debt (A8)", "S11-12 SGR; S3-4 funding quality", "alert", "A8"),
         ("Operating cash flow negative in the latest year", "S3-4 life cycle (CFO sign)", "field", ("cfo", "<", 0.0)),
         ("Lenders / allottees linked to the company (bank trail)", "S3-4 bank trail; related parties", "manual",
          "DATA NEEDED: lender list and preferential-allotment allottees, annual report + exchange filings"),
     ]},
    {"case": "Cafe Coffee Day", "deck": "S7-8; S11-12", "question": "Is cash leaving through related parties under debt pressure?",
     "items": [
         ("Negative CFO with rising net debt (A4)", "S7-8 CCD cash-flow crunch", "alert", "A4"),
         ("Asset growth earning below cost of debt (A7)", "S7-8 ROIIC; Montier test 6", "alert", "A7"),
         ("Distress zone: Altman Z or Ohlson (A11)", "S7-8 Altman; S9-10 Ohlson", "alert", "A11"),
         ("Debt service cover below 1.0x", "S7-8 CCD debt pressure (DSCR proxy, beyond course)", "metric",
          ("dscr", "<", 1.0, "x")),
         ("Large advances to promoter-linked entities (MACEL-type)", "S7-8 advance-to-revenue ratio", "manual",
          "DATA NEEDED: related-party advances and loans, annual report RPT note (Ind AS 24)"),
     ]},
    {"case": "ZEEL", "deck": "S1-2; S7-8; S11-12", "question": "Are promoters using the company's assets or shares?",
     "items": [
         ("Promoter pledge high or rising fast (A5)", "S1-2 ZEEL; S11-12 CPS", "alert", "A5"),
         ("Promoter holding falling over 4 quarters", "S11-12 Behavioral Velocity", "metric",
          ("promoter_change", "<", -1.0, "pp")),
         ("Audit or disclosure event (A12)", "S7-8 ZEEL disclosure failures; S9-10", "alert", "A12"),
         ("Company asset given as security for promoter-entity loans", "S7-8 ZEEL asset diversion", "manual",
          "DATA NEEDED: charges / guarantees for related parties, annual report contingent-liability and RPT notes"),
     ]},
    {"case": "Wirecard", "deck": "S1-2", "question": "Is the cash and the profit real?",
     "items": [
         ("M-score above -2.22 with high accruals or C-score (A3)", "S7-8 Beneish, Montier", "alert", "A3"),
         ("Other income or one-offs propping up profit (A9)", "S3-4 classification shifting", "alert", "A9"),
         ("3-year CFO / PAT below 0.8", "S11-12 cash-backed earnings", "metric", ("cfo_pat_3y", "<", 0.8, "x")),
         ("Benford first-digit test deviates", "S9-10 Benford KS", "benford", None),
         ("Cash balances confirmed by banks", "S1-2 Wirecard (EUR 1.9 bn missing)", "manual",
          "DATA NEEDED: auditor's bank-confirmation work, auditor's report (key audit matters)"),
     ]},
]

TRIANGLE = {
    "Pressure": {"deck": "S7-8 CCD/ZEEL fraud triangle; S20",
                 "items": [("A4", "cash burn with rising debt"), ("A8", "growth beyond SGR funded by debt"),
                           ("A11", "distress zone"), ("A5", "promoter pledge"),
                           ("dscr<1", "debt service cover below 1.0x")]},
    "Opportunity": {"deck": "S7-8 CCD/ZEEL fraud triangle; S11-12 auditor traits",
                    "items": [("A12", "audit or disclosure event"),
                              ("manual", "DATA NEEDED: group structure, RPT approvals, audit-committee minutes")]},
    "Rationalisation": {"deck": "S7-8 CCD fraud triangle",
                        "items": [("manual", "Not observable in financial data: read management commentary and "
                                             "explanations given for RPTs and restatements")]},
}


def _benford_on(an):
    r = (an.get("latest") or {}).get("benford")
    if r is None or r.value is None:
        return None, "no data"
    ratio = (r.extra or {}).get("ratio")
    if ratio is None:
        return None, "no data"
    return ratio > 1.0, f"KS / cut-off = {ratio:.2f}"


def match(an, sc=None) -> dict:
    """Case overlap for one analysis (an = scores.analyse_company output with alerts; sc = StdCompany)."""
    out = []
    for case in CASES:
        rows, on, testable = [], 0, 0
        for label, deck, kind, spec in case["items"]:
            if kind == "alert":
                st = _alert(an, spec)
                ev = "triggered" if st else "clear" if st is False else "insufficient data"
            elif kind == "metric":
                mid, op, bound, unit = spec
                v = _val(an, mid)
                st = _cmp(v, op, bound)
                ev = f"{mid} {_fmt(v, unit) if unit != 'pp' else ('no data' if v is None else f'{v:+.1f} pp')}"
            elif kind == "field":
                f, op, bound = spec
                v = sc.v(f, an["fy"]) if sc is not None and an.get("fy") else None
                v = None if v is None or (isinstance(v, float) and math.isnan(v)) else v
                st = _cmp(v, op, bound)
                ev = f"{f} {an.get('fy')}: " + ("no data" if v is None else f"Rs {v:,.1f} cr")
            elif kind == "benford":
                st, ev = _benford_on(an)
            else:
                st, ev = "manual", spec
            if st == "manual":
                status = "not testable"
            elif st is None:
                status = "no data"
            else:
                testable += 1
                on += bool(st)
                status = "on" if st else "off"
            rows.append({"flag": label, "deck": deck, "status": status, "evidence": ev})
        out.append({"case": case["case"], "deck": case["deck"], "question": case["question"],
                    "on": on, "testable": testable, "overlap": f"{on} of {testable}",
                    "share": (on / testable) if testable else None, "items": rows})
    out.sort(key=lambda c: (-(c["share"] or 0), -c["on"]))
    tri = {}
    for el, d in TRIANGLE.items():
        items = []
        for key, label in d["items"]:
            if key == "manual":
                items.append({"signal": label, "status": "not testable"})
                continue
            if key == "dscr<1":
                st = _cmp(_val(an, "dscr"), "<", 1.0)
            else:
                st = _alert(an, key)
            items.append({"signal": f"{key}: {label}" if key.startswith("A") else label,
                          "status": "on" if st else "off" if st is False else "no data"})
        tri[el] = {"deck": d["deck"], "signals": items,
                   "on": sum(i["status"] == "on" for i in items)}
    top = out[0] if out and out[0]["on"] else None
    summary = (f"Closest course case: {top['case']} ({top['overlap']} testable flags on). A pointer for the "
               "analyst, not a finding of fraud." if top else "No course-case signature has a flag on.")
    return {"cases": out, "fraud_triangle": tri, "summary": summary}


def pack_view(m: dict) -> list[dict]:
    """Compact form for the AI pack: overlap counts and the flags that are on."""
    return [{"case": c["case"], "deck": c["deck"], "overlap": c["overlap"],
             "flags_on": [i["flag"] for i in c["items"] if i["status"] == "on"]} for c in m["cases"]]
