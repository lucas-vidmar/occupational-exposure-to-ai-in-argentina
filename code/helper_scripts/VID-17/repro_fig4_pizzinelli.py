# -*- coding: utf-8 -*-
"""
VID-17 - Reproduccion de la Figura 4 y de la tabla de percentiles de
Pizzinelli et al. (2023, IMF WP/23/216) para Argentina.

No modifica nada: lee los insumos del proyecto (copia local de la carpeta eph)
y escribe sus propios productos en VID-17/salidas con prefijo propio.

Metodologia (la del paper, Seccion 4.1):
  - eje x: percentil del indice calculado sobre TODAS las ocupaciones CIUO-08 de
    4 digitos con puntaje (universo de referencia, 583 ocupaciones, sin militares).
    NUNCA sobre las ocupaciones presentes en Argentina.
  - eje y: participacion acumulada del empleo argentino hasta ese percentil.
  - puntos publicados: p40 (Reino Unido 25, Brasil 50, India 70) y "sobre p80"
    (Reino Unido 40, EE.UU. "almost 30", Brasil/Colombia/Sudafrica "<15").
"""
from pathlib import Path
import numpy as np
import pandas as pd

# ----------------------------------------------------------------------------- rutas
COPIAS   = Path("/home/lucas/tesis-agentes/copia")
PIZZ_XLS = COPIAS / "eph/indices_pizzinelli/AIOE_CAIOE_theta_for_sharing.xlsx"
MATRIZ   = COPIAS / "eph/salidas/matriz_CNO_CIUO_probabilidad.csv"
IND_2022 = COPIAS / "eph/ondas/2022_T2/usu_individual_T222.xlsx"
IND_2015 = COPIAS / "eph/ondas/2015_T2/Individual_t215.sav"
MI       = Path("/home/lucas/tesis-agentes/VID-17")
SAL      = MI / "salidas"
SAL.mkdir(parents=True, exist_ok=True)

CIUO_SIN_INDICE = {"0110", "0210", "0310"}   # militares (misma constante del notebook)

# ------------------------------------------------------------------- universo de referencia
pizz = pd.read_excel(PIZZ_XLS, sheet_name="data_ISCO08")
pizz["isco08_str"] = pizz["isco08"].astype(str).str.zfill(4)
universo_ref = pizz.dropna(subset=["aioe_all"]).copy()
universo_ref = universo_ref[~universo_ref.isco08_str.isin(CIUO_SIN_INDICE)].copy()
universo_ref["pct_aioe"]  = universo_ref["aioe_all"].rank(pct=True)
universo_ref["pct_caioe"] = universo_ref["c_aioe"].rank(pct=True)
print(f"Universo de referencia: {len(universo_ref)} ocupaciones CIUO-08 4 digitos con puntaje "
      f"({universo_ref.isco08_str.nunique()} codigos unicos)")

# ------------------------------------------------------------------------------- matriz larga
matriz = pd.read_csv(MATRIZ, sep=";", decimal=",",
                     dtype={"pp04d_cod": str, "pp04d_ciuo": str})
matriz["pp04d_cod"]  = matriz["pp04d_cod"].str.zfill(5)
matriz["pp04d_ciuo"] = matriz["pp04d_ciuo"].str.zfill(4)
matriz["confiable"]  = matriz["confiable"].astype(str).str.strip().eq("True")
print("Matriz validada:", matriz.shape, "| codigos CNO:", matriz.pp04d_cod.nunique(),
      "| 'confiable':", matriz.loc[matriz.confiable, "pp04d_cod"].nunique())
matriz_conf = matriz[matriz["confiable"]].copy()


def empleo_por_ciuo(codigos, pesos, matriz_usa):
    """Reparte el empleo (ponderado) de una onda entre celdas CIUO-08 (asignacion fraccional)."""
    emp = (pd.DataFrame({"pp04d_cod": pd.Series(codigos).astype(str).str.zfill(5),
                         "pondera": np.asarray(pesos, dtype=float)})
           .groupby("pp04d_cod", as_index=False)["pondera"].sum()
           .rename(columns={"pondera": "empleo_cno"}))
    j = matriz_usa.merge(emp, on="pp04d_cod", how="inner")
    j["empleo"] = j["empleo_cno"] * j["probabilidad"]
    out = (j.groupby("pp04d_ciuo", as_index=False)
             .agg(empleo=("empleo", "sum"), aioe=("aioe_all", "first"),
                  c_aioe=("c_aioe", "first")))
    cobertura = 100 * emp.loc[emp.pp04d_cod.isin(set(matriz_usa.pp04d_cod)), "empleo_cno"].sum() \
                     / emp["empleo_cno"].sum()
    return out, cobertura


def leer_2022():
    d = pd.read_excel(IND_2022, usecols=["PONDERA", "ESTADO", "PP04D_COD"],
                      dtype={"PP04D_COD": str})
    d = d[d["ESTADO"] == 1]
    return d["PP04D_COD"].astype(str).str.strip().str.zfill(5), d["PONDERA"].astype(float)


def leer_2015():
    # apply_value_formats=False es CLAVE: por defecto pyreadstat devuelve las etiquetas
    # ("Ocupado") en vez del codigo numerico y el filtro de ocupados queda vacio.
    import pyreadstat
    d, _ = pyreadstat.read_sav(IND_2015, usecols=["estado", "pondera", "pp04d_cod"],
                               apply_value_formats=False)
    d = d[d["estado"] == 1]
    return d["pp04d_cod"].astype(str).str.strip().str.zfill(5), d["pondera"].astype(float)


# ------------------------------------------------------------------------------ calculo
CORTES = [0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.75, 0.80, 0.90]


def metricas(empleo_ciuo, etiqueta):
    """Devuelve (curva acumulada, dict de cortes) para AIOE y C-AIOE."""
    d = empleo_ciuo.merge(universo_ref[["isco08_str", "pct_aioe", "pct_caioe"]],
                          left_on="pp04d_ciuo", right_on="isco08_str", how="left")
    sin = d.loc[d.pct_aioe.isna(), "empleo"].sum() / d.empleo.sum()
    d = d.dropna(subset=["pct_aioe"]).copy()
    tot = d["empleo"].sum()
    filas = []
    curvas = {}
    for col, nombre in [("pct_aioe", "AIOE"), ("pct_caioe", "C-AIOE")]:
        dd = d.sort_values(col).copy()
        dd["acum"] = dd["empleo"].cumsum() / tot
        curvas[nombre] = dd[[col, "acum"]].rename(columns={col: "pct"})
        for c in CORTES:
            filas.append({"escenario": etiqueta, "indice": nombre,
                          "metrica": f"acumulado_hasta_p{int(c*100)}",
                          "valor_pct": 100 * dd.loc[dd[col] <= c, "empleo"].sum() / tot})
        for c in [0.50, 0.75, 0.80, 0.90]:
            filas.append({"escenario": etiqueta, "indice": nombre,
                          "metrica": f"sobre_p{int(c*100)}",
                          "valor_pct": 100 * dd.loc[dd[col] > c, "empleo"].sum() / tot})
    tab = pd.DataFrame(filas)
    tab["n_ocupaciones_con_empleo"] = d.pp04d_ciuo.nunique()
    tab["empleo_expandido"] = tot
    tab["sin_percentil_pct"] = 100 * sin
    return curvas, tab


print("\n-- Leyendo microdatos EPH --")
cod22, w22 = leer_2022()
print("  2022 T2: ocupados =", len(cod22))
cod15, w15 = leer_2015()
print("  2015 T2: ocupados =", len(cod15))

res = {}
for anio, cods, pesos in [(2022, cod22, w22), (2015, cod15, w15)]:
    for tipo, matriz_usa in [("principal", matriz), ("solo_confiable", matriz_conf)]:
        emp_ciuo, cob = empleo_por_ciuo(cods, pesos, matriz_usa)
        res[(anio, tipo)] = (emp_ciuo, cob)
        print(f"  EPH {anio} T2 | {tipo}: cobertura del crosswalk = {cob:.2f} % | "
              f"celdas CIUO-08 con empleo = {len(emp_ciuo)}")

tablas, curvas = [], {}
for (anio, tipo), (emp_ciuo, cob) in res.items():
    cv, tb = metricas(emp_ciuo, "principal" if tipo == "principal" else "solo_confiable")
    tb.insert(0, "anio", anio)
    tb.insert(2, "muestra", tipo)
    tb["cobertura_crosswalk_pct"] = cob
    tablas.append(tb)
    for k, v in cv.items():
        curvas[(anio, tipo, k)] = v

tabla_arg = pd.concat(tablas, ignore_index=True)
ruta_tab_arg = SAL / "tabla_percentiles_argentina.csv"
tabla_arg.to_csv(ruta_tab_arg, index=False, sep=";", decimal=",")

# --------------------------------------------------------------------- verificacion cruzada
emp_proy = pd.read_csv(COPIAS / "eph/salidas/empleo_por_ciuo08_argentina_2022.csv",
                       sep=";", decimal=",", dtype={"pp04d_ciuo": str})
emp_mio = res[(2022, "principal")][0].rename(columns={"pp04d_ciuo": "pp04d_ciuo"})
emp_proy["pp04d_ciuo"] = emp_proy["pp04d_ciuo"].str.zfill(4)
cmp = emp_proy[["pp04d_ciuo", "empleo"]].merge(
    emp_mio[["pp04d_ciuo", "empleo"]], on="pp04d_ciuo", suffixes=("_proy", "_mio"))
dif_rel = ((cmp.empleo_mio - cmp.empleo_proy).abs() / cmp.empleo_proy.replace(0, np.nan)).max()
print(f"\nChequeo contra empleo_por_ciuo08_argentina_2022.csv: {len(cmp)} celdas, "
      f"diferencia relativa maxima = {dif_rel:.3e}")

emp_proy15 = pd.read_csv(COPIAS / "eph/salidas/empleo_por_ciuo08_argentina_2015.csv",
                         sep=";", decimal=",", dtype={"pp04d_ciuo": str})
emp_proy15["pp04d_ciuo"] = emp_proy15["pp04d_ciuo"].str.zfill(4)
emp_mio15 = res[(2015, "principal")][0]
cmp15 = emp_proy15[["pp04d_ciuo", "empleo"]].merge(
    emp_mio15[["pp04d_ciuo", "empleo"]], on="pp04d_ciuo", suffixes=("_proy", "_mio"))
dif_rel15 = ((cmp15.empleo_mio - cmp15.empleo_proy).abs() / cmp15.empleo_proy.replace(0, np.nan)).max()
print(f"Chequeo contra empleo_por_ciuo08_argentina_2015.csv: {len(cmp15)} celdas, "
      f"diferencia relativa maxima = {dif_rel15:.3e}")

# ------------------------------------------------------------------- tabla comparativa final
p40 = tabla_arg.query("anio==2022 and muestra=='principal' and metrica=='acumulado_hasta_p40'")
p80 = tabla_arg.query("anio==2022 and muestra=='principal' and metrica=='sobre_p80'")
p40c = tabla_arg.query("anio==2022 and muestra=='principal' and metrica=='acumulado_hasta_p40' and indice=='C-AIOE'")
p80c = tabla_arg.query("anio==2022 and muestra=='principal' and metrica=='sobre_p80' and indice=='C-AIOE'")
print("\n=== Argentina 2022 (principal) ===")
print(p40[["indice", "valor_pct"]].to_string(index=False))
print(p80[["indice", "valor_pct"]].to_string(index=False))

INTERNACIONAL = [
    # pais, anio, fuente, indice, bajo_p40, sobre_p80, cita, pagina impresa, nota al pie
    ("Reino Unido",   "2022", "Labour Force Survey (LFS)", "AIOE", "25", "40",
     "Pizzinelli et al. (2023), Secc. 4.1", "17 (Tabla 1) y 18",
     "Valor publicado en el texto del paper, no recalculado. Cita textual: \"the UK has about 25 percent of employment below the lowest 40 percentile of AIOE (value of 0.4 on the x-axis)\" y \"40 percent of employment concentrated above the 80 percentile of AIOE\"."),
    ("Estados Unidos", "2019", "American Community Survey (ACS)", "AIOE", "", "~30",
     "Pizzinelli et al. (2023), Secc. 4.1", "17 (Tabla 1) y 18",
     "Valor publicado, no recalculado. Cita textual: \"The US ranks second in terms of highest exposure levels with almost 30 percent of employment concentrated above the 80 percentile of AIOE\". El paper no publica el valor de EE.UU. para el p40: celda vacia por ausencia de dato, no estimada. Año 2019 = regla del paper (ver fila 'regla del año')."),
    ("Brasil", "2022", "PNAD Continua", "AIOE", "50", "<15",
     "Pizzinelli et al. (2023), Secc. 4.1", "17 (Tabla 1) y 18",
     "Valores publicados: p40 = 50 % (\"while Brazil has 50 percent\"); el tramo superior es una cota (\"less than 15 percent of employment concentrated above the 80 percentile\"), aplicada a Brasil, Colombia y Sudafrica en la misma frase."),
    ("Colombia", "2022", "Gran Encuesta Integrada de Hogares (GEIH)", "AIOE", "", "<15",
     "Pizzinelli et al. (2023), Secc. 4.1", "17 (Tabla 1) y 18",
     "Solo cota superior: menos de 15 % sobre p80. El paper no publica el valor del p40 para Colombia."),
    ("Sudafrica", "2019", "Labour Market Dynamics Survey (LMDSA)", "AIOE", "", "<15",
     "Pizzinelli et al. (2023), Secc. 4.1", "17 (Tabla 1) y 18",
     "Solo cota superior: menos de 15 % sobre p80. Año 2019 segun Tabla 1 del paper."),
    ("India", "2018-19", "Periodic Labour Force Survey (PLFS), 3 digitos ISCO-08", "AIOE", "70", "",
     "Pizzinelli et al. (2023), Secc. 4.1", "17 (Tabla 1) y 18",
     "Valor publicado: p40 = 70 % (\"and India 70 percent\"). India es el unico pais de la Tabla 1 clasificado a 3 digitos ISCO-08, asi que su punto no es estrictamente comparable con el eje de 4 digitos."),
]

filas = []
for esc in ["principal", "solo_confiable"]:
    for idx in ["AIOE", "C-AIOE"]:
        a = tabla_arg.query(f"anio==2022 and muestra=='{esc}' and metrica=='acumulado_hasta_p40' and indice=='{idx}'").valor_pct.iloc[0]
        b = tabla_arg.query(f"anio==2022 and muestra=='{esc}' and metrica=='sobre_p80' and indice=='{idx}'").valor_pct.iloc[0]
        filas.append({"pais": "Argentina", "anio": "2022", "fuente": "EPH, INDEC (2do trim.)",
                      "indice": idx, "muestra": esc, "bajo_p40": round(a, 1),
                      "sobre_p80": round(b, 1),
                      "cita_fuente": "elaboracion propia (VID-17)",
                      "pagina_fuente": "-",
                      "nota": ("Calculo propio, reproducible con "
                               "avances/VID-17/repro_fig4_pizzinelli.py. "
                               + ("Muestra principal (matriz validada, 394 codigos CNO)."
                                  if esc == "principal" else
                                  "Robustez: solo codigos 'confiable' (159 codigos CNO; cubre 85,2 % del empleo)."))})
for pais, anio, fuente, idx, b40, b80, cita, pag, nota in INTERNACIONAL:
    filas.append({"pais": pais, "anio": anio, "fuente": fuente, "indice": idx,
                  "muestra": "-", "bajo_p40": b40, "sobre_p80": b80,
                  "cita_fuente": cita, "pagina_fuente": pag, "nota": nota})
comp = pd.DataFrame(filas)
ruta_comp = SAL / "tabla_percentiles_comparacion_internacional.csv"
comp.to_csv(ruta_comp, index=False, sep=";", decimal=",")
print("\n=== Tabla comparativa final ===")
print(comp.to_string(index=False))

# contraste 2015 -> 2022
print("\n--- Contraste 2015 vs 2022 (mismo pipeline) ---")
for met in ["acumulado_hasta_p40", "sobre_p80"]:
    for idx in ["AIOE", "C-AIOE"]:
        v15 = tabla_arg.query(f"anio==2015 and muestra=='principal' and metrica=='{met}' and indice=='{idx}'").valor_pct.iloc[0]
        v22 = tabla_arg.query(f"anio==2022 and muestra=='principal' and metrica=='{met}' and indice=='{idx}'").valor_pct.iloc[0]
        print(f"  {idx:6s} {met:20s} 2015 = {v15:5.1f} %  2022 = {v22:5.1f} %  ({v22-v15:+.1f} pp)")

# robustez 2022
print("\n--- Robustez (solo codigos 'confiable'), 2022 ---")
for met in ["acumulado_hasta_p40", "sobre_p80"]:
    for idx in ["AIOE", "C-AIOE"]:
        vp = tabla_arg.query(f"anio==2022 and muestra=='principal' and metrica=='{met}' and indice=='{idx}'").valor_pct.iloc[0]
        vr = tabla_arg.query(f"anio==2022 and muestra=='solo_confiable' and metrica=='{met}' and indice=='{idx}'").valor_pct.iloc[0]
        print(f"  {idx:6s} {met:20s} principal = {vp:5.1f} %  confiable = {vr:5.1f} %  ({vr-vp:+.1f} pp)")

# guardar curvas para la figura
for k, v in curvas.items():
    v.assign(anio=k[0], muestra=k[1], indice=k[2]).to_csv(
        SAL / f"tabla_percentiles_curva_{k[0]}_{k[1]}_{k[2].replace('-','')}.csv",
        index=False, sep=";", decimal=",")
# ---------------------------------------------------------------------------- guardas finales
assert tabla_arg.valor_pct.notna().all(), "hay metricas NaN: revisar el merge de algun año"
assert len(tabla_arg) > 0 and len(curvas) == 8, "faltan curvas o filas"
_doc = {("AIOE", "acumulado_hasta_p40"): 42.5, ("AIOE", "sobre_p80"): 25.9,
        ("C-AIOE", "acumulado_hasta_p40"): 41.1, ("C-AIOE", "sobre_p80"): 25.2}
for (idx, met), esperado in _doc.items():
    v = tabla_arg.query(f"anio==2022 and muestra=='principal' and metrica=='{met}' and indice=='{idx}'").valor_pct.iloc[0]
    assert abs(v - esperado) < 0.1, f"{idx} {met}: {v:.2f} != {esperado} (valor documentado)"
print("\nGuardas OK: sin NaN, 8 curvas, y los 4 valores de 2022 reproducen los documentados.")

print("\nProductos en:", SAL)
