#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
03bis_bootstrap_dos_ondas.py - Etapa 3bis: incertidumbre de la matriz de DOS ondas (VID-68).

Para que existe
---------------
La etapa 03 mide la incertidumbre de la matriz de correspondencia estimada con la onda 2015 T2
(un crosswalk de 394 codigos CNO) y por eso `run_all.sh` la saltea cuando la corrida usa
`TESIS_MATRIZ=dos_ondas`. Con esa especificacion la matriz viene de VID-36 / VID-64 (2015 T1 +
T2, universo validado de 443 codigos) y su error de medicion es otro: hay que medirlo, no
heredar el de la matriz vieja. Esta etapa corre ese bootstrap.

Que invoca (desde donde vive, sin copiar ni editar)
---------------------------------------------------
`avances/VID-68/bootstrap_dos_ondas/03bis_bootstrap_dos_ondas.py` (ticket VID-68): replica la
maquinaria de estimacion y de bootstrap de VID-13 sobre las dos ondas de 2015 enlazadas
(cluster = hogar), con el MISMO diseno de remuestreo y la MISMA semilla 20260913, y corre las
dos versiones con el mismo codigo: `una_onda` (control, crosswalk del notebook) y `dos_ondas`
(principal, universo validado). B = 2.000 replicas por conglomerado + 200 particiones en
mitades. Descompone la varianza del C-AIOE entre codigos CNO en tres terminos:

    senal           varianza entre codigos CNO del C-AIOE (ponderada por empleo)
    heterogeneidad  E[var dentro del CNO] al colapsar CIUO a promedio de CNO (determinista)
    muestreo        E[var bootstrap por hogar del C-AIOE] (se reduce como 1/n)

y de ahi salen los lambda y los factores 1/lambda, entre ellos el factor total de atenuacion
que le corresponde a la matriz de dos ondas (1,287869 contra 1,305884 de la de una onda).

Como se aisla
-------------
El script tiene el codigo a nivel de modulo y un destino fijo (la carpeta de avances/VID-68),
asi que `_aislamiento.py` no alcanza: se lo corre con `_sandbox.py`, que redirige EN MEMORIA las
escrituras (CSV, JSON, log y los .npy intermedios que el script deja en /home/lucas/temp) hacia
el directorio de corrida. El archivo original no se toca: la sustitucion vive solo en el proceso
del pipeline y queda impresa en el log.

Salidas (todas dentro de `$TESIS_RUN/03bis_bootstrap_dos_ondas/`)
-----------------------------------------------------------------
    bootstrap_dos_ondas_celdas_una_onda.csv              IC por celda CNO x CIUO (control)
    bootstrap_dos_ondas_celdas_dos_ondas.csv             IC por celda CNO x CIUO (principal)
    bootstrap_dos_ondas_cno_una_onda.csv                 C-AIOE, varianza interna y bootstrap por CNO
    bootstrap_dos_ondas_cno_dos_ondas.csv                idem para el universo validado
    bootstrap_dos_ondas_atenuacion.csv                   varianza por fuente y factores 1/lambda
    tabla_3_11_comparacion_una_vs_dos_ondas.csv          tabla comparativa (capitulo 3)
    bootstrap_dos_ondas_resumen.json                     numeros clave
    log_bootstrap_dos_ondas.txt                          log del script
    intermedios/_replicas_c_aioe_*.npy                   replicas del C-AIOE (intermedio)
    reporte.json, log.txt                                reporte de la etapa

Uso
---
    .venv/bin/python pipeline/03bis_bootstrap_dos_ondas.py [--destino RUTA] [--dry-run]
    .venv/bin/python pipeline/03bis_bootstrap_dos_ondas.py --replicas 200 --particiones 20

Decision metodologica (VID-64 / VID-68)
---------------------------------------
El nulo del event study solo se puede leer si se sabe cuanto aplasta el error de medicion del
tratamiento. Con la matriz de dos ondas el coarsening del CNO explica el 22,03 % de la varianza
del indice y el error de muestreo de las probabilidades el 0,41 %; el factor total pasa de
1,305884 a 1,287869. Ese factor es el que la etapa 05 aplica a los betas del capitulo 5.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _comun as C  # noqa: E402
import _matriz as M  # noqa: E402
import _sandbox as SB  # noqa: E402

ETAPA = C.Etapa("03bis", "bootstrap_dos_ondas",
                "Incertidumbre de la matriz de dos ondas (bootstrap por conglomerados)",
                ticket="VID-68", pesada=True)

# Destino fijo con el que el script esta escrito (no se edita): se redirige en memoria.
DESTINO_VID68 = C.AVANCES / "VID-68" / "bootstrap_dos_ondas"
TEMPORAL_SCRIPT = Path("/home/lucas/temp")   # donde el script deja sus .npy intermedios

PRODUCTOS_CSV = [
    "bootstrap_dos_ondas_celdas_una_onda.csv",
    "bootstrap_dos_ondas_celdas_dos_ondas.csv",
    "bootstrap_dos_ondas_cno_una_onda.csv",
    "bootstrap_dos_ondas_cno_dos_ondas.csv",
    "bootstrap_dos_ondas_atenuacion.csv",
    "tabla_3_11_comparacion_una_vs_dos_ondas.csv",
]
PRODUCTOS = PRODUCTOS_CSV + ["bootstrap_dos_ondas_resumen.json", "log_bootstrap_dos_ondas.txt"]

# Claves y columnas numericas de cada tabla, para el cotejo contra la entrega de VID-68.
CLAVES = {
    "bootstrap_dos_ondas_celdas_una_onda.csv": (["pp04d_cod", "pp04d_ciuo"],
                                                ["prob_base", "prob_sd_boot", "ancho_ic_prob"]),
    "bootstrap_dos_ondas_celdas_dos_ondas.csv": (["pp04d_cod", "pp04d_ciuo"],
                                                 ["prob_base", "prob_sd_boot", "ancho_ic_prob"]),
    "bootstrap_dos_ondas_cno_una_onda.csv": (
        ["pp04d_cod"],
        ["c_aioe_final", "var_interna_caioe", "poblacion", "n_obs", "retencion",
         "c_aioe_sd_boot", "c_aioe_ancho_ic_boot", "n_destinos"]),
    "bootstrap_dos_ondas_cno_dos_ondas.csv": (
        ["pp04d_cod"],
        ["c_aioe_final", "var_interna_caioe", "poblacion", "n_obs", "retencion",
         "c_aioe_sd_boot", "c_aioe_ancho_ic_boot", "n_destinos"]),
    "bootstrap_dos_ondas_atenuacion.csv": (["componente"], ["valor"]),
    "tabla_3_11_comparacion_una_vs_dos_ondas.csv": (
        ["termino"],
        ["varianza_una_onda", "varianza_dos_ondas", "lambda_una_onda", "lambda_dos_ondas",
         "factor_1_sobre_lambda_una_onda", "factor_1_sobre_lambda_dos_ondas"]),
}


def numeros_del_resumen(etapa: C.Etapa, ruta: Path) -> None:
    """Lee los numeros clave del JSON del bootstrap (no del log en texto)."""
    if not Path(ruta).is_file():
        etapa.avisar(f"no se genero {ruta.name}: no hay numeros para reportar")
        return
    d = json.loads(Path(ruta).read_text(encoding="utf-8"))
    u = d.get("resultados", {}).get("una_onda", {})
    o = d.get("resultados", {}).get("dos_ondas", {})
    n = etapa.numeros
    n["semilla"] = d.get("semilla")
    n["replicas"] = (d.get("replicas") or {}).get("conglomerado_hogar")
    n["particiones_mitades"] = (d.get("replicas") or {}).get("particiones_mitades")
    n["codigos_universo"] = o.get("codigos_universo")
    n["codigos_confiables"] = o.get("confiables")
    n["casos_2015_T1_T2"] = o.get("casos")
    n["hogares_cluster"] = o.get("hogares")
    n["celdas_matriz_dos_ondas"] = o.get("celdas")
    n["var_entre_CNO"] = o.get("var_entre")
    n["var_dentro_CNO"] = o.get("var_dentro")
    n["var_error_muestreo"] = o.get("var_bootstrap")
    n["pct_var_dentro"] = o.get("pct_dentro")
    n["pct_var_muestreo"] = o.get("pct_boot")
    n["lambda_mapping"] = o.get("lambda_mapping")
    n["lambda_total"] = o.get("lambda_total")
    n["factor_atenuacion_total"] = o.get("atenuacion_coef_total")
    n["factor_atenuacion_mapping"] = o.get("atenuacion_coef_mapping")
    n["factor_control_una_onda"] = u.get("atenuacion_coef_total")
    n["ancho_ic_prob_medio"] = o.get("ancho_ic_prob_medio")
    n["control_max_dif_c_aioe"] = o.get("control_max_dif_c_aioe")
    n["tiempo_total_s_segun_script"] = d.get("tiempo_total_s")
    etapa.log(f"  universo de dos ondas: {n['casos_2015_T1_T2']} casos, "
              f"{n['hogares_cluster']} hogares, {n['codigos_universo']} codigos CNO, "
              f"{n['celdas_matriz_dos_ondas']} celdas")
    etapa.log(f"  atenuacion (dos ondas): lambda_total={n['lambda_total']:.7f} -> factor "
              f"{n['factor_atenuacion_total']:.7f} | control de una onda: "
              f"{n['factor_control_una_onda']:.7f}")
    etapa.log(f"  descomposicion: senal {n['var_entre_CNO']:.7f} | dentro del CNO "
              f"{n['var_dentro_CNO']:.7f} ({n['pct_var_dentro']:.2f} %) | muestreo "
              f"{n['var_error_muestreo']:.9f} ({n['pct_var_muestreo']:.2f} %)")


def main() -> int:
    ap = ETAPA.argumentos("bootstrap por conglomerados de la matriz de dos ondas (VID-68)")
    ap.add_argument("--destino", default=None,
                    help="carpeta de salida del bootstrap (default: la de esta etapa)")
    ap.add_argument("--replicas", type=int, default=2000,
                    help="replicas del bootstrap por hogar (default: 2000, el de VID-68)")
    ap.add_argument("--particiones", type=int, default=200,
                    help="particiones en dos mitades (default: 200, el de VID-68)")
    args = ap.parse_args()
    ETAPA.usar(args)
    ETAPA.log(f"  especificacion de la matriz: {M.TITULOS[M.ESPECIFICACION]}")

    script = C.SCRIPTS_OLA1["vid68_bootstrap_dos_ondas"]
    C.exigir(script, "script de VID-68 (bootstrap de la matriz de dos ondas)")
    destino = Path(args.destino) if args.destino else ETAPA.directorio
    destino.mkdir(parents=True, exist_ok=True)
    intermedios = destino / "intermedios"

    ETAPA.log(f"  script: {script}")
    ETAPA.log(f"  destino del script (constante DESTINO, redirigida en memoria): {DESTINO_VID68}"
              f"  ->  {destino}")
    ETAPA.log(f"  intermedios .npy ({TEMPORAL_SCRIPT})  ->  {intermedios}")

    if not M.es_dos_ondas():
        ETAPA.advertir("TESIS_MATRIZ=una_onda: esta etapa estima la incertidumbre de la matriz "
                       "de DOS ondas (443 codigos). Con la matriz de una onda la etapa que "
                       "corresponde es la 03 (VID-13). No se corre para no pisar ese producto.")
        return ETAPA.terminar("SIMULADO")

    if ETAPA.dry_run:
        ETAPA.planear(f"correria {script} con _sandbox (replicas {args.replicas}, particiones "
                      f"{args.particiones}), destino {destino}")
        ETAPA.planear(f"redirigiria {DESTINO_VID68} y {TEMPORAL_SCRIPT} -> {destino}")
        ETAPA.planear("cotejaria los 7 productos contra avances/VID-68/bootstrap_dos_ondas")
        return ETAPA.terminar("SIMULADO")

    ETAPA.bloque(f"1. CORRIDA EN SANDBOX ({args.replicas} replicas por hogar, "
                 f"{args.particiones} particiones)")
    escritura = {str(DESTINO_VID68): str(destino), str(TEMPORAL_SCRIPT): str(intermedios)}
    with ETAPA.medir("vid68 03bis_bootstrap_dos_ondas.py (sandbox, escrituras al run)"):
        rc = SB.ejecutar(script, escritura=escritura, cwd=script.parent, log=ETAPA.log,
                         argv=[str(script), str(args.replicas), str(args.particiones)])
    ETAPA.log(f"    -> rc={rc}")
    if rc != 0 and all((destino / n).is_file() for n in PRODUCTOS[:5]):
        ETAPA.advertir(f"el script de VID-68 salio con codigo {rc} pero dejo sus productos "
                       f"principales: revisar el log del sandbox")
    elif rc != 0:
        ETAPA.avisar(f"el script de VID-68 devolvio codigo {rc} en el sandbox: no hay "
                     f"productos de la matriz de dos ondas")

    ETAPA.bloque("2. PRODUCTOS Y NUMEROS")
    for nombre in PRODUCTOS:
        ETAPA.producto(destino / nombre)
    ETAPA.numeros["replicas_npy_intermedias"] = len(list(intermedios.glob("*.npy")))
    numeros_del_resumen(ETAPA, destino / "bootstrap_dos_ondas_resumen.json")

    # El factor de la matriz de DOS ondas es el insumo de la correccion por atenuacion de la
    # etapa 05: se controla contra el numero documentado de VID-64/VID-68.
    obtenido = ETAPA.numeros.get("factor_atenuacion_total")
    documentado = M.DOCUMENTADO[M.DOS_ONDAS]["factor_atenuacion"]
    ETAPA.numeros["documentado_factor_atenuacion"] = documentado
    ETAPA.numeros["coincide_con_documentado"] = (
        obtenido is not None and abs(obtenido - documentado) < 1e-6)
    if obtenido is None:
        ETAPA.avisar("no se pudo leer el factor de atenuacion del bootstrap de dos ondas")
    elif abs(obtenido - documentado) >= 1e-6:
        ETAPA.avisar(f"factor de atenuacion {obtenido:.7f} distinto del documentado "
                     f"{documentado:.7f} (VID-64/VID-68)")

    ETAPA.bloque("3. COTEJO CON LA ENTREGA DE VID-68 (misma semilla, mismo diseno)")
    # El bootstrap es deterministico con la misma semilla y el mismo diseno: cualquier
    # diferencia de valor senala un cambio real en los microdatos o en el codigo. El log del
    # script no se coteja (lleva los segundos de cada rutina, que cambian en cada corrida).
    for nombre in PRODUCTOS_CSV + ["bootstrap_dos_ondas_resumen.json"]:
        nuevo, referencia = destino / nombre, DESTINO_VID68 / nombre
        if nombre.endswith(".json"):
            reg = C.comparar_json_numerico(nuevo, referencia, nombre, ignorar=("tiempo_total_s",))
        else:
            claves, columnas = CLAVES[nombre]
            reg = C.comparar_tabla(nuevo, referencia, claves=claves, columnas=columnas,
                                   etiqueta=nombre)
        ETAPA.comparaciones.append(reg)
        ETAPA.log(f"    cotejo {nombre} vs avances/VID-68: {reg['estado']} "
                  f"(max dif {reg.get('max_dif')})")
        if reg["estado"] in ("difiere_en_valores", "difiere_en_filas", "difiere_en_forma",
                             "difiere"):
            ETAPA.avisar(f"{nombre}: {reg['estado']} contra la entrega de VID-68 con la misma "
                         f"semilla y el mismo diseno: revisar antes de dar los IC por "
                         f"definitivos")
    identicos = sum(1 for c in ETAPA.comparaciones if c["estado"] == "identico")
    ETAPA.numeros["productos_identicos_a_VID68"] = identicos
    ETAPA.numeros["productos_que_difieren"] = [c["etiqueta"] for c in ETAPA.comparaciones
                                              if c["estado"] != "identico"]
    ETAPA.log(f"  cotejo: {identicos}/{len(ETAPA.comparaciones)} productos identicos a la "
              f"entrega de VID-68")
    return ETAPA.terminar()


if __name__ == "__main__":
    sys.exit(main())
