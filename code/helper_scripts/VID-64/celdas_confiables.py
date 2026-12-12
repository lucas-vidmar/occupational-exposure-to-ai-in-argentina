# -*- coding: utf-8 -*-
"""
VID-64 - Recuento de las celdas 'confiable' con menos de 10 observaciones en la celda.

VID-38 reporta "1068 celdas confiables con n_observaciones de celda < 10" y lo declara
esperado: la bandera `confiable` se define por codigo CNO (n >= 10 en el codigo), no por
celda, asi que muchas celdas de un codigo confiable tienen pocas observaciones propias.
Aca se reproduce ese recuento con la matriz publicada y se recalcula con la matriz que
VID-64 adopta.

El n de celda no esta en la matriz (la columna n_obs es el del codigo CNO); se reconstruye
de los microdatos crudos, que es la unica fuente.
"""
from pathlib import Path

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


def celdas_de(rci, riv):
    c = pd.read_stata(rci, convert_categoricals=False)
    i, _ = pyreadstat.read_sav(str(riv), apply_value_formats=False)
    c["CODUSU"] = c["CODUSU"].str.strip()
    i["CODUSU"] = i["CODUSU"].astype(str).str.strip()
    k = ["CODUSU", "nro_hogar", "componente", "ano4", "trimestre"]
    m = c.merge(i[k + ["pp04d_cod", "pondera", "estado"]], on=k, how="left",
                suffixes=("_ciuo", "_indiv"), indicator=True)
    assert set(m["_merge"].unique()) == {"both"}
    o = m[m["estado_indiv"] == 1]
    o = o[(o.pp04d_ciuo.str.strip() != "") & (o.pp04d_ciuo != "9999")]
    o = o.assign(pp04d_cod=o.pp04d_cod.astype(str).str.strip().str.zfill(5))
    return o


log("Reconstruyendo el n de celda desde los microdatos crudos...")
t2 = celdas_de(COPIA / "ondas/2015_T2/eph_ciuo_215.dta",
               COPIA / "ondas/2015_T2/Individual_t215.sav")
t1 = celdas_de(B / "VID-36/data/eph_ciuo_115.dta", B / "VID-36/data/t115/Individual_t115.sav")
amb = pd.concat([t1, t2], ignore_index=True)


def leer_conf(ruta, col_conf="confiable"):
    m = pd.read_csv(ruta, sep=";", decimal=",", dtype={"pp04d_cod": str, "pp04d_ciuo": str})
    m["pp04d_cod"] = m.pp04d_cod.astype(str).str.zfill(5)
    if "pp04d_ciuo" in m.columns:
        m["pp04d_ciuo"] = m.pp04d_ciuo.astype(str).str.zfill(4)
    m["confiable"] = m[col_conf].astype(str).str.strip().eq("True")
    return m


def recuento(micro, matriz, etiqueta):
    n_cel = micro.groupby(["pp04d_cod", "pp04d_ciuo"]).size().rename("n_celda").reset_index()
    j = matriz.merge(n_cel, on=["pp04d_cod", "pp04d_ciuo"], how="left")
    j["n_celda"] = j.n_celda.fillna(0)
    conf = j[j.confiable]
    bajo = conf[conf.n_celda < 10]
    log(f"[{etiqueta}] celdas en la matriz {len(matriz):,} | codigos confiables "
        f"{matriz.loc[matriz.confiable, 'pp04d_cod'].nunique()} | celdas confiables {len(conf):,} | "
        f"con n de celda < 10: {len(bajo):,} ({100 * len(bajo) / max(len(conf), 1):.1f} %)")
    return {"etiqueta": etiqueta, "celdas_matriz": len(matriz),
            "codigos_confiables": int(matriz.loc[matriz.confiable, "pp04d_cod"].nunique()),
            "celdas_confiables": len(conf), "celdas_confiables_n_bajo_10": len(bajo),
            "celdas_con_una_sola_observacion": int((conf.n_celda == 1).sum()),
            "n_celda_mediano_confiables": float(conf.n_celda.median())}


m_pub = leer_conf(COPIA / "salidas/matriz_CNO_CIUO_probabilidad.csv")
m_amb = leer_conf(S36 / "matriz_CNO_CIUO_2015_ambas.csv")
val = pd.read_csv(SAL / "validacion_74_codigos.csv", sep=";", decimal=",",
                  dtype={"pp04d_cod": str})
RECHAZADOS = set(val.loc[val.veredicto == "RECHAZADO", "pp04d_cod"])
DESCARTADOS = {"06002", "33333", "45662", "48203", "49202", "55312", "59313", "73113",
               "74314", "81101", "81121", "81123", "81323", "99999"}
m_adop = m_amb[~m_amb.pp04d_cod.isin(DESCARTADOS | RECHAZADOS)].copy()

filas = [
    recuento(t2, m_pub, "matriz publicada (2015 T2, 394 codigos)"),
    recuento(amb, m_amb, "matriz de dos ondas completa (482 codigos)"),
    recuento(amb, m_adop, "matriz adoptada por VID-64 (443 codigos)"),
]
# --- el 1.068 de VID-38 sale del PANEL (ocupacion x trimestre), no de la matriz -------
# Definicion exacta (pipeline/07_chequeos.py, panel_empleo): filas del panel con
# `confiable` verdadero y `n_observaciones` < 10, donde n_observaciones es el conteo de
# microdatos de esa ocupacion en ese trimestre. Se reproduce y se contrasta con la
# bandera de la matriz adoptada sobre el MISMO panel.
PANEL = B / "VID-38/run/04_panel/panel_ocupacion_trimestre.parquet"
if PANEL.is_file():
    pan = pd.read_parquet(PANEL)
    cw_pub = leer_conf(COPIA / "salidas/crosswalk_CNO_a_AIOE_validado.csv")
    cw_pub["pp04d_cod"] = cw_pub.pp04d_cod.astype(str).str.zfill(5)
    cw_adop = leer_conf(S36 / "crosswalk_CNO_a_AIOE_2015_ambas.csv")
    cw_adop = cw_adop[~cw_adop.pp04d_cod.isin(DESCARTADOS | RECHAZADOS)]
    pan["ocupacion_cod"] = pan.ocupacion_cod.astype(str).str.zfill(5)
    pan["conf_publicada"] = pan.confiable.astype(bool)
    pan["conf_adoptada"] = pan.ocupacion_cod.map(
        cw_adop.set_index("pp04d_cod").confiable).fillna(False).astype(bool)
    pan["n_obs_celda"] = pan.n_observaciones.astype(float)
    a_viejo = int((pan.conf_publicada & (pan.n_obs_celda < 10)).sum())
    a_nuevo = int((pan.conf_adoptada & (pan.n_obs_celda < 10)).sum())
    log("\nDefinicion exacta del 1.068 (panel ocupacion x trimestre, "
        "pipeline/07_chequeos.py):")
    log(f"  filas del panel {len(pan):,} | ocupaciones {pan.ocupacion_cod.nunique()}")
    log(f"  con la bandera publicada : {a_viejo:,} filas confiables con n_observaciones < 10")
    log(f"  con la bandera adoptada  : {a_nuevo:,} filas confiables con n_observaciones < 10 "
        f"(sobre las mismas {pan.ocupacion_cod.nunique()} ocupaciones del panel; las "
        f"{len(cw_adop) - pan.ocupacion_cod.nunique()} ocupaciones nuevas de la matriz "
        f"adoptada no estan en este panel)")
    filas.append({"etiqueta": "panel VID-38, bandera publicada", "ceas": a_viejo})
    filas.append({"etiqueta": "panel VID-38, bandera adoptada", "ceas": a_nuevo})
    assert a_viejo == 1068, f"no se reprodujo el 1.068 de VID-38 (da {a_viejo})"

tab = pd.DataFrame(filas)
tab.to_csv(SAL / "celdas_confiables_n_bajo_10.csv", index=False, sep=";", decimal=",")
(SAL / "log_celdas_confiables.txt").write_text("\n".join(LOG), encoding="utf-8")
