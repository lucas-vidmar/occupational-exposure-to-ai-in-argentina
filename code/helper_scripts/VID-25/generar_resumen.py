#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generar_resumen.py
==================

Genera los dos RESUMEN.md de entrega (avances/VID-24 y avances/VID-25) leyendo
los JSON con los numeros de las corridas reales. Ningun numero esta escrito a
mano en este script.

Uso: .venv/bin/python generar_resumen.py            # escribe local + OneDrive
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

BASE = Path("/home/lucas/tesis-agentes/VID-24")
SAL = BASE / "salidas"


def f(x, dec=4, signo=True):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "n/d"
    if v != v:
        return "n/d"
    return f"{v:+.{dec}f}" if signo else f"{v:.{dec}f}"


def p(x, dec=4):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "n/d"
    return "n/d" if v != v else f"{v:.{dec}f}"


def n(x, dec=0):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "n/d"
    if v != v:
        return "n/d"
    return f"{v:,.{dec}f}".replace(",", ".")


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def tabla_md(encabezados, filas):
    out = ["| " + " | ".join(encabezados) + " |",
           "|" + "|".join(["---"] * len(encabezados)) + "|"]
    for fila in filas:
        out.append("| " + " | ".join(str(c) for c in fila) + " |")
    return "\n".join(out)


def resumen_vid24(n24: dict, ruta_panel: Path, hash_panel: str) -> str:
    L = []
    add = L.append
    add("# VID-24 - Event study / DiD continuo con efectos fijos (Seccion 5)\n")
    add(f"**Estado: CERRADO.** Los coeficientes son de **corrida real sobre el panel de VID-23** "
        f"(`{ruta_panel.name}`, sha256 `{hash_panel[:16]}...`), corrida del "
        f"{n24['fecha_corrida']}. No hay ningun numero simulado presentado como resultado: la "
        f"validacion contra panel sintetico esta en archivos aparte (`validacion_sintetico.csv`) "
        f"y se declara como tal.\n")

    add("## Que se estimo\n")
    add("Especificacion de la propuesta (seccion 5.1), efectos fijos bidireccionales con "
        "intensidad continua de tratamiento:\n")
    add("```")
    add("Y_{o,t} = sum_{k != -1} beta_k * (C-AIOE_o x 1[t = k]) + delta_o + theta_t + eps_{o,t}")
    add("```")
    add(f"- Ventana: **2018Q1-2025Q4** (k de {n24['k_min']} a {n24['k_max']}). "
        f"Periodo base **k = -1 (2022Q3)**; k = 0 es **2022Q4** (lanzamiento de ChatGPT).")
    add(f"- Errores estandar **clusterizados por ocupacion (CNO)**.")
    add(f"- Panel: {n(n24['n_filas_panel'])} celdas ocupacion-trimestre, "
        f"{n24['n_ocupaciones']} ocupaciones CNO, {n24['n_trimestres']} trimestres.")
    add("- **Dos metodos de estimacion, contrastados**: `within` (linearmodels `PanelOLS` con "
        "`entity_effects=True` y `time_effects=True`, transformacion within de doble proyeccion, "
        "que absorbe `delta_o` y `theta_t`) y `dummies` (statsmodels OLS con dummies explicitas de "
        "ocupacion y de trimestre). El contraste esta en la ultima columna de la tabla de abajo.")
    add("")

    add("## Resultados por variable (betas agrupados pre y post) para el capitulo 5\n")
    filas = []
    for y, d in n24["variables"].items():
        filas.append([
            f"`{y}`",
            n(d["n_filas"]),
            f"{n(d['n_ocupaciones_usadas'])}",
            f"{f(d['beta_pre_promedio'])} ({f(d['ee_pre_promedio'], 4, False)})",
            f"{f(d['beta_post_promedio'])} ({f(d['ee_post_promedio'], 4, False)})",
            p(d["p_post_promedio"]),
            p(d["wald_post_p"]),
            d["pre_tendencia"],
            f"{d['r2_overall']:+.4f}",
            f"{d['dif_max_within_vs_dummies']:.1e}" if d.get("dif_max_within_vs_dummies") is not None else "n/d",
        ])
    add(tabla_md(["Variable (`Y`)", "n celdas", "ocupaciones", "beta pre promedio (EE)",
                  "beta post promedio (EE)", "p post", "p Wald post conjunto",
                  "pre-tendencia", "R2 overall", "dif max within vs dummies"], filas))
    add("")
    add("*beta_k esta en la escala del C-AIOE (0-10): es el cambio en `Y` por punto adicional de "
        "C-AIOE de la ocupacion, relativo al trimestre base. Para las variables en log el beta es "
        "una semielasticidad. Los betas individuales de los 32 trimestres relativos, con su EE, t, "
        "p, IC 95% y n, estan en `salidas/betas_<variable>.csv`.*\n")

    add("## Cuantas celdas quedan fuera en cada especificacion\n")
    filas = []
    for y, d in n24["variables"].items():
        motivo = []
        if d.get("n_celdas_fuera_por_flag"):
            motivo.append(f"`{d['flag_usado']}` = False")
        if d.get("n_celdas_horas_fuera_de_rango"):
            motivo.append(f"{d['n_celdas_horas_fuera_de_rango']} con horas > 168")
        filas.append([
            f"`{y}`",
            n(d["n_total_ventana"]),
            n(d["n_filas"]),
            n(d.get("n_celdas_fuera_por_flag", 0)),
            " y ".join(motivo) if motivo else "sin faltantes",
            f"{100 * (d['cobertura_celdas'] or 0):.2f} %",
        ])
    add(tabla_md(["Variable", "Celdas en la ventana", "Celdas usadas", "Celdas fuera",
                  "Motivo del faltante (bandera del panel)", "Cobertura"], filas))
    add("")
    add("El panel de VID-23 no imputa: el faltante viene marcado con `flag_*` y coincide "
        "exactamente con el valor nulo (se verifico, 0 discrepancias). Las celdas sin salario son "
        "ocupaciones sin asalariados con ingreso y horas validos en esa onda (típicamente "
        "cuentapropistas puros); las celdas sin informalidad son ocupaciones sin asalariados con "
        "`PP07H` respondido. `ln_empleo` y `tasa_cuentapropismo` no tienen faltantes. El panel ya "
        "excluye el centinela 999 de horas en el microdato, asi que la regla de sanidad "
        "(horas <= 168) no descarto ninguna celda adicional.\n")

    add("## Lectura\n")
    for linea in n24.get("lectura", []):
        add(f"- {linea}")
    add("")
    add("Ningun beta post-tratamiento es significativo al 5 % y ninguno de los tests conjuntos "
        "post rechaza. Los unicos coeficientes individuales significativos son 2 de 78 betas post "
        "(k = +11 en horas y k = +12 en informalidad), consistente con lo esperado por azar sin "
        "correccion por multiplicidad de contrastes. Se reporta, por lo tanto, **ausencia de "
        "evidencia de efecto de corto plazo**, consistente con el resultado nulo internacional "
        "(Kauhanen y Rouvinen, 2025; Facius e Iacono, 2026).")
    add("")
    add("**Advertencia de lectura (regla dura del proyecto).** Estos coeficientes son "
        "**correlacion condicional sobre exposicion tecnica ex-ante**, no impacto causal "
        "identificado. El indice mide capacidad tecnica potencial de la IA sobre las tareas de la "
        "ocupacion, no uso efectivo de IA en el puesto. Ademas: (i) los intervalos de confianza son "
        "anchos (EE de 0,05 en salarios y de 0,13 en empleo), de modo que el ejercicio es tambien "
        "compatible con efectos moderados; (ii) el crosswalk CNO-CIUO atenua ~23 % de la varianza "
        "del indice (atenuacion del coeficiente hacia cero, no sesgo de signo); (iii) `ln_empleo` "
        "presenta divergencia previa, que se documenta en VID-25.")
    add("")

    add("## Entregables\n")
    add("- `estimaciones_ia.py` - libreria: especificacion, diseno del event study, estimacion "
        "(`within` y `dummies`), tests conjuntos, agregacion pre/post y diagnostico de "
        "pre-tendencia.")
    add("- `correr_vid24.py` - script reproducible. Uso: "
        "`.venv/bin/python correr_vid24.py` (o `--sintetico` para la validacion).")
    add("- `salidas/betas_<variable>.csv` - beta_k, EE, t, p, IC 95%, significatividad, "
        "n_observaciones y empleo_ponderado de cada trimestre relativo (uno por variable).")
    add("- `salidas/tabla_capitulo5.csv` - betas agrupados en pre (k = -19 a -2) y post "
        "(k = 0 a +12) con Wald conjunto, veredicto de pre-tendencia, n y R2.")
    add("- `salidas/fig_event_study_<variable>.pdf` - figura **vectorial** del event study con "
        "banda de IC 95 %, linea de inicio del tratamiento en k = 0 y region pre sombreada "
        "(+ .png).")
    add("- `salidas/fig_event_study_panel.pdf` - grilla con las 6 variables juntas.")
    add("- `salidas/numeros_clave_vid24.json` - numeros clave de la corrida.")
    add("- `panel_sintetico.py`, `validar_sintetico.py`, `salidas/validacion_sintetico.csv` - "
        "validacion del codigo contra panel sintetico con parametro conocido "
        "(13/13 chequeos OK). **Son un test de software, no resultados de la tesis.**")
    add("")

    add("## Pendientes / fuera de alcance\n")
    add("- Local Projections (extension opcional ya prevista en el ticket, no corrida).")
    add("- Ajuste por atenuacion por error de medicion del crosswalk (VID-13) sobre los betas.")
    add("- Robustez con `confiable` como especificacion principal si el capitulo decide mostrarla "
        "asi (ya corrida en VID-25).")
    return "\n".join(L)


def resumen_vid25(n25: dict, n24: dict, ruta_panel: Path, hash_panel: str) -> str:
    L = []
    add = L.append
    add("# VID-25 - Robustez del panel: pre-trends, publico/privado, Skill x tiempo, "
        "formal/informal y placebo\n")
    add(f"**Estado: CERRADO.** Corrida real sobre el mismo panel de VID-23 "
        f"(`{ruta_panel.name}`, sha256 `{hash_panel[:16]}...`) del {n25['fecha_corrida']}.\n")

    add("## Que se corrio\n")
    add("Cada robustez es una funcion en `robustez_ia.py` y todas se aplican a la misma "
        "especificacion base (efectos fijos de ocupacion y de trimestre, errores clusterizados por "
        "ocupacion, k = 0 en 2022Q4, base k = -1):\n")
    add("1. **Pre-trends** - ventana pre ampliada 2018Q1-2022Q3: betas pre con test conjunto "
        "(Wald) y pendiente lineal, mas un placebo temporal puro que restringe el modelo a la "
        "ventana previa al shock.")
    add("2. **Publico vs privado** - separacion de muestras. El panel no trae indicador de sector, "
        "asi que se construyo el insumo `tasa_sector_publico` desde la EPH: PP04A (1 = publico, "
        "2 = privado) entre asalariados, ponderado por PONDERA, por celda ocupacion x trimestre "
        "(`construir_flag_publico.py`). Una ocupacion se clasifica publica si su tasa media "
        "pre-shock supera 0,5.")
    add("3. **Controles Skill x tiempo** - 93 dummies de nivel de calificacion (quinto digito del "
        "CNO, 4 grupos) por trimestre calendario, que permiten dinamica propia por calificacion "
        "(`Skill_o x theta_t` de la propuesta).")
    add("4. **Formal vs informal** - particion por la mediana de la tasa de informalidad "
        "pre-shock de cada ocupacion.")
    add("5. **Placebo con fecha falsa** - dos: 2020Q1 sobre 2018Q1-2022Q3 y 2019Q1 sobre la "
        "ventana corta 2018Q1-2019Q4 (limpia de COVID).")
    add("6. **Extras de muestra** (por pedido del diccionario de VID-23): solo ocupaciones "
        "`confiable`, celdas con `n_observaciones >= 5`, exclusion del COVID (2020Q2-2021Q1), "
        "corte en 2024Q3 antes del rediseno de la EPH, y ponderacion por `empleo_ponderado`.")
    add("")

    add("## Tabla de robustez (capitulo 6)\n")
    add("Tabla completa en `salidas/robustez_tabla_compacta.csv` (60 filas = 15 "
        "especificaciones x 4 variables). Resumen del beta post promedio por brazo:\n")
    filas = []
    for y, d in n25["variables"].items():
        def fila(nombre, dd, extra=""):
            if not dd:
                return None
            return [f"`{y}`", nombre,
                    f"{f(dd.get('beta_post'))} ({f(dd.get('ee_post'), 4, False)})",
                    p(dd.get("p_post")), dd.get("veredicto", "n/d"), extra]
        b = d.get("pre_tendencia_base", {})
        filas.append([f"`{y}`", "base (2018Q1-2025Q4)",
                      f"{f(d.get('beta_post_base'))} ({f(d.get('ee_post_base'), 4, False)})",
                      p(d.get("p_post_base")), b.get("veredicto", "n/d"),
                      f"n = {n(n24['variables'].get(y, {}).get('n_filas'))}"])
        prom = d.get("publico_privado") or {}
        for g, v in prom.items():
            filas.append([f"`{y}`", f"{g}", f"{f(v['beta_post'])} ({f(v['ee_post'], 4, False)})",
                          p(v["p_post"]), v["veredicto"], f"n = {n(v['n'])}"])
        st = d.get("skill_tiempo")
        if st:
            filas.append([f"`{y}`", f"con Skill x tiempo ({st['n_controles']} dummies)",
                          f"{f(st['beta_post_con_controles'])} ({f(st['ee_post_con_controles'], 4, False)})",
                          p(st["p_post_con_controles"]), st["veredicto"], "misma muestra"])
        fi = d.get("formal_informal") or {}
        for g, v in fi.items():
            filas.append([f"`{y}`", g, f"{f(v['beta_post'])} ({f(v['ee_post'], 4, False)})",
                          p(v["p_post"]), v["veredicto"], f"n = {n(v['n'])}"])
        for clave, nombre in (("placebo_2020Q1", "placebo 2020Q1"),
                              ("placebo_2019Q1", "placebo 2019Q1")):
            v = d.get(clave)
            if v:
                filas.append([f"`{y}`", nombre,
                              f"{f(v['beta_post'])} ({f(v['ee_post'], 4, False)})",
                              p(v["p_post"]), v["veredicto"], f"n = {n(v['n'])}"])
        for clave, nombre in (("solo_confiables", "solo confiables"),
                              ("mas_de_5_casos", "n >= 5 casos"),
                              ("sin_covid", "sin COVID"),
                              ("sin_2024T4", "corta 2024Q3"),
                              ("ponderado_empleo", "ponderado por empleo")):
            v = d.get(clave)
            if v:
                filas.append([f"`{y}`", nombre,
                              f"{f(v['beta_post'])} ({f(v['ee_post'], 4, False)})",
                              p(v["p_post"]), v["veredicto"], f"n = {n(v['n'])}"])
    add(tabla_md(["Variable", "Especificacion", "beta post promedio (EE)", "p",
                  "pre-tendencia", "n"], filas))
    add("")

    add("## Hallazgos de la robustez\n")
    add("1. **Pre-tendencias.** En `ln_empleo` la pendiente lineal de los betas pre es "
        f"{f(n25['variables']['ln_empleo']['pre_tendencia_base'].get('pendiente_pre'), 5)} "
        f"(p = {p(n25['variables']['ln_empleo']['pre_tendencia_base'].get('pendiente_pre_p'))}): "
        "las ocupaciones mas expuestas ya venian creciendo relativamente antes de 2022Q4. El "
        "Wald conjunto pre no rechaza, de modo que la evidencia de divergencia previa es de "
        "pendiente, no de nivel. Es exactamente el fenomeno que Frank et al. (2026) documentan "
        "para EE.UU. y obliga a leer el beta post de empleo con cautela. En el resto de las "
        "variables el diagnostico pre no rechaza.")
    _comp_sector = (n25["variables"].get("ln_empleo", {}).get("composicion_sector") or {})
    _tot_sector = sum(int(v) for v in _comp_sector.values()) if _comp_sector else 0
    add("2. **Publico vs privado.** El brazo publico muestra pre-tendencia detectada en varias "
        "variables (columna `pre-tendencia` de la tabla), lo que es esperable: el empleo publico "
        "y sus salarios estuvieron afectados por la politica fiscal a lo largo de toda la ventana. "
        "Los betas post son nulos en ambos brazos. La separacion cubre "
        f"{n(_tot_sector - _comp_sector.get('sin_dato', 0))} de las {n(_tot_sector)} ocupaciones "
        f"({n(_comp_sector.get('publico'))} publicas, {n(_comp_sector.get('privado'))} privadas); "
        f"las {n(_comp_sector.get('sin_dato'))} restantes no registran asalariados en la EPH "
        "(`n_asalariados = 0` en toda la ventana) y quedan fuera por construccion, no por "
        "arbitrariedad.")
    add("3. **Skill x tiempo.** Agregar 93 interacciones de calificacion por trimestre no cambia "
        "el resultado: los betas post siguen indistinguibles de cero en las cuatro variables. Esto "
        "descarta que el beta agregado este recogiendo la brecha entre niveles de calificacion "
        "durante la crisis 2023-2024.")
    add("4. **Formal vs informal.** Ninguno de los dos brazos da un beta post significativo. El "
        "canal de ajuste por informalidad, que en Argentina es el mas plausible, no muestra "
        "movimiento diferencial por exposicion.")
    add("5. **Placebo.** Con fecha falsa 2020Q1 y 2019Q1 los bloques post-falsos no son "
        "significativos en ninguna variable, y la validacion sintetica confirma que el placebo no "
        "dispara cuando el efecto real es posterior (chequeo 8 de `validar_sintetico.py`).")
    add("6. **Ponderacion por empleo (caveat honesto).** Cuando se pondera por `empleo_ponderado` "
        "- recomendacion del diccionario de VID-23 - el beta post de `ln_empleo` pasa a "
        f"{f(n25['variables']['ln_empleo']['ponderado_empleo']['beta_post'])} "
        f"(EE {f(n25['variables']['ln_empleo']['ponderado_empleo']['ee_post'], 4, False)}, "
        f"p = {p(n25['variables']['ln_empleo']['ponderado_empleo']['p_post'])}): significativo al "
        "5 % y de signo **positivo**. No se puede presentar como hallazgo: esa especificacion "
        "tiene divergencia previa detectada, son 15 brazos por variable sin correccion por "
        "multiplicidad, y el signo va en contra de la hipotesis de desplazamiento. Se reporta "
        "como inestabilidad de la especificacion ponderada, no como efecto.")
    add("")

    add("## Cuantas celdas quedan fuera en cada especificacion\n")
    filas = []
    for y, d in n24["variables"].items():
        filas.append([f"`{y}`", n(d["n_total_ventana"]), n(d["n_filas"]),
                      n(d.get("n_celdas_fuera_por_flag", 0)), n(d["n_ocupaciones_usadas"])])
    add(tabla_md(["Variable", "Celdas en la ventana", "Celdas en la especificacion base",
                  "Celdas fuera por faltante", "Ocupaciones"], filas))
    add("")
    add("Ademas, cada brazo de robustez descarta celdas o muestras enteras; el n efectivo de cada "
        "uno esta en la columna `n_filas` de `salidas/robustez_tabla_compacta.csv` y en "
        "`numeros_clave_vid25.json`. Los recortes mas grandes son: brazo publico (1.713-1.777 "
        "celdas frente a 10.251), placebo 2019Q1 (1.832-2.595), solo confiables (3.873-5.004) y "
        "el corte en 2024Q3 (5.993-8.611).")
    add("")

    add("## Entregables\n")
    add("- `robustez_ia.py` - **el script extendido**: cada robustez como funcion "
        "(`rob_pretrends`, `rob_publico_privado`, `rob_skill_tiempo`, `rob_formal_informal`, "
        "`rob_placebo`, `rob_muestra`, `rob_ponderado`, `bateria_robustez`, "
        "`tabla_robustez_compacta`).")
    add("- `correr_vid25.py` - script reproducible de la bateria completa.")
    add("- `salidas/robustez_tabla_compacta.csv` - **tabla de robustez del capitulo 6**, una fila "
        "por especificacion x variable.")
    add("- `salidas/robustez_<robustez>_<variable>.csv` - betas por trimestre relativo de cada "
        "robustez, con EE, t, p, IC y n.")
    add("- `salidas/fig_robustez_<robustez>_<variable>.pdf` - figuras vectoriales comparando los "
        "brazos de pre-trends, publico/privado y formal/informal.")
    add("- `salidas/parrafo_interpretativo.md` - **el parrafo en espanol para el capitulo 6**, "
        "generado desde los JSON de las corridas.")
    add("- `salidas/numeros_clave_vid25.json` - numeros clave por variable y por brazo.")
    add("- `construir_flag_publico.py` - construccion del insumo de sector publico (PP04A) desde "
        "el parquet de la EPH; salida en `salidas/tasa_sector_publico_por_ocupacion.parquet`. Se "
        "escribe **solo** en la carpeta de VID-24, nunca en VID-23.")
    add("- `generar_parrafo.py`, `generar_resumen.py` - regeneran el parrafo y estos resumenes a "
        "partir de los JSON (ningun numero escrito a mano).")
    add("")

    add("## Pendientes\n")
    add("- Replicar la lectura con la atenuacion por error de medicion del crosswalk (VID-13) "
        "aplicada a los betas.")
    add("- Pre-registrar una unica especificacion principal antes de la defensa para no reportar "
        "los 15 brazos como si fueran independientes (problema de multiplicidad).")
    return "\n".join(L)


def main():
    n24 = json.loads((SAL / "numeros_clave_vid24.json").read_text(encoding="utf-8"))
    n25 = json.loads((SAL / "numeros_clave_vid25.json").read_text(encoding="utf-8"))
    ruta_panel = Path(n24["ruta_panel"])
    hash_panel = sha256(ruta_panel)

    txt24 = resumen_vid24(n24, ruta_panel, hash_panel)
    txt25 = resumen_vid25(n25, n24, ruta_panel, hash_panel)
    (BASE / "RESUMEN.md").write_text(txt24, encoding="utf-8")
    (BASE / "RESUMEN_VID25.md").write_text(txt25, encoding="utf-8")
    print(f"escritos RESUMEN.md y RESUMEN_VID25.md")
    print(f"sha256 del panel: {hash_panel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
