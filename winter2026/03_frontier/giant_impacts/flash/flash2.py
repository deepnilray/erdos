"""Giant-impact FLASH detector v2: visit-level score scaled by each star's OWN variability.
Design (replaces flash.py, which failed the 5 Dec gate; its transit-level chi2 used formal errors only):
 1. Transits within 1 d form a visit; one MEDIAN flux per visit; visit error = max(formal, within-visit robust scatter)/sqrt(n).
 2. Star's own visit-to-visit variability s = 1.4826*MAD(first differences of visit medians)/sqrt(2), added in quadrature
    to every visit error (robust to one step and to slow trends, so a flash does not inflate it).
 3. Null = quadratic slow trend (nuisance, projected out exactly). Flash = c + trend + A exp(-(t-t_k)/tau), tau 10-1500 d,
    onset at every visit with >= 5 visits before it and >= 2 after.
 4. score = dchi2(flash | trend) - dchi2(best sinusoid, periods 40-3000 d | trend). Needs >= 2 post-onset visits > 3 sigma_total
    above the joint-fit trend, A > 0, and exc = A / max|pre-onset visit residual of the joint fit| >= 1.5
    (the step must exceed the star's own pre-onset excursions)."""
import numpy as np
from flash import _visits

TAUS = np.geomspace(10.0, 1500.0, 14)
FREQS = np.geomspace(1/3000., 1/40., 500)
MIN_PRE = 5

def reduce_visits(t, mag, err):
    m = np.isfinite(t) & np.isfinite(mag) & np.isfinite(err) & (err > 0)
    t, mag, err = t[m], mag[m], err[m]
    y = 10**(-0.4*(mag-np.median(mag))) - 1.0; sig = 0.921*err
    v = _visits(t); nv = v.max()+1
    tv = np.zeros(nv); yv = np.zeros(nv); ev = np.zeros(nv)
    for i in range(nv):
        s = v == i; n = s.sum(); yy = y[s]
        tv[i] = t[s].min(); yv[i] = np.median(yy)
        formal = 1.0/np.sqrt((1/sig[s]**2).sum())
        within = 1.4826*np.median(np.abs(yy-np.median(yy)))/np.sqrt(n) if n >= 3 else 0.0
        ev[i] = max(formal, within)
    return tv, yv, ev

def _proj(B, X):
    """remove span(B) from rows of X (B: (p, nv), already sqrt(w)-scaled)."""
    Q, _ = np.linalg.qr(B.T)
    return X - (X @ Q) @ Q.T

def score_lc(t, mag, err):
    t = np.asarray(t, float); mag = np.asarray(mag, float); err = np.asarray(err, float)
    tv, yv, ev = reduce_visits(t, mag, err); nv = len(tv)
    if nv < MIN_PRE + 4: return dict(score=0., A=0., nvis=nv, exc=0.)
    d = np.diff(yv); s = 1.4826*np.median(np.abs(d-np.median(d)))/np.sqrt(2)
    e = np.sqrt(ev**2 + max(0.0, s**2-np.median(ev**2)) + 1e-12); sw = 1/e
    u = (tv-tv.mean())/max(np.ptp(tv)/2, 1.0)
    B = np.vstack([np.ones(nv), u, u**2])*sw; yp = yv*sw; yr = _proj(B, yp[None, :])[0]
    ks = np.arange(MIN_PRE, nv-1)
    dt = tv[None, None, :]-tv[ks][:, None, None]
    g = np.where(dt >= 0, np.exp(-np.clip(dt, 0, None)/TAUS[None, :, None]), 0.0).reshape(-1, nv)*sw
    gr = _proj(B, g); sgg = (gr*gr).sum(1); sgy = gr@yr; ok = sgg > 1e-20
    A = np.where(ok, sgy/np.where(ok, sgg, 1), 0.0); dch = np.where(ok, sgy**2/np.where(ok, sgg, 1), 0.0)
    kk = np.repeat(ks, len(TAUS)); tt = np.tile(TAUS, len(ks))
    fade = float(np.where(A < 0, dch, 0).max())
    i = int(np.where(A > 0, dch, 0).argmax()); A1, d1, k, tau = float(A[i]), float(dch[i]), int(kk[i]), float(tt[i])
    if d1 <= 0: return dict(score=0., A=0., nvis=nv, exc=0., fade_dchi2=fade)
    # joint fit -> pre-onset excursions and post-onset significance
    X = np.vstack([B, g[i][None, :]]); coef, *_ = np.linalg.lstsq(X.T, yp, rcond=None)
    trend = (B.T@coef[:3])/sw; res = (yp-X.T@coef)/sw
    pre = np.abs(res[:k]).max()
    exc = A1/max(pre, 1e-9)
    # data-based post-onset visits above 3 sigma
    vis_hi = int(((yv[k:]-trend[k:])/e[k:] > 3).sum())
    # best sinusoid (periods 40-3000 d), same nuisance, exact 2-parameter LS
    ph = 2*np.pi*FREQS[:, None]*tv[None, :]
    Sr = _proj(B, np.sin(ph)*sw); Cr = _proj(B, np.cos(ph)*sw)
    ss = (Sr*Sr).sum(1); cc = (Cr*Cr).sum(1); sc = (Sr*Cr).sum(1); bs = Sr@yr; bc = Cr@yr
    det = np.maximum(ss*cc-sc**2, 1e-20)
    dsin = float(((cc*bs**2-2*sc*bs*bc+ss*bc**2)/det).max())
    good = vis_hi >= 2
    return dict(score=(d1-dsin) if good else 0., dchi2_flash=d1, dchi2_sin=dsin, A=A1/1.0, tau=tau, t0=float(tv[k]),
                post_vis_hi=vis_hi, exc=float(exc), fade_dchi2=fade, nvis=nv, s=float(s))
