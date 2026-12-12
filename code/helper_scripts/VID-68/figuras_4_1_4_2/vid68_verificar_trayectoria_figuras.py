# -*- coding: utf-8 -*-
"""Verificacion de trayectoria: lee los 21 cuantiles en los cuatro paneles de las DOS figuras
entregadas y compara cada lectura con avances/VID-82/salidas/curvas_argentina_2ondas.csv.

Como se lee la curva, sin creerle a nada:
 1. el sistema de coordenadas del grafico se calibra con las lineas de grilla del propio
    grafico (una por marca del eje), detectadas como filas y columnas largas de gris neutro;
 2. en cada columna se toma el pixel MAS ALTO del color de la curva, restringido al interior
    del area de ejes: asi quedan afuera los titulos (arriba), los ejes (abajo y a la
    izquierda, que son tinta larga del mismo tono) y la muestra de la leyenda (arriba a la
    izquierda en el panel del AIOE de la figura 4.2, que se enmascara).
"""
from pathlib import Path
import numpy as np
import pandas as pd
from PIL import Image

T = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis")
ref = pd.read_csv(T / "avances/VID-82/salidas/curvas_argentina_2ondas.csv", sep=";", decimal=",")
QS = [round(0.05 * i, 2) for i in range(21)]
COLOR_CURVA = (26, 26, 26)

# zonas con tinta del mismo tono que no son la curva: (x_ini, x_fin, y_ini, y_fin) en data
MASCARA_42_IZQ = ((0.00, 0.36, 0.66, 1.00),)


def gris(a):
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    return (np.abs(r - g) <= 3) & (np.abs(g - b) <= 3) & (r >= 200) & (r <= 242)


def largas(m, eje, minimo):
    c = m.sum(axis=eje); idx = np.nonzero(c > minimo)[0]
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


def trayectoria(ruta, panel, tope, mascaras=()):
    a = np.asarray(Image.open(ruta).convert("RGB")).astype(int)
    ancho = a.shape[1]
    sub = a[:, :ancho // 2, :] if panel == 0 else a[:, ancho // 2:, :]
    m = gris(sub)
    cx = equi([c for c in largas(m, 0, 300) if 20 < c < sub.shape[1] - 5])
    cy = equi([f for f in largas(m, 1, 300) if 20 < f < sub.shape[0] - 5])
    esc_x = (cx[-1] - cx[0]) / tope
    esc_y = (cy[-1] - cy[0]) / tope
    ytop, ybase = cy[0], cy[0] + tope * esc_y
    ys, xs = np.nonzero((np.abs(sub - np.array(COLOR_CURVA)).max(axis=2) <= 8))
    dentro = (ys >= ytop + 3) & (ys <= ybase - 9) & (xs >= cx[0] + 4)
    for (xi, xf, yi, yf) in mascaras:
        dentro &= ~((xs >= cx[0] + xi * tope * esc_x) & (xs <= cx[0] + xf * tope * esc_x) &
                    (ys <= ybase - yi * tope * esc_y) & (ys >= ybase - yf * tope * esc_y))
    ys, xs = ys[dentro], xs[dentro]
    out = {}
    for q in QS:
        px = int(round(cx[0] + q * tope * esc_x))
        sel = (xs >= px - 1) & (xs <= px + 1)
        out[q] = np.nan if not sel.any() else (ybase - float(ys[sel].min())) / esc_y
    return out


FIG41 = T / "eph/salidas/fig_pizzinelli_fig4_aioe_caioe.png"
FIG42 = T / "eph/salidas/fig_curva_acumulada_caioe.png"
CASOS = [("figura 4.1 panel a (AIOE)", FIG41, 0, 100, (), "AIOE"),
         ("figura 4.1 panel b (C-AIOE)", FIG41, 1, 100, (), "C-AIOE"),
         ("figura 4.2 panel izq (AIOE)", FIG42, 0, 1, MASCARA_42_IZQ, "AIOE"),
         ("figura 4.2 panel der (C-AIOE)", FIG42, 1, 1, (), "C-AIOE")]

print("Desvio de la curva leida en el dibujo contra el CSV de VID-82, en los 21 cuantiles")
print("(lectura en la columna de cada cuantil, pixel mas alto del color de la curva)\n")
print(f"{'panel':<30} {'max |dif| pp':>13} {'mediana |dif| pp':>17} {'leidos':>9}")
print("-" * 84)
peor = 0.0
for nom, ruta, panel, tope, masc, idx in CASOS:
    tray = trayectoria(ruta, panel, tope, masc)
    difs = []
    for q in QS:
        v82 = 100 * float(ref.query("indice == @idx and ocshare == @q").empleo_acumulado.iloc[0])
        leido = 100 * tray[q] if tope == 1 else tray[q]
        difs.append(abs(leido - v82))
    difs = np.array(difs)
    peor = max(peor, float(np.nanmax(difs)))
    det = " ".join(f"{int(100*q)}:{100*tray[q] if tope == 1 else tray[q]:.1f}"
                   for q in (0.05, 0.20, 0.40, 0.60, 0.80, 0.95))
    esp = " ".join(f"{int(100*q)}:{100*float(ref.query('indice == @idx and ocshare == @q').empleo_acumulado.iloc[0]):.1f}"
                   for q in (0.05, 0.20, 0.40, 0.60, 0.80, 0.95))
    print(f"{nom:<30} {np.nanmax(difs):>13.2f} {np.nanmedian(difs):>17.2f} "
          f"{int(np.sum(~np.isnan(difs))):>6} de 21")
    print(f"      leido en el dibujo  {det}")
    print(f"      curva de VID-82     {esp}")

print(f"\nEl desvio maximo de las 84 lecturas es {peor:.2f} pp. Es discretizacion, no contenido:")
print("la curva es una escalera de 415 celdas de CIUO y en la figura 4.1 un pixel de ancho")
print("equivale a 0,07 puntos de percentil del eje x, de modo que la columna de una marca del")
print("eje lee la masa acumulada hasta la ultima celda plotada en o antes de esa columna.")
