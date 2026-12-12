# -*- coding: utf-8 -*-
"""
VID-17 - Figura estilo Figura 4 de Pizzinelli et al. (2023) para Argentina (EPH 2022 T2),
panel (a) AIOE y panel (b) C-AIOE, con los puntos de comparacion internacional que el
paper publica en el texto. PDF vectorial, tipografia y colores consistentes, espanol.
"""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

MI  = Path("/home/lucas/tesis-agentes/VID-17")
SAL = MI / "salidas"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.titlesize": 10.5,
    "axes.labelsize": 9.5,
    "legend.fontsize": 8,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.dpi": 120,
})

# ------------------------------------------------------------------ curvas propias (2022)
# Se leen las curvas por combinacion si existen (salida directa de repro_fig4_pizzinelli.py);
# si ya se corrio consolidar_y_entregar.py, las 8 quedan en un solo archivo largo.
_consolidado = SAL / "tabla_percentiles_curvas_completas.csv"
_largo = pd.read_csv(_consolidado, sep=";", decimal=",") if _consolidado.exists() else None

cur = {}
for muestra in ["principal", "solo_confiable"]:
    for idx in ["AIOE", "C-AIOE"]:
        f = SAL / f"tabla_percentiles_curva_2022_{muestra}_{idx.replace('-','')}.csv"
        if f.exists():
            d = pd.read_csv(f, sep=";", decimal=",")
        else:
            if _largo is None:
                raise FileNotFoundError(
                    "No hay curvas: correr primero repro_fig4_pizzinelli.py")
            d = _largo.query("anio == 2022 and muestra == @muestra and indice == @idx")[["pct", "acum"]]
        assert len(d) > 100, f"curva vacia: {muestra} {idx}"
        cur[(muestra, idx)] = d

# ------------------------------------------------- puntos publicados por Pizzinelli (Fig. 4a)
# (x = percentil, y_acum = participacion acumulada del empleo hasta ese percentil, %)
PUNTOS = [
    # pais, anio, color, x, y_acum, es_cota, etiqueta, offset
    ("India",          "2018-19", "#e07b00", 0.40, 70.0, False, "India 2018-19\n(70 % hasta p40)",        (0.03, 2)),
    ("Brasil",         "2022",    "#2e7d32", 0.40, 50.0, False, "Brasil 2022\n(50 % hasta p40)",         (0.03, 1)),
    ("Reino Unido",    "2022",    "#1f4e79", 0.40, 25.0, False, "Reino Unido 2022\n(25 % hasta p40)",    (0.03, -8)),
    ("Reino Unido",    "2022",    "#1f4e79", 0.80, 60.0, False, "Reino Unido 2022\n(40 % sobre p80)",    (0.02, -8)),
    ("Estados Unidos", "2019",    "#c00000", 0.80, 70.3, False, "EE.UU. 2019\n(~30 % sobre p80)",        (0.02, 2)),
    ("Brasil",         "2022",    "#2e7d32", 0.80, 85.0, True,  "Brasil, Colombia y Sudafrica\n(<15 % sobre p80)", (0.02, 1)),
]

fig, axes = plt.subplots(1, 2, figsize=(11.4, 5.0))

for ax, idx in zip(axes, ["AIOE", "C-AIOE"]):
    ax.plot([0, 1], [0, 100], color="#a8a8a8", lw=1.0, ls=(0, (4, 3)),
            label="Referencia: reparto uniforme (45 grados)")
    ax.plot(100 * cur[("principal", idx)]["pct"], 100 * cur[("principal", idx)]["acum"],
            color="#1a1a1a", lw=1.9, label="Argentina 2022 (principal)")
    ax.plot(100 * cur[("solo_confiable", idx)]["pct"], 100 * cur[("solo_confiable", idx)]["acum"],
            color="#6f6f6f", lw=1.5, ls=(0, (3, 1.6)), zorder=4,
            label="Argentina 2022 (solo códigos confiables)")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.set_xticks(range(0, 101, 20))
    ax.set_yticks(range(0, 101, 20))
    ax.xaxis.set_major_formatter(PercentFormatter(decimals=0))
    ax.yaxis.set_major_formatter(PercentFormatter(decimals=0))
    ax.set_xlabel("Percentil del índice entre las 583 ocupaciones CIUO-08 de 4 dígitos")
    ax.grid(lw=0.4, alpha=0.35)
    ax.set_axisbelow(True)
    for x, y, et in [(40, 0, "p40"), (80, 0, "p80")]:
        ax.axvline(x, color="#e0e0e0", lw=0.8, zorder=0)
        ax.text(x + 0.6, 1.5, et, fontsize=7, color="#8a8a8a")

axes[0].set_ylabel("Participación acumulada del empleo")
axes[0].set_title("(a) AIOE: exposición sin ajustar", loc="left", pad=7)
axes[1].set_title("(b) C-AIOE: exposición ajustada por complementariedad", loc="left", pad=7)

# puntos internacionales: solo el panel (a) tiene valores publicados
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
         "Fuentes: elaboración propia sobre EPH (INDEC, 2do trimestre 2022), con asignación fraccional del empleo a celdas CIUO-08 (matriz validada).\n"
         "Índices AIOE, complementariedad θ y C-AIOE: Pizzinelli et al. (2023), archivo AIOE_CAIOE_theta_for_sharing.xlsx. Los puntos de los demás países son los valores\n"
         "citados en el texto de Pizzinelli et al. (2023), Secc. 4.1 (Figura 4a): Reino Unido LFS 2022, Brasil PNAD Contínua 2022, EE.UU. ACS 2019, Colombia GEIH 2022,\n"
         "Sudáfrica LMDSA 2019, India PLFS 2018-19. El eje x se calcula sobre las 583 ocupaciones CIUO-08 de 4 dígitos con puntaje (sin militares), no sobre las ocupaciones\n"
         "presentes en la Argentina. India está clasificada a 3 dígitos ISCO-08, así que su punto no es estrictamente comparable. Los círculos huecos indican cotas (<15 %).\n"
         "Panel (b): la curva argentina es propia; no hay valores publicados por país para superponer.",
         fontsize=6.9, color="#555555", va="top", ha="left")

fig.tight_layout(rect=[0, 0.02, 1, 0.98])
base = SAL / "fig_pizzinelli_fig4_aioe_caioe"
fig.savefig(base.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")
fig.savefig(base.with_suffix(".png"), dpi=300, bbox_inches="tight", facecolor="white")
print("Figura guardada:", base.with_suffix(".pdf"), "y", base.with_suffix(".png"))
print("Filas de las curvas:", {k: len(v) for k, v in cur.items()})
