# Review results: Gaia DR4 5792808347020475136

**Overall (real, not instrumental/blend): SURVIVES**

**Unusual for this star and its class: UNCLEAR**

Criteria: ../README.md

| attack | verdict |
|---|---|
| A1 | PASS |
| A2 | PASS |
| A3 | PASS |
| A4 | PASS |
| A5 | PASS |
| A6 | PASS |
| A7 | PASS |
| A8a | PASS |
| A8b | PASS |
| A8c | INCONCLUSIVE |
| A9 | PASS |
| A10 | PASS |
| A11 | PASS |
| A12 | INCONCLUSIVE |
| A13 | PASS |

## A1: PASS

file Photometry/EpochPhotometry/data/region=A0030/sector_001/EpochPhotometry_A0030_001_010.parquet; 104 clean transits of 105; 65 baseline.
Event n=3 median dm G/BP/RP = -0.1411/-0.1468/-0.1408; pre-window n=4 dm G = -0.0017
```
        t  fov  row  g_n_obs   g_mag      dg     dbp     drp
3018.1275    1    5        8 13.5457  0.0115  0.0146  0.0093
3061.8627    1    7        9 13.5315 -0.0027 -0.0012 -0.0003
3061.9367    2    7        9 13.5335 -0.0007 -0.0076 -0.0007
3062.1128    1    2        9 13.5302 -0.0040 -0.0069 -0.0019
3062.1869    2    2        9 13.5340 -0.0002 -0.0049 -0.0022
3085.1198    1    2        9 13.3931 -0.1411 -0.1405 -0.1428
3085.1939    2    5        8 13.3907 -0.1435 -0.1468 -0.1408
3085.3700    1    7        9 13.3944 -0.1398 -0.1478 -0.1353
3130.1032    1    6        9 13.4449 -0.0892 -0.0927 -0.0918
3130.1772    2    4        8 13.4585 -0.0757     NaN     NaN
3161.6648    2    1        9 13.4908 -0.0434  0.0542 -0.0424
3161.8410    1    6        9 13.4906 -0.0436 -0.0488 -0.0420
```

## A2: PASS

clean bright event transits: 3; VariEpochFlags rows found: 105. Baseline fraction of AF CCDs with flags&0x13F: 0.044
```
        t  g_n_obs  nbadAF    acq  proc  used_AF      dg  clean                                       ccd_flags
3085.1198        9       0 0x2130 0x234        9 -0.1411   True  0 64 128 128 128 128 128 128 128 128 3712 7744
3085.1939        8       1 0x21b0 0x234        8 -0.1435   True  0 128 72 128 128 128 128 128 128 128 3712 3712
3085.3700        9       0 0x2030 0x234        9 -0.1398   True 0 128 128 128 128 128 128 128 128 128 3712 7744
```

## A3: PASS

max zeropoint deviation {'g': 0.0, 'bp': 1.9073486328125e-06, 'rp': 0.0}
event G S/N [1454. 1694. 1242.]; 2nd percentile 233

## A4: PASS

event dBP=-0.1468 dRP=-0.1408 dBP-dRP=-0.0060; baseline slope d(BP-RP)/dG=0.39

## A5: PASS

```
        t  fov  row  target_dg  n  med_dg  med_dbp  med_drp  frac_bright   ok
3085.1198    1    2    -0.1411 83 -0.0007  -0.0003   0.0008        0.012 True
3085.1939    2    5    -0.1435 89 -0.0003   0.0014  -0.0005        0.000 True
3085.3700    1    7    -0.1398 93 -0.0002  -0.0013  -0.0004        0.000 True
```

## A6: PASS

event angles [-13.6 -12.7 -10.7]; baseline transits within 15 deg: 4, median dm G -0.0017, min -0.0070
bright-star PA 231.7 deg; (event angle - PA) mod 180: [114.7 115.6 117.6]
```
 phot_g_scanangle_ampl24  phot_g_scanangle_sig24  phot_g_corr_ipd  phot_g_corr_exf
                0.013489                2.748673         0.054374        -0.139888
```
post excess by scan angle mod 180:
```
       count  median
angle               
0.0       12 -0.0334
60.0       8 -0.0441
90.0       8 -0.0333
120.0      8 -0.0436
```

## A7: PASS

all comparisons n=612, steps=0; NON_VARIABLE n=457, steps=0 (fraction 0.0000); NON_VARIABLE median dm G in window -0.0004, MAD 0.0007

## A8a: PASS

threshold dm G <= -0.1011: 0 non-event visits (0 pre-event); single transits 0. Baseline dm G std 0.0112, range -0.008..0.065
All non-event visits:
```
        t  n      dg     dbp     drp      year
1701.9403  1 -0.0003 -0.0069  0.0035 2014.6597
1779.4235  2  0.0115  0.0063  0.0082 2014.8718
1792.5521  2  0.0135  0.0176  0.0129 2014.9077
1833.8679  2  0.0104  0.0102  0.0079 2015.0209
1851.9569  1  0.0650     NaN     NaN 2015.0704
1887.5880  2 -0.0060 -0.0090 -0.0047 2015.1679
1919.9501  2 -0.0036 -0.0073 -0.0029 2015.2565
1947.0760  2 -0.0078 -0.0152 -0.0053 2015.3308
2021.1908  2  0.0192  0.0173  0.0137 2015.5337
2058.6365  1 -0.0070 -0.0124 -0.0037 2015.6362
2093.6470  2 -0.0070 -0.0123 -0.0145 2015.7321
2115.1070  1  0.0112     NaN     NaN 2015.7908
2156.3371  2  0.0010     NaN     NaN 2015.9037
2168.8410  2 -0.0031 -0.0035 -0.0020 2015.9380
2209.5726  1  0.0000  0.0046 -0.0025 2016.0495
2230.2474  1  0.0043  0.0000  0.0086 2016.1061
2264.2235  1  0.0082  0.0029 -0.0178 2016.1991
2300.2089  1  0.0069     NaN     NaN 2016.2976
2325.5374  1  0.0069  0.0062  0.0042 2016.3670
2374.2362  2  0.0018  0.0080  0.0022 2016.5003
2401.9488  1 -0.0035 -0.0053  0.0007 2016.5762
2472.2233  1 -0.0038 -0.0078 -0.0141 2016.7686
2490.9730  1  0.0059  0.0047  0.0023 2016.8199
2532.6629  1  0.0094  0.0085  0.0068 2016.9341
2545.6298  2  0.0001 -0.0019  0.0003 2016.9696
2585.3664  1  0.0167  0.0259  0.0122 2017.0783
2608.6327  2  0.0138  0.0158  0.0110 2017.1420
2640.9909  2  0.0170 -0.0130  0.0035 2017.2306
2681.1008  2 -0.0071 -0.0128 -0.0023 2017.3405
2704.7693  2 -0.0030 -0.0074 -0.0035 2017.4053
2752.3421  2  0.0006  0.0007  0.0034 2017.5355
2782.0862  2 -0.0062 -0.0001 -0.0022 2017.6169
2812.3231  2 -0.0017 -0.0006  0.0001 2017.6997
2850.4957  1 -0.0010  0.0024 -0.0049 2017.8042
2866.8213  1 -0.0029  0.0208 -0.0006 2017.8489
2908.7227  2  0.0001  0.0004  0.0007 2017.9636
2922.9393  1 -0.0023 -0.0030  0.0008 2018.0026
2961.3948  1  0.0004  0.0000 -0.0021 2018.1079
2987.4245  2  0.0009  0.0041  0.0027 2018.1791
3018.1275  1  0.0115  0.0146  0.0093 2018.2632
3062.0248  4 -0.0017 -0.0059 -0.0013 2018.3834
3130.1402  2 -0.0825 -0.0927 -0.0918 2018.5699
3161.7529  2 -0.0435  0.0027 -0.0422 2018.6564
3188.9051  1 -0.0498 -0.0565 -0.1103 2018.7307
3228.3214  2 -0.0456 -0.0461 -0.0541 2018.8387
3242.8244  2 -0.0459 -0.0471 -0.0459 2018.8784
3284.5131  2 -0.0546 -0.0540 -0.0521 2018.9925
3300.5157  2 -0.0418 -0.0467 -0.0470 2019.0363
3337.4777  2 -0.0453 -0.0466 -0.0424 2019.1375
3366.5044  1 -0.0325 -0.0308 -0.0339 2019.2170
3395.4633  2 -0.0457 -0.0565 -0.0461 2019.2963
3442.4493  2 -0.0209 -0.0156 -0.0200 2019.4249
3466.3305  2 -0.0344 -0.0365 -0.0366 2019.4903
3484.7595  2 -0.0285 -0.0349 -0.0295 2019.5408
3523.8469  2 -0.0396 -0.0353 -0.0400 2019.6478
3554.0215  2 -0.0202 -0.0189 -0.0268 2019.7304
3582.6881  2 -0.0301 -0.0323 -0.0334 2019.8089
3627.8878  2 -0.0368 -0.0382 -0.0362 2019.9326
3650.4125  4 -0.0331 -0.0326 -0.0350 2019.9943
```

## A8b: PASS

event median G 13.3931, catalogue unspotted G 13.484426 (rotation module)

## A8c: INCONCLUSIVE

target event relative to all-time median -0.1371; SOLARLIKE comparisons n=39, fraction with a visit at least as bright 0.026; percentiles (5,50,95) of their brightest visit: [-0.059 -0.012 -0.004]

## A9: PASS

post median dm G -0.0398 (BP -0.0382, RP -0.0396); 18 visits, fraction brighter 1.00; NON_VARIABLE 99th pct |post shift| 0.0025 (n=460)
baseline yearly medians: {2014: 0.012400000356137753, 2015: -0.00279999990016222, 2016: 0.002099999925121665, 2017: -0.0010000000474974513, 2018: -0.00019999999494757503}

## A10: PASS

other sources within 3 arcsec: gaia_source 0, gaia_source_environment 0
```
 ipd_frac_multi_peak  ipd_gof_harmonic_amplitude     ruwe  blended
                   0                    0.034973 1.026938        0
```
G=9.6 star event transits 3, median dm G 0.0010

## A11: PASS

(time, n AF CCDs brighter by 0.07, dm per AF)
(3085.1198, 9, [-0.14, -0.143, -0.138, -0.144, -0.143, -0.14, -0.145, -0.141, -0.14])
(3085.1939, 8, [-0.144, nan, -0.142, -0.142, -0.143, -0.143, -0.148, -0.143, -0.145])
(3085.37, 9, [-0.138, -0.138, -0.138, -0.138, -0.141, -0.146, -0.14, -0.139, -0.143])

## A12: INCONCLUSIVE

check did not run: ConnectTimeout(MaxRetryError("HTTPConnectionPool(host='asassn-lb01.ifa.hawaii.edu', port=9006): Max retries exceeded with url: /get_current_message (Caused by ConnectTimeoutError(<HTTPConnection(host='asassn-lb01.ifa.hawaii.edu', port=9006) at 0x77bbdc8810d0>, 'Connection to asassn-lb01.ifa.hawaii.edu timed out. (connect timeout=None)'))"))

## A13: PASS

AL residuals (mas) from baseline-only 5-parameter fit. baseline robust scatter 0.033, 99th pct |res| 0.070; post robust scatter 0.065
event transits:
```
        t   n     res
3085.1166 9.0 -0.0169
3085.1906 9.0 -0.0296
3085.3668 9.0 -0.0475
```
