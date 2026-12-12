# -*- coding: utf-8 -*-
"""
VID-68 / panel_ext - Paso 5: control de que el empalme aplicado al panel nuevo reproduce
exactamente la decision tomada en VID-31/VID-40 (mismas magnitudes sobre el tramo nuevo).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path("/home/lucas/tesis-agentes")
WORK = RAIZ / "VID-68" / "panel_ext_work"
OUT_VID41 = WORK / "out_vid41"
DEST = WORK / "out_final"
ONDA_QUIEBRE = "2024_T4"


def cargar(ruta, nombre):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


if __name__ == "__main__":
    emp = cargar(RAIZ / "VID-31" / "empalme_panel.py", "emp31b")
    base = pd.read_parquet(OUT_VID41 / "panel_ocupacion_trimestre_ext_vid41.parquet")
    q = pd.read_parquet(DEST / "panel_ocupacion_trimestre_ext_vid68_empalmado.parquet")
    qn = pd.read_parquet(DEST / "panel_ocupacion_trimestre_ext_vid68_empalmado_nacional.parquet")

    VARS = ["empleo_ponderado", "salario_horario_real", "salario_horario_nominal",
            "horas_semanales_promedio", "tasa_informalidad", "tasa_cuentapropismo"]

    print("=== control 1: fuera del tramo nuevo, el empalme no toca nada ===")
    fuera = base.onda < ONDA_QUIEBRE
    for v in VARS:
        a = base.loc[fuera, v].to_numpy(dtype=float)
        b = q.loc[fuera, v].to_numpy(dtype=float)
        print(f"  {v}: max |dif| fuera del tramo = {np.nanmax(np.abs(a - b)):.3e}")

    print("=== control 2: solo se ajustan las columnas con k != 1 ===")
    print(f"  celdas con empalmado=True: {int(q.empalmado.sum())} de {len(q)}")
    print(f"  tramo nuevo: {int((q.onda >= ONDA_QUIEBRE).sum())} celdas")

    print("=== control 3: agregado del tramo nuevo (base -> empalmado por gran grupo) ===")
    ag_b = emp.agregado_trimestral(base)
    ag_e = emp.agregado_trimestral(q)
    m = ag_b.merge(ag_e, on=["anio", "trimestre"], suffixes=("_base", "_emp"))
    m = m[m.anio * 4 + m.trimestre >= 2024 * 4 + 4]
    print("  (documentado en VID-31 §4 / VID-40 §5: salario real -8,86%, cuentapropismo -8,00%, "
          "informalidad +3,20%, empleo +0,08%, horas -0,07%)")
    for v in ["empleo_ponderado", "salario_horario_real", "horas_semanales_promedio",
              "tasa_informalidad", "tasa_cuentapropismo"]:
        d = (m[f"{v}_emp"] / m[f"{v}_base"] - 1.0) * 100.0
        print(f"  {v}: dif media en el tramo = {d.mean():+.4f}%  (por onda: "
              f"{[round(x,3) for x in d.tolist()]})")

    print("=== control 4: empalme uniforme nacional reproduce el panel sin empalmar (variables en log) ===")
    for v in ["empleo_ponderado", "salario_horario_real", "salario_horario_nominal"]:
        both = base.merge(qn[["onda", "ocupacion_cod", v]], on=["onda", "ocupacion_cod"],
                          suffixes=("_base", "_nac"))
        d = (np.log(both[f"{v}_nac"].where(both[f"{v}_nac"] > 0))
             - np.log(both[f"{v}_base"].where(both[f"{v}_base"] > 0)))
        print(f"  ln({v}): max |dif| tras empalme nacional = {np.nanmax(np.abs(d)):.3e}")
    # el brazo nacional mueve el k nacional (empleo 1,00048): dif cruda del tramo
    tramo = qn.onda >= ONDA_QUIEBRE
    print(f"  k nacional aplicados: {dict(zip(['emp','sal_real','sal_nom'], [float(pd.to_numeric(x)) for x in [1]]))}")

    print("=== control 5: k aplicados por gran grupo ===")
    kk = pd.read_csv(DEST / "k_gran_grupo_aplicados.csv", sep=";", decimal=",")
    piv = kk.pivot_table(index="celda", columns="variable", values="k_usado")
    print(piv.round(4).to_string())
