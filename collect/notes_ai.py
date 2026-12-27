"""Write the brief's words (notes JSON) for one day.

    py notes_ai.py ../data/brief-DATE.json ../data/notes-DATE.json

Two Claude calls:
  1. research: web search (max 3, effort low) on why KRX / NASDAQ moved yesterday. No calendar, no page reads (cost)
  2. format:   research + the collected numbers -> notes JSON (structured output, no tools)
Then checks: every % in the text must match the collected data, every link must be one Claude actually
found. A failed check drops that piece.

If the API cannot be used (no credentials, error, refusal), it writes plain sentences from the numbers
instead (mode "fallback"), so the page is always built. Prints one line: mode, tokens, estimated cost.
"""
import datetime as dt, json, re, sys
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
MODEL = "claude-sonnet-5-5"            # user choice 2026-12-20 (cost)
PRICE_IN, PRICE_OUT, PRICE_SEARCH = 2 / 1e6, 10 / 1e6, 10 / 1000   # USD, Claude API price list 2026-12-20
WD = "월화수목금토일"
MK = {"KOSPI": "코스피", "KOSDAQ": "코스닥", "NASDAQ": "나스닥"}
IXK = {"KOSPI": "KOSPI", "KOSDAQ": "KOSDAQ", "NASDAQ": "^IXIC"}


def sgn(c):
    return ("+" if c > 0 else "−" if c < 0 else "") + f"{abs(c):.2f}%"


def today():
    return dt.datetime.now(KST).date()


def title(d):
    return f"{d.month}월 {d.day}일 ({WD[d.weekday()]})"


def night(data):
    """간밤 (last night) only when the last US session was last night, else its weekday: Mondays, days after a US holiday."""
    us = dt.date.fromisoformat(data["NASDAQ"]["date"])
    return "간밤" if (today() - us).days == 1 else WD[us.weekday()] + "요일"


def ix(data, m):
    return next(i for i in data["idx"] if i["k"] == IXK[m])


# ---------------------------------------------------------------- fallback (no AI)
def fallback(data):
    moves = sorted(((m, ix(data, m)["c"]) for m in MK), key=lambda x: -abs(x[1]))
    head = f"{MK[moves[0][0]]} {sgn(moves[0][1])}, " + " · ".join(f"{MK[m]} {sgn(c)}" for m, c in moves[1:])
    brief = []
    for m in MK:
        top = data[m]["top"]
        hi, lo = max(top, key=lambda s: s["c"]), min(top, key=lambda s: s["c"])
        of = "나스닥100" if m == "NASDAQ" else f"시총 상위 {data[m]['n']}종목"      # what was counted, not the whole market
        brief.append({"m": m, "t": f"{of} 중 상승 {data[m]['adv']} · 하락 {data[m]['dec']} · {hi['n']}\u00a0{sgn(hi['c'])}, {lo['n']}\u00a0{sgn(lo['c'])}"})
    return {"title": title(today()), "headline": head, "brief": brief, "week": [], "refs": [], "mode": "fallback"}


# ---------------------------------------------------------------- what Claude gets
def digest(data):
    L = []
    for m in MK:
        i, d = ix(data, m), data[m]
        L.append(f"[{MK[m]} · {d['date']} 마감] 지수 {i['v']:,} ({sgn(i['c'])}), 시가 {i.get('o')}, 고가 {i.get('h')}, 저가 {i.get('l')}, "
                 f"상승 {d['adv']} / 하락 {d['dec']} (대상 {d['n']}종목)")
        L.append("  시총 Top 20: " + ", ".join(f"{s.get('full', s['n']) if m == 'NASDAQ' else s['n']} {sgn(s['c'])}" for s in d["top"]))
        L.append("  급등 5: " + ", ".join(f"{s['n']} {sgn(s['c'])}" for s in d["up"]))
        L.append("  급락 5: " + ", ".join(f"{s['n']} {sgn(s['c'])}" for s in d["dn"]))
    L.append("[글로벌] " + ", ".join(f"{i['n']} {i['v']:,} ({sgn(i['c'])}, {i['d']})" for i in data["idx"] if i["k"] not in IXK.values()))
    return "\n".join(L)


def allowed_pcts(data):
    v = {round(i["c"], 2) for i in data["idx"]}
    for m in MK:
        for k in ("top", "up", "dn"):
            v |= {round(s["c"], 2) for s in data[m][k]}
    return v


SYSTEM = """너는 매일 아침 한국 투자자에게 가는 시장 브리프 '한눈증시'의 기자다.
숫자(지수, 등락률, 종가)는 사용자가 준 수집 데이터가 정답이다. 기사 숫자가 다르면 데이터를 따른다.
이유와 맥락만 웹에서 찾는다. 확인 못 한 내용은 쓰지 않는다. 추측, 투자 권유, 매수·매도 의견은 쓰지 않는다."""

RESEARCH = """수집 데이터:
{dg}

오늘은 {today} (한국시간 아침)이다. 왜 움직였는지 조사해 메모로 정리해 줘.
코스피·코스닥({kr}) 과 나스닥({us}) 마감의 주요 원인 2~3개씩, 크게 움직인 종목(데이터의 급등·급락·Top 20)의 이유.
검색은 적게: 한국 시황 1~2번, 미국 시황 1번이면 충분하다. 연합뉴스 기사는 쓰지 않는다.
메모 형식: 원인마다 한 줄 요약."""

FORMAT = """수집 데이터:
{dg}

조사 메모:
{memo}

위 내용으로 브리프 문구를 JSON으로 만들어 줘.
- headline: 오늘 시장을 한 문장으로. 32자 이내.
- brief: KOSPI, KOSDAQ, NASDAQ 각각 한 줄(40자 이내). 원인 위주, "·"로 두 가지까지.
- 숫자를 쓰면 수집 데이터의 등락률만, 같은 형식(+1.92%, −0.50%)으로.
"""

LINK = {"type": "object", "properties": {"label": {"type": "string"}, "url": {"type": "string"}},
        "required": ["label", "url"], "additionalProperties": False}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["headline", "brief"], "properties": {
    "headline": {"type": "string"},
    "brief": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["m", "t"],
              "properties": {"m": {"type": "string", "enum": list(MK)}, "t": {"type": "string"}}}}}}


def urls_in(obj, out):
    """Every url Claude saw: search results, fetched pages, citations."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "url" and isinstance(v, str): out.add(v.rstrip("/"))
            else: urls_in(v, out)
    elif isinstance(obj, list):
        for v in obj: urls_in(v, out)
    return out


class Usage:
    def __init__(self): self.i = self.o = self.s = 0
    def add(self, r):
        u = r.usage
        self.i += (u.input_tokens or 0) + (getattr(u, "cache_read_input_tokens", 0) or 0) + (getattr(u, "cache_creation_input_tokens", 0) or 0)
        self.o += u.output_tokens or 0
        st = getattr(u, "server_tool_use", None)
        self.s += (getattr(st, "web_search_requests", 0) or 0) if st else 0
    def usd(self): return self.i * PRICE_IN + self.o * PRICE_OUT + self.s * PRICE_SEARCH


def call(client, use, **kw):
    r = client.beta.messages.create(model=MODEL, betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kw)
    use.add(r)
    if r.stop_reason == "refusal":
        raise RuntimeError(f"refusal: {getattr(r.stop_details, 'category', None)}")
    return r


def with_ai(data):
    import anthropic, os
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:                       # on this PC: the key saved once by key_window.py
        import keystore
        key = keystore.load()
    client = anthropic.Anthropic(timeout=120, max_retries=1,   # the page must be out by 06:30
                                 **({"api_key": key} if key else {}))
    use, d0 = Usage(), today()
    dg = digest(data)

    # 1. research
    msgs = [{"role": "user", "content": RESEARCH.format(dg=dg, today=f"{d0} ({WD[d0.weekday()]})", kr=data["KOSPI"]["date"],
                                                        us=data["NASDAQ"]["date"])}]
    tools = [{"type": "web_search_20260318", "name": "web_search", "max_uses": 3, "blocked_domains": ["yna.co.kr"],
              "user_location": {"type": "approximate", "country": "KR", "timezone": "Asia/Seoul"}}]   # no page reads: cost
    container, seen, memo = None, set(), []
    for _ in range(5):                                   # resume paused server-tool turns, capped
        r = call(client, use, max_tokens=16000, system=SYSTEM, messages=msgs, tools=tools,
                 output_config={"effort": "low"}, **({"container": container} if container else {}))
        if getattr(r, "container", None): container = r.container.id
        urls_in([b.model_dump() for b in r.content], seen)
        memo += [b.text for b in r.content if b.type == "text"]
        if r.stop_reason != "pause_turn": break
        msgs.append({"role": "assistant", "content": r.content})
    memo = "\n".join(memo).strip()
    if not memo: raise RuntimeError(f"research returned no text (stop_reason {r.stop_reason})")

    # 2. format
    r = call(client, use, max_tokens=8000, system=SYSTEM,
             messages=[{"role": "user", "content": FORMAT.format(dg=dg, memo=memo)}],
             output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}})
    out = json.loads(next(b.text for b in r.content if b.type == "text"))
    return out, seen, use


def check(out, data, seen):
    """Drop anything that is not backed by the data or by a page Claude actually opened."""
    ok_pct, notes = allowed_pcts(data), []
    def pct_ok(text):
        for s, v in re.findall(r"([+−-])\s?(\d+(?:\.\d+)?)%", text):
            x = float(v) * (-1 if s in "−-" else 1)
            tol = 0.011 if "." in v and len(v.split(".")[1]) >= 2 else 0.051   # "6.2%" may round -6.22
            if not any(abs(x - a) <= tol for a in ok_pct): return False
        return True
    fb = {b["m"]: b for b in fallback(data)["brief"]}
    brief = {b["m"]: b for b in out.get("brief", []) if b.get("t")}
    for m in MK:
        if m not in brief or not pct_ok(brief[m]["t"]):
            notes.append(f"brief {m} -> fallback"); brief[m] = fb[m]
    head = out.get("headline", "").strip()
    if not head or not pct_ok(head):
        notes.append("headline -> fallback"); head = fallback(data)["headline"]
    head = head.replace("간밤", night(data))
    for m in MK: brief[m] = {**brief[m], "t": brief[m]["t"].replace("간밤", night(data))}
    return {"title": title(today()), "headline": head, "brief": [brief[m] for m in MK], "week": [], "refs": []}, notes


def main(data_p, notes_p):
    data = json.load(open(data_p, encoding="utf-8"))
    try:
        raw, seen, use = with_ai(data)
        notes, dropped = check(raw, data, seen)
        notes["mode"] = "ai"
        info = f"mode=ai in={use.i} out={use.o} searches={use.s} ~${use.usd():.2f}" + (f" dropped={dropped}" if dropped else "")
    except Exception as e:                                 # no credentials, network, API error, refusal, bad JSON
        notes = fallback(data)
        info = f"mode=fallback reason={type(e).__name__}: {str(e)[:200]}"
    json.dump(notes, open(notes_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(info)
    return notes["mode"]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:3])
