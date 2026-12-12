#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
estimaciones_ia.py
==================

Libreria de estimacion y robustez para la Seccion 5 de la tesis
(Vidmar & D'Acciavo). Cubre los tickets VID-24 (event study / DiD
continuo con efectos fijos) y VID-25 (bateria de robustez del panel).

Modelo (Propuesta de Tesis, seccion 5.1):

    Y_{o,t} = sum_{k != -1} beta_k * (C-AIOE_o x 1[t = k]) + delta_o + theta_t
              + X'_{o,t} Gamma + eps_{o,t}

con:
  o  = ocupacion (CNO-2001, 5 caracteres, EPH)
  t  = trimestre calendario (2018Q1 .. 2025Q4)
  k  = trimestre relativo al shock de IA generativa; k = 0 en 2022Q4
       (lanzamiento de ChatGPT), k = -1 (2022Q3) es el periodo base.
  delta_o, theta_t = efectos fijos de ocupacion y de trimestre.
  Errores estandar clusterizados por ocupacion.

Este modulo NO inventa resultados: expone funciones puras que reciben un panel
y devuelven tablas de coeficientes. Si el panel de VID-23 no esta disponible, se
puede validar el codigo completo contra un panel sintetico con el mismo esquema
(ver panel_sintetico.py y validar_sintetico.py).

Metodo de estimacion
--------------------
El modelo con efectos fijos de ocupacion y de trimestre se estima de dos maneras
y se contrastan entre si (documentado porque el ticket lo pide):

  metodo='within'   -> linearmodels.panel.PanelOLS con entity_effects=True y
                       time_effects=True: aplica la transformacion within de
                       doble proyeccion (absorbe delta_o y theta_t) y calcula
                       errores estandar clusterizados por entidad.
  metodo='dummies'  -> statsmodels.OLS con dummies explicitas de ocupacion y de
                       trimestre (matriz de diseno densa) y cov_type='cluster'.
                       Es mas costoso en memoria pero trivial de auditar.

Con ~390 ocupaciones x 32 trimestres (~12.400 filas) y ~450 parametros, los dos
metodos son livianos y deben coincidir al decimal. correr_vid24.py corre ambos y
reporta la diferencia maxima.

Convenciones del proyecto (CLAUDE.md / skill uade-tesis-tif)
------------------------------------------------------------
  * Codigos ocupacionales: siempre .astype(str).str.zfill(5).
  * CSV de salida separados por ';' con coma decimal.
  * Todo en espanol, incluidos comentarios y nombres de variables.
  * Distinguir exposicion tecnica ex-ante de impacto observado:
    los coeficientes se reportan como correlacion condicional / evidencia
    exploratoria, nunca como efecto causal identificado.
"""

from __future__ import annotations

import os
import re
import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Constantes de la especificacion (no reabrir sin motivo nuevo)
# ---------------------------------------------------------------------------

ANIO_SHOCK, TRIM_SHOCK = 2022, 4          # k = 0 -> 2022Q4 (ChatGPT)
ANIO_BASE, TRIM_BASE = 2022, 3            # k = -1 -> 2022Q3 (periodo base)
VENTANA_COMPLETA = ((2018, 1), (2025, 4))
VENTANA_PRE = ((2018, 1), (2022, 3))      # 19 trimestres, seccion 5.4 de la propuesta

# Variables de resultado del panel (seccion 5.2 de la propuesta).
# 'ln_empleo' y 'horas_semanales_promedio' estan en nivel de ocupacion;
# el resto son tasas o niveles medios por ocupacion.
RESULTADOS_PANEL = [
    "ln_empleo",
    "salario_horario_real",
    "horas_semanales_promedio",
    "tasa_informalidad",
    "tasa_cuentapropismo",
]

# Etiquetas en espanol para tablas y figuras.
ETIQUETAS = {
    "ln_empleo": "ln(empleo ponderado)",
    "salario_horario_real": "ln(salario real horario, $ de 2018)",
    "salario_horario_nominal": "ln(salario nominal horario)",
    "horas_semanales_promedio": "horas semanales promedio",
    "tasa_informalidad": "tasa de informalidad (asalariados no registrados)",
    "tasa_cuentapropismo": "tasa de cuentapropismo",
}

# Variables que entran en logaritmo (para reportar semielasticidades).
EN_LOG = {"ln_empleo", "salario_horario_real", "salario_horario_nominal"}

# Flag de validez declarado por el panel de VID-23 para cada variable de
# resultado. Si la columna existe, la celda se usa solo cuando el flag es True
# (es el criterio del panelista y reemplaza al dropna implicito).
FLAG_POR_VARIABLE = {
    "salario_horario_nominal": "flag_salario",
    "salario_horario_real": "flag_salario_real",
    "horas_semanales_promedio": "flag_horas",
    "tasa_informalidad": "flag_informalidad",
    "tasa_cuentapropismo": "flag_cuentapropismo",
}

# Regla de sanidad explicita: una semana tiene 168 horas. El panel trae algun
# valor de 999 h/semana; se excluye y se cuenta cuantas celdas se van.
MAX_HORAS_SEMANA = 168.0

CALIFICACION_ETIQUETAS = {
    1: "Calificacion 1 (profesional / direccion)",
    2: "Calificacion 2 (tecnica / directivos PyME)",
    3: "Calificacion 3 (operativa calificada)",
    4: "Calificacion 4 (no calificada)",
}


# ---------------------------------------------------------------------------
# Utilidades de tiempo
# ---------------------------------------------------------------------------

def indice_trimestre(anio, trimestre) -> pd.Series:
    """Indice entero monotono del trimestre calendario: 2018Q1 -> 8072."""
    return np.asarray(anio, dtype="int64") * 4 + (np.asarray(trimestre, dtype="int64") - 1)


def k_relativo(anio, trimestre) -> np.ndarray:
    """Trimestres relativos al shock. k=0 en 2022Q4, k=-1 en 2022Q3."""
    return indice_trimestre(anio, trimestre) - indice_trimestre(ANIO_SHOCK, TRIM_SHOCK)


def etiqueta_trimestre(k: int) -> str:
    """k entero -> etiqueta calendario tipo '2022Q4'."""
    idx = indice_trimestre(ANIO_SHOCK, TRIM_SHOCK) + int(k)
    anio = idx // 4
    trim = idx % 4 + 1
    return f"{anio}Q{trim}"


def nombre_dummy_k(k: int) -> str:
    """Nombre de columna sin signos (para las restricciones de Wald)."""
    signo = "m" if k < 0 else "p"
    return f"caioe_k_{signo}{abs(int(k)):02d}"


def rango_trimestres(ventana):
    """Rango de k incluidos.

    Acepta dos formatos:
      * ((anio_ini, trim_ini), (anio_fin, trim_fin)) -> se traduce a k relativo
        al shock real (k=0 en 2022Q4).
      * (k_min, k_max) con enteros -> se usa tal cual, en espacios de k ya
        reindexados (lo necesita el placebo con fecha falsa, donde k se mide
        respecto de la fecha falsa y no del shock real).
    """
    if len(ventana) == 2 and all(np.isscalar(v) for v in ventana) and \
            not isinstance(ventana[0], (tuple, list)):
        return np.arange(int(ventana[0]), int(ventana[1]) + 1)
    (a0, t0), (a1, t1) = ventana
    i0 = int(indice_trimestre(a0, t0))
    i1 = int(indice_trimestre(a1, t1))
    return np.arange(i0, i1 + 1) - int(indice_trimestre(ANIO_SHOCK, TRIM_SHOCK))


# ---------------------------------------------------------------------------
# Carga y preparacion de datos
# ---------------------------------------------------------------------------

def leer_csv_proyecto(ruta: str) -> pd.DataFrame:
    """Lee un CSV del proyecto (separador ';', coma decimal) con TODO dtype=str.

    Es la convencion de `eph/salidas/`: convertir a numero antes de tiempo
    destruye las claves con ceros a la izquierda.
    """
    return pd.read_csv(ruta, sep=";", dtype=str, keep_default_na=False, na_values=[""])


def leer_csv_numerico(ruta: str) -> pd.DataFrame:
    """Lee un CSV separado por ';' con coma decimal detectando el decimal."""
    return pd.read_csv(ruta, sep=";")


def cargar_crosswalk(ruta_crosswalk: str) -> pd.DataFrame:
    """Carga el crosswalk CNO->AIOE validado y normaliza las claves.

    Devuelve una fila por CNO con: pp04d_cod (str, 5 chars), calificacion
    (int 1..4), c_aioe, aioe, theta, confiable, retencion, descripcion.
    """
    cw = pd.read_csv(ruta_crosswalk, sep=";", decimal=",", dtype={"pp04d_cod": str}, encoding="utf-8-sig")
    cw.columns = [c.strip() for c in cw.columns]
    cw["pp04d_cod"] = cw["pp04d_cod"].astype(str).str.strip().str.zfill(5)
    if "calificacion" in cw.columns:
        cw["calificacion"] = pd.to_numeric(cw["calificacion"], errors="coerce").astype("Int64")
    for col in ("aioe_final", "theta_final", "c_aioe_final", "retencion", "n_obs"):
        if col in cw.columns:
            cw[col] = pd.to_numeric(cw[col], errors="coerce")
    if "confiable" in cw.columns:
        cw["confiable"] = cw["confiable"].astype(str).str.strip().str.lower().eq("true")
    # Nombres internos homogeneos
    cw = cw.rename(columns={"aioe_final": "aioe", "c_aioe_final": "c_aioe", "theta_final": "theta"})
    cols = [c for c in ["pp04d_cod", "descripcion", "calificacion", "aioe", "theta", "c_aioe",
                        "retencion", "confiable"] if c in cw.columns]
    cw = cw[cols].dropna(subset=["c_aioe"]).drop_duplicates(subset=["pp04d_cod"])
    return cw.reset_index(drop=True)


COLUMNAS_PANEL = ["onda", "anio", "trimestre", "ocupacion_cod", "c_aioe", "aioe", "theta",
                  "confiable", "n_observaciones", "empleo_ponderado", "ln_empleo",
                  "salario_horario_nominal", "salario_horario_real", "horas_semanales_promedio",
                  "tasa_informalidad", "tasa_cuentapropismo"]


def cargar_panel(ruta: str | None = None, df: pd.DataFrame | None = None) -> pd.DataFrame:
    """Carga el panel de VID-23 (parquet o CSV) y lo normaliza.

    Acepta la ruta al .parquet de VID-23 o un DataFrame ya en memoria (util para
    el panel sintetico). Normaliza:
      * ocupacion_cod / pp04d_cod -> str de 5 caracteres.
      * tipos numericos de anio, trimestre y de todas las variables de resultado.
      * agrega k (trimestre relativo), t (indice de trimestre) y etiqueta_trimestre.
    """
    if df is None:
        if ruta is None:
            raise ValueError("Hay que pasar ruta o df.")
        if str(ruta).endswith(".parquet"):
            p = pd.read_parquet(ruta)
        else:
            p = pd.read_csv(ruta, sep=",")
    else:
        p = df.copy()

    p.columns = [c.strip() for c in p.columns]

    # Clave ocupacional con ceros a la izquierda
    col_cod = None
    for cand in ("ocupacion_cod", "pp04d_cod", "ocupacion"):
        if cand in p.columns:
            col_cod = cand
            break
    if col_cod is None:
        raise ValueError(f"El panel no trae columna de codigo ocupacional. Columnas: {list(p.columns)}")
    p["ocupacion_cod"] = p[col_cod].astype(str).str.strip().str.replace(r"\.0$", "", regex=True).str.zfill(5)

    # Tiempo
    for c in ("anio", "trimestre"):
        p[c] = pd.to_numeric(p[c], errors="raise").astype(int)
    p["onda"] = p["anio"].astype(str) + "_T" + p["trimestre"].astype(str)
    p["t"] = indice_trimestre(p["anio"], p["trimestre"]).astype(int)
    p["k"] = k_relativo(p["anio"], p["trimestre"]).astype(int)
    p["etiqueta_trimestre"] = [etiqueta_trimestre(kk) for kk in p["k"]]

    # Numericas
    for c in ("c_aioe", "aioe", "theta", "n_observaciones", "empleo_ponderado",
              "ln_empleo", "salario_horario_nominal", "salario_horario_real",
              "horas_semanales_promedio", "tasa_informalidad", "tasa_cuentapropismo"):
        if c in p.columns:
            p[c] = pd.to_numeric(p[c], errors="coerce")

    if "confiable" in p.columns:
        p["confiable"] = p["confiable"].astype(str).str.strip().str.lower().map(
            {"true": True, "false": False, "1": True, "0": False}).astype("boolean")

    # El panel de VID-23 nombra la descripcion ocupacional `cno_descripcion`;
    # se expone tambien como `descripcion` para el proxy de sector publico.
    if "descripcion" not in p.columns and "cno_descripcion" in p.columns:
        p["descripcion"] = p["cno_descripcion"]

    p = p.dropna(subset=["anio", "trimestre", "ocupacion_cod"])
    p = p.sort_values(["ocupacion_cod", "t"]).reset_index(drop=True)
    return p


def enriquecer_con_crosswalk(panel: pd.DataFrame, crosswalk: pd.DataFrame) -> pd.DataFrame:
    """Agrega calificacion (skill), c_aioe/aioe/theta de respaldo y confiable."""
    cw = crosswalk.copy()
    ren = {c: c + "_cw" for c in cw.columns if c in panel.columns and c != "pp04d_cod"}
    cw = cw.rename(columns=ren)
    p = panel.merge(cw, left_on="ocupacion_cod", right_on="pp04d_cod", how="left")
    for base in ("c_aioe", "aioe", "theta"):
        cwcol = base + "_cw"
        if cwcol in p.columns:
            if base in p.columns:
                p[base] = p[base].where(p[base].notna(), p[cwcol])
            else:
                p[base] = p[cwcol]
    if "calificacion_cw" in p.columns and "calificacion" not in p.columns:
        p["calificacion"] = p["calificacion_cw"]
    elif "calificacion_cw" in p.columns:
        p["calificacion"] = p["calificacion"].where(p["calificacion"].notna(), p["calificacion_cw"])
    if "descripcion" not in p.columns and "descripcion_cw" in p.columns:
        p["descripcion"] = p["descripcion_cw"]
    return p


def cobertura_crosswalk(panel: pd.DataFrame) -> dict:
    """% del empleo ponderado con C-AIOE no faltante (chequeo defensivo)."""
    if "empleo_ponderado" not in panel.columns:
        return {"cobertura_empleo": float("nan"), "n_ocupaciones": int(panel["ocupacion_cod"].nunique())}
    tot = panel["empleo_ponderado"].sum()
    ok = panel.loc[panel["c_aioe"].notna(), "empleo_ponderado"].sum()
    return {
        "cobertura_empleo": float(ok / tot) if tot else float("nan"),
        "n_ocupaciones": int(panel["ocupacion_cod"].nunique()),
        "n_filas": int(len(panel)),
    }


# ---------------------------------------------------------------------------
# Diseno del event study
# ---------------------------------------------------------------------------

def construir_design_matrix(panel: pd.DataFrame, y: str, ventana=VENTANA_COMPLETA,
                            k_base: int = -1, min_obs_celda: int = 0,
                            aplicar_ln: bool = True, estandarizar_caioe: bool = False):
    """Arma la matriz de diseno del event study.

    Devuelve (df_modelo, nombres_evento, k_incluidos, info).

    Los regresores de interes son `caioe_k_<signo><kk>` = C-AIOE_o x 1[k = kk]
    para todo kk de la ventana menos k_base. Los efectos fijos se agregan despues
    (within o dummies, segun el metodo de estimacion).
    """
    if y not in panel.columns:
        raise KeyError(f"La variable de resultado '{y}' no esta en el panel. "
                       f"Columnas disponibles: {list(panel.columns)}")
    d = panel.copy()
    ks = rango_trimestres(ventana)
    d = d[d["k"].isin(ks)].copy()
    n_total_ventana = int(len(d))

    if min_obs_celda and "n_observaciones" in d.columns:
        d = d[d["n_observaciones"].fillna(0) >= min_obs_celda].copy()

    # Variable dependiente
    d["_y"] = pd.to_numeric(d[y], errors="coerce")
    if aplicar_ln and y in {"salario_horario_real", "salario_horario_nominal", "empleo_ponderado"}:
        d["_y"] = np.log(d["_y"].where(d["_y"] > 0))

    # Regla de sanidad de horas (una semana no tiene mas de 168 horas)
    n_horas_raras = 0
    if y == "horas_semanales_promedio":
        raro = d["_y"] > MAX_HORAS_SEMANA
        n_horas_raras = int(raro.sum())
        d.loc[raro, "_y"] = np.nan

    # Flag de validez declarado por el panel (si existe)
    flag = FLAG_POR_VARIABLE.get(y)
    n_sin_flag = 0
    if flag and flag in d.columns:
        valido = d[flag].fillna(False).astype(bool)
        n_sin_flag = int((~valido).sum())
        d.loc[~valido, "_y"] = np.nan

    n_sin_y_total = int(d["_y"].isna().sum())
    d = d.dropna(subset=["_y", "c_aioe", "k"]).copy()

    caioe = d["c_aioe"].astype(float)
    if estandarizar_caioe:
        caioe = (caioe - caioe.mean()) / caioe.std(ddof=0)

    nombres = []
    k_incl = []
    for kk in sorted(d["k"].unique()):
        if int(kk) == k_base:
            continue
        nombre = nombre_dummy_k(int(kk))
        d[nombre] = caioe * (d["k"] == kk).astype(float)
        nombres.append(nombre)
        k_incl.append(int(kk))

    info = {
        "y": y,
        "n_filas": int(len(d)),
        "n_total_ventana": n_total_ventana,
        "n_celdas_fuera_sin_y": n_sin_y_total,
        "n_celdas_fuera_por_flag": n_sin_flag,
        "n_celdas_horas_fuera_de_rango": n_horas_raras,
        "cobertura_celdas": float(len(d) / n_total_ventana) if n_total_ventana else float("nan"),
        "flag_usado": FLAG_POR_VARIABLE.get(y) if (FLAG_POR_VARIABLE.get(y) in panel.columns) else None,
        "n_ocupaciones": int(d["ocupacion_cod"].nunique()),
        "k_min": int(d["k"].min()) if len(d) else None,
        "k_max": int(d["k"].max()) if len(d) else None,
        "k_base": int(k_base),
        "n_trimestres": int(d["k"].nunique()),
        "estandarizar_caioe": bool(estandarizar_caioe),
        "min_obs_celda": int(min_obs_celda),
        "ventana": [f"k={int(ks[0])}", f"k={int(ks[-1])}"],
        "ventana_calendario": [etiqueta_trimestre(int(ks[0])), etiqueta_trimestre(int(ks[-1]))],
    }
    return d, nombres, k_incl, info


# ---------------------------------------------------------------------------
# Estimacion
# ---------------------------------------------------------------------------

def _tabla_coeficientes(fit, nombres, k_incl, panel_modelo, y, metodo, gl):
    """Tabla de coeficientes beta_k con EE, t, p, IC y n por trimestre relativo."""
    if metodo == "within":
        b = fit.params
        se = fit.std_errors
        tstat = fit.tstats
        pval = fit.pvalues
        ci = fit.conf_int()
        ci_lo, ci_hi = ci.iloc[:, 0], ci.iloc[:, 1]
    else:
        b = fit.params
        se = fit.bse
        tstat = fit.tvalues
        pval = fit.pvalues
        ci = fit.conf_int()
        ci_lo, ci_hi = ci[0], ci[1]

    filas = []
    for kk, nombre in zip(k_incl, nombres):
        sub = panel_modelo.loc[panel_modelo["k"] == kk]
        filas.append({
            "k": kk,
            "trimestre": etiqueta_trimestre(kk),
            "periodo": "post" if kk >= 0 else "pre",
            "beta": float(b[nombre]),
            "error_estandar": float(se[nombre]),
            "t": float(tstat[nombre]),
            "p_valor": float(pval[nombre]),
            "ic_95_inf": float(ci_lo[nombre]),
            "ic_95_sup": float(ci_hi[nombre]),
            "significativo_5pct": bool(pval[nombre] < 0.05),
            "n_observaciones": int(len(sub)),
            "empleo_ponderado": float(sub["empleo_ponderado"].sum()) if "empleo_ponderado" in sub else np.nan,
        })
    tabla = pd.DataFrame(filas).sort_values("k").reset_index(drop=True)
    tabla.attrs["y"] = y
    tabla.attrs["metodo"] = metodo
    tabla.attrs["grados_libertad"] = gl
    return tabla


def _wald_conjunto(fit, nombres, metodo, etiqueta):
    """Test de Wald conjunto de que un bloque de betas es cero."""
    if not nombres:
        return {"bloque": etiqueta, "n_restricciones": 0, "estadistico": np.nan, "p_valor": np.nan}
    if metodo == "within":
        restricciones = [f"{n} = 0" for n in nombres]
        try:
            res = fit.wald_test(formula=restricciones)
            stat = float(res.stat)
            p = float(res.pval)
        except Exception as exc:  # pragma: no cover - fallback informativo
            stat, p = np.nan, np.nan
            print(f"  [aviso] Wald fallo para {etiqueta}: {exc}")
    else:
        R = np.zeros((len(nombres), len(fit.params)))
        for i, n in enumerate(nombres):
            R[i, list(fit.params.index).index(n)] = 1.0
        res = fit.wald_test(R, scalar=True)
        stat = float(np.squeeze(res.statistic))
        p = float(np.squeeze(res.pvalue))
    return {"bloque": etiqueta, "n_restricciones": len(nombres), "estadistico": stat, "p_valor": p}


def estimar_event_study(panel: pd.DataFrame, y: str, ventana=VENTANA_COMPLETA,
                        k_base: int = -1, metodo: str = "within",
                        cluster: str = "ocupacion", min_obs_celda: int = 0,
                        estandarizar_caioe: bool = False,
                        controles_extra: pd.DataFrame | None = None,
                        ponderado: str | None = None,
                        drop_absorbed: bool = True):
    """Estima el event study / DiD continuo con efectos fijos bidireccionales.

    Parametros
    ----------
    panel : DataFrame del panel (VID-23) ya pasado por cargar_panel().
    y : nombre de la variable de resultado (columna del panel).
    ventana : ((anio_ini, trim_ini), (anio_fin, trim_fin)).
    k_base : trimestre relativo normalizado a cero (default -1 = 2022Q3).
    metodo : 'within' (PanelOLS, preferido) o 'dummies' (statsmodels OLS).
    cluster : 'ocupacion' (default, como pide el ticket) o 'ninguno'.
    min_obs_celda : descarta celdas ocupacion-trimestre con menos observaciones.
    estandarizar_caioe : reescala C-AIOE a z-scores (beta = desvio por 1 DE).
    controles_extra : DataFrame indexado igual que el panel de modelo con
        columnas adicionales (se usa para Skill x tiempo, tendencia ocupacional, etc.).
    ponderado : None (sin ponderar, default) o nombre de la columna de pesos
        (tipo 'empleo_ponderado' o empleo de la ventana pre).

    Devuelve dict con: tabla (betas por k), ajuste (objeto de ajuste),
    wald (tests conjuntos pre/post), info (diagnostico), metodo, y.
    """
    d, nombres, k_incl, info = construir_design_matrix(
        panel, y, ventana=ventana, k_base=k_base, min_obs_celda=min_obs_celda,
        estandarizar_caioe=estandarizar_caioe)

    if controles_extra is not None:
        # controles_extra: DataFrame alineado por (ocupacion_cod, t), o callable
        # que recibe el panel de modelo ya filtrado y devuelve un DataFrame con
        # las columnas extra alineadas al mismo indice de filas.
        if callable(controles_extra):
            ce = controles_extra(d).reset_index(drop=True)
        else:
            ce = controles_extra.copy().reset_index(drop=True)
        if len(ce) != len(d):
            raise ValueError("controles_extra tiene que tener una fila por fila del panel de modelo "
                             f"(recibi {len(ce)} filas, el modelo tiene {len(d)}).")
        cols_c = [c for c in ce.columns if ce[c].notna().any()]
        d = pd.concat([d, pd.DataFrame({c: np.asarray(ce[c]) for c in cols_c}, index=d.index)], axis=1)
        d = d.dropna(subset=cols_c).copy()
        info["controles_extra"] = cols_c
    else:
        cols_c = []
        info["controles_extra"] = []

    X_cols = nombres + cols_c
    if len(d) == 0:
        raise ValueError(f"Sin observaciones utiles para {y} en la ventana pedida.")

    # Codigos enteros para linearmodels
    d["_ocu_int"] = pd.factorize(d["ocupacion_cod"])[0]

    if metodo == "within":
        from linearmodels.panel import PanelOLS
        dm = d.set_index(["_ocu_int", "t"])
        exog = dm[X_cols].astype(float)
        endog = dm["_y"].astype(float)
        pesos = None
        if ponderado is not None:
            pesos = dm[ponderado].astype(float)
        mod = PanelOLS(endog, exog, entity_effects=True, time_effects=True, weights=pesos,
                       drop_absorbed=drop_absorbed)
        if cluster == "ocupacion":
            fit = mod.fit(cov_type="clustered", cluster_entity=True)
        elif cluster == "dos_vias":
            fit = mod.fit(cov_type="clustered", cluster_entity=True, cluster_time=True)
        else:
            fit = mod.fit(cov_type="unadjusted")
        gl = float(getattr(fit, "df_resid", np.nan))
        info["r2_within"] = float(getattr(fit, "rsquared_within", np.nan))
        info["r2_overall"] = float(getattr(fit, "rsquared_overall", np.nan))
        info["pooled_ss"] = float(getattr(fit, "pooled_ss", np.nan))
        info["cov_type"] = str(getattr(fit, "cov_type", getattr(fit, "_cov_type", "clustered por entidad")))
        tabla = _tabla_coeficientes(fit, nombres, k_incl, d, y, metodo, gl)
    elif metodo == "dummies":
        import statsmodels.formula.api as smf
        import statsmodels.api as sm
        dd = d.copy()
        dd["_ocu"] = dd["ocupacion_cod"]
        dd["_t"] = dd["t"]
        exog = pd.concat([
            dd[X_cols].astype(float),
            pd.get_dummies(dd["_ocu"], prefix="ocu", drop_first=True, dtype=float),
            pd.get_dummies(dd["_t"], prefix="tri", drop_first=True, dtype=float),
        ], axis=1)
        exog = sm.add_constant(exog, has_constant="skip")
        mod = sm.OLS(dd["_y"].astype(float), exog)
        if cluster == "ocupacion":
            fit = mod.fit(cov_type="cluster", cov_kwds={"groups": dd["_ocu"].values})
        else:
            fit = mod.fit()
        gl = float(fit.df_resid)
        info["r2_within"] = float(fit.rsquared)
        info["r2_overall"] = float(fit.rsquared_adj)
        info["cov_type"] = "cluster (statsmodels OLS)"
        tabla = _tabla_coeficientes(fit, nombres, k_incl, d, y, metodo, gl)
    else:
        raise ValueError("metodo debe ser 'within' o 'dummies'")

    # Tests conjuntos: pre (k<0 salvo base) y post (k>=0)
    pre_nombres = [n for n, kk in zip(nombres, k_incl) if kk < 0]
    post_nombres = [n for n, kk in zip(nombres, k_incl) if kk >= 0]
    wald_pre = _wald_conjunto(fit, pre_nombres, metodo, "pre (beta_k = 0, k<0)")
    wald_post = _wald_conjunto(fit, post_nombres, metodo, "post (beta_k = 0, k>=0)")
    # Pre-tendencia lineal: regresion de los betas pre sobre k (chequeo visual/numerico)
    tbl_pre = tabla[tabla["k"] < 0]
    pendiente_pre = np.nan
    p_pend_pre = np.nan
    if len(tbl_pre) > 2:
        pendiente_pre = float(np.polyfit(tbl_pre["k"], tbl_pre["beta"], 1)[0])
        # t sobre la pendiente usando los EE de los betas (aprox. conservadora)
        from scipy import stats as st
        r = st.linregress(tbl_pre["k"].astype(float), tbl_pre["beta"].astype(float))
        pendiente_pre, p_pend_pre = float(r.slope), float(r.pvalue)

    info["n_parametros_evento"] = len(nombres)
    return {
        "y": y,
        "tabla": tabla,
        "ajuste": fit,
        "metodo": metodo,
        "info": info,
        "wald_pre": wald_pre,
        "wald_post": wald_post,
        "pendiente_pre": pendiente_pre,
        "p_pendiente_pre": p_pend_pre,
        "nombres": nombres,
        "k_incl": k_incl,
        "datos_modelo": d,
    }


# ---------------------------------------------------------------------------
# Agregacion pre / post para la tabla del capitulo 5
# ---------------------------------------------------------------------------

def resumen_pre_post(res: dict) -> pd.DataFrame:
    """Betas agrupados en pre y post, con test conjunto y promedio simple.

    El promedio de los betas y su error estandar se calculan como combinacion
    lineal (w' b) con w = 1/n sobre el bloque, usando la matriz de covarianzas
    estimada. Es una agregacion de conveniencia para la tabla del capitulo 5,
    no reemplaza los betas individuales.
    """
    tabla = res["tabla"]
    fit = res["ajuste"]
    metodo = res["metodo"]
    nombres = res["nombres"]
    k_incl = res["k_incl"]

    if metodo == "within":
        V = np.asarray(fit.cov)
        nombres_fit = list(fit.params.index)
    else:
        V = np.asarray(fit.cov_params())
        nombres_fit = list(fit.params.index)

    idx = {n: i for i, n in enumerate(nombres_fit)}

    filas = []
    for etiqueta, sel in (("pre (k = -19 a -2)", [i for i, kk in enumerate(k_incl) if kk < 0]),
                          ("post (k = 0 a +12)", [i for i, kk in enumerate(k_incl) if kk >= 0])):
        ne = [nombres[i] for i in sel]
        if not ne:
            continue
        w = np.zeros(len(nombres_fit))
        for n in ne:
            w[idx[n]] = 1.0 / len(ne)
        b = np.asarray(fit.params)[[idx[n] for n in ne]]
        promedio = float(b.mean())
        var = float(w @ V @ w)
        se = float(np.sqrt(var)) if var > 0 else np.nan
        t = promedio / se if se and np.isfinite(se) else np.nan
        from scipy import stats as st
        p = float(2 * (1 - st.t.cdf(abs(t), df=res["info"].get("grados_libertad", 1000)))) if np.isfinite(t) else np.nan
        wald = res["wald_pre"] if etiqueta.startswith("pre") else res["wald_post"]
        filas.append({
            "bloque": etiqueta,
            "n_betas": len(ne),
            "beta_promedio": promedio,
            "error_estandar": se,
            "t": float(t) if np.isfinite(t) else np.nan,
            "p_valor": p,
            "ic_95_inf": promedio - 1.96 * se if np.isfinite(se) else np.nan,
            "ic_95_sup": promedio + 1.96 * se if np.isfinite(se) else np.nan,
            "wald_conjunto_estadistico": wald["estadistico"],
            "wald_conjunto_p_valor": wald["p_valor"],
            "wald_conjunto_gl": wald["n_restricciones"],
        })
    return pd.DataFrame(filas)


def test_pretendencia(res: dict, alpha: float = 0.05) -> dict:
    """Diagnostico de pre-tendencias con el criterio ya fijado en la tesis.

    Criterio (seccion 5.4 de la propuesta y regla dura del proyecto):
      * pre-trends = 'sin evidencia de pre-tendencia' si el Wald conjunto pre no
        rechaza y la pendiente lineal de los betas pre no es significativa;
      * 'divergencia previa detectada' si alguna de las dos rechaza.
    Un beta post aproximadamente cero NO se lee como falla del modelo.
    """
    rechaza_wald = bool(np.isfinite(res["wald_pre"]["p_valor"]) and res["wald_pre"]["p_valor"] < alpha)
    rechaza_pend = bool(np.isfinite(res["p_pendiente_pre"]) and res["p_pendiente_pre"] < alpha)
    return {
        "y": res["y"],
        "wald_pre_p": res["wald_pre"]["p_valor"],
        "pendiente_pre": res["pendiente_pre"],
        "pendiente_pre_p": res["p_pendiente_pre"],
        "rechaza_wald_pre": rechaza_wald,
        "rechaza_pendiente_pre": rechaza_pend,
        "veredicto": "divergencia previa detectada" if (rechaza_wald or rechaza_pend)
                     else "sin evidencia de pre-tendencia",
    }
