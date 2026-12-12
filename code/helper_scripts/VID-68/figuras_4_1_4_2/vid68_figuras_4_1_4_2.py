# -*- coding: utf-8 -*-
"""VID-68 - Regenera las figuras 4.1 y 4.2 del capitulo 4 con la curva argentina de la
matriz de correspondencia CNO-2001 -> CIUO-08 de DOS ondas (2015 T1 + T2, universo
validado de 443 codigos CNO, 200 confiables).

Contexto: las dos figuras del capitulo son heredadas y quedaron dibujadas con la matriz
de UNA onda (2015 T2, 394 codigos). La figura 4.2, ademas, es un producto del notebook
(eph/cruce_CNO_CIUO08_v3.ipynb, celda 69) que dibuja la curva de 2015: no existe una via
existente que la emita sobre 2022 con la matriz nueva.

Este script NO edita ningun script del proyecto: reimplementa el calculo de
avances/VID-82/scripts/vid82_numeros.py (misma matriz, mismo universo de 443 codigos,
mismo eje de 583 filas, misma regla de reparto por probabilidades) y replica el diseno de
las dos figuras heredadas:
  - figura 4.1: avances/VID-17/fig_pizzinelli_fig4.py (dos paneles, principal + robustez,
    puntos internacionales publicados en el panel a)
  - figura 4.2: celda 69 de eph/cruce_CNO_CIUO08_v3.ipynb (dos paneles AIOE y C-AIOE,
    curva argentina contra la recta de reparto uniforme)

Verificacion: los 21 cuantiles de las dos curvas principales reproducen al digito
avances/VID-82/salidas/curvas_argentina_2ondas.csv, y las 415 celdas de las dos curvas
completas reproducen el consolidado de la etapa 06 del pipeline de dos ondas.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import pyreadstat
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

T = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis")
B = Path("/home/lucas/tesis-agentes")
COPIA = B / "copia/eph"
S36 = B / "VID-36/salidas"
V64 = B / "VID-64/salidas"
RUN68 = B / "VID-68/run_dos_ondas/06_figuras/salidas_vid17"
V82 = T / "avances/VID-82"
ENTREGA = T / "avances/VID-68/figuras_4_1_4_2"

# destinos de las figuras: su casa actual (eph/salidas) y la carpeta del capitulo vivo
DESTINOS = [T / "eph/salidas", V82 / "figuras", ENTREGA]

CIUO_MILITARES = {"0110", "0210", "0310"}
DESCARTADOS = {"06002", "33333", "45662", "48203", "49202", "55312", "59313", "73113",
               "74314", "81101", "81121", "81123", "81323", "99999"}
QS = [round(0.05 * i, 2) for i in range(21)]
log = print


# --------------------------------------------------------------- eje de percentiles (583)
pizz = pd.read_excel(COPIA / "indices_pizzinelli/AIOE_CAIOE_theta_for_sharing.xlsx",
                     sheet_name="data_ISCO08")
pizz["isco08_str"] = pizz.isco08.astype(str).str.zfill(4)
uref = pizz.dropna(subset=["aioe_all"]).copy()
uref = uref[~uref.isco08_str.isin(CIUO_MILITARES)].copy()
uref["pct_aioe"] = uref.aioe_all.rank(pct=True)
uref["pct_caioe"] = uref.c_aioe.rank(pct=True)
log(f"Eje de percentiles: {len(uref)} filas CIUO-08 con puntaje (archivo del autor)")


# --------------------------------------------------------- matriz de DOS ondas, universo 443
def leer_matriz(ruta):
    m = pd.read_csv(ruta, sep=";", decimal=",", dtype={"pp04d_cod": str, "pp04d_ciuo": str})
    m["pp04d_cod"] = m.pp04d_cod.astype(str).str.zfill(5)
    m["pp04d_ciuo"] = m.pp04d_ciuo.astype(str).str.zfill(4)
    m["confiable"] = m["confiable"].astype(str).str.strip().eq("True")
    return m


val = pd.read_csv(V64 / "validacion_74_codigos.csv", sep=";", decimal=",",
                  dtype={"pp04d_cod": str})
val["pp04d_cod"] = val.pp04d_cod.astype(str).str.zfill(5)
FUERA = DESCARTADOS | set(val.loc[val.veredicto == "RECHAZADO", "pp04d_cod"])
M_AMB = leer_matriz(S36 / "matriz_CNO_CIUO_2015_ambas.csv")
MATRIZ = M_AMB[~M_AMB.pp04d_cod.isin(FUERA)].copy()
log(f"Matriz de dos ondas: {M_AMB.pp04d_cod.nunique()} CNO -> universo validado "
    f"{MATRIZ.pp04d_cod.nunique()} codigos CNO "
    f"({MATRIZ.loc[MATRIZ.confiable, 'pp04d_cod'].nunique()} confiables)")


# ------------------------------------------------------------------------- empleo argentino
def leer_2022():
    d = pd.read_excel(COPIA / "ondas/2022_T2/usu_individual_T222.xlsx",
                      usecols=["PONDERA", "ESTADO", "PP04D_COD"],
                      dtype={"PP04D_COD": str}, engine="calamine")
    d = d[d.ESTADO == 1]
    return d.PP04D_COD.astype(str).str.strip().str.zfill(5), d.PONDERA.astype(float)


c22, w22 = leer_2022()
log(f"EPH 2022 T2: {len(c22)} ocupados, empleo expandido {w22.sum():,.0f}")


def empleo_ciuo(codigos, pesos, matriz):
    emp = (pd.DataFrame({"pp04d_cod": np.asarray(codigos), "pondera": np.asarray(pesos, float)})
           .groupby("pp04d_cod", as_index=False).pondera.sum()
           .rename(columns={"pondera": "empleo_cno"}))
    j = matriz.merge(emp, on="pp04d_cod", how="inner")
    j["empleo"] = j.empleo_cno * j.probabilidad
    e = (j.groupby("pp04d_ciuo", as_index=False)
         .agg(empleo=("empleo", "sum"), aioe=("aioe_all", "first"), c_aioe=("c_aioe", "first")))
    return e


def curvas_y_cortes(e):
    d = e.merge(uref[["isco08_str", "pct_aioe", "pct_caioe"]],
                left_on="pp04d_ciuo", right_on="isco08_str", how="left").dropna(subset=["pct_aioe"])
    tot = d.empleo.sum()
    out, curvas = {}, {}
    for col, nom in [("pct_aioe", "AIOE"), ("pct_caioe", "C-AIOE")]:
        dd = d.sort_values(col).copy()
        dd["acum"] = dd.empleo.cumsum() / tot
        curvas[nom] = dd[["pp04d_ciuo", col, "empleo", "acum"]].rename(columns={col: "pct"}).reset_index(drop=True)
        out[nom] = {"p40": 100 * dd.loc[dd[col] <= 0.40, "empleo"].sum() / tot,
                    "p80": 100 * dd.loc[dd[col] > 0.80, "empleo"].sum() / tot,
                    "p10": 100 * dd.loc[dd[col] <= 0.10, "empleo"].sum() / tot,
                    "sob90": 100 * dd.loc[dd[col] > 0.90, "empleo"].sum() / tot}
    return out, curvas


ARG22, CUR22 = curvas_y_cortes(empleo_ciuo(c22, w22, MATRIZ))
ARG22c, CUR22c = curvas_y_cortes(empleo_ciuo(c22, w22, MATRIZ[MATRIZ.confiable]))
log("Cortes argentinos 2022 (dos ondas): AIOE bajo p40 %.2f / sobre p80 %.2f | "
    "C-AIOE bajo p40 %.2f / sobre p80 %.2f"
    % (ARG22["AIOE"]["p40"], ARG22["AIOE"]["p80"], ARG22["C-AIOE"]["p40"], ARG22["C-AIOE"]["p80"]))


# ----------------------------------------------------------------------------- verificacion
def corte_a_cuantiles(cv):
    """Participacion acumulada en los 21 cuantiles de ocshare (regla del CSV de VID-82)."""
    tot = cv.empleo.sum()
    return {q: float(cv.loc[cv.pct <= q, "empleo"].sum() / tot) for q in QS}


ver = {}
_ref82 = pd.read_csv(V82 / "salidas/curvas_argentina_2ondas.csv", sep=";", decimal=",")
max82 = 0.0
for idx in ("AIOE", "C-AIOE"):
    mine = corte_a_cuantiles(CUR22[idx])
    for q in QS:
        v = float(_ref82.query("indice == @idx and ocshare == @q").empleo_acumulado.iloc[0])
        max82 = max(max82, abs(mine[q] - v))
log(f"\n[verificacion 1] 21 cuantiles de la curva principal contra "
    f"VID-82/salidas/curvas_argentina_2ondas.csv: max |dif| = {max82:.3e}")
assert max82 < 1e-12, "la curva dibujada no reproduce el CSV de VID-82"
ver["max_dif_21_cuantiles_vs_VID82"] = max82

# contra el consolidado de la etapa 06 del pipeline de dos ondas (415 celdas por curva)
_cons = pd.read_csv(RUN68 / "tabla_percentiles_curvas_completas.csv", sep=";", decimal=",")
max68 = {"AIOE": 0.0, "C-AIOE": 0.0}
for idx in ("AIOE", "C-AIOE"):
    ref = _cons.query("anio == 2022 and muestra == 'principal' and indice == @idx") \
               .sort_values("pct").reset_index(drop=True)
    mine = CUR22[idx].sort_values("pct").reset_index(drop=True)
    assert len(ref) == len(mine), f"n de celdas distinto: {len(ref)} vs {len(mine)}"
    max68[idx] = float(np.max(np.abs(ref.acum.values - mine.acum.values)))
log(f"[verificacion 2] curva completa (415 celdas) contra la etapa 06 del pipeline de dos "
    f"ondas: AIOE {max68['AIOE']:.3e} | C-AIOE {max68['C-AIOE']:.3e}")
assert max(max68.values()) < 1e-12
ver["max_dif_curva_completa_vs_pipeline_2ondas"] = max68
ver["n_celdas_curva_2022_principal"] = int(len(CUR22["AIOE"]))


# ------------------------------------------------------------------------ figura 4.1 (VID-17)
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 10.5,
    "axes.labelsize": 9.5, "legend.fontsize": 8, "xtick.labelsize": 8,
    "ytick.labelsize": 8, "axes.spines.top": False, "axes.spines.right": False,
    "figure.dpi": 120,
})
PUNTOS = [
    ("India",          "2018-19", "#e07b00", 0.40, 70.0, False, "India 2018-19\n(70 % hasta p40)",        (0.03, 2)),
    ("Brasil",         "2022",    "#2e7d32", 0.40, 50.0, False, "Brasil 2022\n(50 % hasta p40)",         (0.03, 1)),
    ("Reino Unido",    "2022",    "#1f4e79", 0.40, 25.0, False, "Reino Unido 2022\n(25 % hasta p40)",    (0.03, -8)),
    ("Reino Unido",    "2022",    "#1f4e79", 0.80, 60.0, False, "Reino Unido 2022\n(40 % sobre p80)",    (0.02, -8)),
    ("Estados Unidos", "2019",    "#c00000", 0.80, 70.3, False, "EE.UU. 2019\n(~30 % sobre p80)",        (0.02, 2)),
    ("Brasil",         "2022",    "#2e7d32", 0.80, 85.0, True,  "Brasil, Colombia y Sudafrica\n(<15 % sobre p80)", (0.02, 1)),
]
cur = {"principal": CUR22, "solo_confiable": CUR22c}

fig, axes = plt.subplots(1, 2, figsize=(11.4, 5.0))
for ax, idx in zip(axes, ["AIOE", "C-AIOE"]):
    ax.plot([0, 1], [0, 100], color="#a8a8a8", lw=1.0, ls=(0, (4, 3)),
            label="Referencia: reparto uniforme (45 grados)")
    ax.plot(100 * cur["principal"][idx]["pct"], 100 * cur["principal"][idx]["acum"],
            color="#1a1a1a", lw=1.9, label="Argentina 2022 (principal)")
    ax.plot(100 * cur["solo_confiable"][idx]["pct"], 100 * cur["solo_confiable"][idx]["acum"],
            color="#6f6f6f", lw=1.5, ls=(0, (3, 1.6)), zorder=4,
            label="Argentina 2022 (solo códigos confiables)")
    ax.set_xlim(0, 100); ax.set_ylim(0, 100)
    ax.set_xticks(range(0, 101, 20)); ax.set_yticks(range(0, 101, 20))
    ax.xaxis.set_major_formatter(PercentFormatter(decimals=0))
    ax.yaxis.set_major_formatter(PercentFormatter(decimals=0))
    ax.set_xlabel("Percentil del índice entre las 583 ocupaciones CIUO-08 de 4 dígitos")
    ax.grid(lw=0.4, alpha=0.35); ax.set_axisbelow(True)
    for x, y, et in [(40, 0, "p40"), (80, 0, "p80")]:
        ax.axvline(x, color="#e0e0e0", lw=0.8, zorder=0)
        ax.text(x + 0.6, 1.5, et, fontsize=7, color="#8a8a8a")

axes[0].set_ylabel("Participación acumulada del empleo")
axes[0].set_title("(a) AIOE: exposición sin ajustar", loc="left", pad=7)
axes[1].set_title("(b) C-AIOE: exposición ajustada por complementariedad", loc="left", pad=7)
ax = axes[0]
for pais, anio, color, x, y, cota, txt, (dx, dy) in PUNTOS:
    ax.plot(100 * x, y, marker="o", ms=6.5, mfc=("white" if cota else color),
            mec=color, mew=1.5, ls="none", zorder=5)
    ax.annotate(txt, xy=(100 * x, y), xytext=(100 * (x + dx), y + dy),
                fontsize=7.2, color=color, va="center", ha="left", zorder=6)
axes[0].legend(loc="lower right", frameon=False)
axes[1].text(0.02, 0.98,
             "Pizzinelli et al. (2023) no publica valores numéricos por país para el C-AIOE:\n"
             "el texto solo describe que las diferencias entre países se reducen y que el\n"
             "Reino Unido se mantiene en el extremo derecho e India en el izquierdo.",
             transform=axes[1].transAxes, fontsize=7.2, color="#555555",
             va="top", ha="left")
fig.suptitle("Distribución acumulada del empleo por exposición ocupacional a la IA: Argentina y comparación internacional",
             fontsize=11.5, x=0.012, ha="left", y=1.02)
fig.text(0.012, -0.10,
         "Fuentes: elaboración propia sobre EPH (INDEC, 2do trimestre 2022), con asignación fraccional del empleo a celdas CIUO-08 (matriz de correspondencia\n"
         "de dos ondas, 2015 T1 y T2, restringida al universo validado de 443 códigos CNO).\n"
         "Índices AIOE, complementariedad θ y C-AIOE: Pizzinelli et al. (2023), archivo AIOE_CAIOE_theta_for_sharing.xlsx. Los puntos de los demás países son los valores\n"
         "citados en el texto de Pizzinelli et al. (2023), Secc. 4.1 (Figura 4a): Reino Unido LFS 2022, Brasil PNAD Contínua 2022, EE.UU. ACS 2019, Colombia GEIH 2022,\n"
         "Sudáfrica LMDSA 2019, India PLFS 2018-19. El eje x se calcula sobre las 583 ocupaciones CIUO-08 de 4 dígitos con puntaje (sin militares), no sobre las ocupaciones\n"
         "presentes en la Argentina. India está clasificada a 3 dígitos ISCO-08, así que su punto no es estrictamente comparable. Los círculos huecos indican cotas (<15 %).\n"
         "Panel (b): la curva argentina es propia; no hay valores publicados por país para superponer.",
         fontsize=6.9, color="#555555", va="top", ha="left")
fig.tight_layout(rect=[0, 0.02, 1, 0.98])
basura = []
for dest in DESTINOS:
    dest.mkdir(parents=True, exist_ok=True)
    base = dest / "fig_pizzinelli_fig4_aioe_caioe"
    fig.savefig(base.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")
    fig.savefig(base.with_suffix(".png"), dpi=300, bbox_inches="tight", facecolor="white")
    basura += [base.with_suffix(".pdf"), base.with_suffix(".png")]
plt.close(fig)
log("\nfigura 4.1 escrita en:\n  " + "\n  ".join(str(p) for p in basura))


# ------------------------------------------------------------ figura 4.2 (celda 69 del notebook)
fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
for ax, idx in zip(axes, ["AIOE", "C-AIOE"]):
    dd = CUR22[idx]
    ax.plot(dd["pct"], dd["acum"], color="#1a1a1a", lw=1.8, label="Argentina 2022")
    ax.plot([0, 1], [0, 1], color="#999999", lw=.8, ls="--", label="Referencia 45 grados")
    ax.set_xlabel(f"Percentil del {idx} entre CIUO-08 de 4 dígitos "
                  f"(universo, n={len(uref)})", fontsize=8.5)
    ax.set_title(idx, fontsize=10.5, loc="left", pad=8)
    for lado in ["top", "right"]:
        ax.spines[lado].set_visible(False)
    ax.grid(lw=.4, alpha=.3); ax.set_axisbelow(True)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1)
axes[0].set_ylabel("Participación acumulada del empleo", fontsize=9)
axes[0].legend(fontsize=8, frameon=False, loc="upper left")
fig.suptitle("Argentina: distribución acumulada del empleo por exposición a la IA",
             fontsize=11.5, x=0.02, ha="left", y=1.01)
fig.text(0.02, -0.05,
         "Nota: elaboración propia sobre EPH (INDEC, 2do trim. 2022) con asignación fraccional del empleo a celdas CIUO-08, con la matriz de correspondencia\n"
         "de dos ondas (2015 T1 + T2) restringida al universo validado de 443 códigos CNO. Los percentiles del eje x se calculan sobre las 583 ocupaciones\n"
         "CIUO-08 con puntaje, no solo las presentes en Argentina. Índices: Pizzinelli et al. (2023).",
         fontsize=7.3, color="#555555", va="top")
fig.tight_layout(rect=[0, 0.05, 1, 0.97])
rutas42 = []
for dest in DESTINOS:
    base = dest / "fig_curva_acumulada_caioe"
    fig.savefig(base.with_suffix(".png"), dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(base.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")
    rutas42 += [base.with_suffix(".png"), base.with_suffix(".pdf")]
plt.close(fig)
log("figura 4.2 escrita en:\n  " + "\n  ".join(str(p) for p in rutas42))


# ------------------------------------------------------------------------------- verificacion 3
# los cuatro cortes de la curva dibujada, tal como los cita el texto del capitulo
ver["cortes_dibujados_2022"] = {
    idx: {"bajo_p40_pct": round(ARG22[idx]["p40"], 2), "sobre_p80_pct": round(ARG22[idx]["p80"], 2),
          "hasta_p10_pct": round(ARG22[idx]["p10"], 2), "sobre_p90_pct": round(ARG22[idx]["sob90"], 2)}
    for idx in ("AIOE", "C-AIOE")}
ver["robustez_2022"] = {
    idx: {"bajo_p40_pct": round(ARG22c[idx]["p40"], 2), "sobre_p80_pct": round(ARG22c[idx]["p80"], 2)}
    for idx in ("AIOE", "C-AIOE")}
ver["bytes"] = {str(p.relative_to(T)): p.stat().st_size for p in basura + rutas42}
log("\n" + json.dumps(ver, indent=2, ensure_ascii=False))
(ENTREGA / "verificacion_figuras_4_1_4_2.json").write_text(
    json.dumps(ver, indent=2, ensure_ascii=False), encoding="utf-8")
log("\nOK")
