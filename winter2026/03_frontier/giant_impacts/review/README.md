# Adversarial review: brightening of Gaia DR4 5792808347020475136 at 2018.447

Claim under attack: G (and BP, RP) brightened by ~0.14 mag at 2018.447, normal at
2018.384, 0.03-0.05 mag excess to 2020.0; astrophysical, not instrumental, not a blend.

Run: `pip install numpy pandas pyarrow requests fsspec aiohttp skypatrol && python review.py`
(downloads one ~230 MB EpochPhotometry file; output in `results/report.md`).

## What had been seen when the criteria were fixed (2026-12-05)
Written before any epoch photometry of the target or of comparison stars was inspected.
Already seen: the claim itself, and Gaia catalogue rows: VARIABLE / SOLARLIKE
(rotation modulation, P ~ 4 d), segment constant terms 13.457 / 13.504 / 13.523,
unspotted G = 13.484, spurious-signal G scan-angle amplitude 0.013 mag, a G = 9.6 star
at 32.5". So the rotation attack (A8) is informed by catalogue values; its thresholds
were still set without seeing the light curve.

## Definitions
t = g_obs_time (BJD-2455197.5); year = 2010 + t/365.25. Baseline: t < 3070.
Event window: |t - 3085.2| < 1.5. Post: t > 3086.7. dm = mag - star's baseline median
(negative = brighter). Visit = run of transits with gaps < 3 d. Comparison stars: same
EpochPhotometry file, 12.5 < G < 14.5. "Same transit" = same field of view and CCD row,
time within 120 s.

## Attacks and pass/fail criteria
| id | attack | criterion | kills claim? |
|----|--------|-----------|--------------|
| A1 | does it reproduce? | PASS: >=2 event transits, median dm G <= -0.10, BP and RP <= -0.07, and transits within 1.5 d of t=3062.3 have abs(median dm G) < 0.05. Else FAIL | yes |
| A2 | flags / calibration quality | event transit is clean if g_n_obs>=7, <=2 AF CCDs with phot_ccd_proc_flags & 0x13F, no attitude bit (0x8000), IPD strategy not 1-3, no BP/RP truncation or missing window (acq & 0x000F), and (if VariEpochFlags readable) >=5 AF CCDs used. PASS: >=2 clean transits with dm G <= -0.10. FAIL: none. Else INCONCLUSIVE | yes |
| A3 | magnitude/flux bookkeeping | PASS: mag+2.5log10(flux) agrees with the baseline value to 0.001 mag on every event transit in G, BP, RP, and no event G flux S/N is below the star's 2nd percentile. Else FAIL | yes |
| A4 | colour | PASS: BP and RP both <= -0.07 and abs(dBP-dRP) <= 0.05. Else FAIL (claim "similar in BP and RP" is wrong) | no (descriptive part) |
| A5 | common-mode on the same transits | per event transit, comparison stars on same transit (>=5 needed): abs(median dm) < 0.02 in G, BP, RP and fraction with dm G < -0.07 below 10%. FAIL if any bright event transit violates; INCONCLUSIVE if none has >=5 comparisons | yes |
| A6 | scan angle / bright neighbour / spurious signal | scan angles from commanded_scan_law. PASS: >=3 baseline transits within 15 deg (mod 360) of the event angle(s) with median dm G > -0.05. FAIL: >=3 such with median <= -0.07. Otherwise PASS only if catalogue G scan-angle amplitude < 0.035, else INCONCLUSIVE | yes |
| A7 | how often do other stars step at the same time | comparison stars with >=2 event-window and >=15 baseline transits; step = dm G <= -0.10 and BP, RP <= -0.07. PASS: fraction among NON_VARIABLE < 0.5% (needs >=100 stars). FAIL: >= 0.5% | yes |
| A8a | ordinary variability of this star | count non-event visits whose median dm G is <= (event median + 0.04). PASS 0; FAIL >=3; else INCONCLUSIVE | significance |
| A8b | spots simply vanishing | PASS (beyond spots) if event median G is brighter than catalogue g_unspotted by >= 0.03; else FAIL | significance |
| A8c | how often SOLARLIKE rotators do this | rotators (12.5<G<14.5) in the file with any visit (>=2 transits) whose median is brighter than the star's all-time median by at least the target's event value measured the same way. PASS < 2%; FAIL > 10%; else INCONCLUSIVE | significance |
| A9 | persistence of the excess | post median dm G in [-0.07,-0.02], >=75% of post visits brighter than baseline, and larger in size than the 99th percentile of abs(post shift) of NON_VARIABLE comparisons. PASS all; else FAIL | no (second part of claim) |
| A10 | blend / neighbour | PASS: no other Gaia source (incl. gaia_source_environment) within 3", ipd_frac_multi_peak < 5, and the G=9.6 star (if in the file) has abs(median dm G) < 0.03 in the event window. FAIL otherwise | yes |
| A11 | CCD-level photometry (DataLink, optional) | PASS: every bright event transit has >=7 AF CCDs brighter than baseline G by 0.07. FAIL: otherwise. INCONCLUSIVE: not retrievable | only if FAIL |
| A12 | independent ground photometry (ASAS-SN Sky Patrol) | per camera/filter: median(nights with abs(t-3085.2)<5) - median(2018.0-2018.38); combine, errors from nightly scatter. PASS: shift < -0.07 and shift+3s < 0. FAIL: shift-3s > -0.10 (a 0.10 brightening excluded). Else INCONCLUSIVE. Dilution by the G=9.6 star is reported; if the ASAS-SN mean is >0.3 mag brighter than V~13.95 the result is INCONCLUSIVE | only if FAIL |
| A13 | centroid shift (added later, see note) | golden-sample epoch astrometry, 5-parameter along-scan fit to the baseline only. PASS: every event transit mean residual < 0.5 mas (extra light from a separate source must then lie within a few mas). FAIL: all > 1 mas while baseline scatter < 0.5 mas. Else INCONCLUSIVE | only if FAIL |

Note on A13: added on 2026-12-05 after a local run of A1-A12; its criterion was fixed
after reading only the column names of the epoch astrometry, none of its values.

Overall for the claim (brightening is real and not instrumental/blend):
FAILS if any "kills" attack is FAIL (A11-A13 included); SURVIVES if A1, A2, A3, A5,
A6, A7, A10 are all PASS and A11/A12/A13 are not FAIL; otherwise INCONCLUSIVE.
A separate "unusual for this star" line follows A8a-c: ORDINARY if A8a or A8c FAIL,
UNUSUAL if A8a and A8c PASS, else UNCLEAR. Surviving the instrumental attacks does not
make the event anything other than stellar activity.

## Observations after the local run (post hoc; they change no verdict)
- The claim's "0.03-0.05 excess" understates the first visit after the event: -0.08 mag
  at 2018.57. Later visits range from about -0.02 to -0.055.
- The peak is a single visit (3 transits within 6 h). Onset is only bounded between
  2018.384 and 2018.447, and the peak duration is not measured.
- Before the event the star is flat (G std 0.011, one faint single transit). The
  catalogue SOLARLIKE class and unspotted magnitude may be driven by the step itself, so
  A8b (which uses that magnitude) carries little weight.
- Brightening is nearly grey (BP, G, RP within 0.006 mag). That is not what a flare or
  accretion burst is usually expected to look like; no model was tested here.
- A8c: 1 of 39 SOLARLIKE comparisons has an equally bright visit; its light curve was
  not examined.
- A1-A11 and A13 all rest on Gaia data and calibrations. A12 is the only independent
  test and did not run locally (ASAS-SN server refused the connection through the proxy);
  its code was exercised only on synthetic data.
- A6 rests on 4 baseline transits at matching scan angle; the event covers only
  angles -14 to -11 deg. A13 tests the shift along that one direction only.
- Astrometric residual scatter after the event is somewhat larger than before
  (0.049 vs 0.036 mas in an exploratory fit to all non-event data). Not investigated.
