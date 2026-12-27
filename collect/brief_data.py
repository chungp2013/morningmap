"""Pull one trading day's data for the brief: KOSPI, KOSDAQ, NASDAQ-100, macro indices.
Usage: py brief_data.py OUT.json

Source choices, checked 2026-12-19 against published closes (Samsung 178,100 -0.50%, KOSPI 5,150.48):
- KRX stock prices: yfinance (.KS/.KQ) -- matched. FinanceDataReader's listing (stale snapshot) and
  DataReader (wrong 12/17 and 12/18 closes) did not, so FDR is used only for names, share counts, sectors.
- KRX indices: FinanceDataReader KS11/KQ11 -- matched; yfinance ^KS11 lagged a day.
- US stocks: yfinance daily bars; the latest daily bar can be empty the morning after, so it falls back
  to the last hourly bar of that session.
"""
import sys, json, io, pathlib, warnings, datetime as dt
warnings.filterwarnings("ignore")
import requests, pandas as pd, FinanceDataReader as fdr, yfinance as yf


def hourly(sym):
    """Per session of a US index, from hourly bars: open, high, low and last close. {date: {o,h,l,c}}"""
    try:
        h = yf.download(sym, period="5d", interval="1h", progress=False)
        if isinstance(h.columns, pd.MultiIndex): h.columns = h.columns.get_level_values(0)
        h = h.dropna(subset=["Close"])
        return {pd.Timestamp(d): {"o": float(g["Open"].iloc[0]), "h": float(g["High"].max()), "l": float(g["Low"].min()),
                                  "c": float(g["Close"].iloc[-1])} for d, g in h.groupby(h.index.date)}
    except Exception:
        return {}


def saved():
    """Official US closes from our own earlier pages: {session date: ({ticker: close}, {index: close})}. Yahoo sometimes
    drops a whole past session, and these are exact where hourly bars are off by about 0.1%."""
    res = {}
    for f in sorted((pathlib.Path(__file__).resolve().parents[1] / "data").glob("brief-20*.json"))[-8:]:
        try:
            o = json.load(open(f, encoding="utf-8")); n = o["NASDAQ"]
            if n.get("hourly"): continue
            res[pd.Timestamp(n["date"])] = ({x["n"]: x["p"] for x in o["all"]["NASDAQ"]},
                                            {i["k"]: i["v"] for i in o["idx"] if i["d"] == n["date"]})
        except Exception: pass
    return res


def all_sessions(s, k, hr):
    """Yahoo drops daily bars of US indices for hours: the newest one (the last session goes back a day) or the one
    before (the change covers two days). Put back every recent session that the hourly bars or our own pages have."""
    s = s.copy()
    for d, b in hr.items():
        if d not in s.index: s.loc[d] = SAVED.get(d, ({}, {}))[1].get(k, b["c"])
    return s.sort_index()


def closes(tickers, ref_index):
    """Return (date, last close Series, previous close Series, tickers filled from hourly bars, hourly sessions of the
    index) for the last session of ref_index."""
    day = yf.download(tickers, period="10d", progress=False, auto_adjust=False)["Close"]   # real closes, dividends not taken off
    ref = yf.download(ref_index, period="10d", progress=False)["Close"].dropna()
    ref = ref.iloc[:, 0] if isinstance(ref, pd.DataFrame) else ref
    ref_hr = hourly(ref_index)
    ref = all_sessions(ref, ref_index, ref_hr)
    d_last, d_prev = ref.index[-1], ref.index[-2]
    last, prev = (day.loc[d].copy() if d in day.index else pd.Series(dtype=float) for d in (d_last, d_prev))
    for d, x in ((d_last, last), (d_prev, prev)):
        for t, p in SAVED.get(d, ({}, {}))[0].items():
            if t in tickers and pd.isna(x.get(t)): x[t] = p
    missing = [t for t in tickers if pd.isna(last.get(t))]
    no_prev = [t for t in tickers if pd.isna(prev.get(t))]
    if missing or no_prev:                        # daily bar not filled yet -> last hourly bar
        hr = yf.download(sorted({*missing, *no_prev}), period="5d", interval="1h", progress=False, auto_adjust=False)["Close"]
        for want, d, out_s in ((missing, d_last, last), (no_prev, d_prev, prev)):
            h = hr[hr.index.date == d.date()]     # hourly index is in exchange time or UTC: same date for US hours
            for t in want:
                x = h[t].dropna() if t in h else pd.Series(dtype=float)
                if len(x): out_s[t] = x.iloc[-1]
    return d_last, last, prev, missing, ref_hr


def last_caps():
    """US market values ($B) of our newest earlier brief, for a company whose share count Yahoo does not give right now."""
    me = pathlib.Path(sys.argv[1]).resolve()
    for f in sorted((p for p in me.parent.glob("brief-20*.json") if p.resolve() != me and "." not in p.stem), reverse=True):
        rows = json.load(open(f, encoding="utf-8")).get("all", {}).get("NASDAQ")
        if rows: return {s["n"]: s["cap"] for s in rows if s["cap"]}
    return {}


def ranges(tickers, d_last):
    """Day open/high/low and 52-week high/low (from daily bars up to d_last) per ticker."""
    bars = yf.download(tickers, period="1y", progress=False, group_by="ticker", auto_adjust=False)
    res = {}
    for t in tickers:
        try:
            b = (bars[t] if isinstance(bars.columns, pd.MultiIndex) else bars).dropna(subset=["Close"])
            b = b[(b.index <= d_last) & (b.index > Y1)]  # 52 weeks back from the run day, as Investing.com counts
            if not len(b) or b.index[-1].date() != d_last.date(): continue
            r = b.iloc[-1]
            res[t] = {"o": float(r["Open"]), "h": float(r["High"]), "l": float(r["Low"]),
                      "h52": float(b["High"].max()), "l52": float(b["Low"].min())}
        except Exception: pass
    return res


def put(row, r, nd):
    if r: row.update({k: round(v, nd) if nd else int(round(v)) for k, v in r.items() if v == v})   # v != v: NaN, not in yet


def fresh(df, ysym):
    """The KRX index cache behind fdr updates only ~2x a day (about 12:55 and evening), so its last row can be
    yesterday or a midday snapshot, and a day whose evening update was missed stays a midday snapshot (24 Dec 2026).
    Yahoo's daily bar matches KRX and moves during the session: use it for every day it has, not only the latest."""
    try:
        y = yf.download(ysym, period="5d", progress=False, auto_adjust=False)
        if isinstance(y.columns, pd.MultiIndex): y.columns = y.columns.get_level_values(0)
        y = y.dropna(subset=["Close"])
        df, days, newest = df.copy(), set(df.index), df.index[-1]
        for d, r in y.iterrows():
            if d < newest and d not in days and not r["High"] > r["Low"]: continue    # a flat row for a day off, no session
            for c in ("Open", "High", "Low", "Close"):
                if r[c] == r[c]: df.loc[d, c] = float(r[c])        # NaN: not in yet
        return df.sort_index()
    except Exception:
        return df


def krx_index(ix, ysym, start):
    """Daily rows of a KRX index. fdr's KRX cache is sometimes empty for one index (KOSDAQ, 28 Dec 2026, 08:43): then Yahoo's rows."""
    try: df = fdr.DataReader(ix, start)
    except Exception: df = pd.DataFrame()
    if len(df) < 2:
        y = yf.download(ysym, start=start, progress=False, auto_adjust=False)
        if isinstance(y.columns, pd.MultiIndex): y.columns = y.columns.get_level_values(0)
        y = y.dropna(subset=["Close"])
        if len(y) < 2: return pd.DataFrame()
        df = y.loc[(y["High"] > y["Low"]) | (y.index == y.index[-1]), ["Open", "High", "Low", "Close"]]    # flat row: a day off
        print(f"{ix}: the KRX cache is empty, using Yahoo's days", file=sys.stderr)
    return fresh(df, ysym)


def seoul_dollar(days):
    """Won per dollar at Seoul's 15:30 close on these days (today, before the close: the newest rate). Yahoo's own daily
    row is the rate of about 9 am in Seoul, and its newest one the rate of this moment."""
    try:
        q = yf.download("KRW=X", period="1mo", interval="15m", progress=False)["Close"]["KRW=X"].dropna().tz_convert("Asia/Seoul")
        q = {d: q[(q.index >= pd.Timestamp(d, tz="Asia/Seoul")) & (q.index <= pd.Timestamp(f"{d} 15:15", tz="Asia/Seoul"))] for d in days}
        return pd.Series({pd.Timestamp(d): float(x.iloc[-1]) for d, x in q.items() if len(x)}, dtype=float)   # the bar of 15:15 ends at 15:30
    except Exception:
        return pd.Series(dtype=float)


CACHE = "https://raw.githubusercontent.com/FinanceData/fdr_krx_data_cache/refs/heads/master/data/listing"


def listing(market):
    """Top 200 stocks of KOSPI/KOSDAQ by market cap. The day's KRX list behind fdr can already exist early in the morning,
    but its market caps stay empty until about 12:55 KST. Until then use the newest earlier list that has them
    (needed only for names, share counts and the ranking; prices come from Yahoo)."""
    def ranked(df):
        cap = pd.to_numeric(df["Marcap"], errors="coerce")
        return df[cap > 0].sort_values("Marcap", ascending=False).head(200)
    try:
        df = ranked(fdr.StockListing(market))
        if len(df) >= 150: return df
    except Exception: pass
    mkt = {"KOSPI": "STK", "KOSDAQ": "KSQ"}[market]
    for back in range(0, 15):                     # long enough for Seollal and Chuseok
        day = dt.date.today() - dt.timedelta(days=back)
        try: df = pd.read_csv(f"{CACHE}/krx/{day}.csv", dtype={"Code": str})
        except Exception: continue                # weekend or holiday: no file
        df = ranked(df[df["MarketId"] == mkt])
        if len(df) >= 150:
            print(f"{market}: today's list has no market caps yet, using {day}", file=sys.stderr)
            return df
    raise RuntimeError(f"{market}: no KRX stock list with market caps in the last 15 days")


def descriptions():
    """Industry names per stock code. Only labels, so an older list is fine."""
    try: return fdr.StockListing("KRX-DESC").set_index("Code")
    except Exception: pass
    for back in range(0, 15):
        day = dt.date.today() - dt.timedelta(days=back)
        try: return pd.read_csv(f"{CACHE}/desc/{day}.csv", dtype={"Code": str}).set_index("Code")
        except Exception: continue
    raise RuntimeError("no KRX description list in the last 15 days")


def krx_closes():
    """Our last page after a KRX close (15:50 or later): exact closes of all companies. {} when there is none.
    Early in the morning Yahoo can have no prices for a whole market (KOSDAQ, 25 Dec 2026, until past 06:31)."""
    try:
        o = json.load(open(pathlib.Path(__file__).resolve().parents[1] / "data" / "live.json", encoding="utf-8"))
        return o if o["KOSPI"]["date"] == o["KOSDAQ"]["date"] and o["made"] >= o["KOSPI"]["date"] + " 15:50" else {}
    except Exception: return {}


def from_saved(m):
    """One market's part of the page, taken over from krx_closes()."""
    i = next(i for i in KRX["idx"] if i["k"] == m)
    out.setdefault("all", {})[m] = KRX["all"][m]
    out[m] = {**KRX[m], "sd": i["sd"], "rng": {k: i[k] for k in ("o", "h", "l", "h52", "l52") if i.get(k) is not None}}
    print(f"{m}: Yahoo has too few prices, using our own closes of {KRX[m]['date']}", file=sys.stderr)


SAVED, KRX = saved(), krx_closes()
NO_PRICE, LEFT_OUT = [], []    # companies without a price, or with an impossible change: no number is better than a wrong one
Y1 = pd.Timestamp(dt.date.today()) - pd.DateOffset(years=1)
out = {"made": dt.datetime.now().strftime("%Y-%m-%d %H:%M")}

# --- Korea
desc = descriptions()
for m, suf, ix, ysym in [("KOSPI", ".KS", "KS11", "^KS11"), ("KOSDAQ", ".KQ", "KQ11", "^KQ11")]:
    lst = listing(m)
    tick = [c + suf for c in lst["Code"]]
    # session date comes from the official index
    idx = krx_index(ix, ysym, (dt.date.today() - dt.timedelta(days=14)).isoformat())
    if len(idx) < 2 and KRX: from_saved(m); continue
    d_last, d_prev = idx.index[-1], idx.index[-2]
    if KRX and KRX[m]["date"] > str(d_last.date()): from_saved(m); continue      # Yahoo went back a day
    day = yf.download(tick, period="10d", progress=False, auto_adjust=False)["Close"]   # real closes, dividends not taken off
    gone = [t for t in tick if any(d not in day.index or pd.isna(day.loc[d].get(t)) for d in (d_last, d_prev))]
    if 0 < len(gone) < len(tick):                 # some prices missing: ask for them once more
        try: day = day.combine_first(yf.download(gone, period="10d", progress=False, auto_adjust=False)["Close"])
        except Exception: pass
    rows = []
    for r in lst.itertuples():
        t = r.Code + suf
        try: p, q = float(day.loc[d_last, t]), float(day.loc[d_prev, t])
        except Exception: p = q = float("nan")
        if pd.isna(p) or pd.isna(q): NO_PRICE.append(r.Name); continue
        if abs(p / q - 1) > .305:                 # KRX's daily limit is 30%: a split Yahoo has not worked in yet
            LEFT_OUT.append([r.Name, round((p / q - 1) * 100, 2)]); continue
        ind = desc["Industry"].get(r.Code) if r.Code in desc.index else None
        rows.append({"n": r.Name, "code": r.Code, "p": int(round(p)), "c": round((p / q - 1) * 100, 2),
                     "cap": round(r.Stocks * p / 1e12, 1), "sec": ind if isinstance(ind, str) else ""})
    if len(rows) < 150 and KRX and KRX[m]["date"] == str(d_last.date()) and len(KRX["all"][m]) > len(rows):
        mine = set(lst["Name"]); NO_PRICE[:] = [n for n in NO_PRICE if n not in mine]
        from_saved(m); continue
    if not rows: raise RuntimeError(f"{m}: Yahoo returned no prices for {d_last.date()}")
    rows.sort(key=lambda x: -x["cap"])
    rg = ranges([x["code"] + suf for x in rows], d_last)  # all 200: favourites get ranges too
    for x in rows: put(x, rg.get(x["code"] + suf), 0)
    y = krx_index(ix, ysym, (d_last - pd.Timedelta(days=370)).date().isoformat())
    y = y[(y.index <= d_last) & (y.index > Y1)]
    ixr = {"o": float(y["Open"].iloc[-1]), "h": float(y["High"].iloc[-1]), "l": float(y["Low"].iloc[-1]),
           "h52": float(y["High"].max()), "l52": float(y["Low"].min())}
    by = sorted(rows, key=lambda x: -x["c"])
    out.setdefault("all", {})[m] = rows  # search list for favourites
    out[m] = {"date": str(d_last.date()), "top": rows[:20], "up": by[:5], "dn": by[-5:][::-1],
              "adv": sum(x["c"] > 0 for x in rows), "dec": sum(x["c"] < 0 for x in rows), "n": len(rows),
              "idx": [round(float(v), 2) for v in idx["Close"].tail(6)],
              "sd": [str(d.date()) for d in idx["Close"].tail(6).index], "rng": {k: round(v, 2) for k, v in ixr.items() if v == v}}

# --- NASDAQ-100
html = requests.get("https://en.wikipedia.org/wiki/List_of_NASDAQ-100_companies",
                    headers={"User-Agent": "market-brief/0.1"}, timeout=30).text
tbl = next(t for t in pd.read_html(io.StringIO(html)) if "Ticker" in t.columns)
tick = [t.replace(".", "-") for t in tbl["Ticker"].tolist()]
names = dict(zip(tick, tbl["Company"]))
seccol = next((c for c in tbl.columns if c.startswith("ICB Industry")), None)
secs = dict(zip(tick, tbl[seccol])) if seccol else {}
d_last, last, prev, from_hourly, ixic_hr = closes(tick, "^IXIC")
rows = []
for t in tick:
    if pd.isna(last.get(t)) or pd.isna(prev.get(t)): NO_PRICE.append(t); continue
    if abs(last[t] / prev[t] - 1) > .45:          # almost surely a split Yahoo has not worked in yet
        LEFT_OUT.append([t, round(float(last[t] / prev[t] - 1) * 100, 2)]); continue
    try: cap = yf.Ticker(t).fast_info["shares"] * float(last[t]) / 1e9
    except Exception: cap = last_caps().get(t)    # no answer: the last known value, never 0
    if not cap: NO_PRICE.append(t); continue
    rows.append({"n": t, "full": str(names.get(t, t)), "p": round(float(last[t]), 2),
                 "c": round(float((last[t] / prev[t] - 1) * 100), 2), "cap": round(cap), "sec": str(secs.get(t, ""))})
if not rows: raise RuntimeError(f"NASDAQ: Yahoo returned no prices for {d_last.date()}")
rows.sort(key=lambda r: -r["cap"])
rg = ranges([r["n"] for r in rows], d_last)
for r in rows: put(r, rg.get(r["n"]), 2)
out["all"]["NASDAQ"] = rows
by = sorted(rows, key=lambda r: -r["c"])
out["NASDAQ"] = {"date": str(d_last.date()), "top": rows[:20], "up": by[:5], "dn": by[-5:][::-1],
                 "adv": sum(r["c"] > 0 for r in rows), "dec": sum(r["c"] < 0 for r in rows), "n": len(rows),
                 "hourly": len(from_hourly)}  # >0: some closes are the last hourly bar, not the official close

# --- indices & macro (6 closes for sparklines). Korean indices from FDR (yfinance lags them).
out["idx"] = []
for m, lab in [("KOSPI", "코스피"), ("KOSDAQ", "코스닥")]:
    s = out[m]["idx"]
    out["idx"].append({"k": m, "n": lab, "v": s[-1], "c": round((s[-1] / s[-2] - 1) * 100, 2),
                       "d": out[m]["date"], "spark": s, "sd": out[m].pop("sd"), **out[m].pop("rng")})
IX = {"^IXIC": "나스닥", "^GSPC": "S&P 500", "^SOX": "필라델피아 반도체", "KRW=X": "원/달러",
      "^TNX": "미 10년물"}  # WTI dropped 2026-12-20: not core to these markets, and CL=F rolls contracts
ix = yf.download(list(IX), period="10d", progress=False)["Close"]
for k, lab in IX.items():
    s = ix[k].dropna()
    if k.startswith("^"): s = all_sessions(s, k, ixic_hr if k == "^IXIC" else hourly(k))
    if k == "KRW=X":
        days = out["idx"][0]["sd"]                # the KOSPI's days
        s = seoul_dollar(days)
        if [str(d.date()) for d in s.index[-2:]] != days[-2:]: continue      # no rate is better than a wrong one
    s = s.tail(6)
    out["idx"].append({"k": k, "n": lab, "v": round(float(s.iloc[-1]), 2),
                       "c": round(float((s.iloc[-1] / s.iloc[-2] - 1) * 100), 2),
                       "d": str(s.index[-1].date()), "spark": [round(float(x), 2) for x in s], "sd": [str(d.date()) for d in s.index]})
r = ranges(["^IXIC"], d_last).get("^IXIC") or {k: v for k, v in ixic_hr.get(d_last, {}).items() if k != "c"}
if r: next(i for i in out["idx"] if i["k"] == "^IXIC").update({k: round(v, 2) for k, v in r.items()})
out["no_price"], out["left_out"] = NO_PRICE, LEFT_OUT
json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ok", {k: (out[k]["date"], out[k]["top"][0]["n"], out[k]["top"][0]["p"], out[k]["top"][0]["c"])
             for k in ["KOSPI", "KOSDAQ", "NASDAQ"]})
