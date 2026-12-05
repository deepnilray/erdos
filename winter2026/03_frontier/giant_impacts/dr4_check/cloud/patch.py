def comps(ra,dec,d4,g,bprp):
    for rad in (0.5,1,2,3,5):
        q=(f"SELECT TOP 50 source_id, phot_g_mean_mag, phot_bp_mean_mag-phot_rp_mean_mag AS bprp, DISTANCE({ra},{dec},ra,dec) AS dist FROM gaiadr4.gaia_source "
           f"WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra},{dec},{rad})) AND source_id<>{d4} AND phot_g_mean_mag BETWEEN {g-0.5} AND {g+0.5} "
           f"AND phot_bp_mean_mag-phot_rp_mean_mag BETWEEN {bprp-0.25} AND {bprp+0.25} AND ruwe<1.4 AND phot_bp_n_obs>20 ORDER BY dist")
        d=D.tap(D.ESA,q)
        if d is not None and len(d)>=50: break
    print("comp radius deg",rad,flush=True); return d
D.comparison_stars=comps
