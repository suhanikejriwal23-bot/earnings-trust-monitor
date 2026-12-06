# Design spec (Stage 2) — condensed copy

Full spec (editable doc): https://claude.ai/artifact/DtmBgKv8jgVYMdGdj8a6gX — "FSA WAI Design Spec: EMS
Earnings Trust Monitor". To keep a full local copy, open the doc, use its Export menu → Markdown, and save it
as `docs/design_spec_full.md`. Where this summary and `config.py` differ, **`config.py` is what the code runs**;
the summary records intent. Sections marked ✅ are built, ⚠️ partly built, ❌ not built.

## 1. Problem statement ✅
- **User:** PM / buy-side analyst at a domestic mid/small-cap mutual fund (S20 role map: Asset Management, Equity Research).
- **Problem:** EMS stocks priced as clean growth. Kotak note (5 Dec 2025) flagged Kaynes related-party
  disclosure gaps (Iskraemeco); Mint reported doubts that operating cash can fund capex; Sep-2026 quarter showed
  negative CFO and restated prior statements. The fund's screens test P/E and EPS growth, not cash backing or
  disclosure reliability.
- **Decision:** for the focal stock, **Add** (to full model weight) / **Hold at half weight** until named checks
  clear / **Exit**. Secondary: which peer takes freed weight. Re-run after each quarterly result and NSE
  shareholding filing.
- **Not:** a price target or proof of fraud. It screens and points to what to investigate.

## 2. Metric shortlist (15) ✅
1 Sloan (S7-8) · 2 Accrual matrix BS/CF (S7-8) · 3 CCE = CFO/EBITDA (S3-4) · 4 P/OCF vs P/E (S11-12, S15-16) ·
5 Beneish M 8-var, cut-off −2.22 (S7-8) · 6 Montier C 6 tests (S7-8) · 7 CCC and DSO trend (S1-2) ·
8 ROIC and ROIIC (S7-8) · 9 SGR gap (S11-12) · 10 Piotroski F (S7-8) · 11 Altman Z listed mfg (S7-8) ·
12 Ohlson O probability (S9-10) · 13 P/E and PEG (S11-12) · 14 Promoter pledge and holding change (S1-2 ZEEL;
S11-12 Behavioral Velocity, Collateral Propensity) · 15 Benford first digit + KS 1.36/√n (S9-10).

**Left out, with reason (report must say so):** DuPont (descriptive only); weighted CR/TACR/DIR/burn/runway
(lender tools; runway only inside alert A4); DSCR/LLCR/debt sculpting (project finance) — *note: a DSCR proxy
was later added as a display metric, beyond course*; Modified Jones / Roychowdhury REM / classification
shifting (industry-year regressions, 20 obs too few); Fulmer/Springate/Zmijewski/KZ (overlap Z and O —
multicollinearity S15-16); PEGY/IGR; auditor/board/CEO traits and RPT ratios (not live → checklist and
knock-outs); DiD/RDD/panel FE (effects, not single-stock quality).

## 3. Earnings Trust Score ✅
- 0–100; pillars P1 Cash backing 25, P2 Manipulation 25, P3 Value creation 15, P4 Strength/distress 20,
  P5 Governance 15. Metric weights and bands: `config.METRIC_WEIGHTS`, `config.BANDS` (course vs OURS bounds
  labelled in comments). ROIIC and gov_events are rule functions in `scores.py`.
- ROIIC = (NOPAT_t − NOPAT_t−2)/(IC_t−1 − IC_t−3); dropped if IC did not grow.
- Aggregation renormalises over available metrics/pillars. Coverage < 70% → "provisional", Add blocked.
  Pillar with < 50% of its weight available → "insufficient data".
- Banded, not peer percentiles: decks give absolute zones; 5 firms make percentiles jumpy; CCD back-test needs
  an absolute scale. Peer view lives in anomaly z-scores and alerts.
- **Knock-outs (→ Exit):** K1 M > −2.22 and C ≥ 4; K2 Ohlson P > 0.5, or Z < 1.81 with F ≤ 3;
  K3 auditor resignation or qualified/adverse/disclaimer opinion; K4 CFO < 0 two years running + net debt
  rising + not Introduction stage.
  **Amended 6 Dec 2026 after the first live run (OURS, config switches):** K2's Ohlson leg counts only if
  Altman Z < 2.99 (`K2_REQUIRE_ALTMAN_CONFIRM`); K4's Introduction exemption applies only if PAT ≤ 0
  (`K4_INTRO_EXEMPT_ONLY_IF_LOSS`). Beneish AQI "securities" = non-current investments only.
- **Action:** ETS ≥ 70 and Cash-Verified P/E ≤ 1.2× peer median → Add; ETS ≥ 70 and > 1.2× or n.m. → Hold half;
  50–69 → Hold half; < 50 → Exit.
- **Cash-Verified P/E (beyond course)** = mcap / [PAT × min(1, ΣCFO3y/ΣPAT3y)]; n.m. if ΣCFO3y ≤ 0.

### Validation plan
| # | Test | Status |
| --- | --- | --- |
| V1 | Formula fidelity on deck examples (Ohlson T 0.564, P 63.7%, T=−3 → 4.74%; Apex CCE 20%, OCF ratio 0.10, WC days 73, DIR 116; Pharma CF accrual −1.6% vs 11.0%) | ✅ `test_run.py --deck-check` (all pass) |
| V2 | CCD back-test FY16–FY19 from stored CSV; pass if FY18 ETS < 50 or knock-out, or ETS falls ≥ 15 pts FY16→FY18; report lead time | ✅ CSV filled from the FY15–FY19 annual reports (242 figures, page refs). Result 6 Dec 2026: ETS FY16 63 → FY18 59 → FY19 53; K2 knock-out FY15, FY16, FY18, FY19 → **PASS**; first listed-year flag FY16, ~38 months before Jul 2019; flagged by FY18 under 100% of 1,017 weight sets. User spot-check of 10 rows pending |
| V3 | Kaynes point-in-time: FY25 data, price as of 28 Nov 2025, results lag 60 days | ✅ `validation.point_in_time` (needs live data; FY25 as first published = DATA NEEDED) |
| V4 | False-positive check: peers' ETS FY24–FY26 | ✅ `validation.false_positive_table` (sheet FalsePositive; Methodology tab). Live: 7 of 25 firm-years Exit |
| V5 | Weight sensitivity: equal, ±10pp, drop-one, 1,000 Dirichlet draws; pass if Kaynes action unchanged ≥ 80% and CCD flagged by FY18 | ✅ `validation.weight_sensitivity` |
| V6 | Threshold sensitivity: OURS cut-offs ±20% | ✅ `validation.threshold_sensitivity` |
| V7 | Redundancy: metric correlation matrix, review |r| > 0.8 | ✅ `validation.redundancy` (sheets Redundancy, Redundancy_pairs). Sloan vs CFO/EBITDA r −0.96 (same pillar, disclosed; weights not changed) |

## 4. Alerts A1–A12 ✅ (`alerts.py`; thresholds in `config.ALERT`)
A1 PAT up & CFO down 2 yrs (High; Critical if latest CFO < 0) · A2 revenue up & DSO up > 20% (High) ·
A3 M > −2.22 and (Sloan > 10% or C ≥ 4) (Critical) · A4 CFO < 0 and net debt up, show runway (Critical) ·
A5 pledge > 25% of promoter holding or +5pp QoQ (High; Critical if both) · A6 DIO up > 20% and inventory growth
> revenue growth (High) · A7 TA growth > 10% and ROIIC < pre-tax cost of debt (High) · A8 revenue growth > SGR
+ 15pp and debt growing faster than revenue (High) · A9 other income > 20% of PBT or unusual > 10% (Watch/High) ·
A10 P/OCF > P/E and P/E above peer median (High) · A11 Z < 1.81 or O-prob > 0.5 (Critical) · A12 NSE
announcement keywords (Critical for auditor resignation / modified opinion; High for restatement, EoM etc.).
Benford is a pointer in "What needs investigation", not an alert.

## 5. AI modules
| Module | Spec | Built |
| --- | --- | --- |
| AI-1 Anomaly engine | robust z vs peer median and own trend; optional Isolation Forest; leave-one-peer-out | ✅ z-score (|z| > 2, SD floors) + leave-one-peer-out persistence (`leave_one_out` k/m) + Isolation Forest (scikit-learn, beyond course; rank and drivers in AI tab and JSON pack) |
| AI-2 Signal linker / case matcher | flag-vector overlap with deck cases (Kore Digital, Dhenu, CCD, ZEEL, Wirecard), fraud triangle | ✅ `cases.py` (Python, not the LLM; untestable items DATA NEEDED); AI tab, JSON pack, sheet Case_match |
| AI-3 Stakeholder memo | fixed schema; number verifier blocks any unmatched figure; regenerate once; logged | ✅ `ai_layer.write_memo` (Gemini free tier, Flash models only, 429 → next free model) ⚠️ not yet run with a real key |
| AI-4 Q&A | grounded in JSON pack, DATA NEEDED for gaps; 20-question test set | ✅ built (Gemini free tier); `qa_checks.py` has the 20 known-answer questions. ⚠️ Not yet run with a real key |
| AI-5 What-if | code recomputes, model narrates | ✅ debtor days, interest rate, EBITDA margin sliders (Python only, no narration call) |
| AI-6 Filing reader (optional) | extract auditor/opinion/RPT from PDFs with quoted snippets | ❌ not built (optional). Free design if wanted later: read the auditor's report / RPT note from the NSE results PDF, Gemini extracts with verbatim quotes, Python checks each quote exists in the PDF text. Needs the key to test |

## 6. Wireframe ✅ (implemented in `app.py`)
Header with data-as-of; five-question strip; Q1 facts line; Q2 KPI tiles with sparklines + peer rank; Q3 ETS
gauge + pillar bars + peer quadrant (x = Cash-Verified P/E, y = ETS) + alerts; Q4 anomalies + Benford pointer
+ verification checklist; Q5 verdict card (action, reasons, knock-outs, what changes the call, checks next
quarter). Tabs: Dashboard, AI Analyst, Back-test (stored history), Methodology, Data & sources. Warm palette,
no navy, colour never the only cue.

## 7. Live data map ✅ (see `standardise.SCHEMA` and `docs/REAL_DATA_FINDINGS.md`)
yfinance annual/quarterly statements, 10y history, fast_info, info; NSE shareholding/pledge/announcements;
World Bank deflator. Fallback rules per field are in `standardise._derive` and each fallback is labelled in
the provenance (code D = derived, A = assumed). Not live: audit opinion, RPT size, forward EPS, cost of equity,
quarterly CF, Kaynes FY25 as first published, CCD FY14–FY19 (stored CSV).
