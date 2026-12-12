#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
04_panel.py - Etapa 4: panel ocupacion (CNO-2001) x trimestre, 2018Q1-2025Q4.

Que invoca
----------
`~/tesis-agentes/VID-23/script_panel.py` (ticket VID-23) tal como esta en disco. El script
escribe el panel en su propia carpeta (`VID-23/`), que es un archivo COMPARTIDO: otros agentes
lo estan leyendo mientras corre el pipeline. Por eso la etapa lo carga con `_aislamiento`,
reemplaza la constante `VID23` por el directorio de corrida y recien entonces llama a su
`main()`. La carpeta original de VID-23 queda intacta y sirve de referencia para el cotejo.

Que construye el script (y por lo tanto la etapa)
------------------------------------------------
Panel con una fila por ocupacion CNO de 5 digitos x trimestre: empleo ponderado (ln), salario
horario nominal y real (deflactado por IPC regional), horas semanales promedio (PP3E_TOT,
excluyendo el centinela 999 y valores > 84 h), tasa de informalidad (PP07H, asalariados) y de
cuentapropismo (CAT_OCUP), mas banderas de calidad por celda (`confiable`) y los n de cada
variable. El mapeo REGION EPH -> region del IPC regional se valida en la corrida (5.443
asalariados publicos / 18.626 privados en 2019_T2 como control).

Salidas
-------
    run/04_panel/panel_ocupacion_trimestre.parquet            panel completo (todas las celdas)
    run/04_panel/panel_ocupacion_trimestre_confiable.parquet  solo confiable == True
    run/04_panel/panel_ocupacion_trimestre.csv
    run/04_panel/qa_ondas.csv                                 QA por onda (cobertura, celdas faltantes)
    run/04_panel/ipc_regional_derivado.csv
    run/04_panel/reporte.json, log.txt

Uso
---
    .venv/bin/python pipeline/04_panel.py [--dry-run]

Decision metodologica (VID-23)
------------------------------
El panel es la unidad de la Seccion 5: ocupacion x trimestre, no persona. Los codigos con pocas
observaciones NO se filtran a priori (representan un % chico del empleo): se marcan con la
bandera `confiable` (retencion >= 0.80 y n_obs >= 10, el mismo umbral del notebook) y se
reportan dos escenarios, principal con todo y robustez solo con los confiables. El salario
horario es de asalariados (`P21 / (PP3E_TOT * 52/12)`), ponderado a nivel persona y deflactado
con el IPC de la region de esa persona; la agregacion del panel repondera por empleo, nunca
promedia celdas.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _aislamiento as A  # noqa: E402
import _comun as C  # noqa: E402
import _matriz as M  # noqa: E402

ETAPA = C.Etapa("04", "panel", "Panel ocupacion x trimestre 2018Q1-2025Q4", ticket="VID-23",
                pesada=True)

PRODUCTOS = [
    "panel_ocupacion_trimestre.parquet",
    "panel_ocupacion_trimestre_confiable.parquet",
    "panel_ocupacion_trimestre.csv",
    "qa_ondas.csv",
    "ipc_regional_derivado.csv",
]

# Referencias del cotejo: el panel de la ola 1 en la carpeta de trabajo, la copia entregada en
# avances/VID-23 y la que se publico en data/panel_ocupacion_trimestre/.
REFERENCIAS = [
    ("carpeta de trabajo VID-23", C.RAIZ / "VID-23" / "panel_ocupacion_trimestre.parquet"),
    ("avances/VID-23", C.AVANCES / "VID-23" / "panel_ocupacion_trimestre.parquet"),
    ("data/panel_ocupacion_trimestre", C.DATOS_PROYECTO / "panel_ocupacion_trimestre"
     / "panel_ocupacion_trimestre.parquet"),
]


def agregados_panel(ruta: Path) -> dict:
    """Agregados del panel para comparar dos versiones cuando el sha no aplica (parquet)."""
    import pandas as pd

    if not Path(ruta).is_file():
        return {}
    p = pd.read_parquet(ruta)
    d = {
        "filas": int(len(p)),
        "ondas": int(p["onda"].nunique()) if "onda" in p.columns else None,
        "ocupaciones": int(p["ocupacion_cod"].nunique()) if "ocupacion_cod" in p.columns else None,
        "suma_empleo_ponderado": float(p["empleo_ponderado"].sum()),
        "media_ln_empleo": float(p["ln_empleo"].mean()),
        "media_salario_real": float(p["salario_horario_real"].mean()),
    }
    if "confiable" in p.columns:
        d["filas_confiables"] = int(p["confiable"].sum())
    return d


def revisar_contrato(etapa: C.Etapa, ruta: Path) -> None:
    """Verifica el contrato de tipos antes de que lo consuma la etapa 05."""
    import pandas as pd

    if not Path(ruta).is_file():
        etapa.avisar(f"no se genero {ruta.name}")
        return
    p = pd.read_parquet(ruta)
    contrato = {"onda": "str", "ocupacion_cod": "str", "confiable": "bool"}
    malos = {c: str(p[c].dtype) for c, t in contrato.items()
             if c in p.columns and str(p[c].dtype) != t}
    if malos:
        etapa.avisar(f"panel fuera del contrato de tipos: {malos}")
    else:
        etapa.log("  contrato de tipos OK: onda str, ocupacion_cod str (5 caracteres), "
                  "confiable bool")
    largos = p["ocupacion_cod"].astype(str).str.len().unique().tolist()
    etapa.numeros["largo_codigo_ocupacion"] = sorted(largos)
    if sorted(largos) != [5]:
        etapa.avisar(f"ocupacion_cod no tiene siempre 5 caracteres: {sorted(largos)}")
    faltantes = {"ano": "Int64", "trimestre": "Int64"}
    for c, esperado in faltantes.items():
        if c in p.columns and str(p[c].dtype) != esperado:
            etapa.avisar(f"{c} deberia ser {esperado}, es {p[c].dtype}")
    etapa.numeros["panel_dtypes_ok"] = not malos


def numeros_qa(etapa: C.Etapa, ruta_qa: Path) -> None:
    """QA por onda: cobertura media del crosswalk y horas excluidas."""
    import pandas as pd

    if not Path(ruta_qa).is_file():
        return
    q = pd.read_csv(ruta_qa)   # el script lo escribe separado por comas
    if "cobertura_crosswalk_pct" in q.columns:
        etapa.numeros["cobertura_media_crosswalk_pct"] = round(
            float(q["cobertura_crosswalk_pct"].mean()), 3)
        etapa.numeros["cobertura_min_pct"] = round(float(q["cobertura_crosswalk_pct"].min()), 3)
    if "horas_excluidas_999_o_mayores_84" in q.columns:
        etapa.numeros["celdas_horas_excluidas_999_o_menos"] = int(
            q["horas_excluidas_999_o_mayores_84"].sum())
    if "region_desconocida" in q.columns:
        desc = q["region_desconocida"].dropna()
        etapa.numeros["ondas_con_region_desconocida"] = int(len(desc))
    # Cobertura de ondas testigo: es el numero que el proyecto documenta y que la matriz de
    # dos ondas mueve (VID-64: 95,22 % -> 96,13 % en 2022_T2).
    for onda in ("2022_T2", "2018_T1", "2025_T4"):
        fila = q[q["onda"] == onda]
        if len(fila) and "cobertura_crosswalk_pct" in q.columns:
            etapa.numeros[f"cobertura_{onda}_pct"] = round(
                float(fila["cobertura_crosswalk_pct"].iloc[0]), 3)


def main() -> int:
    ap = ETAPA.argumentos("reconstruye el panel ocupacion x trimestre 2018-2025")
    args = ap.parse_args()
    ETAPA.usar(args)

    script = C.SCRIPTS_OLA1["vid23_panel"]
    C.exigir(script, "script del panel de VID-23")
    C.exigir(C.PARQUET, "sustrato parquet de las ondas")
    ETAPA.log(f"  especificacion de la matriz: {M.TITULOS[M.ESPECIFICACION]}")
    ETAPA.numeros["especificacion_matriz"] = M.ESPECIFICACION
    ETAPA.numeros["matriz_activa"] = M.resumen()
    if M.es_dos_ondas():
        # La matriz de dos ondas no sale del notebook: viene de los productos de VID-36
        # recortados al universo validado por VID-68. Se verifica antes de usarla.
        M.exigir_insumos()
        ETAPA.log(f"  insumos de dos ondas: {M.INSUMOS_DOS_ONDAS}")
        ETAPA.numeros["insumos_dos_ondas"] = M.procedencia()
    else:
        C.exigir(C.SALIDAS_COPIA / "crosswalk_CNO_a_AIOE_validado.csv",
                 "crosswalk validado (copia)")

    ETAPA.bloque("1. SCRIPT INVOCADO")
    ETAPA.log(f"  script: {script}")
    ETAPA.log(f"  destino de sus productos: redirigido a {ETAPA.directorio} "
              f"(la carpeta VID-23/ queda intacta)")
    if M.es_dos_ondas():
        ETAPA.log(f"  crosswalk de entrada: redirigido a {M.crosswalk_activo()} "
                  f"(matriz de dos ondas, 443 codigos)")

    if ETAPA.dry_run:
        ETAPA.planear(f"cargaria {script} y sustituiria VID23 por {ETAPA.directorio}")
        if M.es_dos_ondas():
            ETAPA.planear(f"sustituiria SALIDAS por {M.INSUMOS_DOS_ONDAS} "
                          f"(crosswalk de dos ondas)")
        ETAPA.planear("correria main() sobre las 32 ondas 2018_T1-2025_T4 del sustrato parquet")
        ETAPA.planear("cotejaria filas y agregados contra VID-23/, avances/VID-23 y data/")
        return ETAPA.terminar("SIMULADO")

    ETAPA.bloque("2. CORRIDA (aislada: no pisa el panel compartido)")
    mod = A.cargar(script, "vid23_panel_script")
    sustituciones = {"VID23": ETAPA.directorio}
    if M.es_dos_ondas():
        sustituciones["SALIDAS"] = M.INSUMOS_DOS_ONDAS
    A.sustituir(mod, sustituciones)
    with ETAPA.medir("vid23 script_panel.py"):
        rc = A.ejecutar_main(mod, ["script_panel.py"])
    ETAPA.log(f"  rc del script: {rc}")
    if rc != 0:
        ETAPA.avisar(f"el script del panel devolvio codigo {rc}")

    ETAPA.bloque("3. PRODUCTOS, CONTRATO Y NUMEROS")
    for nombre in PRODUCTOS:
        ETAPA.producto(ETAPA.directorio / nombre)
    panel = ETAPA.directorio / "panel_ocupacion_trimestre.parquet"
    revisar_contrato(ETAPA, panel)
    numeros_qa(ETAPA, ETAPA.directorio / "qa_ondas.csv")
    # El panel SI tiene ventana declarada dentro del script (ONDA_ORDEN = 2018_T1 a 2025_T4): el
    # sustrato puede crecer y el panel no cambia. La constancia deja las dos listas.
    ondas_panel = []
    if panel.is_file():
        import pandas as pd

        ondas_panel = sorted(pd.read_parquet(panel, columns=["onda"])["onda"].unique().tolist())
    ETAPA.procedencia(panel, ondas_panel,
                      "ventana declarada en script_panel.py (ONDA_ORDEN = 2018_T1..2025_T4)",
                      "a diferencia de la cobertura y del flag de sector publico, el panel NO "
                      "recorre el sustrato: su ventana esta fija en el script")
    ETAPA.numeros["ondas_del_panel"] = ondas_panel
    agregados_nuevos = agregados_panel(panel)
    ETAPA.numeros["filas_panel"] = agregados_nuevos.get("filas")
    ETAPA.numeros["ondas"] = agregados_nuevos.get("ondas")
    ETAPA.numeros["ocupaciones"] = agregados_nuevos.get("ocupaciones")
    ETAPA.numeros["filas_confiables"] = agregados_nuevos.get("filas_confiables")
    ETAPA.numeros["agregados_panel"] = agregados_nuevos
    ETAPA.numeros["segundos_script"] = ETAPA.comandos[-1]["segundos"]

    ETAPA.bloque("4. COTEJO CON EL PANEL DE LA OLA 1")
    for etiqueta, referencia in REFERENCIAS:
        reg = ETAPA.comparar(f"panel vs {etiqueta}", panel, referencia, con_sha=False)
        ags = agregados_panel(referencia)
        reg["agregados_referencia"] = ags
        if ags and agregados_nuevos:
            iguales = (ags.get("filas") == agregados_nuevos.get("filas")
                       and ags.get("ocupaciones") == agregados_nuevos.get("ocupaciones"))
            reg["estado"] = "mismos_filas_y_ocupaciones" if iguales else "difiere"
            deltas = {}
            for clave in ("suma_empleo_ponderado", "media_ln_empleo", "media_salario_real",
                          "filas_confiables"):
                if ags.get(clave) is not None and agregados_nuevos.get(clave) is not None:
                    dif = abs(float(ags[clave]) - float(agregados_nuevos[clave]))
                    rel = dif / max(abs(float(ags[clave])), 1e-12)
                    deltas[clave] = {"abs": dif, "rel": rel}
            reg["deltas"] = deltas
            peor = max((v["rel"] for v in deltas.values()), default=0.0)
            ETAPA.log(f"    agregados referencia: filas={ags.get('filas')} "
                      f"ocupaciones={ags.get('ocupaciones')} "
                      f"suma empleo={ags.get('suma_empleo_ponderado'):,.0f} "
                      f"| peor diferencia relativa {peor:.2e}")
            ETAPA.numeros[f"referencia_{etiqueta.replace('/', '_')}_filas"] = ags.get("filas")
            ETAPA.numeros[f"referencia_{etiqueta.replace('/', '_')}_deltas"] = deltas
            if not iguales:
                if M.es_dos_ondas():
                    ETAPA.advertir(
                        f"el panel de dos ondas no coincide en filas/ocupaciones con {etiqueta} "
                        f"({agregados_nuevos.get('filas')} vs {ags.get('filas')} filas): esperado, "
                        f"la matriz de dos ondas agrega 49 codigos CNO respecto de 2015 T2. "
                        f"Diferencia atribuida al cambio de insumo, no a la construccion del panel")
                else:
                    ETAPA.avisar(f"el panel nuevo no coincide en filas/ocupaciones con {etiqueta}: "
                                 f"{agregados_nuevos.get('filas')} vs {ags.get('filas')} filas")
            elif peor > 1e-9:
                if M.es_dos_ondas():
                    ETAPA.advertir(
                        f"el panel de dos ondas coincide en forma con {etiqueta} pero no en "
                        f"valores (peor diferencia relativa {peor:.2e}): esperado, cambio de "
                        f"insumo (matriz de dos ondas)")
                else:
                    ETAPA.avisar(f"el panel nuevo coincide en forma pero no en valores con "
                                 f"{etiqueta}: peor diferencia relativa {peor:.2e}")
            else:
                ETAPA.nota(f"panel identico a {etiqueta} en filas, ocupaciones y agregados "
                           f"(peor diferencia relativa {peor:.2e})")

    for c in ETAPA.comparaciones:
        if c["estado"] == "difiere":
            ETAPA.nota(f"cotejo {c['etiqueta']}: el parquet difiere en sha "
                       f"(los archivos binarios no son comparables byte a byte): "
                       f"se comparan filas y agregados")
    return ETAPA.terminar()


if __name__ == "__main__":
    sys.exit(main())
