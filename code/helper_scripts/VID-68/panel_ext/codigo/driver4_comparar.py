# -*- coding: utf-8 -*-
"""
VID-68 / panel_ext - Paso 4: compara el panel extendido NUEVO (matriz de dos ondas) contra
el panel extendido VIEJO (matriz de una onda) y calcula cobertura y diff de indices.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path("/home/lucas/tesis-agentes")
T = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis")
WORK = RAIZ / "VID-68" / "panel_ext_work"
OUT_VID41 = WORK / "out_vid41"
OUT_VID39 = WORK / "out_vid39"
DEST = WORK / "out_final"

NUEVO = OUT_VID41 / "panel_ocupacion_trimestre_ext_vid41.parquet"
NUEVO_BASE = OUT_VID39 / "panel_ocupacion_trimestre_ext.parquet"
VIEJO = T / "avances" / "VID-41" / "panel_ocupacion_trimestre_ext_vid41.parquet"
VIEJO39 = T / "avances" / "VID-39" / "panel_ocupacion_trimestre_ext.parquet"
BASE2 = RAIZ / "VID-68" / "run_dos_ondas" / "04_panel" / "panel_ocupacion_trimestre.parquet"

COLS_RES = ["empleo_ponderado", "ln_empleo", "salario_horario_nominal", "salario_horario_real",
            "horas_semanales_promedio", "tasa_informalidad", "tasa_cuentapropismo"]
IND = ["c_aioe", "aioe", "theta"]

L = []


def log(*a):
    t = " ".join(str(x) for x in a)
    print(t, flush=True)
    L.append(t)


def forma(d, etiqueta):
    return {"etiqueta": etiqueta, "filas": int(len(d)), "cno": int(d.ocupacion_cod.nunique()),
            "ondas": int(d.onda.nunique()), "celdas_confiables": int(d.confiable.sum()),
            "codigos_confiables": int(d.loc[d.confiable, "ocupacion_cod"].nunique()),
            "empleo_total_M": round(float(d.empleo_ponderado.sum()) / 1e6, 2)}


if __name__ == "__main__":
    nuevo = pd.read_parquet(NUEVO)
    nuevo_base = pd.read_parquet(NUEVO_BASE)
    viejo = pd.read_parquet(VIEJO)
    viejo39 = pd.read_parquet(VIEJO39)
    base2 = pd.read_parquet(BASE2)
    for d in (nuevo, nuevo_base, viejo, viejo39, base2):
        d["ocupacion_cod"] = d["ocupacion_cod"].astype(str).str.zfill(5)

    formas = [forma(nuevo, "NUEVO ext (2 ondas, con salario real 2017)"),
              forma(nuevo_base, "NUEVO ext (2 ondas, base paso 1)"),
              forma(viejo, "VIEJO ext VID-41 (1 onda)"),
              forma(viejo39, "VIEJO ext VID-39 (1 onda)"),
              forma(base2, "BASE 2 ondas (32 ondas; VID-68 run)")]
    log("=== (b) FORMA ===")
    for f in formas:
        log(f)

    # ------------------------------------------------------------------ (c) cobertura
    qa_new = pd.read_csv(OUT_VID39 / "qa_ondas_ext.csv")
    qa_old = pd.read_csv(RAIZ / "VID-39" / "qa_ondas_ext.csv")
    cob = qa_new[["onda", "empleo_total", "cobertura_crosswalk_pct", "empleo_confiable_pct",
                  "ocupaciones_cno"]].rename(columns={
        "cobertura_crosswalk_pct": "cob_nueva_pct", "empleo_confiable_pct": "conf_nueva_pct",
        "ocupaciones_cno": "cno_nuevo"})
    cob = cob.merge(qa_old[["onda", "cobertura_crosswalk_pct", "empleo_confiable_pct",
                            "ocupaciones_cno"]].rename(columns={
        "cobertura_crosswalk_pct": "cob_vieja_pct", "empleo_confiable_pct": "conf_vieja_pct",
        "ocupaciones_cno": "cno_viejo"}), on="onda", how="outer")
    cob["delta_cob_pp"] = (cob.cob_nueva_pct - cob.cob_vieja_pct).round(3)
    cob["delta_conf_pp"] = (cob.conf_nueva_pct - cob.conf_vieja_pct).round(3)
    cob = cob.sort_values("onda").reset_index(drop=True)
    cob.to_csv(DEST / "cobertura_por_onda.csv", sep=";", decimal=",", index=False, encoding="utf-8-sig")
    log("")
    log("=== (c) COBERTURA por onda (nueva vs vieja) ===")
    log(f"velas={int(cob.onda.notna().sum())} | cob nueva media={cob.cob_nueva_pct.mean():.3f} "
        f"| cob vieja media={cob.cob_vieja_pct.mean():.3f} "
        f"| delta medio={cob.delta_cob_pp.mean():.3f} pp | delta min={cob.delta_cob_pp.min():.3f} "
        f"| delta max={cob.delta_cob_pp.max():.3f} | ondas con delta>0={int((cob.delta_cob_pp > 0).sum())}/{len(cob)}")
    log(f"conf nueva media={cob.conf_nueva_pct.mean():.3f} | vieja={cob.conf_vieja_pct.mean():.3f}")

    # ------------------------------------------------------------------ (d) diff indices
    clave = ["onda", "ocupacion_cod"]
    m = viejo[clave + IND + COLS_RES + ["confiable"]].merge(
        nuevo[clave + IND + COLS_RES + ["confiable"]], on=clave, how="outer",
        suffixes=("_viejo", "_nuevo"), indicator=True)
    comunes = m[m._merge == "both"]
    log("")
    log("=== (d) DIFF de indices (celdas comunes) ===")
    log(f"celdas comunes={len(comunes)} | solo viejo={int((m._merge=='left_only').sum())} "
        f"| solo nuevo={int((m._merge=='right_only').sum())}")
    w = comunes["empleo_ponderado_nuevo"].fillna(0.0)
    filas = []
    for c in IND:
        a, b = comunes[f"{c}_viejo"], comunes[f"{c}_nuevo"]
        d = (b - a)
        r = float(a.corr(b))
        filas.append({"variable": c, "correlacion": round(r, 4),
                      "dif_media_abs": round(float(d.abs().mean()), 4),
                      "dif_media_pond": round(float((d * w).sum() / w.sum()), 4),
                      "dif_max_abs": round(float(d.abs().max()), 4),
                      "celdas_que_cambian": int((d.abs() > 1e-9).sum()),
                      "celdas_totales": len(comunes)})
        log(filas[-1])
    dif_ind = pd.DataFrame(filas)
    dif_ind.to_csv(DEST / "diff_indices_ext.csv", sep=";", decimal=",", index=False, encoding="utf-8-sig")

    log("")
    log("--- control: variables de resultado (no dependen de la matriz) ---")
    ctrl = []
    for c in COLS_RES:
        a, b = comunes[f"{c}_viejo"], comunes[f"{c}_nuevo"]
        d = (b - a)
        ctrl.append({"variable": c, "max_abs_dif": float(d.abs().max()),
                     "dif_media_abs": float(d.abs().mean()),
                     "correlacion": round(float(a.corr(b)), 6), "na_viejo": int(a.isna().sum()),
                     "na_nuevo": int(b.isna().sum())})
        log(ctrl[-1])
    pd.DataFrame(ctrl).to_csv(DEST / "control_variables_resultado.csv", sep=";", decimal=",",
                              index=False, encoding="utf-8-sig")

    # top movimientos de c_aioe ponderados por empleo
    top = comunes.copy()
    top["dif_c_aioe"] = top.c_aioe_nuevo - top.c_aioe_viejo
    top = top.reindex(top.dif_c_aioe.abs().sort_values(ascending=False).index)
    top_out = top[["onda", "ocupacion_cod", "c_aioe_viejo", "c_aioe_nuevo", "dif_c_aioe",
                   "empleo_ponderado_nuevo", "aioe_viejo", "aioe_nuevo", "theta_viejo",
                   "theta_nuevo"]].head(25)
    top_out.to_csv(DEST / "c_aioe_top_movimientos.csv", sep=";", decimal=",", index=False,
                   encoding="utf-8-sig")
    # top por empleo (ocupaciones de mayor peso)
    porocu = comunes.groupby("ocupacion_cod", as_index=False).agg(
        c_aioe_viejo=("c_aioe_viejo", "first"), c_aioe_nuevo=("c_aioe_nuevo", "first"),
        emp=("empleo_ponderado_nuevo", "sum"))
    porocu["dif"] = porocu.c_aioe_nuevo - porocu.c_aioe_viejo
    porocu = porocu.sort_values("emp", ascending=False).head(25)
    porocu.to_csv(DEST / "c_aioe_por_ocupacion_mayor_empleo.csv", sep=";", decimal=",", index=False,
                  encoding="utf-8-sig")

    # ------------------------------------------------------------------ confiables
    conf_v = set(viejo.loc[viejo.confiable, "ocupacion_cod"].unique())
    conf_n = set(nuevo.loc[nuevo.confiable, "ocupacion_cod"].unique())
    conf_nb = set(nuevo_base.loc[nuevo_base.confiable, "ocupacion_cod"].unique())
    log("")
    log("=== confiables ===")
    log(f"codigos confiables viejo={len(conf_v)} nuevo={len(conf_n)} (base paso1={len(conf_nb)})")
    log(f"perdidos={sorted(conf_v - conf_n)}")
    log(f"ganados={len(conf_n - conf_v)}: {sorted(conf_n - conf_v)[:60]}")
    emp_conf_nuevo = float(nuevo.loc[nuevo.confiable, "empleo_ponderado"].sum())
    emp_conf_viejo = float(viejo.loc[viejo.confiable, "empleo_ponderado"].sum())
    log(f"empleo en celdas confiables: viejo={100*emp_conf_viejo/viejo.empleo_ponderado.sum():.2f}% "
        f"nuevo={100*emp_conf_nuevo/nuevo.empleo_ponderado.sum():.2f}%")
    log(f"celdas confiables con n_observaciones < 10: "
        f"viejo={int((viejo.confiable & (viejo.n_observaciones < 10)).sum())} "
        f"nuevo={int((nuevo.confiable & (nuevo.n_observaciones < 10)).sum())}")

    # ------------------------------------------------------------------ consistencia con el panel base 2 ondas
    log("")
    log("=== control de consistencia con el panel BASE de dos ondas (32 ondas) ===")
    mm = base2[clave + IND].merge(nuevo[clave + IND], on=clave, how="inner",
                                  suffixes=("_base", "_ext"))
    for c in IND:
        log(f"{c}: max |dif| = {float((mm[f'{c}_ext'] - mm[f'{c}_base']).abs().max()):.3e} "
            f"en {len(mm)} celdas comunes 2018-2025")

    # ------------------------------------------------------------------ json resumen
    resumen = {
        "archivos": {"nuevo": str(NUEVO), "nuevo_base": str(NUEVO_BASE), "viejo": str(VIEJO),
                     "viejo39": str(VIEJO39), "base2": str(BASE2)},
        "formas": formas,
        "cobertura": {"nueva_media_pct": round(float(cob.cob_nueva_pct.mean()), 4),
                      "vieja_media_pct": round(float(cob.cob_vieja_pct.mean()), 4),
                      "delta_medio_pp": round(float(cob.delta_cob_pp.mean()), 4),
                      "delta_min_pp": float(cob.delta_cob_pp.min()),
                      "delta_max_pp": float(cob.delta_cob_pp.max()),
                      "ondas_delta_positivo": int((cob.delta_cob_pp > 0).sum()), "n_ondas": len(cob)},
        "diff_indices": dif_ind.to_dict(orient="records"),
        "control_resultado": ctrl,
        "confiables": {"viejo": len(conf_v), "nuevo": len(conf_n), "perdidos": sorted(conf_v - conf_n),
                       "ganados": len(conf_n - conf_v)},
        "emp_confiable_pct": {"viejo": round(100 * emp_conf_viejo / viejo.empleo_ponderado.sum(), 3),
                              "nuevo": round(100 * emp_conf_nuevo / nuevo.empleo_ponderado.sum(), 3)},
    }
    (DEST / "comparacion_ext.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2,
                                                          default=str), encoding="utf-8")
    (DEST / "log_comparacion.txt").write_text("\n".join(L), encoding="utf-8")
    log("")
    log("OK comparaciones")
