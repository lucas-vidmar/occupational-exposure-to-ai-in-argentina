# Data

Four groups: third-party **inputs**, **intermediate** products that this project builds, **results** of the crosswalk notebook, and the note about the **microdata** that is not distributed.

```
data/
├── inputs/
│   ├── classifiers/     INDEC CNO-2001 classifier and CNO-01 → ISCO-08 table
│   └── pizzinelli/      AIOE, C-AIOE and theta per ISCO-08 occupation, country curves
├── intermediate/
│   ├── panel/           occupation × quarter panel (four files, two specifications)
│   ├── two_wave_inputs/ two-wave crosswalk (443 codes) and its probability matrix
│   ├── chapter5/        event study and robustness tables
│   ├── ipc/             regional CPI used as deflator
│   └── crosswalk_benchmark/  SOC → ISCO → CNO reference crosswalk, used only as an external contrast
├── results/             30 outputs of the crosswalk notebook
└── microdata/           how to obtain the EPH files (not included)
```

## Reading conventions

Every CSV uses **semicolon as separator and decimal comma**, except `qa_ondas.csv` and `panel_agregado_trimestral.csv`, which use comma with decimal point. Always read codes as text: converting `pp04d_cod` to a number drops the leading zeros and breaks the join (`5001` instead of `05001` belongs to a different major group).

```python
df = pd.read_csv("results/crosswalk_CNO_a_AIOE_validado.csv", sep=";", dtype=str)
df["pp04d_cod"] = df["pp04d_cod"].str.zfill(5)
```

## 1. Inputs

| File | Source | What it is |
|---|---|---|
| `inputs/classifiers/EPHcontinua_CNO2001_reducido_09.pdf` | INDEC | Official CNO-2001 classifier (reduced 2009 version). Basis for validating codes. |
| `inputs/classifiers/CONVERSION_CNO-01_CIUO-08.xls` | INDEC | Official CNO-01 → ISCO-08 correspondence at two digits. Used to reconcile the estimated crosswalk against the official table. |
| `inputs/pizzinelli/AIOE_CAIOE_theta_for_sharing.xlsx` | Pizzinelli et al. (2023) | 590 ISCO-08 occupations with AIOE (exposure), theta (complementarity) and C-AIOE (adjusted index), plus the US sheets in SOC. |
| `inputs/pizzinelli/AI_paper_data_for_Tomas.xlsx` | Shared by the paper's author | Cumulative employment curves of Figure 4 of the original paper. **Academic use, not for redistribution.** |
| `inputs/pizzinelli/pizzinelli_curvas_acumuladas_fig4_normalizado.csv` | Derived from the previous file | Same curves, long format, ready to plot. |

## 2. Intermediate

### Panel (`intermediate/panel/`)

Two specifications of one dataset, with `PROVENANCE.md` (checksums, origin run, limitations) and `VARIABLES.md` (all 33 columns, filters, missing values). The **main** specification is the two-wave one: 11,111 rows, 436 occupations, 32 waves (2018 Q1 to 2025 Q4).

| File | Rows | Occupations | What it is |
|---|---|---|---|
| `panel_ocupacion_trimestre.parquet` | 11,111 | 436 | Main panel (two-wave crosswalk) |
| `panel_ocupacion_trimestre_confiable.parquet` | 6,148 | 200 | Only `confiable == True` |
| `panel_ocupacion_trimestre_una_onda.parquet` | 10,251 | 389 | Robustness: one-wave crosswalk, preserved |
| `panel_ocupacion_trimestre_una_onda_confiable.parquet` | 5,004 | 159 | Only `confiable == True` of the robustness variant |
| `qa_ondas.csv`, `qa_ondas_una_onda.csv` | 32 | - | QA per wave: coverage, cells without each variable, excluded hours, missing columns |
| `panel_agregado_trimestral.csv` | 32 | - | Aggregated quarterly series of the **one-wave** specification; pending regeneration, do not use for the main panel |

### Two-wave inputs (`intermediate/two_wave_inputs/`)

The crosswalk estimated on 2015 Q1 + Q2 (443 validated codes) that feeds the main panel, its probability matrix, the validated universe, the manifest (`procedencia.json`) and the build log. The one-wave crosswalk (394 codes) is in `results/`.

### Chapter 5 (`intermediate/chapter5/`)

| Folder | Files | What it is |
|---|---|---|
| `event_study/` | 8 | `tabla_capitulo5.csv` (12 contrasts × 17 statistics) and the six `betas_*.csv` for employment, nominal and real hourly wages, hours, informality and self-employment |
| `robustness/` | 48 | Pre-trends, placebos (2019 Q1, 2020 Q1), excluding COVID, excluding 2024 Q4, only reliable codes, public vs private sector, employment-weighted, skill × time, and the compact robustness table |

### CPI (`intermediate/ipc/`)

INDEC regional CPI with its sources and base (`NOTA_fuentes_y_base.md`): monthly, six regions, base December 2016 = 100. `ipc_region_eph.csv` is the region mapping used by the panel builder.

### Benchmark (`intermediate/crosswalk_benchmark/`)

`cno_isco_aioe_crosswalk_benchmark.csv`: SOC → ISCO-08 → CNO-2001 reference crosswalk. Used only as an external contrast, not in the estimation.

## 3. Results (`results/`, 30 files)

### Crosswalk and matrix

| File | Rows | Cols | What it is |
|---|---|---|---|
| `crosswalk_CNO_a_AIOE_validado.csv` | 394 | 15 | **The crosswalk.** One row per CNO-2001 code with AIOE, theta and C-AIOE averaged by probability, plus `n_obs`, `poblacion`, `retencion` and the `confiable` flag. |
| `matriz_CNO_CIUO_probabilidad.csv` | 2,349 | 7 | **Validated long matrix**: one row per CNO-ISCO pair with its probability and the destination cell scores. Basis of the fractional allocation. |
| `codigos_descartados.csv` | 14 | 13 | The 14 codes that failed validation against the official classifier, with the reason. They must not appear in any analysis. |
| `universo_cno2001.csv` | 993 | 1 | Every CNO-2001 code in the classifier, including those absent from the sample. |

Known trap: an earlier file, `crosswalk_CNO_a_AIOE_final.csv`, was the same crosswalk **with the 14 discarded codes included** (408 rows instead of 394). It is not part of this repository. The valid version is always `_validado`.

### Employment allocated to ISCO-08 cells

| File | Rows | Cols | What it is |
|---|---|---|---|
| `empleo_por_ciuo08_argentina_2022.csv` | 405 | 6 | **Basis of the international comparison.** Argentine employment allocated over ISCO-08 cells, with AIOE, theta, C-AIOE and each cell's share. |
| `empleo_por_ciuo08_argentina_2015.csv` | 407 | 6 | Same, for the crosswalk's estimation wave. Do not use it to compare with other countries: the comparison year is 2022. |
| `informalidad_por_tramo_exposicion_2022.csv` | 3 | 5 | Informality rate among wage earners (`PP07H`) by exposure band: below p40, middle, above p80, for AIOE and C-AIOE. |

### Percentiles and curves

| File | Rows | Cols | What it is |
|---|---|---|---|
| `tabla_percentiles_comparacion_internacional.csv` | 10 | 10 | Argentina against the contrast countries: share of employment below p40 and above p80, for AIOE and C-AIOE. |
| `tabla_percentiles_argentina.csv` | 112 | 10 | Same cuts for the Argentine variants (year, sample, index, metric). |
| `tabla_percentiles_curvas_completas.csv` | 3,198 | 5 | The full cumulative curve by year, sample and index. Source of Figure 1 of chapter 4. |

### Uncertainty (bootstrap)

| File | Rows | Cols | What it is |
|---|---|---|---|
| `bootstrap_matriz_CNO_CIUO_IC.csv` | 2,349 | 24 | Cluster bootstrap confidence intervals for each probability of the matrix. |
| `bootstrap_caioe_IC_por_CNO.csv` | 394 | 29 | Intervals for AIOE and C-AIOE of each CNO code. |
| `bootstrap_atenuacion_VID13.csv` | 15 | 3 | Components of the attenuation factor from measurement error (`lambda_total` = 0.7658; factor 1.3059). |
| `bootstrap_shares_distribucion_IC.csv` | 16 | 10 | Intervals for the lower- and upper-tail shares. |
| `bootstrap_split_half.csv` | 200 | 7 | Stability when splitting the sample in halves. |
| `bootstrap_anchos_IC_por_rutina.csv` | 3 | 6 | Mean and maximum interval width by routine type. |
| `bootstrap_resumen_VID13.json`, `bootstrap_log_VID13.txt` | - | - | Numeric summary and run log. |

### Coverage and microdata manifest

| File | Rows | Cols | What it is |
|---|---|---|---|
| `cobertura_por_onda_vid12.csv` | 33 | 36 | Per wave: employed, crosswalk coverage, questionnaire changes. |
| `cobertura_por_onda_vid12_codigos.csv` | 15,650 | 7 | Per wave and CNO code: employment, class, whether it is in the matrix, whether it is reliable. |
| `cobertura_por_onda_vid12_columnas.csv` | 33 | 6 | Critical columns present and missing per wave. |
| `ondas_descargadas.csv` | 40 | 15 | Microdata manifest: INDEC URL, bytes, sha256, rows and columns per wave. |

### Figures

Four figures in PNG and PDF (`fig_caioe_calificacion`, `fig_curva_acumulada_caioe`, `fig_pizzinelli_fig4_aioe_caioe`, `fig_cobertura_por_onda_vid12`). The figures that appear in the manuscript are regenerated by `code/figures/generar_figuras.py`.

## 4. Microdata

See `microdata/README.md`. The EPH files are not in this repository.
