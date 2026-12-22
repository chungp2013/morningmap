"""Test only: replays data conditions from real downloads. CASE env: nocap, A, B, C, D."""
import os
CASE = os.environ.get("CASE")
if CASE:
    import pandas as pd, FinanceDataReader as fdr, yfinance as yf
    if CASE == "nocap":
        real_list, real_csv, url0 = fdr.StockListing, pd.read_csv, "/2026-12-2"
        def StockListing(m, *a, **k):
            if m == "KRX-DESC": return real_list(m, *a, **k)
            d = real_list(m, *a, **k); d["Marcap"] = float("nan"); print("TEST: list without caps", m, len(d), flush=True); return d
        def read_csv(u, *a, **k):
            u = str(u); new = "listing/krx/2026-12-23" in u or "listing/krx/2026-12-22" in u
            d = real_csv(u.replace("2026-12-23", "2026-12-22") if new else u, *a, **k)
            if new: d["Marcap"] = float("nan")
            return d
        fdr.StockListing, pd.read_csv = StockListing, read_csv
    else:
        TODAY = pd.Timestamp("2026-12-22"); F = {"Open", "High", "Low", "Close", "Adj Close"}
        real_dl, real_dr = yf.download, fdr.DataReader
        def dr(*a, **k): d = real_dr(*a, **k); return d[d.index < TODAY]
        def dl(t, *a, **k):
            d = real_dl(t, *a, **k); L = [t] if isinstance(t, str) else list(t)
            if not any(x.endswith((".KS", ".KQ")) or x in ("^KS11", "^KQ11") for x in L) or k.get("interval"): return d
            if TODAY not in d.index: print("TEST: no bar", L[:2]); return d
            ix = L[0].startswith("^")
            if CASE == "A" or (CASE == "B" and not ix): return d[d.index < TODAY]
            d = d.copy(); fld = lambda c: next(x for x in (c if isinstance(c, tuple) else (c,)) if x in F | {"Volume"})
            tk = lambda c: next((x for x in (c if isinstance(c, tuple) else ()) if x not in F | {"Volume"}), "")
            gone = set(L[3::4]) if CASE == "C" and not ix else set()
            full = d.loc[TODAY].copy()
            for c in d.columns:
                f = fld(c)
                o = c
                if f in F and f != "Open":
                    o = tuple("Open" if x == f else x for x in c) if isinstance(c, tuple) else "Open"
                    d.loc[TODAY, c] = full[o] if o in full.index else full[c]     # price = first trade of the day
                if tk(c) in gone: d.loc[TODAY, c] = float("nan")
                if CASE == "D" and f in ("Open", "High", "Low"): d.loc[TODAY, c] = float("nan")
            return d
        yf.download, fdr.DataReader = dl, dr
