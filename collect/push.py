"""Send today's notification to every subscribed phone (Web Push), each at the time it chose in 설정.

    python collect/push.py          (in GitHub Actions, after the page is live: waits for each phone's time, 07:00-09:00 KST)
    py collect/push.py --now        (send at once)
    py collect/push.py --test       (send a short test message at once)

Subscriptions: env PUSH_SUBSCRIPTION, one record or a JSON list of them, copied from the app's 설정 sheet:
{"t": "07:30", "s": {endpoint, keys}}  (a bare subscription object means 07:00).
Private key: env VAPID_PRIVATE_KEY, or on this PC the copy push_keys.py saved in Credential Manager.
Sends nothing when today's page was not built (holiday skip) or when either secret is missing.
"""
import datetime as dt, json, os, pathlib, sys, time
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
URL = "https://chungp2013.github.io/morningmap/"
KST = ZoneInfo("Asia/Seoul")
WD = "월화수목금토일"
TIMES = ("07:00", "07:30", "08:00", "08:30", "09:00")   # the choices in the app's 설정
MK = [("KOSPI", "코스피"), ("KOSDAQ", "코스닥"), ("^IXIC", "나스닥")]  # keys of data["idx"]


def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)


def sgn(v): return ("+" if v > 0 else "−" if v < 0 else "") + f"{abs(v):.2f}%"


def message(today):
    d = json.load(open(ROOT / "data" / f"brief-{today}.json", encoding="utf-8"))
    n = json.load(open(ROOT / "data" / f"notes-{today}.json", encoding="utf-8"))
    kr = dt.date.fromisoformat(d["KOSPI"]["date"])
    idx = {i["k"]: i for i in d["idx"]}
    moves = " · ".join(f"{lab} {sgn(idx[k]['c'])}" for k, lab in MK if k in idx)
    us = dt.date.fromisoformat(d["NASDAQ"]["date"])
    if us != kr: moves = moves.replace("나스닥 ", f"나스닥({us.month}/{us.day}) ")      # another day than the title's
    return {"title": f"한눈증시 · {kr.month}/{kr.day} ({WD[kr.weekday()]}) 마감",
            "body": f"{n['headline']}\n{moves}", "url": URL}


def subs():
    """[(time 'HH:MM', subscription), ...] sorted by time."""
    raw = os.environ.get("PUSH_SUBSCRIPTION", "").strip()
    if not raw: return []
    s = json.loads(raw)
    out = []
    for r in (s if isinstance(s, list) else [s]):
        t, sub = (r.get("t", "07:00"), r["s"]) if "s" in r else ("07:00", r)
        out.append((t if t in TIMES else "07:00", sub))
    return sorted(out, key=lambda x: x[0])


def vapid_key():
    k = os.environ.get("VAPID_PRIVATE_KEY", "").strip()
    if not k:
        sys.path.insert(0, str(ROOT / "collect"))
        import keystore
        k = keystore.load("MorningMap/VAPIDPrivateKey") or ""
    return k


def main():
    from pywebpush import webpush, WebPushException
    now = dt.datetime.now(KST)
    today = now.date()
    if "--test" in sys.argv:
        msg = {"title": "한눈증시 알림 테스트", "body": "이 알림이 보이면 설정한 시간에 매일 알림이 와요.", "url": URL}
    else:
        if not (ROOT / "site" / f"{today}.html").exists():
            log("no page today (holiday skip) -> no notification"); return 0
        msg = message(today)
    S, key = subs(), vapid_key()
    if not S or not key:
        log("skip: PUSH_SUBSCRIPTION or VAPID_PRIVATE_KEY not set"); return 0
    wait = "--now" not in sys.argv and "--test" not in sys.argv
    ok = 0
    for i, (t, sub) in enumerate(S, 1):
        if wait:
            h, m = map(int, t.split(":"))
            at, now = dt.datetime.now(KST).replace(hour=h, minute=m, second=0, microsecond=0), dt.datetime.now(KST)
            if now < at:
                log(f"phone {i}: waiting until {t} KST ({int((at - now).total_seconds())} s)")
                time.sleep((at - now).total_seconds())
        try:
            webpush(sub, json.dumps(msg, ensure_ascii=False), vapid_private_key=key,
                    vapid_claims={"sub": "https://chungp2013.github.io"}, ttl=6 * 3600, headers={"Urgency": "high"})
            ok += 1
            log(f"phone {i}: sent ({t})")
        except WebPushException as e:
            code = getattr(e.response, "status_code", None)
            log(f"phone {i}: failed ({code})" + (" - subscription expired; turn 알림 on again in the app" if code in (404, 410) else ""))
    log(f"sent to {ok}/{len(S)} phone(s): {msg['title']}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
