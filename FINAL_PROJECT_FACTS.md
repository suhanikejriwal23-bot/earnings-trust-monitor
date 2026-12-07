# FINAL PROJECT FACTS: Earnings Trust Monitor

For the report and the PPT. State as of 6 December 2026. Statement figures are FY26 (April 2025 to March 2026), consolidated, ₹ crore, from Yahoo Finance.
Prices are the close of 4 December 2026 and are delayed. Deck references look like "S7-8" (Session 7–8).

**Before you quote a number:** live figures move with the share price. Rebuild the Excel file on submission day and use that copy.

## 1. The product in five lines

- A live Streamlit dashboard that tests whether reported profit can be trusted.
- User: portfolio manager at an Indian mid/small-cap mutual fund. Decision: **Add / Hold at half weight / Exit**.
- Any of **2,649 NSE main-board companies** can be searched and opened. Data is fetched only when a company is opened.
- **Two levels of answer.** Five EMS companies get the validated Earnings Trust Score (ETS) and an action. Every other company gets sector
  analysis and is marked **Not rated**.
- Cost: ₹0. Python computes every number. The AI (Google Gemini, free tier) only reads, links and writes.

## 2. Headline findings (EMS case study, FY26)

| Company | ETS | Action | Why |
|---|---|---|---|
| **Kaynes** (focal) | **39** | **Exit** | K1: M-score −0.70 (cut-off −2.22) with C-score 5 of 6. K4: negative operating cash two years running, net debt up |
| Dixon | 73 | Add | ETS at least 70; Cash-Verified P/E 0.33x the peer median |
| Syrma SGS | 64 | Hold at half weight | ETS between 50 and 69 |
| Amber | 53 | Exit | K1 (M −1.89, C 6) and K2 (Ohlson 0.529 with Altman Z 2.93) |
| Avalon | 61 | Exit | K1 (M −2.11, C 4) |

**Kaynes in numbers:**

| Item | FY26 | Reading |
|---|---|---|
| Revenue / PAT / operating cash flow | 3,626 / 364 / **−600** | Profit is not turning into cash |
| Revenue growth | 33.2% | Growth is real on paper |
| Cash conversion (CFO / EBITDA) | −82.7% | Course "concern" zone is below 40% (S3-4) |
| CFO / PAT, three years | −0.71x | Should be at least 1.0x (S11-12) |
| Sloan ratio | 16.7% | Course "high" band, 10–20% (S7-8) |
| Debtor days | 154, up 77 days in a year | Sales not collected |
| ROIC against cost of debt | 11.8% against 12.6% | Earns less than it pays lenders |
| Piotroski F / Altman Z / Ohlson P | 4 / 7.88 / 10.5% | Not near bankruptcy: the problem is earnings quality, not solvency |
| P/E | 50.8x | Cash-Verified P/E is not meaningful (three-year cash flow is negative) |

Kaynes pillar scores: Cash backing 8, Manipulation signals 15, Value creation 28, Strength 77, Governance 94.
Alerts on: A1, A3, A4 (critical); A2, A7 (high); A9 (watch).

## 3. Financial methodology

**Earnings Trust Score (0–100), original to this project:**

| Pillar | Weight | Metrics |
|---|---|---|
| P1 Cash backing | 25 | Sloan, cash-flow accrual, CFO/EBITDA, CFO/PAT 3 years |
| P2 Manipulation signals | 25 | Beneish M, Montier C, receivables index, Benford |
| P3 Value creation and self-funding | 15 | ROIIC, ROIC against cost of debt, growth against sustainable growth |
| P4 Strength and distress | 20 | Piotroski F, Altman Z, Ohlson |
| P5 Governance and promoter behaviour | 15 | Pledge %, pledge change, promoter holding change, audit and disclosure events |

**Action rule.** Any knock-out means Exit. Otherwise ETS ≥ 70 with Cash-Verified P/E at most 1.2x the peer median = Add; ETS 50–69, or ≥ 70 but expensive
= Hold at half weight; below 50 = Exit. Data coverage under 70% blocks Add.

**Knock-outs.** K1: M > −2.22 and C ≥ 4. K2: Ohlson P > 0.5 confirmed by Altman Z < 2.99, or Z < 1.81 with F ≤ 3. K3: auditor resignation or modified opinion.
K4: negative operating cash two years running with rising net debt.

**Original metric: Cash-Verified P/E** = market cap ÷ [PAT × min(1, 3-year CFO ÷ 3-year PAT)]. Beyond course.

**Twelve alerts (A1–A12)**, each with evidence and "verify next".

## 4. Forensic and distress models

| Model | Source | Used for |
|---|---|---|
| Beneish M (8 variables, cut-off −2.22) | S7-8 | All non-financial sectors |
| Montier C (0–6) | S7-8 | All non-financial sectors |
| Piotroski F (0–9) | S7-8 | All non-financial sectors |
| Altman Z (listed manufacturing) | S7-8 | 11 of 16 sectors, 6 of them with a caution or adjustment |
| Altman Z'' (non-manufacturing / emerging market) | S7-8 | All non-financial sectors |
| Ohlson O | S9-10 | All non-financial sectors, with adjustment or caution |
| Sloan and accrual ratios | S7-8 | All non-financial sectors |
| Benford's law | S9-10 | All companies; pointer only |
| Zmijewski, naive distance to default | beyond course | Non-financial; display only |

**Not implemented:** bank Z-score, RBI PCA check, IRDAI solvency check, CAMELS view. They need regulatory data that no free source in the app carries.

## 5. Sector coverage

The methodology registry holds 16 sectors, 174 metrics and 13 models. **47 metrics can be computed** from free statement data, and 8 of the 13 models are in use.

| Sector | Computable metrics (maximum) | Example tested |
|---|---|---|
| Electronics manufacturing | 41 | Kaynes and four peers |
| Automobile | 41 | Maruti Suzuki |
| Pharmaceuticals | 41 | Sun Pharma |
| FMCG | 40 | Nestlé India |
| IT services | 34 | Infosys |
| Metals and mining | 40 | Tata Steel |
| Oil and gas | 41 | Reliance |
| Cement / infrastructure / retail and consumer | 40 / 41 / 40 | Not individually checked |
| Power / telecom / real estate | 36 / 37 / 32 | NTPC, Airtel, DLF |
| Banking | 13 | HDFC Bank |
| NBFC | 12 | Bajaj Finance |
| Insurance | 7 | LIC |

- A company outside the 16 sectors gets the metrics common to all non-financial sectors.
- Sector comes from Yahoo's industry label, so classification confidence is **low** and the app says so. Reliance is an analyst override (oil and gas).
- Seven red-flag tests run on non-financial companies. The result is a **count, not a score**.
- Sector KPIs that free data does not carry (NPA, CASA, CRAR, solvency, volumes, attrition) are listed as **DATA NEEDED**.
- **Why ETS was not extended:** its cut-offs were set and tested on EMS only. Using them on a bank or an IT firm could not be defended.

## 6. Validation

**Café Coffee Day back-test** (242 figures from FY15–FY19 annual reports, page-referenced; the only stored data):

| Year | ETS | Knock-out | Altman Z | Ohlson P | Promoter pledge |
|---|---|---|---|---|---|
| FY15 | 75 | K2 | n/a (unlisted) | 90.7% | n/a |
| FY16 | 63 | K2 | 1.23 | 55.1% | 0% |
| FY17 | 61 | none | 1.21 | 49.2% | 58.2% |
| FY18 | 59 | K2 | 1.34 | 60.1% | 60.0% |
| FY19 | 53 | K2 | 1.05 | 71.5% | 72.3% |

- **Passed.** FY18 carries a knock-out. First flag usable by a listed investor: FY16, about **38 months** before the July 2019 collapse.
- Flagged by FY18 under 100% of 1,017 weight sets (the knock-out decides it, not the weights).
- **Say this plainly in the report:** the pass came from the distress knock-out and rising pledge. ETS alone stayed above 50 every year, and the
  accrual tests (Sloan, Beneish) stayed clean. Cash left through related-party loans, which those tests do not see.
- The user's 10-row spot-check of the extracted figures is still pending.

**Point-in-time test, 28 November 2025** (before the Kotak note): Kaynes was already Exit (K1, ETS 45) at ₹5,490. It closed at ₹2,747 on 4 December 2026,
down 50%. Caveat: the tool also said Exit on Dixon and Avalon that day, and Yahoo statements include later restatements. One outcome is not proof.

**Other checks:**

| Check | Result |
|---|---|
| False positives | 7 of 25 EMS firm-years flagged Exit: the tool separates firms |
| Weight sensitivity (1,000 random sets) | Same action: Kaynes, Amber, Avalon 100%; Syrma 98%; **Dixon 79%, just under our own 80% test** |
| Redundancy | Sloan and CFO/EBITDA overlap (r = −0.96, n = 15). Disclosed; weights not changed |

## 7. AI integration

- **Analyst memo, question-and-answer chat, and auditor's-report reader** (Gemini free tier, Flash models only).
- **Grounding:** the model sees one JSON pack for the selected company and sector. It may not use outside knowledge or change the decision.
- **Number verifier:** every number in a reply must exist in the pack. One automatic rewrite, then a visible warning. It proves the number exists in the pack, not that it is attached to the right metric.
- **20-question test:** 40 of 40 checks passed (run before Stages 6–8, on Kaynes). Later live checks on Bajaj Finance and Sun Pharma also verified.
- **Python, not the AI:** anomaly detection, Isolation Forest (beyond course), and matching to five course cases.
- **Example of the check working:** in Kaynes' Q2 FY27 filing the model read the auditor's review conclusion as unmodified. Python's own reading found it
  **qualified** and showed the conflict. This does not feed the score.
- Replies are cached 24 hours; quota errors move to the next free model; every call is logged to `logs/ai_calls.jsonl`.

## 8. Dashboard pages

Overview (answers the brief's five questions), Company explorer, Market data, Financial analysis, Forensic analysis, Peer comparison, Scenario analysis,
Historical backtesting, AI analyst, Export centre, Methodology, Data sources (uploads, prices, what is on or off).

- **Peers:** EMS five are fixed. Others get the four nearest by market cap in the same Yahoo industry; the user can change them.
- **Scenario example:** raising Dixon's debtor days from 49 to 140 takes ETS from 73 to 43 and the action from Add to Exit.
- **Excel export:** raw data, standardised statements, every calculation with a live check formula, sources, validation sheets, sector sheets.
- **Refresh:** prices every 15 minutes, statements every 6 hours, or by button.

## 9. Test results

| Test | Result |
|---|---|
| EMS and back-test regression (before Stage 6 against now, same data) | 1,398 of 1,398 values identical |
| Deck worked examples | All 20 pass |
| Offline, missing-data and dashboard-against-Excel checks | 6/6, 11/11, 11/11 |
| All 11 pages on 14 companies | No errors |
| Excel formulas recalculated in Excel | Case study 773 match, Sun Pharma 592 match, 0 mismatches |
| Search and company switching in a real browser | Works |
| Online mode: 12 pages on 10 companies, clean copy, no Yahoo or NSE | 120 of 120 loads, no errors |
| Stored annual-report numbers against their PDF page | 1,108 of 1,108 found |

## 10. Limitations

1. **About 45 of 2,649 companies were opened in testing**, 37 of them in online mode. Do not claim that all were tested.
2. Yahoo gives four to five years. Some figures conflict with each other: the app warns on HDFC Bank (P/B 1.63x against Yahoo's own 2.18x), LIC, Nestlé and IndiGo.
3. Prices are delayed. Infosys is reported in US dollars by Yahoo and translated to rupees.
4. Bank, NBFC and insurance analysis is thin: no asset-quality or capital data.
5. Back-test is one company, chosen with hindsight. EMS panel is five firms.
6. K2 and K4 were refined after the first live run. Band cut-offs marked OURS are design choices.
7. The course's cash-flow accrual example and formula differ in sign; the formula's sign is used. Ohlson is sensitive to units.
8. Missing: Kaynes DSCR principal FY24–FY26, Kaynes FY23 dividends, CCD FY14 audit opinion.
9. SME stocks are left out. Online, 133 companies are ready. Others are looked up when opened, but many fail (section 11).

## 11. The online version (7 December 2026)

Full detail: docs/IMPLEMENTATION_REPORT.md.

- **133 companies are ready online**: 29 from annual reports read earlier, 2 from SEC filings (Infosys, Dr. Reddy's) and **102 retrieved automatically** (12,629 figures). 2,649 can be searched.
- **Any other company is looked up when opened.** On the live site, 6 of 18 randomly chosen companies, mostly small, succeeded, in 11 to 26 seconds. Of 213 mostly large companies tried, 102 succeeded.
- **Accuracy of the automatic figures**, compared with Yahoo on your computer (102 companies, two years, within 3%): total assets 191 of 191, operating cash flow 191 of 191, net profit 189 of 191,
  revenue 134 of 192. Most revenue gaps look like definitions, such as excise duty or subsidy; not every one was checked.
- **Finding:** Reliance Power's FY26 consolidated audit opinion is **qualified** (PDF p. 184).
- **3,416 stored figures from 44 reports**, each with document and page. A parser reads them by rule and rejects a report that fails its accounting tests.
- **No automatic prices online.** Public display of exchange prices needs a licence. A visitor can add a dated price.
- **37 companies tested in online mode, 0 with errors**; 31 have accounts.
- **Annual reports confirm Yahoo** on the case study: Kaynes' Sloan 16.7%, debtor days 154, M-score -0.70 and Altman Z 7.88 come out the same from both.
- **Finding from the annual report:** Amber's FY26 consolidated audit opinion is **qualified** (one subsidiary and one step-down joint venture not audited; PDF p. 424). That is knock-out K3,
  so Amber is Exit on three knock-outs. The local NSE scan did not show it as K3.
- **Finding:** Dixon's FY26 audit report has an **emphasis of matter** on ₹1,110 crore of PLI incentive income awaiting approval (PDF p. 336). The opinion itself is unmodified.
- **Online scores differ from section 2:** Kaynes 25 Exit, **Dixon 67 Hold (73 Add in section 2)**, Syrma 57 Hold, Amber 46 Exit, Avalon 51 Exit. Reasons are in DEPLOYMENT.md. Say which version you are quoting.
- **Experimental quality score** for other non-financial sectors. Not validated: rank correlation with next-year CFO/PAT is +0.33 on 31 company-years. Never present it as the Earnings Trust Score.
- **Banks:** for example HDFC Bank FY26 gross NPA 1.15%, NIM 3.34%, CRAR 19.71%, CASA 34.1% (standalone, from its annual report).

## 12. Wording to avoid

| Do not say | Say |
|---|---|
| "Real-time prices" | "Delayed prices, refreshed every 15 minutes" |
| "Covers all NSE companies" | "2,649 companies searchable; 133 ready; others fetched where the annual report can be found and verified" |
| "Kaynes is committing fraud" | "Kaynes shows signals that need verification" |
| "ETS works for every sector" | "ETS is validated for EMS; other sectors get sector analysis" |
| "174 metrics and 13 models implemented" | "47 metrics and 8 models in use, chosen from a 174-metric, 13-model registry" |
| "The score predicted the Coffee Day collapse" | "The distress knock-out flagged Coffee Day about 38 months earlier" |
