#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
panel_sintetico.py
==================

Genera un panel SINTETICO con exactamente el mismo esquema que el panel que
construye VID-23, con un efecto conocido de antemano. Sirve para un solo
proposito: probar que el codigo de estimacion (`estimaciones_ia.py` /
`robustez_ia.py`) recupera el parametro cuando el parametro se conoce.

ADVERTENCIA (regla dura del proyecto)
-------------------------------------
Los numeros que salen de aca NO son resultados de la tesis y no pueden
reportarse como tales. Son un test de software. En las entregas van en archivos
separados con el sufijo `_sintetico` y en el RESUMEN se declara explicitamente
que son validacion del codigo, no estimaciones sobre la EPH.

Esquema de columnas (identico al de VID-23):
  onda, anio, trimestre, ocupacion_cod, c_aioe, aioe, theta, confiable,
  n_observaciones, empleo_ponderado, ln_empleo, salario_horario_nominal,
  salario_horario_real, horas_semanales_promedio, tasa_informalidad,
  tasa_cuentapropismo

DGP (data generating process)
-----------------------------
    Y_{o,t} = mu_o + lambda_t + sum_k beta_k * (C-AIOE_o x 1[t=k]) + eps_{o,t}

con beta_k = 0 para k < 0 (salvo si se pide una pre-tendencia) y
beta_k = tau para k >= 0. Las C-AIOE_o se toman del crosswalk real, de modo que
la dispersion del tratamiento es la de la tesis y no una invencion.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from estimaciones_ia import (ANIO_SHOCK, TRIM_SHOCK, indice_trimestre, k_relativo,
                             etiqueta_trimestre, nombre_dummy_k)

VENTANA_POR_DEFECTO = ((2018, 1), (2025, 4))


def _ondas(ventana):
    (a0, t0), (a1, t1) = ventana
    i0 = int(indice_trimestre(a0, t0)); i1 = int(indice_trimestre(a1, t1))
    filas = []
    for i in range(i0, i1 + 1):
        filas.append((i // 4, i % 4 + 1, i))
    return pd.DataFrame(filas, columns=["anio", "trimestre", "t"])


def panel_sintetico(crosswalk: pd.DataFrame,
                    tau: float = -0.02,
                    tau_pre: float = 0.0,
                    sigma: float = 0.10,
                    sd_ef_ocupacion: float = 0.60,
                    sd_ef_trimestre: float = 0.05,
                    semilla: int = 20260913,
                    ventana=VENTANA_POR_DEFECTO,
                    n_ocupaciones: int | None = None,
                    rampa: bool = False,
                    solo_confiables: bool = False) -> pd.DataFrame:
    """Construye el panel sintetico.

    Parametros
    ----------
    crosswalk : DataFrame de cargar_crosswalk() (columnas pp04d_cod, c_aioe, aioe,
        theta, calificacion, confiable). El tratamiento se toma de aca.
    tau : efecto verdadero por punto de C-AIOE en los trimestres post (k>=0).
    tau_pre : pendiente verdadera por trimestre relativo en la ventana pre. Con
        tau_pre=0 el DGP cumple parallel trends; con tau_pre!=0 se introduce a
        proposito una pre-tendencia para verificar que el diagnostico la detecta.
    sigma : desvio del error idiosincratico.
    rampa : si True, el efecto post entra linealmente (beta_k = tau * (k+1)/n_post)
        en vez de saltar a tau. Sirve para ver si el codigo detecta efectos
        graduales, que es el patron esperado bajo curva J de productividad.
    """
    rng = np.random.default_rng(semilla)
    cw = crosswalk.copy()
    cw["pp04d_cod"] = cw["pp04d_cod"].astype(str).str.zfill(5)
    if solo_confiables and "confiable" in cw.columns:
        cw = cw[cw["confiable"].fillna(False).astype(bool)]
    if n_ocupaciones is not None:
        cw = cw.sample(min(n_ocupaciones, len(cw)), random_state=semilla)
    cw = cw.dropna(subset=["c_aioe"]).reset_index(drop=True)

    tr = _ondas(ventana)
    tr["k"] = tr["t"] - int(indice_trimestre(ANIO_SHOCK, TRIM_SHOCK))

    filas = []
    mu = rng.normal(0, sd_ef_ocupacion, len(cw))
    lam = np.cumsum(rng.normal(0, sd_ef_trimestre, len(tr)))
    n_post = int((tr["k"] >= 0).sum())
    for j, (_, oc) in enumerate(cw.iterrows()):
        for (_, tt) in tr.iterrows():
            k = int(tt["k"])
            efecto = 0.0
            if k >= 0:
                efecto = tau * ((k + 1) / n_post) if rampa else tau
            efecto += tau_pre * k  # pre-tendencia lineal (0 = parallel trends)
            y = mu[j] + lam[int(tt["t"]) - int(tr["t"].iloc[0])] \
                + efecto * float(oc["c_aioe"]) \
                + rng.normal(0, sigma)
            filas.append({
                "onda": f"{int(tt['anio'])}_T{int(tt['trimestre'])}",
                "anio": int(tt["anio"]),
                "trimestre": int(tt["trimestre"]),
                "ocupacion_cod": oc["pp04d_cod"],
                "c_aioe": float(oc["c_aioe"]),
                "aioe": float(oc.get("aioe", np.nan)),
                "theta": float(oc.get("theta", np.nan)),
                "confiable": bool(oc.get("confiable", True)),
                "n_observaciones": int(rng.integers(30, 400)),
                "empleo_ponderado": float(rng.uniform(2e4, 5e6)),
                "ln_empleo": float(y),
                "salario_horario_nominal": float(np.exp(6.0 + rng.normal(0, 0.2))),
                "salario_horario_real": float(np.exp(5.5 + rng.normal(0, 0.2))),
                "horas_semanales_promedio": float(np.clip(38 + rng.normal(0, 3), 5, 70)),
                "tasa_informalidad": float(np.clip(rng.beta(2, 3), 0.001, 0.999)),
                "tasa_cuentapropismo": float(np.clip(rng.beta(2, 5), 0.001, 0.999)),
                "_verdadero_beta_k": ((tau * ((k + 1) / n_post) if rampa else tau) if k >= 0 else 0.0)
                                     + tau_pre * k,
            })
    return pd.DataFrame(filas)


def parametros_verdaderos(tau: float, vetana=VENTANA_POR_DEFECTO, rampa: bool = False) -> pd.DataFrame:
    """Tabla de beta_k verdaderos del DGP, para comparar contra los estimados."""
    (a0, t0), (a1, t1) = vetana
    i0 = int(indice_trimestre(a0, t0)); i1 = int(indice_trimestre(a1, t1))
    ks = np.arange(i0, i1 + 1) - int(indice_trimestre(ANIO_SHOCK, TRIM_SHOCK))
    n_post = int((ks >= 0).sum())
    filas = []
    for k in ks:
        b = tau if k >= 0 else 0.0
        if rampa and k >= 0:
            b = tau * ((k + 1) / n_post)
        filas.append({"k": int(k), "trimestre": etiqueta_trimestre(int(k)), "beta_verdadero": b})
    return pd.DataFrame(filas)
