# -*- coding: utf-8 -*-
"""
VID-64 - Validacion de los 74 codigos CNO que la matriz de las dos ondas de doble
codificacion (2015 T1 + 2015 T2) agrega respecto de la matriz de 2015 T2 sola.

REGLA DECLARADA (no discrecional). Se aplican tres verificaciones por codigo, cada una
contra una fuente oficial, sin ninguna fuente externa.

  C1 EXISTENCIA.  `c` pertenece al universo oficial del CNO-2001 = union de
     (a) el Clasificador Nacional de Ocupaciones, version reducida para EPH
         (eph/clasificadores/EPHcontinua_CNO2001_reducido_09.pdf) -> 985 codigos, y
     (b) la tabla oficial de conversion CNO-01 -> CIUO-08
         (eph/clasificadores/CONVERSION_CNO-01_CIUO-08.xls)        -> 594 codigos.
     Union = 993 codigos, el universo que ya usa el pipeline del proyecto (Parte 2 del
     notebook eph/cruce_CNO_CIUO08_v3.ipynb).

  C2 DESCRIPCION.  Descripcion oficial no vacia: primero de la tabla de conversion
     (nomenclador CNO-01); si el codigo no esta ahi, del bloque padre del clasificador
     reducido. Se registra la procedencia de cada descripcion.

  C3 DESTINO CIUO-08 CONTRA LA TABLA OFICIAL DE CONVERSION.
     La tabla oficial asigna a cada uno de sus 594 codigos un grupo CIUO-08, a nivel
     mixto: gran grupo de un digito ("2(2)", "3(2)", "7(2)", "8 (2)", cuya descripcion
     oficial coincide con la del gran grupo) o sub-grupo principal de dos digitos
     ("01".."96"). La comparacion se hace SIEMPRE contra el mismo nivel. Un codigo es
     compatible si el destino principal empirico de la matriz CNO x CIUO cae en el grupo
     oficial; se reporta ademas la masa de probabilidad en ese grupo. Si el codigo no
     esta en la tabla oficial, C3 es NO APLICABLE (la tabla y el PDF son fuentes
     complementarias y ninguna es completa por si sola, notebook, Parte 2).

  C4 RESTRICCION ESTRUCTURAL.  Jerarquia y tecnologia en 0..3, calificacion en 1..4.
     Diagnostico: no rechaza por si solo.

Veredicto declarado:
  ACEPTADO    C1 y C2 y (C3 compatible o C3 no aplicable)
  RECHAZADO   falla C1, o falla C2, o C3 declarado e incompatible
  NO RESUELTO C1 y C2 cumplen pero el codigo no se puede contrastar con ninguna fuente

Calibracion obligatoria (calibrar_C3.py): la misma regla se aplica antes a los 344
codigos ya validados que la especificacion publicada del capitulo 4 usa. Si la regla
rechazara sistematicamente tambien a esos, no puede usarse como filtro duro; el numero
sale de esa calibracion y esta en el log.

USO  /home/lucas/tesis-agentes/.venv/bin/python validar_74.py
"""
import json
from pathlib import Path

import pandas as pd

B = Path("/home/lucas/tesis-agentes")
S36 = B / "VID-36/salidas"
DATA = B / "VID-64/data"
SAL = B / "VID-64/salidas"
SAL.mkdir(parents=True, exist_ok=True)

LOG = []


def log(*a):
    t = " ".join(str(x) for x in a)
    print(t, flush=True)
    LOG.append(t)


log("=" * 84)
log("VID-64 - Validacion de los 74 codigos CNO que agrega la matriz de dos ondas")
log("=" * 84)

# ------------------------------------------------------------------------------- insumos
# OJO: estas dos fuentes traen descripciones con comas. pd.read_csv(decimal=",") normaliza
# la coma decimal a punto TAMBIEN en las columnas de texto ("viajantes, corredores" ->
# "viajantes. corredores"), asi que se leen sin decimal= para no corromper la descripcion.
pdf = pd.read_csv(DATA / "universo_pdf.csv", sep=";", dtype={"cno5": str})
conv = pd.read_csv(DATA / "tabla_conversion.csv", sep=";",
                   dtype={"cno5": str, "ciuo08_raw": str, "ciuo08_grupo": str})
emp22 = pd.read_csv(DATA / "empleo_2022_por_cno.csv", sep=";", decimal=",", dtype={"cno5": str})
emp22["cno5"] = emp22.cno5.str.zfill(5)

cw_t2 = pd.read_csv(S36 / "crosswalk_CNO_a_AIOE_2015_T2.csv", sep=";", decimal=",",
                    dtype={"pp04d_cod": str})
cw_am = pd.read_csv(S36 / "crosswalk_CNO_a_AIOE_2015_ambas.csv", sep=";", decimal=",",
                    dtype={"pp04d_cod": str})
m_am = pd.read_csv(S36 / "matriz_CNO_CIUO_2015_ambas.csv", sep=";", decimal=",",
                   dtype={"pp04d_cod": str, "pp04d_ciuo": str})
for d in (cw_t2, cw_am):
    d["pp04d_cod"] = d.pp04d_cod.astype(str).str.zfill(5)
    d["confiable"] = d.confiable.map({"True": True, "False": False, True: True, False: False})
m_am["pp04d_cod"] = m_am.pp04d_cod.astype(str).str.zfill(5)
m_am["pp04d_ciuo"] = m_am.pp04d_ciuo.astype(str).str.zfill(4)

U_PDF, U_CONV = set(pdf.cno5), set(conv.cno5)
U_OFICIAL = U_PDF | U_CONV
oficial = dict(zip(conv.cno5, conv.ciuo08_grupo))
nivel = dict(zip(conv.cno5, conv.ciuo08_nivel))
desc_conv = dict(zip(conv.cno5, conv.descripcion_cno))
desc_pdf = dict(zip(pdf.cno5, pdf.descripcion_pdf))
car_lbl = dict(zip(pdf.cno5, pdf.caracter_lbl))

log(f"\nUniverso oficial: PDF reducido {len(U_PDF)} + tabla de conversion {len(U_CONV)} "
    f"-> union {len(U_OFICIAL)} codigos")
log(f"Matriz 2015 T2: {len(cw_t2)} codigos | matriz de dos ondas: {len(cw_am)} codigos")

nuevos = sorted(set(cw_am.pp04d_cod) - set(cw_t2.pp04d_cod))
desc_t2 = sorted(set(cw_t2.pp04d_cod) - U_OFICIAL)
log(f"Codigos que agrega la matriz de dos ondas: {len(nuevos)}")
log(f"Codigos que la validacion oficial ya descartaba con 2015 T2: {len(desc_t2)}")
assert len(nuevos) == 74, f"se esperaban 74 codigos nuevos, hay {len(nuevos)}"

emp22_idx = emp22.set_index("cno5")
total_22 = emp22.poblacion.sum()
emp_nuevos = emp22_idx.reindex(nuevos).poblacion.fillna(0.0)
log(f"\nEmpleo 2022 T2 de los 74: {emp_nuevos.sum():,.0f} de {total_22:,.0f} puestos = "
    f"{100 * emp_nuevos.sum() / total_22:.4f} % del empleo ocupado")
log(f"Empleo 2022 T2 de los 14 ya descartados: "
    f"{100 * emp22_idx.reindex(desc_t2).poblacion.fillna(0.0).sum() / total_22:.4f} %")

sub = cw_am.set_index("pp04d_cod").reindex(nuevos)


def masa_en_grupo(cod, grupo, niv):
    s = m_am[m_am.pp04d_cod == cod]
    if niv == 1:
        return float(s.loc[s.pp04d_ciuo.str[0] == grupo, "probabilidad"].sum())
    return float(s.loc[s.pp04d_ciuo.str[:2] == grupo, "probabilidad"].sum())


filas = []
for c in nuevos:
    en_pdf, en_conv = c in U_PDF, c in U_CONV
    en_oficial = c in U_OFICIAL
    # C2
    if c in desc_conv and isinstance(desc_conv[c], str) and desc_conv[c].strip():
        desc, fdesc = desc_conv[c].strip(), "tabla_conversion"
    elif c in desc_pdf and isinstance(desc_pdf[c], str) and desc_pdf[c].strip():
        desc, fdesc = desc_pdf[c].strip(), "pdf_reducido"
    else:
        desc, fdesc = "", "sin_fuente"
    # C3
    s = m_am[m_am.pp04d_cod == c]
    top1 = s.loc[s.probabilidad.idxmax(), "pp04d_ciuo"] if len(s) else ""
    if en_conv:
        g, n = oficial[c], int(nivel[c])
        masa = masa_en_grupo(c, g, n)
        top1_grp = (top1[0] if n == 1 else top1[:2])
        dest_ok = bool(top1_grp == g)
        detalle = (f"grupo oficial {g} (nivel {n}); destino principal empirico {top1} "
                   f"(grupo {top1_grp}); masa empirica en el grupo oficial {masa:.4f}")
    else:
        g, n, masa, top1_grp, dest_ok = "", None, float("nan"), "", None
        detalle = "no aplicable: el codigo no esta en la tabla oficial de conversion"
    # C4
    estructura_ok = (c[2] in "0123") and (c[3] in "0123") and (c[4] in "1234")
    # veredicto
    if not en_oficial:
        ver, motivo = "RECHAZADO", "no existe en ninguna de las dos fuentes oficiales (falla C1)"
    elif not desc:
        ver, motivo = "NO RESUELTO", "existe pero sin descripcion oficial recuperable (falla C2)"
    elif dest_ok is False:
        ver, motivo = "RECHAZADO", ("destino principal empirico fuera del grupo CIUO-08 que "
                                    "declara la tabla oficial (falla C3)")
    elif not estructura_ok:
        ver, motivo = "NO RESUELTO", "digitos fuera de la restriccion estructural del clasificador (C4)"
    else:
        ver = "ACEPTADO"
        motivo = ("existe en el clasificador con descripcion y el destino principal empirico "
                  "cae en el grupo oficial (C1+C2+C3)" if dest_ok else
                  "existe en el clasificador con descripcion; sin destino oficial declarado, "
                  "C3 no aplicable (C1+C2)")
    filas.append({
        "pp04d_cod": c, "veredicto": ver, "motivo": motivo, "descripcion": desc,
        "fuente_descripcion": fdesc, "caracter": c[:2], "caracter_lbl": car_lbl.get(c, ""),
        "jerarquia": c[2], "tecnologia": c[3], "calificacion_nivel": c[4],
        "en_pdf_reducido": en_pdf, "en_tabla_conversion": en_conv, "en_universo_oficial": en_oficial,
        "ciuo08_grupo_oficial": g, "ciuo08_nivel_oficial": n, "masa_en_grupo_oficial": masa,
        "destino_principal_matriz": str(sub.loc[c, "destino_principal"]).zfill(4),
        "top1_empirico": str(top1), "top1_grupo": top1_grp,
        "destino_principal_dentro_del_grupo_oficial": dest_ok,
        "detalle_verificacion_destino": detalle,
        "n_obs_2015_ambas": float(sub.loc[c, "n_obs"]), "empleo_2015_ambas": float(sub.loc[c, "poblacion"]),
        "retencion": float(sub.loc[c, "retencion"]), "confiable": bool(sub.loc[c, "confiable"]),
        "empleo_2022_t2": float(emp_nuevos.get(c, 0.0)),
        "share_2022_pct": 100 * float(emp_nuevos.get(c, 0.0)) / total_22,
    })

val = pd.DataFrame(filas)
assert len(val) == 74, f"la tabla tiene {len(val)} filas, se esperaban 74"
assert val.pp04d_cod.is_unique
val.to_csv(SAL / "validacion_74_codigos.csv", index=False, sep=";", decimal=",")

log("\n" + "-" * 84)
log("RESULTADO")
log("-" * 84)
res = val.veredicto.value_counts().to_dict()
for k in ("ACEPTADO", "RECHAZADO", "NO RESUELTO"):
    m = val.veredicto == k
    log(f"  {k:<12} {res.get(k, 0):>3} codigos | empleo 2022 T2 "
        f"{100 * val.loc[m, 'empleo_2022_t2'].sum() / total_22:.4f} % | "
        f"empleo 2015 muestral {val.loc[m, 'empleo_2015_ambas'].sum():,.0f}")
log(f"\n  C1 falla (no existe)   : {int((~val.en_universo_oficial).sum())} -> "
    f"{list(val.loc[~val.en_universo_oficial, 'pp04d_cod'])}")
log(f"  C2 falla               : {int((val.descripcion == '').sum())}")
log(f"  C3 declarado y falla   : {int((val.destino_principal_dentro_del_grupo_oficial == False).sum())}")  # noqa: E712
log(f"  C3 no aplicable        : {int((~val.en_tabla_conversion).sum())}")
log(f"  solo en el PDF         : {int((val.en_pdf_reducido & ~val.en_tabla_conversion).sum())}")
log(f"  solo en la tabla       : {int((~val.en_pdf_reducido & val.en_tabla_conversion).sum())}")
log(f"  en las dos fuentes     : {int((val.en_pdf_reducido & val.en_tabla_conversion).sum())}")

log("\nDetalle de RECHAZADOS y NO RESUELTOS:")
log(val[val.veredicto != "ACEPTADO"][
    ["pp04d_cod", "veredicto", "motivo", "empleo_2022_t2", "n_obs_2015_ambas", "descripcion"]
].to_string(index=False))

log("\nDistribucion del tamano muestral de los 74 en la muestra de dos ondas (2015):")
log(val.n_obs_2015_ambas.value_counts().sort_index().rename("codigos").to_string())
log(f"  codigos con n_obs >= 10 (unico con bandera confiable): "
    f"{list(val.loc[val.n_obs_2015_ambas >= 10, 'pp04d_cod'])}")

# ------------------------------------------------------------------------------- entregas
listado = val.sort_values(["veredicto", "empleo_2022_t2"], ascending=[True, False])
listado.to_csv(SAL / "lista_74_codigos_validada.csv", index=False, sep=";", decimal=",")

with open(SAL / "LISTA_74.md", "w", encoding="utf-8") as f:
    f.write("# VID-64 - Los 74 codigos CNO que agrega la matriz de dos ondas\n\n")
    f.write(f"Universo oficial: PDF reducido ({len(U_PDF)} codigos) union tabla de conversion "
            f"({len(U_CONV)}) = {len(U_OFICIAL)} codigos. Empleo de 2022 T2 de los 74: "
            f"{f'{100 * emp_nuevos.sum() / total_22:.2f}'.replace('.', ',')} % del empleo ocupado "
            f"({f'{emp_nuevos.sum():,.0f}'.replace(',', '.')} de "
            f"{f'{total_22:,.0f}'.replace(',', '.')} puestos expandidos).\n\n")
    f.write(f"Veredicto: **{res.get('ACEPTADO', 0)} aceptados**, "
            f"**{res.get('RECHAZADO', 0)} rechazados**, {res.get('NO RESUELTO', 0)} no resueltos.\n\n")
    f.write("`n` = observaciones del codigo en la muestra agrupada de 2015. "
            "`grupo oficial` = grupo CIUO-08 que declara la tabla de conversion; "
            "`destino` = CIUO-08 de mayor probabilidad en la matriz de dos ondas. "
            "Cada verificacion esta en `validacion_74_codigos.csv` con su fuente.\n\n")
    f.write("| # | CNO | Veredicto | Descripcion | Fuente de la descripcion | En PDF | En tabla | "
            "Grupo oficial | Destino empirico | coincide | Masa en el grupo | n | Empleo 2022 T2 | % empleo 2022 | Motivo |\n")
    f.write("| ---: | --- | --- | --- | --- | :-: | :-: | :-: | :-: | :-: | ---: | ---: | ---: | ---: | --- |\n")
    for i, r in enumerate(listado.itertuples(), 1):
        grp = r.ciuo08_grupo_oficial if r.ciuo08_grupo_oficial else "s/d"
        masa = "" if pd.isna(r.masa_en_grupo_oficial) else f"{r.masa_en_grupo_oficial:.2f}".replace(".", ",")
        coin = "s/d" if pd.isna(r.destino_principal_dentro_del_grupo_oficial) or \
            r.destino_principal_dentro_del_grupo_oficial is None else \
            ("si" if r.destino_principal_dentro_del_grupo_oficial else "**no**")
        f.write(f"| {i} | `{r.pp04d_cod}` | {r.veredicto} | {r.descripcion} | {r.fuente_descripcion} | "
                f"{'si' if r.en_pdf_reducido else 'no'} | {'si' if r.en_tabla_conversion else 'no'} | "
                f"{grp} | `{r.top1_empirico}` | {coin} | {masa} | {int(r.n_obs_2015_ambas)} | "
                f"{f'{r.empleo_2022_t2:,.0f}'.replace(',', '.')} | "
                f"{f'{r.share_2022_pct:.3f}'.replace('.', ',')} | {r.motivo} |\n")
    f.write("\nCriterio completo, calibracion y limites: `DECISION.md`.\n")

resumen = {
    "ticket": "VID-64", "nuevos": len(nuevos),
    "aceptados": int(res.get("ACEPTADO", 0)), "rechazados": int(res.get("RECHAZADO", 0)),
    "no_resueltos": int(res.get("NO RESUELTO", 0)),
    "aceptados_en_pdf": int(val.loc[val.veredicto == "ACEPTADO", "en_pdf_reducido"].sum()),
    "aceptados_en_tabla": int(val.loc[val.veredicto == "ACEPTADO", "en_tabla_conversion"].sum()),
    "empleo_2022_total": float(total_22),
    "empleo_2022_pct_74": float(100 * emp_nuevos.sum() / total_22),
    "empleo_2022_pct_aceptados": float(100 * val.loc[val.veredicto == "ACEPTADO", "empleo_2022_t2"].sum() / total_22),
    "empleo_2022_pct_rechazados": float(100 * val.loc[val.veredicto == "RECHAZADO", "empleo_2022_t2"].sum() / total_22),
    "rechazados_detalle": val.loc[val.veredicto != "ACEPTADO", [
        "pp04d_cod", "veredicto", "motivo", "descripcion", "n_obs_2015_ambas",
        "empleo_2022_t2"]].to_dict(orient="records"),
    "universo": {"pdf": len(U_PDF), "conversion": len(U_CONV), "union": len(U_OFICIAL)},
}
with open(SAL / "resumen_validacion_74.json", "w", encoding="utf-8") as f:
    json.dump(resumen, f, indent=2, ensure_ascii=False)

(SAL / "log_validacion_74.txt").write_text("\n".join(LOG), encoding="utf-8")
log("\nEscrito en VID-64/salidas/")
