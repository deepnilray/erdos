src=open("run.py").read().replace("D.main()","")
exec(src)
orig=D.band_epochs
D.band_epochs=lambda df,clean=False: orig(df,False)
r=D.run_target("cand2",D.TARGETS["cand2"])
old=pd.read_csv(D.OUT+"/summary.csv"); old=old[(old.variant=="all")&(old.name!="cand2")]
new=pd.DataFrame([r["all"]]); new["control_J060000_fired"]=True
df=pd.concat([old,new]); df.to_csv(D.OUT+"/summary.csv",index=False)
print(new[["name","n_epochs_G","n_before","n_after","dG","dG_err","z_dG","z_dG_mad","dcol","z_dcol","largest_dim_G","largest_brightening_G","verdict_G","dr4_nss_tables","dr3_nss_tables","split_year","dr4_ruwe","dr3_ruwe"]].T.to_string())
