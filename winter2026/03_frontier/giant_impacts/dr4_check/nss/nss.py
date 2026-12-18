"""Rerun the three DR4 NSS tables that timed out (nss_multiplicity, nss_resolved_pair, nss_epoch_flags)
for the four targets, via ARI TAP async jobs (long timeout). Writes results/nss.txt. Never claims 'none' on failure."""
import io, os, sys, time, requests, pandas as pd
from urllib.parse import urljoin
ARI = "https://gaia.ari.uni-heidelberg.de/tap"
IDS = {"J060000": 2891196718939580672, "cand1": 5792808347020475136, "cand2": 5808318474663998464, "ASASSN-21qj": 5539970601632026752}
TABLES = ["nss_multiplicity", "nss_resolved_pair", "nss_epoch_flags"]
os.makedirs("results", exist_ok=True)
open("results/nss.txt", "w").close()

def run(q, limit=420):
    r = requests.post(ARI + "/async", data=dict(QUERY=q, LANG="ADQL", REQUEST="doQuery", FORMAT="csv", PHASE="RUN"),
                      allow_redirects=False, timeout=60)
    if r.status_code not in (200, 201, 202, 303) or not r.headers.get("Location"):
        return f"FAILED: create http {r.status_code} {r.text[:300]}"
    job = urljoin(ARI + "/async", r.headers["Location"])
    t0 = time.time()
    while time.time() - t0 < limit:
        try:
            pr = requests.get(job + "/phase", timeout=60)
            ph = pr.text.strip() if pr.status_code == 200 else ""
        except Exception:
            ph = ""
        if ph == "COMPLETED":
            res = requests.get(job + "/results/result", timeout=300)
            return pd.read_csv(io.StringIO(res.text)) if res.status_code == 200 else f"FAILED: result http {res.status_code}"
        if ph in ("ERROR", "ABORTED"):
            return f"FAILED: {ph} {requests.get(job, timeout=60).text[:300]}"
        time.sleep(15)
    return "FAILED: timeout"

out = []
for name, sid in IDS.items():
    for t in TABLES:
        for col in ("source_id",):
            try:
                res = run(f"SELECT * FROM gaiadr4.{t} WHERE {col}={sid}")
            except Exception as e:
                res = f"FAILED: {e}"
            if isinstance(res, str):
                out.append(f"{name} {t}: QUERY {res}")
            elif len(res) == 0:
                out.append(f"{name} {t}: 0 rows (query completed)")
            else:
                out.append(f"{name} {t}: {len(res)} rows\n{res.T.to_string()}")
            print(out[-1], flush=True)
            open("results/nss.txt", "a").write(out[-1] + "\n")
