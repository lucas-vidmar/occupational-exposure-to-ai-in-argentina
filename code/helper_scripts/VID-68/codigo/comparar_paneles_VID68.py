# -*- coding: utf-8 -*-
"""
VID-68 - Diff entre el panel ocupacion x trimestre construido con la matriz de DOS ondas
(2015 T1 + T2, universo validado de 443 codigos) y el panel de UNA onda (2015 T2, 394 codigos).

Que mide
--------
  1. Forma de los dos paneles: filas, ocupaciones CNO, ondas, celdas confiables.
  2. Cobertura del crosswalk por onda, recalculada SOBRE LOS MICRODATOS y para las dos
     matrices (no se lee el qa de ningun panel: se rehace la cuenta).
  3. Celdas comunes (misma ocupacion x mismo trimestre) y cuanto se movieron las variables:
     tratamiento (c_aioe, aioe, theta) y resultados (ln empleo, salario nominal y real, horas,
     informalidad, cuentapropismo), con media ponderada por empleo, correlaciones y maximos.
  4. Ocupaciones que la matriz de dos ondas agrega y su peso en el empleo.
  5. Comparacion de los betas del event study (tabla_capitulo5.csv) de las dos corridas.

Uso
---
    /home/lucas/tesis-agentes/.venv/bin/python /home/lucas/tesis-agentes/VID-68/comparar_paneles_VID68.py

Salidas (en VID-68/salidas/)
    comparacion_paneles.json
    cobertura_por_onda_dos_matrices.csv
    celdas_comunes_variables.csv
    c_aioe_top_movimientos.csv
    betas_event_study_comparados.csv
    log_comparacion.txt
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path("/home/lucas/tesis-agentes")
VID68 = RAIZ / "VID-68"
SAL = VID68 / "salidas"
PARQUET = RAIZ / "_datos" / "parquet"
PANEL_UNA = RAIZ / "VID-23" / "panel_ocupacion_trimestre.parquet"
PANEL_DOS = VID68 / "run_dos_ondas" / "04_panel" / "panel_ocupacion_trimestre.parquet"
CW_UNA = RAIZ / "copia" / "eph" / "salidas" / "crosswalk_CNO_a_AIOE_validado.csv"
CW_DOS = VID68 / "insumos_dos_ondas" / "crosswalk_CNO_a_AIOE_validado.csv"
PROYECTO = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis")
BETAS_UNA = PROYECTO / "avances" / "VID-24" / "salidas" / "tabla_capitulo5.csv"
BETAS_DOS = VID68 / "run_dos_ondas" / "05_estimaciones" / "tabla_capitulo5.csv"
LOG = []

VARIABLES = ["c_aioe", "aioe", "theta", "ln_empleo", "salario_horario_nominal",
             "salario_horario_real", "horas_semanales_promedio", "tasa_informalidad",
             "tasa_cuentapropismo"]


def log(*a) -> None:
    t = " ".join(str(x) for x in a)
    print(t, flush=True)
    LOG.append(t)


def leer_cw(ruta: Path) -> pd.DataFrame:
    d = pd.read_csv(ruta, dtype=str, sep=";")
    d["pp04d_cod"] = d["pp04d_cod"].astype(str).str.strip().str.zfill(5)
    d["confiable"] = d["confiable"].astype(str).str.strip().str.lower().eq("true")
    return d


def cobertura_por_onda(codigos_matriz: set) -> pd.DataFrame:
    """Cobertura del empleo ocupado por onda: empleo de los CNO presentes en la matriz."""
    filas = []
    for p in sorted(PARQUET.glob("*_individual.parquet")):
        onda = p.name.split("_individual")[0]
        d = pd.read_parquet(p, columns=["ESTADO", "PONDERA", "PP04D_COD"])
        d = d[pd.to_numeric(d["ESTADO"], errors="coerce") == 1]
        d["cod"] = d["PP04D_COD"].astype(str).str.strip().str.zfill(5)
        d["w"] = pd.to_numeric(d["PONDERA"], errors="coerce")
        d = d[d["cod"].str.match(r"^\d{5}$", na=False)]
        total = float(d["w"].sum())
        cubierto = float(d.loc[d["cod"].isin(codigos_matriz), "w"].sum())
        filas.append({"onda": onda, "empleo_total": total, "empleo_cubierto": cubierto,
                      "cobertura_pct": 100.0 * cubierto / total if total else np.nan})
    return pd.DataFrame(filas)


def main() -> int:
    SAL.mkdir(parents=True, exist_ok=True)
    log("VID-68 - diff panel de dos ondas vs panel de una onda")

    una = pd.read_parquet(PANEL_UNA)
    dos = pd.read_parquet(PANEL_DOS)
    for p in (una, dos):
        p["ocupacion_cod"] = p["ocupacion_cod"].astype(str).str.zfill(5)

    forma = {
        "una_onda": {"filas": int(len(una)), "ocupaciones": int(una["ocupacion_cod"].nunique()),
                     "ondas": int(una["onda"].nunique()),
                     "celdas_confiables": int(una["confiable"].sum()),
                     "ocupaciones_confiables": int(una.loc[una["confiable"], "ocupacion_cod"].nunique()),
                     "suma_empleo_ponderado": float(una["empleo_ponderado"].sum())},
        "dos_ondas": {"filas": int(len(dos)), "ocupaciones": int(dos["ocupacion_cod"].nunique()),
                      "ondas": int(dos["onda"].nunique()),
                      "celdas_confiables": int(dos["confiable"].sum()),
                      "ocupaciones_confiables": int(dos.loc[dos["confiable"], "ocupacion_cod"].nunique()),
                      "suma_empleo_ponderado": float(dos["empleo_ponderado"].sum())},
    }
    for k, v in forma.items():
        log(f"  {k}: {v['filas']} filas, {v['ocupaciones']} ocupaciones, {v['ondas']} ondas, "
            f"{v['celdas_confiables']} celdas confiables")

    # ------------------------------------------------------------ cobertura por onda
    cw_una, cw_dos = leer_cw(CW_UNA), leer_cw(CW_DOS)
    log(f"  crosswalk de una onda: {len(cw_una)} codigos ({int(cw_una['confiable'].sum())} confiables) | "
        f"dos ondas: {len(cw_dos)} codigos ({int(cw_dos['confiable'].sum())} confiables)")
    cob = cobertura_por_onda(set(cw_dos["pp04d_cod"]))
    cob["cobertura_una_onda_pct"] = cobertura_por_onda(set(cw_una["pp04d_cod"]))["cobertura_pct"]
    cob["delta_pp"] = cob["cobertura_pct"] - cob["cobertura_una_onda_pct"]
    ventana = set(dos["onda"].unique())
    cob_ventana = cob[cob["onda"].isin(ventana)]
    cob.to_csv(SAL / "cobertura_por_onda_dos_matrices.csv", index=False, sep=";", decimal=",")
    for onda in ("2015_T2", "2018_T1", "2022_T2", "2025_T4"):
        f = cob[cob["onda"] == onda]
        if len(f):
            log(f"    cobertura {onda}: una onda {f['cobertura_una_onda_pct'].iloc[0]:.2f} % -> "
                f"dos ondas {f['cobertura_pct'].iloc[0]:.2f} % "
                f"({f['delta_pp'].iloc[0]:+.2f} pp)")
    log(f"    cobertura media en la ventana del panel: una onda "
        f"{cob_ventana['cobertura_una_onda_pct'].mean():.3f} % -> dos ondas "
        f"{cob_ventana['cobertura_pct'].mean():.3f} %")

    # ------------------------------------------------------------ celdas comunes
    m = una.merge(dos, on=["ocupacion_cod", "onda"], suffixes=("_una", "_dos"))
    log(f"  celdas comunes: {len(m)} (una onda {len(una)}, dos ondas {len(dos)})")
    filas_var = []
    for c in VARIABLES:
        a, b = m[f"{c}_una"], m[f"{c}_dos"]
        w = m["empleo_ponderado_dos"]
        ok = a.notna() & b.notna()
        if not ok.any():
            continue
        dif = (b - a)
        corr = float(np.corrcoef(a[ok], b[ok])[0, 1]) if ok.sum() > 2 else float("nan")
        filas_var.append({
            "variable": c,
            "celdas_con_ambos": int(ok.sum()),
            "media_una_onda": float(a[ok].mean()),
            "media_dos_ondas": float(b[ok].mean()),
            "dif_media_abs": float((b[ok] - a[ok]).abs().mean()),
            "dif_media_ponderada_empleo": float((dif[ok] * w[ok]).sum() / w[ok].sum()),
            "correlacion": corr,
            "max_dif_abs": float(dif[ok].abs().max()),
            "celdas_que_cambian_1e_9": int((dif[ok].abs() > 1e-9).sum()),
        })
    tvar = pd.DataFrame(filas_var)
    tvar.to_csv(SAL / "celdas_comunes_variables.csv", index=False, sep=";", decimal=",")
    for _, r in tvar.iterrows():
        log(f"    {r['variable']:28s} n={r['celdas_con_ambos']:5d} corr={r['correlacion']:.4f} "
            f"dif media pond (dos-una)={r['dif_media_ponderada_empleo']:+.6f} "
            f"max|dif|={r['max_dif_abs']:.6f}")

    # ------------------------------------------------ ocupaciones nuevas y movimientos de C-AIOE
    cod_una = set(una["ocupacion_cod"])
    cod_dos = set(dos["ocupacion_cod"])
    nuevas = sorted(cod_dos - cod_una)
    emp_por_cod = dos.groupby("ocupacion_cod")["empleo_ponderado"].sum()
    empleo_total = float(dos["empleo_ponderado"].sum())
    nuevo_info = {
        "codigos_nuevos_en_el_panel": len(nuevas),
        "codigos_nuevos": nuevas,
        "empleo_ponderado_nuevos": float(emp_por_cod.reindex(nuevas).sum()),
        "share_empleo_nuevos_pct": float(100 * emp_por_cod.reindex(nuevas).sum() / empleo_total),
        "codigos_que_salen": sorted(cod_una - cod_dos),
    }
    log(f"  ocupaciones que la matriz de dos ondas agrega al panel: {len(nuevas)} "
        f"({nuevo_info['share_empleo_nuevos_pct']:.3f} % del empleo del panel)")

    mm = m.copy()
    mm["dif_c_aioe"] = mm["c_aioe_dos"] - mm["c_aioe_una"]
    por_cod = (mm.assign(peso=mm["empleo_ponderado_dos"])
               .groupby("ocupacion_cod")
               .apply(lambda g: pd.Series({
                   "c_aioe_una": np.average(g["c_aioe_una"], weights=g["peso"]),
                   "c_aioe_dos": np.average(g["c_aioe_dos"], weights=g["peso"]),
                   "dif": np.average(g["dif_c_aioe"], weights=g["peso"]),
                   "empleo": g["peso"].sum(),
               }), include_groups=False)
               .reset_index())
    por_cod["dif_abs"] = por_cod["dif"].abs()
    top = por_cod.sort_values("dif_abs", ascending=False).head(20)
    top.to_csv(SAL / "c_aioe_top_movimientos.csv", index=False, sep=";", decimal=",")
    log("  los 10 CNO que mas mueven su C-AIOE (ponderado por empleo):")
    for _, r in top.head(10).iterrows():
        log(f"    {r['ocupacion_cod']}: {r['c_aioe_una']:.4f} -> {r['c_aioe_dos']:.4f} "
            f"({r['dif']:+.4f}) | empleo {r['empleo']:,.0f}")

    # ------------------------------------------------- confiables y su peso
    conf = {
        "una_onda": {"codigos": int(cw_una["confiable"].sum())},
        "dos_ondas": {"codigos": int(cw_dos["confiable"].sum())},
    }
    for etiqueta, panel in (("una_onda", una), ("dos_ondas", dos)):
        conf[etiqueta]["share_empleo_confiable_pct"] = float(
            100 * panel.loc[panel["confiable"], "empleo_ponderado"].sum()
            / panel["empleo_ponderado"].sum())
        conf[etiqueta]["celdas_confiables_n_observaciones_menor_10"] = int(
            (panel["confiable"] & (panel["n_observaciones"] < 10)).sum())
    log(f"  confiables: una onda {conf['una_onda']['codigos']} codigos "
        f"({conf['una_onda']['share_empleo_confiable_pct']:.2f} % del empleo del panel) | "
        f"dos ondas {conf['dos_ondas']['codigos']} codigos "
        f"({conf['dos_ondas']['share_empleo_confiable_pct']:.2f} %)")
    log(f"  celdas confiables con n de celda < 10: una onda "
        f"{conf['una_onda']['celdas_confiables_n_observaciones_menor_10']} -> dos ondas "
        f"{conf['dos_ondas']['celdas_confiables_n_observaciones_menor_10']}")

    # ------------------------------------------------- betas del event study
    betas = {}
    try:
        b_una = pd.read_csv(BETAS_UNA, sep=";", decimal=",", dtype=str)
        b_dos = pd.read_csv(BETAS_DOS, sep=";", decimal=",", dtype=str)
        claves = [c for c in ("variable", "grupo", "especificacion") if c in b_una.columns
                  and c in b_dos.columns]
        b_una["_k"] = b_una[claves].agg("|".join, axis=1)
        b_dos["_k"] = b_dos[claves].agg("|".join, axis=1)
        num = [c for c in b_una.columns if c in b_dos.columns
               and c not in claves + ["_k"]]
        cmp = b_una[["_k"] + num].merge(b_dos[["_k"] + num], on="_k", suffixes=("_una", "_dos"))
        for c in num:
            cmp[f"dif_{c}"] = (pd.to_numeric(cmp[f"{c}_dos"].str.replace(",", "."), errors="coerce")
                               - pd.to_numeric(cmp[f"{c}_una"].str.replace(",", "."), errors="coerce"))
        cmp.to_csv(SAL / "betas_event_study_comparados.csv", index=False, sep=";", decimal=",")
        betas = {"filas": int(len(cmp)), "claves": claves, "columnas": num}
        log(f"  tabla_capitulo5.csv: {len(cmp)} filas comunes; columnas comparadas {num}")
    except Exception as e:
        log(f"  no se pudieron comparar los betas ({type(e).__name__}: {e})")

    resumen = {
        "forma": forma,
        "cobertura_media_panel_una_onda_pct": float(cob_ventana["cobertura_una_onda_pct"].mean()),
        "cobertura_media_panel_dos_ondas_pct": float(cob_ventana["cobertura_pct"].mean()),
        "celdas_comunes": int(len(m)),
        "variables": filas_var,
        "ocupaciones_nuevas": {k: v for k, v in nuevo_info.items() if k != "codigos_nuevos"},
        "confiables": conf,
        "betas": betas,
    }
    (SAL / "comparacion_paneles.json").write_text(
        json.dumps(resumen, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    (SAL / "log_comparacion.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")
    log(f"\nproductos en {SAL}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
