"""
Fetch annual reports for many companies with the same program the website uses (auto_filings.py) and store the verified figures in
company_auto/, so those companies open instantly. Nothing is typed by hand.

    python tools/harvest.py --minutes 60                 next companies in the list
    python tools/harvest.py --symbols RPOWER,SUZLON      these ones
Companies that failed are skipped for 14 days (references/auto_failures.json).
"""
import argparse
import json
import pathlib
import random
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import auto_filings as A  # noqa: E402
import config as C  # noqa: E402
import data_fetch as D  # noqa: E402
import filing_parser as FP  # noqa: E402
import providers as P  # noqa: E402
import universe as U  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--minutes", type=float, default=60)
ap.add_argument("--symbols", default="")
ap.add_argument("--workers", type=int, default=4)
ap.add_argument("--budget", type=float, default=240)
ap.add_argument("--keep", default="", help="folder for reports that could not be read")
ap.add_argument("--browser", default="C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", help="draws JavaScript pages; '' = off")
a = ap.parse_args()
C.AUTO_CRAWL_S = 90          # no visitor is waiting, so it can look longer
A.BROWSER = a.browser if a.browser and pathlib.Path(a.browser).exists() else None
if a.keep:
    A.KEEP = pathlib.Path(a.keep)
    A.KEEP.mkdir(parents=True, exist_ok=True)
FAIL = ROOT / "references" / "auto_failures.json"
fails = json.loads(FAIL.read_text(encoding="utf-8")) if FAIL.exists() else {}
names = {r["symbol"]: [r["name"], r["legal_name"].title()] for r in U.fetch_master()["payload"]}
have = {t.rsplit(".", 1)[0] for t in P.available()}
if a.symbols:
    todo = [s for s in a.symbols.split(",") if s in names and s not in have]
else:
    hints = A.site_hints()
    todo = [s for s in names if s not in have and (hints.get(s) or {}).get("d") and time.time() - fails.get(s, {}).get("at", 0) > 14 * 86400]
    random.shuffle(todo)
C.AUTO_SEED.mkdir(exist_ok=True)
end = time.time() + a.minutes * 60
ok = bad = 0


def one(sym):
    return sym, A.retrieve(f"{sym}.NS", names[sym], None, budget=a.budget)


print(len(todo), "to try,", len(have), "already there", flush=True)
with ThreadPoolExecutor(a.workers) as ex:
    it, running = iter(todo), set()
    while True:
        while len(running) < a.workers and time.time() < end:
            s = next(it, None)
            if s is None:
                break
            running.add(ex.submit(one, s))
        if not running:
            break
        done, running = wait(running, return_when=FIRST_COMPLETED)
        for f in done:
            sym, r = f.result()
            if r["ok"]:
                ok += 1
                r["fetched_at"] = D.ts(D.now_ist())
                (C.AUTO_SEED / f"{A._sym(sym)}.json").write_text(json.dumps(A.pack(r), ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
                fails.pop(sym, None)
            else:
                bad += 1
                fails[sym] = {"at": int(time.time()), "why": r["why"], "v": FP.VERSION}
            ys = " ".join(sorted({x["fiscal_year"] for x in r["rows"]}, reverse=True))
            print(f"{sym:12} {'OK' if r['ok'] else 'no'} {r['seconds']:4}s {ys or r['why']} | " + " ; ".join(x["result"][:70] for x in r["reports"][:2]), flush=True)
            FAIL.write_text(json.dumps(fails, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8", newline="\n")
print(f"verified {ok}, failed {bad}")
