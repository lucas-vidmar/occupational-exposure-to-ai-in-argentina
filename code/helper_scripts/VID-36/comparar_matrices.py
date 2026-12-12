# -*- coding: utf-8 -*-
"""
VID-36 - Comparacion de las tres versiones del crosswalk CNO-2001 -> CIUO-08.

Lee las salidas de `crosswalk_2_ondas.py` (VID-36/salidas/) y mide, entre las versiones
(a) solo 2015_T1, (b) solo 2015_T2 y (c) las dos juntas:

  1. correlacion de probabilidades celda por celda, ponderada por empleo (y sin ponderar),
     sobre el soporte comun y sobre la union del soporte (los ceros son ceros del modelo);
  2. distancia L1/2 (variacion total) entre las distribuciones de cada CNO, ponderada por empleo;
  3. cuantos codigos CNO cambian de destino CIUO principal, y cuanto empleo representan;
  4. cuantos codigos ganan o pierden la bandera `confiable`;
  5. cobertura del crosswalk sobre el empleo (propia de la muestra y sobre 2022 T2);
  6. estabilidad de los scores aioe_final / c_aioe_final, ponderada por empleo.

USO
    /home/lucas/tesis-agentes/.venv/bin/python comparar_matrices.py
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

VID = Path("/home/lucas/tesis-agentes/VID-36")
SAL = VID / "salidas"
COPIA = Path("/home/lucas/tesis-agentes/copia/eph")
RUTA_INDIVIDUAL_2022 = COPIA / "ondas/2022_T2/usu_individual_T222.xlsx"
RUTA_DESCARTADOS = COPIA / "salidas" / "codigos_descartados.csv"
DESTINOS = [SAL, Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis/avances/VID-36")]

VERSIONES = ["2015_T1", "2015_T2", "2015_ambas"]
LOG = []


def log(*a):
    txt = " ".join(str(x) for x in a)
    print(txt, flush=True)
    LOG.append(txt)


def pct(v):
    return f"{100 * v:.2f} %"


def leer(nombre):
    m = pd.read_csv(SAL / f"matriz_CNO_CIUO_{nombre}.csv", sep=";", decimal=",",
                    dtype={"pp04d_cod": str, "pp04d_ciuo": str})
    c = pd.read_csv(SAL / f"crosswalk_CNO_a_AIOE_{nombre}.csv", sep=";", decimal=",",
                    dtype={"pp04d_cod": str})
    for d in (m, c):
        d["pp04d_cod"] = d["pp04d_cod"].astype(str).str.zfill(5)
    m["pp04d_ciuo"] = m["pp04d_ciuo"].astype(str).str.zfill(4)
    m["confiable"] = m["confiable"].map({"True": True, "False": False, True: True, False: False})
    c["confiable"] = c["confiable"].map({"True": True, "False": False, True: True, False: False})
    return m, c


log("=" * 78)
log("VID-36 - Comparacion de las tres versiones del crosswalk")
log("=" * 78)

mat, cw = {}, {}
for v in VERSIONES:
    mat[v], cw[v] = leer(v)
    log(f"[{v}] celdas {len(mat[v]):,} | CNO {len(cw[v])} | confiables {int(cw[v].confiable.sum())}")

# Empleo por CNO: el de la muestra agrupada (referencia comun para ponderar)
emp_ambas = cw["2015_ambas"].set_index("pp04d_cod")["poblacion"]

# Codigos que la validacion oficial descarta (Parte 2 del notebook). Se leen del artefacto
# existente para poder reportar cobertura en la misma base que el notebook (394 codigos).
if RUTA_DESCARTADOS.exists():
    dsc = pd.read_csv(RUTA_DESCARTADOS, sep=";", decimal=",", dtype={"pp04d_cod": str})
    col = [c for c in dsc.columns if "cod" in c.lower()][0]
    descartados = set(dsc[col].astype(str).str.zfill(5))
    log(f"Codigos descartados por la validacion oficial (del artefacto del notebook): {len(descartados)}")
else:
    descartados = set()
    log("No se encontro codigos_descartados.csv: la cobertura validada no se puede reportar.")

# ---------------------------------------------------------------------------
# 1 y 2. Correlacion y distancia entre probabilidades
# ---------------------------------------------------------------------------
log("\n" + "-" * 78)
log("1. CORRELACION DE PROBABILIDADES CELDA POR CELDA Y DISTANCIA ENTRE DISTRIBUCIONES")
log("-" * 78)


def corr_pond(x, y, w):
    mx, my = np.average(x, weights=w), np.average(y, weights=w)
    cov = np.average((x - mx) * (y - my), weights=w)
    return cov / np.sqrt(np.average((x - mx) ** 2, weights=w) * np.average((y - my) ** 2, weights=w))


def comparar(v1, v2):
    m1, m2 = mat[v1], mat[v2]
    cno_com = sorted(set(m1.pp04d_cod) & set(m2.pp04d_cod))
    emp = emp_ambas.reindex(cno_com).fillna(0.0)
    w_cno = (emp / emp.sum()).to_dict()

    # (i) union del soporte: los destinos que una version no observa valen 0
    a = m1.set_index(["pp04d_cod", "pp04d_ciuo"])["probabilidad"]
    b = m2.set_index(["pp04d_cod", "pp04d_ciuo"])["probabilidad"]
    idx = a.index.union(b.index)
    idx = idx[idx.get_level_values(0).isin(cno_com)]
    A = a.reindex(idx).fillna(0.0)
    B = b.reindex(idx).fillna(0.0)
    w = np.array([w_cno[c] for c in idx.get_level_values(0)])
    r_pond_union = corr_pond(A.to_numpy(), B.to_numpy(), w)
    r_simple_union = float(np.corrcoef(A.to_numpy(), B.to_numpy())[0, 1])

    # (ii) soporte comun
    com = a.index.intersection(b.index)
    com = com[com.get_level_values(0).isin(cno_com)]
    Ac, Bc = a.reindex(com), b.reindex(com)
    wc = np.array([w_cno[c] for c in com.get_level_values(0)])
    r_pond_com = corr_pond(Ac.to_numpy(), Bc.to_numpy(), wc)
    r_simple_com = float(np.corrcoef(Ac.to_numpy(), Bc.to_numpy())[0, 1])

    # (iii) variacion total por CNO (L1/2), ponderada por empleo
    L1 = (m1.groupby(["pp04d_cod", "pp04d_ciuo"])["probabilidad"].sum()
          .reindex(idx, fill_value=0.0)
          - m2.groupby(["pp04d_cod", "pp04d_ciuo"])["probabilidad"].sum().reindex(idx, fill_value=0.0)).abs()
    dtv_cno = L1.groupby(level=0).sum() / 2.0
    dtv_pond = float(sum(dtv_cno[c] * w_cno[c] for c in dtv_cno.index))

    # (iv) destino principal
    p1 = cw[v1].set_index("pp04d_cod")[["destino_principal", "confiable"]]
    p2 = cw[v2].set_index("pp04d_cod")[["destino_principal", "confiable"]]
    j = p1.join(p2, how="inner", lsuffix="_1", rsuffix="_2")
    j = j.loc[[c for c in cno_com if c in j.index]]
    wj = emp.reindex(j.index).fillna(0.0)
    cambia = j.destino_principal_1 != j.destino_principal_2
    cambia_pond = float(wj[cambia].sum() / wj.sum())
    igual_pond = float(wj[~cambia].sum() / wj.sum())

    # (v) bandera confiable
    gana = (~j.confiable_1) & j.confiable_2
    pierde = j.confiable_1 & (~j.confiable_2)
    estable = j.confiable_1 == j.confiable_2

    # (vi) estabilidad de scores
    s = cw[v1].set_index("pp04d_cod")[["aioe_final", "c_aioe_final", "theta_final"]].join(
        cw[v2].set_index("pp04d_cod")[["aioe_final", "c_aioe_final", "theta_final"]],
        how="inner", lsuffix="_1", rsuffix="_2")
    s = s.loc[[c for c in cno_com if c in s.index]]
    ws = emp.reindex(s.index).fillna(0.0).to_numpy()
    res = {
        "par": f"{v1}_vs_{v2}",
        "cnos_comparables": int(len(cno_com)),
        "celdas_union": int(len(idx)), "celdas_comunes": int(len(com)),
        "corr_prob_ponderada_empleo_union": float(r_pond_union),
        "corr_prob_simple_union": float(r_simple_union),
        "corr_prob_ponderada_empleo_comun": float(r_pond_com),
        "corr_prob_simple_comun": float(r_simple_com),
        "dtv_media_ponderada": dtv_pond,
        "dtv_mediana_ponderada": float(np.median([dtv_cno[c] for c in dtv_cno.index])),
        "dtv_p90": float(np.percentile([dtv_cno[c] for c in dtv_cno.index], 90)),
        "cnos_cambia_destino_principal": int(cambia.sum()),
        "share_empleo_cambia_destino_principal": cambia_pond,
        "share_empleo_igual_destino_principal": igual_pond,
        "gnos_ganan_confiable": int(gana.sum()),
        "cnos_pierden_confiable": int(pierde.sum()),
        "cnos_bandera_estable": int(estable.sum()),
        "corr_aioe_ponderada": float(corr_pond(s.aioe_final_1.to_numpy(), s.aioe_final_2.to_numpy(), ws)),
        "corr_c_aioe_ponderada": float(corr_pond(s.c_aioe_final_1.to_numpy(), s.c_aioe_final_2.to_numpy(), ws)),
        "corr_theta_ponderada": float(corr_pond(s.theta_final_1.to_numpy(), s.theta_final_2.to_numpy(), ws)),
        "dif_abs_media_aioe_ponderada": float(np.average((s.aioe_final_1 - s.aioe_final_2).abs(), weights=ws)),
        "dif_abs_media_c_aioe_ponderada": float(np.average((s.c_aioe_final_1 - s.c_aioe_final_2).abs(), weights=ws)),
        "dif_abs_max_c_aioe": float((s.c_aioe_final_1 - s.c_aioe_final_2).abs().max()),
        "corr_simple_c_aioe": float(s.c_aioe_final_1.corr(s.c_aioe_final_2)),
    }
    return res, j, dtv_cno, s, emp


filas, detalle = [], {}
for v1, v2 in [("2015_T1", "2015_T2"), ("2015_T1", "2015_ambas"), ("2015_T2", "2015_ambas")]:
    r, j, dtv_cno, s, emp = comparar(v1, v2)
    filas.append(r)
    detalle[f"{v1}_vs_{v2}"] = (j, dtv_cno, s, emp)
    log(f"\n[{r['par']}] CNO comparables {r['cnos_comparables']} | celdas (union) {r['celdas_union']:,}")
    log(f"  correlacion de probabilidades, ponderada por empleo: {r['corr_prob_ponderada_empleo_union']:.4f} "
        f"(soporte comun: {r['corr_prob_ponderada_empleo_comun']:.4f}; sin ponderar: "
        f"{r['corr_prob_simple_union']:.4f} / {r['corr_prob_simple_comun']:.4f})")
    log(f"  variacion total L1/2 media: {r['dtv_media_ponderada']:.4f} | mediana "
        f"{r['dtv_mediana_ponderada']:.4f} | p90 {r['dtv_p90']:.4f}")
    log(f"  cambian de destino CIUO principal: {r['cnos_cambia_destino_principal']} CNO "
        f"({pct(r['share_empleo_cambia_destino_principal'])} del empleo de los comparables)")
    log(f"  bandera confiable: ganan {r['gnos_ganan_confiable']} | pierden "
        f"{r['cnos_pierden_confiable']} | estable {r['cnos_bandera_estable']}")
    log(f"  scores: corr ponderada C-AIOE {r['corr_c_aioe_ponderada']:.4f} | AIOE "
        f"{r['corr_aioe_ponderada']:.4f} | theta {r['corr_theta_ponderada']:.4f}")
    log(f"  diferencia absoluta media ponderada: C-AIOE "
        f"{r['dif_abs_media_c_aioe_ponderada']:.4f} pts | AIOE "
        f"{r['dif_abs_media_aioe_ponderada']:.4f} pts | max C-AIOE {r['dif_abs_max_c_aioe']:.4f}")

tab = pd.DataFrame(filas)

# ---------------------------------------------------------------------------
# 3. Cobertura del empleo
# ---------------------------------------------------------------------------
log("\n" + "-" * 78)
log("3. COBERTURA DEL CROSSWALK SOBRE EL EMPLEO")
log("-" * 78)


def empleo_de(ruta, es_xlsx):
    if es_xlsx:
        if not ruta.exists():
            return None
        d = pd.read_excel(ruta, usecols=["CODUSU", "ANO4", "TRIMESTRE", "NRO_HOGAR", "COMPONENTE",
                                         "PONDERA", "ESTADO", "PP04D_COD"],
                          dtype={"PP04D_COD": str, "CODUSU": str}, engine="calamine")
        d.columns = [c.lower() if c != "PP04D_COD" else "pp04d_cod" for c in d.columns]
        o = d[d["estado"] == 1].copy()
    return o


filas_cob = []


def cob_de(cw_v, emp):
    val = set(cw_v.pp04d_cod)
    val_of = set(cw_v.pp04d_cod) - descartados
    v = emp.index.isin(val)
    vof = emp.index.isin(val_of)
    return float(emp[v].sum() / emp.sum()), float(emp[vof].sum() / emp.sum())


# empleo de 2015: T1, T2 y el agrupado (reconstruido desde la poblacion de cada matriz)
import pyreadstat  # noqa: E402

emps = {}
for v, o in [("2015_T1", "2015_T1"), ("2015_T2", "2015_T2")]:
    cfg_i = {"2015_T1": (VID / "data/t115/Individual_t115.sav", ["pp04d_cod", "pondera", "estado"]),
             "2015_T2": (COPIA / "ondas/2015_T2/Individual_t215.sav", ["pp04d_cod", "pondera", "estado"])}[o]
    ind, _ = pyreadstat.read_sav(str(cfg_i[0]), apply_value_formats=False)
    oc = ind[ind["estado"] == 1].copy()
    oc["cod5"] = oc["pp04d_cod"].astype(str).str.strip().str.zfill(5)
    emps[v] = oc.groupby("cod5")["pondera"].sum()
emps["2015_ambas"] = emps["2015_T1"].add(emps["2015_T2"], fill_value=0.0)

o22 = empleo_de(RUTA_INDIVIDUAL_2022, True)
if o22 is not None:
    o22["cod5"] = o22["pp04d_cod"].astype(str).str.strip().str.zfill(5)
    emp22 = o22.groupby("cod5")["pondera"].sum()
else:
    emp22 = None

for v in VERSIONES:
    c, cof = cob_de(cw[v], emps[v])
    fila = {"version": v, "cnos": int(len(cw[v])),
            "cnos_validados": int(len(set(cw[v].pp04d_cod) - descartados)),
            "cobertura_empleo_propia": c, "cobertura_empleo_propia_validada": cof}
    if emp22 is not None:
        c22, c22of = cob_de(cw[v], emp22)
        fila["cobertura_empleo_2022"] = c22
        fila["cobertura_empleo_2022_validada"] = c22of
    filas_cob.append(fila)
    log(f"[{v}] CNO {fila['cnos']} | sobre el empleo de su propia muestra: {pct(c)} "
        f"(solo codigos validados: {pct(cof)})"
        + (f" | sobre el empleo de 2022 T2: {pct(fila['cobertura_empleo_2022'])} "
           f"(solo validados: {pct(fila['cobertura_empleo_2022_validada'])})" if emp22 is not None else ""))

# Cobertura del agrupado sobre el empleo 2022 usando cada subconjunto
if emp22 is not None:
    val_t2 = set(cw["2015_T2"].pp04d_cod)
    val_amb = set(cw["2015_ambas"].pp04d_cod)
    nuevos = val_amb - val_t2
    log(f"\nCodigos que la muestra duplicada agrega (presentes en el agrupado y no en T2): {len(nuevos)}")
    if nuevos:
        e = emp22.reindex(sorted(nuevos)).dropna()
        log(f"  empleo 2022 que queda cubierto por esos codigos: {pct(emp22[emp22.index.isin(nuevos)].sum() / emp22.sum())}")
        log(f"  codigos con empleo 2022 > 0: {len(e)} | el mayor: "
            + ", ".join(f"{c} ({emp22[c]:,.0f})" for c in e.sort_values(ascending=False).index[:5]))
cob = pd.DataFrame(filas_cob)

# ---------------------------------------------------------------------------
# 4. Cambios de destino principal: detalle de los que mas empleo mueven
# ---------------------------------------------------------------------------
log("\n" + "-" * 78)
log("4. DETALLE DE LOS CODIGOS QUE CAMBIAN DE DESTINO PRINCIPAL (T2 vs muestra duplicada)")
log("-" * 78)
j, dtv_cno, s, emp = detalle["2015_T2_vs_2015_ambas"]
jj = j.copy()
jj["empleo"] = emp_ambas.reindex(jj.index).fillna(0.0)
jj["dtv"] = dtv_cno.reindex(jj.index)
jj["cam"] = jj.destino_principal_1 != jj.destino_principal_2
jj["dif_c_aioe"] = (s.c_aioe_final_1 - s.c_aioe_final_2).abs().reindex(jj.index)
jj["share_empleo"] = jj.empleo / jj.empleo.sum()
cambian = jj[jj.cam].sort_values("empleo", ascending=False)
log(f"CNO que cambian de destino principal: {int(jj.cam.sum())} de {len(jj)} | "
    f"empleo involucrado {pct(jj.empleo[jj.cam].sum() / jj.empleo.sum())}")
log("\nLos 12 que mas empleo mueven:")
log(cambian.head(12)[["destino_principal_1", "destino_principal_2", "empleo", "dtv",
                      "dif_c_aioe"]].round(4).to_string())
log("\nLos 10 con mayor distancia entre distribuciones (L1/2), entre los comparables:")
log(jj.sort_values("dtv", ascending=False).head(10)[["destino_principal_1", "destino_principal_2",
                                                      "dtv", "empleo", "dif_c_aioe"]].round(4).to_string())

# ---------------------------------------------------------------------------
# 5. Guardar
# ---------------------------------------------------------------------------
tab.to_csv(SAL / "tabla_comparacion_ondas.csv", index=False, sep=";", decimal=",")
cob.to_csv(SAL / "tabla_cobertura_empleo.csv", index=False, sep=";", decimal=",")
cols_det = ["destino_principal_1", "destino_principal_2", "empleo", "share_empleo", "dtv",
            "dif_c_aioe", "cam", "confiable_1", "confiable_2"]
det_t2_amb = jj[cols_det].rename(columns={"destino_principal_1": "destino_T2",
                                          "destino_principal_2": "destino_ambas",
                                          "confiable_1": "confiable_T2",
                                          "confiable_2": "confiable_ambas"})
det_t2_amb = det_t2_amb.merge(cw["2015_ambas"].set_index("pp04d_cod")[["descripcion", "calificacion"]],
                              left_index=True, right_index=True, how="left")
det_t2_amb.sort_values("empleo", ascending=False).to_csv(
    SAL / "tabla_cambios_destino_principal_T2_vs_ambas.csv", sep=";", decimal=",")

resumen = {
    "ticket": "VID-36",
    "comparaciones": tab.round(6).to_dict(orient="records"),
    "cobertura": cob.round(6).to_dict(orient="records"),
}
for d in DESTINOS:
    d.mkdir(parents=True, exist_ok=True)
    tab.to_csv(d / "tabla_comparacion_ondas.csv", index=False, sep=";", decimal=",")
    cob.to_csv(d / "tabla_cobertura_empleo.csv", index=False, sep=";", decimal=",")
    det_t2_amb.sort_values("empleo", ascending=False).to_csv(
        d / "tabla_cambios_destino_principal_T2_vs_ambas.csv", sep=";", decimal=",")
    (d / "log_comparacion_VID36.txt").write_text("\n".join(LOG), encoding="utf-8")
    with open(d / "resumen_comparacion_VID36.json", "w", encoding="utf-8") as f:
        json.dump(resumen, f, indent=2, ensure_ascii=False)
log("\nEscrito en VID-36/salidas/ y avances/VID-36/")
