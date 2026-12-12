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
        "lambda_total": 0.7657648058414239,
        "factor_atenuacion": 1.3058839899297774,   # 1/lambda_total, VID-13
        "fuente_factor_atenuacion": ("eph/salidas/bootstrap_atenuacion_VID13.csv "
                                     "(VID-13, matriz de 2015 T2)"),
        "fuente": "ola 1 (notebook sobre 2015 T2)",
    },
    DOS_ONDAS: {
        "crosswalk_codigos": 443,
        "crosswalk_confiables": 200,
        "cobertura_2015_T2_pct": 99.34,   # la matriz de dos ondas no cambia la cobertura de 2015
        "cobertura_2022_T2_pct": 96.13,   # VID-64, DECISION.md apartado 3
        "argentina_2022_principal": {"AIOE": (43.0, 24.8), "C-AIOE": (42.8, 25.4)},
        "lambda_total": 0.7764763063150593,
        "factor_atenuacion": 1.2878693037598559,   # 1/lambda_total, VID-68 / 03bis
        "fuente_factor_atenuacion": ("avances/VID-68/bootstrap_dos_ondas/"
                                     "bootstrap_dos_ondas_atenuacion.csv (VID-68 / 03bis, "
                                     "universo validado de 443 codigos)"),
        "fuente": "VID-64/DECISION.md (matriz de dos ondas, universo validado de 443 codigos)",
    },
}

# Nombre del producto de atenuacion que deja el bootstrap de cada especificacion dentro del
# directorio de corrida, y de las etapas que lo producen. La etapa 05 lee de aca el factor
# 1/lambda_total que le corresponde a la matriz de ESA corrida (nunca uno fijo).
ETAPA_BOOTSTRAP = {UNA_ONDA: "03_bootstrap", DOS_ONDAS: "03bis_bootstrap_dos_ondas"}
PRODUCTO_ATENUACION = {UNA_ONDA: "bootstrap_atenuacion_VID13.csv",
                       DOS_ONDAS: "bootstrap_dos_ondas_atenuacion.csv"}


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


def rutas_atenuacion(run_dir=None) -> list:
    """Rutas candidatas del producto de atenuacion de la especificacion activa, en orden.

    Primero el producto que dejo el bootstrap de ESTA corrida (etapa 03 o 03bis); si la corrida
    no lo incluyo, la copia de referencia ya entregada. Devuelve solo las que existen.
    """
    candidatas = []
    if run_dir is not None:
        candidatas.append(Path(run_dir) / ETAPA_BOOTSTRAP[ESPECIFICACION]
                          / PRODUCTO_ATENUACION[ESPECIFICACION])
    if es_dos_ondas():
        candidatas.append(Path(__file__).resolve().parent.parent / "avances" / "VID-68"
                          / "bootstrap_dos_ondas" / PRODUCTO_ATENUACION[DOS_ONDAS])
    else:
        candidatas.append(SALIDAS_COPIA / PRODUCTO_ATENUACION[UNA_ONDA])
    return [p for p in candidatas if Path(p).is_file()]


def _lambda_total(ruta: Path):
    """lambda_total de un CSV de atenuacion (componente;valor, separador ';' y coma decimal)."""
    import csv

    with open(ruta, newline="", encoding="utf-8-sig") as fh:
        for fila in csv.DictReader(fh, delimiter=";"):
            if (fila.get("componente") or "").strip() == "lambda_total":
                return float((fila.get("valor") or "").replace(",", ".").strip())
    return None


def factor_atenuacion(run_dir=None) -> dict:
    """Factor 1/lambda_total de la matriz de ESTA corrida, con su fuente.

    El factor de atenuacion por error de medicion no es una constante del pipeline: depende de la
    matriz de correspondencia activa. La matriz de una onda (2015 T2, 394 codigos) da
    lambda_total = 0,765765 -> factor 1,305884; la de dos ondas (2015 T1+T2, 443 codigos) da
    lambda_total = 0,776476 -> factor 1,287869. La etapa 05 lo lee de aca, del producto que dejo
    el bootstrap de la especificacion activa, y nunca de un valor fijo en el codigo.
    """
    doc = DOCUMENTADO[ESPECIFICACION]
    ruta = (rutas_atenuacion(run_dir) or [None])[0]
    lam = _lambda_total(ruta) if ruta is not None else None
    factor = (1.0 / lam) if lam else doc["factor_atenuacion"]
    return {
        "especificacion": ESPECIFICACION,
        "lambda_total": lam if lam else doc["lambda_total"],
        "factor_atenuacion": factor,
        "fuente": (str(ruta) if ruta is not None else doc["fuente_factor_atenuacion"]),
        "origen": ("producto de la corrida" if ruta is not None
                   and run_dir is not None and str(ruta).startswith(str(run_dir))
                   else "referencia ya entregada"),
        "documentado_lambda_total": doc["lambda_total"],
        "documentado_factor_atenuacion": doc["factor_atenuacion"],
        "coincide_con_documentado": bool(abs(factor - doc["factor_atenuacion"]) < 1e-6),
    }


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
