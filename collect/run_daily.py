"""One morning run: collect -> check -> notes (Claude or fallback) -> build the page.

    py collect/run_daily.py            (from the Project 15 folder or anywhere)
    py collect/run_daily.py --force    (build even if no new session, e.g. to test)
    py collect/run_daily.py --rebuild  (remake the latest page from saved data: no collecting, no API cost)
    py collect/run_daily.py --live     (intraday: fresh KRX prices on the home page; no Claude call, no notification)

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
TRIES, WAIT = 3, 210          # collector attempts, seconds between them (yfinance hiccups, NASDAQ daily bar late).
                              # Started at 06:16, three tries still publish before 06:30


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
    # An index row left over from midday does not fit its 200 companies taken together: the two wrong pages of 21 Dec 2026 were
    # 1.0 and 1.1 points apart. Tried on 244 trading days up to 24 Dec 2026: no right close is refused (0.34 apart on a calm day,
    # 0.61 on a day of +18%). KOSDAQ: up to 0.54 on right pages of calm days, so no use there.
    i = next((i for i in d.get("idx", []) if i["k"] == "KOSPI"), None)
    rows = [s for s in (d.get("all") or {}).get("KOSPI", []) if s.get("cap")]
    if i and rows:
        c = (sum(s["cap"] for s in rows) / sum(s["cap"] / (1 + s["c"] / 100) for s in rows) - 1) * 100
        if abs(c - i["c"]) > .5 + .1 * abs(i["c"]): bad.append(f"KOSPI: index {i['c']:+.2f}% but its companies together {c:+.2f}%")
    return bad


def last_brief(today):
    f = sorted(p for p in DATA.glob("brief-20*.json") if "." not in p.stem and p.stem[6:] < str(today))
    return json.load(open(f[-1], encoding="utf-8")) if f else {}


def gaps(d, today):
    """Companies of the last Top 20 without a price now. Yahoo left one out (ask again), or it is halted (the last try goes out)."""
    o = last_brief(today)
    big = {s["n"] for m in ("KOSPI", "KOSDAQ", "NASDAQ") for s in (o.get(m) or {}).get("top", [])}
    return [n for n in d.get("no_price", []) if n in big]


def us_late(d, today):
    """True when last night's US session is not in the data yet (or it was a US holiday: then the last try goes out)."""
    night = today - dt.timedelta(days=1)
    return night.weekday() < 5 and d["NASDAQ"]["date"] < str(night)


def same_sessions(d, today):
    """True when an earlier brief already covers these exact KRX and NASDAQ sessions."""
    prev = sorted(p for p in DATA.glob("brief-*.json") if p.stem[6:] < str(today) and "." not in p.stem[6:])
    if not prev: return False
    o = json.load(open(prev[-1], encoding="utf-8"))
    return all(o.get(m, {}).get("date") == d[m]["date"] for m in ("KOSPI", "NASDAQ"))


def main():
    now = dt.datetime.now(ZoneInfo("Asia/Seoul"))
    today = now.date()
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule" and not 6 <= now.hour < 9:
        log(f"skip: GitHub started the morning run late ({now:%H:%M} KST), prices may be intraday")
        return 0
    bp, npth = DATA / f"brief-{today}.json", DATA / f"notes-{today}.json"
    log("run", today)
    before = bp.read_bytes() if bp.exists() else None
    for n in range(1, TRIES + 1):
        r = subprocess.run([PY, str(COL / "brief_data.py"), str(bp)], cwd=COL, capture_output=True, text=True, encoding="utf-8", env=ENV)
        if r.returncode == 0:
            d = json.load(open(bp, encoding="utf-8"))
            bad = check(d, today)
            late = d["NASDAQ"].get("hourly", 0)
            old, gap = us_late(d, today), gaps(d, today)
            if not bad and (not (late or old or gap) or n == TRIES): break
            log(f"try {n}: " + ("; ".join(bad) if bad else f"US data is from {d['NASDAQ']['date']}" if old
                                else f"no price for {', '.join(gap)}" if gap else f"{late} NASDAQ closes not final yet"))
        else:
            bad = ["collector failed: " + (r.stderr or r.stdout).strip().splitlines()[-1][:300]]
            log(f"try {n}: {bad[0]}")
        if n < TRIES: time.sleep(WAIT)
    if r.returncode != 0 or bad:
        log("STOP, not built:", "; ".join(bad))
        return 2
    if d["KOSPI"]["date"] == str(today) and dt.datetime.now(ZoneInfo("Asia/Seoul")).time() < LIVE_END:
        log("KRX is open: these are no closing prices, so the live page is made instead")
        bp.write_bytes(before) if before else bp.unlink()      # this morning's brief stays as it was
        return live()
    note(d)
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


def note(d):
    if d.get("no_price"): log("no price, not on the page:", ", ".join(d["no_price"]))
    if d.get("left_out"): log("impossible change, not on the page:", ", ".join(f"{n} {c}%" for n, c in d["left_out"]))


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


LIVE_END = dt.time(15, 50)      # KRX closes 15:30; Yahoo's Korean prices lag ~20 min


def live():
    """--live: every 30 min in KRX hours. New prices -> data/live.json -> site/index.html only.
    Words: the morning brief's notes, with the Korean lines and the headline rewritten from today's numbers
    (no Claude call). The dated morning page is left as it is."""
    now = dt.datetime.now(ZoneInfo("Asia/Seoul"))
    bp, npth = DATA / "live.json", DATA / "live-notes.json"
    for n in (1, 2):
        r = subprocess.run([PY, str(COL / "brief_data.py"), str(bp)], cwd=COL, capture_output=True, text=True, encoding="utf-8", env=ENV)
        if r.returncode != 0:
            log("STOP, collector failed:", (r.stderr or r.stdout).strip().splitlines()[-1][:300]); return 2
        d = json.load(open(bp, encoding="utf-8"))
        gap = gaps(d, now.date())
        if not gap or n == 2: break
        log(f"no price for {', '.join(gap)}: once more in a minute"); time.sleep(60)
    note(d)
    bad = check(d, now.date())
    if bad:
        log("STOP, not built:", "; ".join(bad)); return 2
    if d["KOSPI"]["date"] != str(now.date()):
        log("skip: no KRX session today"); return 0
    d["live"] = {"t": now.strftime("%H:%M"), "open": now.time() < LIVE_END}
    json.dump(d, open(bp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    sys.path.insert(0, str(COL))
    import notes_ai
    fb = notes_ai.fallback(d)
    notes = dict(fb)
    morning = sorted(p for p in DATA.glob("notes-*.json") if p.stem[6:8] == "20")
    if morning:                                   # keep the morning's NASDAQ line if it is about the same US session
        n = json.load(open(morning[-1], encoding="utf-8"))
        b = DATA / f"brief-{morning[-1].stem[6:]}.json"
        if b.exists() and json.load(open(b, encoding="utf-8"))["NASDAQ"]["date"] == d["NASDAQ"]["date"]:
            us = next((x for x in n.get("brief", []) if x["m"] == "NASDAQ"), None)
            if us: notes["brief"] = [x for x in fb["brief"] if x["m"] != "NASDAQ"] + [{**us, "t": us["t"].replace("간밤", notes_ai.night(d))}]
    c = {i["k"]: i["c"] for i in d["idx"]}
    notes["headline"] = f"코스피 {notes_ai.sgn(c['KOSPI'])} · 코스닥 {notes_ai.sgn(c['KOSDAQ'])}, {notes_ai.night(d)} 나스닥 {notes_ai.sgn(c['^IXIC'])}"
    notes["mode"] = "live"
    json.dump(notes, open(npth, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    SITE.mkdir(exist_ok=True)
    r = subprocess.run([PY, str(COL / "build_page.py"), str(bp), str(npth), str(SITE / "index.html")], cwd=COL, capture_output=True, text=True, encoding="utf-8", env=ENV)
    if r.returncode != 0:
        log("STOP, build failed:", (r.stderr or r.stdout).strip()[-300:]); return 2
    for f in (ROOT / "app").iterdir():
        if f.suffix != ".txt": shutil.copyfile(f, SITE / f.name)
    log(f"live {d['live']['t']} ({'open' if d['live']['open'] else 'closed'})")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(rebuild() if "--rebuild" in sys.argv else live() if "--live" in sys.argv else main())
