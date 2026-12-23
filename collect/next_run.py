"""When does the price chain act, and when does its next run start? Used by .github/workflows/prices.yml.

    python collect/next_run.py now                      -> live=true|false  brief=true|false
    python collect/next_run.py next PRICES BRIEF        -> until=EPOCH seconds of the next start, 0 = the chain ends
        PRICES: success | failure | skipped (this run's price refresh), BRIEF: true | false (this run started the brief)

Clock, KST:
  06:16-08:30 Tue-Sat  morning brief, on the site by 06:30. NASDAQ closes at 06:00 (winter) and Yahoo lags up to 15 min.
                       Checked again after 10 min, then every 40 min, while today's is not saved
  09:20-16:25 Mon-Fri  prices, every ~27 min. Yahoo's Korean prices lag ~20 min, so a run after 15:50 has the close
  otherwise            wait for the next of the two, if it is at most MAX_WAIT away (not over a weekend)
"""
import datetime as dt, json, pathlib, sys
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
KST = ZoneInfo("Asia/Seoul")
BRIEF, BRIEF_END = dt.time(6, 16), dt.time(8, 30)
OPEN, LAST_NEXT, END = dt.time(9, 20), dt.time(15, 57), dt.time(16, 25)
STEP, SOON, RETRY = dt.timedelta(minutes=25), dt.timedelta(minutes=10), dt.timedelta(minutes=40)
MAX_WAIT = dt.timedelta(hours=21)


def is_live(n): return n.weekday() < 5 and OPEN <= n.time() <= END
def is_brief(n): return 1 <= n.weekday() <= 5 and BRIEF <= n.time() <= BRIEF_END


def coming(n):
    """The next 06:16 brief (Tue-Sat) or 09:20 open (Mon-Fri) after n."""
    c = [dt.datetime.combine(n.date() + dt.timedelta(days=i), t, KST) for i in range(5) for t in (BRIEF, OPEN)]
    return min(x for x in c if x > n and (is_brief(x) or is_live(x)))


def after(n, prices, started_brief, traded):
    """Start of the next run, or None to end the chain. traded: the prices are from today (False on a holiday)."""
    if is_live(n) and n.time() <= LAST_NEXT and (traded or n.time() < dt.time(10, 30) or prices != "success"):
        return n + STEP
    again = SOON if n.time() < dt.time(6, 25) else RETRY
    if started_brief and is_brief(n + again): return n + again
    t = coming(n)
    return t if t - n <= MAX_WAIT else None


def main():
    n = dt.datetime.now(KST)
    if sys.argv[1] == "now":
        print(f"live={str(is_live(n)).lower()}")
        print(f"brief={str(is_brief(n) and not (ROOT / 'data' / f'brief-{n.date()}.json').exists()).lower()}")
        return
    try: traded = json.load(open(ROOT / "data" / "live.json", encoding="utf-8"))["KOSPI"]["date"] == str(n.date())
    except Exception: traded = False
    t = after(n, sys.argv[2], sys.argv[3] == "true", traded)
    print(f"until={int(t.timestamp()) if t else 0}")
    print(f"now {n:%a %F %H:%M}, next {t:%a %F %H:%M}" if t else f"now {n:%a %F %H:%M}, the chain ends", file=sys.stderr)


if __name__ == "__main__":
    main()
