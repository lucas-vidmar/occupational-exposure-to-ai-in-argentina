# -*- coding: utf-8 -*-
"""
VID-68 / panel_ext - Paso 1: regenera el panel EXTENDIDO (39 ondas, 2016_T2..2025_T4)
con la matriz de DOS ondas, sin editar el script de VID-39.

Mecanismo: `_sandbox.ejecutar` corre `VID-39/script_panel_ext.py` tal como esta en disco,
redirigiendo EN MEMORIA:
  - la LECTURA del crosswalk (copia/eph/salidas/... = 1 onda, 394 codigos)
    -> VID-68/insumos_dos_ondas/... (2 ondas, 443 codigos)
  - la ESCRITURA del directorio VID-39 -> el directorio de trabajo en el NVMe.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

RAIZ = Path("/home/lucas/tesis-agentes")
WORK = RAIZ / "VID-68" / "panel_ext_work"
PIPE = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis") / "pipeline"

CW_VIEJO = RAIZ / "copia" / "eph" / "salidas" / "crosswalk_CNO_a_AIOE_validado.csv"
CW_NUEVO = RAIZ / "VID-68" / "insumos_dos_ondas" / "crosswalk_CNO_a_AIOE_validado.csv"
OUT_VID39 = WORK / "out_vid39"

sys.path.insert(0, str(WORK))
import _sandbox as SB  # noqa: E402

if __name__ == "__main__":
    assert CW_NUEVO.is_file(), f"falta el crosswalk de dos ondas: {CW_NUEVO}"
    OUT_VID39.mkdir(parents=True, exist_ok=True)
    log_path = WORK / "log_paso1_panel_ext.txt"
    fh = open(log_path, "w", encoding="utf-8")

    def log(t):
        print(t, flush=True)
        fh.write(t + "\n")
        fh.flush()

    log("VID-68/panel_ext paso 1: panel extendido 39 ondas con la matriz de DOS ondas")
    rc = SB.ejecutar(RAIZ / "VID-39" / "script_panel_ext.py",
                     lectura={CW_VIEJO: CW_NUEVO},
                     escritura={RAIZ / "VID-39": OUT_VID39},
                     cwd=RAIZ / "VID-39", log=log)
    fh.close()
    print(f"EXIT={rc}")
    raise SystemExit(rc)
