# -*- coding: utf-8 -*-
"""
VID-64 - Verificacion de las entregas: relectura independiente de todo lo que se afirma.

1. La lista de los 74 tiene 74 filas, codigos unicos y coincide con el conjunto que
   resulta de restar los dos crosswalk de VID-36 (recalculado desde los CSV crudos).
2. Cada fila tiene veredicto, motivo y fuente de la verificacion.
3. Los totales de aceptados/rechazados/no resueltos y el empleo que representan.
4. El recuento estilo VID-38 de celdas confiables con n de celda < 10, para la matriz
   publicada y para la matriz que se adopta (el numero documentado es 1.068).
5. Los numeros clave del capitulo 4 regenerados, contra el log.
"""
import json
from pathlib import Path

import pandas as pd

B = Path("/home/lucas/tesis-agentes")
SAL = B / "VID-64/salidas"
S36 = B / "VID-36/salidas"
LOG = []
fallos = []


def ok(cond, msg):
    print(("OK   " if cond else "FALLA") + " | " + msg, flush=True)
    LOG.append(("OK   " if cond else "FALLA") + " | " + msg)
    if not cond:
        fallos.append(msg)


# 1 y 2 ---------------------------------------------------------------------------
lista = pd.read_csv(SAL / "lista_74_codigos_validada.csv", sep=";", decimal=",",
                    dtype={"pp04d_cod": str, "ciuo08_grupo_oficial": str, "top1_empirico": str})
ok(len(lista) == 74, f"la lista tiene 74 filas (tiene {len(lista)})")
ok(lista.pp04d_cod.nunique() == 74, f"los 74 codigos son unicos ({lista.pp04d_cod.nunique()})")

cw_t2 = pd.read_csv(S36 / "crosswalk_CNO_a_AIOE_2015_T2.csv", sep=";", decimal=",",
                    dtype={"pp04d_cod": str})
cw_am = pd.read_csv(S36 / "crosswalk_CNO_a_AIOE_2015_ambas.csv", sep=";", decimal=",",
                    dtype={"pp04d_cod": str})
for d in (cw_t2, cw_am):
    d["pp04d_cod"] = d.pp04d_cod.astype(str).str.zfill(5)
recalc = set(cw_am.pp04d_cod) - set(cw_t2.pp04d_cod)
ok(len(recalc) == 74, f"el recuento independiente desde los CSV crudos da 74 ({len(recalc)})")
ok(recalc == set(lista.pp04d_cod), "el conjunto coincide con el de la lista publicada")

ok(lista.veredicto.isin(["ACEPTADO", "RECHAZADO", "NO RESUELTO"]).all(),
   "todos los veredictos son Aceptado/Rechazado/No resuelto")
ok(lista.motivo.notna().all() and (lista.motivo.astype(str).str.len() > 10).all(),
   "todas las filas traen el motivo de la verificacion")
ok(lista.fuente_descripcion.isin(["tabla_conversion", "pdf_reducido", "sin_fuente"]).all(),
   "todas las filas traen la procedencia de la descripcion")
ok((lista.descripcion.astype(str).str.len() > 3).sum() == 70,
   f"70 de 74 tienen descripcion oficial no vacia (tienen "
   f"{(lista.descripcion.astype(str).str.len() > 3).sum()})")
ok(((lista.fuente_descripcion != "sin_fuente") ==
    (lista.descripcion.astype(str).str.len() > 3)).all(),
   "la procedencia de la descripcion es coherente con tener o no descripcion")
ok(lista.detalle_verificacion_destino.notna().all(),
   "todas las filas traen el detalle de la verificacion de destino")
sin_dest = lista[lista.destino_principal_dentro_del_grupo_oficial.isna()]
con_dest = lista[lista.destino_principal_dentro_del_grupo_oficial.notna()]
ok(set(sin_dest.pp04d_cod) == set(lista.loc[~lista.en_tabla_conversion, "pp04d_cod"]),
   f"la verificacion de destino esta en s/d exactamente en los "
   f"{int((~lista.en_tabla_conversion).sum())} codigos que no estan en la tabla de conversion")
ok(con_dest.ciuo08_grupo_oficial.notna().all(), "los codigos con destino verificado traen el grupo oficial")

# 3 -------------------------------------------------------------------------------
res = json.loads((SAL / "resumen_validacion_74.json").read_text(encoding="utf-8"))
tab = lista.veredicto.value_counts().to_dict()
ok(res["aceptados"] == tab.get("ACEPTADO", 0) and res["rechazados"] == tab.get("RECHAZADO", 0)
   and res["no_resueltos"] == tab.get("NO RESUELTO", 0),
   f"los totales del resumen coinciden con la lista: {tab}")
ok(res["aceptados"] + res["rechazados"] + res["no_resueltos"] == 74
   and len(res["rechazados_detalle"]) == res["rechazados"],
   "aceptados + rechazados + no resueltos = 74")
_suma = (res["empleo_2022_pct_aceptados"] + res["empleo_2022_pct_rechazados"]
         + res.get("empleo_2022_pct_no_resueltos", 0.0))
ok(abs(res["empleo_2022_pct_74"] - _suma) < 1e-9,
   f"el empleo de 2022 de los 74 se reparte entre las categorias ({_suma:.4f} vs "
   f"{res['empleo_2022_pct_74']:.4f} %)")
ok(abs(res["empleo_2022_pct_74"] - 1.15) < 0.01,
   f"el empleo de 2022 de los 74 es 1,15 % (da {res['empleo_2022_pct_74']:.4f} %)")

# 4 -------------------------------------------------------------------------------
DESCARTADOS = {"06002", "33333", "45662", "48203", "49202", "55312", "59313", "73113",
               "74314", "81101", "81121", "81123", "81323", "99999"}
RECHAZADOS = set(lista.loc[lista.veredicto == "RECHAZADO", "pp04d_cod"])


def celdas_confiables_n_bajo(ruta):
    m = pd.read_csv(ruta, sep=";", decimal=",", dtype={"pp04d_cod": str, "pp04d_ciuo": str})
    m["pp04d_cod"] = m.pp04d_cod.astype(str).str.zfill(5)
    m["confiable"] = m["confiable"].astype(str).str.strip().eq("True")
    return int((m.confiable & (m.n_obs < 10)).sum()), int(m.confiable.sum()), m.pp04d_cod.nunique()


pub = celdas_confiables_n_bajo(S36 / "matriz_CNO_CIUO_2015_T2.csv")
amb = celdas_confiables_n_bajo(S36 / "matriz_CNO_CIUO_2015_ambas.csv")
print(f"\nCeldas 'confiable' con n de celda < 10 -> publicada: {pub[0]} de {pub[1]} celdas "
      f"confiables ({pub[2]} CNO) | dos ondas completa: {amb[0]} de {amb[1]} ({amb[2]} CNO)")
m_amb = pd.read_csv(S36 / "matriz_CNO_CIUO_2015_ambas.csv", sep=";", decimal=",",
                    dtype={"pp04d_cod": str, "pp04d_ciuo": str})
m_amb["pp04d_cod"] = m_amb.pp04d_cod.astype(str).str.zfill(5)
v = m_amb[m_amb.pp04d_cod.isin(set(m_amb.pp04d_cod) - DESCARTADOS - RECHAZADOS)].copy()
v["confiable"] = v["confiable"].astype(str).str.strip().eq("True")
adop = int((v.confiable & (v.n_obs < 10)).sum()), int(v.confiable.sum()), v.pp04d_cod.nunique()
print(f"Celdas 'confiable' con n de celda < 10 -> universo adoptado (443 CNO): "
      f"{adop[0]} de {adop[1]} celdas confiables ({adop[2]} CNO)")
LOG.append(f"celdas confiables con n<10: publicada {pub[0]}/{pub[1]}; ambas {amb[0]}/{amb[1]}; "
           f"adoptada {adop[0]}/{adop[1]}")
# el 1.068 de VID-38 vive en el panel ocupacion x trimestre, no en la matriz:
# se reproduce en celdas_confiables.py con la definicion exacta del pipeline
cel = pd.read_csv(SAL / "celdas_confiables_n_bajo_10.csv", sep=";", decimal=",")
fila1068 = cel[cel.etiqueta == "panel VID-38, bandera publicada"]
ok(len(fila1068) == 1 and int(fila1068.iloc[0].get("ceas", -1)) == 1068,
   f"el recuento de 1.068 del panel se reproduce ({fila1068.iloc[0].get('ceas') if len(fila1068) else 'n/d'})")
fila1822 = cel[cel.etiqueta == "panel VID-38, bandera adoptada"]
ok(len(fila1822) == 1, "esta el recuento equivalente con la bandera adoptada")
if len(fila1822):
    print(f"  -> con la bandera de la matriz adoptada el mismo chequeo daria "
          f"{int(fila1822.iloc[0]['ceas']):,} filas")

# 5 -------------------------------------------------------------------------------
t41 = pd.read_csv(SAL / "tabla_4_1_regenerada.csv", sep=";", decimal=",")
ok(len(t41) == 4, f"la tabla 4.1 regenerada tiene 4 filas ({len(t41)})")
pp = t41[t41.indicador.str.startswith("AIOE, muestra principal")].iloc[0]
ok(abs(pp.p40_2022 - 43.0) < 0.05, f"AIOE bajo p40 en 2022 = 43,0 % (da {pp.p40_2022:.3f})")
ok(abs(pp.p80_2022 - 24.8) < 0.05, f"AIOE sobre p80 en 2022 = 24,8 % (da {pp.p80_2022:.3f})")
ok(abs(pp.p40_2015 - 46.8) < 0.05, f"AIOE bajo p40 en 2015 = 46,8 % (da {pp.p40_2015:.3f})")

# la misma cifra por dos caminos independientes: la matriz (este script) y el bootstrap
logb = (SAL / "log_boot_universo_validado.txt").read_text(encoding="utf-8")
fil = [l for l in logb.split("\n") if "ambas_sin_rechazados        2022   aioe_bajo_p40" in l]
ok(bool(fil), "el log del bootstrap tiene el share de AIOE bajo p40 en 2022")
if fil:
    punto = float(fil[0].split()[3])
    ok(abs(punto - pp.p40_2022) < 0.1,
       f"la via de la matriz ({pp.p40_2022:.3f}) y la via del bootstrap ({punto:.3f}) coinciden")

ok(len(pd.read_csv(SAL / "lista_codigos_confiables.csv", sep=";", decimal=",")) == 200,
   "la lista de codigos confiables de la matriz adoptada tiene 200 filas")

print("\n" + "=" * 80)
print(f"RESULTADO DE LA VERIFICACION: {len(fallos)} fallas")
print("=" * 80)
for f in fallos:
    print("  FALLA:", f)
(SAL / "log_verificacion_entregas.txt").write_text("\n".join(LOG), encoding="utf-8")
raise SystemExit(1 if fallos else 0)
