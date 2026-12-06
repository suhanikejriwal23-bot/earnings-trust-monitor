# INTEGRATION GUIDE: Sector Framework Package for Earnings Trust Monitor

**Audience:** Claude Code, or a developer, integrating this package into the existing Python/Streamlit application.
**Package version:** 1.0.0 (6 December 2026). **Constraint:** zero cost, meaning free data sources only and no paid APIs.

This guide does **not** assume anything about the existing code base. It describes the package's contract, a reference engine with **tested** core logic, and an integration procedure that starts by inspecting the existing application.

---

## 1. Package contents

| File | Role | Machine-readable |
|---|---|---|
| `sector_metric_registry.json` | Single source of truth: sectors, 174 metrics (formulas, expressions, guards, applicability), 13 models (exact coefficients, cut-offs, sector applicability), 53 red flags, 170 inputs (with yfinance candidate fields), 23 free data sources, 46 references | Yes (JSON) |
| `forensic_model_applicability.csv` | 13 models × 16 sectors = 208 rows, each with applicability, variant, rationale, adjustments and do-not-compute conditions | Yes (CSV) |
| `sector_data_requirements.csv` | One row per sector × required input, with priority, the metrics and models that use it, yfinance availability and candidate fields, and free alternative sources | Yes (CSV) |
| `sector_financial_framework.md` | Narrative methodology for the academic write-up | No |
| `financial_methodology_references.md` | Annotated references and data-source terms | No |
| `INTEGRATION_GUIDE.md` | This file | No |

The JSON and both CSVs were generated from one source, so their IDs match exactly. If the CSVs and JSON ever disagree, **the JSON wins**.

## 2. Registry schema (key fields)

```text
registry
├── schema_version, generated_on, conventions{applicability_codes, evidence_levels, threshold_policies, expression_language, ...}
├── sectors[]       id, name, is_financial, statement_template (corporate|bank|insurance), sub_types[],
│                   nse_classification_hints[], yahoo_sector_hints[], key_accounting_standards[],
│                   metrics_core[], metrics_supplementary[], metrics_conditional[], models{model_id: applicability}, red_flags[]
├── metrics[]       id, name, category, kind (ratio|amount|derived|reported|flag|model), formula_text, expression|null,
│                   inputs[], unit, direction, evidence_level, threshold_policy, regulatory_thresholds|null,
│                   do_not_calculate_when[{condition, reason}], applicability{sector_id: core|supplementary|conditional|not_applicable},
│                   data_availability{yfinance, inputs_not_in_yfinance[]}, computation_notes, references[]
├── models[]        id, name, type, evidence_level, formula, intercept, components[{id, definition, expression, coefficient}],
│                   output_transform, published_cutoffs{..., caveat}, minimum_periods, indian_adaptations[],
│                   sector_applicability[{sector_id, applicability, recommended_variant, rationale, required_adjustments, do_not_compute_when}]
├── red_flags[]     id, name, sectors ("all"|"non_financial"|[ids]), rule_type, test, metric_ids[], evidence_level, rationale, references[]
├── inputs[]        id, name, statement, unit, yfinance_availability, yfinance_candidates[], alternative_sources[], acquisition_method, notes
├── data_sources[]  id, name, url, access, coverage_and_terms
└── references[]    id, citation, url, evidence_level, link_status
```

### 2.1 Expression language

Expressions are plain arithmetic over **input IDs** and **metric IDs**, plus a small set of functions:

| Function | Meaning |
|---|---|
| `prev(x)` | Value of x at t−1 |
| `prev2(x)` | Value of x at t−2 |
| `avg(x)` | (x<sub>t</sub> + x<sub>t−1</sub>)/2 |
| `abs`, `log`, `sqrt`, `min`, `max` | Standard maths |

Conditional binary signals use Python's `a if cond else b` form. Model parameters such as `asset_growth_cutoff` are passed in at runtime.

**Never call `eval()` on registry strings.** Use the AST whitelist evaluator in §5, which rejects any other syntax.

## 3. Integration principles

1. **Treat the package as configuration, not code.** Load the JSON at start-up (cache it, e.g. with `st.cache_resource`), and keep the computation engine separate from Streamlit UI code.
2. **Gate everything by sector.** Before computing anything, resolve `sector_id` (§4). Then compute only metrics whose applicability is not `not_applicable`, and only models whose applicability is not `not_applicable`.
3. **Every output carries its status and provenance:**
   - `status`: one of `computed`, `suppressed_not_applicable`, `suppressed_guard`, `missing_input`, `reported_or_manual`
   - `reason`
   - `evidence_level`
   - `threshold_policy`
   - the source of each input (yfinance field label, or manual source with URL)
4. **Use no composite score and no invented thresholds.** Display published cut-offs only together with their `caveat`. Display regulatory thresholds with their `source`. Express everything else as trend and peer percentile.
5. **Preserve the existing five-company electronics workflow.** Existing companies resolve to `electronics_mfg`. Compare old and new outputs side by side during migration (§10).

## 4. Sector resolution

Resolve in this order:

1. **Manual override table**, maintained by the analyst: `ticker → sector_id, sub_type, insurer_type, nbfc_layer, sector_confidence`. Conglomerates and holding companies always go here.
2. **NSE industry classification** (four levels). Download the classification once by hand from NSE, map the basic industry to `sector_id` using `sectors[].nse_classification_hints`, and store the result as a small CSV in the repo.
3. **Yahoo `info['sector']` / `info['industry']` as a fallback only.** Mark these resolutions `sector_confidence = "low"`.

```python
# Fallback hints only - verify strings against live Yahoo values before relying on them.
YAHOO_INDUSTRY_HINTS = {
    "Banks - Regional": "banking", "Banks - Diversified": "banking",
    "Credit Services": "nbfc", "Mortgage Finance": "nbfc", "Financial Conglomerates": "nbfc",
    "Insurance - Life": "insurance", "Insurance - Property & Casualty": "insurance", "Insurance - Diversified": "insurance",
    "Information Technology Services": "it_services", "Software - Application": "it_services",
    "Drug Manufacturers - Specialty & Generic": "pharma", "Drug Manufacturers - General": "pharma",
    "Auto Manufacturers": "automobile", "Auto Parts": "automobile",
    "Steel": "metals_mining", "Aluminum": "metals_mining", "Other Industrial Metals & Mining": "metals_mining",
    "Building Materials": "cement",
    "Oil & Gas Refining & Marketing": "oil_gas", "Oil & Gas E&P": "oil_gas", "Oil & Gas Integrated": "oil_gas", "Utilities - Regulated Gas": "oil_gas",
    "Utilities - Regulated Electric": "power_utilities", "Utilities - Independent Power Producers": "power_utilities", "Utilities - Renewable": "power_utilities",
    "Engineering & Construction": "infrastructure", "Infrastructure Operations": "infrastructure",
    "Real Estate - Development": "real_estate", "Real Estate - Diversified": "real_estate",
    "Telecom Services": "telecom",
    "Household & Personal Products": "fmcg", "Packaged Foods": "fmcg", "Tobacco": "fmcg", "Beverages - Non-Alcoholic": "fmcg",
    "Electronic Components": "electronics_mfg", "Consumer Electronics": "electronics_mfg",
    "Specialty Retail": "retail_discretionary", "Department Stores": "retail_discretionary", "Apparel Retail": "retail_discretionary",
    "Furnishings, Fixtures & Appliances": "retail_discretionary", "Restaurants": "retail_discretionary",
}
```

Sub-type gates are required for:
- **Oil & gas:** upstream, refining or gas.
- **Insurance:** life or general. Every ◐ KPI in insurance depends on this.
- **NBFC:** SBR layer and category, which decide PCA applicability.
- **Power:** regulated or merchant.

## 5. Reference engine (tested)

This module was run against the generated registry with synthetic data for all 16 sectors (2,784 metric evaluations). As a check, the Altman Z it computes matched a hand calculation (3.531), and corporate models were suppressed for banks with the stated reason.

Save it as e.g. `etm_engine.py`. It has no third-party dependencies.

```python
"""etm_engine.py - reference engine for sector_metric_registry.json (no third-party deps except optional yfinance).

Data model: `data[input_id][period_index]` where period_index 0 = latest (t), 1 = t-1, 2 = t-2.
"""
import ast, json, math
from statistics import NormalDist

class Registry:
    def __init__(self, path):
        with open(path, encoding="utf-8") as f:
            self.raw = json.load(f)
        self.metrics = {m["id"]: m for m in self.raw["metrics"]}
        self.models = {m["id"]: m for m in self.raw["models"]}
        self.sectors = {s["id"]: s for s in self.raw["sectors"]}
        self.inputs = {i["id"]: i for i in self.raw["inputs"]}
        self.red_flags = {r["id"]: r for r in self.raw["red_flags"]}

    def metric_applicability(self, metric_id, sector_id):
        return self.metrics[metric_id]["applicability"][sector_id]

    def model_applicability(self, model_id, sector_id):
        return next(r for r in self.models[model_id]["sector_applicability"] if r["sector_id"] == sector_id)

# ------------------------------------------------------------------ safe evaluator
class MissingInput(Exception):
    pass

_ALLOWED_NODES = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name, ast.Load, ast.Constant,
                  ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.USub, ast.UAdd, ast.Compare,
                  ast.Gt, ast.GtE, ast.Lt, ast.LtE, ast.Eq, ast.NotEq, ast.Is, ast.IsNot, ast.IfExp, ast.BoolOp, ast.And, ast.Or)

_FUNCS = {"prev", "prev2", "avg", "abs", "log", "sqrt", "min", "max"}

class Evaluator:
    """Evaluates registry expressions for one company/period with prev(), prev2(), avg()."""

    def __init__(self, data, registry=None, params=None, offset=0):
        self.data, self.reg, self.params, self.offset = data, registry, params or {}, offset

    def value(self, name, lag=0):
        if name in self.params:
            return self.params[name]
        if name in self.data:
            series = self.data[name]
            idx = self.offset + lag
            if idx < len(series) and series[idx] is not None:
                return float(series[idx])
            raise MissingInput(f"{name}[t-{idx}]")
        if self.reg and name in self.reg.metrics and self.reg.metrics[name]["expression"]:
            return Evaluator(self.data, self.reg, self.params, self.offset + lag).eval(self.reg.metrics[name]["expression"])
        raise MissingInput(name)

    def eval(self, expr):
        tree = ast.parse(expr, mode="eval")
        for node in ast.walk(tree):
            if not isinstance(node, _ALLOWED_NODES):
                raise ValueError(f"disallowed syntax: {type(node).__name__}")
            if isinstance(node, ast.Call) and not (isinstance(node.func, ast.Name) and node.func.id in _FUNCS):
                raise ValueError("disallowed function call")
        return self._ev(tree.body, 0)

    def _ev(self, n, lag):
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.Name):
            return self.value(n.id, lag)
        if isinstance(n, ast.UnaryOp):
            v = self._ev(n.operand, lag)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.BinOp):
            a, b = self._ev(n.left, lag), self._ev(n.right, lag)
            if isinstance(n.op, ast.Div):
                if b == 0:
                    raise ZeroDivisionError
                return a / b
            if isinstance(n.op, ast.Add):
                return a + b
            if isinstance(n.op, ast.Sub):
                return a - b
            if isinstance(n.op, ast.Mult):
                return a * b
            if isinstance(n.op, ast.Pow):
                return a ** b
            raise ValueError("unsupported operator")
        if isinstance(n, ast.Compare):
            left = self._ev(n.left, lag)
            for op, comp in zip(n.ops, n.comparators):
                right = self._ev(comp, lag)
                ok = {ast.Gt: left > right, ast.GtE: left >= right, ast.Lt: left < right, ast.LtE: left <= right,
                      ast.Eq: left == right, ast.NotEq: left != right}[type(op)]
                if not ok:
                    return False
                left = right
            return True
        if isinstance(n, ast.BoolOp):
            vals = [self._ev(v, lag) for v in n.values]
            return all(vals) if isinstance(n.op, ast.And) else any(vals)
        if isinstance(n, ast.IfExp):
            return self._ev(n.body, lag) if self._ev(n.test, lag) else self._ev(n.orelse, lag)
        if isinstance(n, ast.Call):
            f, args = n.func.id, n.args
            if f == "prev":
                return self._ev(args[0], lag + 1)
            if f == "prev2":
                return self._ev(args[0], lag + 2)
            if f == "avg":
                return (self._ev(args[0], lag) + self._ev(args[0], lag + 1)) / 2
            vals = [self._ev(a, lag) for a in args]
            return {"abs": abs, "log": math.log, "sqrt": math.sqrt, "min": min, "max": max}[f](*vals)
        raise ValueError("unsupported node")

# ------------------------------------------------------------------ metric computation
def result(metric_id, status, value=None, reason="", **extra):
    return dict(id=metric_id, status=status, value=value, reason=reason, **extra)

def compute_metric(reg, metric_id, sector_id, data, params=None, offset=0):
    m = reg.metrics[metric_id]
    code = m["applicability"][sector_id]
    meta = dict(evidence_level=m["evidence_level"], threshold_policy=m["threshold_policy"], applicability=code)
    if code == "not_applicable":
        return result(metric_id, "suppressed_not_applicable", reason=f"Not applicable to {sector_id}", **meta)
    if not m["expression"]:
        return result(metric_id, "reported_or_manual", reason="Reported by company/regulator or needs a special routine", **meta)
    ev = Evaluator(data, reg, params, offset)
    for g in m["do_not_calculate_when"]:
        cond = g["condition"]
        try:
            if " is None" in cond:
                ev.eval(cond.replace(" is None", ""))   # raises MissingInput if absent
                continue
            if ev.eval(cond):
                return result(metric_id, "suppressed_guard", reason=g["reason"], **meta)
        except MissingInput:
            if " is None" in cond:
                return result(metric_id, "suppressed_guard", reason=g["reason"], **meta)
        except (ZeroDivisionError, ValueError):
            pass
    try:
        return result(metric_id, "computed", ev.eval(m["expression"]), **meta)
    except MissingInput as e:
        return result(metric_id, "missing_input", reason=str(e), **meta)
    except ZeroDivisionError:
        return result(metric_id, "suppressed_guard", reason="division by zero", **meta)

# ------------------------------------------------------------------ models
NEUTRAL_OK = {"beneish_m_8"}  # neutral substitution (index = 1) allowed and logged

def compute_linear_model(reg, model_id, sector_id, data, params=None, max_neutral=2):
    md = reg.models[model_id]
    row = reg.model_applicability(model_id, sector_id)
    meta = dict(applicability=row["applicability"], adjustments=row["required_adjustments"],
                cutoffs=md.get("published_cutoffs"), evidence_level=md["evidence_level"])
    if row["applicability"] == "not_applicable":
        return result(model_id, "suppressed_not_applicable", reason=row["rationale"], **meta)
    ev = Evaluator(data, reg, params)
    total, parts, neutral, missing = (md["intercept"] or 0.0), {}, [], []
    for c in md["components"]:
        if c.get("expression") is None:
            missing.append(c["id"]); continue
        try:
            v = float(ev.eval(c["expression"]))
        except (MissingInput, ZeroDivisionError) as e:
            if model_id in NEUTRAL_OK:
                v = 1.0; neutral.append(c["id"])
            else:
                missing.append(f"{c['id']} ({e})"); continue
        parts[c["id"]] = v
        total += (c["coefficient"] or 0) * v
    if missing:
        return result(model_id, "missing_input", reason="; ".join(missing), components=parts, **meta)
    if len(neutral) > max_neutral:
        return result(model_id, "suppressed_guard", reason=f"too many neutralised indexes: {neutral}", components=parts, **meta)
    out = result(model_id, "computed", total, components=parts, neutralised=neutral, **meta)
    if model_id == "zmijewski_1984":
        out["probability"] = NormalDist().cdf(total)
    return out

def compute_binary_score(reg, model_id, sector_id, data, params=None):
    """Piotroski / Montier: sum of defined binary signals, reported as k/n."""
    md = reg.models[model_id]
    row = reg.model_applicability(model_id, sector_id)
    if row["applicability"] == "not_applicable":
        return result(model_id, "suppressed_not_applicable", reason=row["rationale"])
    ev = Evaluator(data, reg, params)
    signals = {}
    for c in md["components"]:
        try:
            signals[c["id"]] = int(bool(ev.eval(c["expression"])))
        except (MissingInput, ZeroDivisionError):
            signals[c["id"]] = None   # undefined - never imputed as 0
    defined = {k: v for k, v in signals.items() if v is not None}
    return result(model_id, "computed" if defined else "missing_input", sum(defined.values()) if defined else None,
                  signals=signals, out_of=len(defined), applicability=row["applicability"], adjustments=row["required_adjustments"])

def naive_dd(E, F, sigma_E, r_prev, T=1.0):
    """Bharath & Shumway (2008) naive distance to default and PD."""
    sigma_D = 0.05 + 0.25 * sigma_E
    V = E + F
    sigma_V = (E / V) * sigma_E + (F / V) * sigma_D
    dd = (math.log(V / F) + (r_prev - 0.5 * sigma_V ** 2) * T) / (sigma_V * math.sqrt(T))
    return dd, NormalDist().cdf(-dd)

def bank_z_score(roa_series, equity_to_assets_now):
    """Z = (ROA_now + E/A_now) / sd(ROA window). Window length chosen and documented by the analyst."""
    import statistics
    if len(roa_series) < 3:
        raise ValueError("insufficient ROA history")
    return (roa_series[0] + equity_to_assets_now) / statistics.stdev(roa_series)

def metric_series(reg, metric_id, sector_id, data, n_periods, params=None):
    """Metric at t, t-1, ... (offset 0 = latest). Used by directional and persistence red flags."""
    return [compute_metric(reg, metric_id, sector_id, data, params, offset=k) for k in range(n_periods)]

def percentile_rank(value, peer_values):
    """Mid-rank percentile of value within same-sector peers (0-1). Report the peer count with it."""
    vals = [v for v in peer_values if v is not None]
    if value is None or not vals:
        return None
    below = sum(1 for v in vals if v < value)
    equal = sum(1 for v in vals if v == value)
    return (below + 0.5 * equal) / len(vals)

def rising(series_results, periods=1):
    """True if the metric rose in each of the last `periods` steps (directional rule)."""
    v = [r["value"] for r in series_results]
    if any(x is None for x in v[: periods + 1]):
        return None
    return all(v[i] > v[i + 1] for i in range(periods))
```

### 5.1 Data shape expected by the engine

The engine expects a dictionary `data[input_id] = [value_t, value_t-1, value_t-2, ...]`, latest first, with every period in the same frequency and the same statement basis (consolidated or standalone). Missing values are `None`.

Build it from yfinance (§6) and from the manual input store (§7). Use the yfinance value when present, otherwise the manual value, and record the source either way.

### 5.2 Usage example

```python
reg = Registry("sector_metric_registry.json")
sector = "electronics_mfg"
results = {mid: compute_metric(reg, mid, sector, data) for mid in reg.sectors[sector]["metrics_core"]}
z     = compute_linear_model(reg, "altman_z_1968", sector, data)          # value + components + cut-off caveat
m     = compute_linear_model(reg, "beneish_m_8", sector, data)            # logs neutralised indexes
f     = compute_binary_score(reg, "piotroski_f", sector, data)            # k / n signals, undefined never imputed
c     = compute_binary_score(reg, "montier_c", sector, data, params={"asset_growth_cutoff": 0.10})  # parameter labelled practitioner convention
dso_s = metric_series(reg, "dso", sector, data, 3)                        # for directional / persistence flags
```

### 5.3 Model-specific routines not covered by the generic functions

- **Ohlson SIZE.** The SIZE component has `expression: null`. Compute log(TA<sub>USD</sub> / deflator<sub>1968=100</sub>) in a dedicated function and record the unit. Display only the rank and trend within the sector, never a probability (see the registry's `indian_adaptations`).
- **Naive DD.**
  - σ<sub>E</sub> is the standard deviation of daily log returns over the trailing year × √252.
  - r<sub>t−1</sub> is the stock's return over the previous year.
  - F = current borrowings + 0.5 × non-current borrowings.
- **Bank Z-score.** It needs a ROA history longer than yfinance provides, so backfill from annual reports. The window length is set in configuration and shown in the UI.
- **PCA and IRDAI checks.** Compare the *reported* ratios with `metrics[].regulatory_thresholds[sector]`. Show the band text and the source ID. Call the result an "indicator".
- **Modified Jones.** Run it only when the sector-year peer sample meets the configured minimum. Fit an OLS per sector-year (numpy is enough) and store the estimation sample alongside the result.

## 6. yfinance adapter

The build environment for this package had no network access, so the adapter below is **not executed here**. Run the discovery script (§6.2) on a few tickers per sector before you rely on the field mapping.

### 6.1 Adapter

```python
import math
import pandas as pd
import yfinance as yf

STATEMENT_ATTRS = {
    "annual":    {"income_statement": "income_stmt", "balance_sheet": "balance_sheet", "cash_flow": "cashflow"},
    "quarterly": {"income_statement": "quarterly_income_stmt", "balance_sheet": "quarterly_balance_sheet", "cash_flow": "quarterly_cashflow"},
}

def fetch_frames(symbol, freq="annual"):
    t = yf.Ticker(symbol)                     # NSE symbols use the '.NS' suffix, e.g. "DIXON.NS"
    return t, {st: getattr(t, attr) for st, attr in STATEMENT_ATTRS[freq].items()}

def map_inputs(reg, frames):
    """Returns periods (latest first), data{input_id: [values]}, provenance{input_id: label}."""
    cols = set()
    for df in frames.values():
        if df is not None and not df.empty:
            cols |= set(df.columns)
    periods = sorted(cols, reverse=True)
    data, prov = {}, {}
    for iid, inp in reg.inputs.items():
        if inp["yfinance_availability"] == "not_available":
            continue
        target = inp["statement"]
        for label in inp["yfinance_candidates"]:
            df = frames.get(target)
            if df is None or df.empty or label not in df.index:
                continue
            row = df.loc[label]
            data[iid] = [None if pd.isna(row.get(p)) else float(row.get(p)) for p in periods]
            prov[iid] = f"yfinance:{target}:{label}"
            break
    return periods, data, prov

def fy_end_price(ticker_obj, period_end):
    """Close on the last trading day on or before the fiscal year-end."""
    h = ticker_obj.history(start=period_end - pd.Timedelta(days=10), end=period_end + pd.Timedelta(days=1), auto_adjust=False)
    return None if h.empty else float(h["Close"].iloc[-1])

def equity_vol_and_return(ticker_obj):
    h = ticker_obj.history(period="1y")["Close"].dropna()
    r = (h / h.shift(1)).apply(lambda x: math.log(x)).dropna()
    return float(r.std() * math.sqrt(252)), float(h.iloc[-1] / h.iloc[0] - 1)
```

Notes:
- The `statement` value of each input in the registry (`income_statement`, `balance_sheet`, `cash_flow`) tells the adapter which frame to search. Market inputs (`share_price_fye`, `shares_outstanding`, `daily_returns_1y`) come from `history()`, the balance-sheet share count, or `get_shares_full()`.
- **Sign conventions:** Yahoo reports capex and dividends paid as negative numbers. Registry expressions already apply `abs()` where needed.
- **Units:** confirm that Indian values come in absolute INR. Never mix figures parsed from filings in crore with yfinance values without converting them.
- **Period alignment:** align the periods from all three statements by date. Drop a period if the balance sheet is missing for that date, because many ratios need average balances.
- **Throttling and caching:** cache raw frames to disk (e.g. parquet or JSON keyed by ticker and date), throttle requests, and never refetch inside Streamlit reruns. yfinance is an unofficial wrapper and its README says the Yahoo API is meant for personal use. Keep usage at research scale and cite it as a data source.

### 6.2 Field-discovery and coverage script

Run this once per sector sample and commit the output, so field coverage is documented for the write-up.

```python
import json, sys
import yfinance as yf

reg = json.load(open("sector_metric_registry.json"))
inputs = {i["id"]: i for i in reg["inputs"] if i["yfinance_availability"] != "not_available"}

def coverage(symbol):
    t = yf.Ticker(symbol)
    frames = {"income_statement": t.income_stmt, "balance_sheet": t.balance_sheet, "cash_flow": t.cashflow}
    report = {"symbol": symbol, "periods": {k: [str(c.date()) for c in v.columns] for k, v in frames.items() if v is not None},
              "matched": {}, "unmatched": []}
    for iid, inp in inputs.items():
        df = frames.get(inp["statement"])
        hit = next((lab for lab in inp["yfinance_candidates"] if df is not None and lab in df.index), None)
        (report["matched"].__setitem__(iid, hit) if hit else report["unmatched"].append(iid))
    report["all_row_labels"] = {k: list(v.index) for k, v in frames.items() if v is not None}
    return report

if __name__ == "__main__":
    for s in sys.argv[1:]:                    # e.g. python discover.py DIXON.NS HDFCBANK.NS ULTRACEMCO.NS
        print(json.dumps(coverage(s), indent=1, default=str)[:20000])
```

If a needed Yahoo label is missing from `yfinance_candidates`, add it to the registry **source**. Do not hard-code it in application code.

## 7. Manual and free-source inputs

Most sector KPIs, regulatory ratios and governance items are `not_available` in yfinance (see `sector_data_requirements.csv`). Store them in a long-format table that the app reads alongside the yfinance cache:

```text
manual_inputs.csv
ticker, period_end, period_type(annual|half_year|quarter), basis(consolidated|standalone), input_id, value, unit,
source_id, source_url, document(e.g. "Q2 FY27 investor presentation p.14"), retrieved_on, entered_by, note
```

Rules for this table:
- **Use only free sources** listed in `data_sources` (exchange filings downloaded by hand, annual reports, regulators' publications, RERA, TRAI, CEA, PPAC, the FDA databases, rating rationales).
- **Do not script downloads from the NSE website.** NSE's July 2020 circular states that scraping is not permitted and points users to the page-level CSV download options. Download XBRL or CSV files by hand and parse the local files.
- **Validate every row:** check the unit, that the period end matches a yfinance period, and that the value has the expected sign. Percentages are stored as percentages for `percent` units. Ratios are fractions.
- **Merge order:** the manual value overrides yfinance when the analyst marks it `override=true`. Otherwise yfinance is used first and manual values fill the gaps.

## 8. Red-flag evaluation

| `rule_type` | Implementation |
|---|---|
| `directional` | `metric_series(...)` then `rising(...)` or a sign check. No numeric threshold. |
| `persistence` | Same as directional over N periods. N is a documented configuration value. |
| `peer_relative` | `percentile_rank(value, peers)` within the same `sector_id`, and sub-type where relevant. The percentile used for flagging is a documented configuration value. Always display the peer count. |
| `regulatory` | Compare the reported metric with `regulatory_thresholds[sector]`. |
| `disclosure` | Boolean from `manual_inputs` (audit opinion, auditor resignation, FDA status, RBI divergence disclosure, etc.). |
| `model_output` | Model output compared with its published cut-off, *only* if the model's applicability is `applicable` or `applicable_with_adjustment`. |

A flag is shown with `evidence_level` and `rationale`, and with the underlying metric values for each period. **Flags are not summed into a score.** If a summary is needed, show counts by evidence level, for example "2 academic-basis flags, 3 proposed-rule flags".

## 9. Presentation rules (Streamlit)

- For every number, show the value, the period, the status, the evidence level, and a tooltip with the formula from `formula_text`.
- Show suppressed items as a short line with the reason, e.g. "Beneish M-Score not computed: financial institutions were excluded from the model's development sample". Do not hide them silently.
- For models, show the component decomposition (e.g. Beneish's eight indexes and Altman's X1–X5) and the `published_cutoffs.caveat`.
- **Wording:** use "warrants review", "consistent with", "outside peer range". Do not use "fraud", "manipulator" or "will default".
- Label every proposed rule with a visible "proposed rule" tag.

## 10. Gemini AI integration (prompt contract)

Pass Gemini a **structured JSON payload** built from engine outputs, not raw statements. Include status, evidence level, threshold policy, caveats and peer context. Suggested system instruction:

```text
You are assisting with financial statement analysis of an NSE-listed company in sector <sector_name>.
Use ONLY the metrics, model outputs and red flags in the JSON payload. Each item has a status, evidence_level,
threshold_policy and caveat.
Rules:
1. Do not introduce numeric thresholds or benchmarks that are not in the payload.
2. Do not discuss suppressed or not-applicable models except to explain why they are not applicable.
3. Distinguish established academic methods, regulatory thresholds, industry conventions and proposed rules
   exactly as labelled.
4. Never state that the company committed fraud or will default. Use "warrants review", "consistent with",
   "outside peer range".
5. Cite metric IDs in brackets, e.g. [dso], for every claim.
6. If an input is missing or estimated, say so.
```

Validate the response by checking that every cited metric ID exists in the payload. Strip or flag any number that does not appear in it.

## 11. Integration procedure for Claude Code

1. **Inspect first.** List the existing modules for data fetching, ratio calculation, the forensic models (the current five-company version), the Gemini calls and the Streamlit pages. Record the current input field names and model implementations.
2. **Add the package as data.** Put the three machine-readable files in a `config/` (or equivalent) folder, load them at start-up and cache them.
3. **Add the engine** (§5) as a separate module. Write unit tests that reproduce the existing app's Altman, Beneish, Piotroski and Montier outputs for the five electronics companies. Explain any differences, which typically come from COGS or SG&A proxies, the retained-earnings definition or the TATA form, before switching over.
4. **Add the adapter** (§6). Run the discovery script on 2–3 tickers per sector and update `yfinance_candidates` in the registry source if needed.
5. **Add sector resolution** (§4) with the override table, and a sector selector in the UI that shows `sector_confidence`.
6. **Add the manual-input store** (§7) and an upload or edit page.
7. **Replace hard-coded model calls** with registry-driven gating, so each model's applicability for the sector decides whether it runs.
8. **Wire red flags** (§8) and the presentation rules (§9).
9. **Update the Gemini prompt** to the contract in §10.
10. **Run the tests in §12** and compare against the pre-migration outputs for the five original companies.

## 12. Tests to keep in the repository

- **Registry integrity:**
  - every metric input exists in `inputs`
  - every reference ID exists
  - every model has 16 sector rows
  - corporate models are `not_applicable` for banking, nbfc and insurance
- **Evaluator safety:** reject `__import__`, attribute access and lambdas.
- **Golden values:** hand-computed Altman Z, Beneish M and Piotroski F for 2–3 real companies, using numbers transcribed from annual reports.
- **Guards:** negative EBITDA suppresses `net_debt_to_ebitda`, a non-positive PBT suppresses `effective_tax_rate`, and a missing t−2 suppresses Piotroski.
- **Sector gating:** for a bank ticker, none of the six corporate models is computed.

## 13. Maintenance checklist (each release)

- [ ] Re-check RBI PCA thresholds and capital minimums. RBI consolidated its regulations into entity-wise Directions in 2025–26.
- [ ] Bank ECL transition from 1 April 2027: add stage-wise bank metrics (`gs3_ratio`, `stage2_ratio` become core for banks) and mark FY2027-28 as a structural break.
- [ ] Insurer Ind AS 117 transition and IRDAI's risk-based capital regime: revise the insurance KPIs and solvency definitions.
- [ ] Verify Zmijewski coefficients before enabling it.
- [ ] Re-run the yfinance discovery on a sample per sector, because Yahoo row labels change.
- [ ] Bump `schema_version`. Additive changes are a minor bump, renamed or removed IDs a major bump.
