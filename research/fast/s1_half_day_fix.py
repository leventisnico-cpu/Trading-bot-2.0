"""S1 with the usual move taken from the last 14 sessions that had that time of day. Usage: python3 s1_half_day_fix.py OLD_CSV_FOLDER NEW_CSV_FOLDER"""
import sys
import numpy as np, pandas as pd, run
def usual2(x,n=14):
    out=np.full(x.shape,np.nan)
    for j in range(x.shape[1]):
        s=pd.Series(x[:,j]); v=s.dropna().rolling(n).mean()
        out[:,j]=v.reindex(s.index).ffill().shift(1).to_numpy()
    return out
from copy_run import daily
d=pd.concat([run.load_astral(sys.argv[1]),run.load_astral(sys.argv[2])]).drop_duplicates('t').sort_values('t'); d=d[d.t<pd.Timestamp('2024-01-01',tz='UTC')]
a,days,last=run.grid(d,5,True); _,sz=daily(a,last); px=a[0][:,0]; D=pd.to_datetime(np.array(days))
for nm,f in (('old',run.usual),('fixed',usual2)):
    run.usual=f; tr=run.r1(a,last,5); tr=tr[tr[:,0]>=15]; i=tr[:,0].astype(int)
    for cn,c in (('1c',.01/px[i]),('0.6bp',np.full(len(i),.6e-4))):
        t=tr[:,2]-2*c; x=np.zeros(len(D)); np.add.at(x,i,t*sz[i]); s=pd.Series(x[15:],D[15:]); e=s.cumsum()
        T=lambda s:s.mean()/s.std()*len(s)**.5; y=s.groupby(s.index.year).sum()
        fall=(e.cummax().clip(lower=0)-e).max()*100
        print(nm,cn,len(tr),'won %.1f net %.2f t %.2f sh %.2f yr %.2f fall %.1f (1/8: yr %.2f fall %.1f worst %.2f) up %d/%d'%((t>0).mean()*100,t.mean()*1e4,T(s),T(s)/len(s)**.5*252**.5,s.mean()*25200,fall,s.mean()*3150,fall/8,s.min()*12.5,(y>0).sum(),len(y)),'100up %.0f'%((np.convolve(t,np.ones(100),'valid')>0).mean()*100),'t old/new period %.2f %.2f'%(T(s[:'2015-11-16']),T(s['2015-12-09':])))
