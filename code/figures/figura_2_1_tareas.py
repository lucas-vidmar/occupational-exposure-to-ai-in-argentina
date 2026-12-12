#!/usr/bin/env python3
"""Figura 2.1: espacio de tareas del modelo de Acemoglu y Restrepo (2018a, 2019a).
Versión 2: parte de avances/devolucion-entrega-50/figura.py y agrega el corrimiento
de la frontera de tareas nuevas (N -> N'), que ilustra el efecto reinstauración."""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch

plt.rcParams["font.family"] = "Arial"

salida = sys.argv[1] if len(sys.argv) > 1 else "figura_2_1_tareas_v2.png"

N0, N1, N1p = 0.0, 1.0, 1.19         # N - 1, N y la nueva frontera N'
Istar, I, Iprime = 0.32, 0.45, 0.62
sigma = 3.0
exp = (sigma - 1) / sigma


def y(x):
    x = np.asarray(x, dtype=float)
    return np.where(x <= I, 1.0, 1.0 + 0.9 * (x - I) / (N1 - I))


def z(x):
    return y(x) ** exp


xs = np.linspace(N0, N1p, 1000)
zs = z(xs)
m1 = xs <= Istar
m2 = (xs > Istar) & (xs <= I)
m3 = (xs > I) & (xs <= N1)
m4 = xs > N1

fig, ax = plt.subplots(figsize=(7.4, 3.9))
ax.fill_between(xs[m1], 0, zs[m1], color="#8f8f8f", zorder=1)
ax.fill_between(xs[m2], 0, zs[m2], color="#bfbfbf", zorder=1)
ax.fill_between(xs[m3], 0, zs[m3], color="#e6e6e6", zorder=1)
ax.fill_between(xs[m4], 0, zs[m4], facecolor="white", edgecolor="#777777",
                hatch="///", lw=0, zorder=1)
ax.plot(xs[xs <= N1], zs[xs <= N1], color="#111111", lw=1.7, zorder=3)
ax.plot(xs[m4], zs[m4], color="#111111", lw=1.4, ls="--", zorder=3)

for xv, ls, lw in ((Istar, ":", 1.3), (I, "-", 1.5), (Iprime, "--", 1.2),
                   (N1, "-", 1.5), (N1p, "--", 1.2)):
    ax.axvline(xv, color="#333333", ls=ls, lw=lw, zorder=2)

flecha = dict(arrowstyle="-|>", mutation_scale=11, color="#111111", lw=1.2, zorder=4)
ax.add_patch(FancyArrowPatch((I, 1.38), (Iprime, 1.38), **flecha))
ax.text((I + Iprime) / 2, 1.43, "automatización\nI → I′\n(desplazamiento)",
        ha="center", va="bottom", fontsize=8)
ax.add_patch(FancyArrowPatch((N1, 2.05), (N1p, 2.05), **flecha))
ax.text((N1 + N1p) / 2, 2.10, "tareas nuevas\nN → N′\n(reinstauración)",
        ha="center", va="bottom", fontsize=8)

caja = dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.85)
for xv, lab in ((Istar, "I*"), (I, "I"), (Iprime, "I′")):
    ax.text(xv + 0.008, 0.07, lab, ha="left", va="bottom", fontsize=9.5,
            style="italic", bbox=caja, zorder=5)
ax.text(N0 + 0.008, 0.07, "N − 1", ha="left", va="bottom", fontsize=9, bbox=caja, zorder=5)
ax.text(N1 - 0.008, 0.07, "N", ha="right", va="bottom", fontsize=9, bbox=caja, zorder=5)
ax.text(N1p - 0.008, 0.07, "N′", ha="right", va="bottom", fontsize=9, bbox=caja, zorder=5)

rl = dict(fontsize=8, ha="center", va="center", color="#111111",
          bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85), zorder=5)
ax.text(0.15, 0.60, "capital", **rl)
ax.text(0.385, 0.60, "automatizable\nno adoptado", **rl)
ax.text(0.80, 0.60, "solo trabajo", **rl)

ax.text(0.075, 1.06, "$A_K$", fontsize=9, ha="left", va="bottom")
ax.text(0.74, 1.62, "$A_L\\,\\gamma(x)$", fontsize=9, ha="left", va="bottom")

ax.set_xlim(N0, N1p + 0.01)
ax.set_ylim(0, 2.75)
ax.set_yticks([])
ax.set_xticks([])
for s in ("top", "right", "left"):
    ax.spines[s].set_visible(False)
ax.spines["bottom"].set_color("#111111")
ax.set_xlabel("Tareas indexadas, de la más antigua (N − 1) a la más nueva (N)", fontsize=9, labelpad=6)
ax.set_ylabel("Aporte de cada tarea\nal producto", fontsize=9)
fig.tight_layout()
fig.savefig(salida, dpi=200, bbox_inches="tight")
print("ok", salida)
