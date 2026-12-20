import warnings, json; warnings.filterwarnings("ignore")
import FinanceDataReader as fdr, yfinance as yf
out={}
for m in ["KOSPI","KOSDAQ"]:
    d=fdr.StockListing(m).sort_values("Marcap",ascending=False).head(20)
    out[m]=[{"n":r.Name,"c":round(float(r.ChangesRatio),2),"cap":round(r.Marcap/1e12,1)} for r in d.itertuples()]
try:
    desc=fdr.StockListing("KRX-DESC"); print("KRX-DESC cols",desc.columns.tolist()[:12])
except Exception as e: print("KRX-DESC ERR",repr(e)[:200])
T=["NVDA","AAPL","MSFT","AMZN","GOOGL","META","AVGO","TSLA","NFLX","COST","AMD","PLTR","ASML","CSCO","TMUS","AZN","INTU","QCOM","PEP","LIN","ISRG","TXN","AMGN","ADBE","SHOP","BKNG","MU","AMAT","PDD","ARM"]
px=yf.download(T,period="5d",progress=False)["Close"].dropna(how="all")
chg=(px.iloc[-1]/px.iloc[-2]-1)*100
n=[]
for t in T:
    try: cap=yf.Ticker(t).fast_info["market_cap"]/1e9
    except Exception: cap=None
    n.append({"n":t,"c":round(float(chg[t]),2),"cap":round(cap) if cap else None})
out["NASDAQ"]=sorted(n,key=lambda x:-(x["cap"] or 0))[:20]
ix=yf.download(["^KS11","^KQ11","^IXIC"],period="5d",progress=False)["Close"].dropna()
out["idx"]={k:[round(float(ix[k].iloc[-1]),2),round(float((ix[k].iloc[-1]/ix[k].iloc[-2]-1)*100),2),str(ix.index[-1].date())] for k in ix.columns}
json.dump(out,open("snap.json","w",encoding="utf-8"),ensure_ascii=False)
print(json.dumps(out["idx"]),out["KOSPI"][:3],out["NASDAQ"][:3])
