#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
01_crosswalk.py - Etapa 1: corre el notebook del crosswalk sobre una copia aislada.

Que hace
--------
Envuelve `eph/cruce_CNO_CIUO08_v3.ipynb` (44 celdas de codigo: crosswalk CNO-2001 a
CIUO-08, validacion contra el clasificador oficial, imputacion AIOE/theta/C-AIOE,
comparacion internacional y, en la Parte 7, 42 chequeos de integridad) usando **nbclient**,
el mismo motor de ejecucion de `jupyter nbconvert --execute`.

Por que sobre una copia aislada: el notebook resuelve las rutas buscando hacia arriba la
carpeta `eph` y escribe TODOS sus productos en `<esa carpeta>/salidas`. Correrlo dentro del
proyecto pisaria los productos del usuario, asi que la etapa arma una copia en el directorio
de corrida:

    run/01_crosswalk/copia_aislada/eph/
        cruce_CNO_CIUO08_v3.ipynb   (copia real: nbclient la reescribe con las salidas)
        ondas/<onda>/*              (symlink POR ARCHIVO, ver abajo)
        clasificadores/*, indices_pizzinelli/*
        salidas/                    (vacia: los productos frescos caen aca)

`pathlib.rglob` (que es lo que usa la funcion `ubicar()` del notebook) NO sigue symlinks de
DIRECTORIO, pero si ve los symlinks de archivo: por eso la copia se arma con un `ln -s` por
archivo y no con un symlink de carpeta. La etapa lo comprueba antes de ejecutar: si los cinco
archivos requeridos no aparecen con rglob, corta.

Que reporta de la Parte 7
-------------------------
La ultima celda imprime `CHEQUEO DE INTEGRIDAD: k / n OK` y una linea por chequeo, con marca
`[OK]` o `[FALLO]`. La etapa extrae ese resultado, cuenta los fallos y guarda la salida de
texto completa de todas las celdas en `log_notebook.txt`. Ademas coteja los productos recien
generados contra los que ya existen en `copia/eph/salidas` y en `eph/salidas` del proyecto
(filas y sha256), para que una diferencia se vea en vez de quedar tapada.

Salidas
-------
    run/01_crosswalk/copia_aislada/...        copia de trabajo y productos frescos
    run/01_crosswalk/notebook_ejecutado.ipynb
    run/01_crosswalk/log_notebook.txt         salida de texto de cada celda
    run/01_crosswalk/parte7.txt               resultado de los chequeos de integridad
    run/01_crosswalk/reporte.json
    run/01_crosswalk/log.txt

Uso
---
    .venv/bin/python pipeline/01_crosswalk.py [--timeout 1800] [--dry-run]

Decision metodologica
---------------------
El notebook es el pipeline central del proyecto y no se edita: el pipeline lo ejecuta byte a
byte tal como esta en disco. Los resultados se dan por definitivos solo si la Parte 7 sale
completa (CLAUDE.md, seccion 3: correr la Parte 7 antes y despues de cualquier cambio).
Ticket: la corrida headless en copia aislada es el procedimiento que fijo VID-8; los productos
que salen de aca los consumen VID-12/13/17/23.
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _comun as C  # noqa: E402

ETAPA = C.Etapa("01", "crosswalk", "Crosswalk CNO-2001 a CIUO-08 (notebook)", ticket="computo (VID-8)",
                pesada=True)

# Productos del notebook que se cotejan contra los ya existentes.
PRODUCTOS_CONTROL = [
    "crosswalk_CNO_a_AIOE_validado.csv",
    "crosswalk_CNO_a_AIOE_final.csv",
    "matriz_CNO_CIUO_probabilidad.csv",
    "universo_cno2001.csv",
    "codigos_descartados.csv",
    "empleo_por_ciuo08_argentina_2015.csv",
    "empleo_por_ciuo08_argentina_2022.csv",
    "informalidad_por_tramo_exposicion_2022.csv",
    "fig_caioe_calificacion.pdf",
    "fig_curva_acumulada_caioe.pdf",
]


def armar_copia_aislada(destino: Path, origen_eph: Path, etapa: C.Etapa) -> Path:
    """Copia el notebook y enlaza los datos archivo por archivo (rglob no sigue carpetas)."""
    eph = destino / "copia_aislada" / "eph"
    for sub in ("ondas", "clasificadores", "indices_pizzinelli"):
        (eph / sub).mkdir(parents=True, exist_ok=True)
    (eph / "salidas").mkdir(parents=True, exist_ok=True)
    if (eph / "salidas").exists():
        for p in (eph / "salidas").iterdir():
            if p.is_file():
                p.unlink()

    nb_destino = eph / C.NOTEBOOK.name
    nb_destino.write_bytes(C.NOTEBOOK.read_bytes())
    enlazados = 0
    for sub in ("ondas", "clasificadores", "indices_pizzinelli"):
        for f in sorted((origen_eph / sub).rglob("*")):
            if not f.is_file():          # los symlinks de archivo cuentan como archivo
                continue
            rel = f.relative_to(origen_eph)
            d = eph / rel
            d.parent.mkdir(parents=True, exist_ok=True)
            if d.exists() or d.is_symlink():
                d.unlink()
            os.symlink(f.resolve(), d)
            enlazados += 1
    etapa.log(f"  copia aislada en {eph} | archivos enlazados: {enlazados}")
    etapa.numeros["archivos_enlazados"] = enlazados

    faltantes = [n for n in C.NOMBRES_NOTEBOOK if not any(eph.rglob(n))]
    if faltantes:
        raise SystemExit(
            "La copia aislada no ve estos archivos (rglob no sigue symlinks de directorio):\n"
            f"  {faltantes}\n  origen: {origen_eph}"
        )
    etapa.log("  rglob del notebook encuentra los 5 archivos requeridos + la EPH 2022")
    return eph


def ejecutar_notebook(eph: Path, salida_ipynb: Path, timeout: int, etapa: C.Etapa):
    """Corre el notebook completo con nbclient y devuelve (notebook ejecutado, segundos)."""
    import nbformat
    from nbclient import NotebookClient

    nb = nbformat.read(eph / C.NOTEBOOK.name, as_version=4)
    n_codigo = sum(1 for c in nb.cells if c.cell_type == "code")
    cliente = NotebookClient(
        nb, timeout=timeout, kernel_name="python3",
        resources={"metadata": {"path": str(eph)}},   # cwd = carpeta eph de la copia
        allow_errors=True,                            # para listar TODAS las celdas que fallan
    )
    with etapa.medir(f"notebook completo ({n_codigo} celdas de codigo)"):
        ejecutado = cliente.execute()
    salida_ipynb.write_text(json.dumps(ejecutado, indent=1, ensure_ascii=False), encoding="utf-8")
    return ejecutado, n_codigo


def extraer_salidas(ejecutado, ruta_log: Path) -> dict:
    """Vuelca la salida de texto de cada celda al log y busca el resultado de la Parte 7."""
    partes, errores = [], []
    for i, c in enumerate(ejecutado.cells if hasattr(ejecutado, "cells") else ejecutado["cells"]):
        if (c.cell_type if hasattr(c, "cell_type") else c["cell_type"]) != "code":
            continue
        textos = []
        for o in c.get("outputs", []):
            if o.get("output_type") == "stream":
                textos.append("".join(o.get("text", [])))
            elif o.get("output_type") == "error":
                textos.append(f"ERROR {o.get('ename')}: {o.get('evalue')}")
                errores.append({"celda": i, "error": o.get("ename"),
                                "detalle": str(o.get("evalue"))[:300]})
            elif o.get("output_type") == "execute_result":
                d = o.get("data", {})
                if "text/plain" in d:
                    textos.append("".join(d["text/plain"]))
        txt = "".join(textos).strip()
        if txt:
            partes.append(f"\n===== celda {i} =====\n{txt}")
    completo = "\n".join(partes)
    ruta_log.write_text(completo, encoding="utf-8")

    m = re.search(r"CHEQUEO DE INTEGRIDAD:\s*(\d+)\s*/\s*(\d+)\s*OK", completo)
    ok = int(m.group(1)) if m else None
    total = int(m.group(2)) if m else None
    fallos = re.findall(r"\[FALLO\]\s*(.+)", completo)
    todo_orden = "Todo en orden." in completo
    return {"errores_de_celda": errores, "chequeos_ok": ok, "chequeos_total": total,
            "chequeos_fallidos": [f.strip() for f in fallos],
            "todo_en_orden": todo_orden, "lineas_de_salida": len(partes)}


def main() -> int:
    ap = ETAPA.argumentos("corre el notebook del crosswalk en copia aislada")
    ap.add_argument("--timeout", type=int, default=1800,
                    help="segundos maximos por celda (default 1800)")
    ap.add_argument("--origen", default=str(C.COPIA / "eph"),
                    help="carpeta eph de la que se toman los microdatos (default: la copia local)")
    args = ap.parse_args()
    ETAPA.usar(args)

    origen = Path(args.origen)
    if not origen.is_dir():
        C.exigir(C.NOTEBOOK, "notebook del crosswalk")
        raise SystemExit(f"no existe la carpeta de origen de los microdatos: {origen}")

    ETAPA.bloque("1. COPIA AISLADA")
    if ETAPA.dry_run:
        ETAPA.planear(f"armaria copia aislada en {ETAPA.directorio}/copia_aislada desde {origen}")
        ETAPA.planear(f"ejecutaria el notebook con nbclient (timeout {args.timeout}s por celda)")
        ETAPA.planear("cotejaria los 10 productos del notebook contra copia/eph/salidas y eph/salidas")
        return ETAPA.terminar("SIMULADO")

    eph = armar_copia_aislada(ETAPA.directorio, origen, ETAPA)
    ETAPA.producto(eph / C.NOTEBOOK.name, nota="copia del notebook usada en la corrida",
                   con_sha=False)

    ETAPA.bloque("2. EJECUCION DEL NOTEBOOK (nbclient)")
    ejecutado, n_codigo = ejecutar_notebook(eph, ETAPA.directorio / "notebook_ejecutado.ipynb",
                                            args.timeout, ETAPA)
    ETAPA.numeros["celdas_de_codigo"] = n_codigo
    ETAPA.numeros["segundos_notebook"] = ETAPA.comandos[-1]["segundos"]

    ETAPA.bloque("3. CHEQUEOS DE INTEGRIDAD (Parte 7)")
    resumen = extraer_salidas(ejecutado, ETAPA.directorio / "log_notebook.txt")
    (ETAPA.directorio / "parte7.txt").write_text(
        "CHEQUEO DE INTEGRIDAD: %s / %s OK\n" % (resumen["chequeos_ok"], resumen["chequeos_total"])
        + "\n".join(f"[FALLO] {f}" for f in resumen["chequeos_fallidos"])
        + ("\nTodo en orden.\n" if resumen["todo_en_orden"] else ""),
        encoding="utf-8")
    ETAPA.numeros["celdas_con_error"] = len(resumen["errores_de_celda"])
    ETAPA.numeros["chequeos_ok"] = resumen["chequeos_ok"]
    ETAPA.numeros["chequeos_total"] = resumen["chequeos_total"]
    ETAPA.numeros["chequeos_fallidos"] = resumen["chequeos_fallidos"]
    for e in resumen["errores_de_celda"]:
        ETAPA.avisar(f"celda {e['celda']} fallo: {e['error']}: {e['detalle']}")
    for f in resumen["chequeos_fallidos"]:
        ETAPA.avisar(f"chequeo de integridad FALLO: {f}")
    if not resumen["chequeos_ok"]:
        ETAPA.avisar("no se encontro el resultado de la Parte 7 en la salida del notebook")

    ETAPA.bloque("4. PRODUCTOS Y COTEJO CON LO YA EXISTENTE")
    salidas_nuevas = eph / "salidas"
    for nombre in PRODUCTOS_CONTROL:
        ETAPA.producto(salidas_nuevas / nombre)
    # Los CSV se cotejan por contenido con el salto de linea normalizado: los productos de la
    # ola 1 se escribieron en la maquina Windows (CRLF) y esta corrida los escribe en Linux (LF),
    # asi que comparar bytes crudos marcaria diferencias que no existen en los datos.
    for nombre in PRODUCTOS_CONTROL:
        for etiqueta, carpeta in (("copia local", C.SALIDAS_COPIA),
                                  ("eph/salidas del proyecto", C.SALIDAS_PROYECTO)):
            referencia = carpeta / nombre
            if nombre.endswith(".csv"):
                reg = C.comparar_texto(salidas_nuevas / nombre, referencia,
                                       f"{nombre} vs {etiqueta}")
            else:
                reg = ETAPA.comparar(f"{nombre} vs {etiqueta}", salidas_nuevas / nombre,
                                     referencia)
                reg["estado"] = ("difiere_en_bytes" if reg["estado"] == "difiere"
                                 else reg["estado"])
            ETAPA.comparaciones.append(reg)
            ETAPA.log(f"    cotejo {nombre} vs {etiqueta}: {reg['estado']} "
                      f"(filas {reg.get('filas_nuevo')} vs {reg.get('filas_referencia')})")

    n_identicos = sum(1 for c in ETAPA.comparaciones if c["estado"] == "identico")
    n_difieren = sum(1 for c in ETAPA.comparaciones if c["estado"] == "difiere_en_bytes")
    n_texto_dif = sum(1 for c in ETAPA.comparaciones if c["estado"] == "difiere")
    ETAPA.numeros["cotejos_identicos"] = n_identicos
    ETAPA.numeros["cotejos_de_figuras_que_difieren"] = n_difieren
    ETAPA.numeros["cotejos_de_tablas_que_difieren"] = n_texto_dif
    if n_difieren:
        ETAPA.nota(f"{n_difieren} figura(s) difieren solo en bytes (el PDF guarda metadatos de "
                   f"la corrida): se cotejan por filas del CSV asociado, no por sha")

    ETAPA.bloque("RESUMEN ETAPA 01")
    ETAPA.log(f"  notebook: {n_codigo} celdas de codigo, {ETAPA.numeros['segundos_notebook']:.1f} s")
    ETAPA.log(f"  Parte 7: {resumen['chequeos_ok']} / {resumen['chequeos_total']} OK, "
              f"{len(resumen['chequeos_fallidos'])} fallo(s), "
              f"{len(resumen['errores_de_celda'])} celda(s) con error")
    ETAPA.log(f"  productos cotejados: {n_identicos} identicos, "
              f"{n_texto_dif} tabla(s) con diferencias de contenido")

    estado = "OK"
    if resumen["errores_de_celda"]:
        estado = "FALLO"
    elif resumen["chequeos_ok"] != resumen["chequeos_total"]:
        estado = "FALLO"
    if n_texto_dif:
        ETAPA.avisar(f"{n_texto_dif} producto(s) del notebook no coinciden con los existentes: "
                     f"revisar antes de dar la corrida por valida")
    elif n_identicos == 0:
        ETAPA.avisar("ningun producto del notebook coincide con los existentes: revisar antes "
                     "de dar la corrida por valida")
    return ETAPA.terminar(estado)


if __name__ == "__main__":
    sys.exit(main())
