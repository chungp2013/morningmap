"""One morning run: collect -> check -> notes (Claude or fallback) -> build the page.

    py collect/run_daily.py            (from the Project 15 folder or anywhere)
    py collect/run_daily.py --force    (build even if no new session, e.g. to test)
    py collect/run_daily.py --rebuild  (remake the latest page from saved data: no collecting, no API cost)

Writes data/brief-DATE.json, data/notes-DATE.json, site/DATE.html and site/index.html (DATE = today, KST).
Exit codes: 0 built, or skipped because no market traded since the last brief (holiday);
            2 data failed the checks after retries -> nothing is built (in GitHub Actions the run turns red
              and GitHub emails you).
"""
import datetime as dt, json, os, pathlib, shutil, subprocess, sys, time
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
COL, DATA, SITE = ROOT / "collect", ROOT / "data", ROOT / "site"
PY = sys.executable
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}
TRIES, WAIT = 3, 300          # collector attempts, seconds between them (yfinance hiccups, NASDAQ daily bar late)


def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)


def check(d, today):
    """Return a list of problems; empty means the numbers can go out."""
    bad = []
    for m in ("KOSPI", "KOSDAQ", "NASDAQ"):
        x = d.get(m) or {}
        top = x.get("top", [])
        if len(top) < 20: bad.append(f"{m}: only {len(top)} stocks")
        if any(not s.get("p") or s.get("c") is None for s in top): bad.append(f"{m}: empty price")
        lim = 31 if m != "NASDAQ" else 80          # KRX daily limit is 30%
        if any(abs(s["c"]) > lim for s in top if s.get("c") is not None): bad.append(f"{m}: change over {lim}%")
        try:
            age = (today - dt.date.fromisoformat(x["date"])).days
            if age > 5: bad.append(f"{m}: last session {x['date']} is {age} days old")
        except Exception: bad.append(f"{m}: no date")
    for i in d.get("idx", []):
        if abs(i.get("c", 0)) > 15: bad.append(f"{i['n']}: index change {i['c']}%")
    return bad


def same_sessions(d, today):
    """True when an earlier brief already covers these exact KRX and NASDAQ sessions."""
    prev = sorted(p for p in DATA.glob("brief-*.json") if p.stem[6:] < str(today) and "." not in p.stem[6:])
    if not prev: return False
    o = json.load(open(prev[-1], encoding="utf-8"))
    return all(o.get(m, {}).get("date") == d[m]["date"] for m in ("KOSPI", "NASDAQ"))


def main():
    today = dt.datetime.now(ZoneInfo("Asia/Seoul")).date()
    bp, npth = DATA / f"brief-{today}.json", DATA / f"notes-{today}.json"
    log("run", today)
    for n in range(1, TRIES + 1):
        r = subprocess.run([PY, str(COL / "brief_data.py"), str(bp)], cwd=COL, capture_output=True, text=True, encoding="utf-8", env=ENV)
        if r.returncode == 0:
            d = json.load(open(bp, encoding="utf-8"))
            bad = check(d, today)
            late = d["NASDAQ"].get("hourly", 0)
            if not bad and (not late or n == TRIES): break
            log(f"try {n}: " + ("; ".join(bad) if bad else f"{late} NASDAQ closes not final yet"))
        else:
            bad = ["collector failed: " + (r.stderr or r.stdout).strip().splitlines()[-1][:300]]
            log(f"try {n}: {bad[0]}")
        if n < TRIES: time.sleep(WAIT)
    if r.returncode != 0 or bad:
        log("STOP, not built:", "; ".join(bad))
        return 2
    if same_sessions(d, today) and "--force" not in sys.argv:
        log("skip: no new KRX or NASDAQ session since the last brief")
        bp.unlink()
        return 0
    if d["NASDAQ"].get("hourly"):
        log(f"note: {d['NASDAQ']['hourly']} NASDAQ closes are the last hourly bar (±0.1%)")

    sys.path.insert(0, str(COL))
    import notes_ai
    mode = notes_ai.main(str(bp), str(npth))

    SITE.mkdir(exist_ok=True)
    page = SITE / f"{today}.html"
    r = subprocess.run([PY, str(COL / "build_page.py"), str(bp), str(npth), str(page)], cwd=COL, capture_output=True, text=True, encoding="utf-8", env=ENV)
    if r.returncode != 0:
        log("STOP, build failed:", (r.stderr or r.stdout).strip()[-300:])
        return 2
    publish(page)
    log(f"done: {page.name} (notes {mode})")
    return 0


def publish(page):
    shutil.copyfile(page, SITE / "index.html")
    for f in (ROOT / "app").iterdir():          # app files: manifest, service worker, icons
        if f.suffix != ".txt": shutil.copyfile(f, SITE / f.name)


def rebuild():
    """--rebuild: remake the latest page from saved data (new template or app files). No collecting, no API cost."""
    bp = sorted(p for p in DATA.glob("brief-*.json") if "." not in p.stem[6:])[-1]
    day = bp.stem[6:]
    npth, page = DATA / f"notes-{day}.json", SITE / f"{day}.html"
    SITE.mkdir(exist_ok=True)
    r = subprocess.run([PY, str(COL / "build_page.py"), str(bp), str(npth), str(page)], cwd=COL, capture_output=True, text=True, encoding="utf-8", env=ENV)
    if r.returncode != 0:
        log("STOP, build failed:", (r.stderr or r.stdout).strip()[-300:]); return 2
    publish(page)
    log(f"rebuilt {page.name}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(rebuild() if "--rebuild" in sys.argv else main())
