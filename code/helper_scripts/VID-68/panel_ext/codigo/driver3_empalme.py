# -*- coding: utf-8 -*-
"""
VID-68 / panel_ext - Paso 3: aplica el empalme del quiebre 4T2024 (decision de VID-10/VID-31)
al panel extendido NUEVO, SIN re-estimar los coeficientes de enlace.

Usa las MISMAS funciones que VID-31/empalme_panel.py (importado, no copiado) y los MISMOS k
leidos de VID-31/salidas/coeficientes_enlace.csv. Los k usados son del nivel `gran_grupo`
(primer digito del CNO) y `nacional`: NO dependen de la matriz CNO->CIUO, asi que se reusan.

Variantes reproducidas (identicas a VID-31 / VID-40-03):
  empalmado          divide el tramo 2024_T4..2025_T4 por k de gran grupo
  empalmado_nacional k uniforme nacional (control: los EF de trimestre lo absorben)
  empalmado_atipico  solo donde el placebo temporal rechaza al 5 %
  retropolado        variante inversa: multiplica el tramo viejo por k
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path("/home/lucas/tesis-agentes")
WORK = RAIZ / "VID-68" / "panel_ext_work"
OUT_VID41 = WORK / "out_vid41"
DEST = WORK / "out_final"
PANEL = OUT_VID41 / "panel_ocupacion_trimestre_ext_vid41.parquet"
ONDA_QUIEBRE = "2024_T4"


def cargar(ruta: Path, nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


if __name__ == "__main__":
    DEST.mkdir(parents=True, exist_ok=True)
    emp = cargar(RAIZ / "VID-31" / "empalme_panel.py", "empalme_vid31")
    print(f"[driver3] k leidos de {emp.SAL / 'coeficientes_enlace.csv'}")

    p = pd.read_parquet(PANEL)
    print(f"[driver3] panel de entrada: {p.shape} | ondas {p.onda.nunique()} | CNO {p.ocupacion_cod.nunique()}")

    k_gg = emp.cargar_k("gran_grupo")
    k_nac = emp.cargar_k("nacional")
    print(f"[driver3] k gran_grupo: {len(k_gg)} filas | k nacional: {len(k_nac)} filas")

    # --- empalme por gran grupo
    q = emp.aplicar_empalme(p, k_gg)
    q.to_parquet(DEST / "panel_ocupacion_trimestre_ext_vid68_empalmado.parquet", index=False)
    print(f"[driver3] empalmado gran grupo: celdas empalmadas={int(q['empalmado'].sum())}")

    # --- uniforme nacional (control)
    gg = pd.DataFrame({"celda": sorted(p["ocupacion_cod"].str[0].unique())})
    k_nac_b = gg.merge(k_nac[["variable", "k_usado"]], how="cross")
    q_nac = emp.aplicar_empalme(p, k_nac_b)
    q_nac.to_parquet(DEST / "panel_ocupacion_trimestre_ext_vid68_empalmado_nacional.parquet", index=False)
    print(f"[driver3] empalmado nacional: celdas empalmadas={int(q_nac['empalmado'].sum())}")

    # --- selectivo (solo placebo atipico)
    plc = pd.read_csv(emp.SAL / "placebo_temporal_quiebre.csv", sep=";", decimal=",",
                      dtype={"celda": str})
    plc = plc[(plc["nivel"] == "gran_grupo") & (plc["atipico_5pct"] == True)]  # noqa: E712
    base_k = gg.merge(pd.DataFrame({"variable": list(set(k_gg["variable"]))}), how="cross")
    k_atip = base_k.merge(plc[["celda", "variable", "k"]].rename(columns={"k": "k_usado"}),
                          on=["celda", "variable"], how="left")
    k_atip["k_usado"] = k_atip["k_usado"].fillna(1.0)
    q_atip = emp.aplicar_empalme(p, k_atip)
    q_atip.to_parquet(DEST / "panel_ocupacion_trimestre_ext_vid68_empalmado_atipico.parquet", index=False)
    print(f"[driver3] empalmado selectivo: pares (gg x var) con k != 1 = "
          f"{int((k_atip['k_usado'] != 1.0).sum())} de {len(k_atip)}")

    # --- retropolado (variante inversa, codigo de VID-31)
    q_retro = p.copy()
    q_retro["gran_grupo"] = q_retro["ocupacion_cod"].str[0]
    q_retro["empalmado"] = False
    viejo = q_retro["onda"] < ONDA_QUIEBRE
    for var_panel, var_k in emp.MAPA_VAR.items():
        kk = k_gg[k_gg["variable"] == var_k][["celda", "k_usado"]].rename(
            columns={"celda": "gran_grupo", "k_usado": f"k_{var_panel}"}).drop_duplicates("gran_grupo")
        q_retro = q_retro.merge(kk, on="gran_grupo", how="left")
        kv = pd.to_numeric(q_retro[f"k_{var_panel}"], errors="coerce")
        aplica = viejo & kv.notna() & (kv > 0) & q_retro[var_panel].notna()
        q_retro.loc[aplica, var_panel] = q_retro.loc[aplica, var_panel].astype(float) * kv[aplica].astype(float)
        q_retro.loc[aplica, "empalmado"] = True
        if var_panel in emp.TASAS:
            q_retro.loc[aplica, var_panel] = q_retro.loc[aplica, var_panel].clip(0.0, 1.0)
    q_retro["ln_empleo"] = np.log(q_retro["empleo_ponderado"].where(q_retro["empleo_ponderado"] > 0))
    q_retro.to_parquet(DEST / "panel_ocupacion_trimestre_ext_vid68_retropolado.parquet", index=False)
    print(f"[driver3] retropolado: celdas ajustadas={int(q_retro['empalmado'].sum())}")

    # --- k efectivamente aplicados (para el informe)
    kk_gg = k_gg[k_gg["variable"].isin(list(emp.MAPA_VAR.values()))]
    kk_gg.to_csv(DEST / "k_gran_grupo_aplicados.csv", sep=";", decimal=",", index=False)
    k_nac.to_csv(DEST / "k_nacional_aplicados.csv", sep=";", decimal=",", index=False)
    (DEST / "procedencia_empalme.json").write_text(json.dumps({
        "fuente_k": str(emp.SAL / "coeficientes_enlace.csv"),
        "nivel_aplicado": "gran_grupo",
        "nivel_control": "nacional",
        "direccion": "tramo nuevo (2024_T4..2025_T4) dividido por k",
        "onda_quiebre": ONDA_QUIEBRE,
        "ticket_origen": "VID-31 (coef_enlace.py) / VID-40 (03_empalme_ventana_extendida.py)",
        "k_no_reestimados": True,
        "motivo": "los k de gran grupo usan el primer digito del CNO: no dependen de la matriz CNO->CIUO",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("OK")
