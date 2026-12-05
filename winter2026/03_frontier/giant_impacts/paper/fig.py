import pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
d=pd.read_csv('../dr4_check/results_cloud/cand1_differential_G.csv').dropna(subset=['year','differential_dG'])
base=d[d.year<2018.2].differential_dG.median()
plt.figure(figsize=(7,3.2))
plt.axvspan(2018.19,2018.64,color='0.9',label='infrared rise begins')
plt.scatter(d.year,d.differential_dG-base,s=10,c='k')
plt.gca().invert_yaxis(); plt.xlabel('Year'); plt.ylabel(r'$\Delta G$ (mag)'); plt.legend(frameon=False)
plt.tight_layout(); plt.savefig('fig_g.pdf')
