"""
Ask Gemini (general knowledge, no web search) for the official website of every company in the search list, 40 at a time.
The answers are HINTS only: auto_filings.py accepts a site only if its own pages carry the company's name.
Writes references/company_sites.json. Safe to stop and run again: it continues where it left off.   python tools/build_company_sites.py
"""
import json
import pathlib
import re
import sys
import time
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import ai_layer as AI  # noqa: E402
import universe as U  # noqa: E402

OUT = ROOT / "references" / "company_sites.json"
key = tomllib.load(open(ROOT / ".streamlit" / "secrets.toml", "rb"))["GEMINI_API_KEY"]
have = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
rows = [r for r in U.fetch_master()["payload"] if r["symbol"] not in have]
print(len(have), "done,", len(rows), "to do", flush=True)
MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash-lite", None]
fails = 0
for i in range(0, len(rows), 40):
    part = rows[i:i + 40]
    ask = "\n".join(f"{r['symbol']} | {r['name']} | {r['legal_name']}" for r in part)
    ok = False
    for m in MODELS:
        rec = AI.call_gemini("You know Indian listed companies. Reply with JSON only.",
                             "For each NSE-listed company (symbol | short name | registered name, sometimes cut short) give its full registered name and the domain of its official corporate "
                             "website, where its annual reports are published. No stock portals. Use an empty list if you are not sure.\n"
                             'JSON: {"SYMBOL": {"n": "Full Name Limited", "d": ["domain.com"]}, ...} for every symbol.\n' + ask, "site_batch", key, model=m, json_mode=True)
        try:
            got = json.loads(re.search(r"\{.*\}", rec["response"] or "", re.S).group())
        except Exception:  # noqa: BLE001
            print("  ", m, str(rec["error"])[:110], flush=True)
            time.sleep(4)
            continue
        for r in part:
            g = got.get(r["symbol"])
            if isinstance(g, dict):
                d = [re.sub(r"^(https?://)?(www\.)?", "", str(x)).strip("/ ").lower() for x in (g.get("d") or []) if isinstance(x, str)]
                have[r["symbol"]] = {"n": str(g.get("n") or "")[:90], "d": [x for x in d if re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", x)][:3]}
        OUT.write_text(json.dumps(have, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
        ok = True
        break
    fails = 0 if ok else fails + 1
    print(i + len(part), "of", len(rows), "ok" if ok else "FAILED", len(have), flush=True)
    if fails >= 4:
        print("stopping: the free quota looks used up")
        break
    time.sleep(5)
