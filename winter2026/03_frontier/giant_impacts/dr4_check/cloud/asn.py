import pandas as pd,numpy as np
a=pd.read_csv("../asn.csv");print(a.columns.tolist(),len(a))
a=a[(a.mag_err<0.1)&a.mag.notna()&(a.mag<20)]
for cam in ["bf","bj","bn"]:
    d=a[a.camera==cam]; 
    pre=d[d.mjd<58260].mag.median()
    d=d[(d.mjd>58100)&(d.mjd<58700)].copy()
    edges=[58100,58200,58230,58259,58270,58282,58290,58310,58330,58360,58390,58430,58470,58520,58600,58700]
    print(cam,"pre median",pre,len(a[(a.camera==cam)&(a.mjd<58260)]))
    for l,h in zip(edges[:-1],edges[1:]):
        x=d[(d.mjd>=l)&(d.mjd<h)]
        if len(x): print(f"  {l}-{h} n={len(x)} dmag={x.mag.median()-pre:+.3f} +-{1.25*x.mag.std()/max(len(x),1)**.5:.3f}")
x=a[(a.mjd>58255)&(a.mjd<58310)].sort_values("mjd");print(x[["mjd","camera","mag","mag_err"]].to_string(index=False))
