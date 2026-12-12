# -*- coding: utf-8 -*-
"""
VID-64 - Contraste cuantitativo entre la matriz publicada (2015 T2) y la de dos ondas,
con distintos universos de codigos, replicando exactamente el pipeline de VID-17
(repro_fig4_pizzinelli.py) que produce la tabla del capitulo 4.

Universos evaluados
  publicada_T2        : 394 codigos = matriz 2015 T2 sin los 14 descartados por la
                        validacion oficial (es la especificacion principal publicada)
  ambas_todos         : matriz de dos ondas completa (482 codigos)
  ambas_sin14         : 468 codigos = matriz de dos ondas sin los 14 descartados
  ambas_sin14_sin6    : 462 codigos = ademas sin los 6 codigos que no existen en
                        ninguna de las dos fuentes oficiales (control de existencia)
  ambas_estricta      : ademas sin los 21 codigos cuyo destino principal empirico cae
                        fuera del grupo CIUO-08 que declara la tabla oficial (C3)

Empleo de referencia: 2022 T2 (12.993.265 puestos expandidos) y 2015 T2.
Eje de percentiles: las 583 ocupaciones CIUO-08 con puntaje de Pizzinelli (sin militares),
como en el capitulo 4. NUNCA sobre las ocupaciones observadas en Argentina.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat

B = Path("/home/lucas/tesis-agentes")
S36 = B / "VID-36/salidas"
COPIA = B / "copia/eph"
SAL = B / "VID-64/salidas"
SAL.mkdir(parents=True, exist_ok=True)
LOG = []


def log(*a):
    t = " ".join(str(x) for x in a)
    print(t, flush=True)
    LOG.append(t)


CIUO_SIN_INDICE = {"0110", "0210", "0310"}
PIZZ_XLS = COPIA / "indices_pizzinelli/AIOE_CAIOE_theta_for_sharing.xlsx"
IND_2015 = COPIA / "ondas/2015_T2/Individual_t215.sav"
IND_2015_T1 = B / "VID-36/data/t115/Individual_t115.sav"
IND_2022 = COPIA / "ondas/2022_T2/usu_individual_T222.xlsx"

# ------------------------------------------------------------------ universo de referencia
pizz = pd.read_excel(PIZZ_XLS, sheet_name="data_ISCO08")
pizz["isco08_str"] = pizz["isco08"].astype(str).str.zfill(4)
uref = pizz.dropna(subset=["aioe_all"]).copy()
uref = uref[~uref.isco08_str.isin(CIUO_SIN_INDICE)].copy()
uref["pct_aioe"] = uref["aioe_all"].rank(pct=True)
uref["pct_caioe"] = uref["c_aioe"].rank(pct=True)
log(f"Universo de referencia (eje de percentiles): {len(uref)} ocupaciones CIUO-08 "
    f"con puntaje ({uref.isco08_str.nunique()} codigos)")

# ------------------------------------------------------------------------------- matrices
def leer_matriz(ruta):
    m = pd.read_csv(ruta, sep=";", decimal=",", dtype={"pp04d_cod": str, "pp04d_ciuo": str})
    m["pp04d_cod"] = m.pp04d_cod.astype(str).str.zfill(5)
    m["pp04d_ciuo"] = m.pp04d_ciuo.astype(str).str.zfill(4)
    m["confiable"] = m["confiable"].astype(str).str.strip().eq("True")
    return m


m_pub = leer_matriz(COPIA / "salidas/matriz_CNO_CIUO_probabilidad.csv")
m_amb = leer_matriz(S36 / "matriz_CNO_CIUO_2015_ambas.csv")
try:
    m_t2 = leer_matriz(S36 / "matriz_CNO_CIUO_2015_T2.csv")
except Exception:
    m_t2 = None
log(f"Matriz publicada (copia/eph): {len(m_pub)} celdas, {m_pub.pp04d_cod.nunique()} CNO, "
    f"{m_pub.loc[m_pub.confiable, 'pp04d_cod'].nunique()} confiables")
log(f"Matriz 2 ondas (VID-36)     : {len(m_amb)} celdas, {m_amb.pp04d_cod.nunique()} CNO, "
    f"{m_amb.loc[m_amb.confiable, 'pp04d_cod'].nunique()} confiables")

# ------------------------------------------------------- universos de codigos a evaluar
val = pd.read_csv(SAL / "validacion_74_codigos.csv", sep=";", decimal=",",
                  dtype={"pp04d_cod": str}) if (SAL / "validacion_74_codigos.csv").exists() else None
DESCARTADOS_T2 = {"06002", "33333", "45662", "48203", "49202", "55312", "59313", "73113",
                  "74314", "81101", "81121", "81123", "81323", "99999"}

nuevos_amb = set(m_amb.pp04d_cod) - set(m_pub.pp04d_cod)
sin_clasif = set()
c3_falla = set()
if val is not None:
    sin_clasif = set(val.loc[~val.en_universo_oficial.astype(bool), "pp04d_cod"])
    c3_falla = set(val.loc[val.destino_principal_dentro_del_grupo_oficial.astype(str) == "False",
                           "pp04d_cod"])
log(f"\nCodigos que agrega la matriz de dos ondas respecto de la publicada: {len(nuevos_amb)}")
log(f"  sin existencia en el clasificador oficial : {len(sin_clasif)} -> {sorted(sin_clasif)}")
log(f"  destino principal fuera del grupo oficial : {len(c3_falla)} -> {sorted(c3_falla)}")

UNIVERSOS = {
    "publicada_T2":                (set(m_pub.pp04d_cod) - DESCARTADOS_T2, m_pub),
    "ambas_todos":                 (set(m_amb.pp04d_cod), m_amb),
    "ambas_sin14":                 (set(m_amb.pp04d_cod) - DESCARTADOS_T2, m_amb),
    "ambas_sin14_sin6":            (set(m_amb.pp04d_cod) - DESCARTADOS_T2 - sin_clasif, m_amb),
    "ambas_sin14_sin6_sinC3":      (set(m_amb.pp04d_cod) - DESCARTADOS_T2 - sin_clasif - c3_falla, m_amb),
}

# ------------------------------------------------------------------------------ microdatos
def leer_2022():
    d = pd.read_excel(IND_2022, usecols=["PONDERA", "ESTADO", "PP04D_COD"],
                      dtype={"PP04D_COD": str}, engine="calamine")
    d = d[d.ESTADO == 1]
    return d.PP04D_COD.astype(str).str.strip().str.zfill(5), d.PONDERA.astype(float)


def leer_2015(ruta):
    d, _ = pyreadstat.read_sav(str(ruta), usecols=["estado", "pondera", "pp04d_cod"],
                               apply_value_formats=False)
    d = d[d.estado == 1]
    return d.pp04d_cod.astype(str).str.strip().str.zfill(5), d.pondera.astype(float)


log("\nLeyendo microdatos...")
c22, w22 = leer_2022()
c15, w15 = leer_2015(IND_2015)
c15b, w15b = leer_2015(IND_2015_T1)
log(f"  2022 T2 ocupados {len(c22):,} | 2015 T2 ocupados {len(c15):,} | 2015 T1 ocupados {len(c15b):,}")


def empleo_por_ciuo(codigos, pesos, matriz):
    emp = (pd.DataFrame({"pp04d_cod": np.asarray(codigos), "pondera": np.asarray(pesos, float)})
           .groupby("pp04d_cod", as_index=False)["pondera"].sum()
           .rename(columns={"pondera": "empleo_cno"}))
    j = matriz.merge(emp, on="pp04d_cod", how="inner")
    j["empleo"] = j.empleo_cno * j.probabilidad
    out = (j.groupby("pp04d_ciuo", as_index=False)
           .agg(empleo=("empleo", "sum"), aioe=("aioe_all", "first"), c_aioe=("c_aioe", "first")))
    cob = 100 * emp.loc[emp.pp04d_cod.isin(set(matriz.pp04d_cod)), "empleo_cno"].sum() / emp.empleo_cno.sum()
    return out, cob


def metricas(empleo_ciuo):
    d = empleo_ciuo.merge(uref[["isco08_str", "pct_aioe", "pct_caioe"]],
                          left_on="pp04d_ciuo", right_on="isco08_str", how="left")
    d = d.dropna(subset=["pct_aioe"]).copy()
    tot = d.empleo.sum()
    out = {}
    for col, nom in [("pct_aioe", "AIOE"), ("pct_caioe", "C-AIOE")]:
        out[f"{nom}|bajo_p40"] = 100 * d.loc[d[col] <= 0.40, "empleo"].sum() / tot
        out[f"{nom}|sobre_p80"] = 100 * d.loc[d[col] > 0.80, "empleo"].sum() / tot
    out["_empleo_mapeado"] = tot
    out["_n_ciuo"] = d.pp04d_ciuo.nunique()
    return out


# ------------------------------------------------------------------------------ corridas
CORTES = ["AIOE|bajo_p40", "AIOE|sobre_p80", "C-AIOE|bajo_p40", "C-AIOE|sobre_p80"]
filas = []
for nombre, (cods, matriz) in UNIVERSOS.items():
    mm = matriz[matriz.pp04d_cod.isin(cods)]
    for etiqueta_muestra, mat_usa in [("principal", mm),
                                      ("solo_confiable", mm[mm.confiable])]:
        for anio, cc, ww in [("2022", c22, w22), ("2015", c15, w15)]:
            e, cob = empleo_por_ciuo(cc, ww, mat_usa)
            met = metricas(e)
            filas.append({"universo": nombre, "muestra": etiqueta_muestra, "anio": anio,
                          "codigos_cno": mat_usa.pp04d_cod.nunique(),
                          "cobertura_empleo_pct": cob, **{k: met[k] for k in CORTES},
                          "empleo_mapeado": met["_empleo_mapeado"], "n_ciuo": met["_n_ciuo"]})
    log(f"\n[{nombre}] codigos {len(cods)}")

tab = pd.DataFrame(filas)
tab.to_csv(SAL / "contraste_universos_capitulo4.csv", index=False, sep=";", decimal=",")

log("\n" + "=" * 110)
log("SHARES DE LA DISTRIBUCION (2022 T2, empleo expandido), por universo y muestra")
log("=" * 110)
piv = tab[tab.anio == "2022"].pivot_table(index=["universo", "muestra"],
                                          values=CORTES + ["cobertura_empleo_pct", "codigos_cno"])
log(piv.round(3).to_string())

log("\n" + "=" * 110)
log("DIFERENCIA CONTRA LA ESPECIFICACION PUBLICADA (2015 T2, 394 codigos)")
log("=" * 110)
base = piv.loc[("publicada_T2", "principal")]
for u in UNIVERSOS:
    r = piv.loc[(u, "principal")]
    log(f"  {u:<24} AIOE p40 {r['AIOE|bajo_p40']:6.2f} ({r['AIOE|bajo_p40'] - base['AIOE|bajo_p40']:+.2f} pp) "
        f"| AIOE p80 {r['AIOE|sobre_p80']:6.2f} ({r['AIOE|sobre_p80'] - base['AIOE|sobre_p80']:+.2f}) "
        f"| C-AIOE p40 {r['C-AIOE|bajo_p40']:6.2f} ({r['C-AIOE|bajo_p40'] - base['C-AIOE|bajo_p40']:+.2f}) "
        f"| C-AIOE p80 {r['C-AIOE|sobre_p80']:6.2f} ({r['C-AIOE|sobre_p80'] - base['C-AIOE|sobre_p80']:+.2f}) "
        f"| cobertura {r.cobertura_empleo_pct:.2f} %")

log("\n" + "=" * 110)
log("CONTRASTE 2015 -> 2022 CON LA MISMA MATRIZ (referencia 2015 T2)")
log("=" * 110)
for u in UNIVERSOS:
    a = piv.loc[(u, "principal")]
    b = tab[(tab.universo == u) & (tab.muestra == "principal") & (tab.anio == "2015")].iloc[0]
    log(f"  {u:<24} AIOE p40 {b['AIOE|bajo_p40']:6.2f} -> {a['AIOE|bajo_p40']:6.2f} "
        f"({a['AIOE|bajo_p40'] - b['AIOE|bajo_p40']:+.2f} pp) | "
        f"AIOE p80 {b['AIOE|sobre_p80']:5.2f} -> {a['AIOE|sobre_p80']:5.2f} "
        f"({a['AIOE|sobre_p80'] - b['AIOE|sobre_p80']:+.2f})")

# 2015 tomado de la muestra agrupada (T1+T2) como referencia alternativa
log("\nSensibilidad: referencia 2015 tomada del empleo agrupado T1+T2 (matriz de dos ondas)")
c15p = pd.concat([c15, c15b]); w15p = pd.concat([w15, w15b])
for u in ["ambas_sin14", "ambas_sin14_sin6"]:
    cods, matriz = UNIVERSOS[u]
    mm = matriz[matriz.pp04d_cod.isin(cods)]
    e, cob = empleo_por_ciuo(c15p, w15p, mm)
    met = metricas(e)
    a = piv.loc[(u, "principal")]
    log(f"  {u:<24} AIOE p40 {met['AIOE|bajo_p40']:6.2f} -> {a['AIOE|bajo_p40']:6.2f} "
        f"({a['AIOE|bajo_p40'] - met['AIOE|bajo_p40']:+.2f} pp) | "
        f"AIOE p80 {met['AIOE|sobre_p80']:5.2f} -> {a['AIOE|sobre_p80']:5.2f} "
        f"({a['AIOE|sobre_p80'] - met['AIOE|sobre_p80']:+.2f}) | cobertura 2015 {cob:.2f} %")

(SAL / "log_contraste_universos.txt").write_text("\n".join(LOG), encoding="utf-8")
log("\nEscrito en VID-64/salidas/")
