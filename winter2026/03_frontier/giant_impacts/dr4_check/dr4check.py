"""Gaia DR4 check of the giant-impact candidates. See README.md. Run: python dr4check.py [target ...]"""
import io, os, sys, time, json
import numpy as np, pandas as pd, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stats as S

HERE = os.path.dirname(os.path.abspath(__file__))
CAND = os.path.join(HERE, "..", "candidates")
OUT = os.path.join(HERE, "results"); os.makedirs(OUT, exist_ok=True)
ARI = "https://gaia.ari.uni-heidelberg.de/tap/sync"
ESA = "https://gea.esac.esa.int/tap-server/tap/sync"
BULK = "https://gaia-dr4.eu-1.cdn77-storage.com/Gaia/gdr4/Photometry/EpochPhotometry/"
N_COMP = 50
THR = 3.0   # |z| threshold, fixed before any result was read
# t0 = date splitting "before" from "after" (decimal year); hw = half-width of an excluded transition zone
TARGETS = {
    "J060000": dict(dr3=2891196718939580672, ra=90.00308, dec=-31.00781, t0=2019.78, hw=0.0, role="control (must fire)",
                    wise=os.path.join(CAND, "J060000", "neowise_raw.csv"), note="optical dimming from Oct 2019"),
    "cand1": dict(dr3=5792808347020475136, ra=220.96632, dec=-76.19612, t0=2018.4, hw=0.2, role="candidate 1",
                  wise=os.path.join(CAND, "G5792808347020475136", "c683344_raw.csv"), note="W2 rise Mar-Aug 2018"),
    "cand2": dict(dr3=5808318474663998464, ra=252.21435, dec=-69.41863, t0=None, hw=0.0, role="candidate 2",
                  wise=os.path.join(CAND, "G5808318474663998464", "c637541_raw.csv"), note="IR onset 2021, after DR4 window"),
    "ASASSN-21qj": dict(dr3=5539970601632026752, ra=123.847042, dec=-38.989833, t0=2018.29, hw=0.15, role="control (quiet in DR4)",
                        wise=None, note="IR rise MJD 58227; optical eclipse after DR4 window"),
}


def tap(url, q, tries=4, timeout=300):
    for k in range(tries):
        try:
            r = requests.post(url, data=dict(QUERY=q, LANG="ADQL", REQUEST="doQuery", FORMAT="csv"), timeout=timeout)
            if r.status_code == 200 and not r.text.lstrip().startswith("<"):
                return pd.read_csv(io.StringIO(r.text))
            err = r.text[:300]
        except Exception as e:
            err = str(e)
        time.sleep(10 * (k + 1))
    print("TAP failed:", q[:100], err, flush=True)
    return None


# ---------------- bulk reader (pattern of SearchChev dr4_prediction/p2_github.py) ----------------
FILES = None; _foot = {}
COLS = ["source_id", "g_obs_time", "g_mag", "g_flux_over_error", "bp_obs_time", "bp_mag", "bp_flux_over_error",
        "rp_obs_time", "rp_mag", "rp_flux_over_error", "transit_acq_flags", "transit_proc_flags"]


def files():
    """Bulk file list in source_id order (copied from SearchChev dr4_prediction/dr4_epoch_files.txt, which is not readable anonymously)."""
    global FILES
    if FILES is None:
        import gzip
        FILES = [l.strip() for l in gzip.open(os.path.join(HERE, "dr4_epoch_files.txt.gz"), "rt") if l.strip()]
        assert FILES[0].startswith("data/") and len(FILES) > 30000
    return FILES


def footer(i):
    if i not in _foot:
        import fsspec, pyarrow.parquet as pq
        for k in range(6):
            try:
                with fsspec.filesystem("https").open(BULK + files()[i], block_size=2 ** 20) as f:
                    m = pq.ParquetFile(f).metadata
                j = m.schema.names.index("source_id")
                _foot[i] = [(m.row_group(r).column(j).statistics.min, m.row_group(r).column(j).statistics.max)
                            for r in range(m.num_row_groups)]; break
            except Exception as e:
                print("footer retry", i, e, flush=True); time.sleep(10 * (k + 1))
    return _foot[i]


def locate(sid):
    lo, hi = 0, len(files()) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if footer(mid)[-1][1] < sid: lo = mid + 1
        else: hi = mid
    for r, (a, b) in enumerate(footer(lo)):
        if a <= sid <= b: return lo, r
    return None


def fetch_bulk(ids):
    import fsspec, pyarrow.parquet as pq
    loc = {}
    for s in ids:
        x = locate(int(s))
        if x: loc.setdefault(x, []).append(int(s))
    def one(item):
        (i, r), ss = item
        for k in range(6):
            try:
                with fsspec.filesystem("https").open(BULK + files()[i], block_size=8 * 2 ** 20) as f:
                    t = pq.ParquetFile(f).read_row_group(r, columns=COLS).to_pandas()
                return t[t.source_id.isin(ss)]
            except Exception as e:
                print("read retry", files()[i], e, flush=True); time.sleep(20 * (k + 1))
        raise RuntimeError("could not read " + files()[i])
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(8) as ex:
        out = list(ex.map(one, sorted(loc.items())))
    print("row groups read:", len(out), flush=True)
    return pd.concat(out) if out else pd.DataFrame(columns=COLS)


# ---------------- epochs ----------------
def year(t):  # Gaia times: barycentric JD - 2455197.5 (J2010.0)
    return 2010.0 + np.asarray(t, float) / 365.25


def band_epochs(df, clean=False):
    """Per-band epoch tables. Rejections applied (README): R1 non-finite time or mag; R2 flux_over_error <= 0 or
    non-finite. clean=True additionally keeps only transits with the star's modal transit_proc_flags value
    (sensitivity variant; bit meanings were not available to us, and flag value 564 is carried by almost every transit). Error = 1.0857 / flux_over_error."""
    d = df
    if clean:   # keep only transits whose transit_proc_flags equals this star's most common value (nearly all rows share one value)
        d = d[d.transit_proc_flags == d.transit_proc_flags.mode().iloc[0]]
    out = {}
    for b in ("g", "bp", "rp"):
        x = d[[f"{b}_obs_time", f"{b}_mag", f"{b}_flux_over_error", "transit_proc_flags", "transit_acq_flags"]].copy()
        x.columns = ["t", "m", "foe", "proc", "acq"]
        x = x[np.isfinite(x.t) & np.isfinite(x.m) & np.isfinite(x.foe) & (x.foe > 0)]
        x["t"] = year(x.t); x["e"] = 1.0857 / x.foe
        out[b] = x.sort_values("t").reset_index(drop=True)
    # colour per transit: BP and RP of the same row
    c = d[np.isfinite(d.bp_mag) & np.isfinite(d.rp_mag) & np.isfinite(d.g_obs_time) & (d.bp_flux_over_error > 0) & (d.rp_flux_over_error > 0)]
    out["col"] = pd.DataFrame(dict(t=year(c.g_obs_time), m=c.bp_mag - c.rp_mag,
                                   e=np.hypot(1.0857 / c.bp_flux_over_error, 1.0857 / c.rp_flux_over_error))).sort_values("t").reset_index(drop=True)
    return out


def analyse(df, t0, hw, n_boot, clean=False):
    ep = band_epochs(df, clean)
    r = {}
    allt = np.concatenate([ep["g"].t.values]) if len(ep["g"]) else np.array([])
    if t0 is None and len(allt):
        t0 = 0.5 * (allt.min() + allt.max())          # no onset inside the window: mid-time split
    for b in ("g", "bp", "rp", "col"):
        x = ep[b]; mc = S.median_change(x.t, x.m, x.e, t0, hw, n_boot) if len(x) else dict(n_before=0, n_after=0, med_before=np.nan, med_after=np.nan, delta=np.nan, err=np.nan)
        r[b] = mc; r[b]["n"] = len(x); r[b]["median"] = float(np.median(x.m)) if len(x) else np.nan
        if b != "col":
            ld = S.largest_dimming(x.t.values, x.m.values, t0, hw) if len(x) else dict(dim=np.nan, t=np.nan, n=0, bright=np.nan, t_bright=np.nan)
            r[b]["dim"], r[b]["dim_t"], r[b]["dim_n"], r[b]["bright"] = ld["dim"], ld["t"], ld["n"], ld["bright"]
    r["t0"] = t0
    return r, ep


# ---------------- catalogue queries ----------------
def dr4_id(dr3):
    d = tap(ARI, f"SELECT source_id,angular_distance,magnitude_difference,probable_match FROM gaiadr4.dr3_neighbourhood WHERE dr3_source_id={dr3}")
    if d is not None and len(d):
        d = d.sort_values(["probable_match", "angular_distance"], ascending=[False, True]); return int(d.source_id.iloc[0]), "dr3_neighbourhood"
    return None, None


NSS4 = ["nss_two_body_orbit", "nss_multiplicity", "nss_non_linear_spectro", "nss_vim_fl", "nss_resolved_pair", "nss_masses", "nss_epoch_flags",
        "nss_two_body_orbit_supp", "nss_multiple_orbits", "vari_compact_companion", "vari_eclipsing_binary", "vari_rotation_modulation"]
# vari_summary and optical_pair time out on the ARI service (verified), so they are not queried.


def astro_info(dr3, d4):
    info = {}
    a = tap(ARI, f"SELECT ruwe,astrometric_excess_noise,ipd_frac_multi_peak,ipd_frac_odd_win,phot_variable_flag,phot_g_mean_mag,phot_bp_mean_mag,phot_rp_mean_mag FROM gaiadr4.gaia_source WHERE source_id={d4}")
    if a is not None and len(a):
        for k, v in a.iloc[0].items(): info["dr4_" + k] = v
    b = tap(ESA, f"SELECT ruwe,astrometric_excess_noise,non_single_star,phot_variable_flag,phot_g_mean_mag,ipd_frac_multi_peak FROM gaiadr3.gaia_source WHERE source_id={dr3}")
    if b is not None and len(b):
        for k, v in b.iloc[0].items(): info["dr3_" + k] = v
    from concurrent.futures import ThreadPoolExecutor
    def q4(t):
        n = tap(ARI, f"SELECT * FROM gaiadr4.{t} WHERE source_id={d4}", tries=1, timeout=40)
        if n is None: return f"{t}(QUERY FAILED/TIMEOUT)"
        if not len(n): return None
        st = n["solution_type"].iloc[0] if "solution_type" in n.columns else ""
        return f"{t}({len(n)} rows" + (f",{st}" if st != "" else "") + ")"
    with ThreadPoolExecutor(6) as ex:
        nss = [x for x in ex.map(q4, NSS4) if x]
    info["dr4_nss_tables"] = ";".join(nss) if nss else "none (tables that timed out are listed as QUERY FAILED)"
    n3 = []
    for t in ("nss_two_body_orbit", "nss_acceleration_astro", "nss_non_linear_spectro", "nss_vim_fl"):
        n = tap(ESA, f"SELECT * FROM gaiadr3.{t} WHERE source_id={dr3}", tries=2, timeout=60)
        if n is not None and len(n): n3.append(f"{t}({len(n)})")
    info["dr3_nss_tables"] = ";".join(n3) if n3 else "none"
    return info


TOLS = [(0.5, 0.25), (0.75, 0.4), (1.0, 0.6), (1.5, 0.8)]   # (G, BP-RP) half-widths tried in order until >= N_COMP stars


def comparison_stars(ra, dec, d4, g, bprp):
    best = None
    for dg, dc in TOLS:
        q = (f"SELECT TOP {N_COMP} source_id, phot_g_mean_mag, phot_bp_mean_mag-phot_rp_mean_mag AS bprp, "
             f"DISTANCE(POINT('ICRS',ra,dec),POINT('ICRS',{ra},{dec})) AS dist FROM gaiadr4.gaia_source "
             f"WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra},{dec},0.5)) AND source_id<>{d4} "
             f"AND phot_g_mean_mag BETWEEN {g - dg} AND {g + dg} AND phot_bp_mean_mag-phot_rp_mean_mag BETWEEN {bprp - dc} AND {bprp + dc} "
             f"AND ruwe<1.4 AND phot_bp_n_obs>20 ORDER BY dist")
        c = tap(ARI, q)
        if c is not None and (best is None or len(c) > len(best[0])):
            best = (c, f"G+-{dg},BP-RP+-{dc}")
        if best is not None and len(best[0]) >= N_COMP:
            break
    return best if best else (None, "none")


# ---------------- plotting ----------------
def wise_binned(path):
    w = pd.read_csv(path, dtype={"cc_flags": str})
    w = w[(w.cc_flags.astype(str).str.strip("0") == "") & (w.qual_frame > 0) & np.isfinite(w.w1mpro) & np.isfinite(w.w2mpro)]
    w["yr"] = 2000 + (w.mjd - 51544.5) / 365.25
    w["k"] = np.floor((w.mjd - w.mjd.min()) / 30).astype(int)
    return w.groupby("k").agg(yr=("yr", "mean"), w1=("w1mpro", "median"), w2=("w2mpro", "median"), n=("yr", "size")).query("n>=3")


def plot(name, cfg, ep, res, t0, comp_dG, summ_row):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(3, 1, figsize=(10, 10), gridspec_kw=dict(height_ratios=[3, 2.2, 1.8]))
    colr = dict(g="k", bp="tab:blue", rp="tab:red")
    g = ep["g"]; base = np.median(g.m[g.t < t0 - cfg["hw"]]) if (g.t < t0 - cfg["hw"]).sum() >= 3 else np.median(g.m)
    for b, c in colr.items():
        x = ep[b]
        if len(x):
            bb = np.median(x.m[x.t < t0 - cfg["hw"]]) if (x.t < t0 - cfg["hw"]).sum() >= 3 else np.median(x.m)
            ax[0].errorbar(x.t, x.m - bb, x.e, fmt=".", ms=4, color=c, alpha=.55, lw=.6, label=b.upper())
    ax[0].invert_yaxis(); ax[0].axvline(t0, color="g", ls="--", label="split date (IR onset)" if cfg["t0"] else "mid-time split (no IR onset in window)")
    if cfg["hw"]: ax[0].axvspan(t0 - cfg["hw"], t0 + cfg["hw"], color="g", alpha=.12)
    ax[0].set_ylabel("Gaia DR4 mag minus pre-split median"); ax[0].legend(ncol=4, fontsize=8)
    ax[0].set_title(f"{name}  DR3 {cfg['dr3']}  |  dG={summ_row['dG']:+.3f}+-{summ_row['dG_err']:.3f}  z={summ_row['z_dG']:+.1f}  ({cfg['role']})")
    ax[0].set_xlim(2014.4, 2020.3)
    if cfg["wise"] and os.path.exists(cfg["wise"]):
        w = wise_binned(cfg["wise"])
        for k, c in (("w1", "tab:orange"), ("w2", "tab:purple")):
            ax[1].plot(w.yr, w[k] - w[k].iloc[:3].median(), "o-", ms=3, color=c, label=k.upper() + " (30-d medians, NEOWISE)")
        ax[1].invert_yaxis(); ax[1].set_ylabel("NEOWISE mag minus first-3-bin median"); ax[1].legend(fontsize=8)
        ax[1].axvline(t0, color="g", ls="--"); ax[1].set_xlim(ax[0].get_xlim()[0], max(w.yr.max() + .2, 2020.3))
    else:
        ax[1].text(.5, .5, "no NEOWISE light curve in repo for this target", ha="center", transform=ax[1].transAxes)
    if len(comp_dG[np.isfinite(comp_dG)]):
        ax[2].hist(comp_dG[np.isfinite(comp_dG)], bins=15, color="0.7", label=f"{np.isfinite(comp_dG).sum()} matched comparison stars")
        ax[2].axvline(summ_row["dG"], color="r", label="target"); ax[2].set_xlabel("change in median G (after - before), mag; positive = fainter"); ax[2].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, f"{name}.png"), dpi=110); plt.close(fig)


# ---------------- main ----------------
def run_target(name, cfg):
    print("=== ", name, flush=True)
    d4, how = dr4_id(cfg["dr3"])
    if d4 is None:
        c = tap(ARI, f"SELECT TOP 3 source_id,phot_g_mean_mag,DISTANCE(POINT('ICRS',ra,dec),POINT('ICRS',{cfg['ra']},{cfg['dec']}))*3600 AS d FROM gaiadr4.gaia_source WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{cfg['ra']},{cfg['dec']},{1/3600})) ORDER BY d")
        d4, how = (int(c.source_id.iloc[0]), "1arcsec cone") if c is not None and len(c) else (None, None)
    if d4 is None:
        return None
    info = astro_info(cfg["dr3"], d4)
    g0, bp0, rp0 = info.get("dr4_phot_g_mean_mag"), info.get("dr4_phot_bp_mean_mag"), info.get("dr4_phot_rp_mean_mag")
    comps, ctol = comparison_stars(cfg["ra"], cfg["dec"], d4, g0, bp0 - rp0)
    cid = [] if comps is None else [int(s) for s in comps.source_id]
    print("comparison stars:", len(cid), flush=True)
    allx = fetch_bulk([d4] + cid)
    tgt = allx[allx.source_id == d4]
    print("target epochs (rows):", len(tgt), flush=True)
    if len(tgt) == 0:
        return dict(name=name, dr4_id=d4, n_rows=0, **info)
    rows = {}
    for var, clean in (("all", False), ("clean", True)):
        r, ep = analyse(tgt, cfg["t0"], cfg["hw"], 2000, clean)
        t0 = r["t0"]
        cr = []
        for s in cid:
            x = allx[allx.source_id == s]
            if len(x) < 20: continue
            rc, _ = analyse(x, cfg["t0"] if cfg["t0"] else t0, cfg["hw"], 0, clean)
            cr.append(dict(source_id=s, **{f"d{b}": rc[b]["delta"] for b in ("g", "bp", "rp", "col")}, dim_g=rc["g"]["dim"], bright_g=rc["g"]["bright"], n_g=rc["g"]["n"],
                           n_before=rc["g"]["n_before"], n_after=rc["g"]["n_after"], med_g=rc["g"]["median"]))
        C = pd.DataFrame(cr)
        if var == "all":
            C.to_csv(os.path.join(OUT, f"{name}_comps.csv"), index=False)
            pd.concat([ep["g"].assign(band="G"), ep["bp"].assign(band="BP"), ep["rp"].assign(band="RP")])[["band", "t", "m", "e", "proc", "acq"]].rename(
                columns={"t": "year", "m": "mag", "e": "mag_err", "proc": "transit_proc_flags", "acq": "transit_acq_flags"}).to_csv(os.path.join(OUT, f"{name}_lc.csv"), index=False)
        z = {k: S.zscore(r[k]["delta"], C[f"d{k}"] if len(C) else []) for k in ("g", "bp", "rp", "col")}
        zd = S.zscore(r["g"]["dim"], C["dim_g"] if len(C) else [])
        zb = S.zscore(r["g"]["bright"], C["bright_g"] if len(C) else [])
        dG = r["g"]["delta"]
        exp_col = S.colour_expectation(dG) if np.isfinite(dG) else np.nan
        row = dict(name=name, variant=var, role=cfg["role"], dr3_id=cfg["dr3"], dr4_id=d4, dr4_id_via=how, split_year=round(t0, 3), gap_halfwidth=cfg["hw"],
                   split_kind="IR onset" if cfg["t0"] else "mid-time (no IR onset in window)",
                   n_epochs_G=r["g"]["n"], n_epochs_BP=r["bp"]["n"], n_epochs_RP=r["rp"]["n"], t_first=round(float(ep["g"].t.min()), 3) if len(ep["g"]) else np.nan,
                   t_last=round(float(ep["g"].t.max()), 3) if len(ep["g"]) else np.nan, n_before=r["g"]["n_before"], n_after=r["g"]["n_after"],
                   median_G=r["g"]["median"], median_BP=r["bp"]["median"], median_RP=r["rp"]["median"],
                   dG=dG, dG_err=r["g"]["err"], dBP=r["bp"]["delta"], dBP_err=r["bp"]["err"], dRP=r["rp"]["delta"], dRP_err=r["rp"]["err"],
                   dcol=r["col"]["delta"], dcol_err=r["col"]["err"], dcol_expected_if_dust=exp_col,
                   z_dG=z["g"]["z"], z_dG_std=z["g"]["z_std"], z_dG_mad=z["g"]["z_mad"], z_dBP=z["bp"]["z"], z_dRP=z["rp"]["z"], z_dcol=z["col"]["z"],
                   n_comp=z["g"]["n_ref"], comp_tolerance=ctol, comp_dG_mean=z["g"]["ref_mean"], comp_dG_sd=z["g"]["ref_sd"],
                   largest_dim_G=r["g"]["dim"], largest_dim_year=r["g"]["dim_t"], largest_dim_nepochs=r["g"]["dim_n"], z_largest_dim=zd["z"],
                   largest_brightening_G=r["g"]["bright"], z_largest_brightening=zb["z"], verdict_G=S.verdict(z["g"]["z"], THR), **info)
        rows[var] = row
        if var == "all":
            plot(name, cfg, ep, r, t0, C["dg"].values if len(C) else np.array([]), row)
    return rows


def main():
    names = sys.argv[1:] or list(TARGETS)
    names = ["J060000"] + [n for n in names if n != "J060000"]   # control first
    allrows = []
    for n in names:
        try:
            r = run_target(n, TARGETS[n])
        except Exception as e:
            import traceback; traceback.print_exc(); r = None
        if r and "all" in r:
            allrows += [r["all"], r["clean"]]
    df = pd.DataFrame(allrows)
    if len(df):
        c = df[(df.name == "J060000") & (df.variant == "all")]
        fired = bool(len(c) and np.isfinite(c.z_dG.iloc[0]) and c.z_dG.iloc[0] >= THR and c.dG.iloc[0] > 0)
        df["control_J060000_fired"] = fired
        print("J060000 control fired:", fired, flush=True)
    df.to_csv(os.path.join(OUT, "summary.csv"), index=False)
    pd.set_option("display.width", 250, "display.max_columns", 99)
    if len(df):
        print(df[df.variant == "all"][["name", "n_epochs_G", "n_before", "n_after", "dG", "dG_err", "z_dG", "z_dG_std", "z_dG_mad", "dBP", "dRP", "dcol", "dcol_expected_if_dust", "z_dcol", "largest_dim_G", "largest_dim_year", "z_largest_dim", "n_comp", "verdict_G"]].T)


if __name__ == "__main__":
    main()
