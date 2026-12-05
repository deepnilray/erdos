"""Candidate 1 optical step judged against the star's OWN pre-onset variability, grouped by visit."""
import numpy as np, pandas as pd
d=pd.read_csv('dr4_check/results_cloud/cand1_differential_G.csv').dropna(subset=['year','differential_dG']).sort_values('year')
d['visit']=(d.year.diff()>0.02).cumsum()   # new visit after a gap of > 7 d
v=d.groupby('visit').agg(t=('year','mean'),m=('differential_dG','median'),n=('year','size')).reset_index(drop=True)
pre,post=v[v.t<2018.4],v[v.t>=2018.4]
step=post.m.median()-pre.m.median()
print(f"transits {len(d)} visits {len(v)} pre {len(pre)} post {len(post)}")
print(f"step (visit medians) {step:+.4f}; pre sd {pre.m.std():.4f} robust sd {1.4826*np.median(abs(pre.m-pre.m.median())):.4f}")
print(f"brightest pre visit {pre.m.min()-pre.m.median():+.4f}; faintest {pre.m.max()-pre.m.median():+.4f}; post visits brighter than brightest pre: {(post.m<pre.m.min()).sum()}/{len(post)}")
rng=np.random.default_rng(1)
for block in (0,0.25,0.5,1.0):   # years; 0 = single visits
    def blocks(x):
        k=np.arange(len(x)) if block==0 else ((x.t-x.t.min())//block).to_numpy()
        return [x.m.to_numpy()[k==u] for u in np.unique(k)]
    B,A=blocks(pre),blocks(post)
    s=[np.median(np.concatenate([A[i] for i in rng.integers(len(A),size=len(A))]))-np.median(np.concatenate([B[i] for i in rng.integers(len(B),size=len(B))])) for _ in range(20000)]
    print(f"bootstrap block {block} yr: blocks {len(B)}/{len(A)} se {np.std(s):.4f} step/se {step/np.std(s):.1f} 99% [{np.percentile(s,0.5):+.4f},{np.percentile(s,99.5):+.4f}]")
# own-history null: windows inside the pre-onset data, same length as the post segment or shorter
for L in (0.5,1.0,1.6):
    st=[]
    for t0 in pre.t:
        w=pre[(pre.t>=t0)&(pre.t<t0+L)]; r=pre.drop(w.index)
        if t0+L<=2018.4+1e-9 and len(w)>=3: st.append(w.m.median()-r.m.median())
    st=np.array(st); print(f"pre-onset windows {L} yr: n {len(st)} (overlapping) most negative {st.min():+.4f} max abs {abs(st).max():.4f}")
sp=d[(d.year>2018.43)&(d.year<2018.47)]
print("spike transits",len(sp),"span h",round((sp.year.max()-sp.year.min())*8766,1),(sp.differential_dG-pre.m.median()).round(3).tolist())
