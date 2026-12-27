"""Test only, on real downloads. CASE: kq = no KOSDAQ prices for the last session (as on 25 Dec 2026), both = none for
KOSPI either, back = Yahoo and the KRX cache go back a day."""
import os
CASE = os.environ.get("CASE")
if CASE:
    import pandas as pd, yfinance as yf, FinanceDataReader as fdr
    real, dr0, GONE = yf.download, fdr.DataReader, pd.Timestamp("2026-12-24")
    def dl(t, *a, **k):
        d = real(t, *a, **k); L = [t] if isinstance(t, str) else list(t)
        if k.get("interval"): return d
        stocks = any(x.endswith(".KQ") or (CASE != "kq" and x.endswith(".KS")) for x in L)
        index = CASE == "back" and any(x in ("^KS11", "^KQ11") for x in L)
        return d[d.index != GONE] if stocks or index else d
    yf.download = dl
    if CASE == "back": fdr.DataReader = lambda *a, **k: (lambda d: d[d.index != GONE])(dr0(*a, **k))

    if CASE == "nofdr": yf.download, fdr.DataReader = real, lambda *a, **k: pd.DataFrame()
    if CASE == "noindex":
        fdr.DataReader = lambda *a, **k: pd.DataFrame()
        yf.download = lambda t, *a, **k: pd.DataFrame({c: [] for c in ("Open", "High", "Low", "Close")}) if t in ("^KS11", "^KQ11") else real(t, *a, **k)
