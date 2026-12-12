#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
05_estimaciones.py - Etapa 5: event study (DiD continuo) y bateria de robustez del panel.

Que invoca (todo en su ubicacion actual, sin copiar ni editar)
-------------------------------------------------------------
  1. `avances/VID-24/correr_vid24.py`      (ticket VID-24) event study / DiD continuo con
     efectos fijos de ocupacion y trimestre, errores clusterizados por ocupacion, estimado dos
     veces (within de PanelOLS y dummies explicitas de statsmodels) para contrastar.
  2. `avances/VID-25/construir_flag_publico.py` (ticket VID-25) insumo auxiliar: tasa ponderada
     de empleo asalariado en el sector publico por celda (PP04A), que la robustez publico vs
     privado necesita y el panel de VID-23 no trae.
  3. `avances/VID-25/correr_vid25.py`      (ticket VID-25) robustez: pre-trends (ventana
     2018Q1-2022Q3), publico vs privado, Skill x tiempo, formal vs informal, placebo con fecha
     falsa, solo confiables, sin COVID, sin 2024_T4, ponderado por empleo, mas de 5 casos.

Las tres aceptan argumentos, asi que esta etapa no necesita aislamiento: le pasa el panel de la
etapa 04 con `--panel` y los productos caen donde los scripts los declaran
(`~/tesis-agentes/VID-24/salidas/`), la misma carpeta que en la ola 1. De ahi se copian al
directorio de corrida para que el reporte quede autocontenido. El pipeline NO toca
`eph/salidas/` ni `data/`.

Salidas
-------
    run/05_estimaciones/betas_<variable>.csv            betas por trimestre relativo con EE, t, p, IC
    run/05_estimaciones/tabla_capitulo5.csv             betas agrupados pre/post (capitulo 5)
    run/05_estimaciones/robustez_tabla_compacta.csv     una fila por especificacion x variable
    run/05_estimaciones/numeros_clave_vid24.json, numeros_clave_vid25.json
    run/05_estimaciones/parrafo_interpretativo.md       parrafo en espanol para el capitulo 6
    run/05_estimaciones/fig_event_study_*.pdf, fig_robustez_*.pdf
    run/05_estimaciones/atenuacion_aplicada_por_la_etapa_05.csv       atenuacion de la matriz activa
    run/05_estimaciones/betas_capitulo5_corregidos_por_atenuacion.csv betas corregidos (1/lambda)
    run/05_estimaciones/reporte.json, log.txt

Uso
---
    .venv/bin/python pipeline/05_estimaciones.py [--panel RUTA] [--sin-flag-publico] [--dry-run]

Decision metodologica (VID-24 / VID-25)
---------------------------------------
Especificacion principal: Y_{o,t} = suma_k beta_k (C-AIOE_o x 1[t=k]) + delta_o + theta_t +
eps, con k = 0 en 2022Q4 (lanzamiento de ChatGPT) y k = -1 (2022Q3) como base. La lectura esta
fijada de antemano: un beta ~0 se reporta como hallazgo consistente con Kauhanen y Rouvinen
(2025), no como falla del modelo, y los coeficientes se leen como correlacion condicional
sobre exposicion tecnica ex-ante, nunca como efecto causal identificado. El contraste within
vs dummies (diferencia maxima ~1e-14) es la verificacion de que la absorcion de efectos fijos
no cambia el resultado. Los betas deben leerse con la correccion por atenuacion del crosswalk:
el factor 1/lambda_total NO es fijo, depende de la matriz de la corrida (1,305884 con la de una
onda, 1,287869 con la de dos) y esta etapa lo lee del bootstrap de la especificacion activa
(etapa 03 o 03bis) y deja los betas corregidos en su directorio.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _comun as C  # noqa: E402
import _matriz as M  # noqa: E402

ETAPA = C.Etapa("05", "estimaciones", "Event study y robustez del panel", ticket="VID-24 / VID-25")

SALIDAS_VID24 = C.RAIZ / "VID-24" / "salidas"
SALIDAS_VID25 = C.RAIZ / "VID-24" / "salidas"   # VID-25 escribe en la carpeta de VID-24
PRODUCTOS = [
    "tabla_capitulo5.csv",
    "numeros_clave_vid24.json",
    "betas_ln_empleo.csv",
    "betas_salario_horario_real.csv",
    "betas_tasa_informalidad.csv",
    "robustez_tabla_compacta.csv",
    "numeros_clave_vid25.json",
    "parrafo_interpretativo.md",
    "tasa_sector_publico_por_ocupacion.parquet",
]


def ondas_del_sustrato() -> list:
    """Lista de ondas del sustrato parquet: es el universo con el que se construyen los auxiliares."""
    return sorted({p.name.split("_individual")[0] for p in C.PARQUET.glob("*_individual.parquet")})


def filas_distintas_compacta(nueva: Path, referencia: Path) -> list:
    """Filas de robustez_tabla_compacta.csv que difieren, identificadas por (variable, especificacion)."""
    import pandas as pd

    if not (Path(nueva).is_file() and Path(referencia).is_file()):
        return []
    a = C.leer_csv_proyecto(nueva)
    b = C.leer_csv_proyecto(referencia)
    claves = ["variable", "especificacion"]
    if not all(k in a.columns for k in claves) or not all(k in b.columns for k in claves):
        return []
    m = a.merge(b, on=claves, suffixes=("_nuevo", "_ref"), how="outer", indicator=True)
    salida = []
    for _, r in m.iterrows():
        if r["_merge"] != "both":
            salida.append([str(r["variable"]), str(r["especificacion"]), "_merge", str(r["_merge"])])
            continue
        for c in [c for c in a.columns if c not in claves]:
            vn = C.a_numero(pd.Series([r.get(f"{c}_nuevo")])).iloc[0]
            vr = C.a_numero(pd.Series([r.get(f"{c}_ref")])).iloc[0]
            if pd.notna(vn) and pd.notna(vr) and abs(float(vn) - float(vr)) > 1e-9:
                salida.append([str(r["variable"]), str(r["especificacion"]), c,
                               float(vn) - float(vr)])
                break
            if pd.isna(vn) and pd.isna(vr) is False:
                salida.append([str(r["variable"]), str(r["especificacion"]), c, None])
                break
    return salida


def numeros_event_study(etapa: C.Etapa, ruta: Path) -> None:
    """Betas post promedio y p-valores por variable, desde el JSON de VID-24."""
    if not Path(ruta).is_file():
        etapa.avisar(f"no se genero {ruta.name}")
        return
    d = json.loads(Path(ruta).read_text(encoding="utf-8"))
    etapa.numeros["modo"] = d.get("modo")
    etapa.numeros["filas_panel_usado"] = d.get("n_filas_panel")
    etapa.numeros["ocupaciones_panel_usado"] = d.get("n_ocupaciones")
    etapa.numeros["trimestres_panel_usado"] = d.get("n_trimestres")
    etapa.numeros["cobertura_empleo_caioe"] = d.get("cobertura_empleo_caioe")
    etapa.numeros["panel_usado"] = d.get("ruta_panel")
    resumen = {}
    dif_max = 0.0
    for var, v in (d.get("variables") or {}).items():
        resumen[var] = {
            "beta_post_promedio": v.get("beta_post_promedio"),
            "ee_post_promedio": v.get("ee_post_promedio"),
            "p_post_promedio": v.get("p_post_promedio"),
            "wald_post_p": v.get("wald_post_p"),
            "pre_tendencia": v.get("pre_tendencia"),
            "n_celdas": v.get("n_filas"),
        }
        if isinstance(v.get("dif_max_within_vs_dummies"), (int, float)):
            dif_max = max(dif_max, float(v["dif_max_within_vs_dummies"]))
    etapa.numeros["event_study_por_variable"] = resumen
    etapa.numeros["dif_max_within_vs_dummies"] = dif_max
    etapa.log(f"  variables estimadas: {len(resumen)}")
    for var, v in resumen.items():
        etapa.log(f"    {var}: beta post {v['beta_post_promedio']:+.5f} "
                  f"(EE {v['ee_post_promedio']:.5f}, p {v['p_post_promedio']:.3f})"
                  if v.get("beta_post_promedio") is not None else f"    {var}: sin betas")


def numeros_robustez(etapa: C.Etapa, ruta: Path) -> None:
    """Estructura de la bateria de robustez: variables y bloques corridos."""
    if not Path(ruta).is_file():
        etapa.avisar(f"no se genero {ruta.name}")
        return
    d = json.loads(Path(ruta).read_text(encoding="utf-8"))
    variables = d.get("variables") or {}
    etapa.numeros["robustez_variables"] = list(variables)
    etapa.numeros["robustez_variables_faltantes"] = d.get("faltantes")
    if variables:
        primera = next(iter(variables.values()))
        etapa.numeros["robustez_bloques"] = sorted(primera) if isinstance(primera, dict) else None


def factor_y_corregidos(etapa: C.Etapa, at: dict, factor: float) -> list:
    """Deja en el directorio de la etapa la atenuacion aplicada y los betas corregidos.

    El factor de atenuacion por error de medicion del tratamiento NO es una constante del
    pipeline: depende de la matriz de correspondencia activa (1,305884 con la de una onda,
    1,287869 con la de dos). Esta etapa lo lee del bootstrap de la especificacion activa
    (`_matriz.factor_atenuacion`) y con el corrige los betas del capitulo 5, que es la escala en
    la que se leen los coeficientes ("el efecto es chico" no se puede escribir sin esto).
    """
    import pandas as pd

    escritos = []

    # 1) la tabla de atenuacion que se aplico, con su procedencia
    origen = Path(at["fuente"])
    if origen.is_file():
        tabla = C.leer_csv_proyecto(origen)
        tabla = tabla[tabla["componente"].astype(str).str.strip().isin(
            ["var_entre_CNO_senal", "var_dentro_CNO_heterogeneidad_CIUO",
             "var_bootstrap_error_muestreo", "var_total", "var_todo", "lambda_bootstrap",
             "lambda_mapping", "lambda_total", "atenuacion_coef_bootstrap",
             "atenuacion_coef_mapping", "atenuacion_coef_total"])]
        tabla["especificacion_matriz"] = at["especificacion"]
        tabla["origen_en_esta_corrida"] = at["origen"]
        destino = etapa.directorio / "atenuacion_aplicada_por_la_etapa_05.csv"
        tabla.drop(columns=[c for c in ("nota",) if c in tabla.columns]).to_csv(
            destino, index=False, sep=";", decimal=",")
        escritos.append(destino)

    # 2) los betas del capitulo 5 corregidos por atenuacion (coeficiente e intervalo escalan
    #    por 1/lambda; el estadistico t y el p-valor no cambian porque tambien escala el EE)
    base = SALIDAS_VID24 / "tabla_capitulo5.csv"
    if base.is_file():
        t = C.leer_csv_proyecto(base)
        beta_raw = C.a_numero(t["beta_promedio"])
        out = t[["variable", "etiqueta_variable", "bloque", "beta_promedio", "error_estandar",
                 "t", "p_valor", "ic_95_inf", "ic_95_sup", "n_filas"]].copy()
        for col in ("beta_promedio", "error_estandar", "ic_95_inf", "ic_95_sup"):
            out[f"{col}_corregido"] = C.a_numero(t[col]) * factor
        out["factor_atenuacion"] = factor
        out["especificacion_matriz"] = at["especificacion"]
        destino = etapa.directorio / "betas_capitulo5_corregidos_por_atenuacion.csv"
        out.to_csv(destino, index=False, sep=";", decimal=",")
        escritos.append(destino)
        ejemplo = out[out["variable"].astype(str) == "ln_empleo"]
        if len(ejemplo):
            fila = ejemplo.iloc[-1]
            etapa.log(f"  betas corregidos: {fila['variable']} {fila['bloque']} "
                      f"{float(fila['beta_promedio_corregido']):+.6f} "
                      f"(sin corregir {float(beta_raw.loc[ejemplo.index[-1]]):+.6f}, "
                      f"factor {factor:.7f})")

    for d in escritos:
        etapa.producto(d)
    return [str(Path(d).name) for d in escritos]


def main() -> int:
    ap = ETAPA.argumentos("event study y robustez del panel de ocupaciones")
    ap.add_argument("--panel", default=None,
                    help="panel a estimar (default: el que produce la etapa 04)")
    ap.add_argument("--sin-flag-publico", action="store_true",
                    help="no reconstruir el flag de sector publico (usa el de la ola 1)")
    args = ap.parse_args()
    ETAPA.usar(args)
    ETAPA.log(f"  especificacion de la matriz: {M.TITULOS[M.ESPECIFICACION]}")
    ETAPA.numeros["especificacion_matriz"] = M.ESPECIFICACION
    ETAPA.numeros["matriz_activa"] = M.resumen()
    if M.es_dos_ondas():
        M.exigir_insumos()

    for clave in ("vid24_correr", "vid25_correr", "vid25_flag_publico"):
        C.exigir(C.SCRIPTS_OLA1[clave], f"script de {clave}")

    panel_etapa04 = ETAPA.run_dir / "04_panel" / "panel_ocupacion_trimestre.parquet"
    panel = Path(args.panel) if args.panel else (
        panel_etapa04 if panel_etapa04.is_file() else C.PANEL_VID23)
    if not panel.is_file():
        raise SystemExit(
            f"no hay panel para estimar: ni {panel_etapa04} ni {C.PANEL_VID23}.\n"
            f"  -> correr la etapa 04 (o pasar --panel RUTA)."
        )
    ETAPA.numeros["panel_de_entrada"] = str(panel)
    ETAPA.log(f"  panel de entrada: {panel} ({C.filas(panel)} filas)")
    if panel == C.PANEL_VID23:
        ETAPA.nota("se usa el panel de VID-23 de la ola 1 porque la etapa 04 no dejo el suyo")

    if ETAPA.dry_run:
        ETAPA.planear(f"correria {C.SCRIPTS_OLA1['vid24_correr']} --panel {panel}")
        if not args.sin_flag_publico:
            ETAPA.planear(f"correria {C.SCRIPTS_OLA1['vid25_flag_publico']}")
        ETAPA.planear(f"correria {C.SCRIPTS_OLA1['vid25_correr']} --panel {panel}")
        ETAPA.planear("cotejaria betas y CSVs contra avances/VID-24 y avances/VID-25")
        return ETAPA.terminar("SIMULADO")

    ETAPA.bloque("1. EVENT STUDY (VID-24)")
    script24 = C.SCRIPTS_OLA1["vid24_correr"]
    ETAPA.correr([C.PYTHON, script24, "--panel", panel], cwd=script24.parent,
                 descripcion="vid24 correr_vid24.py")

    ETAPA.bloque("2. INSUMO AUXILIAR DE LA ROBUSTEZ (VID-25: sector publico)")
    script_flag = C.SCRIPTS_OLA1["vid25_flag_publico"]
    if args.sin_flag_publico:
        ETAPA.nota("--sin-flag-publico: se usa el flag de sector publico que ya exista")
    else:
        ETAPA.correr([C.PYTHON, script_flag], cwd=script_flag.parent,
                     descripcion="vid25 construir_flag_publico.py", tolerar_error=True)
    # El auxiliar se reconstruye recorriendo TODO el sustrato parquet (es el criterio del propio
    # script: `glob` de *_individual.parquet). Queda registrado con que ondas se construyo, para
    # que una diferencia de numeros sea atribuible y no misteriosa.
    ETAPA.procedencia(
        SALIDAS_VID24 / "tasa_sector_publico_por_ocupacion.parquet", ondas_del_sustrato(),
        "glob de *_individual.parquet en _datos/parquet (criterio de construir_flag_publico.py)",
        "el auxiliar no lleva la lista adentro porque el script es de la ola 1 y el pipeline no "
        "lo edita: la constancia queda en este JSON y en el reporte de la etapa")

    ETAPA.bloque("3. ROBUSTEZ (VID-25)")
    script25 = C.SCRIPTS_OLA1["vid25_correr"]
    ETAPA.correr([C.PYTHON, script25, "--panel", panel], cwd=script25.parent,
                 descripcion="vid25 correr_vid25.py",
                 env={"PYTHONPATH": f"{C.SCRIPTS_OLA1['vid24_correr'].parent}"
                                    f":{script25.parent}"})

    ETAPA.bloque("4. PRODUCTOS Y NUMEROS")
    for nombre in PRODUCTOS:
        ETAPA.producto(SALIDAS_VID24 / nombre)
    figuras = sorted(SALIDAS_VID24.glob("fig_event_study_*.pdf")) + \
        sorted(SALIDAS_VID25.glob("fig_robustez_*.pdf"))
    ETAPA.numeros["figuras_event_study_y_robustez"] = len(figuras)
    numeros_event_study(ETAPA, SALIDAS_VID24 / "numeros_clave_vid24.json")
    numeros_robustez(ETAPA, SALIDAS_VID24 / "numeros_clave_vid25.json")

    # ---- cambio de insumo: el flag de sector publico se reconstruyo sobre otro sustrato?
    ruta_flag_nuevo = SALIDAS_VID24 / "tasa_sector_publico_por_ocupacion.parquet"
    ruta_flag_ola1 = C.AVANCES / "VID-25" / "salidas" / "tasa_sector_publico_por_ocupacion.csv"
    n_nuevo = C.filas(ruta_flag_nuevo) if ruta_flag_nuevo.is_file() else None
    n_ref = C.filas(ruta_flag_ola1) if ruta_flag_ola1.is_file() else None
    insumo_cambio = bool(n_nuevo and n_ref and n_nuevo != n_ref)
    ETAPA.numeros["filas_flag_sector_publico"] = n_nuevo
    ETAPA.numeros["filas_flag_sector_publico_ola_1"] = n_ref
    ETAPA.numeros["insumo_flag_publico_cambio"] = insumo_cambio

    # ---- factor de atenuacion de la matriz de ESTA corrida
    ETAPA.bloque("5. FACTOR DE ATENUACION DE LA MATRIZ ACTIVA")
    at = M.factor_atenuacion(ETAPA.run_dir)
    f = float(at["factor_atenuacion"])
    ETAPA.numeros["factor_atenuacion"] = f
    ETAPA.numeros["lambda_total"] = at["lambda_total"]
    ETAPA.numeros["factor_atenuacion_fuente"] = at["fuente"]
    ETAPA.numeros["factor_atenuacion_origen"] = at["origen"]
    ETAPA.numeros["factor_atenuacion_documentado"] = at["documentado_factor_atenuacion"]
    ETAPA.numeros["factor_atenuacion_coincide_con_documentado"] = at["coincide_con_documentado"]
    ETAPA.numeros["factor_atenuacion_productos"] = factor_y_corregidos(ETAPA, at, f)
    ETAPA.log(f"  factor de atenuacion (1/lambda_total) de la especificacion "
              f"{at['especificacion']}: {f:.7f} (lambda_total {at['lambda_total']:.7f})")
    ETAPA.log(f"  fuente: {at['fuente']} ({at['origen']})")
    if not at["coincide_con_documentado"]:
        ETAPA.avisar(f"el factor de atenuacion {f:.7f} no coincide con el documentado "
                     f"{at['documentado_factor_atenuacion']:.7f} para la especificacion "
                     f"{at['especificacion']}: revisar antes de usarlo para corregir betas")
    else:
        ETAPA.log(f"  coincide con el factor documentado de la especificacion "
                  f"({at['documentado_factor_atenuacion']:.7f})")

    ETAPA.bloque("6. COTEJO CON LOS PRODUCTOS DE LA OLA 1")
    for nombre in PRODUCTOS:
        referencia = (C.AVANCES / "VID-25" / "salidas" / nombre
                      if nombre.startswith(("robustez", "numeros_clave_vid25", "parrafo"))
                      else C.AVANCES / "VID-24" / "salidas" / nombre)
        nuevo = SALIDAS_VID24 / nombre
        if nombre.endswith(".json"):
            reg = C.comparar_json_numerico(nuevo, referencia, nombre)
            ETAPA.comparaciones.append(reg)
            campos = list(reg.get("campos", []))
            reg["campos_con_diferencias"] = campos
            if reg["estado"] == "difiere":
                explicado = insumo_cambio and campos and all(
                    ("publico_privado" in c or "composicion_sector" in c) for c in campos)
                reg["atribucion"] = "cambio_de_insumo" if explicado else "sin_explicacion"
                if explicado:
                    ETAPA.advertir(
                        f"{nombre}: {reg['campos_distintos']} campo(s) difieren de la ola 1 "
                        f"y TODOS estan en el bloque publico/privado ("
                        f"{sorted({c.split('.')[2] for c in campos if len(c.split('.')) > 2})}); "
                        f"el flag de sector publico se reconstruyo sobre {n_nuevo} filas de "
                        f"celda-onda contra {n_ref} de la ola 1 (sustrato con 2016-2017). "
                        f"Diferencia atribuida al insumo, no al modelo. Campos: {campos[:6]}")
                else:
                    if M.es_dos_ondas():
                        ETAPA.advertir(
                            f"{nombre}: {reg['campos_distintos']} campo(s) numericos distintos "
                            f"de la ola 1 ({campos[:6]}): esperado, la corrida usa la matriz de "
                            f"dos ondas (443 codigos CNO) en lugar de la de 2015 T2 (394). "
                            f"Diferencia atribuida al cambio de insumo")
                    else:
                        ETAPA.avisar(f"{nombre}: {reg['campos_distintos']} campo(s) numericos "
                                     f"distintos de la ola 1 SIN causa atribuible al cambio de "
                                     f"insumo: {campos[:6]}")
        elif nombre == "robustez_tabla_compacta.csv":
            filas_dif = filas_distintas_compacta(nuevo, referencia)
            reg = {"etiqueta": nombre, "estado": "identico" if not filas_dif else "difiere",
                   "filas_nuevo": C.filas(nuevo), "filas_referencia": C.filas(referencia),
                   "filas_con_diferencias": filas_dif[:20], "n_filas_con_diferencias": len(filas_dif)}
            ETAPA.comparaciones.append(reg)
            solo_sector = filas_dif and all(
                any(k in str(f[1]).lower() for k in ("publico", "privado", "sin clasificar"))
                for f in filas_dif)
            reg["atribucion"] = ("cambio_de_insumo" if (insumo_cambio and solo_sector)
                                 else "sin_explicacion")
            if not filas_dif:
                ETAPA.log(f"    cotejo {nombre}: identico fila por fila")
            elif insumo_cambio and solo_sector:
                ETAPA.advertir(f"{nombre}: {len(filas_dif)} fila(s) difieren de la ola 1 y todas "
                               f"son las especificaciones de sector publico/privado "
                               f"({sorted({f[1] for f in filas_dif})}), consistente con el flag "
                               f"reconstruido sobre un sustrato mayor. Diferencia atribuida al "
                               f"insumo, no al modelo")
            else:
                if M.es_dos_ondas():
                    ETAPA.advertir(
                        f"{nombre}: {len(filas_dif)} fila(s) difieren de la ola 1 "
                        f"({filas_dif[:5]}): esperado, la corrida usa la matriz de dos ondas "
                        f"(443 codigos CNO) en lugar de la de 2015 T2 (394). Diferencia "
                        f"atribuida al cambio de insumo")
                else:
                    ETAPA.avisar(f"{nombre}: {len(filas_dif)} fila(s) difieren de la ola 1 fuera "
                                 f"del bloque de sector publico: {filas_dif[:5]}")
        else:
            reg = ETAPA.comparar(nombre, nuevo, referencia)
            if reg["estado"] == "difiere":
                if M.es_dos_ondas():
                    ETAPA.advertir(
                        f"{nombre}: difiere de la ola 1: esperado, la corrida usa la matriz de "
                        f"dos ondas (443 codigos CNO) en lugar de la de 2015 T2 (394). "
                        f"Diferencia atribuida al cambio de insumo")
                else:
                    ETAPA.avisar(f"{nombre}: difiere de la ola 1 (misma especificacion y mismo "
                                 f"panel: deberia coincidir)")

    ETAPA.bloque("7. COPIA DE CORTESIA AL DIRECTORIO DE CORRIDA")
    copiados = C.copiar_productos([SALIDAS_VID24 / n for n in PRODUCTOS], ETAPA.directorio)
    ETAPA.numeros["archivos_copiados_a_la_corrida"] = len(copiados)

    identicos = sum(1 for c in ETAPA.comparaciones if c["estado"] == "identico")
    ETAPA.numeros["cotejos_identicos"] = identicos
    ETAPA.numeros["cotejos_que_difieren"] = sum(1 for c in ETAPA.comparaciones
                                                if c["estado"] == "difiere")
    ETAPA.numeros["cotejos_atribuidos_al_insumo"] = sum(
        1 for c in ETAPA.comparaciones if c.get("atribucion") == "cambio_de_insumo")
    ETAPA.log(f"  cotejos: {identicos} identicos, {ETAPA.numeros['cotejos_que_difieren']} con "
              f"diferencias ({ETAPA.numeros['cotejos_atribuidos_al_insumo']} atribuidas al "
              f"cambio de insumo)")
    if ETAPA.advertencias:
        ETAPA.log(f"  {len(ETAPA.advertencias)} advertencia(s) documentada(s): no cambian el "
                  f"estado de la etapa")
    return ETAPA.terminar()


if __name__ == "__main__":
    sys.exit(main())
