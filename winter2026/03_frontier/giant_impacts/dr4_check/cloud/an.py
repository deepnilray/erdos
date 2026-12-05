import pandas as pd,numpy as np
R="/home/claude/erdos/winter2026/03_frontier/giant_impacts/dr4_check/results_cloud"
d=pd.read_csv(R+'/cand1_lc.csv'); g=d[(d.band=='G')&(d.year>2018.0)&(d.year<2019.0)]
bp=d[d.band=='BP'];rp=d[d.band=='RP']
print(g[['year','mag','mag_err','transit_proc_flags']].to_string())
for b in ['BP','RP']:
    x=d[(d.band==b)&(d.year>2018.0)&(d.year<2018.8)];print(b,x[['year','mag','mag_err']].to_string())
ids=dict(J060000=2891196718939580672,cand1=5792808347020475136,cand2=5808318474663998464,qj=5539970601632026752)
T0=dict(J060000=2019.78,cand1=2018.4,cand2=2018.4,qj=2018.29)
def transits(n):
    a=pd.read_pickle(f"../dl/astr_{n}.pkl");rows=[]
    for _,r in a.iterrows():
        u=np.array(r.used_by_agis_al,bool); y=np.array(r.centroid_pos_al,float); e=np.array(r.centroid_pos_error_al,float)
        u&=np.isfinite(y)&np.isfinite(e)&(e>0)
        if u.sum()<3: continue
        w=1/e[u]**2; m=(w*y[u]).sum()/w.sum()
        sc=y[u].std(ddof=1)/np.sqrt(u.sum())
        t=(np.array(r.obs_time_tcb,float)[u].mean()+r.obs_time_bary_corr)/8.64e13/365.25+2010
        th=np.radians(np.nanmean(np.array(r.scan_pos_angle,float)[u]))
        rows.append((t,m,max(np.sqrt(1/w.sum()),sc),th,r.parallax_factor_al,r.g_mag,r.transit_id))
    return pd.DataFrame(rows,columns="t y e th pf g tid".split())
def fit(x,extra=None):
    t=x.t-2017.5;s=np.sin(x.th);c=np.cos(x.th)
    cols=[s,c,t*s,t*c,x.pf]+([] if extra is None else extra)
    A=np.array(cols,float).T
    use=np.ones(len(x),bool);jit=0.03
    for it in range(30):
        sg=np.sqrt(x.e.values**2+jit**2)
        co=np.linalg.lstsq(A[use]/sg[use,None],x.y.values[use]/sg[use],rcond=None)[0]
        res=x.y.values-A@co
        dof=use.sum()-A.shape[1]
        lo,hi=0,5
        for k in range(50):
            jit=(lo+hi)/2
            if np.sum((res[use]**2)/(x.e.values[use]**2+jit**2))>dof: lo=jit
            else: hi=jit
        use=np.abs(res)/np.sqrt(x.e.values**2+jit**2)<5
    return co,res,use,jit,A
rng=np.random.default_rng(1)
for n in ids:
    x=transits(n);co,res,use,jit,A=fit(x)
    x=x[use].reset_index(drop=True);res=res[use];A=A[use]
    sg=np.sqrt(x.e.values**2+jit**2)
    cov=np.linalg.inv((A/sg[:,None]).T@(A/sg[:,None]))
    print("=====",n,"transits",len(x),"rejected",(~use).sum(),"plx %.4f+-%.4f pmra %.4f pmdec %.4f jitter %.3f rms %.3f"%(co[4],cov[4,4]**.5,co[2],co[3],jit,res.std()))
    yw=x.y.values/sg;Aw=A/sg[:,None]
    def dchi(cols):
        B=np.column_stack([Aw]+[c/sg for c in cols])
        c=np.linalg.lstsq(B,yw,rcond=None)[0];cv=np.linalg.inv(B.T@B)
        c0=np.linalg.lstsq(Aw,yw,rcond=None)[0]
        return ((yw-Aw@c0)**2).sum()-((yw-B@c)**2).sum(),c[5:],cv[5:,5:]
    t=x.t.values-2017.5;s=np.sin(x.th.values);c=np.cos(x.th.values)
    dc,p,cv=dchi([.5*t*t*s,.5*t*t*c]);print(" accel dchi2(2dof) %.1f accRA %.3f+-%.3f accDec %.3f+-%.3f mas/yr2"%(dc,p[0],cv[0,0]**.5,p[1],cv[1,1]**.5))
    H=(x.t.values>T0[n]).astype(float)
    dc,p,cv=dchi([H*s,H*c]);print(" step@%.2f dchi2 %.1f (n after %d) dRA %.3f+-%.3f dDec %.3f+-%.3f mas"%(T0[n],dc,H.sum(),p[0],cv[0,0]**.5,p[1],cv[1,1]**.5))
    P=np.exp(np.linspace(np.log(20),np.log(3000),3000))/365.25
    def peak(yy):
        Q,_=np.linalg.qr(Aw);r=yy-Q@(Q.T@yy);best=(0,0,0)
        for q in Bs:
            Qb=q;pw=((Qb.T@r)**2).sum()
            best=max(best,(pw,0,0)) if False else (pw,0,0) if pw>best[0] else best
        return best[0]
    Bs=[]
    Q,_=np.linalg.qr(Aw)
    for per in P:
        w=2*np.pi*(x.t.values)/per
        B=np.column_stack([np.cos(w)*s,np.sin(w)*s,np.cos(w)*c,np.sin(w)*c])/sg[:,None]
        B=B-Q@(Q.T@B);Bs.append(np.linalg.qr(B)[0])
    S=np.stack(Bs)
    r=yw-Q@(Q.T@yw)
    pw=(np.einsum('kij,i->kj',S,r)**2).sum(1);i=pw.argmax()
    mx=[(np.einsum('kij,i->kj',S,(lambda z:z-Q@(Q.T@z))(rng.permutation(r)))**2).sum(1).max() for _ in range(200)]
    k=np.sin(2*np.pi*x.t.values/P[i])
    print(" best circular-wobble period %.1f d dchi2 %.1f permutation FAP %.3f (null 99%% %.1f)"%(P[i]*365.25,pw[i],np.mean(np.array(mx)>=pw[i]),np.quantile(mx,.99)))
    # sensitivity: injected sinusoid amplitude recovered above null 99%
    thr=np.quantile(mx,.99)
    for Pd in (100,500,1500):
        for amp in (0.03,0.05,0.08,0.12,0.2,0.3):
            ok=0
            for _ in range(40):
                ph=rng.uniform(0,6.28,2);w=2*np.pi*x.t.values/(Pd/365.25)
                z=rng.permutation(r)+amp*(np.cos(w+ph[0])*s+np.sin(w+ph[0])*c)/sg
                z=z-Q@(Q.T@z)
                ok+=(np.einsum('kij,i->kj',S,z)**2).sum(1).max()>thr
            if ok>=36: break
        print("  P=%d d: 90%% detectable semi-major amplitude ~%s mas"%(Pd,amp if ok>=36 else ">0.3"))
    pd.DataFrame(dict(year=x.t,al_residual_mas=res,al_err_mas=sg,scan_angle_rad=x.th,g_mag=x.g,transit_id=x.tid)).to_csv(f"{R}/{n}_astrom_resid.csv",index=False)
    v=pd.read_pickle(f"../dl/rv_{n}.pkl")
    v=v[(v.rv_validity_flag)&(v.outlier_status==0)&np.isfinite(v.radial_velocity.astype(float))]
    tv=v.obs_time_rv.values/365.25+2010;rv=v.radial_velocity.values.astype(float);e=v.radial_velocity_error.values.astype(float)
    wm=lambda m:( (rv[m]/e[m]**2).sum()/(1/e[m]**2).sum(), (1/e[m]**2).sum()**-.5)
    a=wm(tv>0);chi=(((rv-a[0])/e)**2).sum()/(len(rv)-1)
    AA=np.column_stack([np.ones_like(tv),tv-tv.mean()])/e[:,None];cc=np.linalg.lstsq(AA,rv/e,rcond=None)[0];cv=np.linalg.inv(AA.T@AA)
    print(" RV valid n=%d mean %.2f+-%.2f sd %.2f chi2/dof %.2f slope %.2f+-%.2f km/s/yr"%(len(rv),a[0],a[1],rv.std(ddof=1),chi,cc[1],cv[1,1]**.5))
    if (tv>T0[n]).sum()>2: print("  before/after %s:"%T0[n],wm(tv<T0[n]),wm(tv>T0[n]),(tv>T0[n]).sum())
    od=np.abs(rv-a[0])/e; print("  max |dev|/err %.1f"%od.max())
from t import *
for n,s in ids.items():
    for tb in ["spurious_signal","vari_rotation_modulation","vari_summary","nss_multiplicity","optical_pair","vari_eclipsing_binary"]:
        q=tap(f"select * from gaiadr4.{tb} where source_id={s}")
        if q is not None and len(q): print(n,tb,q.dropna(axis=1).iloc[0].to_dict() if tb!="vari_summary" else {k:v for k,v in q.dropna(axis=1).iloc[0].to_dict().items() if k.startswith(("in_","num_selected_g","range_mag_g"))})
    q=tap(f"select a.source_id,a.phot_g_mean_mag,distance(a.ra,a.dec,b.ra,b.dec)*3600 as sep from gaiadr4.gaia_source as a, gaiadr4.gaia_source as b where b.source_id={s} and a.source_id<>{s} and distance(a.ra,a.dec,b.ra,b.dec)<{8/3600}"); print(n,"neighbours<8as",None if q is None else q.to_dict('records'))
