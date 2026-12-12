"""Publica la variacion intraocupacion de la tasa de cuentapropismo y de la tasa de informalidad.

Cierra la trazabilidad de las tres cifras que el capitulo 5 (apartado 5.2.4), el capitulo 6
(apartado 6.6 y fila 54 de su tabla de trazabilidad), el capitulo 7 (apartados 7.3.5 y 7.4 y
fila 21 de su anexo) y el anexo consolidado (seccion 14, incidencia 5) declaran contra el panel
extendido de 13.574 celdas.

Definiciones (las que el texto implica):
  - `share_celdas_0_o_1_pct`: porcentaje de las 13.574 celdas del panel cuya tasa de
    cuentapropismo vale exactamente 0 o exactamente 1.
  - `sd_media_intraocupacion`: media simple de los desvios estandar dentro de cada ocupacion
    (ddof = 1), sobre las ocupaciones con mas de una celda en el panel.

Salidas:
  avances/VID-68/panel_ext/cuentapropismo_variacion_intraocupacion.csv   (dos filas, una por variable)
  avances/VID-68/panel_ext/cuentapropismo_sd_por_ocupacion.csv           (una fila por ocupacion)

Corre con el interprete del proyecto:
  /home/lucas/tesis-agentes/.venv/bin/python \
      avances/VID-68/panel_ext/codigo/calcular_cuentapropismo_intraocupacion.py
"""
from pathlib import Path

import pandas as pd

TESIS = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis")
PANEL = TESIS / "avances/VID-68/panel_ext/panel_ocupacion_trimestre_ext_vid68.parquet"
OUT = TESIS / "avances/VID-68/panel_ext"

panel = pd.read_parquet(PANEL)
assert len(panel) == 13574, f"el panel no tiene 13.574 celdas: {len(panel)}"

filas = []
for variable, etiqueta in (
    ("tasa_cuentapropismo", "tasa de cuentapropismo"),
    ("tasa_informalidad", "tasa de informalidad"),
):
    serie = pd.to_numeric(panel[variable], errors="coerce")
    con_dato = serie.dropna()
    sd = panel.groupby("ocupacion_cod")[variable].std(ddof=1).dropna()
    filas.append(
        {
            "variable": variable,
            "etiqueta": etiqueta,
            "celdas": int(len(con_dato)),
            "ocupaciones": int(sd.shape[0]),
            "share_celdas_0_o_1_pct": round(float(con_dato.isin([0.0, 1.0]).mean() * 100), 4),
            "sd_media_intraocupacion": round(float(sd.mean()), 6),
            "definicion": "media simple del desvio estandar dentro de la ocupacion (ddof=1)",
            "artefacto": "avances/VID-68/panel_ext/panel_ocupacion_trimestre_ext_vid68.parquet",
        }
    )

resumen = pd.DataFrame(filas)
resumen.to_csv(OUT / "cuentapropismo_variacion_intraocupacion.csv", sep=";", index=False, decimal=",")

por_ocupacion = (
    panel.groupby("ocupacion_cod")[["tasa_cuentapropismo", "tasa_informalidad"]]
    .agg(["count", "std"])
    .round(8)
)
por_ocupacion.columns = [
    f"{variable}_{stat}" for variable, stat in por_ocupacion.columns
]
por_ocupacion.reset_index().to_csv(
    OUT / "cuentapropismo_sd_por_ocupacion.csv", sep=";", index=False, decimal=","
)

print(resumen.to_string(index=False))
