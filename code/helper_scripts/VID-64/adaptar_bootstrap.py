# -*- coding: utf-8 -*-
"""Adapta el bootstrap de VID-36 para correr solo sobre los universos VALIDADOS de VID-64."""
from pathlib import Path

p = Path("/home/lucas/tesis-agentes/VID-64/bootstrap_universo_validado.py")
s = p.read_text(encoding="utf-8")


def rep(a, b, n=1):
    global s
    assert s.count(a) == n, f"ocurrencias {s.count(a)} != {n} para: {a[:70]!r}"
    s = s.replace(a, b)


# --- encabezado -------------------------------------------------------------------
rep('"""\nVID-36 - Bootstrap del error estandar del crosswalk con una y con dos ondas.',
    '"""\nVID-64 - Bootstrap del error estandar del crosswalk sobre los universos VALIDADOS.')

# --- rutas ------------------------------------------------------------------------
rep('VID = Path("/home/lucas/tesis-agentes/VID-36")\nSAL = VID / "salidas"',
    'VID = Path("/home/lucas/tesis-agentes/VID-36")\n'
    'VID64 = Path("/home/lucas/tesis-agentes/VID-64")\n'
    'SAL = VID64 / "salidas"')
rep('DESTINOS = [SAL, Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis/avances/VID-36")]',
    'DESTINOS = [SAL]')

# --- versiones --------------------------------------------------------------------
rep('VERSIONES = {"2015_T1": ["2015_T1"], "2015_T2": ["2015_T2"], "2015_ambas": ["2015_T1", "2015_T2"]}',
    'VERSIONES = {"T2_publicada": ["2015_T2"], "ambas_sin_rechazados": ["2015_T1", "2015_T2"]}\n'
    'VERS_BASE = "T2_publicada"\n'
    'VERS_NUEVA = "ambas_sin_rechazados"')

# --- universo validado ------------------------------------------------------------
rep('log(f"[{n}] casos  {len(o):,} | hogares {o.CODUSU.nunique():,} | "\n'
    '        f"CNO {o.pp04d_cod.nunique()} | CIUO {o.pp04d_ciuo.nunique()}")',
    'log(f"[{n}] casos  {len(o):,} | hogares {o.CODUSU.nunique():,} | "\n'
    '        f"CNO {o.pp04d_cod.nunique()} | CIUO {o.pp04d_ciuo.nunique()}")\n'
    '    piezas[n] = o')

rep('piz = pd.read_excel(RUTA_PIZZINELLI, sheet_name="data_ISCO08")',
    '''# --- recorte al universo validado de VID-64 ------------------------------------
# La especificacion publicada del capitulo 4 usa la matriz de 2015 T2 sin los 14 codigos
# que la validacion oficial descarta. La matriz de dos ondas se evalua en el mismo
# universo mas los codigos que pasan la validacion (existen en el clasificador, con
# descripcion y con destino compatible cuando la tabla oficial lo declara).
import pandas as pd  # noqa: E402

DESCARTADOS = {"06002", "33333", "45662", "48203", "49202", "55312", "59313", "73113",
               "74314", "81101", "81121", "81123", "81323", "99999"}
_val = pd.read_csv(VID64 / "salidas/validacion_74_codigos.csv", sep=";", decimal=",",
                   dtype={"pp04d_cod": str})
RECHAZADOS_74 = set(_val.loc[_val.veredicto == "RECHAZADO", "pp04d_cod"])
log(f"\\nUniverso publicado (T2): sin los {len(DESCARTADOS)} codigos descartados por la validacion oficial")
log(f"Universo de dos ondas   : sin esos 14 y sin los {len(RECHAZADOS_74)} rechazados entre los 74 nuevos")
UNIVERSO = {
    "2015_T1": DESCARTADOS | RECHAZADOS_74,
    "2015_T2": DESCARTADOS | RECHAZADOS_74,
}
for n in piezas:
    antes = len(piezas[n])
    piezas[n] = piezas[n][~piezas[n].pp04d_cod.isin(UNIVERSO[n])].copy()
    log(f"[{n}] recorte al universo validado: {antes:,} -> {len(piezas[n]):,} casos")

piz = pd.read_excel(RUTA_PIZZINELLI, sheet_name="data_ISCO08")''')
rep('    piezas[n] = o\n    log(f"[{n}] casos', '    log(f"[{n}] casos')
rep('    piezas[n] = o\n\n# --- recorte', '\n# --- recorte')

# --- comparaciones de a dos versiones --------------------------------------------
rep('cnos_comunes = set(vers["2015_T1"].cnos) & set(vers["2015_T2"].cnos) & set(vers["2015_ambas"].cnos)',
    'cnos_comunes = set(vers[VERS_BASE].cnos) & set(vers[VERS_NUEVA].cnos)')
rep('log(f"\\nCNO presentes en las tres versiones (base de comparacion justa): {len(cnos_comunes)}")\n'
    'log(f"  de {vers[\'2015_T1\'].n_cno} en T1, {vers[\'2015_T2\'].n_cno} en T2 y {vers[\'2015_ambas\'].n_cno} en agrupada")',
    'log(f"\\nCNO presentes en las dos versiones (base de comparacion justa): {len(cnos_comunes)}")\n'
    'log(f"  de {vers[VERS_BASE].n_cno} en la publicada y {vers[VERS_NUEVA].n_cno} en la de dos ondas")')
rep('comunes = claves[0] & claves[1] & claves[2]', 'comunes = claves[0] & claves[1]')
rep('log(f"Celdas comunes a las tres versiones: {len(comunes):,}")',
    'log(f"Celdas comunes a las dos versiones: {len(comunes):,}")')
rep('log(f"CNO comunes {len(cnos_comunes)} | con SD > 0 en las tres versiones (no degenerados): {len(no_deg)}")\n'
    'log(f"CNO degenerados (un solo destino CIUO): T1 "\n'
    '    f"{int((todo_cno[todo_cno.version==\'2015_T1\'].sd_c_aioe <= 0).sum())} | T2 "\n'
    '    f"{int((todo_cno[todo_cno.version==\'2015_T2\'].sd_c_aioe <= 0).sum())} | agrupada "\n'
    '    f"{int((todo_cno[todo_cno.version==\'2015_ambas\'].sd_c_aioe <= 0).sum())}")',
    'log(f"CNO comunes {len(cnos_comunes)} | con SD > 0 en las dos versiones (no degenerados): {len(no_deg)}")\n'
    'for _v in VERSIONES:\n'
    '    log(f"CNO degenerados (un solo destino CIUO) en {_v}: "\n'
    '        f"{int((todo_cno[todo_cno.version==_v].sd_c_aioe <= 0).sum())}")')
rep('str_piv = str_piv.dropna(subset=[("sd_c_aioe", "2015_T2"), ("sd_c_aioe", "2015_ambas")])',
    'str_piv = str_piv.dropna(subset=[("sd_c_aioe", VERS_BASE), ("sd_c_aioe", VERS_NUEVA)])')
rep('    s = str_piv[(str_piv[("n_obs", "2015_T2")] > lo) & (str_piv[("n_obs", "2015_T2")] <= hi)]',
    '    s = str_piv[(str_piv[("n_obs", VERS_BASE)] > lo) & (str_piv[("n_obs", VERS_BASE)] <= hi)]')
rep('    r = (s[("sd_c_aioe", "2015_ambas")] / s[("sd_c_aioe", "2015_T2")]).replace([np.inf], np.nan).dropna()',
    '    r = (s[("sd_c_aioe", VERS_NUEVA)] / s[("sd_c_aioe", VERS_BASE)]).replace([np.inf], np.nan).dropna()')
rep('        f"ancho medio T2 {s[(\'ancho_ic_c_aioe\',\'2015_T2\')].mean():.4f} -> agrupada "\n'
    '        f"{s[(\'ancho_ic_c_aioe\',\'2015_ambas\')].mean():.4f} | razon de SD mediana "',
    '        f"ancho medio publicada {s[(\'ancho_ic_c_aioe\',VERS_BASE)].mean():.4f} -> dos ondas "\n'
    '        f"{s[(\'ancho_ic_c_aioe\',VERS_NUEVA)].mean():.4f} | razon de SD mediana "')
rep('for v0 in ["2015_T1", "2015_T2"]:\n    log(f"\\n{v0} -> 2015_ambas (todas las celdas / CNO de cada version):")',
    'for v0 in [VERS_BASE]:\n    log(f"\\n{v0} -> {VERS_NUEVA} (todas las celdas / CNO de cada version):")')
rep('for v0 in ["2015_T1", "2015_T2"]:\n    log(f"\\n{v0} -> 2015_ambas (mismas celdas y mismos CNO):")',
    'for v0 in [VERS_BASE]:\n    log(f"\\n{v0} -> {VERS_NUEVA} (mismas celdas y mismos CNO):")')
rep('        a, b = cmp.loc[v0, c], cmp.loc["2015_ambas", c]', '        a, b = cmp.loc[v0, c], cmp.loc[VERS_NUEVA, c]')
rep('        a, b = cmp_com.loc[v0, c], cmp_com.loc["2015_ambas", c]',
    '        a, b = cmp_com.loc[v0, c], cmp_com.loc[VERS_NUEVA, c]')
rep('log("\\n  (razon de anchos, 2015_ambas / 2015_T2, equivale a "',
    'log("\\n  (razon de anchos, dos ondas / publicada, equivale a "')
rep("f\"la duplicacion de casos es 2,0x pero solo {100*(1-6404/14881):.0f} % de los hogares \"\n"
    '    "son nuevos)")',
    'f"la duplicacion de casos es 2,0x sobre la muestra de 2015 y solo "\n'
    '    f"{100*(1-6404/14881):.0f} % de los hogares son nuevos)")')

# --- nombres de salida ------------------------------------------------------------
for f in ["bootstrap_celdas_por_version.csv", "bootstrap_cno_por_version.csv",
          "bootstrap_comparacion_versiones.csv", "bootstrap_comparacion_celdas_comunes.csv",
          "bootstrap_comparacion_cno_comunes.csv", "bootstrap_shares_por_version.csv"]:
    rep(f'"{f}"', f'"boot_validado_{f.replace("bootstrap_", "")}"', n=2)
rep('(d / "log_bootstrap_VID36.txt")', '(d / "log_boot_universo_validado.txt")')
rep('(d / "bootstrap_resumen_VID36.json"', '(d / "boot_resumen_universo_validado.json"')
rep('log("Escrito en VID-36/salidas/ y avances/VID-36/")', 'log("Escrito en VID-64/salidas/")')
rep('log(f"\\nTiempo total: {time.time()-t_inicio:.1f} s")',
    'log(f"\\nTiempo total: {time.time()-t_inicio:.1f} s")')
rep('    "ticket": "VID-36", "semilla": SEMILLA,', '    "ticket": "VID-64", "semilla": SEMILLA,')

p.write_text(s, encoding="utf-8")
print("adaptado OK")
