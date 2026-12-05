"""One-file pilot of the flash search on real Gaia DR4 epoch photometry.
Reads one bulk EpochPhotometry file, scores main-sequence stars within about 2 kpc with flash.py, and measures:
read time and bytes, score time, false alarms on a real-data null (the same light curves reversed in time: same
noise and cadence, but a fast-rise slow-decay flash no longer has that shape), and recovery of injected flashes.
Usage: python pilot.py [file_index]"""
import os, sys, io, time, json, gzip
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np, pandas as pd, requests
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "dr4_check")]
from flash import score_lc
from dr4check import tap, ARI, BULK

OUT = os.path.join(HERE, "pilot_results")
COLS = ["source_id", "g_obs_time", "g_mag", "g_flux_over_error"]
THR = 30.0
INJ = [(0.01, 300.0), (0.02, 300.0), (0.05, 30.0), (0.05, 300.0)]   # (fractional amplitude, decay time in days)

def lightcurve(d):
    t, m, f = (d[c].to_numpy(float) for c in COLS[1:])
    ok = np.isfinite(t) & np.isfinite(m) & np.isfinite(f) & (f > 0)
    return t[ok], m[ok], 1.0857 / f[ok]

def work(item):
    sid, t, m, e, inject = item
    r = score_lc(t, m, e); rev = score_lc(-t, m, e)
    row = dict(source_id=sid, rev_score=rev["score"], rev_A=rev.get("A", 0.0), **r)
    if inject and np.ptp(t) > 500:
        rng = np.random.default_rng(sid % (2**32))
        for A, tau in INJ:
            t0 = rng.uniform(t.min() + 300, t.max() - 200)
            f = 1 + np.where(t >= t0, A * np.exp(-np.clip(t - t0, 0, None) / tau), 0)
            row[f"inj_A{A}_tau{int(tau)}"] = score_lc(t, m - 2.5 * np.log10(f), e)["score"]
    return row

def stars(lo, hi, n=16):
    edges = [lo + (hi + 1 - lo) * k // n for k in range(n + 1)]
    out = []
    for a, b in zip(edges[:-1], edges[1:]):
        q = ("SELECT source_id, phot_g_mean_mag AS g, bp_rp, parallax, ruwe FROM gaiadr4.gaia_source "
             f"WHERE source_id>={a} AND source_id<{b} AND parallax>0.5 AND parallax_over_error>10 "
             "AND phot_g_mean_mag<17 AND bp_rp BETWEEN 0.4 AND 4 "
             "AND phot_g_mean_mag+5*LOG10(parallax)-10 > 2.5+2.2*bp_rp")
        d = tap(ARI, q, timeout=600)
        if d is None: raise RuntimeError("star list query failed")
        if len(d) >= 2000 and len(d) % 1000 == 0: print("WARNING: possible row limit", len(d), flush=True)
        out.append(d); print("stars in chunk:", len(d), flush=True)
    return pd.concat(out)

def main():
    import fsspec, pyarrow.parquet as pq
    from multiprocessing import Pool
    os.makedirs(OUT, exist_ok=True); T0 = time.time()
    files = [l.strip() for l in gzip.open(os.path.join(HERE, "..", "dr4_check", "dr4_epoch_files.txt.gz"), "rt") if l.strip()]
    files = [f for f in files if f.endswith(".parquet")]
    i = int(sys.argv[1]) if len(sys.argv) > 1 else len(files) // 3
    url = BULK + files[i]; local = "/tmp/pilot.parquet"
    a = time.time()
    with requests.get(url, stream=True, timeout=300) as r:
        r.raise_for_status()
        with open(local, "wb") as fh:
            for c in r.iter_content(8 << 20): fh.write(c)
    t_down = time.time() - a; size = os.path.getsize(local)
    pf = pq.ParquetFile(local); md = pf.metadata; j = md.schema.names.index("source_id")
    st = [md.row_group(k).column(j).statistics for k in range(md.num_row_groups)]
    lo, hi = min(s.min for s in st), max(s.max for s in st)
    print(f"file {i}/{len(files)} {files[i]} {size/1e9:.2f} GB in {t_down:.0f}s", flush=True)
    a = time.time(); S = stars(lo, hi); t_tap = time.time() - a
    want = np.sort(S.source_id.to_numpy(np.int64))
    a = time.time(); parts = []
    for k in range(md.num_row_groups):
        d = pf.read_row_group(k, columns=COLS).to_pandas()
        parts.append(d[d.source_id.isin(want)])
    D = pd.concat(parts); t_parse = time.time() - a
    items = []
    for n, (sid, d) in enumerate(D.groupby("source_id")):
        # accept one row per transit, or one row per source holding arrays
        if len(d) == 1 and np.ndim(d.g_mag.iloc[0]) == 1: d = d.explode(COLS[1:])
        t, m, e = lightcurve(d)
        if len(t) >= 20: items.append((int(sid), t, m, e, False))
    step = max(1, len(items) // 1000)
    items = [x[:4] + (n % step == 0,) for n, x in enumerate(items)]
    print("selected stars:", len(S), "with light curves:", len(items), flush=True)
    if not items: raise RuntimeError("no light curves: check file layout")
    a = time.time()
    with Pool(os.cpu_count()) as p: rows = p.map(work, items, chunksize=20)
    t_score = time.time() - a
    R = pd.DataFrame(rows).merge(S, on="source_id", how="left")
    R[(R.score > THR) | (R.rev_score > THR)].sort_values("score", ascending=False).to_csv(os.path.join(OUT, f"file{i}_over_threshold.csv"), index=False)
    q = [0.5, 0.9, 0.99, 0.999]
    summ = dict(file_index=i, n_files=len(files), file=files[i], file_bytes=size, n_selected=len(S), n_scored=len(R),
                seconds=dict(download=t_down, star_query=t_tap, parse=t_parse, score=t_score, total=time.time() - T0),
                threshold=THR, n_over_forward=int((R.score > THR).sum()), n_over_reversed=int((R.rev_score > THR).sum()),
                n_over_by_threshold={str(x): [int((R.score > x).sum()), int((R.rev_score > x).sum())] for x in (30, 50, 100, 200, 500)},
                quantiles=dict(q=q, forward=list(R.score.quantile(q)), reversed=list(R.rev_score.quantile(q))),
                recovery_at_threshold={c: float((R[c].dropna() > THR).mean()) for c in R.columns if c.startswith("inj_")},
                n_injected=int(sum(x[4] for x in items)))
    json.dump(summ, open(os.path.join(OUT, f"file{i}_summary.json"), "w"), indent=1)
    print(json.dumps(summ, indent=1))

if __name__ == "__main__":
    main()
