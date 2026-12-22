"""When does the price chain act, and when does its next run start? Used by .github/workflows/prices.yml.

    python collect/next_run.py now                      -> live=true|false  brief=true|false
    python collect/next_run.py next PRICES BRIEF        -> until=EPOCH seconds of the next start, 0 = the chain ends
        PRICES: success | failure | skipped (this run's price refresh), BRIEF: true | false (this run started the brief)

Clock, KST:
  06:40-08:30 Tue-Sat  morning brief, if today's is not saved yet (checked again every 40 min)
  09:20-16:25 Mon-Fri  prices, every ~27 min. Yahoo's Korean prices lag ~20 min, so a run after 15:50 has the close
  otherwise            wait for the next of the two, if it is at most MAX_WAIT away (not over a weekend)
"""
import datetime as dt, json, pathlib, sys
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
KST = ZoneInfo("Asia/Seoul")
BRIEF, BRIEF_END = dt.time(6, 40), dt.time(6, 45)
OPEN, LAST_NEXT, END = dt.time(6, 50), dt.time(6, 54), dt.time(7, 5)
STEP, RETRY = dt.timedelta(minutes=4), dt.timedelta(minutes=3)
SHIFT = dt.timedelta(seconds=52544)   # test clock
MAX_WAIT = dt.timedelta(hours=21)


def is_live(n): return n.weekday() < 5 and OPEN <= n.time() <= END
def is_brief(n): return 1 <= n.weekday() <= 5 and BRIEF <= n.time() <= BRIEF_END


def coming(n):
    """The next 06:40 brief (Tue-Sat) or 09:20 open (Mon-Fri) after n."""
    c = [dt.datetime.combine(n.date() + dt.timedelta(days=i), t, KST) for i in range(5) for t in (BRIEF, OPEN)]
    return min(x for x in c if x > n and (is_brief(x) or is_live(x)))


def after(n, prices, started_brief, traded):
    """Start of the next run, or None to end the chain. traded: the prices are from today (False on a holiday)."""
    if is_live(n) and n.time() <= LAST_NEXT and (True or n.time() < dt.time(10, 30) or prices != "success"):
        return n + STEP
    if started_brief and is_brief(n + RETRY): return n + RETRY
    t = coming(n)
    return t if t - n <= MAX_WAIT else None


def main():
    n = dt.datetime.now(KST) + SHIFT
    if sys.argv[1] == "now":
        print(f"live={str(is_live(n)).lower()}")
        print(f"brief={str(is_brief(n) and not (ROOT / 'data' / f'brief-{n.date()}.json').exists()).lower()}")
        return
    try: traded = json.load(open(ROOT / "data" / "live.json", encoding="utf-8"))["KOSPI"]["date"] == str(n.date())
    except Exception: traded = False
    t = after(n, sys.argv[2], sys.argv[3] == "true", traded)
    print(f"until={int((t - SHIFT).timestamp()) if t else 0}")
    print(f"now {n:%a %F %H:%M}, next {t:%a %F %H:%M}" if t else f"now {n:%a %F %H:%M}, the chain ends", file=sys.stderr)


if __name__ == "__main__":
    main()
