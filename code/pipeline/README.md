# Pipeline reproducible de la tesis (VID-38)

Capa de reproduccion de punta a punta del trabajo de la tesis: **exposicion ocupacional a la IA
en Argentina** (indice C-AIOE sobre la EPH, metodologia de Pizzinelli et al. 2023; Vidmar y
D'Acciavo). Envuelve el notebook del crosswalk y los scripts de la ola 1 de agentes en
ocho etapas numeradas, con un punto de entrada unico.

Esta capa **no copia ni edita nada**: invoca el notebook y los scripts donde viven
(`eph/cruce_CNO_CIUO08_v3.ipynb`, `avances/VID-XX/...`, `~/tesis-agentes/VID-23/script_panel.py`)
y escribe todos sus productos en un directorio de corrida propio. De `eph/salidas/` y de `data/`
solamente **lee**.

**Prueba de que reproduce lo mismo que los scripts sueltos:** el event study de la corrida
consolidada devuelve exactamente los mismos betas que los productos que la ola 1 ya habia
entregado (los seis CSV de betas, `tabla_capitulo5.csv` y `numeros_clave_vid24.json` salieron
`identico` en el cotejo byte a byte, y aun asi los numeros se recalculan aca desde el JSON nuevo):

| variable (`Y`) | beta post promedio | EE | p | celdas | pre-tendencia |
|---|---|---|---|---|---|
| `ln_empleo` | 0.008398878924292374 | 0.1250277944385351 | 0.946 | 10.251 | divergencia previa detectada |
| `salario_horario_real` | -0.0019756309643192676 | 0.0492580581605101 | 0.968 | 7.141 | sin evidencia |
| `salario_horario_nominal` | 0.0013142078799535358 | 0.04876046366852033 | 0.979 | 7.141 | sin evidencia |
| `horas_semanales_promedio` | 1.3766698161996715 | 1.2057233532319585 | 0.254 | 10.111 | sin evidencia |
| `tasa_informalidad` | 0.01860036096069856 | 0.025215070165367403 | 0.461 | 7.501 | sin evidencia |
| `tasa_cuentapropismo` | -0.00016999686378124524 | 0.0001449859264030275 | 0.241 | 10.251 | sin evidencia |

Especificacion: `Y_{o,t} = suma_k beta_k (C-AIOE_o x 1[t=k]) + delta_o + theta_t + eps`, ventana
2018Q1-2025Q4, `k = -1` en 2022Q3, errores clusterizados por ocupacion (CNO), estimado por within
(`PanelOLS`) y por dummies explicitas (`statsmodels`) con diferencia maxima 1,28e-13. Los betas
post son indistinguibles de cero al 5%: se leen como correlacion condicional sobre exposicion
tecnica ex-ante y son consistentes con el resultado nulo de Kauhanen y Rouvinen (2025), no como
falla del modelo.

---

## 1. Orden completo y que se puede correr en paralelo

```
00_verificar_insumos   (obligatoria primero: deja el manifiesto de entrada)
        |
        +--> 01_crosswalk  ...... notebook en copia aislada (Parte 7: 42 chequeos)
        +--> 02_estabilidad ..... cobertura del clasificador por onda
        +--> 03_bootstrap ....... IC del crosswalk (matriz de una onda, VID-13)
        +--> 03bis_bootstrap_dos_ondas .. IC de la matriz de dos ondas (VID-68)
        +--> 04_panel ........... panel ocupacion x trimestre
        +--> 06_figuras ......... Figura 4 y tabla de percentiles
                    |
                    +--> 05_estimaciones (necesita el panel de 04)
                                |
                                +--> 07_chequeos (necesita todas las anteriores)
```

**03 y 03bis son alternativas, no consecutivas**: 03 mide la incertidumbre de la matriz de una
onda (2015 T2) y 03bis la de la de dos ondas (2015 T1+T2). `run_all.sh` corre exactamente una de
las dos segun `TESIS_MATRIZ`.

Con `run_all.sh` el orden es secuencial, que es lo que conviene con la memoria acotada (~6 GB):
cada etapa pesada deja el sustrato en la cache del sistema y la siguiente arranca con ventaja.
Si se quiere parallelism, las etapas **01, 02, 03, 04 y 06 son independientes entre si**
(ninguna lee productos de otra): se pueden lanzar en simultaneo con dos procesos
`bash run_all.sh --etapas "..."`. Ojo con dos cosas: (a) el manifiesto de la etapa 00 tiene que
estar tomado ANTES de cualquiera de ellas, y (b) `05` debe correr despues de que termine `04`.

Dependencias reales, para no inventarlas:

| etapa | necesita |
|---|---|
| 00 | nada (solo lee) |
| 01 | microdatos EPH, clasificadores, indices de Pizzinelli, notebook |
| 02 | sustrato parquet, matriz y crosswalk validados de la copia |
| 03 | microdatos 2015_T2 con doble codificacion, indices de Pizzinelli |
| 03bis | microdatos 2015_T1 y 2015_T2 con doble codificacion, insumos de dos ondas, indices de Pizzinelli |
| 04 | sustrato parquet, crosswalk validado, IPC regional de VID-9 |
| 05 | panel de la etapa 04 (o el de VID-23 si no se corrio 04) |
| 06 | matriz validada y microdatos 2022_T2 |
| 07 | los productos de 01 a 06 y el manifiesto de 00 |

## 2. Uso

```bash
# en el mount de OneDrive el bit de ejecucion NO se propaga (rclone/FUSE):
# correr siempre con bash, no con ./
cd "/home/lucas/OneDrive/Documentos/Economia UADE/Tesis"

bash pipeline/run_all.sh                     # todo el pipeline, en orden
bash pipeline/run_all.sh --dry-run           # lista lo que haria, sin ejecutar nada
bash pipeline/run_all.sh --etapa 03          # solo una etapa
bash pipeline/run_all.sh --etapas "02 03"    # un subconjunto, en orden
bash pipeline/run_all.sh --etapa 03bis       # la etapa nueva (requiere TESIS_MATRIZ=dos_ondas)
bash pipeline/run_all.sh --saltar "01 03"    # todo menos esas
bash pipeline/run_all.sh --sin-pesadas       # saltea las pesadas (01 02 03 04)
bash pipeline/run_all.sh --desde 05          # de la 05 en adelante

# una etapa sola, con su interprete:
/home/lucas/tesis-agentes/.venv/bin/python pipeline/02_estabilidad.py --dry-run
```

**Codigo de salida de `run_all.sh`: solo cuentan los FALLO.** Devuelve 0 si no hay ningun FALLO,
aunque haya etapas PARCIAL (una PARCIAL es una diferencia ya explicada y documentada: sale listada
en el resumen y en el informe). Devuelve la cantidad de etapas con FALLO si algo se rompio de
verdad. El codigo sirve para que un cron o un humano detecten un problema, no para marcar una
diferencia de insumo que ya se sabe explicar.

### Variables de entorno

| variable | para que | default |
|---|---|---|
| `TESIS_PYTHON` | interprete que corre las etapas | `~/tesis-agentes/.venv/bin/python` |
| `TESIS_RUN` | directorio de corrida | `~/tesis-agentes/VID-38/run` |
| `TESIS_RAIZ` | espacio de trabajo local | `~/tesis-agentes` |
| `TESIS_PROYECTO` | carpeta del proyecto | `~/OneDrive/Documentos/Economia UADE/Tesis` |
| `TESIS_MATRIZ` | especificacion de la matriz CNO-2001 -> CIUO-08: `una_onda` o `dos_ondas` | `una_onda` |
| `TESIS_INSUMOS_DOS_ONDAS` | carpeta de los insumos de la matriz de dos ondas | `~/tesis-agentes/VID-68/insumos_dos_ondas` |
| `TESIS_MANIFIESTO_ENTORNO` | `0` saltea el barrido informativo del entorno de los tickets en 00 y 07 | `1` |

### Especificacion de la matriz CNO-2001 -> CIUO-08 (`TESIS_MATRIZ`)

El proyecto tiene **dos versiones** de la matriz de correspondencia y el pipeline deja elegir
explicitamente cual usa. El default no cambio: **`una_onda`**, la matriz publicada que estima la
etapa 01 (notebook sobre la onda 2015 T2), que es la que reproduce lo ya entregado.

| `TESIS_MATRIZ` | que matriz usa | de donde sale |
|---|---|---|
| `una_onda` (default) | 394 codigos CNO, 159 confiables | `copia/eph/salidas/` (notebook, etapa 01) |
| `dos_ondas` | universo validado de **443** codigos CNO, 200 confiables | `~/tesis-agentes/VID-68/insumos_dos_ondas/` (VID-36 + VID-64: dos ondas de doble codificacion de 2015, T1 y T2) |

La especificacion activa vive en `pipeline/_matriz.py` (`ESPECIFICACION`, `es_dos_ondas()`,
`exigir_insumos()`, `resumen()`), y las etapas 00, 04, 05, 06 y 07 la leen de ahi: registran
`especificacion_matriz` y `matriz_activa` en su `reporte.json`, chequean la cobertura y los
percentiles contra los numeros documentados de cada version, y en modo `dos_ondas` degradan a
**advertencia** (no a aviso) los cotejos estructurales que cambian por construccion (por ejemplo,
los betas por ola 1, que con otra matriz ya no pueden coincidir).

Con `TESIS_MATRIZ=dos_ondas`:

* **01, 02 y 03 no corren** (estiman la matriz de una onda: el crosswalk del notebook, la
  cobertura del clasificador y el bootstrap de 2015 T2). `run_all.sh` las saltea avisando; si se
  piden con `--etapa`, igual las saltea.
* **03bis si corre**: `03bis_bootstrap_dos_ondas.py` mide la incertidumbre de la matriz de dos
  ondas (VID-68 / 03bis) y deja sus productos en `$TESIS_RUN/03bis_bootstrap_dos_ondas/`. Con
  `una_onda` es al reves: corre 03 y 03bis se saltea (esa medicion es la de VID-13).
* Los insumos de la matriz de dos ondas tienen que existir (la etapa 00 los verifica como
  criticos). Se materializan una vez con `~/tesis-agentes/VID-68/preparar_crosswalk_VID68.py`.
* La etapa 06 invoca los scripts de VID-17 en un **sandbox** (`pipeline/_sandbox.py`) que
  redirige lecturas y escrituras en memoria: los scripts no se editan ni se copian, pero sus
  productos quedan en `$TESIS_RUN` en vez de `~/tesis-agentes/VID-17/salidas/`. Las guardas
  internas de `repro_fig4_pizzinelli.py` comparan 2022 contra los valores de la matriz de una onda
  y con dos ondas fallan por diseno: la etapa lo reporta como advertencia y controla los numeros
  aparte contra VID-64.
* Nada mas cambia: el pipeline sigue escribiendo todo en `$TESIS_RUN` y solo leyendo de
  `eph/salidas/` y `data/`.

Que etapas corre cada variante (lo que decide `run_all.sh`):

| etapa | `una_onda` (default) | `dos_ondas` |
|---|---|---|
| 00, 04, 05, 06, 07 | corre | corre |
| 01, 02 | corren | salteadas (estiman la matriz de una onda) |
| 03 (VID-13) | corre | salteada |
| 03bis (VID-68) | salteada | **corre** |

### El factor de atenuacion depende de la matriz (esto es lo que se corrigio en VID-93)

El factor de atenuacion por error de medicion del tratamiento (`1/lambda_total`) **no es una
constante del pipeline**: sale del bootstrap del crosswalk y por lo tanto cambia con la matriz.

| `TESIS_MATRIZ` | donde se mide | lambda_total | factor 1/lambda_total |
|---|---|---|---|
| `una_onda` | etapa 03, `$TESIS_RUN/03_bootstrap/bootstrap_atenuacion_VID13.csv` | 0,765765 | **1,305884** |
| `dos_ondas` | etapa 03bis, `$TESIS_RUN/03bis_bootstrap_dos_ondas/bootstrap_dos_ondas_atenuacion.csv` | 0,776476 | **1,287869** |

La etapa 05 lo lee de ahi con `_matriz.factor_atenuacion(run_dir)` (primero el producto de la
corrida, y si la corrida no incluyo el bootstrap, la copia de referencia ya entregada), lo registra
en su `reporte.json` (`factor_atenuacion`, `lambda_total`, `factor_atenuacion_fuente`,
`factor_atenuacion_origen`) y deja dos productos en `$TESIS_RUN/05_estimaciones/`:

* `atenuacion_aplicada_por_la_etapa_05.csv`: la tabla de atenuacion de la matriz activa, con su
  procedencia y si el valor coincide con el documentado para esa especificacion;
* `betas_capitulo5_corregidos_por_atenuacion.csv`: los betas del capitulo 5 con el coeficiente,
  su error estandar y su intervalo escalados por el factor (el estadistico t y el p-valor no
  cambian: tambien escala el EE). Es la escala en la que se lee "el efecto es chico".

Si el factor leido no coincide con el documentado para la especificacion activa (1,305884 o
1,287869 segun la matriz), la etapa 05 lo reporta como AVISO y la 07 como chequeo fallido: nadie
corrige betas con un factor que no es el de su matriz.

**El default no cambio de resultado.** Una corrida sin `TESIS_MATRIZ` sigue usando 1,305884 y
reproduce byte a byte los productos que ya existian: el panel (10.251 filas, sha256
`8dd2dda3...`), `tabla_capitulo5.csv` (sha256 `5b0ed0b0...`), los seis `betas_*.csv`,
`robustez_tabla_compacta.csv`, `parrafo_interpretativo.md` y
`tasa_sector_publico_por_ocupacion.parquet` salen identicos a la corrida de una onda anterior
(VID-38/run y la corrida previa a este cambio). Lo unico que se agrega son los dos productos
nuevos del factor y las claves nuevas del `reporte.json`; nada de lo que ya estaba se toca.

```bash
# corrida con la matriz de dos ondas (VID-68), etapas 00, 03bis y 04 a 07:
cd "/home/lucas/OneDrive/Documentos/Economia UADE/Tesis"
TESIS_MATRIZ=dos_ondas TESIS_RUN=~/tesis-agentes/VID-68/run_dos_ondas bash pipeline/run_all.sh
# o, que ya fija lo mismo:
bash ~/tesis-agentes/VID-68/run_dos_ondas.sh

# solo el bootstrap de la matriz de dos ondas (con menos replicas, para probar):
TESIS_MATRIZ=dos_ondas /home/lucas/tesis-agentes/.venv/bin/python \
  pipeline/03bis_bootstrap_dos_ondas.py --replicas 200 --particiones 20
```

`TESIS_MANIFIESTO_ENTORNO=0` existe porque el barrido del "entorno de los tickets" (los ~1.700
archivos de `avances/`) es informativo y sobre el mount de OneDrive cada lectura cuesta ~1 s de
latencia: el manifiesto de los insumos que el pipeline **lee** no se toca, solo se saltea el
listado del entorno (etapa 00 y bloque C de la 07). Para la corrida de VID-68 se uso `0`.

### Donde escribe cada cosa (esto importa)

| destino | que contiene | quien escribe |
|---|---|---|
| `$TESIS_RUN/<etapa>/` | TODOS los productos del pipeline + `reporte.json` + `log.txt` | las etapas |
| `$TESIS_RUN/bitacora_<fecha>.txt` | salida completa de la corrida, con tiempos | `run_all.sh` |
| `$TESIS_RUN/07_chequeos/chequeos_finales.md` | informe de cierre de la corrida | etapa 07 |
| `~/tesis-agentes/VID-24/salidas/` | productos de los scripts de VID-24/VID-25 | los scripts (no el pipeline) |
| `~/tesis-agentes/VID-17/salidas/` | productos de VID-17 | el script (no el pipeline) |
| `eph/salidas/` del proyecto | NO se toca: el pipeline solo lee de ahi | - |
| `data/` del proyecto | NO se toca | - |

Detalle por etapa, porque las tres primeras tienen matices:

* **01** corre el notebook sobre una **copia aislada** en `$TESIS_RUN/01_crosswalk/copia_aislada/eph/`
  (notebook copiado y microdatos enlazados con un symlink por archivo). Sus productos frescos
  quedan en `.../copia_aislada/eph/salidas/`: ahi los lee la etapa 07.
* **02** y **04** invocan scripts cuyos destinos estan fijos dentro del script (`eph/salidas/` en
  VID-12; el panel compartido de `VID-23/` en el script del panel). Para no escribir en la carpeta
  de productos del usuario ni pisar un archivo que otros agentes leen, la etapa los carga con
  `_aislamiento.py`, que reemplaza esas constantes **en memoria** y llama a su `main()`. El script
  original no se modifica; el aislamiento queda impreso en el log
  (`[aislamiento] SALIDAS_OD: ... -> ...`).
* **03, 05 y 06** no necesitan aislamiento: los scripts aceptan la carpeta de destino o el panel
  como argumento (`bootstrap_crosswalk_VID13.py <destino>`, `correr_vid24.py --panel RUTA`,
  `correr_vid25.py --panel RUTA`) y escriben en sus propias carpetas de ticket. La etapa copia los
  productos al directorio de corrida para que el informe se lea solo.
* **03bis** corre el script de VID-68 con `_aislamiento`/`_sandbox`: ese script tiene el codigo a
  nivel de modulo y un destino fijo (`avances/VID-68/bootstrap_dos_ondas`), asi que se lo ejecuta
  con `_sandbox.py` y sus escrituras (CSV, JSON, log y los `.npy` intermedios que deja en
  `/home/lucas/temp`) se resuelven contra `$TESIS_RUN/03bis_bootstrap_dos_ondas/`. El original no
  se toca: el redireccionamiento vive solo en el proceso del pipeline y queda impreso en el log.

## 3. Las etapas

Tiempos **medidos** en la corrida de verificacion end-to-end del 13/09/2026 sobre la copia local
`~/tesis-agentes/copia` (8 cores, otros agentes trabajando en paralelo). Total: **443 s (7,4 min)**.

| # | etapa | que hace | insumos (ruta) | productos (en `$TESIS_RUN/<etapa>/`) | tiempo | ticket |
|---|---|---|---|---|---|---|
| 00 | `00_verificar_insumos.py` | Controla que este todo lo que las demas etapas necesitan y deja el manifiesto sha256 de entrada | `copia/eph/ondas`, `copia/eph/clasificadores`, `copia/eph/indices_pizzinelli`, `_datos/parquet`, `copia/eph/salidas`, `VID-23/panel_...parquet`, `VID-9/ipc_regional.csv` | `insumos.json`, `manifiesto_previo.json`, `log.txt` | 36 s | VID-8, VID-14, VID-23 |
| 01 | `01_crosswalk.py` | Corre el notebook entero con nbclient sobre una copia aislada y reporta la Parte 7 | `eph/cruce_CNO_CIUO08_v3.ipynb` + microdatos 2015_T2 y 2022_T2, clasificadores, indices Pizzinelli | `copia_aislada/eph/salidas/*` (crosswalk, matriz, universo, empleo por CIUO 2015/2022, informalidad, 2 figuras), `notebook_ejecutado.ipynb`, `log_notebook.txt`, `parte7.txt` | 113 s (notebook: 57 s) | corrida headless fijada en VID-8; productos consumidos por VID-12/13/17/23 |
| 02 | `02_estabilidad.py` | Cobertura del crosswalk por onda; quiebres candidatos | `avances/VID-12/cobertura_por_onda_vid12.py` (invocado), `_datos/parquet`, `copia/eph/salidas` | `cobertura_por_onda_vid12.csv` (33 ondas), `..._codigos.csv`, `..._columnas.csv`, figura PDF/PNG, `procedencia_*.json` | 9 s | VID-12 |
| 03 | `03_bootstrap.py` | IC por probabilidad CNO x CIUO y por score; atenuacion (matriz de una onda) | `avances/VID-13/bootstrap_crosswalk_VID13.py` (invocado), 2015_T2 doble codificacion, indices Pizzinelli | `bootstrap_matriz_CNO_CIUO_IC.csv`, `bootstrap_caioe_IC_por_CNO.csv`, `bootstrap_atenuacion_VID13.csv`, `bootstrap_shares_distribucion_IC.csv`, `bootstrap_split_half.csv`, `bootstrap_anchos_IC_por_rutina.csv`, `bootstrap_resumen_VID13.json` | 117 s | VID-13 |
| 03bis | `03bis_bootstrap_dos_ondas.py` | IC de la matriz de DOS ondas y factores de atenuacion comparados (solo con `TESIS_MATRIZ=dos_ondas`) | `avances/VID-68/bootstrap_dos_ondas/03bis_bootstrap_dos_ondas.py` (invocado con `_sandbox`), 2015_T1 + 2015_T2 doble codificacion, insumos de dos ondas, indices Pizzinelli | `bootstrap_dos_ondas_celdas_una_onda.csv`, `..._celdas_dos_ondas.csv`, `..._cno_una_onda.csv`, `..._cno_dos_ondas.csv`, `bootstrap_dos_ondas_atenuacion.csv`, `tabla_3_11_comparacion_una_vs_dos_ondas.csv`, `bootstrap_dos_ondas_resumen.json`, `log_bootstrap_dos_ondas.txt`, `intermedios/*.npy` | 25 s (medido 27/09/2026) | VID-68 |
| 04 | `04_panel.py` | Panel ocupacion x trimestre 2018Q1-2025Q4 | `~/tesis-agentes/VID-23/script_panel.py` (invocado), `_datos/parquet`, crosswalk validado, `VID-9/ipc_regional.csv` | `panel_ocupacion_trimestre.parquet` (+ `_confiable`, CSV), `qa_ondas.csv`, `ipc_regional_derivado.csv`, `procedencia_*.json` | 11 s | VID-23 |
| 05 | `05_estimaciones.py` | Event study (DiD continuo) y bateria de robustez | `avances/VID-24/correr_vid24.py`, `avances/VID-25/construir_flag_publico.py`, `avances/VID-25/correr_vid25.py` (invocados) + panel de la etapa 04 | `betas_<variable>.csv`, `tabla_capitulo5.csv`, `robustez_tabla_compacta.csv`, `robustez_<bloque>_<var>.csv`, `numeros_clave_vid24/25.json`, `parrafo_interpretativo.md`, 19 figuras PDF, `atenuacion_aplicada_por_la_etapa_05.csv`, `betas_capitulo5_corregidos_por_atenuacion.csv`, `procedencia_*.json` | 64 s | VID-24, VID-25 |
| 06 | `06_figuras.py` | Figura 4 estilo Pizzinelli para Argentina y tabla de percentiles | `avances/VID-17/repro_fig4_pizzinelli.py` y `avances/VID-17/fig_pizzinelli_fig4.py` (invocados), matriz validada, 2022_T2 | `tabla_percentiles_argentina.csv` (112 filas), `tabla_percentiles_comparacion_internacional.csv`, `tabla_percentiles_curvas_completas.csv` (3.198 filas), `fig_pizzinelli_fig4_aioe_caioe.pdf/.png` | 53 s | VID-17 (con la decision de ano de VID-16) |
| 07 | `07_chequeos.py` | Audita los productos de la corrida y el manifiesto de entrada; escribe el informe de cierre | productos de 01-06 + `00_insumos/manifiesto_previo.json` | `chequeos_finales.md`, `reporte.json` | 40 s | VID-38 (patron de verificacion del orquestador) |

### Decision metodologica detras de cada etapa

* **01 crosswalk.** El crosswalk no es un mapeo 1 a 1: es una matriz de probabilidades CNO x CIUO-08
  estimada sobre 2015_T2 (la unica onda con doble codificacion) y ponderada por empleo. La Parte 7
  corre 42 chequeos y es la unica forma de dar un resultado por definitivo: por eso la etapa
  termina en FALLO si alguno falla, no en advertencia.
* **02 estabilidad.** La cobertura cae de 99,34 % (2015_T2) a 95,22 % (2022_T2): la pregunta es si
  hay un **quiebre** de clasificador (cambio de CNO/SiCI) o una erosion gradual. Los candidatos
  declarados son 2018-2019 y 2023_T4 (cambio de cuestionario; el rediseno muestral es 2024_T4).
  Resultado de esta corrida: maximo delta entre ondas contiguas 1,58 pp (2020_T4, pandemia) y cero
  casos >= 2 pp, o sea sin quiebre de clasificador.
* **03 bootstrap.** Antes de interpretar cualquier coeficiente hay que poder distinguir "no hay
  efecto" de "el tratamiento esta aplastado por error de medicion". El bootstrap es por hogar
  (CODUSU, el conglomerado natural de la EPH) y el split-half da una confiabilidad por un metodo
  independiente. La atenuacion por mapeo (`lambda_mapping` = 0,7703, factor 1,2983) es la cota que
  corrige los betas de la Seccion 5.
* **04 panel.** La unidad es ocupacion x trimestre, no persona. Los codigos con pocas
  observaciones no se filtran a priori: se marcan con la bandera `confiable` (retencion >= 0,80 y
  n_obs >= 10, el mismo umbral del notebook, medido **por codigo CNO**) y se reportan dos
  escenarios. El salario horario es de asalariados (`P21 / (PP3E_TOT * 52/12)`), ponderado a nivel
  persona y deflactado con el IPC de la region de esa persona; el centinela 999 de horas y los
  valores > 84 h se excluyen y se cuentan (3.027 celdas en esta corrida).
* **05 estimaciones.** `k = 0` en 2022Q4 (lanzamiento de ChatGPT) y `k = -1` (2022Q3) como base.
  La lectura esta fijada de antemano: un beta ~0 se reporta como hallazgo consistente con la
  literatura, no como falla. El bloque publico/privado usa un auxiliar (tasa de asalariados del
  sector publico por celda, `PP04A`) que se reconstruye sobre **todo** el sustrato parquet: ver la
  advertencia de la seccion 4.
* **06 figuras.** El eje x son percentiles calculados sobre las 583 ocupaciones CIUO-08 de 4 digitos
  con puntaje (`universo_ref`, sin militares), **nunca** sobre las ocupaciones presentes en
  Argentina: calcularlo al reves comprime artificialmente la distribucion argentina. El ano de
  comparacion es 2022 (Brasil en Pizzinelli es PNAD Continua 2022), no 2015.

## 4. Auxiliares y procedencia: con que ondas se construyo cada uno

Cada auxiliar que se reconstruye recorriendo el sustrato deja un `procedencia_<auxiliar>.json` en
el directorio de la etapa, con la lista de ondas, la fuente de esa lista, las filas y el sha256 del
archivo. Sin eso, una diferencia de numeros parece un bug en lugar de un cambio de insumo.

| auxiliar | como elige sus ondas | ondas en la corrida del 13/09/2026 | sensibilidad |
|---|---|---|---|
| `cobertura_por_onda_vid12.csv` (etapa 02) | recorre **todo** `_datos/parquet` (`glob *_individual.parquet`) y agrega la onda ancla 2015_T2 del `.sav`; el filtro de anios lo pone la etapa (`--desde/--hasta`) | 33 ondas: 2015_T2 + 2018_T1..2025_T4 | si el sustrato crece, la tabla crece (usar `--desde 2016` para incluir 2016-2017) |
| `panel_ocupacion_trimestre.parquet` (etapa 04) | **ventana declarada dentro del script** (`ONDA_ORDEN = 2018_T1..2025_T4`) | 32 ondas, 10.251 filas, 389 CNO | no cambia si crece el sustrato |
| `tasa_sector_publico_por_ocupacion.parquet` (etapa 05, insumo de VID-25) | recorre **todo** `_datos/parquet` (`glob` dentro de `construir_flag_publico.py`) | 39 ondas (2016_T2..2025_T4) -> 13.047 filas de celda-onda, contra 10.619 de la ola 1 | **cambia** si el sustrato crece: cambia la tasa media por ocupacion y se reasignan celdas entre publico, privado y sin dato |
| `matriz_CNO_CIUO_probabilidad.csv` y scores (etapas 01/03) | microdatos 2015_T2 y 2022_T2 fijos | 2015_T2 + 2022_T2 | no depende del sustrato |
| `tabla_percentiles_*.csv` y Figura 4 (etapa 06) | matriz validada + 2022_T2 (y 2015_T2 para el contraste) | 2015_T2 + 2022_T2 | no depende del sustrato |

**Advertencia para reproducir dentro de tres meses:** el sustrato parquet crecio durante esta
corrida (VID-37 agrego 2016_T2..2017_T4: paso de 33 a 40 ondas en la copia y de 32 a 39 archivos
individuales en `_datos/parquet`). Los auxiliares que recorren ese directorio cambian con el:

* la tabla de cobertura (etapa 02) solo si se cambia `--desde/--hasta`;
* el flag de sector publico (insumo de la robustez de VID-25) **sin intervencion**, porque
  `construir_flag_publico.py` toma todas las ondas que encuentre. Consecuencia medida en esta
  corrida: de los 9 productos cotejados de VID-24/VID-25, **6 reprodujeron identico** (betas del
  event study, `tabla_capitulo5.csv`, `numeros_clave_vid24.json`, `parrafo_interpretativo.md`) y
  **2 difirieron solo en el bloque publico/privado**, atribuido al cambio de insumo. La etapa 05
  lo clasifica automaticamente: si todos los campos/filas que difieren caen en
  `publico_privado` / `composicion_sector` **y** el flag se reconstruyo con distinta cantidad de
  filas, la diferencia queda como **advertencia documentada** y la etapa termina OK; si algo
  difiere fuera de ese bloque, queda como aviso y la etapa termina PARCIAL.

## 5. Verificacion end-to-end (corrida medida)

Corrida limpia del 13/09/2026 sobre `~/tesis-agentes/copia`, con `run_all.sh`, 8 cores y otros
agentes trabajando en paralelo. Comando y resultado:

```
bash pipeline/run_all.sh        -> 8 etapas OK, 0 FALLO, 0 PARCIAL; codigo de salida 0
                                   total 443 s (7,4 min), 8 cores, otros agentes en paralelo
```

Resultados de la cadena:

| etapa | estado | tiempo | numeros clave |
|---|---|---|---|
| 00 | OK | 36 s | 41/41 controles OK; 40 ondas en la copia, 39 en parquet; crosswalk 394 filas, matriz 2.349; panel de VID-23 10.251 filas / 389 CNO; manifiesto de 73 archivos declarados |
| 01 | OK | 113 s | notebook 57 s, 44 celdas de codigo, 0 errores; **Parte 7: 42/42 OK**; 16 cotejos identicos contra `copia/eph/salidas` y `eph/salidas` (crosswalk 394, crosswalk final 408, matriz 2.349, universo 993, descartados 14, empleo 2015 407, empleo 2022 405, informalidad 3) y 8 figuras que difieren solo en bytes de PDF |
| 02 | OK | 9 s | 33 ondas; 2015_T2 = 99,34 %; 2022_T2 = 95,22 %; 24 deltas contiguos (ancla 2015_T2 excluida): minimo 93,32 %, maximo 96,44 %, max delta 1,58 pp (2020_T4) y 0 casos >= 2 pp; 3 cotejos identicos con la ola 1 |
| 03 | OK | 117 s | semilla 20260913; 24.354 ocupados / 14.881 hogares / 32 aglomerados; 394 codigos (159 confiables), 2.349 celdas; ancho de IC medio 0,1916 (celdas) y 0,2040 (C-AIOE); `lambda_mapping` 0,7703 -> factor 1,2983; **8/8 productos identicos a la ola 1**, incluido el JSON |
| 04 | OK | 11 s | 10.251 filas, 389 ocupaciones, 32 ondas, 5.004 celdas confiables; cobertura media 94,83 %; 3.027 celdas de horas excluidas; 0 ondas con region desconocida; **identico en filas, ocupaciones y agregados a las tres referencias** (VID-23 local, avances/VID-23, data/panel_ocupacion_trimestre), diferencia relativa 0,00e+00 |
| 05 | OK con advertencia documentada | 64 s | panel de entrada: el de la etapa 04 (10.251 filas); `dif_max_within_vs_dummies` 1,28e-13; **6 productos identicos** (betas por variable, `tabla_capitulo5.csv`, `numeros_clave_vid24.json`, parrafo) y **2 diferencias atribuidas al insumo** (bloque publico/privado de `robustez_tabla_compacta.csv` y `numeros_clave_vid25.json`; el flag paso de 10.619 a 13.047 filas) |
| 06 | OK | 53 s | tabla de percentiles 112 filas, comparacion internacional 10 filas, 3.198 filas de curvas, figura PDF 43.351 bytes; Argentina 2022: AIOE 42,45 % bajo p40 / 25,94 % sobre p80 y C-AIOE 41,15 / 25,15, iguales a los documentados (42,5 / 25,9 y 41,1 / 25,2); 8 cotejos identicos |
| 07 | OK | 40 s | **15/15 chequeos de integridad OK** (+2 informativos): crosswalk 394 sin descartados, matriz suma 1 por CNO, cobertura en rango y sin quiebres, IC contiene al punto, atenuacion, contrato de tipos del panel, bandera por codigo = la del crosswalk, within ~ 0, percentiles documentados; **0 archivos que el pipeline lee cambiaron** |

Discrepancias encontradas en el cotejo (las unicas, con su causa): los 2 productos de VID-25 del
punto anterior (cambio de insumo, ver seccion 4) y las figuras PDF (metadatos; el contenido de sus
tablas de origen coteja identico). Nada quedo sin explicar.

Verificaciones del proyecto intacto: la etapa 00 tomo sha256 de 73 archivos declarados (scripts,
crosswalk, matriz, universo, empleo por CIUO, panel de VID-23, IPC, notebook, indice de Pizzinelli)
y la etapa 07 los volvio a hashear: **0 cambiados, 0 desaparecidos**. Los 68 movimientos detectados en
el entorno de los tickets son de otras carpetas (`avances/VID-28`, `avances/VID-31`) y de las
salidas propias de los scripts de VID-17/24/25, que escriben donde siempre escribieron.

## 6. Reglas y decisiones de la capa de pipeline

* **Nada se mueve, se renombra ni se reescribe.** El notebook y los scripts de `scripts/` y
  `avances/` viven donde vivian. El unico aislamiento posible es en memoria (`_aislamiento.py`) y
  falla con un mensaje explicito si el script deja de exponer la constante que hay que redirigir.
* **Todo producto va al directorio de corrida.** Las etapas nunca escriben en `eph/salidas/` ni en
  `data/`.
* **Los cotejos no son por sha cuando el sha no significa nada.** Los CSV escritos en Windows
  vienen con CRLF y BOM: se comparan con el salto de linea normalizado (`comparar_texto`), por
  contenido con clave + columnas numericas (`comparar_tabla`) o campo por campo en los JSON
  (`comparar_json_numerico`), ignorando campos volatiles como `segundos` y `tiempo_total_s`.
  Las figuras PDF cambian de bytes siempre: se informan, no se tratan como problema.
* **Tres niveles de mensaje, para que el que lee no tenga que adivinar:** `NOTA` (contexto),
  `ADVERTENCIA` (diferencia explicada y documentada: no cambia el estado) y `AVISO` (problema:
  deja la etapa en PARCIAL). El FALLO se reserva para lo que impide dar los numeros por validos.
* **Los tiempos que se documentan son medidos**, con `time.perf_counter` para los bloques internos
  y la duracion real de cada subproceso.
* **Todo en espanol**: docstrings, comentarios, nombres de variables y salidas.

## 7. Pitfalls ya pagados (no volver a pisarlos)

* **`pathlib.rglob` no sigue symlinks de directorio** (los de archivo si los ve). La funcion
  `ubicar()` del notebook depende de `rglob`: por eso la copia aislada de la etapa 01 se arma con
  **un symlink por archivo** y la etapa comprueba antes de ejecutar que los cinco archivos
  requeridos aparezcan.
* **Los CSV de la ola 1 pueden venir con CRLF y con BOM**: comparar bytes crudos da "difiere" sin
  que haya ninguna diferencia de datos, y un BOM en el encabezado hace que `df["variable"]` falle
  en silencio con `KeyError`.
* **El mount de OneDrive no ejecuta archivos** (FUSE sin permiso de ejecucion): usar
  `bash pipeline/run_all.sh`. Los `.py` si se corren bien porque los ejecuta el interprete.
* **La bandera `confiable` es por codigo CNO, no por celda**: se define en el crosswalk y el panel
  la hereda. El `n_observaciones` del panel es otra cosa (casos de esa ocupacion en ese trimestre).
  Confundirlas genera un falso positivo grande: 1.068 de 5.004 celdas confiables tienen
  `n_observaciones` de celda < 10, y esta bien que asi sea.
* **La onda ancla 2015_T2 no es parte de la serie continua** de cobertura: la separan 3 anios de
  2018_T1, asi que su delta (-3,77 pp) no es un cambio de clasificador. El delta contiguo se mide
  con `gap_trimestres_vs_onda_previa == 1`.
* **No todas las celdas tienen 2.000 replicas efectivas en el bootstrap**: una celda que no
  aparece en una replica no aporta (`n_rep_cl`: minimo 1.219, mediana 1.990).
* **El sustrato parquet define los insumos**: ver la seccion 4 antes de comparar numeros entre
  corridas hechas con sustratos distintos.

## 9. Corrida con la matriz de dos ondas (VID-68)

Corrida medida del 27/09/2026, con `TESIS_MATRIZ=dos_ondas` y `TESIS_MANIFIESTO_ENTORNO=0`
(la documentacion del parametro esta en la seccion 2):

```
bash pipeline/run_all.sh   -> 4 etapas corridas OK (00, 04, 05, 06) + 07 OK, 0 FALLO, 0 PARCIAL
                              (01/02/03 salteadas por especificacion)
```

| etapa | estado | tiempo | numeros clave |
|---|---|---|---|
| 00 | OK | 55 s | insumos de dos ondas verificados como criticos: crosswalk de 443 codigos, matriz de 3.168 celdas (443 CNO), lista de codigos excluidos; manifiesto de los insumos que el pipeline lee sin cambios |
| 04 | OK | 21 s | **11.111 filas, 436 ocupaciones CNO, 32 ondas, 6.148 celdas confiables**; cobertura 2022_T2 **96,13 %** (una onda: 95,22 %), media de la ventana 95,92 % (una onda: 94,83 %); 1.839 celdas confiables con n de celda < 10; 3 advertencias documentadas (cotejos contra VID-23) |
| 05 | OK | 107 s | panel de entrada el de la etapa 04; `dif_max_within_vs_dummies` ~1e-13; 7 cotejos contra VID-24/VID-25 quedan como **advertencia** (los betas no pueden coincidir con otra matriz) y el parrafo sale identico; 0 post significativos al 5 % |
| 06 | OK | 58 s | Argentina 2022: AIOE **43,0 %** bajo p40 / **24,8 %** sobre p80 y C-AIOE **42,8 / 25,4**, iguales a VID-64; figura PDF 43.982 bytes; el chequeo interno de VID-17 falla por diseno (compara contra los valores de una onda) y la etapa lo reporta como advertencia |
| 07 | OK | 48 s | 13/13 chequeos de integridad OK (+3 informativos); crosswalk 443 con 0 codigos descartados, matriz suma 1 por CNO, cobertura en rango y sin quiebres, bandera por codigo = la del crosswalk (200 codigos), percentiles documentados; **0 insumos cambiados** |

Diff contra el panel de una onda (`~/tesis-agentes/VID-68/comparar_paneles_VID68.py`): de las
10.251 celdas del panel viejo, todas siguen existiendo (10.251 comunes) y aparecen **860 celdas
nuevas**; el C-AIOE de las celdas comunes correlaciona **0,957** entre especificaciones y su
diferencia media ponderada por empleo es **-0,0045**; las variables de resultado (salario, horas,
informalidad, cuentapropismo) son **identicas** (el crosswalk no entra en ellas); los codigos
confiables pasan de **159 a 200** (+41, ninguno perdido); los betas post del event study cambian de
punto pero siguen **sin significancia** (24/24). El universo validado de 443 codigos queda
efectivamente verificado: 0 ocupaciones del panel fuera de el.

Todo lo materializado vive en `~/tesis-agentes/VID-68/` (insumos, scripts, verificacion) y los
artefactos de la entrega en `avances/VID-68/` (ver `RESUMEN.md`). El default del pipeline sigue
siendo la matriz de una onda: la corrida de control sin `TESIS_MATRIZ` reproduce el panel de VID-23
fila por fila (10.251 filas, 389 ocupaciones, 5.004 confiables, diferencia relativa 0,00e+00).

**Actualizacion VID-93 (27/09/2026).** La corrida de arriba es anterior a ese cableado: en ese
momento `run_all.sh` salteaba la etapa 03 y no tenia reemplazo, de modo que la incertidumbre de la
matriz de dos ondas no se medía dentro del pipeline y la etapa 05 corregia los betas con el factor
de la matriz vieja. Hoy `run_all.sh` corre **03bis** (`03bis_bootstrap_dos_ondas.py`, el bootstrap
de VID-68) exactamente en las corridas `dos_ondas` y la etapa 05 lee el factor de atenuacion de esa
matriz (1,287869). La corrida de verificacion de VID-93 vive en `~/tesis-agentes/VID-93/`
(`run_dos_ondas` y `run_una_onda`) y su informe en `avances/VID-93/RESUMEN.md`: la 03bis reproduce
identicos los 7 productos de la entrega de VID-68 con la misma semilla, la 05 usa 1,287869 en la
corrida de dos ondas y 1,305884 en la de una onda, y el default reproduce byte a byte el panel y la
tabla de estimaciones de la corrida anterior (mismos sha256).

## 10. Reproducir la verificacion de esta capa

```bash
cd "/home/lucas/OneDrive/Documentos/Economia UADE/Tesis"
rm -rf ~/tesis-agentes/VID-38/run          # corrida limpia
bash pipeline/run_all.sh 2>&1 | tee ~/tesis-agentes/VID-38/corrida.txt
cat ~/tesis-agentes/VID-38/run/07_chequeos/chequeos_finales.md
```

Cada etapa deja su `reporte.json` (estado, tiempos, numeros clave, productos con filas y sha256,
cotejos contra los productos de la ola 1, advertencias y procedencia de sus auxiliares) y su
`log.txt` completo.
