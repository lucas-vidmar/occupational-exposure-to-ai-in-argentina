# -*- coding: utf-8 -*-
"""
VID-64 - Bootstrap del error estandar del crosswalk sobre los universos VALIDADOS.

Adaptacion del script de VID-13 (`bootstrap_crosswalk_VID13.py`), con semilla propia y
parametrico en el conjunto de ondas, para medir si el ancho de los intervalos de confianza
del crosswalk se reduce al duplicar la muestra de estimacion:

    (a) solo 2015_T1
    (b) solo 2015_T2      <- la version que se usaba hasta ahora
    (c) las dos juntas

LA UNIDAD DE REMUESTREO ES EL HOGAR (CODUSU), como en VID-13. En la version (c) el hogar se
comparte entre ondas: la EPH es un panel rotativo 2-2-2 y ~43 % de los hogares aparecen en
las dos ondas de 2015, asi que remuestrear hogares por separado dentro de cada onda
subestimaria el error estandar. Con el hogar compartido el bootstrap respeta esa correlacion.

Rutinas, las mismas de VID-13 para que los numeros sean comparables:
  R1  bootstrap por conglomerados (hogar), B = 2000, principal.
  R4  particion en dos mitades por hogar, N = 200, confiabilidad Spearman-Brown.

Se reporta para cada version: SD y ancho de IC por celda CNO x CIUO, SD y ancho de IC del
C-AIOE / AIOE por codigo CNO, descomposicion de varianza (lambda_bootstrap) y los shares de
la Seccion 4 (bajo p40 / sobre p80) con su IC.

USO
    /home/lucas/tesis-agentes/.venv/bin/python bootstrap_2_ondas.py [B] [N_PARTICIONES]
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat
from scipy.sparse import csr_matrix

# ---------------------------------------------------------------------------
# Parametros
# ---------------------------------------------------------------------------
SEMILLA = 20260914          # semilla propia de VID-36 (VID-13 uso 20260913)
B_CONGLOMERADO = 2000
N_PARTICIONES = 200
UMBRAL_RETENCION = 0.80
N_OBS_MIN = 10
CIUO_SIN_INDICE = ["0110", "0210", "0310"]

if len(sys.argv) > 1:
    B_CONGLOMERADO = int(sys.argv[1])
if len(sys.argv) > 2:
    N_PARTICIONES = int(sys.argv[2])

VID = Path("/home/lucas/tesis-agentes/VID-36")
VID64 = Path("/home/lucas/tesis-agentes/VID-64")
SAL = VID64 / "salidas"
COPIA = Path("/home/lucas/tesis-agentes/copia/eph")
RUTA_PIZZINELLI = COPIA / "indices_pizzinelli/AIOE_CAIOE_theta_for_sharing.xlsx"
RUTA_INDIVIDUAL_2022 = COPIA / "ondas/2022_T2/usu_individual_T222.xlsx"
DESTINOS = [SAL]

ONDAS = {
    "2015_T1": (VID / "data/eph_ciuo_115.dta", VID / "data/t115/Individual_t115.sav"),
    "2015_T2": (COPIA / "ondas/2015_T2/eph_ciuo_215.dta", COPIA / "ondas/2015_T2/Individual_t215.sav"),
}
VERSIONES = {"T2_publicada": ["2015_T2"], "ambas_sin_rechazados": ["2015_T1", "2015_T2"]}
VERS_BASE = "T2_publicada"
VERS_NUEVA = "ambas_sin_rechazados"
# cada version del crosswalk pesa con el empleo de su propia muestra
EMP_CLAVE = {"T2_publicada": "2015_T2", "ambas_sin_rechazados": "2015_ambas"}

LOG = []


def log(*a):
    txt = " ".join(str(x) for x in a)
    print(txt, flush=True)
    LOG.append(txt)


def pct(v):
    return f"{100 * v:.2f} %"


t_inicio = time.time()
log("=" * 78)
log("VID-36 - Bootstrap del crosswalk: una onda vs. dos ondas")
log(f"Semilla {SEMILLA} | B conglomerado {B_CONGLOMERADO} | particiones {N_PARTICIONES}")
log("=" * 78)

# ---------------------------------------------------------------------------
# 1. Datos de las dos ondas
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
    # Check explicito de onda: la clave del diccionario tiene que coincidir con el
    # ano/trimestre que trae el microdato, no alcanza con el nombre del archivo.
    _anios, _trims = sorted(set(m["ano4"])), sorted(set(m["trimestre"]))
    _esperado_anio, _esperado_trim = int(n[:4]), int(n[-1])
    assert _anios == [_esperado_anio] and _trims == [_esperado_trim], (
        f"[{n}] la onda cargada dice ano4={_anios} trimestre={_trims}; "
        f"la clave del diccionario esperaba {_esperado_anio}/{_esperado_trim}")
    o = m[m["estado_indiv"] == 1].copy()
    o = o[(o["pp04d_ciuo"].str.strip() != "") & (o["pp04d_ciuo"] != "9999")].copy()
    o["pp04d_cod"] = o["pp04d_cod"].astype(str).str.strip().str.zfill(5)
    o["onda"] = n
    piezas[n] = o
    log(f"[{n}] casos  {len(o):,} | hogares {o.CODUSU.nunique():,} | "
        f"CNO {o.pp04d_cod.nunique()} | CIUO {o.pp04d_ciuo.nunique()}")

log(f"Ondas cargadas en `piezas`: {sorted(piezas.keys())}")
assert set(piezas) == set(ONDAS), (
    f"claves de piezas {sorted(piezas)} != claves de ONDAS {sorted(ONDAS)}")

# --- recorte al universo validado de VID-64 ------------------------------------
# La especificacion publicada del capitulo 4 usa la matriz de 2015 T2 sin los 14 codigos
# que la validacion oficial descarta. La matriz de dos ondas se evalua en el mismo
# universo mas los codigos que pasan la validacion (existen en el clasificador, con
# descripcion y con destino compatible cuando la tabla oficial lo declara).
import pandas as pd  # noqa: E402

DESCARTADOS = {"06002", "33333", "45662", "48203", "49202", "55312", "59313", "73113",
               "74314", "81101", "81121", "81123", "81323", "99999"}
_val = pd.read_csv(VID64 / "salidas/validacion_74_codigos.csv", sep=";", decimal=",",
                   dtype={"pp04d_cod": str})
RECHAZADOS_74 = set(_val.loc[_val.veredicto == "RECHAZADO", "pp04d_cod"])
log(f"\nUniverso publicado (T2): sin los {len(DESCARTADOS)} codigos descartados por la validacion oficial")
log(f"Universo de dos ondas   : sin esos 14 y sin los {len(RECHAZADOS_74)} rechazados entre los 74 nuevos")
UNIVERSO = {
    "2015_T1": DESCARTADOS | RECHAZADOS_74,
    "2015_T2": DESCARTADOS | RECHAZADOS_74,
}
for n in piezas:
    antes = len(piezas[n])
    piezas[n] = piezas[n][~piezas[n].pp04d_cod.isin(UNIVERSO[n])].copy()
    log(f"[{n}] recorte al universo validado: {antes:,} -> {len(piezas[n]):,} casos")

piz = pd.read_excel(RUTA_PIZZINELLI, sheet_name="data_ISCO08")
piz["isco08_str"] = piz["isco08"].astype(str).str.zfill(4)
piz = piz[["isco08_str", "aioe_all", "complementarity_theta", "c_aioe"]]
con_indice = set(piz.loc[piz["aioe_all"].notna(), "isco08_str"]) - set(CIUO_SIN_INDICE)
SCORES = piz.set_index("isco08_str")[["aioe_all", "complementarity_theta", "c_aioe"]]

# eje de comparacion internacional: percentiles del universo de Pizzinelli (583 ocupaciones)
univ = piz.dropna(subset=["aioe_all"]).copy()
univ = univ[~univ.isco08_str.isin(CIUO_SIN_INDICE)]
univ["pct_aioe"] = univ["aioe_all"].rank(pct=True)
univ["pct_caioe"] = univ["c_aioe"].rank(pct=True)
PCT = univ.set_index("isco08_str")[["pct_aioe", "pct_caioe"]]
log(f"Universo de referencia de percentiles: {len(univ)} ocupaciones CIUO-08")

# empleo por CNO
def empleo_wave(n):
    _, riv = ONDAS[n]
    i, _ = pyreadstat.read_sav(str(riv), apply_value_formats=False)
    o = i[i["estado"] == 1].copy()
    o["cod5"] = o["pp04d_cod"].astype(str).str.strip().str.zfill(5)
    return o.groupby("cod5")["pondera"].sum()


EMP = {n: empleo_wave(n) for n in ONDAS}
EMP["2015_ambas"] = EMP["2015_T1"].add(EMP["2015_T2"], fill_value=0.0)
EMP_DE = {v: EMP[k] for v, k in EMP_CLAVE.items()}
log("Empleo de ponderacion por version: " + ", ".join(
    f"{k}={EMP_DE[k].index.size} codigos / {EMP_DE[k].sum():,.0f} puestos"
    for k in sorted(EMP_DE)))

emp22 = None
if RUTA_INDIVIDUAL_2022.exists():
    d22 = pd.read_excel(RUTA_INDIVIDUAL_2022,
                        usecols=["CODUSU", "ANO4", "TRIMESTRE", "NRO_HOGAR", "COMPONENTE",
                                 "PONDERA", "ESTADO", "PP04D_COD"],
                        dtype={"PP04D_COD": str, "CODUSU": str}, engine="calamine")
    d22.columns = [c.lower() if c != "PP04D_COD" else "pp04d_cod" for c in d22.columns]
    o22 = d22[d22["estado"] == 1].copy()
    o22["cod5"] = o22["pp04d_cod"].astype(str).str.strip().str.zfill(5)
    emp22 = o22.groupby("cod5")["pondera"].sum()
    log(f"Empleo 2022 T2 cargado: {len(emp22)} codigos CNO")


# ---------------------------------------------------------------------------
# 2. Maquinaria de estimacion (identica al notebook Parte 1.4-1.5)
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

        # Clusters = hogar (CODUSU). Compartido entre ondas en la version agrupada.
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
        self.P_CT = PCT.loc[self.ciuos[self.col_indice]].to_numpy(float)

        # matriz base y mascara de celdas a monitorear
        self.Pfin, self.ret = self.una_replica(self.A_cl @ np.ones(self.n_cl))
        nobs = np.asarray(self.A_cl_n @ np.ones(self.n_cl)).ravel().reshape(self.n_cno, self.n_ciuo)
        self.nobs_base = nobs.sum(axis=1)
        ii, jj = np.where(self.Pfin > 0)
        self.ii, self.jj = ii, jj
        self.n_cel = len(ii)
        self.cel = pd.DataFrame({"pp04d_cod": self.cnos[ii],
                                 "pp04d_ciuo": self.ciuos[self.col_indice[jj]],
                                 "prob_base": self.Pfin[ii, jj]})
        # empleo por CNO para ponderar
        assert nombre in EMP_DE, f"falta el empleo de {nombre}; hay {sorted(EMP_DE)}"
        self.emp = EMP_DE[nombre].reindex(self.cnos).fillna(0.0).to_numpy(float)

    def una_replica(self, w_celda):
        W = w_celda.reshape(self.n_cno, self.n_ciuo)
        tot = W.sum(axis=1)
        P = np.divide(W, tot[:, None], out=np.zeros_like(W), where=tot[:, None] > 0)
        Wi = P[:, self.col_indice]
        ret = Wi.sum(axis=1)
        Pfin = np.divide(Wi, ret[:, None], out=np.zeros_like(Wi), where=ret[:, None] > 0)
        return Pfin, ret

    def bootstrap(self, B, semilla):
        rng = np.random.default_rng(semilla)
        Pc = np.empty((B, self.n_cel))
        sc = np.empty((B, self.n_cno, 3))
        rets = np.empty((B, self.n_cno))
        nobs = np.empty((B, self.n_cno))
        u = np.full(self.n_cl, 1.0 / self.n_cl)
        for b in range(B):
            m = rng.multinomial(self.n_cl, u)
            w = self.A_cl @ m
            n = self.A_cl_n @ m
            Pfin, ret = self.una_replica(w)
            Pc[b] = Pfin[self.ii, self.jj]
            sc[b] = Pfin @ self.S
            rets[b] = ret
            nobs[b] = n.reshape(self.n_cno, self.n_ciuo).sum(axis=1)
        return {"P": Pc, "sc": sc, "ret": rets, "nobs": nobs}

    def split_half(self, N, semilla, mask_cno=None):
        rng = np.random.default_rng(semilla)
        corr = np.full(N, np.nan)
        dif_prob = np.full(N, np.nan)
        if mask_cno is None:
            mask_cno = np.ones(self.n_cno, dtype=bool)
        for k in range(N):
            perm = rng.permutation(self.n_cl)
            ma = np.zeros(self.n_cl); ma[perm[: self.n_cl // 2]] = 1.0
            mb = np.zeros(self.n_cl); mb[perm[self.n_cl // 2:]] = 1.0
            Pa, ra = self.una_replica(self.A_cl @ ma)
            Pb, rb = self.una_replica(self.A_cl @ mb)
            sa, sb = Pa @ self.S, Pb @ self.S
            ok = (ra > 0) & (rb > 0) & mask_cno
            if ok.sum() > 2:
                corr[k] = np.corrcoef(sa[ok, 2], sb[ok, 2])[0, 1]
            ambos = (self.Pfin > 0) & ok[:, None]
            if ambos.any():
                dif_prob[k] = np.abs(Pa - Pb)[ambos].mean()
        return corr, dif_prob

    def shares(self, emp_ref, etq):
        """Shares de la Seccion 4 (bajo p40 / sobre p80) sobre el empleo de referencia."""
        PA, PC = self.P_CT[:, 0], self.P_CT[:, 1]
        emp = emp_ref.reindex(self.cnos).fillna(0.0).to_numpy(float)
        tot = emp.sum()
        if tot <= 0:
            return None
        ec = emp @ self.Pfin
        return {"muestra": etq,
                "punto": [100 * ec[PA <= .40].sum() / tot, 100 * ec[PA > .80].sum() / tot,
                          100 * ec[PC <= .40].sum() / tot, 100 * ec[PC > .80].sum() / tot],
                "emp": emp, "tot": tot, "PA": PA, "PC": PC}

    def shares_replicas(self, res, emp_ref):
        s = self.shares(emp_ref, "")
        emp, tot, PA, PC = s["emp"], s["tot"], s["PA"], s["PC"]
        filas = np.empty((res["P"].shape[0], 4))
        n_col = len(self.col_indice)
        for b in range(res["P"].shape[0]):
            # se reconstruye la matriz (columnas = solo los CIUO con indice) de la replica
            # desde las celdas guardadas; las celdas no monitoreadas valen 0 en la base.
            P = np.zeros((self.n_cno, n_col))
            P[self.ii, self.jj] = np.maximum(res["P"][b], 0)
            ec = emp @ P
            tt = ec.sum()
            filas[b] = [100 * ec[PA <= .40].sum() / tt, 100 * ec[PA > .80].sum() / tt,
                        100 * ec[PC <= .40].sum() / tt, 100 * ec[PC > .80].sum() / tt]
        return filas


# ---------------------------------------------------------------------------
# 3. Corrida
# ---------------------------------------------------------------------------
vers = {}
for etq, ondas in VERSIONES.items():
    v = Version(etq, ondas)
    vers[etq] = v
    log(f"\n[{etq}] casos {len(v.df):,} | hogares(clusters) {v.n_cl:,.0f} | CNO {v.n_cno} | "
        f"CIUO {v.n_ciuo} | celdas con probabilidad > 0 {v.n_cel:,}")
    # el recorte tiene que haber sacado del universo del bootstrap todos los codigos
    # que la validacion oficial descarta y todos los que VID-64 rechaza
    _fuera = set(DESCARTADOS) | set(RECHAZADOS_74)
    _colados = sorted(set(v.cnos) & _fuera)
    assert not _colados, f"[{etq}] quedaron codigos fuera del universo validado: {_colados}"
    log(f"  universo validado: {v.n_cno} codigos CNO; ninguno de los "
        f"{len(_fuera)} excluidos esta presente")

# chequeo contra los universos de las matrices del proyecto (que difieren en 4 codigos
# del universo crudo del bootstrap: los que la matriz descarta por retencion cero)
_mtx = {"T2_publicada": VID / "salidas/crosswalk_CNO_a_AIOE_2015_T2.csv",
        "ambas_sin_rechazados": VID / "salidas/crosswalk_CNO_a_AIOE_2015_ambas.csv"}
for etq, ruta in _mtx.items():
    d = pd.read_csv(ruta, sep=";", decimal=",", dtype={"pp04d_cod": str})
    d["pp04d_cod"] = d.pp04d_cod.astype(str).str.zfill(5)
    cod_mtx = set(d.pp04d_cod) - set(DESCARTADOS) - set(RECHAZADOS_74)
    cod_boot = set(vers[etq].cnos)
    log(f"  [{etq}] CNO en el bootstrap {len(cod_boot)} | en la matriz del proyecto "
        f"{len(cod_mtx)} | interseccion {len(cod_boot & cod_mtx)} | "
        f"solo bootstrap {len(cod_boot - cod_mtx)} | solo matriz {len(cod_mtx - cod_boot)}")

gen = np.random.default_rng(SEMILLA)

# CNO presentes en las tres versiones: base de la comparacion apples-to-apples
cnos_comunes = set(vers[VERS_BASE].cnos) & set(vers[VERS_NUEVA].cnos)
MASK_CNO = {etq: np.array([c in cnos_comunes for c in vers[etq].cnos]) for etq in vers}
log(f"\nCNO presentes en las dos versiones (base de comparacion justa): {len(cnos_comunes)}")
log(f"  de {vers[VERS_BASE].n_cno} en la publicada y {vers[VERS_NUEVA].n_cno} en la de dos ondas")

resultados = {}
for etq, v in vers.items():
    log("\n" + "-" * 78)
    log(f"[{etq}] R1 bootstrap por conglomerados (hogar), B = {B_CONGLOMERADO}")
    log("-" * 78)
    t0 = time.time()
    r = v.bootstrap(B_CONGLOMERADO, gen.integers(2**32))
    log(f"  listo en {time.time()-t0:.1f} s")
    t0 = time.time()
    corr_tod, difp_tod = v.split_half(N_PARTICIONES, gen.integers(2**32))
    corr, difp = v.split_half(N_PARTICIONES, gen.integers(2**32), mask_cno=MASK_CNO[etq])
    log(f"[{etq}] R4 particion en dos mitades, N = {N_PARTICIONES} en {time.time()-t0:.1f} s")
    log(f"  corr entre mitades (todos los CNO): {np.nanmean(corr_tod):.4f} | "
        f"(solo CNO comunes): {np.nanmean(corr):.4f}")
    resultados[etq] = {"R1": r, "corr_mitades": corr, "dif_prob_mitades": difp,
                       "corr_mitades_todos": corr_tod, "dif_prob_mitades_todos": difp_tod}

# ---------------------------------------------------------------------------
# 4. Resultados por version
# ---------------------------------------------------------------------------
log("\n" + "=" * 78)
log("RESULTADOS: SD y ancho de IC por celda y por codigo CNO")
log("=" * 78)

filas_cel, filas_cno, filas_res = [], [], []
for etq, v in vers.items():
    r = resultados[etq]["R1"]
    P, ret = r["P"], r["ret"]
    sd = np.full(v.n_cel, np.nan)
    ancho = np.full(v.n_cel, np.nan)
    for c in range(v.n_cel):
        x = P[ret[:, v.ii[c]] > 0, c]
        if len(x) > 1:
            lo, hi = np.percentile(x, [2.5, 97.5])
            sd[c], ancho[c] = x.std(ddof=1), hi - lo
    cel = v.cel.copy()
    cel["sd_prob"] = sd
    cel["ancho_ic_prob"] = ancho
    cel["version"] = etq
    filas_cel.append(cel)

    # scores por CNO
    sc = r["sc"]
    sd_sc = np.full((v.n_cno, 3), np.nan)
    an_sc = np.full((v.n_cno, 3), np.nan)
    for i in range(v.n_cno):
        ok = ret[:, i] > 0
        if ok.sum() > 1:
            for k in range(3):
                x = sc[ok, i, k]
                lo, hi = np.percentile(x, [2.5, 97.5])
                sd_sc[i, k], an_sc[i, k] = x.std(ddof=1), hi - lo
    cno = pd.DataFrame({
        "pp04d_cod": v.cnos, "version": etq,
        "n_obs": v.nobs_base,
        "aioe": v.Pfin @ v.S[:, 0] if hasattr(v, "Pfin") else np.nan,
        "sd_aioe": sd_sc[:, 0], "ancho_ic_aioe": an_sc[:, 0],
        "sd_theta": sd_sc[:, 1], "ancho_ic_theta": an_sc[:, 1],
        "sd_c_aioe": sd_sc[:, 2], "ancho_ic_c_aioe": an_sc[:, 2],
        "retencion": v.ret, "empleo": v.emp,
    })
    cno["c_aioe"] = v.Pfin @ v.S[:, 2]
    cno["confiable"] = (cno.n_obs >= N_OBS_MIN) & (cno.retencion >= UMBRAL_RETENCION)
    filas_cno.append(cno)

    # lambda_bootstrap ponderado por empleo
    w = cno.empleo / cno.empleo.sum()
    mu = (w * cno.c_aioe).sum()
    var_entre = float((w * (cno.c_aioe - mu) ** 2).sum())
    var_boot = float((w * cno.sd_c_aioe.fillna(0) ** 2).sum())
    lam = var_entre / (var_entre + var_boot) if (var_entre + var_boot) > 0 else np.nan
    rho = np.nanmean(resultados[etq]["corr_mitades"])
    sb = 2 * rho / (1 + rho) if np.isfinite(rho) else np.nan

    log(f"\n[{etq}] celdas {v.n_cel:,}")
    log(f"  SD de probabilidad: media {np.nanmean(sd):.4f} | mediana {np.nanmedian(sd):.4f} | "
        f"p90 {np.nanpercentile(sd, 90):.4f}")
    log(f"  ancho IC 95 % de probabilidad: media {np.nanmean(ancho):.4f} | "
        f"mediana {np.nanmedian(ancho):.4f} | p90 {np.nanpercentile(ancho, 90):.4f}")
    log(f"  SD de C-AIOE por CNO: media {cno.sd_c_aioe.mean():.4f} | mediana "
        f"{cno.sd_c_aioe.median():.4f} | p90 {cno.sd_c_aioe.quantile(.9):.4f}")
    log(f"  ancho IC 95 % de C-AIOE por CNO: media {cno.ancho_ic_c_aioe.mean():.4f} | "
        f"mediana {cno.ancho_ic_c_aioe.median():.4f} | p90 {cno.ancho_ic_c_aioe.quantile(.9):.4f}")
    log(f"  lambda_bootstrap (confiabilidad por error muestral) = {lam:.5f} | "
        f"1/lambda = {1/lam:.5f}")
    log(f"  particion en dos mitades: corr media C-AIOE {rho:.4f} -> confiabilidad "
        f"Spearman-Brown {sb:.4f}")
    log(f"  diferencia absoluta media de probabilidad entre mitades "
        f"{np.nanmean(resultados[etq]['dif_prob_mitades']):.4f}")

    d = {"version": etq, "casos": int(len(v.df)), "hogares": int(v.n_cl),
         "cnos": int(v.n_cno), "celdas": int(v.n_cel),
         "sd_prob_media": float(np.nanmean(sd)), "sd_prob_mediana": float(np.nanmedian(sd)),
         "ancho_prob_medio": float(np.nanmean(ancho)),
         "ancho_prob_mediano": float(np.nanmedian(ancho)),
         "ancho_prob_p90": float(np.nanpercentile(ancho, 90)),
         "sd_c_aioe_media": float(cno.sd_c_aioe.mean()),
         "sd_c_aioe_mediana": float(cno.sd_c_aioe.median()),
         "ancho_c_aioe_medio": float(cno.ancho_ic_c_aioe.mean()),
         "ancho_c_aioe_mediano": float(cno.ancho_ic_c_aioe.median()),
         "ancho_c_aioe_p90": float(cno.ancho_ic_c_aioe.quantile(.9)),
         "ancho_aioe_medio": float(cno.ancho_ic_aioe.mean()),
         "ancho_theta_medio": float(cno.ancho_ic_theta.mean()),
         "var_entre": var_entre, "var_bootstrap": var_boot, "lambda_bootstrap": float(lam),
         "corr_mitades": float(rho), "spearman_brown": float(sb),
         "dif_prob_mitades": float(np.nanmean(resultados[etq]["dif_prob_mitades"]))}
    filas_res.append(d)

tab_res = pd.DataFrame(filas_res).set_index("version")
todo_cel = pd.concat(filas_cel, ignore_index=True)
todo_cno = pd.concat(filas_cno, ignore_index=True)

# --- comparacion apples-to-apples: celdas presentes en las tres versiones ---
log("\n" + "-" * 78)
log("COMPARACION SOBRE EL MISMO CONJUNTO DE CELDAS (las presentes en las tres versiones)")
log("-" * 78)
claves = [set(zip(g.pp04d_cod, g.pp04d_ciuo)) for g in filas_cel]
comunes = claves[0] & claves[1]
log(f"Celdas comunes a las dos versiones: {len(comunes):,}")
filas_com = []
for etq in VERSIONES:
    g = todo_cel[todo_cel.version == etq]
    sel = g[[(a, b) in comunes for a, b in zip(g.pp04d_cod, g.pp04d_ciuo)]]
    # ponderacion por empleo del CNO
    emp = EMP_DE[etq].reindex(sel.pp04d_cod).fillna(0.0).to_numpy()
    w = emp / emp.sum()
    filas_com.append({
        "version": etq, "celdas": len(sel),
        "sd_prob_ponderada": float(np.average(sel.sd_prob, weights=w)),
        "ancho_prob_medio_ponderado": float(np.average(sel.ancho_ic_prob, weights=w)),
        "ancho_prob_mediano": float(sel.ancho_ic_prob.median()),
    })
tab_com = pd.DataFrame(filas_com).set_index("version")
log(tab_com.round(4).to_string())

def wmean(x, w):
    """Media ponderada que ignora los NaN de x y sus pesos."""
    x = np.asarray(x, float)
    w = np.asarray(w, float)
    ok = np.isfinite(x) & np.isfinite(w)
    if not ok.any() or w[ok].sum() == 0:
        return float("nan")
    return float(np.average(x[ok], weights=w[ok]))


# --- misma comparacion justa para los scores por codigo CNO ---
# Aviso metodologico: un CNO con un solo destino CIUO tiene SD 0 por construccion. Al
# duplicar la muestra muchos codigos chicos dejan de ser degenerados y pasan a tener una
# dispersion real, lo que sube la SD si se compara el total sin condicionar. La comparacion
# honesta se hace sobre los CNO que son no degenerados en LAS TRES versiones.
sd_piv = todo_cno.pivot_table(index="pp04d_cod", columns="version", values="sd_c_aioe")
sd_piv = sd_piv.reindex(sorted(cnos_comunes)).dropna()
no_deg = sd_piv[(sd_piv > 0).all(axis=1)].index
log(f"CNO comunes {len(cnos_comunes)} | con SD > 0 en las dos versiones (no degenerados): {len(no_deg)}")
for _v in VERSIONES:
    log(f"CNO degenerados (un solo destino CIUO) en {_v}: "
        f"{int((todo_cno[todo_cno.version==_v].sd_c_aioe <= 0).sum())}")

filas_com_cno = []
for etq in VERSIONES:
    g = todo_cno[(todo_cno.version == etq) & (todo_cno.pp04d_cod.isin(no_deg))].copy()
    emp = EMP_DE[etq].reindex(g.pp04d_cod).fillna(0.0).to_numpy()
    filas_com_cno.append({
        "version": etq, "cnos_no_degenerados": len(g),
        "sd_c_aioe_ponderada": wmean(g.sd_c_aioe, emp),
        "ancho_c_aioe_medio_ponderado": wmean(g.ancho_ic_c_aioe, emp),
        "ancho_c_aioe_mediano": float(g.ancho_ic_c_aioe.median()),
        "sd_c_aioe_mediana": float(g.sd_c_aioe.median()),
        "ancho_aioe_medio_ponderado": wmean(g.ancho_ic_aioe, emp),
        "ancho_theta_medio_ponderado": wmean(g.ancho_ic_theta, emp),
    })
tab_com_cno = pd.DataFrame(filas_com_cno).set_index("version")
log(f"\nSolo los {len(no_deg)} CNO no degenerados en las tres versiones (ponderado por empleo):")
log(tab_com_cno.round(4).to_string())

# por estrato de tamano muestral, sobre los CNO comparables
log("\nAncho de IC del C-AIOE por estrato de n_obs (CNO presentes en T2 y en la agrupada):")
str_piv = todo_cno.pivot_table(index="pp04d_cod", columns="version",
                               values=["sd_c_aioe", "ancho_ic_c_aioe", "n_obs"])
str_piv = str_piv.dropna(subset=[("sd_c_aioe", VERS_BASE), ("sd_c_aioe", VERS_NUEVA)])
for lo, hi in [(0, 20), (20, 50), (50, 200), (200, 10**9)]:
    s = str_piv[(str_piv[("n_obs", VERS_BASE)] > lo) & (str_piv[("n_obs", VERS_BASE)] <= hi)]
    if len(s) == 0:
        continue
    r = (s[("sd_c_aioe", VERS_NUEVA)] / s[("sd_c_aioe", VERS_BASE)]).replace([np.inf], np.nan).dropna()
    log(f"  n_obs {int(lo)}-{int(hi) if hi < 10**8 else 'mas'}: CNO {len(s):3d} | "
        f"ancho medio publicada {s[('ancho_ic_c_aioe',VERS_BASE)].mean():.4f} -> dos ondas "
        f"{s[('ancho_ic_c_aioe',VERS_NUEVA)].mean():.4f} | razon de SD mediana "
        f"{(r.median() if len(r) else float('nan')):.3f} | "
        f"CNO que mejoran {int((r < 1).sum())}/{len(r)}")

cmp = pd.DataFrame({
    "celdas_ancho_prob_medio": tab_res.ancho_prob_medio,
    "celdas_ancho_prob_mediano": tab_res.ancho_prob_mediano,
    "celdas_ancho_prob_p90": tab_res.ancho_prob_p90,
    "cno_SD_c_aioe_media": tab_res.sd_c_aioe_media,
    "cno_ancho_c_aioe_medio": tab_res.ancho_c_aioe_medio,
    "cno_ancho_c_aioe_mediano": tab_res.ancho_c_aioe_mediano,
})
log("\n" + "-" * 78)
log("REDUCCION DEL ANCHO DE LOS IC AL DUPLICAR LA MUESTRA")
log("-" * 78)
for v0 in [VERS_BASE]:
    log(f"\n{v0} -> {VERS_NUEVA} (todas las celdas / CNO de cada version):")
    for c in cmp.columns:
        a, b = cmp.loc[v0, c], cmp.loc[VERS_NUEVA, c]
        log(f"  {c:30s} {a:.4f} -> {b:.4f}   reduccion {100*(1-b/a):.1f} %")

cmp_com = pd.concat([tab_com, tab_com_cno.drop(columns=["cnos_no_degenerados"])], axis=1)
log("\n" + "-" * 78)
log("REDUCCION SOBRE EL MISMO CONJUNTO (comparacion justa, sin efecto composicion)")
log("-" * 78)
for v0 in [VERS_BASE]:
    log(f"\n{v0} -> {VERS_NUEVA} (mismas celdas y mismos CNO):")
    for c in cmp_com.columns:
        a, b = cmp_com.loc[v0, c], cmp_com.loc[VERS_NUEVA, c]
        log(f"  {c:30s} {a:.4f} -> {b:.4f}   reduccion {100*(1-b/a):.1f} %")
log("\n  (razon de anchos, dos ondas / publicada, equivale a "
    f"1/sqrt(1+rho) si la muestra extra fuera independiente: "
    f"la duplicacion de casos es 2,0x sobre la muestra de 2015 y solo "
    f"{100*(1-6404/14881):.0f} % de los hogares son nuevos)")

# ---------------------------------------------------------------------------
# 5. Shares de la Seccion 4 con IC
# ---------------------------------------------------------------------------
log("\n" + "-" * 78)
log("SHARES DE LA SECCION 4 (bajo p40 / sobre p80) CON IC POR VERSION")
log("-" * 78)
IND = ["aioe_bajo_p40", "aioe_sobre_p80", "caioe_bajo_p40", "caioe_sobre_p80"]
filas_sh = []
for etq, v in vers.items():
    refs = [("2015_propia", EMP_DE[etq])]
    if emp22 is not None:
        refs.append(("2022", emp22))
    for etq_ref, emp_ref in refs:
        s = v.shares(emp_ref, etq_ref)
        if s is None:
            continue
        rep = v.shares_replicas(resultados[etq]["R1"], emp_ref)
        for k, col in enumerate(IND):
            lo, hi = np.percentile(rep[:, k], [2.5, 97.5])
            filas_sh.append({"version": etq, "empleo_ref": etq_ref, "indicador": col,
                             "punto": s["punto"][k], "sd_boot": rep[:, k].std(ddof=1),
                             "ic_lo": lo, "ic_hi": hi, "ancho_ic": hi - lo})
sh = pd.DataFrame(filas_sh)
log(sh.round(3).to_string(index=False))

# ---------------------------------------------------------------------------
# 6. Salidas
# ---------------------------------------------------------------------------
todo_cel.to_csv(SAL / "boot_validado_celdas_por_version.csv", index=False, sep=";", decimal=",")
todo_cno.to_csv(SAL / "boot_validado_cno_por_version.csv", index=False, sep=";", decimal=",")
tab_res.to_csv(SAL / "boot_validado_comparacion_versiones.csv", sep=";", decimal=",")
tab_com.to_csv(SAL / "boot_validado_comparacion_celdas_comunes.csv", sep=";", decimal=",")
sh.to_csv(SAL / "boot_validado_shares_por_version.csv", index=False, sep=";", decimal=",")
tab_com_cno.to_csv(SAL / "boot_validado_comparacion_cno_comunes.csv", sep=";", decimal=",")

resumen = {
    "ticket": "VID-64", "semilla": SEMILLA,
    "replicas": {"conglomerado_hogar": B_CONGLOMERADO, "particiones_mitades": N_PARTICIONES},
    "versiones": tab_res.round(6).to_dict(orient="index"),
    "celdas_comunes": tab_com.round(6).to_dict(orient="index"),
    "cno_comunes": tab_com_cno.round(6).to_dict(orient="index"),
    "n_celdas_comunes": int(len(comunes)), "n_cno_comunes": int(len(cnos_comunes)),
    "shares": sh.round(4).to_dict(orient="records"),
    "tiempo_total_s": round(time.time() - t_inicio, 1),
}
for d in DESTINOS:
    d.mkdir(parents=True, exist_ok=True)
    todo_cel.to_csv(d / "boot_validado_celdas_por_version.csv", index=False, sep=";", decimal=",")
    todo_cno.to_csv(d / "boot_validado_cno_por_version.csv", index=False, sep=";", decimal=",")
    tab_res.to_csv(d / "boot_validado_comparacion_versiones.csv", sep=";", decimal=",")
    tab_com.to_csv(d / "boot_validado_comparacion_celdas_comunes.csv", sep=";", decimal=",")
    tab_com_cno.to_csv(d / "boot_validado_comparacion_cno_comunes.csv", sep=";", decimal=",")
    sh.to_csv(d / "boot_validado_shares_por_version.csv", index=False, sep=";", decimal=",")
    (d / "log_boot_universo_validado.txt").write_text("\n".join(LOG), encoding="utf-8")
    with open(d / "boot_resumen_universo_validado.json", "w", encoding="utf-8") as f:
        json.dump(resumen, f, indent=2, ensure_ascii=False)
log(f"\nTiempo total: {time.time()-t_inicio:.1f} s")
log("Escrito en VID-64/salidas/")
