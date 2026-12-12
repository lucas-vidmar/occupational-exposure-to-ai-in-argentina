#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
correr_vid25.py
===============

Bateria de robustez del panel (ticket VID-25): pre-trends, publico vs privado,
controles Skill x tiempo, formal vs informal y placebo con fecha falsa.

Productos:
  salidas/robustez_tabla_compacta.csv     una fila por especificacion x variable (capitulo 6)
  salidas/robustez_<robustez>_<var>.csv   betas por trimestre relativo de cada robustez
  salidas/fig_robustez_<robustez>.pdf     figuras de las robustez con betas por k
  salidas/numeros_clave_vid25.json        numeros clave para el reporte
  salidas/parrafo_interpretativo.md       parrafo en espanol listo para el capitulo 6

Uso:
    .venv/bin/python correr_vid25.py
    .venv/bin/python correr_vid25.py --variables ln_empleo salario_horario_real
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import estimaciones_ia as E
import robustez_ia as R

BASE = Path("/home/lucas/tesis-agentes")
RUTA_PANEL = BASE / "VID-23" / "panel_ocupacion_trimestre.parquet"
RUTA_AUX_PUBLICO = BASE / "VID-24" / "salidas" / "tasa_sector_publico_por_ocupacion.parquet"
RUTA_CROSSWALK = BASE / "copia" / "eph" / "salidas" / "crosswalk_CNO_a_AIOE_validado.csv"
SALIDAS = BASE / "VID-24" / "salidas"

VARIABLES_DEFECTO = ["ln_empleo", "salario_horario_real", "horas_semanales_promedio",
                     "tasa_informalidad"]


def guardar_csv(df, ruta):
    df.to_csv(ruta, sep=";", decimal=",", index=False, encoding="utf-8-sig")


def figura_robustez(tablas: list, ruta_pdf: Path, titulo: str, y: str):
    """Grilla con los betas por k de cada brazo de la robustez."""
    n = len(tablas)
    if n == 0:
        return
    ncol = min(2, n)
    nrow = int(np.ceil(n / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(6.0 * ncol, 3.0 * nrow), squeeze=False)
    for i, (etiqueta, t) in enumerate(tablas):
        ax = axes[i // ncol][i % ncol]
        t = t.sort_values("k")
        ax.axvspan(t["k"].min() - 0.6, -0.5, color="#d9d9d9", alpha=0.45, zorder=0)
        ax.axvline(-0.5, color="#444444", ls="--", lw=1.0)
        ax.axhline(0.0, color="#999999", lw=0.8)
        ax.errorbar(t["k"], t["beta"], yerr=1.96 * t["error_estandar"], fmt="o", ms=3.2,
                    lw=0, elinewidth=0.9, capsize=1.8, color="#8c2f39", zorder=3)
        ax.plot(t["k"], t["beta"], color="#8c2f39", lw=0.9, alpha=0.6, zorder=2)
        ax.set_title(f"{etiqueta} (n={len(t)})", fontsize=9)
        ax.grid(alpha=0.18, lw=0.5)
        ax.tick_params(labelsize=7)
        ax.set_xlabel("k (0 = 2022Q4)", fontsize=7.5)
        ax.set_ylabel("beta_k", fontsize=7.5)
    for j in range(n, nrow * ncol):
        axes[j // ncol][j % ncol].axis("off")
    fig.suptitle(f"{titulo} | variable: {y}", fontsize=11)
    fig.tight_layout()
    fig.savefig(ruta_pdf, format="pdf")
    fig.savefig(ruta_pdf.with_suffix(".png"), dpi=160)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", default=str(RUTA_PANEL))
    ap.add_argument("--variables", nargs="*", default=None)
    args = ap.parse_args()

    SALIDAS.mkdir(parents=True, exist_ok=True)
    ruta = Path(args.panel)
    if not ruta.exists():
        print(f"PANEL NO DISPONIBLE: {ruta}. No se corre nada.")
        return 3

    print("=" * 78)
    print("VID-25 | Robustez del panel (pre-trends, publico/privado, Skill x tiempo,")
    print("       | formal/informal, placebo)")
    print("=" * 78)

    cw = E.cargar_crosswalk(str(RUTA_CROSSWALK))
    panel = E.enriquecer_con_crosswalk(E.cargar_panel(str(ruta)), cw)
    aux_pub = pd.read_parquet(RUTA_AUX_PUBLICO) if RUTA_AUX_PUBLICO.exists() else None
    print(f"panel: {ruta.name} | {len(panel)} filas | {panel['ocupacion_cod'].nunique()} ocupaciones | "
          f"{panel['k'].nunique()} trimestres")
    print(f"insumo de sector publico: {'si' if aux_pub is not None else 'NO (se usa proxy por descripcion)'}")

    variables = args.variables or [v for v in VARIABLES_DEFECTO
                                   if v in panel.columns and panel[v].notna().any()]
    faltantes = [v for v in VARIABLES_DEFECTO if v not in variables]
    if faltantes:
        print("variables pedidas que quedan afuera por no tener datos: " + ", ".join(faltantes))

    numeros = {"fecha_corrida": datetime.now().isoformat(timespec="seconds"),
               "panel": str(ruta), "variables": {}, "faltantes": faltantes}

    compactas = []
    for y in variables:
        print(f"\n=== {y} ===")
        bateria = R.bateria_robustez(panel, y, aux_publico=aux_pub, col_skill="calificacion",
                                     verbose=True)
        # guardar la tabla de cada robustez
        for clave, salida in bateria.items():
            if clave == "y" or not isinstance(salida, dict) or "error" in salida:
                continue
            t = salida.get("tabla")
            if isinstance(t, pd.DataFrame) and not t.empty:
                guardar_csv(t, SALIDAS / f"robustez_{clave}_{y}.csv")
        # tabla compacta
        compacta = R.tabla_robustez_compacta(bateria)
        compactas.append(compacta)
        # figura de la robustez de pre-trends y del placebo
        for clave in ("pre_trends", "publico_privado", "formal_informal"):
            s = bateria.get(clave)
            if s and isinstance(s, dict) and "error" not in s and not s.get("tabla", pd.DataFrame()).empty:
                if clave == "pre_trends":
                    brazos = [("ventana completa", s["tabla_ventana_completa"]),
                              ("solo pre 2018Q1-2022Q3", s["tabla_solo_pre"])]
                else:
                    brazos = [(g, s["tabla"][s["tabla"]["grupo"] == g]) for g in sorted(s["tabla"]["grupo"].unique())]
                figura_robustez(brazos, SALIDAS / f"fig_robustez_{clave}_{y}.pdf",
                                f"Robustez: {clave}", y)

        # numeros clave por variable
        d = {}
        pt = bateria.get("pre_trends", {})
        if "diagnostico" in pt:
            d["pre_tendencia_base"] = pt["diagnostico"]
            d["n_solo_pre"] = pt.get("n_solo_pre")
            rp = pt["resumen_pre_post"]
            d["beta_post_base"] = float(rp[rp["bloque"].str.startswith("post")]["beta_promedio"].iloc[0])
            d["ee_post_base"] = float(rp[rp["bloque"].str.startswith("post")]["error_estandar"].iloc[0])
            d["p_post_base"] = float(rp[rp["bloque"].str.startswith("post")]["p_valor"].iloc[0])
            d["wald_post_base_p"] = float(rp[rp["bloque"].str.startswith("post")]["wald_conjunto_p_valor"].iloc[0])
            d["wald_pre_base_p"] = pt["diagnostico"]["wald_pre_p"]
        for clave in ("publico_privado", "formal_informal"):
            s = bateria.get(clave, {})
            if isinstance(s, dict) and "error" not in s and s.get("detalle"):
                d[clave] = {
                    g: {
                        "beta_post": float(v["resumen"][v["resumen"]["bloque"].str.startswith("post")]["beta_promedio"].iloc[0]),
                        "ee_post": float(v["resumen"][v["resumen"]["bloque"].str.startswith("post")]["error_estandar"].iloc[0]),
                        "p_post": float(v["resumen"][v["resumen"]["bloque"].str.startswith("post")]["p_valor"].iloc[0]),
                        "veredicto": v["diagnostico"]["veredicto"],
                        "n": v.get("n_filas", v.get("n_ocupaciones")),
                    } for g, v in s["detalle"].items()
                }
                if clave == "publico_privado":
                    d["fuente_clasificacion_sector"] = s.get("fuente_clasificacion")
                    d["composicion_sector"] = s.get("composicion")
                if clave == "formal_informal":
                    d["corte_informalidad_pre"] = s.get("corte_mediana_pre")
                    d["composicion_formalidad"] = s.get("composicion")
        st = bateria.get("skill_tiempo", {})
        if isinstance(st, dict) and "error" not in st and "resumen_con" in st:
            rp = st["resumen_con"]
            d["skill_tiempo"] = {
                "n_controles": st["n_controles"],
                "beta_post_con_controles": float(rp[rp["bloque"].str.startswith("post")]["beta_promedio"].iloc[0]),
                "ee_post_con_controles": float(rp[rp["bloque"].str.startswith("post")]["error_estandar"].iloc[0]),
                "p_post_con_controles": float(rp[rp["bloque"].str.startswith("post")]["p_valor"].iloc[0]),
                "veredicto": st["diagnostico_con"]["veredicto"],
            }
        for clave in ("placebo_2020Q1", "placebo_2019Q1", "solo_confiables", "mas_de_5_casos",
                      "sin_covid", "sin_2024T4", "ponderado_empleo"):
            s = bateria.get(clave, {})
            if isinstance(s, dict) and "error" not in s and "resumen_pre_post" in s:
                rp = s["resumen_pre_post"]
                fil = rp[rp["bloque"].str.startswith("post")]
                fil2 = rp[rp["bloque"].str.startswith("pre")]
                d[clave] = {
                    "etiqueta": s.get("etiqueta"),
                    "ventana": s.get("ventana"),
                    "fecha_falsa": s.get("fecha_falsa"),
                    "beta_post": float(fil["beta_promedio"].iloc[0]) if len(fil) else None,
                    "ee_post": float(fil["error_estandar"].iloc[0]) if len(fil) else None,
                    "p_post": float(fil["p_valor"].iloc[0]) if len(fil) else None,
                    "beta_pre": float(fil2["beta_promedio"].iloc[0]) if len(fil2) else None,
                    "veredicto": s["diagnostico"]["veredicto"],
                    "n": s.get("n_filas"),
                }
        numeros["variables"][y] = d
        with pd.option_context("display.width", 220, "display.max_columns", 30):
            print(compacta.to_string(index=False))

    if compactas:
        comp = pd.concat(compactas, ignore_index=True)
        guardar_csv(comp, SALIDAS / "robustez_tabla_compacta.csv")
        with pd.option_context("display.width", 240, "display.max_columns", 40):
            print("\n=== TABLA DE ROBUSTEZ (capitulo 6) ===")
            print(comp.to_string(index=False))

    with open(SALIDAS / "numeros_clave_vid25.json", "w", encoding="utf-8") as fh:
        json.dump(numeros, fh, ensure_ascii=False, indent=2, default=str)
    print(f"\nsalidas en {SALIDAS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
