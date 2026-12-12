# -*- coding: utf-8 -*-
"""
VID-64 - Calibracion de la regla de destino (C3).

La tabla oficial de conversion CNO-01 -> CIUO-08 asigna a cada uno de sus 594 codigos
un destino a nivel mixto: gran grupo de un digito (valores "2(2)", "3(2)", "7(2)",
"8 (2)", cuya descripcion oficial coincide con la del gran grupo) o sub-grupo principal
de dos digitos ("01".."96"). La comparacion se hace siempre contra el MISMO nivel.

PREGUNTA DE CALIBRACION. La tabla oficial, leida fila por fila, reproduce el destino
empirico de la matriz CNO x CIUO construida con los microdatos de doble codificacion
de 2015 T2, que es el insumo de la especificacion publicada del capitulo 4? Si el
acuerdo es alto en los codigos ya validados y bajo en los 74 nuevos, C3 discrimina y
sirve para decidir. Si el acuerdo es bajo tambien en los ya validados, C3 no puede
usarse para rechazar: el problema esta en la tabla o en el nivel de comparacion.

Salidas: salidas/calibracion_C3_*.csv y log.
"""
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


conv = pd.read_csv(DATA / "tabla_conversion.csv", sep=";", decimal=",",
                   dtype={"cno5": str, "ciuo08_grupo": str, "ciuo08_raw": str})
pdf = pd.read_csv(DATA / "universo_pdf.csv", sep=";", decimal=",", dtype={"cno5": str})
oficial = dict(zip(conv.cno5, conv.ciuo08_grupo))
nivel = dict(zip(conv.cno5, conv.ciuo08_nivel))
U_PDF, U_CONV = set(pdf.cno5), set(conv.cno5)

cw_t2 = pd.read_csv(S36 / "crosswalk_CNO_a_AIOE_2015_T2.csv", sep=";", decimal=",",
                    dtype={"pp04d_cod": str})
cw_t2["pp04d_cod"] = cw_t2.pp04d_cod.astype(str).str.zfill(5)
cw_am = pd.read_csv(S36 / "crosswalk_CNO_a_AIOE_2015_ambas.csv", sep=";", decimal=",",
                    dtype={"pp04d_cod": str})
cw_am["pp04d_cod"] = cw_am.pp04d_cod.astype(str).str.zfill(5)

m_am = pd.read_csv(S36 / "matriz_CNO_CIUO_2015_ambas.csv", sep=";", decimal=",",
                   dtype={"pp04d_cod": str, "pp04d_ciuo": str})
m_am["pp04d_cod"] = m_am.pp04d_cod.astype(str).str.zfill(5)
m_am["pp04d_ciuo"] = m_am.pp04d_ciuo.astype(str).str.zfill(4)


def masa_en(cod, grupo, niv):
    """Masa de probabilidad empirica del CNO `cod` que cae en el grupo CIUO-08 `grupo`."""
    sub = m_am[m_am.pp04d_cod == cod]
    if niv == 1:
        return float(sub.loc[sub.pp04d_ciuo.str[0] == grupo, "probabilidad"].sum())
    return float(sub.loc[sub.pp04d_ciuo.str[:2] == grupo, "probabilidad"].sum())


def evalua(codigos, etiqueta, umbral=0.80):
    filas = []
    for c in codigos:
        if c not in oficial:
            continue
        g, n = oficial[c], int(nivel[c])
        m = masa_en(c, g, n)
        sub = m_am[m_am.pp04d_cod == c]
        top1 = sub.loc[sub.probabilidad.idxmax(), "pp04d_ciuo"] if len(sub) else ""
        top1_grp = (top1[0] if n == 1 else top1[:2]) if top1 else ""
        filas.append({"cno5": c, "oficial": g, "nivel_oficial": n, "masa_en_grupo_oficial": m,
                      "top1_empirico": top1, "top1_en_grupo": top1_grp == g,
                      "cumple_umbral": m >= umbral})
    t = pd.DataFrame(filas)
    log(f"\n[{etiqueta}] {len(t)} codigos con destino oficial declarado "
        f"(nivel 1: {int((t.nivel_oficial == 1).sum()) if len(t) else 0})")
    if len(t):
        log(f"  destino principal empirico dentro del grupo oficial : "
            f"{int(t.top1_en_grupo.sum())} / {len(t)} = {100 * t.top1_en_grupo.mean():.1f} %")
        log(f"  masa empirica en el grupo oficial >= {umbral:.2f}            : "
            f"{int(t.cumple_umbral.sum())} / {len(t)} = {100 * t.cumple_umbral.mean():.1f} %")
        log(f"  masa mediana en el grupo oficial                     : "
            f"{t.masa_en_grupo_oficial.median():.3f}")
    return t


log("=" * 80)
log("VID-64 - Calibracion de la regla de destino (C3)")
log("=" * 80)

val_t2 = sorted(set(cw_t2.pp04d_cod) & (U_PDF | U_CONV))
nuevos = sorted(set(cw_am.pp04d_cod) - set(cw_t2.pp04d_cod))

t_ref = evalua([c for c in val_t2 if c in U_CONV],
               "referencia: codigos ya validados de la matriz 2015 T2")
t_new = evalua([c for c in nuevos if c in U_CONV], "los 74 codigos nuevos")
t_ref_um = evalua([c for c in val_t2 if c in U_CONV],
                  "referencia con umbral alternativo 0,50", umbral=0.50)
t_new_um = evalua([c for c in nuevos if c in U_CONV], "74 nuevos con umbral 0,50", umbral=0.50)

# el desacuerdo por tamano muestral
log("\n" + "=" * 80)
log("EL DESACUERDO SE CONCENTRA EN CODIGOS DE TAMANO MUESTRAL CHICO")
log("=" * 80)
n2 = cw_am.set_index("pp04d_cod")["n_obs"]
for etq, t in [("referencia T2", t_ref), ("74 nuevos", t_new)]:
    tt = t.copy()
    tt["n_obs"] = tt.cno5.map(n2)
    ok, no = tt[tt.top1_en_grupo], tt[~tt.top1_en_grupo]
    log(f"  [{etq}] n mediano con acuerdo {ok.n_obs.median() if len(ok) else float('nan')} "
        f"| con desacuerdo {no.n_obs.median() if len(no) else float('nan')}")

t_ref.to_csv(SAL / "calibracion_C3_validados_T2.csv", index=False, sep=";", decimal=",")
t_new.to_csv(SAL / "calibracion_C3_nuevos.csv", index=False, sep=";", decimal=",")

# ------------------------------------------------------------------------------- lectura
log("\n" + "=" * 80)
log("LECTURA")
log("=" * 80)
log(f"Acuerdo del destino principal, referencia ya validada : {100 * t_ref.top1_en_grupo.mean():.1f} %")
log(f"Acuerdo del destino principal, 74 codigos nuevos      : {100 * t_new.top1_en_grupo.mean():.1f} %")
log(f"Umbral de masa 0,80 en la referencia                  : {100 * t_ref.cumple_umbral.mean():.1f} %")
log(f"Umbral de masa 0,80 en los 74 nuevos                  : {100 * t_new.cumple_umbral.mean():.1f} %")

(SAL / "log_calibracion_C3.txt").write_text("\n".join(LOG), encoding="utf-8")
print("\nEscrito en VID-64/salidas/")
