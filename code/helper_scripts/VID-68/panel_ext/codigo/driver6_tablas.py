# -*- coding: utf-8 -*-
"""VID-68 / panel_ext - tablas auxiliares del informe: movimientos de c_aioe ponderados por
empleo a nivel ocupacion, y cobertura de salario real por onda (nuevo vs viejo)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

T = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis")
D = T / "avances" / "VID-68" / "panel_ext"
RAIZ = Path("/home/lucas/tesis-agentes")
W = RAIZ / "VID-68" / "panel_ext_work"

nuevo = pd.read_parquet(D / "panel_ocupacion_trimestre_ext_vid68.parquet")
viejo = pd.read_parquet(T / "avances" / "VID-41" / "panel_ocupacion_trimestre_ext_vid41.parquet")
base2 = pd.read_parquet(RAIZ / "VID-68" / "run_dos_ondas" / "04_panel" / "panel_ocupacion_trimestre.parquet")
for d in (nuevo, viejo, base2):
    d["ocupacion_cod"] = d["ocupacion_cod"].astype(str).str.zfill(5)

# --- movimientos de c_aioe a nivel ocupacion, ponderados por empleo del panel nuevo
o_n = nuevo.groupby("ocupacion_cod", as_index=False).agg(
    c_aioe_nuevo=("c_aioe", "first"), emp=("empleo_ponderado", "sum"))
o_v = viejo.groupby("ocupacion_cod", as_index=False).agg(c_aioe_viejo=("c_aioe", "first"))
o = o_n.merge(o_v, on="ocupacion_cod", how="left")
o["dif"] = o.c_aioe_nuevo - o.c_aioe_viejo
o["peso_empleo_pct"] = 100 * o.emp / o.emp.sum()
o = o.sort_values("dif", key=lambda s: s.abs(), ascending=False)
o.head(20).to_csv(D / "c_aioe_top_ocupaciones_ponderado.csv", sep=";", decimal=",", index=False,
                  encoding="utf-8-sig")
print("=== top 15 ocupaciones por |dif c_aioe| (ponderado por empleo del panel) ===")
print(o.head(15)[["ocupacion_cod", "c_aioe_viejo", "c_aioe_nuevo", "dif", "emp",
                  "peso_empleo_pct"]].to_string(index=False))

# --- cobertura de salario real por onda (nuevo vs viejo)
def sr(d):
    g = d.groupby("onda").agg(celdas=("salario_horario_real", "size"),
                              con_real=("salario_horario_real", lambda s: int(s.notna().sum())))
    g["pct"] = (100 * g.con_real / g.celdas).round(2)
    return g
a, b = sr(nuevo), sr(viejo)
c = pd.DataFrame({"celdas_nuevo": a.celdas, "con_real_nuevo": a.con_real, "pct_nuevo": a.pct,
                  "celdas_viejo": b.celdas, "con_real_viejo": b.con_real, "pct_viejo": b.pct})
c.to_csv(D / "cobertura_salario_real_por_onda.csv", sep=";", decimal=",", encoding="utf-8-sig")
print()
print("=== salario real: celdas con dato ===")
print(f"total nuevo={int(a.con_real.sum())} ({100*a.con_real.sum()/len(nuevo):.1f}%) | "
      f"viejo={int(b.con_real.sum())} ({100*b.con_real.sum()/len(viejo):.1f}%)")
print(c.loc[["2016_T2", "2017_T1", "2017_T4", "2018_T1", "2025_T4"]].to_string())

# --- forma del panel (csv)
filas = []
for et, d in [("NUEVO ext vid68 (2 ondas)", nuevo),
              ("NUEVO ext vid68 base (sin parche 2017)", pd.read_parquet(D / "panel_ocupacion_trimestre_ext_vid68_base.parquet")),
              ("VIEJO ext vid41 (1 onda)", viejo),
              ("VIEJO ext vid39 (1 onda)", pd.read_parquet(T / "avances/VID-39/panel_ocupacion_trimestre_ext.parquet")),
              ("BASE vid68 (2 ondas, 32 ondas)", base2)]:
    filas.append({"panel": et, "filas": len(d), "cno": d.ocupacion_cod.nunique(),
                  "ondas": d.onda.nunique(), "celdas_confiables": int(d.confiable.sum()),
                  "codigos_confiables": int(d.loc[d.confiable, "ocupacion_cod"].nunique()),
                  "empleo_total_M": round(float(d.empleo_ponderado.sum()) / 1e6, 2)})
pd.DataFrame(filas).to_csv(D / "forma_panel_ext.csv", sep=";", decimal=",", index=False,
                           encoding="utf-8-sig")
print()
print(pd.DataFrame(filas).to_string(index=False))
