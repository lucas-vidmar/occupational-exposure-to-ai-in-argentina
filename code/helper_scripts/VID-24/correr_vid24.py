#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
correr_vid24.py
===============

Script reproducible de la Seccion 5 (ticket VID-24): estima el event study /
DiD continuo con efectos fijos bidireccionales para todas las variables de
resultado disponibles en el panel de VID-23 y deja los dos productos del ticket:

  salidas/betas_<variable>.csv        betas por trimestre relativo con EE, t, p, IC y n
  salidas/tabla_capitulo5.csv         betas agrupados en pre y post
  salidas/fig_event_study_<var>.pdf   figura vectorial por variable
  salidas/fig_event_study_panel.pdf   grilla con las 4-5 variables juntas
  salidas/numeros_clave_vid24.json    numeros clave para el reporte

Uso:
    .venv/bin/python correr_vid24.py                 # lee el panel de VID-23
    .venv/bin/python correr_vid24.py --sintetico     # valida contra panel sintetico
    .venv/bin/python correr_vid24.py --panel RUTA    # panel alternativo

Si el panel de VID-23 no existe, el script NO inventa resultados: avisa, corre en
modo sintetico (marcado como validacion) y sale con codigo 2.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

import estimaciones_ia as E
from panel_sintetico import panel_sintetico

# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------
BASE = Path("/home/lucas/tesis-agentes")
RUTA_PANEL_VID23 = BASE / "VID-23" / "panel_ocupacion_trimestre.parquet"
RUTA_DICCIONARIO = BASE / "VID-23" / "diccionario_variables.md"
RUTA_CROSSWALK_LOCAL = BASE / "copia" / "eph" / "salidas" / "crosswalk_CNO_a_AIOE_validado.csv"
RUTA_SALIDAS = BASE / "VID-24" / "salidas"

VARIABLES = [
    ("ln_empleo", "ln(empleo ponderado)"),
    ("salario_horario_real", "ln(salario real horario)"),
    ("salario_horario_nominal", "ln(salario nominal horario)"),
    ("horas_semanales_promedio", "horas semanales promedio"),
    ("tasa_informalidad", "tasa de informalidad"),
    ("tasa_cuentapropismo", "tasa de cuentapropismo"),
]

# Nombres de archivo sin acentos
def slug(s):
    return (s.replace("á", "a").replace("é", "e").replace("í", "i")
             .replace("ó", "o").replace("ú", "u").replace("ñ", "n"))


# ---------------------------------------------------------------------------
# Figuras
# ---------------------------------------------------------------------------

def figura_event_study(tabla: pd.DataFrame, y: str, titulo: str, ruta_pdf: Path,
                       n_obs_total: int | None = None, notas: str = ""):
    """Figura vectorial del event study con banda de confianza y linea de pre-tratamiento."""
    t = tabla.sort_values("k")
    fig, ax = plt.subplots(figsize=(8.5, 4.6))

    # Region pre-tratamiento sombreada y linea vertical en el limite (entre k=-1 y k=0)
    ax.axvspan(t["k"].min() - 0.6, -0.5, color="#d9d9d9", alpha=0.45, zorder=0)
    ax.axvline(-0.5, color="#444444", ls="--", lw=1.2, zorder=1)
    ax.axhline(0.0, color="#999999", lw=0.9, zorder=1)

    # Banda (barra de error de 95%) y puntos
    ax.errorbar(t["k"], t["beta"], yerr=1.96 * t["error_estandar"],
                fmt="o", ms=4.5, lw=0, elinewidth=1.1, capsize=2.4,
                color="#1f4e79", ecolor="#1f4e79", zorder=3, label="beta_k (IC 95%)")
    ax.plot(t["k"], t["beta"], color="#1f4e79", lw=1.0, alpha=0.65, zorder=2)

    # Etiqueta de la linea de pre-tratamiento
    ymin, ymax = ax.get_ylim()
    ax.annotate("inicio del tratamiento\n2022Q4 (k = 0)", xy=(-0.5, ymax),
                xytext=(-0.35, ymax - 0.06 * (ymax - ymin)),
                fontsize=7.5, color="#444444", va="top", ha="left")

    # Eje x: k y calendario
    ax.set_xlabel("trimestres relativos al shock (k), k = 0 en 2022Q4; base k = -1 (2022Q3)")
    ax.set_ylabel(f"beta_k sobre {titulo}")
    k_ticks = sorted(t["k"].tolist())
    ticks = k_ticks[::3] if len(k_ticks) > 12 else k_ticks
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{k}\n{E.etiqueta_trimestre(int(k))}" for k in ticks], fontsize=7)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.grid(alpha=0.18, lw=0.6)
    ax.set_title(titulo, fontsize=11)
    leyenda = "banda = IC 95%, errores estandar clusterizados por ocupacion (CNO)"
    if n_obs_total:
        leyenda += f" | n = {n_obs_total:,} celdas ocupacion-trimestre".replace(",", ".")
    if notas:
        leyenda += f"\n{notas}"
    ax.text(0.005, 0.015, leyenda, transform=ax.transAxes, fontsize=6.8, va="bottom", color="#333333")
    fig.tight_layout()
    fig.savefig(ruta_pdf, format="pdf")
    fig.savefig(ruta_pdf.with_suffix(".png"), dpi=170)
    plt.close(fig)


def figura_panel(resultados: list, ruta_pdf: Path, titulo_general: str):
    """Grilla con el event study de todas las variables, mismo eje x."""
    n = len(resultados)
    ncol = 2
    nrow = int(np.ceil(n / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(11.5, 2.9 * nrow), squeeze=False)
    for i, (y, titulo, tabla, nobs) in enumerate(resultados):
        ax = axes[i // ncol][i % ncol]
        t = tabla.sort_values("k")
        ax.axvspan(t["k"].min() - 0.6, -0.5, color="#d9d9d9", alpha=0.45, zorder=0)
        ax.axvline(-0.5, color="#444444", ls="--", lw=1.0)
        ax.axhline(0.0, color="#999999", lw=0.8)
        ax.errorbar(t["k"], t["beta"], yerr=1.96 * t["error_estandar"], fmt="o", ms=3.2,
                    lw=0, elinewidth=0.9, capsize=1.8, color="#1f4e79", zorder=3)
        ax.plot(t["k"], t["beta"], color="#1f4e79", lw=0.9, alpha=0.6, zorder=2)
        ax.set_title(titulo, fontsize=9.5)
        ax.grid(alpha=0.18, lw=0.5)
        ax.tick_params(labelsize=7)
        ax.set_xlabel("k (0 = 2022Q4)", fontsize=7.5)
        ax.set_ylabel("beta_k", fontsize=7.5)
    for j in range(n, nrow * ncol):
        axes[j // ncol][j % ncol].axis("off")
    fig.suptitle(titulo_general, fontsize=12, y=1.002)
    fig.tight_layout()
    fig.savefig(ruta_pdf, format="pdf")
    fig.savefig(ruta_pdf.with_suffix(".png"), dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Guardado con convencion del proyecto: ';' y coma decimal
# ---------------------------------------------------------------------------

def guardar_csv(df: pd.DataFrame, ruta: Path):
    df.to_csv(ruta, sep=";", decimal=",", index=False, encoding="utf-8-sig")


# ---------------------------------------------------------------------------
# Principal
# ---------------------------------------------------------------------------

def cargar_insumos(panel_arg: str | None, forzar_sintetico: bool, tau: float, sigma: float):
    """Devuelve (panel, crosswalk, modo, ruta_panel)."""
    cw = E.cargar_crosswalk(str(RUTA_CROSSWALK_LOCAL))
    if forzar_sintetico:
        df = panel_sintetico(cw, tau=tau, sigma=sigma)
        panel = E.enriquecer_con_crosswalk(E.cargar_panel(df=df), cw)
        return panel, cw, "sintetico", None
    ruta = Path(panel_arg) if panel_arg else RUTA_PANEL_VID23
    if ruta.exists():
        panel = E.cargar_panel(str(ruta))
        panel = E.enriquecer_con_crosswalk(panel, cw)
        return panel, cw, "real", ruta
    return None, cw, "sin_panel", ruta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", default=None, help="ruta al parquet del panel (default: el de VID-23)")
    ap.add_argument("--sintetico", action="store_true", help="corre sobre panel sintetico (validacion)")
    ap.add_argument("--tau", type=float, default=-0.02, help="efecto verdadero del panel sintetico")
    ap.add_argument("--sigma", type=float, default=0.10, help="ruido del panel sintetico")
    ap.add_argument("--sin-dummies", action="store_true", help="no correr el contraste with dummies")
    args = ap.parse_args()

    RUTA_SALIDAS.mkdir(parents=True, exist_ok=True)
    print("=" * 78)
    print("VID-24 | Event study / DiD continuo con efectos fijos (Seccion 5)")
    print("=" * 78)

    panel, cw, modo, ruta_panel = cargar_insumos(args.panel, args.sintetico, args.tau, args.sigma)
    if panel is None:
        print(f"\nPANEL NO DISPONIBLE todavia: {ruta_panel}")
        print("No se estima nada sobre datos que no existen. Se corre la validacion sintetica.")
        df = panel_sintetico(cw, tau=args.tau, sigma=args.sigma)
        panel = E.enriquecer_con_crosswalk(E.cargar_panel(df=df), cw)
        modo = "sintetico_forzado"

    print(f"\nmodo: {modo}" + (f" ({ruta_panel})" if modo == "real" else " <- VALIDACION, NO ES UN RESULTADO DE LA TESIS"))
    cob = E.cobertura_crosswalk(panel)
    print(f"panel: {len(panel)} filas | {panel['ocupacion_cod'].nunique()} ocupaciones | "
          f"{panel['k'].nunique()} trimestres | k de {panel['k'].min()} a {panel['k'].max()}")
    print(f"cobertura C-AIOE: {cob['cobertura_empleo']:.4f} del empleo ponderado")
    if "confiable" in panel.columns:
        nc = panel.loc[panel["confiable"].fillna(False).astype(bool), "ocupacion_cod"].nunique()
        print(f"ocupaciones con bandera confiable: {nc}")

    # Variables de resultado efectivamente disponibles
    disponibles = [(v, et) for v, et in VARIABLES if v in panel.columns and panel[v].notna().any()]
    faltantes = [v for v, _ in VARIABLES if v not in panel.columns or not panel[v].notna().any()]
    print("\nvariables de resultado disponibles: " + ", ".join(v for v, _ in disponibles))
    if faltantes:
        print("FALTANTES en el panel (quedan afuera y hay que reportarlo): " + ", ".join(faltantes))

    numeros = {
        "modo": modo,
        "ruta_panel": str(ruta_panel) if modo == "real" else None,
        "fecha_corrida": datetime.now().isoformat(timespec="seconds"),
        "n_filas_panel": int(len(panel)),
        "n_ocupaciones": int(panel["ocupacion_cod"].nunique()),
        "n_trimestres": int(panel["k"].nunique()),
        "k_min": int(panel["k"].min()), "k_max": int(panel["k"].max()),
        "cobertura_empleo_caioe": cob["cobertura_empleo"],
        "variables_disponibles": [v for v, _ in disponibles],
        "variables_faltantes": faltantes,
        "ventana": "2018Q1-2025Q4",
        "k_base": -1,
        "cluster": "ocupacion (CNO)",
        "variables": {},
    }

    resultados_fig = []
    tabla_cap5 = []

    for y, etiqueta in disponibles:
        print(f"\n--- {y} ({etiqueta}) ---")
        res = E.estimar_event_study(panel, y, metodo="within", cluster="ocupacion")
        info = res["info"]
        rp = E.resumen_pre_post(res)
        diag = E.test_pretendencia(res)
        print(f"  n = {info['n_filas']} | ocupaciones = {info['n_ocupaciones']} | "
              f"r2_within = {info.get('r2_within', float('nan')):.4f}")
        print(f"  Wald pre  = {res['wald_pre']['estadistico']:.3f} (p={res['wald_pre']['p_valor']:.4f}, "
              f"gl={res['wald_pre']['n_restricciones']})")
        print(f"  Wald post = {res['wald_post']['estadistico']:.3f} (p={res['wald_post']['p_valor']:.4f}, "
              f"gl={res['wald_post']['n_restricciones']})")
        print(f"  pre-tendencia: {diag['veredicto']} (pendiente {res['pendiente_pre']:+.5f}, "
              f"p={res['p_pendiente_pre']:.4f})")
        for _, f in rp.iterrows():
            print(f"  {f['bloque']}: beta_prom = {f['beta_promedio']:+.5f} "
                  f"(EE {f['error_estandar']:.5f}, p={f['p_valor']:.4f})")

        # Contraste within vs dummies
        dif_beta = None
        if not args.sin_dummies:
            try:
                res_d = E.estimar_event_study(panel, y, metodo="dummies", cluster="ocupacion")
                m = res["tabla"].merge(res_d["tabla"], on="k", suffixes=("_w", "_d"))
                dif_beta = float(np.max(np.abs(m["beta_w"] - m["beta_d"])))
                dif_se = float(np.max(np.abs(m["error_estandar_w"] - m["error_estandar_d"])))
                print(f"  contraste within vs dummies: dif max beta = {dif_beta:.2e}, "
                      f"dif max EE = {dif_se:.2e}")
            except Exception as exc:
                print(f"  [aviso] contraste con dummies fallo: {exc!r}")

        # Guardar betas
        t = res["tabla"].copy()
        t["variable"] = y
        t["etiqueta_variable"] = etiqueta
        guardar_csv(t, RUTA_SALIDAS / f"betas_{slug(y)}.csv")

        # Tabla capitulo 5
        rp2 = rp.copy()
        rp2["variable"] = y
        rp2["etiqueta_variable"] = etiqueta
        rp2["pre_tendencia_veredicto"] = diag["veredicto"]
        rp2["pendiente_pre"] = res["pendiente_pre"]
        rp2["pendiente_pre_p"] = res["p_pendiente_pre"]
        rp2["n_filas"] = info["n_filas"]
        rp2["r2_within"] = info.get("r2_within")
        tabla_cap5.append(rp2)

        figura_event_study(t, y, f"Event study: {etiqueta}", RUTA_SALIDAS / f"fig_event_study_{slug(y)}.pdf",
                           n_obs_total=info["n_filas"],
                           notas=("validacion con panel sintetico" if modo.startswith("sintetico")
                                  else "panel EPH 2018Q1-2025Q4 (VID-23)"))
        resultados_fig.append((y, etiqueta, t, info["n_filas"]))

        numeros["variables"][y] = {
            "etiqueta": etiqueta,
            "n_filas": info["n_filas"],
            "n_total_ventana": info.get("n_total_ventana"),
            "n_celdas_fuera_sin_y": info.get("n_celdas_fuera_sin_y"),
            "n_celdas_fuera_por_flag": info.get("n_celdas_fuera_por_flag"),
            "n_celdas_horas_fuera_de_rango": info.get("n_celdas_horas_fuera_de_rango"),
            "flag_usado": info.get("flag_usado"),
            "cobertura_celdas": info.get("cobertura_celdas"),
            "n_ocupaciones_usadas": info["n_ocupaciones"],
            "r2_within": info.get("r2_within"), "r2_overall": info.get("r2_overall"),
            "wald_pre_p": res["wald_pre"]["p_valor"],
            "wald_post_p": res["wald_post"]["p_valor"],
            "pendiente_pre": res["pendiente_pre"],
            "pendiente_pre_p": res["p_pendiente_pre"],
            "pre_tendencia": diag["veredicto"],
            "beta_post_promedio": float(rp[rp["bloque"].str.startswith("post")]["beta_promedio"].iloc[0]),
            "ee_post_promedio": float(rp[rp["bloque"].str.startswith("post")]["error_estandar"].iloc[0]),
            "p_post_promedio": float(rp[rp["bloque"].str.startswith("post")]["p_valor"].iloc[0]),
            "beta_pre_promedio": float(rp[rp["bloque"].str.startswith("pre")]["beta_promedio"].iloc[0]),
            "ee_pre_promedio": float(rp[rp["bloque"].str.startswith("pre")]["error_estandar"].iloc[0]),
            "dif_max_within_vs_dummies": dif_beta,
            "k_significativos": t.loc[t["significativo_5pct"], "k"].tolist(),
        }

    if tabla_cap5:
        cap5 = pd.concat(tabla_cap5, ignore_index=True)
        guardar_csv(cap5, RUTA_SALIDAS / "tabla_capitulo5.csv")
        col_order = ["variable", "etiqueta_variable", "bloque", "beta_promedio", "error_estandar",
                     "t", "p_valor", "ic_95_inf", "ic_95_sup", "wald_conjunto_estadistico",
                     "wald_conjunto_p_valor", "wald_conjunto_gl", "pre_tendencia_veredicto",
                     "pendiente_pre", "pendiente_pre_p", "n_filas", "r2_within"]
        cap5 = cap5[[c for c in col_order if c in cap5.columns]]
        guardar_csv(cap5, RUTA_SALIDAS / "tabla_capitulo5.csv")
        print("\n=== TABLA CAPITULO 5 (betas agrupados pre/post) ===")
        with pd.option_context("display.width", 200, "display.max_columns", 40):
            print(cap5[["variable", "bloque", "beta_promedio", "error_estandar", "p_valor",
                        "wald_conjunto_p_valor", "pre_tendencia_veredicto"]].to_string(index=False))
    else:
        cap5 = pd.DataFrame()

    if resultados_fig:
        figura_panel(resultados_fig, RUTA_SALIDAS / "fig_event_study_panel.pdf",
                     "Event study / DiD continuo por variable de resultado"
                     + (" (VALIDACION SINTETICA)" if modo.startswith("sintetico") else " (panel EPH)"))

    # Bloque de interpretacion automatica, con el criterio ya fijado
    numeros["lectura"] = []
    for y, d in numeros["variables"].items():
        if np.isfinite(d["p_post_promedio"]) and d["p_post_promedio"] < 0.05:
            lect = (f"{y}: beta post promedio {d['beta_post_promedio']:+.5f} "
                    f"(EE {d['ee_post_promedio']:.5f}), significativo al 5%.")
        else:
            lect = (f"{y}: beta post promedio {d['beta_post_promedio']:+.5f} "
                    f"(EE {d['ee_post_promedio']:.5f}), indistinguible de cero al 5%; "
                    f"consistente con el resultado nulo de Kauhanen y Rouvinen (2025) y "
                    f"Facius e Iacono (2026).")
        lect += f" Pre-tendencia: {d['pre_tendencia']}."
        numeros["lectura"].append(lect)
        print("  " + lect)

    with open(RUTA_SALIDAS / "numeros_clave_vid24.json", "w", encoding="utf-8") as fh:
        json.dump(numeros, fh, ensure_ascii=False, indent=2)

    print(f"\nsalidas en {RUTA_SALIDAS}")
    print("modo:", modo)
    if modo.startswith("sintetico"):
        print("ADVERTENCIA: los numeros de esta corrida son VALIDACION DEL CODIGO, no resultados.")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
