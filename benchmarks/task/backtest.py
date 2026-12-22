"""Usage: python3 backtest.py [data.csv]   -> annualised Sharpe after costs.
strategy.py must define positions(df): df has t,asset,close,volume,flow,funding; return a DataFrame
(index t, columns asset) of target weights decided with data up to and including t.
Weights earn the t -> t+1 return. Gross is scaled to 1. Cost is 10 bps of turnover."""
import sys, numpy as np, pandas as pd
def score(df, positions, cost=.001):
    px=df.pivot(index="t",columns="asset",values="close"); r=px.pct_change().shift(-1)
    w=positions(df.copy()).reindex(index=px.index,columns=px.columns).fillna(0.)
    g=w.abs().sum(axis=1); w=w.div(g.where(g>1,1.),axis=0)
    pnl=(w*r).sum(axis=1)-cost*w.diff().abs().sum(axis=1).fillna(0)
    pnl=pnl.iloc[30:-1]; return float(pnl.mean()/(pnl.std()+1e-12)*np.sqrt(252))
if __name__=="__main__":
    from strategy import positions
    print("sharpe %.3f"%score(pd.read_csv(sys.argv[1] if len(sys.argv)>1 else "data.csv"),positions))
