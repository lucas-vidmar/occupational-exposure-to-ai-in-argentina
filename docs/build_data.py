#!/usr/bin/env python3
"""Build docs/data.json for the interactive web companion from authoritative paper outputs.

Zero third-party Python dependencies (standard library only).
Generates complete bilingual (EN / ES) descriptions for all 443 CNO-2001 occupations
and ISCO-08 sub-major group labels for the probabilistic crosswalk explorer.
"""
import csv
import json
import os
import shutil
from collections import defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(SCRIPT_DIR)
TESIS_DIR = os.path.dirname(REPO_DIR)

# Official INDEC CNO-2001 2-digit occupational domains (EN & ES)
CNO_DOMAIN = {
    "00": ("Executive branch officials (national, provincial & municipal)", "Funcionarios del poder ejecutivo (nacional, provincial y municipal)"),
    "01": ("Legislative branch officials (national, provincial & municipal)", "Funcionarios del poder legislativo (nacional, provincial y municipal)"),
    "02": ("Judicial branch officials (federal, national & provincial)", "Funcionarios del poder judicial (federal, nacional y provincial)"),
    "03": ("Directors of state agencies, enterprises & public institutions", "Directivos de organismos, empresas e instituciones estatales"),
    "04": ("Directors of social, community & non-profit institutions", "Directivos de instituciones sociales"),
    "05": ("Directors of micro and small enterprises (1–5 workers)", "Directivos de pequeñas y microempresas (1 a 5 personas)"),
    "06": ("Directors of medium private enterprises (6–40 workers)", "Directivos de medianas empresas privadas (6 a 40 personas)"),
    "07": ("Directors of large private enterprises (41+ workers)", "Directivos de grandes empresas privadas (41 personas y más)"),
    "10": ("administration, planning & management control", "administración, planificación y control de gestión"),
    "11": ("legal & judicial services", "ocupaciones jurídico-legales"),
    "20": ("budgetary, accounting & financial management", "gestión presupuestaria, contable y financiera"),
    "30": ("direct retail & telephone sales", "comercialización directa (tradicional y telefónica)"),
    "31": ("commercial brokerage, door-to-door sales & promotion", "corretaje comercial, venta domiciliaria y promoción"),
    "32": ("indirect & wholesale trade", "comercialización indirecta"),
    "33": ("street & itinerant sales", "comercialización ambulante y callejera"),
    "34": ("transport & freight driving", "transporte"),
    "35": ("telecommunications", "telecomunicaciones"),
    "36": ("warehousing & storage", "almacenaje"),
    "40": ("healthcare & medical services", "salud y sanidad"),
    "41": ("education & teaching", "educación"),
    "42": ("scientific & technological research", "investigación científica y tecnológica"),
    "43": ("advisory & consulting services", "asesoría y consultoría"),
    "44": ("environmental protection & hazard prevention", "prevención de siniestros y atención del medio ambiente"),
    "45": ("mass media & communications", "comunicación de masas"),
    "46": ("social, community, political, union & religious services", "servicios sociales, comunales, políticos, gremiales y religiosos"),
    "47": ("private security & civil surveillance", "servicios de vigilancia y seguridad civil"),
    "48": ("police services", "servicios policiales"),
    "49": ("armed forces, gendarmerie & coast guard", "FFAA, Gendarmería y Prefectura"),
    "50": ("arts & creative production", "arte"),
    "51": ("sports & physical training", "deporte"),
    "52": ("recreation & entertainment", "recreación"),
    "53": ("food service & hospitality", "servicios gastronómicos"),
    "54": ("lodging & tourism", "alojamiento y turismo"),
    "55": ("domestic household service", "servicio doméstico"),
    "56": ("non-domestic cleaning services", "servicios de limpieza no doméstica"),
    "57": ("personal care & assistance", "cuidado y atención de personas"),
    "58": ("miscellaneous personal & social services", "otros servicios sociales varios"),
    "60": ("crop & agricultural production", "producción agrícola"),
    "61": ("livestock production", "producción ganadera"),
    "62": ("forestry production", "producción forestal"),
    "63": ("beekeeping, poultry & small-animal production", "producción apícola, avícola y de especies menores"),
    "64": ("fisheries & aquaculture", "producción pesquera"),
    "65": ("hunting & wildlife gathering", "caza"),
    "70": ("mining & extractive production", "producción extractiva"),
    "71": ("energy, water & gas production", "producción de energía, agua y gas"),
    "72": ("building, infrastructure & utility network construction", "construcción edilicia, infraestructura y redes"),
    "80": ("industrial & craft manufacturing", "producción industrial y artesanal"),
    "81": ("software development & IT production", "producción de software"),
    "82": ("consumer goods repair", "reparación de bienes de consumo"),
    "90": ("installation & maintenance of production machinery", "instalación y mantenimiento de maquinaria productiva"),
    "91": ("productive technological development", "desarrollo tecnológico productivo"),
    "92": ("installation & maintenance of service equipment & systems", "instalación y mantenimiento de equipos y sistemas de servicios"),
}

SKILL_EN = {"1": "professional", "2": "technical", "3": "operative", "4": "unskilled"}
SKILL_ES = {"1": "calificación profesional", "2": "calificación técnica", "3": "calificación operativa", "4": "no calificados"}

# ILO ISCO-08 2-digit sub-major groups (EN & ES)
ISCO_2D = {
    "11": ("Chief executives, senior officials & legislators", "Directores ejecutivos, funcionarios superiores y legisladores"),
    "12": ("Administrative & commercial managers", "Directores administradores y comerciales"),
    "13": ("Production & specialized services managers", "Directores de producción y operaciones"),
    "14": ("Hospitality, retail & other services managers", "Gerentes de hoteles, restaurantes, comercios y otros servicios"),
    "21": ("Science & engineering professionals", "Profesionales de las ciencias y de la ingeniería"),
    "22": ("Health professionals", "Profesionales de la salud"),
    "23": ("Teaching professionals", "Profesionales de la enseñanza"),
    "24": ("Business & administration professionals", "Especialistas en organización de la administración y empresas"),
    "25": ("ICT professionals", "Profesionales de tecnología de la información y comunicaciones"),
    "26": ("Legal, social & cultural professionals", "Profesionales en derecho, ciencias sociales y culturales"),
    "31": ("Science & engineering associate professionals", "Profesionales técnicos de las ciencias y la ingeniería"),
    "32": ("Health associate professionals", "Profesionales técnicos de la salud"),
    "33": ("Business & administration associate professionals", "Profesionales técnicos en operaciones financieras y administrativas"),
    "34": ("Legal, social, cultural & related associate professionals", "Profesionales técnicos de servicios jurídicos, sociales y culturales"),
    "35": ("Information & communications technicians", "Técnicos de la tecnología de la información y comunicaciones"),
    "41": ("General & keyboard clerks", "Oficinistas generales y operadores de teclado"),
    "42": ("Customer services clerks", "Empleados en trato directo con el público"),
    "43": ("Numerical & material recording clerks", "Empleados contables y encargados del registro de materiales"),
    "44": ("Other clerical support workers", "Otro personal de apoyo administrativo"),
    "51": ("Personal service workers", "Trabajadores de los servicios personales"),
    "52": ("Sales workers", "Vendedores"),
    "53": ("Personal care workers", "Trabajadores de los cuidados personales"),
    "54": ("Protective services workers", "Personal de los servicios de protección"),
    "61": ("Market-oriented skilled agricultural workers", "Agricultores y trabajadores calificados de explotaciones agropecuarias"),
    "62": ("Market-oriented skilled forestry, fishery & hunting workers", "Trabajadores forestales calificados, pescadores y cazadores"),
    "63": ("Subsistence farmers, fishers, hunters & gatherers", "Trabajadores agropecuarios, pescadores y cazadores de subsistencia"),
    "71": ("Building & related trades workers", "Oficiales y operarios de la construcción"),
    "72": ("Metal, machinery & related trades workers", "Oficiales y operarios de la metalurgia y construcción mecánica"),
    "73": ("Handicraft & printing workers", "Artesanos y operarios de las artes gráficas"),
    "74": ("Electrical & electronic trades workers", "Trabajadores especializados en electricidad y electrotecnología"),
    "75": ("Food processing, woodworking, garment & other craft workers", "Operarios de procesamiento de alimentos, confección y madera"),
    "81": ("Stationary plant & machine operators", "Operadores de instalaciones fijas y máquinas"),
    "82": ("Assemblers", "Ensambladores"),
    "83": ("Drivers & mobile plant operators", "Conductores de vehículos y operadores de equipos pesados móviles"),
    "91": ("Cleaners & helpers", "Limpiadores y asistentes"),
    "92": ("Agricultural, forestry & fishery labourers", "Peones agropecuarios, pesqueros y forestales"),
    "93": ("Labourers in mining, construction, manufacturing & transport", "Peones de la minería, construcción, industria y transporte"),
    "94": ("Food preparation assistants", "Ayudantes de preparación de alimentos"),
    "95": ("Street & related sales & service workers", "Vendedores ambulantes y trabajadores afines"),
    "96": ("Refuse workers & other elementary workers", "Recolectores de desechos y otras ocupaciones elementales"),
}


def fnum(val):
    if val is None or val == "":
        return None
    return float(str(val).replace(",", "."))


def build_cno_labels(cno):
    """Build clean, consistent English and Spanish descriptions from the 5-digit CNO-2001 code."""
    g2 = cno[:2]
    hier = cno[2]   # 0=Director, 1=Self-employed, 2=Supervisor/Head, 3=Salaried worker
    tech = cno[3]   # 0=Unspecified, 1=No machinery, 2=Electromechanical machinery, 3=IT/computer systems
    sk = cno[4]     # 1=Professional, 2=Technical, 3=Operative, 4=Unskilled

    dom_en, dom_es = CNO_DOMAIN.get(g2, (f"CNO group {g2}", f"Grupo CNO {g2}"))

    # Management / Directors (00–07)
    if g2 in ("00", "01", "02", "03", "04", "05", "06", "07"):
        en = f"{dom_en} ({SKILL_EN[sk]})"
        es = f"{dom_es} ({SKILL_ES[sk]})"
        return en, es

    # Prefix by hierarchy + technology
    if hier == "2":
        pre_en, pre_es = "Supervisors & heads of", "Jefes de"
    elif hier == "1":
        if tech == "3":
            pre_en, pre_es = "Self-employed IT/computer systems operators in", "Cuenta propia operadores de sistemas informatizados de"
        elif tech == "2":
            pre_en, pre_es = "Self-employed machinery & equipment operators in", "Cuenta propia con operación de maquinaria de"
        else:
            pre_en, pre_es = "Self-employed workers (non-machinery) in", "Cuenta propia sin operación de maquinaria de"
    else:  # salaried (3) or other
        if tech == "3":
            pre_en, pre_es = "IT & computerized systems operators in", "Operadores de sistemas informatizados de"
        elif tech == "2":
            if g2 == "34":
                pre_en, pre_es = "Drivers & vehicle/equipment operators in", "Conductores y operadores de maquinaria de"
            else:
                pre_en, pre_es = "Machinery & electromechanical operators in", "Operadores de maquinaria y equipos electromecánicos de"
        else:
            if g2 in ("30", "33"):
                pre_en, pre_es = "Sales workers in", "Vendedores y trabajadores de"
            else:
                pre_en, pre_es = "Workers (non-machinery) in", "Trabajadores sin operación de maquinaria de"

    en = f"{pre_en} {dom_en} ({SKILL_EN[sk]})"
    es = f"{pre_es} {dom_es} ({SKILL_ES[sk]})"
    return en, es


def build_cross_country():
    piz_path = os.path.join(TESIS_DIR, "avances/VID-79/salidas/curvas_acumuladas_pizzinelli_normalizado.csv")
    arg_path = os.path.join(TESIS_DIR, "avances/VID-68/artefactos/figuras/tabla_percentiles_curvas_completas.csv")

    piz_map = {
        "Reino Unido": "uk",
        "Estados Unidos": "us",
        "Brasil": "br",
        "Colombia (sigla CL, inferida)": "co",
        "Sudafrica": "za",
        "India": "in",
    }

    curves = {"AIOE": defaultdict(list), "C-AIOE": defaultdict(list)}

    with open(piz_path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f, delimiter=";"):
            cid = piz_map.get(row["pais"])
            if not cid:
                continue
            idx = row["indice"]
            curves[idx][cid].append([
                round(fnum(row["ocshare"]), 4),
                round(fnum(row["empleo_acumulado"]), 4),
            ])

    for idx in curves:
        for cid in curves[idx]:
            curves[idx][cid].sort(key=lambda x: x[0])

    grid = [round(i * 0.05, 4) for i in range(21)]
    arg_raw = {("AIOE", "principal"): [], ("C-AIOE", "principal"): [],
               ("AIOE", "solo_confiable"): [], ("C-AIOE", "solo_confiable"): []}
    with open(arg_path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f, delimiter=";"):
            if row["anio"] == "2022" and row["muestra"] in ("principal", "solo_confiable"):
                key = (row["indice"], row["muestra"])
                if key in arg_raw:
                    arg_raw[key].append((fnum(row["pct"]), fnum(row["acum"])))

    for (idx, sample), pts in arg_raw.items():
        pts.sort(key=lambda x: x[0])
        cid = "ar" if sample == "principal" else "ar_rel"
        series = []
        for q in grid:
            if q <= 0:
                series.append([0.0, 0.0])
            else:
                val = 0.0
                for p, a in pts:
                    if p <= q + 1e-9:
                        val = a
                    else:
                        break
                series.append([q, round(val, 4)])
        curves[idx][cid] = series

    def cuts(series):
        p40 = next(y for x, y in series if abs(x - 0.4) < 1e-6)
        p80 = next(y for x, y in series if abs(x - 0.8) < 1e-6)
        return round(p40 * 100, 1), round((1.0 - p80) * 100, 1)

    meta = [
        {"id": "ar",     "year": "2022",    "name_en": "Argentina",               "name_es": "Argentina",                "color": "var(--chart-1)", "dash": False, "primary": True},
        {"id": "uk",     "year": "2022",    "name_en": "United Kingdom",          "name_es": "Reino Unido",              "color": "var(--chart-2)", "dash": False, "primary": False},
        {"id": "us",     "year": "2019",    "name_en": "United States",           "name_es": "Estados Unidos",           "color": "var(--chart-3)", "dash": False, "primary": False},
        {"id": "br",     "year": "2022",    "name_en": "Brazil",                  "name_es": "Brasil",                   "color": "var(--chart-4)", "dash": False, "primary": False},
        {"id": "co",     "year": "2022",    "name_en": "Colombia",                "name_es": "Colombia",                 "color": "var(--chart-5)", "dash": True,  "primary": False},
        {"id": "za",     "year": "2019",    "name_en": "South Africa",            "name_es": "Sudáfrica",                "color": "var(--chart-6)", "dash": True,  "primary": False},
        {"id": "in",     "year": "2018-19", "name_en": "India",                   "name_es": "India",                    "color": "var(--chart-7)", "dash": False, "primary": False},
        {"id": "ar_rel", "year": "2022",    "name_en": "Argentina (reliable only)", "name_es": "Argentina (solo confiables)", "color": "var(--chart-8)", "dash": True, "primary": False, "sensitivity": True},
    ]

    summary = []
    for m in meta:
        a40, a80 = cuts(curves["AIOE"][m["id"]])
        c40, c80 = cuts(curves["C-AIOE"][m["id"]])
        summary.append({
            **m,
            "aioe_lt40": a40,
            "aioe_gt80": a80,
            "caioe_lt40": c40,
            "caioe_gt80": c80,
        })

    return {
        "countries": summary,
        "curves": {
            "AIOE": dict(curves["AIOE"]),
            "C-AIOE": dict(curves["C-AIOE"]),
        },
    }


def build_occupations():
    cw_path = os.path.join(TESIS_DIR, "avances/VID-68/artefactos/insumos/crosswalk_CNO_a_AIOE_validado.csv")
    emp22_path = os.path.join(TESIS_DIR, "avances/VID-64/data/empleo_2022_por_cno.csv")
    mat_path = os.path.join(REPO_DIR, "data/intermediate/two_wave_inputs/matriz_CNO_CIUO_probabilidad.csv")
    inf_path = os.path.join(REPO_DIR, "data/results/informalidad_por_tramo_exposicion_2022.csv")

    emp22 = {}
    with open(emp22_path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f, delimiter=";"):
            cno = str(row["cno5"]).zfill(5)
            emp22[cno] = round(fnum(row["poblacion"]))

    mat_by_cno = defaultdict(list)
    with open(mat_path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f, delimiter=";"):
            cno = str(row["pp04d_cod"]).zfill(5)
            ciuo = str(row["pp04d_ciuo"]).strip().zfill(4)
            grp_en, grp_es = ISCO_2D.get(ciuo[:2], (f"ISCO-08 group {ciuo[:2]}", f"Grupo CIUO-08 {ciuo[:2]}"))
            mat_by_cno[cno].append({
                "isco": ciuo,
                "label_en": grp_en,
                "label_es": grp_es,
                "prob": round(fnum(row["probabilidad"]), 4),
                "aioe": round(fnum(row["aioe_all"]), 2),
                "theta": round(fnum(row["complementarity_theta"]), 3),
                "caioe": round(fnum(row["c_aioe"]), 2),
            })

    for cno in mat_by_cno:
        mat_by_cno[cno].sort(key=lambda x: -x["prob"])

    occs = []
    with open(cw_path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f, delimiter=";"):
            cno = str(row["pp04d_cod"]).zfill(5)
            cal = int(cno[-1])
            pop22 = emp22.get(cno, 0)
            desc_en, desc_es = build_cno_labels(cno)
            occs.append({
                "cno": cno,
                "desc_en": desc_en,
                "desc_es": desc_es,
                "skill": cal,
                "aioe": round(fnum(row["aioe_final"]), 3),
                "theta": round(fnum(row["theta_final"]), 3),
                "caioe": round(fnum(row["c_aioe_final"]), 3),
                "n_isco": int(fnum(row["n_ciuo_distintos"])),
                "n_obs": int(fnum(row["n_obs"])),
                "emp22": pop22,
                "reliable": row["confiable"].strip().lower() == "true",
                "mappings": mat_by_cno[cno][:6],
            })

    occs.sort(key=lambda x: -x["emp22"])

    skill_summary = []
    for sk in [1, 2, 3, 4]:
        sub = [o for o in occs if o["skill"] == sk and o["emp22"] > 0]
        w_sum = sum(o["emp22"] for o in sub)
        aioe_m = sum(o["aioe"] * o["emp22"] for o in sub) / w_sum
        theta_m = sum(o["theta"] * o["emp22"] for o in sub) / w_sum
        caioe_m = sum(o["caioe"] * o["emp22"] for o in sub) / w_sum
        skill_summary.append({
            "skill": sk,
            "n_codes": len(sub),
            "emp22": w_sum,
            "aioe": round(aioe_m, 2),
            "theta": round(theta_m, 3),
            "caioe": round(caioe_m, 2),
        })

    informality = []
    with open(inf_path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f, delimiter=";"):
            band_key = row["tramo_caioe"].strip()
            informality.append({
                "band": band_key,
                "aioe_rate": round(fnum(row["tasa_informalidad_aioe"]), 1),
                "caioe_rate": round(fnum(row["tasa_informalidad_caioe"]), 1),
                "aioe_emp": round(fnum(row["empleo_total_aioe"])),
                "caioe_emp": round(fnum(row["empleo_total_caioe"])),
            })

    return {
        "occupations": occs,
        "skill_summary": skill_summary,
        "informality": informality,
    }


def build_event_study():
    betas_path = os.path.join(TESIS_DIR, "avances/VID-89/tablas/betas_por_k_vid89.csv")
    nums_path = os.path.join(TESIS_DIR, "avances/VID-89/tablas/numeros_principal_vid89.json")

    with open(nums_path, encoding="utf-8") as f:
        nums_raw = json.load(f)["tabla"]

    summary_map = {r["variable"]: r for r in nums_raw if r["ventana"] == "principal"}
    series_map = defaultdict(list)

    with open(betas_path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f, delimiter=";"):
            if row["ventana"] != "principal":
                continue
            v = row["variable"]
            series_map[v].append({
                "k": int(row["k"]),
                "q": row["trimestre"],
                "b": round(fnum(row["beta"]), 5),
                "lo": round(fnum(row["ic_95_inf"]), 5),
                "hi": round(fnum(row["ic_95_sup"]), 5),
                "p": round(fnum(row["p_valor"]), 4),
            })

    var_order = [
        ("ln_empleo",                "Employment (ln)",        "Empleo ponderado (ln)",        "2016 Q2–2025 Q4", "2016 T2–2025 T4", "pct"),
        ("salario_horario_real",     "Real hourly wage (ln)",  "Salario horario real (ln)",    "2017 Q1–2025 Q4", "2017 T1–2025 T4", "pct"),
        ("salario_horario_nominal",  "Nominal hourly wage",    "Salario horario nominal (ln)", "2017 Q1–2025 Q4", "2017 T1–2025 T4", "pct"),
        ("horas_semanales_promedio", "Weekly hours",           "Horas semanales promedio",     "2016 Q2–2025 Q4", "2016 T2–2025 T4", "hours"),
        ("tasa_informalidad",        "Informality rate",       "Tasa de informalidad",         "2016 Q2–2025 Q4", "2016 T2–2025 T4", "pp"),
        ("tasa_cuentapropismo",      "Self-employment rate",   "Tasa de cuentapropismo",       "2016 Q2–2025 Q4", "2016 T2–2025 T4", "pp_small"),
    ]

    variables = []
    for var_id, label_en, label_es, win_en, win_es, unit in var_order:
        r = summary_map[var_id]
        pts = series_map[var_id]
        pts.append({"k": -1, "q": "2022Q3", "b": 0.0, "lo": 0.0, "hi": 0.0, "p": 1.0})
        pts.sort(key=lambda x: x["k"])

        variables.append({
            "id": var_id,
            "label_en": label_en,
            "label_es": label_es,
            "window_en": win_en,
            "window_es": win_es,
            "unit": unit,
            "n_cells": r["n_celdas"],
            "n_occ": r["n_ocupaciones"],
            "beta_post": round(r["beta_post"], 4),
            "se_post": round(r["ee_post"], 4),
            "p_post": round(r["p_post"], 3),
            "ci_lo": round(r["ic95_inf"], 4),
            "ci_hi": round(r["ic95_sup"], 4),
            "wald_post_p": round(r["wald_post_p"], 3),
            "pre_slope": round(r["pendiente_pre"], 4),
            "pre_slope_p": round(r["pendiente_pre_p"], 3),
            "has_pretrend": r["pendiente_pre_p"] < 0.05,
            "mde_raw": round(r["mde_p4080"], 5),
            "mde_corr": round(r["mde_p4080_aten"], 5),
            "series": pts,
        })

    return variables


def build_multiplicity():
    mult_path = os.path.join(TESIS_DIR, "avances/VID-89/tablas/multiplicidad_vid89.csv")
    rows = []
    with open(mult_path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f, delimiter=";"):
            rows.append({
                "id": row["contraste"],
                "battery": row["bateria"],
                "var": row["variable"],
                "spec": row["especificacion"],
                "stratum": row["estrato"],
                "window": row["ventana"],
                "beta": round(fnum(row["beta_post"]), 4),
                "p_raw": round(fnum(row["p_crudo"]), 4),
                "p_rw": round(fnum(row["p_rw_familia"]), 4),
                "p_bh": round(fnum(row["p_bh_familia"]), 4),
                "p_bonf": round(fnum(row["p_bonferroni"]), 4),
            })
    rows.sort(key=lambda x: x["p_raw"])
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows


def main():
    data = {
        "cross_country": build_cross_country(),
        "occ_data": build_occupations(),
        "event_study": build_event_study(),
        "multiplicity": build_multiplicity(),
    }

    out_json = os.path.join(SCRIPT_DIR, "data.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))

    pdf_dst_dir = os.path.join(SCRIPT_DIR, "paper")
    os.makedirs(pdf_dst_dir, exist_ok=True)
    for fname in (
        "occupational_exposure_ai_argentina_2026.pdf",
        "occupational_exposure_ai_argentina_2026_en.pdf",
    ):
        src = os.path.join(REPO_DIR, "paper", fname)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(pdf_dst_dir, fname))

    print(f"Wrote {out_json} ({os.path.getsize(out_json)/1024:.1f} KB)")
    sample = data["occ_data"]["occupations"][0]
    print("Sample EN:", sample["cno"], sample["desc_en"])
    print("Sample ES:", sample["cno"], sample["desc_es"])
    print("Sample mapping:", sample["mappings"][0])


if __name__ == "__main__":
    main()
