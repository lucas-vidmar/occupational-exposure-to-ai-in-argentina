# -*- coding: utf-8 -*-
"""
VID-68 / 03bis - Incertidumbre de la matriz de DOS ondas (universo validado de 443 codigos)
y descomposicion de varianza / factores de atenuacion comparables con los de la matriz de
UNA onda (etapa 03 del pipeline, ticket VID-13).

Que hace
--------
Replica la maquinaria de estimacion y de bootstrap de VID-13 / VID-36 sobre los microdatos de
2015 (T1 + T2 enlazados, cluster = hogar), con el MISMO diseno de remuestreo:
  R1  bootstrap por conglomerados (hogar), B = 2000
  R4  particion en dos mitades por hogar, 200 particiones (Spearman-Brown)
  semilla 20260913 (la de VID-13; VID-36 uso 20260914)

y descompone la varianza del C-AIOE entre codigos CNO en tres terminos:
  senal            varianza entre codigos CNO del c_aioe_final (ponderada por empleo)
  heterogeneidad   E[var dentro del CNO] al colapsar CIUO a promedio de CNO (determinista)
  muestreo         E[var bootstrap por hogar del c_aioe] (muestral, se reduce como 1/n)

El termino de heterogeneidad y el de muestreo se calculan con las mismas definiciones del
notebook y de VID-13, sobre dos universos:
  una onda : crosswalk del notebook (2015 T2, 394 codigos)
  dos ondas: crosswalk preparado por VID-68 (2015 T1 + T2, universo validado, 443 codigos)

Uso:
  /home/lucas/tesis-agentes/.venv/bin/python 03bis_bootstrap_dos_ondas.py [B] [N_PARTICIONES]
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import warnings

import numpy as np
import pandas as pd
import pyreadstat
from scipy.sparse import csr_matrix

warnings.filterwarnings("ignore", message="Degrees of freedom")

SEMILLA = 20260913
B_CONGLOMERADO = 2000
N_PARTICIONES = 200
UMBRAL_RETENCION = 0.80
N_OBS_MIN = 10
CIUO_SIN_INDICE = ["0110", "0210", "0310"]

if len(sys.argv) > 1:
    B_CONGLOMERADO = int(sys.argv[1])
if len(sys.argv) > 2:
    N_PARTICIONES = int(sys.argv[2])

RAIZ = Path("/home/lucas/tesis-agentes")
VID36 = RAIZ / "VID-36"
VID68 = RAIZ / "VID-68"
COPIA = RAIZ / "copia" / "eph"
DESTINO = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis/avances/VID-68/bootstrap_dos_ondas")
DESTINO.mkdir(parents=True, exist_ok=True)

RUTA_PIZZINELLI = COPIA / "indices_pizzinelli/AIOE_CAIOE_theta_for_sharing.xlsx"
ONDAS = {
    "2015_T1": (VID36 / "data/eph_ciuo_115.dta", VID36 / "data/t115/Individual_t115.sav"),
    "2015_T2": (COPIA / "ondas/2015_T2/eph_ciuo_215.dta", COPIA / "ondas/2015_T2/Individual_t215.sav"),
}
CW_UNA = COPIA / "salidas/crosswalk_CNO_a_AIOE_validado.csv"
CW_DOS = VID68 / "insumos_dos_ondas/crosswalk_CNO_a_AIOE_validado.csv"

LOG = []


def log(*a):
    txt = " ".join(str(x) for x in a)
    print(txt, flush=True)
    LOG.append(txt)


def pct(v):
    return f"{100 * v:.2f} %"


t_inicio = time.time()
log("=" * 84)
log("VID-68 / 03bis - Incertidumbre de la matriz de dos ondas (universo validado de 443 codigos)")
log(f"Semilla {SEMILLA} | B conglomerado (hogar) {B_CONGLOMERADO} | particiones {N_PARTICIONES}")
log("=" * 84)

# ---------------------------------------------------------------------------
# 1. Microdatos de las dos ondas de 2015
# ---------------------------------------------------------------------------
piezas = {}
for n, (rci, riv) in ONDAS.items():
    c = pd.read_stata(rci, convert_categoricals=False)
    i, _ = pyreadstat.read_sav(str(riv), apply_value_formats=False)
    c["CODUSU"] = c["CODUSU"].str.strip()
    i["CODUSU"] = i["CODUSU"].astype(str).str.strip()
    k = ["CODUSU", "nro_hogar", "componente", "ano4", "trimestre"]
    m = c.merge(i[k + ["pp04d_cod", "pondera", "estado"]], on=k, how="left",
                suffixes=("_ciuo", "_indiv"), indicator=True)
    assert set(m["_merge"].unique()) == {"both"}, f"[{n}] merge no 1 a 1"
    o = m[m["estado_indiv"] == 1].copy()
    o = o[(o["pp04d_ciuo"].str.strip() != "") & (o["pp04d_ciuo"] != "9999")].copy()
    o["pp04d_cod"] = o["pp04d_cod"].astype(str).str.strip().str.zfill(5)
    piezas[n] = o
    log(f"[{n}] ocupados utilizables {len(o):,} | hogares {o.CODUSU.nunique():,} | "
        f"CNO {o.pp04d_cod.nunique()} | CIUO {o.pp04d_ciuo.nunique()}")

piz = pd.read_excel(RUTA_PIZZINELLI, sheet_name="data_ISCO08")
piz["isco08_str"] = piz["isco08"].astype(str).str.zfill(4)
piz = piz[["isco08_str", "aioe_all", "complementarity_theta", "c_aioe"]]
con_indice = set(piz.loc[piz["aioe_all"].notna(), "isco08_str"]) - set(CIUO_SIN_INDICE)
SCORES = piz.set_index("isco08_str")[["aioe_all", "complementarity_theta", "c_aioe"]]
log(f"Pizzinelli: {len(piz)} ocupaciones CIUO-08 | con indice utilizable {len(con_indice)}")


# ---------------------------------------------------------------------------
# 2. Maquinaria de estimacion (identica a la del notebook / VID-13 / VID-36)
# ---------------------------------------------------------------------------
class Version:
    def __init__(self, nombre, ondas):
        self.nombre = nombre
        df = pd.concat([piezas[n] for n in ondas], ignore_index=True)
        self.df = df
        self.cnos = np.sort(df["pp04d_cod"].unique())
        self.ciuos = np.sort(df["pp04d_ciuo"].unique())
        self.map_cno = {c: i for i, c in enumerate(self.cnos)}
        self.map_ciuo = {c: i for i, c in enumerate(self.ciuos)}
        self.n_cno, self.n_ciuo = len(self.cnos), len(self.ciuos)
        i_cno = df["pp04d_cod"].map(self.map_cno).to_numpy()
        i_ciuo = df["pp04d_ciuo"].map(self.map_ciuo).to_numpy()
        self.peso = df["pondera"].to_numpy(float)
        self.celda = i_cno * self.n_ciuo + i_ciuo
        claves = df["CODUSU"].to_numpy()
        self.clusters = np.sort(pd.unique(claves))
        self.map_cl = {c: i for i, c in enumerate(self.clusters)}
        i_cl = pd.Series(claves).map(self.map_cl).to_numpy()
        self.n_cl = len(self.clusters)
        self.A_cl = csr_matrix((self.peso, (self.celda, i_cl)),
                              shape=(self.n_cno * self.n_ciuo, self.n_cl))
        self.A_cl_n = csr_matrix((np.ones(len(df)), (self.celda, i_cl)),
                                shape=(self.n_cno * self.n_ciuo, self.n_cl))
        self.col_indice = np.array([j for j, c in enumerate(self.ciuos) if c in con_indice])
        S = SCORES.loc[self.ciuos[self.col_indice]].to_numpy(float)
        assert not np.isnan(S).any()
        self.S = S
        self.Pfin, self.ret = self.una_replica(self.A_cl @ np.ones(self.n_cl))
        self.emp = df.groupby("pp04d_cod")["pondera"].sum().reindex(self.cnos).fillna(0.0).to_numpy(float)

    def una_replica(self, w_celda):
        W = w_celda.reshape(self.n_cno, self.n_ciuo)
        tot = W.sum(axis=1)
        P = np.divide(W, tot[:, None], out=np.zeros_like(W), where=tot[:, None] > 0)
        Wi = P[:, self.col_indice]
        ret = Wi.sum(axis=1)
        Pfin = np.divide(Wi, ret[:, None], out=np.zeros_like(Wi), where=ret[:, None] > 0)
        return Pfin, ret

    def bootstrap(self, B, semilla, ii=None, jj=None):
        rng = np.random.default_rng(semilla)
        sc = np.empty((B, self.n_cno, 3))
        rets = np.empty((B, self.n_cno))
        Pc = np.empty((B, len(ii))) if ii is not None else None
        u = np.full(self.n_cl, 1.0 / self.n_cl)
        for b in range(B):
            m = rng.multinomial(self.n_cl, u)
            Pfin, ret = self.una_replica(self.A_cl @ m)
            sc[b] = Pfin @ self.S
            rets[b] = ret
            if Pc is not None:
                Pc[b] = Pfin[ii, jj]
        return {"sc": sc, "ret": rets, "P": Pc}

    def split_half(self, N, semilla, mask_cno):
        """Devuelve correlacion entre mitades y los scores C-AIOE de cada mitad por codigo."""
        rng = np.random.default_rng(semilla)
        corr = np.full(N, np.nan)
        dif_prob = np.full(N, np.nan)
        sa_all = np.full((N, self.n_cno), np.nan)
        sb_all = np.full((N, self.n_cno), np.nan)
        for k in range(N):
            perm = rng.permutation(self.n_cl)
            ma = np.zeros(self.n_cl); ma[perm[: self.n_cl // 2]] = 1.0
            mb = np.zeros(self.n_cl); mb[perm[self.n_cl // 2:]] = 1.0
            Pa, ra = self.una_replica(self.A_cl @ ma)
            Pb, rb = self.una_replica(self.A_cl @ mb)
            sa, sb = Pa @ self.S, Pb @ self.S
            sa[ra == 0] = np.nan   # CNO sin masa valida en la mitad: indefinido, no cero
            sb[rb == 0] = np.nan
            ok = (ra > 0) & (rb > 0) & mask_cno
            if ok.sum() > 2:
                corr[k] = np.corrcoef(sa[ok, 2], sb[ok, 2])[0, 1]
            sa_all[k], sb_all[k] = sa[:, 2], sb[:, 2]
            ambos = (self.Pfin > 0) & ok[:, None]
            if ambos.any():
                dif_prob[k] = np.abs(Pa - Pb)[ambos].mean()
        return corr, dif_prob, sa_all, sb_all


# ---------------------------------------------------------------------------
# 3. Corridas: una onda (control) y dos ondas (especificacion principal)
# ---------------------------------------------------------------------------
def leer_crosswalk(ruta):
    cw = pd.read_csv(ruta, sep=";", decimal=",", dtype={"pp04d_cod": str})
    cw["pp04d_cod"] = cw.pp04d_cod.str.zfill(5)
    return cw


ESPECS = [
    ("una_onda", "2015_T2 (matriz publicada del notebook)", ["2015_T2"], CW_UNA),
    ("dos_ondas", "2015_T1 + T2 (universo validado de dos ondas)", ["2015_T1", "2015_T2"], CW_DOS),
]

resultados = {}
gen = np.random.default_rng(SEMILLA)
for etq, descripcion, ondas, ruta_cw in ESPECS:
    log("\n" + "-" * 84)
    log(f"[{etq}] {descripcion}")
    log("-" * 84)
    v = Version(etq, ondas)
    cw = leer_crosswalk(ruta_cw)
    validos = set(cw.pp04d_cod)
    v_row = np.array([c in validos for c in v.cnos])
    cw = cw[cw.pp04d_cod.isin(set(v.cnos) & validos)].copy()
    log(f"[{etq}] microdatos: casos {len(v.df):,} | hogares(clusters) {v.n_cl:,} | "
        f"CNO {v.n_cno} | CIUO {v.n_ciuo}")
    log(f"[{etq}] universo del crosswalk: {len(cw)} codigos "
        f"({int(cw.confiable.sum())} confiables)")

    # control: la matriz base de esta maquinaria tiene que coincidir con el crosswalk
    idx = {c: i for i, c in enumerate(v.cnos)}
    fila = np.array([idx[c] for c in cw.pp04d_cod])
    caioe_base = (v.Pfin @ v.S[:, 2])[fila]
    dif_caioe = float(np.abs(caioe_base - cw.c_aioe_final.to_numpy()).max())
    log(f"[{etq}] control de la matriz base: max |C-AIOE propio - c_aioe_final del crosswalk| "
        f"= {dif_caioe:.2e}")
    assert dif_caioe < 1e-9, f"[{etq}] la matriz base no coincide con el crosswalk"

    # celdas del universo a monitorear (probabilidad base > 0)
    fila_de = {c: i for i, c in enumerate(v.cnos)}
    mask_u = np.zeros(v.n_cno, dtype=bool)
    for c in cw.pp04d_cod:
        mask_u[fila_de[c]] = True
    Pfin_u = v.Pfin
    ii_u, jj_u = np.where((Pfin_u > 0) & mask_u[:, None])

    # R1 bootstrap por hogar
    t0 = time.time()
    r = v.bootstrap(B_CONGLOMERADO, gen.integers(2**32), ii_u, jj_u)
    log(f"[{etq}] R1 bootstrap por hogar, B = {B_CONGLOMERADO}: listo en {time.time()-t0:.1f} s")
    sc, ret = r["sc"], r["ret"]
    sd_caioe = np.full(v.n_cno, np.nan)
    ancho_caioe = np.full(v.n_cno, np.nan)
    for i in range(v.n_cno):
        ok = ret[:, i] > 0
        if ok.sum() > 1:
            x = sc[ok, i, 2]
            lo, hi = np.percentile(x, [2.5, 97.5])
            sd_caioe[i], ancho_caioe[i] = x.std(ddof=1), hi - lo

    # R4 particion en dos mitades
    t0 = time.time()
    mask = np.zeros(v.n_cno, dtype=bool); mask[v_row] = True
    corr, dif_prob, sa_all, sb_all = v.split_half(N_PARTICIONES, gen.integers(2**32), mask)
    rho = float(np.nanmean(corr))
    sb_rel = 2 * rho / (1 + rho)
    log(f"[{etq}] R4 particion en dos mitades, N = {N_PARTICIONES}: listo en "
        f"{time.time()-t0:.1f} s")
    log(f"[{etq}] corr entre mitades {rho:.4f} -> Spearman-Brown {sb_rel:.4f} | "
        f"diferencia absoluta media de probabilidad {float(np.nanmean(dif_prob)):.4f}")

    # artefacto del bootstrap por celda CNO x CIUO del universo
    Pc = r["P"]
    celdas = pd.DataFrame({
        "pp04d_cod": v.cnos[ii_u],
        "pp04d_ciuo": v.ciuos[v.col_indice[jj_u]],
        "prob_base": Pfin_u[ii_u, jj_u],
        "prob_sd_boot": Pc.std(axis=0, ddof=1),
    })
    celdas["prob_lo_boot"] = np.percentile(Pc, 2.5, axis=0)
    celdas["prob_hi_boot"] = np.percentile(Pc, 97.5, axis=0)
    celdas["ancho_ic_prob"] = celdas.prob_hi_boot - celdas.prob_lo_boot
    celdas.sort_values(["pp04d_cod", "pp04d_ciuo"]).to_csv(
        DESTINO / f"bootstrap_dos_ondas_celdas_{etq}.csv", index=False, sep=";", decimal=",",
        encoding="utf-8")
    log(f"[{etq}] celdas monitoreadas {len(celdas):,} | ancho IC medio "
        f"{celdas.ancho_ic_prob.mean():.4f} | mediano {celdas.ancho_ic_prob.median():.4f}")

    # --- descomposicion de varianza -----------------------------------------
    code = v.cnos[fila]
    caioe = cw.c_aioe_final.to_numpy(float)
    var_int = cw.var_interna_caioe.to_numpy(float)
    pob = cw.poblacion.to_numpy(float)
    sd_b = sd_caioe[fila]
    w = pob / pob.sum()
    media_w = float((w * caioe).sum())
    var_entre = float((w * (caioe - media_w) ** 2).sum())
    var_dentro = float((w * var_int).sum())
    var_boot = float((w * np.nan_to_num(sd_b) ** 2).sum())
    var_total = var_entre + var_dentro
    var_todo = var_total + var_boot
    lam_boot = var_entre / (var_entre + var_boot)
    lam_mapping = var_entre / var_total
    lam_total = var_entre / var_todo

    # verificacion independiente: var de (c_aioe_A - c_aioe_B)/2 por codigo, ponderada
    dif = sa_all[:, fila] - sb_all[:, fila]
    with np.errstate(invalid="ignore"):
        var_cno = np.nanvar(dif, axis=0, ddof=0)
    ok = np.isfinite(var_cno)
    dif_mitades_var = float((w[ok] * var_cno[ok]).sum() / 4.0)

    univ = cw.pp04d_cod.to_numpy()
    datos = pd.DataFrame({
        "pp04d_cod": univ, "c_aioe_final": caioe, "var_interna_caioe": var_int,
        "poblacion": pob, "n_obs": cw.n_obs.to_numpy(), "retencion": cw.retencion.to_numpy(),
        "confiable": cw.confiable.to_numpy(),
        "c_aioe_sd_boot": sd_b, "c_aioe_var_boot": np.nan_to_num(sd_b) ** 2,
        "c_aioe_ancho_ic_boot": ancho_caioe[fila], "n_destinos": cw.n_ciuo_distintos.to_numpy(),
    }).sort_values("pp04d_cod")

    log(f"[{etq}] var_entre (senal)          {var_entre:.7f}   ({pct(var_entre/var_total)} de "
        f"entre+dentro)")
    log(f"[{etq}] var_dentro (heterogeneidad) {var_dentro:.7f}   ({pct(var_dentro/var_total)})")
    log(f"[{etq}] var_boot (muestreo)         {var_boot:.9f}   ({pct(var_boot/var_total)} de "
        f"entre+dentro)")
    log(f"[{etq}] var_total entre+dentro {var_total:.7f} | var_todo {var_todo:.7f}")
    log(f"[{etq}] lambda_mapping {lam_mapping:.7f} (1/lambda {1/lam_mapping:.7f}) | "
        f"lambda_bootstrap {lam_boot:.7f} (1/lambda {1/lam_boot:.7f}) | "
        f"lambda_total {lam_total:.7f} (1/lambda {1/lam_total:.7f})")
    log(f"[{etq}] verificacion split-half: var de (A-B)/2 = {dif_mitades_var:.9f} vs "
        f"var_boot {var_boot:.9f} (razon {dif_mitades_var/var_boot:.3f})")

    resultados[etq] = {
        "etiqueta": etq, "descripcion": descripcion,
        "crosswalk": str(ruta_cw), "ondas": ondas,
        "casos": int(len(v.df)), "hogares": int(v.n_cl), "cnos_microdatos": int(v.n_cno),
        "codigos_universo": int(len(cw)), "confiables": int(cw.confiable.sum()),
        "control_max_dif_c_aioe": dif_caioe,
        "var_entre": var_entre, "var_dentro": var_dentro, "var_bootstrap": var_boot,
        "var_total_entre_dentro": var_total, "var_todo": var_todo,
        "pct_dentro": 100 * var_dentro / var_total, "pct_boot": 100 * var_boot / var_total,
        "lambda_mapping": lam_mapping, "lambda_bootstrap": lam_boot, "lambda_total": lam_total,
        "atenuacion_coef_mapping": 1 / lam_mapping, "atenuacion_coef_bootstrap": 1 / lam_boot,
        "atenuacion_coef_total": 1 / lam_total,
        "n_adicional_mapping": 1 / lam_mapping ** 2, "n_adicional_total": 1 / lam_total ** 2,
        "corr_mitades": rho, "spearman_brown": sb_rel,
        "dif_prob_mitades": float(np.nanmean(dif_prob)),
        "var_dif_mitades_sobre_4": dif_mitades_var,
        "sd_c_aioe_media": float(np.nanmean(sd_b)), "sd_c_aioe_mediana": float(np.nanmedian(sd_b)),
        "ancho_c_aioe_medio": float(np.nanmean(ancho_caioe[fila])),
        "celdas": int(len(ii_u)),
        "ancho_ic_prob_medio": float(celdas.ancho_ic_prob.mean()),
    }

    datos.to_csv(DESTINO / f"bootstrap_dos_ondas_cno_{etq}.csv", index=False, sep=";",
                 decimal=",", encoding="utf-8")

    np.save(Path("/home/lucas/temp") / f"_replicas_c_aioe_{etq}.npy", sc[:, fila, 2])

log("\n" + "=" * 84)
log("TABLA COMPARATIVA (una onda vs dos ondas), misma descomposicion y mismo diseno")
log("=" * 84)
u, d = resultados["una_onda"], resultados["dos_ondas"]
log(f"{'termino':32s} {'una onda':>16s} {'dos ondas':>16s}")
log("-" * 84)
for k in ["var_entre", "var_dentro", "var_bootstrap", "var_total_entre_dentro", "var_todo",
          "lambda_mapping", "lambda_bootstrap", "lambda_total",
          "atenuacion_coef_mapping", "atenuacion_coef_bootstrap", "atenuacion_coef_total",
          "corr_mitades", "spearman_brown", "var_dif_mitades_sobre_4"]:
    log(f"{k:32s} {u[k]:16.7f} {d[k]:16.7f}")

# ---------------------------------------------------------------------------
# 3b. Verificacion contra el bootstrap de VID-36 (semilla 20260914, 487 codigos)
# ---------------------------------------------------------------------------
ver36 = {}
ruta36 = VID36 / "salidas/bootstrap_cno_por_version.csv"
if ruta36.is_file():
    v36 = pd.read_csv(ruta36, sep=";", decimal=",", dtype={"pp04d_cod": str})
    v36["pp04d_cod"] = v36.pp04d_cod.str.zfill(5)
    a36 = v36[v36.version == "2015_ambas"].copy()
    w36 = a36.empleo / a36.empleo.sum()
    mu36 = float((w36 * a36.c_aioe).sum())
    ve36 = float((w36 * (a36.c_aioe - mu36) ** 2).sum())
    vb36 = float((w36 * a36.sd_c_aioe.fillna(0) ** 2).sum())
    u443 = set(pd.read_csv(VID68 / "insumos_dos_ondas/universo_443.csv", sep=";",
                           dtype={"pp04d_cod": str}).pp04d_cod.str.zfill(5))
    b36 = a36[a36.pp04d_cod.isin(u443)].copy()
    wb = b36.empleo / b36.empleo.sum()
    mub = float((wb * b36.c_aioe).sum())
    veb = float((wb * (b36.c_aioe - mub) ** 2).sum())
    vbb = float((wb * b36.sd_c_aioe.fillna(0) ** 2).sum())
    ver36 = {"semilla": 20260914, "n_codigos_todos": int(len(a36)),
             "n_codigos_443": int(len(b36)),
             "var_entre_declarado": 0.26838932278450944, "var_entre_reproducido": ve36,
             "var_bootstrap_declarado": 0.0015743855340180019, "var_bootstrap_reproducido": vb36,
             "var_entre_443_reproducido": veb, "var_bootstrap_443_reproducido": vbb,
             "lambda_bootstrap_443_reproducido": veb / (veb + vbb),
             "tiene_var_dentro": bool("var_interna_caioe" in v36.columns),
             "tiene_lambda_mapping": False}
    log("\n" + "-" * 84)
    log("VERIFICACION: terminos de dos ondas que ya estaban en el bootstrap de VID-36")
    log("-" * 84)
    log(f"  VID-36 (semilla 20260914) declara para 2015_ambas var_entre "
        f"{ver36['var_entre_declarado']:.9f} | var_bootstrap "
        f"{ver36['var_bootstrap_declarado']:.9f} sobre {len(a36)} codigos")
    log(f"  reproducidos desde bootstrap_cno_por_version.csv: {ve36:.9f} | {vb36:.9f}")
    log(f"  mismos terminos restringidos a 443 (pesos de empleo): {veb:.9f} | {vbb:.9f} "
        f"(lambda {veb/(veb+vbb):.7f})")
    log("  VID-36 NO tiene el termino de heterogeneidad (var_interna_caioe) ni lambda_mapping "
        "ni el factor de atenuacion por coarsening")

# ---------------------------------------------------------------------------
# 4. Productos
# ---------------------------------------------------------------------------
filas = []
for termino, clave_var, clave_lam, naturaleza, nota in [
    ("senal_entre_codigos_CNO", "var_entre", None, "senal",
     "varianza del C-AIOE entre codigos CNO, ponderada por empleo"),
    ("heterogeneidad_dentro_CNO", "var_dentro", "lambda_mapping", "determinista",
     "E[var del AIOE dentro del CNO] al colapsar CIUO a promedio de CNO; NO se reduce juntando datos"),
    ("error_muestreo_probabilidades", "var_bootstrap", "lambda_bootstrap", "muestral",
     "E[var bootstrap por hogar del C-AIOE]; se reduce como 1/n"),
    ("total_entre_mas_dentro", "var_total_entre_dentro", "lambda_mapping", "mixto",
     "senal + heterogeneidad"),
    ("total_con_muestreo", "var_todo", "lambda_total", "mixto",
     "senal + heterogeneidad + muestreo"),
]:
    fu, fd = u[clave_var], d[clave_var]
    filas.append({
        "termino": termino,
        "varianza_una_onda": fu,
        "participacion_una_onda_pct": 100 * fu / u["var_total_entre_dentro"],
        "varianza_dos_ondas": fd,
        "participacion_dos_ondas_pct": 100 * fd / d["var_total_entre_dentro"],
        "delta_varianza": fd - fu,
        "delta_pct_relativo": 100 * (fd - fu) / fu,
        "lambda_una_onda": u[clave_lam] if clave_lam else np.nan,
        "lambda_dos_ondas": d[clave_lam] if clave_lam else np.nan,
        "factor_1_sobre_lambda_una_onda": (1 / u[clave_lam]) if clave_lam else np.nan,
        "factor_1_sobre_lambda_dos_ondas": (1 / d[clave_lam]) if clave_lam else np.nan,
        "naturaleza": naturaleza, "nota": nota,
    })
tabla = pd.DataFrame(filas)
tabla.to_csv(DESTINO / "tabla_3_11_comparacion_una_vs_dos_ondas.csv", index=False, sep=";",
             decimal=",", encoding="utf-8")

atenu = pd.DataFrame([
    {"componente": "var_entre_CNO_senal", "valor": d["var_entre"],
     "nota": "varianza del C-AIOE entre codigos CNO del universo validado, ponderada por empleo"},
    {"componente": "var_dentro_CNO_heterogeneidad_CIUO", "valor": d["var_dentro"],
     "nota": "lo que se pierde al colapsar CIUO a promedio de CNO (determinista)"},
    {"componente": "var_bootstrap_error_muestreo", "valor": d["var_bootstrap"],
     "nota": "varianza de estimacion del crosswalk de dos ondas (R1, bootstrap por hogar)"},
    {"componente": "var_total", "valor": d["var_total_entre_dentro"], "nota": "var_entre + var_dentro"},
    {"componente": "var_todo", "valor": d["var_todo"], "nota": "var_total + var_bootstrap"},
    {"componente": "lambda_bootstrap", "valor": d["lambda_bootstrap"],
     "nota": "confiabilidad por error de muestreo unicamente"},
    {"componente": "lambda_mapping", "valor": d["lambda_mapping"],
     "nota": "confiabilidad por coarsening CNO"},
    {"componente": "lambda_total", "valor": d["lambda_total"], "nota": "las dos fuentes juntas"},
    {"componente": "atenuacion_coef_mapping", "valor": d["atenuacion_coef_mapping"],
     "nota": "1/lambda: cuanto se comprime el coeficiente por coarsening CNO"},
    {"componente": "n_adicional_mapping", "valor": d["n_adicional_mapping"],
     "nota": "1/lambda^2: muestra adicional si se corrige la atenuacion"},
    {"componente": "atenuacion_coef_bootstrap", "valor": d["atenuacion_coef_bootstrap"],
     "nota": "1/lambda del error de muestreo del crosswalk"},
    {"componente": "atenuacion_coef_total", "valor": d["atenuacion_coef_total"],
     "nota": "1/lambda de las dos fuentes juntas"},
    {"componente": "var_dif_mitades_sobre_4", "valor": d["var_dif_mitades_sobre_4"],
     "nota": "chequeo independiente del error muestral (split-half)"},
    {"componente": "confiabilidad_spearman_brown", "valor": d["spearman_brown"],
     "nota": "confiabilidad por mitades, sin ponderar por empleo"},
])
atenu.to_csv(DESTINO / "bootstrap_dos_ondas_atenuacion.csv", index=False, sep=";", decimal=",",
             encoding="utf-8")

resumen = {
    "ticket": "VID-68 / 03bis",
    "que_es": ("incertidumbre de la matriz de correspondencia de DOS ondas (universo validado de "
               "443 codigos CNO) y descomposicion de varianza / atenuacion por error de medicion, "
               "comparable con la de la matriz de una onda (VID-13)"),
    "semilla": SEMILLA,
    "replicas": {"conglomerado_hogar": B_CONGLOMERADO, "particiones_mitades": N_PARTICIONES},
    "diseno": ("cluster por hogar (CODUSU), estratificado por aglomerado y iid por persona como "
               "rutinas auxiliares; principal = cluster por hogar"),
    "especificacion_principal": "dos_ondas",
    "resultados": resultados,
    "comparacion": {
        "una_onda": {k: u[k] for k in u if isinstance(u[k], (int, float))},
        "dos_ondas": {k: d[k] for k in d if isinstance(d[k], (int, float))},
    },
    "verificacion_VID36": ver36,
    "archivos_previos": {
        "VID-36_bootstrap": "/home/lucas/tesis-agentes/VID-36/salidas/",
        "VID-13_atenuacion": "/home/lucas/tesis-agentes/VID-13/bootstrap_atenuacion_VID13.csv",
        "universo_443": "/home/lucas/tesis-agentes/VID-68/insumos_dos_ondas/universo_443.csv",
    },
    "tiempo_total_s": time.time() - t_inicio,
}
(DESTINO / "bootstrap_dos_ondas_resumen.json").write_text(
    json.dumps(resumen, indent=2, ensure_ascii=False), encoding="utf-8")
(DESTINO / "log_bootstrap_dos_ondas.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")
log(f"\nProductos escritos en {DESTINO}")
log(f"Tiempo total: {time.time()-t_inicio:.1f} s")
