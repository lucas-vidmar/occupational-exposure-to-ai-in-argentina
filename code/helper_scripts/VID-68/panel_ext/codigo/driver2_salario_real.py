# -*- coding: utf-8 -*-
"""
VID-68 / panel_ext - Paso 2: extiende `salario_horario_real` a 2017 con el IPC regional
extendido (metodo de VID-41), sobre el panel extendido de DOS ondas del paso 1.

No reimplementa nada: carga la copia congelada `VID-41/script_panel_ext_copia.py` y el
script `VID-41/reconstruir_salario_real_ext.py`, y le redirige EN MEMORIA las rutas:
  - el crosswalk que lee el modulo del panel -> matriz de DOS ondas
  - VID39DIR (control de reproduccion y referencia) -> salida del paso 1
  - VID41 (insumos IPC + salidas) -> directorio de trabajo (con los insumos copiados)
"""
from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

RAIZ = Path("/home/lucas/tesis-agentes")
WORK = RAIZ / "VID-68" / "panel_ext_work"
OUT_VID39 = WORK / "out_vid39"
OUT_VID41 = WORK / "out_vid41"
CW_NUEVO = RAIZ / "VID-68" / "insumos_dos_ondas" / "crosswalk_CNO_a_AIOE_validado.csv"


def cargar(ruta: Path, nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


if __name__ == "__main__":
    OUT_VID41.mkdir(parents=True, exist_ok=True)
    # los insumos IPC del paso 2 se leen del dir de VID-41; se copian al de trabajo
    for f in ["ipc_regional_extendido.csv", "deflactor_trimestral_pre2018.csv"]:
        shutil.copy2(RAIZ / "VID-41" / f, OUT_VID41 / f)

    recon = cargar(RAIZ / "VID-41" / "reconstruir_salario_real_ext.py", "recon_vid41")
    panelmod = cargar(RAIZ / "VID-41" / "script_panel_ext_copia.py", "panel_ext_copia")

    # redireccion de paths
    panelmod.SALIDAS = RAIZ / "VID-68" / "insumos_dos_ondas"
    panelmod.VID39 = OUT_VID39
    recon.cargar_modulo = lambda: panelmod
    recon.VID41 = OUT_VID41
    recon.VID39DIR = OUT_VID39

    print(f"[driver2] crosswalk del modulo: {panelmod.SALIDAS / 'crosswalk_CNO_a_AIOE_validado.csv'}")
    print(f"[driver2] VID39DIR (control): {recon.VID39DIR}")
    print(f"[driver2] VID41 (salidas): {recon.VID41}")
    rc = recon.main()
    print(f"EXIT={rc}")
    raise SystemExit(rc if isinstance(rc, int) else 0)
