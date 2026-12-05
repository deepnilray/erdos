import sys,pandas as pd,numpy as np
sys.path.append("/home/claude/erdos/winter2026/03_frontier/giant_impacts/flash")
from flash import score_lc
R="/home/claude/erdos/winter2026/03_frontier/giant_impacts/dr4_check/results_cloud"
rows=[]
for n in ["J060000","cand1","cand2","ASASSN-21qj"]:
    d=pd.read_csv(f"{R}/{n}_lc.csv");g=d[d.band=="G"];t=(g.year-2010)*365.25
    r=score_lc(t,g.mag,g.mag_err);r["name"]=n;rows.append(r);print(r)
X=pd.read_pickle("../dl/comps_cand1.pkl");sc=[]
for s,x in X.groupby("source_id"):
    e=0.0015*np.ones(len(x))
    tp=pd.read_pickle("../dl/comps_cand1.pkl")
    break
from bulk import *
p=P("Photometry/EpochPhotometry")
from concurrent.futures import ThreadPoolExecutor
ids=[int(s) for s in X.source_id.unique()]
with ThreadPoolExecutor(8) as ex: Y=list(ex.map(lambda s:p.get(s,["source_id","g_obs_time","g_mag","g_flux_over_error"]),ids))
for y in Y: sc.append(score_lc(y.g_obs_time,y.g_mag,1.0857/y.g_flux_over_error)["score"])
sc=np.array(sc);print("comps flash score: n",len(sc),"median",np.median(sc),"max",sc.max(),"n>30",(sc>30).sum())
pd.DataFrame(rows).to_csv(R+"/flash_scores.csv",index=False)
pd.DataFrame(dict(source_id=ids,score=sc)).to_csv(R+"/flash_scores_cand1_comps.csv",index=False)
