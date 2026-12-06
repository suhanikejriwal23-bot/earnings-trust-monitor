# Financial Methodology References

**Companion to:** `sector_financial_framework.md` and `sector_metric_registry.json` (Earnings Trust Monitor, v1.0.0, 6 Dec 2026).

## How to use this list

- Every reference ID below matches the `references[].id` field in the JSON registry.
- **Evidence level** separates peer-reviewed methods from regulatory sources, industry conventions, practitioner methods and rules proposed by this framework.
- **Link status:**
  - `verified` means the URL or DOI was seen during the research for this package.
  - `bibliographic` means it comes from standard bibliographic records and should be checked once before final submission.
  - Paywalled journal articles are cited by DOI. Many are available through institutional library access (e.g. IIM Ranchi library) or as authors' working papers.
- Regulatory items change. Re-check RBI and IRDAI sources before each release.

## 1. Corporate distress and bankruptcy prediction

- **[altman1968]** Altman, E.I. (1968). Financial Ratios, Discriminant Analysis and the Prediction of Corporate Bankruptcy. Journal of Finance, 23(4), 589-609.  
  Link: https://doi.org/10.1111/j.1540-6261.1968.tb00843.x · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* Original Z-Score (MDA) for public manufacturers. Supports `altman_z_1968` coefficients and zones (1.81 / 2.99).

- **[altman2002]** Altman, E.I. (2002). Revisiting Credit Scoring Models in a Basel II Environment. NYU Stern working paper (Z, Z', Z'' variants and Enron/WorldCom illustrations).  
  Link: https://archive.nyu.edu/bitstream/2451/26496/2/02-52.pdf · Evidence: *established academic* · Link status: `verified`  
  *Used for:* Restates Z, Z' and Z'' and their zones; source for the Z'' coefficients (6.56, 3.26, 6.72, 1.05) and boundaries (1.10 / 2.60).

- **[altman2005]** Altman, E.I. (2005). An emerging market credit scoring system for corporate bonds. Emerging Markets Review, 6(4), 311-323.  
  Link: https://doi.org/10.1016/j.ememar.2005.09.007 · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* Emerging-market scoring system: Z'' plus constant 3.25 and qualitative adjustments. Supports the optional EM score.

- **[altman2017]** Altman, E.I., Iwanicz-Drozdowska, M., Laitinen, E.K., Suvas, A. (2017). Financial Distress Prediction in an International Context: A Review and Empirical Analysis of Altman's Z-Score Model. Journal of International Financial Management & Accounting, 28(2), 131-171.  
  Link: https://doi.org/10.1111/jifm.12053 · Evidence: *established academic* · Link status: `verified`  
  *Used for:* International test of Z'' on a large multi-country sample of mostly private non-financial firms; supports using Z'' as a cross-country baseline and the caveat that re-estimation improves accuracy.

- **[ohlson1980]** Ohlson, J.A. (1980). Financial Ratios and the Probabilistic Prediction of Bankruptcy. Journal of Accounting Research, 18(1), 109-131.  
  Link: https://doi.org/10.2307/2490395 · Evidence: *established academic* · Link status: `verified`  
  *Used for:* Conditional logit (O-Score), Model 1 coefficients; sample excluded utilities, transportation and financial firms. Supports `ohlson_o_1980`.

- **[zmijewski1984]** Zmijewski, M.E. (1984). Methodological Issues Related to the Estimation of Financial Distress Prediction Models. Journal of Accounting Research, 22 (Supplement), 59-82.  
  Link: https://doi.org/10.2307/2490859 · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* Probit distress model and sample-selection bias analysis. Optional model; coefficients to be verified before enabling.

- **[shumway2001]** Shumway, T. (2001). Forecasting Bankruptcy More Accurately: A Simple Hazard Model. Journal of Business, 74(1), 101-124.  
  Link: https://doi.org/10.1086/209665 · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* Hazard-model critique of static single-period models; motivates treating static scores as indicators, not probabilities.

- **[chs2008]** Campbell, J.Y., Hilscher, J., Szilagyi, J. (2008). In Search of Distress Risk. Journal of Finance, 63(6), 2899-2939.  
  Link: https://doi.org/10.1111/j.1540-6261.2008.01416.x · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* Market-and-accounting distress model; reference for future extension (needs market data panels).

- **[merton1974]** Merton, R.C. (1974). On the Pricing of Corporate Debt: The Risk Structure of Interest Rates. Journal of Finance, 29(2), 449-470.  
  Link: https://doi.org/10.1111/j.1540-6261.1974.tb03058.x · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* Structural model underlying distance to default.

- **[bharath2008]** Bharath, S.T., Shumway, T. (2008). Forecasting Default with the Merton Distance to Default Model. Review of Financial Studies, 21(3), 1339-1369.  
  Link: https://doi.org/10.1093/rfs/hhn044 · Evidence: *established academic* · Link status: `verified`  
  *Used for:* Naive distance-to-default specification (sigma_D = 0.05 + 0.25 sigma_E; F = STD + 0.5 LTD). Supports `naive_dd`.

## 2. Earnings manipulation and earnings quality

- **[beneish1999]** Beneish, M.D. (1999). The Detection of Earnings Manipulation. Financial Analysts Journal, 55(5), 24-36.  
  Link: https://doi.org/10.2469/faj.v55.n5.2296 · Evidence: *established academic* · Link status: `verified`  
  *Used for:* 8-variable M-Score, coefficients and -1.78 classification. Supports `beneish_m_8` and DSRI-type red flags.

- **[beneish2013]** Beneish, M.D., Lee, C.M.C., Nichols, D.C. (2013). Earnings Manipulation and Expected Returns. Financial Analysts Journal, 69(2), 57-82.  
  Link: https://bpb-us-w2.wpmucdn.com/sites.udel.edu/dist/a/855/files/2020/07/Earnings-Manipulation-and-Expected-Returns.pdf · Evidence: *established academic* · Link status: `verified`  
  *Used for:* Shows M-Score predicts returns out of sample; source of the cash-flow form of TATA used today.

- **[beneish_slides2023]** Beneish, M.D. (2023). M-Score presentation (includes Satyam Computer Services case and the -1.78 flag).  
  Link: https://utm.utoronto.ca/pac/media/392/download · Evidence: *practitioner method* · Link status: `verified`  
  *Used for:* Author's presentation: -1.78 flag, GMI treatment for negative margins, Satyam (India) example.

- **[montier2008]** Montier, J. (2008). Mind Matters: Cooking the books, or, more sailing under the black flag. Societe Generale Global Strategy, 30 June 2008.  
  Link: https://oldschoolvalue-files.s3.amazonaws.com/pdf/Montier_C_Score.pdf · Evidence: *practitioner method* · Link status: `verified`  
  *Used for:* Original C-Score note (six signals). Practitioner, not peer-reviewed. Supports `montier_c`.

- **[sloan1996]** Sloan, R.G. (1996). Do Stock Prices Fully Reflect Information in Accruals and Cash Flows about Future Earnings? The Accounting Review, 71(3), 289-315.  
  Link: https://www.jstor.org/stable/248290 · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* Accrual anomaly: accrual component of earnings is less persistent. Supports accrual metrics and `rf_profit_cash_divergence`.

- **[hribar2002]** Hribar, P., Collins, D.W. (2002). Errors in Estimating Accruals: Implications for Empirical Research. Journal of Accounting Research, 40(1), 105-134.  
  Link: https://doi.org/10.1111/1475-679X.00041 · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* Shows balance-sheet accrual estimates contain errors; supports cash-flow-statement accruals as the primary measure.

- **[jones1991]** Jones, J.J. (1991). Earnings Management During Import Relief Investigations. Journal of Accounting Research, 29(2), 193-228.  
  Link: https://doi.org/10.2307/2491047 · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* Original Jones model for discretionary accruals.

- **[dechow1995]** Dechow, P.M., Sloan, R.G., Sweeney, A.P. (1995). Detecting Earnings Management. The Accounting Review, 70(2), 193-225.  
  Link: https://www.jstor.org/stable/248303 · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* Modified Jones model and comparison of earnings-management detection models. Supports `discretionary_accruals_mjones`.

- **[dechow_dichev2002]** Dechow, P.M., Dichev, I.D. (2002). The Quality of Accruals and Earnings: The Role of Accrual Estimation Errors. The Accounting Review, 77 (Supplement), 35-59.  
  Link: https://doi.org/10.2308/accr.2002.77.s-1.35 · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* Accrual quality measure; cited as concept, not computed (needs long series).

- **[richardson2005]** Richardson, S.A., Sloan, R.G., Soliman, M.T., Tuna, I. (2005). Accrual reliability, earnings persistence and stock prices. Journal of Accounting and Economics, 39(3), 437-485.  
  Link: https://doi.org/10.1016/j.jacceco.2005.04.005 · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* Accrual reliability; broader accrual definitions and persistence.

- **[dechow2011]** Dechow, P.M., Ge, W., Larson, C.R., Sloan, R.G. (2011). Predicting Material Accounting Misstatements. Contemporary Accounting Research, 28(1), 17-82.  
  Link: https://doi.org/10.1111/j.1911-3846.2010.01041.x · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* F-score (misstatement prediction) - a peer-reviewed alternative to Beneish for future extension; not to be confused with Piotroski's F-Score.

- **[cooper2008]** Cooper, M.J., Gulen, H., Schill, M.J. (2008). Asset Growth and the Cross-Section of Stock Returns. Journal of Finance, 63(4), 1609-1651.  
  Link: https://doi.org/10.1111/j.1540-6261.2008.01370.x · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* Asset growth predicts lower returns; academic support for Montier's asset-growth signal.

## 3. Fundamental strength scores

- **[piotroski2000]** Piotroski, J.D. (2000). Value Investing: The Use of Historical Financial Statement Information to Separate Winners from Losers. Journal of Accounting Research, 38 (Supplement), 1-41.  
  Link: https://doi.org/10.2307/2672906 · Evidence: *established academic* · Link status: `verified`  
  *Used for:* F-Score: nine binary signals, validated on high book-to-market firms. Supports `piotroski_f`.

- **[mohanram2005]** Mohanram, P.S. (2005). Separating Winners from Losers among Low Book-to-Market Stocks using Financial Statement Analysis. Review of Accounting Studies, 10, 133-170.  
  Link: https://doi.org/10.1007/s11142-005-1526-4 · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* G-Score for low book-to-market firms; cited as the appropriate analogue for growth stocks.

## 4. Banks and financial institutions

- **[boyd_graham1986]** Boyd, J.H., Graham, S.L. (1986). Risk, Regulation, and Bank Holding Company Expansion into Nonbanking. Federal Reserve Bank of Minneapolis Quarterly Review, 10(2), 2-17.  
  Link: https://www.minneapolisfed.org/research/quarterly-review · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* Early bank insolvency-risk measure (capital + ROA relative to ROA volatility).

- **[laeven_levine2009]** Laeven, L., Levine, R. (2009). Bank governance, regulation and risk taking. Journal of Financial Economics, 93(2), 259-275.  
  Link: https://doi.org/10.1016/j.jfineco.2008.09.003 · Evidence: *established academic* · Link status: `bibliographic`  
  *Used for:* Widely cited use of the bank Z-score in empirical banking research.

- **[lepetit2015]** Lepetit, L., Strobel, F. (2015). Bank insolvency risk and Z-score measures: A refinement. Finance Research Letters, 13, 214-224.  
  Link: https://doi.org/10.1016/j.frl.2015.01.001 · Evidence: *established academic* · Link status: `verified`  
  *Used for:* Refines probabilistic foundation of Z-score; recommends current capital ratio with moving ROA moments. Supports `bank_z_score` computation choices.

- **[ufirs1996]** Federal Financial Institutions Examination Council (1996). Uniform Financial Institutions Rating System (CAMELS). 61 Federal Register 67021 (19 Dec 1996).  
  Link: https://www.federalregister.gov/ · Evidence: *regulatory definition* · Link status: `bibliographic`  
  *Used for:* CAMELS structure. Used only as an organising structure; no composite rating.

## 5. Indian empirical evidence

- **[bandyopadhyay2006]** Bandyopadhyay, A. (2006). Predicting probability of default of Indian corporate bonds: logistic and Z-score model approaches. Journal of Risk Finance, 7(3), 255-272.  
  Link: https://doi.org/10.1108/15265940610664942 · Evidence: *established academic* · Link status: `verified`  
  *Used for:* Indian corporate-bond default models (new Z-score and logit for India). Shows Indian re-estimation is feasible; any such model is a separate model.

- **[sankar2024]** Bijay Sankar, B.P., Bhanawat, H. (2024). Fraud detection in financial statement: a study using Beneish algorithm (BSE 100 companies). International Journal of Managerial and Financial Accounting, 16(4), 380-394.  
  Link: https://ideas.repec.org/a/ids/injmfa/v16y2024i4p380-394.html · Evidence: *established academic* · Link status: `verified`  
  *Used for:* Application of the 8-variable Beneish model to BSE 100 firms; Indian empirical context for `beneish_m_8`.

## 6. Indian regulation (RBI, IRDAI, SEBI/NSE)

- **[rbi_pca_banks2021]** Reserve Bank of India (2021). Prompt Corrective Action (PCA) Framework for Scheduled Commercial Banks, RBI/2021-22/118, 2 Nov 2021 (effective 1 Jan 2022).  
  Link: https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=12186 · Evidence: *regulatory definition* · Link status: `verified`  
  *Used for:* PCA thresholds for SCBs: CRAR/CET1 (bps below indicator), Net NPA 6/9/12%, Tier 1 leverage. Stored as regulatory thresholds.

- **[rbi_pca_nbfc2021]** Reserve Bank of India (2021). Prompt Corrective Action (PCA) Framework for NBFCs, RBI/2021-22/139, 14 Dec 2021 (effective 1 Oct 2022).  
  Link: https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12208 · Evidence: *regulatory definition* · Link status: `verified`  
  *Used for:* PCA thresholds for NBFCs: CRAR <15/12/9%, Tier 1 <10/8/6%, NNPA >6/9/12%.

- **[rbi_pca_govnbfc2023]** Reserve Bank of India (2023). PCA Framework for NBFCs - Extension to Government NBFCs (except Base Layer) from 1 Oct 2024, RBI/2023-24/67.  
  Link: https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12543 · Evidence: *regulatory definition* · Link status: `verified`  
  *Used for:* Extends NBFC PCA to government NBFCs (except Base Layer) from 1 Oct 2024.

- **[rbi_ecl2026]** Reserve Bank of India (2026). RBI (Commercial Banks - Asset Classification, Provisioning and Income Recognition) Directions, 2026, RBI/DOR/2026-27/398, 27 Apr 2026 (ECL framework effective 1 Apr 2027).  
  Link: https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13400 · Evidence: *regulatory definition* · Link status: `verified`  
  *Used for:* Final ECL Directions for commercial banks (27 Apr 2026), effective 1 Apr 2027: ECL staging, EIR, NPA norms retained. Structural break for bank provisioning series.

- **[rbi_indas_deferral2019]** Reserve Bank of India (2019). Deferral of Implementation of Indian Accounting Standards (Ind AS) for scheduled commercial banks till further notice, RBI/2018-2019/146, 22 Mar 2019.  
  Link: https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=11506 · Evidence: *regulatory definition* · Link status: `verified`  
  *Used for:* Ind AS for banks deferred till further notice; banks remain on RBI formats.

- **[rbi_nbfc_iracp2025]** Reserve Bank of India (2025). RBI (Non-Banking Financial Companies - Income Recognition, Asset Classification and Provisioning) Directions, 2025 (as updated).  
  Link: https://rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=12948 · Evidence: *regulatory definition* · Link status: `verified`  
  *Used for:* Consolidated NBFC income recognition, asset classification and provisioning Directions.

- **[rbi_sbr2025]** Reserve Bank of India (2025). RBI (NBFCs - Registration, Exemptions and Framework for Scale Based Regulation) Directions, 2025 (as updated).  
  Link: https://www.rbi.org.in/SCRIPTs/BS_ViewMasDirections.aspx?id=12965 · Evidence: *regulatory definition* · Link status: `verified`  
  *Used for:* Consolidated Scale-Based Regulation Directions (NBFC layers).

- **[irdai_solvency]** Insurance Act, 1938, s.64VA and IRDAI (Actuarial, Finance and Investment Functions of Insurers) Regulations, 2024 - solvency control level of 150% of Required Solvency Margin.  
  Link: https://irdai.gov.in/ · Evidence: *regulatory definition* · Link status: `bibliographic`  
  *Used for:* 150% solvency control level (Insurance Act s.64VA; IRDAI 2024 regulations). Confirm against the IRDAI regulation text before release.

- **[irdai_indas2026]** IRDAI Board decision (30 Mar 2026): Ind AS-based reporting for insurers from 1 Apr 2026 with 12-month relief and parallel reporting for up to two years (as reported by Angel One, 2 Apr 2026; confirm against IRDAI circular).  
  Link: https://www.angelone.in/news/market-updates/irdai-allows-12-month-relief-for-ind-as-implementation-with-parallel-reporting-for-2-years · Evidence: *regulatory definition* · Link status: `verified`  
  *Used for:* Ind AS for insurers from 1 Apr 2026 with 12-month relief and parallel reporting. Secondary news source; confirm against the IRDAI circular.

- **[irdai_rbc2026]** IRDAI order IRDAI/RBC/ORD/MISC/150/11/2026 (10 Nov 2026) constituting life and non-life working groups for a Risk-Based Capital framework aligned with Ind AS (as reported by TaxGuru).  
  Link: https://taxguru.in/?p=1100759 · Evidence: *regulatory definition* · Link status: `verified`  
  *Used for:* IRDAI working groups for a risk-based capital regime (Nov 2026). Secondary source (TaxGuru reproduction of the order).

- **[nse_industry_class]** NSE Indices Ltd. Industry Classification (4 levels: 12 macro-economic sectors, 22 sectors, 59 industries, 197 basic industries).  
  Link: https://www.nseindia.com/static/products-services/industry-classification · Evidence: *regulatory definition* · Link status: `verified`  
  *Used for:* Four-level NSE/BSE industry classification used for sector resolution.

- **[nse_scraping_2020]** NSE circular NSE/WEB/45032 (16 Jul 2020): scripts/scraping of the NSE website not permitted; use the page-level CSV download options.  
  Link: https://archives.nseindia.com/content/circulars/WEB45032.pdf · Evidence: *regulatory definition* · Link status: `verified`  
  *Used for:* NSE states that scripted downloading/scraping of its website is not permitted. Basis for the manual-download-only policy for NSE data.

- **[nse_terms]** NSE Website Terms of Use and Disclaimer.  
  Link: https://www.nseindia.com/static/nse-terms-of-use · Evidence: *regulatory definition* · Link status: `verified`  
  *Used for:* NSE website terms of use and disclaimer.

## 7. Accounting standards and interpretive guidance

- **[ind_as]** Companies (Indian Accounting Standards) Rules, 2015, as amended (Ind AS 2, 16, 20, 23, 36, 37, 38, 106, 109, 114, 115 incl. Appendix D, 116, 117). Ministry of Corporate Affairs / ICAI.  
  Link: https://www.mca.gov.in/ · Evidence: *regulatory definition* · Link status: `bibliographic`  
  *Used for:* Companies (Ind AS) Rules - Ind AS 2, 16, 20, 23, 36, 37, 38, 106, 109, 114, 115 (incl. Appendix D), 116, 117 referenced throughout sector chapters.

- **[kpmg_sca2026]** KPMG India (2026). Accounting considerations in service concession arrangements under Appendix D to Ind AS 115. Accounting and Auditing Update, Nov 2026.  
  Link: https://assets.kpmg.com/content/dam/kpmgsites/in/pdf/2026/11/chapter-1-accounting-considerations-in-service-concession-arrangements.pdf.coredownload.pdf · Evidence: *industry convention* · Link status: `verified`  
  *Used for:* Interpretive guidance on Appendix D to Ind AS 115 (financial vs intangible asset model) for infrastructure concessions.

## 8. Data tooling

- **[yfinance_docs]** yfinance (open-source, unofficial Yahoo Finance wrapper). README notes Yahoo data is intended for personal use; refer to Yahoo terms. API reference: Ticker.income_stmt, balance_sheet, cashflow, quarterly_*, info, history, get_shares_full.  
  Link: https://ranaroussi.github.io/yfinance/reference/api/yfinance.Ticker.html · Evidence: *industry convention* · Link status: `verified`  
  *Used for:* yfinance API reference; README states the Yahoo API is intended for personal use and directs users to Yahoo's terms.

## 9. Free data sources and access conditions

| ID | Source | URL | Access | Coverage / terms |
|---|---|---|---|---|
| `yfinance` | yfinance (Yahoo Finance via unofficial API) | https://ranaroussi.github.io/yfinance/ | api_unofficial | Standardised IS/BS/CF (typically ~4 annual and a few quarterly periods), prices, shares, basic profile. Personal/research use; field coverage for NSE tickers varies. |
| `nse_filings` | NSE corporate filings (financial results incl. XBRL, shareholding pattern, announcements, investor presentations) | https://www.nseindia.com/companies-listing/corporate-filings-financial-results | manual_download | Authoritative quarterly results, half-yearly balance sheet and cash flow, promoter pledge data. NSE circular of July 2020 says scripted scraping is not permitted; use manual CSV/XBRL downloads. |
| `bse_filings` | BSE corporate filings | https://www.bseindia.com/ | manual_download | Mirror of listed-company filings; check BSE terms before any automation. |
| `annual_reports` | Company annual reports and investor presentations (company websites / exchange filings) | (company website) | manual_download | Notes to accounts: related parties, contingent liabilities, capitalised borrowing costs, segment data, operating KPIs, auditor's report. |
| `rbi_data` | RBI Database on Indian Economy (DBIE) and RBI publications (Statistical Tables Relating to Banks, Financial Stability Report) | https://data.rbi.org.in/ | publication | Bank-level and system-level banking data; NBFC aggregates. |
| `bank_pillar3` | Bank Basel III Pillar 3 disclosures (bank websites, quarterly) | (bank website) | manual_download | CRAR, CET1, Tier 1, leverage ratio, LCR, NSFR, RWA, asset quality breakdowns. |
| `irdai_public_disclosures` | IRDAI public disclosures by insurers (L-forms for life, NL-forms for general) and IRDAI Handbook/Annual Report | https://irdai.gov.in/ | manual_download | Premium, claims, commission, expenses, solvency, persistency (life), segmental data. |
| `cea` | Central Electricity Authority (installed capacity, generation, PLF reports) | https://cea.nic.in/ | publication | Plant-level and sector power data. |
| `powermin` | Ministry of Power (late-payment-surcharge / dues data, sector updates) | https://powermin.gov.in/ | publication | Discom dues and policy. |
| `trai` | TRAI Telecom Subscription Data and Performance Indicator Reports | https://www.trai.gov.in/ | publication | Subscribers by operator, ARPU (industry), usage. |
| `ppac` | Petroleum Planning & Analysis Cell (crude/product prices, consumption, under-recoveries) | https://ppac.gov.in/ | publication | Oil & gas sector data. |
| `dgh` | Directorate General of Hydrocarbons (domestic oil and gas production) | https://dghindia.gov.in/ | publication | Upstream production data. |
| `eaindustry` | Office of the Economic Adviser, DPIIT (Index of Eight Core Industries, WPI) | https://eaindustry.nic.in/ | publication | Cement, steel, electricity, refinery products, crude, natural gas, coal output indices; WPI deflators. |
| `steel_min` | Ministry of Steel (production/consumption statistics) | https://steel.gov.in/ | publication | Industry-level steel data. |
| `ibm` | Indian Bureau of Mines (monthly mineral statistics) | https://ibm.gov.in/ | publication | Mineral production data. |
| `vahan` | VAHAN dashboard, MoRTH (vehicle registrations by maker) | https://vahan.parivahan.gov.in/vahan4dashboard/ | portal_view | Retail registrations by manufacturer; compare with company wholesale dispatches. |
| `siam` | SIAM monthly press releases (industry wholesale volumes) | https://www.siam.in/ | publication | Free summary releases; detailed data may be paid - use only free releases. |
| `usfda` | US FDA public databases (warning letters, import alerts, inspection classification, ANDA approvals) | https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/compliance-actions-and-activities/warning-letters | portal_view | Regulatory compliance status of pharma plants supplying the US. |
| `fda_import_alerts` | US FDA Import Alerts | https://www.accessdata.fda.gov/cms_ia/default.html | portal_view | Plant-level import alerts. |
| `fda_dashboard` | FDA Data Dashboard (inspection classifications) | https://datadashboard.fda.gov/ | portal_view | OAI/VAI/NAI inspection outcomes. |
| `rera` | State RERA portals (e.g. MahaRERA) - project registration, quarterly progress, complaints | https://maharera.maharashtra.gov.in/ | portal_view | Project-level sales and completion disclosures (state-specific). |
| `rating_rationales` | Credit rating rationales (CRISIL, ICRA, CARE, India Ratings) - free on agency websites | https://www.icra.in/ | portal_view | Rating actions, liquidity assessments, group support; a free external red-flag signal. |
| `sebi` | SEBI (LODR regulations, orders, circulars) | https://www.sebi.gov.in/ | publication | Disclosure rules; enforcement orders as forensic signals. |

## 10. Deliberately excluded

- **Paid databases** such as CMIE Prowess, Capitaline, ACE Equity, Bloomberg, Refinitiv, S&P Capital IQ and pharma secondary-sales audits are excluded under the zero-cost constraint. Several Indian academic studies use Prowess, so results obtained here with yfinance and manual data may differ in coverage.
- **The Beneish "-2.22" cut-off** is often quoted for a 5-variable variant. It is not used because it could not be traced to a peer-reviewed source during this research.
- **Composite "trust scores" with chosen weights** are not used, because there is no academic basis for the weights. If the application needs a summary, show counts of flags by evidence level instead of a weighted index.
- **Automated scraping of NSE web pages** is not used, because NSE states that scripted downloads are not permitted (`nse_scraping_2020`). Use the manual CSV/XBRL downloads that the site provides.

## 11. Reference-to-registry cross-walk (generated)

| Reference | Registry elements citing it |
|---|---|
| `altman1968` | `flag:rf_altman_distress_zone`, `model:altman_z_1968` |
| `altman2005` | `model:altman_z_double_prime` |
| `altman2017` | `model:altman_z_1968`, `model:altman_z_double_prime` |
| `altman2002` | `flag:rf_altman_distress_zone`, `model:altman_z_1968`, `model:altman_z_double_prime` |
| `beneish1999` | `flag:rf_beneish_flag`, `flag:rf_depreciation_rate_drop`, `flag:rf_receivables_outpace_revenue`, `flag:rf_soft_assets_rising`, `metric:depreciation_to_gross_ppe`, `metric:receivables_vs_revenue_growth`, `model:beneish_m_8` |
| `beneish2013` | `model:beneish_m_8` |
| `beneish_slides2023` | `flag:rf_it_cash_yield`, `model:beneish_m_8` |
| `ohlson1980` | `model:ohlson_o_1980` |
| `piotroski2000` | `metric:book_to_market`, `model:piotroski_f` |
| `mohanram2005` | `model:piotroski_f` |
| `montier2008` | `flag:rf_depreciation_rate_drop`, `flag:rf_inventory_build`, `flag:rf_montier_multiple`, `flag:rf_soft_assets_rising`, `metric:depreciation_to_gross_ppe`, `metric:inventory_vs_cogs_growth`, `model:montier_c` |
| `zmijewski1984` | `model:zmijewski_1984` |
| `shumway2001` | cited in framework text |
| `chs2008` | cited in framework text |
| `merton1974` | `model:naive_dd` |
| `bharath2008` | `metric:equity_volatility_1y`, `model:naive_dd` |
| `bandyopadhyay2006` | cited in framework text |
| `sloan1996` | `flag:rf_profit_cash_divergence`, `metric:accruals_bs_sloan`, `metric:accruals_cf_based`, `model:montier_c` |
| `hribar2002` | `metric:accruals_bs_sloan`, `metric:accruals_cf_based` |
| `jones1991` | `metric:discretionary_accruals_mjones` |
| `dechow1995` | `metric:discretionary_accruals_mjones` |
| `dechow_dichev2002` | cited in framework text |
| `richardson2005` | `flag:rf_profit_cash_divergence` |
| `dechow2011` | cited in framework text |
| `cooper2008` | `model:montier_c` |
| `sankar2024` | `model:beneish_m_8` |
| `boyd_graham1986` | `model:bank_z_score` |
| `laeven_levine2009` | `model:bank_z_score` |
| `lepetit2015` | `model:bank_z_score` |
| `ufirs1996` | `model:camels_dashboard` |
| `rbi_pca_banks2021` | `flag:rf_pca_breach`, `metric:basel_leverage_ratio`, `metric:cet1_ratio`, `metric:crar`, `metric:nnpa_ratio`, `model:rbi_pca_bank_check` |
| `rbi_pca_nbfc2021` | `flag:rf_pca_breach`, `metric:crar`, `metric:nnpa_ratio`, `metric:tier1_ratio`, `model:rbi_pca_nbfc_check` |
| `rbi_pca_govnbfc2023` | `model:rbi_pca_nbfc_check` |
| `rbi_ecl2026` | `metric:gnpa_ratio`, `metric:stage2_ratio` |
| `rbi_indas_deferral2019` | cited in framework text |
| `rbi_nbfc_iracp2025` | `metric:gnpa_ratio` |
| `rbi_sbr2025` | `model:rbi_pca_nbfc_check` |
| `irdai_solvency` | `flag:rf_ins_solvency`, `metric:solvency_ratio_ins`, `model:irdai_solvency_check` |
| `irdai_indas2026` | cited in framework text |
| `irdai_rbc2026` | `metric:solvency_ratio_ins`, `model:irdai_solvency_check` |
| `ind_as` | `flag:rf_capitalised_interest`, `flag:rf_ems_gross_vs_net`, `flag:rf_ems_incentive_dependence`, `flag:rf_infra_claims`, `flag:rf_nbfc_derecognition`, `flag:rf_power_regulatory_assets`, `flag:rf_rnd_capitalisation_shift`, `metric:capitalised_borrowing_cost_ratio`, `metric:contract_assets_to_revenue`, `metric:derecognition_gain_share`, `metric:govt_incentive_to_ebitda`, `metric:gs3_ratio`, `metric:regulatory_deferral_to_networth`, `metric:rnd_capitalisation_ratio`, `metric:stage2_ratio` |
| `kpmg_sca2026` | cited in framework text |
| `nse_industry_class` | cited in framework text |
| `nse_scraping_2020` | cited in framework text |
| `nse_terms` | cited in framework text |
| `yfinance_docs` | cited in framework text |
