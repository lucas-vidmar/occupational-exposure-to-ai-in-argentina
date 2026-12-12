# -*- coding: utf-8 -*-
"""VID-64 - empleo 2022 T2 por codigo CNO (cache local)."""
from pathlib import Path

import pandas as pd

B = Path("/home/lucas/tesis-agentes")
SRC = B / "copia/eph/ondas/2022_T2/usu_individual_T222.xlsx"
OUT = B / "VID-64/data/empleo_2022_por_cno.csv"

print("leyendo", SRC, "->", SRC.resolve())
d = pd.read_excel(SRC, usecols=["PONDERA", "ESTADO", "PP04D_COD"], dtype={"PP04D_COD": str},
                  engine="calamine")
print("filas", len(d), "| ocupados", int((d.ESTADO == 1).sum()))
o = d[d.ESTADO == 1].copy()
o["cno5"] = o.PP04D_COD.astype(str).str.strip().str.zfill(5)
o["pondera"] = o.PONDERA.astype(float)
emp = o.groupby("cno5", as_index=False).agg(poblacion=("pondera", "sum"), n_obs=("pondera", "size"))
emp["share"] = emp.poblacion / emp.poblacion.sum()
emp = emp.sort_values("cno5")
emp.to_csv(OUT, index=False, sep=";", decimal=",")
print("CNO distintos:", len(emp), "| empleo expandido total:", f"{emp.poblacion.sum():,.0f}")
print(emp.sort_values("poblacion", ascending=False).head(8).to_string(index=False))
print("escrito", OUT)
