# -*- coding: utf-8 -*-
"""
VID-17 - Consolida las 8 curvas en un unico CSV y copia los productos finales a
OneDrive/eph/salidas (solo archivos nuevos, con prefijo propio: no sobrescribe nada).
"""
import shutil
from pathlib import Path
import pandas as pd

MI  = Path("/home/lucas/tesis-agentes/VID-17")
SAL = MI / "salidas"
DEST_EPH = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis/eph/salidas")
AV17 = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis/avances/VID-17")
AV16 = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis/avances/VID-16")
for d in (AV17, AV16):
    d.mkdir(parents=True, exist_ok=True)

# --- consolidar curvas (idempotente: si ya estan consolidadas, no hace nada)
partes = []
for f in sorted(SAL.glob("tabla_percentiles_curva_*.csv")):
    partes.append(pd.read_csv(f, sep=";", decimal=","))
ruta_curvas = SAL / "tabla_percentiles_curvas_completas.csv"
if partes:
    curvas = pd.concat(partes, ignore_index=True)
    curvas = curvas[["anio", "muestra", "indice", "pct", "acum"]].sort_values(
        ["anio", "muestra", "indice", "pct"])
    assert curvas["acum"].notna().all() and len(curvas) > 3000, "curvas incompletas"
    curvas.to_csv(ruta_curvas, index=False, sep=";", decimal=",")
    for f in SAL.glob("tabla_percentiles_curva_*.csv"):
        f.unlink()   # quedan solo consolidadas en el archivo unico
    print(f"Curvas consolidadas: {len(curvas)} filas -> {ruta_curvas.name}")
else:
    assert ruta_curvas.exists(), "no hay curvas: correr repro_fig4_pizzinelli.py"
    print("Curvas ya consolidadas:", ruta_curvas.name,
          "|", len(pd.read_csv(ruta_curvas, sep=";", decimal=",")), "filas")

# --- copiar a OneDrive (nombres nuevos, nunca sobrescribir)
nuevos_salidas = ["fig_pizzinelli_fig4_aioe_caioe.pdf", "fig_pizzinelli_fig4_aioe_caioe.png",
                  "tabla_percentiles_comparacion_internacional.csv",
                  "tabla_percentiles_argentina.csv",
                  "tabla_percentiles_curvas_completas.csv"]
for n in nuevos_salidas:
    src, dst = SAL / n, DEST_EPH / n
    # Son archivos propios con prefijo nuevo: se actualizan en cada corrida. Nunca se toca
    # un producto preexistente del usuario (fig_curva_acumulada_caioe, empleo_por_ciuo08_*, etc.).
    shutil.copy2(src, dst)
    print("copiado ->", dst, "|", dst.stat().st_size, "bytes")

# --- copiar entregables a avances/VID-17 (version autocontenida)
for n in ["fig_pizzinelli_fig4_aioe_caioe.pdf",
          "tabla_percentiles_comparacion_internacional.csv",
          "tabla_percentiles_argentina.csv",
          "tabla_percentiles_curvas_completas.csv"]:
    shutil.copy2(SAL / n, AV17 / n)
shutil.copy2(MI / "repro_fig4_pizzinelli.py", AV17 / "repro_fig4_pizzinelli.py")
shutil.copy2(MI / "fig_pizzinelli_fig4.py", AV17 / "fig_pizzinelli_fig4.py")
print("entregables copiados a", AV17)
