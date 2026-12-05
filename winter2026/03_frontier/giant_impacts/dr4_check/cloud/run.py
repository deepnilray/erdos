import sys,os,importlib,pandas as pd
sys.path.append("/home/claude/erdos/winter2026/03_frontier/giant_impacts/dr4_check")
import dr4check as D
from bulk import *
D.OUT="/home/claude/erdos/winter2026/03_frontier/giant_impacts/dr4_check/results_cloud"; os.makedirs(D.OUT,exist_ok=True)
p=P("Photometry/EpochPhotometry")
from concurrent.futures import ThreadPoolExecutor
def fb(ids):
    with ThreadPoolExecutor(6) as ex: out=list(ex.map(lambda s:p.get(int(s),D.COLS),ids))
    return pd.concat([o for o in out if len(o)])
D.fetch_bulk=fb
D.ARI=D.ESA
exec(open("patch.py").read())
D.NSS4=[t for t in D.NSS4 if t!="nss_epoch_flags"]+["nss_acceleration_astro","vari_yso","vari_flaring_star","vari_short_timescale","vari_planetary_transit","spurious_signal"]
D.main()
