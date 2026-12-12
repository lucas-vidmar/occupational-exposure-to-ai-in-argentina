# -*- coding: utf-8 -*-
"""
_matriz.py - especificacion activa de la matriz de correspondencia CNO-2001 -> CIUO-08.

Que resuelve
------------
El proyecto tiene dos versiones de la matriz CNO -> CIUO-08:

  * `una_onda`  (DEFAULT): la estimada y publicada con la onda 2015 T2 de doble
    codificacion, validada por el notebook: 394 codigos CNO, 159 confiables. Es la
    especificacion con la que se entrego la ola 1 y la que reproduce el pipeline tal como
    estaba; **sigue siendo el default** para no romper la reproducibilidad de lo entregado.
  * `dos_ondas`: la estimada con las DOS ondas de doble codificacion de 2015 (T1 + T2),
    restringida al universo validado de 443 codigos (200 confiables). Es la especificacion
    principal del proyecto por decision de VID-64 (`VID-64/DECISION.md`), pero se activa
    solo por parametro explicito porque cambia los productos aguas abajo (panel, event
    study y figura 4).

Como se activa
--------------
    TESIS_MATRIZ=dos_ondas bash pipeline/run_all.sh --desde 04

La matriz de dos ondas no sale del notebook (que estima el crosswalk sobre 2015 T2): sale
de los productos de VID-36, recortados al universo validado por
`~/tesis-agentes/VID-68/preparar_crosswalk_VID68.py`, que deja los archivos con los nombres
que el resto del pipeline y el script del panel ya esperan:

    <TESIS_INSUMOS_DOS_ONDAS>/crosswalk_CNO_a_AIOE_validado.csv
    <TESIS_INSUMOS_DOS_ONDAS>/matriz_CNO_CIUO_probabilidad.csv
    <TESIS_INSUMOS_DOS_ONDAS>/procedencia.json

`TESIS_INSUMOS_DOS_ONDAS` es configurable (default `~/tesis-agentes/VID-68/insumos_dos_ondas`).

Regla que no se toca: esta capa NUNCA escribe en `eph/salidas/` ni en `data/` del proyecto.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

RAIZ = Path(os.environ.get("TESIS_RAIZ", "/home/lucas/tesis-agentes"))
COPIA = RAIZ / "copia"
SALIDAS_COPIA = COPIA / "eph" / "salidas"

UNA_ONDA = "una_onda"
DOS_ONDAS = "dos_ondas"
ESPECIFICACION = os.environ.get("TESIS_MATRIZ", UNA_ONDA).strip().lower()
if ESPECIFICACION not in (UNA_ONDA, DOS_ONDAS):
    raise SystemExit(
        f"TESIS_MATRIZ={ESPECIFICACION!r} no es una especificacion valida.\n"
        f"  -> usar {UNA_ONDA} (default) o {DOS_ONDAS}."
    )

INSUMOS_DOS_ONDAS = Path(os.environ.get(
    "TESIS_INSUMOS_DOS_ONDAS", str(RAIZ / "VID-68" / "insumos_dos_ondas")))
PREPARADOR = RAIZ / "VID-68" / "preparar_crosswalk_VID68.py"

TITULOS = {
    UNA_ONDA: "una onda (2015 T2, matriz publicada, 394 codigos CNO)",
    DOS_ONDAS: "dos ondas (2015 T1 + T2, universo validado, 443 codigos CNO)",
}

# Numeros que el proyecto tiene documentados para cada especificacion. El control de la
# etapa 07 los usa como referencia: en `una_onda` son los de la ola 1 (CLAUDE.md/AGENTS.md,
# seccion 8); en `dos_ondas`, los que VID-64 regenero en avances/VID-64/DECISION.md.
DOCUMENTADO = {
    UNA_ONDA: {
        "crosswalk_codigos": 394,
        "crosswalk_confiables": 159,
        "cobertura_2015_T2_pct": 99.34,
        "cobertura_2022_T2_pct": 95.22,
        "argentina_2022_principal": {"AIOE": (42.5, 25.9), "C-AIOE": (41.1, 25.2)},
        "fuente": "ola 1 (notebook sobre 2015 T2)",
    },
    DOS_ONDAS: {
        "crosswalk_codigos": 443,
        "crosswalk_confiables": 200,
        "cobertura_2015_T2_pct": 99.34,   # la matriz de dos ondas no cambia la cobertura de 2015
        "cobertura_2022_T2_pct": 96.13,   # VID-64, DECISION.md apartado 3
        "argentina_2022_principal": {"AIOE": (43.0, 24.8), "C-AIOE": (42.8, 25.4)},
        "fuente": "VID-64/DECISION.md (matriz de dos ondas, universo validado de 443 codigos)",
    },
}


def es_dos_ondas() -> bool:
    """True si la corrida usa la matriz de dos ondas (universo validado de 443 codigos)."""
    return ESPECIFICACION == DOS_ONDAS


def crosswalk_activo() -> Path:
    """Crosswalk CNO -> AIOE/theta/C-AIOE de la especificacion activa."""
    if es_dos_ondas():
        return INSUMOS_DOS_ONDAS / "crosswalk_CNO_a_AIOE_validado.csv"
    return SALIDAS_COPIA / "crosswalk_CNO_a_AIOE_validado.csv"


def matriz_activa() -> Path:
    """Matriz larga CNO x CIUO x probabilidad de la especificacion activa."""
    if es_dos_ondas():
        return INSUMOS_DOS_ONDAS / "matriz_CNO_CIUO_probabilidad.csv"
    return SALIDAS_COPIA / "matriz_CNO_CIUO_probabilidad.csv"


def exigir_insumos() -> None:
    """Corta con instrucciones si faltan los insumos de la especificacion activa."""
    faltan = [p for p in (crosswalk_activo(), matriz_activa()) if not p.is_file()]
    if not faltan:
        return
    raise SystemExit(
        "FALTAN los insumos de la matriz de dos ondas:\n"
        + "\n".join(f"  - {p}" for p in faltan)
        + f"\n  -> generarlos con: {PREPARADOR}\n"
        + "  -> o apuntar TESIS_INSUMOS_DOS_ONDAS al directorio que los contiene."
    )


def procedencia() -> dict:
    """Procedencia de los insumos de dos ondas (o None en la especificacion de una onda)."""
    f = INSUMOS_DOS_ONDAS / "procedencia.json"
    if not es_dos_ondas() or not f.is_file():
        return {}
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except Exception as e:
        return {"error": f"no se pudo leer {f}: {type(e).__name__}: {e}"}


def resumen() -> dict:
    """Ficha de la especificacion activa para el reporte de cada etapa."""
    d = {
        "especificacion": ESPECIFICACION,
        "titulo": TITULOS[ESPECIFICACION],
        "crosswalk": str(crosswalk_activo()),
        "matriz": str(matriz_activa()),
        "documentado": DOCUMENTADO[ESPECIFICACION],
    }
    if es_dos_ondas():
        d["insumos_dos_ondas"] = str(INSUMOS_DOS_ONDAS)
    return d
