import pandas as pd, numpy as np

c = pd.read_csv("salidas/bootstrap_cno_por_version.csv", sep=";", decimal=",",
                dtype={"pp04d_cod": str})
p = c.pivot_table(index="pp04d_cod", columns="version",
                  values=["sd_c_aioe", "n_obs", "confiable"])
p = p.dropna(subset=[("sd_c_aioe", "2015_T1"), ("sd_c_aioe", "2015_T2"),
                     ("sd_c_aioe", "2015_ambas")])
print("CNO en las tres:", len(p))
deg_t2 = p[("sd_c_aioe", "2015_T2")] <= 0
deg_am = p[("sd_c_aioe", "2015_ambas")] <= 0
print("degenerados en T2:", int(deg_t2.sum()), "| en agrupada:", int(deg_am.sum()))
print("T2 degenerado y agrupada no:", int((deg_t2 & ~deg_am).sum()))
print("T2 no degenerado y agrupada degenerado:", int((~deg_t2 & deg_am).sum()))
n = p[("n_obs", "2015_T2")]
na = p[("n_obs", "2015_ambas")]
m = deg_t2 & ~deg_am
print("\nlos que dejan de ser degenerados: n_obs medio T2 %.1f -> agrupada %.1f"
      % (n[m].mean(), na[m].mean()))
print("  mediana n_obs T2 %.1f | max %.0f" % (n[m].median(), n[m].max()))
