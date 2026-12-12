#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
06_figuras.py - Etapa 6: Figura 4 (comparacion internacional) y tabla de percentiles.

Que invoca (en su ubicacion actual, sin copiar ni editar)
--------------------------------------------------------
  1. `avances/VID-17/repro_fig4_pizzinelli.py` (ticket VID-17): reproduce la Figura 4 de
     Pizzinelli et al. (2023) para Argentina. Calcula el eje x como percentil del indice
     sobre las 583 ocupaciones CIUO-08 de 4 digitos con puntaje (universo de referencia, sin
     militares; NUNCA sobre las ocupaciones presentes en Argentina) y el eje y como
     participacion acumulada del empleo argentino, con asignacion fraccional sobre la matriz
     validada. Escribe las tablas de percentiles y las 8 curvas por combinacion.
  2. `avances/VID-17/fig_pizzinelli_fig4.py` (ticket VID-17): la figura vectorial en espanol,
     dos paneles (AIOE y C-AIOE) con los puntos publicados de Reino Unido, EE.UU., Brasil,
     India y Colombia/Sudafrica.

Ademas la etapa consolida las 8 curvas en un unico CSV. Esa consolidacion es la unica parte de
`avances/VID-17/consolidar_y_entregar.py` que el pipeline replica en vez de invocar: ese script
copia los productos a `eph/salidas/` del proyecto y el pipeline tiene prohibido escribir ahi
(el original sigue siendo la via de entrega a OneDrive).

Especificacion de la matriz
---------------------------
Con la matriz de una onda (default) los dos scripts se invocan como siempre: leen la matriz de
la copia local y escriben en `~/tesis-agentes/VID-17/salidas`.

Con `TESIS_MATRIZ=dos_ondas` hay que cambiarles el insumo y el destino, y los dos scripts no
exponen `main()` (tienen el codigo a nivel de modulo), asi que `_aislamiento.py` no alcanza: se
los corre con `_sandbox.py`, que redirige en memoria la lectura de la matriz y la escritura de
los productos hacia el directorio de corrida, sin tocar los originales del ticket.

Salidas
-------
    run/06_figuras/tabla_percentiles_argentina.csv                   percentiles propios
    run/06_figuras/tabla_percentiles_comparacion_internacional.csv   tabla comparativa
    run/06_figuras/tabla_percentiles_curvas_completas.csv            8 curvas consolidadas
    run/06_figuras/fig_pizzinelli_fig4_aioe_caioe.pdf/.png           figura vectorial
    run/06_figuras/reporte.json, log.txt
    (con TESIS_MATRIZ=dos_ondas, ademas run/06_figuras/salidas_vid17/ con los productos crudos)

Uso
---
    .venv/bin/python pipeline/06_figuras.py [--dry-run]

Decision metodologica (VID-17 / VID-16)
--------------------------------------
El ano de comparacion internacional es 2022 (Brasil en Pizzinelli es PNAD Continua 2022), no
2015: el crosswalk se estima sobre 2015_T2 y se aplica sobre 2022. Los puntos de los otros
paises son los valores citados en el texto del paper (no sus curvas completas) y India esta
clasificada a 3 digitos ISCO-08, asi que su punto no es estrictamente comparable: ambas cosas
estan declaradas en la nota al pie de la figura.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _comun as C  # noqa: E402
import _matriz as M  # noqa: E402
import _sandbox as SB  # noqa: E402

ETAPA = C.Etapa("06", "figuras", "Figura 4 y tabla de percentiles (comparacion internacional)",
                ticket="VID-17")

# Destino fijo con el que los scripts de VID-17 estan escritos (no se editan).
SALIDAS_VID17_ORIGINAL = C.RAIZ / "VID-17" / "salidas"
CONSOLIDADO = "tabla_percentiles_curvas_completas.csv"
PRODUCTOS = [
    "tabla_percentiles_argentina.csv",
    "tabla_percentiles_comparacion_internacional.csv",
    CONSOLIDADO,
    "fig_pizzinelli_fig4_aioe_caioe.pdf",
    "fig_pizzinelli_fig4_aioe_caioe.png",
]


def carpeta_productos(etapa: C.Etapa) -> Path:
    """Carpeta donde viven los productos de VID-17 en esta corrida.

    Con la matriz de una onda es la carpeta del propio ticket; con la de dos ondas, un
    subdirectorio del directorio de corrida (para no pisar los productos de la ola 1).
    """
    if M.es_dos_ondas():
        return etapa.directorio / "salidas_vid17"
    return SALIDAS_VID17_ORIGINAL


def redirecciones() -> tuple[dict, dict]:
    """(lectura, escritura) del sandbox para la especificacion activa."""
    if not M.es_dos_ondas():
        return {}, {}
    destino = str(ETAPA.directorio / "salidas_vid17")
    lectura = {
        str(C.SALIDAS_COPIA / "matriz_CNO_CIUO_probabilidad.csv"): str(M.matriz_activa()),
        str(SALIDAS_VID17_ORIGINAL): destino,
    }
    escritura = {str(SALIDAS_VID17_ORIGINAL): destino}
    return lectura, escritura


def consolidar_curvas(etapa: C.Etapa, carpeta: Path) -> Path:
    """Une las 8 curvas por combinacion en un unico CSV (lo que hace consolidar_y_entregar.py)."""
    import pandas as pd

    partes = [pd.read_csv(f, sep=";", decimal=",")
              for f in sorted(carpeta.glob("tabla_percentiles_curva_*.csv"))]
    if not partes:
        etapa.avisar("no hay curvas por combinacion para consolidar")
        return etapa.directorio / CONSOLIDADO
    curvas = pd.concat(partes, ignore_index=True)[["anio", "muestra", "indice", "pct", "acum"]]
    curvas = curvas.sort_values(["anio", "muestra", "indice", "pct"])
    if not (curvas["acum"].notna().all() and len(curvas) > 3000):
        etapa.avisar(f"curvas incompletas: {len(curvas)} filas con "
                     f"{int(curvas['acum'].isna().sum())} vacias")
    destino = etapa.directorio / CONSOLIDADO
    curvas.to_csv(destino, index=False, sep=";", decimal=",")
    # Con la matriz de dos ondas, el consolidado tambien queda en la carpeta de productos de
    # VID-17 de la corrida: `fig_pizzinelli_fig4.py` consulta `Path.exists()` sobre la ruta
    # original (no redirigida) y si el archivo no esta ahi intenta leerlo de la carpeta nueva.
    if M.es_dos_ondas() and carpeta != etapa.directorio:
        curvas.to_csv(carpeta / CONSOLIDADO, index=False, sep=";", decimal=",")
    etapa.log(f"  curvas consolidadas: {len(curvas)} filas de {len(partes)} combinaciones")
    return destino


def numeros_percentiles(etapa: C.Etapa, ruta: Path) -> None:
    """Percentiles propios de Argentina 2022 y control contra los numeros documentados."""
    import pandas as pd

    if not Path(ruta).is_file():
        etapa.avisar(f"no se genero {ruta.name}")
        return
    d = pd.read_csv(ruta, sep=";", decimal=",")
    d["valor"] = C.a_numero(d["valor_pct"])
    m = d[(d["anio"].astype(str) == "2022") & (d["muestra"] == "principal")]
    tabla = {}
    for indice in ("AIOE", "C-AIOE"):
        for metrica in ("acumulado_hasta_p40", "sobre_p80"):
            v = m[(m["indice"] == indice) & (m["metrica"] == metrica)]["valor"]
            if len(v):
                tabla[f"{indice}_{metrica}"] = round(float(v.iloc[0]), 2)
    etapa.numeros["percentiles_arg_2022_principal"] = tabla
    # Numeros documentados de la especificacion activa: ola 1 para `una_onda`; VID-64
    # (matriz de dos ondas, universo validado de 443 codigos) para `dos_ondas`.
    documentado = M.DOCUMENTADO[M.ESPECIFICACION]["argentina_2022_principal"]
    fuente = M.DOCUMENTADO[M.ESPECIFICACION]["fuente"]
    etapa.numeros["documentado_fuente"] = fuente
    for metrica, pos in (("acumulado_hasta_p40", 0), ("sobre_p80", 1)):
        for indice in ("AIOE", "C-AIOE"):
            esperado = documentado[indice][pos]
            obtenido = tabla.get(f"{indice}_{metrica}")
            if obtenido is None:
                continue
            etapa.log(f"  {indice} {metrica}: {obtenido} % (documentado: {esperado} %; {fuente})")
            if abs(obtenido - esperado) > 0.15:
                etapa.avisar(f"{indice} {metrica} = {obtenido} % pero {fuente} documenta "
                             f"{esperado} %: revisar antes de citarlo")
    etapa.numeros["filas_tabla_argentina"] = int(len(d))
    comp = ETAPA.directorio / "tabla_percentiles_comparacion_internacional.csv"
    if comp.is_file():
        etapa.numeros["filas_tabla_comparacion"] = C.filas(comp)


def main() -> int:
    ap = ETAPA.argumentos("reproduce la Figura 4 y la tabla de percentiles")
    args = ap.parse_args()
    ETAPA.usar(args)
    C.exigir(C.SCRIPTS_OLA1["vid17_repro_fig4"], "script de VID-17 (repro_fig4_pizzinelli.py)")
    C.exigir(C.SCRIPTS_OLA1["vid17_figura_fig4"], "script de VID-17 (fig_pizzinelli_fig4.py)")

    ETAPA.log(f"  especificacion de la matriz: {M.TITULOS[M.ESPECIFICACION]}")
    ETAPA.numeros["especificacion_matriz"] = M.ESPECIFICACION
    ETAPA.numeros["matriz_activa"] = M.resumen()
    if M.es_dos_ondas():
        M.exigir_insumos()
    carpeta = carpeta_productos(ETAPA)
    ETAPA.numeros["carpeta_productos_vid17"] = str(carpeta)

    if ETAPA.dry_run:
        ETAPA.planear(f"correria {C.SCRIPTS_OLA1['vid17_repro_fig4']} (cwd {SALIDAS_VID17_ORIGINAL.parent})")
        if M.es_dos_ondas():
            ETAPA.planear("con _sandbox: matriz de dos ondas como insumo y productos "
                          f"redirigidos a {carpeta}")
        ETAPA.planear(f"consolidaria las 8 curvas en {ETAPA.directorio / CONSOLIDADO}")
        ETAPA.planear(f"correria {C.SCRIPTS_OLA1['vid17_figura_fig4']} (figura vectorial)")
        ETAPA.planear("cotejaria las tablas contra avances/VID-17 y eph/salidas")
        return ETAPA.terminar("SIMULADO")

    ETAPA.bloque("1. TABLAS DE PERCENTILES (VID-17)")
    script_repro = C.SCRIPTS_OLA1["vid17_repro_fig4"]
    if M.es_dos_ondas():
        lectura, escritura = redirecciones()
        ETAPA.log("  corrida con _sandbox (los scripts de VID-17 no exponen main())")
        with ETAPA.medir("vid17 repro_fig4_pizzinelli.py (sandbox, matriz de dos ondas)"):
            rc = SB.ejecutar(script_repro, lectura=lectura, escritura=escritura,
                             cwd=script_repro.parent, log=ETAPA.log)
        ETAPA.log(f"    -> rc={rc}")
        productos_ok = all((carpeta / n).is_file() for n in
                           ("tabla_percentiles_argentina.csv",
                            "tabla_percentiles_comparacion_internacional.csv"))
        if rc != 0 and productos_ok:
            ETAPA.advertir(
                f"repro_fig4_pizzinelli.py salio con codigo {rc} pero dejo TODOS sus productos: "
                f"las guardas finales del script comparan los percentiles de 2022 contra los "
                f"valores documentados de la matriz de una onda (42,5 / 25,9 / 41,1 / 25,2) y con "
                f"la matriz de dos ondas son 43,0 / 24,8 / 42,8 / 25,4. Ese chequeo interno no "
                f"aplica a esta especificacion; los numeros se controlan aparte contra VID-64 "
                f"en el bloque 4")
        elif rc != 0:
            ETAPA.avisar(f"repro_fig4_pizzinelli.py devolvio codigo {rc} en el sandbox")
    else:
        ETAPA.correr([C.PYTHON, script_repro], cwd=script_repro.parent,
                     descripcion="vid17 repro_fig4_pizzinelli.py")

    ETAPA.bloque("2. CONSOLIDADO DE LAS 8 CURVAS")
    with ETAPA.medir("consolidacion de curvas (equivalente a consolidar_y_entregar.py)"):
        consolidar_curvas(ETAPA, carpeta)

    ETAPA.bloque("3. FIGURA VECTORIAL (VID-17)")
    script_fig = C.SCRIPTS_OLA1["vid17_figura_fig4"]
    if M.es_dos_ondas():
        lectura, escritura = redirecciones()
        with ETAPA.medir("vid17 fig_pizzinelli_fig4.py (sandbox)"):
            rc = SB.ejecutar(script_fig, lectura=lectura, escritura=escritura,
                             cwd=script_fig.parent, log=ETAPA.log)
        ETAPA.log(f"    -> rc={rc}")
        if rc != 0 and (carpeta / "fig_pizzinelli_fig4_aioe_caioe.pdf").is_file():
            ETAPA.advertir(f"fig_pizzinelli_fig4.py salio con codigo {rc} pero la figura "
                           f"vectorial quedo escrita: revisar el log del sandbox")
        elif rc != 0:
            ETAPA.avisar(f"fig_pizzinelli_fig4.py devolvio codigo {rc} en el sandbox")
    else:
        ETAPA.correr([C.PYTHON, script_fig], cwd=script_fig.parent,
                     descripcion="vid17 fig_pizzinelli_fig4.py")

    ETAPA.bloque("4. PRODUCTOS Y NUMEROS")
    for nombre in PRODUCTOS:
        origen = ETAPA.directorio / nombre if nombre == CONSOLIDADO else carpeta / nombre
        ETAPA.producto(origen)
    # Copia al directorio de corrida: los scripts escriben en su propia carpeta (la del ticket
    # con la matriz de una onda; un subdirectorio de la corrida con la de dos ondas).
    copiados = C.copiar_productos(
        [(ETAPA.directorio / n) if n == CONSOLIDADO else (carpeta / n) for n in PRODUCTOS],
        ETAPA.directorio)
    ETAPA.numeros["archivos_en_el_directorio_de_corrida"] = len(copiados)
    numeros_percentiles(ETAPA, carpeta / "tabla_percentiles_argentina.csv")
    ETAPA.numeros["figura_pdf_bytes"] = (
        (carpeta / "fig_pizzinelli_fig4_aioe_caioe.pdf").stat().st_size
        if (carpeta / "fig_pizzinelli_fig4_aioe_caioe.pdf").is_file() else None)

    ETAPA.bloque("5. COTEJO CON LOS PRODUCTOS ENTREGADOS DE LA OLA 1")
    # Las tablas se cotejan por contenido (clave + columnas numericas); las figuras por sha, que
    # cambia siempre por los metadatos del PDF y por eso se reporta como nota, no como problema.
    TABLAS = {
        "tabla_percentiles_argentina.csv": (
            ["anio", "escenario", "muestra", "indice", "metrica"],
            ["valor_pct", "n_ocupaciones_con_empleo", "sin_percentil_pct",
             "cobertura_crosswalk_pct"]),
        "tabla_percentiles_comparacion_internacional.csv": (
            ["pais", "anio", "indice", "muestra"], ["bajo_p40", "sobre_p80"]),
        CONSOLIDADO: (["anio", "muestra", "indice", "pct"], ["acum"]),
    }
    for nombre in PRODUCTOS:
        nuevo = ETAPA.directorio / nombre if nombre == CONSOLIDADO else carpeta / nombre
        for etiqueta, carpeta_ref in (("avances/VID-17", C.AVANCES / "VID-17"),
                                      ("eph/salidas", C.SALIDAS_PROYECTO)):
            referencia = carpeta_ref / nombre
            if nombre in TABLAS:
                claves, columnas = TABLAS[nombre]
                reg = C.comparar_tabla(nuevo, referencia, claves=claves, columnas=columnas,
                                       etiqueta=f"{nombre} vs {etiqueta}")
            else:
                reg = ETAPA.comparar(f"{nombre} vs {etiqueta}", nuevo, referencia)
                reg["estado"] = reg["estado"] if reg["estado"] != "difiere" else "difiere_en_bytes"
            ETAPA.comparaciones.append(reg)
            ETAPA.log(f"    cotejo {nombre} vs {etiqueta}: {reg['estado']} "
                      f"(max dif {reg.get('max_dif', '-')})")
    problemas = [c for c in ETAPA.comparaciones
                 if c["estado"] in ("difiere_en_valores", "difiere_en_filas", "difiere_en_forma")]
    ETAPA.numeros["cotejos_que_difieren"] = [c["etiqueta"] for c in ETAPA.comparaciones
                                            if c["estado"] != "identico"]
    ETAPA.numeros["tablas_idénticas_o_nuevas"] = sum(
        1 for c in ETAPA.comparaciones if c["estado"] == "identico")
    for c in problemas:
        if M.es_dos_ondas():
            ETAPA.advertir(
                f"cotejo {c['etiqueta']}: {c['estado']} (max dif {c.get('max_dif')}): esperado, "
                f"la corrida usa la matriz de dos ondas (443 codigos CNO) en lugar de la de "
                f"2015 T2 (394). Diferencia atribuida al cambio de insumo")
        else:
            ETAPA.avisar(f"cotejo {c['etiqueta']}: {c['estado']} (max dif {c.get('max_dif')})")
    return ETAPA.terminar()


if __name__ == "__main__":
    sys.exit(main())
