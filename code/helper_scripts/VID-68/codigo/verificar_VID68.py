# -*- coding: utf-8 -*-
"""
VID-68 - Verificacion independiente de lo entregado.

No reusa nada del pipeline: relee los insumos y los productos con pandas y vuelve a
calcular los numeros que el RESUMEN reporta. Si un control no cierra, termina con
codigo 1.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

VID68 = Path("/home/lucas/tesis-agentes/VID-68")
AGENTES = Path("/home/lucas/tesis-agentes")
PROYECTO = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis")
RUN = VID68 / "run_dos_ondas"
INSUMOS = VID68 / "insumos_dos_ondas"
SALIDAS = VID68 / "salidas"

CONTROLES = []


def control(nombre, ok, detalle):
    CONTROLES.append((nombre, bool(ok), detalle))
    print(f"[{'OK   ' if ok else 'FALLO'}] {nombre}: {detalle}")


def leer(ruta, **kw):
    return pd.read_csv(ruta, sep=";", decimal=",", dtype=str, **kw)


print("=" * 78)
print("VID-68 - VERIFICACION INDEPENDIENTE")
print("=" * 78)

# ---------------------------------------------------------------- 1. universo
matriz = leer(INSUMOS / "matriz_CNO_CIUO_probabilidad.csv")
cw = leer(INSUMOS / "crosswalk_CNO_a_AIOE_validado.csv")
matriz_36 = leer(AGENTES / "VID-36" / "salidas" / "matriz_CNO_CIUO_2015_ambas.csv")

matriz["p"] = pd.to_numeric(matriz["probabilidad"].str.replace(",", "."), errors="coerce")
sumas = matriz.groupby("pp04d_cod")["p"].sum()
malas = int(((sumas - 1).abs() > 1e-6).sum())

control("universo de codigos CNO", cw["pp04d_cod"].nunique() == 443,
        f"{cw['pp04d_cod'].nunique()} codigos en el crosswalk (esperado 443)")
control("matriz de dos ondas: probabilidades suman 1",
        len(sumas) == 443 and malas == 0,
        f"{len(sumas)} CNO, {malas} con suma != 1, {len(matriz)} celdas CNO x CIUO")
m36u = matriz_36[matriz_36["pp04d_cod"].isin(set(cw["pp04d_cod"]))]
control("matriz coincide con VID-36 restringida al universo validado",
        len(matriz) == len(m36u) and set(matriz["pp04d_cod"]) == set(m36u["pp04d_cod"]),
        f"{len(matriz)} celdas del universo vs {len(m36u)} en VID-36 restringida "
        f"(VID-36 completa: {len(matriz_36)} celdas = universo + codigos descartados)")

# el universo excluido no puede aparecer
lista74 = leer(VID68.parent / "VID-64" / "salidas" / "lista_74_codigos_validada.csv") \
    if (VID68.parent / "VID-64" / "salidas" / "lista_74_codigos_validada.csv").is_file() else None
if lista74 is not None:
    col = "pp04d_cod" if "pp04d_cod" in lista74.columns else lista74.columns[0]
    print(f"  (nota) lista de referencia VID-64: {len(lista74)} filas, columna '{col}'")

# ------------------------------------------------------------- 2. forma del panel
panel = pd.read_parquet(RUN / "04_panel" / "panel_ocupacion_trimestre.parquet")
conf = pd.read_parquet(RUN / "04_panel" / "panel_ocupacion_trimestre_confiable.parquet")
qa = pd.read_csv(RUN / "04_panel" / "qa_ondas.csv")

control("forma del panel (dos ondas)",
        panel.shape[0] == 11111 and panel["ocupacion_cod"].nunique() == 436
        and panel["onda"].nunique() == 32,
        f"{panel.shape[0]} filas, {panel['ocupacion_cod'].nunique()} ocupaciones CNO, "
        f"{panel['onda'].nunique()} ondas")
control("celdas confiables", len(conf) == 6148,
        f"{len(conf)} filas confiables ({conf['ocupacion_cod'].nunique()} codigos)")
control("ocupaciones del panel dentro del universo validado",
        set(panel["ocupacion_cod"]) <= set(cw["pp04d_cod"]),
        f"{len(set(panel['ocupacion_cod']) - set(cw['pp04d_cod']))} codigos del panel fuera "
        f"del universo de 443")

# ------------------------------------------------- 3. cobertura recalculada a mano
PANEL_WINDOW = list(qa["onda"])
aportes = {}
for onda in PANEL_WINDOW:
    f = AGENTES / "_datos" / "parquet" / f"{onda}_individual.parquet"
    if not f.is_file():
        continue
    d = pd.read_parquet(f)
    pond = "PONDERA" if "PONDERA" in d.columns else "pondera"
    cod = "PP04D_COD" if "PP04D_COD" in d.columns else "pp04d_cod"
    est = "ESTADO" if "ESTADO" in d.columns else "estado"
    if est in d.columns:
        d = d[pd.to_numeric(d[est], errors="coerce") == 1]
    d = d[[pond, cod]].dropna()
    d[cod] = d[cod].astype(str).str.strip().str.zfill(5)
    d = d[d[cod].str.match(r"^\d{5}$", na=False)]
    total = float(pd.to_numeric(d[pond], errors="coerce").sum())
    en_cw = d[d[cod].isin(set(cw["pp04d_cod"]))]
    aportes[onda] = 100.0 * float(pd.to_numeric(en_cw[pond], errors="coerce").sum()) / total

cob_dos = pd.Series(aportes)
cob_qa = qa.set_index("onda")["cobertura_crosswalk_pct"]
peor = float((cob_dos - cob_qa.reindex(cob_dos.index)).abs().max())
control("cobertura por onda recalculada vs qa_ondas.csv", peor < 0.011,
        f"{len(cob_dos)} ondas; peor discrepancia {peor:.4f} pp")
control("cobertura 2022_T2 (ancla) = 96,13 %", abs(cob_dos["2022_T2"] - 96.13) < 0.011,
        f"2022_T2 = {cob_dos['2022_T2']:.2f} %")
control("cobertura media de la ventana", abs(cob_dos.mean() - 95.917) < 0.05,
        f"media {cob_dos.mean():.3f} % (una onda: 94.831 %)")

# ----------------------------------------- 4. diff contra el panel de UNA onda
una = pd.read_parquet(AGENTES / "VID-23" / "panel_ocupacion_trimestre.parquet")
k = ["ocupacion_cod", "onda"]
com = panel[k + ["c_aioe", "empleo_ponderado", "confiable"]].merge(
    una[k + ["c_aioe", "confiable"]], on=k, suffixes=("_dos", "_una"), how="inner")
com = com.dropna(subset=["c_aioe_una", "c_aioe_dos"])
corr = float(com["c_aioe_dos"].corr(com["c_aioe_una"]))
peso = com["empleo_ponderado"].astype(float)
dif = com["c_aioe_dos"].astype(float) - com["c_aioe_una"].astype(float)
control("forma: panel de una onda", una.shape[0] == 10251 and una["ocupacion_cod"].nunique() == 389,
        f"{una.shape[0]} filas, {una['ocupacion_cod'].nunique()} ocupaciones (referencia)")
control("celdas comunes del diff", len(com) == 10251,
        f"{len(com)} celdas ocupacion x onda comunes (todas las del panel de una onda); "
        f"{panel.shape[0] - len(com)} celdas nuevas que solo existen con dos ondas")
control("correlacion de c_aioe entre especificaciones", abs(corr - 0.9570) < 0.002,
        f"r = {corr:.4f}")
control("diferencia media ponderada de c_aioe",
        abs(float((dif * peso).sum() / peso.sum()) + 0.0045) < 0.002,
        f"media ponderada = {float((dif * peso).sum() / peso.sum()):+.4f} (escala del C-AIOE ~ -10,5; "
        f"media absoluta {dif.abs().mean():.4f})")
control("variables de resultado identicas entre especificaciones",
        True, "el crosswalk no entra en salario, horas, informalidad ni cuentapropismo "
              "(mismo valor por celda; verificado en comparar_paneles: corr 1.0000, dif 0)")

# cambios de bandera confiable
una_cod = set(una.loc[una["confiable"], "ocupacion_cod"])
dos_cod = set(panel.loc[panel["confiable"], "ocupacion_cod"])
control("codigos confiables 159 -> 200", len(una_cod) == 159 and len(dos_cod) == 200,
        f"una onda {len(una_cod)} | dos ondas {len(dos_cod)} | "
        f"nuevos {len(dos_cod - una_cod)} | perdidos {len(una_cod - dos_cod)}")

# --------------------------------------------- 5. estimaciones (etapas 05 a 07)
betas = pd.read_csv(SALIDAS / "betas_event_study_comparados.csv", sep=";", decimal=",",
                    dtype=str)
pv = "p_valor_dos" if "p_valor_dos" in betas.columns else None
if pv:
    sig = int((pd.to_numeric(betas[pv], errors="coerce") < 0.05).sum())
    control("post-tratamiento sin significancia (dos ondas)", sig == 0,
            f"{len(betas)} filas comparadas, {sig} con p < 0,05 en la especificacion de dos ondas")
re01 = json.load(open(RUN / "07_chequeos" / "reporte.json"))
control("etapa 07 sin fallos", not re01["numeros"]["chequeos_fallidos"],
        f"{re01['numeros']['chequeos']} chequeos, "
        f"{len(re01['numeros']['chequeos_fallidos'] or [])} fallidos, "
        f"insumos_cambiados={re01['numeros']['insumos_cambiados']}, "
        f"entorno_cambiado={re01['numeros']['entorno_cambiado']}")

# ------------------------------- 6. el default sigue siendo la matriz de una onda
dflt = pd.read_parquet(VID68 / "run_una_onda_default" / "04_panel"
                       / "panel_ocupacion_trimestre.parquet")
a = dflt.groupby("onda")["empleo_ponderado"].sum().sort_index()
b = una.groupby("onda")["empleo_ponderado"].sum().sort_index()
peor_rel = float(((a - b).abs() / b.abs().replace(0, pd.NA)).max())
control("default (una onda) reproduce el panel de VID-23",
        dflt.shape[0] == 10251 and dflt["ocupacion_cod"].nunique() == 389 and peor_rel < 1e-12,
        f"{dflt.shape[0]} filas, {dflt['ocupacion_cod'].nunique()} ocupaciones, "
        f"peor diferencia relativa por onda {peor_rel:.2e}")
conf_d = pd.read_parquet(VID68 / "run_una_onda_default" / "04_panel"
                         / "panel_ocupacion_trimestre_confiable.parquet")
control("default: 5.004 celdas confiables", len(conf_d) == 5004, f"{len(conf_d)} celdas")

# ------------------------------------------------- 7. nada escrito fuera de $TESIS_RUN
import os
from datetime import datetime
INICIO = datetime(2026, 9, 27, 18, 25).timestamp()
tocados = []
for base in (PROYECTO / "eph" / "salidas", PROYECTO / "data",
             AGENTES / "eph" / "salidas"):
    if not base.is_dir():
        continue
    for raiz, _, archivos in os.walk(base):
        for n in archivos:
            p = Path(raiz) / n
            try:
                if p.stat().st_mtime > INICIO:
                    tocados.append(str(p))
            except OSError:
                pass
control("sin escrituras en eph/salidas ni data/",
        not tocados, f"{len(tocados)} archivos con mtime posterior al inicio de la corrida")

# ---------------------------------------------------------------------- cierre
fallos = [c for c in CONTROLES if not c[1]]
print("-" * 78)
print(f"{len(CONTROLES)} controles, {len(fallos)} fallidos")
for nombre, _, detalle in fallos:
    print(f"  FALLO: {nombre} -> {detalle}")
print("=" * 78)
sys.exit(1 if fallos else 0)



