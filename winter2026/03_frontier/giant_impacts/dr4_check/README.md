# Gaia DR4 check of the giant-impact candidates

Code: `dr4check.py` (I/O, catalogue queries, plots), `stats.py` (the statistics, no I/O), `tests/test_stats.py` (pytest on synthetic light curves).
Workflow: `.github/workflows/dr4-impact-check.yml` (runs pytest, then the check, then commits `results/` with `[skip ci]`).

## Data
* DR4 ids: `gaiadr4.dr3_neighbourhood` on ARI TAP (best `probable_match`, then smallest angular distance); fallback a 1" cone on `gaiadr4.gaia_source`.
* Epochs: the DR4 bulk EpochPhotometry parquet files (one row per transit, G, BP and RP columns), read with the footer/locate pattern of SearchChev `dr4_prediction/p2_github.py`.
  Times are barycentric JD minus 2455197.5; decimal year = 2010 + t/365.25. Magnitude error = 1.0857 / flux_over_error of that epoch.
* DR3 ruwe, astrometric_excess_noise, non_single_star and DR3 NSS tables: ESA Gaia archive TAP (ARI has no DR3). DR4 ruwe, excess noise, IPD flags and a list of NSS / variability product tables with a row for the source: ARI TAP.

## Rejections (all of them)
* R1: epochs whose time or magnitude is null or non-finite.
* R2: epochs with flux_over_error null, non-finite or <= 0.
* No sigma clipping, no magnitude cut. Every other epoch is used, each with its own error.
* `transit_acq_flags` and `transit_proc_flags` are kept in the `*_lc.csv` files. The bulk files describe them only as "transit-level information"; we could not find a bit definition, so the main analysis (`variant = all`) does not reject on them.
  Sensitivity variant `clean` keeps only transits whose `transit_proc_flags` equals the star's most common value (nearly every transit carries the same value, e.g. 564 for J060000, so a zero-flag cut would remove everything); both variants are in `summary.csv`.

## Statistic
* Before/after split at the IR onset date (`t0`, with an optional excluded transition zone of half-width `hw`): J060000 2019.78 (Oct 2019 optical onset), candidate 1 2018.4 +- 0.2 (W2 rise Mar-Aug 2018), ASASSN-21qj 2018.29 +- 0.15 (MJD 58227).
  Candidate 2's IR onset (2021) lies after the DR4 window (ends about 2020.0), so its split is the mid-time of the data and the test is a no-change check only.
* Change = median(after) - median(before) in each of G, BP, RP; positive = fainter. Error = bootstrap (2000 draws): each side is resampled with replacement and every drawn epoch is also perturbed by a Gaussian of its own quoted error. At least 3 epochs per side are required.
* Colour: per-transit BP-RP (same transit), same change statistic. Expected change if the dimming is ordinary dust: 0.52 * dG (E(BP-RP)/A_G for R_V = 3.1, approximate; it varies by about 0.1 with stellar colour). An observed dcol well below that with a significant dG means grey (large-grain or geometric) dimming; the 0.52 is a rough value, not a measurement.
* Largest dimming episode: 30-day bins with >= 2 epochs, bin median minus the pre-split median; the largest positive value (fainter), its date and epoch count. The largest brightening is also tabulated.

## Calibration against matched comparison stars (removes Gaia scanning-law systematics)
* For each target: the 50 nearest Gaia DR4 stars within 30 arcmin with G and BP-RP within +-0.5 and +-0.25 mag of the target (widened stepwise to +-0.75/0.4, +-1.0/0.6, +-1.5/0.8 only if fewer than 50 stars qualify; the tolerance used is in `comp_tolerance`), ruwe < 1.4, phot_bp_n_obs > 20 (stars with fewer than 20 epoch rows are dropped from the distribution).
* The same code, split date and zone are applied to each. The target's change is converted to a z-score against the comparison distribution. Two are reported: classical (mean, sd) and robust (median, 1.4826 MAD). The verdict uses the one with the smaller magnitude. Same for colour and for the largest-dimming statistic.
* Verdict thresholds, fixed before any result was read: z >= +3 dimming; z <= -3 brightening; otherwise nothing detected. The J060000 control must give dG > 0 and z >= +3 with this code before any candidate result is reported (`control_J060000_fired` in `summary.csv`).

## Limits
* DR4 ends about Jan 2020: no post-onset data for candidate 2 and ASASSN-21qj's 2021 eclipse; J060000 has only about 0.2 yr after its onset, so its test rests on few epochs.
* Gaia samples each star about every 1-2 months in clusters of transits, so brief or short-period dips can fall between visits. A flat result means no change larger than the quoted sensitivity in the sampled epochs, not absence of an event.
* The z-score is only as good as the comparison sample (50 stars, partly sharing sky and scanning law with the target). Comparison stars may themselves be variable.
* A companion cannot be excluded or confirmed from photometry; RUWE, excess noise and NSS rows are reported as context only.
