#!/usr/bin/env python3
"""Adversarial review of the 2018.447 brightening of Gaia DR4 5792808347020475136.
Criteria are in README.md. pip: numpy pandas pyarrow requests fsspec aiohttp skypatrol"""
import io, os, signal, time, traceback, zipfile
import numpy as np, pandas as pd, requests, fsspec
import pyarrow as pa, pyarrow.parquet as pq, pyarrow.compute as pc

SID = 5792808347020475136
BRIGHT = 5792808420041947520
RA, DEC = 220.96627976, -76.19612275
BULK = "https://gaia-dr4.eu-1.cdn77-storage.com/Gaia/gdr4/"
TAP = "https://gea.esac.esa.int/tap-server/tap/sync"
T_EV, T_PRE, T_BASE, T_POST = 3085.2, 3062.3, 3070.0, 3086.7
G_UNSPOTTED = 13.484426
B = ["g", "bp", "rp"]
KEYS = ["A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8a", "A8b", "A8c", "A9", "A10", "A11", "A12", "A13"]
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results")
CACHE = os.environ.get("REVIEW_CACHE", os.path.join(HERE, "cache"))
os.makedirs(OUT, exist_ok=True)
os.makedirs(CACHE, exist_ok=True)
RES, NOTES = {}, {}


def retry(f, n=4, wait=20):
    for i in range(n):
        try:
            return f()
        except Exception as e:
            print("retry", i, repr(e)[:200], flush=True)
            if i == n - 1:
                raise
            time.sleep(wait * (i + 1))


def tap(q):
    def f():
        r = requests.post(TAP, data=dict(REQUEST="doQuery", LANG="ADQL", FORMAT="csv", QUERY=q), timeout=400)
        r.raise_for_status()
        if r.text.lstrip().startswith("<"):
            raise RuntimeError(r.text[:300])
        return pd.read_csv(io.StringIO(r.text))
    return retry(f)


def locate(table, prefix="A003"):
    """Relative path of the bulk file of `table` that contains SID (from footer statistics)."""
    def listing():
        r = requests.get(BULK + table + "/_MD5SUM.txt", timeout=200)
        r.raise_for_status()
        return r.text
    files = sorted(l.split()[1][2:] for l in retry(listing).splitlines() if "region=" + prefix in l)
    fs = fsspec.filesystem("https", client_kwargs={"trust_env": True})
    lo, hi = 0, len(files) - 1
    while lo <= hi:
        m = (lo + hi) // 2

        def f():
            with fs.open(BULK + table + "/" + files[m], block_size=2**18) as fh:
                md = pq.ParquetFile(fh).metadata
                j = [k for k in range(md.num_columns) if md.row_group(0).column(k).path_in_schema == "source_id"][0]
                st = [md.row_group(r).column(j).statistics for r in range(md.num_row_groups)]
                return min(s.min for s in st), max(s.max for s in st)
        mn, mx = retry(f)
        if SID < mn:
            hi = m - 1
        elif SID > mx:
            lo = m + 1
        else:
            return table + "/" + files[m]
    return None


def download(rel):
    p = os.path.join(CACHE, os.path.basename(rel))
    if os.path.exists(p):
        return p

    def f():
        with requests.get(BULK + rel, stream=True, timeout=300) as r:
            r.raise_for_status()
            with open(p + ".part", "wb") as o:
                for c in r.iter_content(1 << 20):
                    o.write(c)
            n = int(r.headers.get("content-length", 0))
            if n and os.path.getsize(p + ".part") != n:
                raise IOError("truncated download")
        os.replace(p + ".part", p)
        return p
    return retry(f)


def verdict(k, v, text):
    RES[k], NOTES[k] = v, text
    print(f"== {k}: {v}\n{text}\n", flush=True)


def tbl(df):
    return "```\n" + df.to_string(index=False) + "\n```"


def visits(t):
    o = np.argsort(t)
    v = np.empty(len(t), int)
    v[o] = np.concatenate([[0], np.cumsum(np.diff(t[o]) > 3)])
    return v


def load():
    rel = locate("Photometry/EpochPhotometry")
    print("epoch photometry file", rel, flush=True)
    cols = ["source_id", "transit_id", "g_n_obs", "transit_acq_flags", "transit_proc_flags", "phot_ccd_proc_flags"]
    for b in B:
        cols += [f"{b}_obs_time", f"{b}_flux", f"{b}_flux_over_error", f"{b}_mag"]
    path = download(rel)
    ids = pq.read_table(path, columns=["source_id"]).column(0).to_numpy()
    cat = tap("SELECT source_id,ra,dec,phot_g_mean_mag,phot_variable_flag,phot_variable_best_class FROM gaiadr4.gaia_source "
              f"WHERE source_id BETWEEN {ids.min()} AND {ids.max()} AND (phot_g_mean_mag BETWEEN 12.5 AND 14.5 OR source_id IN ({SID},{BRIGHT}))")
    t = pq.read_table(path, columns=cols)
    t = t.filter(pc.is_in(t.column("source_id"), value_set=pa.array(cat.source_id.values)))
    d = t.to_pandas()
    tid = d.transit_id.values.astype(np.int64)
    d["fov"] = 1 + ((tid >> 15) & 3)
    d["row"] = (tid >> 12) & 7
    d["t"] = d.g_obs_time
    return d, cat, rel


def residuals(d):
    """dm = mag - per-source baseline median (t<3070), clean transits only."""
    d = d[(d.g_n_obs >= 7) & np.isfinite(d.t) & np.isfinite(d.g_mag)].copy()
    base = d[d.t < T_BASE].groupby("source_id")[[f"{b}_mag" for b in B]].agg(["median", "count"])
    base = base[base[("g_mag", "count")] >= 15]
    d = d[d.source_id.isin(base.index)]
    for b in B:
        d["d" + b] = d[f"{b}_mag"] - d.source_id.map(base[(f"{b}_mag", "median")])
    return d


def main():
    d, cat, rel = load()
    raw = d[d.source_id == SID].sort_values("t").copy()
    c = residuals(d)
    me = c[c.source_id == SID].sort_values("t").copy()
    me["visit"] = visits(me.t.values)
    raw.drop(columns="phot_ccd_proc_flags").to_csv(os.path.join(OUT, "target_transits.csv"), index=False)
    ev = me[np.abs(me.t - T_EV) < 1.5]
    pre = me[np.abs(me.t - T_PRE) < 1.5]
    base = me[me.t < T_BASE]
    others = c[c.source_id != SID]
    nonvar = set(cat[cat.phot_variable_flag == "NON_VARIABLE"].source_id)
    bright = ev[ev.dg <= -0.07]
    m = ev[["dg", "dbp", "drp"]].median()
    show = ["t", "fov", "row", "g_n_obs", "g_mag", "dg", "dbp", "drp"]

    def a1():
        ok = len(ev) >= 2 and m.dg <= -0.10 and m.dbp <= -0.07 and m.drp <= -0.07 and len(pre) > 0 and abs(pre.dg.median()) < 0.05
        near = me[(me.t > 3000) & (me.t < 3180)]
        verdict("A1", "PASS" if ok else "FAIL",
                f"file {rel}; {len(me)} clean transits of {len(raw)}; {len(base)} baseline.\nEvent n={len(ev)} median dm G/BP/RP = "
                f"{m.dg:.4f}/{m.dbp:.4f}/{m.drp:.4f}; pre-window n={len(pre)} dm G = {pre.dg.median():.4f}\n" + tbl(near[show].round(4)))

    def a2():
        used = {}
        try:
            r = locate("Variability/VariEpochFlags")
            if r:
                f = pq.read_table(download(r), filters=[("source_id", "=", SID)]).to_pandas()
                used = {int(a): int(sum(bool(z) for z in u[1:])) for a, u in zip(f.transit_id, f.g_rfov_ccd_used)}
        except Exception as e:
            print("epoch flags unavailable", repr(e))
        rows = []
        for _, x in raw[np.abs(raw.t - T_EV) < 1.5].iterrows():
            fl = np.array([0 if v is None or v != v else int(v) for v in x.phot_ccd_proc_flags])
            nbad = int(np.sum((fl[1:10] & 0x13F) != 0))
            a, p = int(x.transit_acq_flags), int(x.transit_proc_flags)
            u = used.get(int(x.transit_id), -1)
            clean = bool(x.g_n_obs >= 7 and nbad <= 2 and not p & 0x8000 and (p & 15) not in (1, 2, 3) and not a & 15 and (u == -1 or u >= 5))
            rows.append(dict(t=round(x.t, 4), g_n_obs=x.g_n_obs, nbadAF=nbad, acq=hex(a & 0xffff), proc=hex(p & 0xffff), used_AF=u,
                             dg=round(x.g_mag - base.g_mag.median(), 4), clean=clean, ccd_flags=" ".join(map(str, fl))))
        r = pd.DataFrame(rows)
        n = int((r.clean & (r.dg <= -0.10)).sum())
        allfl = np.array([[int(v or 0) for v in f] for f in base.phot_ccd_proc_flags])
        verdict("A2", "PASS" if n >= 2 else ("FAIL" if n == 0 else "INCONCLUSIVE"),
                f"clean bright event transits: {n}; VariEpochFlags rows found: {len(used)}. Baseline fraction of AF CCDs with flags&0x13F: "
                f"{np.mean((allfl[:, 1:10] & 0x13F) != 0):.3f}\n" + tbl(r))

    def a3():
        devs = {}
        for b in B:
            z = base[f"{b}_mag"] + 2.5 * np.log10(base[f"{b}_flux"])
            devs[b] = float(np.nanmax(np.abs(ev[f"{b}_mag"] + 2.5 * np.log10(ev[f"{b}_flux"]) - np.nanmedian(z))))
        p2 = np.percentile(me.g_flux_over_error.dropna(), 2)
        ok = max(devs.values()) < 1e-3 and (ev.g_flux_over_error >= p2).all()
        verdict("A3", "PASS" if ok else "FAIL", f"max zeropoint deviation {devs}\nevent G S/N {np.round(ev.g_flux_over_error.values)}; 2nd percentile {p2:.0f}")

    def a4():
        ok = m.dbp <= -0.07 and m.drp <= -0.07 and abs(m.dbp - m.drp) <= 0.05
        k = base[["dg", "dbp", "drp"]].dropna()
        s = np.polyfit(k.dg, k.dbp - k.drp, 1)[0]
        verdict("A4", "PASS" if ok else "FAIL", f"event dBP={m.dbp:.4f} dRP={m.drp:.4f} dBP-dRP={m.dbp - m.drp:.4f}; baseline slope d(BP-RP)/dG={s:.2f}")

    def a5():
        rows = []
        for _, x in ev.iterrows():
            s = others[(others.fov == x.fov) & (others.row == x.row) & (np.abs(others.t - x.t) < 120 / 86400)]
            md = s[["dg", "dbp", "drp"]].median()
            fr = float((s.dg < -0.07).mean()) if len(s) else np.nan
            rows.append(dict(t=round(x.t, 4), fov=x.fov, row=x.row, target_dg=round(x.dg, 4), n=len(s), med_dg=round(md.dg, 4),
                             med_dbp=round(md.dbp, 4), med_drp=round(md.drp, 4), frac_bright=round(fr, 3),
                             ok=bool(len(s) >= 5 and (md.abs() < 0.02).all() and fr < 0.10)))
        r = pd.DataFrame(rows)
        e = r[(r.target_dg <= -0.07) & (r.n >= 5)]
        verdict("A5", "INCONCLUSIVE" if len(e) == 0 else ("PASS" if e.ok.all() else "FAIL"), tbl(r))

    def a6():
        me2 = me.copy()
        me2["angle"] = np.nan
        for lo in range(0, len(me2), 20):
            part = me2.iloc[lo:lo + 20]
            q = " OR ".join(f"jd_time BETWEEN {t - 0.012:.5f} AND {t + 0.012:.5f}" for t in part.t)
            s = tap(f"SELECT bjd_fov1,bjd_fov2,scan_angle_fov1,scan_angle_fov2 FROM gaiadr4.commanded_scan_law WHERE {q}")
            for i, x in part.iterrows():
                tt = s[f"bjd_fov{x.fov}"].values
                if len(tt):
                    k = np.argmin(np.abs(tt - x.t))
                    if abs(tt[k] - x.t) < 0.002:
                        me2.loc[i, "angle"] = s[f"scan_angle_fov{x.fov}"].values[k]
        me2[["t", "fov", "row", "angle", "g_mag", "dg", "dbp", "drp"]].to_csv(os.path.join(OUT, "target_scanangles.csv"), index=False)
        e = me2.loc[ev.index]
        if not e.angle.notna().any():
            raise RuntimeError("no scan angle matched for event transits")
        b = me2[(me2.t < T_BASE) & me2.angle.notna()]

        def diff(a, z):
            return np.abs((a - z + 180) % 360 - 180)
        sel = b[np.array([any(diff(a, z) < 15 for z in e.angle.dropna()) for a in b.angle], bool)]
        sp = tap(f"SELECT phot_g_scanangle_ampl24,phot_g_scanangle_sig24,phot_g_corr_ipd,phot_g_corr_exf FROM gaiadr4.spurious_signal WHERE source_id={SID}")
        br = tap(f"SELECT ra,dec FROM gaiadr4.gaia_source WHERE source_id={BRIGHT}").iloc[0]
        pang = np.degrees(np.arctan2((br.ra - RA) * np.cos(np.radians(DEC)), br.dec - DEC)) % 360
        md = sel.dg.median() if len(sel) else np.nan
        if len(sel) >= 3 and md > -0.05:
            v = "PASS"
        elif len(sel) >= 3 and md <= -0.07:
            v = "FAIL"
        else:
            v = "PASS" if sp.phot_g_scanangle_ampl24.iloc[0] < 0.035 else "INCONCLUSIVE"
        post = me2[(me2.t > T_POST) & me2.angle.notna()]
        pb = post.groupby((post.angle % 180) // 30 * 30).dg.agg(["count", "median"])
        verdict("A6", v, f"event angles {np.round(e.angle.values, 1)}; baseline transits within 15 deg: {len(sel)}, median dm G {md:.4f}, "
                f"min {sel.dg.min() if len(sel) else np.nan:.4f}\nbright-star PA {pang:.1f} deg; (event angle - PA) mod 180: {np.round((e.angle.values - pang) % 180, 1)}\n"
                f"{tbl(sp)}\npost excess by scan angle mod 180:\n```\n{pb.round(4).to_string()}\n```")

    def a7():
        w = others[np.abs(others.t - T_EV) < 1.5]
        e = w.groupby("source_id")[["dg", "dbp", "drp"]].median()
        e = e[w.groupby("source_id").size().reindex(e.index) >= 2]
        step = (e.dg <= -0.10) & (e.dbp <= -0.07) & (e.drp <= -0.07)
        isnv = e.index.isin(nonvar)
        nv = e[isnv]
        fr = step[isnv].mean() if len(nv) else np.nan
        v = "INCONCLUSIVE" if len(nv) < 100 else ("PASS" if fr < 0.005 else "FAIL")
        verdict("A7", v, f"all comparisons n={len(e)}, steps={int(step.sum())}; NON_VARIABLE n={len(nv)}, steps={int(step[isnv].sum())} (fraction {fr:.4f}); "
                f"NON_VARIABLE median dm G in window {nv.dg.median():.4f}, MAD {np.median(np.abs(nv.dg - nv.dg.median())):.4f}")

    evmed = ev.dg.median()
    nonev = me[np.abs(me.t - T_EV) >= 1.5]
    vm = nonev.groupby("visit").agg(t=("t", "median"), n=("t", "size"), dg=("dg", "median"), dbp=("dbp", "median"), drp=("drp", "median"))

    def a8a():
        h = vm[vm.dg <= evmed + 0.04]
        v = "PASS" if len(h) == 0 else ("FAIL" if len(h) >= 3 else "INCONCLUSIVE")
        verdict("A8a", v, f"threshold dm G <= {evmed + 0.04:.4f}: {len(h)} non-event visits ({int((h.t < T_BASE).sum())} pre-event); single transits "
                f"{int((nonev.dg <= evmed + 0.04).sum())}. Baseline dm G std {base.dg.std():.4f}, range {base.dg.min():.3f}..{base.dg.max():.3f}\nAll non-event visits:\n"
                + tbl(vm.assign(year=2010 + vm.t / 365.25).round(4)))

    def a8b():
        g = ev.g_mag.median()
        verdict("A8b", "PASS" if g <= G_UNSPOTTED - 0.03 else "FAIL", f"event median G {g:.4f}, catalogue unspotted G {G_UNSPOTTED} (rotation module)")

    def a8c():
        rot = set(cat[cat.phot_variable_best_class == "SOLARLIKE"].source_id) - {SID}

        def depth(x):
            g = x.g_mag - x.g_mag.median()
            s = g.groupby(visits(x.t.values)).agg(["median", "size"])
            return s[s["size"] >= 2]["median"].min()
        e_all = ev.g_mag.median() - me.g_mag.median()
        dd = pd.Series({i: depth(x) for i, x in c[c.source_id.isin(rot)].groupby("source_id")}, dtype=float).dropna()
        fr = float((dd <= e_all).mean()) if len(dd) else np.nan
        v = "INCONCLUSIVE" if len(dd) < 30 or 0.02 <= fr <= 0.10 else ("PASS" if fr < 0.02 else "FAIL")
        verdict("A8c", v, f"target event relative to all-time median {e_all:.4f}; SOLARLIKE comparisons n={len(dd)}, fraction with a visit at least as bright {fr:.3f}; "
                f"percentiles (5,50,95) of their brightest visit: {np.round(np.percentile(dd, [5, 50, 95]), 3) if len(dd) else None}")

    def a9():
        post = me[me.t > T_POST]
        pv = post.groupby("visit").dg.median()
        sh = others[others.source_id.isin(nonvar) & (others.t > T_POST)].groupby("source_id").dg.median()
        p99 = np.percentile(sh.abs(), 99)
        mm, fr = post.dg.median(), (pv < 0).mean()
        ok = -0.07 <= mm <= -0.02 and fr >= 0.75 and abs(mm) > p99
        yb = base.groupby((2010 + base.t / 365.25).astype(int)).dg.median()
        verdict("A9", "PASS" if ok else "FAIL", f"post median dm G {mm:.4f} (BP {post.dbp.median():.4f}, RP {post.drp.median():.4f}); {len(pv)} visits, "
                f"fraction brighter {fr:.2f}; NON_VARIABLE 99th pct |post shift| {p99:.4f} (n={len(sh)})\nbaseline yearly medians: {yb.round(4).to_dict()}")

    def a10():
        def cone(table):
            a = tap(f"SELECT source_id,phot_g_mean_mag,DISTANCE(POINT(ra,dec),POINT({RA},{DEC}))*3600 AS sep FROM gaiadr4.{table} "
                    f"WHERE 1=CONTAINS(POINT(ra,dec),CIRCLE({RA},{DEC},0.00083333))")
            return a[a.source_id != SID]
        a, s = cone("gaia_source"), cone("gaia_source_environment")
        ipd = tap(f"SELECT ipd_frac_multi_peak,ipd_gof_harmonic_amplitude,ruwe,blended FROM gaiadr4.gaia_source WHERE source_id={SID}")
        bs = c[(c.source_id == BRIGHT) & (np.abs(c.t - T_EV) < 1.5)]
        bm = bs.dg.median()
        ok = len(a) == 0 and len(s) == 0 and ipd.ipd_frac_multi_peak.iloc[0] < 5 and (not len(bs) or abs(bm) < 0.03)
        verdict("A10", "PASS" if ok else "FAIL", f"other sources within 3 arcsec: gaia_source {len(a)}, gaia_source_environment {len(s)}\n{tbl(ipd)}\n"
                f"G=9.6 star event transits {len(bs)}, median dm G {bm:.4f}" + ("\n" + tbl(s) if len(s) else ""))

    def a11():
        got = None
        try:
            def f():
                r = requests.get("https://gea.esac.esa.int/data-server/data", timeout=120,
                                 params=dict(ID=f"Gaia DR4 {SID}", RETRIEVAL_TYPE="EPOCH_PHOTOMETRY_CCD", FORMAT="csv", DATA_STRUCTURE="RAW", RELEASE="Gaia DR4"))
                r.raise_for_status()
                return r.content
            data = retry(f, 3, 15)
            if data[:2] == b"PK":
                z = zipfile.ZipFile(io.BytesIO(data))
                data = z.read(z.namelist()[0])
            got = pd.read_csv(io.BytesIO(data), comment="#")
        except Exception as e:
            print("datalink failed", repr(e))
        if got is None or "af_flux" not in got:
            try:
                r = locate("Golden_sample/EpochPhotometryCcdGoldenSample")
                if r:
                    x = pq.read_table(download(r), filters=[("source_id", "=", SID)]).to_pandas()
                    got = x if len(x) else None
            except Exception as e:
                print("golden sample CCD failed", repr(e))
        if got is None or "af_flux" not in got:
            return verdict("A11", "INCONCLUSIVE", "CCD photometry not retrievable (DataLink failed or unparsed; not found in golden sample)")

        def arr(v):
            if isinstance(v, str):
                return np.array([float(z) if z.strip() not in ("", "null", "NaN", "--") else np.nan for z in v.strip("()[]{} ").split(",")])
            return np.array([np.nan if z is None else z for z in v], float)
        A = {int(i): arr(v) for i, v in zip(got.transit_id, got.af_flux)}
        ref = np.nanmedian(np.array([A[i] for i in base.transit_id if i in A]), 0)
        rows = []
        for _, x in bright.iterrows():
            if int(x.transit_id) in A:
                dm = -2.5 * np.log10(A[int(x.transit_id)] / ref)
                rows.append((round(x.t, 4), int(np.sum(dm <= -0.07)), np.round(dm, 3).tolist()))
        if not rows:
            return verdict("A11", "INCONCLUSIVE", "no matching transits")
        verdict("A11", "PASS" if all(r[1] >= 7 for r in rows) else "FAIL", "(time, n AF CCDs brighter by 0.07, dm per AF)\n" + "\n".join(map(str, rows)))

    def a12():
        from pyasassn.client import SkyPatrolClient

        def f():
            cl = SkyPatrolClient(verbose=False)
            return cl.cone_search(ra_deg=RA, dec_deg=DEC, radius=5, units="arcsec", download=True, threads=1)
        col = retry(f, 3, 30)
        x = col.data.copy()
        x.to_csv(os.path.join(OUT, "asassn_raw.csv"), index=False)
        x["t"] = x.jd - 2455197.5
        if "quality" in x:
            x = x[x.quality != "B"]
        x = x[np.isfinite(x.mag) & (x.mag_err < 0.1) & (x.mag < 20)]
        flt = "phot_filter" if "phot_filter" in x else "filter"
        rows, vals, ws, vmag = [], [], [], []
        for key, s in x.groupby([k for k in ("asas_sn_id", "camera", flt) if k in x]):
            n = s.groupby(np.floor(s.t)).mag.median()
            p = n[(n.index > 2922) & (n.index < 3061)]
            e = n[np.abs(n.index + 0.5 - T_EV) < 5]
            late = n[(n.index > T_POST) & (n.index < 3195)]
            if len(p) < 10:
                continue
            sig = 1.4826 * np.median(np.abs(p - p.median()))
            r = dict(key=str(key), n_pre=len(p), mag_pre=round(p.median(), 3), scatter=round(sig, 3), n_ev=len(e), shift_ev=np.nan, err=np.nan,
                     n_late=len(late), shift_late=round(late.median() - p.median(), 3) if len(late) else np.nan)
            if key[-1] == "V":
                vmag.append(p.median())
            if len(e) >= 2:
                sh = e.median() - p.median()
                er = 1.25 * max(sig, 0.01) * np.sqrt(1 / len(e) + 1 / len(p))
                r.update(shift_ev=round(sh, 3), err=round(er, 3))
                vals.append(sh)
                ws.append(er**-2)
            rows.append(r)
        r = pd.DataFrame(rows)
        if not vals:
            return verdict("A12", "INCONCLUSIVE", f"no camera with both windows ({len(x)} good points)\n" + (tbl(r) if len(r) else ""))
        vals, ws = np.array(vals), np.array(ws)
        sh = np.average(vals, weights=ws)
        er = ws.sum() ** -0.5
        if len(vals) > 1:
            er *= max(1, np.sqrt(np.sum(ws * (vals - sh) ** 2) / (len(vals) - 1)))
        diluted = bool(vmag) and np.median(vmag) < 13.95 - 0.3
        v = "INCONCLUSIVE"
        if not diluted:
            if sh < -0.07 and sh + 3 * er < 0:
                v = "PASS"
            elif sh - 3 * er > -0.10:
                v = "FAIL"
        verdict("A12", v, f"combined event-window shift {sh:.3f} +- {er:.3f} mag; diluted={diluted} (no V data means dilution unchecked)\n" + tbl(r))

    def a13():
        r = locate("Golden_sample/EpochAstrometryGoldenSample")
        x = pq.read_table(download(r), filters=[("source_id", "=", SID)]).to_pandas() if r else []
        if not len(x):
            return verdict("A13", "INCONCLUSIVE", "epoch astrometry not found in golden sample")
        rows = []
        for _, q in x.iterrows():
            for k in range(1, 10):
                try:
                    vals = [q[n][k] for n in ("obs_time_tcb", "scan_pos_angle", "centroid_pos_al", "centroid_pos_error_al", "used_by_agis_al")]
                except IndexError:
                    continue
                if any(v is None or v != v for v in vals) or not vals[4]:
                    continue
                rows.append((q.transit_id, vals[0] / 86400e9, np.radians(vals[1]), vals[2], vals[3], q.parallax_factor_al))
        a = pd.DataFrame(rows, columns=["tid", "t", "th", "w", "e", "pf"])
        tau = (a.t - 2739.375) / 365.25
        X = np.column_stack([np.sin(a.th), np.cos(a.th), a.pf, tau * np.sin(a.th), tau * np.cos(a.th)])
        err = np.hypot(a.e.values, max(float(x.agis_source_excess_noise.iloc[0]), 0.03))
        fit = (a.t < T_BASE).values
        use = fit.copy()
        for _ in range(4):  # 5-parameter fit to the baseline only, 5-sigma clipped
            p = np.linalg.lstsq(X[use] / err[use, None], a.w.values[use] / err[use], rcond=None)[0]
            res = a.w.values - X @ p
            use = fit & (np.abs(res / err) < 5)
        a["res"], a["wt"] = res, err**-2
        g = a.groupby("tid").apply(lambda s: pd.Series(dict(t=s.t.mean(), n=len(s), res=np.average(s.res, weights=s.wt))), include_groups=False).sort_values("t")
        g.to_csv(os.path.join(OUT, "target_astrometry_residuals.csv"))
        e = g[np.abs(g.t - T_EV) < 1.5]
        b = g[g.t < T_BASE]
        post = g[g.t > T_POST]
        rms = 1.4826 * np.median(np.abs(b.res))
        if len(e) and (e.res.abs() < 0.5).all():
            v = "PASS"
        elif len(e) and (e.res.abs() > 1.0).all() and rms < 0.5:
            v = "FAIL"
        else:
            v = "INCONCLUSIVE"
        verdict("A13", v, f"AL residuals (mas) from baseline-only 5-parameter fit. baseline robust scatter {rms:.3f}, 99th pct |res| {np.percentile(b.res.abs(), 99):.3f}; "
                f"post robust scatter {1.4826 * np.median(np.abs(post.res)):.3f}\nevent transits:\n" + tbl(e.round(4)))

    for k, f in zip(KEYS, [a1, a2, a3, a4, a5, a6, a7, a8a, a8b, a8c, a9, a10, a11, a12, a13]):
        def alarm(*_):
            raise TimeoutError("check exceeded 20 minutes")
        signal.signal(signal.SIGALRM, alarm)
        signal.alarm(1200)
        try:
            if len(ev) == 0 and k not in ("A1", "A10", "A12", "A13"):
                verdict(k, "INCONCLUSIVE", "no event transits")
            else:
                f()
        except Exception as e:
            traceback.print_exc()
            verdict(k, "INCONCLUSIVE", "check did not run: " + repr(e)[:500])
        signal.alarm(0)
        report()  # partial report survives a later hang or timeout


def report():
    kills = ["A1", "A2", "A3", "A5", "A6", "A7", "A10"]
    if any(RES.get(k) == "FAIL" for k in kills + ["A11", "A12", "A13"]):
        o = "FAILS"
    elif all(RES.get(k) == "PASS" for k in kills):
        o = "SURVIVES"
    else:
        o = "INCONCLUSIVE"
    if "FAIL" in (RES.get("A8a"), RES.get("A8c")):
        u = "ORDINARY"
    elif RES.get("A8a") == RES.get("A8c") == "PASS":
        u = "UNUSUAL"
    else:
        u = "UNCLEAR"
    s = ["# Review results: Gaia DR4 5792808347020475136", "", f"**Overall (real, not instrumental/blend): {o}**", "",
         f"**Unusual for this star and its class: {u}**", "", "Criteria: ../README.md", "", "| attack | verdict |", "|---|---|"]
    s += [f"| {k} | {RES.get(k, 'not run')} |" for k in KEYS]
    for k in KEYS:
        s += ["", f"## {k}: {RES.get(k, 'not run')}", "", NOTES.get(k, "")]
    with open(os.path.join(OUT, "report.md"), "w") as fh:
        fh.write("\n".join(s) + "\n")
    print("OVERALL", o, "/", u)


if __name__ == "__main__":
    main()
