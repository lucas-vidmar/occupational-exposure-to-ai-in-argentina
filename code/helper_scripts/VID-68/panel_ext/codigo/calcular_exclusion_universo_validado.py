"""Publica el empleo de 2022 T2 de los codigos CNO excluidos del universo validado.

Cierra la trazabilidad de la cifra que el capitulo 3 (apartado 3.4) declara para los 21 codigos
cuyo destino principal empirico contradice el grupo CIUO-08 que declara la tabla de conversion,
y de los 4 codigos que la segunda onda agrega y no existen en ninguna de las dos fuentes
oficiales.

Insumos, en solo lectura:
  avances/VID-64/salidas/validacion_74_codigos.csv    (veredicto, motivo y empleo de 2022 T2 por codigo)
  avances/VID-64/salidas/resumen_validacion_74.json   (empleo total de 2022 T2 y shares)

Salida:
  avances/VID-68/panel_ext/exclusion_universo_validado.csv

Corre con el interprete del proyecto:
  /home/lucas/tesis-agentes/.venv/bin/python \
      avances/VID-68/panel_ext/codigo/calcular_exclusion_universo_validado.py
"""
import json
from pathlib import Path

import pandas as pd

TESIS = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis")
VAL = TESIS / "avances/VID-64/salidas/validacion_74_codigos.csv"
RESUMEN = TESIS / "avances/VID-64/salidas/resumen_validacion_74.json"
OUT = TESIS / "avances/VID-68/panel_ext/exclusion_universo_validado.csv"

val = pd.read_csv(VAL, sep=";", dtype=str)
val["empleo_2022_t2"] = pd.to_numeric(
    val["empleo_2022_t2"].str.replace(",", ".", regex=False)
)
val["destino_ok"] = val["destino_principal_dentro_del_grupo_oficial"].str.strip()
val["en_universo"] = val["en_universo_oficial"].str.strip()

con_destino_contradictorio = val[(val["destino_ok"] == "False") & (val["en_universo"] == "True")]
inexistentes = val[val["en_universo"] != "True"]
excluidos = pd.concat([con_destino_contradictorio, inexistentes]).sort_values("pp04d_cod")

assert len(con_destino_contradictorio) == 21, len(con_destino_contradictorio)
assert len(inexistentes) == 4, len(inexistentes)

empleo_total = json.loads(RESUMEN.read_text())["empleo_2022_total"]
empleo_c3 = float(con_destino_contradictorio["empleo_2022_t2"].sum())
empleo_excluido = float(excluidos["empleo_2022_t2"].sum())

tabla = excluidos[
    ["pp04d_cod", "veredicto", "motivo", "descripcion", "n_obs_2015_ambas", "empleo_2022_t2"]
].rename(columns={"pp04d_cod": "codigo_cno", "n_obs_2015_ambas": "observaciones_2015_ambas"})
tabla["grupo"] = [
    "contradice el grupo CIUO-08 de la tabla de conversion"
    if cod in set(con_destino_contradictorio["pp04d_cod"])
    else "no existe en ninguna de las dos fuentes oficiales"
    for cod in tabla["codigo_cno"]
]
tabla["empleo_2022_t2_pct"] = (tabla["empleo_2022_t2"] / empleo_total * 100).round(6)
tabla.to_csv(OUT, sep=";", index=False, decimal=",")

print(f"codigos que contradicen el grupo CIUO-08: {len(con_destino_contradictorio)}")
print(f"empleo 2022 T2 de esos 21 codigos: {empleo_c3:,.0f} ({empleo_c3 / empleo_total * 100:.6f} %)")
print(f"codigos inexistentes en las fuentes oficiales: {len(inexistentes)}")
print(f"empleo 2022 T2 de los 25 codigos excluidos: {empleo_excluido:,.0f}")
print(f"empleo total de 2022 T2: {empleo_total:,.0f}")
