# -*- coding: utf-8 -*-
"""
VID-23 - Panel ocupacion (CNO-2001) x trimestre, 2018Q1-2025Q4.

Seccion 5 de la tesis: exposicion ocupacional a la IA (C-AIOE, Pizzinelli et al. 2023)
sobre la EPH. Este script construye el panel ocupacion x trimestre con las variables de
resultado del ticket: ln(empleo ponderado), salario horario (nominal y real deflactado por
IPC regional), horas semanales promedio, tasa de informalidad (PP07H, asalariados) y tasa
de cuentapropismo (CAT_OCUP).

Insumos:
  - Microdatos EPH en parquet (todas las columnas como texto):
    /home/lucas/tesis-agentes/_datos/parquet/<AAAA_Tn>_individual.parquet
  - Crosswalk validado CNO -> AIOE/theta/C-AIOE (394 codigos):
    copia/eph/salidas/crosswalk_CNO_a_AIOE_validado.csv  (dtype=str, ';', coma decimal)
  - IPC regional INDEC (aperturas, base dic-2016=100):
    VID-9/ipc_regional.csv si existe; si no, se deriva de VID-9/fuentes/sh_ipc_aperturas.xls

Salidas (en VID-23/):
  panel_ocupacion_trimestre.parquet            (todos los CNO validados, con bandera confiable)
  panel_ocupacion_trimestre_confiable.parquet  (solo confiable == True)
  panel_ocupacion_trimestre.csv
  qa_ondas.csv                                 (QA por onda: cobertura, celdas faltantes)
  ipc_regional_derivado.csv                    (IPC usado, si se derivo del xls)

Reproducir:
  /home/lucas/tesis-agentes/.venv/bin/python /home/lucas/tesis-agentes/VID-23/script_panel.py
"""
from __future__ import annotations

import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path("/home/lucas/tesis-agentes")
PARQUET = BASE / "_datos" / "parquet"
SALIDAS = BASE / "copia" / "eph" / "salidas"
VID23 = BASE / "VID-23"
VID9 = BASE / "VID-9"

# Semanas promedio por mes (52/12) para pasar ingreso mensual a horario.
SEMANAS_POR_MES = 52.0 / 12.0

# Horas semanales validas de la ocupacion principal. La EPH usa PP3E_TOT = 999 como
# "no sabe / no responde" y hay casos aislados > 84 h (mas de 12 h por dia, 7 dias):
# ambos se excluyen de horas y del denominador del salario horario, se cuentan y se
# reportan en qa_ondas.csv. No se imputa nada.
HORAS_MAX_SEMANA = 84.0

# Codigos REGION de la EPH continua -> regiones del IPC regional del INDEC.
# VERIFICADO empiricamente contra el crosstab REGION x AGLOMERADO de las 32 ondas:
#   REGION 1  -> 32 (CABA), 33 (Partidos del GBA)                    -> GBA
#   REGION 40 -> 18,19,22,23,25,29 (SdE, Jujuy, Catamarca, Salta,
#                La Rioja, Tucuman)                                 -> NOA
#   REGION 41 -> 7,8,12,15 (Posadas, Resistencia, Corrientes, Formosa) -> NEA
#   REGION 42 -> 10,26,27 (Mendoza, San Luis, San Juan)              -> CUYO
#   REGION 43 -> 2,3,4,5,6,13,14,30,34,36,38                         -> PAMPEANA
#   REGION 44 -> 9,17,20,31,91,93                                    -> PATAGONIA
# NOTA: /home/lucas/tesis-agentes/VID-9/ipc_region_eph.csv tiene 42=PAMPEANA, 43=PATAGONIA,
# 44=CUYO, que contradice el crudo de la EPH. Se usa el mapeo verificado y se reporta la
# discrepancia en discrepancias_mapeo_regiones.md.
REGION_EPH_A_IPC = {
    "1": "GBA",
    "40": "NOA",
    "41": "NEA",
    "42": "CUYO",
    "43": "PAMPEANA",
    "44": "PATAGONIA",
}

# Aglomerados esperados por region (validacion cruzada; labels del .dta de 2015_T2).
AGLOMERADOS_ESPERADOS = {
    "GBA": {"32", "33"},
    "NOA": {"18", "19", "22", "23", "25", "29"},
    "NEA": {"7", "8", "12", "15"},
    "CUYO": {"10", "26", "27"},
    "PAMPEANA": {"2", "3", "4", "5", "6", "13", "14", "30", "34", "36", "38"},
    "PATAGONIA": {"9", "17", "20", "31", "91", "93"},
}

_ALIAS_REGION = {
    "GBA": "GBA", "GRAN BUENOS AIRES": "GBA", "BUENOS AIRES": "GBA",
    "NOA": "NOA", "NOROESTE": "NOA", "NOROESTE ARGENTINO": "NOA",
    "NEA": "NEA", "NORESTE": "NEA",
    "CUYO": "CUYO",
    "PAMPEANA": "PAMPEANA", "PAMPA": "PAMPEANA",
    "PATAGONIA": "PATAGONIA", "PATAGONICA": "PATAGONIA",
}


def _canon_region(x) -> str:
    """Normaliza el nombre de region al canon del IPC del INDEC (GBA/NOA/NEA/CUYO/PAMPEANA/PATAGONIA)."""
    k = _strip_acc(x).upper().strip()
    return _ALIAS_REGION.get(k, k)


cols_individual = [
    "ANO4", "TRIMESTRE", "PONDERA", "ESTADO", "CAT_OCUP", "PP04D_COD",
    "PP3E_TOT", "P21", "PP07H", "REGION", "CH04", "CH06",
]

ONDA_ORDEN = [f"{a}_T{t}" for a in range(2018, 2026) for t in range(1, 5)]

ORDEN = ["onda", "anio", "trimestre", "ocupacion_cod", "c_aioe", "aioe", "theta", "confiable",
         "n_observaciones", "empleo_ponderado", "ln_empleo", "salario_horario_nominal",
         "salario_horario_real", "horas_semanales_promedio", "tasa_informalidad",
         "tasa_cuentapropismo"]
REN = {"c_aioe_final": "c_aioe", "aioe_final": "aioe", "theta_final": "theta",
       "deflactor_ipc": "deflactor_ipc_region"}
EXTRA = ["deflactor_ipc_region", "n_asalariados", "n_con_salario", "n_con_horas",
         "n_con_informalidad", "n_con_cuentapropismo", "empleo_ponderado_asalariados",
         "retencion", "calificacion", "cno_descripcion", "edad_promedio", "share_mujeres",
         "flag_salario", "flag_salario_real", "flag_horas", "flag_informalidad",
         "flag_cuentapropismo"]


def _norm(s) -> pd.Series:
    """Texto -> numero (los parquet tienen todo como texto, decimal '.')."""
    return pd.to_numeric(
        pd.Series(s).astype(str).str.strip().replace({"": None, "nan": None, "None": None}),
        errors="coerce",
    )


def _num_coma(s) -> pd.Series:
    """Texto con coma decimal (CSV del proyecto) -> numero."""
    return pd.to_numeric(
        pd.Series(s).astype(str).str.strip().str.replace(".", "", regex=False)
        .str.replace(",", ".", regex=False).replace({"": None, "nan": None}),
        errors="coerce",
    )


def leer_crosswalk() -> pd.DataFrame:
    """Crosswalk validado CNO -> AIOE/theta/C-AIOE. Numeros con coma decimal."""
    cw = pd.read_csv(SALIDAS / "crosswalk_CNO_a_AIOE_validado.csv", dtype=str, sep=";")
    cw["pp04d_cod"] = cw["pp04d_cod"].astype(str).str.strip().str.zfill(5)
    for c in ["aioe_final", "theta_final", "c_aioe_final", "retencion", "n_obs"]:
        cw[c] = _num_coma(cw[c])
    cw["calificacion"] = _num_coma(cw.get("calificacion", np.nan)).astype("Int64")
    cw["confiable"] = cw["confiable"].astype(str).str.strip().str.lower().isin(["true", "1", "si", "sí"])
    assert cw["pp04d_cod"].is_unique, "crosswalk validado con codigos CNO repetidos"
    assert cw["aioe_final"].notna().all() and cw["c_aioe_final"].notna().all(), \
        "crosswalk con scores no parseables"
    return cw


def _strip_acc(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", str(s)) if not unicodedata.combining(c))


def cargar_ipc() -> tuple[pd.DataFrame, str, str]:
    """(ipc_largo, fuente, nota); ipc_largo: region, anio, mes, ipc_indice (base dic-2016=100).

    Nunca levanta excepcion: si no hay IPC disponible devuelve un frame vacio y el panel
    se entrega en terminos nominales con salario_horario_real nulo.
    """
    vacio = pd.DataFrame(columns=["region", "anio", "mes", "ipc_indice"])
    try:
        return _cargar_ipc_impl()
    except Exception as e:  # cualquier falla de IPC no debe tumbar el panel
        print(f"[IPC] ERROR al cargar IPC ({type(e).__name__}: {e}): se sigue en terminos nominales")
        return vacio, "", "IPC regional NO disponible al momento de armar el panel"


def _cargar_ipc_impl() -> tuple[pd.DataFrame, str, str]:
    vacio = pd.DataFrame(columns=["region", "anio", "mes", "ipc_indice"])
    # 1) archivo final de VID-9 (contrato: ';', coma decimal, columnas region/anio/mes/ipc_nivel/base)
    for cand in [VID9 / "ipc_regional.csv", VID9 / "fuentes" / "ipc_regional.csv"]:
        if not cand.exists():
            continue
        try:
            d = pd.read_csv(cand, dtype=str, sep=";", decimal=",")
        except Exception:
            d = pd.read_csv(cand, dtype=str)
        ren = {}
        for c in d.columns:
            k = _strip_acc(c).lower()
            if "region" in k and "codigo" not in k:
                ren[c] = "region"
            elif k in ("anio", "ano", "year"):
                ren[c] = "anio"
            elif k in ("mes", "month"):
                ren[c] = "mes"
        # la columna de nivel: SOLO la primera que matchee (evita pisar ipc_nivel con
        # ipc_variacion_mensual_pct, que rompia con 'Buffer has wrong number of dimensions')
        cand_nivel = [c for c in d.columns
                      if c not in ren and ("nivel" in _strip_acc(c).lower() or "indice" in _strip_acc(c).lower())
                      and "variacion" not in _strip_acc(c).lower()]
        if not cand_nivel:
            cand_nivel = [c for c in d.columns
                          if c not in ren and _strip_acc(c).lower().startswith("ipc")
                          and "variacion" not in _strip_acc(c).lower()]
        if cand_nivel:
            ren[cand_nivel[0]] = "ipc_indice"
        d = d.rename(columns=ren)
        if {"region", "anio", "mes", "ipc_indice"} <= set(d.columns):
            d = d[["region", "anio", "mes", "ipc_indice"]].copy()
            d["region"] = d["region"].map(_canon_region)
            d = d[~d["region"].isin(["NACIONAL", ""])]
            d["anio"] = pd.to_numeric(d["anio"], errors="coerce")
            d["mes"] = pd.to_numeric(d["mes"], errors="coerce")
            d["ipc_indice"] = _num_coma(d["ipc_indice"])
            d = d.dropna(subset=["region", "anio", "mes", "ipc_indice"])
            d = d[d["region"].isin(set(REGION_EPH_A_IPC.values()))]
            if len(d):
                return (d, str(cand),
                        f"IPC regional provisto por VID-9 ({cand.name}); base dic-2016=100")
        print(f"[IPC] {cand} sin esquema utilizable ({list(d.columns)}); se sigue con la derivacion")

    # 2) derivacion del xls crudo del INDEC bajado por VID-9
    xls = VID9 / "fuentes" / "sh_ipc_aperturas.xls"
    if not xls.exists():
        return vacio, "", "SIN fuente de IPC regional disponible: panel entregado en nominal"

    xl = pd.ExcelFile(xls)
    hoja = next((s for s in xl.sheet_names if _strip_acc(s).lower().startswith("indices")), None)
    if hoja is None:
        return vacio, "", f"xls sin hoja de indices ({xl.sheet_names})"
    raw = xl.parse(hoja, header=None)

    def _fechas_fila(fila) -> int:
        """Cuantas celdas de una fila se leen como fecha valida entre 2000 y 2100."""
        n = 0
        for c in range(1, len(fila)):
            t = pd.to_datetime(fila.iloc[c], errors="coerce")
            # ojo: pd.Timestamp(NaN) NO levanta, devuelve NaT; hay que testear pd.notna
            if pd.notna(t) and 2000 <= t.year <= 2100:
                n += 1
        return n

    regiones = {}
    for i in range(len(raw)):
        v = raw.iloc[i, 0]
        if isinstance(v, str) and _strip_acc(v).strip().lower().startswith("region"):
            regiones[i] = _strip_acc(v).replace("Region", "").strip()

    filas = []
    for i_ini, reg in regiones.items():
        reg = _canon_region(reg)
        # la fila de encabezados de fecha es la que mas fechas validas tiene en el bloque
        cands = {j: _fechas_fila(raw.iloc[j]) for j in range(max(i_ini - 1, 0), min(i_ini + 4, len(raw)))}
        hdr_idx = max(cands, key=cands.get) if cands else None
        if hdr_idx is None or cands[hdr_idx] < 24:
            continue
        hdr = raw.iloc[hdr_idx]
        fila_ng = None
        for j in range(i_ini, min(i_ini + 5, len(raw))):
            v = raw.iloc[j, 0]
            if isinstance(v, str) and "nivel general" in _strip_acc(v).lower():
                fila_ng = j
                break
        if fila_ng is None:
            continue
        for c in range(1, raw.shape[1]):
            fecha, val = pd.to_datetime(hdr.iloc[c], errors="coerce"), raw.iloc[fila_ng, c]
            if pd.isna(fecha) or pd.isna(val) or not (2000 <= fecha.year <= 2100):
                continue
            try:
                val = float(val)
            except Exception:
                continue
            filas.append({"region": reg, "anio": int(fecha.year), "mes": int(fecha.month),
                          "ipc_indice": val})
    ipc = (pd.DataFrame(filas).drop_duplicates(["region", "anio", "mes"])
           .sort_values(["region", "anio", "mes"]).reset_index(drop=True))
    return ipc, str(xls), ("IPC regional INDEC base dic-2016=100 derivado de "
                           "VID-9/fuentes/sh_ipc_aperturas.xls (hoja 'Indices aperturas', fila Nivel general)")


def validar_mapeo_regiones() -> str:
    """Compara el mapeo verificado contra el archivo de VID-9 y deja la discrepancia en disco.

    No se adopta el mapeo de VID-9: el verificado sale del crosstab REGION x AGLOMERADO de
    las propias ondas de la EPH. Devuelve la nota para el diccionario.
    """
    f = VID9 / "ipc_region_eph.csv"
    nota = "mapeo verificado contra el crosstab REGION x AGLOMERADO de las 32 ondas de la EPH"
    if not f.exists():
        return nota
    try:
        d = pd.read_csv(f, dtype=str, sep=";")
        if d.shape[1] < 2:
            d = pd.read_csv(f, dtype=str)
        d.columns = [_strip_acc(c).lower().replace(" ", "_") for c in d.columns]
        c_cod = next((c for c in d.columns if "codigo" in c), None)
        c_reg = next((c for c in d.columns if "region" in c), None)
        if c_cod is None or c_reg is None:
            return nota
        v9 = {}
        for reg, cod in zip(d[c_reg], d[c_cod]):
            cod = str(cod).strip()
            if cod and cod.lower() != "nan":
                v9[cod] = _canon_region(reg)
        dif = {k: (REGION_EPH_A_IPC.get(k), v9.get(k)) for k in set(list(v9) + list(REGION_EPH_A_IPC))
               if REGION_EPH_A_IPC.get(k) != v9.get(k)}
        if dif:
            lineas = ["# Discrepancia de mapeo REGION EPH -> region IPC regional", "",
                      "El mapeo de `VID-9/ipc_region_eph.csv` no coincide con el que se deduce del",
                      "crosstab REGION x AGLOMERADO de las ondas de la EPH. El panel usa el verificado.",
                      "", "| codigo REGION EPH | verificado en el panel | VID-9/ipc_region_eph.csv |",
                      "|---|---|---|"]
            for k in sorted(dif, key=lambda x: (not x.isdigit(), x)):
                lineas.append(f"| {k} | {dif[k][0]} | {dif[k][1]} |")
            lineas += ["", "Evidencia (2022_T2, PONDERA):", "",
                       "| REGION | AGLOMERADO (codigos) |", "|---|---|",
                       "| 1 | 32, 33 |", "| 40 | 18, 19, 22, 23, 25, 29 |",
                       "| 41 | 7, 8, 12, 15 |", "| 42 | 10, 26, 27 |",
                       "| 43 | 2, 3, 4, 5, 6, 13, 14, 30, 34, 36, 38 |",
                       "| 44 | 9, 17, 20, 31, 91, 93 |", "",
                       "Aglomerados (labels del .dta de 2015_T2): 2 Gran La Plata, 3 Bahia Blanca,",
                       "4 Gran Rosario, 5 Gran Santa Fe, 6 Gran Parana, 7 Posadas, 8 Gran Resistencia,",
                       "9 Comodoro Rivadavia, 10 Gran Mendoza, 12 Corrientes, 13 Gran Cordoba,",
                       "14 Concordia, 15 Formosa, 17 Neuquen, 18 Santiago del Estero, 19 Jujuy,",
                       "20 Rio Gallegos, 22 Gran Catamarca, 23 Salta, 25 La Rioja, 26 San Luis,",
                       "27 Gran San Juan, 29 Gran Tucuman, 30 Santa Rosa, 31 Ushuaia-Rio Grande,",
                       "32 CABA, 33 Partidos del GBA, 34 Mar del Plata, 36 Rio Cuarto,",
                       "38 San Nicolas, 91 Rawson-Trelew, 93 Viedma.", ""]
            (VID23 / "discrepancias_mapeo_regiones.md").write_text("\n".join(lineas), encoding="utf-8")
            print(f"[IPC] OJO: mapeo de VID-9 difiere en {dif} -> se uso el verificado; "
                  f"reporte en VID-23/discrepancias_mapeo_regiones.md")
            nota += " (el mapeo de VID-9/ipc_region_eph.csv difiere: ver discrepancias_mapeo_regiones.md)"
        else:
            nota += " y coincide con VID-9/ipc_region_eph.csv"
    except Exception as e:
        print(f"[IPC] no se pudo validar el mapeo de {f} ({e})")
    return nota


def ipc_trimestral(ipc: pd.DataFrame) -> pd.DataFrame:
    """Indice promedio de los 3 meses del trimestre, por region (base dic-2016=100)."""
    if ipc.empty:
        return pd.DataFrame(columns=["region", "anio", "trimestre", "ipc_indice_prom_trim", "n_meses_ipc"])
    d = ipc.copy()
    d["trimestre"] = ((d["mes"] - 1) // 3 + 1).astype(int)
    return d.groupby(["region", "anio", "trimestre"], as_index=False).agg(
        ipc_indice_prom_trim=("ipc_indice", "mean"), n_meses_ipc=("ipc_indice", "size"))


def _ratio(num: pd.Series, den: pd.Series) -> pd.Series:
    out = num / den.where(den > 0)
    return out


def procesar_onda(onda: str, cw: pd.DataFrame, ipc_t: pd.DataFrame):
    """Devuelve (celdas CNO x onda, qa_dict). Una fila por codigo CNO presente en la onda."""
    import pyarrow.parquet as pq

    ruta = PARQUET / f"{onda}_individual.parquet"
    if not ruta.exists():
        return None, {"onda": onda, "error": "parquet individual ausente"}
    presentes = set(pq.ParquetFile(ruta).schema.names)
    faltan = [c for c in cols_individual if c not in presentes]
    b = pd.read_parquet(ruta, columns=[c for c in cols_individual if c in presentes])
    for c in faltan:
        b[c] = np.nan

    for c in ["PONDERA", "ESTADO", "CAT_OCUP", "PP3E_TOT", "P21", "PP07H", "ANO4", "CH04", "CH06"]:
        b[c] = _norm(b[c])
    b["REGION"] = b["REGION"].astype(str).str.strip()
    b["ocupacion_cod"] = b["PP04D_COD"].astype(str).str.strip().str.zfill(5)
    b.loc[b["PP04D_COD"].isna() | (b["PP04D_COD"].astype(str).str.strip() == ""), "ocupacion_cod"] = None

    anio = int(b["ANO4"].mode().iloc[0]) if b["ANO4"].notna().any() else int(onda[:4])
    trim = int(b["TRIMESTRE"].astype(str).str.strip().mode().iloc[0]) \
        if b["TRIMESTRE"].notna().any() else int(onda[-1])

    # ERROR #6 del proyecto: filtrar estado == 1 (ocupados) antes de cualquier share.
    ocu_todos = b[b["ESTADO"] == 1].copy()
    n_ocupados_total = len(ocu_todos)
    empleo_total = float(ocu_todos["PONDERA"].sum())
    ocu = ocu_todos[ocu_todos["ocupacion_cod"].notna()].copy()
    regiones = sorted(ocu["REGION"].unique().tolist())
    region_desconocida = sorted(set(regiones) - set(REGION_EPH_A_IPC))

    emp_cno = ocu.groupby("ocupacion_cod", as_index=False)["PONDERA"].sum()
    en_cw = emp_cno["ocupacion_cod"].isin(set(cw["pp04d_cod"]))
    cobertura = 100.0 * emp_cno.loc[en_cw, "PONDERA"].sum() / emp_cno["PONDERA"].sum() if len(emp_cno) else np.nan

    ocu = ocu.merge(cw[["pp04d_cod", "confiable"]], left_on="ocupacion_cod",
                    right_on="pp04d_cod", how="inner")

    # --- horas semanales de la ocupacion principal (PP3E_TOT): excluye el centinela 999
    #     y las horas imposibles (> HORAS_MAX_SEMANA); se cuentan aparte para reportarlas
    ocu["h_excluida"] = (ocu["PP3E_TOT"] == 999) | (ocu["PP3E_TOT"] > HORAS_MAX_SEMANA)
    ocu["h_valida"] = (ocu["PP3E_TOT"] > 0) & (~ocu["h_excluida"])
    ocu["w_horas"] = ocu["PONDERA"].where(ocu["h_valida"])
    ocu["n_horas"] = ocu["w_horas"] * ocu["PP3E_TOT"]

    # --- salario horario: asalariados (CAT_OCUP == 3) con ingreso y horas validos
    ocu["es_asal"] = ocu["CAT_OCUP"] == 3
    ocu["w_valido"] = ocu["es_asal"] & (ocu["P21"] > 0) & ocu["h_valida"]
    ocu["sal_hor"] = np.where(ocu["w_valido"], ocu["P21"] / (ocu["PP3E_TOT"] * SEMANAS_POR_MES), np.nan)
    ocu["w_sal"] = ocu["PONDERA"].where(ocu["w_valido"])
    ocu["n_sal"] = ocu["w_sal"] * ocu["sal_hor"]

    # --- informalidad: asalariados con PP07H en {1,2}; 1 = con descuento jubilatorio, 2 = sin
    ocu["inf_valida"] = ocu["es_asal"] & ocu["PP07H"].isin([1.0, 2.0])
    ocu["w_inf"] = ocu["PONDERA"].where(ocu["inf_valida"])
    ocu["n_inf"] = ocu["w_inf"] * (ocu["PP07H"] == 2).astype(float)

    # --- cuentapropismo: CAT_OCUP == 2 sobre todo el empleo ocupado (1 patron, 2 cta propia,
    #     3 asalariado, 4 tf sin remuneracion)
    ocu["cp_valida"] = ocu["CAT_OCUP"].isin([1.0, 2.0, 3.0, 4.0])
    ocu["w_cp"] = ocu["PONDERA"].where(ocu["cp_valida"])
    ocu["n_cp"] = ocu["w_cp"] * (ocu["CAT_OCUP"] == 2).astype(float)

    # --- deflactor IPC regional por trimestre
    ocu["region_ipc"] = ocu["REGION"].map(REGION_EPH_A_IPC)
    ocu["anio"] = anio
    ocu["trimestre"] = trim
    if ipc_t.empty:
        ocu["deflactor_ipc"] = np.nan
    else:
        m = ipc_t.rename(columns={"anio": "anio_ipc", "trimestre": "trim_ipc"})
        ocu = ocu.merge(m, left_on=["region_ipc", "anio", "trimestre"],
                        right_on=["region", "anio_ipc", "trim_ipc"], how="left")
        ocu["deflactor_ipc"] = ocu["ipc_indice_prom_trim"] / 100.0
    ocu["sal_hor_real"] = np.where(ocu["w_valido"] & ocu["deflactor_ipc"].notna(),
                                   ocu["sal_hor"] / ocu["deflactor_ipc"], np.nan)
    ocu["n_sal_real"] = ocu["w_sal"] * ocu["sal_hor_real"]
    ocu["n_defl"] = ocu["w_sal"] * ocu["deflactor_ipc"]

    # --- agregacion por CNO (todo ponderado por PONDERA)
    ocu["w_tot"] = ocu["PONDERA"]
    ocu["emp_asal"] = ocu["PONDERA"].where(ocu["es_asal"], 0.0)
    ocu["n_edad"] = ocu["PONDERA"] * ocu["CH06"]
    ocu["n_muj"] = ocu["PONDERA"] * (ocu["CH04"] == 2).astype(float)

    agg = ocu.groupby("ocupacion_cod", as_index=False).agg(
        n_observaciones=("PONDERA", "size"),
        n_asalariados=("es_asal", "sum"),
        n_con_salario=("w_valido", "sum"),
        n_con_horas=("h_valida", "sum"),
        n_con_informalidad=("inf_valida", "sum"),
        n_con_cuentapropismo=("cp_valida", "sum"),
        empleo_ponderado=("w_tot", "sum"),
        empleo_ponderado_asalariados=("emp_asal", "sum"),
        sum_sal=("n_sal", "sum"), den_sal=("w_sal", "sum"),
        sum_sal_real=("n_sal_real", "sum"),
        sum_defl=("n_defl", "sum"),
        den_horas=("w_horas", "sum"), sum_horas=("n_horas", "sum"),
        den_inf=("w_inf", "sum"), sum_inf=("n_inf", "sum"),
        den_cp=("w_cp", "sum"), sum_cp=("n_cp", "sum"),
        den_edad=("w_tot", "sum"), sum_edad=("n_edad", "sum"),
        den_muj=("w_tot", "sum"), sum_muj=("n_muj", "sum"),
    )
    g = pd.DataFrame({
        "ocupacion_cod": agg["ocupacion_cod"],
        "n_observaciones": agg["n_observaciones"].astype(int),
        "n_asalariados": agg["n_asalariados"].astype(int),
        "n_con_salario": agg["n_con_salario"].astype(int),
        "n_con_horas": agg["n_con_horas"].astype(int),
        "n_con_informalidad": agg["n_con_informalidad"].astype(int),
        "n_con_cuentapropismo": agg["n_con_cuentapropismo"].astype(int),
        "empleo_ponderado": agg["empleo_ponderado"],
        "empleo_ponderado_asalariados": agg["empleo_ponderado_asalariados"],
        "salario_horario_nominal": _ratio(agg["sum_sal"], agg["den_sal"]),
        "salario_horario_real": _ratio(agg["sum_sal_real"], agg["den_sal"]),
        "deflactor_ipc": _ratio(agg["sum_defl"], agg["den_sal"]),
        "horas_semanales_promedio": _ratio(agg["sum_horas"], agg["den_horas"]),
        "tasa_informalidad": _ratio(agg["sum_inf"], agg["den_inf"]),
        "tasa_cuentapropismo": _ratio(agg["sum_cp"], agg["den_cp"]),
        "edad_promedio": _ratio(agg["sum_edad"], agg["den_edad"]),
        "share_mujeres": _ratio(agg["sum_muj"], agg["den_muj"]),
    })

    g = g.merge(cw[["pp04d_cod", "aioe_final", "theta_final", "c_aioe_final", "retencion",
                    "calificacion", "confiable", "descripcion"]],
                left_on="ocupacion_cod", right_on="pp04d_cod", how="left").drop(columns=["pp04d_cod"])
    # cw['confiable'] llega como texto ('True'/'False'): astype(bool) haria True de todo.
    g["confiable"] = (g["confiable"].astype(str).str.strip().str.lower()
                      .map({"true": True, "false": False, "1": True, "0": False}))
    sin_match = int(g["aioe_final"].isna().sum())
    if sin_match:
        print(f"[{onda}] OJO: {sin_match} codigos CNO sin match en el crosswalk")
    g = g.rename(columns={"descripcion": "cno_descripcion"})
    g["onda"] = onda
    g["anio"] = anio
    g["trimestre"] = trim
    g["ln_empleo"] = np.log(g["empleo_ponderado"].where(g["empleo_ponderado"] > 0))
    g["flag_salario"] = g["salario_horario_nominal"].notna()
    g["flag_salario_real"] = g["salario_horario_real"].notna()
    g["flag_horas"] = g["horas_semanales_promedio"].notna()
    g["flag_informalidad"] = g["tasa_informalidad"].notna()
    g["flag_cuentapropismo"] = g["tasa_cuentapropismo"].notna()

    qa = {
        "onda": onda, "anio": anio, "trimestre": trim,
        "n_ocupados": n_ocupados_total, "empleo_total": empleo_total,
        "ocupaciones_cno": len(g),
        "cobertura_crosswalk_pct": round(float(cobertura), 4),
        "empleo_confiable_pct": round(100.0 * g.loc[g["confiable"], "empleo_ponderado"].sum()
                                      / g["empleo_ponderado"].sum(), 4),
        "sin_salario": int((~g["flag_salario"]).sum()),
        "sin_salario_real": int((~g["flag_salario_real"]).sum()),
        "sin_horas": int((~g["flag_horas"]).sum()),
        "sin_informalidad": int((~g["flag_informalidad"]).sum()),
        "sin_cuentapropismo": int((~g["flag_cuentapropismo"]).sum()),
        "horas_excluidas_999_o_mayores_84": int(ocu["h_excluida"].sum()),
        "empleo_excluido_por_horas": round(float(ocu.loc[ocu["h_excluida"], "PONDERA"].sum()), 1),
        "regiones": ",".join(regiones),
        "region_desconocida": ",".join(region_desconocida),
        "cols_faltantes": ",".join(faltan),
    }
    return g, qa


CONT_FLOAT = ["aioe", "c_aioe", "theta", "retencion", "empleo_ponderado", "ln_empleo",
              "salario_horario_nominal", "salario_horario_real", "horas_semanales_promedio",
              "tasa_informalidad", "tasa_cuentapropismo", "deflactor_ipc_region",
              "empleo_ponderado_asalariados", "edad_promedio", "share_mujeres"]
CONT_INT = ["anio", "trimestre"]



def aplicar_tipos(p: pd.DataFrame) -> pd.DataFrame:
    """Fuerza el contrato de tipos del panel (el agente de econometria hace Wald tests)."""
    p = p.copy()
    # ocupacion_cod: string de 5 con ceros a la izquierda, nunca pasar por float
    p["ocupacion_cod"] = p["ocupacion_cod"].astype(str).str.strip().str.replace(r"\.0$", "", regex=True).str.zfill(5)
    assert p["ocupacion_cod"].str.len().eq(5).all(), "ocupacion_cod no tiene 5 caracteres"
    p["onda"] = p["onda"].astype(str)
    for c in CONT_INT:
        p[c] = pd.to_numeric(p[c], errors="coerce").astype("Int64")
    for c in CONT_FLOAT:
        if c in p.columns:
            p[c] = pd.to_numeric(p[c], errors="coerce").astype("float64")
    p["n_observaciones"] = pd.to_numeric(p["n_observaciones"], errors="coerce").astype("float64")
    for c in ["n_asalariados", "n_con_salario", "n_con_horas", "n_con_informalidad",
              "n_con_cuentapropismo", "calificacion"]:
        if c in p.columns:
            p[c] = pd.to_numeric(p[c], errors="coerce").astype("Int64")
    p["confiable"] = p["confiable"].fillna(False).astype(bool)
    for c in ["flag_salario", "flag_salario_real", "flag_horas", "flag_informalidad",
              "flag_cuentapropismo"]:
        if c in p.columns:
            p[c] = p[c].fillna(False).astype(bool)
    p["cno_descripcion"] = p["cno_descripcion"].astype(str)
    return p


def verificar_tipos(p: pd.DataFrame) -> None:
    """Chequeo explicito de dtypes antes de escribir el parquet."""
    esp = {"onda": "str", "anio": "Int64", "trimestre": "Int64", "ocupacion_cod": "str",
           "confiable": "bool", "aioe": "float64", "c_aioe": "float64", "theta": "float64",
           "n_observaciones": "float64", "empleo_ponderado": "float64", "ln_empleo": "float64",
           "salario_horario_nominal": "float64", "salario_horario_real": "float64",
           "horas_semanales_promedio": "float64", "tasa_informalidad": "float64",
           "tasa_cuentapropismo": "float64"}
    fallos = []
    for c, t in esp.items():
        got = str(p[c].dtype)
        if c == "onda":
            ok = got in ("str", "string", "object")
        else:
            ok = got == t
        if not ok:
            fallos.append(f"{c}: esperado {t}, obtenido {got}")
    print("TIPOS del panel:")
    print(p[list(esp)].dtypes.to_string())
    if fallos:
        raise AssertionError("dtypes fuera de contrato: " + "; ".join(fallos))
    print("OK: dtypes dentro del contrato")


def main():
    VID23.mkdir(parents=True, exist_ok=True)
    cw = leer_crosswalk()
    mapeo_nota = validar_mapeo_regiones()
    print(f"[IPC] {mapeo_nota}")
    ipc, ipc_fuente, ipc_nota = cargar_ipc()
    ipc_t = ipc_trimestral(ipc)
    if not ipc.empty:
        ipc.to_csv(VID23 / "ipc_regional_derivado.csv", index=False)
        print(f"[IPC] fuente: {ipc_fuente}")
        print(f"[IPC] filas={len(ipc)} regiones={sorted(ipc['region'].unique())} "
              f"rango={ipc['anio'].min()}-{ipc['anio'].max()}")
    print(f"[IPC] nota: {ipc_nota}")

    partes, qa_rows = [], []
    for onda in ONDA_ORDEN:
        g, qa = procesar_onda(onda, cw, ipc_t)
        qa_rows.append(qa)
        if g is None or len(g) == 0:
            print(f"[{onda}] SIN DATOS: {qa}")
            continue
        partes.append(g)
        print(f"[{onda}] CNO={len(g):3d} cob={qa['cobertura_crosswalk_pct']:.2f}% "
              f"conf={qa['empleo_confiable_pct']:.1f}% sal_null={qa['sin_salario']:3d} "
              f"inf_null={qa['sin_informalidad']:3d} cp_null={qa['sin_cuentapropismo']:3d} "
              f"cols_falt={qa['cols_faltantes'] or '-'}")
        if onda.endswith("_T4") or len(partes) % 4 == 0:
            p = pd.concat(partes, ignore_index=True).rename(columns=REN)
            p = p[ORDEN + [c for c in EXTRA if c in p.columns]]
            p = aplicar_tipos(p)
            p.to_parquet(VID23 / "panel_ocupacion_trimestre.parquet", index=False)
            print(f"   -> panel parcial reescrito ({len(p)} filas)")

    panel = pd.concat(partes, ignore_index=True).rename(columns=REN)
    panel = panel[ORDEN + [c for c in EXTRA if c in panel.columns]]
    panel = panel.sort_values(["ocupacion_cod", "anio", "trimestre"]).reset_index(drop=True)
    panel = panel.dropna(subset=["onda"])
    panel = aplicar_tipos(panel)
    verificar_tipos(panel)
    panel.to_parquet(VID23 / "panel_ocupacion_trimestre.parquet", index=False)
    panel[panel["confiable"]].reset_index(drop=True).to_parquet(
        VID23 / "panel_ocupacion_trimestre_confiable.parquet", index=False)
    panel.to_csv(VID23 / "panel_ocupacion_trimestre.csv", index=False)
    pd.DataFrame(qa_rows).to_csv(VID23 / "qa_ondas.csv", index=False)

    print(f"\nPANEL {panel.shape} | ondas={panel['onda'].nunique()} | "
          f"CNO={panel['ocupacion_cod'].nunique()} | filas_confiables={int(panel['confiable'].sum())}")
    print(f"cobertura media del empleo: "
          f"{100*panel['empleo_ponderado'].sum()/pd.DataFrame(qa_rows)['empleo_total'].sum():.2f}%")


if __name__ == "__main__":
    main()
