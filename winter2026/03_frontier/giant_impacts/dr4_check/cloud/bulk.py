import requests,time,sys,pandas as pd
import fsspec,pyarrow.parquet as pq
B="https://gaia-dr4.eu-1.cdn77-storage.com/Gaia/gdr4/"
FS=fsspec.filesystem("https",client_kwargs={"trust_env":True})
def files(prod):
    t=requests.get(B+prod+"/_MD5SUM.txt",timeout=120); t.raise_for_status()
    return [l.split()[1].lstrip("./") for l in t.text.splitlines() if l.strip().endswith(".parquet")]
def retry(f):
    for k in range(5):
        try: return f()
        except Exception as e:
            err=e; print("retry",str(e)[:150],flush=True); time.sleep(8*(k+1))
    raise err
class P:
    def __init__(s,prod): s.prod=prod; s.F=files(prod); s.c={}
    def foot(s,i):
        if i not in s.c:
            def g():
                with FS.open(B+s.prod+"/"+s.F[i],block_size=2**20) as f:
                    m=pq.ParquetFile(f).metadata
                j=m.schema.names.index("source_id")
                return [(m.row_group(r).column(j).statistics.min,m.row_group(r).column(j).statistics.max) for r in range(m.num_row_groups)]
            s.c[i]=retry(g)
        return s.c[i]
    def get(s,sid,cols=None):
        lo,hi=0,len(s.F)-1
        while lo<hi:
            mid=(lo+hi)//2
            if s.foot(mid)[-1][1]<sid: lo=mid+1
            else: hi=mid
        out=[]
        for i in (lo,lo+1):
            if i>=len(s.F): break
            for r,(a,b) in enumerate(s.foot(i)):
                if a<=sid<=b:
                    def g():
                        with FS.open(B+s.prod+"/"+s.F[i],block_size=8*2**20) as f:
                            t=pq.ParquetFile(f).read_row_group(r,columns=cols)
                        import pyarrow.compute as pc
                        return t.filter(pc.equal(t["source_id"],sid)).to_pandas()
                    out.append(retry(g))
            if out and sum(map(len,out)): break
        return pd.concat(out) if out else pd.DataFrame()
