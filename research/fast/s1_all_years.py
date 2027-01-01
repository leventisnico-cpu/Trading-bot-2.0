"""S1 on all years to 2023 with costs in cents a share. Usage: python3 s1_all_years.py OLD_CSV_FOLDER NEW_CSV_FOLDER"""
import sys
import numpy as np, pandas as pd
from run import grid, load_astral, r1
from copy_run import daily
d=pd.concat([load_astral(sys.argv[1]),load_astral(sys.argv[2])]).drop_duplicates('t').sort_values('t'); d=d[d.t<pd.Timestamp('2024-01-01',tz='UTC')]
a,days,last=grid(d,5,True); _,sz=daily(a,last); tr=r1(a,last,5); tr=tr[tr[:,0]>=15]; i=tr[:,0].astype(int)
print(len(days),len(tr),len(tr)/len(days), 'days with trade',len(set(i))/len(days),'avg size',np.nanmean(sz[15:]))
px=np.array([a[0][k,0] for k in range(len(days))])
for name,cost in (('1 cent a share',0.01/px[i]),('2 cents',0.02/px[i]),('0.6 bp',np.full(len(i),.6e-4))):
  t=tr[:,2]-2*cost
  for f in (1,.25,.125):
    n=np.zeros(len(days)); np.add.at(n,i,t*sz[i]*f); s=pd.Series(n[15:],pd.to_datetime(np.array(days[15:]))); e=s.cumsum()
    T=s.mean()/s.std()*len(s)**.5; m=s.groupby(s.index.to_period('M')).sum(); y=s.groupby(s.index.year).sum()
    print(name,f,'t %.2f sh %.2f yr %.1f fall %.1f worst day %.2f months+ %.0f%% years+ %d/%d net/trade %.2f'%(T,T/len(s)**.5*252**.5,s.mean()*25200,(e.cummax().clip(lower=0)-e).max()*100,s.min()*100,(m>0).mean()*100,(y>0).sum(),len(y),t.mean()*1e4))
  print((y*800).round(0).to_dict()); b=np.convolve(t,np.ones(100),'valid'); print('100 trades up',(b>0).mean(),'sd per trade bp',t.std()*1e4,'win',(t>0).mean())
