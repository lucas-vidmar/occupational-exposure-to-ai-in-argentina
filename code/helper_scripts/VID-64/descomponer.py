# -*- coding: utf-8 -*-
"""
VID-64 - Descomposicion del cambio de los shares del capitulo 4.

El movimiento de los cortes al pasar de la matriz publicada (2015 T2) a la de dos ondas
tiene dos causas que hay que separar:

  (a) REESTIMACION: los 394 codigos que ya estaban en la especificacion publicada reciben
      probabilidades CNO x CIUO nuevas, estimadas con la muestra duplicada.
  (b) CODIGOS NUEVOS: los 74 codigos que la muestra de 2015 T1 agrega.

Se calculan las cuatro combinaciones: {matriz, universo} x {T2, ambas}.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat

B = Path("/home/lucas/tesis-agentes")
S36 = B / "VID-36/salidas"
COPIA = B / "copia/eph"
SAL = B / "VID-64/salidas"
LOG = []


def log(*a):
    t = " ".join(str(x) for x in a)
    print(t, flush=True)
    LOG.append(t)


CIUO_SIN_INDICE = {"0110", "0210", "0310"}
pizz = pd.read_excel(COPIA / "indices_pizzinelli/AIOE_CAIOE_theta_for_sharing.xlsx",
                     sheet_name="data_ISCO08")
pizz["isco08_str"] = pizz.isco08.astype(str).str.zfill(4)
uref = pizz.dropna(subset=["aioe_all"]).copy()
uref = uref[~uref.isco08_str.isin(CIUO_SIN_INDICE)].copy()
uref["pct_aioe"] = uref.aioe_all.rank(pct=True)
uref["pct_caioe"] = uref.c_aioe.rank(pct=True)


def leer_matriz(ruta):
    m = pd.read_csv(ruta, sep=";", decimal=",", dtype={"pp04d_cod": str, "pp04d_ciuo": str})
    m["pp04d_cod"] = m.pp04d_cod.astype(str).str.zfill(5)
    m["pp04d_ciuo"] = m.pp04d_ciuo.astype(str).str.zfill(4)
    m["confiable"] = m["confiable"].astype(str).str.strip().eq("True")
    return m


m_pub = leer_matriz(COPIA / "salidas/matriz_CNO_CIUO_probabilidad.csv")
m_amb = leer_matriz(S36 / "matriz_CNO_CIUO_2015_ambas.csv")

val = pd.read_csv(SAL / "validacion_74_codigos.csv", sep=";", decimal=",",
                  dtype={"pp04d_cod": str})
RECHAZADOS = set(val.loc[val.veredicto == "RECHAZADO", "pp04d_cod"])
DESCARTADOS = {"06002", "33333", "45662", "48203", "49202", "55312", "59313", "73113",
               "74314", "81101", "81121", "81123", "81323", "99999"}

U_PUB = set(m_pub.pp04d_cod) - DESCARTADOS
U_AMB = set(m_amb.pp04d_cod) - DESCARTADOS - RECHAZADOS
log(f"Universo publico (T2): {len(U_PUB)} codigos")
log(f"Universo dos ondas (validado): {len(U_AMB)} codigos "
    f"({len(U_AMB - U_PUB)} nuevos, {len(U_PUB - U_AMB)} que la publicada tiene y la otra no)")

# 2022
d22 = pd.read_excel(COPIA / "ondas/2022_T2/usu_individual_T222.xlsx",
                    usecols=["PONDERA", "ESTADO", "PP04D_COD"], dtype={"PP04D_COD": str},
                    engine="calamine")
d22 = d22[d22.ESTADO == 1]
c22, w22 = d22.PP04D_COD.astype(str).str.strip().str.zfill(5), d22.PONDERA.astype(float)
# 2015 T2
d15, _ = pyreadstat.read_sav(str(COPIA / "ondas/2015_T2/Individual_t215.sav"),
                             usecols=["estado", "pondera", "pp04d_cod"],
                             apply_value_formats=False)
d15 = d15[d15.estado == 1]
c15, w15 = d15.pp04d_cod.astype(str).str.strip().str.zfill(5), d15.pondera.astype(float)


def shares(codigos, pesos, matriz, codigos_validos):
    emp = (pd.DataFrame({"pp04d_cod": np.asarray(codigos), "w": np.asarray(pesos, float)})
           .groupby("pp04d_cod", as_index=False)["w"].sum())
    mm = matriz[matriz.pp04d_cod.isin(codigos_validos)]
    j = mm.merge(emp, on="pp04d_cod", how="inner")
    j["empleo"] = j.w * j.probabilidad
    e = j.groupby("pp04d_ciuo", as_index=False).empleo.sum()
    e = e.merge(uref[["isco08_str", "pct_aioe", "pct_caioe"]],
                left_on="pp04d_ciuo", right_on="isco08_str", how="inner")
    tot = e.empleo.sum()
    cob = 100 * emp.loc[emp.pp04d_cod.isin(codigos_validos), "w"].sum() / emp.w.sum()
    return {
        "AIOE_p40": 100 * e.loc[e.pct_aioe <= .40, "empleo"].sum() / tot,
        "AIOE_p80": 100 * e.loc[e.pct_aioe > .80, "empleo"].sum() / tot,
        "C-AIOE_p40": 100 * e.loc[e.pct_caioe <= .40, "empleo"].sum() / tot,
        "C-AIOE_p80": 100 * e.loc[e.pct_caioe > .80, "empleo"].sum() / tot,
        "cobertura": cob,
    }


CASOS = {
    "A. publicada (T2, 394 codigos)":            (m_pub, U_PUB),
    "B. ambas, mismo universo que A":            (m_amb, U_PUB),
    "C. ambas, universo validado completo":      (m_amb, U_AMB),
    "D. T2, universo validado de dos ondas":     (m_pub, U_AMB),
}
filas = []
for nombre, (mat, univ) in CASOS.items():
    for anio, cc, ww in [("2022", c22, w22), ("2015", c15, w15)]:
        s = shares(cc, ww, mat, univ)
        filas.append({"caso": nombre, "anio": anio, "codigos": len(mat[mat.pp04d_cod.isin(univ)].pp04d_cod.unique()), **s})
tab = pd.DataFrame(filas)
tab.to_csv(SAL / "descomposicion_reestimacion_vs_codigos_nuevos.csv", index=False, sep=";", decimal=",")

log("\n" + "=" * 104)
log("SHARES DE 2022 SEGUN CASO")
log("=" * 104)
log(tab[tab.anio == "2022"].round(3).to_string(index=False))
log("\n" + "=" * 104)
log("DESCOMPOSICION DEL MOVIMIENTO (2022)")
log("=" * 104)
a = tab.query("caso=='A. publicada (T2, 394 codigos)' and anio=='2022'").iloc[0]
b = tab.query("caso=='B. ambas, mismo universo que A' and anio=='2022'").iloc[0]
c = tab.query("caso=='C. ambas, universo validado completo' and anio=='2022'").iloc[0]
for k in ["AIOE_p40", "AIOE_p80", "C-AIOE_p40", "C-AIOE_p80"]:
    log(f"  {k:<12} publicada {a[k]:6.2f} | + reestimacion {b[k]:6.2f} ({b[k]-a[k]:+.2f}) "
        f"| + codigos nuevos {c[k]:6.2f} ({c[k]-b[k]:+.2f}) = total {c[k]-a[k]:+.2f} pp")
log(f"  cobertura    {a.cobertura:6.2f} | reestimacion {b.cobertura:6.2f} "
    f"| con nuevos {c.cobertura:6.2f}")

log("\n" + "=" * 104)
log("CORRIMIENTO 2015 -> 2022 SEGUN CASO (misma matriz en los dos anos)")
log("=" * 104)
for caso in CASOS:
    g = tab[tab.caso == caso].set_index("anio")
    log(f"  {caso:<40} AIOE p40 {g.loc['2015','AIOE_p40']:6.2f} -> {g.loc['2022','AIOE_p40']:6.2f} "
        f"({g.loc['2022','AIOE_p40']-g.loc['2015','AIOE_p40']:+.2f}) | "
        f"AIOE p80 {g.loc['2015','AIOE_p80']:5.2f} -> {g.loc['2022','AIOE_p80']:5.2f} "
        f"({g.loc['2022','AIOE_p80']-g.loc['2015','AIOE_p80']:+.2f}) | "
        f"C-AIOE p40 {g.loc['2015','C-AIOE_p40']:5.2f} -> {g.loc['2022','C-AIOE_p40']:5.2f} "
        f"({g.loc['2022','C-AIOE_p40']-g.loc['2015','C-AIOE_p40']:+.2f}) | "
        f"C-AIOE p80 {g.loc['2015','C-AIOE_p80']:5.2f} -> {g.loc['2022','C-AIOE_p80']:5.2f} "
        f"({g.loc['2022','C-AIOE_p80']-g.loc['2015','C-AIOE_p80']:+.2f})")

(SAL / "log_descomposicion.txt").write_text("\n".join(LOG), encoding="utf-8")
print("\nEscrito en VID-64/salidas/")
