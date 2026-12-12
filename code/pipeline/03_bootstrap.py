#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
03_bootstrap.py - Etapa 3: incertidumbre del crosswalk (bootstrap por conglomerados).

Que invoca
----------
`avances/VID-13/bootstrap_crosswalk_VID13.py` (ticket VID-13) tal como esta en disco. Es el
unico script de la ola 1 que ya acepta una carpeta de destino como primer argumento, asi que
la etapa se lo pasa: el script escribe sus 7 productos ahi y no toca `eph/salidas/`.

Como se aisla: subproceso con la carpeta de destino en el argumento 1. No se edita nada.

Que hace el script (y por lo tanto la etapa)
-------------------------------------------
Reconstruye la matriz CNO x CIUO de la Parte 1 del notebook y le agrega error de medicion con
cuatro rutinas sobre el mismo universo (ocupados 2015_T2 con doble codificacion, 24.354 casos,
14.881 hogares, 32 aglomerados): R1 bootstrap por conglomerado (hogar, principal, 2.000
replicas), R2 estratificado por aglomerado, R3 iid a nivel persona (efecto de diseno) y
R4 particion en dos mitades por hogar (200 particiones, correccion de Spearman-Brown).
Semilla unica 20260913.

Salidas
-------
    run/03_bootstrap/bootstrap_matriz_CNO_CIUO_IC.csv      IC por probabilidad CNO x CIUO
    run/03_bootstrap/bootstrap_caioe_IC_por_CNO.csv        IC por score (AIOE, theta, C-AIOE)
    run/03_bootstrap/bootstrap_atenuacion_VID13.csv        varianza por fuente y atenuacion
    run/03_bootstrap/bootstrap_shares_distribucion_IC.csv  IC de los shares p40/p80
    run/03_bootstrap/bootstrap_split_half.csv              confiabilidad split-half
    run/03_bootstrap/bootstrap_anchos_IC_por_rutina.csv    anchos de IC por rutina
    run/03_bootstrap/bootstrap_resumen_VID13.json          numeros clave
    run/03_bootstrap/reporte.json, log.txt

Uso
---
    .venv/bin/python pipeline/03_bootstrap.py [--destino RUTA] [--dry-run]

Decision metodologica (VID-13)
------------------------------
Antes de interpretar cualquier coeficiente de la Seccion 5 hay que poder distinguir "no hay
efecto" de "el tratamiento esta aplastado por error de medicion". El bootstrap por hogar
(CODUSU es el conglomerado natural de la EPH) pone IC sobre cada probabilidad y sobre cada
score; el split-half da una confiabilidad por un metodo independiente del bootstrap. La
atenuacion por mapeo estimada (lambda_mapping ~0,77) es la primera cota para corregir los
betas de la Seccion 5.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _comun as C  # noqa: E402

ETAPA = C.Etapa("03", "bootstrap", "Incertidumbre del crosswalk (bootstrap por conglomerados)",
                ticket="VID-13", pesada=True)

PRODUCTOS = [
    "bootstrap_matriz_CNO_CIUO_IC.csv",
    "bootstrap_caioe_IC_por_CNO.csv",
    "bootstrap_atenuacion_VID13.csv",
    "bootstrap_shares_distribucion_IC.csv",
    "bootstrap_split_half.csv",
    "bootstrap_anchos_IC_por_rutina.csv",
    "bootstrap_resumen_VID13.json",
]


def numeros_del_resumen(etapa: C.Etapa, ruta: Path) -> None:
    """Lee los numeros clave del JSON que escribe el bootstrap (no del log en texto)."""
    if not Path(ruta).is_file():
        etapa.avisar(f"no se genero {ruta.name}: no hay numeros para reportar")
        return
    d = json.loads(Path(ruta).read_text(encoding="utf-8"))
    u, ce, cn, at = (d.get("universo", {}), d.get("celdas", {}), d.get("cno", {}),
                     d.get("atenuacion", {}))
    n = etapa.numeros
    n["semilla"] = d.get("semilla")
    n["replicas"] = d.get("replicas")
    n["ocupados_2015T2"] = u.get("ocupados_2015T2_con_CNO_y_CIUO")
    n["hogares_cluster"] = u.get("hogares_cluster")
    n["aglomerados"] = u.get("aglomerados")
    n["codigos_validados"] = u.get("codigos_validados")
    n["codigos_confiables"] = u.get("codigos_confiables")
    n["celdas_matriz_base"] = u.get("celdas_matriz_base")
    n["ancho_ic_medio_celdas"] = ce.get("ancho_ic_medio_conglomerado")
    n["ancho_ic_mediano_celdas"] = ce.get("ancho_ic_mediano_conglomerado")
    n["sd_media_conglomerado"] = ce.get("sd_media_conglomerado")
    n["sd_media_iid"] = ce.get("sd_media_iid")
    n["ancho_ic_medio_caioe"] = cn.get("ancho_ic_medio_caioe")
    n["ancho_ic_mediano_caioe"] = cn.get("ancho_ic_mediano_caioe")
    n["ancho_ic_medio_aioe"] = cn.get("ancho_ic_medio_aioe")
    n["var_entre"] = at.get("var_entre")
    n["var_dentro"] = at.get("var_dentro")
    n["pct_var_dentro"] = at.get("pct_var_dentro")
    n["lambda_mapping"] = at.get("lambda_mapping")
    n["atenuacion_coef_mapping"] = at.get("atenuacion_coef_mapping")
    n["tiempo_total_s_segun_script"] = d.get("tiempo_total_s")
    etapa.log(f"  universo: {n['ocupados_2015T2']} ocupados, {n['hogares_cluster']} hogares, "
              f"{n['codigos_validados']} CNO validados")
    etapa.log(f"  atenuacion por mapeo: lambda={n['lambda_mapping']:.4f} "
              f"(factor de correccion {n['atenuacion_coef_mapping']:.4f})")
    etapa.log(f"  ancho medio de IC: celdas {n['ancho_ic_medio_celdas']:.4f} | "
              f"C-AIOE {n['ancho_ic_medio_caioe']:.4f}")


def main() -> int:
    ap = ETAPA.argumentos("bootstrap por conglomerados de la matriz CNO x CIUO")
    ap.add_argument("--destino", default=None,
                    help="carpeta de salida del bootstrap (default: la de esta etapa)")
    args = ap.parse_args()
    ETAPA.usar(args)

    script = C.SCRIPTS_OLA1["vid13_bootstrap"]
    C.exigir(script, "script de VID-13 (bootstrap del crosswalk)")
    destino = Path(args.destino) if args.destino else ETAPA.directorio
    destino.mkdir(parents=True, exist_ok=True)

    ETAPA.bloque("1. SCRIPT INVOCADO")
    ETAPA.log(f"  script: {script}")
    ETAPA.log(f"  carpeta de destino (argumento 1 del script): {destino}")

    if ETAPA.dry_run:
        ETAPA.planear(f"correria {C.PYTHON} {script} {destino}")
        ETAPA.planear("cotejaria los 7 productos contra eph/salidas y avances/VID-13")
        return ETAPA.terminar("SIMULADO")

    ETAPA.bloque("2. CORRIDA (2.000 replicas por rutina)")
    ETAPA.correr([C.PYTHON, script, destino], cwd=script.parent,
                 descripcion="vid13 bootstrap_crosswalk_VID13.py")

    ETAPA.bloque("3. PRODUCTOS Y NUMEROS")
    for nombre in PRODUCTOS:
        ETAPA.producto(destino / nombre)
    numeros_del_resumen(ETAPA, destino / "bootstrap_resumen_VID13.json")

    ETAPA.bloque("4. COTEJO CON LA OLA 1")
    # Cotejo por contenido, no por sha: los productos del bootstrap son deterministicos con la
    # misma semilla, asi que cualquier diferencia de valor es senal (no ruido de formato).
    CLAVES = {
        "bootstrap_matriz_CNO_CIUO_IC.csv": (
            ["pp04d_cod", "pp04d_ciuo"],
            ["prob_base", "prob_sd_cl", "prob_lo_cl", "prob_hi_cl", "ancho_ic_cl",
             "prob_sd_agl", "prob_sd_pers", "prob_sd_split", "prop_nonzero_cl", "aioe_all",
             "c_aioe"]),
        "bootstrap_caioe_IC_por_CNO.csv": (
            ["pp04d_cod"],
            ["c_aioe_final", "c_aioe_sd_cl", "c_aioe_lo_cl", "c_aioe_hi_cl", "ancho_ic_caioe_cl",
             "aioe_final", "aioe_lo_cl", "aioe_hi_cl", "theta_final", "retencion", "n_rep_cl"]),
        "bootstrap_atenuacion_VID13.csv": (["componente"], ["valor"]),
        "bootstrap_shares_distribucion_IC.csv": (
            ["muestra", "variante", "indicador"],
            ["punto", "punto_medio_replicas", "sd_boot", "ic_lo", "ic_hi", "ancho_ic"]),
        "bootstrap_anchos_IC_por_rutina.csv": (
            ["rutina"], ["ancho_medio", "ancho_mediano", "ancho_p90", "ancho_max"]),
    }
    for nombre in PRODUCTOS:
        nuevo, referencia = destino / nombre, C.SALIDAS_PROYECTO / nombre
        if nombre.endswith(".json"):
            reg = C.comparar_json_numerico(nuevo, referencia, nombre)
        elif nombre in CLAVES:
            claves, columnas = CLAVES[nombre]
            reg = C.comparar_tabla(nuevo, referencia, claves=claves, columnas=columnas,
                                   etiqueta=nombre)
        else:
            reg = C.comparar_numerico_por_orden(nuevo, referencia, nombre)
        ETAPA.comparaciones.append(reg)
        ETAPA.log(f"    cotejo {nombre} vs eph/salidas: {reg['estado']} "
                  f"(max dif {reg.get('max_dif')})")
        if reg["estado"] in ("difiere_en_valores", "difiere_en_filas", "difiere_en_forma"):
            ETAPA.avisar(f"{nombre}: {reg['estado']} contra la ola 1 con la misma semilla "
                         f"(max dif {reg.get('max_dif')}): revisar antes de dar los IC "
                         f"por definitivos")
    reg = C.comparar_json_numerico(destino / "bootstrap_resumen_VID13.json",
                                  C.AVANCES / "VID-13" / "bootstrap_resumen_VID13.json", "avances/VID-13",
                                  ignorar=("tiempo_total_s",))
    ETAPA.comparaciones.append(reg)
    ETAPA.numeros["cotejo_avances_VID13"] = reg["estado"]
    if reg["estado"] == "difiere":
        ETAPA.avisar(f"{reg['campos_distintos']} campo(s) del resumen difieren de avances/VID-13: "
                     f"{[d['campo'] for d in reg['diferencias'][:5]]}")
    n_iguales = sum(1 for c in ETAPA.comparaciones if c["estado"] == "identico")
    ETAPA.numeros["productos_que_difieren"] = [c["etiqueta"] for c in ETAPA.comparaciones
                                              if c["estado"] not in ("identico",)]
    ETAPA.numeros["productos_identicos_a_la_ola_1"] = n_iguales
    ETAPA.log(f"  cotejo: {n_iguales}/{len(ETAPA.comparaciones)} productos identicos a la ola 1")
    return ETAPA.terminar()


if __name__ == "__main__":
    sys.exit(main())
