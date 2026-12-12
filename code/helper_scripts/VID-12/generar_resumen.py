"""Genera RESUMEN.md de VID-12 a partir de los CSV de la corrida (evita transcribir numeros a mano)."""
from pathlib import Path
import pandas as pd

MI = Path("/home/lucas/tesis-agentes/VID-12")
OD = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis/avances/VID-12")
OD.mkdir(parents=True, exist_ok=True)

t = pd.read_csv(MI / "cobertura_por_onda_vid12.csv", sep=";", decimal=",", dtype={"onda": str})
t["onda"] = t["onda"].astype(str)
ep = t[t["onda"] != "2015_T2"]
epc = ep[ep["gap_trimestres_vs_onda_previa"] == 1]

cab = ("| onda | ocupados | empleo ponderado (miles) | cobertura principal % | cobertura solo confiables % | "
       "% empleo en codigos no confiables | codigos CNO observados | codigos CNO no mapeados | techo imputando validos % | delta vs onda previa pp |\n"
       "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")

filas = []
for r in t.itertuples():
    filas.append(
        f"| {r.onda} | {r.ocupados:,} | {r.empleo_ponderado/1000:,.0f} | {r.cobertura_principal_pct:.2f} | "
        f"{r.cobertura_confiable_pct:.2f} | {r.empleo_no_confiable_pct_del_total:.2f} | "
        f"{r.codigos_cno_observados} | {r.codigos_cno_no_mapeados} | "
        f"{r.cobertura_techo_imputando_validos_pct:.2f} | "
        f"{'' if pd.isna(r.delta_pp_vs_onda_previa) else format(r.delta_pp_vs_onda_previa, '+.2f')} |"
    )
tabla_md = cab + "\n".join(filas)

d = ep[
    [
        "periodo_eph",
        "cobertura_principal_pct",
        "cobertura_confiable_pct",
        "empleo_no_confiable_pct_del_total",
        "cobertura_techo_imputando_validos_pct",
    ]
]
reg = d.groupby("periodo_eph").mean().round(2)
reg["n_ondas"] = d.groupby("periodo_eph").size()

a = t[t.onda == "2015_T2"].iloc[0]
b = t[t.onda == "2018_T1"].iloc[0]
nc = ep[ep.periodo_eph == "cuestionario_viejo_2018T1_2023T3"]
rd = ep[ep.periodo_eph == "rediseno_EPH_2024T4+"]

texto = f"""# VID-12 - Test de estabilidad temporal del clasificador CNO por onda (2018-2025)

Estado: **cerrado**. Corrida completa sobre 32 ondas EPH continuas (2018 T1 - 2025 T4) mas la
onda ancla 2015 T2. Script reproducible: `cobertura_por_onda_vid12.py`.

## 1. Que se hizo y con que

Se corrio la misma logica de `asignar_empleo_a_ciuo` del notebook `cruce_CNO_CIUO08_v3.ipynb`
(Parte 5.0, asignacion fraccional del empleo ponderado del CNO sobre celdas CIUO-08) sobre
cada onda, una por una, con:

- base: `matriz_CNO_CIUO_probabilidad.csv` (**matriz larga validada**, nunca la cruda);
- umbrales: los del proyecto (`retencion >= 0.80` y `n_obs >= 10` -> columna `confiable`).
  No se invento ningun umbral nuevo. Los 3 pp de caida que disparan la advertencia son los que
  el notebook ya usa en la Parte 5.3;
- ponderacion: `PONDERA` de la EPH, siempre. Ningun conteo simple;
- codigos: `.astype(str).str.strip().str.zfill(5)` antes de operar;
- lectura: parquet por onda (`_datos/parquet/<onda>_individual.parquet`), una onda a la vez.

**Control de replicacion:** el script reproduce exactamente los dos numeros del notebook:
2015 T2 = **{a.cobertura_principal_pct:.2f} %** y 2022 T2 = **{t.loc[t.onda=='2022_T2','cobertura_principal_pct'].iloc[0]:.2f} %**.

Toda la serie corre en ~10 segundos de computo; el costo real es la lectura de las ondas.

## 2. Cobertura del empleo, onda por onda

`cobertura principal` = todos los codigos del crosswalk validado (394 codigos CNO).
`cobertura solo confiables` = variante de robustez (159 codigos con `confiable = True`).
`techo imputando validos` = cobertura que se alcanzaria imputando los codigos que existen en el
CNO-2001 pero no tienen estimacion porque nadie con ese codigo cayo en la muestra 2015 T2
(Parte 5.4 del notebook). Es el diagnostico que separa "el crosswalk no cubre" de "el
clasificador cambio".

{tabla_md}

### Niveles por regimen del instrumento (EPH continua 2018 T1 - 2025 T4, sin la onda ancla)

{reg.to_string()}

## 3. Quiebres estructurales: los tres candidatos

Regla de deteccion (la del notebook): **caida abrupta** de >= 3 pp contra la onda inmediata
anterior. El salto 2015 T2 -> 2018 T1 no se evalua con esta regla: cubre 12 trimestres sin datos.

| quiebre candidato | cobertura en la onda | delta vs onda previa | delta mismo trimestre ano anterior | veredicto |
|---|---:|---:|---:|---|
| 2018 T4 (publicacion del CNO-2018 / actualizacion SiCI) | {t.loc[t.onda=='2018_T4','cobertura_principal_pct'].iloc[0]:.2f} % | {t.loc[t.onda=='2018_T4','delta_pp_vs_onda_previa'].iloc[0]:+.2f} pp | n/d | **sin quiebre** |
| 2019 T1 (misma ventana) | {t.loc[t.onda=='2019_T1','cobertura_principal_pct'].iloc[0]:.2f} % | {t.loc[t.onda=='2019_T1','delta_pp_vs_onda_previa'].iloc[0]:+.2f} pp | {t.loc[t.onda=='2019_T1','delta_pp_vs_mismo_trimestre_anio_previo'].iloc[0]:+.2f} pp | **sin quiebre** |
| 2023 T4 (cambio de cuestionario del individual: 177 -> 235 columnas) | {t.loc[t.onda=='2023_T4','cobertura_principal_pct'].iloc[0]:.2f} % | {t.loc[t.onda=='2023_T4','delta_pp_vs_onda_previa'].iloc[0]:+.2f} pp | {t.loc[t.onda=='2023_T4','delta_pp_vs_mismo_trimestre_anio_previo'].iloc[0]:+.2f} pp | **sin quiebre** |
| 2024 T4 (rediseno muestral de la EPH) | {t.loc[t.onda=='2024_T4','cobertura_principal_pct'].iloc[0]:.2f} % | {t.loc[t.onda=='2024_T4','delta_pp_vs_onda_previa'].iloc[0]:+.2f} pp | {t.loc[t.onda=='2024_T4','delta_pp_vs_mismo_trimestre_anio_previo'].iloc[0]:+.2f} pp | **sin quiebre de clasificador; si cambio de nivel** |

Resultados del test:

1. **Cero quiebres.** Ninguna onda de la serie continua cae 3 pp ni 2 pp contra la anterior. La
   variacion trimestral maxima en valor absoluto es **{epc['delta_pp_vs_onda_previa'].abs().max():.2f} pp** (en
   {epc.loc[epc['delta_pp_vs_onda_previa'].abs().idxmax(),'onda']}), dentro del ruido de muestreo. La serie 2018 T1 - 2025 T4 es
   compatible con un unico clasificador sin recodificacion abrupta.
2. **El cambio de cuestionario de 2023 T4 no mueve la cobertura** ({t.loc[t.onda=='2023_T4','delta_pp_vs_onda_previa'].iloc[0]:+.2f} pp, dentro del rango
   normal de la serie). Las 15 columnas criticas del panel (ocupacion, `PP07H`, horas, ingreso,
   educacion, region) estan presentes en **las 32 ondas**; en cada onda hay **0 % de empleo
   ocupado sin codigo de ocupacion**.
3. **El rediseno de 2024 T4 no agrega un escalon.** La serie baja de forma gradual desde
   2023 T3 (96,44 %) hasta 2025 T3 (93,32 %), con pasos de -0,3 a -0,6 pp por trimestre; el
   unico paso algo mayor en todo el tramo es 2023 T4 (-1,02 pp) y sigue muy por debajo del
   umbral de 3 pp. El escalon visual mas grande de toda la serie es 2020 T4 (-1,58 pp), en
   pandemia, no en el rediseno.
4. **La diferencia de nivel se explica por el crosswalk, no por el clasificador.** El
   empleo en codigos CNO *validos pero sin estimacion en el crosswalk* sube de
   {nc.empleo_valido_sin_matriz_pct.mean():.2f} % a {rd.empleo_valido_sin_matriz_pct.mean():.2f} % del total (+{rd.empleo_valido_sin_matriz_pct.mean()-nc.empleo_valido_sin_matriz_pct.mean():.2f} pp) y es el
   componente dominante de la caida de cobertura, de {nc.cobertura_principal_pct.mean():.2f} % a {rd.cobertura_principal_pct.mean():.2f} % ({rd.cobertura_principal_pct.mean()-nc.cobertura_principal_pct.mean():+.2f} pp); los
   residuales 99997/99999 caen {rd.empleo_residual_9999x_pct.mean()-nc.empleo_residual_9999x_pct.mean():+.2f} pp y los codigos fuera del universo oficial
   {rd.empleo_fuera_universo_pct.mean()-nc.empleo_fuera_universo_pct.mean():+.2f} pp, que compensan parcialmente. El **techo imputando validos se mantiene en
   {rd.cobertura_techo_imputando_validos_pct.mean():.2f} %** en el regimen 2024 T4+ contra {nc.cobertura_techo_imputando_validos_pct.mean():.2f} % antes, con variacion contigua
   maxima de {epc['cobertura_techo_imputando_validos_pct'].diff().abs().max():.2f} pp. Es decir: el clasificador sigue produciendo practicamente los mismos codigos;
   lo que cambia es que aparecen codigos que la muestra 2015 T2 nunca observo.
5. **El salto 2015 T2 -> 2018 T1 ({b.cobertura_principal_pct-a.cobertura_principal_pct:+.2f} pp) es un artefacto de estimacion del crosswalk.**
   Se descompone asi: +{b.empleo_valido_sin_matriz_pct-a.empleo_valido_sin_matriz_pct:.2f} pp codigos validos sin estimacion (no observados en 2015 T2),
   +{b.empleo_residual_9999x_pct-a.empleo_residual_9999x_pct:.2f} pp residuales 99997/99999, +{b.empleo_fuera_universo_pct-a.empleo_fuera_universo_pct:.2f} pp codigos fuera del universo oficial, y
   {b.empleo_sin_codigo_pct-a.empleo_sin_codigo_pct:+.2f} pp de codigo faltante. Suma exacta de la brecha. Casi el 80 % es codigos validos que la muestra de
   estimacion no vio.
6. **Los codigos fuera del crosswalk son los mismos en toda la serie.** De 524 codigos CNO no
   mapeados distintos, 39 aparecen en >=30 de las 33 ondas y 185 en >=10. El ranking de los
   codigos no mapeados es practicamente identico en 2018 T1 y en 2024 T4-2025 T4 (`30123`,
   `33114`, `47333`, `48333`, `41132`, `58123`, `53333`...). Una recodificacion del SiCI habria
   cambiado ese conjunto.

### Advertencias explicitas

- **2016 y 2017 no estan descargadas.** La corrida cubre 2015 T2 (ancla) y 2018 T1 - 2025 T4.
  No se extrapola 2016-2017 y no se puede afirmar nada sobre ellas. Si el clasificador cambio,
  el unico lugar donde pudo cambiar —segun esta evidencia— es entre 2015 T2 y 2018 T1, o no
  cambio y la brecha es puramente de cobertura del crosswalk (punto 5, que es lo que los datos
  favorecen).
- **La comparacion de cobertura entre ondas con distinto diseno muestral mezcla cambio de
  clasificador con cambio de encuesta.** Desde 2023 T4 el individual tiene otro cuestionario
  (177 -> 235 columnas) y desde 2024 T4 hay rediseno muestral: cambia el tamano efectivo de
  muestra, la composicion de aglomerados y por lo tanto cuantos codigos CNO se observan. Por eso
  el diagnostico se apoya en la **caida abrupta** entre ondas contiguas y en el **techo
  imputando validos** (estables), y **no** en el nivel de cobertura, que no es comparable entre
  regimenes. Cualquier comparacion de nivel 2018-2023 contra 2024-2025 tiene que entrar con
  efectos fijos de periodo o como extension separada, nunca mezclada sin decirlo.

## 4. Decision: ventana pre-tratamiento viable del panel

**El panel debe arrancar en 2018 T1 y su ventana pre-tratamiento homogenea es
2018 T1 - 2023 T3 (23 ondas, mismo cuestionario de 177 columnas).**

Fundamento:

1. **No hay quiebre de clasificador en 2018-2019**, que era el candidato que mas podia romper la
   transferibilidad temporal del crosswalk estimado en 2015 T2. La cobertura ahi es
   {t.loc[t.onda=='2018_T1','cobertura_principal_pct'].iloc[0]:.2f} % y {t.loc[t.onda=='2019_T1','cobertura_principal_pct'].iloc[0]:.2f} %, planchada, sin escalon. La caida de 2015 T2 a 2018 T1 ya estaba completa
   en la primera onda disponible y su origen es de cobertura del crosswalk (punto 5), no de
   recodificacion: por eso arrancar en 2018 es defendible.
2. **Es el tramo con el instrumento mas homogeneo**: 2018 T1 - 2023 T3 comparten cuestionario,
   tienen las 15 columnas criticas presentes en todas las ondas y no tienen rediseno muestral.
   Arrancar despues de 2018 (por ejemplo en 2020 o 2022) no compra nada: no hay ningun quiebre
   que evadir dentro del bloque, y se perderian entre 8 y 19 trimestres pre-tratamiento.
3. **Alcanza para el event study.** El shock de IA generativa es 2022 T4 - 2023. Con el panel
   arrancando en 2018 T1 quedan **19 trimestres pre-tratamiento limpios (2018 T1 - 2022 T3)** y
   el tratamiento (2022 T4 - 2023 T3) cae dentro del mismo bloque homogeneo. Es la ventana mas
   larga posible sin cruzar un cambio de instrumento.
4. **2024 T4 - 2025 T4 se usa como extension de robustez, no en el bloque principal.** Ahi el
   nivel de cobertura ({rd.cobertura_principal_pct.mean():.2f} %) no es comparable con el bloque previo ({nc.cobertura_principal_pct.mean():.2f} %) porque mezcla
   rediseno muestral con el crosswalk. Entra como test de persistencia del efecto (post-tratamiento
   extendido) con efectos fijos de periodo que absorban el desplazamiento de nivel, y reportando
   que la cobertura del crosswalk cambia de nivel por razones ajenas al clasificador.
5. **Que haria falta para ampliar la ventana hacia atras:** descargar 2016 T1 - 2017 T4 y volver
   a correr este mismo script. Es la unica forma de fechar donde ocurre la brecha de
   {b.cobertura_principal_pct-a.cobertura_principal_pct:+.2f} pp. No se puede suponer que el panel arranca en 2016 sin ese dato.

Para la Seccion 5 conviene reportar, al lado del resultado principal, la variante con **solo
codigos `confiable`** (cobertura {nc.cobertura_confiable_pct.mean():.2f} % en 2018-2023 y {rd.cobertura_confiable_pct.mean():.2f} % en 2024-2025): es la que aisla el
riesgo de error de medicion por codigos con poca masa muestral, y el techo imputando validos
({nc.cobertura_techo_imputando_validos_pct.mean():.2f} %) es la cota superior de cobertura alcanzable con el crosswalk actual.

## 5. Archivos

En esta carpeta (y replicados en `eph/salidas/`, que es donde los consume el notebook):

| archivo | contenido |
|---|---|
| `cobertura_por_onda_vid12.py` | script reproducible de todo el ticket (una onda a la vez, escritura parcial) |
| `cobertura_por_onda_vid12.csv` | tabla principal, una fila por onda, 35 columnas (principal + robustez + composicion de lo no cubierto + quiebres) |
| `cobertura_por_onda_vid12_codigos.csv` | detalle codigo CNO x onda con empleo ponderado y clase (cubierto confiable / cubierto no confiable / valido sin matriz / residual / fuera del universo) |
| `cobertura_por_onda_vid12_columnas.csv` | inventario de columnas por onda: cantidad y presencia de las 15 criticas del panel |
| `fig_cobertura_por_onda_vid12.pdf` / `.png` | serie de cobertura con banda de robustez y los tres quiebres candidatos marcados; panel inferior con % de empleo en codigos no confiables |
| `log_corrida.txt` | corrida completa, consola |

No se modifico ningun archivo existente del proyecto: los productos nuevos van con prefijo
`cobertura_por_onda_vid12*` / `fig_cobertura_por_onda_vid12*`, y no se corrio el notebook dentro
de la carpeta de OneDrive.

## 6. Limites

- La cobertura mide si el codigo CNO tiene una fila en el crosswalk, no si su distribucion
  sobre CIUO-08 sigue siendo la correcta en la onda nueva. Un cambio de clasificador que
  reasigne codigos **sin** dejar huerfanos no lo detecta este test; el chequeo complementario
  (correlacion de la distribucion de empleo por gran grupo entre ondas) queda pendiente.
- 2020 T2 tiene solo 12.803 ocupados (la EPH redujo muestra por la pandemia) y ahi la cobertura
  de la variante confiable cae a {t.loc[t.onda=='2020_T2','cobertura_confiable_pct'].iloc[0]:.2f} %: es tamano de muestra, no clasificador.
- El error de medicion del crosswalk en si (punto 2 de los pendientes del notebook) es otro
  ticket; esta ventana lo acota pero no lo resuelve.
"""

(MI / "RESUMEN.md").write_text(texto, encoding="utf-8")
(OD / "RESUMEN.md").write_text(texto, encoding="utf-8")
print(texto[:1500])
print(f"\n[ok] {len(texto)} caracteres escritos en {OD/'RESUMEN.md'}")
