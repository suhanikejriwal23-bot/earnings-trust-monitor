"""
config.py - every editable setting in one place.

Edit here, not inside the modules:
  - which company is focal, who the peers are
  - ETS pillar weights, metric weights and scoring bands (Design Spec, Section 3)
  - alert thresholds (Design Spec, Section 4)
  - cache time-to-live and folders
  - NSE field-name overrides (fill these after you read probe_out/raw/*.json)

Cut-offs marked COURSE come from the session decks. Cut-offs marked OURS are design
choices that the report must disclose.
"""

import os
import sys
import tempfile
from pathlib import Path

# Which version of the code is in memory (app.py compares it with the files on disk and reloads after an update)
sys._etm_sig = tuple(sorted((f.name, f.stat().st_mtime_ns) for f in Path(__file__).resolve().parent.glob("*.py")))

# ---------------------------------------------------------------------------
# Universe
# ---------------------------------------------------------------------------
FOCAL = "KAYNES.NS"
PEERS = ["DIXON.NS", "SYRMA.NS", "AMBER.NS", "AVALON.NS"]
BACKTEST_TICKER = "COFFEEDAY.NS"      # price history only; statements come from backtest_history.csv
INDUSTRY_LABEL = "Electronics Manufacturing Services (EMS)"
CASE_STUDY_NAMES = {"KAYNES.NS": "Kaynes Technology", "DIXON.NS": "Dixon Technologies", "SYRMA.NS": "Syrma SGS Technology",
                    "AMBER.NS": "Amber Enterprises", "AVALON.NS": "Avalon Technologies"}

# Any NSE company, on demand (Stage 6, universe.py). Master list = Upstox's public instruments file, published for
# programmatic download. NSE's own EQUITY_L.csv is NOT used: NSE's Terms of Use prohibit automated collection.
MASTER_URL = "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz"
MASTER_TTL_HOURS = 24
MASTER_SERIES = ("EQ", "BE", "BZ")    # main-board series (BE/BZ = trade-to-trade); SME series SM/ST left out
MASTER_MIN_ROWS = 1000                # fewer rows = broken file -> keep the last good list
PEER_COUNT = 4                        # automatic peers
PEER_MAX = 6                          # manual peers allowed
COST_OF_DEBT_MAX = 0.50               # above this, finance costs are not explained by year-end debt (near debt-free firm,
                                      # e.g. Maruti FY26 252%): shown as n.m., not used as a hurdle (OURS)
DATA_CHECK_GAP = 0.20                 # flag if Yahoo's own P/B and the P/B from its statements differ by more (OURS)
FETCH_WORKERS = 3                     # companies fetched in parallel (kept low for Yahoo's rate limit)

# ---------------------------------------------------------------------------
# Data-source permissions (see DEPLOYMENT.md). Local coursework use: everything on. On a cloud server: restricted sources OFF.
#   NSE    Terms of Use prohibit automated collection -> always off in public mode, no override
#   Yahoo  yfinance: "intended for personal use"      -> off in public mode until the owner sets ETM_YAHOO = "1"
# Public mode switches itself on when the app runs on Streamlit Community Cloud (/mount/src). ETM_PUBLIC = "1" forces it on
# anywhere (for testing); it cannot be forced off on the cloud. Values come from the environment or from Streamlit secrets.
# ---------------------------------------------------------------------------
def _setting(name: str) -> str:
    v = os.environ.get(name)
    if v is None:
        try:
            import streamlit as st
            v = st.secrets.get(name)
        except Exception:  # noqa: BLE001  no Streamlit or no secrets file
            v = None
    return str(v if v is not None else "").strip().lower()


_ON, _OFF = ("1", "true", "yes"), ("0", "false", "no")
ON_CLOUD = Path(__file__).resolve().as_posix().startswith("/mount/src")
PUBLIC_MODE = ON_CLOUD or _setting("ETM_PUBLIC") in _ON
ALLOW_NSE = not PUBLIC_MODE
ALLOW_YAHOO = _setting("ETM_YAHOO") in _ON if PUBLIC_MODE else _setting("ETM_YAHOO") not in _OFF
DATA_RULES = [
    "NSE: its Terms of Use prohibit systematic or automated data collection, so it is always off on a server.",
    "Yahoo Finance (yfinance): for personal use, so it is off on a server until the owner has permission. The app runs without it.",
]

# Permitted sources that work without Yahoo (providers.py)
FILINGS_DIR = Path(__file__).resolve().parent / "company_filings"     # <SYMBOL>.csv: figures from annual reports, each with document and page
UPLOAD_MAX_MB = 2
SEC_USER_AGENT = f"EarningsTrustMonitor/1.0 ({os.environ.get('ETM_SEC_CONTACT') or 'academic research app'})"
SEC_TTL_HOURS, SEC_YEARS = 24, 5
ECB_URL = "https://data-api.ecb.europa.eu/service/data/EXR/D.USD+INR.EUR.SP00.A?startPeriod=2018-01-01&format=csvdata"
# Automatic annual reports (auto_filings.py)
AUTO_ON = _setting("ETM_AUTO") not in _OFF  # ETM_AUTO = "0" switches it off
AUTO_MIN_FY = 2025                          # oldest acceptable latest year
AUTO_LATEST_FY = 2026                       # last full financial year (FY26 ended March 2026)
AUTO_BUDGET_S, AUTO_CRAWL_S, AUTO_MAX_DOCS, AUTO_MAX_MB = 170, 35, 5, 60
AUTO_SITES_FILE = Path(__file__).resolve().parent / "references" / "company_sites.json"
AUTO_KEEP_H, AUTO_RETRY_H = 24 * 120, 24    # verified figures are kept; a failure is tried again after a day
AUTO_SITES: dict = {}                       # optional: {"SYMBOL": ["domain"]}; not needed, the site is found automatically
PDF_MAX_MB, PDF_MAX_PAGES = 60, 800         # a visitor's annual report
PRICE_FILE_MAX_MB = 12                     # a visitor's price file (one row per company)
AI_SESSION_LIMIT, AI_DAILY_LIMIT = 15, 120  # AI requests per visitor session, and for the whole app per day (protects the free quota)
# Sector of companies whose accounts are stored (registry ids; assigned by us from what the company does)
FILING_SECTORS = {
    "RELIANCE.NS": "oil_gas", "ONGC.NS": "oil_gas", "TCS.NS": "it_services", "WIPRO.NS": "it_services", "INFY.NS": "it_services", "MARUTI.NS": "automobile",
    "TATASTEEL.NS": "metals_mining", "JSWSTEEL.NS": "metals_mining", "HINDALCO.NS": "metals_mining", "CIPLA.NS": "pharma", "SUNPHARMA.NS": "pharma",
    "DRREDDY.NS": "pharma", "ITC.NS": "fmcg", "DABUR.NS": "fmcg", "BRITANNIA.NS": "fmcg", "BHARTIARTL.NS": "telecom", "IDEA.NS": "telecom",
    "POWERGRID.NS": "power_utilities", "DLF.NS": "real_estate", "ULTRACEMCO.NS": "cement", "HDFCBANK.NS": "banking", "ICICIBANK.NS": "banking",
    "SBIN.NS": "banking", "AXISBANK.NS": "banking", "BAJFINANCE.NS": "nbfc", "HDFCLIFE.NS": "insurance",
    "KAYNES.NS": "electronics_mfg", "DIXON.NS": "electronics_mfg", "SYRMA.NS": "electronics_mfg", "AMBER.NS": "electronics_mfg", "AVALON.NS": "electronics_mfg",
}
SEC_FILERS = {                             # NSE companies that file a US Form 20-F with XBRL; sector labels are ours
    "INFY.NS": {"cik": 1067491, "name": "Infosys Limited", "sector": "Technology", "industry": "Information Technology Services"},
    "WIPRO.NS": {"cik": 1123799, "name": "Wipro Limited", "sector": "Technology", "industry": "Information Technology Services"},
    "DRREDDY.NS": {"cik": 1135951, "name": "Dr. Reddy's Laboratories Limited", "sector": "Healthcare",
                   "industry": "Drug Manufacturers - Specialty & Generic"},
    "HDFCBANK.NS": {"cik": 1144967, "name": "HDFC Bank Limited", "sector": "Financial Services", "industry": "Banks - Regional"},
}

# Sector methodology (Stage 7, sector_engine.py)
SECTOR_REGISTRY = Path(__file__).resolve().parent / "references" / "financial_methodology" / "sector_metric_registry.json"
EXCEPTIONAL_SHARE = 0.05              # unusual items above 5% of PBT count as exceptional (OURS)
SECTOR_OVERRIDES = {                  # ticker -> (registry sector, reason); checked before Yahoo
    "KAYNES.NS": ("electronics_mfg", "EMS case study"), "DIXON.NS": ("electronics_mfg", "EMS case study"),
    "SYRMA.NS": ("electronics_mfg", "EMS case study"), "AMBER.NS": ("electronics_mfg", "EMS case study"),
    "AVALON.NS": ("electronics_mfg", "EMS case study"),
    "RELIANCE.NS": ("oil_gas", "conglomerate: refining, telecom and retail; read as oil and gas, segment data needed"),
}
YAHOO_SECTOR_MAP = {                  # Yahoo industry -> registry sector (INTEGRATION_GUIDE section 4, extended)
    "Banks - Regional": "banking", "Banks - Diversified": "banking", "Credit Services": "nbfc", "Mortgage Finance": "nbfc",
    "Financial Conglomerates": "nbfc", "Insurance - Life": "insurance", "Insurance - Property & Casualty": "insurance",
    "Insurance - Diversified": "insurance", "Insurance - Reinsurance": "insurance", "Insurance - Specialty": "insurance",
    "Information Technology Services": "it_services", "Software - Application": "it_services", "Software - Infrastructure": "it_services",
    "Drug Manufacturers - Specialty & Generic": "pharma", "Drug Manufacturers - General": "pharma", "Biotechnology": "pharma",
    "Auto Manufacturers": "automobile", "Auto Parts": "automobile", "Recreational Vehicles": "automobile",
    "Steel": "metals_mining", "Aluminum": "metals_mining", "Copper": "metals_mining", "Other Industrial Metals & Mining": "metals_mining",
    "Other Precious Metals & Mining": "metals_mining", "Thermal Coal": "metals_mining", "Coking Coal": "metals_mining",
    "Building Materials": "cement", "Oil & Gas Refining & Marketing": "oil_gas", "Oil & Gas E&P": "oil_gas",
    "Oil & Gas Integrated": "oil_gas", "Oil & Gas Midstream": "oil_gas", "Utilities - Regulated Gas": "oil_gas",
    "Utilities - Regulated Electric": "power_utilities", "Utilities - Independent Power Producers": "power_utilities",
    "Utilities - Renewable": "power_utilities", "Engineering & Construction": "infrastructure",
    "Infrastructure Operations": "infrastructure", "Airports & Air Services": "infrastructure",
    "Real Estate - Development": "real_estate", "Real Estate - Diversified": "real_estate", "Telecom Services": "telecom",
    "Household & Personal Products": "fmcg", "Packaged Foods": "fmcg", "Tobacco": "fmcg", "Confectioners": "fmcg",
    "Beverages - Non-Alcoholic": "fmcg", "Beverages - Brewers": "fmcg", "Beverages - Wineries & Distilleries": "fmcg",
    "Electronic Components": "electronics_mfg", "Consumer Electronics": "electronics_mfg",
    "Specialty Retail": "retail_discretionary", "Department Stores": "retail_discretionary", "Apparel Retail": "retail_discretionary",
    "Internet Retail": "retail_discretionary", "Discount Stores": "retail_discretionary", "Grocery Stores": "retail_discretionary",
    "Luxury Goods": "retail_discretionary", "Furnishings, Fixtures & Appliances": "retail_discretionary",
    "Restaurants": "retail_discretionary", "Apparel Manufacturing": "retail_discretionary", "Footwear & Accessories": "retail_discretionary",
}

# Fallback for industries outside the registry's 16 sectors
# Yahoo industries treated as manufacturing (Altman's listed-manufacturing model, S7-8, applies)
MANUFACTURING_INDUSTRIES = {
    "Auto Manufacturers", "Auto Parts", "Farm & Heavy Construction Machinery", "Electronic Components",
    "Consumer Electronics", "Communication Equipment", "Computer Hardware", "Semiconductors",
    "Semiconductor Equipment & Materials", "Scientific & Technical Instruments", "Solar",
    "Drug Manufacturers - General", "Drug Manufacturers - Specialty & Generic", "Medical Devices",
    "Medical Instruments & Supplies", "Household & Personal Products", "Packaged Foods", "Confectioners",
    "Beverages - Non-Alcoholic", "Beverages - Brewers", "Beverages - Wineries & Distilleries", "Tobacco",
    "Steel", "Aluminum", "Copper", "Chemicals", "Specialty Chemicals", "Agricultural Inputs",
    "Building Materials", "Building Products & Equipment", "Paper & Paper Products", "Packaging & Containers",
    "Textile Manufacturing", "Apparel Manufacturing", "Footwear & Accessories",
    "Furnishings, Fixtures & Appliances", "Electrical Equipment & Parts", "Specialty Industrial Machinery",
    "Metal Fabrication", "Tools & Accessories", "Aerospace & Defense", "Recreational Vehicles",
}
# Metrics that mean the same thing in every sector, including banks and insurers
SECTOR_NEUTRAL_METRICS = {"eps", "eps_cagr", "pe", "pe_fy", "peg", "pb", "div_yield", "benford",
                          "pledge_pct", "pledge_change", "promoter_change", "gov_events"}

# ---------------------------------------------------------------------------
# Paths and caching
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent
# Where the app writes. The project folder; if a server makes it read-only, the system temp folder.
DATA_DIR = ROOT if os.access(ROOT, os.W_OK) else Path(tempfile.gettempdir()) / "earnings_trust_monitor"
CACHE_DIR = DATA_DIR / "cache"        # last successful pull of every source (auto-written)
EXPORT_DIR = DATA_DIR / "exports"
AUTO_DIR = CACHE_DIR / "auto_filings"     # what this server has retrieved
AUTO_SEED = Path(__file__).resolve().parent / "company_auto"   # retrieved earlier by the same program and shipped with the app
BACKTEST_CSV = ROOT / "backtest_history.csv"
BACKTEST_EVENT_DATE = "2019-07-30"    # CCD: founder missing 29-30 Jul 2019, stock fell ~20% on 30 Jul (NSE); end point for lead time
BACKTEST_LISTED = "2015-11-02"        # Coffee Day listed on the exchanges; earlier years had no public investors
BACKTEST_PASS_DROP = 15               # V2 pass rule (Design Spec 3): ETS down >= 15 pts FY16 -> FY18 (OURS)
CACHE_TTL_HOURS = 6                   # st.cache_data ttl and disk freshness window
PRICE_TTL_MIN = 15                    # live quote refresh (5-min bars from yfinance), separate from statements.
                                      # 5 tickers x 4 per hour = 20 light calls/hour: well inside Yahoo's free use.
PRICE_QUOTE_INTERVAL = "5m"           # bar size for the live quote; period 5d so a weekend still has a last bar
PRICE_HISTORY_PERIOD = "10y"
NSE_PAUSE_SECONDS = 0.6               # be polite to NSE between calls
FETCH_RETRIES = 2                     # retries before falling back to the stale cache
RATE_LIMIT_BACKOFF = [5, 15]          # seconds to wait after a Yahoo rate-limit error (YFRateLimitError)

# NSE moved to www.nseindia.in (www.nseindia.com redirects there on Indian networks, 6 Dec 2026).
# Each call tries the hosts in order; cookies are primed on the same host. See docs/REAL_DATA_FINDINGS.md.
NSE_HOSTS = ["https://www.nseindia.in", "https://www.nseindia.com"]
NSE_PATHS = {
    "nse_shareholding":  "/api/corporate-share-holdings-master?index=equities&symbol={s}",
    "nse_pledge":        "/api/corporate-pledgedata?index=equities&symbol={s}",
    "nse_announcements": "/api/corporate-announcements?index=equities&symbol={s}",
}
NSE_PLEDGE_SITE_CHECK = "/api/corporate-pledge-holding"     # NUMBER_OF_COMPANY "0" = dataset empty site-wide
# Price fallback, used ONLY if the yfinance price history fails (dates dd-mm-yyyy)
NSE_PRICE_PATH = '/api/historicalOR/cm/equity?symbol={s}&series=["EQ"]&from={f}&to={t}'
SHP_XBRL_QUARTERS = 6                 # latest shareholding-pattern XBRL filings read for pledge (q-o-q change and
                                      # the Nov-2025 point-in-time check need about 5 quarters back)
PLEDGE_DATA_NEEDED = ("DATA NEEDED: promoter pledge %, latest quarter. Source: NSE/BSE shareholding pattern "
                      "(Table II, 'Shares pledged or otherwise encumbered') or SEBI SAST Reg 31 disclosures")

# ---------------------------------------------------------------------------
# Units
# ---------------------------------------------------------------------------
RUPEES_PER_CRORE = 1e7                # yfinance reports .NS statements in rupees

# ---------------------------------------------------------------------------
# Ohlson size term: GNP price index substitute (beyond course adaptation)
# ---------------------------------------------------------------------------
WORLD_BANK_DEFLATOR_URL = ("https://api.worldbank.org/v2/country/IND/indicator/"
                           "NY.GDP.DEFL.ZS?format=json&per_page=60")

# ---------------------------------------------------------------------------
# Method switches (each one is reported in the export's Settings sheet)
# ---------------------------------------------------------------------------
# S7-8 formula slide: CF accrual = [NI - (CFO + CFI)] / avg NOA.
# The deck's own worked example adds the investment OUTFLOW as a positive number
# (10,000 - (8,500 + 500)). yfinance reports outflows as negative.
#   "reported"     -> use CFI with its reported sign (standard Sloan/Richardson reading)
#   "deck_example" -> use the outflow as a positive magnitude (reproduces the deck's 3.3%)
CF_ACCRUAL_CFI_SIGN = "reported"

# S7-8 Montier test 4 says "increasing other current assets".
#   False -> literal deck test (absolute increase)
#   True  -> other current assets as % of revenue increasing (Montier's original; beyond course)
MONTIER_OCA_SCALED = False

# ROIC invested capital = equity + debt - excess cash (S7-8). The deck does not define
# "excess" cash. OURS: treat all cash and short-term investments as excess.
EXCESS_CASH_SHARE = 1.0

# ---------------------------------------------------------------------------
# Earnings Trust Score (Design Spec, Section 3)
# ---------------------------------------------------------------------------
PILLAR_WEIGHTS = {            # sums to 100
    "P1": 25,  # Cash backing
    "P2": 25,  # Manipulation signals
    "P3": 15,  # Value creation and self-funding
    "P4": 20,  # Strength and distress
    "P5": 15,  # Governance and promoter behaviour
}
PILLAR_NAMES = {
    "P1": "Cash backing",
    "P2": "Manipulation signals",
    "P3": "Value creation and self-funding",
    "P4": "Strength and distress",
    "P5": "Governance and promoter behaviour",
}
# metric_id -> (pillar, weight within pillar)
METRIC_WEIGHTS = {
    "sloan":            ("P1", 25),
    "cf_accrual":       ("P1", 25),
    "cce":              ("P1", 25),
    "cfo_pat_3y":       ("P1", 25),
    "m_score":          ("P2", 35),
    "c_score":          ("P2", 30),
    "dsri":             ("P2", 20),
    "benford":          ("P2", 15),
    "roiic":            ("P3", 40),
    "roic_vs_kd":       ("P3", 30),
    "sgr_gap":          ("P3", 30),
    "f_score":          ("P4", 35),
    "altman_z":         ("P4", 35),
    "ohlson_p":         ("P4", 30),
    "pledge_pct":       ("P5", 30),
    "pledge_change":    ("P5", 25),
    "promoter_change":  ("P5", 20),
    "gov_events":       ("P5", 25),
}

# Banded scoring. Each band list is checked top to bottom; first match wins.
#   ("le", bound, points): value <= bound
#   ("lt", bound, points): value <  bound
#   ("ge", bound, points): value >= bound
#   ("gt", bound, points): value >  bound
#   ("else", None, points)
BANDS = {
    # COURSE bands (S7-8: 0-5 low, 5-10 moderate, 10-20 high, >20 very high); points OURS
    "sloan":       [("le", 0.0, 100), ("le", 0.05, 85), ("le", 0.10, 60), ("le", 0.20, 30), ("else", None, 0)],
    # COURSE anchor 25% "on paper" (S7-8); 10% OURS
    "cf_accrual":  [("le", 0.0, 100), ("le", 0.10, 70), ("lt", 0.25, 35), ("else", None, 0)],
    # COURSE bands (S3-4): >100 outstanding, 80-100 strong, 60-80 acceptable, 40-60 weak, <40 concern
    "cce":         [("gt", 1.0, 100), ("ge", 0.8, 85), ("ge", 0.6, 65), ("ge", 0.4, 35), ("ge", 0.0, 10), ("else", None, 0)],
    # COURSE rule at 1.0 (P/OCF <= P/E, S11-12); other bounds OURS
    "cfo_pat_3y":  [("ge", 1.0, 100), ("ge", 0.8, 60), ("ge", 0.5, 30), ("else", None, 0)],
    # COURSE cut-off -2.22 (S7-8); -2.50 OURS; -1.78 Beneish original (beyond course)
    "m_score":     [("le", -2.50, 100), ("le", -2.22, 70), ("le", -1.78, 30), ("else", None, 0)],
    # OURS on the deck's 0-6 scale
    "c_score":     [("le", 0, 100), ("le", 1, 85), ("le", 2, 65), ("le", 3, 45), ("le", 4, 25), ("else", None, 0)],
    # OURS
    "dsri":        [("le", 1.00, 100), ("le", 1.20, 60), ("le", 1.50, 25), ("else", None, 0)],
    # value = KS / cut-off. COURSE cut-off 1.36/sqrt(n) (S9-10); 1.5x and floor 30 OURS
    "benford":     [("le", 1.0, 100), ("le", 1.5, 60), ("else", None, 30)],
    # OURS; value = ROIC / pre-tax cost of debt
    "roic_vs_kd":  [("ge", 1.5, 100), ("ge", 1.0, 60), ("else", None, 20)],
    # OURS; value = revenue growth - SGR, in percentage points
    "sgr_gap":     [("le", 0, 100), ("le", 10, 70), ("le", 25, 40), ("else", None, 15)],
    # COURSE zones (S7-8): 0-3 weak, 4-6 stable, 7-9 strong
    "f_score":     [("ge", 7, 100), ("ge", 4, 60), ("else", None, 15)],
    # COURSE zones (S7-8): >2.99 safe, 1.81-2.99 grey, <1.81 distress
    "altman_z":    [("gt", 2.99, 100), ("ge", 1.81, 50), ("else", None, 10)],
    # COURSE 0.5 (S9-10); others OURS
    "ohlson_p":    [("lt", 0.10, 100), ("lt", 0.25, 70), ("le", 0.50, 40), ("else", None, 0)],
    # OURS; % of promoter shares pledged
    "pledge_pct":  [("le", 0.0, 100), ("le", 10, 70), ("le", 25, 40), ("else", None, 10)],
    # OURS; quarter-on-quarter change in pledge %, pp
    "pledge_change": [("le", 0.0, 100), ("le", 5, 50), ("else", None, 0)],
    # OURS; change in promoter holding over 4 quarters, pp
    "promoter_change": [("ge", 0.0, 100), ("ge", -2, 70), ("ge", -5, 40), ("else", None, 20)],
}
# roiic and gov_events use rule functions in scores.py (comparisons, not fixed bands).

COVERAGE_MIN_FOR_ADD = 0.70        # below this ETS is "provisional" and Add is blocked
PILLAR_MIN_METRIC_SHARE = 0.50     # pillar shows "insufficient data" below this
ETS_ADD = 70
ETS_HOLD = 50
CVPE_PREMIUM_LIMIT = 1.2           # Cash-Verified P/E vs peer median

# Knock-out refinements (OURS, decided 6 Dec 2026 after the first live run; disclose in the report)
# K2: Ohlson P > 0.5 (S9-10) forces Exit only if Altman Z is also below the safe zone (< 2.99, S7-8).
#     Reason: EMS firms run on supplier credit, so TL/TA (weight 6.03) lifts Ohlson P above 0.5 for
#     firms Altman rates safe (DIXON FY26: P 0.60, Z 5.79, F 6). Ohlson alone still costs ETS points
#     (P4) and raises alert A11. Set False for the original spec rule.
K2_REQUIRE_ALTMAN_CONFIRM = True
K2_ALTMAN_SAFE = 2.99              # COURSE (S7-8 safe-zone bound)
# K4: the Dickinson "Introduction" exemption (S3-4) applies only if the firm is also loss-making (PAT <= 0).
#     Reason: negative CFO alone puts a profitable, cash-burning firm into "Introduction", which would
#     exempt it from the very test K4 runs (Kaynes FY25-FY26). Set False for the original spec rule.
K4_INTRO_EXEMPT_ONLY_IF_LOSS = True

# ---------------------------------------------------------------------------
# Alert thresholds (Design Spec, Section 4). OURS unless noted.
# ---------------------------------------------------------------------------
ALERT = {
    "dso_jump": 0.20,               # A2
    "m_cutoff": -2.22,              # A3 COURSE
    "sloan_high": 0.10,             # A3 COURSE band edge
    "c_high": 4,                    # A3/K1
    "pledge_high_pct": 25.0,        # A5
    "pledge_jump_pp": 5.0,          # A5
    "dio_jump": 0.20,               # A6
    "ta_growth": 0.10,              # A7 (Montier test 6, COURSE)
    "sgr_excess_pp": 15.0,          # A8
    "other_income_share": 0.20,     # A9
    "unusual_share": 0.10,          # A9
    "z_distress": 1.81,             # A11 COURSE
    "o_prob": 0.50,                 # A11 COURSE
    "announcement_lookback_days": 730,
}

# A12 keyword groups for NSE announcements (case-insensitive substring match)
ANNOUNCEMENT_KEYWORDS = {
    "critical": ["resignation of statutory auditor", "auditor resign", "resignation of auditor",
                 "qualified opinion", "adverse opinion", "disclaimer of opinion", "modified opinion"],
    # Routine AGM re-appointments are NOT matched on purpose; a "change" still needs a human
    # check to rule out the mandatory 10-year rotation (S11-12).
    "high": ["restat", "emphasis of matter", "forensic", "sebi order", "show cause",
             "change in statutory auditor", "change of auditor", "casual vacancy"],
}

# ---------------------------------------------------------------------------
# NSE field overrides. Leave None to let standardise.py detect fields by name.
# After running probe_data.py, open probe_out/raw/<SYMBOL>_pledge.json etc. and,
# if detection picks the wrong key, put the exact key here.
# ---------------------------------------------------------------------------
# Likely key names for "pledged shares as % of promoter holding" in corporate-pledgedata.
# NOT confirmed: check probe_out/raw/<SYMBOL>_pledge.json and set the override below if wrong.
NSE_PLEDGE_PCT_CANDIDATES = ["percPromoterShares", "perPromoterShares", "percPromoterHolding_pledged"]

NSE_FIELD_OVERRIDES = {
    "shareholding_date": None,
    "shareholding_promoter_pct": None,
    "pledge_date": None,
    "pledge_pct_of_promoter": None,
    "pledge_shares": None,
    "pledge_promoter_shares": None,
}

# ---------------------------------------------------------------------------
# AI layer (Stage 5). The API key is NOT here: it lives in .streamlit/secrets.toml
# ---------------------------------------------------------------------------
# Provider. "gemini" = Google Gemini API free tier (zero cost; the project needs no billing account).
# "anthropic" = the earlier paid option, kept so the switch is one line; not used by default.
AI_PROVIDER = "gemini"
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
# Free-tier text models, best first. The app asks Google which models the key can use (GET /models),
# keeps those in this list, then any other Flash / Flash-Lite text model. If a model answers 429 / 404
# (no free quota left, or not offered), it moves to the next one. Pro models are never tried.
# Override with GEMINI_MODEL in secrets.toml.
GEMINI_MODEL_PREFERENCE = ["gemini-3.6-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3-flash-preview",
                           "gemini-3.1-flash-lite", "gemini-2.5-flash", "gemini-2.5-flash-lite"]
GEMINI_EXCLUDE = ("pro", "image", "tts", "audio", "live", "embedding", "robotics", "computer-use", "vision", "veo",
                  "imagen", "lyria", "aqa", "gemma")
GEMINI_MAX_MODEL_TRIES = 4            # free models tried per request before giving up
GEMINI_TIMEOUT_S = 90                 # per model; a timeout or network error moves to the next free model
GEMINI_TOTAL_BUDGET_S = 240           # stop trying further models after this many seconds (OURS)
GEMINI_COOLDOWN_DEFAULT_S = 60        # after a 429, skip that model for Google's retryDelay (or this default)
AI_CACHE_DIR = CACHE_DIR / "ai"       # verified, error-free replies keyed by sha256(provider, kind, prompts);
AI_CACHE_TTL_H = 24                   # same data + same question -> no new API call within this window (OURS)
# AI-6 filing reader (optional): auditor's report in the latest NSE results filing
FILING_PROMPT_VERSION = "filing-v1"   # part of the cache key; bump when FILING_SYSTEM changes
FILING_MAX_CHARS = 200_000            # text sent to the model (a results filing is ~70k chars)
FILING_LIST_N = 6                     # results filings offered in the app
AI_MODEL = "claude-sonnet-5-5"        # Anthropic model ID (only when AI_PROVIDER = "anthropic")
AI_MAX_TOKENS = 16000                 # reply cap. Thinking models count their thinking toward this cap;
                                      # 2000 risked a truncated memo. The memo length is set in the prompt.
AI_FALLBACKS = "default"              # Anthropic only: server-side refusal fallback; None = off
AI_LOG = DATA_DIR / "logs" / "ai_calls.jsonl"   # every AI call: time, prompt, response, verification
STAKEHOLDER = ("portfolio manager at an Indian mid/small-cap mutual fund who must decide, for the focal stock, "
               "one of: Add (to full model weight), Hold at half weight, Exit")

# Python anomaly detection (not the LLM): flag |z| > 2 vs peer median or own trend
ANOMALY_Z = 2.0
ANOMALY_METRICS = ["sloan", "bs_accrual", "cf_accrual", "cce", "cfo_pat_3y", "dso", "dio", "dpo", "ccc",
                   "roic", "rev_growth", "m_score", "altman_z", "ohlson_p", "sgr_gap", "dscr", "cost_of_debt"]

# ---------------------------------------------------------------------------
# Dashboard colours (validated for colour-blind separation on the cream surface)
# ---------------------------------------------------------------------------
COLORS = {        # design spec in references/ui_prototype (Stage 8). "claret" is the accent key used across app.py: now emerald
    "green": "#2F8A4E", "amber": "#B07A22", "red": "#B8372A",
    "claret": "#0A8F66", "ink": "#161B1F", "muted": "#6B757D", "grid": "#E2E6E1",
    "surface": "#F5F6F3", "card": "#FFFFFF", "peer": "#BAC3BD", "c2": "#8A62C9", "c3": "#DD7A2E",
    "t_red": "#FBE9E6", "t_amber": "#FBF2E1", "t_green": "#E9F4EC",
}
PROFILE_NAME, PROFILE_ROLE = "Suhani Kejriwal", "Equity research"
DSCR_BANDS = (1.0, 1.25)   # < 1.0 red (deck: CFADS insufficient); 1.0-1.25 amber, > 1.25 green (OURS)

# ---------------------------------------------------------------------------
# Validation (Design Spec 3, V3-V6)
# ---------------------------------------------------------------------------
# Band bounds that come from the decks; sensitivity never moves these.
BAND_COURSE_BOUNDS = {
    "sloan": [0.05, 0.10, 0.20], "cf_accrual": [0.25], "cce": [1.0, 0.8, 0.6, 0.4], "cfo_pat_3y": [1.0],
    "m_score": [-2.22], "benford": [1.0], "f_score": [7, 4], "altman_z": [2.99, 1.81], "ohlson_p": [0.5],
}
# Excluded from threshold scaling: discrete or mixed-sign scales where x0.8 / x1.2 has no meaning
BAND_SCALE_SKIP = ["m_score", "c_score", "f_score"]
SENSITIVITY_DRAWS = 1000
SENSITIVITY_SEED = 42
POINT_IN_TIME_DATE = "2025-11-28"      # last trading day before the Kotak note (Design Spec V3)
RESULTS_LAG_DAYS = 60                  # SEBI LODR: annual audited results within 60 days of year-end

# News-reported context figures (NOT in yfinance/NSE pulls). Kept here so every number the report
# quotes is in the Excel export (sheet "Context") with its URL. Unaudited; for context only.
CONTEXT_FACTS = [
    {"item": "Iskraemeco purchases from Kaynes Electronics Manufacturing, FY25 (not in Kaynes EM's RPT disclosure, per Kotak)",
     "value": 180, "unit": "Rs crore", "as_of": "FY25", "reported": "2025-12-05",
     "source": "Business Standard", "url": "https://www.business-standard.com/markets/capital-market-news/kaynes-technologies-drops-as-brokerage-flags-gaps-in-related-party-disclosures-125120500693_1.html"},
    {"item": "Iskraemeco year-end payables to Kaynes Technology, FY25", "value": 320, "unit": "Rs crore", "as_of": "FY25",
     "reported": "2025-12-05", "source": "Business Standard", "url": "https://www.business-standard.com/markets/capital-market-news/kaynes-technologies-drops-as-brokerage-flags-gaps-in-related-party-disclosures-125120500693_1.html"},
    {"item": "Iskraemeco year-end payables to Kaynes Electronics Manufacturing, FY25", "value": 180, "unit": "Rs crore", "as_of": "FY25",
     "reported": "2025-12-05", "source": "Business Standard", "url": "https://www.business-standard.com/markets/capital-market-news/kaynes-technologies-drops-as-brokerage-flags-gaps-in-related-party-disclosures-125120500693_1.html"},
    {"item": "Iskraemeco receivables from Kaynes Technology, FY25", "value": 190, "unit": "Rs crore", "as_of": "FY25",
     "reported": "2025-12-05", "source": "Business Standard", "url": "https://www.business-standard.com/markets/capital-market-news/kaynes-technologies-drops-as-brokerage-flags-gaps-in-related-party-disclosures-125120500693_1.html"},
    {"item": "Technical know-how (designs, prototypes) capitalised during the year", "value": 1.8, "unit": "Rs billion", "as_of": "FY25",
     "reported": "2025-12-05", "source": "Business Standard", "url": "https://www.business-standard.com/amp/markets/capital-market-news/kaynes-technologies-drops-as-brokerage-flags-gaps-in-related-party-disclosures-125120500693_1.html"},
    {"item": "Kaynes share price fall on the day of the Kotak note", "value": 11.11, "unit": "%", "as_of": "2025-12-05",
     "reported": "2025-12-05", "source": "Business Standard", "url": "https://www.business-standard.com/markets/capital-market-news/kaynes-technologies-drops-as-brokerage-flags-gaps-in-related-party-disclosures-125120500693_1.html"},
    {"item": "Fall in Dixon, Syrma and Kaynes shares since 1 Dec 2025 (range, low end)", "value": 11, "unit": "%", "as_of": "2025-12-12",
     "reported": "2025-12-12", "source": "Mint (via Magzter)", "url": "https://www.magzter.com/es/stories/newspaper/Mint-Hyderabad/CASHFLOW-FEARS-IN-ELECTRONICS-SECTOR-ON-RED-FLAGS-IN-KAYNES"},
    {"item": "Fall in Dixon, Syrma and Kaynes shares since 1 Dec 2025 (range, high end)", "value": 30, "unit": "%", "as_of": "2025-12-12",
     "reported": "2025-12-12", "source": "Mint (via Magzter)", "url": "https://www.magzter.com/es/stories/newspaper/Mint-Hyderabad/CASHFLOW-FEARS-IN-ELECTRONICS-SECTOR-ON-RED-FLAGS-IN-KAYNES"},
    {"item": "Kaynes stock correction over the three months to mid-Dec 2025 (Elara Capital)", "value": 41, "unit": "%", "as_of": "2025-12-15",
     "reported": "2025-12-15", "source": "Business Standard", "url": "https://www.business-standard.com/markets/news/elara-capital-retains-buy-but-lowers-target-price-on-kaynes-technology-stock-by-30-key-details-125121500115_1.html"},
    {"item": "Kaynes gross borrowings, 31 Mar 2026 (restated consolidated)", "value": 1393.66, "unit": "Rs crore", "as_of": "2026-03-31",
     "reported": "2026-11-16", "source": "NiftyTrader", "url": "https://www.niftytrader.in/markets/?p=33184"},
    {"item": "Kaynes gross borrowings, 30 Sep 2026 (restated consolidated)", "value": 1809.78, "unit": "Rs crore", "as_of": "2026-09-30",
     "reported": "2026-11-16", "source": "NiftyTrader", "url": "https://www.niftytrader.in/markets/?p=33184"},
]
