"""Test only. CASE=drop: Yahoo's daily bars of the last US session are missing, as on the afternoon of Dec 23."""
import os
if os.environ.get("CASE") == "drop":
    import pandas as pd, yfinance as yf
    real, GONE = yf.download, pd.Timestamp("2026-12-23")
    def dl(t, *a, **k):
        d = real(t, *a, **k); L = [t] if isinstance(t, str) else list(t)
        us = not any(x.endswith((".KS", ".KQ")) or x in ("^KS11", "^KQ11", "KRW=X") for x in L)
        if k.get("interval") or not (us or "^IXIC" in L): return d
        d = d.copy()
        for c in d.columns:
            if "KRW=X" not in (c if isinstance(c, tuple) else (c,)) and GONE in d.index: d.loc[GONE, c] = float("nan")
        return d
    yf.download = dl
