# -*- coding: utf-8 -*-
"""VID-68: recalculo de las cifras del crosswalk sobre la matriz de DOS ondas
restringida al universo validado de 443 codigos CNO, y actualizacion del capitulo 3."""
import csv
from pathlib import Path

B = Path('/home/lucas/tesis-agentes')
S36 = B / 'VID-36/salidas'
S64 = B / 'VID-64/salidas'
OUT = Path('/home/lucas/OneDrive/Documentos/Economia UADE/Tesis/avances/VID-68')
CAP = OUT / 'capitulo3'
CAP.mkdir(parents=True, exist_ok=True)

DESC = {'06002', '33333', '45662', '48203', '49202', '55312', '59313', '73113',
        '74314', '81101', '81121', '81123', '81323', '99999'}


def leer(p):
    import pandas as pd
    d = pd.read_csv(p, sep=';', decimal=',', dtype={'pp04d_cod': str, 'pp04d_ciuo': str})
    d['pp04d_cod'] = d.pp04d_cod.astype(str).str.zfill(5)
    if 'pp04d_ciuo' in d.columns:
        d['pp04d_ciuo'] = d.pp04d_ciuo.astype(str).str.zfill(4)
    return d


import numpy as np
import pandas as pd

m_amb = leer(S36 / 'matriz_CNO_CIUO_2015_ambas.csv')
m_t2 = leer(S36 / 'matriz_CNO_CIUO_2015_T2.csv')
val = leer(S64 / 'validacion_74_codigos.csv')
sin_clasif = set(val.loc[~val.en_universo_oficial.astype(str).str.strip().eq('True'), 'pp04d_cod'])
c3 = set(val.loc[val.destino_principal_dentro_del_grupo_oficial.astype(str).str.strip() == 'False', 'pp04d_cod'])
U443 = set(m_amb.pp04d_cod) - DESC - sin_clasif - c3
U394 = set(m_t2.pp04d_cod) - DESC
assert len(U443) == 443

# degenerados y promedio de destinos por CNO (matriz, celdas con probabilidad > 0)
nd443 = m_amb[m_amb.pp04d_cod.isin(U443) & (m_amb.probabilidad > 0)].groupby('pp04d_cod').pp04d_ciuo.nunique()
nd394 = m_t2[m_t2.pp04d_cod.isin(U394) & (m_t2.probabilidad > 0)].groupby('pp04d_cod').pp04d_ciuo.nunique()
nd482 = m_amb[m_amb.probabilidad > 0].groupby('pp04d_cod').pp04d_ciuo.nunique()
nd408 = m_t2[m_t2.probabilidad > 0].groupby('pp04d_cod').pp04d_ciuo.nunique()
deg443 = int((nd443 == 1).sum()); nondeg443 = int((nd443 > 1).sum())
deg394 = int((nd394 == 1).sum()); nondeg394 = int((nd394 > 1).sum())
avg = {'443': nd443.mean(), '482': nd482.mean(), '394': nd394.mean(), '408': nd408.mean()}
celdas443 = int((m_amb[m_amb.pp04d_cod.isin(U443)].probabilidad > 0).sum())

# bootstrap del universo validado: SD media entre los no degenerados del universo adoptado
boot = leer(S64 / 'boot_validado_cno_por_version.csv')
nondeg_codes = set(nd443[nd443 > 1].index)
gb = boot[(boot.version == 'ambas_sin_rechazados') & (boot.pp04d_cod.isin(nondeg_codes))]
sd_media_443 = float(gb.sd_c_aioe.mean())
corr_443 = float(np.corrcoef(np.log(gb.n_obs), gb.sd_c_aioe)[0, 1])

# factores de muestra efectiva
red_caioe = 1 - 0.07785531217662157 / 0.10313828606306352
red_sdprob = 1 - 0.005434251288324346 / 0.007873458154205586
red_anchoprob = 1 - 0.02036416687113784 / 0.02883637102604035
red_sdcaioe = 1 - 0.020248631587416226 / 0.02687622293361364
n_efectiva_min = 1 / (1 - red_caioe) ** 2
n_efectiva_max = 1 / (1 - red_sdprob) ** 2

filas = [
    ('universo_validado_cno', 443, 'matriz_CNO_CIUO_2015_ambas.csv recortada a 443 (VID-64)'),
    ('celdas_cno_ciuo_masa_positiva', celdas443, 'matriz_CNO_CIUO_2015_ambas.csv recortada a 443'),
    ('confiables_universo_validado', 200, 'VID-64/salidas/contraste_universos_capitulo4.csv fila ambas_sin14_sin6_sinC3 solo_confiable'),
    ('cobertura_2022_t2_pct', 96.1259313959963, 'VID-64/salidas/contraste_universos_capitulo4.csv fila ambas_sin14_sin6_sinC3 principal'),
    ('cobertura_2015_pct_adoptada', 99.3421222175041, 'VID-64/salidas/contraste_universos_capitulo4.csv fila ambas_sin14_sin6_sinC3 principal'),
    ('cobertura_2022_t2_solo_confiable_pct', 88.61164611050417, 'VID-64/salidas/contraste_universos_capitulo4.csv'),
    ('promedio_destinos_ciuo_por_cno_443', round(avg['443'], 4), 'recalculo sobre matriz_CNO_CIUO_2015_ambas.csv'),
    ('promedio_destinos_ciuo_por_cno_482', round(avg['482'], 4), 'recalculo sobre matriz_CNO_CIUO_2015_ambas.csv'),
    ('promedio_destinos_ciuo_por_cno_408', round(avg['408'], 4), 'recalculo sobre matriz_CNO_CIUO_2015_T2.csv'),
    ('promedio_destinos_ciuo_por_cno_394', round(avg['394'], 4), 'recalculo sobre matriz_CNO_CIUO_2015_T2.csv'),
    ('degenerados_universo_validado_443', deg443, 'recalculo: CNO con un unico destino CIUO en la matriz de dos ondas recortada'),
    ('no_degenerados_universo_validado_443', nondeg443, 'recalculo'),
    ('degenerados_universo_publicado_394', deg394, 'recalculo: CNO con un unico destino CIUO en la matriz de 2015 T2'),
    ('no_degenerados_universo_publicado_394', nondeg394, 'recalculo'),
    ('sd_c_aioe_media_no_degenerados_443', round(sd_media_443, 4), 'VID-64/salidas/boot_validado_cno_por_version.csv ambas_sin_rechazados'),
    ('corr_sd_c_aioe_log_n_no_degenerados_443', round(corr_443, 4), 'recalculo sobre boot_validado_cno_por_version.csv'),
    ('ancho_ic_caioe_por_cno_publicada', 0.10313828606306352, 'VID-64/salidas/boot_validado_comparacion_cno_comunes.csv'),
    ('ancho_ic_caioe_por_cno_adoptada', 0.07785531217662157, 'VID-64/salidas/boot_validado_comparacion_cno_comunes.csv'),
    ('reduccion_ancho_ic_caioe_pct', round(100 * red_caioe, 1), 'VID-64/salidas/boot_validado_comparacion_cno_comunes.csv'),
    ('sd_prob_celda_publicada', 0.007873458154205586, 'VID-64/salidas/boot_validado_comparacion_celdas_comunes.csv (2349 celdas comunes)'),
    ('sd_prob_celda_adoptada', 0.005434251288324346, 'VID-64/salidas/boot_validado_comparacion_celdas_comunes.csv'),
    ('reduccion_sd_prob_celda_pct', round(100 * red_sdprob, 1), 'VID-64/salidas/boot_validado_comparacion_celdas_comunes.csv'),
    ('ancho_ic_prob_celda_publicada', 0.02883637102604035, 'VID-64/salidas/boot_validado_comparacion_celdas_comunes.csv'),
    ('ancho_ic_prob_celda_adoptada', 0.02036416687113784, 'VID-64/salidas/boot_validado_comparacion_celdas_comunes.csv'),
    ('reduccion_ancho_ic_prob_celda_pct', round(100 * red_anchoprob, 1), 'VID-64/salidas/boot_validado_comparacion_celdas_comunes.csv'),
    ('sd_caioe_ponderada_publicada', 0.02687622293361364, 'VID-64/salidas/boot_validado_comparacion_cno_comunes.csv'),
    ('sd_caioe_ponderada_adoptada', 0.020248631587416226, 'VID-64/salidas/boot_validado_comparacion_cno_comunes.csv'),
    ('reduccion_sd_caioe_pct', round(100 * red_sdcaioe, 1), 'VID-64/salidas/boot_validado_comparacion_cno_comunes.csv'),
    ('muestra_efectiva_min_veces', round(n_efectiva_min, 2), 'derivado de boot_validado_comparacion_cno_comunes.csv'),
    ('muestra_efectiva_max_veces', round(n_efectiva_max, 2), 'derivado de boot_validado_comparacion_celdas_comunes.csv'),
    ('share_aioe_bajo_p40_2022_adoptada', 43.017993458229626, 'VID-64/salidas/boot_validado_shares_por_version.csv'),
    ('share_aioe_bajo_p40_2022_ic_lo', 42.72635604506783, 'VID-64/salidas/boot_validado_shares_por_version.csv'),
    ('share_aioe_bajo_p40_2022_ic_hi', 43.9743725350338, 'VID-64/salidas/boot_validado_shares_por_version.csv'),
    ('share_aioe_bajo_p40_2015_adoptada', 46.44368571298057, 'VID-64/salidas/boot_validado_shares_por_version.csv'),
    ('share_aioe_bajo_p40_2022_publicada', 42.43913601705964, 'VID-64/salidas/boot_validado_shares_por_version.csv'),
    ('aioe_bajo_p40_2022_matriz_adoptada_pct', 43.038090500809616, 'VID-64/salidas/contraste_universos_capitulo4.csv'),
    ('aioe_bajo_p40_2015_matriz_adoptada_pct', 46.791851468034196, 'VID-64/salidas/contraste_universos_capitulo4.csv'),
    ('corrimiento_2015_2022_aioe_bajo_p40_pp', round(46.791851468034196 - 43.038090500809616, 2), 'VID-64/salidas/contraste_universos_capitulo4.csv'),
    ('corrimiento_2015_2022_aioe_bajo_p40_publicada_pp', round(46.58479473751888 - 42.45258584163182, 2), 'VID-64/salidas/contraste_universos_capitulo4.csv'),
    ('aioe_sobre_p80_2022_adoptada_pct', 24.77753169857908, 'VID-64/salidas/contraste_universos_capitulo4.csv'),
    ('caioe_bajo_p40_2022_adoptada_pct', 42.78492466075355, 'VID-64/salidas/contraste_universos_capitulo4.csv'),
    ('caioe_sobre_p80_2022_adoptada_pct', 25.44304752166203, 'VID-64/salidas/contraste_universos_capitulo4.csv'),
    ('dif_principal_vs_confiable_aioe_p40_2015_pp', round(47.17879018875717 - 46.791851468034196, 2), 'VID-64/salidas/contraste_universos_capitulo4.csv'),
    ('dif_principal_vs_confiable_aioe_p80_2015_pp', round(23.985006412621743 - 24.07767093848443, 2), 'VID-64/salidas/contraste_universos_capitulo4.csv'),
    ('codigos_nuevos_dos_ondas', 74, 'VID-64/salidas/resumen_validacion_74.json'),
    ('codigos_nuevos_aceptados', 49, 'VID-64/salidas/resumen_validacion_74.json'),
    ('codigos_nuevos_rechazados', 25, 'VID-64/salidas/resumen_validacion_74.json'),
    ('codigos_nuevos_share_empleo_2022_pct', 1.1544981188331032, 'VID-64/salidas/resumen_validacion_74.json'),
    ('codigos_rechazados_share_empleo_2022_pct', 0.2486288088482764, 'VID-64/salidas/resumen_validacion_74.json'),
]
with open(OUT / 'cifras_recalculadas_VID68.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f, delimiter=';')
    w.writerow(['cifra', 'valor', 'origen'])
    for row in filas:
        w.writerow(row)

for k, v, _o in filas:
    print(f'{k:55} {v}')

# ---------------------------------------------------------------- capitulo
src = Path('/home/lucas/OneDrive/Documentos/Economia UADE/Tesis/avances/VID-62/03_Datos_y_Metodologia.md')
txt = src.read_text(encoding='utf-8')

REPL = []

REPL.append((
    "Los parámetros del crosswalk en uso provienen de la corrida sobre la EPH 2015 T2 (`eph/cruce_CNO_CIUO08_v3.ipynb`), y la reestimación con las dos ondas de doble codificación de 2015 se documenta en el apartado 3.3.5 con sus artefactos en `avances/VID-36`.",
    "Los parámetros del crosswalk en uso provienen de la corrida sobre la EPH 2015 T2 (`eph/cruce_CNO_CIUO08_v3.ipynb`) y, como especificación principal, de la matriz que suma las dos ondas de doble codificación de 2015 (2015 T1 y 2015 T2) restringida al universo validado de 443 códigos CNO. La reestimación, la validación del universo y la decisión editorial se documentan en los apartados 3.3.3 a 3.3.5."))

REPL.append((
    "se reparte el peso según cuántos trabajadores observados caen en cada celda, y el promedio de destinos por origen es de 5,81 ocupaciones.",
    "se reparte el peso según cuántos trabajadores observados caen en cada celda, y el promedio de destinos por origen en la matriz principal, que suma las dos ondas sobre el universo validado, es de 7,15 ocupaciones."))

REPL.append((
    "La tabla 3.7 reúne los parámetros del crosswalk y las coberturas del empleo. Todos provienen de `avances/VID-33` y `avances/VID-36`.",
    "La tabla 3.7 reúne los parámetros del crosswalk y las coberturas del empleo, con la matriz de una onda como referencia y la matriz de dos ondas sobre el universo validado como especificación principal."))

old_t37 = """| Concepto | Valor | Artefacto |
| --- | --- | --- |
| Base de enlace (2015 T2, ocupados con CNO y CIUO válidos) | 24.354 casos, 408 códigos CNO, 2.381 celdas CNO por CIUO | `avances/VID-33/capitulos/03_Datos_y_Metodologia.md` y `avances/VID-36/resumen_estimacion_VID36.json` |
| Base de enlace (2015 T1 y 2015 T2 juntas) | 48.473 casos, 482 códigos CNO en el crosswalk (487 con celda), 3.241 celdas CNO por CIUO | `avances/VID-36/resumen_estimacion_VID36.json` |
| Códigos CNO confiables (al menos 10 observaciones y retención mayor o igual a 0,80) | 160 sobre 408 con una onda; 202 sobre 482 con las dos ondas | `avances/VID-36/bootstrap_resumen_VID36.json` |
| Cobertura del empleo, 2015 T2 | 99,34 % | `avances/VID-36/tabla_cobertura_empleo.csv` |
| Cobertura del empleo, 2022 T2, con la matriz de una onda | 95,43 % (validada 95,22 %) | `avances/VID-36/tabla_cobertura_empleo.csv` |
| Cobertura del empleo, 2022 T2, con la matriz de las dos ondas | 96,59 %, es decir 96,6 % redondeado (validada 96,37 %) | `avances/VID-36/tabla_cobertura_empleo.csv` |
| Empleo en códigos descartados por inválidos, 2015 T2 | 0,612 % | `avances/VID-33/capitulos/03_Datos_y_Metodologia.md`, apartado 3.4 |"""
new_t37 = """| Concepto | Valor | Verificación |
| --- | --- | --- |
| Base de enlace (2015 T2, ocupados con CNO y CIUO válidos) | 24.354 casos, 408 códigos CNO, 2.381 celdas CNO por CIUO | Parte 1.5 del notebook y matriz de una onda |
| Base de enlace (2015 T1 y 2015 T2 juntas) | 48.473 casos, 482 códigos CNO en el crosswalk (487 con celda), 3.241 celdas CNO por CIUO | Reestimación de dos ondas |
| Universo validado de la matriz de dos ondas | 443 códigos CNO, 3.168 celdas CNO por CIUO | Validación del universo, apartado 3.3.4 |
| Códigos CNO confiables (al menos 10 observaciones y retención mayor o igual a 0,80) | 160 sobre 408 con una onda; 202 sobre 482 con las dos ondas; 200 sobre los 443 del universo validado | Bootstrap del crosswalk |
| Cobertura del empleo, 2015 T2 | 99,42 % sin validar y 99,34 % validada; 99,34 % sobre los 443 del universo validado | Contraste de universos |
| Cobertura del empleo, 2022 T2, con la matriz de una onda | 95,43 % sin validar y 95,22 % validada | Contraste de universos |
| Cobertura del empleo, 2022 T2, con la matriz de las dos ondas | 96,59 % sobre el universo completo y 96,13 % sobre el universo validado de 443 códigos | Contraste de universos |
| Empleo en códigos descartados por inválidos, 2015 T2 | 0,612 % | Parte 2 del notebook |"""
REPL.append((old_t37, new_t37))

REPL.append((
    "La reestimación con las dos ondas de doble codificación sube la cobertura del empleo del año de comparación internacional 1,15 puntos porcentuales en la versión validada (de 95,22 % a 96,37 %) y 1,16 puntos en la no validada (de 95,43 % a 96,59 %), y reduce el ancho del intervalo de confianza del C-AIOE por código un 24,3 % (`avances/VID-36/bootstrap_comparacion_versiones.csv` y `avances/VID-36/tabla_cobertura_empleo.csv`).",
    "La reestimación con las dos ondas de doble codificación sube la cobertura del empleo del año de comparación internacional 1,16 puntos porcentuales sobre el universo completo (de 95,43 % a 96,59 %) y 0,91 puntos sobre el universo validado de 443 códigos (de 95,22 % a 96,13 %), y reduce el ancho del intervalo de confianza del C-AIOE por código 24,5 % (de 0,1031 a 0,0779 sobre los 343 códigos comunes no degenerados, ponderado por empleo)."))

old_t38 = """| Concepto | 2015 T2 (matriz en uso) | 2015 T1 y T2 (reestimación) |
| --- | --- | --- |
| Ocupados en la onda (estado = 1) | 24.398 | no declarado por onda |
| Personas con doble codificación utilizable (código CIUO informado y distinto de 9999) | 24.354 (99,82 %) | 48.473 (24.119 en 2015 T1 y 24.354 en 2015 T2) |
| Hogares en la base de enlace | 14.881 | 23.285, de los cuales 6.404 con el mismo identificador en las dos ondas |
| Códigos CNO distintos observados | 412 | 487 |
| Códigos CNO en la matriz | 408 | 482 |
| Combinaciones CNO x CIUO con masa positiva | 2.381 | 3.241 |
| Promedio de códigos CIUO por código CNO | 5,81 | 6,72 |
| Retención media | 0,9954 | 0,9958 |
| Cobertura del empleo de la propia base de enlace | 99,95 % sin validar y 99,34 % validada | 99,97 % sin validar y 99,47 % validada |
| Ocupaciones CIUO-08 con puntaje en Pizzinelli et al. (2023) | 583 filas con puntaje, 407 grupos unitarios | 583 filas con puntaje, 407 grupos unitarios |"""
new_t38 = """| Concepto | 2015 T2 (una onda, universo publicado) | 2015 T1 y T2 (universo completo) | 2015 T1 y T2 (universo validado, adoptado) |
| --- | --- | --- | --- |
| Ocupados en la onda (estado = 1) | 24.398 | no declarado por onda | no declarado por onda |
| Personas con doble codificación utilizable (código CIUO informado y distinto de 9999) | 24.354 (99,82 %) | 48.473 (24.119 en 2015 T1 y 24.354 en 2015 T2) | 48.379 de 48.473 |
| Hogares en la base de enlace | 14.881 | 23.285, de los cuales 6.404 con el mismo identificador en las dos ondas | 23.268 |
| Códigos CNO distintos observados | 412 | 487 | 487 |
| Códigos CNO en la matriz | 408 | 482 | 443 |
| Combinaciones CNO x CIUO con masa positiva | 2.381 | 3.241 | 3.168 |
| Promedio de códigos CIUO por código CNO | 5,84 | 6,72 | 7,15 |
| Retención media | 0,9954 | 0,9958 | 0,9958 |
| Cobertura del empleo de la propia base de enlace | 99,95 % sin validar y 99,34 % validada | 99,97 % sin validar y 99,47 % validada | 99,34 % validada |
| Ocupaciones CIUO-08 con puntaje en Pizzinelli et al. (2023) | 583 filas con puntaje, 407 grupos unitarios | 583 filas con puntaje, 407 grupos unitarios | 583 filas con puntaje, 407 grupos unitarios |"""
REPL.append((old_t38, new_t38))
REPL.append((
    "*Tabla 3.8. Base de enlace del crosswalk, con la matriz en uso y la reestimación de dos ondas.*",
    "*Tabla 3.8. Base de enlace del crosswalk, con la matriz de una onda y la de dos ondas en sus dos universos.*"))

REPL.append((
    "Los 5,81 destinos promedio por origen son la razón por la que la correspondencia no puede tratarse como tabla de uno a uno: cualquier procedimiento que fuerce un único ganador por código descarta información de forma sistemática. El promedio sube a 6,72 cuando la matriz se estima con las dos ondas, porque la segunda onda aporta combinaciones que la primera no observa.",
    "Los 7,15 destinos promedio por origen de la matriz principal son la razón por la que la correspondencia no puede tratarse como tabla de uno a uno: cualquier procedimiento que fuerce un único ganador por código descarta información de forma sistemática. El promedio sube de 5,84 con la matriz de una onda a 6,72 con la de dos ondas sobre el universo completo y a 7,15 sobre el universo validado, porque la segunda onda aporta combinaciones que la primera no observa."))

REPL.append((
    "**Especificación principal.** El crosswalk completo contiene 394 códigos CNO validados contra el universo oficial, con independencia de su tamaño muestral y de su retención. El fundamento es de cobertura: los códigos con retención baja son pocos y concentran una fracción mínima del empleo (0,211 % para los tres que caen por debajo del umbral), de modo que excluirlos del resultado principal reduciría la cobertura del indicador sin ganar precisión apreciable. Además, la retención baja suele reflejar la presencia de ocupaciones de fuerzas de seguridad o de codificación administrativa particular, no un error de estimación del crosswalk. Es la matriz que usan los capítulos 4 y 5 y la que produce los puntajes por código CNO del panel.",
    "**Especificación principal.** La matriz principal es la que se estima con las dos ondas de doble codificación de 2015 (EPH 2015 T1 y 2015 T2) restringida al universo validado de 443 códigos CNO, con independencia del tamaño muestral y de la retención de cada código. El fundamento es doble. Primero, de cobertura: la base de enlace pasa de 24.354 a 48.379 casos y la cobertura del empleo de 2022 T2 sube de 95,22 % a 96,13 %. Segundo, de precisión: sobre los 343 códigos comunes no degenerados, el ancho del intervalo de confianza del C-AIOE por código CNO, ponderado por empleo, baja de 0,1031 a 0,0779, un 24,5 %, y los códigos marcados como `confiable` pasan de 159 a 200. La adopción no es incondicional: el universo se restringe a los códigos que pasan la validación oficial, que descarta los 14 códigos inválidos que ya descartaba la muestra de 2015 T2, los 4 que la segunda onda agrega y no existen en ninguna de las dos fuentes oficiales, y los 21 cuyo destino principal empírico contradice el grupo CIUO-08 que declara la tabla de conversión; el detalle está en el apartado 3.3.4. Es la matriz que usan los capítulos 4 y 5 y la que produce los puntajes por código CNO del panel."))

REPL.append((
    "Resultan 160 códigos confiables sobre los 408 del crosswalk, 159 dentro del universo validado.",
    "Resultan 160 códigos confiables sobre los 408 del crosswalk de una onda, 159 dentro del universo publicado de 394, y 200 dentro de los 443 del universo validado de la matriz principal. La variante deja la cobertura del empleo de 2022 T2 en 88,61 %."))

REPL.append((
    "**Variante de robustez 2: matriz de dos ondas.** Se reestima la matriz sumando las dos ondas con doble codificación de 2015. Aumenta la muestra de enlace de 24.354 a 48.473 casos y la cantidad de códigos con los que se puede estimar cada probabilidad, y con eso mejora tres cosas a la vez: la estabilidad de la matriz, la cobertura del empleo en los años alejados de la base de enlace y la precisión del índice imputado. Su límite es que la validación contra el clasificador oficial está hecha sobre el universo de códigos de 2015 T2 y falta pasar por esa validación los 74 códigos CNO que la muestra duplicada agrega y que la primera onda no veía (1,15 % del empleo de 2022). Por eso se reporta como robustez y no reemplaza todavía a la matriz en uso.",
    "**Variante de robustez 2: matriz de una sola onda.** Se conserva la matriz estimada solo con la EPH 2015 T2, que es la especificación publicada antes de esta revisión. Reduce la base de enlace a 24.354 casos y deja la cobertura del empleo de 2022 T2 en 95,22 %, contra el 96,13 % de la principal, con 159 códigos confiables contra 200. Su límite es el inverso del que se le atribuía a la matriz de dos ondas: al apoyarse en una sola onda de doble codificación, cada probabilidad celda por celda se estima con la mitad de los casos y el ancho del intervalo del índice por código es 33 % mayor que el de la matriz de dos ondas (0,1031 contra 0,0779). La correlación entre las dos matrices, ponderada por empleo, es 0,9841, de modo que la elección no altera el ordenamiento de las ocupaciones y sí la precisión con la que se mide."))

REPL.append((
    "Los resultados disponibles muestran que la conclusión no depende de la elección: al comparar la distribución de empleo por exposición calculada con los 394 códigos contra la calculada solo con los confiables, las diferencias son menores a un punto porcentual (más 0,7 puntos en el tramo de baja exposición y menos 0,2 en el de alta exposición); y la correlación entre la matriz de una onda y la de dos ondas, ponderada por empleo, es 0,9841.",
    "Los resultados disponibles muestran que la conclusión no depende de la elección: al comparar la distribución de empleo por exposición calculada con los 443 códigos del universo validado contra la calculada solo con los confiables, las diferencias son menores a medio punto porcentual en la onda de referencia de 2015 (más 0,39 puntos en el tramo de baja exposición y menos 0,09 en el de alta exposición); y la correlación entre la matriz de una onda y la de dos ondas, ponderada por empleo, es 0,9841."))

# tabla 3.9
REPL.append((
    "| Códigos del crosswalk que no pertenecen al universo oficial | 14 |",
    "| Códigos del crosswalk de una onda que no pertenecen al universo oficial | 14 |\n| Códigos que la matriz de dos ondas agrega y no pertenecen al universo oficial | 4 |\n| Códigos que la matriz de dos ondas agrega y contradicen el grupo CIUO-08 de la tabla de conversión | 21 |\n| Universo validado de la matriz de dos ondas (482 menos 14, 4 y 21) | 443 |"))

REPL.append((
    "Los 14 códigos inválidos se clasifican según el diagnóstico del propio pipeline: tres por carácter ocupacional inexistente, nueve por combinación no admitida según restricción estructural del clasificador, uno por dígito fuera de rango y uno por ser un residual no clasificable (99999).",
    "Los 14 códigos inválidos del crosswalk de una onda se clasifican según el diagnóstico del propio pipeline: tres por carácter ocupacional inexistente, nueve por combinación no admitida según restricción estructural del clasificador, uno por dígito fuera de rango y uno por ser un residual no clasificable (99999). La matriz de dos ondas hereda esos 14 y agrega 4 códigos que no existen en ninguna de las dos fuentes oficiales (36232, 43314, 73313 y 81322, todos con una o dos observaciones en 2015 y 0 % del empleo de 2022) y 21 cuyo destino principal empírico cae fuera del grupo CIUO-08 que declara la tabla de conversión. El universo validado resulta de restar 14, 4 y 21 a los 482 códigos de la matriz completa, y queda en 443."))

# tabla 3.10
REPL.append((
    "| Códigos `confiable` | 152 en 2015 T1, 160 en 2015 T2, 202 con las dos ondas |",
    "| Códigos `confiable` | 152 en 2015 T1, 160 en 2015 T2, 202 con las dos ondas sobre el universo completo y 200 sobre los 443 del universo validado |"))
REPL.append((
    "| Cobertura del empleo de la propia base de enlace | 99,34 % (2015 T2) y 99,47 % (dos ondas) |",
    "| Cobertura del empleo de la propia base de enlace | 99,34 % (2015 T2), 99,47 % (dos ondas sobre el universo completo) y 99,34 % (dos ondas sobre el universo validado) |"))
REPL.append((
    "| Ancho del intervalo de confianza del C-AIOE por código (271 códigos no degenerados) | 0,1131 con una onda y 0,0856 con dos, una reducción de 24,3 % |",
    "| Ancho del intervalo de confianza del C-AIOE por código, ponderado por empleo (343 códigos comunes no degenerados) | 0,1031 con la matriz de una onda y 0,0779 con la de dos sobre el universo validado, una reducción de 24,5 % |"))
REPL.append((
    "Por eso el bootstrap de esta versión remuestrea el hogar como unidad compartida entre las dos ondas y la reducción del error observada, de 21 a 24 % según el indicador, es menor que el 29,3 % teórico de una duplicación independiente: equivale a un aumento de muestra efectiva de aproximadamente 1,75 veces (`avances/VID-36/bootstrap_comparacion_versiones.csv`).",
    "Por eso el bootstrap de esta versión remuestrea el hogar como unidad compartida entre las dos ondas y la reducción del error observada sobre los códigos y las celdas comunes va de 24,5 % en el ancho del intervalo del C-AIOE por código a 31,0 % en el desvío de las probabilidades por celda, con la razón mediana del desvío por estrato de tamaño muestral en 0,705 a 0,706, pegada al 0,707 de una duplicación independiente. Expresada como muestra efectiva, la reducción equivale a un aumento de entre 1,75 y 2,1 veces, y la unidad de remuestreo compartida es la que descuenta el solapamiento de hogares entre las dos ondas."))

# seccion 3.4
REPL.append((
    "Primero, la cobertura sobre el empleo ocupado de 2022 T2 es 95,22 % con la matriz de una onda y **96,37 %** con la matriz de las dos ondas, contra el 99,34 % de la onda de estimación; el proyecto tiene identificados como pendientes la validación de los 74 códigos CNO que la muestra duplicada agrega y el pasaje a CNO-2018 o al Sistema de Clasificación de Ocupaciones.",
    "Primero, la cobertura sobre el empleo ocupado de 2022 T2 es 95,22 % con la matriz de una onda y **96,13 %** con la matriz principal de dos ondas sobre el universo validado de 443 códigos, contra el 99,34 % de la onda de estimación; los 74 códigos CNO que la muestra duplicada agrega ya pasaron por la validación contra el clasificador oficial, con 49 aceptados y 25 rechazados, y queda pendiente el pasaje a CNO-2018 o al Sistema de Clasificación de Ocupaciones."))

# 3.5.1
REPL.append((
    "su número es finito y conocido: 394 códigos del CNO-2001 en el universo validado del crosswalk y 389 con empleo observado en el panel.",
    "su número es finito y conocido: 443 códigos del CNO-2001 en el universo validado del crosswalk y 389 con empleo observado en el panel vigente, que todavía no se regeneró con la matriz principal."))

# 3.5.4
REPL.append((
    "Tercero, el ancho no ordena igual que el tamaño muestral: 134 de los 394 códigos tienen un único destino de CIUO y varianza nula por construcción, y entre los 260 con más de un destino el desvío medio es 0,0897 con correlación −0,469 con el logaritmo del tamaño muestral. Cuarto, el bootstrap cambia el nivel de los shares mucho menos de lo que les agrega de incertidumbre: el share de empleo con AIOE bajo el percentil 40 en 2022 es 42,45 con intervalo [41,92; 43,06], y su corrimiento de 4,13 puntos porcentuales respecto de 2015 sobrevive porque el error es común a las dos ondas, ya que se aplica la misma matriz (`avances/VID-13/bootstrap_shares_distribucion_IC.csv`).",
    "Tercero, el ancho no ordena igual que el tamaño muestral: 126 de los 443 códigos del universo validado tienen un único destino de CIUO y varianza nula por construcción, y entre los 317 con más de un destino el desvío medio es 0,0913 con correlación −0,491 con el logaritmo del tamaño muestral. Cuarto, el bootstrap cambia el nivel de los shares mucho menos de lo que les agrega de incertidumbre: el share de empleo con AIOE bajo el percentil 40 en 2022 es 43,02 con intervalo [42,73; 43,97] bajo la matriz adoptada, contra 42,45 y [41,92; 43,06] bajo la publicada, y su corrimiento de 3,75 puntos porcentuales respecto de 2015 sobrevive porque el error es común a las dos ondas, ya que se aplica la misma matriz."))
REPL.append((
    "La versión con las dos ondas de doble codificación de 2015 mejora esos anchos. Con 2.000 réplicas, semilla 20260914 y el hogar como unidad compartida entre ondas, el ancho del intervalo del C-AIOE por código CNO baja de 0,1131 a 0,0856, una reducción de 24,3 %, y el desvío de las probabilidades por celda baja 23,1 % (`avances/VID-36/bootstrap_resumen_VID36.json`). La mejora es menor que la de una duplicación independiente de la muestra porque la EPH es un panel rotativo y el 43,0 % de los hogares de 2015 T2 ya estaba en 2015 T1, o 40,9 % del empleo ponderado, de modo que el equivalente en muestra efectiva es un aumento de aproximadamente 1,75 veces y no de dos. Un efecto colateral que conviene declarar: con la matriz de dos ondas los shares de la distribución del capítulo 4 se mueven poco pero se mueven, y el share de AIOE bajo el percentil 40 en 2022 pasa de 42,5 % a 42,9 %, de modo que la tabla de esa distribución debe regenerarse con la matriz que se adopte como principal (`avances/VID-36/RESUMEN.md`, apartado de límites).",
    "La versión con las dos ondas de doble codificación de 2015 mejora esos anchos. Con 2.000 réplicas, semilla 20260914 y el hogar como unidad compartida entre ondas, sobre el universo validado el ancho del intervalo del C-AIOE por código CNO, ponderado por empleo sobre los 343 códigos comunes no degenerados, baja de 0,1031 con la matriz de una onda a 0,0779 con la de dos, una reducción de 24,5 %; el desvío de las probabilidades por celda baja 31,0 % sobre las 2.349 celdas comunes; y el desvío del C-AIOE por código baja 24,7 %. La mejora es la misma que la que se obtiene sobre la matriz completa, de modo que el control de validación no se come el efecto de duplicar la muestra. Un efecto colateral que conviene declarar: con la matriz de dos ondas los shares de la distribución del capítulo 4 se mueven poco pero se mueven, y el share de AIOE bajo el percentil 40 en 2022 es 43,02 % bajo la matriz adoptada contra 42,45 % bajo la publicada, de modo que la tabla de esa distribución se regenera con la matriz principal."))

# 3.5.5 item 7
REPL.append((
    "7. **Estabilidad del clasificador ocupacional en toda la ventana.** La cobertura del índice sobre el empleo de 2022 es 95,22 % con la matriz de una onda y 96,37 % con la de dos ondas, frente al 99,34 % de la onda de estimación, y a lo largo del panel la cobertura por onda va de 93,20 % a 96,44 %. El proyecto tiene identificados como pendientes el pasaje a CNO-2018 o al Sistema de Clasificación de Ocupaciones, la validación de los 74 códigos CNO que la muestra duplicada agrega y el rediseño muestral del cuarto trimestre de 2024. Una parte de esa brecha es de muestra y no de clasificador, pero la distinción no está cerrada (`avances/VID-36/RESUMEN.md`, sección de límites, y `avances/VID-39/cobertura_ondas_ext.csv`).",
    "7. **Estabilidad del clasificador ocupacional en toda la ventana.** La cobertura del índice sobre el empleo de 2022 es 95,22 % con la matriz de una onda y 96,13 % con la matriz principal de dos ondas sobre el universo validado, frente al 99,34 % de la onda de estimación, y a lo largo del panel la cobertura por onda va de 93,20 % a 96,44 %. El proyecto tiene identificados como pendientes el pasaje a CNO-2018 o al Sistema de Clasificación de Ocupaciones, la regeneración del panel con el universo validado de 443 códigos y el rediseño muestral del cuarto trimestre de 2024. Una parte de esa brecha es de muestra y no de clasificador, pero la distinción no está cerrada."))

# tabla 3.12
REPL.append((
    "| Exposición ocupacional a la IA entre los ocupados | Nivel y distribución de $\\text{C-AIOE}_o$ por código CNO | Matriz de probabilidades del crosswalk sobre la base de enlace de 2015 | Cobertura 99,34 % en 2015 T2 y 96,37 % en 2022 T2 con la matriz de dos ondas | `avances/VID-36/tabla_cobertura_empleo.csv` |",
    "| Exposición ocupacional a la IA entre los ocupados | Nivel y distribución de $\\text{C-AIOE}_o$ por código CNO | Matriz de probabilidades del crosswalk sobre la base de enlace de 2015 T1 y T2 | Cobertura 99,34 % en 2015 T2 y 96,13 % en 2022 T2 con la matriz de dos ondas sobre el universo validado | Contraste de universos |"))

# tabla 3.14
REPL.append((
    "| Códigos en el crosswalk tras renormalizar | 408 con 2015 T2; 482 con las dos ondas | Parte 1.5 | AGENTS.md dice \"412 observados\" y \"394 de 412\"; el paso intermedio tiene 408 códigos |",
    "| Códigos en el crosswalk tras renormalizar | 408 con 2015 T2; 482 con las dos ondas sin validar; 443 con las dos ondas en el universo validado | Parte 1.5 y validación del universo | AGENTS.md dice \"412 observados\" y \"394 de 412\"; el paso intermedio tiene 408 códigos y el universo validado de dos ondas tiene 443 |"))
REPL.append((
    "| Códigos confiables | 160 de 408 (159 dentro del validado) con 2015 T2; 202 de 482 con las dos ondas | Partes 1.6 y 5.0 | no reportado antes |",
    "| Códigos confiables | 160 de 408 (159 en el universo publicado de 394) con una onda; 202 de 482 con las dos ondas y 200 de 443 en el universo validado | Partes 1.6 y 5.0 | no reportado antes |"))
REPL.append((
    "| Códigos inválidos | 14 | Parte 2 | coincide |\n| Crosswalk validado | 394 | Parte 6 | coincide |",
    "| Códigos fuera del universo oficial | 14 con una onda; 18 con las dos ondas (14 más 4 inexistentes) y 21 con destino principal fuera del grupo oficial de la tabla de conversión | Parte 2 y validación del universo | no reportado antes |\n| Crosswalk validado | 394 con la matriz de una onda; 443 con la matriz de dos ondas sobre el universo validado | Parte 6 y validación del universo | el universo validado de dos ondas no estaba reportado antes |"))
REPL.append((
    "| Cobertura del empleo, EPH 2022 T2 | 95,22 % con la matriz de una onda; 96,37 % validada y 96,59 % sin validar con la de dos ondas | Parte 5.3 | los textos previos solo consignan 95,22 % y la describen como el valor del crosswalk, sin la reestimación |",
    "| Cobertura del empleo, EPH 2022 T2 | 95,22 % con la matriz de una onda; 96,59 % con la de dos ondas sin validar y 96,13 % con la de dos ondas sobre el universo validado | Parte 5.3 y contraste de universos | los textos previos solo consignan 95,22 % y el 96,37 %; el 96,13 % es la cifra del universo validado |"))
REPL.append((
    "| Ancho del intervalo del C-AIOE por código | 0,1131 con una onda y 0,0856 con dos; −24,3 % | Bootstrap de VID-36 | no reportado antes |",
    "| Ancho del intervalo del C-AIOE por código, ponderado por empleo (343 códigos comunes no degenerados) | 0,1031 con una onda y 0,0779 con dos sobre el universo validado; −24,5 % | Bootstrap del universo validado | el 0,1131 y el 0,0856 de los textos previos son la corrida sobre el universo completo |\n| Códigos con un único destino de CIUO (degenerados) | 134 de 394 con la matriz de una onda; 126 de 443 con la de dos ondas sobre el universo validado | Recalculo sobre las matrices | no reportado antes |\n| Promedio de destinos CIUO por código CNO | 5,84 con una onda; 6,72 con las dos ondas sobre el universo completo; 7,15 sobre el universo validado | Recalculo sobre las matrices | el 5,81 de los textos previos no se reproduce desde las matrices del proyecto |\n| Códigos que agrega la matriz de dos ondas | 74, de los cuales 49 aceptados y 25 rechazados; 1,15 % del empleo de 2022 | Validación del universo | no reportado antes |"))

# divergencias 3.C.1
REPL.append((
    "7. **Componentes de la complementariedad.** La Guía Maestra y el anexo de VID-15 describen cinco dimensiones; la fuente y esta tesis usan seis. El detalle está en el apartado 3.2.2.",
    """7. **Componentes de la complementariedad.** La Guía Maestra y el anexo de VID-15 describen cinco dimensiones; la fuente y esta tesis usan seis. El detalle está en el apartado 3.2.2.
8. **Matriz principal del crosswalk.** Las generaciones previas de este capítulo trataban la matriz de dos ondas como variante de robustez y la de una onda como especificación principal. La validación del universo y la comparación de cobertura e intervalos invierten esa asignación: la matriz principal es la de dos ondas sobre los 443 códigos que pasan la validación oficial.
9. **Cobertura del empleo de 2022 T2 con la matriz de dos ondas.** Los textos previos consignan 96,37 %, que corresponde a la matriz de dos ondas sin excluir los códigos que la validación oficial descarta. La cifra del universo validado es 96,13 %.
10. **Promedio de destinos por origen.** Los textos previos consignan 5,81 destinos por código para la matriz de una onda. La cifra no se reproduce desde las matrices del proyecto: el promedio sobre los 408 códigos de la matriz de una onda es 5,84 y sobre los 394 del universo publicado es 5,96."""))
REPL.append((
    "4. **Doble codificación ocupacional de 2015.** Los textos previos describen a la EPH 2015 T2 como \"la única onda con doble codificación\". La EPH 2015 T1 también la tiene, y esa segunda onda es la que permite reestimar la matriz y elevar la cobertura de 2022 a 96,6 %. El índice en uso sigue siendo el de 2015 T2.",
    "4. **Doble codificación ocupacional de 2015.** Los textos previos describen a la EPH 2015 T2 como \"la única onda con doble codificación\". La EPH 2015 T1 también la tiene, y esa segunda onda es la que permite reestimar la matriz y elevar la cobertura de 2022 a 96,6 % sobre el universo completo y a 96,13 % sobre el universo validado, que es el que se adopta como principal."))

REPL.append((
    "Los resultados que entran a la lectura del índice son cuatro. Primero, la incertidumbre de las probabilidades es acotada pero muy desigual:",
    "Los resultados que entran a la lectura del índice son cuatro; las dos primeras lecturas corresponden al bootstrap de la matriz publicada de una onda y las dos últimas, a la matriz adoptada, y el párrafo siguiente contrasta las dos versiones. Primero, la incertidumbre de las probabilidades es acotada pero muy desigual:"))
REPL.append((
    "126 de los 443 códigos del universo validado tienen un único destino de CIUO y varianza nula por construcción, y entre los 317 con más de un destino",
    "126 de los 443 códigos del universo validado tienen un único destino de CIUO y varianza nula por construcción (134 de los 394 en la matriz de una onda), y entre los 317 con más de un destino"))
REPL.append((
    "| Cobertura del empleo, 2015 T2 | 99,42 % sin validar y 99,34 % validada; 99,34 % sobre los 443 del universo validado | Contraste de universos |",
    "| Cobertura del empleo, 2015 T2 | 99,95 % sin validar y 99,34 % validada; 99,34 % sobre los 443 del universo validado | Contraste de universos |"))
REPL.append((
    "| Retención media | 0,9954 | 0,9958 | 0,9958 |",
    "| Retención media | 0,9954 | 0,9958 | 0,9955 |"))
REPL.append((
    "el ancho del intervalo del índice por código es 33 % mayor",
    "el ancho del intervalo del índice por código es 32 % mayor"))
REPL.append((
    "La tabla 3.8 resume la base de enlace de las dos versiones.",
    "La tabla 3.8 resume la base de enlace de las dos versiones de la matriz y de los dos universos de la segunda."))
REPL.append((
    "| Diferencia principal menos confiable (AIOE, bajo p40) | más 0,7 pp | Parte 5.2 |",
    "| Diferencia principal menos confiable (AIOE, bajo p40) | más 0,7 pp con la matriz de una onda; más 0,39 pp con la de dos ondas sobre el universo validado (en 2015) | Parte 5.2 |"))
REPL.append((
    "## 3.4 Alcance de la exclusión: los 14 códigos fuera del análisis",
    "## 3.4 Alcance de la exclusión: los códigos fuera del análisis"))
REPL.append((
    "que el propio notebook documenta en la celda que compara ambos denominadores.",
    "que el propio notebook documenta en la celda que compara ambos denominadores. La matriz principal agrega dos exclusiones: los 4 códigos que la segunda onda introduce y no existen en ninguna fuente oficial, que no tienen empleo observado en 2022 y no mueven la cobertura, y los 21 cuyo destino principal contradice el grupo CIUO-08 de la tabla de conversión, que representan 0,249 % del empleo ocupado de 2022 T2 (32.294 de 12.993.265 puestos expandidos). El total excluido por la validación del universo es entonces 39 códigos sobre los 482 de la matriz completa."))

out = txt
for i, (old, new) in enumerate(REPL):
    n = out.count(old)
    assert n == 1, f'REPL[{i}] aparece {n} veces: {old[:90]!r}'
    out = out.replace(old, new)

(CAP / '03_Datos_y_Metodologia.md').write_text(out, encoding='utf-8')
print('\nEscrito:', CAP / '03_Datos_y_Metodologia.md', len(out), 'caracteres')
print('Cifras recalculadas:', OUT / 'cifras_recalculadas_VID68.csv')
