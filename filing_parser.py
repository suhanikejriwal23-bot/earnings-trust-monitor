"""
filing_parser.py - reads the consolidated statements out of an Ind AS annual report (text of the PDF, page by page).

Used in two places: to build company_filings/*.csv, and for a visitor's own PDF (Data sources page).
It is rule-based: no AI and no guessing. Every figure keeps its page and the printed line it came from. Figures that fail an
accounting identity are reported, and a line it cannot find stays missing.

    parse(pages)  ->  Parsed(rows, checks, unit, years, pages)
"""

from __future__ import annotations

import io
import re
import threading
from dataclasses import dataclass, field

VERSION = 8          # raise when the reading rules change: cached results from older rules are then read again
UNITS = {"crore": 1.0, "million": 0.1, "lakh": 0.01, "thousand": 0.0001, "billion": 100.0}      # to Rs crore
MUST = ["revenue", "pbt", "net_income", "total_assets", "total_equity_gross", "cfo", "cfi", "cff"]
_FIX = {"昀椀": "fi", "昀氀": "fl", "ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", " ": " ", "–": "-", "—": "-", "−": "-", "‑": "-", "’": "'"}
_NUM = re.compile(r"\(?\s?-?\d[\d,]*(?:\.\d+)?\s?\)?|(?<=\s)-(?=\s|$)|(?<=\s)nil(?=\s|$)", re.I)


@dataclass
class Parsed:
    rows: dict = field(default_factory=dict)        # (field, year index 0/1) -> {"value", "page", "line"}; value in Rs crore
    checks: list = field(default_factory=list)      # {"check", "ok", "detail"}
    unit: str = ""
    years: list = field(default_factory=list)       # ["FY26", "FY25"]
    pages: dict = field(default_factory=dict)       # {"BS": [..], "PL": [..], "CF": [..]}
    problems: list = field(default_factory=list)
    basis: str = "consolidated"
    kind: str = "general"                           # general | nbfc | bank
    shares_of: list = field(default_factory=list)   # (is it the owners' line?, this year, last year, page, line): every split between owners and minorities

    @property
    def ok(self) -> bool:
        must = [m for m in MUST if m != "pbt"] if self.kind == "bank" else MUST
        return not self.problems and all((m, 0) in self.rows for m in must) and all(c["ok"] for c in self.checks if c["hard"])

    def get(self, f, i=0):
        r = self.rows.get((f, i))
        return None if r is None else r["value"]


def pdf_pages(data: bytes, max_pages: int = 800, progress=None) -> list[str]:
    """Text of each page. Scanned (image-only) pages come back empty."""
    import logging
    from pypdf import PdfReader
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    rd = PdfReader(io.BytesIO(data))
    n, out = min(len(rd.pages), max_pages), []
    for i in range(n):
        try:
            out.append(rd.pages[i].extract_text() or "")
        except Exception:  # noqa: BLE001  one bad page must not lose the report
            out.append("")
        if progress and i % 10 == 0:
            progress((i + 1) / n)
    return out


_pdfium = threading.Lock()          # PDFium is not thread-safe


class Pages(list):
    """Page texts. src[i] = the PDF page (from 1) that text i comes from: two texts share a page when a report is printed as two-page spreads."""
    src: list | None = None


def fast_pages(data: bytes, max_pages: int = 900, split: bool = False) -> list[str]:
    """Text of every page with PDFium (several times faster than pypdf). Falls back to pypdf. split = cut wide pages into left and right halves."""
    with _pdfium:
        return _fast_pages(data, max_pages, split)


def is_spread(data: bytes) -> bool:
    """Are most pages two pages side by side?"""
    try:
        import pypdfium2 as pdfium
        with _pdfium:
            pdf = pdfium.PdfDocument(data)
            try:
                n = len(pdf)
                wide = [w > 1.25 * h for w, h in (pdf.get_page_size(i) for i in range(n))]
            finally:
                pdf.close()
        return n > 40 and sum(wide) > 0.5 * n
    except Exception:  # noqa: BLE001
        return False


def _fast_pages(data: bytes, max_pages: int, split: bool = False) -> list[str]:
    try:
        import pypdfium2 as pdfium
    except ImportError:
        return pdf_pages(data, max_pages)
    out = Pages()
    out.src = []
    pdf = pdfium.PdfDocument(data)
    try:
        for i in range(min(len(pdf), max_pages)):
            try:
                pg = pdf[i]
                tp = pg.get_textpage()
                w, h = pg.get_size()
                for x in ([tp.get_text_bounded(left=0, right=w / 2), tp.get_text_bounded(left=w / 2, right=w)] if split and w > 1.25 * h else [tp.get_text_range()]):
                    out.append(x.replace("\r\n", "\n").replace("\r", "\n").replace("\ufffe", "-"))
                    out.src.append(i + 1)
                tp.close()
                pg.close()
            except Exception:  # noqa: BLE001  one bad page must not lose the report
                out.append("")
                out.src.append(i + 1)
    finally:
        pdf.close()
    return out


def _some_pages(data: bytes, want: list[int]) -> dict:
    import logging
    from pypdf import PdfReader
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    rd = PdfReader(io.BytesIO(data))
    return {i: rd.pages[i].extract_text() or "" for i in want if i < len(rd.pages)}


def parse_pdf(data: bytes, texts: list[str] | None = None) -> Parsed:
    """Find the statements in the fast text, then read those pages with both text engines and keep the reading that passes its checks."""
    texts = texts if texts is not None else fast_pages(data)
    loc = find_pages(texts)
    if not loc:
        return parse(texts)
    want = sorted({i for v in loc.values() for i in v})
    src = getattr(texts, "src", None)
    if src and len(set(src)) < len(src):          # a report of two-page spreads: one text engine only, and the pages quoted are the PDF's own
        o = parse(texts, loc)
        for r in o.rows.values():
            r["page"] = src[r["page"] - 1]
        return o
    first = None
    try:
        alt = list(texts)
        for i, t in _some_pages(data, want).items():
            alt[i] = t or alt[i]
        first = parse(alt, loc)
        if first.ok:
            return first
    except Exception:  # noqa: BLE001  pypdf cannot open some files
        pass
    second = parse(texts, loc)
    return second if second.ok or first is None or len(second.rows) > len(first.rows) else first


_HINDI = re.compile(r"[\u00a1-\u024f\u0900-\u097f\u02c6\u2021\u2026]")
# fonts that lose the "fi" letter pair: Prot = Profit, nancial = financial
_LOST = [(re.compile(r"\b([Pp])rot\b"), r"\1rofit"), (re.compile(r"\b([Bb])enets?\b"), r"\1enefit"), (re.compile(r"(?<![a-zA-Z])nancial"), "financial"),
         (re.compile(r"\bNancial"), "Financial"), (re.compile(r"(?<![a-zA-Z])nance\b"), "finance"), (re.compile(r"\b([Cc])ash ows?\b"), r"\1ash flows")]


def clean(t: str) -> str:
    for a, b in _FIX.items():
        t = t.replace(a, b)
    t = t.replace("\u2018", "'")
    if len(_HINDI.findall(t)) > 120:          # a bilingual page: keep the English
        t = re.sub(r"[^\s\d]*" + _HINDI.pattern + r"\S*", " ", t)
    t = re.sub(r"(?<=[A-Za-z])[\x03-\x08\x0e-\x1f](?=[a-z])", "fi", t)
    t = re.sub(r"\.{4,}", " ", t)
    for a, b in _LOST:
        t = a.sub(b, t)
    t = re.sub(r"[₹`]|(?<=\s)[HJCDK](?=\s+\d)", " ", t)          # rupee sign, and the letters some fonts use for it
    return re.sub(r"[ \t]+", " ", t)


def _val(tok: str):
    s = tok.strip()
    if s in ("-",) or s.lower() == "nil":
        return 0.0
    neg = "(" in s or s.startswith("-")
    s = re.sub(r"[^\d.]", "", s)
    if not s or s == ".":
        return None
    return -float(s) if neg else float(s)


def lines_of(text: str) -> list[tuple[str, list, str]]:
    """[(label, numbers, printed line)] with wrapped labels joined. Label is lower case without list markers or note numbers."""
    out, buf = [], []
    whole = clean(text)
    decimals = len(re.findall(r"\d\.\d\d(?!\d)", whole)) >= 25
    for raw in whole.split("\n"):
        ln = raw.strip()
        if not ln:
            continue
        toks = list(_NUM.finditer(" " + ln + " "))
        # numbers at the end of the line, with nothing but spaces between them
        tail, s = [], " " + ln + " "
        end = len(s.rstrip())
        for m in reversed(toks):
            if s[m.end():end].strip() == "":
                tail.insert(0, m)
                end = m.start()
            else:
                break
        label = s[:tail[0].start()].strip() if tail else ln
        nums = [_val(m.group()) for m in tail]
        printed = [m.group().strip() for m in tail]
        # drop note references such as 3, 4(a), 17 printed before the amounts
        while len(nums) > 2 and (re.fullmatch(r"\(?\d{1,2}\)?", printed[0]) or (
                re.fullmatch(r"\d{3}", printed[0]) and len(nums) == 3 and all(re.search(r"\.\d\d|^-$|^nil$", x, re.I) for x in printed[1:]))):
            nums, printed = nums[1:], printed[1:]
        if decimals and len(nums) == 2 and all(re.fullmatch(r"\d{1,3}", x) for x in printed) and nums[0] and nums[1] and nums[0] < nums[1]:
            nums, printed, ln = [], [], label or ln
        if len(nums) >= 2:
            full = " ".join(_tail(buf, label) + [label]).strip()
            own = _label(label) if re.search(r"[A-Za-z]", label) else _label(full)
            out.append((_label(full), nums, (full + " | " + " ".join(printed))[:160], own))
            buf = []
        elif re.search(r"[A-Za-z]", ln):
            out.append((_label(ln), [], ln[:120], _label(ln)))
            buf.append(re.sub(r"\s*\d{1,2}(\([a-z]\))?$", "", ln) if len(ln) <= 150 else "")
    return out


_LINK = re.compile(r"(\b(and|of|to|in|from|on|for|the|by|with|other than|including|or|as|net|not|through|under|at|than|a|an)|[,&/(-])$", re.I)
_HEAD = re.compile(r"activities\W*$|^(particulars|assets|equity|liabilities|income|expenses)\b|as at|year ended|\(contd", re.I)


def _tail(buf: list[str], label: str) -> list[str]:
    """Earlier lines that belong to this label: it starts in lower case, has no letters, or the line before was left open."""
    out, cur = [], label
    for prev in reversed(buf[-3:]):
        p = prev.strip()
        low = re.sub(r"^[\W\d]+", "", cur)
        opened = p.count("(") > p.count(")") or bool(_LINK.search(p))
        joins = (not re.search(r"[A-Za-z]", cur)) or opened or (low[:1].islower() and not re.match(r"^\(?[ivx]{1,4}\)", cur)) or (cur.startswith("-") and p.endswith(":"))
        if not p or (_HEAD.search(p) and not opened and not re.match(r"net cash", p, re.I)) or not joins:
            break
        out.insert(0, p)
        cur = p
    return out


def _label(s: str) -> str:
    s = re.sub(r"\s+", " ", s).lower().strip()
    s = re.sub(r"\s+(note\s*)?\d{1,2}(\.\d{1,2})?\s*(\([a-z0-9]{1,3}\)|[a-z])?(\s*(&|,|and)\s*\d{1,2}[a-z]?)*$", "", s)   # trailing note number
    for _ in range(3):
        s = re.sub(r"^(\(?[ivxa-z]{1,4}\)|\(?\d{1,2}[.)]|[ivx]{1,4}\.?\s|[a-h]\.?\s|\d{1,2}\s|[-•*#.]+)\s*", "", s).strip()
    return s


# ---------------------------------------------------------------------------
# Which pages
# ---------------------------------------------------------------------------
def _score_page(t: str) -> dict:
    low = re.sub(r"\s+", " ", clean(t).lower())
    big = len(re.findall(r"\d[\d,]*\.\d{1,2}|\d{1,3}(?:,\d{2,3})+", low))
    s = {"BS": 0, "PL": 0, "CF": 0}
    if big < 14 and len(re.findall(r"(?m)(?:\(?\d[\d,]*(?:\.\d+)?\)?|-) +(?:\(?\d[\d,]*(?:\.\d+)?\)?|-)[ 	]*$", t)) < 9:      # figures in whole crores have no decimals
        return {**s, "con": False}
    if re.search(r"total[ -]{1,4}equity (and|&) liabilities|total liabilities and equity", low) and (
            "total current liabilities" in low or "trade payables" in low or "borrowings" in low or "debt securities" in low or "financial liabilities" in low):
        s["BS"] = 3 + ("total assets" in low) + ("trade receivables" in low) + ("balance sheet" in low)
    if re.search(r"revenue from operations|total revenue|total income", low) and re.search(r"profit.{0,20} before.{0,100}tax", low) and re.search(
            r"total expen|employee benefit|cost of materials", low) and re.search(r"depreciation", low) and re.search(r"finance costs?|interest", low) and "operating activities" not in low:
        s["PL"] = 3 + bool(re.search(r"earnings? per", low)) + bool(re.search(r"statement of profit (and|&) loss", low)) + ("comprehensive income" in low)
    if re.search(r"operating activities", low) and re.search(r"(statement of (consolidated )?cash ?flows?|cash ?flows? statement).*depreciation|(invest(ing|ment)|financing) activities|income tax(es)? (paid|\(paid)|direct taxes paid", low) and re.search(r"before tax|before working capital|working capital changes|profit (for the (year|period)|from continuing)|adjustments for", low):
        s["CF"] = 3 + (len(re.findall(r"net cash", low)) >= 1) + bool(re.search(r"statement of cash ?flows?|cash ?flow statement", low))
    if "deposits" in low and "advances" in low and "borrowings" in low and re.search(r"capital (and|&) liabilities|cash and balances? with reserve bank", low) and "schedule" in low:
        s["BS"], s["bank"] = 6, True
    if "interest earned" in low and "interest expended" in low and "operating expenses" in low and "provisions" in low:
        s["PL"], s["bank"] = 6, True
    s["con"] = "consolidated" in low
    s["head"] = bool(re.search(r"consolidated (balance sheet|statement of (profit|assets)|profit (and|&) loss)", low))
    s["junk"] = bool(re.search(r"quarter ended|three months|unaudited|highlights|ratio analysis|standalone (balance|statement|financial)", low)) and not s["con"]
    return s


def find_pages(pages: list[str]) -> dict:
    """{"BS": [...], "PL": [...], "CF": [...]} of the consolidated statements; the company's own accounts if the report has no consolidated ones."""
    sc = [_score_page(t) for t in pages]
    got = _pick(pages, sc, False)
    if got:
        return got
    head = re.compile(r"consolidated (balance sheet|statement of profit|profit (and|&) loss|statement of assets)")
    if any(head.search(re.sub(r"\s+", " ", clean(t).lower())) and sc[i]["BS"] + sc[i]["PL"] >= 3 for i, t in enumerate(pages)):
        return {}                 # consolidated accounts exist but could not be read: do not pass off the parent's own
    return _pick(pages, sc, True)


def _pick(pages, sc, standalone: bool) -> dict:
    cand = {k: [i for i, s in enumerate(sc) if s[k] >= 3 and (standalone or not s.get("junk"))] for k in ("BS", "PL", "CF")}
    best, why = None, -1
    for b in cand["BS"]:
        for p in [x for x in cand["PL"] if -3 <= x - b <= 4 and bool(sc[x].get("bank")) == bool(sc[b].get("bank"))]:
            # a bank prints its schedules and notes between the profit and loss account and the cash flow statement
            for c in [x for x in cand["CF"] if -1 <= x - min(b, p) <= (95 if sc[b].get("bank") else 12)]:
                pts = sc[b]["BS"] + sc[p]["PL"] + sc[c]["CF"] + 4 * sc[b]["con"] + 4 * sc[p]["con"] + 2 * sc[c]["con"] - (0.02 if sc[b].get("bank") else 0.2) * abs(c - b)
                # two sets headed "consolidated": the first is the company's own, a later one belongs to a subsidiary or joint venture printed at the back
                pts += 3 - b / 200 if sc[b].get("head") and sc[p].get("head") else b / 1e4
                if pts > why:
                    best, why = (b, p, c), pts
    if not best:
        return {}
    b, p, c = best
    low = lambda i: clean(pages[i]).lower()  # noqa: E731
    bs = [b - 1, b] if b > 0 and "total assets" not in low(b).split("equity and liabilities")[0] and re.search(
        r"total assets|current assets|financial assets", low(b - 1)) and b - 1 not in (p, c) and not sc[b].get("bank") else [b]
    if len(bs) == 1 and not sc[b].get("bank") and "total assets" in low(b) and not re.search(r"total[ -]{1,4}(equity (and|&) liabilities|liabilities and equity)", low(b)) and b + 1 < len(pages):
        bs = [b, b + 1]
    if "financing activities" not in low(c) and c + 1 < len(pages):
        cf = [c, c + 1]
    else:
        cf = [c, c + 1] if c + 1 < len(pages) and re.search(r"financing activities", low(c + 1)) and not re.search(
            r"(net cash|cash flows?)[^\n]{0,60}financing activities[^\n]*\d{2}", low(c)) else [c]
    pl = [p] if re.search(r"earnings? (\(.{0,10}\) )?per", low(p)) or p + 1 >= len(pages) or p + 1 in (b, c) else [p, p + 1]
    return {"BS": bs, "PL": pl, "CF": cf}


def detect_unit(text: str) -> str:
    low = clean(text).lower()
    if re.search(r"000'?s? omitted|in '?000|in thousands|\bthousands\b|rs\.? ?'000", low) and not re.search(r"crore", low):
        return "thousand"
    for u, pat in (("crore", r"\bcrores?\b|\bcr\.?\)|in cr\b"), ("million", r"\bmillions?\b|\bmn\b"), ("lakh", r"\blakhs?\b|\blacs?\b"), ("billion", r"\bbillions?\b")):
        if re.search(pat, low):
            return u
    return ""


def detect_years(text: str) -> list[str]:
    ys = [int(y) for y in re.findall(r"(?:31(?:st)? ?march,? ?|march ?31(?:st)?,? ?|31[./-]0?3[./-]|31-mar-)\s*(20\d\d)", re.sub(r"\s+", " ", clean(text)).lower())]
    ys = list(dict.fromkeys(ys))[:2]
    if len(ys) < 2:
        m = re.search(r"(?<![\d/-])(20[12]\d) (20[12]\d)(?![\d/-])", re.sub(r"\s+", " ", clean(text))[:1500])
        if m and int(m.group(1)) == int(m.group(2)) + 1 and (not ys or ys[0] in (int(m.group(1)), int(m.group(2)))):
            ys = [int(m.group(1)), int(m.group(2))]
    return [f"FY{y % 100:02d}" for y in sorted(ys, reverse=True)]


# ---------------------------------------------------------------------------
# Statements
# ---------------------------------------------------------------------------
def _bank(pages, loc, t, o):
    """Form A / Form B (Banking Regulation Act) statements."""
    BS = [("_cap", r"^capital\b"), ("_res", r"^reserves"), ("deposits", r"^deposits"), ("borrowings_fin", r"^borrowings"), ("_c1", r"^cash and balances?"),
          ("_c2", r"^balances? with banks"), ("investment_assets", r"^investments"), ("advances", r"^advances"), ("_mi", r"^minority interest")]
    PL = [("interest_income", r"^interest earned"), ("non_interest_income", r"^other income"), ("interest_expended", r"^interest expended"),
          ("operating_expenses_fin", r"^operating expenses"), ("_prov", r"^provisions (and|&) contingencies"),
          ("net_income", r"^(consolidated )?(net )?profit.{0,30}(for the year|attributable to)|^net profit"), ("pbt", r"profit before tax")]
    for key, table in (("BS", BS), ("PL", PL)):
        for i in loc[key]:
            for lab, nums, line, own in lines_of(pages[i]):
                if len(nums) < 2:
                    continue
                if key == "BS" and re.search(r"^total|[ ]total$", own):
                    t.put("total_assets", nums, i + 1, line)
                    continue
                for f, pat in table:
                    if re.search(pat, own) and not re.search(r"brought forward", own):
                        if f == "net_income" and "attributable to the group" in lab:
                            o.rows.pop(("net_income", 0), None)
                            o.rows.pop(("net_income", 1), None)
                        t.put(f, nums, i + 1, line)
                        break
    sec, main = "o", t.scale
    t.scale = UNITS[detect_unit("\n".join(pages[i] for i in loc["CF"])) or o.unit]          # some banks print the cash flow statement in another unit
    for i in loc["CF"]:
        sec = _cf(lines_of(pages[i]), t, i + 1, sec)
    t.scale = main
    g = o.get

    def setv(f, i, v, line, like):
        o.rows[(f, i)] = {"value": round(v, 4), "page": o.rows[(like, i)]["page"], "line": line}
    for i in (0, 1):
        if None not in (g("_cap", i), g("_res", i)):
            eq = g("_cap", i) + g("_res", i)
            setv("equity", i, eq, "capital + reserves and surplus", "_res")
            setv("total_equity_gross", i, eq + (g("_mi", i) or 0), "capital + reserves" + (" + minority interest" if g("_mi", i) else ""), "_res")
            setv("capital_stock", i, g("_cap", i), "capital", "_cap")
        if None not in (g("total_assets", i), g("total_equity_gross", i)):
            setv("total_liab", i, g("total_assets", i) - g("total_equity_gross", i), "total assets - equity", "total_assets")
        if None not in (g("interest_income", i), g("non_interest_income", i)):
            setv("revenue", i, g("interest_income", i) + g("non_interest_income", i), "interest earned + other income", "interest_income")
        if None not in (g("interest_income", i), g("interest_expended", i)):
            setv("net_interest_income", i, g("interest_income", i) - g("interest_expended", i), "interest earned - interest expended", "interest_income")
            setv("interest", i, g("interest_expended", i), "interest expended", "interest_expended")
        if g("borrowings_fin", i) is not None:
            setv("total_debt", i, g("borrowings_fin", i), "borrowings (deposits are not counted as debt)", "borrowings_fin")
        if None not in (g("_c1", i), g("_c2", i)):
            setv("cash", i, g("_c1", i) + g("_c2", i), "cash and RBI balances + balances with banks", "_c1")
        if g("cfo", i) is not None and g("cff", i) is not None and g("dividends", i) is None:
            pass
        parts = [g(f, i) for f in ("_cap", "_res", "deposits", "borrowings_fin")]
        if g("total_assets", i) is not None and None not in parts:
            share = sum(parts) / g("total_assets", i)
            o.checks.append({"check": f"{o.years[i]}: capital, reserves, deposits and borrowings fit inside the balance sheet", "ok": 0.75 <= share <= 1.0, "hard": True,
                             "detail": f"{share:.0%} of total assets"})
        if None not in (g("revenue", i), g("interest_expended", i), g("operating_expenses_fin", i), g("net_income", i)):
            left = g("revenue", i) - g("interest_expended", i) - g("operating_expenses_fin", i) - (g("_prov", i) or 0)
            ok = abs(left - g("net_income", i)) <= 0.08 * abs(g("net_income", i)) + 1 if g("_prov", i) is not None else left >= g("net_income", i) - 1
            o.checks.append({"check": f"{o.years[i]}: income less costs gives the profit", "ok": ok, "hard": True, "detail": f"{left:,.0f} against {g('net_income', i):,.0f}"})
    if None not in (g("cfo"), g("cfi"), g("cff"), g("cash"), g("cash", 1)):
        move, net = g("cash") - g("cash", 1), g("cfo") + g("cfi") + g("cff")
        size = max(abs(g("cfo")), abs(g("cfi")), abs(g("cff")), abs(move), 1)
        o.checks.append({"check": f"{o.years[0]}: cash flows explain the change in cash", "ok": abs(move - net) <= 0.25 * size, "hard": True,
                         "detail": f"net flow {net:,.0f}, change in cash {move:,.0f}"})
    for m in [x for x in MUST if x != "pbt"]:
        if (m, 0) not in o.rows:
            o.problems.append(f"Not found: {m.replace('_', ' ')}")


class _Take:
    """Collects figures: first match wins unless add=True (then rows are summed)."""

    def __init__(self, out: Parsed, scale: float):
        self.out, self.scale = out, scale

    def put(self, f, nums, page, line, add=False, sign=None, raw=False):
        cur, pri = nums[-2], nums[-1]
        for i, v in enumerate((cur, pri)):
            if v is None:
                continue
            v = v if raw else v * self.scale
            if sign == "neg":
                v = -abs(v)
            k = (f, i)
            if k in self.out.rows:
                if add:
                    r = self.out.rows[k]
                    r["value"], r["line"] = round(r["value"] + v, 6), (r["line"] + " + " + line)[:400]
            else:
                self.out.rows[k] = {"value": round(v, 6), "page": page, "line": line}


def _pl(rows, t: _Take, page):
    owners, pat_seen = True, ("_pat", 0) in t.out.rows
    pat_part = False
    parts: list | None = None                      # lines under a "Revenue from operations" heading whose total is printed without a label
    for lab, nums, line, own in rows:
        if len(nums) < 2 and re.search(r"^revenue from operations?$", own):
            parts = [0.0, 0.0]
        elif parts is not None and len(nums) >= 2 and None not in nums[-2:]:
            a, b = nums[-2:]
            if parts[0] and abs(parts[0] - a) <= 0.02 and abs(parts[1] - b) <= 0.02:
                t.put("revenue", nums, page, "Revenue from operations (total of the lines above) " + line)
                parts = None
                continue
            if re.search(r"^total income", own) and ("revenue", 0) not in t.out.rows and ("other_income", 0) in t.out.rows:
                o0, o1 = (t.out.rows.get(("other_income", k), {}).get("value", 0.0) / t.scale for k in (0, 1))
                if parts[0] and abs(parts[0] + o0 - a) <= 0.05 and abs(parts[1] + o1 - b) <= 0.05:      # one line of revenue, then other income, then the total
                    t.put("revenue", parts, page, "Revenue from operations (the lines under that heading)")
                parts = None
            elif re.search(r"^other income", own):
                pass
            elif re.search(r"^total", own):
                parts = None
            else:
                parts = [parts[0] + a, parts[1] + b]
        if len(nums) < 2:
            if re.search(r"attributable to", lab):
                owners = "comprehensive" not in lab
            continue
        is_ = lambda p: re.search(p, lab)  # noqa: E731,B023
        own_is = lambda p: re.search(p, own)  # noqa: E731,B023
        if pat_seen and None not in nums[-2:] and not is_(r"per (equity )?share|earnings"):
            mi = is_(r"non-? ?controlling|minority")
            if mi or is_(r"owners|equity holders|shareholders? of|equity shareholders|parent|of the company"):
                t.out.shares_of.append((not mi, nums[-2] * t.scale, nums[-1] * t.scale, page, line))
        if own_is(r"^(total )?revenue from operations?( |$)") and "gross" not in own:
            t.put("revenue", nums, page, line)
        elif own_is(r"^total revenue from operations"):
            t.put("revenue", nums, page, line)
        elif own_is(r"^interest income"):
            t.put("interest_income", nums, page, line)
        elif is_(r"impairment (on|of) financial|impairment loss"):
            t.put("provisions_credit", nums, page, line)
        elif own_is(r"^total income"):
            t.put("_total_income", nums, page, line)
        elif own_is(r"^other income"):
            t.put("other_income", nums, page, line)
        elif own_is(r"^total expenses?|^total expenditure"):
            t.put("total_expenses", nums, page, line)
        elif is_(r"cost of (raw )?materials?|cost of raw and|raw materials? (and components )?consumed|^cost of goods|fuel cost|^fuel\b") and not is_(r"total"):
            t.put("_materials", nums, page, line, add=True)
        elif is_(r"purchases? of (stock|traded|products|finished|power)|^purchase of energy|electricity purchased"):
            t.put("_materials", nums, page, line, add=True)
        elif is_(r"changes? in inventor|\(increase\).{0,30}inventor"):
            t.put("_materials", nums, page, line, add=True)
        elif is_(r"employee (benefits?|costs?)"):
            t.put("employee_cost", nums, page, line)
        elif own_is(r"^(finance|interest) (costs?|expenses?)"):
            t.put("interest", nums, page, line)
        elif is_(r"depreciation") and not is_(r"profit|before|ebitda|earnings"):
            t.put("da", nums, page, line)
        elif own_is(r"^amortisation( expenses?)?$"):
            t.put("da", nums, page, line, add=True)
        elif own_is(r"^other expenses?|^other operating expenses?"):
            t.put("_other_exp", nums, page, line)
        elif is_(r"power and fuel|freight|excise duty"):
            t.put("_named_exp", nums, page, line, add=True)
        elif own_is(r"^exceptional (items?|\(?loss|\(?gain)") or (is_(r"^exceptional items?") and not is_(r"before|after")):
            t.put("unusual_items", nums, page, line)
        elif is_(r"profit.{0,14} before.{0,60}tax") and not is_(r"before (exceptional|share)|exceptional items?,? (and )?tax|and exceptional|before tax and|regulatory|discontinu"):
            t.out.rows.pop(("pbt", 0), None)
            t.out.rows.pop(("pbt", 1), None)
            t.put("pbt", nums, page, line)
        elif is_(r"profit.{0,20} before share.{0,80}tax|profit.{0,20} before tax and (share|regulatory)|profit.{0,20} before tax.{0,30}regulatory"):
            t.put("_pbt_jv", nums, page, line)
        elif is_(r"^total tax|^tax expenses?$|^total tax expenses?") or own_is(r"^total tax"):
            t.put("tax", nums, page, line)
        elif own_is(r"^profit for the (year|period) attributable to (the )?(owners|equity|shareholders)"):
            t.put("net_income", nums, page, line)
        elif own_is(r"^profit for the (year|period) before non-?controlling"):
            t.put("_pat", nums, page, line)
            pat_seen = True
        elif own_is(r"^(net )?profit\s*/?\s*\(?(loss)?\)?\s*(for|after)\b|^profit after tax") and not own_is(r"attribut|before") and (
                not pat_seen or (pat_part and not own_is(r"(?<!and )(?<!& )discontinu|from continuing operations?$"))):
            if pat_seen:
                for k in (0, 1):
                    t.out.rows.pop(("_pat", k), None)
                    t.out.rows.pop(("net_income", k), None)
            t.put("_pat", nums, page, line)
            pat_seen, pat_part = True, own_is(r"continuing") and not own_is(r"discontinu")
        elif pat_seen and owners and ("net_income", 0) not in t.out.rows and is_(r"owners|equity holders|shareholders? of|equity shareholders|parent") and not is_(r"non-?controlling|comprehensive|per (equity )?share"):
            t.put("net_income", nums, page, line)
        elif own_is(r"^(earnings per.{0,60})?(basic|basic and diluted|basic & diluted)\b|basic (and diluted )?(earnings|eps)") and max(abs(x or 0) for x in nums[-2:]) < 50000:
            t.put("_eps", nums, page, line, raw=True)
        elif is_(r"weighted average number of equity shares") and max(nums[-2:]) > 1e6:
            t.put("shares", nums, page, line, raw=True)
        elif is_(r"attributable to non-?controlling|non-?controlling interests?|minority interest") and pat_seen and owners:
            t.put("_nci", nums, page, line)
    txt = " ".join(r[2] for r in rows).lower()
    m = re.search(r"(?:face|nominal|par) value[^0-9]{0,40}?(\d{1,3})(?:\.00)?(?!\d|,)", txt) or re.search(r"(?:equity )?shares? of (?:rs\.?|inr)?\s?(\d{1,3})(?:\.00)?\s?/?-? each", txt)
    if m and int(m.group(1)) in (1, 2, 5, 10, 100):
        for i in (0, 1):
            t.out.rows[("_fv", i)] = {"value": float(m.group(1)), "page": page, "line": m.group(0)}


SECTIONS = [("nca", r"^non-? ?current assets"), ("ca", r"^current assets"), ("ncl", r"^non-? ?current liabilities"), ("cl", r"^current liabilities"),
            ("eq", r"^equity$|^equity and liabilities|^\(?1?\)?\s?equity")]


_THIRD = re.compile(r"(0?1(st)?[ ./-]{1,3}(april|apr|0?4)[ ,./-]{1,3}(20\d\d|2\d))|(april|apr)[ .]{0,2}0?1(st)?,? ?20\d\d", re.I)


def _two_years(rows, text):
    """A restated balance sheet prints a third column (the opening balance sheet of the year before). Keep the two year-ends."""
    n3 = sum(len(n) in (3, 4) for _, n, _, _ in rows)
    n2 = sum(len(n) == 2 for _, n, _, _ in rows)
    top = clean(text)[:2500]
    if n3 < 8 or n3 < 2 * n2 or not (_THIRD.search(top) or len(set(re.findall(r"20[12]\d", top))) >= 3):
        return rows
    out = []
    for a, n, c, d in rows:
        if len(n) == 4 and n[0] is not None and abs(n[0]) < 100:      # note number such as 3.1, then three amounts
            n = n[1:]
        out.append((a, n[:2] if len(n) == 3 else [] if len(n) == 2 else n, c, d))     # two numbers in a three-column page are ambiguous: left out
    return out


def _bs(rows, t: _Take, page, sec):
    tp, flat = False, []
    for lab, nums, line, own in rows:      # 'amount, subtotal, amount, subtotal' layout: split into the line and its subtotal
        if len(nums) == 4 and None not in nums and abs(nums[1]) > abs(nums[0]) and abs(nums[3]) > abs(nums[2]):
            flat += [(lab, [nums[0], nums[2]], line, own), ("", [nums[1], nums[3]], "subtotal", "")]
        else:
            flat.append((lab, nums, line, own))
    for lab, nums, line, own in flat:
        base = own if own else lab
        if re.search(r"trade payables?", lab) and len(nums) < 2:
            tp = True
        elif len(nums) >= 2 and not re.search(r"micro|small|others?$|other than|creditors|enterprises", lab):
            tp = False
        if len(nums) < 2:
            for s, p in SECTIONS:
                if re.search(p, base) and "total" not in base:
                    sec = s
            continue
        is_ = lambda p: re.search(p, lab)  # noqa: E731,B023
        own_is = lambda p: re.search(p, base)  # noqa: E731,B023
        if own_is(r"^total[ -]{1,4}assets") or is_(r"^total[ -]{1,4}assets"):
            t.put("total_assets", nums, page, line)
        elif is_(r"total non-? ?current assets"):
            t.put("_nca", nums, page, line)
        elif is_(r"total current assets"):
            t.put("current_assets", nums, page, line)
        elif is_(r"total non-? ?current liabilities"):
            t.put("_ncl", nums, page, line)
        elif is_(r"total current liabilities"):
            t.put("current_liab", nums, page, line)
        elif own_is(r"^total[ -]{1,4}equity (and|&) liabilities|^total liabilities and equity"):
            t.put("_tel", nums, page, line)
            sec = "end"
        elif own_is(r"^total liabilities"):
            t.put("total_liab", nums, page, line)
        elif own_is(r"^total equity$|^total equity\b(?! (and|&|attrib))"):
            t.put("total_equity_gross", nums, page, line)
        elif is_(r"attributable to.{0,40}(owners|equity holders|shareholders|parent|company)|^equity attributable|^total equity attributable"):
            t.put("equity", nums, page, line)
        elif own_is(r"^non-? ?controlling interests?"):
            t.put("_nci_bs", nums, page, line)
        elif own_is(r"^(equity )?share capital"):
            t.put("capital_stock", nums, page, line)
        elif own_is(r"^other equity|^reserves and surplus"):
            t.put("_other_equity", nums, page, line)
        elif own_is(r"^property,? plant (and|&) equip"):
            t.put("_ppe", nums, page, line)
        elif is_(r"capital work-? ?in-? ?progress"):
            t.put("cwip", nums, page, line)
        elif own_is(r"^rights?-? ?of-? ?use"):
            t.put("_rou", nums, page, line)
        elif own_is(r"^goodwill"):
            t.put("goodwill", nums, page, line)
        elif own_is(r"^(other )?intangible assets$|^other intangible"):
            t.put("intangibles", nums, page, line)
        elif own_is(r"^inventories"):
            t.put("inventory", nums, page, line)
        elif (is_(r"trade receivables?") and sec != "nca" and "unbilled" not in base) or (own_is(r"^billed") and sec == "ca"):
            t.put("receivables", nums, page, line, add=True)
        elif own_is(r"^cash (and|&) cash equivalents?"):
            t.put("cash", nums, page, line)
        elif is_(r"bank balances? other|other bank balances|other balances? with banks|bank balances? \(other"):
            t.put("_bank", nums, page, line)
        elif own_is(r"^(current )?investments?$|^investments? in|^non-? ?current investments|^current investments|^investments? accounted|^other investments|^equity accounted"):
            t.put("_inv_c" if sec == "ca" or own_is(r"^current inv") else "_inv_nc", nums, page, line, add=True)
        elif own_is(r"^other current assets"):
            t.put("other_ca", nums, page, line)
        elif own_is(r"^loans$|^loans and advances|^loan portfolio|^loans \(") and t.out.kind == "nbfc":
            t.put("advances", nums, page, line)
        elif own_is(r"^(debt securities|subordinated (liabilities|debt)|deposits|borrowings \(other than)") and t.out.kind == "nbfc":
            t.put("_fin_debt", nums, page, line, add=True)
            if own_is(r"^deposits"):
                t.put("deposits", nums, page, line)
        elif own_is(r"^(long-? ?term |short-? ?term |non-? ?current |current )?borrowings?"):
            t.put("current_debt" if sec == "cl" or own_is(r"^short|^current b") else "lt_debt", nums, page, line)
        elif own_is(r"^loans from banks|^deferred payment obligations"):
            t.put("current_debt" if sec == "cl" else "lt_debt", nums, page, line, add=True)
        elif own_is(r"^current maturities of long"):
            t.put("current_debt", nums, page, line, add=True)
        elif own_is(r"^lease liabilit"):
            t.put("_lease", nums, page, line, add=True)
        elif sec == "cl" and (is_(r"trade payables?") or is_(r"micro|small enterprises|creditors other|other than micro") or (tp and not t.out.rows.get(("_tp2", 0)) and own_is(r"^(due to )?others?$|^total outstanding"))) and not is_(r"^total current"):
            t.put("payables", nums, page, line, add=True)
            if is_(r"other than|creditors|others?$"):
                t.out.rows[("_tp2", 0)] = {"value": 1.0, "page": page, "line": ""}
        elif not re.search(r"[a-z]", base):      # a bare subtotal
            key = {"ca": "current_assets", "cl": "current_liab", "nca": "_nca", "ncl": "_ncl", "eq": "total_equity_gross"}.get(sec)
            if key:
                for i in (0, 1):                  # the last bare subtotal of a section is the section total
                    t.out.rows.pop((key + "_bare", i), None)
                t.put(key + "_bare", nums, page, "subtotal")
    return sec


def _cf(rows, t: _Take, page, sec):
    for lab, nums, line, own in rows:
        if len(nums) < 2:
            if re.search(r"financing activities", lab):
                sec = "f"
            elif re.search(r"invest(ing|ment) activities", lab):
                sec = "i"
            elif re.search(r"operating activities", lab):
                sec = "o"
            continue
        is_ = lambda p: re.search(p, lab)  # noqa: E731,B023
        if is_(r"net cash.{0,70}operating activities|^(net )?cash (flows? )?(from|generated from|used in).{0,20} operating activities|net cash.{0,30}operations") and not is_(r"before"):
            if lab.startswith("net cash"):          # 'cash generated from operations' is before tax: the net line wins
                t.out.rows.pop(("cfo", 0), None)
                t.out.rows.pop(("cfo", 1), None)
            t.put("cfo", nums, page, line)
            sec = "i" if sec == "o" else sec
        elif is_(r"net cash.{0,70}invest(ing|ment) activities|^(net )?cash (flows? )?(from|used in).{0,24}investing activities"):
            t.put("cfi", nums, page, line)
            sec = "f"
        elif is_(r"net cash.{0,70}financing activities|^(net )?cash (flows? )?(from|used in).{0,24}financing activities"):
            t.put("cff", nums, page, line)
        elif is_(r"(purchase|payments?|expenditure|acquisition|additions?|capital expenditure).{0,50}(property|plant|fixed assets|capital|tangible)") and sec == "i" and (is_(r"^\(?acquisition\)?") or not is_(
                r"proceeds|sale of|subsidiar|before|work-in-progress.{0,10}written|non-controlling|business")):
            t.put("capex", nums, page, line, sign="neg", add=True)
        elif is_(r"dividends?.{0,40}paid|payment of.{0,20}dividend|^dividends? ") and (sec == "f") and not is_(r"received|income|preference"):
            t.put("dividends", nums, page, line, add=True, sign="neg")
        elif is_(r"(finance costs?|interest).{0,30}paid|payment of (interest|finance)|^interest and finance|^finance costs?$|^interest expense") and sec == "f" and not is_(r"lease"):
            t.put("interest_paid", nums, page, line, sign="neg")
        elif is_(r"repayments?.{0,30}(long|non-? ?current|term).{0,12}borrow|^repayments? of (borrowings|non|long|term)|(long|non-? ?current).{0,10}borrowings? repaid") and not is_(r"short|proceeds"):
            t.put("debt_repaid", nums, page, line, sign="neg")
        elif is_(r"proceeds.{0,12}from (the )?(issue|issuance|allotment|shares).{0,50}(share|equity|capital)|^proceeds from issue of shares|issue of equity shares|share premium received") and not is_(
                r"non-? ?controlling|subsidiar|preference|debenture|bond"):
            t.put("equity_issued", nums, page, line, add=True)
        elif is_(r"(profit|gain|loss).{0,30}(sale|disposal).{0,40}(property|plant|fixed assets|ppe)") and sec == "o":
            t.put("gain_sale_adj", nums, page, line)
        elif sec == "o" and is_(r"^(net )?profit.{0,20}before.{0,40}tax") and not is_(r"working capital"):
            t.put("_pbt_cf", nums, page, line)
        elif is_(r"net.{0,6}(increase|decrease|\(decrease).{0,30}cash"):
            t.put("_net_inc", nums, page, line)
        elif is_(r"cash (and|&) cash equivalents.{0,20}(beginning|opening)|^opening"):
            t.put("_cash_open", nums, page, line)
    return sec


def parse(pages: list[str], use_pages: dict | None = None) -> Parsed:
    out = Parsed()
    loc = use_pages or find_pages(pages)
    if not loc:
        if sum(len(p) for p in pages) < 400 * max(len(pages), 1) * 0.2:
            out.problems.append("The PDF has no readable text (it is probably scanned pictures).")
        else:
            out.problems.append("The consolidated balance sheet, profit and loss and cash flow pages were not all found.")
        return out
    out.pages = {k: [i + 1 for i in v] for k, v in loc.items()}
    out.basis = "consolidated" if any("consolidated" in clean(pages[i]).lower() for v in (loc["BS"], loc["PL"]) for i in v) else "standalone"
    joined = {k: "\n".join(pages[i] for i in v) for k, v in loc.items()}
    out.unit = detect_unit(joined["PL"]) or detect_unit(joined["BS"]) or detect_unit(joined["CF"]) or detect_unit(" ".join(pages[max(0, loc["BS"][0] - 2):loc["CF"][-1] + 2]))
    if not out.unit:
        out.problems.append("The unit (crore, million or lakh) is not stated on the statement pages.")
        return out
    out.years = detect_years(joined["BS"]) if len(detect_years(joined["BS"])) == 2 else detect_years(joined["PL"])
    if len(out.years) != 2:
        out.problems.append("The two year-end dates were not found.")
        return out
    t = _Take(out, UNITS[out.unit])
    lowb, lowp = re.sub(r"\s+", " ", clean(joined["BS"]).lower()), re.sub(r"\s+", " ", clean(joined["PL"]).lower())
    if "interest earned" in lowp and "interest expended" in lowp and "deposits" in lowb:
        out.kind = "bank"
        _bank(pages, loc, t, out)
        return out
    if "total current assets" not in lowb and re.search(r"interest income", lowp) and re.search(r"impairment (on|of) financial|net loss on|fees and commission", lowp):
        out.kind = "nbfc"
    sec, wide = "nca", 0
    for i in loc["BS"]:
        rows = _two_years(lines_of(pages[i]), pages[i])
        wide += sum(len(n) >= 3 and None not in n[-3:] and abs(n[-3]) >= 100 and 0.1 < (abs(n[-3]) + 1) / (abs(n[-1]) + 1) < 10 for _, n, _, _ in rows)
        sec = _bs(rows, t, i + 1, sec)
    if wide >= 5:
        out.problems.append("The balance sheet prints more than two year-ends and the columns could not be told apart.")
    for i in loc["PL"]:
        _pl(lines_of(pages[i]), t, i + 1)
    sec = "o"
    for i in loc["CF"]:
        sec = _cf(lines_of(pages[i]), t, i + 1, sec)
    _finish(out)
    return out


def _finish(o: Parsed):
    g = o.get

    def setv(f, i, v, line, like):
        if v is not None:
            o.rows[(f, i)] = {"value": round(v, 4), "page": o.rows[(like, i)]["page"] if (like, i) in o.rows else 0, "line": line}

    for i in (0, 1):
        # balance sheet
        ta, tel = g("total_assets", i), g("_tel", i)
        if ta and tel and ta * 1.0005 < tel < ta * 1.2:      # a first 'total assets' line printed before regulatory or held-for-sale balances
            o.rows[("total_assets", i)] = {**o.rows[("_tel", i)], "line": "total equity and liabilities (the balance sheet total)"}
        for f in ("current_assets", "current_liab", "_nca", "_ncl", "total_equity_gross"):
            if g(f, i) is None and g(f + "_bare", i) is not None:
                o.rows[(f, i)] = o.rows[(f + "_bare", i)]
        if g("current_assets", i) is None and None not in (g("total_assets", i), g("_nca", i)):
            setv("current_assets", i, g("total_assets", i) - g("_nca", i), "total assets - non-current assets", "total_assets")
        if g("equity", i) is None and None not in (g("capital_stock", i), g("_other_equity", i)):
            setv("equity", i, g("capital_stock", i) + g("_other_equity", i), "share capital + other equity", "capital_stock")
        if g("total_equity_gross", i) is None and g("equity", i) is not None:
            setv("total_equity_gross", i, g("equity", i) + (g("_nci_bs", i) or 0), "equity + non-controlling interests", "equity")
        if g("equity", i) is None and g("total_equity_gross", i) is not None:
            setv("equity", i, g("total_equity_gross", i) - (g("_nci_bs", i) or 0), "total equity - non-controlling interests", "total_equity_gross")
        if g("total_liab", i) is None and None not in (g("total_assets", i), g("total_equity_gross", i)):
            setv("total_liab", i, g("total_assets", i) - g("total_equity_gross", i), "total assets - total equity", "total_assets")
        if g("current_liab", i) is None and None not in (g("total_liab", i), g("_ncl", i)):
            setv("current_liab", i, g("total_liab", i) - g("_ncl", i), "total liabilities - non-current liabilities", "total_assets")
        if g("_ppe", i) is not None:
            setv("net_ppe", i, g("_ppe", i) + (g("cwip", i) or 0) + (g("_rou", i) or 0), "PPE + capital work-in-progress + right-of-use assets", "_ppe")
        if g("_inv_c", i) is not None or g("_bank", i) is not None:
            like = "_inv_c" if g("_inv_c", i) is not None else "_bank"
            setv("st_investments", i, (g("_inv_c", i) or 0) + (g("_bank", i) or 0), "current investments + other bank balances", like)
        setv("securities", i, g("_inv_nc", i), "non-current investments", "_inv_nc")
        if any(g(f, i) is not None for f in ("lt_debt", "current_debt", "_lease")):
            like = next(f for f in ("lt_debt", "current_debt", "_lease") if g(f, i) is not None)
            setv("total_debt", i, (g("lt_debt", i) or 0) + (g("current_debt", i) or 0) + (g("_lease", i) or 0), "borrowings + lease liabilities", like)
        elif g("total_assets", i) is not None:
            setv("total_debt", i, 0.0, "no borrowings or lease line on the balance sheet", "total_assets")
        if o.kind == "nbfc":
            setv("total_debt", i, (g("_fin_debt", i) or 0) + (g("lt_debt", i) or 0) + (g("current_debt", i) or 0) + (g("_lease", i) or 0),
                 "debt securities + borrowings + deposits + subordinated debt + leases", "total_assets")
            setv("borrowings_fin", i, (g("total_debt", i) or 0) - (g("deposits", i) or 0), "debt other than deposits", "total_assets")
            setv("investment_assets", i, g("_inv_nc", i) if g("_inv_nc", i) is not None else g("_inv_c", i), "investments", "total_assets")
            for f in ("lt_debt", "current_debt", "st_investments", "current_liab", "current_assets"):
                o.rows.pop((f, i), None)
        if g("_lease", i) is not None:
            setv("lease_liabilities", i, g("_lease", i), "lease liabilities", "_lease")
        # profit and loss
        ti, oi, rv = g("_total_income", i), g("other_income", i), g("revenue", i)
        if None not in (ti, oi, rv) and rv > 0 and 0.5 * rv < ti - oi < 0.985 * rv and abs(oi) < 0.5 * ti:
            setv("revenue", i, ti - oi, "total income - other income (the revenue line is printed before taxes on sales)", "_total_income")
        # a services business buys in little: a few per cent of sales is not its cost of sales, so gross margin is left out
        if g("_materials", i) is not None and g("revenue", i) and g("_materials", i) < 0.12 * g("revenue", i):
            o.rows.pop(("_materials", i))
        setv("cogs", i, g("_materials", i), o.rows[("_materials", i)]["line"] if ("_materials", i) in o.rows else "", "_materials")
        if g("pbt", i) is None and g("_pbt_jv", i) is not None:
            o.rows[("pbt", i)] = o.rows[("_pbt_jv", i)]
        if g("pbt", i) is None and g("_pbt_cf", i) is not None:
            o.rows[("pbt", i)] = o.rows[("_pbt_cf", i)]
        if g("pbt", i) is not None and g("_pat", i) is not None:
            if g("tax", i) is None:
                setv("tax", i, g("pbt", i) - g("_pat", i), "profit before tax - profit for the year", "pbt")
        pat = g("_pat", i)
        if pat is not None and o.shares_of:          # the owners' line must add up to the profit for the year with a minority line, or equal it
            minor = [x[1 + i] for x in o.shares_of if not x[0]] + [0.0]
            fits = [x for x in o.shares_of if x[0] and any(abs(x[1 + i] + m - pat) <= max(0.004 * abs(pat), 0.06) for m in minor)]
            now = g("net_income", i)
            if fits and (now is None or not any(abs(now - x[1 + i]) < 0.01 for x in fits)):
                o.rows[("net_income", i)] = {"value": round(fits[0][1 + i], 6), "page": fits[0][3], "line": fits[0][4]}
            elif not fits and now is not None and abs(now - pat) > 0.15 * abs(pat) and not any(minor):
                setv("net_income", i, pat, "profit for the year", "_pat")
        ni, pat = g("net_income", i), g("_pat", i)
        if pat is not None and (ni is None or abs(ni) > abs(pat) * 1.6 + 1):
            setv("net_income", i, pat - (g("_nci", i) or 0), "profit for the year" + (" less non-controlling interests" if g("_nci", i) else ""), "_pat")
        te = g("total_expenses", i)
        if te is not None and None not in (g("da", i), g("interest", i)):
            core = te - (g("cogs", i) or 0) - g("da", i) - g("interest", i)
            setv("sga", i, core, "total expenses - materials - depreciation - finance costs (Ind AS nature-of-expense proxy)", "total_expenses")
            if g("revenue", i) is not None:
                setv("operating_income", i, g("revenue", i) - (g("cogs", i) or 0) - core - g("da", i), "revenue - operating expenses - depreciation", "revenue")
        if o.kind == "nbfc":
            if g("interest", i) is not None and g("interest_income", i) is not None:
                setv("interest_expended", i, g("interest", i), "finance costs", "interest")
                setv("net_interest_income", i, g("interest_income", i) - g("interest", i), "interest income - finance costs", "interest_income")
                if g("_total_income", i) is not None:
                    setv("non_interest_income", i, g("_total_income", i) - g("interest_income", i), "total income - interest income", "interest_income")
                if te is not None:
                    setv("operating_expenses_fin", i, te - g("interest", i) - (g("provisions_credit", i) or 0), "total expenses - finance costs - impairment", "total_expenses")
            for f in ("cogs", "sga", "operating_income"):
                o.rows.pop((f, i), None)
        if g("unusual_items", i) and None not in (g("revenue", i), te, g("pbt", i)):      # printed without a sign: use the one that bridges to profit
            base, x = g("revenue", i) + (g("other_income", i) or 0) - te, g("unusual_items", i)
            if abs(base - x - g("pbt", i)) < abs(base + x - g("pbt", i)):
                o.rows[("unusual_items", i)]["value"] = -x
        if g("unusual_items", i) is None and g("pbt", i) is not None:
            setv("unusual_items", i, 0.0, "no exceptional items line on the statement", "pbt")
        if g("dividends", i) is None and g("cff", i) is not None:
            setv("dividends", i, 0.0, "no dividend line in the cash flow statement", "cff")
        if g("equity_issued", i) is None and g("cff", i) is not None:
            setv("equity_issued", i, 0.0, "no share issue line in the cash flow statement", "cff")
        fv, cap = g("_fv", i), g("capital_stock", i)
        if fv and cap:
            o.rows[("shares", i)] = {"value": round(cap * 1e7 / fv), "page": o.rows[("capital_stock", i)]["page"], "line": f"share capital / face value Rs {fv:g}"}
        eps, ni = g("_eps", i), g("net_income", i)
        est = ni * 1e7 / eps if eps and ni else None
        if est and est > 1e5 and (g("shares", i) is None or not 0.8 < g("shares", i) / est < 1.25):       # weighted average, from the company's own EPS
            o.rows[("shares", i)] = {"value": round(est), "page": o.rows[("_eps", i)]["page"], "line": f"owners' profit / basic EPS Rs {eps:g} (weighted average shares)"}
    eps, ni = g("_eps"), g("net_income")
    if eps and ni and abs(eps) > 0.2:          # a wrong unit makes the number of shares impossible
        n = abs(ni * 1e7 / eps)
        o.checks.append({"check": f"{o.years[0]}: the unit fits the earnings per share", "ok": 4e5 < n < 3e11, "hard": True, "detail": f"{n:,.0f} shares implied"})
    # identities
    def chk(name, hard, a, b, tol, detail=""):
        if a is None or b is None:
            return
        ok = abs(a - b) <= max(tol * max(abs(a), abs(b)), 0.06)
        o.checks.append({"check": name, "ok": ok, "hard": hard, "detail": detail or f"{a:,.2f} against {b:,.2f}"})

    for i, y in enumerate(o.years):
        tl = g("total_liab", i)
        if None not in (g("total_assets", i), g("total_equity_gross", i)):
            chk(f"{y}: equity is not larger than assets", True, 1.0, 1.0 if g("total_equity_gross", i) <= g("total_assets", i) else 0.0, 0.01)
        chk(f"{y}: assets = liabilities + equity", True, g("total_assets", i), None if tl is None or g("total_equity_gross", i) is None else tl + g("total_equity_gross", i), 0.0005)
        chk(f"{y}: balance sheet total agrees", True, g("total_assets", i), g("_tel", i), 0.0005)
        if None not in (g("_nca", i), g("current_assets", i)):
            chk(f"{y}: current + non-current assets = total", False, g("total_assets", i), g("_nca", i) + g("current_assets", i), 0.02)
        if None not in (g("revenue", i), g("total_expenses", i), g("pbt", i)):
            bridge = g("revenue", i) + (g("other_income", i) or 0) - g("total_expenses", i)
            chk(f"{y}: income - expenses = profit before tax", False, bridge + (g("unusual_items", i) or 0), g("pbt", i), 0.12)
        if None not in (g("pbt", i), g("tax", i), g("_pat", i)):      # soft: joint-venture profit can be added after tax
            chk(f"{y}: profit before tax - tax = profit", False, g("pbt", i) - g("tax", i), g("_pat", i), 0.06)
            below = abs(g("pbt", i) - g("tax", i) - g("_pat", i))
            if None not in (g("revenue", i), g("total_expenses", i)):
                base = g("revenue", i) + (g("other_income", i) or 0) - g("total_expenses", i)
                above = min(abs(base + k * (g("unusual_items", i) or 0) - g("pbt", i)) for k in (-1, 0, 1))
                big = 0.3 * max(abs(g("pbt", i)), abs(g("_pat", i)), 1)
                o.checks.append({"check": f"{y}: profit before tax fits the statement", "ok": not (below > big and above > big), "hard": True,
                                 "detail": f"off by {above:,.0f} from income less expenses and by {below:,.0f} from profit plus tax"})
        if None not in (g("net_income", i), g("_pat", i)):
            chk(f"{y}: owners' profit within total profit", True, 1.0, 1.0 if abs(g("net_income", i)) <= abs(g("_pat", i)) * 1.25 + 1 else 0.0, 0.01)
    if None not in (g("cfo"), g("cfi"), g("cff"), g("cash"), g("cash", 1)):
        move, net = g("cash") - g("cash", 1), g("cfo") + g("cfi") + g("cff")
        size = max(abs(g("cfo")), abs(g("cfi")), abs(g("cff")), 1)
        own = g("_net_inc")                 # the statement's own 'net increase in cash': overdrafts can make it differ from the balance sheet
        tied = abs(move - net) <= 0.25 * size or (own is not None and abs(own - net) <= max(0.02 * size, 0.5))
        op = g("_cash_open")
        shifted = op is not None and abs(op - g("cash")) <= 0.02 * max(abs(op), 1) < abs(move) and abs(net) > 0.03 * max(abs(op), 1)
        o.checks.append({"check": f"{o.years[0]}: the balance sheet columns are the right years", "ok": not shifted, "hard": True, "detail": ""})
        o.checks.append({"check": f"{o.years[0]}: cash flows explain the change in cash", "ok": tied, "hard": True,
                         "detail": f"net flow {net:,.2f}, change in cash {move:,.2f}; small gaps are exchange rates, overdrafts or acquired cash"})
    for m in MUST:
        if (m, 0) not in o.rows:
            o.problems.append(f"Not found: {m.replace('_', ' ')}")


PUBLIC_FIELDS = None      # set lazily from standardise.FIELDS plus the registry extras below
EXTRA = ("employee_cost", "cwip", "goodwill", "intangibles", "lease_liabilities", "interest_income", "non_interest_income", "interest_expended", "net_interest_income",
         "operating_expenses_fin", "provisions_credit", "advances", "deposits", "borrowings_fin", "investment_assets")


def audit_opinion(pages: list[str], before: int) -> tuple[str, int] | None:
    """(opinion, page) from the auditor's report on the consolidated accounts in the 30 pages before the balance sheet. Reading aid, not a ruling."""
    lo = max(0, before - 30)
    txt = [re.sub(r"\s+", " ", clean(p)).lower() for p in pages[lo:before]]
    start = next((k for k, x in enumerate(txt) if re.search(r"independent auditor'?s'? report", x[:1500]) and "consolidated" in x and "we have audited" in x
                  and not re.search(r"annexure", x[:250])), None)
    if start is None:
        return None
    body = " ".join(txt[start:])
    for pat, name in ((r"basis for qualified opinion", "qualified"), (r"basis for adverse opinion", "adverse"), (r"disclaimer of opinion", "disclaimer")):
        if re.search(pat, body):
            return name, lo + start + 1
    if not re.search(r"true and fair view", body):
        return None
    return ("unmodified with emphasis of matter" if re.search(r"emphasis of matters?\b", body) and not re.search(r"emphasis of matters? paragraph", body) else "unmodified"), lo + start + 1


def to_long(o: Parsed, ticker: str, company: str, doc: str) -> list[dict]:
    """Rows for company_filings / uploads. Internal helper fields (leading underscore) are dropped."""
    import standardise as S
    keep = set(S.FIELDS) | set(EXTRA)
    out = []
    for (f, i), r in sorted(o.rows.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        if f not in keep:
            continue
        fy = o.years[i]
        out.append({"company": company, "ticker": ticker, "fiscal_year": fy, "period_end": f"20{fy[2:]}-03-31", "field": f,
                    "value": repr(int(r["value"]) if f == "shares" else r["value"]), "unit": "count" if f == "shares" else "Rs crore",
                    "basis": o.basis, "accounting_standard": "Banking Regulation Act format" if o.kind == "bank" else "Ind AS", "source_document": doc, "page": f"PDF p.{r['page']}",
                    "note": f"{r['line']}"[:300]})
    return out


# ---------------------------------------------------------------------------
# Sector, read from the report
# ---------------------------------------------------------------------------
SECTOR_WORDS = {
    "power_utilities": r"megawatt|\bmw\b|power plant|thermal power|transmission line|\bdiscoms?\b|tariff order|generation capacity|\bcerc\b",
    "cement": r"\bcement\b|clinker|limestone|grinding unit",
    "pharma": r"pharmaceutical|\busfda\b|\bapis?\b|formulations|\banda\b|drug|clinical trial",
    "it_services": r"digital transformation|software|cloud services|\bit services\b|attrition|offshore|application development|saas",
    "automobile": r"vehicles?|automotive|\boems?\b|two-wheeler|tractors?|passenger car|auto components?",
    "metals_mining": r"\bsteel\b|alumin(i)?um|iron ore|\bcoal\b|mining|smelter|blast furnace|\bzinc\b|copper|coking",
    "oil_gas": r"refiner(y|ies)|crude oil|petroleum|natural gas|city gas|\blng\b|exploration and production|\bcng\b",
    "telecom": r"telecom|spectrum|subscribers|\barpu\b|mobile towers?|\b5g\b",
    "real_estate": r"residential projects?|real estate|square feet|\bsq\.? ?ft\b|\brera\b|launches|leasing portfolio|township",
    "infrastructure": r"order book|\bepc\b|highways?|\bnhai\b|construction|railway projects?|metro rail|hybrid annuity",
    "fmcg": r"consumer (goods|products)|packaged food|personal care|biscuits|\bfmcg\b|beverages|brands? portfolio|cigarettes|distribution reach|edible oil|dairy",
    "retail_discretionary": r"stores?|store count|retail (chain|space)|e-commerce|apparel|jewellery|restaurants?|footfalls?|fashion|quick commerce|food delivery",
    "electronics_mfg": r"printed circuit|\bpcba?\b|electronics manufacturing|\bems\b|semiconductor|wind turbine|\bodm\b",
}


NAME_WORDS = {             # used only when the report's words do not settle it
    "power_utilities": r"\b(power|electricity|hydro)\b(?!.*(financ|equip|system|transformer|control|industrial))", "pharma": r"pharma|laborator|\bdrugs?\b|life ?sciences?|biotech",
    "cement": r"\bcements?\b", "metals_mining": r"\bsteels?\b|alumin|\bispat\b|\bzinc\b|\bcopper\b|\bmining\b|\bminerals?\b|\biron\b|metals?\b|ferro",
    "it_services": r"software|infotech|infosystems|\bit services|datamatics", "real_estate": r"realt(y|ors)|properties|\bestates?\b|developers|housing develop",
    "infrastructure": r"infrastructure|infraproject|\binfra\b|construction|engineers india|road", "oil_gas": r"petroleum|\bpetro|\bgas\b|\boil\b|refiner",
    "automobile": r"motors?\b|automotive|\bauto\b|\btyres?\b|gears?\b", "telecom": r"telecom|communications?$", "fmcg": r"consumer|\bfoods?\b|beverages?|brewer|dairy|agro",
    "retail_discretionary": r"retail|fashion|jewell?er|\bhotels?\b|lifestyle|restaurants?"}


def name_sector(name: str) -> tuple[str | None, str]:
    """Registry sector from the company's own name, when exactly one fits."""
    hit = [k for k, v in NAME_WORDS.items() if re.search(v, name.lower())]
    return (hit[0], "the company's name; its report's words do not point to one sector") if len(hit) == 1 else (None, "the report's words do not point to one sector")


def sector_of(texts: list[str], o: Parsed, name: str = "") -> tuple[str | None, str]:
    """(registry sector or None, how). Banks and NBFCs from the format of the accounts; others from the words of the report."""
    if o.kind == "bank":
        return "banking", "its accounts are in the bank format"
    if o.kind == "nbfc":
        return "nbfc", "its accounts are in the NBFC format"
    blob = re.sub(r"\s+", " ", " ".join(texts[: max(60, len(texts) // 3)])).lower()
    n = max(len(blob), 1)
    hits = {k: len(re.findall(v, blob)) * 1e5 / n for k, v in SECTOR_WORDS.items()}
    nm = name.lower()
    for k, v in SECTOR_WORDS.items():
        if re.search(v, nm):
            hits[k] = hits[k] * 1.5 + 25
    if len(re.findall(r"wind turbine|\bwtgs?\b|solar modules?|solar cells?", blob)) * 1e5 / n > 12:      # makes power equipment, does not sell power
        return None, "it makes power equipment, which the sector list does not cover"
    top = sorted(hits.items(), key=lambda x: -x[1])
    if top[0][1] >= 12 and top[0][1] >= 1.35 * top[1][1]:
        return top[0][0], f"the words used in its report (strongest: {top[0][0].replace('_', ' ')})"
    return name_sector(name)
