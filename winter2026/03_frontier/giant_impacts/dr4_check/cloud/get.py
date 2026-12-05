from bulk import *
ids=dict(J060000=2891196718939580672,cand1=5792808347020475136,cand2=5808318474663998464,qj=5539970601632026752)
for prod,tag in [("Photometry/EpochPhotometry","phot"),("Golden_sample/EpochAstrometryGoldenSample","astr"),("Spectroscopy/RvsEpochParametersSingle","rv")]:
    try:
        p=P(prod); print(prod,len(p.F),p.F[0],flush=True)
        for n,s in ids.items():
            try:
                d=p.get(s); d.to_pickle(f"../dl/{tag}_{n}.pkl"); print(tag,n,d.shape,list(d.columns) if n=="J060000" else "",flush=True)
            except Exception as e: print(tag,n,"FAIL",e,flush=True)
    except Exception as e: print(prod,"FAIL",e)
