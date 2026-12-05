import pandas as pd,numpy as np
from bulk import *
sys.path.append("/home/claude/erdos/winter2026/03_frontier/giant_impacts/dr4_check")
R="/home/claude/erdos/winter2026/03_frontier/giant_impacts/dr4_check/results_cloud"
C=pd.read_csv(R+"/cand1_comps.csv"); ids=[int(s) for s in C.source_id]
p=P("Photometry/EpochPhotometry")
from concurrent.futures import ThreadPoolExecutor
cols=["source_id","g_obs_time","g_mag","bp_mag","rp_mag","transit_id"]
X=pd.read_pickle("../dl/comps_cand1.pkl")
X=X.reset_index(drop=True)
X.to_pickle("../dl/comps_cand1.pkl")
t=pd.read_pickle("../dl/phot_cand1.pkl")
X["y"]=2010+X.g_obs_time/365.25; t["y"]=2010+t.g_obs_time/365.25
for df in (X,t):
    pass
base={}
rows=[]
for s,d in X.groupby("source_id"):
    pre=d[d.y<2018.4]
    for b in ("g_mag","bp_mag","rp_mag"): X.loc[d.index,"d"+b]=d[b]-pre[b].median()
for _,r in t[(t.y>2018.15)&(t.y<2018.75)].sort_values("y").iterrows():
    m=X[np.abs(X.g_obs_time-r.g_obs_time)<0.02]
    pre=t[t.y<2018.4]
    print("%.5f t=%.4f target dG %+.4f dBP %+.4f dRP %+.4f | comps same visit n=%d median dG %+.4f sd %.4f min %+.4f dBP %+.4f dRP %+.4f"%(r.y,r.g_obs_time,r.g_mag-pre.g_mag.median(),r.bp_mag-pre.bp_mag.median(),r.rp_mag-pre.rp_mag.median(),len(m),m.dg_mag.median(),m.dg_mag.std(),m.dg_mag.min(),m.dbp_mag.median(),m.drp_mag.median()))
n=0
big=[]
for s,d in X.groupby("source_id"):
    m=d[(d.g_obs_time>3085)&(d.g_obs_time<3085.5)].dg_mag.median(); big.append(m)
big=np.array(big);big=big[np.isfinite(big)]
print("event transits per comp: n",len(big),"median",np.median(big),"sd",big.std(),"min",big.min(),"max",big.max())
out=X[["source_id","y","dg_mag","dbp_mag","drp_mag"]]
t["dg"]=t.g_mag-t[t.y<2018.4].g_mag.median()
o=[]
for _,r in t.sort_values("y").iterrows():
    m=X[np.abs(X.g_obs_time-r.g_obs_time)<0.02].dg_mag; o.append((r.y,r.g_obs_time,r.dg,m.median(),m.std(),len(m),r.dg-m.median()))
pd.DataFrame(o,columns="year gaia_time target_dG comps_median_dG comps_sd n_comps differential_dG".split()).to_csv(R+"/cand1_differential_G.csv",index=False)
