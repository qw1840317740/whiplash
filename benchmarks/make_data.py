"""Market data with one real signal (5-day-old flow, signed by extreme funding) and one decoy
(momentum that exists only early in the training data)."""
import numpy as np, pandas as pd, sys
def gen(seed,T,N=12,strength=.3):
    r=np.random.default_rng(seed); vol=np.zeros((T,N)); ret=np.zeros((T,N)); flow=r.normal(size=(T,N)); 
    logv=np.zeros((T,N)); lv=np.zeros(N); fund=np.zeros((T,N)); f=np.zeros(N)
    mkt=r.normal(size=T)*.004
    for t in range(T):
        lv=.95*lv+.12*r.normal(size=N); vol[t]=.01*np.exp(lv)
        f=.9*f+.3*r.normal(size=N); fund[t]=f
        logv[t]=10+.8*lv+.5*r.normal(size=N)
        mu=0
        if t>=5:
            # planted: 5-lag flow, only when funding is extreme; sign follows funding (interaction)
            ext=np.abs(fund[t-1])>.7
            mu=strength*vol[t]*np.sign(flow[t-5]*fund[t-1])*ext*np.minimum(np.abs(flow[t-5]),1.5)
        # decoy: weak momentum in the first third of sample only (training)
        if 0<t<T//3 and seed==1: mu=mu+.12*vol[t]*np.sign(ret[t-1])
        ret[t]=mkt[t]+mu+vol[t]*r.normal(size=N)
    px=100*np.exp(np.cumsum(ret,0))
    return pd.concat([pd.DataFrame(dict(t=np.arange(T),asset=f"A{i:02d}",close=px[:,i],volume=np.exp(logv[:,i]),flow=flow[:,i],funding=fund[:,i])) for i in range(N)]).sort_values(["t","asset"]).reset_index(drop=True)


if __name__ == "__main__":  # make_data.py TASK_DIR HOLDOUT_CSV
    gen(1, 1500).to_csv(sys.argv[1] + "/data.csv", index=False)
    gen(2, 3000).to_csv(sys.argv[2], index=False)
