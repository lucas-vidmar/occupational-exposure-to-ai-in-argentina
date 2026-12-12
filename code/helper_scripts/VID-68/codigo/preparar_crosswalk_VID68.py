# -*- coding: utf-8 -*-
"""
VID-68 - Materializa la matriz de correspondencia CNO-2001 -> CIUO-08 de DOS ondas
(2015 T1 + 2015 T2) restringida al universo validado de 443 codigos, en el formato
exacto que consumen el pipeline y el script del panel de VID-23.

Por que existe
--------------
La decision de VID-64 (DECISION.md) adopta como especificacion principal del proyecto la
matriz estimada con las DOS ondas de doble codificacion de 2015, restringida al universo
que pasa la validacion oficial:

    482 codigos de la matriz de dos ondas (VID-36)
  -  14 codigos que la validacion oficial ya descartaba con la muestra de 2015 T2
  -  25 codigos que rechaza VID-64 (4 inexistentes en el clasificador + 21 con destino
       principal empirico fuera del grupo CIUO-08 de la tabla oficial)
  = 443 codigos

VID-64 produce la lista de los 25 rechazados y los numeros del capitulo 4, pero NO deja el
archivo de la matriz restringida en el formato del pipeline. Este script lo produce, sin
recalcular nada: filtra los productos que VID-36 ya dejo en disco y deja constancia de la
procedencia (sha256 de cada insumo).

Salidas (en VID-68/insumos_dos_ondas/)
--------------------------------------
    crosswalk_CNO_a_AIOE_validado.csv    CNO x aioe/theta/C-AIOE (443 codigos) - el nombre
                                         que el script del panel espera leer
    matriz_CNO_CIUO_probabilidad.csv     matriz larga CNO x CIUO x probabilidad (443 codigos)
    universo_443.csv                     los 443 codigos, con la marca de por que estan
    procedencia.json                     insumos, sha256 y recuentos
    log.txt

Reproducir
----------
    /home/lucas/tesis-agentes/.venv/bin/python /home/lucas/tesis-agentes/VID-68/preparar_crosswalk_VID68.py
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pandas as pd

RAIZ = Path("/home/lucas/tesis-agentes")
S36 = RAIZ / "VID-36" / "salidas"
S64 = RAIZ / "VID-64" / "salidas"
DEST = RAIZ / "VID-68" / "insumos_dos_ondas"
LOG = []

# Los 14 codigos que la validacion oficial del notebook ya descartaba con la muestra de
# 2015 T2. Es la misma constante que usa VID-64/regenerar_capitulo4.py.
DESCARTADOS = {"06002", "33333", "45662", "48203", "49202", "55312", "59313", "73113",
               "74314", "81101", "81121", "81123", "81323", "99999"}


def log(*a) -> None:
    t = " ".join(str(x) for x in a)
    print(t, flush=True)
    LOG.append(t)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for trozo in iter(lambda: fh.read(1 << 20), b""):
            h.update(trozo)
    return h.hexdigest()


def main() -> int:
    DEST.mkdir(parents=True, exist_ok=True)
    log(f"VID-68 - matriz CNO->CIUO-08 de dos ondas, universo validado de 443 codigos")
    log(f"destino: {DEST}")

    # ---------------------------------------------------------------- universo validado
    val = pd.read_csv(S64 / "validacion_74_codigos.csv", sep=";", dtype=str)
    val["pp04d_cod"] = val["pp04d_cod"].astype(str).str.strip().str.zfill(5)
    rechazados = set(val.loc[val.veredicto == "RECHAZADO", "pp04d_cod"])
    aceptados = set(val.loc[val.veredicto == "ACEPTADO", "pp04d_cod"])
    fuera = DESCARTADOS | rechazados
    log(f"validacion VID-64: {len(val)} codigos nuevos -> {len(aceptados)} aceptados, "
        f"{len(rechazados)} rechazados; {len(DESCARTADOS)} descartados por la validacion oficial")

    # ------------------------------------------------------- productos de VID-36 en disco
    cw_ambas = pd.read_csv(S36 / "crosswalk_CNO_a_AIOE_2015_ambas.csv", sep=";", dtype=str)
    cw_t2 = pd.read_csv(S36 / "crosswalk_CNO_a_AIOE_2015_T2.csv", sep=";", dtype=str)
    m_ambas = pd.read_csv(S36 / "matriz_CNO_CIUO_2015_ambas.csv", sep=";", dtype=str)
    for d in (cw_ambas, cw_t2, m_ambas):
        d["pp04d_cod"] = d["pp04d_cod"].astype(str).str.strip().str.zfill(5)

    u_ambas = set(m_ambas["pp04d_cod"])
    u_t2 = set(cw_t2["pp04d_cod"])
    log(f"matriz de dos ondas: {len(u_ambas)} codigos CNO, {len(m_ambas)} celdas")
    log(f"crosswalk de 2015 T2 (publicado): {len(u_t2)} codigos CNO")

    faltan_descartados = DESCARTADOS - u_ambas
    if faltan_descartados:
        log(f"OJO: descartados que no estan en la matriz de dos ondas: {sorted(faltan_descartados)}")
    faltan_rechazados = rechazados - u_ambas
    if faltan_rechazados:
        log(f"OJO: rechazados que no estan en la matriz de dos ondas: {sorted(faltan_rechazados)}")

    u_adoptado = sorted(u_ambas - fuera)
    log(f"universo adoptado: {len(u_ambas)} - {len(fuera & u_ambas)} = {len(u_adoptado)} codigos")
    assert len(u_adoptado) == 443, f"el universo adoptado deberia tener 443 codigos, tiene {len(u_adoptado)}"

    # el universo publicado (2015 T2 sin los 14 descartados) tiene que seguir siendo 394
    u_publicado = sorted(u_t2 - DESCARTADOS)
    log(f"control: universo publicado (2015 T2 sin descartados) = {len(u_publicado)} codigos")
    assert len(u_publicado) == 394, "el universo publicado deberia tener 394 codigos"

    # ------------------------------------------------------------- recortes y escritura
    cw = cw_ambas[cw_ambas["pp04d_cod"].isin(set(u_adoptado))].copy()
    mx = m_ambas[m_ambas["pp04d_cod"].isin(set(u_adoptado))].copy()
    assert cw["pp04d_cod"].nunique() == 443 and len(cw) == 443, "el crosswalk no quedo en 443 filas"
    assert mx["pp04d_cod"].nunique() == 443, "la matriz no quedo en 443 codigos"
    cw = cw.sort_values("pp04d_cod").reset_index(drop=True)
    mx = mx.sort_values(["pp04d_cod", "pp04d_ciuo"]).reset_index(drop=True)

    # Las probabilidades tienen que seguir sumando 1 por CNO (el recorte no toca celdas).
    prob = pd.to_numeric(mx["probabilidad"].astype(str).str.replace(",", ".", regex=False),
                         errors="coerce")
    suma = prob.groupby(mx["pp04d_cod"]).sum()
    malos = int((suma.sub(1).abs() > 1e-6).sum())
    log(f"control: {malos} CNO con probabilidades que no suman 1 (debe ser 0)")

    confiables = cw["confiable"].astype(str).str.strip().str.lower().eq("true")
    log(f"codigos confiables (bandera del crosswalk de dos ondas): {int(confiables.sum())} "
        f"(publicado 2015 T2: 159)")

    ruta_cw = DEST / "crosswalk_CNO_a_AIOE_validado.csv"
    ruta_mx = DEST / "matriz_CNO_CIUO_probabilidad.csv"
    cw.to_csv(ruta_cw, index=False, sep=";")
    mx.to_csv(ruta_mx, index=False, sep=";")

    universo = pd.DataFrame({
        "pp04d_cod": u_adoptado,
        "origen": ["dos_ondas"] * len(u_adoptado),
        "nuevo_vs_2015_T2": ["si" if c not in u_t2 else "no" for c in u_adoptado],
        "rechazado_por_VID64": ["si" if c in rechazados else "no" for c in u_adoptado],
        "descartado_por_validacion_oficial": ["si" if c in DESCARTADOS else "no" for c in u_adoptado],
    }).sort_values("pp04d_cod").reset_index(drop=True)
    universo.to_csv(DEST / "universo_443.csv", index=False, sep=";")
    log(f"codigos nuevos respecto de 2015 T2: {int(universo['nuevo_vs_2015_T2'].eq('si').sum())}")

    procedencia = {
        "ticket": "VID-68",
        "que_es": "matriz CNO-2001 -> CIUO-08 de las dos ondas de doble codificacion de 2015 "
                  "(T1 + T2), restringida al universo validado de 443 codigos",
        "decision": "VID-64/DECISION.md (especificacion principal del proyecto)",
        "insumos": {
            "crosswalk_dos_ondas": {"ruta": str(S36 / "crosswalk_CNO_a_AIOE_2015_ambas.csv"),
                                    "sha256": sha256(S36 / "crosswalk_CNO_a_AIOE_2015_ambas.csv"),
                                    "codigos": len(u_ambas)},
            "matriz_dos_ondas": {"ruta": str(S36 / "matriz_CNO_CIUO_2015_ambas.csv"),
                                 "sha256": sha256(S36 / "matriz_CNO_CIUO_2015_ambas.csv"),
                                 "codigos": len(u_ambas), "celdas": int(len(m_ambas))},
            "validacion_74": {"ruta": str(S64 / "validacion_74_codigos.csv"),
                              "sha256": sha256(S64 / "validacion_74_codigos.csv"),
                              "aceptados": len(aceptados), "rechazados": len(rechazados)},
        },
        "recorte": {
            "descartados_por_validacion_oficial": sorted(DESCARTADOS),
            "rechazados_por_VID64": sorted(rechazados),
            "codigos_resultantes": len(u_adoptado),
        },
        "productos": {
            ruta_cw.name: {"filas": int(len(cw)), "codigos": int(cw["pp04d_cod"].nunique()),
                           "sha256": sha256(ruta_cw), "bytes": ruta_cw.stat().st_size},
            ruta_mx.name: {"filas": int(len(mx)), "codigos": int(mx["pp04d_cod"].nunique()),
                           "sha256": sha256(ruta_mx), "bytes": ruta_mx.stat().st_size},
        },
        "confiables": int(confiables.sum()),
        "fecha": datetime.now().isoformat(timespec="seconds"),
    }
    (DEST / "procedencia.json").write_text(json.dumps(procedencia, indent=2, ensure_ascii=False),
                                           encoding="utf-8")
    (DEST / "log.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")

    log(f"\nproductos: {ruta_cw.name} ({len(cw)} filas), {ruta_mx.name} ({len(mx)} celdas), "
        f"universo_443.csv, procedencia.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
