#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
02_estabilidad.py - Etapa 2: estabilidad temporal del clasificador CNO por onda.

Que invoca
----------
`avances/VID-12/cobertura_por_onda_vid12.py` (ticket VID-12), tal como esta en disco: la
etapa NO copia el script ni lo edita. Lo carga como modulo con `_aislamiento`, reemplaza sus
dos constantes de destino (`SALIDAS_OD`, que en el script apunta a `eph/salidas/` del
proyecto, y `MI_CARPETA`) por el directorio de corrida, y llama a su `main()`.

Por que se aisla: el pipeline tiene prohibido escribir en `eph/salidas/`, que es la carpeta de
productos del usuario. Con el aislamiento, los productos de esta etapa quedan en
`run/02_estabilidad/` y se cotejan contra los de la ola 1 sin tocar nada.

Que mide
--------
La cobertura del crosswalk (empleo ponderado con CNO mapeado a CIUO-08) onda por onda, sobre
el sustrato parquet de `_datos/parquet`, mas la variante `confiable` y los quiebres candidatos.

Salidas
-------
    run/02_estabilidad/cobertura_por_onda_vid12.csv           tabla principal, una fila por onda
    run/02_estabilidad/cobertura_por_onda_vid12_codigos.csv   detalle por codigo CNO x onda
    run/02_estabilidad/cobertura_por_onda_vid12_columnas.csv  inventario de columnas por onda
    run/02_estabilidad/fig_cobertura_por_onda_vid12.pdf/.png
    run/02_estabilidad/reporte.json, log.txt

Uso
---
    .venv/bin/python pipeline/02_estabilidad.py [--desde 2018] [--hasta 2025] [--dry-run]

Decision metodologica (VID-12)
------------------------------
La cobertura cae de 99,34 % (2015_T2, onda donde se estimo el crosswalk) a 95,22 % (2022_T2) y
la pregunta es si hay un QUIEBRE de clasificador o una erosion gradual: un quiebre marca el
cambio de CNO/SiCI y define la ventana pre-tratamiento viable de la Seccion 5. Los candidatos
declarados en el script son 2018-2019 (CNO-2018 / SiCI) y 2023_T4 (cambio de cuestionario;
el rediseno muestral de la EPH es 2024_T4). No hay quiebre contiguo >= 2 pp.
Nota de cotejo: si el sustrato parquet ya tiene las ondas 2016-2017 (VID-37), esta corrida
produce MAS filas que la tabla de la ola 1, que cubria 2015_T2 + 2018_T1..2025_T4. Es esperado.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _aislamiento as A  # noqa: E402
import _comun as C  # noqa: E402

ETAPA = C.Etapa("02", "estabilidad", "Estabilidad temporal del clasificador CNO por onda",
                ticket="VID-12", pesada=True)

PRODUCTOS = [
    "cobertura_por_onda_vid12.csv",
    "cobertura_por_onda_vid12_codigos.csv",
    "cobertura_por_onda_vid12_columnas.csv",
    "fig_cobertura_por_onda_vid12.pdf",
    "fig_cobertura_por_onda_vid12.png",
]


def numeros_de_tabla(etapa: C.Etapa, ruta: Path) -> None:
    """Recalcula los numeros clave desde la tabla producida (no desde el log del script)."""
    import pandas as pd

    if not Path(ruta).is_file():
        etapa.avisar(f"no se genero {ruta.name}: no hay numeros para reportar")
        return
    d = pd.read_csv(ruta, sep=";", dtype=str)
    d["v"] = C.a_numero(d["cobertura_principal_pct"])
    d["onda"] = d["onda"].astype(str)
    etapa.numeros["ondas_en_tabla"] = int(len(d))
    ancla = d[d["onda"] == "2015_T2"]
    if len(ancla):
        etapa.numeros["cobertura_2015_T2_ancla_pct"] = round(float(ancla["v"].iloc[0]), 3)
    fila22 = d[d["onda"] == "2022_T2"]
    if len(fila22):
        etapa.numeros["cobertura_2022_T2_pct"] = round(float(fila22["v"].iloc[0]), 3)

    continuas = d[d["onda"].str.match(r"20\d\d_T\d")].copy().sort_values("onda")
    if "gap_trimestres_vs_onda_previa" in continuas.columns:
        continuas["gap"] = C.a_numero(continuas["gap_trimestres_vs_onda_previa"])
        contiguas = continuas[continuas["gap"] == 1].copy()
    else:
        contiguas = continuas[continuas["onda"] != "2015_T2"].copy()
    contiguas["delta"] = contiguas["v"].diff()
    etapa.numeros["ondas_serie_continua"] = int(len(continuas))
    etapa.numeros["ondas_con_delta_contiguo"] = int(len(contiguas))
    if len(contiguas):
        etapa.numeros["cobertura_min_pct"] = round(float(contiguas["v"].min()), 3)
        etapa.numeros["cobertura_max_pct"] = round(float(contiguas["v"].max()), 3)
        etapa.numeros["max_delta_contiguo_pp"] = round(float(contiguas["delta"].abs().max()), 3)
        etapa.numeros["onda_peor_delta_contiguo"] = str(
            contiguas.loc[contiguas["delta"].abs().idxmax(), "onda"])
        etapa.numeros["casos_delta_ge_2pp"] = int((contiguas["delta"].abs() >= 2).sum())
        etapa.numeros["casos_delta_ge_3pp"] = int((contiguas["delta"].abs() >= 3).sum())
        etapa.numeros["ondas_2016_2017_incluidas"] = [
            o for o in contiguas["onda"] if o.startswith(("2016", "2017"))]

    if "quiebre_candidato" in d.columns:
        cand = d[d["quiebre_candidato"].astype(str).str.strip().str.lower().isin(
            ("true", "1", "si", "sí"))]
        etapa.numeros["quiebres_candidatos"] = list(cand["onda"])
    if "quiebre_abrupto" in d.columns:
        abr = d[d["quiebre_abrupto"].astype(str).str.strip().str.lower().isin(("true", "1"))]
        etapa.numeros["quiebres_abruptos"] = list(abr["onda"])
    etapa.log(f"  serie continua: {etapa.numeros.get('ondas_serie_continua')} ondas, "
              f"min {etapa.numeros.get('cobertura_min_pct')} %, "
              f"max {etapa.numeros.get('cobertura_max_pct')} %")
    etapa.log(f"  ancla 2015_T2: {etapa.numeros.get('cobertura_2015_T2_ancla_pct')} % | "
              f"2022_T2: {etapa.numeros.get('cobertura_2022_T2_pct')} %")
    etapa.log(f"  max |delta| contiguo: {etapa.numeros.get('max_delta_contiguo_pp')} pp "
              f"(casos >=2pp: {etapa.numeros.get('casos_delta_ge_2pp')})")


def main() -> int:
    ap = ETAPA.argumentos("cobertura del crosswalk por onda (estabilidad del clasificador)")
    ap.add_argument("--desde", type=int, default=2018, help="primer anio a procesar (default 2018)")
    ap.add_argument("--hasta", type=int, default=2025, help="ultimo anio a procesar (default 2025)")
    args = ap.parse_args()
    ETAPA.usar(args)

    script = C.SCRIPTS_OLA1["vid12_cobertura"]
    C.exigir(script, "script de VID-12 (cobertura por onda)")
    C.exigir(C.PARQUET, "sustrato parquet de las ondas")

    ETAPA.bloque("1. SCRIPT INVOCADO")
    ETAPA.log(f"  script: {script}")
    ETAPA.log(f"  destino de sus productos: redirigido a {ETAPA.directorio}")

    if ETAPA.dry_run:
        ETAPA.planear(f"cargaria {script} y sustituiria SALIDAS_OD y MI_CARPETA por {ETAPA.directorio}")
        ETAPA.planear(f"correria main() con --desde {args.desde} --hasta {args.hasta}")
        ETAPA.planear(f"cotejaria la tabla contra {C.SALIDAS_PROYECTO / 'cobertura_por_onda_vid12.csv'}")
        return ETAPA.terminar("SIMULADO")

    ETAPA.bloque("2. CORRIDA (aislada del proyecto)")
    mod = A.cargar(script, "vid12_cobertura")
    A.sustituir(mod, {"SALIDAS_OD": ETAPA.directorio, "MI_CARPETA": ETAPA.directorio})
    with ETAPA.medir("vid12 cobertura_por_onda_vid12.py"):
        rc = A.ejecutar_main(mod, ["cobertura_por_onda_vid12.py",
                                   "--desde", args.desde, "--hasta", args.hasta])
    ETAPA.log(f"  rc del script: {rc}")
    if rc != 0:
        ETAPA.avisar(f"el script de VID-12 devolvio codigo {rc}")

    ETAPA.bloque("3. PRODUCTOS Y NUMEROS")
    for nombre in PRODUCTOS:
        ETAPA.producto(ETAPA.directorio / nombre)
    numeros_de_tabla(ETAPA, ETAPA.directorio / "cobertura_por_onda_vid12.csv")
    ETAPA.numeros["segundos_script"] = ETAPA.comandos[-1]["segundos"]
    # Constancia de procedencia: esta tabla se construye recorriendo el sustrato parquet, asi que
    # cambia si el sustrato crece (VID-37 agrego 2016-2017). Los anios efectivamente procesados
    # los decide el filtro --desde/--hasta de esta etapa.
    tabla = ETAPA.directorio / "cobertura_por_onda_vid12.csv"
    ondas_tabla = []
    if tabla.is_file():
        import pandas as pd

        ondas_tabla = sorted(pd.read_csv(tabla, sep=";", dtype=str)["onda"].astype(str))
    ETAPA.procedencia(tabla, ondas_tabla,
                      f"sustrato parquet ({C.PARQUET}) + Individual_t215.sav, filtrado por "
                      f"--desde {args.desde} --hasta {args.hasta}",
                      "para correr la ventana extendida usar --desde 2016")

    ETAPA.bloque("4. COTEJO CON LA TABLA DE LA OLA 1")
    # Se comparan las columnas sustantivas: la tabla trae `segundos` (tiempo de lectura de cada
    # onda), que cambia en cada corrida y haria que el archivo nunca coincida.
    COLUMNAS = ["empleo_ponderado", "cobertura_principal_pct", "cobertura_confiable_pct",
                "empleo_no_confiable_pct_del_total", "codigos_cno_observados",
                "codigos_cno_no_mapeados", "n_celdas_ciuo_alcanzadas"]
    for etiqueta, referencia in (("tabla de cobertura vs eph/salidas",
                                  C.SALIDAS_PROYECTO / "cobertura_por_onda_vid12.csv"),
                                 ("tabla de cobertura vs avances/VID-12",
                                  C.AVANCES / "VID-12" / "cobertura_por_onda_vid12.csv")):
        reg = C.comparar_tabla(ETAPA.directorio / "cobertura_por_onda_vid12.csv", referencia,
                               claves=["onda"], columnas=COLUMNAS, etiqueta=etiqueta)
        ETAPA.comparaciones.append(reg)
        ETAPA.log(f"    cotejo {etiqueta}: {reg['estado']} "
                  f"(filas {reg.get('filas_nuevo')} vs {reg.get('filas_referencia')}, "
                  f"max dif {reg.get('max_dif')})")
    ETAPA.comparar("detalle por codigo (sha)",
                   ETAPA.directorio / "cobertura_por_onda_vid12_codigos.csv",
                   C.SALIDAS_PROYECTO / "cobertura_por_onda_vid12_codigos.csv")

    estado_cotejo = ETAPA.comparaciones[0]["estado"]
    if estado_cotejo == "difiere_en_filas":
        extra = ETAPA.numeros.get("ondas_2016_2017_incluidas") or []
        if extra:
            ETAPA.nota("la tabla nueva tiene mas ondas que la de la ola 1 ("
                       f"{extra}): el sustrato parquet se extendio con VID-37, es esperado")
        else:
            ETAPA.avisar("la tabla nueva no tiene las mismas ondas que la de la ola 1")
    elif estado_cotejo == "difiere_en_valores":
        ETAPA.avisar(f"la tabla nueva difiere de la de la ola 1 en "
                     f"{ETAPA.comparaciones[0]['columnas_con_diferencias']} "
                     f"(max dif {ETAPA.comparaciones[0]['max_dif']:.6g})")
    else:
        ETAPA.nota("la tabla nueva reproduce los valores de la ola 1 columna por columna")
    return ETAPA.terminar()


if __name__ == "__main__":
    sys.exit(main())
