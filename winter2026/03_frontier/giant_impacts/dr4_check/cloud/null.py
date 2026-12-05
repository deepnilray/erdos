import sys,numpy as np,pandas as pd,requests,time
from multiprocessing import Pool
import pyarrow.parquet as pq,pyarrow as pa
sys.path.append("/home/claude/erdos/winter2026/03_frontier/giant_impacts/flash")
from flash import score_lc
from bulk import *
from t import tap
SID=5792808347020475136
p=P("Photometry/EpochPhotometry"); p.get(SID,["source_id"])
lo,hi=0,len(p.F)-1
while lo<hi:
    mid=(lo+hi)//2
    if p.foot(mid)[-1][1]<SID: lo=mid+1
    else: hi=mid
parts=[];S=[]
cols=["source_id","g_obs_time","g_mag","g_flux_over_error"]
for i in range(lo-3,lo+4):
    r=requests.get(B+p.prod+"/"+p.F[i],timeout=600);r.raise_for_status()
    t=pq.read_table(pa.BufferReader(r.content),columns=cols);ids=t["source_id"].to_numpy()
    a,b=int(ids.min()),int(ids.max())
    s=tap(f"select source_id,phot_g_mean_mag as gmag,parallax,bp_rp from gaiadr4.gaia_source where source_id between {a} and {b} and phot_g_mean_mag between 12.5 and 14.5 and parallax>0.5 and parallax_over_error>10 and bp_rp between 0.8 and 2")
    if s is None: continue
    s=s[s.gmag+5*np.log10(s.parallax)-10>2.5+2.2*s.bp_rp]
    d=t.to_pandas(); d=d[d.source_id.isin(s.source_id)]; parts.append(d);S.append(s);print(i,len(s),len(d),flush=True)
    if sum(map(len,S))>3000: pass
D=pd.concat(parts)
def work(item):
    sid,d=item
    if len(d)==1 and np.ndim(d.g_mag.iloc[0])==1: d=d.explode(cols[1:])
    t,m,f=(d[c].to_numpy(float) for c in cols[1:]);ok=np.isfinite(t)&np.isfinite(m)&np.isfinite(f)&(f>0);t,m,e=t[ok],m[ok],1.0857/f[ok]
    if len(t)<20: return None
    r=score_lc(t,m,e);rv=score_lc(-t,m,e)
    ev=(t>3085)&(t<3085.5);pre=t<3070
    return dict(source_id=sid,score=r["score"],rev=rv["score"],A=r.get("A"),t0=r.get("t0"),tau=r.get("tau"),event_dG=np.median(m[ev])-np.median(m[pre]) if ev.any() and pre.any() else np.nan)
items=list(D.groupby("source_id"));print("stars",len(items),flush=True)
with Pool(4) as pl: R=pd.DataFrame([x for x in pl.map(work,items,chunksize=10) if x])
R.to_csv("../null_cand1.csv",index=False)
c=R[R.source_id==SID];o=R[R.source_id!=SID]
print(c.to_string());print("null n",len(o))
for th in (30,500,5000,30000,90000): print(th,(o.score>th).sum(),(o.rev>th).sum())
print("score rank",(o.score>c.score.iloc[0]).sum()+1)
x=o[o.event_dG.notna()];print("event-transit: n",len(x),"brighter than -0.1:",(x.event_dG<-0.1).sum(),"sd(MAD)",1.48*np.median(abs(x.event_dG-x.event_dG.median())),"median",x.event_dG.median())
sim=o[(o.A.between(0.07,0.17))&(o.t0.between(3070,3100))&(o.score>500)];print("lookalikes",len(sim));print(o.sort_values("score",ascending=False).head(8).to_string())
