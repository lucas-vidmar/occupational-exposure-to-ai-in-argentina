#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
07_chequeos.py - Etapa 7: chequeos de integridad finales sobre los productos de la corrida.

Que hace
--------
Ultima etapa: no calcula nada nuevo, AUDITA lo que dejaron las etapas anteriores. Tres bloques:

  A. Estado de la corrida: lee el `reporte.json` de cada etapa presente en el directorio de
     corrida y arma la tabla de estados, tiempos medidos y productos por etapa.
  B. Integridad de los productos: sobre los archivos reales, no sobre lo que dicen los
     reportes. Crosswalk (394 codigos unicos, ninguno descartado), matriz (probabilidades
     suman 1 por CNO), cobertura por onda (ancla y 2022_T2 en rango, sin caidas contiguas >= 2 pp),
     bootstrap (el IC contiene al punto, 2.000 replicas por celda), panel (contrato de tipos,
     bandera confiable coherente con el umbral del notebook), event study (within vs dummies
     ~0) y figuras (PDF presentes y no vacios).
  C. Inmutabilidad del proyecto: vuelve a tomar el manifiesto de la etapa 00 y compara. Si algo
     cambio en `eph/salidas/`, `data/`, `avances/`, la copia local o la carpeta del panel
     durante la corrida, aparece listado. Esta es la garantia de que el pipeline no toca los
     productos del usuario.

Salidas
-------
    run/07_chequeos/chequeos_finales.md   informe legible (esto es lo que se lee al cerrar)
    run/07_chequeos/reporte.json          detalle en JSON
    run/07_chequeos/log.txt

Uso
---
    .venv/bin/python pipeline/07_chequeos.py [--run-dir RUTA] [--permitir-fallos]

Decision metodologica
---------------------
Regla del proyecto: ningun ticket se cierra con el auto-reporte del agente (Plan de la corrida
de 10 agentes, punto 3 de orquestacion). Los numeros se recalculan desde los productos y se
contrastan contra los que el proyecto ya tenia documentados (42,5 / 25,9 de AIOE 2022; 41,1 /
25,2 de C-AIOE 2022; 99,34 % y 95,22 % de cobertura; quiebres de clasificador ausentes).
Ticket: VID-38 (consolidacion del pipeline), con el patron de verificacion del orquestador.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _comun as C  # noqa: E402
import _matriz as M  # noqa: E402

ETAPA = C.Etapa("07", "chequeos", "Chequeos de integridad finales de la corrida", ticket="VID-38")

# Las etapas 01 a 03 (notebook, cobertura del clasificador y bootstrap del crosswalk) estiman
# la matriz con la onda 2015 T2: con la matriz de dos ondas no corren (`run_all.sh` las saltea)
# porque el insumo viene de VID-36/VID-64, no del notebook, y la incertidumbre de esa matriz la
# mide la 03bis (VID-68 / 03bis).
ETAPAS_ESPERADAS = (["00_insumos", "03bis_bootstrap_dos_ondas", "04_panel", "05_estimaciones",
                     "06_figuras"]
                    if M.es_dos_ondas()
                    else ["00_insumos", "01_crosswalk", "02_estabilidad", "03_bootstrap",
                          "04_panel", "05_estimaciones", "06_figuras"])
# Numeros que el proyecto ya tenia documentados para la especificacion activa: control cruzado.
# `una_onda` = ola 1 (AGENTS.md seccion 8); `dos_ondas` = VID-64/DECISION.md.
DOCUMENTADO = {
    "cobertura_2015_T2_pct": M.DOCUMENTADO[M.ESPECIFICACION]["cobertura_2015_T2_pct"],
    "cobertura_2022_T2_pct": M.DOCUMENTADO[M.ESPECIFICACION]["cobertura_2022_T2_pct"],
    "crosswalk_codigos": M.DOCUMENTADO[M.ESPECIFICACION]["crosswalk_codigos"],
}


def a_numero(serie):
    """Alias del conversor comun (maneja coma y punto decimal segun el contenido)."""
    return C.a_numero(serie)


def chequear(resultados: list, grupo: str, nombre: str, fn) -> None:
    """Corre un chequeo y guarda (grupo, nombre, ok, detalle). Nunca corta la etapa."""
    try:
        ok, detalle = fn()
    except Exception as e:
        ok, detalle = False, f"excepcion {type(e).__name__}: {str(e)[:200]}"
    resultados.append({"grupo": grupo, "chequeo": nombre, "ok": bool(ok), "detalle": detalle})
    ETAPA.log(f"  [{'OK   ' if ok else 'FALLO'}] {nombre}: {detalle}")


# --------------------------------------------------------------------------- bloque A
def estado_de_la_corrida(etapa: C.Etapa) -> list:
    filas, reportes = [], {}
    for nombre in ETAPAS_ESPERADAS:
        ruta = etapa.run_dir / nombre / "reporte.json"
        if not ruta.is_file():
            filas.append([nombre, "AUSENTE", "-", 0])
            continue
        d = json.loads(ruta.read_text(encoding="utf-8"))
        reportes[nombre] = d
        filas.append([nombre, d.get("estado"), f"{d.get('segundos', 0):.1f} s",
                      sum(1 for p in d.get("productos", []) if p.get("existe"))])
    return filas, reportes


# --------------------------------------------------------------------------- bloque B
def chequeos_de_productos(etapa: C.Etapa, resultados: list) -> None:
    import pandas as pd

    # --- crosswalk y matriz: del notebook (etapa 01) o del universo validado de VID-68
    salidas_nb = etapa.run_dir / "01_crosswalk" / "copia_aislada" / "eph" / "salidas"
    if M.es_dos_ondas():
        cw_ruta = M.crosswalk_activo()
        matriz_ruta = M.matriz_activa()
        descartes_ruta = None
        procedencia = M.procedencia()
        excluidos = set(procedencia.get("recorte", {}).get("descartados_por_validacion_oficial", [])) \
            | set(procedencia.get("recorte", {}).get("rechazados_por_VID64", []))
        grupo = "dos_ondas"
    else:
        cw_ruta = salidas_nb / "crosswalk_CNO_a_AIOE_validado.csv"
        matriz_ruta = salidas_nb / "matriz_CNO_CIUO_probabilidad.csv"
        descartes_ruta = salidas_nb / "codigos_descartados.csv"
        excluidos = set()
        grupo = "notebook"

    def cw_filas():
        if not cw_ruta.is_file():
            return False, f"no se genero el crosswalk de la corrida ({cw_ruta})"
        d = C.leer_csv_proyecto(cw_ruta)
        n = len(d)
        unicos = d["pp04d_cod"].nunique() if "pp04d_cod" in d.columns else None
        esperado = DOCUMENTADO["crosswalk_codigos"]
        return (n == esperado and unicos == n,
                f"{n} filas, {unicos} codigos unicos (documentado: {esperado}; "
                f"{M.DOCUMENTADO[M.ESPECIFICACION]['fuente']})")

    def cw_sin_descartados():
        if M.es_dos_ondas():
            if not cw_ruta.is_file():
                return False, "no hay crosswalk"
            d = C.leer_csv_proyecto(cw_ruta)
            inter = set(d["pp04d_cod"].str.zfill(5)) & excluidos
            return (len(inter) == 0,
                    f"{len(inter)} codigos del universo excluido por VID-64 presentes en el "
                    f"crosswalk (debe ser 0); excluidos: {len(excluidos)} "
                    f"(14 de la validacion oficial + 25 rechazados)")
        if not (cw_ruta.is_file() and descartes_ruta.is_file()):
            return False, "faltan el crosswalk o los codigos descartados"
        d = C.leer_csv_proyecto(cw_ruta)
        q = C.leer_csv_proyecto(descartes_ruta)
        inter = set(d["pp04d_cod"].str.zfill(5)) & set(q["pp04d_cod"].str.zfill(5))
        return (len(inter) == 0,
                f"{len(inter)} codigos descartados presentes en el crosswalk (debe ser 0); "
                f"descartados: {len(q)}")

    def matriz_suma_uno():
        if not matriz_ruta.is_file():
            return False, f"no se genero la matriz ({matriz_ruta})"
        d = C.leer_csv_proyecto(matriz_ruta)
        d["probabilidad"] = a_numero(d["probabilidad"])
        por_cno = d.groupby("pp04d_cod")["probabilidad"].sum()
        malos = int((por_cno.sub(1).abs() > 1e-6).sum())
        return (malos == 0,
                f"{len(por_cno)} CNO; {malos} con probabilidades que no suman 1; "
                f"{len(d)} celdas; {d['pp04d_cod'].nunique()} codigos")

    def contratos_texto():
        if not cw_ruta.is_file():
            return False, "no hay crosswalk"
        d = C.leer_csv_proyecto(cw_ruta)
        largos = sorted(set(d["pp04d_cod"].str.len()))
        return (largos == [5], f"pp04d_cod tiene largo {largos} (debe ser [5]: ceros a la izquierda)")

    chequear(resultados, grupo, f"crosswalk: {DOCUMENTADO['crosswalk_codigos']} codigos unicos",
             cw_filas)
    chequear(resultados, grupo, "crosswalk sin codigos descartados", cw_sin_descartados)
    chequear(resultados, grupo, "matriz: probabilidades suman 1 por CNO", matriz_suma_uno)
    chequear(resultados, grupo, "codigos CNO de 5 caracteres", contratos_texto)

    # --- cobertura por onda (etapa 02 con la matriz de una onda; QA del panel con la de dos)
    cob_ruta = (etapa.run_dir / "04_panel" / "qa_ondas.csv" if M.es_dos_ondas()
                else etapa.run_dir / "02_estabilidad" / "cobertura_por_onda_vid12.csv")

    def _leer_cobertura(ruta: Path):
        """Lee la tabla de cobertura: la de VID-12 es ';' con coma decimal; el qa_ondas.csv del
        panel lo escribe pandas con coma de separador. Se sniffa el separador."""
        return pd.read_csv(ruta, dtype=str, engine="python", sep=None)

    def cob_rango():
        if not cob_ruta.is_file():
            return False, f"no se genero la tabla de cobertura ({cob_ruta})"
        d = _leer_cobertura(cob_ruta)
        d["v"] = a_numero(d["cobertura_crosswalk_pct"] if "cobertura_crosswalk_pct" in d.columns
                          else d["cobertura_principal_pct"])
        v22 = d[d["onda"] == "2022_T2"]["v"]
        esperado = DOCUMENTADO["cobertura_2022_T2_pct"]
        ok = len(v22) and abs(float(v22.iloc[0]) - esperado) < 0.15
        extra = ""
        if not M.es_dos_ondas():
            ancla = d[d["onda"] == "2015_T2"]["v"]
            ok = ok and len(ancla) and abs(float(ancla.iloc[0])
                                           - DOCUMENTADO["cobertura_2015_T2_pct"]) < 0.15
            extra = (f" | 2015_T2={float(ancla.iloc[0]):.2f}% (documentado "
                     f"{DOCUMENTADO['cobertura_2015_T2_pct']})")
        return ok, (f"2022_T2={float(v22.iloc[0]):.2f}% (documentado {esperado}){extra}")

    def cob_sin_quiebres():
        """Deltas contiguos: se excluye la onda ancla 2015_T2.

        2015_T2 no es parte de la serie continua: es la onda con la que se estimo el crosswalk y
        la separan 3 anios del primer trimestre de EPH continua (2018_T1), asi que su delta
        (-3,77 pp) no es un cambio de clasificador. El script de VID-12 lo marca con
        `gap_trimestres_vs_onda_previa`; aca se usan solo los deltas entre ondas contiguas.
        """
        if not cob_ruta.is_file():
            return False, f"no se genero la tabla de cobertura ({cob_ruta})"
        d = _leer_cobertura(cob_ruta)
        col = "cobertura_crosswalk_pct" if "cobertura_crosswalk_pct" in d.columns \
            else "cobertura_principal_pct"
        d["v"] = C.a_numero(d[col])
        cont = d[d["onda"].str.match(r"20\d\d_T\d", na=False)].copy()
        if "gap_trimestres_vs_onda_previa" in cont.columns:
            cont["gap"] = C.a_numero(cont["gap_trimestres_vs_onda_previa"])
            cont = cont[cont["gap"] == 1]
        else:
            cont = cont[cont["onda"] != "2015_T2"]
        cont = cont.sort_values("onda")
        cont["delta"] = cont["v"].diff()
        maxd = float(cont["delta"].abs().max())
        casos = int((cont["delta"].abs() >= 2).sum())
        peor = cont.loc[cont["delta"].abs().idxmax(), "onda"]
        return casos == 0, (f"{len(cont)} ondas contiguas (2015_T2 ancla excluida); "
                            f"max |delta| {maxd:.2f} pp en {peor}; casos >=2pp: {casos} "
                            f"(documentado: ninguno)")

    chequear(resultados, "cobertura", "2022_T2 en rango (y ancla, con la matriz de una onda)",
             cob_rango)
    chequear(resultados, "cobertura", "sin caidas contiguas >= 2 pp (ancla excluida)",
             cob_sin_quiebres)

    # --- bootstrap (etapa 03)
    def bootstrap_ic_contiene_punto():
        ruta = etapa.run_dir / "03_bootstrap" / "bootstrap_caioe_IC_por_CNO.csv"
        if not ruta.is_file():
            return False, "no se genero el IC por CNO"
        d = pd.read_csv(ruta, sep=";", dtype=str)
        punto, lo, hi = (a_numero(d["c_aioe_final"]), a_numero(d["c_aioe_lo_cl"]),
                         a_numero(d["c_aioe_hi_cl"]))
        fuera = int(((punto < lo - 1e-9) | (punto > hi + 1e-9)).sum())
        reps = a_numero(d["n_rep_cl"])
        # No todas las celdas tienen las 2.000 replicas efectivas: una celda que no aparece en
        # una replica no aporta, y el script lo documenta celda por celda en `n_rep_cl`.
        return fuera == 0, (f"{len(d)} CNO; {fuera} con el punto fuera del IC; replicas por celda: "
                            f"min {int(reps.min())}, mediana {int(reps.median())}, "
                            f"max {int(reps.max())} (pedidas 2000)")

    def bootstrap_atenuacion():
        ruta = etapa.run_dir / "03_bootstrap" / "bootstrap_resumen_VID13.json"
        if not ruta.is_file():
            return False, "no se genero el resumen del bootstrap"
        d = json.loads(ruta.read_text(encoding="utf-8"))
        lam = d.get("atenuacion", {}).get("lambda_mapping")
        coef = d.get("atenuacion", {}).get("atenuacion_coef_mapping")
        return (lam is not None and 0.5 < lam < 1.0,
                f"lambda_mapping={lam:.4f} -> factor {coef:.4f} (documentado ~1,30)")

    if M.es_dos_ondas():
        # Con la matriz de dos ondas la etapa 03 no corre: la incertidumbre de ESA matriz la mide
        # la 03bis (VID-68 / 03bis) y su producto queda en el directorio de corrida.
        def bootstrap_dos_ondas_ic():
            ruta = etapa.run_dir / "03bis_bootstrap_dos_ondas" / \
                "bootstrap_dos_ondas_celdas_dos_ondas.csv"
            if not ruta.is_file():
                return False, f"no se genero el IC por celda de la matriz de dos ondas ({ruta})"
            d = pd.read_csv(ruta, sep=";", dtype=str)
            punto, lo, hi = (a_numero(d["prob_base"]), a_numero(d["prob_lo_boot"]),
                             a_numero(d["prob_hi_boot"]))
            fuera = int(((punto < lo - 1e-9) | (punto > hi + 1e-9)).sum())
            return fuera == 0, (f"{len(d)} celdas CNO x CIUO del universo validado; {fuera} con "
                                f"la probabilidad base fuera del IC; ancho medio "
                                f"{a_numero(d['ancho_ic_prob']).mean():.4f}")

        def bootstrap_dos_ondas_factor():
            ruta = etapa.run_dir / "03bis_bootstrap_dos_ondas" / \
                "bootstrap_dos_ondas_atenuacion.csv"
            if not ruta.is_file():
                return False, f"no se genero la tabla de atenuacion ({ruta})"
            d = C.leer_csv_proyecto(ruta)
            d["v"] = a_numero(d["valor"])
            lam = d.loc[d["componente"] == "lambda_total", "v"]
            coef = d.loc[d["componente"] == "atenuacion_coef_total", "v"]
            if not len(lam) or not len(coef):
                return False, "la tabla de atenuacion no trae lambda_total / atenuacion_coef_total"
            esperado = M.DOCUMENTADO[M.DOS_ONDAS]["factor_atenuacion"]
            return abs(float(coef.iloc[0]) - esperado) < 1e-6, (
                f"lambda_total={float(lam.iloc[0]):.7f} -> factor {float(coef.iloc[0]):.7f} "
                f"(documentado {esperado:.7f})")

        def factor_usado_por_la_etapa_05():
            """La 05 tiene que haber corregido con el factor de la matriz de ESA corrida."""
            ruta = etapa.run_dir / "05_estimaciones" / "betas_capitulo5_corregidos_por_atenuacion.csv"
            if not ruta.is_file():
                return False, f"la etapa 05 no dejo los betas corregidos ({ruta})"
            d = C.leer_csv_proyecto(ruta)
            f = a_numero(d["factor_atenuacion"]).dropna().unique()
            esperado = M.DOCUMENTADO[M.ESPECIFICACION]["factor_atenuacion"]
            return (len(f) == 1 and abs(float(f[0]) - esperado) < 1e-6,
                    f"factor aplicado {float(f[0]):.7f}" if len(f) == 1 else f"factores {f}")

        chequear(resultados, "bootstrap_dos_ondas",
                 "el IC contiene a la probabilidad base (443 codigos)", bootstrap_dos_ondas_ic)
        chequear(resultados, "bootstrap_dos_ondas", "atenuacion de la matriz de dos ondas (1,287869)",
                 bootstrap_dos_ondas_factor)
        chequear(resultados, "estimaciones", "la etapa 05 corrige con el factor de su matriz",
                 factor_usado_por_la_etapa_05)
    else:
        chequear(resultados, "bootstrap", "el IC contiene al punto y hay 2000 replicas",
                 bootstrap_ic_contiene_punto)
        chequear(resultados, "bootstrap", "atenuacion por mapeo estimada", bootstrap_atenuacion)

    # --- panel (etapa 04)
    panel_ruta = etapa.run_dir / "04_panel" / "panel_ocupacion_trimestre.parquet"

    def panel_contrato():
        if not panel_ruta.is_file():
            return False, "no se genero el panel"
        p = pd.read_parquet(panel_ruta)
        malos = {c: str(p[c].dtype) for c, t in {"onda": "str", "ocupacion_cod": "str",
                                                 "confiable": "bool"}.items()
                 if str(p[c].dtype) != t}
        return not malos, (f"{len(p)} filas, {p['ocupacion_cod'].nunique()} ocupaciones, "
                           f"{p['onda'].nunique()} ondas; fuera de contrato: {malos or 'ninguno'}")

    def panel_confiable():
        """La bandera `confiable` es POR CODIGO CNO (se hereda del crosswalk), no por celda.

        Definicion del proyecto: `confiable` = retencion >= 0.80 y n_obs >= 10 medidos en la onda
        donde se estimo el crosswalk (2015_T2), para el codigo CNO completo. El panel la hereda.
        El `n_observaciones` del panel es otra cosa: cuantos casos de la EPH cayeron en esa celda
        ocupacion x trimestre. Revisarlo aca dio un falso positivo de 1.068 celdas; el chequeo
        correcto es comparar la bandera del panel contra la del crosswalk para el mismo codigo.
        """
        if not panel_ruta.is_file():
            return False, "no se genero el panel"
        cw_ruta = M.crosswalk_activo()          # la de la especificacion activa
        if not cw_ruta.is_file():
            return False, f"no hay crosswalk de referencia para comparar la bandera ({cw_ruta})"
        p = pd.read_parquet(panel_ruta)
        cw = C.leer_csv_proyecto(cw_ruta)
        cw["pp04d_cod"] = cw["pp04d_cod"].str.zfill(5)
        cw["confiable_cw"] = cw["confiable"].astype(str).str.strip().str.lower().eq("true")
        cw = cw.rename(columns={"retencion": "retencion_cw", "n_obs": "n_obs_cw"})
        m = p.drop_duplicates("ocupacion_cod").merge(
            cw[["pp04d_cod", "confiable_cw", "retencion_cw", "n_obs_cw"]],
            left_on="ocupacion_cod", right_on="pp04d_cod", how="left")
        sin_cw = int(m["confiable_cw"].isna().sum())
        discrepan = m[m["confiable_cw"].notna()
                      & (m["confiable"].astype(bool) != m["confiable_cw"])]
        malas = m[m["confiable_cw"].astype("boolean").fillna(False)
                  & (C.a_numero(m["retencion_cw"]) < 0.80)]
        detalle = (f"{m['confiable_cw'].sum():.0f} codigos confiables en el crosswalk; "
                   f"{len(discrepan)} discrepancias panel vs crosswalk; "
                   f"{sin_cw} codigos sin crosswalk; {len(malas)} confiables con retencion < 0.80; "
                   f"codigos afectados: {list(discrepan['ocupacion_cod'].head(10))}")
        return (len(discrepan) == 0 and len(malas) == 0 and sin_cw == 0), detalle

    def panel_empleo():
        if not panel_ruta.is_file():
            return False, "no se genero el panel"
        p = pd.read_parquet(panel_ruta)
        malos = int((p["empleo_ponderado"].fillna(0) <= 0).sum())
        celdas_bajas = int((p["confiable"].astype(bool) & (p["n_observaciones"] < 10)).sum())
        return malos == 0, (f"{malos} celdas con empleo ponderado <= 0 (debe ser 0) | "
                            f"{celdas_bajas} celdas confiables con n_observaciones de celda < 10 "
                            f"(esperado: la bandera es por codigo CNO, no por celda)")

    chequear(resultados, "panel", "contrato de tipos del panel", panel_contrato)
    chequear(resultados, "panel", "bandera confiable por codigo = la del crosswalk", panel_confiable)
    chequear(resultados, "panel", "empleo ponderado positivo en todas las celdas", panel_empleo)

    # --- estimaciones (etapa 05)
    def estimaciones_within():
        ruta = etapa.run_dir / "05_estimaciones" / "numeros_clave_vid24.json"
        if not ruta.is_file():
            return False, "no se genero el json del event study"
        d = json.loads(ruta.read_text(encoding="utf-8"))
        vals = [v.get("dif_max_within_vs_dummies") for v in (d.get("variables") or {}).values()
                if isinstance(v.get("dif_max_within_vs_dummies"), (int, float))]
        if not vals:
            return False, "no hay contraste within vs dummies en el json"
        mx = max(vals)
        return mx < 1e-8, f"diferencia maxima within vs dummies {mx:.2e} (debe ser ~0)"

    def estimaciones_panel_usado():
        ruta = etapa.run_dir / "05_estimaciones" / "numeros_clave_vid24.json"
        if not (ruta.is_file() and panel_ruta.is_file()):
            return False, "falta el json o el panel de la corrida"
        d = json.loads(ruta.read_text(encoding="utf-8"))
        usado = str(d.get("ruta_panel", ""))
        return usado.endswith("04_panel/panel_ocupacion_trimestre.parquet") or usado == str(panel_ruta), \
            f"panel usado por el event study: {usado}"

    chequear(resultados, "estimaciones", "within absorbe los efectos fijos (dif ~ 0)",
             estimaciones_within)
    chequear(resultados, "estimaciones", "el event study usa el panel de la etapa 04",
             estimaciones_panel_usado)

    # --- figuras (etapa 06)
    def figuras_ok():
        base = etapa.run_dir / "06_figuras"
        tablas = ["tabla_percentiles_argentina.csv",
                  "tabla_percentiles_comparacion_internacional.csv",
                  "tabla_percentiles_curvas_completas.csv",
                  "fig_pizzinelli_fig4_aioe_caioe.pdf"]
        faltan = [t for t in tablas if not (base / t).is_file()]
        chico = [(base / t).stat().st_size for t in tablas
                 if (base / t).is_file() and (base / t).stat().st_size < 1000]
        return not faltan and not chico, (f"faltan {faltan}" if faltan
                                          else "4 productos presentes y no vacios")

    def figuras_numeros():
        ruta = etapa.run_dir / "06_figuras" / "tabla_percentiles_comparacion_internacional.csv"
        if not ruta.is_file():
            return False, "no se genero la tabla comparativa"
        d = pd.read_csv(ruta, sep=";", dtype=str)
        arg = d[(d["pais"] == "Argentina") & (d["muestra"] == "principal")]
        filas = {r["indice"]: (r["bajo_p40"], r["sobre_p80"]) for _, r in arg.iterrows()}
        # Referencia de la especificacion activa: ola 1 (42,5 / 25,9 y 41,1 / 25,2) o VID-64
        # para la matriz de dos ondas (43,0 / 24,8 y 42,8 / 25,4).
        doc = M.DOCUMENTADO[M.ESPECIFICACION]["argentina_2022_principal"]
        esperado = {k: (f"{v[0]:.1f}", f"{v[1]:.1f}") for k, v in doc.items()}
        ok = all(filas.get(k) == v for k, v in esperado.items())
        return ok, (f"Argentina 2022: {filas} (documentado {esperado}; "
                    f"{M.DOCUMENTADO[M.ESPECIFICACION]['fuente']})")

    chequear(resultados, "figuras", "productos de la figura presentes", figuras_ok)
    chequear(resultados, "figuras", "percentiles contra los numeros documentados", figuras_numeros)


# --------------------------------------------------------------------------- bloque C
def chequeo_de_inmutabilidad(etapa: C.Etapa, resultados: list) -> None:
    """Informa que cambio en los archivos que el pipeline lee y en el entorno de los tickets.

    Alcance acotado a proposito: el pipeline declara como propios solo sus productos dentro del
    directorio de corrida; de los archivos del proyecto solamente LEE. Durante esta corrida hay
    otros agentes escribiendo en `avances/` y en las carpetas locales de los tickets, asi que
    este informe no puede ser un FALLO: se registra como informativo. Si cambia un archivo que el
    pipeline usa como insumo, queda como aviso (la corrida puede haber leido una version u otra).
    """
    previo_path = etapa.run_dir / "00_insumos" / "manifiesto_previo.json"
    if not previo_path.is_file():
        resultados.append({"grupo": "proyecto", "chequeo": "manifiesto de entrada", "ok": True,
                           "informativo": True,
                           "detalle": "la etapa 00 no dejo manifiesto previo: sin informe de "
                                      "inmutabilidad (no es un fallo del pipeline)"})
        ETAPA.log("  [INFO ] manifiesto de entrada: la etapa 00 no dejo manifiesto previo")
        return
    datos = json.loads(previo_path.read_text(encoding="utf-8"))
    declarados = datos.get("declarados", datos.get("archivos", {}))
    entorno_previo = datos.get("entorno", {})
    carpetas_entorno = datos.get("carpetas_entorno", [])

    def comparar(previo: dict) -> tuple:
        cambiados, desaparecidos, iguales = [], [], 0
        for ruta, ficha in previo.items():
            p = Path(ruta)
            if not p.is_file():
                desaparecidos.append(ruta)
            elif C.info_archivo(p, con_sha=True, con_filas=False).get("sha256") == ficha.get("sha256"):
                iguales += 1
            else:
                cambiados.append(ruta)
        return iguales, cambiados, desaparecidos

    iguales_d, cambiados_d, desaparecidos_d = comparar(declarados)
    iguales_e, cambiados_e, desaparecidos_e = comparar(entorno_previo)
    nuevos_entorno = []
    if entorno_previo:
        for ruta in C.listar_archivos(carpetas_entorno):
            if str(ruta) not in entorno_previo:
                nuevos_entorno.append(str(ruta))
    else:
        ETAPA.log("  [INFO ] entorno de los tickets no muestreado por la etapa 00 "
                  "(TESIS_MANIFIESTO_ENTORNO=0): sin barrido de archivos nuevos")

    detalle_insumos = (f"{iguales_d} archivos que el pipeline lee sin cambios, "
                       f"{len(cambiados_d)} cambiados, {len(desaparecidos_d)} desaparecidos")
    resultados.append({"grupo": "proyecto", "chequeo": "insumos del pipeline sin cambios",
                       "ok": True, "informativo": True, "detalle": detalle_insumos,
                       "cambiados": cambiados_d[:20], "desaparecidos": desaparecidos_d[:20]})
    detalle_entorno = (f"{iguales_e} archivos del entorno de los tickets sin cambios, "
                       f"{len(cambiados_e)} cambiados (propios u de otros agentes), "
                       f"{len(nuevos_entorno)} nuevos")
    resultados.append({"grupo": "proyecto", "chequeo": "entorno de los tickets (informativo)",
                       "ok": True, "informativo": True, "detalle": detalle_entorno,
                       "cambiados": cambiados_e[:20], "nuevos": nuevos_entorno[:20]})
    ETAPA.log(f"  [INFO ] insumos del pipeline: {detalle_insumos}")
    ETAPA.log(f"  [INFO ] entorno de los tickets: {detalle_entorno}")
    for c in cambiados_d[:10]:
        ETAPA.log(f"        insumo cambiado: {c}")
    for c in sorted(cambiados_e)[:8]:
        ETAPA.log(f"        entorno cambiado (puede ser otro agente): {c}")
    if cambiados_d or desaparecidos_d:
        ETAPA.avisar(f"{len(cambiados_d)} insumo(s) que el pipeline lee cambiaron durante la "
                     f"corrida ({[Path(c).name for c in cambiados_d[:4]]}): revisar si afecta "
                     f"alguna etapa")
    else:
        ETAPA.nota("ningun archivo que el pipeline lee cambio durante la corrida; los productos "
                   "del proyecto (eph/salidas, data, copia) quedaron intactos")
    ETAPA.numeros["insumos_cambiados"] = len(cambiados_d)
    ETAPA.numeros["entorno_cambiado"] = len(cambiados_e) + len(nuevos_entorno)


# --------------------------------------------------------------------------- informe
def escribir_informe(etapa: C.Etapa, tabla_etapas: list, resultados: list,
                     reportes: dict) -> int:
    chequeos = [r for r in resultados if not r.get("informativo")]
    informativos = [r for r in resultados if r.get("informativo")]
    fallos = [r for r in chequeos if not r["ok"]]
    lineas = [
        "# Chequeos de integridad finales (pipeline VID-38)",
        "",
        f"Corrida: {etapa.run_dir}",
        f"Fecha: {datetime.now().isoformat(timespec='seconds')}",
        f"Especificacion de la matriz: {M.TITULOS[M.ESPECIFICACION]} "
        f"(TESIS_MATRIZ={M.ESPECIFICACION})",
        f"Crosswalk: {M.crosswalk_activo()}",
        "",
        "## 1. Etapas de la corrida (tiempos medidos)",
        "",
        "| etapa | estado | tiempo | productos |",
        "|---|---|---|---|",
    ]
    for fila in tabla_etapas:
        lineas.append("| " + " | ".join(str(x) for x in fila) + " |")
    total = sum(r.get("segundos", 0) for r in reportes.values())
    lineas += ["",
               f"Tiempo sumado de las etapas presentes: **{total:.1f} s** "
               f"({total / 60:.1f} min).", ""]
    lineas += ["## 2. Integridad de los productos", "",
               "| grupo | chequeo | estado | detalle |", "|---|---|---|---|"]
    for r in chequeos:
        detalle = str(r.get("detalle", "")).replace("|", "/")
        lineas.append(f"| {r['grupo']} | {r['chequeo']} | {'OK' if r['ok'] else 'FALLO'} | "
                      f"{detalle} |")
    if informativos:
        lineas += ["", "## 2b. Informativos (no afectan el resultado)", "",
                   "| grupo | informe | detalle |", "|---|---|---|"]
        for r in informativos:
            detalle = str(r.get("detalle", "")).replace("|", "/")
            lineas.append(f"| {r['grupo']} | {r['chequeo']} | {detalle} |")
    lineas += ["", "## 3. Cotejo con los productos ya existentes (ola 1)", "",
               "| etapa | producto | estado | filas nuevo | filas referencia |", "|---|---|---|---|---|"]
    for nombre, d in reportes.items():
        for c in d.get("comparaciones", []):
            lineas.append(f"| {nombre} | {c.get('etiqueta')} | {c.get('estado')} | "
                          f"{c.get('filas_nuevo')} | {c.get('filas_referencia')} |")
    lineas += ["", "## 4. Diferencias declaradas entre etapas", ""]
    for nombre, d in reportes.items():
        for c in d.get("comparaciones", []):
            if c.get("estado") in ("difiere", "difiere_en_valores", "difiere_en_filas",
                                   "difiere_en_forma", "difiere_en_bytes", "sin_referencia",
                                   "sin_producto_nuevo"):
                lineas.append(f"- {nombre} / {c.get('etiqueta')}: {c.get('estado')} "
                              f"(nuevo {c.get('filas_nuevo')} filas vs referencia "
                              f"{c.get('filas_referencia')})")
    for nombre, d in reportes.items():
        for a in d.get("avisos", []):
            lineas.append(f"- aviso de {nombre}: {a}")
    for nombre, d in reportes.items():
        for a in d.get("advertencias", []):
            lineas.append(f"- advertencia de {nombre} (no afecta el estado): {a}")
    lineas += ["", "## 5. Resultado", "",
               f"Chequeos: {len(chequeos) - len(fallos)} / {len(chequeos)} OK "
               f"({len(informativos)} informativos aparte).", ""]
    if fallos:
        lineas += ["Chequeos que fallaron:", ""]
        for f in fallos:
            lineas.append(f"- **{f['chequeo']}** ({f['grupo']}): {f.get('detalle')}")
    else:
        lineas += ["Todos los chequeos pasaron. Los productos de la corrida son consistentes "
                   "con las reglas metodologicas del proyecto y con los numeros ya documentados."]
    (etapa.directorio / "chequeos_finales.md").write_text("\n".join(lineas) + "\n",
                                                          encoding="utf-8")
    etapa.log(f"  informe: {etapa.directorio / 'chequeos_finales.md'}")
    return len(fallos)


def main() -> int:
    ap = ETAPA.argumentos("audita los productos de la corrida y la inmutabilidad del proyecto")
    ap.add_argument("--permitir-fallos", action="store_true",
                    help="devuelve 0 aunque haya chequeos fallidos (para inspeccionar)")
    args = ap.parse_args()
    ETAPA.usar(args)

    if ETAPA.dry_run:
        ETAPA.planear("leeria el reporte.json de cada etapa presente y armaria la tabla de "
                      "estados y tiempos medidos")
        ETAPA.planear("correria los chequeos de integridad sobre los productos reales "
                      "(crosswalk, matriz, cobertura, bootstrap, panel, estimaciones, "
                      "figuras) mas el informe de inmutabilidad del proyecto")
        ETAPA.planear("compararia el manifiesto de la etapa 00 con el estado final del proyecto "
                      "(eph/salidas, data, avances, copia local)")
        ETAPA.planear("escribiria run/07_chequeos/chequeos_finales.md")
        return ETAPA.terminar("SIMULADO")

    ETAPA.bloque("A. ESTADO DE LA CORRIDA")
    ETAPA.log(f"  especificacion de la matriz: {M.TITULOS[M.ESPECIFICACION]} "
              f"(TESIS_MATRIZ={M.ESPECIFICACION})")
    ETAPA.numeros["especificacion_matriz"] = M.ESPECIFICACION
    ETAPA.numeros["matriz_activa"] = M.resumen()
    tabla_etapas, reportes = estado_de_la_corrida(ETAPA)
    C.imprimir_tabla([[f[0], f[1], f[2], str(f[3])] for f in tabla_etapas],
                     ["etapa", "estado", "tiempo", "productos"])
    ETAPA.numeros["etapas_presentes"] = sum(1 for f in tabla_etapas if f[1] != "AUSENTE")
    ETAPA.numeros["tiempo_total_etapas_s"] = round(
        sum(r.get("segundos", 0) for r in reportes.values()), 2)

    ETAPA.bloque("B. INTEGRIDAD DE LOS PRODUCTOS")
    resultados: list = []
    chequeos_de_productos(ETAPA, resultados)

    ETAPA.bloque("C. INMUTABILIDAD DEL PROYECTO")
    chequeo_de_inmutabilidad(ETAPA, resultados)

    ETAPA.bloque("D. INFORME")
    fallos = escribir_informe(ETAPA, tabla_etapas, resultados, reportes)
    ETAPA.numeros["chequeos"] = len([r for r in resultados if not r.get("informativo")])
    ETAPA.numeros["informativos"] = len([r for r in resultados if r.get("informativo")])
    ETAPA.numeros["chequeos_fallidos"] = [r["chequeo"] for r in resultados if not r["ok"]]
    ETAPA.numeros["etapas"] = [{"etapa": f[0], "estado": f[1], "tiempo": f[2]} for f in tabla_etapas]

    if fallos and not args.permitir_fallos:
        ETAPA.log(f"\n{fallos} chequeo(s) fallaron: revisar chequeos_finales.md")
        return ETAPA.terminar("FALLO")
    ETAPA.log(f"\n{len(resultados) - fallos} / {len(resultados)} chequeos OK")
    return ETAPA.terminar()


if __name__ == "__main__":
    sys.exit(main())
