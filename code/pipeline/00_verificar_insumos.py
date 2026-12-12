#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
00_verificar_insumos.py - Etapa 0 del pipeline: que este todo lo que las demas etapas necesitan.

Que hace
--------
Revisa, sin ejecutar nada pesado, los cuatro grupos de insumos del pipeline reproducible:

  1. Entorno: interprete del venv (`~/tesis-agentes/.venv/bin/python`) y librerias clave.
  2. Microdatos: las ondas de la copia local con los microdatos enlazados
     (`~/tesis-agentes/copia/eph/ondas`, 33 ondas + lo que agregue VID-37), los cinco
     archivos que el notebook busca por nombre, y el sustrato parquet de `_datos/parquet`.
  3. Productos del crosswalk (matriz CNO x CIUO validada, crosswalk, universo, empleo por
     CIUO-08 de 2015 y 2022) y el panel ocupacion x trimestre de VID-23 mas el IPC regional
     de VID-9.
  4. Scripts de la ola 1 que el pipeline invoca: se controla que existan en su ubicacion
     actual (`avances/VID-XX/` y `~/tesis-agentes/VID-23/`). El pipeline no los copia.

Ademas deja un MANIFIESTO con sha256 y mtime de los productos del proyecto (eph/salidas,
data, avances, panel de VID-23, salidas de la copia). La etapa 07 vuelve a tomar el
manifiesto: si algo cambio durante la corrida, aparece en el reporte final.

Salidas (todas dentro del directorio de corrida)
------------------------------------------------
    run/00_insumos/insumos.json      detalle completo de cada control
    run/00_insumos/manifiesto_previo.json
    run/00_insumos/log.txt

Uso
---
    .venv/bin/python pipeline/00_verificar_insumos.py [--run-dir RUTA] [--dry-run]
    .venv/bin/python pipeline/00_verificar_insumos.py --solo-avisar   # nunca falla

Decision metodologica
---------------------
La verificacion se hace sobre la COPIA LOCAL (`~/tesis-agentes/copia`), que es la que tiene
los microdatos enlazados archivo por archivo, y no sobre el mount de OneDrive. Ojo con un
detalle que ya rompio corridas: `pathlib.rglob` NO sigue symlinks de directorio (los de
archivo si los ve), asi que la copia tiene que estar armada con un symlink por archivo y no
con `eph/ondas -> /OneDrive/.../ondas`. Esta etapa comprueba explicitamente que los cinco
archivos del notebook se encuentren con rglob.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _comun as C  # noqa: E402
import _matriz as M  # noqa: E402

ETAPA = C.Etapa("00", "insumos", "Verificacion de insumos del pipeline", ticket="VID-8/VID-14/VID-23")
# El barrido del "entorno de los tickets" (avances/ del mount de OneDrive) es informativo y
# recorre ~1.700 archivos: sobre el mount de OneDrive cada lectura cuesta ~1 s de latencia, asi
# que el barrido puede costar decenas de minutos. TESIS_MANIFIESTO_ENTORNO=0 lo saltea (el
# manifiesto de los archivos que el pipeline LEE no se toca: eso es lo que protege el default).
SIN_ENTORNO = os.environ.get("TESIS_MANIFIESTO_ENTORNO", "1").strip() == "0"
PAQUETES = ["pandas", "numpy", "pyarrow", "pyreadstat", "nbformat", "nbclient",
            "matplotlib", "scipy", "statsmodels", "linearmodels", "pypdf", "xlrd",
            "openpyxl", "python_calamine"]
# Productos de la ola 1 que sirven de referencia para el cotejo de las etapas 01 a 06.
REFERENCIAS = {
    "notebook_crosswalk": C.SALIDAS_PROYECTO / "crosswalk_CNO_a_AIOE_validado.csv",
    "notebook_matriz": C.SALIDAS_PROYECTO / "matriz_CNO_CIUO_probabilidad.csv",
    "notebook_empleo_2022": C.SALIDAS_PROYECTO / "empleo_por_ciuo08_argentina_2022.csv",
    "cobertura_vid12": C.SALIDAS_PROYECTO / "cobertura_por_onda_vid12.csv",
    "bootstrap_vid13": C.SALIDAS_PROYECTO / "bootstrap_resumen_VID13.json",
    "figura_vid17": C.SALIDAS_PROYECTO / "fig_pizzinelli_fig4_aioe_caioe.pdf",
    "panel_vid23": C.AVANCES / "VID-23" / "panel_ocupacion_trimestre.parquet",
    "event_study_vid24": C.AVANCES / "VID-24" / "salidas" / "tabla_capitulo5.csv",
    "robustez_vid25": C.AVANCES / "VID-25" / "salidas" / "robustez_tabla_compacta.csv",
}

# Manifiesto para detectar modificaciones durante la corrida. Se separa en dos grupos:
#   * declarados: TODOS los archivos que el pipeline lee (scripts que invoca, insumos del
#     crosswalk en la copia, productos de referencia en eph/salidas, notebook, panel de VID-23).
#     Si uno de estos cambia durante la corrida, la etapa 07 lo reporta como aviso.
#   * entorno: carpetas donde escriben los scripts de los tickets (`avances/` del proyecto y las
#     carpetas locales VID-17/23/24). Durante una corrida con otros agentes en paralelo estos
#     archivos cambian: la etapa 07 lo informa pero no lo trata como problema del pipeline.
CARPETAS_DECLARADAS = [
    C.COPIA / "eph" / "salidas",
    C.SALIDAS_PROYECTO,
    C.DATOS_PROYECTO / "panel_ocupacion_trimestre",
    C.PROYECTO / "eph" / "clasificadores",
    C.PROYECTO / "eph" / "indices_pizzinelli",
]
CARPETAS_ENTORNO = [
    C.AVANCES,
    C.RAIZ / "VID-23",
    C.RAIZ / "VID-24" / "salidas",
    C.RAIZ / "VID-17" / "salidas",
]
ARCHIVOS_DECLARADOS_EXTRA = [C.NOTEBOOK, C.PANEL_VID23, C.IPC_REGIONAL, *C.SCRIPTS_OLA1.values()]
SUFIJOS_MANIFIESTO = {".csv", ".json", ".parquet", ".pdf", ".png", ".md", ".py", ".ipynb", ".txt",
                      ".xls", ".xlsx", ".dta", ".sav"}


def control(etapa: C.Etapa, resultados: list, grupo: str, nombre: str, ok: bool,
            detalle: str = "", critico: bool = False, etapa_que_lo_usa: str = "") -> None:
    """Anota un control en la tabla del reporte."""
    resultados.append({
        "grupo": grupo, "control": nombre, "ok": bool(ok), "detalle": detalle,
        "critico": bool(critico), "etapa": etapa_que_lo_usa,
    })
    marca = "OK   " if ok else ("FALTA" if critico else "AVISO")
    linea = f"  [{marca}] {nombre}"
    if detalle:
        linea += f": {detalle}"
    etapa.log(linea)


def main() -> int:
    ap = ETAPA.argumentos("chequea microdatos, crosswalk, matriz, panel y scripts")
    ap.add_argument("--solo-avisar", action="store_true",
                    help="nunca devuelve codigo de error (sirve para inspeccionar)")
    args = ap.parse_args()
    ETAPA.usar(args)

    resultados: list = []
    ETAPA.bloque("1. ENTORNO")
    ETAPA.log(f"  interprete configurado: {C.PYTHON}")
    ok_py = C.python_ok()
    control(ETAPA, resultados, "entorno", "interprete del venv", ok_py, str(C.PYTHON),
            critico=True)
    faltan_libs = [p for p in PAQUETES if importlib.util.find_spec(p) is None]
    control(ETAPA, resultados, "entorno", "librerias clave", not faltan_libs,
            "todas presentes" if not faltan_libs else f"faltan {faltan_libs}", critico=True)
    ETAPA.numeros["entorno"] = C.version_entorno()

    # ------------------------------------------------------------------ microdatos
    ETAPA.bloque("2. MICRODATOS EPH (copia local con los microdatos enlazados)")
    eph_copia = C.COPIA / "eph"
    control(ETAPA, resultados, "microdatos", "carpeta eph de la copia", eph_copia.is_dir(),
            str(eph_copia), critico=True, etapa_que_lo_usa="01")
    control(ETAPA, resultados, "microdatos", "notebook del crosswalk", C.NOTEBOOK.is_file(),
            str(C.NOTEBOOK), critico=True, etapa_que_lo_usa="01")

    # rglob no sigue symlinks de directorio: se prueba archivo por archivo.
    encontrados = {}
    for nombre in C.NOMBRES_NOTEBOOK + [C.NOMBRE_2022]:
        hits = sorted(eph_copia.rglob(nombre)) if eph_copia.is_dir() else []
        encontrados[nombre] = hits
        critico = nombre != C.NOMBRE_2022   # la EPH 2022 es opcional hasta la Parte 5.3
        control(ETAPA, resultados, "microdatos", f"rglob encuentra {nombre}", bool(hits),
                str(hits[0]) if hits else "no aparece en la copia (symlinks de directorio?)",
                critico=critico, etapa_que_lo_usa="01")
    dir_ondas = eph_copia / "ondas"
    ondas = sorted(d.name for d in dir_ondas.iterdir() if d.is_dir()) if dir_ondas.is_dir() else []
    control(ETAPA, resultados, "microdatos", "ondas en la copia", len(ondas) >= 33,
            f"{len(ondas)} ondas: {ondas[0] if ondas else '-'} .. {ondas[-1] if ondas else '-'}",
            critico=True, etapa_que_lo_usa="01/02")
    ETAPA.numeros["ondas_en_copia"] = len(ondas)

    parquet_ind = sorted(C.PARQUET.glob("*_individual.parquet"))
    ondas_parquet = sorted({p.name.split("_individual")[0] for p in parquet_ind})
    control(ETAPA, resultados, "microdatos", "sustrato parquet individual",
            len(parquet_ind) >= 32,
            f"{len(ondas_parquet)} ondas: {ondas_parquet[0] if ondas_parquet else '-'} .. "
            f"{ondas_parquet[-1] if ondas_parquet else '-'}",
            critico=True, etapa_que_lo_usa="02/04")
    ETAPA.numeros["ondas_en_parquet"] = len(ondas_parquet)
    ETAPA.numeros["parquet_2016_2017"] = [o for o in ondas_parquet if o.startswith(("2016", "2017"))]

    # ------------------------------------------------------------------ crosswalk
    ETAPA.bloque("3. CROSSWALK, MATRIZ Y PANEL")
    insumos_crosswalk = {
        "crosswalk validado": C.SALIDAS_COPIA / "crosswalk_CNO_a_AIOE_validado.csv",
        "matriz CNO x CIUO probabilidad": C.SALIDAS_COPIA / "matriz_CNO_CIUO_probabilidad.csv",
        "universo CNO-2001": C.SALIDAS_COPIA / "universo_cno2001.csv",
        "empleo por CIUO-08 2015": C.SALIDAS_COPIA / "empleo_por_ciuo08_argentina_2015.csv",
        "empleo por CIUO-08 2022": C.SALIDAS_COPIA / "empleo_por_ciuo08_argentina_2022.csv",
    }
    for nombre, ruta in insumos_crosswalk.items():
        n = C.filas(ruta) if ruta.is_file() else None
        control(ETAPA, resultados, "crosswalk", nombre, ruta.is_file(),
                f"{ruta} filas={n}", critico=True, etapa_que_lo_usa="01/02/05/06")
    ETAPA.numeros["filas_crosswalk_validado"] = C.filas(insumos_crosswalk["crosswalk validado"])
    ETAPA.numeros["filas_matriz"] = C.filas(insumos_crosswalk["matriz CNO x CIUO probabilidad"])

    control(ETAPA, resultados, "panel", "panel de VID-23", C.PANEL_VID23.is_file(),
            f"{C.PANEL_VID23} filas={C.filas(C.PANEL_VID23)}", critico=False,
            etapa_que_lo_usa="05 (la etapa 04 lo reconstruye)")
    if C.PANEL_VID23.is_file():
        import pandas as pd

        panel = pd.read_parquet(C.PANEL_VID23)
        contrato = {"onda": "str", "ocupacion_cod": "str", "confiable": "bool"}
        malos = [c for c, t in contrato.items() if c in panel.columns and str(panel[c].dtype) != t]
        control(ETAPA, resultados, "panel", "contrato de tipos del panel", not malos,
                "onda str / ocupacion_cod str de 5 / confiable bool" if not malos
                else f"fuera de contrato: {malos}", etapa_que_lo_usa="05")
        ETAPA.numeros["filas_panel_vid23"] = int(len(panel))
        ETAPA.numeros["panel_ondas"] = int(panel["onda"].nunique())
        ETAPA.numeros["panel_cno"] = int(panel["ocupacion_cod"].nunique())
        del panel

    control(ETAPA, resultados, "panel", "IPC regional de VID-9", C.IPC_REGIONAL.is_file(),
            str(C.IPC_REGIONAL), critico=True, etapa_que_lo_usa="04")

    # --------------------------------------------------- matriz de dos ondas (VID-64/VID-68)
    ETAPA.bloque("3b. ESPECIFICACION DE LA MATRIZ")
    ETAPA.log(f"  especificacion activa: {M.TITULOS[M.ESPECIFICACION]} (TESIS_MATRIZ)")
    ETAPA.numeros["especificacion_matriz"] = M.ESPECIFICACION
    ETAPA.numeros["matriz_activa"] = M.resumen()
    if M.es_dos_ondas():
        doc = M.DOCUMENTADO[M.DOS_ONDAS]
        control(ETAPA, resultados, "dos_ondas", "crosswalk CNO->AIOE (443 codigos)",
                M.crosswalk_activo().is_file(),
                f"{M.crosswalk_activo()} filas={C.filas(M.crosswalk_activo())}",
                critico=True, etapa_que_lo_usa="04/05/06/07")
        control(ETAPA, resultados, "dos_ondas", "matriz CNO x CIUO (443 codigos)",
                M.matriz_activa().is_file(),
                f"{M.matriz_activa()} filas={C.filas(M.matriz_activa())}",
                critico=True, etapa_que_lo_usa="06/07")
        for nombre, ruta in (("crosswalk de dos ondas de VID-36",
                              C.RAIZ / "VID-36" / "salidas" / "crosswalk_CNO_a_AIOE_2015_ambas.csv"),
                             ("matriz de dos ondas de VID-36",
                              C.RAIZ / "VID-36" / "salidas" / "matriz_CNO_CIUO_2015_ambas.csv"),
                             ("validacion de los 74 codigos de VID-64",
                              C.RAIZ / "VID-64" / "salidas" / "validacion_74_codigos.csv"),
                             ("preparador del universo validado (VID-68)", M.PREPARADOR)):
            control(ETAPA, resultados, "dos_ondas", nombre, Path(ruta).is_file(), str(ruta),
                    critico=True, etapa_que_lo_usa="preparacion de los insumos")
        n_cw = C.filas(M.crosswalk_activo())
        control(ETAPA, resultados, "dos_ondas", "el crosswalk tiene los 443 codigos del universo",
                n_cw == doc["crosswalk_codigos"],
                f"{n_cw} filas (VID-64 documenta {doc['crosswalk_codigos']})",
                critico=True, etapa_que_lo_usa="04")
        proc = M.procedencia()
        if proc.get("confiables") is not None:
            control(ETAPA, resultados, "dos_ondas", "confiables del crosswalk de dos ondas",
                    proc["confiables"] == doc["crosswalk_confiables"],
                    f"{proc['confiables']} (VID-64 documenta {doc['crosswalk_confiables']})",
                    critico=False, etapa_que_lo_usa="04/07")
        ETAPA.numeros["codigos_crosswalk_dos_ondas"] = n_cw
    else:
        control(ETAPA, resultados, "una_onda", "crosswalk validado de la copia (394 codigos)",
                (C.SALIDAS_COPIA / "crosswalk_CNO_a_AIOE_validado.csv").is_file(),
                str(C.SALIDAS_COPIA / "crosswalk_CNO_a_AIOE_validado.csv"), critico=True,
                etapa_que_lo_usa="02/04/06/07")

    # ------------------------------------------------------------------ scripts
    ETAPA.bloque("4. SCRIPTS DE LA OLA 1 (se invocan donde viven, no se copian)")
    for clave, ruta in C.SCRIPTS_OLA1.items():
        control(ETAPA, resultados, "scripts", clave, Path(ruta).is_file(), str(ruta),
                critico=clave != "vid17_consolidar",
                etapa_que_lo_usa="01-07")

    # ------------------------------------------------------------------ referencias
    ETAPA.bloque("5. PRODUCTOS DE REFERENCIA (cotejo de las etapas)")
    for nombre, ruta in REFERENCIAS.items():
        control(ETAPA, resultados, "referencias", nombre, Path(ruta).is_file(),
                f"{Path(ruta).name} filas={C.filas(ruta) if Path(ruta).is_file() else '-'}",
                critico=False, etapa_que_lo_usa="cotejo")
    faltan_ref = [n for n, r in REFERENCIAS.items() if not Path(r).is_file()]
    ETAPA.numeros["referencias_ausentes"] = faltan_ref

    # ------------------------------------------------------------------ manifiesto
    ETAPA.bloque("6. MANIFIESTO PREVIO (estado de los archivos que el pipeline lee)")
    declarados = C.listar_archivos(CARPETAS_DECLARADAS, patrones=SUFIJOS_MANIFIESTO)
    declarados += [p for p in ARCHIVOS_DECLARADOS_EXTRA if Path(p).is_file()]
    # Con la matriz de dos ondas, los insumos del universo validado (VID-68) tambien entran al
    # manifiesto: son archivos que el pipeline lee y no deben cambiar durante la corrida.
    carpetas_declaradas = list(CARPETAS_DECLARADAS)
    if M.es_dos_ondas() and M.INSUMOS_DOS_ONDAS.is_dir():
        carpetas_declaradas.append(M.INSUMOS_DOS_ONDAS)
        declarados += C.listar_archivos([M.INSUMOS_DOS_ONDAS], patrones=SUFIJOS_MANIFIESTO)
    entorno = ([p for p in C.listar_archivos(CARPETAS_ENTORNO, patrones=SUFIJOS_MANIFIESTO)
                if str(p) not in {str(d) for d in declarados}]
               if not SIN_ENTORNO else [])
    if SIN_ENTORNO:
        ETAPA.nota("TESIS_MANIFIESTO_ENTORNO=0: se saltea el manifiesto del entorno de los "
                   "tickets (barrido informativo de ~1.700 archivos del mount de OneDrive). El "
                   "manifiesto de los archivos que el pipeline LEE si se toma completo")
    if ETAPA.dry_run:
        ETAPA.planear(f"tomaria manifiesto (sha256) de {len(declarados)} archivos que el "
                      f"pipeline lee y de {len(entorno)} del entorno de los tickets")
        manifiesto = {}
    else:
        with ETAPA.medir("manifiesto previo (sha256)"):
            manifiesto = C.manifestar(declarados)
            manifiesto_entorno = C.manifestar(entorno)
        destino = ETAPA.directorio / "manifiesto_previo.json"
        destino.write_text(
            __import__("json").dumps(
                {"fecha": datetime.now().isoformat(timespec="seconds"),
                 "carpetas_declaradas": [str(c) for c in carpetas_declaradas],
                 "carpetas_entorno": [str(c) for c in CARPETAS_ENTORNO],
                 "declarados": manifiesto, "entorno": manifiesto_entorno},
                indent=2, ensure_ascii=False),
            encoding="utf-8")
        ETAPA.log(f"  manifiesto: {len(manifiesto)} archivos declarados + "
                  f"{len(manifiesto_entorno)} del entorno -> {destino}")
    ETAPA.numeros["archivos_en_manifiesto"] = len(manifiesto)

    # ------------------------------------------------------------------ cierre
    criticos_faltantes = [r for r in resultados if r["critico"] and not r["ok"]]
    avisos = [r for r in resultados if not r["critico"] and not r["ok"]]
    ETAPA.numeros["controles"] = len(resultados)
    ETAPA.numeros["controles_ok"] = sum(1 for r in resultados if r["ok"])
    ETAPA.numeros["faltantes_criticos"] = [r["control"] for r in criticos_faltantes]
    ETAPA.numeros["avisos"] = [r["control"] for r in avisos]

    destino = ETAPA.directorio / "insumos.json"
    if not ETAPA.dry_run:
        import json

        destino.write_text(json.dumps(
            {"fecha": datetime.now().isoformat(timespec="seconds"),
             "resultados": resultados,
             "numeros": ETAPA.numeros}, indent=2, ensure_ascii=False), encoding="utf-8")

    ETAPA.bloque("RESUMEN DE INSUMOS")
    tabla = [[r["grupo"], r["control"], "OK" if r["ok"] else "FALTA", r["etapa"]]
             for r in resultados if not r["ok"]]
    if tabla:
        C.imprimir_tabla(tabla, ["grupo", "control", "estado", "etapa que lo usa"])
        for r in criticos_faltantes:
            ETAPA.log(f"  -> falta critico: {r['control']} ({r['detalle']})")
    else:
        ETAPA.log("  todos los controles en orden")

    for r in criticos_faltantes:
        ETAPA.avisar(f"falta {r['control']}: {r['detalle']}")
    if ETAPA.dry_run:
        return ETAPA.terminar("SIMULADO")
    if criticos_faltantes and not args.solo_avisar:
        ETAPA.log("\nFaltan insumos criticos: las etapas que los usan no van a poder correr.")
        return ETAPA.terminar("FALLO")
    ETAPA.log("\nInsumos completos: el pipeline puede correr de punta a punta.")
    return ETAPA.terminar("OK")


if __name__ == "__main__":
    sys.exit(main())
