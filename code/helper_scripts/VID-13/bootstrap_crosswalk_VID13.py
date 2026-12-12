# -*- coding: utf-8 -*-
"""
VID-13 - Incertidumbre del crosswalk CNO-2001 -> CIUO-08.

Pone intervalo de confianza a cada probabilidad de la matriz CNO x CIUO y a cada
score C-AIOE / AIOE / theta por codigo CNO, y mide cuanta varianza del score se
explica por error de medicion, para la Seccion 5.

DISENO
------
La unidad de remuestreo es el hogar (CODUSU), el conglomerado natural de la EPH.
La matriz base del notebook cruce_CNO_CIUO08_v3.ipynb (Parte 1) se reconstruye aca
exactamente igual: pivot de la suma de `pondera` por CNO x CIUO sobre los ocupados con
doble codificacion, exclusion de los CIUO sin indice (militares + sin score) y
renormalizacion por CNO. Nada de eso cambia; el bootstrap solo le agrega el error.
La Seccion 2 verifica que la replica con multiplicidades = 1 reproduce el CSV del
notebook hasta la precision de maquina.

Cuatro rutinas, todas sobre el MISMO universo de estimacion (ocupados 2015 T2 con CNO y
CIUO validos, 24.354 casos, 14.881 hogares, 32 aglomerados):

 R1. Bootstrap por conglomerados (hogar). Principal. B_CONGLOMERADO replicas.
 R2. Bootstrap estratificado por aglomerado (hogares remuestreados dentro de cada
     aglomerado): sensibilidad al diseno.
 R3. Bootstrap iid a nivel persona: mide el efecto de diseno (cuanto se estrecha el IC
     por ignorar el conglomerado).
 R4. Particion en dos mitades por hogar (split-half), N_PARTICIONES particiones
     aleatorias: confiabilidad por un metodo independiente del bootstrap, con
     correccion de Spearman-Brown.

Memoria: no se guarda la matriz completa por replica (serian ~2,7 GB por rutina a
B=2000). Se guardan solo las 2.349 celdas de la matriz publicada, los scores por codigo,
la retencion, n_obs y los agregados; nada mas.

REPRODUCIBILIDAD
----------------
Semilla unica SEMILLA = 20260913. Cada rutina usa un Generator derivado con un entero
del generador padre (gen.integers), asi que el resultado no depende del orden de las
llamadas. Replicas efectivas por celda van en la salida (`n_rep_cl`).

USO
---
    /home/lucas/tesis-agentes/.venv/bin/python bootstrap_crosswalk_VID13.py [carpeta]
Escribe los CSV/JSON/log en la carpeta del ticket y los copia a eph/salidas/ (prefijo
bootstrap_*) y a avances/VID-13/.
"""

import json
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat
from scipy.sparse import csr_matrix

# ------------------------------------------------------------------------------
# Parametros (explicitos, para poder hacer sensibilidad cambiando un numero)
# ------------------------------------------------------------------------------
SEMILLA = 20260913
B_CONGLOMERADO = 2000     # R1: bootstrap por hogar (principal)
B_ESTRATIFICADO = 2000    # R2: por hogar, estratificado por aglomerado
B_PERSONA = 2000          # R3: iid a nivel persona
N_PARTICIONES = 200       # R4: split-half
UMBRAL_RETENCION = 0.80   # igual que el notebook
N_OBS_MIN = 10            # igual que el notebook
CIUO_SIN_INDICE = ["0110", "0210", "0310"]   # militares

COPIA = Path("/home/lucas/tesis-agentes/copia/eph")
RUTA_CIUO = COPIA / "ondas/2015_T2/eph_ciuo_215.dta"
RUTA_INDIVIDUAL = COPIA / "ondas/2015_T2/Individual_t215.sav"
RUTA_INDIVIDUAL_2022 = COPIA / "ondas/2022_T2/usu_individual_T222.xlsx"
RUTA_PIZZINELLI = COPIA / "indices_pizzinelli/AIOE_CAIOE_theta_for_sharing.xlsx"
SALIDAS_NOTEBOOK = COPIA / "salidas"
RUTA_MATRIZ_NB = SALIDAS_NOTEBOOK / "matriz_CNO_CIUO_probabilidad.csv"
RUTA_VALIDADO_NB = SALIDAS_NOTEBOOK / "crosswalk_CNO_a_AIOE_validado.csv"

DESTINOS = [
    Path("/home/lucas/tesis-agentes/VID-13"),
    SALIDAS_NOTEBOOK,
    Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis/eph/salidas"),
    Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis/avances/VID-13"),
]
if len(sys.argv) > 1:
    DESTINOS = [Path(sys.argv[1])]

LOG = []


def log(*a):
    txt = " ".join(str(x) for x in a)
    print(txt, flush=True)
    LOG.append(txt)


def pct(v):
    return f"{100*v:.2f} %"


t_inicio = time.time()

# ------------------------------------------------------------------------------
# 1. Datos, grilla CNO x CIUO y matrices sparse
# ------------------------------------------------------------------------------
log("=" * 78)
log("VID-13 - Bootstrap del crosswalk CNO-2001 -> CIUO-08")
log(f"Semilla: {SEMILLA} | replicas: conglomerado {B_CONGLOMERADO}, "
    f"estratificado {B_ESTRATIFICADO}, persona {B_PERSONA}, particiones {N_PARTICIONES}")
log("=" * 78)

ciuo = pd.read_stata(RUTA_CIUO, convert_categoricals=False)
indiv, _ = pyreadstat.read_sav(RUTA_INDIVIDUAL)
log(f"\nCIUO 2015 T2: {ciuo.shape} | Individual: {indiv.shape}")

ciuo["CODUSU"] = ciuo["CODUSU"].str.strip()
indiv["CODUSU"] = indiv["CODUSU"].astype(str).str.strip()
claves = ["CODUSU", "nro_hogar", "componente", "ano4", "trimestre"]

merged = ciuo.merge(
    indiv[claves + ["pp04d_cod", "pondera", "estado"]],
    on=claves, how="left", suffixes=("_ciuo", "_indiv"), indicator=True,
)
assert set(merged["_merge"].unique()) == {"both"}, "el merge no es 1 a 1"

oc = merged[merged["estado_indiv"] == 1].copy()
ocv = oc[(oc["pp04d_ciuo"].str.strip() != "") & (oc["pp04d_ciuo"] != "9999")].copy()
ocv["pp04d_cod"] = ocv["pp04d_cod"].astype(str).str.strip().str.zfill(5)
log(f"Ocupados en la onda de doble codificacion: {len(oc):,} | utilizables: {len(ocv):,} "
    f"({pct(len(ocv)/len(oc))})")
log(f"Codigos CNO distintos: {ocv.pp04d_cod.nunique()} | "
    f"CIUO distintos: {ocv.pp04d_ciuo.nunique()} | hogares (CODUSU): {ocv.CODUSU.nunique():,}")

cnos = np.sort(ocv["pp04d_cod"].unique())
ciuos = np.sort(ocv["pp04d_ciuo"].unique())
map_cno = {c: i for i, c in enumerate(cnos)}
map_ciuo = {c: i for i, c in enumerate(ciuos)}
n_cno, n_ciuo = len(cnos), len(ciuos)
i_cno = ocv["pp04d_cod"].map(map_cno).to_numpy()
i_ciuo = ocv["pp04d_ciuo"].map(map_ciuo).to_numpy()
peso = ocv["pondera"].to_numpy(float)
celda = i_cno * n_ciuo + i_ciuo

clusters = np.sort(ocv["CODUSU"].unique())
map_cl = {c: i for i, c in enumerate(clusters)}
i_cl = ocv["CODUSU"].map(map_cl).to_numpy()
n_cl = len(clusters)

agl = ocv.groupby("CODUSU")["aglomerado"].first()
agl_por_cl = agl.reindex(clusters).to_numpy()
grupos_agl = [np.where(agl_por_cl == g)[0] for g in np.unique(agl_por_cl)]
log(f"Aglomerados (estratos del diseno): {len(grupos_agl)}")

A_cl = csr_matrix((peso, (celda, i_cl)), shape=(n_cno * n_ciuo, n_cl))
A_per = csr_matrix((peso, (celda, np.arange(len(ocv)))), shape=(n_cno * n_ciuo, len(ocv)))
A_cl_n = csr_matrix((np.ones(len(ocv)), (celda, i_cl)), shape=(n_cno * n_ciuo, n_cl))
A_per_n = csr_matrix((np.ones(len(ocv)), (celda, np.arange(len(ocv)))),
                     shape=(n_cno * n_ciuo, len(ocv)))
SUBS_AGL = [(g, A_cl[:, g], A_cl_n[:, g]) for g in grupos_agl]
log(f"Celdas CNO x CIUO observadas: {A_cl.nnz:,} | personas: {len(ocv):,}")

piz = pd.read_excel(RUTA_PIZZINELLI, sheet_name="data_ISCO08")
piz["isco08_str"] = piz["isco08"].astype(str).str.zfill(4)
piz = piz[["isco08_str", "aioe_all", "complementarity_theta", "c_aioe"]]
con_indice = set(piz.loc[piz["aioe_all"].notna(), "isco08_str"]) - set(CIUO_SIN_INDICE)

col_indice = np.array([j for j, c in enumerate(ciuos) if c in con_indice])
S = piz.set_index("isco08_str").loc[
    ciuos[col_indice], ["aioe_all", "complementarity_theta", "c_aioe"]].to_numpy(float)
assert not np.isnan(S).any()
log(f"Columnas CIUO con indice: {len(col_indice)} de {n_ciuo}")


def una_replica(w_celda):
    """Pesos por celda -> (probabilidad renormalizada sobre las columnas con indice,
    retencion por CNO). Replica literal de las Partes 1.4-1.5 del notebook."""
    W = w_celda.reshape(n_cno, n_ciuo)
    tot = W.sum(axis=1)
    P = np.divide(W, tot[:, None], out=np.zeros_like(W), where=tot[:, None] > 0)
    Wi = P[:, col_indice]
    ret = Wi.sum(axis=1)
    Pfin = np.divide(Wi, ret[:, None], out=np.zeros_like(Wi), where=ret[:, None] > 0)
    return Pfin, ret


# ------------------------------------------------------------------------------
# 2. Validacion contra las salidas del notebook + piezas compartidas
# ------------------------------------------------------------------------------
log("\n" + "-" * 78)
log("VALIDACION contra las salidas del notebook (replica con multiplicidades = 1)")
log("-" * 78)

Pfin_base, ret_base = una_replica(A_cl @ np.ones(n_cl))
nobs_base = np.asarray(A_cl_n @ np.ones(n_cl)).ravel().reshape(n_cno, n_ciuo).sum(axis=1)
sc_base = Pfin_base @ S

mat_nb = pd.read_csv(RUTA_MATRIZ_NB, sep=";", decimal=",",
                     dtype={"pp04d_cod": str, "pp04d_ciuo": str})
cw_nb = pd.read_csv(RUTA_VALIDADO_NB, sep=";", decimal=",")
cw_nb["pp04d_cod"] = cw_nb["pp04d_cod"].astype(str).str.zfill(5)
validos = set(cw_nb.pp04d_cod)
v_row = np.array([c in validos for c in cnos])
col_ciuo_idx = {c: j for j, c in enumerate(ciuos[col_indice])}

MASK_BASE = (Pfin_base > 0) & v_row[:, None]
ii, jj = np.where(MASK_BASE)
celdas = pd.DataFrame({"pp04d_cod": cnos[ii], "pp04d_ciuo": ciuos[col_indice[jj]],
                       "i_cno": ii, "j_col": jj})
n_cel = len(celdas)

POBL_VALIDOS = cw_nb.set_index("pp04d_cod")["poblacion"].reindex(cnos).fillna(0).to_numpy(float)
W_VALIDOS = POBL_VALIDOS / POBL_VALIDOS.sum()

base = pd.DataFrame({"pp04d_cod": celdas.pp04d_cod, "pp04d_ciuo": celdas.pp04d_ciuo,
                     "prob_script": Pfin_base[ii, jj]})
cmp = base.merge(mat_nb[["pp04d_cod", "pp04d_ciuo", "probabilidad"]],
                 on=["pp04d_cod", "pp04d_ciuo"], how="outer")
dif_prob = (cmp["prob_script"] - cmp["probabilidad"]).abs().max()
log(f"Celdas en mi matriz base: {len(base):,} | celdas en el CSV del notebook: {len(mat_nb):,}")
log(f"Celdas en uno y no en el otro: {int(cmp.prob_script.isna().sum() + cmp.probabilidad.isna().sum())}")
log(f"Diferencia absoluta maxima en probabilidad: {dif_prob:.3e}")
assert dif_prob < 1e-9, "la matriz base no reproduce la del notebook"

dsc = pd.DataFrame({"pp04d_cod": cnos, "aioe": sc_base[:, 0],
                    "theta": sc_base[:, 1], "c_aioe": sc_base[:, 2]})
dsc = dsc[dsc.pp04d_cod.isin(validos)]
mm = dsc.merge(cw_nb[["pp04d_cod", "aioe_final", "theta_final", "c_aioe_final"]], on="pp04d_cod")
log(f"Diferencia maxima en aioe_final  : {(mm.aioe - mm.aioe_final).abs().max():.3e}")
log(f"Diferencia maxima en theta_final : {(mm.theta - mm.theta_final).abs().max():.3e}")
log(f"Diferencia maxima en c_aioe_final: {(mm.c_aioe - mm.c_aioe_final).abs().max():.3e}")
assert (mm.c_aioe - mm.c_aioe_final).abs().max() < 1e-8

nobs_nb = cw_nb.set_index("pp04d_cod")["n_obs"]
mine = pd.Series(nobs_base, index=cnos).loc[sorted(validos)]
log("n_obs identicos al notebook: "
    f"{bool((mine.round().astype(int) == nobs_nb.reindex(sorted(validos)).astype(int)).all())}")
log("Replica base OK: el bootstrap parte exactamente de la matriz publicada.")

# --- Percentiles del universo de referencia de Pizzinelli (eje de la Seccion 4) ---
univ = piz.dropna(subset=["aioe_all"]).copy()
univ = univ[~univ.isco08_str.isin(CIUO_SIN_INDICE)]
univ["pct_aioe"] = univ["aioe_all"].rank(pct=True)
univ["pct_caioe"] = univ["c_aioe"].rank(pct=True)
P_ct = univ.set_index("isco08_str")[["pct_aioe", "pct_caioe"]].loc[ciuos[col_indice]].to_numpy(float)
assert not np.isnan(P_ct).any()
PA, PC = P_ct[:, 0], P_ct[:, 1]
log(f"Universo de referencia (percentiles del eje Pizzinelli): {len(univ)} ocupaciones")

# --- Empleo por CNO (mismo universo que asignar_empleo_a_ciuo: todos los ocupados) ---
ind15 = indiv[indiv["estado"] == 1].copy()
ind15["cod5"] = ind15["pp04d_cod"].astype(str).str.strip().str.zfill(5)
s15 = ind15.groupby("cod5")["pondera"].sum()
emp_2015 = s15.reindex(cnos).fillna(0).to_numpy(float)
log(f"Empleo 2015 ponderado: {len(ind15):,} ocupados | cobertura del crosswalk sobre TODO "
    f"el empleo 2015: {pct(emp_2015[v_row].sum()/s15.sum())}")

emp_2022 = None
if RUTA_INDIVIDUAL_2022.exists():
    d22 = pd.read_excel(RUTA_INDIVIDUAL_2022,
                        usecols=["CODUSU", "ANO4", "TRIMESTRE", "NRO_HOGAR", "COMPONENTE",
                                 "PONDERA", "ESTADO", "PP04D_COD"],
                        dtype={"PP04D_COD": str, "CODUSU": str})
    d22.columns = [c.lower() if c != "PP04D_COD" else "pp04d_cod" for c in d22.columns]
    o22 = d22[d22["estado"] == 1].copy()
    o22["cod5"] = o22["pp04d_cod"].astype(str).str.strip().str.zfill(5)
    s22 = o22.groupby("cod5")["pondera"].sum()
    emp_2022 = s22.reindex(cnos).fillna(0).to_numpy(float)
    _nc = set(s22.index) - set(cnos)
    log(f"Empleo 2022 T2: {len(o22):,} ocupados, {len(s22)} codigos CNO | cobertura del "
        f"crosswalk 2015 sobre TODO el empleo 2022: {pct(emp_2022[v_row].sum()/s22.sum())} "
        f"| sobre los codigos que existen en 2015: {pct(emp_2022[v_row].sum()/emp_2022.sum())}")
    log(f"  Codigos CNO con empleo en 2022 y ausentes en la muestra 2015: {len(_nc)}, "
        f"{pct(s22.reindex(sorted(_nc)).sum()/s22.sum())} del empleo 2022. Sin traduccion "
        f"(el crosswalk no los cubre); es la brecha de cobertura 95,2 % de la Parte 5.3.")

mask_conf = v_row & (cw_nb.set_index("pp04d_cod")["confiable"].reindex(cnos)
                     .fillna(False).astype(bool).to_numpy())
log(f"Codigos: {len(cw_nb)} validados | {int(cw_nb.confiable.sum())} con bandera 'confiable' "
    f"| celdas de la matriz publicada: {n_cel:,}")

# Configuracion del reparto de empleo que se replica en cada replica del bootstrap:
# (etiqueta, empleo x mascara, denominador)
EMP_LIST = [("2015_principal", emp_2015 * v_row, float((emp_2015 * v_row).sum())),
            ("2015_confiable", emp_2015 * mask_conf, float((emp_2015 * mask_conf).sum()))]
if emp_2022 is not None:
    EMP_LIST += [("2022_principal", emp_2022 * v_row, float((emp_2022 * v_row).sum())),
                 ("2022_confiable", emp_2022 * mask_conf, float((emp_2022 * mask_conf).sum()))]
IND_SHARES = ["aioe_bajo_p40", "aioe_sobre_p80", "caioe_bajo_p40", "caioe_sobre_p80"]


def shares_de(P, emp_masked, total):
    ec = emp_masked @ P
    return np.array([100 * ec[PA <= 0.40].sum() / total,
                     100 * ec[PA > 0.80].sum() / total,
                     100 * ec[PC <= 0.40].sum() / total,
                     100 * ec[PC > 0.80].sum() / total])


# ------------------------------------------------------------------------------
# 3. Rutinas de bootstrap
# ------------------------------------------------------------------------------
def replicas_bootstrap(A, A_n, n_unidades, B, semilla, sub_agl=None, emp_list=(),
                       guardar_nuevas=False):
    """Bootstrap. Guarda solo lo necesario: probabilidad de las celdas de la matriz
    publicada, scores por codigo CNO, retencion, n_obs, agregados de empleo y (opcional)
    el contador de celdas que aparecen por remuestreo."""
    rng = np.random.default_rng(semilla)
    Pc = np.empty((B, n_cel))
    sc = np.empty((B, n_cno, 3))
    rets = np.empty((B, n_cno))
    nobs = np.empty((B, n_cno))
    sh = {etq: np.empty((B, 4)) for etq, _, _ in emp_list}
    nuevas_cnt = np.zeros((n_cno, n_ciuo)) if guardar_nuevas else None
    nuevas_masa = np.zeros((n_cno, n_ciuo)) if guardar_nuevas else None
    caidas = np.zeros((B, len(emp_list)), dtype=int)
    for b in range(B):
        if sub_agl is None:
            m = rng.multinomial(n_unidades, np.full(n_unidades, 1.0 / n_unidades))
            w_tot = A @ m
            n_tot = A_n @ m
        else:
            w_tot = np.zeros(n_cno * n_ciuo)
            n_tot = np.zeros(n_cno * n_ciuo)
            for g, A_g, An_g in sub_agl:
                ng = len(g)
                mg = rng.multinomial(ng, np.full(ng, 1.0 / ng))
                w_tot += A_g @ mg
                n_tot += An_g @ mg
        Pfin, ret = una_replica(w_tot)
        Pc[b] = Pfin[ii, jj]
        sc[b] = Pfin @ S
        rets[b] = ret
        nobs[b] = n_tot.reshape(n_cno, n_ciuo).sum(axis=1)
        if guardar_nuevas:
            pos = Pfin > 0
            nuevas_cnt[:, col_indice] += pos * (ret[:, None] > 0)
            nuevas_masa[:, col_indice] += Pfin
        for k, (etq, emp_m, total) in enumerate(emp_list):
            # Soporte fijo: un codigo que en la replica queda sin ninguna celda con indice
            # no se cae del denominador (eso sesga los shares); se le mantiene la
            # probabilidad base, que es el valor sin informacion adicional.
            cae = (ret == 0) & (emp_m > 0)
            Q = Pfin
            if cae.any():
                Q = Pfin.copy()
                Q[cae] = Pfin_base[cae]
                caidas[b, k] = int(cae.sum())
            sh[etq][b] = shares_de(Q, emp_m, total)
    return {"P": Pc, "sc": sc, "ret": rets, "nobs": nobs, "shares": sh,
            "nuevas_cnt": nuevas_cnt, "nuevas_masa": nuevas_masa, "caidas": caidas}


log("\n" + "-" * 78)
log(f"R1. Bootstrap por conglomerados (hogar). B = {B_CONGLOMERADO}  [principal]")
log("-" * 78)
t0 = time.time()
gen = np.random.default_rng(SEMILLA)
R1 = replicas_bootstrap(A_cl, A_cl_n, n_cl, B_CONGLOMERADO, gen.integers(2**32),
                        emp_list=EMP_LIST, guardar_nuevas=True)
log(f"Listo en {time.time()-t0:.1f} s. Celdas guardadas: {R1['P'].shape}, "
    f"scores: {R1['sc'].shape}")

log("\n" + "-" * 78)
log(f"R2. Bootstrap estratificado por aglomerado. B = {B_ESTRATIFICADO}")
log("-" * 78)
t0 = time.time()
R2 = replicas_bootstrap(A_cl, A_cl_n, n_cl, B_ESTRATIFICADO, gen.integers(2**32),
                        sub_agl=SUBS_AGL)
log(f"Listo en {time.time()-t0:.1f} s.")

log("\n" + "-" * 78)
log(f"R3. Bootstrap iid a nivel persona (efecto de diseno). B = {B_PERSONA}")
log("-" * 78)
t0 = time.time()
R3 = replicas_bootstrap(A_per, A_per_n, len(ocv), B_PERSONA, gen.integers(2**32))
log(f"Listo en {time.time()-t0:.1f} s.")

# ------------------------------------------------------------------------------
# 4. R4 split-half por hogar
# ------------------------------------------------------------------------------
log("\n" + "-" * 78)
log(f"R4. Particion en dos mitades por hogar. N = {N_PARTICIONES}")
log("-" * 78)
t0 = time.time()
rng4 = np.random.default_rng(gen.integers(2**32))
filas_split = []
acc_dif2 = np.zeros((n_cno, len(col_indice)))
acc_cnt = np.zeros((n_cno, len(col_indice)))
c_aioe_A = np.full((N_PARTICIONES, n_cno), np.nan)
c_aioe_B = np.full((N_PARTICIONES, n_cno), np.nan)


def corr_pond(x, y, w):
    mx, my = np.average(x, weights=w), np.average(y, weights=w)
    cov = np.average((x - mx) * (y - my), weights=w)
    return cov / np.sqrt(np.average((x - mx) ** 2, weights=w) * np.average((y - my) ** 2, weights=w))


for k in range(N_PARTICIONES):
    perm = rng4.permutation(n_cl)
    ma = np.zeros(n_cl); ma[perm[: n_cl // 2]] = 1.0
    mb = np.zeros(n_cl); mb[perm[n_cl // 2:]] = 1.0
    Pa, ra = una_replica(A_cl @ ma)
    Pb, rb = una_replica(A_cl @ mb)
    sa, sb = Pa @ S, Pb @ S
    sa[ra == 0] = np.nan      # CNO sin masa valida en la mitad: score indefinido, no cero
    sb[rb == 0] = np.nan
    c_aioe_A[k], c_aioe_B[k] = sa[:, 2], sb[:, 2]
    ambos = (ra > 0) & (rb > 0) & v_row
    x, y = sa[ambos, 2], sb[ambos, 2]
    m_base = MASK_BASE[ambos]
    acc_dif2[ambos] += (Pa - Pb)[ambos] ** 2
    acc_cnt[ambos] += 1
    wv = W_VALIDOS[v_row][ambos[v_row]]
    filas_split.append({
        "corr_caioe_mitades": np.corrcoef(x, y)[0, 1],
        "corr_caioe_mitades_ponderada": corr_pond(x, y, wv),
        "corr_aioe_mitades": np.corrcoef(sa[ambos, 0], sb[ambos, 0])[0, 1],
        "dif_abs_media_caioe": np.abs(x - y).mean(),
        "dif_abs_media_probabilidad": np.abs(Pa - Pb)[ambos][m_base].mean(),
        "celdas_p_base_positivas": int(m_base.sum()),
        "n_cno_comparables": int(ambos.sum()),
    })
split = pd.DataFrame(filas_split)
with np.errstate(invalid="ignore"):
    # Var(pA - pB) = 4 Var(p de muestra completa) -> SD implicita = |dif| / 2
    sd_split_celda = np.sqrt(np.divide(acc_dif2, acc_cnt,
                                       out=np.full_like(acc_dif2, np.nan),
                                       where=acc_cnt > 0) / 4.0)
rho_bar = split.corr_caioe_mitades.mean()
rho_bar_pond = split.corr_caioe_mitades_ponderada.mean()
rho_aioe = split.corr_aioe_mitades.mean()
sb_rel = 2 * rho_bar / (1 + rho_bar)
sb_rel_pond = 2 * rho_bar_pond / (1 + rho_bar_pond)
log(f"Correlacion entre mitades (promedio de {N_PARTICIONES} particiones):")
log(f"  C-AIOE sin ponderar: {rho_bar:.4f} [p2.5 {split.corr_caioe_mitades.quantile(.025):.4f}, "
    f"p97.5 {split.corr_caioe_mitades.quantile(.975):.4f}] | AIOE: {rho_aioe:.4f}")
log(f"  C-AIOE ponderada por empleo: {rho_bar_pond:.4f} "
    f"[p2.5 {split.corr_caioe_mitades_ponderada.quantile(.025):.4f}, "
    f"p97.5 {split.corr_caioe_mitades_ponderada.quantile(.975):.4f}]")
log(f"Confiabilidad Spearman-Brown de la muestra completa: {sb_rel:.4f} sin ponderar | "
    f"{sb_rel_pond:.4f} ponderada por empleo")
log(f"Diferencia absoluta media entre mitades: C-AIOE {split.dif_abs_media_caioe.mean():.4f} pts | "
    f"probabilidad {split.dif_abs_media_probabilidad.mean():.4f} "
    f"(media de {int(split.celdas_p_base_positivas.mean())} celdas)")
log(f"Listo en {time.time()-t0:.1f} s.")

# ------------------------------------------------------------------------------
# 5. CI por celda CNO x CIUO
# ------------------------------------------------------------------------------
log("\n" + "-" * 78)
log("CI por probabilidad de cada celda CNO x CIUO (celdas de la matriz publicada)")
log("-" * 78)

celdas["prob_base"] = Pfin_base[ii, jj]


def columnas_celdas(res, etq):
    P, ret = res["P"], res["ret"]
    sd = np.full(n_cel, np.nan)
    lo = np.full(n_cel, np.nan)
    hi = np.full(n_cel, np.nan)
    nrep = np.zeros(n_cel, dtype=int)
    ppos = np.zeros(n_cel)
    for c in range(n_cel):
        x = P[ret[:, ii[c]] > 0, c]
        if len(x) == 0:
            continue
        l, h = np.percentile(x, [2.5, 97.5])
        sd[c], lo[c], hi[c], nrep[c], ppos[c] = x.std(ddof=1), l, h, len(x), (x > 0).mean()
    celdas[f"prob_sd_{etq}"] = sd
    celdas[f"prob_lo_{etq}"] = lo
    celdas[f"prob_hi_{etq}"] = hi
    celdas[f"n_rep_{etq}"] = nrep
    if etq == "cl":
        celdas["prop_nonzero_cl"] = ppos


columnas_celdas(R1, "cl")
columnas_celdas(R2, "agl")
columnas_celdas(R3, "pers")
celdas["ancho_ic_cl"] = celdas.prob_hi_cl - celdas.prob_lo_cl
celdas["ancho_ic_agl"] = celdas.prob_hi_agl - celdas.prob_lo_agl
celdas["ancho_ic_pers"] = celdas.prob_hi_pers - celdas.prob_lo_pers
celdas["n_rep_cno"] = [int((R1["ret"][:, i] > 0).sum()) for i in celdas.i_cno]
celdas["prob_sd_split"] = sd_split_celda[ii, jj]
celdas["prob_sd_split_n_part"] = acc_cnt[ii, jj]
celdas = celdas.merge(mat_nb[["pp04d_cod", "pp04d_ciuo", "aioe_all", "c_aioe"]],
                      on=["pp04d_cod", "pp04d_ciuo"], how="left")
celdas = celdas.merge(cw_nb[["pp04d_cod", "n_obs", "poblacion", "retencion", "confiable",
                             "descripcion", "calificacion"]], on="pp04d_cod", how="left")

# Chequeo analitico: SE bootstrap vs SE tipo Kish (p(1-p)/n_eff)
n_eff = (ocv.groupby("pp04d_cod")["pondera"].sum() ** 2
         / ocv.assign(w2=ocv.pondera ** 2).groupby("pp04d_cod")["w2"].sum())
p = celdas.prob_base.to_numpy()
se_kish = np.sqrt(p * (1 - p) / n_eff.reindex(celdas.pp04d_cod).to_numpy())
sel = (p > 0.05) & (p < 0.95)
razon = celdas.prob_sd_cl.to_numpy()[sel] / se_kish[sel]
log(f"Celdas con probabilidad > 0 en la matriz publicada: {n_cel:,} "
    f"(coincide con el CSV del notebook: {n_cel == len(mat_nb)})")
log(f"Celdas presentes en TODAS las replicas: {int((celdas.n_rep_cl == B_CONGLOMERADO).sum()):,}")
log(f"Chequeo analitico (celdas con 0,05 < p < 0,95, n = {int(sel.sum())}): "
    f"SE bootstrap / SE Kish  mediana {np.median(razon):.3f} "
    f"(p25 {np.percentile(razon,25):.3f}, p75 {np.percentile(razon,75):.3f})")
_comp = (celdas.prob_base > 0.05) & celdas.prob_sd_split.notna() & (celdas.prob_sd_cl > 0)
_razon_celda = celdas.loc[_comp, "prob_sd_split"] / celdas.loc[_comp, "prob_sd_cl"]
log(f"Chequeo celda por celda particion vs bootstrap (p >= 0,05, n = {int(_comp.sum())}): "
    f"razon mediana {_razon_celda.median():.3f} "
    f"(p25 {_razon_celda.quantile(.25):.3f}, p75 {_razon_celda.quantile(.75):.3f})")
_g = celdas.prob_base > 0.05
log(f"SD media de la particion vs bootstrap (celdas p >= 0,05, n = {int(_g.sum())}): "
    f"{celdas.loc[_g, 'prob_sd_split'].mean():.4f} vs {celdas.loc[_g, 'prob_sd_cl'].mean():.4f} "
    f"(razon {celdas.loc[_g, 'prob_sd_split'].mean()/celdas.loc[_g, 'prob_sd_cl'].mean():.3f}; "
    f"promediar desvios y promediar varianzas no es lo mismo, la comparacion valida es la "
    f"mediana celda por celda de arriba)")

# Celdas que la matriz publicada no tiene y que el remuestreo hace aparecer
prop_pos = R1["nuevas_cnt"] / B_CONGLOMERADO
_mask_base_full = np.zeros((n_cno, n_ciuo), dtype=bool)
_mask_base_full[:, col_indice] = MASK_BASE
nuevas = (prop_pos > 0.025) & (~_mask_base_full) & v_row[:, None]
masa_nuevas = float((R1["nuevas_masa"] * nuevas).sum() / B_CONGLOMERADO)
log(f"Celdas que NO estan en la matriz publicada y aparecen en >2,5 % de las replicas: "
    f"{int(nuevas.sum()):,} (masa de probabilidad media por replica {masa_nuevas:.6f})")

# ------------------------------------------------------------------------------
# 6. CI por codigo CNO (C-AIOE, AIOE, theta, retencion)
# ------------------------------------------------------------------------------
log("\n" + "-" * 78)
log("CI por codigo CNO de los scores")
log("-" * 78)

cno_out = pd.DataFrame({"pp04d_cod": cnos[v_row]})
for etq, res in [("cl", R1), ("agl", R2), ("pers", R3)]:
    sc, ret = res["sc"], res["ret"]
    cols = {k: [] for k in [f"{v}_sd_{etq}" for v in ["aioe", "theta", "c_aioe"]] +
            [f"{v}_lo_{etq}" for v in ["aioe", "theta", "c_aioe"]] +
            [f"{v}_hi_{etq}" for v in ["aioe", "theta", "c_aioe"]] +
            [f"{v}_var_{etq}" for v in ["aioe", "theta", "c_aioe"]] +
            [f"retencion_sd_{etq}", f"n_rep_{etq}"]}
    for i in np.where(v_row)[0]:
        ok = ret[:, i] > 0
        n_rep = int(ok.sum())
        cols[f"n_rep_{etq}"].append(n_rep)
        cols[f"retencion_sd_{etq}"].append(ret[ok, i].std(ddof=1) if n_rep > 1 else np.nan)
        for k, v in enumerate(["aioe", "theta", "c_aioe"]):
            x = sc[ok, i, k]
            if n_rep > 1:
                l, h = np.percentile(x, [2.5, 97.5])
                cols[f"{v}_sd_{etq}"].append(x.std(ddof=1))
                cols[f"{v}_var_{etq}"].append(x.var(ddof=1))
                cols[f"{v}_lo_{etq}"].append(l)
                cols[f"{v}_hi_{etq}"].append(h)
            else:
                for s in ["sd", "var", "lo", "hi"]:
                    cols[f"{v}_{s}_{etq}"].append(np.nan)
    cno_out = pd.concat([cno_out, pd.DataFrame(cols)], axis=1)

# Estabilidad de la bandera `confiable` bajo remuestreo
nobs_v = R1["nobs"][:, v_row]
ret_v = R1["ret"][:, v_row]
conf_rep = (nobs_v >= N_OBS_MIN) & (ret_v >= UMBRAL_RETENCION)
cno_out["prop_rep_confiable"] = conf_rep.mean(axis=0)
cno_out["n_obs_medio_boot"] = nobs_v.mean(axis=0)
cno_out["n_obs_sd_boot"] = nobs_v.std(ddof=1, axis=0)
cno_out = cno_out.merge(cw_nb, on="pp04d_cod", how="left")
cno_out["ancho_ic_caioe_cl"] = cno_out.c_aioe_hi_cl - cno_out.c_aioe_lo_cl
cno_out["ancho_ic_aioe_cl"] = cno_out.aioe_hi_cl - cno_out.aioe_lo_cl
cno_out["ancho_ic_theta_cl"] = cno_out.theta_hi_cl - cno_out.theta_lo_cl
cno_out["n_destinos"] = cno_out["n_ciuo_distintos"]

log(f"Codigos con IC calculado: {len(cno_out)}")
log(f"SD del C-AIOE por codigo: mediana {cno_out.c_aioe_sd_cl.median():.4f} | "
    f"media {cno_out.c_aioe_sd_cl.mean():.4f} | p90 {cno_out.c_aioe_sd_cl.quantile(.9):.4f} | "
    f"max {cno_out.c_aioe_sd_cl.max():.4f} (codigo "
    f"{cno_out.loc[cno_out.c_aioe_sd_cl.idxmax(), 'pp04d_cod']})")
log(f"Ancho IC C-AIOE: mediana {cno_out.ancho_ic_caioe_cl.median():.4f} | "
    f"media {cno_out.ancho_ic_caioe_cl.mean():.4f} | p90 {cno_out.ancho_ic_caioe_cl.quantile(.9):.4f}")
log(f"  solo 'confiable': media {cno_out.loc[cno_out.confiable, 'ancho_ic_caioe_cl'].mean():.4f} "
    f"(n = {int(cno_out.confiable.sum())}) | resto: "
    f"{cno_out.loc[~cno_out.confiable, 'ancho_ic_caioe_cl'].mean():.4f} "
    f"(n = {int((~cno_out.confiable).sum())})")
uno = cno_out.n_destinos == 1
multi = ~uno
log(f"Codigos con un solo CIUO de destino (score degenerado, SD 0 por construccion): "
    f"{int(uno.sum())} de {len(cno_out)}")
log(f"Codigos con mas de un destino: {int(multi.sum())} | SD media "
    f"{cno_out.loc[multi, 'c_aioe_sd_cl'].mean():.4f} | correlacion (log n_obs, SD) "
    f"{np.corrcoef(np.log(cno_out.loc[multi, 'n_obs'].clip(lower=1)), cno_out.loc[multi, 'c_aioe_sd_cl'])[0,1]:.3f}")
log(f"Ancho de IC con mas de un destino: confiable "
    f"{cno_out.loc[multi & cno_out.confiable, 'ancho_ic_caioe_cl'].mean():.4f} "
    f"(n={int((multi & cno_out.confiable).sum())}) vs no confiable "
    f"{cno_out.loc[multi & ~cno_out.confiable, 'ancho_ic_caioe_cl'].mean():.4f} "
    f"(n={int((multi & ~cno_out.confiable).sum())})")

# ------------------------------------------------------------------------------
# 7. Atenuacion: cuanta varianza del score es error de medicion
# ------------------------------------------------------------------------------
log("\n" + "-" * 78)
log("ATENUACION: varianza del score explicada por error de medicion")
log("-" * 78)

w = cno_out.poblacion / cno_out.poblacion.sum()
media_w = (w * cno_out.c_aioe_final).sum()
var_entre = float((w * (cno_out.c_aioe_final - media_w) ** 2).sum())
var_dentro = float((w * cno_out.var_interna_caioe).sum())
var_boot = float((w * cno_out.c_aioe_var_cl.fillna(0)).sum())
var_total = var_entre + var_dentro
var_todo = var_total + var_boot

lam_boot = var_entre / (var_entre + var_boot)
lam_mapping = var_entre / var_total
lam_total = var_entre / var_todo

# Verificacion independiente por particion muestral (promedio ponderado por empleo)
_dif = c_aioe_A[:, v_row] - c_aioe_B[:, v_row]
with np.errstate(invalid="ignore"), warnings.catch_warnings():
    warnings.simplefilter("ignore")
    _var_cno = np.nanvar(_dif, axis=0, ddof=0)
_ok = np.isfinite(_var_cno)
_wv = W_VALIDOS[v_row][_ok]
dif_mitades_var = float((_wv * _var_cno[_ok]).sum() / _wv.sum() / 4.0)

# Misma descomposicion sin ponderar por empleo (comparable con Spearman-Brown)
var_entre_eq = float(cno_out.c_aioe_final.var(ddof=1))
mean_var_boot_eq = float(cno_out.c_aioe_var_cl.mean())
lam_boot_eq = var_entre_eq / (var_entre_eq + mean_var_boot_eq)
lam_mapping_eq = float(var_entre_eq / (var_entre_eq + cno_out.var_interna_caioe.mean()))

log(f"Var entre CNO (senal)                      : {var_entre:.6f}")
log(f"E[Var dentro de CNO] (heterogeneidad CIUO) : {var_dentro:.6f}  "
    f"= {pct(var_dentro/var_total)} de la varianza del score")
log(f"E[Var muestral del crosswalk] (bootstrap)  : {var_boot:.8f}  "
    f"= {pct(var_boot/var_total)} de la varianza del score")
log(f"SD bootstrap tipica del C-AIOE por codigo  : {np.sqrt(var_boot):.4f} puntos")
log(f"\nConfiabilidad solo por error de muestreo  lambda_bootstrap = {lam_boot:.5f}")
log(f"Confiabilidad solo por coarsening CNO      lambda_mapping   = {lam_mapping:.5f}")
log(f"Confiabilidad conjunta                    lambda_total     = {lam_total:.5f}")
log(f"Atenuacion del coeficiente por coarsening (1/lambda_mapping): {1/lam_mapping:.3f}")
log(f"Muestra adicional si se corrige (1/lambda^2)               : {1/lam_mapping**2:.3f} x")
log(f"Atenuacion del coeficiente por error muestral (1/lambda_boot): {1/lam_boot:.5f}")
log(f"\nSin ponderar por empleo (cada uno de los {len(cno_out)} codigos pesa igual):")
log(f"  Var entre codigos {var_entre_eq:.6f} | E[Var bootstrap] {mean_var_boot_eq:.6f}")
log(f"  lambda_bootstrap_sin_ponderar = {lam_boot_eq:.4f}  "
    f"(Spearman-Brown por mitades dio {sb_rel:.4f})")
log(f"  lambda_mapping_sin_ponderar   = {lam_mapping_eq:.4f}")
log(f"\nVerificacion por particion: var de (A-B)/2 = {dif_mitades_var:.8f} "
    f"vs var_boot = {var_boot:.8f} (razon {dif_mitades_var/var_boot:.3f})")

# ------------------------------------------------------------------------------
# 8. Numeros de la Seccion 4 (bajo p40 / sobre p80) con IC
# ------------------------------------------------------------------------------
log("\n" + "-" * 78)
log("Numeros de la Seccion 4 (bajo p40 / sobre p80) con IC del crosswalk")
log("-" * 78)

filas_sh = []
for etq, emp_m, total in EMP_LIST:
    muestra = etq.split("_")[0]
    variante = "principal" if "principal" in etq else "confiable"
    punto = shares_de(Pfin_base, emp_m, total)
    rep = R1["shares"][etq]
    for k, col in enumerate(IND_SHARES):
        lo, hi = np.percentile(rep[:, k], [2.5, 97.5])
        filas_sh.append({"muestra": muestra, "variante": variante, "indicador": col,
                         "punto": punto[k], "punto_medio_replicas": rep[:, k].mean(),
                         "sd_boot": rep[:, k].std(ddof=1), "ic_lo": lo, "ic_hi": hi,
                         "ancho_ic": hi - lo, "n_rep": len(rep)})
shares_out = pd.DataFrame(filas_sh)
log("\n" + shares_out.round(3).to_string(index=False))
log("\n`punto` es el valor de la matriz publicada (sin remuestreo); `punto_medio_replicas`")
log("es el promedio de las replicas. El soporte es fijo (los codigos de la matriz publicada,")
log("denominador constante) para no sesgar el share cuando una replica deja un codigo sin")
log("celdas con indice. El ancho del IC es lo que agrega este ticket.")
log(f"Codigos que en alguna replica quedaron sin celda con indice y usaron la base: "
    f"{int((R1['caidas'] > 0).any(axis=0).sum())} de {len(EMP_LIST)} configuraciones; "
    f"en promedio {R1['caidas'].sum(axis=0).mean()/B_CONGLOMERADO:.2f} codigos por replica.")

# ------------------------------------------------------------------------------
# 9. Salidas
# ------------------------------------------------------------------------------
log("\n" + "-" * 78)
log("GUARDANDO SALIDAS")
log("-" * 78)

cols_cel = ["pp04d_cod", "pp04d_ciuo", "prob_base", "prob_sd_cl", "prob_lo_cl", "prob_hi_cl",
            "ancho_ic_cl", "prob_sd_agl", "ancho_ic_agl", "prob_sd_pers", "ancho_ic_pers",
            "prob_sd_split", "prob_sd_split_n_part",
            "n_rep_cl", "n_rep_agl", "n_rep_pers", "n_rep_cno", "prop_nonzero_cl",
            "aioe_all", "c_aioe", "n_obs", "poblacion", "retencion", "confiable"]
arch_cel = celdas[cols_cel].sort_values(["pp04d_cod", "pp04d_ciuo"])
arch_cno = cno_out[["pp04d_cod", "descripcion", "calificacion", "n_obs", "poblacion", "retencion",
                    "confiable", "n_ciuo_distintos", "c_aioe_final", "c_aioe_sd_cl",
                    "c_aioe_lo_cl", "c_aioe_hi_cl", "ancho_ic_caioe_cl",
                    "aioe_final", "aioe_sd_cl", "aioe_lo_cl", "aioe_hi_cl",
                    "theta_final", "theta_sd_cl", "theta_lo_cl", "theta_hi_cl",
                    "retencion_sd_cl", "n_rep_cl", "prop_rep_confiable", "n_obs_sd_boot",
                    "c_aioe_sd_agl", "c_aioe_sd_pers", "c_aioe_var_cl",
                    "var_interna_caioe"]].sort_values("pp04d_cod")

atenu = pd.DataFrame([
    {"componente": "var_entre_CNO_senal", "valor": var_entre,
     "nota": "varianza del C-AIOE entre codigos CNO, ponderada por empleo"},
    {"componente": "var_dentro_CNO_heterogeneidad_CIUO", "valor": var_dentro,
     "nota": "lo que se pierde al colapsar CIUO a promedio de CNO (Parte 3.3 del notebook)"},
    {"componente": "var_bootstrap_error_muestreo", "valor": var_boot,
     "nota": "varianza de estimacion del crosswalk (R1, bootstrap por hogar)"},
    {"componente": "var_total", "valor": var_total, "nota": "var_entre + var_dentro"},
    {"componente": "lambda_bootstrap", "valor": lam_boot,
     "nota": "confiabilidad por error de muestreo unicamente"},
    {"componente": "lambda_mapping", "valor": lam_mapping,
     "nota": "confiabilidad por coarsening CNO (1 - 22,97 %)"},
    {"componente": "lambda_total", "valor": lam_total, "nota": "las dos fuentes juntas"},
    {"componente": "atenuacion_coef_mapping", "valor": 1 / lam_mapping,
     "nota": "1/lambda: cuanto se comprime el coeficiente"},
    {"componente": "n_adicional_mapping", "valor": 1 / lam_mapping ** 2,
     "nota": "1/lambda^2: muestra adicional si se corrige la atenuacion"},
    {"componente": "atenuacion_coef_bootstrap", "valor": 1 / lam_boot,
     "nota": "1/lambda del error de muestreo del crosswalk"},
    {"componente": "var_dif_mitades_sobre_4", "valor": dif_mitades_var,
     "nota": "chequeo independiente del error muestral (split-half)"},
    {"componente": "confiabilidad_spearman_brown", "valor": sb_rel,
     "nota": "confiabilidad por mitades, sin ponderar por empleo"},
    {"componente": "confiabilidad_spearman_brown_ponderada", "valor": sb_rel_pond,
     "nota": "confiabilidad por mitades, ponderada por empleo"},
    {"componente": "lambda_bootstrap_sin_ponderar", "valor": lam_boot_eq,
     "nota": "lambda del bootstrap con cada codigo pesando igual"},
    {"componente": "lambda_mapping_sin_ponderar", "valor": lam_mapping_eq,
     "nota": "lambda del coarsening con cada codigo pesando igual"},
])

filas_dist = []
for etq, ancho_col in [("conglomerado", "ancho_ic_cl"), ("estratificado", "ancho_ic_agl"),
                       ("persona_iid", "ancho_ic_pers")]:
    s = celdas[ancho_col].dropna()
    filas_dist.append({"rutina": etq, "celdas": len(s), "ancho_medio": s.mean(),
                       "ancho_mediano": s.median(), "ancho_p90": s.quantile(.90),
                       "ancho_max": s.max()})
dist_anchos = pd.DataFrame(filas_dist)

resumen = {
    "ticket": "VID-13",
    "semilla": SEMILLA,
    "replicas": {"conglomerado_hogar": B_CONGLOMERADO, "estratificado_aglomerado": B_ESTRATIFICADO,
                 "persona_iid": B_PERSONA, "particiones_mitades": N_PARTICIONES},
    "entorno": "pandas 3.0.5 / numpy 2.4.6 / scipy 1.17.1 / pyreadstat 1.3.4",
    "universo": {"ocupados_2015T2_con_CNO_y_CIUO": int(len(ocv)),
                 "hogares_cluster": int(n_cl), "aglomerados": int(len(grupos_agl)),
                 "cnos_observados": int(n_cno), "ciuos_observados": int(n_ciuo),
                 "celdas_matriz_base": int(n_cel), "codigos_validados": int(len(cw_nb)),
                 "codigos_confiables": int(cw_nb.confiable.sum())},
    "celdas": {
        "ancho_ic_medio_conglomerado": float(celdas.ancho_ic_cl.mean()),
        "ancho_ic_mediano_conglomerado": float(celdas.ancho_ic_cl.median()),
        "ancho_ic_p90_conglomerado": float(celdas.ancho_ic_cl.quantile(.90)),
        "ancho_ic_medio_solo_confiable": float(celdas.loc[celdas.confiable, "ancho_ic_cl"].mean()),
        "ancho_ic_medio_no_confiable": float(celdas.loc[~celdas.confiable, "ancho_ic_cl"].mean()),
        "ancho_ic_medio_celdas_p_mayor_20pct": float(celdas.loc[celdas.prob_base > 0.20, "ancho_ic_cl"].mean()),
        "sd_media_conglomerado": float(celdas.prob_sd_cl.mean()),
        "sd_media_estratificado": float(celdas.prob_sd_agl.mean()),
        "sd_media_iid": float(celdas.prob_sd_pers.mean()),
        "celdas_en_todas_las_replicas": int((celdas.n_rep_cl == B_CONGLOMERADO).sum()),
        "celdas_que_aparecen_por_remuestreo": int(nuevas.sum()),
        "masa_media_en_celdas_que_aparecen": float(masa_nuevas),
        "razon_mediana_kish": float(np.median(razon)),
        "razon_mediana_split_half_celda": float(_razon_celda.median()),
    },
    "cno": {
        "ancho_ic_medio_caioe": float(cno_out.ancho_ic_caioe_cl.mean()),
        "ancho_ic_mediano_caioe": float(cno_out.ancho_ic_caioe_cl.median()),
        "ancho_ic_p90_caioe": float(cno_out.ancho_ic_caioe_cl.quantile(.90)),
        "ancho_ic_max_caioe": float(cno_out.ancho_ic_caioe_cl.max()),
        "ancho_ic_medio_caioe_confiable": float(cno_out.loc[cno_out.confiable, "ancho_ic_caioe_cl"].mean()),
        "ancho_ic_medio_caioe_no_confiable": float(cno_out.loc[~cno_out.confiable, "ancho_ic_caioe_cl"].mean()),
        "ancho_ic_medio_caioe_multi_destino": float(cno_out.loc[multi, "ancho_ic_caioe_cl"].mean()),
        "ancho_ic_medio_aioe": float(cno_out.ancho_ic_aioe_cl.mean()),
        "ancho_ic_medio_theta": float(cno_out.ancho_ic_theta_cl.mean()),
        "sd_media_caioe": float(cno_out.c_aioe_sd_cl.mean()),
        "sd_mediana_caioe": float(cno_out.c_aioe_sd_cl.median()),
        "sd_p90_caioe": float(cno_out.c_aioe_sd_cl.quantile(.90)),
        "sd_max_caioe": float(cno_out.c_aioe_sd_cl.max()),
        "codigo_sd_max": str(cno_out.loc[cno_out.c_aioe_sd_cl.idxmax(), "pp04d_cod"]),
        "sd_media_aioe": float(cno_out.aioe_sd_cl.mean()),
        "sd_media_theta": float(cno_out.theta_sd_cl.mean()),
        "codigos_sd_cero_o_casi": int((cno_out.c_aioe_sd_cl < 1e-12).sum()),
        "codigos_con_sd_menor_005": int((cno_out.c_aioe_sd_cl < 0.05).sum()),
        "prop_rep_confiable_media": float(cno_out.prop_rep_confiable.mean()),
        "codigos_que_siempre_siguen_confiables": int((cno_out.prop_rep_confiable > 0.999).sum()),
        "codigos_confiables_base": int(cno_out.confiable.sum()),
    },
    "atenuacion": {
        "var_entre": var_entre, "var_dentro": var_dentro, "var_bootstrap": var_boot,
        "var_total": var_total, "pct_var_dentro": 100 * var_dentro / var_total,
        "pct_var_bootstrap": 100 * var_boot / var_total,
        "pct_var_bootstrap_sobre_total_conjunto": 100 * var_boot / var_todo,
        "lambda_bootstrap": lam_boot, "lambda_mapping": lam_mapping, "lambda_total": lam_total,
        "atenuacion_coef_bootstrap": 1 / lam_boot, "atenuacion_coef_mapping": 1 / lam_mapping,
        "n_adicional_mapping": 1 / lam_mapping ** 2,
        "var_dif_mitades_sobre_4": dif_mitades_var,
        "razon_split_half_bootstrap": dif_mitades_var / var_boot,
        "confiabilidad_spearman_brown": sb_rel,
        "confiabilidad_spearman_brown_ponderada": sb_rel_pond,
        "corr_mitades_media_caioe": rho_bar,
        "corr_mitades_media_caioe_ponderada": rho_bar_pond,
        "corr_mitades_media_aioe": rho_aioe,
        "var_entre_sin_ponderar": var_entre_eq,
        "mean_var_bootstrap_sin_ponderar": mean_var_boot_eq,
        "lambda_bootstrap_sin_ponderar": lam_boot_eq,
        "lambda_mapping_sin_ponderar": lam_mapping_eq,
    },
    "efecto_diseno": {
        "razon_ancho_iid_sobre_conglomerado": float(celdas.ancho_ic_pers.mean() / celdas.ancho_ic_cl.mean()),
        "razon_sd_iid_sobre_conglomerado": float(celdas.prob_sd_pers.mean() / celdas.prob_sd_cl.mean()),
        "razon_sd_estratificado_sobre_conglomerado": float(celdas.prob_sd_agl.mean() / celdas.prob_sd_cl.mean()),
        "personas_ocupadas_por_hogar": float(len(ocv) / n_cl),
    },
    "shares": shares_out.round(4).to_dict(orient="records"),
    "tiempo_total_s": round(time.time() - t_inicio, 1),
}

for destino in DESTINOS:
    try:
        destino.mkdir(parents=True, exist_ok=True)
        arch_cel.to_csv(destino / "bootstrap_matriz_CNO_CIUO_IC.csv", index=False, sep=";", decimal=",")
        arch_cno.to_csv(destino / "bootstrap_caioe_IC_por_CNO.csv", index=False, sep=";", decimal=",")
        atenu.to_csv(destino / "bootstrap_atenuacion_VID13.csv", index=False, sep=";", decimal=",")
        shares_out.to_csv(destino / "bootstrap_shares_distribucion_IC.csv", index=False, sep=";", decimal=",")
        split.to_csv(destino / "bootstrap_split_half.csv", index=False, sep=";", decimal=",")
        dist_anchos.to_csv(destino / "bootstrap_anchos_IC_por_rutina.csv", index=False, sep=";", decimal=",")
        with open(destino / "bootstrap_resumen_VID13.json", "w", encoding="utf-8") as f:
            json.dump(resumen, f, indent=2, ensure_ascii=False)
        with open(destino / "bootstrap_log_VID13.txt", "w", encoding="utf-8") as f:
            f.write("\n".join(LOG))
        log(f"[OK] {destino}")
    except Exception as e:
        log(f"[FALLO] {destino}: {e}")

log(f"\nTiempo total: {time.time()-t_inicio:.1f} s")
