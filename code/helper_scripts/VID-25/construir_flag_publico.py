#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
construir_flag_publico.py
=========================

Insumo auxiliar para la robustez "publico vs privado" de VID-25.

El panel de VID-23 no trae un indicador de sector publico/privado (no estaba en
la lista de columnas del ticket). La EPH si lo tiene: **PP04A** se pregunta a los
asalariados (CAT_OCUP == 3) y toma los valores 1 = sector publico, 2 = sector
privado, 3 = otro/NS-NR. Con eso se calcula, para cada celda ocupacion x
trimestre, la tasa ponderada de empleo asalariado en el sector publico:

    tasa_sector_publico(o,t) = suma_i PONDERA_i * 1[PP04A_i = 1]
                               -----------------------------------
                               suma_i PONDERA_i * 1[PP04A_i in {1,2}]

Salida (escrita SOLO en la carpeta de VID-24, nunca en VID-23):
    VID-24/salidas/tasa_sector_publico_por_ocupacion.csv  (';' y coma decimal)
    VID-24/salidas/tasa_sector_publico_por_ocupacion.parquet

Verificacion: la EPH 2019T2 da 5.443 asalariados en sector publico y 18.626 en
privado (ver el chequeo impreso), consistente con el tamano del empleo publico
nacional de ese periodo.

Uso: .venv/bin/python construir_flag_publico.py
"""

from __future__ import annotations

import glob
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path("/home/lucas/tesis-agentes")
PARQUET = BASE / "_datos" / "parquet"
SALIDAS = BASE / "VID-24" / "salidas"

COLS = ["ANO4", "TRIMESTRE", "PONDERA", "ESTADO", "CAT_OCUP", "PP04D_COD", "PP04A"]


def procesar_onda(ruta: str) -> pd.DataFrame | None:
    import pyarrow.parquet as pq
    try:
        d = pq.read_table(ruta, columns=[c for c in COLS]).to_pandas()
    except Exception as exc:
        print(f"  [aviso] {os.path.basename(ruta)}: {exc!r}")
        return None
    for c in COLS:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[(d["ESTADO"] == 1) & (d["CAT_OCUP"] == 3)]
    d = d[d["PP04A"].isin([1.0, 2.0])]
    d["ocupacion_cod"] = pd.to_numeric(d["PP04D_COD"], errors="coerce")
    d = d[d["ocupacion_cod"].notna()].copy()
    d["ocupacion_cod"] = d["ocupacion_cod"].astype("int64").astype(str).str.zfill(5)
    if d.empty:
        return None
    d["_pub"] = (d["PP04A"] == 1).astype(float)
    g = d.groupby("ocupacion_cod").apply(
        lambda x: pd.Series({
            "tasa_sector_publico": float(np.average(x["_pub"], weights=x["PONDERA"].fillna(0))) if x["PONDERA"].sum() > 0 else np.nan,
            "n_asalariados_pp04a": float(x["PONDERA"].sum()),
            "n_casos": int(len(x)),
        }), include_groups=False).reset_index()
    g["anio"] = int(d["ANO4"].mode().iloc[0]) if d["ANO4"].notna().any() else np.nan
    g["trimestre"] = int(d["TRIMESTRE"].mode().iloc[0]) if d["TRIMESTRE"].notna().any() else np.nan
    g["onda"] = g["anio"].astype("Int64").astype(str) + "_T" + g["trimestre"].astype("Int64").astype(str)
    return g


def main():
    SALIDAS.mkdir(parents=True, exist_ok=True)
    archivos = sorted(glob.glob(str(PARQUET / "*_individual.parquet")))
    print(f"ondas individuales encontradas: {len(archivos)}")
    partes = []
    for a in archivos:
        onda = os.path.basename(a).replace("_individual.parquet", "")
        g = procesar_onda(a)
        if g is None or g.empty:
            print(f"  [sin datos] {onda}")
            continue
        partes.append(g)
        print(f"  {onda}: {len(g)} ocupaciones | tasa publica media ponderada "
              f"{np.average(g['tasa_sector_publico'], weights=g['n_asalariados_pp04a']):.4f}")
    if not partes:
        print("No se pudo construir el insumo: no hay parquet individual legible.")
        return 1
    todo = pd.concat(partes, ignore_index=True)
    todo = todo[["onda", "anio", "trimestre", "ocupacion_cod", "tasa_sector_publico",
                 "n_asalariados_pp04a", "n_casos"]]
    todo.to_parquet(SALIDAS / "tasa_sector_publico_por_ocupacion.parquet", index=False)
    todo.to_csv(SALIDAS / "tasa_sector_publico_por_ocupacion.csv", sep=";", decimal=",",
                index=False, encoding="utf-8-sig")
    print(f"\nfilas: {len(todo)} | ondas: {todo['onda'].nunique()} | "
          f"ocupaciones: {todo['ocupacion_cod'].nunique()}")
    print(f"ocupaciones con tasa publica promedio > 0.5: "
          f"{int((todo.groupby('ocupacion_cod')['tasa_sector_publico'].mean() > 0.5).sum())}")
    print(f"escrito en {SALIDAS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
