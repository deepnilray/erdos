import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np
import stats as S


def lc(seed, n=80, step=0.0, sig=0.01, t0=2018.0, dip=None):
    r = np.random.default_rng(seed)
    t = np.sort(r.uniform(2014.6, 2020.0, n))
    m = 13 + r.normal(0, sig, n) + step * (t > t0)
    if dip:
        m = m + dip[2] * ((t > dip[0]) & (t < dip[1]))
    return t, m, np.full(n, sig)


def test_null_false_positive_rate():
    zs = []
    for s in range(150):
        t, m, e = lc(s)
        r = S.median_change(t, m, e, 2018.0, n_boot=200, seed=s)
        zs.append(r["delta"] / r["err"])
    zs = np.array(zs)
    assert abs(zs.mean()) < 0.3 and 0.7 < zs.std() < 1.4
    assert (np.abs(zs) > 3).mean() < 0.03


def test_step_recovered():
    for s in range(20):
        t, m, e = lc(s, step=0.05)
        r = S.median_change(t, m, e, 2018.0, n_boot=300, seed=s)
        assert abs(r["delta"] - 0.05) < 4 * r["err"] and r["delta"] / r["err"] > 3


def test_sign_convention_fainter_positive():
    t, m, e = lc(1, step=0.3)
    assert S.median_change(t, m, e, 2018.0, n_boot=0)["delta"] > 0.25


def test_gap_excludes_transition():
    t, m, e = lc(2, step=0.3)
    r = S.median_change(t, m, e, 2018.0, hw=0.3, n_boot=0)
    assert r["n_before"] + r["n_after"] < len(t)
    assert abs(r["delta"] - 0.3) < 0.05


def test_too_few_epochs_nan():
    t = np.array([2015.0, 2015.1, 2019.5]); m = np.array([13., 13., 13.]); e = np.full(3, .01)
    assert np.isnan(S.median_change(t, m, e, 2018.0)["delta"])


def test_largest_dimming_found_and_brightening_sign():
    t, m, e = lc(3, n=300, sig=0.01, dip=(2019.0, 2019.2, 0.3))
    d = S.largest_dimming(t, m, 2018.0)
    assert 0.2 < d["dim"] < 0.35 and 2019.0 < d["t"] < 2019.2
    t, m, e = lc(3, n=300, sig=0.01, dip=(2019.0, 2019.2, -0.3))
    d = S.largest_dimming(t, m, 2018.0)
    assert d["bright"] < -0.2 and d["dim"] < 0.1


def test_zscore_and_conservative_choice():
    rng = np.random.default_rng(0)
    ref = rng.normal(0, 0.02, 50)
    z = S.zscore(0.2, ref)
    assert 6 < z["z"] < 14
    ref2 = np.concatenate([rng.normal(0, 0.02, 45), [0.5, -0.5, 0.6, -0.6, 0.4]])  # outliers inflate sd, not MAD
    z2 = S.zscore(0.1, ref2)
    assert abs(z2["z"]) == min(abs(z2["z_std"]), abs(z2["z_mad"]))
    assert np.isnan(S.zscore(0.1, ref[:3])["z"])


def test_colour_expectation_and_verdict():
    assert abs(S.colour_expectation(0.1) - 0.052) < 1e-9
    assert S.verdict(3.5) == "dimming" and S.verdict(-3.5) == "brightening" and S.verdict(1) == "nothing"
    assert S.verdict(float("nan")) == "undetermined"
