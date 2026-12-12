#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
validar_sintetico.py
====================

Suite de validacion del codigo de estimacion (VID-24 / VID-25) contra un panel
SINTETICO con parametro conocido. Es un test de software, no un resultado de la
tesis.

Chequeos:
  1. Recuperacion del parametro: con tau = -0.02 el beta_0 estimado debe caer
     dentro del IC 95%.
  2. Parallel trends: con tau_pre = 0 el Wald conjunto pre no debe rechazar y la
     pendiente lineal de los betas pre no debe ser significativa.
  3. Deteccion de pre-tendencia: con tau_pre != 0 el diagnostico DEBE rechazar
     (si no rechaza, el test no sirve para evaluar la amenaza de Frank et al.).
  4. Coincidencia within vs dummies: diferencia maxima de betas < 1e-6.
  5. Efecto gradual (rampa): el beta crece con k y el promedio post esta en el
     rango esperado.
  6. Placebo sobre datos simulados sin efecto: betas post-falsos ~ 0.
  7. Las 8 funciones de robustez corren sin error y devuelven tablas no vacias.

Se corre con:  .venv/bin/python validar_sintetico.py
Sale con codigo 0 si todo pasa, 1 si algo falla.
"""

from __future__ import annotations

import sys
import numpy as np
import pandas as pd

from estimaciones_ia import (cargar_crosswalk, cargar_panel, enriquecer_con_crosswalk,
                             estimar_event_study, resumen_pre_post, test_pretendencia,
                             VENTANA_PRE, VENTANA_COMPLETA, etiqueta_trimestre)
from panel_sintetico import panel_sintetico

RUTA_CROSSWALK = "/home/lucas/tesis-agentes/copia/eph/salidas/crosswalk_CNO_a_AIOE_validado.csv"

resultados = []


def check(nombre: str, condicion: bool, detalle: str = ""):
    resultados.append({"chequeo": nombre, "ok": bool(condicion), "detalle": detalle})
    print(f"  {'OK  ' if condicion else 'FALLO'} | {nombre} | {detalle}")
    return bool(condicion)


def beta_de(res, k: int) -> tuple[float, float, float, float]:
    fila = res["tabla"][res["tabla"]["k"] == k]
    if fila.empty:
        return (np.nan, np.nan, np.nan, np.nan)
    f = fila.iloc[0]
    return (float(f["beta"]), float(f["error_estandar"]), float(f["ic_95_inf"]), float(f["ic_95_sup"]))


def main():
    print("=" * 78)
    print("VALIDACION DEL CODIGO CONTRA PANEL SINTETICO (no son resultados de la tesis)")
    print("=" * 78)

    cw = cargar_crosswalk(RUTA_CROSSWALK)
    print(f"crosswalk: {len(cw)} ocupaciones, C-AIOE medio {cw['c_aioe'].mean():.3f} "
          f"(sd {cw['c_aioe'].std():.3f})")

    # ------------------------------------------------------------------ 1 y 2
    TAU = -0.02
    df = panel_sintetico(cw, tau=TAU, tau_pre=0.0, sigma=0.10)
    panel = cargar_panel(df=df)
    panel = enriquecer_con_crosswalk(panel, cw)
    print(f"panel sintetico: {len(panel)} filas, {panel['ocupacion_cod'].nunique()} ocupaciones, "
          f"{panel['k'].nunique()} trimestres, k de {panel['k'].min()} a {panel['k'].max()}")

    res = estimar_event_study(panel, "ln_empleo", metodo="within", cluster="ocupacion")
    b0, se0, lo0, hi0 = beta_de(res, 0)
    print(f"\n  beta_0 estimado = {b0:+.5f} (EE {se0:.5f}, IC [{lo0:+.5f}, {hi0:+.5f}]) "
          f"vs verdadero {TAU:+.5f}")
    check("1. beta_0 recupera tau dentro del IC 95%", lo0 <= TAU <= hi0,
          f"IC = [{lo0:+.5f}, {hi0:+.5f}] contiene {TAU:+.5f}")
    # Test de insesgamiento: promedio de beta_0 sobre varias semillas.
    reps = []
    for s in range(1, 7):
        dfs = panel_sintetico(cw, tau=TAU, tau_pre=0.0, sigma=0.10, semilla=100 + s)
        ps = enriquecer_con_crosswalk(cargar_panel(df=dfs), cw)
        rs = estimar_event_study(ps, "ln_empleo", metodo="within", cluster="ocupacion")
        reps.append(beta_de(rs, 0)[0])
    reps = np.array(reps)
    media = float(reps.mean())
    ee_media = float(reps.std(ddof=1) / np.sqrt(len(reps)))
    lo_m, hi_m = media - 2.57 * ee_media, media + 2.57 * ee_media
    print(f"  promedio de beta_0 sobre {len(reps)} semillas independientes = {media:+.5f} "
          f"(EE {ee_media:.5f}, IC99 [{lo_m:+.5f}, {hi_m:+.5f}])")
    check("1b. insesgamiento: tau dentro del IC 99% del promedio sobre 6 semillas",
          lo_m <= TAU <= hi_m, f"IC99 = [{lo_m:+.5f}, {hi_m:+.5f}] contiene {TAU:+.5f}")

    # promedio post
    rp = resumen_pre_post(res)
    post = rp[rp["bloque"].str.startswith("post")].iloc[0]
    pre = rp[rp["bloque"].str.startswith("pre")].iloc[0]
    check("1c. promedio post cercano a tau",
          abs(post["beta_promedio"] - TAU) < 0.25 * abs(TAU),
          f"post = {post['beta_promedio']:+.5f}")
    check("2a. promedio pre no significativo",
          bool(pre["p_valor"] > 0.05), f"p = {pre['p_valor']:.3f}")
    diag = test_pretendencia(res)
    print(f"  diagnostico pre-tendencia: {diag['veredicto']} "
          f"(Wald pre p={diag['wald_pre_p']:.3f}, pendiente p={diag['pendiente_pre_p']:.3f})")
    check("2b. sin pre-tendencia cuando tau_pre = 0",
          diag["veredicto"] == "sin evidencia de pre-tendencia", diag["veredicto"])

    # ------------------------------------------------------------------ 3
    df2 = panel_sintetico(cw, tau=TAU, tau_pre=+0.004, sigma=0.10, semilla=7)
    p2 = enriquecer_con_crosswalk(cargar_panel(df=df2), cw)
    res2 = estimar_event_study(p2, "ln_empleo", metodo="within", cluster="ocupacion")
    diag2 = test_pretendencia(res2)
    print(f"\n  DGP con pre-tendencia +0.004/trimestre: diagnostico = {diag2['veredicto']} "
          f"(Wald pre p={diag2['wald_pre_p']:.3g}, pendiente estimada {diag2['pendiente_pre']:+.5f}, "
          f"p={diag2['pendiente_pre_p']:.3g})")
    check("3. el diagnostico detecta una pre-tendencia real",
          diag2["veredicto"] == "divergencia previa detectada", diag2["veredicto"])
    check("3b. la pendiente pre estimada tiene el signo de la verdadera",
          diag2["pendiente_pre"] > 0, f"{diag2['pendiente_pre']:+.5f}")

    # ------------------------------------------------------------------ 4
    res_d = estimar_event_study(panel, "ln_empleo", metodo="dummies", cluster="ocupacion")
    m = res["tabla"].merge(res_d["tabla"], on="k", suffixes=("_w", "_d"))
    dif = float(np.max(np.abs(m["beta_w"] - m["beta_d"])))
    dif_se = float(np.max(np.abs(m["error_estandar_w"] - m["error_estandar_d"])))
    check("4. within y dummies dan los mismos betas (<1e-6)", dif < 1e-6, f"dif max beta = {dif:.2e}")
    print(f"       (EE clusterizados: diferencia maxima {dif_se:.2e}; se esperan identicos "
          f"porque ambos clusterizan por ocupacion)")

    # ------------------------------------------------------------------ 5
    df3 = panel_sintetico(cw, tau=TAU, tau_pre=0.0, sigma=0.10, rampa=True, semilla=11)
    p3 = enriquecer_con_crosswalk(cargar_panel(df=df3), cw)
    res3 = estimar_event_study(p3, "ln_empleo", metodo="within", cluster="ocupacion")
    b_ini, _, _, _ = beta_de(res3, 0)
    b_fin, _, _, _ = beta_de(res3, 12)
    check("5. detecta el efecto gradual (beta crece con k)", b_fin < b_ini,
          f"beta_0 = {b_ini:+.5f} -> beta_12 = {b_fin:+.5f}")

    # ------------------------------------------------------------------ 6
    df4 = panel_sintetico(cw, tau=0.0, tau_pre=0.0, sigma=0.10, semilla=3)
    p4 = enriquecer_con_crosswalk(cargar_panel(df=df4), cw)
    res4 = estimar_event_study(p4, "ln_empleo", metodo="within", cluster="ocupacion")
    diag4 = test_pretendencia(res4)
    wald_post = res4["wald_post"]
    check("6. DGP sin efecto: Wald conjunto post no rechaza",
          np.isfinite(wald_post["p_valor"]) and wald_post["p_valor"] > 0.05,
          f"p = {wald_post['p_valor']:.3f}")
    check("6b. DGP sin efecto: ningun beta post significativo al 5%",
          int(res4["tabla"].query("k >= 0")["significativo_5pct"].sum()) == 0,
          f"{int(res4['tabla'].query('k >= 0')['significativo_5pct'].sum())} de "
          f"{len(res4['tabla'].query('k >= 0'))} significativos")

    # ------------------------------------------------------------------ 7
    print("\n  Robustez sobre el panel sintetico (chequeo de que corren):")
    import robustez_ia as R
    fallos = []
    for nombre, fn in [
        ("pre_trends", lambda: R.rob_pretrends(panel, "ln_empleo")),
        ("publico_privado", lambda: R.rob_publico_privado(panel, "ln_empleo")),
        ("skill_tiempo", lambda: R.rob_skill_tiempo(panel, "ln_empleo")),
        ("formal_informal", lambda: R.rob_formal_informal(panel, "ln_empleo")),
        ("placebo_2020Q1", lambda: R.rob_placebo(panel, "ln_empleo", 2020, 1)),
        ("placebo_2019Q1", lambda: R.rob_placebo(panel, "ln_empleo", 2019, 1,
                                                 ventana=((2018, 1), (2019, 4)))),
        ("solo_confiables", lambda: R.rob_muestra(panel, "ln_empleo", "confiable")),
        ("sin_covid", lambda: R.rob_muestra(panel, "ln_empleo", "sin_covid")),
    ]:
        try:
            salida = fn()
            vacio = isinstance(salida.get("tabla"), pd.DataFrame) and salida["tabla"].empty
            estado = "vacia" if vacio else f"{len(salida.get('tabla', []))} filas"
            print(f"    [ok] {nombre}: {estado}")
            if vacio and nombre not in ("publico_privado",):
                fallos.append(nombre)
        except Exception as exc:
            print(f"    [FALLO] {nombre}: {exc!r}")
            fallos.append(nombre)
    check("7. las 8 robustez corren y devuelven tabla", not fallos, f"fallos: {fallos}")

    # ------------------------------------------------------------------ 8
    # VALIDEZ DEL PLACEBO: sobre un panel que SI tiene efecto real despues de
    # 2022Q4, el placebo con fecha falsa 2020Q1 no debe encontrar nada.
    pl = R.rob_placebo(panel, "ln_empleo", 2020, 1)
    w = pl["wald_post_falso"]
    rp_pl = pl["resumen_pre_post"]
    b_post_falso = float(rp_pl[rp_pl["bloque"].str.startswith("post")]["beta_promedio"].iloc[0])
    print(f"\n  Placebo 2020Q1 sobre panel CON efecto real post-2022Q4: "
          f"wald post-falso p={w['p_valor']:.3f}, beta post-falso promedio = {b_post_falso:+.5f}")
    check("8. el placebo no detecta efecto cuando el efecto es posterior",
          np.isfinite(w["p_valor"]) and w["p_valor"] > 0.05, f"p = {w['p_valor']:.3f}")

    # ------------------------------------------------------------------ resumen
    tab = pd.DataFrame(resultados)
    print("\n" + "=" * 78)
    print(f"RESUMEN: {int(tab['ok'].sum())}/{len(tab)} chequeos OK")
    print("=" * 78)
    tab.to_csv("/home/lucas/tesis-agentes/VID-24/salidas/validacion_sintetico.csv",
               sep=";", decimal=",", index=False)
    return 0 if tab["ok"].all() else 1


if __name__ == "__main__":
    sys.exit(main())
