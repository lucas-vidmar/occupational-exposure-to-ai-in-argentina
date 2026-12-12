#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
robustez_ia.py
==============

Extension del script de estimacion (`estimaciones_ia.py`) para el ticket VID-25:
cada robustez es una funcion que recibe el panel y una variable de resultado y
devuelve una tabla. La bateria corresponde a las amenazas ya identificadas en la
seccion 5.4 de la propuesta:

  (1) Pre-trends y desaceleracion tecnologica previa (Frank et al., 2026)
      -> ventana pre ampliada 2018Q1-2022Q3, test conjunto y pendiente.
  (2) Shocks macro locales 2023-2024 (inflacion, devaluacion, ajuste fiscal y
      recorte de empleo publico)
      -> publico vs privado, Skill x tiempo, formal vs informal.
  (3) Placebo con fecha falsa de tratamiento.

Todas las funciones usan el mismo modelo base; lo unico que cambia es la
muestra, la ventana o los controles. Ninguna inventa numeros: si no hay panel,
no hay tabla.

Criterio de lectura fijado de antemano (regla dura del proyecto)
----------------------------------------------------------------
Un beta_k aproximadamente cero se reporta como hallazgo consistente con
Kauhanen y Rouvinen (2025) y Facius e Iacono (2026) — la absorcion de la IA
generativa tiene rezago de varios anos — NO como falla del modelo. Los
coeficientes se leen como correlacion condicional / evidencia exploratoria
sobre exposicion tecnica ex-ante, nunca como impacto causal identificado.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from estimaciones_ia import (
    VENTANA_COMPLETA, VENTANA_PRE, ANIO_SHOCK, TRIM_SHOCK,
    indice_trimestre, etiqueta_trimestre, nombre_dummy_k,
    estimar_event_study, resumen_pre_post, test_pretendencia,
    CALIFICACION_ETIQUETAS,
)


# ---------------------------------------------------------------------------
# (1) PRE-TRENDS
# ---------------------------------------------------------------------------

def rob_pretrends(panel: pd.DataFrame, y: str, **kw) -> dict:
    """Pre-trends con la ventana pre ampliada 2018Q1-2022Q3.

    Dos ejercicios complementarios:
      a) 'ventana_completa': el modelo del capitulo 5 tal cual, y se reportan los
         betas pre con el test conjunto y la pendiente lineal (diagnostico formal
         de pre-tendencia pedido en la propuesta).
      b) 'solo_pre': se estima el mismo event study usando SOLO trimestres
         anteriores al shock (ventana 2018Q1-2022Q3, base k=-1). Si no hay
         divergencia previa, los betas de esta falsificacion deben quedar
         indistinguibles de cero. Es un placebo temporal puro.
    """
    ventana = kw.pop("ventana", VENTANA_COMPLETA)
    completo = estimar_event_study(panel, y, ventana=ventana, **kw)
    diagnostico = test_pretendencia(completo)

    solo_pre = estimar_event_study(panel, y, ventana=VENTANA_PRE, **kw)
    # En la corrida solo-pre todos los betas son "pre" (k<0): el Wald conjunto
    # mide si algo se movia en la ventana previa al shock.
    tabla_pre = solo_pre["tabla"].copy()
    tabla_pre["bloque_robustez"] = "solo_pre"

    return {
        "robustez": "pre_trends",
        "y": y,
        "diagnostico": diagnostico,
        "tabla_ventana_completa": completo["tabla"],
        "tabla_solo_pre": tabla_pre,
        "tabla": pd.concat([completo["tabla"].assign(bloque_robustez="ventana_completa"),
                            tabla_pre], ignore_index=True),
        "wald_solo_pre": solo_pre["wald_pre"],
        "pendiente_solo_pre": solo_pre["pendiente_pre"],
        "p_pendiente_solo_pre": solo_pre["p_pendiente_pre"],
        "resumen_pre_post": resumen_pre_post(completo),
        "n_solo_pre": solo_pre["info"]["n_filas"],
        "n_ventana_completa": completo["info"]["n_filas"],
        "n_ocupaciones_ventana_completa": completo["info"]["n_ocupaciones"],
    }


# ---------------------------------------------------------------------------
# (2a) PUBLICO vs PRIVADO
# ---------------------------------------------------------------------------

def _clasificar_sector(panel: pd.DataFrame, aux_publico: pd.DataFrame | None,
                       umbral_publico: float = 0.5) -> tuple[pd.DataFrame, str]:
    """Devuelve el panel con la columna `grupo_sector` y la fuente del criterio.

    Criterio 1 (preferido): `aux_publico` con columnas ocupacion_cod, anio,
    trimestre y `tasa_sector_publico` (share ponderado de asalariados con PP04A=1
    en la EPH). Se clasifica la ocupacion como publica si su tasa promedio en la
    ventana pre supera `umbral_publico`. `tasa_sector_publico` queda ademas como
    control continuo.
    Criterio 2 (fallback documentado): proxy por descripcion del crosswalk
    (funciones de direccion estatal, policia, FFAA/Gendarmeria/Prefectura).
    """
    p = panel.copy()
    if aux_publico is not None and len(aux_publico) and "tasa_sector_publico" in aux_publico.columns:
        a = aux_publico.copy()
        a["ocupacion_cod"] = a["ocupacion_cod"].astype(str).str.zfill(5)
        a = a[a["anio"] * 4 + a["trimestre"] <= ANIO_SHOCK * 4 + 1]  # hasta 2022Q2 aprox
        med = a.groupby("ocupacion_cod")["tasa_sector_publico"].mean()
        p["tasa_sector_publico"] = p["ocupacion_cod"].map(med)
        p["grupo_sector"] = np.where(p["tasa_sector_publico"] > umbral_publico,
                                     "publico", "privado")
        p.loc[p["tasa_sector_publico"].isna(), "grupo_sector"] = "sin_dato"
        return p, "tasa_sector_publico (PP04A=1 en la EPH, asalariados)"
    # Fallback por descripcion
    import re
    pat = re.compile(r"(?i)estatal|polic|militar|fuerzas armadas|gendarmer|prefectur|"
                     r"penitenciar|poder ejecutivo|poder legislativo|poder judicial")
    desc = p.get("descripcion", pd.Series([""] * len(p), index=p.index)).fillna("")
    p["grupo_sector"] = np.where(desc.str.contains(pat, regex=True), "publico", "privado")
    return p, "proxy por descripcion del crosswalk (fallback, sin PP04A)"


def rob_publico_privado(panel: pd.DataFrame, y: str, aux_publico: pd.DataFrame | None = None,
                        umbral_publico: float = 0.5, **kw) -> dict:
    """Estimacion separada para ocupaciones de sector publico y de sector privado.

    Motivo (propuesta 5.4): el ajuste fiscal y el recorte de empleo publico de
    2023-2024 caen justo despues del shock. Si el resultado lo arrastra el empleo
    publico, el beta agregado no dice nada sobre exposicion a IA.
    """
    p, fuente = _clasificar_sector(panel, aux_publico, umbral_publico)
    if p["grupo_sector"].nunique() < 2:
        return {"robustez": "publico_privado", "y": y, "fuente_clasificacion": fuente,
                "tabla": pd.DataFrame([{"grupo": "no_clasificable",
                                        "nota": "no se pudo separar publico de privado"}])}
    tablas = []
    detalles = {}
    for grupo in ("publico", "privado"):
        sub = p[p["grupo_sector"] == grupo]
        if sub["ocupacion_cod"].nunique() < 5 or sub["k"].nunique() < 5:
            continue
        res = estimar_event_study(sub, y, **kw)
        t = res["tabla"].copy()
        t["grupo"] = grupo
        t["n_ocupaciones_grupo"] = sub["ocupacion_cod"].nunique()
        tablas.append(t)
        r = resumen_pre_post(res)
        r["grupo"] = grupo
        r["n_ocupaciones_grupo"] = sub["ocupacion_cod"].nunique()
        detalles[grupo] = {"resumen": r, "diagnostico": test_pretendencia(res),
                           "n_filas": res["info"]["n_filas"]}
    # Muestra agrupada con la clasificacion como control (equivale a permitir
    # dinamica propia por sector sin perder potencia)
    return {
        "robustez": "publico_privado",
        "y": y,
        "fuente_clasificacion": fuente,
        "umbral_publico": umbral_publico,
        "tabla": pd.concat(tablas, ignore_index=True) if tablas else pd.DataFrame(),
        "detalle": detalles,
        "composicion": p.groupby("grupo_sector")["ocupacion_cod"].nunique().to_dict(),
    }


# ---------------------------------------------------------------------------
# (2b) SKILL x TIEMPO
# ---------------------------------------------------------------------------

def _controles_skill_tiempo(d: pd.DataFrame, col_skill: str = "calificacion",
                            etiquetas=None) -> pd.DataFrame:
    """Dummies de grupo de calificacion x trimestre calendario.

    Se omite el primer grupo de calificacion completo (todas sus interacciones)
    para no colinealizar con el efecto fijo de trimestre, que absorbe la suma de
    los grupos. Los controles x_{o,t} de la especificacion de la propuesta usan
    esta forma: Skill_o x theta_t.
    """
    if col_skill not in d.columns:
        raise KeyError(f"El panel no trae '{col_skill}'; no se puede correr Skill x tiempo.")
    sk = pd.to_numeric(d[col_skill], errors="coerce")
    grupos = sorted(pd.Series(sk).dropna().unique())
    if len(grupos) < 2:
        raise ValueError("Se necesita mas de un grupo de calificacion.")
    base = grupos[0]
    # Se omite el primer grupo de calificacion completo y el ultimo trimestre
    # (sus interacciones quedan absorbidas por el efecto fijo de trimestre, que
    # ya recibe la suma de los grupos en cada t; se excluyen para no depender de
    # que el ajuste descarte columnas colineales).
    t_ult = sorted(d["t"].unique())[-1]
    cols = {}
    for g in grupos[1:]:
        for t in sorted(d["t"].unique()):
            if t == t_ult:
                continue
            cols[f"skill{g}_t{int(t)}"] = ((sk == g) & (d["t"] == t)).astype(float)
    return pd.DataFrame(cols, index=d.index)


def rob_skill_tiempo(panel: pd.DataFrame, y: str, col_skill: str = "calificacion",
                     **kw) -> dict:
    """Controles interactuados Skill_o x theta_t (propuesta 5.4).

    Evita confundir el shock de IA con lo que le paso a cada nivel de
    calificacion durante la crisis 2023-2024 (por ejemplo, licuacion salarial
    desigual o mejor comportamiento relativo del empleo profesional).
    Se corre solo con metodo 'within': son ~96-128 regresores extra.
    """
    kw.pop("metodo", None)
    base = estimar_event_study(panel, y, metodo="within", **kw)
    con_skill = estimar_event_study(panel, y, metodo="within",
                                    controles_extra=lambda d: _controles_skill_tiempo(d, col_skill),
                                    **kw)
    t0 = base["tabla"].copy(); t0["especificacion"] = "sin controles Skill x tiempo"
    t1 = con_skill["tabla"].copy(); t1["especificacion"] = "con controles Skill x tiempo"
    return {
        "robustez": "skill_tiempo",
        "y": y,
        "col_skill": col_skill,
        "n_controles": len(con_skill["info"]["controles_extra"]),
        "tabla": pd.concat([t0, t1], ignore_index=True),
        "resumen_sin": resumen_pre_post(base),
        "resumen_con": resumen_pre_post(con_skill),
        "diagnostico_con": test_pretendencia(con_skill),
        "diagnostico_sin": test_pretendencia(base),
        "n_filas_sin": base["info"]["n_filas"],
        "n_filas_con": con_skill["info"]["n_filas"],
    }


# ---------------------------------------------------------------------------
# (2c) FORMAL vs INFORMAL
# ---------------------------------------------------------------------------

def _clasificar_formalidad(panel: pd.DataFrame, variable: str = "tasa_informalidad",
                           cuantil: float = 0.5) -> tuple[pd.DataFrame, float]:
    """Clasifica ocupaciones por su tasa de informalidad media en la ventana pre.

    La ocupacion se asigna al grupo 'informal' si su tasa pre-shock supera la
    mediana de las ocupaciones (default), 'formal' si esta por debajo. El corte
    se calcula SOLO con informacion previa al shock para no contaminar la
    comparacion con el resultado post-tratamiento.
    """
    p = panel.copy()
    pre = p[p["k"] < 0]
    med = pre.groupby("ocupacion_cod")[variable].mean()
    corte = float(np.nanmedian(med.values)) if len(med) else np.nan
    p["_tasa_pre"] = p["ocupacion_cod"].map(med)
    p["grupo_formalidad"] = np.where(p["_tasa_pre"] > corte, "informal", "formal")
    p.loc[p["_tasa_pre"].isna(), "grupo_formalidad"] = "sin_dato"
    return p, corte


def rob_formal_informal(panel: pd.DataFrame, y: str, variable_corte: str = "tasa_informalidad",
                        cuantil: float = 0.5, **kw) -> dict:
    """Segmentacion formal vs informal (propuesta 5.4).

    En Argentina el ajuste laboral opera por informalidad y cuentapropismo, no
    por desempleo formal. Si la IA desplaza empleo expuesto, puede aparecer como
    caida de registro mas que como caida de empleo.
    """
    p, corte = _clasificar_formalidad(panel, variable_corte, cuantil)
    tablas, detalles = [], {}
    for grupo in ("formal", "informal"):
        sub = p[p["grupo_formalidad"] == grupo]
        if sub["ocupacion_cod"].nunique() < 5 or sub["k"].nunique() < 5:
            continue
        res = estimar_event_study(sub, y, **kw)
        t = res["tabla"].copy()
        t["grupo"] = grupo
        tablas.append(t)
        detalles[grupo] = {
            "resumen": resumen_pre_post(res).assign(grupo=grupo),
            "diagnostico": test_pretendencia(res),
            "n_ocupaciones": int(sub["ocupacion_cod"].nunique()),
            "n_filas": res["info"]["n_filas"],
        }
    return {
        "robustez": "formal_informal",
        "y": y,
        "variable_corte": variable_corte,
        "corte_mediana_pre": corte,
        "tabla": pd.concat(tablas, ignore_index=True) if tablas else pd.DataFrame(),
        "detalle": detalles,
        "composicion": p.groupby("grupo_formalidad")["ocupacion_cod"].nunique().to_dict(),
    }


# ---------------------------------------------------------------------------
# (3) PLACEBO CON FECHA FALSA DE TRATAMIENTO
# ---------------------------------------------------------------------------

def rob_placebo(panel: pd.DataFrame, y: str, anio_falso: int, trim_falso: int,
                ventana=None, etiqueta: str | None = None, **kw) -> dict:
    """Event study con una fecha de tratamiento FALSA.

    Se reindexa el trimestre relativo tomando como k=0 la fecha falsa y se
    estima el mismo modelo sobre la ventana elegida (por defecto, la ventana pre
    2018Q1-2022Q3, donde por construccion no hay shock de IA generativa). Si el
    diseño esta bien especificado, los betas post-falsos deben quedar
    indistinguibles de cero y sin patron.

    Se corren dos placebos en correr_vid25.py:
      * 2020Q1 sobre 2018Q1-2022Q3: placebo dentro de la ventana pre con el
        COVID adentro (los EF de trimestre absorben el shock comun, pero el
        canal diferencial COVID x ocupacion queda como amenaza y se explicita).
      * 2019Q1 sobre 2018Q1-2019Q4: placebo corto y limpio, sin COVID.
    """
    p = panel.copy()
    origen = indice_trimestre(anio_falso, trim_falso)
    p["k"] = p["t"] - int(origen)
    if ventana is None:
        ventana = VENTANA_PRE
    # `ventana` viene en calendario: se traduce a espacio de k respecto de la
    # fecha FALSA, porque k ya no esta medido respecto del shock real.
    (a0, t0), (a1, t1) = ventana
    ventana_k = (int(indice_trimestre(a0, t0)) - int(origen),
                 int(indice_trimestre(a1, t1)) - int(origen))
    res = estimar_event_study(p, y, ventana=ventana_k, **kw)
    tabla = res["tabla"].copy()
    tabla["placebo_fecha"] = f"{anio_falso}Q{trim_falso}"
    return {
        "robustez": "placebo",
        "y": y,
        "fecha_falsa": f"{anio_falso}Q{trim_falso}",
        "etiqueta": etiqueta or f"placebo {anio_falso}Q{trim_falso}",
        "ventana": [f"{ventana[0][0]}Q{ventana[0][1]}", f"{ventana[1][0]}Q{ventana[1][1]}"],
        "tabla": tabla,
        "resumen_pre_post": resumen_pre_post(res),
        "diagnostico": test_pretendencia(res),
        "wald_post_falso": res["wald_post"],
        "n_filas": res["info"]["n_filas"],
    }


# ---------------------------------------------------------------------------
# Robustez adicional de muestra (no pedida explicitamente, barata y util)
# ---------------------------------------------------------------------------

def rob_muestra(panel: pd.DataFrame, y: str, criterio: str = "confiable", **kw) -> dict:
    """Restricciones de muestra sobre el panel base.

    criterio:
      * 'confiable'      -> solo ocupaciones con bandera `confiable` del crosswalk
                            (n_obs>=10 y retencion>=0.80; el 0.61% del empleo queda fuera).
      * 'min_obs_celda'  -> descarta celdas ocupacion-trimestre con menos de
                            `min_obs_celda` observaciones EPH (default 5). El
                            diccionario del panel advierte que 1.370 celdas tienen
                            n_observaciones == 1.
      * 'sin_covid'      -> excluye 2020Q2-2021Q1 del panel (relevamiento EPH
                            interrumpido / muestra atipica).
      * 'sin_2024T4'     -> corta el panel en 2024Q3. El diccionario de VID-23
                            marca el rediseno de la EPH de 2024T4 como quiebre
                            potencial del cuestionario de ingresos.
    """
    if criterio == "confiable":
        if "confiable" not in panel.columns:
            raise KeyError("El panel no trae la bandera 'confiable'.")
        sub = panel[panel["confiable"].fillna(False).astype(bool)]
        kw_extra = {}
        etiqueta = "solo ocupaciones confiables"
    elif criterio == "min_obs_celda":
        m = int(kw.pop("min_obs_celda", 5))
        sub = panel
        kw_extra = {"min_obs_celda": m}
        etiqueta = f"celdas con n_observaciones >= {m}"
    elif criterio == "sin_covid":
        idx = panel["t"]
        i0 = int(indice_trimestre(2020, 2)); i1 = int(indice_trimestre(2021, 1))
        sub = panel[(idx < i0) | (idx > i1)]
        kw_extra = {}
        etiqueta = "sin 2020Q2-2021Q1 (COVID)"
    elif criterio == "sin_2024T4":
        corte = int(indice_trimestre(2024, 4))
        sub = panel[panel["t"] < corte]
        kw_extra = {}
        etiqueta = "corta en 2024Q3 (antes del rediseno EPH 2024T4)"
    else:
        raise ValueError("criterio debe ser 'confiable', 'min_obs_celda', 'sin_covid' o 'sin_2024T4'.")
    res = estimar_event_study(sub, y, **kw_extra, **kw)
    res["tabla"] = res["tabla"].assign(criterio=criterio)
    return {
        "robustez": f"muestra_{criterio}",
        "y": y,
        "etiqueta": etiqueta,
        "tabla": res["tabla"],
        "resumen_pre_post": resumen_pre_post(res),
        "diagnostico": test_pretendencia(res),
        "n_filas": res["info"]["n_filas"],
        "n_ocupaciones": res["info"]["n_ocupaciones"],
    }


# ---------------------------------------------------------------------------
# Ponderacion por empleo (recomendacion del diccionario de VID-23)
# ---------------------------------------------------------------------------

def rob_ponderado(panel: pd.DataFrame, y: str, col_peso: str = "empleo_ponderado", **kw) -> dict:
    """Event study ponderado por empleo de la celda.

    El diccionario de VID-23 (§8) advierte explicitamente: 'ponderar por
    empleo_ponderado al armar cualquier regresion de panel, no contar celdas'.
    La estimacion principal no pondera (cada ocupacion pesa igual, que es lo que
    hace la literatura de exposicion ocupacional); esta version deja que las
    ocupaciones grandes dominen, que es la otra lectura razonable.
    """
    res = estimar_event_study(panel, y, ponderado=col_peso, **kw)
    res["tabla"] = res["tabla"].assign(criterio=f"ponderado por {col_peso}")
    return {
        "robustez": "ponderado_empleo",
        "y": y,
        "col_peso": col_peso,
        "tabla": res["tabla"],
        "resumen_pre_post": resumen_pre_post(res),
        "diagnostico": test_pretendencia(res),
        "n_filas": res["info"]["n_filas"],
        "n_ocupaciones": res["info"]["n_ocupaciones"],
    }


# ---------------------------------------------------------------------------
# Bateria completa por variable
# ---------------------------------------------------------------------------

PLACEBO_1 = dict(anio_falso=2020, trim_falso=1, etiqueta="placebo 2020Q1 (pre, con COVID)")
PLACEBO_2 = dict(anio_falso=2019, trim_falso=1, ventana=((2018, 1), (2019, 4)),
                 etiqueta="placebo 2019Q1 (ventana corta 2018Q1-2019Q4)")


def bateria_robustez(panel: pd.DataFrame, y: str, aux_publico: pd.DataFrame | None = None,
                     col_skill: str = "calificacion", verbose: bool = True) -> dict:
    """Corre la bateria completa de VID-25 para una variable de resultado."""
    kw = dict(metodo="within", cluster="ocupacion")
    salida = {"y": y}
    pasos = [
        ("pre_trends", lambda: rob_pretrends(panel, y, **kw)),
        ("publico_privado", lambda: rob_publico_privado(panel, y, aux_publico=aux_publico, **kw)),
        ("skill_tiempo", lambda: rob_skill_tiempo(panel, y, col_skill=col_skill, **kw)),
        ("formal_informal", lambda: rob_formal_informal(panel, y, **kw)),
        ("placebo_2020Q1", lambda: rob_placebo(panel, y, **PLACEBO_1, **kw)),
        ("placebo_2019Q1", lambda: rob_placebo(panel, y, **PLACEBO_2, **kw)),
        ("solo_confiables", lambda: rob_muestra(panel, y, "confiable", **kw)),
        ("mas_de_5_casos", lambda: rob_muestra(panel, y, "min_obs_celda", **kw)),
        ("sin_covid", lambda: rob_muestra(panel, y, "sin_covid", **kw)),
        ("sin_2024T4", lambda: rob_muestra(panel, y, "sin_2024T4", **kw)),
        ("ponderado_empleo", lambda: rob_ponderado(panel, y, **kw)),
    ]
    for nombre, fn in pasos:
        try:
            salida[nombre] = fn()
            if verbose:
                print(f"    [ok] {nombre}")
        except Exception as exc:
            salida[nombre] = {"robustez": nombre, "y": y, "error": repr(exc)}
            if verbose:
                print(f"    [FALLO] {nombre}: {exc!r}")
    return salida


def tabla_robustez_compacta(bateria: dict) -> pd.DataFrame:
    """Arma la tabla de robustez del capitulo 6: una fila por especificacion.

    Columnas: variable, especificacion, muestra/nota, beta_post_promedio, EE,
    p, si hubo pre-tendencia y el p del Wald conjunto post.
    """
    y = bateria["y"]
    filas = []

    def _fila(esp, nota, resumen, diag, n=None, n_post=None):
        if resumen is None or (hasattr(resumen, "empty") and resumen.empty):
            filas.append({"variable": y, "especificacion": esp, "nota": nota,
                          "beta_post_promedio": np.nan, "error_estandar": np.nan,
                          "p_valor": np.nan, "pre_tendencia": "n/d",
                          "wald_post_p": np.nan, "n_filas": n})
            return
        r = resumen[resumen["bloque"].str.startswith("post")]
        if len(r) == 0:
            return
        r = r.iloc[0]
        filas.append({
            "variable": y,
            "especificacion": esp,
            "nota": nota,
            "beta_post_promedio": float(r["beta_promedio"]),
            "error_estandar": float(r["error_estandar"]),
            "p_valor": float(r["p_valor"]),
            "wald_post_conjunto_p": float(r["wald_conjunto_p_valor"]),
            "n_betas_post": int(r["n_betas"]),
            "pre_tendencia": diag.get("veredicto") if isinstance(diag, dict) else "n/d",
            "wald_pre_p": diag.get("wald_pre_p") if isinstance(diag, dict) else np.nan,
            "n_filas": n,
        })

    pt = bateria.get("pre_trends")
    if pt and "error" not in pt:
        _fila("base (ventana completa)", "2018Q1-2025Q4", pt["resumen_pre_post"],
              pt["diagnostico"], pt.get("n_ventana_completa"))
    pp = bateria.get("publico_privado")
    if pp and "error" not in pp:
        for g, det in pp.get("detalle", {}).items():
            _fila(f"{g}", f"separacion de muestras ({pp['fuente_clasificacion']})",
                  det["resumen"], det["diagnostico"], det["n_filas"])
        if pp.get("composicion"):
            comp = pp["composicion"]
            filas.append({"variable": y, "especificacion": "publico/privado: sin clasificar",
                          "nota": (f"{comp.get('sin_dato', 0)} ocupaciones sin asalariados "
                                   f"declarados en la EPH (n_asalariados = 0); "
                                   f"clasificadas: publico {comp.get('publico', 0)}, "
                                   f"privado {comp.get('privado', 0)}"),
                          "beta_post_promedio": np.nan, "error_estandar": np.nan,
                          "p_valor": np.nan, "pre_tendencia": "n/d",
                          "wald_post_conjunto_p": np.nan, "n_filas": np.nan})
    st = bateria.get("skill_tiempo")
    if st and "error" not in st:
        _fila("sin controles Skill x tiempo", "base", st["resumen_sin"], st["diagnostico_sin"],
              st.get("n_filas_sin"))
        _fila("con controles Skill x tiempo", f"{st['n_controles']} dummies skill x trimestre",
              st["resumen_con"], st["diagnostico_con"], st.get("n_filas_con"))
    fi = bateria.get("formal_informal")
    if fi and "error" not in fi:
        for g, det in fi.get("detalle", {}).items():
            _fila(f"{g}", f"corte mediana pre = {fi['corte_mediana_pre']:.3f}",
                  det["resumen"], det["diagnostico"], det["n_filas"])
    for clave in ("placebo_2020Q1", "placebo_2019Q1"):
        pl = bateria.get(clave)
        if pl and "error" not in pl:
            _fila(pl["etiqueta"], f"ventana {pl['ventana'][0]}-{pl['ventana'][1]}",
                  pl["resumen_pre_post"], pl["diagnostico"], pl["n_filas"])
    for clave in ("solo_confiables", "mas_de_5_casos", "sin_covid", "sin_2024T4",
                  "ponderado_empleo"):
        rm = bateria.get(clave)
        if rm and "error" not in rm:
            _fila(rm["etiqueta"] if "etiqueta" in rm else
                  f"ponderado por {rm.get('col_peso', 'empleo_ponderado')}",
                  f"{rm['n_filas']} filas / {rm.get('n_ocupaciones', 'n/d')} ocupaciones",
                  rm["resumen_pre_post"], rm["diagnostico"], rm["n_filas"])
    return pd.DataFrame(filas)
