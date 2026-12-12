# -*- coding: utf-8 -*-
"""Mide la MISMA columna del grafico en las figuras heredadas (una onda) que quedaron en
avances/VID-47/figuras y en las figuras regeneradas (dos ondas). Misma recalibracion por
grilla en cada archivo, para que la comparacion sea lectura contra lectura.
"""
import numpy as np
from PIL import Image
from pathlib import Path

T = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis")


def gris(a):
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    return (np.abs(r - g) <= 3) & (np.abs(g - b) <= 3) & (r >= 200) & (r <= 242)


def largas(m, eje, minimo):
    c = m.sum(axis=eje)
    idx = np.nonzero(c > minimo)[0]
    if not len(idx):
        return []
    gr, act = [], [idx[0]]
    for v in idx[1:]:
        if v - act[-1] <= 2:
            act.append(v)
        else:
            gr.append(act); act = [v]
    gr.append(act)
    return [float(np.mean(g)) for g in gr]


def equi(v, n=6):
    v = np.array(sorted(v), float)
    if len(v) < n:
        return v
    mejor, err = None, 1e18
    for i in range(len(v) - n + 1):
        g = v[i:i + n]; e = np.diff(g).std()
        if e < err:
            err, mejor = e, g
    return mejor


def leer(ruta, panel, x_pct, tope, excluir=None):
    a = np.asarray(Image.open(ruta).convert("RGB")).astype(int)
    ancho = a.shape[1]
    sub = a[:, :ancho // 2, :] if panel == 0 else a[:, ancho // 2:, :]
    m = gris(sub)
    cx = equi([c for c in largas(m, 0, 300) if 20 < c < sub.shape[1] - 5])
    cy = equi([f for f in largas(m, 1, 300) if 20 < f < sub.shape[0] - 5])
    esc_x = (cx[-1] - cx[0]) / tope
    esc_y = (cy[-1] - cy[0]) / tope
    px = int(round(cx[0] + tope * x_pct * esc_x))
    ytop = cy[0]
    ybase = ytop + tope * esc_y
    ys, xs = np.nonzero((np.abs(sub - np.array([26, 26, 26])).max(axis=2) <= 8))
    sel = (xs >= px - 1) & (xs <= px + 1) & (ys >= ytop - 2) & (ys <= ybase + 2)
    ys = ys[sel]
    if excluir is not None and x_pct < excluir[0]:
        ys = ys[ys >= (ybase - excluir[1] * tope * esc_y)]
    if not len(ys):
        return None
    return 100 * (ybase - ys.min()) / (tope * esc_y)


PARES = [
    ("figura 4.1, panel a AIOE", "fig_pizzinelli_fig4_aioe_caioe.png", 0, 100, None),
    ("figura 4.1, panel b C-AIOE", "fig_pizzinelli_fig4_aioe_caioe.png", 1, 100, None),
    ("figura 4.2, panel izq AIOE", "fig_curva_acumulada_caioe.png", 0, 1, (0.38, 0.70)),
    ("figura 4.2, panel der C-AIOE", "fig_curva_acumulada_caioe.png", 1, 1, (0.38, 0.70)),
]
print("Lectura en la columna x = 40 % de cada panel (misma tecnica en los dos archivos)\n")
print(f"{'panel':<30} {'heredada VID-47 (1 onda)':>26} {'regenerada (2 ondas)':>22}")
print("-" * 82)
for nom, arch, panel, tope, exc in PARES:
    vieja = leer(T / f"avances/VID-47/figuras/{arch}", panel, 0.40, tope, exc)
    nueva = leer(T / f"eph/salidas/{arch}", panel, 0.40, tope, exc)
    print(f"{nom:<30} {vieja:>24.2f} %  {nueva:>20.2f} %")
print("\nValores documentados de la matriz de UNA onda (guardas de repro_fig4_pizzinelli.py):")
print("  AIOE bajo p40 = 42,5 % y C-AIOE bajo p40 = 41,1 %. Las regeneradas dan")
print("  43,0 % y 42,8 %, que es la tabla 4.2 del capitulo (matriz de dos ondas).")
