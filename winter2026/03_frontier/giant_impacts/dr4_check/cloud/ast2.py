import pandas as pd,numpy as np
exec(open("an.py").read().split("rng=np.random")[0].split("ids=dict")[0].split("d=pd.read_csv")[0])
src=open("an.py").read(); exec("def transits"+src.split("def transits")[1].split("rng=np.random")[0])
x=transits("cand1");co,res,use,jit,A=fit(x);x=x[use].reset_index(drop=True);A=A[use]
lc=pd.read_csv(R+"/cand1_lc.csv");g=lc[lc.band=="G"];base=g[g.year<2018.4].mag.median()
dG=np.array([g.mag.values[np.argmin(abs(g.year.values-t))]-base if np.min(abs(g.year.values-t))<2e-4 else np.nan for t in x.t])
ok=np.isfinite(dG);x=x[ok];A=A[ok];dG=dG[ok]
f=np.where(x.t>2018.4,1-10**(0.4*dG),0.0)
sg=np.sqrt(x.e.values**2+jit**2)
B=np.column_stack([A,f*np.sin(x.th),f*np.cos(x.th)])/sg[:,None]
c=np.linalg.lstsq(B,x.y/sg,rcond=None)[0];cv=np.linalg.inv(B.T@B)
c0=np.linalg.lstsq(A/sg[:,None],x.y/sg,rcond=None)[0]
r0=x.y/sg-(A/sg[:,None])@c0; r1=x.y/sg-B@c
chi=(r0**2).sum()-(r1**2).sum()
d=c[5:7];e=np.sqrt(np.diag(cv)[5:7])
print("n",len(x),"max f",f.max(),"offset of new light dRA %.2f+-%.2f dDec %.2f+-%.2f mas"%(d[0],e[0],d[1],e[1]),"dchi2",chi,"p",np.exp(-chi/2),"chi2red",(r1**2).sum()/(len(x)-7))
ev=(x.t>2018.44)&(x.t<2018.45); res0=(x.y-A@c0)[ev]; print("event transit residuals mas",res0.round(3).tolist(),sg[ev].round(3).tolist())
