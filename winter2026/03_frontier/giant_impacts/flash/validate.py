"""Multi-file validation of the DR4 flash search with cleaned transits. Gate below is FIXED before any run.
Usage: validate.py shard K N   |   validate.py gate
Clean transit (rule A2 of review/README.md, without VariEpochFlags): g_n_obs >= 7, <= 2 AF CCDs with
phot_ccd_proc_flags & 0x13F, transit_proc_flags without 0x8000 and (p & 15) not in 1,2,3, transit_acq_flags & 15 == 0.
Pass of a star: score > thr and 0.01 <= A <= 0.20.  Null: the same on time-reversed light curves.
Threshold: lowest of GRID with reversed pass fraction <= 0.1 % on the even-numbered files.
GATE (odd-numbered files): reversed pass fraction <= 0.3 %, recovery of injected A=0.05, tau=300 d >= 50 %,
and the cleaned light curve of candidate 1 passes at that threshold."""
import os, sys, gzip, json, glob, time
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np, pandas as pd, requests
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "dr4_check")]
from flash import score_lc
from dr4check import BULK, files, locate
from pilot import stars, work

OUT = os.path.join(HERE, "validate_results")
NFILES = 40
GRID = [30, 50, 100, 200, 500, 1000, 3000, 10000]
CAND1 = 5792808347020475136
COLS = ["source_id", "g_obs_time", "g_mag", "g_flux_over_error", "g_n_obs", "transit_acq_flags",
        "transit_proc_flags", "phot_ccd_proc_flags"]

def clean_mask(d):
    bad = np.array([sum((int(v) & 0x13F) != 0 for v in list(f)[1:10] if v is not None and v == v) for f in d.phot_ccd_proc_flags], int)
    p = d.transit_proc_flags.fillna(0).to_numpy().astype(np.int64)
    a = d.transit_acq_flags.fillna(0).to_numpy().astype(np.int64)
    return ((d.g_n_obs.to_numpy() >= 7) & (bad <= 2) & ((p & 0x8000) == 0) & ~np.isin(p & 15, [1, 2, 3]) & ((a & 15) == 0)
            & np.isfinite(d.g_obs_time.to_numpy(float)) & np.isfinite(d.g_mag.to_numpy(float)) & (d.g_flux_over_error.to_numpy(float) > 0))

def load(rel, want=None):
    """Download one bulk file to /tmp/val.parquet; return rows of wanted sources, or (None, source_id min, max)."""
    import pyarrow.parquet as pq
    local = "/tmp/val.parquet"
    for k in range(5):
        try:
            with requests.get(BULK + rel, stream=True, timeout=300) as r:
                r.raise_for_status()
                with open(local, "wb") as fh:
                    for c in r.iter_content(8 << 20): fh.write(c)
            pf = pq.ParquetFile(local); break
        except Exception as e:
            print("download retry", rel, e, flush=True); time.sleep(20 * (k + 1))
    else: raise RuntimeError("download failed " + rel)
    ids = pf.read(columns=["source_id"]).column(0).to_numpy()
    if want is None: return None, int(ids.min()), int(ids.max())
    return load_local(want)

def items_from(D):
    out = []; raw = kept = 0
    for sid, d in D.groupby("source_id"):
        m = clean_mask(d); raw += len(d); kept += int(m.sum()); d = d[m]
        if len(d) >= 20:
            out.append((int(sid), d.g_obs_time.to_numpy(float), d.g_mag.to_numpy(float), 1.0857 / d.g_flux_over_error.to_numpy(float), True))
    return out, raw, kept

def shard(k, n):
    from multiprocessing import Pool
    os.makedirs(OUT, exist_ok=True)
    F = files(); pick = np.linspace(100, len(F) - 100, NFILES).astype(int)
    failed = []
    if k == 0:
        loc = locate(CAND1); assert loc, "candidate 1 not located"
        items, raw, kept = items_from(load(F[loc[0]], [CAND1])); assert items, "candidate 1 has no clean light curve"
        r = work(items[0][:4] + (False,)); r.update(raw=raw, kept=kept)
        json.dump({a: float(b) for a, b in r.items()}, open(os.path.join(OUT, "cand1.json"), "w"))
        print("candidate 1", r, flush=True)
    for j in range(k, NFILES, n):
        i = int(pick[j])
        try:
            _, lo, hi = load(F[i]); S = stars(lo, hi)
            items, raw, kept = items_from(load_local(S.source_id.to_numpy(np.int64)))
            with Pool(os.cpu_count()) as p: rows = p.map(work, items, chunksize=5)
            R = pd.DataFrame(rows); R["file_no"] = j; R["file_index"] = i
            R.to_csv(os.path.join(OUT, f"file{j:02d}.csv"), index=False)
            print(f"file {j} ({i}): stars {len(S)} scored {len(R)} transits kept {kept}/{raw}", flush=True)
        except Exception as e:
            failed.append(j); print("FILE FAILED", j, repr(e), flush=True)
    json.dump(failed, open(os.path.join(OUT, f"failed{k}.json"), "w"))

def load_local(want):
    import pyarrow.parquet as pq
    pf = pq.ParquetFile("/tmp/val.parquet"); parts = []
    for k in range(pf.num_row_groups):
        d = pf.read_row_group(k, columns=COLS).to_pandas(); parts.append(d[d.source_id.isin(want)])
    return pd.concat(parts)

def passes(R, thr, rev=False):
    if not rev: return (R.score > thr) & R.A.between(0.01, 0.20)
    return (R.rev_score > thr) & R.rev_A.between(0.01, 0.20)

def gate():
    fs = sorted(glob.glob(os.path.join(OUT, "file*.csv")))
    R = pd.concat([pd.read_csv(f) for f in fs]); even, odd = R[R.file_no % 2 == 0], R[R.file_no % 2 == 1]
    thr = next((t for t in GRID if passes(even, t, True).mean() <= 0.001), None)
    c = json.load(open(os.path.join(OUT, "cand1.json")))
    s = dict(files=len(fs), of=NFILES, stars=len(R), even=len(even), odd=len(odd), threshold=thr, cand1=c)
    if thr is not None:
        s["odd_forward_pass"] = float(passes(odd, thr).mean()); s["odd_reversed_pass"] = float(passes(odd, thr, True).mean())
        # injected recovery counts score only: pilot.work stores the injected score, not its fitted amplitude
        s["recovery"] = {x: float((odd[x].dropna() > thr).mean()) for x in odd.columns if x.startswith("inj_")}
        s["cand1_passes"] = bool(c["score"] > thr and 0.01 <= c["A"] <= 0.20)
        s["GATE"] = "PASS" if (len(fs) >= 36 and s["odd_reversed_pass"] <= 0.003 and s["recovery"]["inj_A0.05_tau300"] >= 0.5 and s["cand1_passes"]) else "FAIL"
    else: s["GATE"] = "FAIL"
    json.dump(s, open(os.path.join(OUT, "gate.json"), "w"), indent=1); print(json.dumps(s, indent=1))

if __name__ == "__main__":
    shard(int(sys.argv[2]), int(sys.argv[3])) if sys.argv[1] == "shard" else gate()
