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
from dataclasses import dataclass, field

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

    @property
    def ok(self) -> bool:
        return not self.problems and all((m, 0) in self.rows for m in MUST) and all(c["ok"] for c in self.checks if c["hard"])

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


def clean(t: str) -> str:
    for a, b in _FIX.items():
        t = t.replace(a, b)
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
    for raw in clean(text).split("\n"):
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
        while len(nums) > 2 and re.fullmatch(r"\(?\d{1,2}\)?", printed[0]):
            nums, printed = nums[1:], printed[1:]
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
    if big < 14:
        return {**s, "con": False}
    if re.search(r"total[ -]{1,4}equity (and|&) liabilities|total liabilities and equity", low) and ("total current liabilities" in low or "trade payables" in low or "borrowings" in low):
        s["BS"] = 3 + ("total assets" in low) + ("trade receivables" in low) + ("balance sheet" in low)
    if re.search(r"revenue from operations|total revenue|total income", low) and re.search(r"profit.{0,20} before.{0,100}tax", low) and re.search(
            r"total expen|employee benefit|cost of materials", low) and re.search(r"depreciation", low) and re.search(r"finance costs?|interest", low) and "operating activities" not in low:
        s["PL"] = 3 + bool(re.search(r"earnings? per", low)) + bool(re.search(r"statement of profit (and|&) loss", low)) + ("comprehensive income" in low)
    if re.search(r"operating activities", low) and re.search(r"(invest(ing|ment)|financing) activities|income tax(es)? (paid|\(paid)|direct taxes paid", low) and re.search(r"before tax|before working capital|working capital changes", low):
        s["CF"] = 3 + (len(re.findall(r"net cash", low)) >= 1) + bool(re.search(r"statement of cash ?flows?|cash ?flow statement", low))
    s["con"] = "consolidated" in low
    s["junk"] = bool(re.search(r"quarter ended|three months|unaudited|highlights|ratio analysis|standalone (balance|statement|financial)", low)) and not s["con"]
    return s


def find_pages(pages: list[str]) -> dict:
    sc = [_score_page(t) for t in pages]
    cand = {k: [i for i, s in enumerate(sc) if s[k] >= 3 and not s.get("junk")] for k in ("BS", "PL", "CF")}
    best, why = None, -1
    for b in cand["BS"]:
        for p in [x for x in cand["PL"] if -3 <= x - b <= 4]:
            for c in [x for x in cand["CF"] if 0 <= x - min(b, p) <= 9]:
                pts = sc[b]["BS"] + sc[p]["PL"] + sc[c]["CF"] + 4 * sc[b]["con"] + 4 * sc[p]["con"] + 2 * sc[c]["con"] - 0.2 * abs(c - b) + b / 1e4
                if pts > why:
                    best, why = (b, p, c), pts
    if not best:
        return {}
    b, p, c = best
    bs = [b - 1, b] if b > 0 and "total assets" not in clean(pages[b]).lower().split("equity and liabilities")[0] and re.search(
        r"total assets|current assets", clean(pages[b - 1]).lower()) and b - 1 not in (p, c) else [b]
    if "financing activities" not in clean(pages[c]).lower() and c + 1 < len(pages):
        cf = [c, c + 1]
    else:
        cf = [c, c + 1] if c + 1 < len(pages) and re.search(r"financing activities", clean(pages[c + 1]).lower()) and not re.search(
            r"(net cash|cash flows?)[^\n]{0,60}financing activities[^\n]*\d{2}", clean(pages[c]).lower()) else [c]
    pl = [p] if re.search(r"earnings? (\(.{0,10}\) )?per", clean(pages[p]).lower()) or p + 1 >= len(pages) or p + 1 in (b, c) else [p, p + 1]
    return {"BS": bs, "PL": pl, "CF": cf}


def detect_unit(text: str) -> str:
    low = clean(text).lower()
    for u, pat in (("crore", r"\bcrores?\b|\bcr\.?\)|in cr\b"), ("million", r"\bmillions?\b|\bmn\b"), ("lakh", r"\blakhs?\b|\blacs?\b"), ("billion", r"\bbillions?\b")):
        if re.search(pat, low):
            return u
    return ""


def detect_years(text: str) -> list[str]:
    ys = [int(y) for y in re.findall(r"(?:31(?:st)? ?march,? ?|march ?31(?:st)?,? ?|31[./-]0?3[./-]|31-mar-)\s*(20\d\d)", re.sub(r"\s+", " ", clean(text)).lower())]
    ys = list(dict.fromkeys(ys))[:2]
    return [f"FY{y % 100:02d}" for y in sorted(ys, reverse=True)]


# ---------------------------------------------------------------------------
# Statements
# ---------------------------------------------------------------------------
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
    for lab, nums, line, own in rows:
        if len(nums) < 2:
            if re.search(r"attributable to", lab):
                owners = "comprehensive" not in lab
            continue
        is_ = lambda p: re.search(p, lab)  # noqa: E731,B023
        own_is = lambda p: re.search(p, own)  # noqa: E731,B023
        if own_is(r"^(total )?revenue from operations") and "gross" not in own:
            t.put("revenue", nums, page, line)
        elif own_is(r"^total revenue from operations"):
            t.put("revenue", nums, page, line)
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
        elif is_(r"profit.{0,14} before.{0,60}tax") and not is_(r"before (exceptional|share)|exceptional items?,? (and )?tax|and exceptional|before tax and|regulatory"):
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
        elif own_is(r"^(net )?profit\s*/?\s*\(?(loss)?\)?\s*(for|after)\b|^profit after tax") and not own_is(r"attribut|before") and not pat_seen:
            t.put("_pat", nums, page, line)
            pat_seen = True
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
    sec = "nca"
    for i in loc["BS"]:
        sec = _bs(lines_of(pages[i]), t, i + 1, sec)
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
        if g("_lease", i) is not None:
            setv("lease_liabilities", i, g("_lease", i), "lease liabilities", "_lease")
        # profit and loss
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
        ni, pat = g("net_income", i), g("_pat", i)
        if pat is not None and (ni is None or abs(ni) > abs(pat) * 1.6 + 1):
            setv("net_income", i, pat - (g("_nci", i) or 0), "profit for the year" + (" less non-controlling interests" if g("_nci", i) else ""), "_pat")
        te = g("total_expenses", i)
        if te is not None and None not in (g("da", i), g("interest", i)):
            core = te - (g("cogs", i) or 0) - g("da", i) - g("interest", i)
            setv("sga", i, core, "total expenses - materials - depreciation - finance costs (Ind AS nature-of-expense proxy)", "total_expenses")
            if g("revenue", i) is not None:
                setv("operating_income", i, g("revenue", i) - (g("cogs", i) or 0) - core - g("da", i), "revenue - operating expenses - depreciation", "revenue")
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
        if None not in (g("net_income", i), g("_pat", i)):
            chk(f"{y}: owners' profit within total profit", True, 1.0, 1.0 if abs(g("net_income", i)) <= abs(g("_pat", i)) * 1.25 + 1 else 0.0, 0.01)
    if None not in (g("cfo"), g("cfi"), g("cff"), g("cash"), g("cash", 1)):
        move, net = g("cash") - g("cash", 1), g("cfo") + g("cfi") + g("cff")
        size = max(abs(g("cfo")), abs(g("cfi")), abs(g("cff")), 1)
        o.checks.append({"check": f"{o.years[0]}: cash flows explain the change in cash", "ok": abs(move - net) <= 0.25 * size, "hard": True,
                         "detail": f"net flow {net:,.2f}, change in cash {move:,.2f}; small gaps are exchange rates, overdrafts or acquired cash"})
    for m in MUST:
        if (m, 0) not in o.rows:
            o.problems.append(f"Not found: {m.replace('_', ' ')}")


PUBLIC_FIELDS = None      # set lazily from standardise.FIELDS plus the registry extras below
EXTRA = ("employee_cost", "cwip", "goodwill", "intangibles", "lease_liabilities")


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
                    "basis": "consolidated", "accounting_standard": "Ind AS", "source_document": doc, "page": f"PDF p.{r['page']}",
                    "note": f"{r['line']}"[:300]})
    return out
