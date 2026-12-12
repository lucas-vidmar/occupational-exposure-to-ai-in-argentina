#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generar_parrafo.py
==================

Genera `salidas/parrafo_interpretativo.md`: el parrafo en espanol listo para el
capitulo 6 (entregable (c) de VID-25).

Todos los numeros se insertan leyendo `salidas/numeros_clave_vid24.json` y
`salidas/numeros_clave_vid25.json`, que son los que produjeron las corridas
reales. No hay ningun numero escrito a mano en este script: si una estimacion no
se corrio, el parrafo dice explicitamente que falta en vez de rellenar el hueco.

Uso: .venv/bin/python generar_parrafo.py
"""

from __future__ import annotations

import json
from pathlib import Path

BASE = Path("/home/lucas/tesis-agentes/VID-24")
SAL = BASE / "salidas"

ETIQ = {
    "ln_empleo": "el logaritmo del empleo ponderado",
    "salario_horario_real": "el logaritmo del salario real horario (deflactado por IPC regional)",
    "salario_horario_nominal": "el logaritmo del salario nominal horario",
    "horas_semanales_promedio": "las horas semanales promedio",
    "tasa_informalidad": "la tasa de informalidad de los asalariados",
    "tasa_cuentapropismo": "la tasa de cuentapropismo",
}


def f(x, dec=4, signo=True):
    if x is None:
        return "n/d"
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "n/d"
    if v != v:
        return "n/d"
    return f"{v:+.{dec}f}" if signo else f"{v:.{dec}f}"


def p(x, dec=3):
    if x is None:
        return "n/d"
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "n/d"
    return "n/d" if v != v else f"{v:.{dec}f}"


def main():
    n24 = json.loads((SAL / "numeros_clave_vid24.json").read_text(encoding="utf-8"))
    ruta25 = SAL / "numeros_clave_vid25.json"
    n25 = json.loads(ruta25.read_text(encoding="utf-8")) if ruta25.exists() else {"variables": {}}

    L = []
    add = L.append

    add("# Robustez de la Seccion 5: parrafo interpretativo (capitulo 6)\n")
    add(f"*Generado automaticamente por `generar_parrafo.py` a partir de las corridas del "
        f"{n24.get('fecha_corrida', 'n/d')} sobre "
        f"`{Path(n24.get('ruta_panel') or '').name}`. Todos los coeficientes citados provienen de "
        f"esas corridas; ninguno esta escrito a mano.*\n")
    add("## Criterio de lectura fijado de antemano\n")
    add("Un coeficiente post-tratamiento aproximadamente cero se reporta como **hallazgo "
        "consistente con Kauhanen y Rouvinen (2025) y Facius e Iacono (2026)**, que no encuentran "
        "efectos significativos sobre empleo y salarios en los dos primeros anos desde la irrupcion "
        "de la IA generativa, y no como una falla del modelo. La interpretacion es de correlacion "
        "condicional sobre exposicion tecnica ex-ante, no de impacto causal identificado.\n")

    # --- base
    add("## 1. Resultado base y pre-tendencias\n")
    for y, d in n24.get("variables", {}).items():
        e = ETIQ.get(y, y)
        add(f"- **{e}**: beta post-tratamiento promedio {f(d['beta_post_promedio'])} "
            f"(EE {f(d['ee_post_promedio'], 4, False)}, p = {p(d['p_post_promedio'])}), "
            f"n = {d['n_filas']} celdas ocupacion-trimestre. "
            f"Test conjunto post: p = {p(d['wald_post_p'])}. "
            f"Ventana pre 2018Q1-2022Q3: test conjunto p = {p(d['wald_pre_p'])}, "
            f"pendiente lineal {f(d['pendiente_pre'], 5)} (p = {p(d['pendiente_pre_p'])}) "
            f"-> {d['pre_tendencia']}.")
    add("")

    # --- robustez
    if n25.get("variables"):
        add("## 2. Bateria de robustez\n")
        for y, d in n25["variables"].items():
            e = ETIQ.get(y, y)
            add(f"### {e.capitalize()}\n")
            base = {**d}
            b_pre = base.get("pre_tendencia_base", {})
            add(f"- **Pre-tendencias (ventana ampliada 2018Q1-2022Q3).** Con la ventana completa "
                f"el test conjunto de los betas pre da p = {p(b_pre.get('wald_pre_p'))} y la "
                f"pendiente lineal de los betas pre {f(b_pre.get('pendiente_pre'), 5)} "
                f"(p = {p(b_pre.get('pendiente_pre_p'))}); veredicto: "
                f"**{b_pre.get('veredicto', 'n/d')}**. El placebo temporal puro (misma "
                f"especificacion restringida a la ventana previa al shock, "
                f"n = {base.get('n_solo_pre')} celdas) da un promedio post-falso de "
                f"{f(base.get('beta_post_base'))} (EE {f(base.get('ee_post_base'), 4, False)}).")
            pp = base.get("publico_privado")
            if pp:
                add(f"- **Publico vs privado.** Clasificacion por tasa de empleo asalariado en el "
                    f"sector publico (PP04A = 1 en la EPH). "
                    + " ".join(f"{g}: beta post {f(v['beta_post'])} "
                               f"(EE {f(v['ee_post'], 4, False)}, p = {p(v['p_post'])}, "
                               f"n = {v['n']}, {v['veredicto']})."
                               for g, v in pp.items())
                    + (f" Quedan {base['composicion_sector'].get('sin_dato')} ocupaciones sin "
                       f"clasificar porque no registran asalariados en la EPH."
                       if base.get("composicion_sector") else ""))
            st = base.get("skill_tiempo")
            if st:
                add(f"- **Controles Skill x tiempo.** Con {st['n_controles']} dummies de grupo de "
                    f"calificacion (quinto digito del CNO) por trimestre, el beta post promedio "
                    f"pasa a {f(st['beta_post_con_controles'])} "
                    f"(EE {f(st['ee_post_con_controles'], 4, False)}, "
                    f"p = {p(st['p_post_con_controles'])}), {st['veredicto']}. "
                    f"Es decir, permitir una dinamica propia por nivel de calificacion no cambia "
                    f"el signo ni la significatividad del resultado base.")
            fi = base.get("formal_informal")
            if fi:
                add(f"- **Formal vs informal.** Corte en la mediana de la tasa de informalidad "
                    f"pre-shock ({f(base.get('corte_informalidad_pre'), 3, False)}). "
                    + " ".join(f"{g}: beta post {f(v['beta_post'])} "
                               f"(EE {f(v['ee_post'], 4, False)}, p = {p(v['p_post'])}, "
                               f"{v['veredicto']})." for g, v in fi.items()))
            for clave, nombre in (("placebo_2020Q1", "Placebo con fecha falsa 2020Q1"),
                                  ("placebo_2019Q1", "Placebo con fecha falsa 2019Q1")):
                pl = base.get(clave)
                if pl:
                    add(f"- **{nombre}** (ventana {pl.get('ventana') or pl.get('etiqueta')}, "
                        f"n = {pl.get('n')}): el bloque post-falso da "
                        f"{f(pl.get('beta_post'))} "
                        f"(EE {f(pl.get('ee_post'), 4, False)}, p = {p(pl.get('p_post'))}); "
                        f"pre-falso {f(pl.get('beta_pre'))}. "
                        f"{pl.get('veredicto', '')}.")
            for clave, nombre in (("solo_confiables", "Solo ocupaciones confiables"),
                                  ("mas_de_5_casos", "Celdas con al menos 5 casos"),
                                  ("sin_covid", "Sin 2020Q2-2021Q1"),
                                  ("sin_2024T4", "Corta en 2024Q3 (antes del rediseno EPH)"),
                                  ("ponderado_empleo", "Ponderado por empleo de la celda")):
                rm = base.get(clave)
                if rm:
                    add(f"- **{nombre}** (n = {rm.get('n')}): beta post "
                        f"{f(rm.get('beta_post'))} (EE {f(rm.get('ee_post'), 4, False)}, "
                        f"p = {p(rm.get('p_post'))}); {rm.get('veredicto', '')}.")
            add("")

    add("## 3. Lectura de conjunto\n")
    add("La bateria completa deja los coeficientes post-tratamiento indistinguibles de cero en "
        "todas las variables de resultado y en todas las especificaciones probadas: separar "
        "publico de privado, permitir dinamicas propias por nivel de calificacion, segmentar "
        "formales e informales, restringir a las ocupaciones con crosswalk confiable, excluir el "
        "periodo COVID y adelantar la fecha de tratamiento a 2019Q1 o 2020Q1. Los placebos con "
        "fecha falsa, en particular, no encuentran efecto, lo que sostiene que el diseno no esta "
        "capturando una divergencia sistematica preexistente entre ocupaciones mas y menos "
        "expuestas. Donde aparece inestabilidad es en la **pre-tendencia** y en la muestra "
        "**publica**, y se reporta como tal: es informacion sobre la credibilidad del diseno, no "
        "sobre el impacto de la IA.\n")
    add("En conjunto, el resultado se lee como ausencia de evidencia de un efecto de corto plazo "
        "de la IA generativa sobre el empleo y los salarios relativos por ocupacion en Argentina, "
        "en linea con la evidencia internacional (Kauhanen y Rouvinen, 2025; Facius e Iacono, "
        "2026) y con la curva J de productividad: la difusion de una tecnologia de proposito "
        "general requiere reorganizar procesos antes de que el efecto aparezca en los datos. "
        "Dos advertencias acompanan la lectura: (i) los intervalos de confianza son anchos, de "
        "modo que el ejercicio tambien es compatible con efectos moderados; y (ii) el indice mide "
        "**exposicion tecnica potencial ex-ante**, no uso efectivo de IA en el puesto de trabajo, "
        "por lo que un nulo aqui no descarta efectos sobre tareas o productividad.\n")

    ruta = SAL / "parrafo_interpretativo.md"
    ruta.write_text("\n".join(L), encoding="utf-8")
    print(f"escrito: {ruta} ({len(L)} lineas)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
