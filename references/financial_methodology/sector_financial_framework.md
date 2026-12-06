# Earnings Trust Monitor: Sector-Specific Financial and Forensic Analysis Framework

**Scope:** NSE-listed companies in 16 sectors. **Version:** 1.0.0 (6 December 2026).
**Companion files:** `sector_metric_registry.json` (machine-readable registry), `forensic_model_applicability.csv`, `sector_data_requirements.csv`, `financial_methodology_references.md`, `INTEGRATION_GUIDE.md`.

---

## 0. How to read this framework

This document describes the method in words. The JSON registry holds the same content in machine-readable form, and every metric, model and red-flag identifier in `code font` has an entry there. All of the files were generated from one source, so formulas, applicability codes and data requirements match across them.

### 0.1 Evidence levels

Every metric, model and rule is labelled so that published methods are kept apart from rules proposed for this application:

| Label | Meaning | How the app should present it |
|---|---|---|
| **established academic** | Defined and tested in peer-reviewed research (e.g. Altman, Beneish, Ohlson, Piotroski, Sloan accruals, bank Z-score). | Use the published formula exactly. Never re-weight it. Show any published cut-off together with its sample caveat. |
| **standard definition** | A textbook or CFA-curriculum ratio, such as ROE, DSO or net debt/EBITDA. | No universal "good" value exists. Interpret it against the company's own history and its sector peers. |
| **regulatory definition** | Defined, and sometimes given a threshold, by RBI, IRDAI, SEBI or an Ind AS standard. | Thresholds are shown with their source and must be re-checked before each release. |
| **industry convention** | An operating KPI from company disclosures or rating practice (GRM, ARPU, EBITDA/tonne, VNB margin). | Definitions vary between companies, so compare only like-for-like. |
| **practitioner method** | Published by a practitioner rather than peer-reviewed (Montier C-Score). | Treat it as a screen, not as evidence. |
| **proposed rule** | An analytical rule proposed by this framework, such as wholesale-vs-retail gap or implied yield on cash. | Label it "proposed" in the UI. Calibrate it before use and do not cite it as an academic result. |

### 0.2 Threshold policy (no invented thresholds)

The framework sets **no universal numeric benchmark** for any ratio. Every metric uses one of four threshold policies:

1. **None / peer-relative.** The value is ranked against the company's own history and its same-sector NSE peers. The analyst chooses the percentile used for flagging and records it.
2. **Directional rule.** Only the sign or direction matters, e.g. "receivables grew faster than revenue".
3. **Regulatory.** The value comes from a regulator and is stored with its citation. Examples are the RBI PCA risk thresholds for banks and NBFCs and the IRDAI 150% solvency control level.
4. **Published model cut-off.** The cut-off is shown exactly as the original paper published it, e.g. Altman 1.81/2.99 or Beneish −1.78, together with a statement that it was calibrated on a historical, non-Indian sample.

The framework defines **no composite score and no weights**. Red flags are evidence for an analyst to review. They are not added together.

### 0.3 Applicability symbols

| Symbol | Metrics | Models |
|---|---|---|
| ● / `core` | Always compute and display for the sector | `applicable`: compute with standard caveats |
| ○ / `supplementary` | Compute where data exist; secondary display | `applicable_with_adjustment` (A\*): compute only after the stated adjustment; label the output as adjusted |
| ◐ / `conditional` | Compute only when a condition holds (sub-type, disclosure, peer sample) | `interpret_with_caution` (C): research and context only; never a headline flag |
| – / `not_applicable` | Do not compute; show the reason | `not_applicable`: suppress, with the reason shown |

Sector column order in all matrices: **E** Electronics mfg · **A** Automobile · **P** Pharma · **F** FMCG · **I** IT services · **M** Metals & mining · **C** Cement · **O** Oil & gas · **W** Power & utilities · **X** Infrastructure · **L** Real estate · **T** Telecom · **B** Banking · **N** NBFCs · **Q** Insurance · **D** Retail & consumer discretionary.

---

## Part A. Cross-sector foundations

### A1. Indian reporting features that change interpretation

These features apply to every sector chapter. Most of the errors that come from applying US-calibrated models to Indian data trace back to one of them.

1. **Different accounting frameworks across the financial sector.**
   - Listed non-financial companies and NBFCs report under Ind AS.
   - Scheduled commercial banks still report in RBI formats, because RBI deferred Ind AS for banks "till further notice" in March 2019 (`rbi_indas_deferral2019`). RBI's ECL provisioning Directions for commercial banks take effect on **1 April 2027** (`rbi_ecl2026`).
   - Insurers begin Ind AS-based reporting (Ind AS 117/109) from **1 April 2026**, with a 12-month relief period and parallel reporting for up to two years (`irdai_indas2026`).

   Bank, NBFC and insurer figures are therefore not comparable with each other on accounting ratios. Each financial sub-sector needs its own template.
2. **The P&L classifies expenses by nature (Schedule III), not by function.** Indian P&Ls show materials consumed, purchases of stock-in-trade, changes in inventories, employee benefits, finance costs, D&A and "other expenses". They do **not** show cost of goods sold or SG&A. As a result:
   - "Gross margin" is materials-based and is not comparable with a US GAAP gross margin.
   - Beneish GMI and SGAI and Piotroski ΔMARGIN need documented proxies.
   - Values that Yahoo shows as "Cost Of Revenue" or "SG&A" for NSE tickers may be derived by Yahoo and must be checked against the filed results.
3. **Other income and exceptional items are separate lines.** Decide once whether EBIT and EBITDA include other income (the recommended default is to exclude it), and keep that choice for every company.
4. **Companies file both consolidated and standalone statements.** The default is consolidated. Use standalone figures, or strip out the segment, where a consolidated captive finance or insurance subsidiary would distort an industrial company's ratios.
5. **Reporting frequency is uneven (SEBI LODR).** Quarterly results contain the P&L. The balance sheet (statement of assets and liabilities) and the cash flow statement are filed half-yearly. Quarterly balance-sheet metrics are therefore unavailable for two quarters of each year, so use annual or half-yearly figures for balance-sheet ratios.
6. **Fiscal years end on 31 March for most companies.** Market-value inputs (Altman X4, book-to-market, distance to default) must use the price at the fiscal year-end, not today's market cap.
7. **Accounting transitions break year-on-year indexes.**
   - Ind AS first-time adoption was phased from FY2016-17.
   - Ind AS 116 (leases) applies from FY2019-20 and moved rent out of EBITDA.
   - Ind AS 115 (revenue) applies from FY2018-19 and moved many real-estate developers to completion-based recognition.
   - Mergers and demergers restate prior periods.

   Year-on-year indexes (Beneish, Piotroski, Montier) must not straddle such a break without restated comparatives.
8. **Ownership structure.** Promoter control, related-party transactions, promoter share pledges and state ownership (PSUs) are central to Indian forensic analysis. Implicit sovereign support for PSUs weakens the link between accounting distress scores and actual default.
9. **Units.** Filings report in ₹ crore or lakh. Normalise everything to absolute rupees on ingestion, and check the units yfinance returns for each ticker.

### A2. Universal ratio library (non-financial companies)

Exact formulas for all 174 registry metrics are listed in **Appendix E**. The core universal set is below. `avg(x)` means (x<sub>t</sub> + x<sub>t−1</sub>)/2.

| ID | Formula | Notes |
|---|---|---|
| `revenue_growth_yoy` | (Rev<sub>t</sub> − Rev<sub>t−1</sub>) / \|Rev<sub>t−1</sub>\| | Not meaningful for real estate (completion accounting). |
| `ebitda_margin` | EBITDA / Revenue | Post-Ind AS 116 by construction. |
| `roe` | PAT / avg(Equity) | Suppressed if avg equity ≤ 0. |
| `roce` | EBIT / avg(Total assets − Current liabilities) | Store the capital-employed definition used. |
| `asset_turnover` | Revenue / avg(Total assets) | |
| `dso` | avg(Trade receivables) / Revenue × 365 | |
| `dio` | avg(Inventory) / COGS × 365 | COGS is the materials-based proxy. |
| `dpo` | avg(Trade payables) / COGS × 365 | |
| `cash_conversion_cycle` | DSO + DIO − DPO | |
| `current_ratio` | Current assets / Current liabilities | |
| `debt_to_equity` | Total borrowings / Equity | Leases kept separate. |
| `net_debt_to_ebitda` | (Borrowings − Cash − Current investments) / EBITDA | Suppressed if EBITDA ≤ 0. |
| `interest_coverage` | EBIT / Finance costs | |
| `cfo_to_ebitda` | CFO / EBITDA | |
| `cfo_to_net_income` | CFO / PAT | Suppressed if PAT ≤ 0. |
| `free_cash_flow` | CFO − \|Capex\| | |
| `capex_to_depreciation` | \|Capex\| / D&A | |

### A3. Earnings-quality toolkit

| ID | Formula | Basis |
|---|---|---|
| `accruals_cf_based` | (NI from continuing ops − CFO) / avg(Total assets) | Sloan (1996). Cash-flow form per Hribar & Collins (2002). |
| `accruals_bs_sloan` | [(ΔCA − ΔCash) − (ΔCL − ΔCurrent borrowings − ΔTax payable) − Dep] / avg(TA) | Sloan (1996). Use only as a cross-check. |
| `discretionary_accruals_mjones` | Residual from the cross-sectional modified Jones model per sector-year | Jones (1991); Dechow, Sloan & Sweeney (1995). Conditional on peer sample size. |
| `receivables_vs_revenue_growth` | g(Receivables) − g(Revenue) | Proposed directional form of Beneish DSRI. |
| `inventory_vs_cogs_growth` | g(Inventory) − g(COGS) | Proposed. |
| `depreciation_to_gross_ppe` | Dep / Gross block | Beneish DEPI and Montier C5 logic. |
| `other_income_to_pbt` | Other income / PBT | Standard. |
| `exceptional_items_to_pbt` | \|Exceptional\| / \|PBT\| plus a count of years with exceptional items | Proposed. |
| `capitalised_borrowing_cost_ratio` | Capitalised borrowing cost / (P&L finance cost + capitalised) | Proposed. Ind AS 23 context. |
| `implied_yield_on_cash` | Other income / avg(Cash + Current investments) | Proposed plausibility check (cf. Satyam). |

Dechow–Dichev (2002) accrual quality needs long firm-level time series (rolling regressions of working-capital accruals on past, current and future CFO). It is **not computed** in the zero-cost setting because yfinance provides only about four annual periods. It is cited only as the reference concept.

### A4. Forensic and distress models: exact specifications

All coefficients below are as published. **Do not re-estimate or re-weight them inside the app.** Re-estimation on Indian data is a legitimate research extension, but it must be presented as a new model.

#### A4.1 Altman Z-Score (1968), for public manufacturers (`altman_z_1968`)

Z = 1.2·X1 + 1.4·X2 + 3.3·X3 + 0.6·X4 + 1.0·X5

| Variable | Definition |
|---|---|
| X1 | Working capital / Total assets |
| X2 | Retained earnings / Total assets |
| X3 | EBIT / Total assets |
| X4 | Market value of equity at FY-end / Book total liabilities |
| X5 | Sales / Total assets |

- **Published zones:** safe Z > 2.99, grey 1.81–2.99, distress Z < 1.81 (Altman 1968, restated in Altman 2002). These were calibrated on US manufacturers from the 1946–65 bankruptcy sample.
- **Indian adaptation of X2:** use retained earnings (surplus in P&L), plus general reserve only if documented. Never include securities premium or OCI reserves.

#### A4.2 Altman Z''-Score, for non-manufacturers and emerging markets (`altman_z_double_prime`)

Z'' = 6.56·X1 + 3.26·X2 + 6.72·X3 + 1.05·X4

Here X4 = book equity / total liabilities.

- **Zones:** safe > 2.60, grey 1.10–2.60, distress < 1.10.
- **EM score:** Altman's (2005) emerging-market model adds a constant of 3.25, so the boundaries become 4.35 and 5.85. It then makes qualitative adjustments for currency, industry and competitive position, which the app does not automate.
- **Evidence:** Altman et al. (2017) tested Z'' internationally. They found it works reasonably well but that country-specific re-estimation improves accuracy.
- **Role here:** Z'' is the preferred Altman variant for IT, telecom, retail and other non-manufacturers.

#### A4.3 Beneish M-Score, 8-variable (`beneish_m_8`)

M = −4.84 + 0.920·DSRI + 0.528·GMI + 0.404·AQI + 0.892·SGI + 0.115·DEPI − 0.172·SGAI + 4.679·TATA − 0.327·LVGI

| Index | Definition |
|---|---|
| DSRI | (Rec<sub>t</sub>/Sales<sub>t</sub>) / (Rec<sub>t−1</sub>/Sales<sub>t−1</sub>) |
| GMI | GM<sub>t−1</sub> / GM<sub>t</sub> |
| AQI | [1 − (CA<sub>t</sub> + PPE<sub>t</sub>)/TA<sub>t</sub>] / [1 − (CA<sub>t−1</sub> + PPE<sub>t−1</sub>)/TA<sub>t−1</sub>] |
| SGI | Sales<sub>t</sub> / Sales<sub>t−1</sub> |
| DEPI | [Dep<sub>t−1</sub>/(Dep<sub>t−1</sub> + PPE<sub>t−1</sub>)] / [Dep<sub>t</sub>/(Dep<sub>t</sub> + PPE<sub>t</sub>)] |
| SGAI | (SGA<sub>t</sub>/Sales<sub>t</sub>) / (SGA<sub>t−1</sub>/Sales<sub>t−1</sub>) |
| TATA | (Income from continuing operations<sub>t</sub> − CFO<sub>t</sub>) / TA<sub>t</sub> |
| LVGI | [(CL<sub>t</sub> + LTD<sub>t</sub>)/TA<sub>t</sub>] / [(CL<sub>t−1</sub> + LTD<sub>t−1</sub>)/TA<sub>t−1</sub>] |

- **Flag:** M > −1.78 (Beneish 1999; Beneish's 2023 presentation, which uses Satyam as an Indian example). It identifies firms for review. It does not prove manipulation.
- **The −2.22 cut-off is not used.** It appears in practitioner sources for a 5-variable variant, but this framework could not trace it to the peer-reviewed specification.
- **Indian adaptations:**
  - Use the materials-based COGS proxy.
  - For SGA, use a documented proxy, or set SGAI = 1 (neutral) and log the substitution.
  - If more than two indexes have to be neutralised, do not report M.
- **Indian evidence:** Bijay Sankar & Bhanawat (2024) applied the 8-variable model to BSE 100 firms.

#### A4.4 Ohlson O-Score, 1980 Model 1 (`ohlson_o_1980`)

O = −1.32 − 0.407·SIZE + 6.03·TLTA − 1.43·WCTA + 0.0757·CLCA − 1.72·OENEG − 2.37·NITA − 1.83·FUTL + 0.285·INTWO − 0.521·CHIN

P = e<sup>O</sup>/(1 + e<sup>O</sup>)

| Variable | Definition |
|---|---|
| SIZE | log(TA / GNP price-level index, 1968 = 100) |
| OENEG | 1 if TL > TA |
| FUTL | Funds from operations / TL (CFO used as the modern proxy) |
| INTWO | 1 if NI < 0 in both of the last two years |
| CHIN | (NI<sub>t</sub> − NI<sub>t−1</sub>) / (\|NI<sub>t</sub>\| + \|NI<sub>t−1</sub>\|) |

- **Sample:** US industrial firms, 1970–76. Utilities, transportation and financial firms were excluded.
- **Why no probabilities are shown for Indian firms:** the SIZE term depends on currency, scale and a US price index. The app therefore uses O for **within-sector ranking and trend only** and does not display absolute probabilities.
- **No universal cut-off:** Ohlson did not propose one. P > 0.5 is only a practitioner convention.

#### A4.5 Piotroski F-Score (`piotroski_f`)

The score is the sum of nine binary signals (0–9):

- **Profitability:** ROA > 0, CFO > 0, ΔROA > 0, and CFO > ROA (the accrual signal). ROA and CFO are scaled by beginning-of-year total assets.
- **Leverage and liquidity:** fall in long-term debt / average total assets; rise in the current ratio; no equity issued.
- **Operating efficiency:** rise in gross margin; rise in asset turnover.

**Validity:** the score was validated only for high book-to-market (value) firms in 1976–96. The app shows each company's book-to-market quintile within its sector next to the score. For low book-to-market firms, Mohanram (2005) G-score is the tested analogue, and that is noted as a future extension. Firms without a meaningful gross margin (IT, telecom, EPC) get a **modified** F-score that uses ΔEBITDA margin, labelled as such.

#### A4.6 Montier C-Score (`montier_c`, practitioner method)

The score counts six binary warning signs:

| Signal | Condition |
|---|---|
| C1 | Widening gap between NI and CFO |
| C2 | Rising DSO |
| C3 | Rising days of inventory |
| C4 | Rising other current assets / revenue |
| C5 | Falling depreciation / gross PPE |
| C6 | High total asset growth |

- **C6 cut-off:** Montier's summarised paper gives no numeric cut-off for "high" asset growth. Screening vendors commonly use 10%. In this framework the cut-off is a configurable parameter (`asset_growth_cutoff`) that must be labelled as a practitioner convention. The academic support for treating asset growth as a negative signal is Cooper, Gulen & Schill (2008).
- **Undefined signals:** when a signal cannot be computed (e.g. no inventory in IT), report the score as k/n. Never impute a 0.

#### A4.7 Optional and market-based models

- **Zmijewski (1984) probit** (`zmijewski_1984`): X = −4.336 − 4.513·NI/TA + 5.679·TL/TA + 0.004·CA/CL. It is disabled by default because secondary sources disagree on the sign of the liquidity coefficient. Verify it against the original table before enabling.
- **Naive distance to default** (`naive_dd`, Bharath & Shumway 2008):

  DD = [ln((E+F)/F) + (r<sub>t−1</sub> − σ<sub>V</sub>²/2)·T] / (σ<sub>V</sub>√T)

  where σ<sub>V</sub> = E/(E+F)·σ<sub>E</sub> + F/(E+F)·(0.05 + 0.25·σ<sub>E</sub>), F = short-term debt + 0.5 × long-term debt, and T = 1. It needs only yfinance prices plus balance-sheet debt. Use it as a continuous ranking and trend measure.

#### A4.8 Financial-institution measures

- **Bank insolvency Z-score** (`bank_z_score`): Z = (ROA + Equity/Assets) / σ(ROA). Sources are Boyd & Graham (1986), Laeven & Levine (2009) and Lepetit & Strobel (2015). Following Lepetit & Strobel, use the current capital/asset ratio with moving moments of ROA. The window length is a documented research choice.
- **RBI PCA indicator checks** (`rbi_pca_bank_check`, `rbi_pca_nbfc_check`): compare the reported regulatory ratios with the risk thresholds stored on the metrics `crar`, `cet1_ratio`, `tier1_ratio`, `nnpa_ratio` and `basel_leverage_ratio`. A computed breach is an **indicator**. RBI decides on PCA using audited results and supervisory judgement.
- **IRDAI solvency check** (`irdai_solvency_check`): the solvency ratio against the 150% control level.
- **CAMELS dashboard** (`camels_dashboard`): CAMELS is used only as an organising structure. No composite rating is computed, because supervisory ratings rely on confidential information and examiner judgement.

### A5. Global "do not calculate" rules

Each metric in the registry carries machine-readable guard conditions (`do_not_calculate_when`). The following rules apply to all metrics:

| # | Do not calculate when... | Reason |
|---|---|---|
| G1 | The denominator is zero or negative (equity, EBITDA, PBT, revenue, capacity, etc.) | Report the components instead of a ratio. |
| G2 | The metric or model needs t−1 (or t−2) and those periods are missing, or a period pair straddles a framework change (see A1.7) without restated comparatives | Year-on-year comparison would be invalid. |
| G3 | The metric's applicability for the company's sector is `not_applicable` | Corporate models are never computed for banks, NBFCs or insurers. |
| G4 | An input was imputed rather than reported | Mark the output "estimated" and exclude it from model scores, unless the model specification allows neutral substitution (Beneish index = 1, which is logged). |
| G5 | Units or periods are inconsistent (quarterly flow with an annual stock, or a mix of standalone and consolidated) | Ratio is not meaningful. |
| G6 | The company is in its first two years after listing or a major restructuring | Comparatives are often not like-for-like. Flag the output as "insufficient history". |
| G7 | Peer-relative flags have too few same-sector peers | The analyst sets and documents the minimum peer count. |

### A6. Sector resolution

The app should map each company to one of the 16 sector IDs:

- Start from the NSE/BSE harmonised industry classification, which has four levels: 12 macro-economic sectors, 22 sectors, 59 industries and 197 basic industries (`nse_industry_class`).
- Store a manual override for conglomerates.
- Do not rely on Yahoo's `sector` field alone, because it follows a different (US-centric) taxonomy.

Mapping hints are stored per sector in the JSON (`nse_classification_hints`). The suggested NSE basic-industry names are hints and must be checked against the current NSE structure file.

**Conglomerates** (e.g. a group with refining, telecom and retail arms) should be analysed at segment level where segment data permit. Otherwise use the sector of the dominant segment by EBITDA, set `sector_confidence = low`, and suppress the sector-specific models.

---

## Part B. Sector chapters

Every chapter answers the ten questions in the same order. Tables marked *(generated)* are produced from the registry, so they always match the JSON and CSV files. ● marks a core metric, ○ supplementary and ◐ conditional.

---

## B1. Electronics manufacturing (`electronics_mfg`)

**Sub-types:** EMS/ODM contract manufacturers, component makers and own-brand consumer electronics. These businesses run on thin margins, carry heavy working capital and have concentrated customer bases. Since 2020 they have also relied on PLI incentives.

### 1. Important financial ratios and exact formulas
*(generated)* Core ratios. For financial institutions this includes the regulatory and asset-quality ratios; for other sectors, sector-specific ratios are listed under item 2.

| ID | Ratio | Exact formula | Evidence |
|---|---|---|---|
| `revenue_growth_yoy` | Revenue growth (YoY) | (Revenue_t - Revenue_t-1) / \|Revenue_t-1\| | standard |
| `gross_margin` | Gross margin (materials-based) | (Revenue - COGS) / Revenue, COGS = materials consumed + purchases of stock-in-trade + change in inventories | standard |
| `ebitda_margin` | EBITDA margin | EBITDA / Revenue | standard |
| `roe` | Return on equity | PAT / Average shareholders' equity | standard |
| `roce` | Return on capital employed | EBIT / Average capital employed; capital employed = Total assets - Current liabilities | standard |
| `asset_turnover` | Total asset turnover | Revenue / Average total assets | standard |
| `fixed_asset_turnover` | Fixed asset turnover | Revenue / Average net PPE | standard |
| `dso` | Days sales outstanding | Average trade receivables / Revenue x 365 | standard |
| `dio` | Days inventory outstanding | Average inventory / COGS x 365 | standard |
| `dpo` | Days payables outstanding | Average trade payables / COGS x 365 | standard |
| `cash_conversion_cycle` | Cash conversion cycle | DSO + DIO - DPO | standard |
| `debt_to_equity` | Debt to equity | Total borrowings / Shareholders' equity | standard |
| `net_debt_to_ebitda` | Net debt / EBITDA | (Total borrowings - Cash - Current investments) / EBITDA | standard |
| `interest_coverage` | Interest coverage (EBIT) | EBIT / Finance costs | standard |
| `cfo_to_ebitda` | Cash conversion (CFO / EBITDA) | CFO / EBITDA | standard |
| `free_cash_flow` | Free cash flow | CFO - Capex | standard |
| `capex_to_depreciation` | Capex / Depreciation | Capex / Depreciation & amortisation | standard |
| `capex_intensity` | Capex intensity | Capex / Revenue | standard |

Supplementary or conditional ratios (formulas in Appendix E): `ebit_margin`, `pat_margin`, `roa`, `roic`, `effective_tax_rate`, `operating_wc_to_revenue`, `current_ratio`, `quick_ratio`, `cash_ratio`, `debt_to_assets`, `lease_adj_net_debt_to_ebitda`, `ffo_to_debt`, `fcf_margin`, `dividend_payout`, `rnd_intensity`, `employee_cost_ratio`, `intangibles_to_assets`, `goodwill_to_equity`, `cwip_to_gross_block`, `dso_incl_unbilled`, `ebitda_margin_pre_ind_as_116`.

The core ratios are those that capture working-capital intensity: DSO, DIO, DPO and the cash conversion cycle. Next come asset turnover and ROCE, because EMS returns come from turnover rather than margin. Cash conversion (CFO/EBITDA) is the most important cross-check, since fast-growing EMS firms often report rising profits with negative CFO.

### 2. Industry-specific performance indicators
*(generated)*

| | ID | Indicator | Definition | Evidence |
|---|---|---|---|---|
| ● | `customer_concentration_top` | Top-customer revenue share | Revenue from top customer(s) / Revenue | industry |
| ○ | `order_book_to_revenue` | Order book / TTM revenue (book-to-bill cover) | Closing order book / Trailing-12-month revenue | industry |
| ○ | `export_share` | Export / overseas revenue share | Export revenue / Revenue | industry |
| ◐ | `capacity_utilisation` | Capacity utilisation | Production (or sales) volume / Installed capacity (time-weighted for additions) | industry |
| ◐ | `order_inflow_growth` | Order inflow growth | Order inflow_t / Order inflow_t-1 - 1 | industry |

### 3. Earnings-quality indicators
*(generated)*

| | ID | Indicator | Formula / test | Evidence |
|---|---|---|---|---|
| ● | `other_income_to_pbt` | Other income share of PBT | Other income / Profit before tax | standard |
| ● | `cfo_to_net_income` | CFO / PAT | CFO / Profit after tax | standard |
| ◐ | `contract_assets_to_revenue` | Contract assets (unbilled) / revenue | (Contract assets + Unbilled revenue) / Revenue | regulatory |
| ● | `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** |
| ● | `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** |
| ● | `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory |
| ● | `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory |
| ○ | `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory |
| ○ | `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry |
| ● | `accruals_cf_based` | Total accruals (cash-flow based) / avg assets | (Net income from continuing operations - CFO) / Average total assets | academic |
| ○ | `accruals_bs_sloan` | Total accruals (balance-sheet, Sloan 1996) | [(dCA - dCash) - (dCL - dCurrent borrowings - dTax payable) - Depreciation] / Average total assets | academic |
| ● | `receivables_vs_revenue_growth` | Receivables growth minus revenue growth | (Receivables_t / Receivables_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ● | `inventory_vs_cogs_growth` | Inventory growth minus COGS growth | (Inventory_t / Inventory_t-1 - 1) - (COGS_t / COGS_t-1 - 1) | **proposed** |
| ◐ | `unbilled_vs_revenue_growth` | Unbilled revenue growth minus revenue growth | (Contract assets_t / Contract assets_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ○ | `implied_yield_on_cash` | Implied yield on cash and investments | Other income / Average (Cash + Current investments + Non-current investments if disclosed) | **proposed** |
| ● | `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** |
| ○ | `capitalised_borrowing_cost_ratio` | Capitalised borrowing cost / total borrowing cost | Borrowing costs capitalised / (Finance costs in P&L + Borrowing costs capitalised) | **proposed** |
| ○ | `depreciation_to_gross_ppe` | Depreciation / gross PPE | Depreciation / Gross block | academic |
| ◐ | `discretionary_accruals_mjones` | Discretionary accruals (modified Jones) | Residual of TA/A_t-1 = a1(1/A_t-1) + a2((dREV - dREC)/A_t-1) + a3(PPE/A_t-1), with coefficients estimated cross-sectionally per sector-year (REV change uses dREV in estimation, dREV - dREC in prediction per Dechow et al. 1995) | academic |
| ● | `govt_incentive_to_ebitda` | Government incentives / EBITDA | PLI and other government incentive income / EBITDA | **proposed** |
| ● | `govt_incentive_receivable_to_income` | Incentive receivable / incentive income | Government incentives receivable / Incentive income recognised in the year | **proposed** |
| ○ | `warranty_provision_to_revenue` | Warranty provision charge / revenue | Warranty provision charged / Revenue | **proposed** |
| ○ | `rnd_capitalisation_ratio` | R&D capitalisation ratio | R&D capitalised / (R&D expensed + R&D capitalised) | **proposed** |
| ◐ | `royalty_to_revenue` | Royalty / technical fees to related party / revenue | Royalty paid / Revenue | industry |
| ○ | `incentive_receivable_to_revenue` | State incentive receivables / revenue | Government incentive receivable / Revenue | **proposed** |

The specific concern in this sector is the **share of EBITDA that comes from incentives**. Under Ind AS 20, PLI is recognised once there is reasonable assurance of compliance and receipt, which happens before any cash arrives. Track `govt_incentive_to_ebitda` together with `govt_incentive_receivable_to_income`.

### 4. Financial and forensic red flags
*(generated)* Sector-specific flags:

| ID | Flag | Test | Rule type | Evidence |
|---|---|---|---|---|
| `rf_ems_incentive_dependence` | Profits reliant on government incentives | govt_incentive_to_ebitda rising AND govt_incentive_receivable_to_income rising | directional | **proposed** |
| `rf_ems_gross_vs_net` | Change in principal/agent (gross vs net) presentation | Accounting-policy change or customer model shift between buy-sell and consignment/free-issue materials | disclosure | **proposed** |
| `rf_rnd_capitalisation_shift` | Rising R&D capitalisation | rnd_capitalisation_ratio increased | directional | **proposed** |

Cross-sector flags that also apply: `rf_profit_cash_divergence`, `rf_receivables_outpace_revenue`, `rf_inventory_build`, `rf_soft_assets_rising`, `rf_depreciation_rate_drop`, `rf_other_income_dependence`, `rf_recurring_exceptionals`, `rf_negative_fcf_with_growth`, `rf_capitalised_interest`, `rf_related_party_financing`, `rf_contingent_liabilities`, `rf_promoter_pledge`, `rf_audit_issues`, `rf_rating_downgrade`, `rf_beneish_flag`, `rf_altman_distress_zone`, `rf_montier_multiple`, `rf_supplier_finance`.

### 5. Applicable financial distress models
- **Primary:** Altman Z (1968) is applicable because these are manufacturers. Read the X5 (sales/assets) contribution separately, because high asset turnover lifts Z mechanically.
- **Secondary:** Z'' (which removes X5), Ohlson (for ranking only) and naive DD.
- **Corroborate with:** interest coverage, CFO/EBITDA and net debt/EBITDA.

### 6. Applicability of Altman, Beneish, Ohlson, Piotroski and Montier (plus other models)
*(generated, identical to `forensic_model_applicability.csv`)*

| Model | Applicability | Rationale | Required adjustment |
|---|---|---|---|
| Altman Z-Score (1968, public manufacturing) | **Applicable** | Manufacturing firm. Low-margin, high-turnover EMS models score high on X5 by design; read X5 contribution separately. | – |
| Altman Z''-Score (non-manufacturing / emerging-market variant) | **Applicable** | Variant designed to reduce industry effects; usable across non-financial sectors. | – |
| Beneish M-Score (8-variable) | **Applicable** | Industrial firm with receivables, COGS and PPE; matches model design. | – |
| Ohlson O-Score (1980, Model 1) | **Applicable with adjustment** | Industrial firm; requires the SIZE adaptation and FUTL proxy, so use for ranking and trend. | SIZE: USD conversion + US GDP deflator (1968=100), unit recorded; FUTL = CFO / total liabilities; report rank/trend, not probability. |
| Piotroski F-Score (9 binary signals) | **Applicable** | Signals defined for industrial firms. | – |
| Montier C-Score (6 binary signals) | **Applicable** | All six signals are defined for industrial firms. | – |
| Zmijewski probit model (1984) - optional | **Applicable with adjustment** | Simple leverage/profitability probit; same industrial-firm scope as Ohlson. | Disabled by default until coefficients are verified against Zmijewski (1984). |
| Naive distance to default (Bharath & Shumway 2008) | **Applicable** | Listed firm with traded equity and identifiable debt. | – |

### 7. Accounting and interpretation differences
- **Principal vs agent (Ind AS 115).** Under consignment or free-issue arrangements the customer supplies components, and revenue may be presented net. Under buy-sell arrangements it is gross. The same economic activity can therefore show very different revenue and gross margin %. Compare EBITDA in absolute terms and EBITDA/asset turnover.
- **Presentation of PLI incentives** (other operating revenue, other income or cost reduction) changes EBITDA margin. Normalise to one presentation.
- **Customer-specific tooling and NRE** may be capitalised or recovered through pricing. Check intangible and other non-current asset growth.
- **Imported components and USD-linked pricing** create forex gains or losses inside other income or other expenses.

### 8. Required financial data inputs
*(generated; full detail in `sector_data_requirements.csv`)* 42 essential and 23 supplementary inputs.

- **Essential, usually in yfinance (verify per ticker):** `cash`, `current_assets`, `current_debt`, `current_liabilities`, `inventory`, `long_term_debt`, `net_ppe`, `payables`, `receivables`, `total_assets`, `total_debt`, `total_equity`, `total_liabilities`, `capex`, `cfo`, `depreciation`, `ebit`, `ebitda`, `interest_expense`, `net_income`, `net_income_cont_ops`, `pretax_income`, `revenue`, `daily_returns_1y`, `share_price_fye`, `shares_outstanding`
- **Essential, partial or inconsistent in yfinance:** `gross_ppe`, `other_current_assets`, `retained_earnings`, `st_investments`, `equity_issued`, `cogs`, `exceptional_items`, `other_income`, `sga`
- **Essential, not in yfinance (manual / free public source):** `audit_opinion`, `contingent_liabilities`, `customer_concentration`, `govt_incentive_income`, `govt_incentive_receivable`, `promoter_pledge_pct`, `related_party_transactions`

### 9. Data availability (yfinance and permitted free sources)
*(generated)* Coverage of essential inputs: 26/42 usually available in yfinance, 9/42 partial, 7/42 manual. Free sources for the rest:

- **NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations)** - https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- **Company annual reports and investor presentations (company websites / exchange filings)** - (company website)
- **Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites** - https://www.icra.in/

The standard statements are usually available through yfinance. Incentive income and receivables, customer concentration and order book come only from annual reports, investor presentations and offer documents (DRHP/RHP) filed on NSE. Those offer documents contain richer customer-concentration data than later annual reports.

### 10. Limitations and conditions for not calculating
- Do not compute YoY indexes (Beneish, Piotroski, Montier) across a change between gross and net revenue presentation unless the prior year was restated.
- Newly listed EMS companies often have three years or fewer of audited history. Piotroski needs three balance sheets, so suppress it when they are missing.
- Customer concentration is often disclosed only qualitatively. Do not infer a percentage from it.

---

## B2. Automobile (`automobile`)

**Sub-types:** PV, 2W, CV and tractor OEMs, and auto-component suppliers. OEMs typically run with negative working capital funded by dealer advances. Component suppliers carry receivables from OEMs.

### 1. Important financial ratios and exact formulas
*(generated)* Core ratios. For financial institutions this includes the regulatory and asset-quality ratios; for other sectors, sector-specific ratios are listed under item 2.

| ID | Ratio | Exact formula | Evidence |
|---|---|---|---|
| `revenue_growth_yoy` | Revenue growth (YoY) | (Revenue_t - Revenue_t-1) / \|Revenue_t-1\| | standard |
| `gross_margin` | Gross margin (materials-based) | (Revenue - COGS) / Revenue, COGS = materials consumed + purchases of stock-in-trade + change in inventories | standard |
| `ebitda_margin` | EBITDA margin | EBITDA / Revenue | standard |
| `roe` | Return on equity | PAT / Average shareholders' equity | standard |
| `roce` | Return on capital employed | EBIT / Average capital employed; capital employed = Total assets - Current liabilities | standard |
| `fixed_asset_turnover` | Fixed asset turnover | Revenue / Average net PPE | standard |
| `dso` | Days sales outstanding | Average trade receivables / Revenue x 365 | standard |
| `dio` | Days inventory outstanding | Average inventory / COGS x 365 | standard |
| `dpo` | Days payables outstanding | Average trade payables / COGS x 365 | standard |
| `cash_conversion_cycle` | Cash conversion cycle | DSO + DIO - DPO | standard |
| `debt_to_equity` | Debt to equity | Total borrowings / Shareholders' equity | standard |
| `net_debt_to_ebitda` | Net debt / EBITDA | (Total borrowings - Cash - Current investments) / EBITDA | standard |
| `interest_coverage` | Interest coverage (EBIT) | EBIT / Finance costs | standard |
| `cfo_to_ebitda` | Cash conversion (CFO / EBITDA) | CFO / EBITDA | standard |
| `free_cash_flow` | Free cash flow | CFO - Capex | standard |
| `capex_to_depreciation` | Capex / Depreciation | Capex / Depreciation & amortisation | standard |
| `capex_intensity` | Capex intensity | Capex / Revenue | standard |
| `rnd_intensity` | R&D intensity | (R&D expensed + R&D capitalised) / Revenue | industry |

Supplementary or conditional ratios (formulas in Appendix E): `ebit_margin`, `pat_margin`, `roa`, `roic`, `effective_tax_rate`, `asset_turnover`, `operating_wc_to_revenue`, `current_ratio`, `quick_ratio`, `cash_ratio`, `debt_to_assets`, `lease_adj_net_debt_to_ebitda`, `ffo_to_debt`, `fcf_margin`, `dividend_payout`, `employee_cost_ratio`, `intangibles_to_assets`, `goodwill_to_equity`, `cwip_to_gross_block`.

### 2. Industry-specific performance indicators
*(generated)*

| | ID | Indicator | Definition | Evidence |
|---|---|---|---|---|
| ● | `volume_growth` | Sales volume growth | (Volume_t / Volume_t-1) - 1 | industry |
| ● | `realisation_per_unit` | Revenue realisation per unit | Revenue (relevant segment) / Units sold | industry |
| ○ | `customer_concentration_top` | Top-customer revenue share | Revenue from top customer(s) / Revenue | industry |
| ○ | `export_share` | Export / overseas revenue share | Export revenue / Revenue | industry |
| ○ | `capacity_utilisation` | Capacity utilisation | Production (or sales) volume / Installed capacity (time-weighted for additions) | industry |
| ○ | `ebitda_per_unit` | EBITDA per unit (vehicle / tonne) | EBITDA / Units sold | industry |
| ○ | `ad_spend_to_revenue` | Advertising & promotion / revenue | A&P expense / Revenue | industry |
| ◐ | `order_book_to_revenue` | Order book / TTM revenue (book-to-bill cover) | Closing order book / Trailing-12-month revenue | industry |

Monthly volumes are filed by OEMs with the exchanges, and SIAM publishes free monthly summaries. Retail registrations are visible on the VAHAN dashboard, which allows the proposed wholesale-vs-retail comparison.

### 3. Earnings-quality indicators
*(generated)*

| | ID | Indicator | Formula / test | Evidence |
|---|---|---|---|---|
| ○ | `other_income_to_pbt` | Other income share of PBT | Other income / Profit before tax | standard |
| ● | `cfo_to_net_income` | CFO / PAT | CFO / Profit after tax | standard |
| ● | `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** |
| ● | `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** |
| ● | `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory |
| ● | `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory |
| ○ | `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory |
| ○ | `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry |
| ● | `accruals_cf_based` | Total accruals (cash-flow based) / avg assets | (Net income from continuing operations - CFO) / Average total assets | academic |
| ○ | `accruals_bs_sloan` | Total accruals (balance-sheet, Sloan 1996) | [(dCA - dCash) - (dCL - dCurrent borrowings - dTax payable) - Depreciation] / Average total assets | academic |
| ● | `receivables_vs_revenue_growth` | Receivables growth minus revenue growth | (Receivables_t / Receivables_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ● | `inventory_vs_cogs_growth` | Inventory growth minus COGS growth | (Inventory_t / Inventory_t-1 - 1) - (COGS_t / COGS_t-1 - 1) | **proposed** |
| ○ | `implied_yield_on_cash` | Implied yield on cash and investments | Other income / Average (Cash + Current investments + Non-current investments if disclosed) | **proposed** |
| ● | `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** |
| ○ | `capitalised_borrowing_cost_ratio` | Capitalised borrowing cost / total borrowing cost | Borrowing costs capitalised / (Finance costs in P&L + Borrowing costs capitalised) | **proposed** |
| ○ | `depreciation_to_gross_ppe` | Depreciation / gross PPE | Depreciation / Gross block | academic |
| ◐ | `discretionary_accruals_mjones` | Discretionary accruals (modified Jones) | Residual of TA/A_t-1 = a1(1/A_t-1) + a2((dREV - dREC)/A_t-1) + a3(PPE/A_t-1), with coefficients estimated cross-sectionally per sector-year (REV change uses dREV in estimation, dREV - dREC in prediction per Dechow et al. 1995) | academic |
| ○ | `govt_incentive_to_ebitda` | Government incentives / EBITDA | PLI and other government incentive income / EBITDA | **proposed** |
| ○ | `govt_incentive_receivable_to_income` | Incentive receivable / incentive income | Government incentives receivable / Incentive income recognised in the year | **proposed** |
| ● | `wholesale_retail_gap` | Wholesale dispatches vs retail registrations gap | (Company domestic wholesale units - VAHAN retail registrations) / VAHAN retail registrations, same period | **proposed** |
| ● | `warranty_provision_to_revenue` | Warranty provision charge / revenue | Warranty provision charged / Revenue | **proposed** |
| ● | `rnd_capitalisation_ratio` | R&D capitalisation ratio | R&D capitalised / (R&D expensed + R&D capitalised) | **proposed** |
| ○ | `royalty_to_revenue` | Royalty / technical fees to related party / revenue | Royalty paid / Revenue | industry |
| ◐ | `incentive_receivable_to_revenue` | State incentive receivables / revenue | Government incentive receivable / Revenue | **proposed** |

### 4. Financial and forensic red flags
*(generated)* Sector-specific flags:

| ID | Flag | Test | Rule type | Evidence |
|---|---|---|---|---|
| `rf_ems_incentive_dependence` | Profits reliant on government incentives | govt_incentive_to_ebitda rising AND govt_incentive_receivable_to_income rising | directional | **proposed** |
| `rf_auto_channel_stuffing` | Wholesale dispatches outrunning retail registrations | wholesale_retail_gap > 0 for N consecutive periods and dealer inventory commentary rising | persistence | **proposed** |
| `rf_auto_warranty_underprovision` | Warranty provisions falling while volumes/recalls rise | warranty_provision_to_revenue decreased while volume_growth > 0 | directional | **proposed** |
| `rf_rnd_capitalisation_shift` | Rising R&D capitalisation | rnd_capitalisation_ratio increased | directional | **proposed** |
| `rf_fmcg_royalty` | Rising royalty to parent / related party | royalty_to_revenue increased | directional | industry |

Cross-sector flags that also apply: `rf_profit_cash_divergence`, `rf_receivables_outpace_revenue`, `rf_inventory_build`, `rf_soft_assets_rising`, `rf_depreciation_rate_drop`, `rf_other_income_dependence`, `rf_recurring_exceptionals`, `rf_negative_fcf_with_growth`, `rf_capitalised_interest`, `rf_related_party_financing`, `rf_contingent_liabilities`, `rf_promoter_pledge`, `rf_audit_issues`, `rf_rating_downgrade`, `rf_beneish_flag`, `rf_altman_distress_zone`, `rf_montier_multiple`, `rf_supplier_finance`.

### 5. Applicable financial distress models
- **Altman Z (1968)** with an adjustment: if a captive finance company is consolidated, use standalone statements or exclude the financial-services segment. A loan book distorts X1, X4 and X5.
- **Z''** as a robustness check, plus naive DD.
- **For component suppliers,** add customer concentration and OEM payment terms.

### 6. Applicability of Altman, Beneish, Ohlson, Piotroski and Montier (plus other models)
*(generated, identical to `forensic_model_applicability.csv`)*

| Model | Applicability | Rationale | Required adjustment |
|---|---|---|---|
| Altman Z-Score (1968, public manufacturing) | **Applicable with adjustment** | Manufacturing, but consolidated captive finance arms add loan books and borrowings that distort X1, X4 and X5. | Use standalone or exclude financial-services segment. |
| Altman Z''-Score (non-manufacturing / emerging-market variant) | **Applicable** | Variant designed to reduce industry effects; usable across non-financial sectors. | – |
| Beneish M-Score (8-variable) | **Applicable** | Industrial firm with receivables, COGS and PPE; matches model design. | – |
| Ohlson O-Score (1980, Model 1) | **Applicable with adjustment** | Industrial firm; requires the SIZE adaptation and FUTL proxy, so use for ranking and trend. | SIZE: USD conversion + US GDP deflator (1968=100), unit recorded; FUTL = CFO / total liabilities; report rank/trend, not probability. |
| Piotroski F-Score (9 binary signals) | **Applicable** | Signals defined for industrial firms. | – |
| Montier C-Score (6 binary signals) | **Applicable** | All six signals are defined for industrial firms. | – |
| Zmijewski probit model (1984) - optional | **Applicable with adjustment** | Simple leverage/profitability probit; same industrial-firm scope as Ohlson. | Disabled by default until coefficients are verified against Zmijewski (1984). |
| Naive distance to default (Bharath & Shumway 2008) | **Applicable** | Listed firm with traded equity and identifiable debt. | – |

### 7. Accounting and interpretation differences
- **Dealer incentives, discounts and schemes** are variable consideration under Ind AS 115 and reduce revenue. Year-end scheme accruals are a judgement area.
- **Development costs** (new platforms, EV programmes) can be capitalised under Ind AS 38. Compare R&D intensity including capitalised spend.
- **Warranty provisions** under Ind AS 37 are estimates. Read the provision roll-forward in the notes.
- **Auto PLI and state incentives** fall under Ind AS 20. Treat them the same way as in EMS.
- **Consolidation of captive finance arms** brings in NBFC-style balance sheets. Keep segment information.

### 8. Required financial data inputs
*(generated; full detail in `sector_data_requirements.csv`)* 43 essential and 22 supplementary inputs.

- **Essential, usually in yfinance (verify per ticker):** `cash`, `current_assets`, `current_debt`, `current_liabilities`, `inventory`, `long_term_debt`, `net_ppe`, `payables`, `receivables`, `total_assets`, `total_debt`, `total_equity`, `total_liabilities`, `capex`, `cfo`, `depreciation`, `ebit`, `ebitda`, `interest_expense`, `net_income`, `net_income_cont_ops`, `pretax_income`, `revenue`, `daily_returns_1y`, `share_price_fye`, `shares_outstanding`
- **Essential, partial or inconsistent in yfinance:** `gross_ppe`, `other_current_assets`, `retained_earnings`, `st_investments`, `equity_issued`, `cogs`, `exceptional_items`, `rnd_expense`, `sga`
- **Essential, not in yfinance (manual / free public source):** `audit_opinion`, `contingent_liabilities`, `promoter_pledge_pct`, `related_party_transactions`, `rnd_capitalised`, `warranty_provision`, `retail_registrations`, `sales_volume`

### 9. Data availability (yfinance and permitted free sources)
*(generated)* Coverage of essential inputs: 26/43 usually available in yfinance, 9/43 partial, 8/43 manual. Free sources for the rest:

- **NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations)** - https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- **Company annual reports and investor presentations (company websites / exchange filings)** - (company website)
- **VAHAN dashboard, MoRTH (vehicle registrations by maker)** - https://vahan.parivahan.gov.in/vahan4dashboard/
- **Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites** - https://www.icra.in/

### 10. Limitations and conditions for not calculating
- `wholesale_retail_gap` should be computed only for domestic volumes in a matching segment. VAHAN coverage of some states and vehicle categories has changed over time, so use multi-period trends and never a single month.
- Do not compare realisation per unit across companies with different mixes (EV vs ICE, export vs domestic).
- Suppress Altman Z on consolidated figures when the financial-services segment is material. The materiality cut-off is set by the analyst and documented.

---

## B3. Pharmaceuticals (`pharma`)

**Sub-types:** domestic branded formulations, US generics, API/CDMO and speciality. The main value drivers are the regulatory status of plants supplying regulated markets, US price erosion, the product pipeline and domestic channel health.

### 1. Important financial ratios and exact formulas
*(generated)* Core ratios. For financial institutions this includes the regulatory and asset-quality ratios; for other sectors, sector-specific ratios are listed under item 2.

| ID | Ratio | Exact formula | Evidence |
|---|---|---|---|
| `revenue_growth_yoy` | Revenue growth (YoY) | (Revenue_t - Revenue_t-1) / \|Revenue_t-1\| | standard |
| `gross_margin` | Gross margin (materials-based) | (Revenue - COGS) / Revenue, COGS = materials consumed + purchases of stock-in-trade + change in inventories | standard |
| `ebitda_margin` | EBITDA margin | EBITDA / Revenue | standard |
| `roe` | Return on equity | PAT / Average shareholders' equity | standard |
| `roce` | Return on capital employed | EBIT / Average capital employed; capital employed = Total assets - Current liabilities | standard |
| `dso` | Days sales outstanding | Average trade receivables / Revenue x 365 | standard |
| `dio` | Days inventory outstanding | Average inventory / COGS x 365 | standard |
| `cash_conversion_cycle` | Cash conversion cycle | DSO + DIO - DPO | standard |
| `debt_to_equity` | Debt to equity | Total borrowings / Shareholders' equity | standard |
| `net_debt_to_ebitda` | Net debt / EBITDA | (Total borrowings - Cash - Current investments) / EBITDA | standard |
| `interest_coverage` | Interest coverage (EBIT) | EBIT / Finance costs | standard |
| `cfo_to_ebitda` | Cash conversion (CFO / EBITDA) | CFO / EBITDA | standard |
| `free_cash_flow` | Free cash flow | CFO - Capex | standard |
| `rnd_intensity` | R&D intensity | (R&D expensed + R&D capitalised) / Revenue | industry |
| `intangibles_to_assets` | Intangibles / total assets | (Goodwill + Other intangibles) / Total assets | standard |

Supplementary or conditional ratios (formulas in Appendix E): `ebit_margin`, `pat_margin`, `roa`, `roic`, `effective_tax_rate`, `asset_turnover`, `fixed_asset_turnover`, `dpo`, `operating_wc_to_revenue`, `current_ratio`, `quick_ratio`, `cash_ratio`, `debt_to_assets`, `lease_adj_net_debt_to_ebitda`, `ffo_to_debt`, `fcf_margin`, `capex_to_depreciation`, `capex_intensity`, `dividend_payout`, `employee_cost_ratio`, `goodwill_to_equity`, `cwip_to_gross_block`.

### 2. Industry-specific performance indicators
*(generated)*

| | ID | Indicator | Definition | Evidence |
|---|---|---|---|---|
| ● | `export_share` | Export / overseas revenue share | Export revenue / Revenue | industry |
| ● | `us_revenue_share` | US / regulated-market revenue share | US revenue / Revenue | industry |
| ● | `anda_pipeline` | ANDA pipeline (filed, pending, approved) | Counts as reported | industry |
| ● | `fda_compliance_flag` | USFDA compliance flag | 1 if any key plant under warning letter, import alert or OAI classification | regulatory |
| ○ | `ad_spend_to_revenue` | Advertising & promotion / revenue | A&P expense / Revenue | industry |
| ◐ | `customer_concentration_top` | Top-customer revenue share | Revenue from top customer(s) / Revenue | industry |

Domestic secondary-sales audits (market-research data) are commercial products, so they are **excluded** under the zero-cost constraint. Use company-reported domestic growth instead and label it as such.

### 3. Earnings-quality indicators
*(generated)*

| | ID | Indicator | Formula / test | Evidence |
|---|---|---|---|---|
| ● | `other_income_to_pbt` | Other income share of PBT | Other income / Profit before tax | standard |
| ● | `cfo_to_net_income` | CFO / PAT | CFO / Profit after tax | standard |
| ● | `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** |
| ● | `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** |
| ● | `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory |
| ● | `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory |
| ○ | `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory |
| ○ | `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry |
| ● | `accruals_cf_based` | Total accruals (cash-flow based) / avg assets | (Net income from continuing operations - CFO) / Average total assets | academic |
| ○ | `accruals_bs_sloan` | Total accruals (balance-sheet, Sloan 1996) | [(dCA - dCash) - (dCL - dCurrent borrowings - dTax payable) - Depreciation] / Average total assets | academic |
| ● | `receivables_vs_revenue_growth` | Receivables growth minus revenue growth | (Receivables_t / Receivables_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ● | `inventory_vs_cogs_growth` | Inventory growth minus COGS growth | (Inventory_t / Inventory_t-1 - 1) - (COGS_t / COGS_t-1 - 1) | **proposed** |
| ○ | `implied_yield_on_cash` | Implied yield on cash and investments | Other income / Average (Cash + Current investments + Non-current investments if disclosed) | **proposed** |
| ● | `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** |
| ○ | `capitalised_borrowing_cost_ratio` | Capitalised borrowing cost / total borrowing cost | Borrowing costs capitalised / (Finance costs in P&L + Borrowing costs capitalised) | **proposed** |
| ○ | `depreciation_to_gross_ppe` | Depreciation / gross PPE | Depreciation / Gross block | academic |
| ◐ | `discretionary_accruals_mjones` | Discretionary accruals (modified Jones) | Residual of TA/A_t-1 = a1(1/A_t-1) + a2((dREV - dREC)/A_t-1) + a3(PPE/A_t-1), with coefficients estimated cross-sectionally per sector-year (REV change uses dREV in estimation, dREV - dREC in prediction per Dechow et al. 1995) | academic |
| ○ | `govt_incentive_to_ebitda` | Government incentives / EBITDA | PLI and other government incentive income / EBITDA | **proposed** |
| ◐ | `govt_incentive_receivable_to_income` | Incentive receivable / incentive income | Government incentives receivable / Incentive income recognised in the year | **proposed** |
| ● | `rnd_capitalisation_ratio` | R&D capitalisation ratio | R&D capitalised / (R&D expensed + R&D capitalised) | **proposed** |
| ● | `intangible_impairment_to_revenue` | Intangible impairment / revenue | Impairment of intangibles / Revenue | **proposed** |
| ○ | `royalty_to_revenue` | Royalty / technical fees to related party / revenue | Royalty paid / Revenue | industry |

Two further points for this sector:
- One-off gains, such as first-to-file exclusivity revenue, litigation settlements and milestone income, should be identified from management commentary and excluded from trend analysis.
- US gross-to-net provisions (chargebacks, rebates and returns) are large estimates. Releases of these provisions can lift reported revenue.

### 4. Financial and forensic red flags
*(generated)* Sector-specific flags:

| ID | Flag | Test | Rule type | Evidence |
|---|---|---|---|---|
| `rf_rnd_capitalisation_shift` | Rising R&D capitalisation | rnd_capitalisation_ratio increased | directional | **proposed** |
| `rf_pharma_fda` | USFDA warning letter / import alert / OAI at a key plant | fda_compliance_flag == 1 | disclosure | regulatory |
| `rf_pharma_channel` | Domestic channel loading | receivables_vs_revenue_growth > 0 AND DSO rising in domestic business | directional | **proposed** |
| `rf_pharma_impairments` | Repeated intangible impairments | intangible_impairment_to_revenue > 0 in N of M years | persistence | **proposed** |

Cross-sector flags that also apply: `rf_profit_cash_divergence`, `rf_receivables_outpace_revenue`, `rf_inventory_build`, `rf_soft_assets_rising`, `rf_depreciation_rate_drop`, `rf_other_income_dependence`, `rf_recurring_exceptionals`, `rf_negative_fcf_with_growth`, `rf_capitalised_interest`, `rf_related_party_financing`, `rf_contingent_liabilities`, `rf_promoter_pledge`, `rf_audit_issues`, `rf_rating_downgrade`, `rf_beneish_flag`, `rf_altman_distress_zone`, `rf_montier_multiple`, `rf_supplier_finance`.

### 5. Applicable financial distress models
- **Applicable:** Altman Z (manufacturers), Z'', Ohlson (ranking) and naive DD.
- **Pharma-specific concentration risk:** distress usually follows regulatory events (warning letters, import alerts) or failed acquisitions rather than gradual leverage. The FDA compliance flag and intangible impairments therefore matter as much as the scores.

### 6. Applicability of Altman, Beneish, Ohlson, Piotroski and Montier (plus other models)
*(generated, identical to `forensic_model_applicability.csv`)*

| Model | Applicability | Rationale | Required adjustment |
|---|---|---|---|
| Altman Z-Score (1968, public manufacturing) | **Applicable** | Manufacturing business, consistent with the original model population. | – |
| Altman Z''-Score (non-manufacturing / emerging-market variant) | **Applicable** | Variant designed to reduce industry effects; usable across non-financial sectors. | – |
| Beneish M-Score (8-variable) | **Applicable** | Industrial firm with receivables, COGS and PPE; matches model design. | – |
| Ohlson O-Score (1980, Model 1) | **Applicable with adjustment** | Industrial firm; requires the SIZE adaptation and FUTL proxy, so use for ranking and trend. | SIZE: USD conversion + US GDP deflator (1968=100), unit recorded; FUTL = CFO / total liabilities; report rank/trend, not probability. |
| Piotroski F-Score (9 binary signals) | **Applicable** | Signals defined for industrial firms. | – |
| Montier C-Score (6 binary signals) | **Applicable** | All six signals are defined for industrial firms. | – |
| Zmijewski probit model (1984) - optional | **Applicable with adjustment** | Simple leverage/profitability probit; same industrial-firm scope as Ohlson. | Disabled by default until coefficients are verified against Zmijewski (1984). |
| Naive distance to default (Bharath & Shumway 2008) | **Applicable** | Listed firm with traded equity and identifiable debt. | – |

### 7. Accounting and interpretation differences
- **Ind AS 38:** research is expensed and development can be capitalised once the criteria are met. Acquired ANDAs, brands and in-process R&D are capitalised and tested for impairment under Ind AS 36.
- **Ind AS 115 variable consideration:** chargebacks, rebates, Medicaid and returns. Indian filers disclose less detail than US peers.
- **Domestic trade-generics channels** can show high receivable days. Channel inventory is not visible.

### 8. Required financial data inputs
*(generated; full detail in `sector_data_requirements.csv`)* 48 essential and 15 supplementary inputs.

- **Essential, usually in yfinance (verify per ticker):** `cash`, `current_assets`, `current_debt`, `current_liabilities`, `inventory`, `long_term_debt`, `net_ppe`, `payables`, `receivables`, `total_assets`, `total_debt`, `total_equity`, `total_liabilities`, `capex`, `cfo`, `depreciation`, `ebit`, `ebitda`, `interest_expense`, `net_income`, `net_income_cont_ops`, `pretax_income`, `revenue`, `daily_returns_1y`, `share_price_fye`, `shares_outstanding`
- **Essential, partial or inconsistent in yfinance:** `goodwill`, `gross_ppe`, `intangibles`, `other_current_assets`, `retained_earnings`, `st_investments`, `equity_issued`, `cogs`, `exceptional_items`, `other_income`, `rnd_expense`, `sga`
- **Essential, not in yfinance (manual / free public source):** `audit_opinion`, `contingent_liabilities`, `export_revenue`, `impairment_intangibles`, `promoter_pledge_pct`, `related_party_transactions`, `rnd_capitalised`, `us_revenue`, `anda_pipeline`, `fda_status`

### 9. Data availability (yfinance and permitted free sources)
*(generated)* Coverage of essential inputs: 26/48 usually available in yfinance, 12/48 partial, 10/48 manual. Free sources for the rest:

- **NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations)** - https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- **Company annual reports and investor presentations (company websites / exchange filings)** - (company website)
- **US FDA public databases (warning letters, import alerts, inspection classification, ANDA approvals)** - https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/compliance-actions-and-activities/warning-letters
- **US FDA Import Alerts** - https://www.accessdata.fda.gov/cms_ia/default.html
- **FDA Data Dashboard (inspection classifications)** - https://datadashboard.fda.gov/
- **Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites** - https://www.icra.in/

FDA warning letters, import alerts and inspection classifications are free public databases. Match plants by FEI number or address against the company's plant list.

### 10. Limitations and conditions for not calculating
- R&D intensity must state whether capitalised R&D is included. Suppress the capitalisation ratio when capitalised R&D is not disclosed.
- Do not treat a single quarter's US revenue spike as growth when it coincides with an exclusivity period.

---

## B4. FMCG (`fmcg`)

**Sub-types:** MNC subsidiaries, domestic branded companies, tobacco, and food & beverages. Defining features are negative working capital, high ROCE, advertising-led brands and the split between volume and price growth.

### 1. Important financial ratios and exact formulas
*(generated)* Core ratios. For financial institutions this includes the regulatory and asset-quality ratios; for other sectors, sector-specific ratios are listed under item 2.

| ID | Ratio | Exact formula | Evidence |
|---|---|---|---|
| `revenue_growth_yoy` | Revenue growth (YoY) | (Revenue_t - Revenue_t-1) / \|Revenue_t-1\| | standard |
| `gross_margin` | Gross margin (materials-based) | (Revenue - COGS) / Revenue, COGS = materials consumed + purchases of stock-in-trade + change in inventories | standard |
| `ebitda_margin` | EBITDA margin | EBITDA / Revenue | standard |
| `roe` | Return on equity | PAT / Average shareholders' equity | standard |
| `roce` | Return on capital employed | EBIT / Average capital employed; capital employed = Total assets - Current liabilities | standard |
| `asset_turnover` | Total asset turnover | Revenue / Average total assets | standard |
| `dso` | Days sales outstanding | Average trade receivables / Revenue x 365 | standard |
| `dio` | Days inventory outstanding | Average inventory / COGS x 365 | standard |
| `dpo` | Days payables outstanding | Average trade payables / COGS x 365 | standard |
| `cash_conversion_cycle` | Cash conversion cycle | DSO + DIO - DPO | standard |
| `debt_to_equity` | Debt to equity | Total borrowings / Shareholders' equity | standard |
| `interest_coverage` | Interest coverage (EBIT) | EBIT / Finance costs | standard |
| `cfo_to_ebitda` | Cash conversion (CFO / EBITDA) | CFO / EBITDA | standard |
| `free_cash_flow` | Free cash flow | CFO - Capex | standard |

Supplementary or conditional ratios (formulas in Appendix E): `ebit_margin`, `pat_margin`, `roa`, `roic`, `effective_tax_rate`, `fixed_asset_turnover`, `operating_wc_to_revenue`, `current_ratio`, `quick_ratio`, `cash_ratio`, `debt_to_assets`, `net_debt_to_ebitda`, `lease_adj_net_debt_to_ebitda`, `ffo_to_debt`, `fcf_margin`, `capex_to_depreciation`, `capex_intensity`, `dividend_payout`, `employee_cost_ratio`, `intangibles_to_assets`, `goodwill_to_equity`, `ebitda_margin_pre_ind_as_116`.

### 2. Industry-specific performance indicators
*(generated)*

| | ID | Indicator | Definition | Evidence |
|---|---|---|---|---|
| ● | `underlying_volume_growth` | Underlying volume growth (reported) | As reported by management | industry |
| ● | `ad_spend_to_revenue` | Advertising & promotion / revenue | A&P expense / Revenue | industry |
| ◐ | `volume_growth` | Sales volume growth | (Volume_t / Volume_t-1) - 1 | industry |
| ◐ | `rent_to_revenue` | Lease payments / revenue | Lease cash payments / Revenue | industry |

### 3. Earnings-quality indicators
*(generated)*

| | ID | Indicator | Formula / test | Evidence |
|---|---|---|---|---|
| ● | `other_income_to_pbt` | Other income share of PBT | Other income / Profit before tax | standard |
| ● | `cfo_to_net_income` | CFO / PAT | CFO / Profit after tax | standard |
| ● | `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** |
| ● | `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** |
| ● | `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory |
| ● | `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory |
| ○ | `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory |
| ○ | `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry |
| ● | `accruals_cf_based` | Total accruals (cash-flow based) / avg assets | (Net income from continuing operations - CFO) / Average total assets | academic |
| ○ | `accruals_bs_sloan` | Total accruals (balance-sheet, Sloan 1996) | [(dCA - dCash) - (dCL - dCurrent borrowings - dTax payable) - Depreciation] / Average total assets | academic |
| ● | `receivables_vs_revenue_growth` | Receivables growth minus revenue growth | (Receivables_t / Receivables_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ● | `inventory_vs_cogs_growth` | Inventory growth minus COGS growth | (Inventory_t / Inventory_t-1 - 1) - (COGS_t / COGS_t-1 - 1) | **proposed** |
| ● | `implied_yield_on_cash` | Implied yield on cash and investments | Other income / Average (Cash + Current investments + Non-current investments if disclosed) | **proposed** |
| ● | `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** |
| ○ | `depreciation_to_gross_ppe` | Depreciation / gross PPE | Depreciation / Gross block | academic |
| ◐ | `discretionary_accruals_mjones` | Discretionary accruals (modified Jones) | Residual of TA/A_t-1 = a1(1/A_t-1) + a2((dREV - dREC)/A_t-1) + a3(PPE/A_t-1), with coefficients estimated cross-sectionally per sector-year (REV change uses dREV in estimation, dREV - dREC in prediction per Dechow et al. 1995) | academic |
| ◐ | `govt_incentive_to_ebitda` | Government incentives / EBITDA | PLI and other government incentive income / EBITDA | **proposed** |
| ● | `royalty_to_revenue` | Royalty / technical fees to related party / revenue | Royalty paid / Revenue | industry |

### 4. Financial and forensic red flags
*(generated)* Sector-specific flags:

| ID | Flag | Test | Rule type | Evidence |
|---|---|---|---|---|
| `rf_pharma_channel` | Domestic channel loading | receivables_vs_revenue_growth > 0 AND DSO rising in domestic business | directional | **proposed** |
| `rf_fmcg_ad_cut_margin` | Margin expansion financed by A&P cuts | ad_spend_to_revenue decreased AND ebitda_margin increased AND underlying_volume_growth weakening | directional | **proposed** |
| `rf_fmcg_royalty` | Rising royalty to parent / related party | royalty_to_revenue increased | directional | industry |
| `rf_it_cash_yield` | Implausible yield on reported cash | implied_yield_on_cash far outside the range implied by prevailing deposit/T-bill rates (analyst-set band, documented) | peer_relative | **proposed** |

Cross-sector flags that also apply: `rf_profit_cash_divergence`, `rf_receivables_outpace_revenue`, `rf_inventory_build`, `rf_soft_assets_rising`, `rf_depreciation_rate_drop`, `rf_other_income_dependence`, `rf_recurring_exceptionals`, `rf_negative_fcf_with_growth`, `rf_capitalised_interest`, `rf_related_party_financing`, `rf_contingent_liabilities`, `rf_promoter_pledge`, `rf_audit_issues`, `rf_rating_downgrade`, `rf_beneish_flag`, `rf_altman_distress_zone`, `rf_montier_multiple`, `rf_supplier_finance`.

### 5. Applicable financial distress models
- **Altman Z (1968)** is applicable. However, negative working capital lowers X1 as a feature of the business model, and high valuations inflate X4. Interpret the components rather than the zone.
- **Distress is rare** among large FMCG firms. The more useful outputs are the quality signals (C-Score, accruals, other income share).

### 6. Applicability of Altman, Beneish, Ohlson, Piotroski and Montier (plus other models)
*(generated, identical to `forensic_model_applicability.csv`)*

| Model | Applicability | Rationale | Required adjustment |
|---|---|---|---|
| Altman Z-Score (1968, public manufacturing) | **Applicable** | Manufacturing. Negative working capital lowers X1 as a business-model feature, not distress; high valuations inflate X4. | – |
| Altman Z''-Score (non-manufacturing / emerging-market variant) | **Applicable** | Variant designed to reduce industry effects; usable across non-financial sectors. | – |
| Beneish M-Score (8-variable) | **Applicable** | Industrial firm with receivables, COGS and PPE; matches model design. | – |
| Ohlson O-Score (1980, Model 1) | **Applicable with adjustment** | Industrial firm; requires the SIZE adaptation and FUTL proxy, so use for ranking and trend. | SIZE: USD conversion + US GDP deflator (1968=100), unit recorded; FUTL = CFO / total liabilities; report rank/trend, not probability. |
| Piotroski F-Score (9 binary signals) | **Applicable** | Signals defined for industrial firms. | – |
| Montier C-Score (6 binary signals) | **Applicable** | All six signals are defined for industrial firms. | – |
| Zmijewski probit model (1984) - optional | **Applicable with adjustment** | Simple leverage/profitability probit; same industrial-firm scope as Ohlson. | Disabled by default until coefficients are verified against Zmijewski (1984). |
| Naive distance to default (Bharath & Shumway 2008) | **Applicable** | Listed firm with traded equity and identifiable debt. | – |

### 7. Accounting and interpretation differences
- **Trade promotions and discounts** reduce revenue under Ind AS 115. Classification changes can move both revenue and A&P.
- **Royalty and technical fees to the foreign parent** are related-party transactions (Ind AS 24). They are relevant to minority shareholders.
- **Distributor (primary) sales vs consumer (secondary) demand.** Channel inventory is invisible in the statements.
- **Tobacco and excise-heavy categories:** check whether revenue is gross or net of duties when comparing margins.

### 8. Required financial data inputs
*(generated; full detail in `sector_data_requirements.csv`)* 42 essential and 13 supplementary inputs.

- **Essential, usually in yfinance (verify per ticker):** `cash`, `current_assets`, `current_debt`, `current_liabilities`, `inventory`, `long_term_debt`, `net_ppe`, `payables`, `receivables`, `total_assets`, `total_debt`, `total_equity`, `total_liabilities`, `capex`, `cfo`, `depreciation`, `ebit`, `ebitda`, `interest_expense`, `net_income`, `net_income_cont_ops`, `pretax_income`, `revenue`, `daily_returns_1y`, `share_price_fye`, `shares_outstanding`
- **Essential, partial or inconsistent in yfinance:** `gross_ppe`, `other_current_assets`, `retained_earnings`, `st_investments`, `equity_issued`, `cogs`, `exceptional_items`, `other_income`, `sga`
- **Essential, not in yfinance (manual / free public source):** `advertising_expense`, `audit_opinion`, `contingent_liabilities`, `promoter_pledge_pct`, `related_party_transactions`, `royalty_expense`, `volume_growth_reported`

### 9. Data availability (yfinance and permitted free sources)
*(generated)* Coverage of essential inputs: 26/42 usually available in yfinance, 9/42 partial, 7/42 manual. Free sources for the rest:

- **NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations)** - https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- **Company annual reports and investor presentations (company websites / exchange filings)** - (company website)
- **Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites** - https://www.icra.in/

### 10. Limitations and conditions for not calculating
- Suppress `cfo_to_net_income` in years with large one-off tax refunds or settlements, or annotate it.
- Underlying volume growth is a management-reported number, so do not recompute it from revenue.

---

## B5. IT services (`it_services`)

**Sub-types:** large-cap services, mid-tier, ER&D and products/platforms. These are asset-light businesses where employee cost is the main expense. Key considerations are export revenue, contract assets, FX hedging and acquisitions.

### 1. Important financial ratios and exact formulas
*(generated)* Core ratios. For financial institutions this includes the regulatory and asset-quality ratios; for other sectors, sector-specific ratios are listed under item 2.

| ID | Ratio | Exact formula | Evidence |
|---|---|---|---|
| `revenue_growth_yoy` | Revenue growth (YoY) | (Revenue_t - Revenue_t-1) / \|Revenue_t-1\| | standard |
| `ebitda_margin` | EBITDA margin | EBITDA / Revenue | standard |
| `ebit_margin` | EBIT margin | EBIT / Revenue | standard |
| `roe` | Return on equity | PAT / Average shareholders' equity | standard |
| `roce` | Return on capital employed | EBIT / Average capital employed; capital employed = Total assets - Current liabilities | standard |
| `dso` | Days sales outstanding | Average trade receivables / Revenue x 365 | standard |
| `debt_to_equity` | Debt to equity | Total borrowings / Shareholders' equity | standard |
| `interest_coverage` | Interest coverage (EBIT) | EBIT / Finance costs | standard |
| `cfo_to_ebitda` | Cash conversion (CFO / EBITDA) | CFO / EBITDA | standard |
| `free_cash_flow` | Free cash flow | CFO - Capex | standard |
| `employee_cost_ratio` | Employee cost / revenue | Employee benefits expense / Revenue | standard |
| `dso_incl_unbilled` | DSO including unbilled revenue | (Trade receivables + Contract assets) / Revenue x 365 | industry |

Supplementary or conditional ratios (formulas in Appendix E): `pat_margin`, `roa`, `roic`, `effective_tax_rate`, `asset_turnover`, `operating_wc_to_revenue`, `current_ratio`, `quick_ratio`, `cash_ratio`, `debt_to_assets`, `net_debt_to_ebitda`, `lease_adj_net_debt_to_ebitda`, `ffo_to_debt`, `fcf_margin`, `capex_to_depreciation`, `capex_intensity`, `dividend_payout`, `rnd_intensity`, `intangibles_to_assets`, `goodwill_to_equity`.

### 2. Industry-specific performance indicators
*(generated)*

| | ID | Indicator | Definition | Evidence |
|---|---|---|---|---|
| ● | `customer_concentration_top` | Top-customer revenue share | Revenue from top customer(s) / Revenue | industry |
| ● | `cc_revenue_growth` | Constant-currency revenue growth (reported) | As reported | industry |
| ● | `utilisation_rate` | Utilisation (reported) | As reported (billable effort / available effort; company definition) | industry |
| ● | `attrition_rate` | Attrition (LTM, reported) | As reported | industry |
| ● | `revenue_per_employee` | Revenue per employee | Revenue / Average headcount | industry |
| ● | `deal_tcv_to_revenue` | Deal TCV / revenue (book-to-bill) | Deal TCV (converted) / Revenue of the same period | industry |
| ● | `subcontract_cost_ratio` | Subcontracting cost / revenue | Subcontract cost / Revenue | industry |
| ◐ | `export_share` | Export / overseas revenue share | Export revenue / Revenue | industry |

### 3. Earnings-quality indicators
*(generated)*

| | ID | Indicator | Formula / test | Evidence |
|---|---|---|---|---|
| ● | `other_income_to_pbt` | Other income share of PBT | Other income / Profit before tax | standard |
| ● | `cfo_to_net_income` | CFO / PAT | CFO / Profit after tax | standard |
| ● | `contract_assets_to_revenue` | Contract assets (unbilled) / revenue | (Contract assets + Unbilled revenue) / Revenue | regulatory |
| ● | `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** |
| ● | `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** |
| ● | `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory |
| ● | `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory |
| ○ | `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory |
| ○ | `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry |
| ● | `accruals_cf_based` | Total accruals (cash-flow based) / avg assets | (Net income from continuing operations - CFO) / Average total assets | academic |
| ○ | `accruals_bs_sloan` | Total accruals (balance-sheet, Sloan 1996) | [(dCA - dCash) - (dCL - dCurrent borrowings - dTax payable) - Depreciation] / Average total assets | academic |
| ● | `receivables_vs_revenue_growth` | Receivables growth minus revenue growth | (Receivables_t / Receivables_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ● | `unbilled_vs_revenue_growth` | Unbilled revenue growth minus revenue growth | (Contract assets_t / Contract assets_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ● | `implied_yield_on_cash` | Implied yield on cash and investments | Other income / Average (Cash + Current investments + Non-current investments if disclosed) | **proposed** |
| ● | `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** |
| ○ | `depreciation_to_gross_ppe` | Depreciation / gross PPE | Depreciation / Gross block | academic |
| ◐ | `discretionary_accruals_mjones` | Discretionary accruals (modified Jones) | Residual of TA/A_t-1 = a1(1/A_t-1) + a2((dREV - dREC)/A_t-1) + a3(PPE/A_t-1), with coefficients estimated cross-sectionally per sector-year (REV change uses dREV in estimation, dREV - dREC in prediction per Dechow et al. 1995) | academic |
| ○ | `rnd_capitalisation_ratio` | R&D capitalisation ratio | R&D capitalised / (R&D expensed + R&D capitalised) | **proposed** |
| ○ | `intangible_impairment_to_revenue` | Intangible impairment / revenue | Impairment of intangibles / Revenue | **proposed** |

`implied_yield_on_cash` is a proposed plausibility test motivated by the Satyam case (2009). Satyam reported large cash and bank balances that did not exist. Compare the yield earned on reported cash and investments with prevailing deposit and T-bill rates. No fixed band is imposed.

### 4. Financial and forensic red flags
*(generated)* Sector-specific flags:

| ID | Flag | Test | Rule type | Evidence |
|---|---|---|---|---|
| `rf_rnd_capitalisation_shift` | Rising R&D capitalisation | rnd_capitalisation_ratio increased | directional | **proposed** |
| `rf_it_unbilled` | Unbilled revenue outpacing revenue | unbilled_vs_revenue_growth > 0 for consecutive periods | directional | **proposed** |
| `rf_it_cash_yield` | Implausible yield on reported cash | implied_yield_on_cash far outside the range implied by prevailing deposit/T-bill rates (analyst-set band, documented) | peer_relative | **proposed** |

Cross-sector flags that also apply: `rf_profit_cash_divergence`, `rf_receivables_outpace_revenue`, `rf_inventory_build`, `rf_soft_assets_rising`, `rf_depreciation_rate_drop`, `rf_other_income_dependence`, `rf_recurring_exceptionals`, `rf_negative_fcf_with_growth`, `rf_capitalised_interest`, `rf_related_party_financing`, `rf_contingent_liabilities`, `rf_promoter_pledge`, `rf_audit_issues`, `rf_rating_downgrade`, `rf_beneish_flag`, `rf_altman_distress_zone`, `rf_montier_multiple`, `rf_supplier_finance`.

### 5. Applicable financial distress models
- **Z''** is primary, because these are non-manufacturers. Altman Z (1968) is shown for context only.
- **Naive DD** for listed firms.
- **Distress drivers:** client concentration, deal losses and acquisition overpayment rather than leverage. Most large Indian IT firms carry little debt.

### 6. Applicability of Altman, Beneish, Ohlson, Piotroski and Montier (plus other models)
*(generated, identical to `forensic_model_applicability.csv`)*

| Model | Applicability | Rationale | Required adjustment |
|---|---|---|---|
| Altman Z-Score (1968, public manufacturing) | **Interpret with caution** | Asset-light service firm outside the manufacturing population; X5 and X4 behave differently. | Use Z'' as primary. |
| Altman Z''-Score (non-manufacturing / emerging-market variant) | **Applicable** | Variant designed to reduce industry effects; usable across non-financial sectors. | – |
| Beneish M-Score (8-variable) | **Applicable with adjustment** | No materials COGS: GMI is weak or undefined. Unbilled revenue matters as much as receivables. | GMI on (revenue - employee cost - subcontract cost) and DSRI on receivables + contract assets; label as adapted. |
| Ohlson O-Score (1980, Model 1) | **Applicable with adjustment** | Industrial firm; requires the SIZE adaptation and FUTL proxy, so use for ranking and trend. | SIZE: USD conversion + US GDP deflator (1968=100), unit recorded; FUTL = CFO / total liabilities; report rank/trend, not probability. |
| Piotroski F-Score (9 binary signals) | **Applicable with adjustment** | Gross margin is undefined under Indian nature-based P&L for service firms. | Replace F_dMARGIN with change in EBITDA margin and label the score 'modified'. |
| Montier C-Score (6 binary signals) | **Applicable with adjustment** | No inventory: C3 undefined; unbilled revenue is the relevant working-capital asset. | Drop C3 and report k/5; optionally add unbilled-revenue trend as a separate flag. |
| Zmijewski probit model (1984) - optional | **Applicable with adjustment** | Simple leverage/profitability probit; same industrial-firm scope as Ohlson. | Disabled by default until coefficients are verified against Zmijewski (1984). |
| Naive distance to default (Bharath & Shumway 2008) | **Applicable** | Listed firm with traded equity and identifiable debt. | – |

### 7. Accounting and interpretation differences
- **Fixed-price contracts** recognise revenue over time (Ind AS 115) using input or output measures, which creates contract assets (unbilled revenue). Time-and-material contracts are billed monthly.
- **The nature-based P&L has no COGS.** Gross margin is undefined, so Beneish GMI and Piotroski ΔMARGIN need the adaptations listed in the model table.
- **FX hedge gains or losses** (Ind AS 109 cash-flow hedges) may sit in revenue or other income. Check where they are presented before comparing margins.
- **Contingent consideration on acquisitions** (Ind AS 103) is remeasured through P&L.
- **SEZ tax benefits** lower the effective tax rate. The phase-out of those benefits affects ETR trends.

### 8. Required financial data inputs
*(generated; full detail in `sector_data_requirements.csv`)* 47 essential and 13 supplementary inputs.

- **Essential, usually in yfinance (verify per ticker):** `cash`, `current_assets`, `current_debt`, `current_liabilities`, `inventory`, `long_term_debt`, `net_ppe`, `receivables`, `total_assets`, `total_debt`, `total_equity`, `total_liabilities`, `capex`, `cfo`, `depreciation`, `ebit`, `ebitda`, `interest_expense`, `net_income`, `net_income_cont_ops`, `pretax_income`, `revenue`, `daily_returns_1y`, `share_price_fye`, `shares_outstanding`
- **Essential, partial or inconsistent in yfinance:** `gross_ppe`, `other_current_assets`, `retained_earnings`, `st_investments`, `equity_issued`, `cogs`, `employee_cost`, `exceptional_items`, `other_income`, `sga`
- **Essential, not in yfinance (manual / free public source):** `contract_assets`, `audit_opinion`, `contingent_liabilities`, `customer_concentration`, `promoter_pledge_pct`, `related_party_transactions`, `subcontract_cost`, `attrition`, `cc_revenue_growth`, `deal_tcv`, `headcount`, `utilisation`

### 9. Data availability (yfinance and permitted free sources)
*(generated)* Coverage of essential inputs: 25/47 usually available in yfinance, 10/47 partial, 12/47 manual. Free sources for the rest:

- **NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations)** - https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- **Company annual reports and investor presentations (company websites / exchange filings)** - (company website)
- **Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites** - https://www.icra.in/

Operating KPIs are published in quarterly fact sheets and investor presentations filed with NSE: constant-currency growth, utilisation, attrition, headcount, client buckets and TCV.

### 10. Limitations and conditions for not calculating
- Do not compute DIO or Montier C3, because there is no inventory. Report the C-Score as k/5.
- Utilisation and attrition definitions differ between companies (with or without trainees, voluntary or total). Compare only within a company over time unless the definitions match.

---

## B6. Metals and mining (`metals_mining`)

**Sub-types:** integrated steel, non-ferrous metals, and mining or minerals. These businesses are capital-intensive, their earnings follow commodity cycles, and their inventory values move with prices.

### 1. Important financial ratios and exact formulas
*(generated)* Core ratios. For financial institutions this includes the regulatory and asset-quality ratios; for other sectors, sector-specific ratios are listed under item 2.

| ID | Ratio | Exact formula | Evidence |
|---|---|---|---|
| `revenue_growth_yoy` | Revenue growth (YoY) | (Revenue_t - Revenue_t-1) / \|Revenue_t-1\| | standard |
| `ebitda_margin` | EBITDA margin | EBITDA / Revenue | standard |
| `roe` | Return on equity | PAT / Average shareholders' equity | standard |
| `roce` | Return on capital employed | EBIT / Average capital employed; capital employed = Total assets - Current liabilities | standard |
| `fixed_asset_turnover` | Fixed asset turnover | Revenue / Average net PPE | standard |
| `dio` | Days inventory outstanding | Average inventory / COGS x 365 | standard |
| `debt_to_equity` | Debt to equity | Total borrowings / Shareholders' equity | standard |
| `net_debt_to_ebitda` | Net debt / EBITDA | (Total borrowings - Cash - Current investments) / EBITDA | standard |
| `interest_coverage` | Interest coverage (EBIT) | EBIT / Finance costs | standard |
| `cfo_to_ebitda` | Cash conversion (CFO / EBITDA) | CFO / EBITDA | standard |
| `free_cash_flow` | Free cash flow | CFO - Capex | standard |
| `capex_to_depreciation` | Capex / Depreciation | Capex / Depreciation & amortisation | standard |
| `capex_intensity` | Capex intensity | Capex / Revenue | standard |
| `cwip_to_gross_block` | CWIP / gross block | Capital work-in-progress / Gross PPE | standard |

Supplementary or conditional ratios (formulas in Appendix E): `gross_margin`, `ebit_margin`, `pat_margin`, `roa`, `roic`, `effective_tax_rate`, `asset_turnover`, `dso`, `dpo`, `cash_conversion_cycle`, `operating_wc_to_revenue`, `current_ratio`, `quick_ratio`, `cash_ratio`, `debt_to_assets`, `dscr`, `ffo_to_debt`, `fcf_margin`, `dividend_payout`, `employee_cost_ratio`, `goodwill_to_equity`.

### 2. Industry-specific performance indicators
*(generated)*

| | ID | Indicator | Definition | Evidence |
|---|---|---|---|---|
| ● | `capacity_utilisation` | Capacity utilisation | Production (or sales) volume / Installed capacity (time-weighted for additions) | industry |
| ● | `volume_growth` | Sales volume growth | (Volume_t / Volume_t-1) - 1 | industry |
| ● | `realisation_per_unit` | Revenue realisation per unit | Revenue (relevant segment) / Units sold | industry |
| ● | `ebitda_per_unit` | EBITDA per unit (vehicle / tonne) | EBITDA / Units sold | industry |
| ● | `cost_per_unit` | Operating cost per unit | (Revenue - EBITDA) / Units sold | industry |
| ● | `raw_material_cost_per_tonne` | Raw material cost per tonne | Raw material cost / Sales volume | industry |
| ○ | `export_share` | Export / overseas revenue share | Export revenue / Revenue | industry |
| ○ | `power_fuel_cost_per_tonne` | Power & fuel cost per tonne | Power & fuel cost / Sales volume (tonnes) | industry |
| ○ | `freight_cost_per_tonne` | Freight cost per tonne | Freight & forwarding / Sales volume | industry |
| ◐ | `reserve_life` | Reserve life (years) | Proved reserves / Annual production | industry |

### 3. Earnings-quality indicators
*(generated)*

| | ID | Indicator | Formula / test | Evidence |
|---|---|---|---|---|
| ○ | `other_income_to_pbt` | Other income share of PBT | Other income / Profit before tax | standard |
| ● | `cfo_to_net_income` | CFO / PAT | CFO / Profit after tax | standard |
| ● | `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** |
| ● | `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** |
| ● | `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory |
| ● | `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory |
| ○ | `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory |
| ○ | `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry |
| ● | `accruals_cf_based` | Total accruals (cash-flow based) / avg assets | (Net income from continuing operations - CFO) / Average total assets | academic |
| ○ | `accruals_bs_sloan` | Total accruals (balance-sheet, Sloan 1996) | [(dCA - dCash) - (dCL - dCurrent borrowings - dTax payable) - Depreciation] / Average total assets | academic |
| ○ | `receivables_vs_revenue_growth` | Receivables growth minus revenue growth | (Receivables_t / Receivables_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ● | `inventory_vs_cogs_growth` | Inventory growth minus COGS growth | (Inventory_t / Inventory_t-1 - 1) - (COGS_t / COGS_t-1 - 1) | **proposed** |
| ○ | `implied_yield_on_cash` | Implied yield on cash and investments | Other income / Average (Cash + Current investments + Non-current investments if disclosed) | **proposed** |
| ● | `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** |
| ● | `capitalised_borrowing_cost_ratio` | Capitalised borrowing cost / total borrowing cost | Borrowing costs capitalised / (Finance costs in P&L + Borrowing costs capitalised) | **proposed** |
| ● | `depreciation_to_gross_ppe` | Depreciation / gross PPE | Depreciation / Gross block | academic |
| ◐ | `discretionary_accruals_mjones` | Discretionary accruals (modified Jones) | Residual of TA/A_t-1 = a1(1/A_t-1) + a2((dREV - dREC)/A_t-1) + a3(PPE/A_t-1), with coefficients estimated cross-sectionally per sector-year (REV change uses dREV in estimation, dREV - dREC in prediction per Dechow et al. 1995) | academic |
| ○ | `inventory_gain_share_ebitda` | Inventory gain/(loss) / EBITDA | Inventory gain/(loss) / EBITDA | **proposed** |
| ○ | `group_loans_guarantees_to_networth` | Loans + guarantees to group entities / net worth | (Loans and advances to group SPVs + Guarantees given) / Equity | **proposed** |

### 4. Financial and forensic red flags
*(generated)* Sector-specific flags:

| ID | Flag | Test | Rule type | Evidence |
|---|---|---|---|---|
| `rf_metals_inventory_gains` | Earnings driven by inventory valuation | inventory_gain_share_ebitda high relative to peers / own history | peer_relative | **proposed** |

Cross-sector flags that also apply: `rf_profit_cash_divergence`, `rf_receivables_outpace_revenue`, `rf_inventory_build`, `rf_soft_assets_rising`, `rf_depreciation_rate_drop`, `rf_other_income_dependence`, `rf_recurring_exceptionals`, `rf_negative_fcf_with_growth`, `rf_capitalised_interest`, `rf_related_party_financing`, `rf_contingent_liabilities`, `rf_promoter_pledge`, `rf_audit_issues`, `rf_rating_downgrade`, `rf_beneish_flag`, `rf_altman_distress_zone`, `rf_montier_multiple`, `rf_supplier_finance`.

### 5. Applicable financial distress models
- **Altman Z (1968)** is applicable, but evaluate it across the cycle. A single trough-year score overstates distress and a peak-year score understates it.
- **Supplementary:** naive DD, which captures market-implied risk quickly, and net debt/EBITDA on mid-cycle EBITDA. Mid-cycle EBITDA is a proposed approach: use a multi-year average and state the window.

### 6. Applicability of Altman, Beneish, Ohlson, Piotroski and Montier (plus other models)
*(generated, identical to `forensic_model_applicability.csv`)*

| Model | Applicability | Rationale | Required adjustment |
|---|---|---|---|
| Altman Z-Score (1968, public manufacturing) | **Applicable** | Manufacturing; strongly cyclical X3 makes single-year scores volatile. | Review across the commodity cycle. |
| Altman Z''-Score (non-manufacturing / emerging-market variant) | **Applicable** | Variant designed to reduce industry effects; usable across non-financial sectors. | – |
| Beneish M-Score (8-variable) | **Interpret with caution** | Commodity price cycles drive SGI and GMI independent of reporting choices. | Read index-level detail; compare with sector peers in the same year. |
| Ohlson O-Score (1980, Model 1) | **Applicable with adjustment** | Industrial firm; requires the SIZE adaptation and FUTL proxy, so use for ranking and trend. | SIZE: USD conversion + US GDP deflator (1968=100), unit recorded; FUTL = CFO / total liabilities; report rank/trend, not probability. |
| Piotroski F-Score (9 binary signals) | **Applicable** | Signals defined for industrial firms. | – |
| Montier C-Score (6 binary signals) | **Applicable** | All six signals are defined for industrial firms. | – |
| Zmijewski probit model (1984) - optional | **Applicable with adjustment** | Simple leverage/profitability probit; same industrial-firm scope as Ohlson. | Disabled by default until coefficients are verified against Zmijewski (1984). |
| Naive distance to default (Bharath & Shumway 2008) | **Applicable** | Listed firm with traded equity and identifiable debt. | – |

### 7. Accounting and interpretation differences
- **Ind AS 106** governs exploration and evaluation costs.
- **Stripping costs** (surface mining) can be capitalised under Ind AS 16.
- **Mine closure and rehabilitation provisions** fall under Ind AS 37 and are discounted, so changes in the discount rate move liabilities.
- **Inventory write-downs to NRV and their reversals** (Ind AS 2) shift profit between periods.
- **Commodity and FX hedging** (Ind AS 109) can create volatility in other comprehensive income.
- **Mining-related contingent liabilities** (state demands, royalty disputes) can be large relative to net worth.

### 8. Required financial data inputs
*(generated; full detail in `sector_data_requirements.csv`)* 42 essential and 21 supplementary inputs.

- **Essential, usually in yfinance (verify per ticker):** `cash`, `current_assets`, `current_debt`, `current_liabilities`, `inventory`, `long_term_debt`, `net_ppe`, `receivables`, `total_assets`, `total_debt`, `total_equity`, `total_liabilities`, `capex`, `cfo`, `depreciation`, `ebit`, `ebitda`, `interest_expense`, `net_income`, `net_income_cont_ops`, `pretax_income`, `revenue`, `daily_returns_1y`, `share_price_fye`, `shares_outstanding`
- **Essential, partial or inconsistent in yfinance:** `cwip`, `gross_ppe`, `other_current_assets`, `retained_earnings`, `st_investments`, `equity_issued`, `cogs`, `exceptional_items`, `raw_material_cost`
- **Essential, not in yfinance (manual / free public source):** `audit_opinion`, `capitalised_borrowing_cost`, `contingent_liabilities`, `promoter_pledge_pct`, `related_party_transactions`, `capacity`, `production_volume`, `sales_volume`

### 9. Data availability (yfinance and permitted free sources)
*(generated)* Coverage of essential inputs: 25/42 usually available in yfinance, 9/42 partial, 8/42 manual. Free sources for the rest:

- **NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations)** - https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- **Company annual reports and investor presentations (company websites / exchange filings)** - (company website)
- **Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites** - https://www.icra.in/
- **Directorate General of Hydrocarbons (domestic oil and gas production)** - https://dghindia.gov.in/
- **Indian Bureau of Mines (monthly mineral statistics)** - https://ibm.gov.in/

Industry-level production and price context is free from the Ministry of Steel, the Indian Bureau of Mines and the Eight Core Industries index. Company volumes come from quarterly presentations.

### 10. Limitations and conditions for not calculating
- Beneish SGI and GMI respond to commodity prices. Do not raise a Beneish flag without peer comparison in the same year (`interpret_with_caution`).
- Suppress `reserve_life` unless reserves are disclosed under a stated reserve standard.

---

## B7. Cement (`cement`)

**Sub-types:** pan-India and regional producers. Cement is a regional commodity business. The key unit is the tonne, so costs, realisation and EBITDA are tracked per tonne. Capacity additions are lumpy, and state incentive schemes are a significant income source.

### 1. Important financial ratios and exact formulas
*(generated)* Core ratios. For financial institutions this includes the regulatory and asset-quality ratios; for other sectors, sector-specific ratios are listed under item 2.

| ID | Ratio | Exact formula | Evidence |
|---|---|---|---|
| `revenue_growth_yoy` | Revenue growth (YoY) | (Revenue_t - Revenue_t-1) / \|Revenue_t-1\| | standard |
| `ebitda_margin` | EBITDA margin | EBITDA / Revenue | standard |
| `roe` | Return on equity | PAT / Average shareholders' equity | standard |
| `roce` | Return on capital employed | EBIT / Average capital employed; capital employed = Total assets - Current liabilities | standard |
| `fixed_asset_turnover` | Fixed asset turnover | Revenue / Average net PPE | standard |
| `debt_to_equity` | Debt to equity | Total borrowings / Shareholders' equity | standard |
| `net_debt_to_ebitda` | Net debt / EBITDA | (Total borrowings - Cash - Current investments) / EBITDA | standard |
| `interest_coverage` | Interest coverage (EBIT) | EBIT / Finance costs | standard |
| `cfo_to_ebitda` | Cash conversion (CFO / EBITDA) | CFO / EBITDA | standard |
| `free_cash_flow` | Free cash flow | CFO - Capex | standard |
| `capex_to_depreciation` | Capex / Depreciation | Capex / Depreciation & amortisation | standard |
| `capex_intensity` | Capex intensity | Capex / Revenue | standard |
| `cwip_to_gross_block` | CWIP / gross block | Capital work-in-progress / Gross PPE | standard |

Supplementary or conditional ratios (formulas in Appendix E): `gross_margin`, `ebit_margin`, `pat_margin`, `roa`, `roic`, `effective_tax_rate`, `asset_turnover`, `dso`, `dio`, `dpo`, `cash_conversion_cycle`, `operating_wc_to_revenue`, `current_ratio`, `quick_ratio`, `cash_ratio`, `debt_to_assets`, `dscr`, `ffo_to_debt`, `fcf_margin`, `dividend_payout`, `employee_cost_ratio`, `goodwill_to_equity`.

### 2. Industry-specific performance indicators
*(generated)*

| | ID | Indicator | Definition | Evidence |
|---|---|---|---|---|
| ● | `capacity_utilisation` | Capacity utilisation | Production (or sales) volume / Installed capacity (time-weighted for additions) | industry |
| ● | `volume_growth` | Sales volume growth | (Volume_t / Volume_t-1) - 1 | industry |
| ● | `realisation_per_unit` | Revenue realisation per unit | Revenue (relevant segment) / Units sold | industry |
| ● | `ebitda_per_unit` | EBITDA per unit (vehicle / tonne) | EBITDA / Units sold | industry |
| ● | `cost_per_unit` | Operating cost per unit | (Revenue - EBITDA) / Units sold | industry |
| ● | `power_fuel_cost_per_tonne` | Power & fuel cost per tonne | Power & fuel cost / Sales volume (tonnes) | industry |
| ● | `freight_cost_per_tonne` | Freight cost per tonne | Freight & forwarding / Sales volume | industry |
| ● | `raw_material_cost_per_tonne` | Raw material cost per tonne | Raw material cost / Sales volume | industry |

**Replacement cost per tonne** (capex per tonne of new capacity) is a widely used industry convention for judging expansion efficiency and valuation. It requires project-level capex and capacity disclosures and is reported where available. It is not registered as a computed metric.

### 3. Earnings-quality indicators
*(generated)*

| | ID | Indicator | Formula / test | Evidence |
|---|---|---|---|---|
| ○ | `other_income_to_pbt` | Other income share of PBT | Other income / Profit before tax | standard |
| ● | `cfo_to_net_income` | CFO / PAT | CFO / Profit after tax | standard |
| ● | `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** |
| ● | `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** |
| ● | `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory |
| ● | `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory |
| ○ | `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory |
| ○ | `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry |
| ● | `accruals_cf_based` | Total accruals (cash-flow based) / avg assets | (Net income from continuing operations - CFO) / Average total assets | academic |
| ○ | `accruals_bs_sloan` | Total accruals (balance-sheet, Sloan 1996) | [(dCA - dCash) - (dCL - dCurrent borrowings - dTax payable) - Depreciation] / Average total assets | academic |
| ○ | `receivables_vs_revenue_growth` | Receivables growth minus revenue growth | (Receivables_t / Receivables_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ○ | `inventory_vs_cogs_growth` | Inventory growth minus COGS growth | (Inventory_t / Inventory_t-1 - 1) - (COGS_t / COGS_t-1 - 1) | **proposed** |
| ○ | `implied_yield_on_cash` | Implied yield on cash and investments | Other income / Average (Cash + Current investments + Non-current investments if disclosed) | **proposed** |
| ● | `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** |
| ● | `capitalised_borrowing_cost_ratio` | Capitalised borrowing cost / total borrowing cost | Borrowing costs capitalised / (Finance costs in P&L + Borrowing costs capitalised) | **proposed** |
| ● | `depreciation_to_gross_ppe` | Depreciation / gross PPE | Depreciation / Gross block | academic |
| ◐ | `discretionary_accruals_mjones` | Discretionary accruals (modified Jones) | Residual of TA/A_t-1 = a1(1/A_t-1) + a2((dREV - dREC)/A_t-1) + a3(PPE/A_t-1), with coefficients estimated cross-sectionally per sector-year (REV change uses dREV in estimation, dREV - dREC in prediction per Dechow et al. 1995) | academic |
| ● | `govt_incentive_to_ebitda` | Government incentives / EBITDA | PLI and other government incentive income / EBITDA | **proposed** |
| ● | `govt_incentive_receivable_to_income` | Incentive receivable / incentive income | Government incentives receivable / Incentive income recognised in the year | **proposed** |
| ● | `incentive_receivable_to_revenue` | State incentive receivables / revenue | Government incentive receivable / Revenue | **proposed** |

### 4. Financial and forensic red flags
*(generated)* Sector-specific flags:

| ID | Flag | Test | Rule type | Evidence |
|---|---|---|---|---|
| `rf_ems_incentive_dependence` | Profits reliant on government incentives | govt_incentive_to_ebitda rising AND govt_incentive_receivable_to_income rising | directional | **proposed** |
| `rf_cement_incentive_receivables` | Ageing state incentive receivables | incentive_receivable_to_revenue increased | directional | **proposed** |

Cross-sector flags that also apply: `rf_profit_cash_divergence`, `rf_receivables_outpace_revenue`, `rf_inventory_build`, `rf_soft_assets_rising`, `rf_depreciation_rate_drop`, `rf_other_income_dependence`, `rf_recurring_exceptionals`, `rf_negative_fcf_with_growth`, `rf_capitalised_interest`, `rf_related_party_financing`, `rf_contingent_liabilities`, `rf_promoter_pledge`, `rf_audit_issues`, `rf_rating_downgrade`, `rf_beneish_flag`, `rf_altman_distress_zone`, `rf_montier_multiple`, `rf_supplier_finance`.

### 5. Applicable financial distress models
Altman Z (1968) and Z'' are applicable, as are Ohlson (ranking) and naive DD. During expansion phases, CWIP and capitalised interest temporarily depress asset turnover and interest coverage.

### 6. Applicability of Altman, Beneish, Ohlson, Piotroski and Montier (plus other models)
*(generated, identical to `forensic_model_applicability.csv`)*

| Model | Applicability | Rationale | Required adjustment |
|---|---|---|---|
| Altman Z-Score (1968, public manufacturing) | **Applicable** | Manufacturing business, consistent with the original model population. | – |
| Altman Z''-Score (non-manufacturing / emerging-market variant) | **Applicable** | Variant designed to reduce industry effects; usable across non-financial sectors. | – |
| Beneish M-Score (8-variable) | **Applicable** | Industrial firm with receivables, COGS and PPE; matches model design. | – |
| Ohlson O-Score (1980, Model 1) | **Applicable with adjustment** | Industrial firm; requires the SIZE adaptation and FUTL proxy, so use for ranking and trend. | SIZE: USD conversion + US GDP deflator (1968=100), unit recorded; FUTL = CFO / total liabilities; report rank/trend, not probability. |
| Piotroski F-Score (9 binary signals) | **Applicable** | Signals defined for industrial firms. | – |
| Montier C-Score (6 binary signals) | **Applicable** | All six signals are defined for industrial firms. | – |
| Zmijewski probit model (1984) - optional | **Applicable with adjustment** | Simple leverage/profitability probit; same industrial-firm scope as Ohlson. | Disabled by default until coefficients are verified against Zmijewski (1984). |
| Naive distance to default (Bharath & Shumway 2008) | **Applicable** | Listed firm with traded equity and identifiable debt. | – |

### 7. Accounting and interpretation differences
- **State incentives** (VAT/GST reimbursement, interest subsidy) are Ind AS 20 grants. Check whether they are presented as revenue or other income.
- **Trial-run costs and borrowing costs** during commissioning are capitalised under Ind AS 16 and 23.
- **CCI penalties and other regulatory disputes** appear as contingent liabilities.
- **Acquisitions** create goodwill and purchase-price allocation step-ups, which raise depreciation.

### 8. Required financial data inputs
*(generated; full detail in `sector_data_requirements.csv`)* 47 essential and 13 supplementary inputs.

- **Essential, usually in yfinance (verify per ticker):** `cash`, `current_assets`, `current_debt`, `current_liabilities`, `inventory`, `long_term_debt`, `net_ppe`, `receivables`, `total_assets`, `total_debt`, `total_equity`, `total_liabilities`, `capex`, `cfo`, `depreciation`, `ebit`, `ebitda`, `interest_expense`, `net_income`, `net_income_cont_ops`, `pretax_income`, `revenue`, `daily_returns_1y`, `share_price_fye`, `shares_outstanding`
- **Essential, partial or inconsistent in yfinance:** `cwip`, `gross_ppe`, `other_current_assets`, `retained_earnings`, `st_investments`, `equity_issued`, `cogs`, `exceptional_items`, `raw_material_cost`, `sga`
- **Essential, not in yfinance (manual / free public source):** `audit_opinion`, `capitalised_borrowing_cost`, `contingent_liabilities`, `govt_incentive_income`, `govt_incentive_receivable`, `promoter_pledge_pct`, `related_party_transactions`, `freight_cost`, `power_fuel_cost`, `capacity`, `production_volume`, `sales_volume`

### 9. Data availability (yfinance and permitted free sources)
*(generated)* Coverage of essential inputs: 25/47 usually available in yfinance, 10/47 partial, 12/47 manual. Free sources for the rest:

- **NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations)** - https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- **Company annual reports and investor presentations (company websites / exchange filings)** - (company website)
- **Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites** - https://www.icra.in/

### 10. Limitations and conditions for not calculating
- Per-tonne metrics need sales volume in tonnes. Some companies report cement and clinker separately, so use the company's stated basis.
- Do not compute `capacity_utilisation` from year-end capacity in a year of large additions. Use time-weighted capacity.

---

## B8. Oil and gas (`oil_gas`)

**Sub-types:** upstream E&P, refining & marketing (including state-owned OMCs) and gas transmission/distribution. Each sub-type has different KPIs, so assign the sub-type first.

### 1. Important financial ratios and exact formulas
*(generated)* Core ratios. For financial institutions this includes the regulatory and asset-quality ratios; for other sectors, sector-specific ratios are listed under item 2.

| ID | Ratio | Exact formula | Evidence |
|---|---|---|---|
| `revenue_growth_yoy` | Revenue growth (YoY) | (Revenue_t - Revenue_t-1) / \|Revenue_t-1\| | standard |
| `ebitda_margin` | EBITDA margin | EBITDA / Revenue | standard |
| `roe` | Return on equity | PAT / Average shareholders' equity | standard |
| `roce` | Return on capital employed | EBIT / Average capital employed; capital employed = Total assets - Current liabilities | standard |
| `dio` | Days inventory outstanding | Average inventory / COGS x 365 | standard |
| `debt_to_equity` | Debt to equity | Total borrowings / Shareholders' equity | standard |
| `net_debt_to_ebitda` | Net debt / EBITDA | (Total borrowings - Cash - Current investments) / EBITDA | standard |
| `interest_coverage` | Interest coverage (EBIT) | EBIT / Finance costs | standard |
| `cfo_to_ebitda` | Cash conversion (CFO / EBITDA) | CFO / EBITDA | standard |
| `free_cash_flow` | Free cash flow | CFO - Capex | standard |
| `capex_to_depreciation` | Capex / Depreciation | Capex / Depreciation & amortisation | standard |
| `capex_intensity` | Capex intensity | Capex / Revenue | standard |
| `cwip_to_gross_block` | CWIP / gross block | Capital work-in-progress / Gross PPE | standard |

Supplementary or conditional ratios (formulas in Appendix E): `gross_margin`, `ebit_margin`, `pat_margin`, `roa`, `roic`, `effective_tax_rate`, `asset_turnover`, `fixed_asset_turnover`, `dso`, `dpo`, `cash_conversion_cycle`, `operating_wc_to_revenue`, `current_ratio`, `quick_ratio`, `cash_ratio`, `debt_to_assets`, `lease_adj_net_debt_to_ebitda`, `dscr`, `ffo_to_debt`, `fcf_margin`, `dividend_payout`, `employee_cost_ratio`, `intangibles_to_assets`, `goodwill_to_equity`.

### 2. Industry-specific performance indicators
*(generated)*

| | ID | Indicator | Definition | Evidence |
|---|---|---|---|---|
| ● | `capacity_utilisation` | Capacity utilisation | Production (or sales) volume / Installed capacity (time-weighted for additions) | industry |
| ● | `volume_growth` | Sales volume growth | (Volume_t / Volume_t-1) - 1 | industry |
| ○ | `realisation_per_unit` | Revenue realisation per unit | Revenue (relevant segment) / Units sold | industry |
| ◐ | `reserve_life` | Reserve life (years) | Proved reserves / Annual production | industry |
| ◐ | `reported_grm` | Reported gross refining margin | As reported (USD/bbl) | industry |

Other conventions to read from disclosures where available:
- **Refining:** throughput and GRM. Separate core GRM from inventory gains.
- **Marketing:** sales volume and per-unit marketing margin.
- **Upstream:** production, realisation per barrel of oil equivalent and lifting cost.
- **City gas:** volumes (mmscmd) and EBITDA per scm.

### 3. Earnings-quality indicators
*(generated)*

| | ID | Indicator | Formula / test | Evidence |
|---|---|---|---|---|
| ○ | `other_income_to_pbt` | Other income share of PBT | Other income / Profit before tax | standard |
| ● | `cfo_to_net_income` | CFO / PAT | CFO / Profit after tax | standard |
| ● | `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** |
| ● | `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** |
| ● | `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory |
| ● | `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory |
| ○ | `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory |
| ○ | `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry |
| ● | `accruals_cf_based` | Total accruals (cash-flow based) / avg assets | (Net income from continuing operations - CFO) / Average total assets | academic |
| ○ | `accruals_bs_sloan` | Total accruals (balance-sheet, Sloan 1996) | [(dCA - dCash) - (dCL - dCurrent borrowings - dTax payable) - Depreciation] / Average total assets | academic |
| ○ | `receivables_vs_revenue_growth` | Receivables growth minus revenue growth | (Receivables_t / Receivables_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ● | `inventory_vs_cogs_growth` | Inventory growth minus COGS growth | (Inventory_t / Inventory_t-1 - 1) - (COGS_t / COGS_t-1 - 1) | **proposed** |
| ○ | `implied_yield_on_cash` | Implied yield on cash and investments | Other income / Average (Cash + Current investments + Non-current investments if disclosed) | **proposed** |
| ● | `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** |
| ● | `capitalised_borrowing_cost_ratio` | Capitalised borrowing cost / total borrowing cost | Borrowing costs capitalised / (Finance costs in P&L + Borrowing costs capitalised) | **proposed** |
| ● | `depreciation_to_gross_ppe` | Depreciation / gross PPE | Depreciation / Gross block | academic |
| ◐ | `discretionary_accruals_mjones` | Discretionary accruals (modified Jones) | Residual of TA/A_t-1 = a1(1/A_t-1) + a2((dREV - dREC)/A_t-1) + a3(PPE/A_t-1), with coefficients estimated cross-sectionally per sector-year (REV change uses dREV in estimation, dREV - dREC in prediction per Dechow et al. 1995) | academic |
| ◐ | `core_grm` | Core GRM (ex inventory gains) | Reported GRM - Inventory gain per barrel (as disclosed) | industry |
| ● | `inventory_gain_share_ebitda` | Inventory gain/(loss) / EBITDA | Inventory gain/(loss) / EBITDA | **proposed** |
| ◐ | `govt_receivable_to_networth` | Government compensation receivable / net worth | Receivables from Government / Equity | **proposed** |

### 4. Financial and forensic red flags
*(generated)* Sector-specific flags:

| ID | Flag | Test | Rule type | Evidence |
|---|---|---|---|---|
| `rf_metals_inventory_gains` | Earnings driven by inventory valuation | inventory_gain_share_ebitda high relative to peers / own history | peer_relative | **proposed** |

Cross-sector flags that also apply: `rf_profit_cash_divergence`, `rf_receivables_outpace_revenue`, `rf_inventory_build`, `rf_soft_assets_rising`, `rf_depreciation_rate_drop`, `rf_other_income_dependence`, `rf_recurring_exceptionals`, `rf_negative_fcf_with_growth`, `rf_capitalised_interest`, `rf_related_party_financing`, `rf_contingent_liabilities`, `rf_promoter_pledge`, `rf_audit_issues`, `rf_rating_downgrade`, `rf_beneish_flag`, `rf_altman_distress_zone`, `rf_montier_multiple`, `rf_supplier_finance`.

### 5. Applicable financial distress models
- **Z''** (with core EBIT where disclosed) and naive DD.
- **Altman Z (1968)** is `interpret_with_caution`. Refiners have very high asset turnover, and state-owned OMCs benefit from implicit sovereign support, so accounting distress scores have a weak link to default.
- **For state-owned OMCs,** also monitor government compensation receivables and the policy environment, such as retail price controls and windfall-tax regimes.

### 6. Applicability of Altman, Beneish, Ohlson, Piotroski and Montier (plus other models)
*(generated, identical to `forensic_model_applicability.csv`)*

| Model | Applicability | Rationale | Required adjustment |
|---|---|---|---|
| Altman Z-Score (1968, public manufacturing) | **Interpret with caution** | Refining/marketing has very high X5; state-owned firms carry implicit sovereign support; upstream is extractive, not manufacturing. | Use Z'' and sector leverage metrics. |
| Altman Z''-Score (non-manufacturing / emerging-market variant) | **Applicable with adjustment** | Inventory gains/losses swing X3; government compensation receivables inflate X1 for marketers. | Use core EBIT (ex inventory gains) if disclosed; flag government receivables. |
| Beneish M-Score (8-variable) | **Interpret with caution** | Crude-price-driven SGI/GMI and inventory gains distort indexes. | – |
| Ohlson O-Score (1980, Model 1) | **Applicable with adjustment** | Industrial firm; requires the SIZE adaptation and FUTL proxy, so use for ranking and trend. | SIZE: USD conversion + US GDP deflator (1968=100), unit recorded; FUTL = CFO / total liabilities; report rank/trend, not probability. |
| Piotroski F-Score (9 binary signals) | **Applicable** | Signals defined for industrial firms. | – |
| Montier C-Score (6 binary signals) | **Applicable with adjustment** | Inventory days move with crude prices (valuation), not only volume. | Read C3 with inventory-gain disclosure. |
| Zmijewski probit model (1984) - optional | **Applicable with adjustment** | Simple leverage/profitability probit; same industrial-firm scope as Ohlson. | Disabled by default until coefficients are verified against Zmijewski (1984). |
| Naive distance to default (Bharath & Shumway 2008) | **Applicable** | Listed firm with traded equity and identifiable debt. | – |

### 7. Accounting and interpretation differences
- **Inventory gains and losses** from crude price movements pass through COGS (Ind AS 2). Reported GRM includes them.
- **Ind AS 106:** exploration costs may be capitalised or expensed depending on policy (successful-efforts-type vs full-cost-type). Compare upstream peers only on the same policy.
- **Government compensation** for under-recoveries is an Ind AS 20 grant or receivable.
- **Decommissioning provisions** fall under Ind AS 37.
- **Product subsidies and excise duties** affect whether revenue is presented gross or net.

### 8. Required financial data inputs
*(generated; full detail in `sector_data_requirements.csv`)* 41 essential and 20 supplementary inputs.

- **Essential, usually in yfinance (verify per ticker):** `cash`, `current_assets`, `current_debt`, `current_liabilities`, `inventory`, `long_term_debt`, `receivables`, `total_assets`, `total_debt`, `total_equity`, `total_liabilities`, `capex`, `cfo`, `depreciation`, `ebit`, `ebitda`, `interest_expense`, `net_income`, `net_income_cont_ops`, `pretax_income`, `revenue`, `daily_returns_1y`, `share_price_fye`, `shares_outstanding`
- **Essential, partial or inconsistent in yfinance:** `cwip`, `gross_ppe`, `other_current_assets`, `retained_earnings`, `st_investments`, `equity_issued`, `cogs`, `exceptional_items`
- **Essential, not in yfinance (manual / free public source):** `audit_opinion`, `capitalised_borrowing_cost`, `contingent_liabilities`, `inventory_gain_loss`, `promoter_pledge_pct`, `related_party_transactions`, `capacity`, `production_volume`, `sales_volume`

### 9. Data availability (yfinance and permitted free sources)
*(generated)* Coverage of essential inputs: 24/41 usually available in yfinance, 8/41 partial, 9/41 manual. Free sources for the rest:

- **NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations)** - https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- **Company annual reports and investor presentations (company websites / exchange filings)** - (company website)
- **Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites** - https://www.icra.in/
- **Petroleum Planning & Analysis Cell (crude/product prices, consumption, under-recoveries)** - https://ppac.gov.in/
- **Directorate General of Hydrocarbons (domestic oil and gas production)** - https://dghindia.gov.in/
- **Indian Bureau of Mines (monthly mineral statistics)** - https://ibm.gov.in/

PPAC publishes free data on prices, consumption and refinery throughput, and DGH publishes domestic production. Company GRMs and inventory gains are in quarterly results and presentations.

### 10. Limitations and conditions for not calculating
- Do not compute refining KPIs for upstream or gas companies. Sub-type gating is mandatory.
- Suppress Beneish flags in years of large crude-price swings unless the result is benchmarked against peers (`interpret_with_caution`).

---

## B9. Power and utilities (`power_utilities`)

**Sub-types:** regulated generation (cost-plus tariffs), merchant and renewable generation (PPA-based), transmission and distribution. These businesses are capital-intensive and carry high leverage by design. Regulated returns are set by tariff orders. Receivables from state distribution utilities (discoms) are the main credit risk.

### 1. Important financial ratios and exact formulas
*(generated)* Core ratios. For financial institutions this includes the regulatory and asset-quality ratios; for other sectors, sector-specific ratios are listed under item 2.

| ID | Ratio | Exact formula | Evidence |
|---|---|---|---|
| `revenue_growth_yoy` | Revenue growth (YoY) | (Revenue_t - Revenue_t-1) / \|Revenue_t-1\| | standard |
| `ebitda_margin` | EBITDA margin | EBITDA / Revenue | standard |
| `roe` | Return on equity | PAT / Average shareholders' equity | standard |
| `roce` | Return on capital employed | EBIT / Average capital employed; capital employed = Total assets - Current liabilities | standard |
| `dso` | Days sales outstanding | Average trade receivables / Revenue x 365 | standard |
| `debt_to_equity` | Debt to equity | Total borrowings / Shareholders' equity | standard |
| `net_debt_to_ebitda` | Net debt / EBITDA | (Total borrowings - Cash - Current investments) / EBITDA | standard |
| `interest_coverage` | Interest coverage (EBIT) | EBIT / Finance costs | standard |
| `dscr` | Debt service coverage ratio | (CFO + Interest paid) / (Interest paid + Scheduled principal repayment) | industry |
| `ffo_to_debt` | FFO / Debt | (CFO - Change in working capital) / Total borrowings | industry |
| `cfo_to_ebitda` | Cash conversion (CFO / EBITDA) | CFO / EBITDA | standard |
| `free_cash_flow` | Free cash flow | CFO - Capex | standard |
| `capex_to_depreciation` | Capex / Depreciation | Capex / Depreciation & amortisation | standard |
| `capex_intensity` | Capex intensity | Capex / Revenue | standard |
| `cwip_to_gross_block` | CWIP / gross block | Capital work-in-progress / Gross PPE | standard |

Supplementary or conditional ratios (formulas in Appendix E): `ebit_margin`, `pat_margin`, `roa`, `roic`, `effective_tax_rate`, `asset_turnover`, `fixed_asset_turnover`, `dpo`, `operating_wc_to_revenue`, `current_ratio`, `quick_ratio`, `cash_ratio`, `debt_to_assets`, `fcf_margin`, `dividend_payout`, `employee_cost_ratio`, `goodwill_to_equity`, `dso_incl_unbilled`.

### 2. Industry-specific performance indicators
*(generated)*

| | ID | Indicator | Definition | Evidence |
|---|---|---|---|---|
| ● | `plf` | Plant load factor | Actual generation / (Capacity x hours) | regulatory |
| ● | `receivable_days_discoms` | Receivable days on discom sales | Receivables from discoms / Revenue x 365 | industry |
| ◐ | `order_book_to_revenue` | Order book / TTM revenue (book-to-bill cover) | Closing order book / Trailing-12-month revenue | industry |
| ◐ | `capacity_utilisation` | Capacity utilisation | Production (or sales) volume / Installed capacity (time-weighted for additions) | industry |
| ◐ | `paf` | Plant availability factor | As defined in CERC/SERC tariff regulations | regulatory |
| ◐ | `return_on_regulated_equity` | Return on regulated equity | PAT (regulated business) / Average regulated equity | industry |
| ◐ | `atc_losses` | AT&C losses | As reported (distribution) | regulatory |

For renewables, the reported **CUF** (capacity utilisation factor) replaces PLF. Read it from company disclosures. **PPA tenure and counterparty mix** (central PSU vs state discom) matter for credit quality.

### 3. Earnings-quality indicators
*(generated)*

| | ID | Indicator | Formula / test | Evidence |
|---|---|---|---|---|
| ○ | `other_income_to_pbt` | Other income share of PBT | Other income / Profit before tax | standard |
| ● | `cfo_to_net_income` | CFO / PAT | CFO / Profit after tax | standard |
| ◐ | `contract_assets_to_revenue` | Contract assets (unbilled) / revenue | (Contract assets + Unbilled revenue) / Revenue | regulatory |
| ● | `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** |
| ● | `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** |
| ● | `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory |
| ● | `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory |
| ○ | `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory |
| ○ | `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry |
| ● | `accruals_cf_based` | Total accruals (cash-flow based) / avg assets | (Net income from continuing operations - CFO) / Average total assets | academic |
| ○ | `accruals_bs_sloan` | Total accruals (balance-sheet, Sloan 1996) | [(dCA - dCash) - (dCL - dCurrent borrowings - dTax payable) - Depreciation] / Average total assets | academic |
| ● | `receivables_vs_revenue_growth` | Receivables growth minus revenue growth | (Receivables_t / Receivables_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ◐ | `unbilled_vs_revenue_growth` | Unbilled revenue growth minus revenue growth | (Contract assets_t / Contract assets_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ○ | `implied_yield_on_cash` | Implied yield on cash and investments | Other income / Average (Cash + Current investments + Non-current investments if disclosed) | **proposed** |
| ● | `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** |
| ● | `capitalised_borrowing_cost_ratio` | Capitalised borrowing cost / total borrowing cost | Borrowing costs capitalised / (Finance costs in P&L + Borrowing costs capitalised) | **proposed** |
| ● | `depreciation_to_gross_ppe` | Depreciation / gross PPE | Depreciation / Gross block | academic |
| ◐ | `discretionary_accruals_mjones` | Discretionary accruals (modified Jones) | Residual of TA/A_t-1 = a1(1/A_t-1) + a2((dREV - dREC)/A_t-1) + a3(PPE/A_t-1), with coefficients estimated cross-sectionally per sector-year (REV change uses dREV in estimation, dREV - dREC in prediction per Dechow et al. 1995) | academic |
| ◐ | `govt_receivable_to_networth` | Government compensation receivable / net worth | Receivables from Government / Equity | **proposed** |
| ● | `lps_income_to_pbt` | Late payment surcharge income / PBT | LPS income / PBT | **proposed** |
| ● | `regulatory_deferral_to_networth` | Regulatory deferral balances / net worth | Net regulatory deferral account debit balance / Equity | **proposed** |
| ◐ | `claims_recognised_to_networth` | Claims recognised / net worth | Claims/arbitration amounts recognised in receivables / Equity | **proposed** |
| ○ | `group_loans_guarantees_to_networth` | Loans + guarantees to group entities / net worth | (Loans and advances to group SPVs + Guarantees given) / Equity | **proposed** |

### 4. Financial and forensic red flags
*(generated)* Sector-specific flags:

| ID | Flag | Test | Rule type | Evidence |
|---|---|---|---|---|
| `rf_power_receivables` | Rising discom receivables / LPS dependence | receivable_days_discoms increased OR lps_income_to_pbt increased | directional | **proposed** |
| `rf_power_regulatory_assets` | Growing regulatory deferral balances | regulatory_deferral_to_networth increased | directional | **proposed** |
| `rf_infra_claims` | Claims and arbitration awards in revenue | claims_recognised_to_networth increased | directional | **proposed** |

Cross-sector flags that also apply: `rf_profit_cash_divergence`, `rf_receivables_outpace_revenue`, `rf_inventory_build`, `rf_soft_assets_rising`, `rf_depreciation_rate_drop`, `rf_other_income_dependence`, `rf_recurring_exceptionals`, `rf_negative_fcf_with_growth`, `rf_capitalised_interest`, `rf_related_party_financing`, `rf_contingent_liabilities`, `rf_promoter_pledge`, `rf_audit_issues`, `rf_rating_downgrade`, `rf_beneish_flag`, `rf_altman_distress_zone`, `rf_montier_multiple`, `rf_supplier_finance`.

### 5. Applicable financial distress models
- **Altman Z (1968) is not applicable.** Its manufacturing calibration penalises the low asset turnover and high leverage that are structural features of utilities.
- **Z''** may be shown with caution.
- **Primary tools** are lender and rating-agency coverage metrics: `dscr`, `ffo_to_debt`, `interest_coverage`, receivable days on discoms and regulatory deferral balances. These are industry conventions and carry no thresholds in this framework.
- **Naive DD** is applicable for listed companies.

### 6. Applicability of Altman, Beneish, Ohlson, Piotroski and Montier (plus other models)
*(generated, identical to `forensic_model_applicability.csv`)*

| Model | Applicability | Rationale | Required adjustment |
|---|---|---|---|
| Altman Z-Score (1968, public manufacturing) | **Not applicable** | Regulated, capital-intensive utilities with structurally low asset turnover and high leverage were not in the model population; scores are systematically low without implying distress. | – |
| Altman Z''-Score (non-manufacturing / emerging-market variant) | **Interpret with caution** | Removes the asset-turnover penalty, but high regulated leverage still depresses X4; regulatory deferral balances affect X1/X2. | Read with DSCR and receivable days. |
| Beneish M-Score (8-variable) | **Interpret with caution** | Regulatory deferral balances and tariff true-ups move AQI and TATA. | Exclude regulatory deferral balances from 'other assets' in AQI; document. |
| Ohlson O-Score (1980, Model 1) | **Interpret with caution** | Utilities were excluded from Ohlson's estimation sample; regulated leverage raises TLTA structurally. | – |
| Piotroski F-Score (9 binary signals) | **Interpret with caution** | Regulated returns, capex-driven leverage and frequent equity infusions (PSUs) make F_dLEVER/F_EQ_OFFER uninformative. | – |
| Montier C-Score (6 binary signals) | **Interpret with caution** | Little inventory; regulated capex drives asset growth. | – |
| Zmijewski probit model (1984) - optional | **Interpret with caution** | Regulated leverage dominates TLTA. | – |
| Naive distance to default (Bharath & Shumway 2008) | **Applicable** | Listed firm with traded equity and identifiable debt. | – |

### 7. Accounting and interpretation differences
- **Ind AS 114** allows rate-regulated entities to carry regulatory deferral account balances. These are amounts expected to be recovered or refunded through future tariffs, and they are shown separately from other assets and liabilities.
- **Tariff true-ups** and late-payment surcharge (LPS) income are recognised under Ind AS 115 when collectability criteria are met.
- **Capitalisation of borrowing costs** (Ind AS 23) on long-gestation projects.
- **Some PPAs contain leases** (Ind AS 116 / service-concession analysis).
- **Large PSU utilities** may have government-guaranteed borrowings.

### 8. Required financial data inputs
*(generated; full detail in `sector_data_requirements.csv`)* 37 essential and 30 supplementary inputs.

- **Essential, usually in yfinance (verify per ticker):** `cash`, `current_debt`, `current_liabilities`, `long_term_debt`, `receivables`, `total_assets`, `total_debt`, `total_equity`, `capex`, `cfo`, `depreciation`, `ebit`, `ebitda`, `interest_expense`, `net_income`, `net_income_cont_ops`, `pretax_income`, `revenue`, `daily_returns_1y`, `share_price_fye`, `shares_outstanding`
- **Essential, partial or inconsistent in yfinance:** `cwip`, `gross_ppe`, `st_investments`, `change_in_working_capital`, `interest_paid`, `exceptional_items`
- **Essential, not in yfinance (manual / free public source):** `regulatory_deferral_balance`, `audit_opinion`, `capitalised_borrowing_cost`, `contingent_liabilities`, `debt_repayment_due`, `lps_income`, `promoter_pledge_pct`, `receivables_discoms`, `related_party_transactions`, `plf`

### 9. Data availability (yfinance and permitted free sources)
*(generated)* Coverage of essential inputs: 21/37 usually available in yfinance, 6/37 partial, 10/37 manual. Free sources for the rest:

- **NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations)** - https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- **Company annual reports and investor presentations (company websites / exchange filings)** - (company website)
- **Ministry of Power (late-payment-surcharge / dues data, sector updates)** - https://powermin.gov.in/
- **Central Electricity Authority (installed capacity, generation, PLF reports)** - https://cea.nic.in/
- **Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites** - https://www.icra.in/

CEA publishes plant-level generation and PLF data free of charge, and the Ministry of Power publishes discom dues data. Company regulated equity and regulatory deferral balances come from annual reports.

### 10. Limitations and conditions for not calculating
- Never compute Altman Z (1968) for this sector (`not_applicable`).
- PLF is uninformative for regulated thermal plants paid on availability (PAF). Display it only with that caveat.
- `return_on_regulated_equity` is conditional on regulated equity being disclosed.

---

## B10. Infrastructure (`infrastructure`)

**Sub-types:** EPC contractors, road BOT/HAM developers, and ports/airports operators. The defining features are over-time revenue recognition, contract assets, retention money, claims and support for group SPVs.

### 1. Important financial ratios and exact formulas
*(generated)* Core ratios. For financial institutions this includes the regulatory and asset-quality ratios; for other sectors, sector-specific ratios are listed under item 2.

| ID | Ratio | Exact formula | Evidence |
|---|---|---|---|
| `revenue_growth_yoy` | Revenue growth (YoY) | (Revenue_t - Revenue_t-1) / \|Revenue_t-1\| | standard |
| `ebitda_margin` | EBITDA margin | EBITDA / Revenue | standard |
| `roe` | Return on equity | PAT / Average shareholders' equity | standard |
| `roce` | Return on capital employed | EBIT / Average capital employed; capital employed = Total assets - Current liabilities | standard |
| `dso` | Days sales outstanding | Average trade receivables / Revenue x 365 | standard |
| `dpo` | Days payables outstanding | Average trade payables / COGS x 365 | standard |
| `cash_conversion_cycle` | Cash conversion cycle | DSO + DIO - DPO | standard |
| `debt_to_equity` | Debt to equity | Total borrowings / Shareholders' equity | standard |
| `net_debt_to_ebitda` | Net debt / EBITDA | (Total borrowings - Cash - Current investments) / EBITDA | standard |
| `interest_coverage` | Interest coverage (EBIT) | EBIT / Finance costs | standard |
| `dscr` | Debt service coverage ratio | (CFO + Interest paid) / (Interest paid + Scheduled principal repayment) | industry |
| `cfo_to_ebitda` | Cash conversion (CFO / EBITDA) | CFO / EBITDA | standard |
| `free_cash_flow` | Free cash flow | CFO - Capex | standard |
| `dso_incl_unbilled` | DSO including unbilled revenue | (Trade receivables + Contract assets) / Revenue x 365 | industry |

Supplementary or conditional ratios (formulas in Appendix E): `gross_margin`, `ebit_margin`, `pat_margin`, `roa`, `roic`, `effective_tax_rate`, `asset_turnover`, `fixed_asset_turnover`, `dio`, `operating_wc_to_revenue`, `current_ratio`, `quick_ratio`, `cash_ratio`, `debt_to_assets`, `ffo_to_debt`, `fcf_margin`, `capex_to_depreciation`, `capex_intensity`, `dividend_payout`, `employee_cost_ratio`, `intangibles_to_assets`, `goodwill_to_equity`, `cwip_to_gross_block`.

### 2. Industry-specific performance indicators
*(generated)*

| | ID | Indicator | Definition | Evidence |
|---|---|---|---|---|
| ● | `order_book_to_revenue` | Order book / TTM revenue (book-to-bill cover) | Closing order book / Trailing-12-month revenue | industry |
| ● | `order_inflow_growth` | Order inflow growth | Order inflow_t / Order inflow_t-1 - 1 | industry |
| ● | `retention_to_revenue` | Retention money receivable / revenue | Retention receivables / Revenue | industry |
| ◐ | `customer_concentration_top` | Top-customer revenue share | Revenue from top customer(s) / Revenue | industry |

### 3. Earnings-quality indicators
*(generated)*

| | ID | Indicator | Formula / test | Evidence |
|---|---|---|---|---|
| ○ | `other_income_to_pbt` | Other income share of PBT | Other income / Profit before tax | standard |
| ● | `cfo_to_net_income` | CFO / PAT | CFO / Profit after tax | standard |
| ● | `contract_assets_to_revenue` | Contract assets (unbilled) / revenue | (Contract assets + Unbilled revenue) / Revenue | regulatory |
| ● | `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** |
| ● | `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** |
| ● | `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory |
| ● | `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory |
| ○ | `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory |
| ○ | `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry |
| ● | `accruals_cf_based` | Total accruals (cash-flow based) / avg assets | (Net income from continuing operations - CFO) / Average total assets | academic |
| ○ | `accruals_bs_sloan` | Total accruals (balance-sheet, Sloan 1996) | [(dCA - dCash) - (dCL - dCurrent borrowings - dTax payable) - Depreciation] / Average total assets | academic |
| ● | `receivables_vs_revenue_growth` | Receivables growth minus revenue growth | (Receivables_t / Receivables_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ○ | `inventory_vs_cogs_growth` | Inventory growth minus COGS growth | (Inventory_t / Inventory_t-1 - 1) - (COGS_t / COGS_t-1 - 1) | **proposed** |
| ● | `unbilled_vs_revenue_growth` | Unbilled revenue growth minus revenue growth | (Contract assets_t / Contract assets_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ○ | `implied_yield_on_cash` | Implied yield on cash and investments | Other income / Average (Cash + Current investments + Non-current investments if disclosed) | **proposed** |
| ● | `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** |
| ● | `capitalised_borrowing_cost_ratio` | Capitalised borrowing cost / total borrowing cost | Borrowing costs capitalised / (Finance costs in P&L + Borrowing costs capitalised) | **proposed** |
| ○ | `depreciation_to_gross_ppe` | Depreciation / gross PPE | Depreciation / Gross block | academic |
| ◐ | `discretionary_accruals_mjones` | Discretionary accruals (modified Jones) | Residual of TA/A_t-1 = a1(1/A_t-1) + a2((dREV - dREC)/A_t-1) + a3(PPE/A_t-1), with coefficients estimated cross-sectionally per sector-year (REV change uses dREV in estimation, dREV - dREC in prediction per Dechow et al. 1995) | academic |
| ● | `claims_recognised_to_networth` | Claims recognised / net worth | Claims/arbitration amounts recognised in receivables / Equity | **proposed** |
| ● | `group_loans_guarantees_to_networth` | Loans + guarantees to group entities / net worth | (Loans and advances to group SPVs + Guarantees given) / Equity | **proposed** |

### 4. Financial and forensic red flags
*(generated)* Sector-specific flags:

| ID | Flag | Test | Rule type | Evidence |
|---|---|---|---|---|
| `rf_it_unbilled` | Unbilled revenue outpacing revenue | unbilled_vs_revenue_growth > 0 for consecutive periods | directional | **proposed** |
| `rf_infra_claims` | Claims and arbitration awards in revenue | claims_recognised_to_networth increased | directional | **proposed** |
| `rf_infra_spv_support` | Support to group SPVs | group_loans_guarantees_to_networth increased | directional | **proposed** |

Cross-sector flags that also apply: `rf_profit_cash_divergence`, `rf_receivables_outpace_revenue`, `rf_inventory_build`, `rf_soft_assets_rising`, `rf_depreciation_rate_drop`, `rf_other_income_dependence`, `rf_recurring_exceptionals`, `rf_negative_fcf_with_growth`, `rf_capitalised_interest`, `rf_related_party_financing`, `rf_contingent_liabilities`, `rf_promoter_pledge`, `rf_audit_issues`, `rf_rating_downgrade`, `rf_beneish_flag`, `rf_altman_distress_zone`, `rf_montier_multiple`, `rf_supplier_finance`.

### 5. Applicable financial distress models
- **Altman Z (1968)** with an adjustment, for standalone EPC entities only. Contract assets inflate X1.
- **Z''** for concession holders.
- **Corroborate with:** DSCR, interest coverage and naive DD.
- **Look-through leverage:** EPC distress often comes from guarantees and loans to group SPVs, so `group_loans_guarantees_to_networth` should be read alongside the scores.

### 6. Applicability of Altman, Beneish, Ohlson, Piotroski and Montier (plus other models)
*(generated, identical to `forensic_model_applicability.csv`)*

| Model | Applicability | Rationale | Required adjustment |
|---|---|---|---|
| Altman Z-Score (1968, public manufacturing) | **Applicable with adjustment** | EPC contract assets and retention money sit in current assets and lift X1; BOT/HAM concession assets are financial or intangible assets. | Use standalone EPC entity; disclose treatment of contract assets. |
| Altman Z''-Score (non-manufacturing / emerging-market variant) | **Applicable with adjustment** | Concession holders' financial assets (HAM) are long-dated receivables; EPC contract assets inflate X1. | Disclose contract-asset and concession-asset treatment. |
| Beneish M-Score (8-variable) | **Applicable with adjustment** | Revenue recognised over time creates contract assets that substitute for receivables. | Include contract assets and retention money in DSRI receivables. |
| Ohlson O-Score (1980, Model 1) | **Applicable with adjustment** | Industrial firm; requires the SIZE adaptation and FUTL proxy, so use for ranking and trend. | SIZE: USD conversion + US GDP deflator (1968=100), unit recorded; FUTL = CFO / total liabilities; report rank/trend, not probability. |
| Piotroski F-Score (9 binary signals) | **Applicable with adjustment** | Gross margin is project-mix driven; current ratio inflated by contract assets. | Replace F_dMARGIN with EBITDA margin change; document. |
| Montier C-Score (6 binary signals) | **Applicable with adjustment** | Contract assets substitute for receivables. | Use receivables + contract assets in C2. |
| Zmijewski probit model (1984) - optional | **Applicable with adjustment** | Simple leverage/profitability probit; same industrial-firm scope as Ohlson. | Disabled by default until coefficients are verified against Zmijewski (1984). |
| Naive distance to default (Bharath & Shumway 2008) | **Applicable** | Listed firm with traded equity and identifiable debt. | – |

### 7. Accounting and interpretation differences
- **Ind AS 115 over-time recognition** (typically a cost-to-cost input method). Estimates of total contract cost drive margins. Onerous-contract losses must be provided for immediately (Ind AS 37).
- **Claims, variations and arbitration awards** are variable consideration. They may be recognised only to the extent that a significant reversal is highly unlikely.
- **Appendix D to Ind AS 115 (service concession arrangements):** the operator recognises a **financial asset** (unconditional right to cash from the grantor, as in HAM annuities), an **intangible asset** (right to charge users, as in toll roads), or both.
  - Under the financial-asset model, finance income accrues on the receivable.
  - Under the intangible model, the asset is amortised and borrowing costs during construction are capitalised.
  - Identical projects can therefore show very different P&L profiles (`kpmg_sca2026`).

### 8. Required financial data inputs
*(generated; full detail in `sector_data_requirements.csv`)* 48 essential and 13 supplementary inputs.

- **Essential, usually in yfinance (verify per ticker):** `cash`, `current_assets`, `current_debt`, `current_liabilities`, `inventory`, `long_term_debt`, `net_ppe`, `payables`, `receivables`, `total_assets`, `total_debt`, `total_equity`, `total_liabilities`, `capex`, `cfo`, `depreciation`, `ebit`, `ebitda`, `interest_expense`, `net_income`, `net_income_cont_ops`, `pretax_income`, `revenue`, `daily_returns_1y`, `share_price_fye`, `shares_outstanding`
- **Essential, partial or inconsistent in yfinance:** `gross_ppe`, `other_current_assets`, `retained_earnings`, `st_investments`, `equity_issued`, `interest_paid`, `cogs`, `exceptional_items`, `sga`
- **Essential, not in yfinance (manual / free public source):** `contract_assets`, `audit_opinion`, `capitalised_borrowing_cost`, `claims_recognised`, `contingent_liabilities`, `debt_repayment_due`, `guarantees_given`, `loans_to_group_spvs`, `promoter_pledge_pct`, `related_party_transactions`, `retention_receivables`, `order_book`, `order_inflow`

### 9. Data availability (yfinance and permitted free sources)
*(generated)* Coverage of essential inputs: 26/48 usually available in yfinance, 9/48 partial, 13/48 manual. Free sources for the rest:

- **NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations)** - https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- **Company annual reports and investor presentations (company websites / exchange filings)** - (company website)
- **Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites** - https://www.icra.in/

### 10. Limitations and conditions for not calculating
- Use Beneish DSRI and `dso` **including** contract assets. Never use receivables alone.
- Do not compare EBITDA margins between financial-asset and intangible-asset concession models.
- Suppress Piotroski ΔMARGIN for EPC companies and use the modified F-score.

---

## B11. Real estate (`real_estate`)

**Sub-types:** residential developers, commercial/annuity landlords and diversified developers. Most Indian residential developers recognise revenue **at a point in time (on completion or handover)** under Ind AS 115. Reported revenue therefore lags economic activity by years, and pre-sales and collections become the operating metrics.

### 1. Important financial ratios and exact formulas
*(generated)* Core ratios. For financial institutions this includes the regulatory and asset-quality ratios; for other sectors, sector-specific ratios are listed under item 2.

| ID | Ratio | Exact formula | Evidence |
|---|---|---|---|
| `roe` | Return on equity | PAT / Average shareholders' equity | standard |
| `roce` | Return on capital employed | EBIT / Average capital employed; capital employed = Total assets - Current liabilities | standard |
| `debt_to_equity` | Debt to equity | Total borrowings / Shareholders' equity | standard |
| `interest_coverage` | Interest coverage (EBIT) | EBIT / Finance costs | standard |
| `dscr` | Debt service coverage ratio | (CFO + Interest paid) / (Interest paid + Scheduled principal repayment) | industry |
| `free_cash_flow` | Free cash flow | CFO - Capex | standard |

Supplementary or conditional ratios (formulas in Appendix E): `revenue_growth_yoy`, `gross_margin`, `ebitda_margin`, `ebit_margin`, `pat_margin`, `roa`, `roic`, `effective_tax_rate`, `asset_turnover`, `dso`, `dio`, `operating_wc_to_revenue`, `current_ratio`, `cash_ratio`, `debt_to_assets`, `net_debt_to_ebitda`, `ffo_to_debt`, `cfo_to_ebitda`, `fcf_margin`, `dividend_payout`, `employee_cost_ratio`, `goodwill_to_equity`.

### 2. Industry-specific performance indicators
*(generated)*

| | ID | Indicator | Definition | Evidence |
|---|---|---|---|---|
| ● | `presales_growth` | Pre-sales (bookings) growth | Pre-sales value_t / Pre-sales value_t-1 - 1 | industry |
| ● | `collections_to_presales` | Collections / pre-sales | Customer collections / Pre-sales value | industry |
| ● | `realisation_per_sqft` | Realisation per sq ft | Pre-sales value / Pre-sales area | industry |
| ● | `inventory_overhang_months` | Unsold inventory overhang (months) | Unsold inventory value / Average monthly pre-sales value | industry |
| ● | `net_debt_to_collections` | Net debt / annual collections | (Total borrowings - Cash - Current investments) / Collections | **proposed** |
| ● | `customer_advances_to_inventory` | Customer advances / inventory | Contract liabilities (advances) / Inventory | industry |
| ◐ | `rental_occupancy` | Rental portfolio occupancy | As reported | industry |

### 3. Earnings-quality indicators
*(generated)*

| | ID | Indicator | Formula / test | Evidence |
|---|---|---|---|---|
| ○ | `other_income_to_pbt` | Other income share of PBT | Other income / Profit before tax | standard |
| ◐ | `cfo_to_net_income` | CFO / PAT | CFO / Profit after tax | standard |
| ◐ | `contract_assets_to_revenue` | Contract assets (unbilled) / revenue | (Contract assets + Unbilled revenue) / Revenue | regulatory |
| ● | `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** |
| ● | `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** |
| ● | `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory |
| ● | `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory |
| ○ | `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory |
| ○ | `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry |
| ◐ | `accruals_cf_based` | Total accruals (cash-flow based) / avg assets | (Net income from continuing operations - CFO) / Average total assets | academic |
| ◐ | `accruals_bs_sloan` | Total accruals (balance-sheet, Sloan 1996) | [(dCA - dCash) - (dCL - dCurrent borrowings - dTax payable) - Depreciation] / Average total assets | academic |
| ◐ | `receivables_vs_revenue_growth` | Receivables growth minus revenue growth | (Receivables_t / Receivables_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ◐ | `inventory_vs_cogs_growth` | Inventory growth minus COGS growth | (Inventory_t / Inventory_t-1 - 1) - (COGS_t / COGS_t-1 - 1) | **proposed** |
| ◐ | `unbilled_vs_revenue_growth` | Unbilled revenue growth minus revenue growth | (Contract assets_t / Contract assets_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ○ | `implied_yield_on_cash` | Implied yield on cash and investments | Other income / Average (Cash + Current investments + Non-current investments if disclosed) | **proposed** |
| ● | `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** |
| ● | `capitalised_borrowing_cost_ratio` | Capitalised borrowing cost / total borrowing cost | Borrowing costs capitalised / (Finance costs in P&L + Borrowing costs capitalised) | **proposed** |
| ◐ | `discretionary_accruals_mjones` | Discretionary accruals (modified Jones) | Residual of TA/A_t-1 = a1(1/A_t-1) + a2((dREV - dREC)/A_t-1) + a3(PPE/A_t-1), with coefficients estimated cross-sectionally per sector-year (REV change uses dREV in estimation, dREV - dREC in prediction per Dechow et al. 1995) | academic |
| ● | `group_loans_guarantees_to_networth` | Loans + guarantees to group entities / net worth | (Loans and advances to group SPVs + Guarantees given) / Equity | **proposed** |

### 4. Financial and forensic red flags
*(generated)* Sector-specific flags:

| ID | Flag | Test | Rule type | Evidence |
|---|---|---|---|---|
| `rf_infra_spv_support` | Support to group SPVs | group_loans_guarantees_to_networth increased | directional | **proposed** |
| `rf_re_collections_lag` | Collections lag pre-sales | collections_to_presales falling for N periods | persistence | **proposed** |
| `rf_re_inventory_overhang` | Rising unsold inventory overhang | inventory_overhang_months increased | directional | industry |
| `rf_re_land_advances` | Large land advances / JDAs with related parties | Land advances or deposits to related parties disclosed and rising | disclosure | **proposed** |

Cross-sector flags that also apply: `rf_profit_cash_divergence`, `rf_receivables_outpace_revenue`, `rf_inventory_build`, `rf_soft_assets_rising`, `rf_depreciation_rate_drop`, `rf_other_income_dependence`, `rf_recurring_exceptionals`, `rf_negative_fcf_with_growth`, `rf_capitalised_interest`, `rf_related_party_financing`, `rf_contingent_liabilities`, `rf_promoter_pledge`, `rf_audit_issues`, `rf_rating_downgrade`, `rf_beneish_flag`, `rf_altman_distress_zone`, `rf_montier_multiple`, `rf_supplier_finance`.

### 5. Applicable financial distress models
- **Altman Z (1968) is not applicable.** Z'' and Ohlson are `interpret_with_caution`.
- **Primary distress indicators:**
  - Net debt / annual collections (`net_debt_to_collections`). This is proposed as a substitute for net debt/EBITDA under completion accounting.
  - Collections vs pre-sales.
  - Unsold inventory overhang.
  - Guarantees and loans to group entities.
  - Naive DD.

### 6. Applicability of Altman, Beneish, Ohlson, Piotroski and Montier (plus other models)
*(generated, identical to `forensic_model_applicability.csv`)*

| Model | Applicability | Rationale | Required adjustment |
|---|---|---|---|
| Altman Z-Score (1968, public manufacturing) | **Not applicable** | Inventory-heavy balance sheet and completion-based revenue make X3 and X5 lumpy and non-comparable. | – |
| Altman Z''-Score (non-manufacturing / emerging-market variant) | **Interpret with caution** | Removes X5, but X1 is inflated by project inventory and X3 depends on completion timing. | Use 3-year average EBIT/TA; read with collections metrics. |
| Beneish M-Score (8-variable) | **Interpret with caution** | Completion-based recognition makes SGI/DSRI swing with project handovers; land advances inflate AQI. | Prefer red-flag tests on collections, advances and related-party land deals. |
| Ohlson O-Score (1980, Model 1) | **Interpret with caution** | Lumpy NI under completion accounting drives NITA, INTWO and CHIN. | – |
| Piotroski F-Score (9 binary signals) | **Interpret with caution** | Completion accounting makes ROA, margin and turnover signals lumpy. | – |
| Montier C-Score (6 binary signals) | **Interpret with caution** | Inventory is land and work-in-progress; asset growth reflects land buying. | – |
| Zmijewski probit model (1984) - optional | **Interpret with caution** | Lumpy ROA. | – |
| Naive distance to default (Bharath & Shumway 2008) | **Applicable** | Listed firm with traded equity and identifiable debt. | – |

### 7. Accounting and interpretation differences
- **Ind AS 115:** whether a contract qualifies for over-time recognition depends on whether the developer has an enforceable right to payment for work completed. Most Indian residential contracts were assessed as point-in-time when Ind AS 115 was adopted, which caused large transition adjustments.
- **Significant financing component:** customer advances under time-linked payment plans may accrue notional interest.
- **Inventory** (land, construction WIP and finished units) is measured at the lower of cost and NRV (Ind AS 2). Write-downs are judgemental.
- **Joint development agreements (JDAs)** and revenue-share or area-share structures complicate revenue and inventory.
- **Investment property** (Ind AS 40) is carried at cost in India, with fair value disclosed. Rental-asset values are therefore not on the balance sheet.

### 8. Required financial data inputs
*(generated; full detail in `sector_data_requirements.csv`)* 34 essential and 25 supplementary inputs.

- **Essential, usually in yfinance (verify per ticker):** `cash`, `current_debt`, `current_liabilities`, `inventory`, `long_term_debt`, `total_assets`, `total_debt`, `total_equity`, `capex`, `cfo`, `ebit`, `interest_expense`, `net_income`, `pretax_income`, `revenue`, `daily_returns_1y`, `share_price_fye`, `shares_outstanding`
- **Essential, partial or inconsistent in yfinance:** `st_investments`, `interest_paid`, `exceptional_items`
- **Essential, not in yfinance (manual / free public source):** `customer_advances`, `audit_opinion`, `capitalised_borrowing_cost`, `contingent_liabilities`, `debt_repayment_due`, `guarantees_given`, `loans_to_group_spvs`, `promoter_pledge_pct`, `related_party_transactions`, `collections`, `presales_area`, `presales_value`, `unsold_inventory_value`

### 9. Data availability (yfinance and permitted free sources)
*(generated)* Coverage of essential inputs: 18/34 usually available in yfinance, 3/34 partial, 13/34 manual. Free sources for the rest:

- **NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations)** - https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- **Company annual reports and investor presentations (company websites / exchange filings)** - (company website)
- **State RERA portals (e.g. MahaRERA) - project registration, quarterly progress, complaints** - https://maharera.maharashtra.gov.in/
- **Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites** - https://www.icra.in/

Pre-sales, collections, launches and inventory come from quarterly investor presentations. State RERA portals provide project-level registrations and quarterly progress for cross-checking.

### 10. Limitations and conditions for not calculating
- Do not compute `revenue_growth_yoy` as an operating indicator, or `net_debt_to_ebitda`, `current_ratio` or `asset_turnover`, as headline metrics. They are flagged conditional or not applicable.
- Pre-sales definitions differ between companies (gross or net of cancellations, inclusion of JDA partner share). Compare only like-for-like.

---

## B12. Telecommunications (`telecom`)

**Sub-types:** wireless operators, tower companies and fixed/enterprise operators. Telecom has very high capital intensity. Spectrum is the dominant intangible asset, lease-heavy tower contracts sit under Ind AS 116, and regulatory dues (AGR) are a material liability.

### 1. Important financial ratios and exact formulas
*(generated)* Core ratios. For financial institutions this includes the regulatory and asset-quality ratios; for other sectors, sector-specific ratios are listed under item 2.

| ID | Ratio | Exact formula | Evidence |
|---|---|---|---|
| `revenue_growth_yoy` | Revenue growth (YoY) | (Revenue_t - Revenue_t-1) / \|Revenue_t-1\| | standard |
| `ebitda_margin` | EBITDA margin | EBITDA / Revenue | standard |
| `roe` | Return on equity | PAT / Average shareholders' equity | standard |
| `roce` | Return on capital employed | EBIT / Average capital employed; capital employed = Total assets - Current liabilities | standard |
| `debt_to_equity` | Debt to equity | Total borrowings / Shareholders' equity | standard |
| `net_debt_to_ebitda` | Net debt / EBITDA | (Total borrowings - Cash - Current investments) / EBITDA | standard |
| `lease_adj_net_debt_to_ebitda` | Lease-adjusted net debt / EBITDA | (Total borrowings + Lease liabilities - Cash - Current investments) / EBITDA (post-Ind AS 116) | standard |
| `interest_coverage` | Interest coverage (EBIT) | EBIT / Finance costs | standard |
| `ffo_to_debt` | FFO / Debt | (CFO - Change in working capital) / Total borrowings | industry |
| `cfo_to_ebitda` | Cash conversion (CFO / EBITDA) | CFO / EBITDA | standard |
| `free_cash_flow` | Free cash flow | CFO - Capex | standard |
| `capex_to_depreciation` | Capex / Depreciation | Capex / Depreciation & amortisation | standard |
| `capex_intensity` | Capex intensity | Capex / Revenue | standard |
| `intangibles_to_assets` | Intangibles / total assets | (Goodwill + Other intangibles) / Total assets | standard |
| `cwip_to_gross_block` | CWIP / gross block | Capital work-in-progress / Gross PPE | standard |
| `ebitda_margin_pre_ind_as_116` | EBITDA margin pre-Ind AS 116 | (EBITDA - Lease payments) / Revenue | industry |

Supplementary or conditional ratios (formulas in Appendix E): `ebit_margin`, `pat_margin`, `roa`, `roic`, `effective_tax_rate`, `asset_turnover`, `fixed_asset_turnover`, `dso`, `dpo`, `operating_wc_to_revenue`, `current_ratio`, `quick_ratio`, `cash_ratio`, `debt_to_assets`, `dscr`, `fcf_margin`, `dividend_payout`, `employee_cost_ratio`, `goodwill_to_equity`.

### 2. Industry-specific performance indicators
*(generated)*

| | ID | Indicator | Definition | Evidence |
|---|---|---|---|---|
| ● | `arpu` | ARPU (monthly) | Service revenue / Average subscribers / Months in period | industry |
| ● | `churn_rate` | Monthly churn (reported) | As reported | industry |
| ● | `subscriber_growth` | Subscriber growth | Closing subs_t / Closing subs_t-1 - 1 | industry |
| ● | `net_debt_incl_spectrum_to_ebitda` | Net debt incl. spectrum & AGR liabilities / EBITDA | (Borrowings + Lease liabilities + Deferred spectrum & AGR obligations - Cash) / EBITDA | industry |
| ○ | `rent_to_revenue` | Lease payments / revenue | Lease cash payments / Revenue | industry |
| ◐ | `tenancy_ratio` | Tower tenancy ratio | Tenancies / Towers | industry |

### 3. Earnings-quality indicators
*(generated)*

| | ID | Indicator | Formula / test | Evidence |
|---|---|---|---|---|
| ○ | `other_income_to_pbt` | Other income share of PBT | Other income / Profit before tax | standard |
| ● | `cfo_to_net_income` | CFO / PAT | CFO / Profit after tax | standard |
| ◐ | `contract_assets_to_revenue` | Contract assets (unbilled) / revenue | (Contract assets + Unbilled revenue) / Revenue | regulatory |
| ● | `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** |
| ● | `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** |
| ● | `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory |
| ● | `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory |
| ○ | `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory |
| ○ | `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry |
| ● | `accruals_cf_based` | Total accruals (cash-flow based) / avg assets | (Net income from continuing operations - CFO) / Average total assets | academic |
| ○ | `accruals_bs_sloan` | Total accruals (balance-sheet, Sloan 1996) | [(dCA - dCash) - (dCL - dCurrent borrowings - dTax payable) - Depreciation] / Average total assets | academic |
| ○ | `receivables_vs_revenue_growth` | Receivables growth minus revenue growth | (Receivables_t / Receivables_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ◐ | `unbilled_vs_revenue_growth` | Unbilled revenue growth minus revenue growth | (Contract assets_t / Contract assets_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ○ | `implied_yield_on_cash` | Implied yield on cash and investments | Other income / Average (Cash + Current investments + Non-current investments if disclosed) | **proposed** |
| ● | `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** |
| ● | `capitalised_borrowing_cost_ratio` | Capitalised borrowing cost / total borrowing cost | Borrowing costs capitalised / (Finance costs in P&L + Borrowing costs capitalised) | **proposed** |
| ● | `depreciation_to_gross_ppe` | Depreciation / gross PPE | Depreciation / Gross block | academic |
| ◐ | `discretionary_accruals_mjones` | Discretionary accruals (modified Jones) | Residual of TA/A_t-1 = a1(1/A_t-1) + a2((dREV - dREC)/A_t-1) + a3(PPE/A_t-1), with coefficients estimated cross-sectionally per sector-year (REV change uses dREV in estimation, dREV - dREC in prediction per Dechow et al. 1995) | academic |
| ◐ | `govt_incentive_to_ebitda` | Government incentives / EBITDA | PLI and other government incentive income / EBITDA | **proposed** |
| ○ | `intangible_impairment_to_revenue` | Intangible impairment / revenue | Impairment of intangibles / Revenue | **proposed** |
| ○ | `group_loans_guarantees_to_networth` | Loans + guarantees to group entities / net worth | (Loans and advances to group SPVs + Guarantees given) / Equity | **proposed** |

### 4. Financial and forensic red flags
*(generated)* Sector-specific flags:

| ID | Flag | Test | Rule type | Evidence |
|---|---|---|---|---|
| `rf_telecom_hidden_leverage` | Leverage understated excluding spectrum/AGR/leases | net_debt_incl_spectrum_to_ebitda materially above net_debt_to_ebitda and rising | directional | industry |
| `rf_retail_lease_burden` | Lease-adjusted leverage rising | lease_adj_net_debt_to_ebitda increased while ebitda_margin_pre_ind_as_116 fell | directional | **proposed** |

Cross-sector flags that also apply: `rf_profit_cash_divergence`, `rf_receivables_outpace_revenue`, `rf_inventory_build`, `rf_soft_assets_rising`, `rf_depreciation_rate_drop`, `rf_other_income_dependence`, `rf_recurring_exceptionals`, `rf_negative_fcf_with_growth`, `rf_capitalised_interest`, `rf_related_party_financing`, `rf_contingent_liabilities`, `rf_promoter_pledge`, `rf_audit_issues`, `rf_rating_downgrade`, `rf_beneish_flag`, `rf_altman_distress_zone`, `rf_montier_multiple`, `rf_supplier_finance`.

### 5. Applicable financial distress models
- **Z''** with an adjustment: include deferred spectrum and AGR obligations in liabilities.
- **Naive DD.**
- **Lease- and spectrum-adjusted leverage:** `net_debt_incl_spectrum_to_ebitda`.
- **Altman Z (1968)** is `interpret_with_caution`.

### 6. Applicability of Altman, Beneish, Ohlson, Piotroski and Montier (plus other models)
*(generated, identical to `forensic_model_applicability.csv`)*

| Model | Applicability | Rationale | Required adjustment |
|---|---|---|---|
| Altman Z-Score (1968, public manufacturing) | **Interpret with caution** | Non-manufacturing, spectrum-intangible and lease-heavy balance sheets. | – |
| Altman Z''-Score (non-manufacturing / emerging-market variant) | **Applicable with adjustment** | Spectrum and lease liabilities dominate the balance sheet. | Include deferred spectrum/AGR liabilities in total liabilities. |
| Beneish M-Score (8-variable) | **Applicable with adjustment** | Spectrum intangibles dominate AQI; Ind AS 116 changed DEPI/LVGI in transition. | Exclude spectrum additions from AQI 'soft assets' or explain; do not straddle Ind AS 116 transition. |
| Ohlson O-Score (1980, Model 1) | **Applicable with adjustment** | Industrial firm; requires the SIZE adaptation and FUTL proxy, so use for ranking and trend. | SIZE: USD conversion + US GDP deflator (1968=100), unit recorded; FUTL = CFO / total liabilities; report rank/trend, not probability. |
| Piotroski F-Score (9 binary signals) | **Applicable with adjustment** | No meaningful COGS line. | Replace F_dMARGIN with EBITDA margin change. |
| Montier C-Score (6 binary signals) | **Applicable with adjustment** | Minimal inventory; spectrum purchases drive asset growth. | Drop C3; note spectrum auctions in C6. |
| Zmijewski probit model (1984) - optional | **Applicable with adjustment** | Simple leverage/profitability probit; same industrial-firm scope as Ohlson. | Disabled by default until coefficients are verified against Zmijewski (1984). |
| Naive distance to default (Bharath & Shumway 2008) | **Applicable** | Listed firm with traded equity and identifiable debt. | – |

### 7. Accounting and interpretation differences
- **Ind AS 116:** tower and site leases are capitalised, which raises EBITDA. Compare **pre-Ind AS 116 EBITDA** for operating performance.
- **Spectrum** is amortised over the licence period (Ind AS 38). Deferred-payment spectrum creates long-dated liabilities.
- **AGR and licence-fee litigation** creates contingent liabilities and provisions (Ind AS 37).
- **IRU sales and bundled offerings** require Ind AS 115 allocation judgements.

### 8. Required financial data inputs
*(generated; full detail in `sector_data_requirements.csv`)* 48 essential and 16 supplementary inputs.

- **Essential, usually in yfinance (verify per ticker):** `cash`, `current_assets`, `current_debt`, `current_liabilities`, `inventory`, `long_term_debt`, `net_ppe`, `receivables`, `total_assets`, `total_debt`, `total_equity`, `total_liabilities`, `capex`, `cfo`, `depreciation`, `ebit`, `ebitda`, `interest_expense`, `net_income`, `net_income_cont_ops`, `pretax_income`, `revenue`, `daily_returns_1y`, `share_price_fye`, `shares_outstanding`
- **Essential, partial or inconsistent in yfinance:** `cwip`, `goodwill`, `gross_ppe`, `intangibles`, `lease_liabilities`, `other_current_assets`, `retained_earnings`, `st_investments`, `change_in_working_capital`, `equity_issued`, `rent_expense_pre_116`, `cogs`, `exceptional_items`, `sga`
- **Essential, not in yfinance (manual / free public source):** `audit_opinion`, `capitalised_borrowing_cost`, `contingent_liabilities`, `promoter_pledge_pct`, `related_party_transactions`, `spectrum_liabilities`, `churn`, `service_revenue`, `subscribers`

### 9. Data availability (yfinance and permitted free sources)
*(generated)* Coverage of essential inputs: 25/48 usually available in yfinance, 14/48 partial, 9/48 manual. Free sources for the rest:

- **NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations)** - https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- **Company annual reports and investor presentations (company websites / exchange filings)** - (company website)
- **TRAI Telecom Subscription Data and Performance Indicator Reports** - https://www.trai.gov.in/
- **Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites** - https://www.icra.in/

TRAI publishes free subscriber data by operator and industry performance indicators. Company ARPU, churn and data usage come from quarterly fact sheets.

### 10. Limitations and conditions for not calculating
- Montier C3 is undefined (no inventory), so report the C-Score as k/5.
- Do not compare EBITDA margins between companies or years where Ind AS 116 treatment differs. Use pre-Ind AS 116 EBITDA.

---

## B13. Banking (`banking`)

**Sub-types:** public-sector banks, private banks and small finance banks (SFBs). The balance sheet *is* the business: deposits are raw material and loans are inventory. Corporate distress and manipulation models do **not** apply.

### 1. Important financial ratios and exact formulas
*(generated)* Core ratios. For financial institutions this includes the regulatory and asset-quality ratios; for other sectors, sector-specific ratios are listed under item 2.

| ID | Ratio | Exact formula | Evidence |
|---|---|---|---|
| `roa` | Return on assets | PAT / Average total assets | standard |
| `roe` | Return on equity | PAT / Average shareholders' equity | standard |
| `nim` | Net interest margin | Net interest income / Average interest-earning assets | industry |
| `cost_of_funds` | Cost of funds | Interest expended / Average interest-bearing liabilities | industry |
| `casa_ratio` | CASA ratio | CASA deposits / Total deposits | industry |
| `credit_deposit_ratio` | Credit-deposit ratio | Net advances / Deposits | industry |
| `cost_to_income` | Cost-to-income | Operating expenses / (NII + Non-interest income) | industry |
| `gnpa_ratio` | Gross NPA ratio | Gross NPAs / Gross advances | regulatory |
| `nnpa_ratio` | Net NPA ratio | Net NPAs / Net advances | regulatory |
| `provision_coverage_ratio` | Provision coverage ratio | Specific provisions on NPAs / Gross NPAs | industry |
| `slippage_ratio` | Slippage ratio | Fresh slippages / Opening standard advances | industry |
| `credit_cost` | Credit cost | Credit provisions / Average advances (or AUM) | industry |
| `crar` | CRAR | Total capital / Risk-weighted assets (reported) | regulatory |
| `cet1_ratio` | CET1 ratio | CET1 capital / RWA (reported) | regulatory |
| `basel_leverage_ratio` | Basel III leverage ratio | Tier 1 capital / Exposure measure (reported) | regulatory |
| `lcr` | Liquidity coverage ratio | HQLA / Net cash outflows over 30 days (reported) | regulatory |
| `loan_growth` | Advances / AUM growth | Advances_t / Advances_t-1 - 1 | standard |
| `deposit_growth` | Deposit growth | Deposits_t / Deposits_t-1 - 1 | standard |

Supplementary or conditional ratios (formulas in Appendix E): `effective_tax_rate`, `dividend_payout`, `goodwill_to_equity`.

### 2. Industry-specific performance indicators
*(generated)*

| | ID | Indicator | Definition | Evidence |
|---|---|---|---|---|
| ○ | `yield_on_advances` | Yield on advances | Interest on advances / Average advances | industry |
| ○ | `restructured_ratio` | Restructured standard advances ratio | Restructured standard advances / Gross advances | regulatory |
| ○ | `write_off_ratio` | Write-off ratio | Write-offs / Average gross advances | industry |
| ○ | `tier1_ratio` | Tier 1 ratio | Tier 1 capital / RWA (reported) | regulatory |
| ○ | `nsfr` | Net stable funding ratio | Available stable funding / Required stable funding (reported) | regulatory |
| ○ | `rwa_density` | RWA density | Risk-weighted assets / Total assets | industry |
| ○ | `fee_income_share` | Fee income / total income | Fee & commission income / (NII + Non-interest income) | industry |
| ○ | `alm_gap_1y_to_networth` | Cumulative 1-year ALM gap / net worth | Cumulative negative gap up to 1 year / Equity | industry |
| ◐ | `sma_ratio` | SMA-1 + SMA-2 ratio (where disclosed) | SMA-1 and SMA-2 book / Gross advances | regulatory |
| ◐ | `gs3_ratio` | Gross Stage 3 ratio | Gross Stage 3 loans / Gross loans | regulatory |
| ◐ | `stage2_ratio` | Stage 2 ratio | Stage 2 loans / Gross loans | regulatory |
| ◐ | `stage3_coverage` | Stage 3 ECL coverage | Stage 3 ECL allowance / Gross Stage 3 | industry |

### 3. Earnings-quality indicators
*(generated)*

| | ID | Indicator | Formula / test | Evidence |
|---|---|---|---|---|
| ● | `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** |
| ● | `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** |
| ● | `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory |
| ● | `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory |
| ○ | `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory |
| ○ | `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry |
| ○ | `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** |
| ● | `treasury_income_share` | Treasury gains / operating profit | Profit on sale/revaluation of investments / Pre-provision operating profit | **proposed** |
| ○ | `group_exposure_to_networth` | Exposure to promoter group / net worth | Loans/investments in group entities / Equity | **proposed** |

Further bank-specific quality considerations:
- **Treasury gains** depend on the rate cycle.
- **Recoveries from written-off accounts** sit in other income.
- **Provision write-backs.**
- **Technical write-offs,** which lower GNPA without recovery.

Read the PCR with and without technical write-offs.

### 4. Financial and forensic red flags
*(generated)* Sector-specific flags:

| ID | Flag | Test | Rule type | Evidence |
|---|---|---|---|---|
| `rf_pca_breach` | Regulatory PCA threshold breached (indicator) | Any PCA risk threshold breached on crar / cet1 / tier1 / nnpa / leverage | regulatory | regulatory |
| `rf_bank_evergreening` | Possible evergreening | restructured_ratio or sma_ratio or stage2_ratio rising while gnpa_ratio / gs3_ratio flat or falling; or write_off_ratio high relative to slippages | directional | **proposed** |
| `rf_bank_npa_divergence` | RBI-assessed NPA divergence disclosed | Bank discloses divergence in asset classification/provisioning assessed by RBI | disclosure | regulatory |
| `rf_bank_pcr_fall` | Falling provision coverage | provision_coverage_ratio decreased while gnpa_ratio rose | directional | **proposed** |
| `rf_bank_treasury_dependence` | Profit reliant on treasury gains | treasury_income_share high vs peers / own history | peer_relative | **proposed** |

Cross-sector flags that also apply: `rf_recurring_exceptionals`, `rf_related_party_financing`, `rf_contingent_liabilities`, `rf_promoter_pledge`, `rf_audit_issues`, `rf_rating_downgrade`.

### 5. Applicable financial distress models
- **Bank insolvency Z-score** (`bank_z_score`).
- **RBI PCA indicator check** (`rbi_pca_bank_check`) for scheduled commercial banks, excluding SFBs, payments banks and RRBs.
- **CAMELS-structured dashboard** without a composite rating.
- **Naive DD** only with caution, because deposits make "face value of debt" ill-defined.

### 6. Applicability of Altman, Beneish, Ohlson, Piotroski and Montier (plus other models)
*(generated, identical to `forensic_model_applicability.csv`)*

| Model | Applicability | Rationale | Required adjustment |
|---|---|---|---|
| Altman Z-Score (1968, public manufacturing) | **Not applicable** | Financial institutions were excluded from the model's development sample; loans, deposits and insurance liabilities make the input ratios economically meaningless. | – |
| Altman Z''-Score (non-manufacturing / emerging-market variant) | **Not applicable** | Financial institutions were excluded from the model's development sample; loans, deposits and insurance liabilities make the input ratios economically meaningless. | – |
| Beneish M-Score (8-variable) | **Not applicable** | Financial institutions were excluded from the model's development sample; loans, deposits and insurance liabilities make the input ratios economically meaningless. | – |
| Ohlson O-Score (1980, Model 1) | **Not applicable** | Financial institutions were excluded from the model's development sample; loans, deposits and insurance liabilities make the input ratios economically meaningless. | – |
| Piotroski F-Score (9 binary signals) | **Not applicable** | Gross margin, current ratio and asset turnover are undefined for banks; leverage is the business model. | – |
| Montier C-Score (6 binary signals) | **Not applicable** | Financial institutions were excluded from the model's development sample; loans, deposits and insurance liabilities make the input ratios economically meaningless. | – |
| Naive distance to default (Bharath & Shumway 2008) | **Interpret with caution** | Deposits make 'face value of debt' ill-defined; Merton-type measures for banks exist in research but need bank-specific liability treatment. | – |
| Bank insolvency Z-score | **Applicable** | Standard accounting measure of bank insolvency risk. | – |
| RBI PCA indicator check - scheduled commercial banks | **Applicable** | Direct regulatory relevance. | Use only reported regulatory ratios. |
| CAMELS-structured dashboard (no composite rating) | **Applicable** | Organising structure for bank analysis. | – |

None of the five named models applies. All were estimated on non-financial firms, and their inputs (COGS, receivables, current ratio, working capital, sales) have no economic meaning for a bank. Indian academic studies that apply the Beneish or Montier scores to banks exist, but the method does not support it, so the app suppresses these models with an explanatory note.

### 7. Accounting and interpretation differences
- **Formats:** banks report under the Banking Regulation Act Third Schedule formats and RBI prudential norms. Ind AS has been deferred for banks till further notice.
- **Asset classification:** NPA recognition follows the RBI 90-day overdue norm with IRACP provisioning.
- **ECL from 1 April 2027:** the RBI Directions of 27 April 2026 introduce ECL-based provisioning and Stage 1/2/3 classification. NPA classification is retained, and the effective interest rate method is adopted. Transition relief spreads the capital impact over several years.

  Expect a **structural break in provisions and credit cost in FY2027-28**. Do not read it as deterioration without that context.
- **Investments** are classified and valued under RBI investment norms, which differ from Ind AS 109.
- **Regulatory capital** (CRAR, CET1) is reported under Basel III as implemented by RBI. Use reported figures and never recompute them.

### 8. Required financial data inputs
*(generated; full detail in `sector_data_requirements.csv`)* 37 essential and 16 supplementary inputs.

- **Essential, usually in yfinance (verify per ticker):** `total_assets`, `total_equity`, `net_income`, `revenue`
- **Essential, partial or inconsistent in yfinance:** `advances`, `deposits`, `interest_expended`, `net_interest_income`, `non_interest_income`, `operating_expenses_fin`, `provisions_credit`
- **Essential, not in yfinance (manual / free public source):** `audit_opinion`, `borrowings_fin`, `casa_deposits`, `contingent_liabilities`, `fee_income`, `gross_advances`, `group_exposure`, `interest_earning_assets`, `promoter_pledge_pct`, `related_party_transactions`, `stage2_assets`, `stage3_assets`, `treasury_income`, `alm_gap_1y`, `cet1`, `crar`, `fresh_slippages`, `gnpa`, `lcr`, `leverage_ratio_basel`, `nnpa`, `npa_provisions`, `nsfr`, `restructured_advances`, `rwa`, `tier1`

### 9. Data availability (yfinance and permitted free sources)
*(generated)* Coverage of essential inputs: 4/37 usually available in yfinance, 7/37 partial, 26/37 manual. Free sources for the rest:

- **NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations)** - https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- **Company annual reports and investor presentations (company websites / exchange filings)** - (company website)
- **Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites** - https://www.icra.in/
- **Bank Basel III Pillar 3 disclosures (bank websites, quarterly)** - (bank website)

yfinance exposes a bank template with partial coverage (interest income, interest expense, net interest income and some balance-sheet lines). **Almost all bank KPIs need manual collection**, from these sources:
- Quarterly results filings (which include notes on GNPA, NNPA, CRAR and other ratios).
- Basel III Pillar 3 disclosures (CRAR, CET1, leverage, LCR, NSFR, RWA).
- Annual reports (slippages, restructuring, divergence disclosures).
- RBI DBIE for system benchmarks.

### 10. Limitations and conditions for not calculating
- Never compute Altman, Beneish, Ohlson, Piotroski or Montier.
- Do not compute `cfo_to_net_income`, the CCC or the current ratio. Bank cash flows from operations include deposit and loan flows.
- PCA checks use regulatory ratios as reported. A computed breach is an indicator, not a statement of supervisory action.
- The bank Z-score requires a multi-year ROA window. Suppress it until enough history has been backfilled.

---

## B14. NBFCs (`nbfc`)

**Sub-types:** NBFC-ML, NBFC-UL, HFCs, government NBFCs and MFIs. RBI's Scale-Based Regulation assigns layers (base, middle, upper, top), and regulatory obligations depend on the layer. NBFCs report under **Ind AS**, unlike banks. They therefore show ECL Stage 1/2/3 alongside RBI prudential NPA norms.

### 1. Important financial ratios and exact formulas
*(generated)* Core ratios. For financial institutions this includes the regulatory and asset-quality ratios; for other sectors, sector-specific ratios are listed under item 2.

| ID | Ratio | Exact formula | Evidence |
|---|---|---|---|
| `roa` | Return on assets | PAT / Average total assets | standard |
| `roe` | Return on equity | PAT / Average shareholders' equity | standard |
| `debt_to_equity` | Debt to equity | Total borrowings / Shareholders' equity | standard |
| `nim` | Net interest margin | Net interest income / Average interest-earning assets | industry |
| `yield_on_advances` | Yield on advances | Interest on advances / Average advances | industry |
| `cost_of_funds` | Cost of funds | Interest expended / Average interest-bearing liabilities | industry |
| `cost_to_income` | Cost-to-income | Operating expenses / (NII + Non-interest income) | industry |
| `nnpa_ratio` | Net NPA ratio | Net NPAs / Net advances | regulatory |
| `credit_cost` | Credit cost | Credit provisions / Average advances (or AUM) | industry |
| `gs3_ratio` | Gross Stage 3 ratio | Gross Stage 3 loans / Gross loans | regulatory |
| `stage2_ratio` | Stage 2 ratio | Stage 2 loans / Gross loans | regulatory |
| `stage3_coverage` | Stage 3 ECL coverage | Stage 3 ECL allowance / Gross Stage 3 | industry |
| `write_off_ratio` | Write-off ratio | Write-offs / Average gross advances | industry |
| `crar` | CRAR | Total capital / Risk-weighted assets (reported) | regulatory |
| `tier1_ratio` | Tier 1 ratio | Tier 1 capital / RWA (reported) | regulatory |
| `loan_growth` | Advances / AUM growth | Advances_t / Advances_t-1 - 1 | standard |
| `opex_to_aum` | Opex / average AUM | Operating expenses / Average AUM | industry |
| `short_term_borrowing_share` | Commercial paper / short-term borrowing share | CP + short-term borrowings / Total borrowings | industry |
| `alm_gap_1y_to_networth` | Cumulative 1-year ALM gap / net worth | Cumulative negative gap up to 1 year / Equity | industry |

Supplementary or conditional ratios (formulas in Appendix E): `effective_tax_rate`, `dividend_payout`, `goodwill_to_equity`.

### 2. Industry-specific performance indicators
*(generated)*

| | ID | Indicator | Definition | Evidence |
|---|---|---|---|---|
| ○ | `gnpa_ratio` | Gross NPA ratio | Gross NPAs / Gross advances | regulatory |
| ○ | `slippage_ratio` | Slippage ratio | Fresh slippages / Opening standard advances | industry |
| ○ | `restructured_ratio` | Restructured standard advances ratio | Restructured standard advances / Gross advances | regulatory |
| ○ | `rwa_density` | RWA density | Risk-weighted assets / Total assets | industry |
| ○ | `fee_income_share` | Fee income / total income | Fee & commission income / (NII + Non-interest income) | industry |
| ◐ | `sma_ratio` | SMA-1 + SMA-2 ratio (where disclosed) | SMA-1 and SMA-2 book / Gross advances | regulatory |
| ◐ | `lcr` | Liquidity coverage ratio | HQLA / Net cash outflows over 30 days (reported) | regulatory |
| ◐ | `collection_efficiency` | Collection efficiency (reported) | As reported (definition varies) | industry |

### 3. Earnings-quality indicators
*(generated)*

| | ID | Indicator | Formula / test | Evidence |
|---|---|---|---|---|
| ● | `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** |
| ● | `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** |
| ● | `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory |
| ● | `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory |
| ○ | `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory |
| ○ | `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry |
| ○ | `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** |
| ● | `derecognition_gain_share` | Gain on loan derecognition / PBT | Gain on assignment/derecognition / PBT | **proposed** |
| ● | `group_exposure_to_networth` | Exposure to promoter group / net worth | Loans/investments in group entities / Equity | **proposed** |

### 4. Financial and forensic red flags
*(generated)* Sector-specific flags:

| ID | Flag | Test | Rule type | Evidence |
|---|---|---|---|---|
| `rf_pca_breach` | Regulatory PCA threshold breached (indicator) | Any PCA risk threshold breached on crar / cet1 / tier1 / nnpa / leverage | regulatory | regulatory |
| `rf_bank_evergreening` | Possible evergreening | restructured_ratio or sma_ratio or stage2_ratio rising while gnpa_ratio / gs3_ratio flat or falling; or write_off_ratio high relative to slippages | directional | **proposed** |
| `rf_nbfc_alm` | Short-term funding of long-term assets | short_term_borrowing_share rising AND alm_gap_1y_to_networth more negative | directional | industry |
| `rf_nbfc_derecognition` | Upfront gains on loan assignment | derecognition_gain_share high vs peers | peer_relative | **proposed** |

Cross-sector flags that also apply: `rf_recurring_exceptionals`, `rf_related_party_financing`, `rf_contingent_liabilities`, `rf_promoter_pledge`, `rf_audit_issues`, `rf_rating_downgrade`.

The 2018–19 NBFC stress (IL&FS, DHFL) showed two dominant failure modes:
1. **Asset-liability mismatch:** short-term wholesale funding (commercial paper) of long-tenor assets.
2. **Connected or group lending.**

Both are covered by `rf_nbfc_alm` and `rf_related_party_financing`.

### 5. Applicable financial distress models
- **Bank insolvency Z-score.**
- **RBI PCA indicator check** (`rbi_pca_nbfc_check`). It applies to deposit-taking NBFCs and to NBFCs in the middle, upper and top layers. Government NBFCs except the base layer have been included since 1 October 2024. Core Investment Companies use separate indicators.
- **CAMELS-structured dashboard,** with deposit metrics replaced by borrowing mix and ALM metrics.

### 6. Applicability of Altman, Beneish, Ohlson, Piotroski and Montier (plus other models)
*(generated, identical to `forensic_model_applicability.csv`)*

| Model | Applicability | Rationale | Required adjustment |
|---|---|---|---|
| Altman Z-Score (1968, public manufacturing) | **Not applicable** | Financial institutions were excluded from the model's development sample; loans, deposits and insurance liabilities make the input ratios economically meaningless. | – |
| Altman Z''-Score (non-manufacturing / emerging-market variant) | **Not applicable** | Financial institutions were excluded from the model's development sample; loans, deposits and insurance liabilities make the input ratios economically meaningless. | – |
| Beneish M-Score (8-variable) | **Not applicable** | Financial institutions were excluded from the model's development sample; loans, deposits and insurance liabilities make the input ratios economically meaningless. | – |
| Ohlson O-Score (1980, Model 1) | **Not applicable** | Financial institutions were excluded from the model's development sample; loans, deposits and insurance liabilities make the input ratios economically meaningless. | – |
| Piotroski F-Score (9 binary signals) | **Not applicable** | Same as banks. | – |
| Montier C-Score (6 binary signals) | **Not applicable** | Financial institutions were excluded from the model's development sample; loans, deposits and insurance liabilities make the input ratios economically meaningless. | – |
| Naive distance to default (Bharath & Shumway 2008) | **Interpret with caution** | Borrowings are the funding model; compute only alongside regulatory capital metrics. | – |
| Bank insolvency Z-score | **Applicable** | Lending balance sheet; same logic as banks. | – |
| RBI PCA indicator check - NBFCs | **Applicable with adjustment** | Applies by NBFC layer/category. | Determine layer (SBR) and category before applying; use CIC-specific indicators for CICs. |
| CAMELS-structured dashboard (no composite rating) | **Applicable with adjustment** | Replace deposit metrics with borrowing-mix and ALM metrics. | – |

### 7. Accounting and interpretation differences
- **Ind AS 109:**
  - ECL with three stages.
  - EIR accounting, which spreads processing fees.
  - Derecognition on direct assignment, which produces an upfront gain on the excess spread.
  - Modification gains and losses on restructured loans.
- **RBI prudential norms run in parallel.** NPA (90 days) and the "prudential floor" comparison apply. Where Ind AS impairment is lower than IRACP provisioning, the difference goes to an impairment reserve.
- **Co-lending and securitisation** keep part of the AUM off-balance-sheet. Use AUM, not on-book loans, for growth and opex ratios.

### 8. Required financial data inputs
*(generated; full detail in `sector_data_requirements.csv`)* 44 essential and 13 supplementary inputs.

- **Essential, usually in yfinance (verify per ticker):** `total_assets`, `total_debt`, `total_equity`, `net_income`, `pretax_income`, `revenue`
- **Essential, partial or inconsistent in yfinance:** `advances`, `deposits`, `interest_expended`, `interest_income`, `net_interest_income`, `non_interest_income`, `operating_expenses_fin`, `provisions_credit`
- **Essential, not in yfinance (manual / free public source):** `audit_opinion`, `aum`, `borrowings_fin`, `casa_deposits`, `contingent_liabilities`, `fee_income`, `gross_advances`, `group_exposure`, `interest_earning_assets`, `promoter_pledge_pct`, `related_party_transactions`, `stage2_assets`, `stage3_assets`, `stage3_ecl`, `treasury_income`, `derecognition_gain`, `alm_gap_1y`, `cet1`, `crar`, `fresh_slippages`, `gnpa`, `lcr`, `leverage_ratio_basel`, `nnpa`, `npa_provisions`, `nsfr`, `restructured_advances`, `rwa`, `tier1`, `write_offs`

### 9. Data availability (yfinance and permitted free sources)
*(generated)* Coverage of essential inputs: 6/44 usually available in yfinance, 8/44 partial, 30/44 manual. Free sources for the rest:

- **NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations)** - https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- **Company annual reports and investor presentations (company websites / exchange filings)** - (company website)
- **Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites** - https://www.icra.in/
- **Bank Basel III Pillar 3 disclosures (bank websites, quarterly)** - (bank website)

Stage-wise assets, ECL coverage, AUM, collection efficiency and borrowing mix come from quarterly investor presentations and results notes. ALM buckets and LCR are in the annual report and public disclosures. Rating rationales (free) describe the liquidity profile and refinancing risk.

### 10. Limitations and conditions for not calculating
- Never compute corporate manipulation or distress models.
- Do not treat a Stage 3 ratio and a bank GNPA ratio as identical. Definitions differ, so compare within the NBFC peer group only.
- Apply PCA thresholds only after confirming the NBFC's layer and category.

---

## B15. Insurance (`insurance`)

**Sub-types:** life, general, standalone health and reinsurance. Life and general insurers need **separate KPI sets**: metrics marked ◐ are gated on insurer type. Profit emerges over long horizons, and both reserving and solvency drive the risk.

### 1. Important financial ratios and exact formulas
*(generated)* Core ratios. For financial institutions this includes the regulatory and asset-quality ratios; for other sectors, sector-specific ratios are listed under item 2.

| ID | Ratio | Exact formula | Evidence |
|---|---|---|---|
| `roe` | Return on equity | PAT / Average shareholders' equity | standard |
| `premium_growth` | Gross premium growth | Gross premium_t / Gross premium_t-1 - 1 | standard |
| `solvency_ratio_ins` | Solvency ratio | Available solvency margin / Required solvency margin (reported) | regulatory |
| `investment_yield_ins` | Investment yield | Investment income / Average investment assets | industry |

Supplementary or conditional ratios (formulas in Appendix E): `roa`, `effective_tax_rate`, `dividend_payout`, `goodwill_to_equity`.

### 2. Industry-specific performance indicators
*(generated)*

| | ID | Indicator | Definition | Evidence |
|---|---|---|---|---|
| ● | `expense_ratio_ins` | Expense ratio (incl. commission) | (Operating expenses + Net commission) / Net written premium | industry |
| ◐ | `vnb_margin` | VNB margin (life) | Value of new business / APE | industry |
| ◐ | `ape_growth` | APE growth (life) | APE_t / APE_t-1 - 1 | industry |
| ◐ | `operating_roev` | Operating return on embedded value (life) | As reported (EV operating profit / opening EV) | industry |
| ◐ | `persistency_13m` | 13th-month persistency (life) | As reported (premium basis, IRDAI form) | regulatory |
| ◐ | `persistency_61m` | 61st-month persistency (life) | As reported | regulatory |
| ◐ | `protection_share` | Protection share of new business (life) | Protection premium / New business premium | industry |
| ◐ | `loss_ratio` | Claims (loss) ratio (general) | Net claims incurred / Net earned premium | industry |
| ◐ | `combined_ratio` | Combined ratio (general) | Loss ratio + Expense ratio | industry |
| ◐ | `retention_ratio_ins` | Retention ratio (general) | Net written premium / Gross written premium | industry |
| ◐ | `reserve_to_nep` | Claims reserves / NEP (general) | Outstanding claims incl. IBNR / Net earned premium | industry |

### 3. Earnings-quality indicators
*(generated)*

| | ID | Indicator | Formula / test | Evidence |
|---|---|---|---|---|
| ● | `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** |
| ● | `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** |
| ● | `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory |
| ● | `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory |
| ○ | `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory |
| ○ | `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry |
| ○ | `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** |
| ○ | `group_exposure_to_networth` | Exposure to promoter group / net worth | Loans/investments in group entities / Equity | **proposed** |
| ● | `realised_gains_share_ins` | Realised investment gains / PBT | Realised gains on investments / PBT | **proposed** |
| ◐ | `reserve_development_ratio` | Prior-year reserve development / opening reserves | (Favourable)/adverse development of prior-year claims / Opening claims reserves | academic |

### 4. Financial and forensic red flags
*(generated)* Sector-specific flags:

| ID | Flag | Test | Rule type | Evidence |
|---|---|---|---|---|
| `rf_ins_solvency` | Solvency near or below control level | solvency_ratio_ins < 150% (breach) or falling toward it | regulatory | regulatory |
| `rf_ins_reserve_release` | Profit supported by reserve releases | reserve_development_ratio favourable in N consecutive years while combined_ratio deteriorates | persistence | academic |
| `rf_ins_persistency` | Falling persistency | persistency_13m or persistency_61m decreased | directional | industry |
| `rf_ins_commission` | Rising commission/expense ratio | expense_ratio_ins increased | directional | industry |

Cross-sector flags that also apply: `rf_recurring_exceptionals`, `rf_related_party_financing`, `rf_contingent_liabilities`, `rf_promoter_pledge`, `rf_audit_issues`, `rf_rating_downgrade`.

### 5. Applicable financial distress models
- **IRDAI solvency control-level check** (150%).
- **Trends in the combined ratio** (general insurers).
- **Reserve development** (general insurers).
- **Persistency and VNB margin** (life insurers).
- **Bank Z-score** only with caution.
- **Naive DD** with caution.

IRDAI's working groups (November 2026) are developing a risk-based capital regime. Re-check the solvency metric definitions once it is finalised.

### 6. Applicability of Altman, Beneish, Ohlson, Piotroski and Montier (plus other models)
*(generated, identical to `forensic_model_applicability.csv`)*

| Model | Applicability | Rationale | Required adjustment |
|---|---|---|---|
| Altman Z-Score (1968, public manufacturing) | **Not applicable** | Financial institutions were excluded from the model's development sample; loans, deposits and insurance liabilities make the input ratios economically meaningless. | – |
| Altman Z''-Score (non-manufacturing / emerging-market variant) | **Not applicable** | Financial institutions were excluded from the model's development sample; loans, deposits and insurance liabilities make the input ratios economically meaningless. | – |
| Beneish M-Score (8-variable) | **Not applicable** | Financial institutions were excluded from the model's development sample; loans, deposits and insurance liabilities make the input ratios economically meaningless. | – |
| Ohlson O-Score (1980, Model 1) | **Not applicable** | Financial institutions were excluded from the model's development sample; loans, deposits and insurance liabilities make the input ratios economically meaningless. | – |
| Piotroski F-Score (9 binary signals) | **Not applicable** | Same as banks. | – |
| Montier C-Score (6 binary signals) | **Not applicable** | Financial institutions were excluded from the model's development sample; loans, deposits and insurance liabilities make the input ratios economically meaningless. | – |
| Naive distance to default (Bharath & Shumway 2008) | **Interpret with caution** | Policyholder liabilities are not debt in the Merton sense. | – |
| Bank insolvency Z-score | **Interpret with caution** | Used in some insurer studies, but insurer risk is driven by reserving and solvency regime. | – |
| IRDAI solvency control-level check | **Applicable** | Direct regulatory relevance. | – |

### 7. Accounting and interpretation differences
- **Formats:** insurers have historically reported in IRDAI formats under Indian GAAP. Life insurers have policyholders' and shareholders' accounts, and general insurers have a revenue account per segment plus a P&L.
- **Move to Ind AS from 1 April 2026** (Ind AS 117 and 109), with a 12-month relief period and parallel reporting for up to two years. Ind AS 117 introduces the contractual service margin and risk adjustment and changes revenue recognition entirely. **Premium income is no longer "revenue".** Expect a structural break in FY2026-27 and FY2027-28, and do not compute YoY ratios across that break.
- **Embedded value and VNB** are actuarial, management-reported measures (Indian Embedded Value methodology). They are not audited financial-statement items.

### 8. Required financial data inputs
*(generated; full detail in `sector_data_requirements.csv`)* 15 essential and 23 supplementary inputs.

- **Essential, usually in yfinance (verify per ticker):** `total_equity`, `net_income`, `pretax_income`, `revenue`
- **Essential, partial or inconsistent in yfinance:** `investment_assets`, `gross_premium`
- **Essential, not in yfinance (manual / free public source):** `audit_opinion`, `contingent_liabilities`, `promoter_pledge_pct`, `related_party_transactions`, `commission_ins`, `investment_income_ins`, `net_written_premium`, `opex_ins`, `solvency_ratio`

### 9. Data availability (yfinance and permitted free sources)
*(generated)* Coverage of essential inputs: 4/15 usually available in yfinance, 2/15 partial, 9/15 manual. Free sources for the rest:

- **IRDAI public disclosures by insurers (L-forms for life, NL-forms for general) and IRDAI Handbook/Annual Report** - https://irdai.gov.in/
- **Company annual reports and investor presentations (company websites / exchange filings)** - (company website)
- **NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations)** - https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- **Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites** - https://www.icra.in/

IRDAI requires insurers to publish **public disclosure forms** on their websites: L-forms for life insurers and NL-forms for general insurers. These forms cover premium, claims, commission, expenses, solvency and persistency. Together with the IRDAI Handbook and Annual Report, they make insurance one of the best-covered sectors for **free** data. Collection is still manual.

### 10. Limitations and conditions for not calculating
- Never compute corporate models.
- Gate every life KPI on insurer type = life, and every general KPI on insurer type = general or health.
- Suppress YoY comparisons across the Ind AS 117 transition unless restated comparatives are provided.

---

## B16. Retail and consumer discretionary (`retail_discretionary`)

**Sub-types:** value and grocery retail, fashion and lifestyle, consumer durables, and QSR/leisure. The key drivers are store economics (like-for-like growth and revenue per square foot), inventory risk and lease burden. Ind AS 116 has a major presentation effect in this sector.

### 1. Important financial ratios and exact formulas
*(generated)* Core ratios. For financial institutions this includes the regulatory and asset-quality ratios; for other sectors, sector-specific ratios are listed under item 2.

| ID | Ratio | Exact formula | Evidence |
|---|---|---|---|
| `revenue_growth_yoy` | Revenue growth (YoY) | (Revenue_t - Revenue_t-1) / \|Revenue_t-1\| | standard |
| `gross_margin` | Gross margin (materials-based) | (Revenue - COGS) / Revenue, COGS = materials consumed + purchases of stock-in-trade + change in inventories | standard |
| `ebitda_margin` | EBITDA margin | EBITDA / Revenue | standard |
| `roe` | Return on equity | PAT / Average shareholders' equity | standard |
| `roce` | Return on capital employed | EBIT / Average capital employed; capital employed = Total assets - Current liabilities | standard |
| `asset_turnover` | Total asset turnover | Revenue / Average total assets | standard |
| `dio` | Days inventory outstanding | Average inventory / COGS x 365 | standard |
| `dpo` | Days payables outstanding | Average trade payables / COGS x 365 | standard |
| `cash_conversion_cycle` | Cash conversion cycle | DSO + DIO - DPO | standard |
| `debt_to_equity` | Debt to equity | Total borrowings / Shareholders' equity | standard |
| `net_debt_to_ebitda` | Net debt / EBITDA | (Total borrowings - Cash - Current investments) / EBITDA | standard |
| `lease_adj_net_debt_to_ebitda` | Lease-adjusted net debt / EBITDA | (Total borrowings + Lease liabilities - Cash - Current investments) / EBITDA (post-Ind AS 116) | standard |
| `interest_coverage` | Interest coverage (EBIT) | EBIT / Finance costs | standard |
| `cfo_to_ebitda` | Cash conversion (CFO / EBITDA) | CFO / EBITDA | standard |
| `free_cash_flow` | Free cash flow | CFO - Capex | standard |
| `ebitda_margin_pre_ind_as_116` | EBITDA margin pre-Ind AS 116 | (EBITDA - Lease payments) / Revenue | industry |

Supplementary or conditional ratios (formulas in Appendix E): `ebit_margin`, `pat_margin`, `roa`, `roic`, `effective_tax_rate`, `fixed_asset_turnover`, `dso`, `operating_wc_to_revenue`, `current_ratio`, `quick_ratio`, `cash_ratio`, `debt_to_assets`, `ffo_to_debt`, `fcf_margin`, `capex_to_depreciation`, `capex_intensity`, `dividend_payout`, `employee_cost_ratio`, `intangibles_to_assets`, `goodwill_to_equity`.

### 2. Industry-specific performance indicators
*(generated)*

| | ID | Indicator | Definition | Evidence |
|---|---|---|---|---|
| ● | `sssg` | Same-store sales growth (reported) | As reported (like-for-like) | industry |
| ● | `revenue_per_sqft` | Revenue per sq ft | Revenue / Average retail area | industry |
| ● | `retail_area_growth` | Retail area growth | Area_t / Area_t-1 - 1 | industry |
| ● | `rent_to_revenue` | Lease payments / revenue | Lease cash payments / Revenue | industry |
| ○ | `ad_spend_to_revenue` | Advertising & promotion / revenue | A&P expense / Revenue | industry |
| ◐ | `export_share` | Export / overseas revenue share | Export revenue / Revenue | industry |
| ◐ | `underlying_volume_growth` | Underlying volume growth (reported) | As reported by management | industry |
| ◐ | `rental_occupancy` | Rental portfolio occupancy | As reported | industry |

### 3. Earnings-quality indicators
*(generated)*

| | ID | Indicator | Formula / test | Evidence |
|---|---|---|---|---|
| ● | `other_income_to_pbt` | Other income share of PBT | Other income / Profit before tax | standard |
| ● | `cfo_to_net_income` | CFO / PAT | CFO / Profit after tax | standard |
| ● | `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** |
| ● | `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** |
| ● | `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory |
| ● | `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory |
| ○ | `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory |
| ○ | `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry |
| ● | `accruals_cf_based` | Total accruals (cash-flow based) / avg assets | (Net income from continuing operations - CFO) / Average total assets | academic |
| ○ | `accruals_bs_sloan` | Total accruals (balance-sheet, Sloan 1996) | [(dCA - dCash) - (dCL - dCurrent borrowings - dTax payable) - Depreciation] / Average total assets | academic |
| ○ | `receivables_vs_revenue_growth` | Receivables growth minus revenue growth | (Receivables_t / Receivables_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** |
| ● | `inventory_vs_cogs_growth` | Inventory growth minus COGS growth | (Inventory_t / Inventory_t-1 - 1) - (COGS_t / COGS_t-1 - 1) | **proposed** |
| ○ | `implied_yield_on_cash` | Implied yield on cash and investments | Other income / Average (Cash + Current investments + Non-current investments if disclosed) | **proposed** |
| ● | `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** |
| ○ | `capitalised_borrowing_cost_ratio` | Capitalised borrowing cost / total borrowing cost | Borrowing costs capitalised / (Finance costs in P&L + Borrowing costs capitalised) | **proposed** |
| ○ | `depreciation_to_gross_ppe` | Depreciation / gross PPE | Depreciation / Gross block | academic |
| ◐ | `discretionary_accruals_mjones` | Discretionary accruals (modified Jones) | Residual of TA/A_t-1 = a1(1/A_t-1) + a2((dREV - dREC)/A_t-1) + a3(PPE/A_t-1), with coefficients estimated cross-sectionally per sector-year (REV change uses dREV in estimation, dREV - dREC in prediction per Dechow et al. 1995) | academic |
| ◐ | `warranty_provision_to_revenue` | Warranty provision charge / revenue | Warranty provision charged / Revenue | **proposed** |
| ◐ | `royalty_to_revenue` | Royalty / technical fees to related party / revenue | Royalty paid / Revenue | industry |

### 4. Financial and forensic red flags
*(generated)* Sector-specific flags:

| ID | Flag | Test | Rule type | Evidence |
|---|---|---|---|---|
| `rf_retail_lease_burden` | Lease-adjusted leverage rising | lease_adj_net_debt_to_ebitda increased while ebitda_margin_pre_ind_as_116 fell | directional | **proposed** |
| `rf_retail_sssg_vs_growth` | Growth from new stores masking weak like-for-like | revenue_growth_yoy > 0 while sssg <= 0 | directional | **proposed** |

Cross-sector flags that also apply: `rf_profit_cash_divergence`, `rf_receivables_outpace_revenue`, `rf_inventory_build`, `rf_soft_assets_rising`, `rf_depreciation_rate_drop`, `rf_other_income_dependence`, `rf_recurring_exceptionals`, `rf_negative_fcf_with_growth`, `rf_capitalised_interest`, `rf_related_party_financing`, `rf_contingent_liabilities`, `rf_promoter_pledge`, `rf_audit_issues`, `rf_rating_downgrade`, `rf_beneish_flag`, `rf_altman_distress_zone`, `rf_montier_multiple`, `rf_supplier_finance`.

### 5. Applicable financial distress models
- **Z''** is preferred, because retail is non-manufacturing and asset turnover is high. Altman Z (1968) is shown with caution.
- **Lease-adjusted net debt/EBITDA.**
- **Naive DD.**
- **Consumer-durables manufacturers** in this sector fit Altman Z (1968) better. Choose the variant by sub-type.

### 6. Applicability of Altman, Beneish, Ohlson, Piotroski and Montier (plus other models)
*(generated, identical to `forensic_model_applicability.csv`)*

| Model | Applicability | Rationale | Required adjustment |
|---|---|---|---|
| Altman Z-Score (1968, public manufacturing) | **Interpret with caution** | Retail is non-manufacturing; high X5 and Ind AS 116 lease liabilities dominate. | – |
| Altman Z''-Score (non-manufacturing / emerging-market variant) | **Applicable** | Variant designed to reduce industry effects; usable across non-financial sectors. | – |
| Beneish M-Score (8-variable) | **Applicable** | Industrial firm with receivables, COGS and PPE; matches model design. | – |
| Ohlson O-Score (1980, Model 1) | **Applicable with adjustment** | Industrial firm; requires the SIZE adaptation and FUTL proxy, so use for ranking and trend. | SIZE: USD conversion + US GDP deflator (1968=100), unit recorded; FUTL = CFO / total liabilities; report rank/trend, not probability. |
| Piotroski F-Score (9 binary signals) | **Applicable** | Signals defined for industrial firms. | – |
| Montier C-Score (6 binary signals) | **Applicable** | All six signals are defined for industrial firms. | – |
| Zmijewski probit model (1984) - optional | **Applicable with adjustment** | Simple leverage/profitability probit; same industrial-firm scope as Ohlson. | Disabled by default until coefficients are verified against Zmijewski (1984). |
| Naive distance to default (Bharath & Shumway 2008) | **Applicable** | Listed firm with traded equity and identifiable debt. | – |

### 7. Accounting and interpretation differences
- **Ind AS 116:** store leases sit on the balance sheet. EBITDA excludes rent, while depreciation and interest include it. **Pre-Ind AS 116 EBITDA** and lease-adjusted leverage are needed for like-for-like comparison.
- **Ind AS 115:**
  - Loyalty points and gift cards create deferred revenue and breakage income.
  - Sales-return provisions are estimates.
  - Concessionaire or consignment sales may be presented net.
- **Inventory obsolescence provisions** for fashion goods are estimates (Ind AS 2).

### 8. Required financial data inputs
*(generated; full detail in `sector_data_requirements.csv`)* 43 essential and 16 supplementary inputs.

- **Essential, usually in yfinance (verify per ticker):** `cash`, `current_assets`, `current_debt`, `current_liabilities`, `inventory`, `long_term_debt`, `net_ppe`, `payables`, `receivables`, `total_assets`, `total_debt`, `total_equity`, `total_liabilities`, `capex`, `cfo`, `depreciation`, `ebit`, `ebitda`, `interest_expense`, `net_income`, `net_income_cont_ops`, `pretax_income`, `revenue`, `daily_returns_1y`, `share_price_fye`, `shares_outstanding`
- **Essential, partial or inconsistent in yfinance:** `gross_ppe`, `lease_liabilities`, `other_current_assets`, `retained_earnings`, `st_investments`, `equity_issued`, `rent_expense_pre_116`, `cogs`, `exceptional_items`, `other_income`, `sga`
- **Essential, not in yfinance (manual / free public source):** `audit_opinion`, `contingent_liabilities`, `promoter_pledge_pct`, `related_party_transactions`, `retail_area_sqft`, `sssg_reported`

### 9. Data availability (yfinance and permitted free sources)
*(generated)* Coverage of essential inputs: 26/43 usually available in yfinance, 11/43 partial, 6/43 manual. Free sources for the rest:

- **NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations)** - https://www.nseindia.com/companies-listing/corporate-filings-financial-results
- **Company annual reports and investor presentations (company websites / exchange filings)** - (company website)
- **Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites** - https://www.icra.in/

### 10. Limitations and conditions for not calculating
- SSSG definitions differ (store age cut-off, inclusion of online sales), so compare only within a company.
- Do not compare post-Ind AS 116 EBITDA margins with pre-FY2019-20 history.

---

## Part C. Sector-wise applicability matrices

### C1. Metric applicability matrix (all 174 metrics × 16 sectors)

● core · ○ supplementary · ◐ conditional · – not applicable. Columns: E A P F I M C O W X L T B N Q D (see §0.3). The JSON field `metrics[].applicability` holds the same codes.

| Metric | Category | Evidence | E | A | P | F | I | M | C | O | W | X | L | T | B | N | Q | D |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `revenue_growth_yoy` | growth | standard definition | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ◐ | ● | – | – | – | ● |
| `loan_growth` | growth | standard definition | – | – | – | – | – | – | – | – | – | – | – | – | ● | ● | – | – |
| `deposit_growth` | growth | standard definition | – | – | – | – | – | – | – | – | – | – | – | – | ● | – | – | – |
| `premium_growth` | growth | standard definition | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ● | – |
| `ape_growth` | growth | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ◐ | – |
| `gross_margin` | profitability | standard definition | ● | ● | ● | ● | – | ○ | ○ | ◐ | – | ○ | ◐ | – | – | – | – | ● |
| `ebitda_margin` | profitability | standard definition | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ○ | ● | – | – | – | ● |
| `ebit_margin` | profitability | standard definition | ○ | ○ | ○ | ○ | ● | ○ | ○ | ○ | ○ | ○ | ○ | ○ | – | – | – | ○ |
| `pat_margin` | profitability | standard definition | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | – | – | – | ○ |
| `roa` | profitability | standard definition | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● | ● | ○ | ○ |
| `roe` | profitability | standard definition | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| `roce` | profitability | standard definition | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | – | – | – | ● |
| `roic` | profitability | standard definition | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | – | – | – | ○ |
| `effective_tax_rate` | profitability | standard definition | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| `ebitda_margin_pre_ind_as_116` | profitability | industry convention | ◐ | – | – | ○ | – | – | – | – | – | – | – | ● | – | – | – | ● |
| `other_income_to_pbt` | earnings_quality | standard definition | ● | ○ | ● | ● | ● | ○ | ○ | ○ | ○ | ○ | ○ | ○ | – | – | – | ● |
| `cfo_to_net_income` | earnings_quality | standard definition | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ◐ | ● | – | – | – | ● |
| `contract_assets_to_revenue` | earnings_quality | regulatory definition | ◐ | – | – | – | ● | – | – | – | ◐ | ● | ◐ | ◐ | – | – | – | – |
| `accruals_cf_based` | earnings_quality | established academic | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ◐ | ● | – | – | – | ● |
| `accruals_bs_sloan` | earnings_quality | established academic | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ◐ | ○ | – | – | – | ○ |
| `receivables_vs_revenue_growth` | earnings_quality | proposed rule | ● | ● | ● | ● | ● | ○ | ○ | ○ | ● | ● | ◐ | ○ | – | – | – | ○ |
| `inventory_vs_cogs_growth` | earnings_quality | proposed rule | ● | ● | ● | ● | – | ● | ○ | ● | – | ○ | ◐ | – | – | – | – | ● |
| `unbilled_vs_revenue_growth` | earnings_quality | proposed rule | ◐ | – | – | – | ● | – | – | – | ◐ | ● | ◐ | ◐ | – | – | – | – |
| `implied_yield_on_cash` | earnings_quality | proposed rule | ○ | ○ | ○ | ● | ● | ○ | ○ | ○ | ○ | ○ | ○ | ○ | – | – | – | ○ |
| `exceptional_items_to_pbt` | earnings_quality | proposed rule | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ○ | ○ | ○ | ● |
| `capitalised_borrowing_cost_ratio` | earnings_quality | proposed rule | ○ | ○ | ○ | – | – | ● | ● | ● | ● | ● | ● | ● | – | – | – | ○ |
| `depreciation_to_gross_ppe` | earnings_quality | established academic | ○ | ○ | ○ | ○ | ○ | ● | ● | ● | ● | ○ | – | ● | – | – | – | ○ |
| `discretionary_accruals_mjones` | earnings_quality | established academic | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | – | – | – | ◐ |
| `govt_incentive_to_ebitda` | earnings_quality | proposed rule | ● | ○ | ○ | ◐ | – | – | ● | – | – | – | – | ◐ | – | – | – | – |
| `govt_incentive_receivable_to_income` | earnings_quality | proposed rule | ● | ○ | ◐ | – | – | – | ● | – | – | – | – | – | – | – | – | – |
| `wholesale_retail_gap` | earnings_quality | proposed rule | – | ● | – | – | – | – | – | – | – | – | – | – | – | – | – | – |
| `warranty_provision_to_revenue` | earnings_quality | proposed rule | ○ | ● | – | – | – | – | – | – | – | – | – | – | – | – | – | ◐ |
| `rnd_capitalisation_ratio` | earnings_quality | proposed rule | ○ | ● | ● | – | ○ | – | – | – | – | – | – | – | – | – | – | – |
| `intangible_impairment_to_revenue` | earnings_quality | proposed rule | – | – | ● | – | ○ | – | – | – | – | – | – | ○ | – | – | – | – |
| `incentive_receivable_to_revenue` | earnings_quality | proposed rule | ○ | ◐ | – | – | – | – | ● | – | – | – | – | – | – | – | – | – |
| `core_grm` | earnings_quality | industry convention | – | – | – | – | – | – | – | ◐ | – | – | – | – | – | – | – | – |
| `inventory_gain_share_ebitda` | earnings_quality | proposed rule | – | – | – | – | – | ○ | – | ● | – | – | – | – | – | – | – | – |
| `govt_receivable_to_networth` | earnings_quality | proposed rule | – | – | – | – | – | – | – | ◐ | ◐ | – | – | – | – | – | – | – |
| `lps_income_to_pbt` | earnings_quality | proposed rule | – | – | – | – | – | – | – | – | ● | – | – | – | – | – | – | – |
| `regulatory_deferral_to_networth` | earnings_quality | proposed rule | – | – | – | – | – | – | – | – | ● | – | – | – | – | – | – | – |
| `claims_recognised_to_networth` | earnings_quality | proposed rule | – | – | – | – | – | – | – | – | ◐ | ● | – | – | – | – | – | – |
| `treasury_income_share` | earnings_quality | proposed rule | – | – | – | – | – | – | – | – | – | – | – | – | ● | – | – | – |
| `derecognition_gain_share` | earnings_quality | proposed rule | – | – | – | – | – | – | – | – | – | – | – | – | – | ● | – | – |
| `realised_gains_share_ins` | earnings_quality | proposed rule | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ● | – |
| `reserve_development_ratio` | earnings_quality | established academic | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ◐ | – |
| `asset_turnover` | efficiency | standard definition | ● | ○ | ○ | ● | ○ | ○ | ○ | ○ | ○ | ○ | ◐ | ○ | – | – | – | ● |
| `fixed_asset_turnover` | efficiency | standard definition | ● | ● | ○ | ○ | – | ● | ● | ○ | ○ | ○ | – | ○ | – | – | – | ○ |
| `dso` | efficiency | standard definition | ● | ● | ● | ● | ● | ○ | ○ | ○ | ● | ● | ◐ | ○ | – | – | – | ○ |
| `dio` | efficiency | standard definition | ● | ● | ● | ● | – | ● | ○ | ● | – | ○ | ◐ | – | – | – | – | ● |
| `dpo` | efficiency | standard definition | ● | ● | ○ | ● | – | ○ | ○ | ○ | ○ | ● | – | ○ | – | – | – | ● |
| `cash_conversion_cycle` | efficiency | standard definition | ● | ● | ● | ● | – | ○ | ○ | ○ | – | ● | – | – | – | – | – | ● |
| `operating_wc_to_revenue` | efficiency | standard definition | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ◐ | ○ | – | – | – | ○ |
| `dso_incl_unbilled` | efficiency | industry convention | ◐ | – | – | – | ● | – | – | – | ◐ | ● | – | – | – | – | – | – |
| `retention_to_revenue` | efficiency | industry convention | – | – | – | – | – | – | – | – | – | ● | – | – | – | – | – | – |
| `current_ratio` | liquidity | standard definition | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ◐ | ○ | – | – | – | ○ |
| `quick_ratio` | liquidity | standard definition | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | – | ○ | – | – | – | ○ |
| `cash_ratio` | liquidity | standard definition | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | – | – | – | ○ |
| `lcr` | liquidity | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | ● | ◐ | – | – |
| `nsfr` | liquidity | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | ○ | – | – | – |
| `alm_gap_1y_to_networth` | liquidity | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | ○ | ● | – | – |
| `debt_to_equity` | leverage | standard definition | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | – | ● | – | ● |
| `debt_to_assets` | leverage | standard definition | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | – | – | – | ○ |
| `net_debt_to_ebitda` | leverage | standard definition | ● | ● | ● | ○ | ○ | ● | ● | ● | ● | ● | ◐ | ● | – | – | – | ● |
| `lease_adj_net_debt_to_ebitda` | leverage | standard definition | ○ | ○ | ○ | ○ | ○ | – | – | ○ | – | – | – | ● | – | – | – | ● |
| `interest_coverage` | leverage | standard definition | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | – | – | – | ● |
| `dscr` | leverage | industry convention | – | – | – | – | – | ○ | ○ | ○ | ● | ● | ● | ○ | – | – | – | – |
| `ffo_to_debt` | leverage | industry convention | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● | ○ | ○ | ● | – | – | – | ○ |
| `net_debt_to_collections` | leverage | proposed rule | – | – | – | – | – | – | – | – | – | – | ● | – | – | – | – | – |
| `net_debt_incl_spectrum_to_ebitda` | leverage | industry convention | – | – | – | – | – | – | – | – | – | – | – | ● | – | – | – | – |
| `cfo_to_ebitda` | cash_flow | standard definition | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ◐ | ● | – | – | – | ● |
| `free_cash_flow` | cash_flow | standard definition | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | – | – | – | ● |
| `fcf_margin` | cash_flow | standard definition | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | – | – | – | ○ |
| `capex_to_depreciation` | investment | standard definition | ● | ● | ○ | ○ | ○ | ● | ● | ● | ● | ○ | – | ● | – | – | – | ○ |
| `capex_intensity` | investment | standard definition | ● | ● | ○ | ○ | ○ | ● | ● | ● | ● | ○ | – | ● | – | – | – | ○ |
| `rnd_intensity` | investment | industry convention | ○ | ● | ● | – | ○ | – | – | – | – | – | – | – | – | – | – | – |
| `cwip_to_gross_block` | investment | standard definition | ○ | ○ | ○ | – | – | ● | ● | ● | ● | ◐ | – | ● | – | – | – | – |
| `dividend_payout` | shareholder | standard definition | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| `employee_cost_ratio` | cost_structure | standard definition | ○ | ○ | ○ | ○ | ● | ○ | ○ | ○ | ○ | ○ | ○ | ○ | – | – | – | ○ |
| `subcontract_cost_ratio` | cost_structure | industry convention | – | – | – | – | ● | – | – | – | – | – | – | – | – | – | – | – |
| `rent_to_revenue` | cost_structure | industry convention | – | – | – | ◐ | – | – | – | – | – | – | – | ○ | – | – | – | ● |
| `intangibles_to_assets` | asset_quality | standard definition | ○ | ○ | ● | ○ | ○ | – | – | ○ | – | ◐ | – | ● | – | – | – | ○ |
| `goodwill_to_equity` | asset_quality | standard definition | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| `gnpa_ratio` | asset_quality | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | ● | ○ | – | – |
| `nnpa_ratio` | asset_quality | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | ● | ● | – | – |
| `provision_coverage_ratio` | asset_quality | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | ● | – | – | – |
| `slippage_ratio` | asset_quality | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | ● | ○ | – | – |
| `credit_cost` | asset_quality | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | ● | ● | – | – |
| `restructured_ratio` | asset_quality | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | ○ | ○ | – | – |
| `sma_ratio` | asset_quality | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | ◐ | ◐ | – | – |
| `gs3_ratio` | asset_quality | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | ◐ | ● | – | – |
| `stage2_ratio` | asset_quality | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | ◐ | ● | – | – |
| `stage3_coverage` | asset_quality | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | ◐ | ● | – | – |
| `write_off_ratio` | asset_quality | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | ○ | ● | – | – |
| `collection_efficiency` | asset_quality | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | – | ◐ | – | – |
| `related_party_to_revenue` | governance | proposed rule | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| `contingent_liabilities_to_networth` | governance | proposed rule | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| `promoter_pledge_pct` | governance | regulatory definition | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| `audit_opinion_flag` | governance | regulatory definition | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| `auditor_change_flag` | governance | regulatory definition | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| `rating_downgrade_flag` | governance | industry convention | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| `royalty_to_revenue` | governance | industry convention | ◐ | ○ | ○ | ● | – | – | – | – | – | – | – | – | – | – | – | ◐ |
| `group_loans_guarantees_to_networth` | governance | proposed rule | – | – | – | – | – | ○ | – | – | ○ | ● | ● | ○ | – | – | – | – |
| `group_exposure_to_networth` | governance | proposed rule | – | – | – | – | – | – | – | – | – | – | – | – | ○ | ● | ○ | – |
| `market_cap_fye` | market | standard definition | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| `book_to_market` | market | established academic | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| `equity_volatility_1y` | market | standard definition | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ◐ | ◐ | ◐ | ○ |
| `order_book_to_revenue` | sector_kpi | industry convention | ○ | ◐ | – | – | – | – | – | – | ◐ | ● | – | – | – | – | – | – |
| `customer_concentration_top` | sector_kpi | industry convention | ● | ○ | ◐ | – | ● | – | – | – | – | ◐ | – | – | – | – | – | – |
| `export_share` | sector_kpi | industry convention | ○ | ○ | ● | – | ◐ | ○ | – | – | – | – | – | – | – | – | – | ◐ |
| `capacity_utilisation` | sector_kpi | industry convention | ◐ | ○ | – | – | – | ● | ● | ● | ◐ | – | – | – | – | – | – | – |
| `volume_growth` | sector_kpi | industry convention | – | ● | – | ◐ | – | ● | ● | ● | – | – | – | – | – | – | – | – |
| `realisation_per_unit` | sector_kpi | industry convention | – | ● | – | – | – | ● | ● | ○ | – | – | – | – | – | – | – | – |
| `ebitda_per_unit` | sector_kpi | industry convention | – | ○ | – | – | – | ● | ● | – | – | – | – | – | – | – | – | – |
| `us_revenue_share` | sector_kpi | industry convention | – | – | ● | – | – | – | – | – | – | – | – | – | – | – | – | – |
| `anda_pipeline` | sector_kpi | industry convention | – | – | ● | – | – | – | – | – | – | – | – | – | – | – | – | – |
| `underlying_volume_growth` | sector_kpi | industry convention | – | – | – | ● | – | – | – | – | – | – | – | – | – | – | – | ◐ |
| `ad_spend_to_revenue` | sector_kpi | industry convention | – | ○ | ○ | ● | – | – | – | – | – | – | – | – | – | – | – | ○ |
| `cc_revenue_growth` | sector_kpi | industry convention | – | – | – | – | ● | – | – | – | – | – | – | – | – | – | – | – |
| `utilisation_rate` | sector_kpi | industry convention | – | – | – | – | ● | – | – | – | – | – | – | – | – | – | – | – |
| `attrition_rate` | sector_kpi | industry convention | – | – | – | – | ● | – | – | – | – | – | – | – | – | – | – | – |
| `revenue_per_employee` | sector_kpi | industry convention | – | – | – | – | ● | – | – | – | – | – | – | – | – | – | – | – |
| `deal_tcv_to_revenue` | sector_kpi | industry convention | – | – | – | – | ● | – | – | – | – | – | – | – | – | – | – | – |
| `cost_per_unit` | sector_kpi | industry convention | – | – | – | – | – | ● | ● | – | – | – | – | – | – | – | – | – |
| `power_fuel_cost_per_tonne` | sector_kpi | industry convention | – | – | – | – | – | ○ | ● | – | – | – | – | – | – | – | – | – |
| `freight_cost_per_tonne` | sector_kpi | industry convention | – | – | – | – | – | ○ | ● | – | – | – | – | – | – | – | – | – |
| `raw_material_cost_per_tonne` | sector_kpi | industry convention | – | – | – | – | – | ● | ● | – | – | – | – | – | – | – | – | – |
| `reserve_life` | sector_kpi | industry convention | – | – | – | – | – | ◐ | – | ◐ | – | – | – | – | – | – | – | – |
| `reported_grm` | sector_kpi | industry convention | – | – | – | – | – | – | – | ◐ | – | – | – | – | – | – | – | – |
| `plf` | sector_kpi | regulatory definition | – | – | – | – | – | – | – | – | ● | – | – | – | – | – | – | – |
| `paf` | sector_kpi | regulatory definition | – | – | – | – | – | – | – | – | ◐ | – | – | – | – | – | – | – |
| `return_on_regulated_equity` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | ◐ | – | – | – | – | – | – | – |
| `receivable_days_discoms` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | ● | – | – | – | – | – | – | – |
| `atc_losses` | sector_kpi | regulatory definition | – | – | – | – | – | – | – | – | ◐ | – | – | – | – | – | – | – |
| `order_inflow_growth` | sector_kpi | industry convention | ◐ | – | – | – | – | – | – | – | – | ● | – | – | – | – | – | – |
| `presales_growth` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | ● | – | – | – | – | – |
| `collections_to_presales` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | ● | – | – | – | – | – |
| `realisation_per_sqft` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | ● | – | – | – | – | – |
| `inventory_overhang_months` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | ● | – | – | – | – | – |
| `customer_advances_to_inventory` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | ● | – | – | – | – | – |
| `rental_occupancy` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | ◐ | – | – | – | – | ◐ |
| `arpu` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | – | ● | – | – | – | – |
| `churn_rate` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | – | ● | – | – | – | – |
| `subscriber_growth` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | – | ● | – | – | – | – |
| `tenancy_ratio` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | – | ◐ | – | – | – | – |
| `sssg` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ● |
| `revenue_per_sqft` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ● |
| `retail_area_growth` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ● |
| `vnb_margin` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ◐ | – |
| `operating_roev` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ◐ | – |
| `persistency_13m` | sector_kpi | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ◐ | – |
| `persistency_61m` | sector_kpi | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ◐ | – |
| `protection_share` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ◐ | – |
| `loss_ratio` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ◐ | – |
| `expense_ratio_ins` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ● | – |
| `combined_ratio` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ◐ | – |
| `retention_ratio_ins` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ◐ | – |
| `reserve_to_nep` | sector_kpi | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ◐ | – |
| `fda_compliance_flag` | regulatory | regulatory definition | – | – | ● | – | – | – | – | – | – | – | – | – | – | – | – | – |
| `nim` | fin_profitability | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | ● | ● | – | – |
| `yield_on_advances` | fin_profitability | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | ○ | ● | – | – |
| `cost_of_funds` | fin_profitability | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | ● | ● | – | – |
| `fee_income_share` | fin_profitability | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | ○ | ○ | – | – |
| `investment_yield_ins` | fin_profitability | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ● | – |
| `casa_ratio` | fin_funding | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | ● | – | – | – |
| `credit_deposit_ratio` | fin_funding | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | ● | – | – | – |
| `short_term_borrowing_share` | fin_funding | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | – | ● | – | – |
| `cost_to_income` | fin_efficiency | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | ● | ● | – | – |
| `opex_to_aum` | fin_efficiency | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | – | ● | – | – |
| `crar` | capital | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | ● | ● | – | – |
| `cet1_ratio` | capital | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | ● | – | – | – |
| `tier1_ratio` | capital | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | ○ | ● | – | – |
| `basel_leverage_ratio` | capital | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | ● | – | – | – |
| `rwa_density` | capital | industry convention | – | – | – | – | – | – | – | – | – | – | – | – | ○ | ○ | – | – |
| `solvency_ratio_ins` | capital | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | – | – | ● | – |

### C2. Model applicability matrix

A applicable · A* applicable with adjustment · C interpret with caution · – not applicable. Rationales and adjustments for each cell are in `forensic_model_applicability.csv`.

| Model | Evidence | E | A | P | F | I | M | C | O | W | X | L | T | B | N | Q | D |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `altman_z_1968` | established academic | A | A* | A | A | C | A | A | C | – | A* | – | C | – | – | – | C |
| `altman_z_double_prime` | established academic | A | A | A | A | A | A | A | A* | C | A* | C | A* | – | – | – | A |
| `beneish_m_8` | established academic | A | A | A | A | A* | C | A | C | C | A* | C | A* | – | – | – | A |
| `ohlson_o_1980` | established academic | A* | A* | A* | A* | A* | A* | A* | A* | C | A* | C | A* | – | – | – | A* |
| `piotroski_f` | established academic | A | A | A | A | A* | A | A | A | C | A* | C | A* | – | – | – | A |
| `montier_c` | practitioner method | A | A | A | A | A* | A | A | A* | C | A* | C | A* | – | – | – | A |
| `zmijewski_1984` | established academic | A* | A* | A* | A* | A* | A* | A* | A* | C | A* | C | A* | – | – | – | A* |
| `naive_dd` | established academic | A | A | A | A | A | A | A | A | A | A | A | A | C | C | C | A |
| `bank_z_score` | established academic | – | – | – | – | – | – | – | – | – | – | – | – | A | A | C | – |
| `rbi_pca_bank_check` | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | A | – | – | – |
| `rbi_pca_nbfc_check` | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | – | A* | – | – |
| `irdai_solvency_check` | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | – | – | A | – |
| `camels_dashboard` | regulatory definition | – | – | – | – | – | – | – | – | – | – | – | – | A | A* | – | – |

---

## Part D. Limitations, validity threats and validation plan

### D1. Methodological limitations

1. **The models were estimated on historical US samples.** Altman (1946–65), Ohlson (1970–76), Beneish (1982–92) and Piotroski (1976–96) all used US data. Their coefficients and cut-offs carry that era's accounting rules, interest rates and bankruptcy law. India's insolvency regime (IBC 2016), its promoter-controlled ownership and the presence of state-owned firms all differ. Published cut-offs are therefore shown only as **reference points**.
2. **A financial ratio is not a fraud finding.** Beneish and Montier screen for patterns that are *consistent with* manipulation. Legitimate rapid growth, acquisitions and business-model changes trigger the same signals, and Montier himself noted high-scoring firms that were not manipulators. The app's language should say "warrants review", never "manipulator".
3. **The data history is short.** yfinance typically provides about four annual periods for NSE tickers. Several methods (Piotroski, bank Z-score, multi-period persistence rules, modified Jones) are only just computable or not computable at all. The integration guide recommends storing a snapshot on every run and backfilling from annual reports.
4. **Definitions of operating KPIs are not standardised.** Utilisation, SSSG, pre-sales, ARPU, GRM, collection efficiency and VNB are company-defined, so comparison across companies needs a definition check.
5. **Peer-relative rules depend on the peer set.** NSE sector peer groups can be small (e.g. listed insurers, tower companies). Percentile ranks within very small groups are unstable, so record the peer count with every percentile.
6. **Regulatory thresholds change.** RBI consolidated its regulations into new entity-wise Directions in 2025–26, the ECL framework for banks starts in April 2027, and IRDAI's risk-based capital regime is in development. The `regulatory_thresholds` fields must be reviewed every release.

### D2. Proposed validation plan (for the MBA project write-up)

| Step | Method | Output |
|---|---|---|
| 1. Data validation | For 5–10 companies per sector, reconcile yfinance fields against the filed results (XBRL/PDF). Log the differences by field. | Field-reliability table per sector |
| 2. Known-case back-test | Apply the applicable models to documented Indian cases in the years before the events became public. Examples: governance failures and defaults such as Satyam (2009), IL&FS (2018), DHFL (2019), and SEBI or exchange enforcement cases. | Hit/miss table. Treat it as illustrative, because the sample is small and selected. |
| 3. Peer stability | Re-run percentile flags with alternative peer definitions (NSE industry vs basic industry). | Sensitivity of flags |
| 4. Expert review | Have faculty or practitioners review the sector KPIs and red flags. | Revised registry version |
| 5. Disclosure | Publish the evidence level, threshold policy and data source for every number displayed. | Transparent UI |

A re-estimation of any model on Indian data (for example, a logit on Indian defaults following Bandyopadhyay 2006) would be a separate, new model. It needs its own estimation and hold-out samples and must not overwrite the published coefficients.

---

## Appendix E. Full metric dictionary (generated from the registry)


### Growth

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `revenue_growth_yoy` | Revenue growth (YoY) | (Revenue_t - Revenue_t-1) / \|Revenue_t-1\| | standard | none_peer_relative | ratio |
| `loan_growth` | Advances / AUM growth | Advances_t / Advances_t-1 - 1 | standard | none_peer_relative | ratio |
| `deposit_growth` | Deposit growth | Deposits_t / Deposits_t-1 - 1 | standard | none_peer_relative | ratio |
| `premium_growth` | Gross premium growth | Gross premium_t / Gross premium_t-1 - 1 | standard | none_peer_relative | ratio |
| `ape_growth` | APE growth (life) | APE_t / APE_t-1 - 1 | industry | none_peer_relative | ratio |

### Profitability

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `gross_margin` | Gross margin (materials-based) | (Revenue - COGS) / Revenue, COGS = materials consumed + purchases of stock-in-trade + change in inventories | standard | none_peer_relative | ratio |
| `ebitda_margin` | EBITDA margin | EBITDA / Revenue | standard | none_peer_relative | ratio |
| `ebit_margin` | EBIT margin | EBIT / Revenue | standard | none_peer_relative | ratio |
| `pat_margin` | Net profit margin | Profit after tax / Revenue | standard | none_peer_relative | ratio |
| `roa` | Return on assets | PAT / Average total assets | standard | none_peer_relative | ratio |
| `roe` | Return on equity | PAT / Average shareholders' equity | standard | none_peer_relative | ratio |
| `roce` | Return on capital employed | EBIT / Average capital employed; capital employed = Total assets - Current liabilities | standard | none_peer_relative | ratio |
| `roic` | Return on invested capital (pre-goodwill option) | EBIT x (1 - effective tax rate) / Average (Total equity + Total debt + Lease liabilities - Cash - Current investments) | standard | none_peer_relative | ratio |
| `effective_tax_rate` | Effective tax rate | Tax expense / Profit before tax | standard | none_peer_relative | ratio |
| `ebitda_margin_pre_ind_as_116` | EBITDA margin pre-Ind AS 116 | (EBITDA - Lease payments) / Revenue | industry | none_peer_relative | ratio |

### Earnings Quality

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `other_income_to_pbt` | Other income share of PBT | Other income / Profit before tax | standard | none_peer_relative | ratio |
| `cfo_to_net_income` | CFO / PAT | CFO / Profit after tax | standard | none_peer_relative | ratio |
| `contract_assets_to_revenue` | Contract assets (unbilled) / revenue | (Contract assets + Unbilled revenue) / Revenue | regulatory | none_peer_relative | ratio |
| `accruals_cf_based` | Total accruals (cash-flow based) / avg assets | (Net income from continuing operations - CFO) / Average total assets | academic | none_peer_relative | ratio |
| `accruals_bs_sloan` | Total accruals (balance-sheet, Sloan 1996) | [(dCA - dCash) - (dCL - dCurrent borrowings - dTax payable) - Depreciation] / Average total assets | academic | none_peer_relative | ratio |
| `receivables_vs_revenue_growth` | Receivables growth minus revenue growth | (Receivables_t / Receivables_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** | directional_rule | ratio |
| `inventory_vs_cogs_growth` | Inventory growth minus COGS growth | (Inventory_t / Inventory_t-1 - 1) - (COGS_t / COGS_t-1 - 1) | **proposed** | directional_rule | ratio |
| `unbilled_vs_revenue_growth` | Unbilled revenue growth minus revenue growth | (Contract assets_t / Contract assets_t-1 - 1) - (Revenue_t / Revenue_t-1 - 1) | **proposed** | directional_rule | ratio |
| `implied_yield_on_cash` | Implied yield on cash and investments | Other income / Average (Cash + Current investments + Non-current investments if disclosed) | **proposed** | none_peer_relative | ratio |
| `exceptional_items_to_pbt` | Exceptional items / PBT (absolute) | \|Exceptional items\| / \|PBT\| | **proposed** | none_peer_relative | ratio |
| `capitalised_borrowing_cost_ratio` | Capitalised borrowing cost / total borrowing cost | Borrowing costs capitalised / (Finance costs in P&L + Borrowing costs capitalised) | **proposed** | none_peer_relative | ratio |
| `depreciation_to_gross_ppe` | Depreciation / gross PPE | Depreciation / Gross block | academic | none_peer_relative | ratio |
| `discretionary_accruals_mjones` | Discretionary accruals (modified Jones) | Residual of TA/A_t-1 = a1(1/A_t-1) + a2((dREV - dREC)/A_t-1) + a3(PPE/A_t-1), with coefficients estimated cross-sectionally per sector-year (REV change uses dREV in estimation, dREV - dREC in prediction per Dechow et al. 1995) | academic | none_peer_relative | ratio |
| `govt_incentive_to_ebitda` | Government incentives / EBITDA | PLI and other government incentive income / EBITDA | **proposed** | none_peer_relative | ratio |
| `govt_incentive_receivable_to_income` | Incentive receivable / incentive income | Government incentives receivable / Incentive income recognised in the year | **proposed** | none_peer_relative | times |
| `wholesale_retail_gap` | Wholesale dispatches vs retail registrations gap | (Company domestic wholesale units - VAHAN retail registrations) / VAHAN retail registrations, same period | **proposed** | directional_rule | ratio |
| `warranty_provision_to_revenue` | Warranty provision charge / revenue | Warranty provision charged / Revenue | **proposed** | none_peer_relative | ratio |
| `rnd_capitalisation_ratio` | R&D capitalisation ratio | R&D capitalised / (R&D expensed + R&D capitalised) | **proposed** | none_peer_relative | ratio |
| `intangible_impairment_to_revenue` | Intangible impairment / revenue | Impairment of intangibles / Revenue | **proposed** | none_peer_relative | ratio |
| `incentive_receivable_to_revenue` | State incentive receivables / revenue | Government incentive receivable / Revenue | **proposed** | none_peer_relative | ratio |
| `core_grm` | Core GRM (ex inventory gains) | Reported GRM - Inventory gain per barrel (as disclosed) | industry | none_peer_relative | USD/bbl |
| `inventory_gain_share_ebitda` | Inventory gain/(loss) / EBITDA | Inventory gain/(loss) / EBITDA | **proposed** | none_peer_relative | ratio |
| `govt_receivable_to_networth` | Government compensation receivable / net worth | Receivables from Government / Equity | **proposed** | none_peer_relative | ratio |
| `lps_income_to_pbt` | Late payment surcharge income / PBT | LPS income / PBT | **proposed** | none_peer_relative | ratio |
| `regulatory_deferral_to_networth` | Regulatory deferral balances / net worth | Net regulatory deferral account debit balance / Equity | **proposed** | none_peer_relative | ratio |
| `claims_recognised_to_networth` | Claims recognised / net worth | Claims/arbitration amounts recognised in receivables / Equity | **proposed** | none_peer_relative | ratio |
| `treasury_income_share` | Treasury gains / operating profit | Profit on sale/revaluation of investments / Pre-provision operating profit | **proposed** | none_peer_relative | ratio |
| `derecognition_gain_share` | Gain on loan derecognition / PBT | Gain on assignment/derecognition / PBT | **proposed** | none_peer_relative | ratio |
| `realised_gains_share_ins` | Realised investment gains / PBT | Realised gains on investments / PBT | **proposed** | none_peer_relative | ratio |
| `reserve_development_ratio` | Prior-year reserve development / opening reserves | (Favourable)/adverse development of prior-year claims / Opening claims reserves | academic | none_peer_relative | ratio |

### Efficiency

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `asset_turnover` | Total asset turnover | Revenue / Average total assets | standard | none_peer_relative | times |
| `fixed_asset_turnover` | Fixed asset turnover | Revenue / Average net PPE | standard | none_peer_relative | times |
| `dso` | Days sales outstanding | Average trade receivables / Revenue x 365 | standard | none_peer_relative | days |
| `dio` | Days inventory outstanding | Average inventory / COGS x 365 | standard | none_peer_relative | days |
| `dpo` | Days payables outstanding | Average trade payables / COGS x 365 | standard | none_peer_relative | days |
| `cash_conversion_cycle` | Cash conversion cycle | DSO + DIO - DPO | standard | none_peer_relative | days |
| `operating_wc_to_revenue` | Operating working capital / revenue | (Current assets - Cash - Current investments - (Current liabilities - Current borrowings)) / Revenue | standard | none_peer_relative | ratio |
| `dso_incl_unbilled` | DSO including unbilled revenue | (Trade receivables + Contract assets) / Revenue x 365 | industry | none_peer_relative | days |
| `retention_to_revenue` | Retention money receivable / revenue | Retention receivables / Revenue | industry | none_peer_relative | ratio |

### Liquidity

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `current_ratio` | Current ratio | Current assets / Current liabilities | standard | none_peer_relative | times |
| `quick_ratio` | Quick ratio | (Current assets - Inventory) / Current liabilities | standard | none_peer_relative | times |
| `cash_ratio` | Cash ratio | (Cash + Current investments) / Current liabilities | standard | none_peer_relative | times |
| `lcr` | Liquidity coverage ratio | HQLA / Net cash outflows over 30 days (reported) | regulatory | none_peer_relative | percent |
| `nsfr` | Net stable funding ratio | Available stable funding / Required stable funding (reported) | regulatory | none_peer_relative | percent |
| `alm_gap_1y_to_networth` | Cumulative 1-year ALM gap / net worth | Cumulative negative gap up to 1 year / Equity | industry | none_peer_relative | ratio |

### Leverage

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `debt_to_equity` | Debt to equity | Total borrowings / Shareholders' equity | standard | none_peer_relative | times |
| `debt_to_assets` | Debt to assets | Total borrowings / Total assets | standard | none_peer_relative | ratio |
| `net_debt_to_ebitda` | Net debt / EBITDA | (Total borrowings - Cash - Current investments) / EBITDA | standard | none_peer_relative | times |
| `lease_adj_net_debt_to_ebitda` | Lease-adjusted net debt / EBITDA | (Total borrowings + Lease liabilities - Cash - Current investments) / EBITDA (post-Ind AS 116) | standard | none_peer_relative | times |
| `interest_coverage` | Interest coverage (EBIT) | EBIT / Finance costs | standard | none_peer_relative | times |
| `dscr` | Debt service coverage ratio | (CFO + Interest paid) / (Interest paid + Scheduled principal repayment) | industry | none_peer_relative | times |
| `ffo_to_debt` | FFO / Debt | (CFO - Change in working capital) / Total borrowings | industry | none_peer_relative | ratio |
| `net_debt_to_collections` | Net debt / annual collections | (Total borrowings - Cash - Current investments) / Collections | **proposed** | none_peer_relative | times |
| `net_debt_incl_spectrum_to_ebitda` | Net debt incl. spectrum & AGR liabilities / EBITDA | (Borrowings + Lease liabilities + Deferred spectrum & AGR obligations - Cash) / EBITDA | industry | none_peer_relative | times |

### Cash Flow

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `cfo_to_ebitda` | Cash conversion (CFO / EBITDA) | CFO / EBITDA | standard | none_peer_relative | ratio |
| `free_cash_flow` | Free cash flow | CFO - Capex | standard | none_peer_relative | INR |
| `fcf_margin` | FCF margin | (CFO - Capex) / Revenue | standard | none_peer_relative | ratio |

### Investment

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `capex_to_depreciation` | Capex / Depreciation | Capex / Depreciation & amortisation | standard | none_peer_relative | times |
| `capex_intensity` | Capex intensity | Capex / Revenue | standard | none_peer_relative | ratio |
| `rnd_intensity` | R&D intensity | (R&D expensed + R&D capitalised) / Revenue | industry | none_peer_relative | ratio |
| `cwip_to_gross_block` | CWIP / gross block | Capital work-in-progress / Gross PPE | standard | none_peer_relative | ratio |

### Shareholder

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `dividend_payout` | Dividend payout | Dividends paid / PAT | standard | none_peer_relative | ratio |

### Cost Structure

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `employee_cost_ratio` | Employee cost / revenue | Employee benefits expense / Revenue | standard | none_peer_relative | ratio |
| `subcontract_cost_ratio` | Subcontracting cost / revenue | Subcontract cost / Revenue | industry | none_peer_relative | ratio |
| `rent_to_revenue` | Lease payments / revenue | Lease cash payments / Revenue | industry | none_peer_relative | ratio |

### Asset Quality

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `intangibles_to_assets` | Intangibles / total assets | (Goodwill + Other intangibles) / Total assets | standard | none_peer_relative | ratio |
| `goodwill_to_equity` | Goodwill / equity | Goodwill / Shareholders' equity | standard | none_peer_relative | ratio |
| `gnpa_ratio` | Gross NPA ratio | Gross NPAs / Gross advances | regulatory | none_peer_relative | ratio |
| `nnpa_ratio` | Net NPA ratio | Net NPAs / Net advances | regulatory | regulatory | ratio |
| `provision_coverage_ratio` | Provision coverage ratio | Specific provisions on NPAs / Gross NPAs | industry | none_peer_relative | ratio |
| `slippage_ratio` | Slippage ratio | Fresh slippages / Opening standard advances | industry | none_peer_relative | ratio |
| `credit_cost` | Credit cost | Credit provisions / Average advances (or AUM) | industry | none_peer_relative | ratio |
| `restructured_ratio` | Restructured standard advances ratio | Restructured standard advances / Gross advances | regulatory | none_peer_relative | ratio |
| `sma_ratio` | SMA-1 + SMA-2 ratio (where disclosed) | SMA-1 and SMA-2 book / Gross advances | regulatory | none_peer_relative | ratio |
| `gs3_ratio` | Gross Stage 3 ratio | Gross Stage 3 loans / Gross loans | regulatory | none_peer_relative | ratio |
| `stage2_ratio` | Stage 2 ratio | Stage 2 loans / Gross loans | regulatory | none_peer_relative | ratio |
| `stage3_coverage` | Stage 3 ECL coverage | Stage 3 ECL allowance / Gross Stage 3 | industry | none_peer_relative | ratio |
| `write_off_ratio` | Write-off ratio | Write-offs / Average gross advances | industry | none_peer_relative | ratio |
| `collection_efficiency` | Collection efficiency (reported) | As reported (definition varies) | industry | none_peer_relative | percent |

### Governance

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `related_party_to_revenue` | Related-party transactions / revenue | Sum of related-party sales, purchases, loans and guarantees given / Revenue (or total income for financials) | **proposed** | none_peer_relative | ratio |
| `contingent_liabilities_to_networth` | Contingent liabilities / net worth | Contingent liabilities (excl. capital commitments) / Equity | **proposed** | none_peer_relative | ratio |
| `promoter_pledge_pct` | Promoter shares pledged / encumbered | Encumbered promoter shares / Promoter shareholding | regulatory | none_peer_relative | percent |
| `audit_opinion_flag` | Modified audit opinion / emphasis of matter | 1 if qualified/adverse/disclaimer opinion or material-uncertainty-on-going-concern paragraph; else 0 | regulatory | none_peer_relative | flag |
| `auditor_change_flag` | Auditor resignation / unscheduled change | 1 if statutory auditor resigned mid-term or was replaced outside rotation; else 0 | regulatory | none_peer_relative | flag |
| `rating_downgrade_flag` | Credit rating downgrade / negative watch | 1 if any downgrade, 'issuer not cooperating' or negative watch in last 12 months | industry | none_peer_relative | flag |
| `royalty_to_revenue` | Royalty / technical fees to related party / revenue | Royalty paid / Revenue | industry | none_peer_relative | ratio |
| `group_loans_guarantees_to_networth` | Loans + guarantees to group entities / net worth | (Loans and advances to group SPVs + Guarantees given) / Equity | **proposed** | none_peer_relative | ratio |
| `group_exposure_to_networth` | Exposure to promoter group / net worth | Loans/investments in group entities / Equity | **proposed** | none_peer_relative | ratio |

### Market

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `market_cap_fye` | Market capitalisation at FY end | Share price at FY end x Shares outstanding | standard | none_peer_relative | INR |
| `book_to_market` | Book-to-market | Shareholders' equity / Market capitalisation at FY end | academic | none_peer_relative | ratio |
| `equity_volatility_1y` | Annualised equity volatility (1y) | Std. dev. of daily log returns x sqrt(252) | standard | none_peer_relative | ratio |

### Sector Kpi

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `order_book_to_revenue` | Order book / TTM revenue (book-to-bill cover) | Closing order book / Trailing-12-month revenue | industry | none_peer_relative | times |
| `customer_concentration_top` | Top-customer revenue share | Revenue from top customer(s) / Revenue | industry | none_peer_relative | percent |
| `export_share` | Export / overseas revenue share | Export revenue / Revenue | industry | none_peer_relative | ratio |
| `capacity_utilisation` | Capacity utilisation | Production (or sales) volume / Installed capacity (time-weighted for additions) | industry | none_peer_relative | ratio |
| `volume_growth` | Sales volume growth | (Volume_t / Volume_t-1) - 1 | industry | none_peer_relative | ratio |
| `realisation_per_unit` | Revenue realisation per unit | Revenue (relevant segment) / Units sold | industry | none_peer_relative | INR/unit |
| `ebitda_per_unit` | EBITDA per unit (vehicle / tonne) | EBITDA / Units sold | industry | none_peer_relative | INR/unit |
| `us_revenue_share` | US / regulated-market revenue share | US revenue / Revenue | industry | none_peer_relative | ratio |
| `anda_pipeline` | ANDA pipeline (filed, pending, approved) | Counts as reported | industry | none_peer_relative | count |
| `underlying_volume_growth` | Underlying volume growth (reported) | As reported by management | industry | none_peer_relative | percent |
| `ad_spend_to_revenue` | Advertising & promotion / revenue | A&P expense / Revenue | industry | none_peer_relative | ratio |
| `cc_revenue_growth` | Constant-currency revenue growth (reported) | As reported | industry | none_peer_relative | percent |
| `utilisation_rate` | Utilisation (reported) | As reported (billable effort / available effort; company definition) | industry | none_peer_relative | percent |
| `attrition_rate` | Attrition (LTM, reported) | As reported | industry | none_peer_relative | percent |
| `revenue_per_employee` | Revenue per employee | Revenue / Average headcount | industry | none_peer_relative | INR |
| `deal_tcv_to_revenue` | Deal TCV / revenue (book-to-bill) | Deal TCV (converted) / Revenue of the same period | industry | none_peer_relative | times |
| `cost_per_unit` | Operating cost per unit | (Revenue - EBITDA) / Units sold | industry | none_peer_relative | INR/unit |
| `power_fuel_cost_per_tonne` | Power & fuel cost per tonne | Power & fuel cost / Sales volume (tonnes) | industry | none_peer_relative | INR/t |
| `freight_cost_per_tonne` | Freight cost per tonne | Freight & forwarding / Sales volume | industry | none_peer_relative | INR/t |
| `raw_material_cost_per_tonne` | Raw material cost per tonne | Raw material cost / Sales volume | industry | none_peer_relative | INR/t |
| `reserve_life` | Reserve life (years) | Proved reserves / Annual production | industry | none_peer_relative | years |
| `reported_grm` | Reported gross refining margin | As reported (USD/bbl) | industry | none_peer_relative | USD/bbl |
| `plf` | Plant load factor | Actual generation / (Capacity x hours) | regulatory | none_peer_relative | percent |
| `paf` | Plant availability factor | As defined in CERC/SERC tariff regulations | regulatory | none_peer_relative | percent |
| `return_on_regulated_equity` | Return on regulated equity | PAT (regulated business) / Average regulated equity | industry | none_peer_relative | ratio |
| `receivable_days_discoms` | Receivable days on discom sales | Receivables from discoms / Revenue x 365 | industry | none_peer_relative | days |
| `atc_losses` | AT&C losses | As reported (distribution) | regulatory | none_peer_relative | percent |
| `order_inflow_growth` | Order inflow growth | Order inflow_t / Order inflow_t-1 - 1 | industry | none_peer_relative | ratio |
| `presales_growth` | Pre-sales (bookings) growth | Pre-sales value_t / Pre-sales value_t-1 - 1 | industry | none_peer_relative | ratio |
| `collections_to_presales` | Collections / pre-sales | Customer collections / Pre-sales value | industry | none_peer_relative | ratio |
| `realisation_per_sqft` | Realisation per sq ft | Pre-sales value / Pre-sales area | industry | none_peer_relative | INR/sqft |
| `inventory_overhang_months` | Unsold inventory overhang (months) | Unsold inventory value / Average monthly pre-sales value | industry | none_peer_relative | months |
| `customer_advances_to_inventory` | Customer advances / inventory | Contract liabilities (advances) / Inventory | industry | none_peer_relative | ratio |
| `rental_occupancy` | Rental portfolio occupancy | As reported | industry | none_peer_relative | percent |
| `arpu` | ARPU (monthly) | Service revenue / Average subscribers / Months in period | industry | none_peer_relative | INR/month |
| `churn_rate` | Monthly churn (reported) | As reported | industry | none_peer_relative | percent |
| `subscriber_growth` | Subscriber growth | Closing subs_t / Closing subs_t-1 - 1 | industry | none_peer_relative | ratio |
| `tenancy_ratio` | Tower tenancy ratio | Tenancies / Towers | industry | none_peer_relative | times |
| `sssg` | Same-store sales growth (reported) | As reported (like-for-like) | industry | none_peer_relative | percent |
| `revenue_per_sqft` | Revenue per sq ft | Revenue / Average retail area | industry | none_peer_relative | INR/sqft |
| `retail_area_growth` | Retail area growth | Area_t / Area_t-1 - 1 | industry | none_peer_relative | ratio |
| `vnb_margin` | VNB margin (life) | Value of new business / APE | industry | none_peer_relative | ratio |
| `operating_roev` | Operating return on embedded value (life) | As reported (EV operating profit / opening EV) | industry | none_peer_relative | percent |
| `persistency_13m` | 13th-month persistency (life) | As reported (premium basis, IRDAI form) | regulatory | none_peer_relative | percent |
| `persistency_61m` | 61st-month persistency (life) | As reported | regulatory | none_peer_relative | percent |
| `protection_share` | Protection share of new business (life) | Protection premium / New business premium | industry | none_peer_relative | ratio |
| `loss_ratio` | Claims (loss) ratio (general) | Net claims incurred / Net earned premium | industry | none_peer_relative | ratio |
| `expense_ratio_ins` | Expense ratio (incl. commission) | (Operating expenses + Net commission) / Net written premium | industry | none_peer_relative | ratio |
| `combined_ratio` | Combined ratio (general) | Loss ratio + Expense ratio | industry | none_peer_relative | ratio |
| `retention_ratio_ins` | Retention ratio (general) | Net written premium / Gross written premium | industry | none_peer_relative | ratio |
| `reserve_to_nep` | Claims reserves / NEP (general) | Outstanding claims incl. IBNR / Net earned premium | industry | none_peer_relative | ratio |

### Regulatory

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `fda_compliance_flag` | USFDA compliance flag | 1 if any key plant under warning letter, import alert or OAI classification | regulatory | none_peer_relative | flag |

### Fin Profitability

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `nim` | Net interest margin | Net interest income / Average interest-earning assets | industry | none_peer_relative | ratio |
| `yield_on_advances` | Yield on advances | Interest on advances / Average advances | industry | none_peer_relative | ratio |
| `cost_of_funds` | Cost of funds | Interest expended / Average interest-bearing liabilities | industry | none_peer_relative | ratio |
| `fee_income_share` | Fee income / total income | Fee & commission income / (NII + Non-interest income) | industry | none_peer_relative | ratio |
| `investment_yield_ins` | Investment yield | Investment income / Average investment assets | industry | none_peer_relative | ratio |

### Fin Funding

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `casa_ratio` | CASA ratio | CASA deposits / Total deposits | industry | none_peer_relative | ratio |
| `credit_deposit_ratio` | Credit-deposit ratio | Net advances / Deposits | industry | none_peer_relative | ratio |
| `short_term_borrowing_share` | Commercial paper / short-term borrowing share | CP + short-term borrowings / Total borrowings | industry | none_peer_relative | ratio |

### Fin Efficiency

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `cost_to_income` | Cost-to-income | Operating expenses / (NII + Non-interest income) | industry | none_peer_relative | ratio |
| `opex_to_aum` | Opex / average AUM | Operating expenses / Average AUM | industry | none_peer_relative | ratio |

### Capital

| ID | Name | Formula | Evidence | Threshold policy | Unit |
|---|---|---|---|---|---|
| `crar` | CRAR | Total capital / Risk-weighted assets (reported) | regulatory | regulatory | percent |
| `cet1_ratio` | CET1 ratio | CET1 capital / RWA (reported) | regulatory | regulatory | percent |
| `tier1_ratio` | Tier 1 ratio | Tier 1 capital / RWA (reported) | regulatory | regulatory | percent |
| `basel_leverage_ratio` | Basel III leverage ratio | Tier 1 capital / Exposure measure (reported) | regulatory | regulatory | percent |
| `rwa_density` | RWA density | Risk-weighted assets / Total assets | industry | none_peer_relative | ratio |
| `solvency_ratio_ins` | Solvency ratio | Available solvency margin / Required solvency margin (reported) | regulatory | regulatory | percent |

### Regulatory thresholds stored in the registry

| Metric | Sector | Thresholds (as published; verify before use) | Source |
|---|---|---|---|
| `nnpa_ratio` | banking | risk_threshold_1: >=6.0% and <9.0%; risk_threshold_2: >=9.0% and <12.0%; risk_threshold_3: >=12.0% | `rbi_pca_banks2021` |
| `nnpa_ratio` | nbfc | risk_threshold_1: >6% and <=9% (incl. NPIs); risk_threshold_2: >9% and <=12%; risk_threshold_3: >12% | `rbi_pca_nbfc2021` |
| `crar` | banking | indicator: regulatory minimum CRAR + applicable CCB (9% + 2.5% = 11.5% at the time of the 2021 framework); risk_threshold_1: up to 250 bps below indicator; risk_threshold_2: more than 250 bps but not exceeding 400 bps below; risk_threshold_3: in excess of 400 bps below | `rbi_pca_banks2021` |
| `crar` | nbfc | regulatory_minimum: 15% (NBFC-ML and above, NBFC-D); risk_threshold_1: <15% and >=12%; risk_threshold_2: <12% and >=9%; risk_threshold_3: <9% | `rbi_pca_nbfc2021` |
| `cet1_ratio` | banking | indicator: CET1 pre-specified trigger + CCB (5.5% + 2.5% = 8.0% at the time of the 2021 framework); risk_threshold_1: up to 162.50 bps below indicator; risk_threshold_2: more than 162.50 bps but not exceeding 312.50 bps below; risk_threshold_3: in excess of 312.50 bps below | `rbi_pca_banks2021` |
| `tier1_ratio` | nbfc | regulatory_minimum: 10%; risk_threshold_1: <10% and >=8%; risk_threshold_2: <8% and >=6%; risk_threshold_3: <6% | `rbi_pca_nbfc2021` |
| `basel_leverage_ratio` | banking | indicator: regulatory minimum Tier 1 leverage ratio (check current RBI capital directions); risk_threshold_1: up to 50 bps below the regulatory minimum; risk_threshold_2: more than 50 bps but not exceeding 100 bps below the regulatory minimum | `rbi_pca_banks2021` |
| `solvency_ratio_ins` | insurance | control_level: 150% of Required Solvency Margin (Insurance Act s.64VA; IRDAI 2024 regulations); note: A risk-based capital regime is being developed (IRDAI working groups, Nov 2026); re-check before use. | `irdai_solvency` |
