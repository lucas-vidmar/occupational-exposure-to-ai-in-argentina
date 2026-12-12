# -*- coding: utf-8 -*-
"""
VID-64 - Regeneracion de la tabla del capitulo 4 con la matriz que se adopta como principal.

Matriz adoptada: la de las dos ondas de doble codificacion de 2015 (T1 + T2), restringida
al universo que pasa la validacion oficial de VID-64:
  - 482 codigos CNO de la matriz de dos ondas
  - menos los 14 que la validacion oficial ya descartaba con la muestra de 2015 T2
  - menos los 25 que rechaza VID-64 (4 inexistentes en el clasificador + 21 con destino
    principal empirico fuera del grupo CIUO-08 de la tabla oficial)
  = 443 codigos

Pipeline identico al de VID-17 (repro_fig4_pizzinelli.py), que produce la tabla publicada:
eje de percentiles sobre las 583 ocupaciones CIUO-08 con puntaje de Pizzinelli (sin
militares), empleo argentino repartido por asignacion fraccional.

Salidas: salidas/tabla_4_1_regenerada.md, tabla_4_2_arg_regenerada.md,
tabla_percentiles_argentina_VID64.csv, lista_codigos_confiables.csv,
numeros_a_actualizar.csv + log.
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
LOG = []


def log(*a):
    t = " ".join(str(x) for x in a)
    print(t, flush=True)
    LOG.append(t)


CIUO_SIN_INDICE = {"0110", "0210", "0310"}
DESCARTADOS = {"06002", "33333", "45662", "48203", "49202", "55312", "59313", "73113",
               "74314", "81101", "81121", "81123", "81323", "99999"}

pizz = pd.read_excel(COPIA / "indices_pizzinelli/AIOE_CAIOE_theta_for_sharing.xlsx",
                     sheet_name="data_ISCO08")
pizz["isco08_str"] = pizz.isco08.astype(str).str.zfill(4)
uref = pizz.dropna(subset=["aioe_all"]).copy()
uref = uref[~uref.isco08_str.isin(CIUO_SIN_INDICE)].copy()
uref["pct_aioe"] = uref.aioe_all.rank(pct=True)
uref["pct_caioe"] = uref.c_aioe.rank(pct=True)
log(f"Universo de percentiles: {len(uref)} ocupaciones CIUO-08 con puntaje")


def leer_matriz(ruta):
    m = pd.read_csv(ruta, sep=";", decimal=",", dtype={"pp04d_cod": str, "pp04d_ciuo": str})
    m["pp04d_cod"] = m.pp04d_cod.astype(str).str.zfill(5)
    m["pp04d_ciuo"] = m.pp04d_ciuo.astype(str).str.zfill(4)
    m["confiable"] = m["confiable"].astype(str).str.strip().eq("True")
    return m


val = pd.read_csv(SAL / "validacion_74_codigos.csv", sep=";", decimal=",",
                  dtype={"pp04d_cod": str})
RECHAZADOS = set(val.loc[val.veredicto == "RECHAZADO", "pp04d_cod"])
FUERA = DESCARTADOS | RECHAZADOS

M_PUB = leer_matriz(COPIA / "salidas/matriz_CNO_CIUO_probabilidad.csv")
M_AMB = leer_matriz(S36 / "matriz_CNO_CIUO_2015_ambas.csv")
U_PUB = set(M_PUB.pp04d_cod) - DESCARTADOS
M_AMB_V = M_AMB[M_AMB.pp04d_cod.isin(set(M_AMB.pp04d_cod) - FUERA)].copy()
U_AMB = set(M_AMB_V.pp04d_cod)
log(f"Universo publicado: {len(U_PUB)} codigos | universo adoptado (dos ondas validado): "
    f"{len(U_AMB)} codigos")

# ------------------------------------------------------------------------------ empleo
def leer_2022():
    d = pd.read_excel(COPIA / "ondas/2022_T2/usu_individual_T222.xlsx",
                      usecols=["PONDERA", "ESTADO", "PP04D_COD"],
                      dtype={"PP04D_COD": str}, engine="calamine")
    d = d[d.ESTADO == 1]
    return d.PP04D_COD.astype(str).str.strip().str.zfill(5), d.PONDERA.astype(float)


def leer_2015(ruta):
    d, _ = pyreadstat.read_sav(str(ruta), usecols=["estado", "pondera", "pp04d_cod"],
                               apply_value_formats=False)
    d = d[d.estado == 1]
    return d.pp04d_cod.astype(str).str.strip().str.zfill(5), d.pondera.astype(float)


c22, w22 = leer_2022()
c15, w15 = leer_2015(COPIA / "ondas/2015_T2/Individual_t215.sav")

CORTES = [0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.75, 0.80, 0.90]


def corrida(codigos, pesos, matriz, etiqueta, anio):
    emp = (pd.DataFrame({"pp04d_cod": np.asarray(codigos), "pondera": np.asarray(pesos, float)})
           .groupby("pp04d_cod", as_index=False).pondera.sum().rename(columns={"pondera": "empleo_cno"}))
    j = matriz.merge(emp, on="pp04d_cod", how="inner")
    j["empleo"] = j.empleo_cno * j.probabilidad
    e = (j.groupby("pp04d_ciuo", as_index=False)
         .agg(empleo=("empleo", "sum"), aioe=("aioe_all", "first"), c_aioe=("c_aioe", "first")))
    cob = 100 * emp.loc[emp.pp04d_cod.isin(set(matriz.pp04d_cod)), "empleo_cno"].sum() / emp.empleo_cno.sum()
    d = e.merge(uref[["isco08_str", "pct_aioe", "pct_caioe"]],
                left_on="pp04d_ciuo", right_on="isco08_str", how="left")
    d = d.dropna(subset=["pct_aioe"]).copy()
    tot = d.empleo.sum()
    filas, curvas = [], {}
    for col, nom in [("pct_aioe", "AIOE"), ("pct_caioe", "C-AIOE")]:
        dd = d.sort_values(col).copy()
        dd["acum"] = dd.empleo.cumsum() / tot
        curvas[nom] = dd[[col, "acum", "empleo"]].rename(columns={col: "pct"})
        for c in CORTES:
            filas.append({"anio": anio, "escenario": etiqueta, "indice": nom,
                          "metrica": f"acumulado_hasta_p{int(c * 100)}",
                          "valor_pct": 100 * dd.loc[dd[col] <= c, "empleo"].sum() / tot})
        for c in [0.50, 0.75, 0.80, 0.90]:
            filas.append({"anio": anio, "escenario": etiqueta, "indice": nom,
                          "metrica": f"sobre_p{int(c * 100)}",
                          "valor_pct": 100 * dd.loc[dd[col] > c, "empleo"].sum() / tot})
    t = pd.DataFrame(filas)
    t["cobertura_crosswalk_pct"] = cob
    t["n_ocupaciones_con_empleo"] = d.pp04d_ciuo.nunique()
    t["empleo_expandido"] = tot
    return t, curvas, cob


tablas, curvas = [], {}
for etq, mat in [("principal", M_AMB_V), ("solo_confiable", M_AMB_V[M_AMB_V.confiable])]:
    for anio, cc, ww in [(2022, c22, w22), (2015, c15, w15)]:
        t, cv, cob = corrida(cc, ww, mat, etq, anio)
        tablas.append(t)
        for k, v in cv.items():
            curvas[(anio, etq, k)] = v
        log(f"  {etq:<15} {anio}: cobertura del crosswalk {cob:.2f} % | "
            f"CIUO con empleo {t.n_ocupaciones_con_empleo.iloc[0]}")
tab = pd.concat(tablas, ignore_index=True)
tab.to_csv(SAL / "tabla_percentiles_argentina_VID64.csv", index=False, sep=";", decimal=",")


def g(anio, esc, idx, met):
    return float(tab.query(f"anio=={anio} and escenario=='{esc}' and indice=='{idx}' "
                           f"and metrica=='{met}'").valor_pct.iloc[0])


# ------------------------------------------------------------------- tabla 4.1 y variaciones
filas = []
for idx in ["AIOE", "C-AIOE"]:
    for esc, nombre in [("principal", "muestra principal"),
                        ("solo_confiable", "solo codigos confiables")]:
        a1, a2 = g(2015, esc, idx, "acumulado_hasta_p40"), g(2022, esc, idx, "acumulado_hasta_p40")
        b1, b2 = g(2015, esc, idx, "sobre_p80"), g(2022, esc, idx, "sobre_p80")
        filas.append({"indicador": f"{idx}, {nombre}", "p40_2015": a1, "p80_2015": b1,
                      "p40_2022": a2, "p80_2022": b2,
                      "var_p40_pp": a2 - a1, "var_p80_pp": b2 - b1})
t41 = pd.DataFrame(filas)
t41.to_csv(SAL / "tabla_4_1_regenerada.csv", index=False, sep=";", decimal=",")

n_conf = M_AMB_V.loc[M_AMB_V.confiable, "pp04d_cod"].nunique()
cob_conf22 = tab.query("anio==2022 and escenario=='solo_confiable'").cobertura_crosswalk_pct.iloc[0]
cob_conf15 = tab.query("anio==2015 and escenario=='solo_confiable'").cobertura_crosswalk_pct.iloc[0]
cob_ppal22 = tab.query("anio==2022 and escenario=='principal'").cobertura_crosswalk_pct.iloc[0]
cob_ppal15 = tab.query("anio==2015 and escenario=='principal'").cobertura_crosswalk_pct.iloc[0]

with open(SAL / "tabla_4_1_regenerada.md", "w", encoding="utf-8") as f:
    f.write("**Tabla 4.1 (regenerada con la matriz de dos ondas, VID-64).** Porcentaje del empleo "
            "argentino por debajo del percentil 40 y por encima del percentil 80 del indice, "
            "sobre el eje de las 583 ocupaciones CIUO-08 con puntaje. Elaboracion propia sobre "
            "EPH 2015 T2 y EPH 2022 T2 con la matriz de correspondencia de las dos ondas de "
            "doble codificacion de 2015 (T1 + T2) restringida al universo validado "
            f"({len(U_AMB)} codigos CNO). La variante de robustez usa solo los codigos con "
            f"retencion de masa de probabilidad mayor o igual a 0,80 y al menos diez "
            f"observaciones en la base de enlace ({n_conf} codigos CNO; cubre "
            f"{cob_conf22:.1f} % del empleo de 2022 y {cob_conf15:.1f} % del de 2015).\n\n")
    f.write("| Indicador | 2015 bajo p40 | 2015 sobre p80 | 2022 bajo p40 | 2022 sobre p80 | "
            "Variacion bajo p40 | Variacion sobre p80 |\n")
    f.write("| --- | :-: | :-: | :-: | :-: | :-: | :-: |\n")
    for r in t41.itertuples():
        f.write(f"| {r.indicador} | {r.p40_2015:.1f} % | {r.p80_2015:.1f} % | "
                f"{r.p40_2022:.1f} % | {r.p80_2022:.1f} % | "
                f"{r.var_p40_pp:+.1f} pp | {r.var_p80_pp:+.1f} pp |\n")

# tabla 4.2, fila Argentina
with open(SAL / "tabla_4_2_arg_regenerada.md", "w", encoding="utf-8") as f:
    f.write("| Pais | Anio | Fuente | AIOE bajo p40 | AIOE sobre p80 | C-AIOE bajo p40 | "
            "C-AIOE sobre p80 |\n| --- | :-: | --- | :-: | :-: | :-: | :-: |\n")
    f.write(f"| Argentina | 2022 | EPH 2022 T2, INDEC (calculo propio, matriz de dos ondas) | "
            f"{g(2022, 'principal', 'AIOE', 'acumulado_hasta_p40'):.1f} % | "
            f"{g(2022, 'principal', 'AIOE', 'sobre_p80'):.1f} % | "
            f"{g(2022, 'principal', 'C-AIOE', 'acumulado_hasta_p40'):.1f} % | "
            f"{g(2022, 'principal', 'C-AIOE', 'sobre_p80'):.1f} % |\n")
    f.write(f"| Argentina, robustez (solo codigos confiables) | 2022 | EPH 2022 T2, INDEC "
            f"(calculo propio, matriz de dos ondas) | "
            f"{g(2022, 'solo_confiable', 'AIOE', 'acumulado_hasta_p40'):.1f} % | "
            f"{g(2022, 'solo_confiable', 'AIOE', 'sobre_p80'):.1f} % | "
            f"{g(2022, 'solo_confiable', 'C-AIOE', 'acumulado_hasta_p40'):.1f} % | "
            f"{g(2022, 'solo_confiable', 'C-AIOE', 'sobre_p80'):.1f} % |\n")

# ---------------------------------------------------------------- numeros a actualizar
def viejo(anio, esc, idx, met):
    p = Path("/home/lucas/tesis-agentes/VID-17/salidas/tabla_percentiles_argentina.csv")
    d = pd.read_csv(p, sep=";", decimal=",")
    return float(d.query(f"anio=={anio} and escenario=='{esc}' and indice=='{idx}' "
                         f"and metrica=='{met}'").valor_pct.iloc[0])


NUEVOS = []
for esc in ["principal", "solo_confiable"]:
    for idx in ["AIOE", "C-AIOE"]:
        for met in ["acumulado_hasta_p10", "acumulado_hasta_p40", "acumulado_hasta_p80",
                    "sobre_p80", "sobre_p90"]:
            for anio in [2015, 2022]:
                NUEVOS.append({"anio": anio, "escenario": esc, "indice": idx, "metrica": met,
                               "valor_publicado_pct": viejo(anio, esc, idx, met),
                               "valor_regenerado_pct": g(anio, esc, idx, met)})
num = pd.DataFrame(NUEVOS)
num["diferencia_pp"] = num.valor_regenerado_pct - num.valor_publicado_pct
num.to_csv(SAL / "numeros_a_actualizar.csv", index=False, sep=";", decimal=",")

# ------------------------------------------------------------------ codigos confiables
_top = (M_AMB_V[M_AMB_V.confiable].sort_values("probabilidad", ascending=False)
        .groupby("pp04d_cod").pp04d_ciuo.first().rename("destino_principal"))
conf = (M_AMB_V[M_AMB_V.confiable]
        .groupby("pp04d_cod", as_index=False)
        .agg(poblacion_2015_ambas=("poblacion", "first"), n_obs=("n_obs", "first"),
             retencion=("retencion", "first")))
conf = conf.merge(_top, on="pp04d_cod", how="left")
emp22 = pd.read_csv(B / "VID-64/data/empleo_2022_por_cno.csv", sep=";", decimal=",",
                    dtype={"cno5": str}).set_index("cno5").poblacion
conf["empleo_2022_t2"] = conf.pp04d_cod.map(emp22).fillna(0.0)
conf = conf.sort_values("pp04d_cod")
conf.to_csv(SAL / "lista_codigos_confiables.csv", index=False, sep=";", decimal=",")
log(f"\nCodigos confiables en la matriz adoptada: {len(conf)} (antes 159 en la publicada)")

# ------------------------------------------------------------------------------- informe
log("\n" + "=" * 100)
log("TABLA 4.1 REGENERADA (matriz de dos ondas validada, 443 codigos CNO)")
log("=" * 100)
log(t41.round(2).to_string(index=False))
log(f"\nCobertura del crosswalk: principal 2022 {cob_ppal22:.2f} % / 2015 {cob_ppal15:.2f} % | "
    f"solo confiables 2022 {cob_conf22:.2f} % / 2015 {cob_conf15:.2f} %")
log(f"Variante de robustez: {n_conf} codigos CNO")

log("\n" + "=" * 100)
log("CURVA ACUMULADA 2022 CON AIOE (valores que cita el texto del capitulo 4)")
log("=" * 100)
cv = curvas[(2022, "principal", "AIOE")].sort_values("pct")
for c in CORTES:
    log(f"  hasta p{int(c * 100):>2}: {100 * cv.loc[cv.pct <= c, 'empleo'].sum() / cv.empleo.sum():5.1f} %  "
    f"(publicado: {viejo(2022, 'principal', 'AIOE', f'acumulado_hasta_p{int(c * 100)}'):5.1f} %)")

log("\n" + "=" * 100)
log("DIFERENCIAS CONTRA LA TABLA PUBLICADA")
log("=" * 100)
m = num[num.metrica.isin(["acumulado_hasta_p40", "sobre_p80"])]
log(m.round(3).to_string(index=False))

resumen = {
    "ticket": "VID-64",
    "matriz_adoptada": "2015 T1 + 2015 T2 (dos ondas de doble codificacion), universo validado",
    "codigos_cno": len(U_AMB), "codigos_confiables": int(len(conf)),
    "cobertura_crosswalk_2022_pct": cob_ppal22, "cobertura_crosswalk_2015_pct": cob_ppal15,
    "cobertura_confiables_2022_pct": cob_conf22,
    "tabla_4_1": t41.round(3).to_dict(orient="records"),
}
with open(SAL / "tabla_capitulo4_regenerada.json", "w", encoding="utf-8") as f:
    json.dump(resumen, f, indent=2, ensure_ascii=False)
(SAL / "log_regeneracion_capitulo4.txt").write_text("\n".join(LOG), encoding="utf-8")
log("\nEscrito en VID-64/salidas/")
