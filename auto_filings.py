"""
auto_filings.py - finds and reads a company's own annual report when a visitor opens the company. No manual step.

  1 site       the company's official website: candidate domains from its name and symbol (and, if a key is set, a suggestion from
               Gemini's general knowledge), each accepted only if its own pages carry the company's name
  2 find       a short, polite crawl of that site for annual-report PDFs; then public web indexes (Wayback, Common Crawl) for PDF addresses on it
  3 read       download the best candidates and read the consolidated statements by rule (filing_parser.py)
  4 check      accounting identities, year and company name. A report that fails is dropped and the next one is tried
  5 keep       verified figures are cached; failures are cached for a day with the reason

Rules it keeps: robots.txt is obeyed, it names itself, it never touches NSE, BSE, Yahoo or data vendors, and a site that refuses (401/403/429)
is left alone. Nothing is estimated: if no report passes, the company has no statements.
"""

from __future__ import annotations

import html
import io
import json
import re
import threading
import time
from urllib.parse import quote, unquote, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import pandas as pd
import requests

import config as C
import data_fetch as D
import filing_parser as FP

UA = "Mozilla/5.0 (compatible; EarningsTrustMonitor/1.0; academic research; annual reports only)"
NEVER = ("nseindia", "bseindia", "yahoo", "moneycontrol", "screener.in", "trendlyne", "tickertape", "economictimes", "livemint", "business-standard", "zaubacorp",
         "tofler", "linkedin", "facebook", "twitter", "youtube", "instagram", "wikipedia", "google.", "indiamart", "glassdoor", "stockanalysis", "investing.com")
STOP = {"limited", "ltd", "the", "and", "of", "india", "indian", "company", "co", "corporation", "corp", "industries", "enterprises", "group", "services", "international", "private", "l"}
_gate = threading.Semaphore(2)          # at most two retrievals at once on the server


class Refused(Exception):
    """The site does not want automated visits."""


# ---------------------------------------------------------------------------
# Polite web client
# ---------------------------------------------------------------------------
class Web:
    def __init__(self, deadline: float):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": UA, "Accept": "text/html,application/pdf,*/*", "Accept-Language": "en"})
        self.robots: dict = {}
        self.maps: dict = {}
        self.no: dict = {}
        self.yes: set = set()
        self.last: dict = {}
        self.deadline = deadline
        self.refused: set = set()

    def left(self) -> float:
        return self.deadline - time.time()

    def allowed(self, url: str) -> bool:
        u = urlsplit(url)
        host = u.netloc.lower()
        if any(x in host for x in NEVER) or u.scheme not in ("http", "https") or host in self.refused:
            return False
        if not _public(host):
            return False
        if host not in self.robots:
            rp = RobotFileParser()
            try:
                r = self.s.get(f"{u.scheme}://{host}/robots.txt", timeout=8)
                if r.status_code == 200 and "html" not in r.headers.get("content-type", "") and len(r.content) < 500_000:
                    rp.parse(r.text.splitlines())
                    self.maps[host] = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", r.text)[:4]
                else:             # RFC 9309: a robots.txt that does not exist or cannot be had (4xx) sets no limits. File servers answer 403 for a missing file
                    rp.parse([])
            except requests.RequestException:
                rp.parse([])
            self.robots[host] = rp
        return self.robots[host].can_fetch(UA, url)

    def get(self, url: str, timeout: float = 14, max_mb: float = 6, pdf: bool = False):
        """(final url, bytes, content type). Raises Refused, requests.RequestException or ValueError."""
        if self.left() <= 1:
            raise TimeoutError("time budget used")
        if not self.allowed(url):
            raise Refused(f"not allowed: {urlsplit(url).netloc}")
        host = urlsplit(url).netloc
        wait = 0.25 - (time.time() - self.last.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        self.last[host] = time.time()
        with self.s.get(url, timeout=(8, min(timeout, max(2, self.left()))), stream=True) as r:
            if r.status_code in (401, 403, 429):
                self.no[host] = self.no.get(host, 0) + 1
                if r.status_code != 403 or host not in self.yes or self.no[host] >= 3:      # one closed folder is not the whole site; three refusals are
                    self.refused.add(host)
                raise Refused(f"{host} refused ({r.status_code})")
            r.raise_for_status()
            if not _public(urlsplit(r.url).netloc) or any(x in r.url.lower().split("/")[2] for x in NEVER):
                raise Refused(f"redirected to {urlsplit(r.url).netloc}")
            buf, cap = io.BytesIO(), max_mb * 1024 * 1024

            def drain(resp):
                for chunk in resp.iter_content(65536):
                    buf.write(chunk)
                    if buf.tell() > cap:
                        raise ValueError(f"larger than {max_mb:.0f} MB")
                    if self.left() <= 0:
                        raise TimeoutError("time budget used")
            try:
                drain(r)
            except (requests.ConnectionError, requests.exceptions.ChunkedEncodingError):
                if not pdf or buf.tell() < 100_000 or r.headers.get("accept-ranges", "").lower() != "bytes":
                    raise
                for k in range(3):          # a large file was cut off: ask for the rest of it
                    try:
                        with self.s.get(r.url, timeout=(8, 30), stream=True, headers={"Range": f"bytes={buf.tell()}-", "Accept-Encoding": "identity"}) as more:
                            if more.status_code != 206:
                                raise
                            drain(more)
                        break
                    except (requests.ConnectionError, requests.exceptions.ChunkedEncodingError):
                        if k == 2:
                            raise
            data = buf.getvalue()
            self.yes.add(host)
            if pdf and data[:5] != b"%PDF-":
                raise ValueError("not a PDF")
            return r.url, data, r.headers.get("content-type", "")


def _public(host: str) -> bool:
    """Only real internet hosts: never localhost, private addresses or bare IPs."""
    h = host.split(":")[0].lower()
    return bool(re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", h)) and not re.fullmatch(r"[\d.]+", h) and not h.endswith((".local", ".internal", ".localhost", ".lan"))


def root(host: str) -> str:
    """Registrable domain, e.g. ir.adanipower.com -> adanipower.com, www.irfc.co.in -> irfc.co.in"""
    p = host.split(":")[0].lower().split(".")
    two = {"co", "com", "org", "net", "gov", "nic", "bank", "res", "ac", "ind", "gen"}
    return ".".join(p[-3:]) if len(p) >= 3 and p[-2] in two and len(p[-1]) == 2 else ".".join(p[-2:])


def words(name: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", name.lower().replace("&", " and ")) if w not in ("ltd", "limited", "the")]


def keywords(name: str) -> list[str]:
    """The distinctive words of a company name."""
    w = [x for x in words(name) if x not in STOP and len(x) > 1]
    return w or words(name)[:2]


# ---------------------------------------------------------------------------
# 1. Official website
# ---------------------------------------------------------------------------
def guess_domains(symbol: str, names: list[str]) -> list[str]:
    """Likely domains, best first: built from the name and the symbol only."""
    sym = re.sub(r"[^a-z0-9]", "", symbol.lower())
    stems: list[str] = []
    for n in names:
        w = words(n)
        core = [x for x in w if x not in STOP]
        stems += ["".join(w), "".join(core), "-".join(w), "".join(x for x in w if x not in ("india", "corporation", "company", "co", "and"))]
        if core:
            stems += [core[0] + "india", core[0] + "ltd", core[0] + "group"]
            if len(core) > 1:
                stems += ["".join(core[:2]), core[0]]
            else:
                stems += [core[0]]
    stems = [sym] + stems if len(sym) >= 4 else stems + [sym]
    out = []
    for st in dict.fromkeys(x for x in stems if 2 < len(x) < 32):
        out += [f"{st}.{t}" for t in ("com", "in", "co.in", "org")]
    return list(dict.fromkeys(out))[:56]


def _resolves(host: str) -> bool:
    import socket
    for h in (f"www.{host}", host):
        try:
            for fam in socket.getaddrinfo(h, 443, proto=socket.IPPROTO_TCP):
                ip = fam[4][0]
                import ipaddress
                if not ipaddress.ip_address(ip).is_global:
                    return False
            return True
        except (OSError, ValueError):
            continue
    return False


def looks_like(text: str, names: list[str]) -> float:
    """0..1: how much of the company's distinctive name is on the page."""
    low = re.sub(r"[^a-z0-9]+", " ", text.lower())
    best = 0.0
    for n in names:
        k = keywords(n)
        if not k:
            continue
        hit = sum(bool(re.search(rf"\b{re.escape(x)}", low)) for x in k) / len(k)
        full = " ".join(words(n))
        best = max(best, hit + (0.3 if full in low else 0))
    return min(best, 1.3)


_hints: dict = {}


def site_hints() -> dict:
    """{symbol: {"n": full name, "d": [domains]}} collected once for every listed company (tools/build_company_sites.py). Hints, not facts."""
    if not _hints:
        try:
            _hints.update(json.loads(C.AUTO_SITES_FILE.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return _hints


def ask_domain(symbol: str, names: list[str], api_key: str | None) -> list[str]:
    """Gemini's general knowledge of the company's website. A hint only: the site must still prove itself. No web search is used."""
    if not api_key:
        return []
    import ai_layer as AI
    rec = AI.call_llm("You know company websites. Reply with JSON only.",
                      f'NSE symbol {symbol}, company "{names[0]}". Give the official corporate website domains where its investor relations and annual reports are published. '
                      'JSON: {"domains": ["example.com"]}. At most 3. Empty list if you do not know.', "site_hint", api_key, json_mode=True)
    AI._log(rec)
    try:
        d = json.loads(re.search(r"\{.*\}", rec["response"] or "", re.S).group())["domains"]
        return [re.sub(r"^(https?://)?(www\.)?", "", str(x)).strip("/ ").lower() for x in d if isinstance(x, str)][:3]
    except Exception:  # noqa: BLE001
        return []


def find_site(web: Web, symbol: str, names: list[str], hint: list[str], say) -> list[tuple[str, str, bytes]]:
    """[(domain, home url, home html)] that look like the company's own site, best first."""
    from concurrent.futures import ThreadPoolExecutor
    cand = list(dict.fromkeys(hint + guess_domains(symbol, names)))
    with ThreadPoolExecutor(24) as ex:
        live = [d for d, ok in zip(cand, ex.map(_resolves, cand)) if ok]

    def probe(d):
        for u in (f"https://www.{d}/", f"https://{d}/"):
            try:
                url, b, _ = web.get(u, timeout=7, max_mb=4)
                return d, url, b
            except Refused as e:
                return d, None, str(e).encode()
            except Exception:  # noqa: BLE001
                continue
        return d, None, b""
    out, refused = [], []
    got: list = []
    for batch in ([d for d in live if d in hint], [d for d in live if d not in hint][:8], [d for d in live if d not in hint][8:18]):
        if batch:
            with ThreadPoolExecutor(8) as ex:
                new = list(ex.map(probe, batch))
            got += new
            if any(url and (looks_like(text_of(b)[:60000] + " " + url, names) >= (0.5 if d in hint else 0.95))
                   and (d in hint or re.search(r"investor|annual report", text_of(b), re.I)) for d, url, b in new):
                break                # a site that clearly is the company's: no need to try more addresses
    for d, url, b in got:
        if url is None:
            if b:
                refused.append(d)
            continue
        t = text_of(b)
        s = looks_like(t[:60000], names)
        inv = bool(re.search(r"investor|shareholder|annual report|bse|nse|stock exchange", t, re.I))
        parked = bool(re.search(r"domain (is )?for sale|buy this domain|parked|godaddy|sedo", t[:4000], re.I))
        if parked or (s < 0.6 and d not in hint):
            continue
        out.append((s + 0.5 * inv + (0.4 if d in hint else 0) + (0.3 if re.sub(r"[^a-z0-9]", "", symbol.lower()) == d.split(".")[0] else 0), d, url, b))
    out.sort(key=lambda x: -x[0])
    if not out and refused:
        say(f"The site {refused[0]} does not allow automated visits")
    return [(d, u, b) for _, d, u, b in out[:3]]


def text_of(b: bytes) -> str:
    s = b.decode("utf-8", "ignore")
    s = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s)))


# ---------------------------------------------------------------------------
# 2. Find the reports
# ---------------------------------------------------------------------------
def _year_of(t: str) -> int | None:
    """The financial year (2026 = FY26) that a link's own words point to."""
    t = unquote(t).lower()
    for m in re.finditer(r"(20\d\d)\s*[-_–/ to]{1,4}\s*(20)?(\d\d)(?!\d)", t):
        a, b = int(m.group(1)), int(m.group(3))
        if (a + 1) % 100 == b and 2015 <= a <= 2030:
            return a + 1
    m = re.search(r"f\.?y\.?\s*[-_ ']*(?:20)?(\d\d)\s*[-_–]\s*(?:20)?(\d\d)(?!\d)", t)
    if m and (int(m.group(1)) + 1) % 100 == int(m.group(2)):
        return 2000 + int(m.group(2))
    m = re.search(r"(?<!\d)(\d\d)\s*[-_]\s*(\d\d)(?!\d)", t)
    if m and (int(m.group(1)) + 1) % 100 == int(m.group(2)) and 15 <= int(m.group(1)) <= 30:
        return 2000 + int(m.group(2))
    m = re.search(r"f\.?y\.?\s*[-_ ']*(?:20)?(\d\d)(?!\d)", t)
    if m and 15 <= int(m.group(1)) <= 30:
        return 2000 + int(m.group(1))
    m = re.search(r"(?:march|mar)[^a-z0-9]{0,4}(?:31)?[^a-z0-9]{0,4}(20\d\d)|31[._-]0?3[._-](20\d\d)", t)
    if m:
        return int(m.group(1) or m.group(2))
    m = re.search(r"(?:report|accounts|results?|ar|iar)[^a-z0-9]{0,3}((?:19|20)\d\d)(?!\d)|(?<!\d)(20\d\d)[^a-z0-9]{0,3}(?:annual|integrated)", t)
    if m:
        return int(m.group(1) or m.group(2))
    m = re.findall(r"(?<!\d)((?:19|20)\d\d)(?!\d)", t.rsplit("/", 1)[-1])
    return int(m[-1]) if m and 1990 <= int(m[-1]) <= 2030 else None


BAD = re.compile(r"notice|postal|ballot|transcript|presentation|newspaper|advert|polic|brsr|responsibility|sustainab|annual[-_ ]?return|mgt[-_ ]?[79]|secretarial|"
                 r"subsidiar|governance|scrutin|voting|press|media[-_ ]release|intimation|hindi|letter|familiari|dividend|iepf|nomination|shareholding|prospectus|esg|csr|tds|"
                 r"annexure|proxy|attendance|green[-_ ]|climate|bond|abridged|typographical|corrigend|errata|unclaimed|appointment|certificate|credit[-_ ]rating|investor[-_ ]meet|analyst|earnings[-_ ]call|monitoring|code[-_ ]of", re.I)


def score_pdf(url: str, label: str, who: tuple = ()) -> tuple[float, int | None]:
    """(score, financial year). Higher = more likely to hold the company's consolidated annual statements. who = its symbol and distinctive words."""
    u = unquote(urlsplit(url).path).replace("+", " ")
    name = u.rsplit("/", 1)[-1] or u
    own, _, head = label.partition("||")
    t = f"{own} {name}"
    yr = _year_of(name) or _year_of(own) or _year_of(head) or _year_of(u)
    s = 0.0
    full = f"{t} {head}"
    if re.search(r"annual[-_ ]*report|integrated[-_ ]*(annual|report)|report[-_ ]*(and|&)[-_ ]*accounts|\biar\b|(^|[-_ ])ar[-_ ]?(20)?2\d", t, re.I):
        s += 6
    elif re.search(r"annual[-_ ]*report|integrated[-_ ]*report", head, re.I):
        s += 4
    if re.search(r"consolidated", full, re.I):
        s += 3 + (3 if re.search(r"statement|financial|account", full, re.I) else 0)
    if re.search(r"financial[-_ ]*(statement|result)|audited|results", full, re.I):
        s += 2.5
    if re.search(r"annual|year[-_ ]*ended|q-?4|march|fourth|(^|[-_ ])i?ar[-_ ]?(20)?2\d", t, re.I):
        s += 1.5
    if re.search(r"annual[-_ ]*report|financ|result", u, re.I):
        s += 1
    if re.search(r"standalone", t, re.I) and not re.search("consolidated", t, re.I):
        s -= 3
    if re.search(r"\bq[-_ ]?[123](?!\d)|(?<![a-z])q[123][-_ ]|quarter|june|jun[-_ ]?30|september|sept|december|half[-_ ]?year|9m|unaudited|un-audited", t, re.I) and not re.search(
            r"q[-_ ]?4|march|fourth", t, re.I):
        s -= 7
    if BAD.search(t):
        s -= 6
    if who:
        flat, toks = re.sub(r"[^a-z0-9]", "", t.lower()), set(re.findall(r"[a-z]+", name.lower()))
        s += 2.5 if who[0] in flat or who[1] in toks else 1 if any(w in flat for w in who[2:]) else 0
        if any(x.lower() not in who[:2] and x not in ("IAR", "PDF", "WEB", "CSR", "AGM", "LOW", "RES", "THE", "FOR", "AND", "FINAL", "ANNUAL", "REPORT") for x in
               re.findall(r"(?<![A-Za-z])[A-Z]{3,6}(?![A-Za-z])", name)) and who[0] not in flat:
            s -= 1.5              # another company's initials in the file name: probably a subsidiary
    if yr and yr > C.AUTO_LATEST_FY:          # dated after the last full year: a quarterly result or a notice
        s -= 2.5
    return s, yr


PAGE_GOOD = [(r"annual[-_ ]*report", 9), (r"integrated[-_ ]*report", 8), (r"financial[-_ ]*(report|information|statement|result|performance)|financials", 7), (r"investor", 6),
             (r"regulation[-_ ]*46|reg[-_ ]*46|disclosure", 4), (r"shareholder", 4), (r"results|reports", 4), (r"financ", 3), (r"corporate[-_ ]*governance|about", 1)]
PAGE_BAD = re.compile(r"career|job|blog|news|media|press|product|contact|login|cart|gallery|video|event|sustainab|csr|polic|privacy|terms|tender|vendor|dealer|#|mailto:|tel:|javascript:|"
                      r"\.(jpg|jpeg|png|gif|svg|css|js|zip|xlsx?|docx?|mp3|mp4|ico|woff2?)(\?|$)", re.I)


def links_of(b: bytes, base: str) -> tuple[list, list]:
    """(pages, pdfs): each [(url, label)]. Also looks inside scripts, where many sites keep their document lists."""
    s = b.decode("utf-8", "ignore")
    pages, pdfs = [], []
    bt = re.search(r"""<base[^>]+href=["']([^"']+)""", s[:20000], re.I)
    base = urljoin(base, bt.group(1)) if bt else base
    heading = ""
    for m in re.finditer(r"(?is)<(h[1-6]|button|summary|option|th)\b[^>]*>(.*?)</\1>|<a\b([^>]*?)>(.*?)</a>", s):
        if m.group(1):
            heading = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(2))).strip()[:80]
            continue
        at, body = m.group(3), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(4))).strip()
        h = re.search(r"""(?:href|data-href|data-url|data-src)\s*=\s*["']([^"']+)""", at, re.I)
        if not h:
            continue
        ti = re.search(r"""(?:title|aria-label)\s*=\s*["']([^"']+)""", at, re.I)
        url = urljoin(base, html.unescape(h.group(1)).strip().replace(" ", "%20"))
        before = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s[max(0, m.start() - 260):m.start()]))[-110:]
        label = f"{body} {ti.group(1) if ti else ''}".strip()
        if re.search(r"\.pdf(\?|#|/|$)", url, re.I) or (re.search(r"\.ashx|/documents/|download", url, re.I) and re.search(r"annual|report|financ", label + url, re.I)):
            pdfs.append((url, f"{label if len(label) > 8 else before + ' ' + label} || {heading}".strip()))
        elif url.startswith("http"):
            pages.append((url.split("#")[0], label))
    seen = {u for u, _ in pdfs}
    for m in re.finditer(r"""["'(]((?:https?:)?[\\/][^"'()<>\s]{3,300}?\.pdf)""", s, re.I):
        url = urljoin(base, m.group(1).replace("\\/", "/").replace("\\u002F", "/"))
        if url not in seen:
            seen.add(url)
            ctx = re.sub(r"[^A-Za-z0-9 .-]+", " ", s[max(0, m.start() - 160):m.start()])[-120:]
            pdfs.append((url, ctx))
    for m in re.finditer(r"""<option[^>]+value=["']([^"']+)["'][^>]*>([^<]*)""", s, re.I):
        if re.search(r"annual|financ|20\d\d", m.group(1) + m.group(2), re.I) and m.group(1).startswith(("/", "http")):
            pages.append((urljoin(base, m.group(1)), m.group(2)))
    return pages, pdfs


def page_score(url: str, label: str) -> float:
    t = unquote(urlsplit(url).path + " " + urlsplit(url).query) + " " + label
    if PAGE_BAD.search(url):
        return -1
    s = max((v for p, v in PAGE_GOOD if re.search(p, t, re.I)), default=0)
    if re.search(r"2025.{0,3}26|2026|fy.?26", t):
        s += 2
    elif re.search(r"20(0\d|1\d|2[0-3])", t):
        s -= 3
    return s


BROWSER: str | None = None          # path of a Chromium browser. Set only by tools/harvest.py: some sites draw their pages with JavaScript
KEEP = None                         # folder for reports that could not be read (tools/harvest.py --keep, for debugging)
_one_browser = threading.Lock()


def render(web: Web, url: str) -> bytes:
    """The page after its own JavaScript has run. Same rules as get(): robots.txt, never-list, refused hosts."""
    import os
    import signal
    import subprocess
    import tempfile
    if not BROWSER or web.left() < 40 or not web.allowed(url):
        return b""
    with _one_browser, tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        best = b""
        for k, extra in enumerate(([], ["--virtual-time-budget=9000"])):
            out = os.path.join(tmp, f"o{k}.html")
            with open(out, "wb") as f:
                p = subprocess.Popen([BROWSER, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp}/p{k}", f"--user-agent={UA}", *extra,
                                      "--timeout=15000", "--dump-dom", url], stdout=f, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
                try:
                    p.wait(25)
                except subprocess.TimeoutExpired:
                    pass
                if p.poll() is None:
                    if os.name == "nt":
                        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=15)
                    else:
                        p.send_signal(signal.SIGKILL)
            with open(out, "rb") as f:
                best = max(best, f.read(), key=lambda x: (x.lower().count(b".pdf"), len(x)))
            if b".pdf" in best:
                break
        return best


def sitemap(web: Web, home: str) -> list[str]:
    """Addresses the site itself lists for robots (sitemap.xml), most useful first."""
    host = urlsplit(home).netloc
    todo = list(dict.fromkeys(web.maps.get(host, []) + [urljoin(home, "/sitemap.xml")]))
    urls, n = [], 0
    while todo and n < 6 and web.left() > 60:
        n += 1
        try:
            _, b, _ = web.get(todo.pop(0), timeout=10)
        except Exception:  # noqa: BLE001
            continue
        for u in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?\s*([^<\]\s]+)", b.decode("utf-8", "ignore")):
            u = html.unescape(u)
            if u.lower().split("?")[0].endswith(".xml"):
                if re.search(r"page|main|invest|post|en|sitemap", u, re.I) and not re.search(r"product|blog|news|career|price|image|video|categor|tag|author", u, re.I):
                    todo.append(u)
            else:
                urls.append(u)
    return urls


def crawl(web: Web, domain: str, home: str, body: bytes, say, max_pages: int = 22, who: tuple = ()) -> dict:
    """{pdf url: (score, year, label)} from a best-first walk of the site."""
    r0 = root(urlsplit(home).netloc)
    pdfs: dict = {}
    seen = {home.rstrip("/")}
    queue: list = []

    def take(b, base):
        pg, pf = links_of(b, base)
        for u, lab in pf:
            s, y = score_pdf(u, lab, who)
            if s > 0 and (u not in pdfs or s > pdfs[u][0]):
                pdfs[u] = (s, y, lab[:120])
        for u, lab in pg:
            k = u.rstrip("/")
            h = urlsplit(u).netloc
            if k in seen or not (root(h) == r0 or (domain.split(".")[0] in h)):
                continue
            sc = page_score(u, lab)
            if sc > 0:
                seen.add(k)
                queue.append((sc, u))
                drop = [q for q in queue[:-1] if q[1].rstrip("/") == k]
                for q in drop:
                    queue.remove(q)

    take(body, home)
    for path in ("investors", "investor-relations", "investor", "investors/annual-reports", "investors/financials"):
        u = urljoin(home, "/" + path)
        if u.rstrip("/") not in seen:
            queue.append((5.5 if not queue else 1.5, u))
    n = drawn = 0
    mapped = False
    t_end = time.time() + C.AUTO_CRAWL_S

    def good():
        return any(s >= 7 and (y is None or y >= C.AUTO_MIN_FY) for s, y, _ in pdfs.values())
    if BROWSER and len(links_of(body, home)[0]) < 15:
        drawn += 1
        take(render(web, home), home)
        t_end = time.time() + C.AUTO_CRAWL_S
    while n < max_pages and web.left() > 45 and time.time() < t_end:
        if (not queue or n >= 10) and not mapped and not good():
            mapped = True
            for u in sitemap(web, home):
                k = u.rstrip("/")
                if re.search(r"\.pdf(\?|$)", u, re.I):
                    s, y = score_pdf(u, "", who)
                    if s > 0:
                        pdfs.setdefault(u, (s, y, "sitemap"))
                elif k not in seen and page_score(u, "") >= 4:
                    seen.add(k)
                    queue.append((page_score(u, ""), u))
        if not queue:
            break
        queue.sort(key=lambda x: -x[0])
        sc, u = queue.pop(0)
        seen.add(u.rstrip("/"))
        n += 1
        try:
            url, b, ct = web.get(u, timeout=10)
        except Refused:
            if urlsplit(u).netloc in web.refused and urlsplit(u).netloc == urlsplit(home).netloc:
                break
            continue
        except Exception:  # noqa: BLE001
            continue
        if b[:5] == b"%PDF-":
            s, y = score_pdf(u, "")
            pdfs.setdefault(u, (s, y, ""))
            continue
        before = len(pdfs)
        take(b, url)
        if BROWSER and sc >= 5 and drawn < 7 and len(pdfs) == before and not good():
            t1 = time.time()
            drawn += 1
            take(render(web, url), url)
            t_end += time.time() - t1
        if n >= 8 and any(s >= 9 and y == C.AUTO_LATEST_FY for s, y, _ in pdfs.values()):
            break
    say(f"Looked at {n + 1} pages of {domain}: {len(pdfs)} documents")
    return pdfs


def indexed(web: Web, domain: str, say) -> dict:
    """PDF addresses on the company's site known to public web indexes. The file itself is still fetched from the company."""
    out: dict = {}
    since = f"{C.AUTO_MIN_FY - 1}0401"
    try:
        r = web.s.get("https://web.archive.org/cdx/search/cdx", timeout=min(25, max(3, web.left() - 30)), params={
            "url": f"{domain}/*", "matchType": "domain", "output": "json", "filter": ["mimetype:application/pdf", "urlkey:.*(annual|integrated|financial|consol|results|ar[-_ ]?20).*"],
            "collapse": "urlkey", "from": since, "limit": "400", "fl": "original"})
        for row in (r.json()[1:] if r.ok and r.text.strip() else []):
            s, y = score_pdf(row[0], "")
            if s > 2:
                out[row[0]] = (s - 0.5, y, "public web index")
    except Exception:  # noqa: BLE001
        pass
    if not out and web.left() > 60:
        try:
            idx = web.s.get("https://index.commoncrawl.org/collinfo.json", timeout=10).json()[0]["cdx-api"]
            r = web.s.get(idx, params={"url": f"*.{domain}/*", "output": "json", "filter": "mime:application/pdf", "limit": "300"}, timeout=20)
            for ln in r.text.splitlines() if r.ok else []:
                u = json.loads(ln)["url"]
                s, y = score_pdf(u, "")
                if s > 2:
                    out[u] = (s - 0.5, y, "public web index")
        except Exception:  # noqa: BLE001
            pass
    if out:
        say(f"Public web indexes list {len(out)} more documents")
    return out


# ---------------------------------------------------------------------------
# 3-4. Read and check
# ---------------------------------------------------------------------------
NOISE = {"limited", "ltd", "the", "of", "and", "a", "company", "co", "formerly", "known", "as", "private", "pvt", "m", "s"}
_NAME = r"(?:m/s\.? ?|the )?([a-z0-9&.,'()\- ]{2,70}?\b(?:limited|ltd|corporation|bank of [a-z]+|bank|india))\b"
_MEMBERS = re.compile(r"to,? (?:the )?(?:members|shareholders) of:?\s+" + _NAME, re.I)              # how an auditor's report is addressed
_BOARD = re.compile(r"(?:to,? the board of directors(?: of)?,?|for and on behalf of the board(?: of directors)?(?: of)?)\s+" + _NAME, re.I)


def same_company(a: str, b: str) -> bool:
    """Same name allowing for shortened words: 'Indian Railway Fin Corp L' = 'Indian Railway Finance Corporation Limited'. Not a subsidiary with extra words."""
    wa = [w for w in words(a) if w not in NOISE and (len(w) > 1 or w.isdigit())]
    wb = [w for w in words(b) if w not in NOISE and (len(w) > 1 or w.isdigit())]
    if not wa or not wb:
        return False
    if "".join(wa) == "".join(wb):
        return True

    def hit(x, ws):
        return any(x == y or (min(len(x), len(y)) >= 3 and (x.startswith(y) or y.startswith(x))) for y in ws)
    miss_a, miss_b = [w for w in wa if not hit(w, wb)], [w for w in wb if not hit(w, wa)]
    soft = {"india", "indian", "industries", "corporation", "corp", "enterprises", "inds", "international"}
    miss_a, miss_b = [w for w in miss_a if w not in soft], [w for w in miss_b if w not in soft]
    if len(miss_a) == 1 and len(miss_b) > 1 or len(miss_b) == 1 and len(miss_a) > 1:          # 'HDFC AMC' = 'HDFC Asset Management Company'
        short, full = (miss_a, miss_b) if len(miss_a) == 1 else (miss_b, miss_a)
        ini = "".join(w[0] for w in full)
        if len(ini) >= 2 and short[0] in (ini, ini + "c", ini + "cl", ini + "l"):
            return True
    return not miss_a and not miss_b


def whose(texts: list[str]) -> list[str]:
    """The company the auditor's report is addressed to (else the one the board signs for), most often named first."""
    from collections import Counter
    blob = re.sub(r"\s+", " ", " ".join(FP.clean(t) for t in texts))
    for pat in (_MEMBERS, _BOARD):
        c = Counter(re.sub(r"\s+", " ", m.group(1)).strip(" .,'").lower() for m in pat.finditer(blob) if not re.search(r"solely|purpose|\bthe (company|bank)\b|^(company|bank)\b", m.group(1), re.I))
        if c:
            return [n for n, _ in c.most_common(3)]
    return []


def names_match(texts: list[str], pages: list[str], names: list[str]) -> bool:
    """Is this the company's own report? A subsidiary's report on the parent's site must not pass, so the addressee named most often decides."""
    ents = whose(texts)
    if ents:
        return any(same_company(ents[0], n) for n in names)
    head = re.sub(r"[^a-z0-9]+", "", " ".join(texts[:3] + pages).lower())
    return any(len(x) >= 8 and x in head for x in ("".join(w for w in words(n) if w not in ("limited", "ltd")) for n in names))


def own_part(texts: list[str], names: list[str]) -> list[str]:
    """The same pages with other companies' accounts blanked: some reports also print a subsidiary's or joint venture's full statements.
    A part starts at an auditor's report addressed to that company and ends at the next one addressed to this company."""
    out = FP.Pages(texts)
    out.src = getattr(texts, "src", None)
    seen_own = stranger = False
    for i, t in enumerate(texts):
        low = FP.clean(t)
        if re.search(r"independent auditor", low, re.I):
            m = _MEMBERS.search(re.sub(r"\s+", " ", low))
            if m:
                mine = any(same_company(m.group(1), n) for n in names)
                seen_own, stranger = seen_own or mine, not mine and seen_own
        if stranger:
            out[i] = ""
    return out


def read_report(data: bytes, names: list[str]) -> tuple[FP.Parsed, tuple | None, int, tuple]:
    """Locate the statements with a fast text pass, then read those pages. -> (parsed, audit opinion, pages, sector)"""
    o, texts = None, []
    if FP.is_spread(data):                # two pages on one sheet: read the halves first, so two statements never share a page
        texts = FP.fast_pages(data, split=True)
        o = FP.parse_pdf(data, own_part(texts, names))
    if o is None or not o.ok:
        flat = FP.fast_pages(data)
        o2 = FP.parse_pdf(data, own_part(flat, names))
        if o is None or o2.ok or len(o2.rows) > len(o.rows):
            texts, o = flat, o2
    op = None
    if o.pages:
        op = FP.audit_opinion(texts, o.pages["BS"][0])
        if op and getattr(texts, "src", None):
            op = (op[0], texts.src[op[1] - 1], *op[2:])
        pg = [texts[i - 1] for v in o.pages.values() for i in v]
        if not names_match(texts, pg, names):
            o.problems.append("The report is signed for another company: " + (whose(texts) or ["name not found"])[0][:50])
    return o, op, len(texts), (FP.sector_of(texts, o, names[0]) if o.pages else (None, ""))


def retrieve(ticker: str, names: list[str], api_key: str | None = None, budget: float | None = None, say=None, docs: int = 2, first=None) -> dict:
    """{"ok", "rows", "reports": [...], "log": [...], "why", "site", "seconds"}. Never raises."""
    t0, log = time.time(), []
    sym = ticker.rsplit(".", 1)[0]
    names = [n for n in dict.fromkeys(re.sub(r"\s*\([^)]*\)$", "", x).strip() for x in names) if n]

    def note(m):
        log.append(f"{time.time() - t0:5.1f}s {m}")
        if say:
            say(m)
    out = {"ok": False, "rows": [], "reports": [], "log": log, "why": "", "site": None, "seconds": 0}
    web = Web(t0 + (budget or C.AUTO_BUDGET_S))
    try:
        note("Looking for the company's official website")
        known = site_hints().get(sym) or {}
        if known.get("n"):
            names.append(known["n"])
        hint = C.AUTO_SITES.get(sym, []) or known.get("d") or ask_domain(sym, names, api_key)
        sites = find_site(web, sym, names, hint, note)
        if not sites:
            out["why"] = ("Its website does not allow automated visits." if web.refused else "Its official website could not be identified.")
            return out
        rows: dict = {}
        for d, home, body in list(sites):
            def early(d=d):          # the newest report is verified: show it now, the older year can follow
                if first:
                    first({**out, "ok": True, "rows": list(rows.values()), "site": d, "reports": list(out["reports"]), "seconds": round(time.time() - t0)})
            got = _from_site(web, ticker, names, d, home, body, note, rows, out, docs, early)
            if got:
                out["site"] = d
                break
        out["rows"] = list(rows.values())
        out["ok"] = bool(rows)
        if not rows and not out["why"]:
            out["why"] = ("Its website refuses automated downloads." if web.refused and not out["reports"] else
                          "Its website asks automated programs not to download its reports." if out["reports"] and all(x["result"].startswith("not allowed") for x in out["reports"]) else
                          "No report on its website could be read and verified." if out["reports"] else "No annual report was found on its website.")
    except TimeoutError:
        out["why"] = out["why"] or "The search ran out of time."
    except Exception as e:  # noqa: BLE001  a visitor's page must never break because of a company site
        out["why"] = f"The search failed ({type(e).__name__})."
    out["seconds"] = round(time.time() - t0)
    return out


def _from_site(web, ticker, names, domain, home, body, note, rows, out, docs, early=lambda: None) -> bool:
    note(f"Official site: {domain}")
    sym = re.sub(r"[^a-z0-9]", "", ticker.rsplit(".", 1)[0].lower())
    best = max(names, key=len)
    initials = "".join(w[0] for w in re.findall(r"[a-z]+", best.lower().replace("ltd", "limited")) if w not in ("and", "of", "the"))
    who = (sym, initials if len(initials) >= 3 else sym, *(k for n in names for k in keywords(n) if len(k) > 3))
    pdfs = crawl(web, domain, home, body, note, who=who)
    fresh = [u for u, (s, y, _) in pdfs.items() if s >= 5 and (y is None or y >= C.AUTO_MIN_FY)]
    if len(fresh) < 2:
        pdfs.update({u: v for u, v in indexed(web, root(urlsplit(home).netloc), note).items() if u not in pdfs})

    def rank(item):
        _, (s, y, _) = item
        return -(s + (2.2 * (min(y, C.AUTO_LATEST_FY) - C.AUTO_MIN_FY) if y else 0.5) + (-20 if y and y < C.AUTO_MIN_FY else 0))
    order = [x for x in sorted(pdfs.items(), key=rank) if x[1][0] >= 2 and not (x[1][1] and x[1][1] < C.AUTO_MIN_FY - 1)]
    done_years: set = set()
    tries = strangers = 0
    for url, (s, y, lab) in order:
        if tries >= C.AUTO_MAX_DOCS or web.left() < 12 or len(done_years) >= 2 * docs:
            break
        if done_years and (not y or f"FY{y % 100:02d}" in done_years or y > C.AUTO_LATEST_FY or s < 6):
            continue              # after the first verified report, read only a clearly labelled annual report of an earlier year
        tries += 1
        rep = {"url": url, "year": y, "label": lab[:80], "result": ""}
        out["reports"].append(rep)
        try:
            note(f"Reading {unquote(url.rsplit('/', 1)[-1])[:60]}")
            _, data, _ = web.get(url, timeout=90, max_mb=C.AUTO_MAX_MB, pdf=True)
            o, op, n, sec = read_report(data, names)
        except Refused as e:
            rep["result"] = str(e)
            if len(out["reports"]) < 12:
                tries -= 1            # nothing was downloaded
            continue
        except Exception as e:  # noqa: BLE001
            rep["result"] = f"{type(e).__name__}: {str(e)[:80]}"
            continue
        if KEEP:
            (KEEP / f"{_sym(ticker)}_{o.years[0] if o.ok else 'no'}_{tries}.pdf").write_bytes(data)
        if not o.ok:
            if any("another company" in x for x in o.problems) and strangers < 3:
                strangers += 1
                tries -= 1
            rep["result"] = "; ".join(o.problems[:2] + [c["check"] + " failed" for c in o.checks if not c["ok"] and c["hard"]][:2]) or "not readable"
            continue
        fy0 = int(o.years[0][2:])
        if fy0 < C.AUTO_MIN_FY % 100 and not rows:
            rep["result"] = f"only {o.years[0]}"
            continue
        doc = f"{names[0]} report for {o.years[0]} ({url})"
        new = FP.to_long(o, ticker, names[0], doc)
        if op:
            new.append({**new[0], "field": "audit_opinion", "fiscal_year": o.years[0], "period_end": f"20{o.years[0][2:]}-03-31", "value": op[0], "unit": "text",
                        "page": f"PDF p.{op[1]}", "note": "Auditor's report, read by rule"})
        if rows:          # an older report must be the same kind of accounts (consolidated or standalone)
            if new[0]["basis"] != next(iter(rows.values()))["basis"]:
                rep["result"] = "different basis from the first report"
                continue
        added = 0
        for r in new:
            k = (r["fiscal_year"], r["field"])
            if k not in rows:
                rows[k] = r
                added += 1
        done_years |= set(o.years)
        if not out.get("sector"):
            out["sector"] = {"id": sec[0], "how": sec[1], "kind": o.kind, "basis": o.basis, "made": o.get("cogs") is not None and bool(o.get("inventory"))}
        rep["result"] = f"verified: {', '.join(o.years)} {new[0]['basis']}, {added} figures, {n} pages"
        note(f"Verified {' and '.join(o.years)}")
        if len(done_years) == len(o.years):
            early()
    return bool(rows)


# ---------------------------------------------------------------------------
# 5. Cache: one small JSON file per company. <SYM>.json = verified figures, <SYM>.fail.json = why the last attempt failed
# ---------------------------------------------------------------------------
def _sym(ticker: str) -> str:
    return re.sub(r"[^A-Z0-9&-]", "", ticker.rsplit(".", 1)[0].upper())


def pack(r: dict) -> dict:
    """Compact form of a verified result (documents listed once)."""
    docs = list(dict.fromkeys(x["source_document"] for x in r["rows"]))
    a = r["rows"][0]
    return {"v": FP.VERSION, "ticker": a["ticker"], "company": a["company"], "site": r.get("site"), "sector": r.get("sector") or {}, "basis": a["basis"],
            "std": a["accounting_standard"], "fetched_at": r.get("fetched_at") or D.ts(D.now_ist()), "docs": docs,
            "rows": [[x["fiscal_year"], x["field"], x["value"], x["unit"], docs.index(x["source_document"]), x["page"], x["note"][:110]] for x in r["rows"]]}


def _sector(d: dict) -> dict:
    sec = dict(d.get("sector") or {})
    if sec and not sec.get("id"):
        sec["id"], sec["how"] = FP.name_sector(d.get("company") or "")
    return sec


def unpack(d: dict) -> dict:
    rows = [{"company": d["company"], "ticker": d["ticker"], "fiscal_year": fy, "period_end": f"20{fy[2:]}-03-31", "field": f, "value": v, "unit": u, "basis": d["basis"],
             "accounting_standard": d["std"], "source_document": d["docs"][k], "page": pg, "note": n} for fy, f, v, u, k, pg, n in d["rows"]]
    return {"ok": True, "rows": rows, "site": d.get("site"), "sector": _sector(d), "fetched_at": d.get("fetched_at"), "why": "", "reports": [], "log": []}


def _load(path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def found() -> dict:
    """{symbol: file} of every company retrieved so far: on this server, or earlier by this same program and shipped with the app."""
    out = {}
    for folder in (C.AUTO_SEED, C.AUTO_DIR):
        if folder.exists():
            out.update({f.stem: f for f in folder.glob("*.json") if not f.name.endswith(".fail.json")})
    return out


_meta: dict = {}


def sector_ids() -> dict:
    """{ticker: registry sector id} of the retrieved companies (used to suggest peers)."""
    out = {}
    for sym, f in found().items():
        k = (str(f), f.stat().st_mtime_ns)
        if k not in _meta:
            _meta[k] = _sector(_load(f) or {}).get("id")
        if _meta[k]:
            out[f"{sym}.NS"] = _meta[k]
    return out


def cached(ticker: str) -> dict | None:
    """Verified figures, or a recent failure, or None (never tried)."""
    sym = _sym(ticker)
    f = found().get(sym)
    if f is not None:
        d = _load(f)
        if d:
            return unpack(d)
    bad = _load(C.AUTO_DIR / f"{sym}.fail.json")
    if bad and bad.get("v") == FP.VERSION and time.time() - bad.get("at", 0) < C.AUTO_RETRY_H * 3600:
        return bad
    return None


def save(ticker: str, r: dict) -> None:
    sym = _sym(ticker)
    try:
        C.AUTO_DIR.mkdir(parents=True, exist_ok=True)
        if r["ok"]:
            (C.AUTO_DIR / f"{sym}.json").write_text(json.dumps(pack(r), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            (C.AUTO_DIR / f"{sym}.fail.json").unlink(missing_ok=True)
        elif not r.get("busy"):
            (C.AUTO_DIR / f"{sym}.fail.json").write_text(json.dumps({k: r.get(k) for k in ("ok", "rows", "why", "reports", "log", "site", "seconds")} | {"at": time.time(), "v": FP.VERSION}),
                                                         encoding="utf-8")
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Background jobs: the page stays usable while a report is being fetched
# ---------------------------------------------------------------------------
JOBS: dict = {}
_jobs_lock = threading.Lock()


def start(ticker: str, names: list[str], api_key: str | None = None) -> dict:
    """Start (or join) the retrieval of one company. -> job {"log": [...], "done": bool, "result": dict | None, "t0": float}"""
    with _jobs_lock:
        job = JOBS.get(ticker)
        if job and not (job["done"] and time.time() - job["t0"] > 20):
            return job
        job = JOBS[ticker] = {"log": [], "done": False, "result": None, "t0": time.time()}

    def run():
        try:
            if not _gate.acquire(timeout=240):
                job["result"] = {"ok": False, "rows": [], "reports": [], "log": [], "busy": True, "why": "The app is busy fetching other companies. Try again in a minute."}
                return
            try:
                def first(x):
                    x["fetched_at"] = D.ts(D.now_ist())
                    save(ticker, x)
                    job["result"], job["done"] = x, True
                r = retrieve(ticker, names, api_key, say=job["log"].append, first=first)
            finally:
                _gate.release()
            r["fetched_at"] = D.ts(D.now_ist())
            save(ticker, r)
            job["result"] = r
        except Exception as e:  # noqa: BLE001
            job["result"] = {"ok": False, "rows": [], "reports": [], "log": [], "why": f"The search failed ({type(e).__name__})."}
        finally:
            job["done"] = True
    threading.Thread(target=run, daemon=True, name=f"auto-{ticker}").start()
    return job


def forget(ticker: str) -> None:
    """Allow another attempt now."""
    JOBS.pop(ticker, None)
    try:
        (C.AUTO_DIR / f"{_sym(ticker)}.fail.json").unlink(missing_ok=True)
    except OSError:
        pass


def record(ticker: str, r: dict | None) -> dict | None:
    """The pull record the rest of the app expects (providers.py), or None."""
    if not r or not r.get("ok"):
        return None
    import providers as P
    df = pd.DataFrame(r["rows"], columns=P.COLUMNS).astype(str)
    when = pd.to_datetime(df["period_end"]).max()
    rec = P._record(ticker, "found", "Annual report from the company's website, read automatically", r.get("site") or "", "stored", df, f"accounts to {when:%d %b %Y}")
    rec["sector"] = r.get("sector") or {}
    return rec
