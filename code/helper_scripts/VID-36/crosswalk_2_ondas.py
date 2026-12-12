# -*- coding: utf-8 -*-
"""
VID-36 - Crosswalk CNO-2001 -> CIUO-08 reestimado con las DOS ondas de doble
codificacion (2015 T1 y 2015 T2). (Lucas Vidmar / Tomas D'Acciavio).

QUE HACE
--------
Reestima la matriz de probabilidades CNO x CIUO con la receta EXACTA de la Parte 1 del
notebook `cruce_CNO_CIUO08_v3.ipynb`, en tres versiones:

  (a) solo 2015_T1
  (b) solo 2015_T2      <- la unica que se usaba hasta ahora
  (c) las dos juntas    <- muestra duplicada

No se reinventa nada: umbral de retencion 0,80, bandera confiable = n_obs >= 10 y
retencion >= 0,80, exclusion de militares (CIUO 0110/0210/0310) con renormalizacion,
promedio ponderado por probabilidad. Los parametros son los mismos del notebook y
estan explicitos arriba para poder hacer sensibilidad.

FUENTES DE DATOS
----------------
2015_T1: suplemento de doble codificacion `eph_ciuo_115.dta` + base individual
         `Individual_t115.sav`, los dos del catalogo del INDEC
         (EPH_CIUO_115.rar y t115_sav.rar). Ver `evidencia_catalogo_indec.md`.
2015_T2: `eph_ciuo_215.dta` + `Individual_t215.sav` (los que ya usaba el notebook).

VALIDACION
----------
La version (b) se compara contra los productos publicados del notebook
(`matriz_CNO_CIUO_probabilidad.csv` y `crosswalk_CNO_a_AIOE_validado.csv`). Si la
replica no coincide hasta 1e-9, el script falla: es el control de que la reestimacion
usa la misma receta y no una variante.

USO
---
    /home/lucas/tesis-agentes/.venv/bin/python crosswalk_2_ondas.py
Escribe en VID-36/salidas/. No toca eph/salidas/ del proyecto.
"""

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat

# ---------------------------------------------------------------------------
# Parametros (identicos al notebook; explicitos para sensibilidad)
# ---------------------------------------------------------------------------
UMBRAL_RETENCION = 0.80
N_OBS_MIN = 10
CIUO_SIN_INDICE = ["0110", "0210", "0310"]     # militares, sin score en O*NET/Felten

VID = Path("/home/lucas/tesis-agentes/VID-36")
COPIA = Path("/home/lucas/tesis-agentes/copia/eph")
DESTINOS = [
    VID / "salidas",
    Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis/avances/VID-36"),
]

RUTA_PIZZINELLI = COPIA / "indices_pizzinelli" / "AIOE_CAIOE_theta_for_sharing.xlsx"
RUTA_INDIVIDUAL_2022 = COPIA / "ondas/2022_T2/usu_individual_T222.xlsx"
RUTA_MATRIZ_NB = COPIA / "salidas" / "matriz_CNO_CIUO_probabilidad.csv"
RUTA_VALIDADO_NB = COPIA / "salidas" / "crosswalk_CNO_a_AIOE_validado.csv"

ONDAS = {
    "2015_T1": {
        "ciuo": VID / "data" / "eph_ciuo_115.dta",
        "indiv": VID / "data" / "t115" / "Individual_t115.sav",
        "trimestre": 1,
    },
    "2015_T2": {
        "ciuo": COPIA / "ondas/2015_T2/eph_ciuo_215.dta",
        "indiv": COPIA / "ondas/2015_T2/Individual_t215.sav",
        "trimestre": 2,
    },
}
VERSIONES = {"2015_T1": ["2015_T1"], "2015_T2": ["2015_T2"], "2015_ambas": ["2015_T1", "2015_T2"]}

LOG = []


def log(*a):
    txt = " ".join(str(x) for x in a)
    print(txt, flush=True)
    LOG.append(txt)


def pct(v):
    return f"{100 * v:.2f} %"


t_inicio = time.time()

# ---------------------------------------------------------------------------
# 1. Indices de Pizzinelli (CIUO-08 4 digitos -> aioe / theta / c_aioe)
# ---------------------------------------------------------------------------
piz = pd.read_excel(RUTA_PIZZINELLI, sheet_name="data_ISCO08")
piz["isco08_str"] = piz["isco08"].astype(str).str.zfill(4)
piz = piz[["isco08_str", "aioe_all", "complementarity_theta", "c_aioe"]]
con_indice = set(piz.loc[piz["aioe_all"].notna(), "isco08_str"]) - set(CIUO_SIN_INDICE)

log("=" * 78)
log("VID-36 - Crosswalk CNO-2001 -> CIUO-08 con las dos ondas de doble codificacion")
log("=" * 78)
log(f"Pizzinelli: {len(piz)} ocupaciones CIUO-08 | con indice utilizable: {len(con_indice)}")
log(f"Umbral de retencion {UMBRAL_RETENCION} | n_obs minimo {N_OBS_MIN} | "
    f"militares excluidos {CIUO_SIN_INDICE}")


# ---------------------------------------------------------------------------
# 2. Lectura y merge de una onda (Parte 1.1 a 1.3 del notebook)
# ---------------------------------------------------------------------------
def cargar_onda(nombre):
    cfg = ONDAS[nombre]
    ciuo = pd.read_stata(cfg["ciuo"], convert_categoricals=False)
    indiv, _ = pyreadstat.read_sav(cfg["indiv"], apply_value_formats=False)
    log(f"\n[{nombre}] CIUO {ciuo.shape} | Individual {indiv.shape}")

    # Chequeo defensivo de ceros a la izquierda (error #5 del CLAUDE.md)
    ciuo["CODUSU"] = ciuo["CODUSU"].str.strip()
    indiv["CODUSU"] = indiv["CODUSU"].astype(str).str.strip()
    _cod = indiv["pp04d_cod"].astype(str).str.strip()
    largos = sorted(_cod.str.len().unique())
    primeros = _cod[_cod != ""].str[0].value_counts().sort_index()
    log(f"[{nombre}] pp04d_cod largos {largos} | primer digito "
        f"{primeros.to_dict()}")
    if "0" not in set(_cod.str[0]):
        raise ValueError(f"[{nombre}] no hay ningun CNO que empiece con 0: se perdieron "
                         f"las ocupaciones de direccion (gran grupo 0).")
    _ci = ciuo["pp04d_ciuo"].astype(str).str.strip()
    largos_ciuo = sorted(_ci[_ci != ""].str.len().unique())
    log(f"[{nombre}] pp04d_ciuo largos {sorted(set(largos_ciuo))} "
        f"(4 = sin perdida de ceros a la izquierda)")
    if largos_ciuo != [4]:
        raise ValueError(f"[{nombre}] pp04d_ciuo no tiene largo 4 uniforme: {largos_ciuo}")

    claves = ["CODUSU", "nro_hogar", "componente", "ano4", "trimestre"]
    merged = ciuo.merge(
        indiv[claves + ["pp04d_cod", "pondera", "estado"]],
        on=claves, how="left", suffixes=("_ciuo", "_indiv"), indicator=True,
    )
    log(f"[{nombre}] merge: {merged['_merge'].value_counts().to_dict()}")
    if set(merged["_merge"].unique()) != {"both"}:
        raise ValueError(f"[{nombre}] el merge no es 1 a 1")

    ocupados = merged[merged["estado_indiv"] == 1].copy()
    ocv = ocupados[ocupados["pp04d_ciuo"].str.strip() != ""].copy()
    ocv = ocv[ocv["pp04d_ciuo"] != "9999"].copy()
    ocv["pp04d_cod"] = ocv["pp04d_cod"].astype(str).str.strip().str.zfill(5)
    ocv["onda"] = nombre
    log(f"[{nombre}] ocupados {len(ocupados):,} | utilizables (CNO y CIUO validos) "
        f"{len(ocv):,} ({pct(len(ocv) / len(ocupados))}) | "
        f"CNO distintos {ocv.pp04d_cod.nunique()} | CIUO distintos {ocv.pp04d_ciuo.nunique()} | "
        f"hogares {ocv.CODUSU.nunique():,}")
    return ocv, ocupados


# ---------------------------------------------------------------------------
# 3. Estimacion de la matriz (Parte 1.4 a 1.7 del notebook)
# ---------------------------------------------------------------------------
def estimar(df, etiqueta):
    """Receta literal del notebook sobre un data frame de ocupados con CNO y CIUO."""
    tabla = pd.pivot_table(
        df, index="pp04d_cod", columns="pp04d_ciuo",
        values="pondera", aggfunc="sum", fill_value=0,
    )
    tabla_prob = tabla.div(tabla.sum(axis=1), axis=0)

    distribucion = (
        tabla_prob.rename_axis(index="pp04d_cod", columns="pp04d_ciuo")
        .reset_index()
        .melt(id_vars="pp04d_cod", var_name="pp04d_ciuo", value_name="probabilidad")
    )
    distribucion = distribucion[distribucion["probabilidad"] > 0].copy()

    meta_cno = df.groupby("pp04d_cod").agg(
        n_obs=("pondera", "size"), poblacion=("pondera", "sum"),
    ).reset_index()

    distribucion["tiene_indice"] = distribucion["pp04d_ciuo"].isin(con_indice)
    retencion = (
        distribucion.assign(_p=distribucion.probabilidad * distribucion.tiene_indice)
        .groupby("pp04d_cod")["_p"].sum().rename("retencion").reset_index()
    )

    distribucion_final = distribucion[distribucion["tiene_indice"]].copy()
    distribucion_final["probabilidad"] = (
        distribucion_final.groupby("pp04d_cod")["probabilidad"]
        .transform(lambda x: x / x.sum())
    )
    chequeo = distribucion_final.groupby("pp04d_cod")["probabilidad"].sum()
    assert np.allclose(chequeo, 1.0), f"[{etiqueta}] probabilidades que no suman 1"

    dcv = distribucion_final.merge(
        piz, left_on="pp04d_ciuo", right_on="isco08_str", how="left"
    )
    assert dcv["aioe_all"].isna().sum() == 0, f"[{etiqueta}] combinaciones sin score"
    for v in ["aioe_all", "complementarity_theta", "c_aioe"]:
        dcv[v + "_w"] = dcv[v] * dcv["probabilidad"]

    crosswalk = dcv.groupby("pp04d_cod").agg(
        aioe_final=("aioe_all_w", "sum"),
        theta_final=("complementarity_theta_w", "sum"),
        c_aioe_final=("c_aioe_w", "sum"),
        aioe_simple=("aioe_all", "mean"),
        c_aioe_simple=("c_aioe", "mean"),
        n_ciuo_distintos=("pp04d_ciuo", "size"),
    ).reset_index()

    dcv = dcv.merge(crosswalk[["pp04d_cod", "c_aioe_final"]], on="pp04d_cod", how="left")
    dcv["dev2"] = dcv["probabilidad"] * (dcv["c_aioe"] - dcv["c_aioe_final"]) ** 2
    var_interna = dcv.groupby("pp04d_cod")["dev2"].sum().rename("var_interna_caioe").reset_index()

    crosswalk = (crosswalk.merge(var_interna, on="pp04d_cod", how="left")
                 .merge(meta_cno, on="pp04d_cod", how="left")
                 .merge(retencion, on="pp04d_cod", how="left"))
    crosswalk["confiable"] = (crosswalk["n_obs"] >= N_OBS_MIN) & (crosswalk["retencion"] >= UMBRAL_RETENCION)
    crosswalk["pp04d_cod"] = crosswalk["pp04d_cod"].astype(str).str.zfill(5)
    crosswalk["destino_principal"] = [
        dcv.loc[dcv.pp04d_cod == c].sort_values(
            ["probabilidad", "pp04d_ciuo"], ascending=[False, True]).pp04d_ciuo.iloc[0]
        for c in crosswalk.pp04d_cod
    ]

    matriz = dcv[["pp04d_cod", "pp04d_ciuo", "probabilidad",
                  "aioe_all", "complementarity_theta", "c_aioe"]].copy()
    matriz = matriz.merge(crosswalk[["pp04d_cod", "confiable", "n_obs", "poblacion",
                                     "retencion"]], on="pp04d_cod", how="left")
    log(f"[{etiqueta}] CNO en la matriz {tabla.shape[0]} | celdas CNO x CIUO > 0 "
        f"{len(distribucion):,} | celdas tras excluir CIUO sin indice y renormalizar "
        f"{len(matriz):,} | CNO que quedan afuera {tabla.shape[0] - len(chequeo)} | "
        f"confiables {int(crosswalk.confiable.sum())} de {len(crosswalk)} | "
        f"retencion media {crosswalk.retencion.mean():.4f}")
    return matriz, crosswalk


# ---------------------------------------------------------------------------
# 4. Cobertura del crosswalk sobre el empleo
# ---------------------------------------------------------------------------
def empleo_por_cno(ocupados):
    oc = ocupados.copy()
    oc["cod5"] = oc["pp04d_cod"].astype(str).str.strip().str.zfill(5)
    return oc.groupby("cod5")["pondera"].sum()


def cobertura(crosswalk, emp):
    validos = set(crosswalk.pp04d_cod)
    v = emp.index.isin(validos)
    return float(emp[v].sum() / emp.sum()), float(emp[v].sum()), float(emp.sum())


def leer_empleo_2022():
    if not RUTA_INDIVIDUAL_2022.exists():
        return None
    d22 = pd.read_excel(
        RUTA_INDIVIDUAL_2022,
        usecols=["CODUSU", "ANO4", "TRIMESTRE", "NRO_HOGAR", "COMPONENTE",
                 "PONDERA", "ESTADO", "PP04D_COD"],
        dtype={"PP04D_COD": str, "CODUSU": str}, engine="calamine",
    )
    d22.columns = [c.lower() if c != "PP04D_COD" else "pp04d_cod" for c in d22.columns]
    o22 = d22[d22["estado"] == 1].copy()
    o22["cod5"] = o22["pp04d_cod"].astype(str).str.strip().str.zfill(5)
    return o22.groupby("cod5")["pondera"].sum()


# ---------------------------------------------------------------------------
# 5. Corrida
# ---------------------------------------------------------------------------
datos = {}
for n in ONDAS:
    datos[n] = cargar_onda(n)

log("\n" + "-" * 78)
log("Estructura de panel entre las dos ondas de 2015 (relevante para el error estandar)")
log("-" * 78)
h1 = set(datos["2015_T1"][0].CODUSU)
h2 = set(datos["2015_T2"][0].CODUSU)
log(f"Hogares con doble codificacion: T1 {len(h1):,} | T2 {len(h2):,} | "
    f"compartidos {len(h1 & h2):,}")
log(f"Share de hogares de T2 que ya estaban en T1: {pct(len(h1 & h2) / len(h2))} "
    f"(de T1 presentes en T2: {pct(len(h1 & h2) / len(h1))})")
_w1 = datos["2015_T1"][0].groupby("CODUSU")["pondera"].sum()
_w2 = datos["2015_T2"][0].groupby("CODUSU")["pondera"].sum()
_com = _w2.index.intersection(_w1.index)
log(f"Empleo ponderado de T2 en hogares que ya estaban en T1: {pct(_w2[_com].sum() / _w2.sum())} "
    f"| de T1 en hogares de T2: {pct(_w1[_com].sum() / _w1.sum())}")
log("Lectura: la muestra no se duplica en hogares independientes. La EPH es un panel "
    "rotativo 2-2-2 y ~43 % de los hogares se repiten, asi que el bootstrap de la version "
    "(c) se hace con el hogar (CODUSU) como unidad, compartido entre ondas.")
log(f"CNO distintos: T1 {datos['2015_T1'][0].pp04d_cod.nunique()} | "
    f"T2 {datos['2015_T2'][0].pp04d_cod.nunique()} | "
    f"union {len(set(datos['2015_T1'][0].pp04d_cod) | set(datos['2015_T2'][0].pp04d_cod))} | "
    f"interseccion {len(set(datos['2015_T1'][0].pp04d_cod) & set(datos['2015_T2'][0].pp04d_cod))}")

log("\n" + "-" * 78)
log("ESTIMACION DE LAS TRES VERSIONES")
log("-" * 78)
resultados = {}
for etq, ondas in VERSIONES.items():
    df = pd.concat([datos[n][0] for n in ondas], ignore_index=True)
    matriz, cw = estimar(df, etq)
    ocupados_union = pd.concat([datos[n][1] for n in ondas], ignore_index=True)
    emp = empleo_por_cno(ocupados_union)
    cob, cub, tot = cobertura(cw, emp)
    resultados[etq] = {"matriz": matriz, "crosswalk": cw, "empleo": emp,
                       "cobertura": cob, "df": df, "ocupados": ocupados_union}
    log(f"[{etq}] cobertura del crosswalk sobre el empleo de la propia muestra: {pct(cob)}")

# Empleo 2022 (onda de aplicacion de la Seccion 4/5) como referencia externa
log("\n" + "-" * 78)
log("COBERTURA SOBRE EL EMPLEO DE 2022 T2 (onda de aplicacion, referencia externa)")
log("-" * 78)
emp22 = leer_empleo_2022()
if emp22 is not None:
    log(f"Empleo 2022 T2: {len(emp22)} codigos CNO, {emp22.sum():,.0f} de empleo ponderado")
    for etq, res in resultados.items():
        cob, cub, tot = cobertura(res["crosswalk"], emp22)
        res["cobertura_2022"] = cob
        log(f"[{etq}] cobertura sobre el empleo 2022: {pct(cob)}")
else:
    log("usu_individual_T222.xlsx no disponible: se omite la referencia 2022.")

# ---------------------------------------------------------------------------
# 6. Validacion de fidelidad: la version (b) debe reproducir el notebook
# ---------------------------------------------------------------------------
log("\n" + "-" * 78)
log("VALIDACION: la version 2015_T2 reproduce los productos publicados del notebook")
log("-" * 78)
mat_nb = pd.read_csv(RUTA_MATRIZ_NB, sep=";", decimal=",",
                     dtype={"pp04d_cod": str, "pp04d_ciuo": str})
cw_nb = pd.read_csv(RUTA_VALIDADO_NB, sep=";", decimal=",")
cw_nb["pp04d_cod"] = cw_nb["pp04d_cod"].astype(str).str.zfill(5)
validos_nb = set(cw_nb.pp04d_cod)

mio = resultados["2015_T2"]["matriz"]
mio = mio[mio.pp04d_cod.isin(validos_nb)]
cmp = mio.merge(mat_nb[["pp04d_cod", "pp04d_ciuo", "probabilidad"]],
                on=["pp04d_cod", "pp04d_ciuo"], how="outer",
                suffixes=("_mio", "_nb"))
n_solo_mio = int(cmp.probabilidad_mio.isna().sum())
n_solo_nb = int(cmp.probabilidad_nb.isna().sum())
dif_max = float((cmp.probabilidad_mio - cmp.probabilidad_nb).abs().max())
log(f"Celdas mias (restringidas a los {len(validos_nb)} CNO validados): {len(mio):,} | "
    f"celdas del notebook: {len(mat_nb):,}")
log(f"Celdas en uno solo: mias {n_solo_mio} | del notebook {n_solo_nb}")
log(f"Diferencia absoluta maxima en probabilidad: {dif_max:.3e}")

cwm = resultados["2015_T2"]["crosswalk"]
cwm = cwm[cwm.pp04d_cod.isin(validos_nb)]
mm = cwm.merge(cw_nb[["pp04d_cod", "aioe_final", "theta_final", "c_aioe_final",
                      "n_obs", "poblacion", "retencion", "confiable"]], on="pp04d_cod",
               suffixes=("_mio", "_nb"))
log(f"CNO comparados: {len(mm)} | dif max aioe_final {(mm.aioe_final_mio-mm.aioe_final_nb).abs().max():.3e} | "
    f"theta {(mm.theta_final_mio-mm.theta_final_nb).abs().max():.3e} | "
    f"c_aioe {(mm.c_aioe_final_mio-mm.c_aioe_final_nb).abs().max():.3e}")
log(f"retencion dif max {(mm.retencion_mio-mm.retencion_nb).abs().max():.3e} | "
    f"confiable identico: {bool((mm.confiable_mio==mm.confiable_nb).all())} | "
    f"n_obs identico: {bool((mm.n_obs_mio==mm.n_obs_nb).all())}")
assert dif_max < 1e-9, "la version 2015_T2 NO reproduce la matriz publicada del notebook"
assert (mm.c_aioe_final_mio - mm.c_aioe_final_nb).abs().max() < 1e-9
assert bool((mm.confiable_mio == mm.confiable_nb).all())
log("OK: la receta reestimada reproduce el crosswalk publicado. Las diferencias entre "
    "versiones son de muestra, no de metodo.")

# ---------------------------------------------------------------------------
# 7. Salidas
# ---------------------------------------------------------------------------
log("\n" + "-" * 78)
log("SALIDAS")
log("-" * 78)

desc = cw_nb.set_index("pp04d_cod")[["descripcion", "calificacion"]]

resumen = {}
for etq, res in resultados.items():
    m = res["matriz"].sort_values(["pp04d_cod", "pp04d_ciuo"])
    c = res["crosswalk"].sort_values("pp04d_cod").copy()
    c = c.merge(desc, on="pp04d_cod", how="left")
    res["crosswalk_etiquetado"] = c
    arch_m = f"matriz_CNO_CIUO_{etq}.csv"
    arch_c = f"crosswalk_CNO_a_AIOE_{etq}.csv"
    for d in DESTINOS:
        d.mkdir(parents=True, exist_ok=True)
        m.to_csv(d / arch_m, index=False, sep=";", decimal=",")
        c.to_csv(d / arch_c, index=False, sep=";", decimal=",")
    resumen[etq] = {
        "archivo_matriz": arch_m, "archivo_crosswalk": arch_c,
        "personas_doble_codificacion": int(len(res["df"])),
        "hogares": int(res["df"].CODUSU.nunique()),
        "cnos_en_matriz": int(len(res["crosswalk"])),
        "celdas": int(len(m)),
        "cnos_confiables": int(res["crosswalk"].confiable.sum()),
        "retencion_media": float(res["crosswalk"].retencion.mean()),
        "cobertura_empleo_propia": float(res["cobertura"]),
        "cobertura_empleo_2022": float(res.get("cobertura_2022", float("nan"))),
    }
    log(f"[{etq}] {arch_m} ({len(m):,} celdas) + {arch_c} ({len(c)} CNO)")

with open(VID / "salidas" / "resumen_estimacion_VID36.json", "w", encoding="utf-8") as f:
    json.dump(resumen, f, indent=2, ensure_ascii=False)
for d in DESTINOS:
    d.mkdir(parents=True, exist_ok=True)
    (d / "log_estimacion_VID36.txt").write_text("\n".join(LOG), encoding="utf-8")
    with open(d / "resumen_estimacion_VID36.json", "w", encoding="utf-8") as f:
        json.dump(resumen, f, indent=2, ensure_ascii=False)

log(f"\nTiempo total: {time.time() - t_inicio:.1f} s")
log("Todo escrito en VID-36/salidas/ y avances/VID-36/ (nada de eph/salidas/ fue tocado).")
