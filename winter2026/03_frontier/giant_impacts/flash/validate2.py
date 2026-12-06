"""Validation 2 (6 Dec 2026) of the DR4 flash search, score v2 (flash2.py: visit medians, star's own variability, slow trend).
Usage: validate2.py shard K N   |   validate2.py gate
GATE, FIXED BEFORE ANY RUN, on 40 NEW files (indices = old linspace picks shifted by half a step, none used on 5 Dec):
 Pass of a star: score > thr, 0.01 <= A <= 0.20, exc >= 1.5 (step >= 1.5x the largest pre-onset visit excursion), >= 2 visits > 3 sigma.
 Null = same on time-reversed light curves.  GRID = [5,10,15,20,30,50,75,100,150,200,300,500,1000].
 thr = lowest GRID value with reversed pass fraction <= 0.1 % on the EVEN-numbered files.
 PASS needs, on the ODD-numbered files at thr: reversed pass fraction <= 0.3 %; recovery (score>thr AND the other cuts)
 of injected A=0.05, tau=300 d >= 50 %; candidate 1 (cleaned transits, same code) passes; >= 36 of 40 files done.
 Gate fails twice with different designs => search declared not workable as designed. The gate is not changed after seeing results.
Transit cleaning is unchanged from validate.py (rule A2)."""
import os, sys, json, glob, time
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "dr4_check")]
from flash2 import score_lc
import validate as V
from dr4check import files, locate
from pilot import stars

OUT = os.path.join(HERE, "validate2_results")
NFILES = 40
GRID = [5, 10, 15, 20, 30, 50, 75, 100, 150, 200, 300, 500, 1000]
INJ = [(0.01, 300.0), (0.02, 300.0), (0.05, 30.0), (0.05, 300.0)]
CAND1 = V.CAND1

def picks(nfiles_total):
    old = np.linspace(100, nfiles_total - 100, NFILES).astype(int)
    step = (nfiles_total - 200) / (NFILES - 1)
    new = (np.linspace(100, nfiles_total - 100, NFILES) + step / 2).astype(int)
    assert not set(old) & set(new), "overlap with 5 Dec files"
    return new

def work(item):
    sid, t, m, e, inject = item
    r = score_lc(t, m, e); rev = score_lc(-t, m, e)
    row = dict(source_id=sid, rev_score=rev["score"], rev_A=rev.get("A", 0.0), rev_exc=rev.get("exc", 0.0), **r)
    if inject and np.ptp(t) > 500:
        rng = np.random.default_rng(sid % (2**32))
        for A, tau in INJ:
            t0 = rng.uniform(t.min() + 300, t.max() - 200)
            f = 1 + np.where(t >= t0, A * np.exp(-np.clip(t - t0, 0, None) / tau), 0)
            q = score_lc(t, m - 2.5 * np.log10(f), e)
            row[f"inj_A{A}_tau{int(tau)}"] = q["score"]; row[f"injA_A{A}_tau{int(tau)}"] = q.get("A", 0.0); row[f"injx_A{A}_tau{int(tau)}"] = q.get("exc", 0.0)
    return row

def shard(k, n):
    from multiprocessing import Pool
    os.makedirs(OUT, exist_ok=True)
    F = files(); pick = picks(len(F)); failed = []
    if k == 0:
        loc = locate(CAND1); assert loc, "candidate 1 not located"
        items, raw, kept = V.items_from(V.load(F[loc[0]], [CAND1])); assert items
        r = work(items[0][:4] + (False,)); r.update(raw=raw, kept=kept)
        json.dump({a: float(b) for a, b in r.items()}, open(os.path.join(OUT, "cand1.json"), "w")); print("candidate 1", r, flush=True)
    for j in range(k, NFILES, n):
        i = int(pick[j])
        try:
            _, lo, hi = V.load(F[i]); S = stars(lo, hi)
            items, raw, kept = V.items_from(V.load_local(S.source_id.to_numpy(np.int64)))
            with Pool(os.cpu_count()) as p: rows = p.map(work, items, chunksize=5)
            R = pd.DataFrame(rows); R["file_no"] = j; R["file_index"] = i
            R.to_csv(os.path.join(OUT, f"file{j:02d}.csv"), index=False)
            print(f"file {j} ({i}): stars {len(S)} scored {len(R)} transits kept {kept}/{raw}", flush=True)
        except Exception as e:
            failed.append(j); print("FILE FAILED", j, repr(e), flush=True)
    json.dump(failed, open(os.path.join(OUT, f"failed{k}.json"), "w"))

def passes(R, thr, rev=False):
    p = "rev_" if rev else ""
    return (R[p + "score"] > thr) & R[p + "A"].between(0.01, 0.20) & (R[p + "exc"] >= 1.5)

def gate():
    fs = sorted(glob.glob(os.path.join(OUT, "file*.csv")))
    R = pd.concat([pd.read_csv(f) for f in fs]); even, odd = R[R.file_no % 2 == 0], R[R.file_no % 2 == 1]
    thr = next((t for t in GRID if passes(even, t, True).mean() <= 0.001), None)
    c = json.load(open(os.path.join(OUT, "cand1.json")))
    s = dict(files=len(fs), of=NFILES, stars=len(R), even=len(even), odd=len(odd), threshold=thr, cand1=c)
    if thr is not None:
        s["odd_forward_pass"] = float(passes(odd, thr).mean()); s["odd_reversed_pass"] = float(passes(odd, thr, True).mean())
        rec = {}
        for A, tau in INJ:
            x = f"A{A}_tau{int(tau)}"; d = odd.dropna(subset=["inj_" + x])
            rec["inj_" + x] = float(((d["inj_" + x] > thr) & d["injA_" + x].between(0.01, 0.20) & (d["injx_" + x] >= 1.5)).mean())
        s["recovery"] = rec
        s["cand1_passes"] = bool(c["score"] > thr and 0.01 <= c["A"] <= 0.20 and c["exc"] >= 1.5)
        s["GATE"] = "PASS" if (len(fs) >= 36 and s["odd_reversed_pass"] <= 0.003 and rec["inj_A0.05_tau300"] >= 0.5 and s["cand1_passes"]) else "FAIL"
    else: s["GATE"] = "FAIL"
    json.dump(s, open(os.path.join(OUT, "gate.json"), "w"), indent=1); print(json.dumps(s, indent=1))

if __name__ == "__main__":
    shard(int(sys.argv[2]), int(sys.argv[3])) if sys.argv[1] == "shard" else gate()
