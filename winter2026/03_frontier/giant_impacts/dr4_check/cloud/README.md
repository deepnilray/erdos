# Cloud run of 2026-12-05 (scripts as run; outputs in ../results_cloud/)
Uses ../dr4check.py and ../stats.py as they were at commit 28b89b3, with: ESA TAP instead of ARI (ARI hung), the bulk file list
read from the CDN _MD5SUM.txt, and comparison stars within a radius widened stepwise 0.5-5 deg until 50 qualify (J060000 needed 2 deg).
Order: get.py (target epochs), run.py (J060000, candidate 1, ASASSN-21qj), run2.py (candidate 2), cmp.py (same-transit
comparisons), an.py (astrometry, RV), ast2.py (blend offset), asn.py (ASAS-SN), fl.py (flash scores). Paths are session paths.
In summary.csv only variant=all rows are meaningful: the zero-flag "clean" variant of that code version removes every transit.
