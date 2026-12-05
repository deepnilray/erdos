"""Pure statistics for the Gaia DR4 check (no I/O, unit-tested in tests/test_stats.py)."""
import numpy as np

K_EBPRP_PER_AG = 0.52   # E(BP-RP)/A_G for ordinary (R_V=3.1) dust; approximate, see README


def split(t, t0, hw=0.0):
    t = np.asarray(t, float)
    return t < t0 - hw, t > t0 + hw


def median_change(t, m, e, t0, hw=0.0, n_boot=2000, seed=0):
    """median(m after t0+hw) - median(m before t0-hw); positive = fainter after.
    Error: bootstrap. Each side is resampled with replacement and every drawn epoch is also perturbed by a
    Gaussian of its own quoted error, so both the scatter and the per-epoch errors enter."""
    t, m, e = (np.asarray(x, float) for x in (t, m, e))
    b, a = split(t, t0, hw)
    out = dict(n_before=int(b.sum()), n_after=int(a.sum()), med_before=np.nan, med_after=np.nan, delta=np.nan, err=np.nan)
    if b.sum() < 3 or a.sum() < 3:
        return out
    out["med_before"], out["med_after"] = float(np.median(m[b])), float(np.median(m[a]))
    out["delta"] = out["med_after"] - out["med_before"]
    if n_boot:
        rng = np.random.default_rng(seed)
        d = np.empty(n_boot)
        for k in range(n_boot):
            ib = rng.integers(0, b.sum(), b.sum()); ia = rng.integers(0, a.sum(), a.sum())
            mb, eb, ma, ea = m[b][ib], e[b][ib], m[a][ia], e[a][ia]
            d[k] = np.median(ma + rng.normal(0, ea)) - np.median(mb + rng.normal(0, eb))
        out["err"] = float(np.std(d, ddof=1))
    return out


def largest_dimming(t, m, t0, hw=0.0, width_yr=30 / 365.25, min_n=2):
    """Largest positive excursion (fainter) of a binned median from the pre-onset median.
    Bins of `width_yr` years from the first epoch; bins with fewer than `min_n` epochs are ignored."""
    t, m = np.asarray(t, float), np.asarray(m, float)
    if len(t) < 5:
        return dict(dim=np.nan, t=np.nan, n=0, bright=np.nan, t_bright=np.nan)
    b, _ = split(t, t0, hw)
    base = np.median(m[b]) if b.sum() >= 3 else np.median(m)
    k = np.floor((t - t.min()) / width_yr).astype(int)
    best = dict(dim=-np.inf, t=np.nan, n=0, bright=np.inf, t_bright=np.nan)
    for j in np.unique(k):
        s = k == j
        if s.sum() < min_n:
            continue
        d = np.median(m[s]) - base
        if d > best["dim"]:
            best.update(dim=float(d), t=float(np.mean(t[s])), n=int(s.sum()))
        if d < best["bright"]:
            best.update(bright=float(d), t_bright=float(np.mean(t[s])))
    if not np.isfinite(best["dim"]):
        best.update(dim=np.nan, bright=np.nan)
    return best


def zscore(x, ref):
    """z of x against comparison values ref: classical (mean/std) and robust (median/1.4826 MAD).
    The conservative z (smaller magnitude) is the one used for verdicts."""
    ref = np.asarray(ref, float); ref = ref[np.isfinite(ref)]
    if len(ref) < 8 or not np.isfinite(x):
        return dict(z_std=np.nan, z_mad=np.nan, z=np.nan, n_ref=len(ref), ref_mean=np.nan, ref_sd=np.nan)
    sd = np.std(ref, ddof=1); mad = 1.4826 * np.median(np.abs(ref - np.median(ref)))
    zs = (x - ref.mean()) / sd if sd > 0 else np.nan
    zm = (x - np.median(ref)) / mad if mad > 0 else np.nan
    z = min((zs, zm), key=lambda v: abs(v) if np.isfinite(v) else np.inf)
    return dict(z_std=float(zs), z_mad=float(zm), z=float(z), n_ref=len(ref), ref_mean=float(ref.mean()), ref_sd=float(sd))


def colour_expectation(delta_g):
    """Delta(BP-RP) expected if a change delta_g in G is caused by ordinary dust extinction."""
    return K_EBPRP_PER_AG * delta_g


def verdict(z, thr=3.0):
    if not np.isfinite(z):
        return "undetermined"
    return "dimming" if z >= thr else ("brightening" if z <= -thr else "nothing")
