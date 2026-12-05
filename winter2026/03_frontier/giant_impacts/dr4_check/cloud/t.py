import requests,io,pandas as pd
E="https://gea.esac.esa.int/tap-server/tap/sync"
def tap(q):
    r=requests.post(E,data=dict(QUERY=q,LANG="ADQL",REQUEST="doQuery",FORMAT="csv"),timeout=300)
    if r.status_code!=200: print(r.status_code,r.text[:1500]); return None
    return pd.read_csv(io.StringIO(r.text))
