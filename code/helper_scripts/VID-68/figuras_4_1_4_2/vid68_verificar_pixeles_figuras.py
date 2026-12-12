# -*- coding: utf-8 -*-
"""Verificacion independiente de las figuras 4.1 y 4.2 regeneradas (VID-68).

Abre el .png ENTREGADO (no el script que lo dibujo) y mide en pixeles donde esta la curva
argentina (color #1a1a1a). El sistema de coordenadas del grafico se calibra con las lineas
de grilla de los ejes (colores gris claro, una por cada marca del eje), que se detectan como
columnas y filas largas de gris neutro. Despues compara el valor leido en el dibujo con el
que impone avances/VID-82/salidas/curvas_argentina_2ondas.csv.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from PIL import Image

T = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis")
V82 = T / "avances/VID-82/salidas/curvas_argentina_2ondas.csv"
FIG41 = T / "eph/salidas/fig_pizzinelli_fig4_aioe_caioe.png"
FIG42 = T / "eph/salidas/fig_curva_acumulada_caioe.png"

ref = pd.read_csv(V82, sep=";", decimal=",")


def valor(idx, q):
    return 100 * float(ref.query("indice == @idx and ocshare == @q").empleo_acumulado.iloc[0])


def gris_neutro(a):
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    return (np.abs(r - g) <= 3) & (np.abs(g - b) <= 3) & (r >= 200) & (r <= 242)


def lineas(m, eje, minimo):
    """Devuelve los centros en pixeles de las lineas largas (columnas si eje=1, filas si eje=0)."""
    cuenta = m.sum(axis=eje)
    idx = np.nonzero(cuenta > minimo)[0]
    grupos, act = [], [idx[0]] if len(idx) else []
    for v in idx[1:]:
        if v - act[-1] <= 2:
            act.append(v)
        else:
            grupos.append(act); act = [v]
    if act:
        grupos.append(act)
    return [float(np.mean(g)) for g in grupos]


def leer_curva(a, color, x0, ytop, tope, esc_x, esc_y, xdata, excluir=None):
    """Lee la curva en la columna de xdata: pixel mas alto del color, dentro del area de ejes."""
    px = int(round(x0 + xdata * esc_x))
    ybase = ytop + tope * esc_y                      # pixel de data 0
    ys, xs = np.nonzero((np.abs(a - np.array(color)).max(axis=2) <= 8))
    sel = (xs >= px - 1) & (xs <= px + 1) & (ys >= ytop - 2) & (ys <= ybase + 2)
    ys, xs = ys[sel], xs[sel]
    if excluir is not None:
        xr, yr = excluir
        if xdata < xr:
            sel = ys >= (ybase - yr * esc_y)
            ys, xs = ys[sel], xs[sel]
    if len(ys) == 0:
        return None, px
    ypix = ys.min()
    return (ybase - ypix) / esc_y, px


for ruta, nombre, color_curva, tope in ((FIG41, "FIGURA 4.1", (26, 26, 26), 100),
                                        (FIG42, "FIGURA 4.2", (26, 26, 26), 1)):
    im = Image.open(ruta).convert("RGB")
    a = np.asarray(im).astype(int)
    alto, ancho = a.shape[:2]
    print("=" * 78)
    print(f"{nombre}  ({ruta.relative_to(T)})  imagen {ancho}x{alto} px")
    print("=" * 78)
    mitad = ancho // 2
    for nom, idx, sub in (("panel a (AIOE)  ", "AIOE", a[:, :mitad, :]),
                          ("panel b (C-AIOE)", "C-AIOE", a[:, mitad:, :])):
        m = gris_neutro(sub)
        cols = [c for c in lineas(m, 0, 300) if 20 < c < sub.shape[1] - 5]
        filas = [f for f in lineas(m, 1, 300) if 20 < f < sub.shape[0] - 5]
        # de las lineas largas, las de grilla son las equiespaciadas; quedarse con las 6 mejores
        def equiespaciadas(v, n=6):
            v = np.array(sorted(v), float)
            if len(v) < n:
                return v
            mejor, err = None, 1e18
            for i in range(len(v) - n + 1):
                g = v[i:i + n]
                d = np.diff(g)
                e = d.std()
                if e < err:
                    err, mejor = e, g
            return mejor
        cx = equiespaciadas(cols)
        cy = equiespaciadas(filas)
        # data 0 en la primera, data tope en la sexta (marcas de 0 a tope en 5 intervalos)
        esc_x = (cx[-1] - cx[0]) / tope
        esc_y = (cy[-1] - cy[0]) / tope
        # la primera linea de grilla horizontal es la de arriba (data = tope) por eje y invertido
        ytop = cy[0]     # data tope
        print(f"\n{nom}: grilla x = {np.round(cx).astype(int).tolist()} px | "
              f"grilla y = {np.round(cy).astype(int).tolist()} px")
        print(f"   escala: {esc_x:.2f} px por unidad x | {esc_y:.2f} px por unidad y")
        for q in (0.40, 0.80):
            xd = tope * q
            val, px = leer_curva(sub, color_curva, cx[0], ytop, tope, esc_x, esc_y, xd,
                                 excluir=(0.35 * tope, 0.70 * tope) if tope == 1 else None)
            leido_pct = 100 * val if tope == 1 else val        # la figura 4.2 va en fraccion
            esperado_pct = valor(idx, q)                       # el CSV de VID-82 va en porcentaje
            print(f"   x = {int(100*q):>3} %  ->  leido en el dibujo {leido_pct:6.2f} %  |  "
                  f"curva de VID-82 {esperado_pct:6.2f} %  |  dif {abs(leido_pct-esperado_pct):.2f} pp "
                  f"(columna px={px})")
    print()
