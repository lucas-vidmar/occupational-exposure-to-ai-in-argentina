# Variable dictionary: occupation × quarter panel

Panel of the study on occupational exposure to AI in Argentina (C-AIOE of Pizzinelli et al., 2023) built from the Permanent Household Survey (EPH). **One row per occupation (CNO-2001) × quarter.**

| Item | Value |
|---|---|
| Main specification | **Two waves** (2015 Q1 + Q2, validated universe of 443 CNO codes) |
| Main file | `panel_ocupacion_trimestre.parquet` |
| Robustness (one-wave specification, preserved) | `panel_ocupacion_trimestre_una_onda.parquet` (10,251 rows, 389 CNO, sha `8dd2dda3f9ced692…`) |
| Rows | 11,111 |
| Waves | 32 (2018 Q1 to 2025 Q4, no gaps) |
| Distinct CNO occupations | 436 (200 with `confiable == True`) |
| Average coverage of occupied employment | 95.92% (min. 94.52% in 2021 Q1; max. 97.15% in 2023 Q2) |
| Employment in `confiable == True` codes | 91.43% |
| Period | `onda` as `YYYY_Tn`; `anio` 2018-2025; `trimestre` 1-4 |
| Provenance, checksums and status of each file | `PROVENANCE.md`, same folder |

Reproduction never writes into `data/`: the build leaves its products in a run directory and the copy published here is verified byte by byte against it (see `PROVENANCE.md`).

---

## 1. Unit of analysis: CNO-2001, not ISCO-08

The panel uses the **five-digit CNO-2001** code, the one the EPH observes directly (`PP04D_COD`), for three reasons:

1. **Outcomes are observed, not allocated.** Mapping employment to ISCO-08 cells distributes it fractionally across destinations using the probability matrix. That allocation is unavoidable to compare employment *distributions* across countries, but for a panel with wages, hours, informality and self-employment it would force those outcomes onto cells the survey never measured. In CNO each cell is real people with their own income and hours.
2. **Exposure is already measured at CNO level.** The validated crosswalk carries `aioe_final`, `theta_final` and `c_aioe_final`: exactly the probability-weighted average over each code's ISCO-08 destinations. The score is not recomputed, so there is no second way of allocating it. The known cost is that a score per CNO erases within-code variance (about 23% of the total): that attenuates the coefficient rather than biasing its sign.
3. **The event study needs a code the survey measures.** The ISCO-08 version is reserved for the international comparison.

## 2. Column contract

Types are verified before writing the parquet. `onda`, `ocupacion_cod` and `cno_descripcion` are text; `confiable` and the `flag_*` are boolean; `anio`/`trimestre` and the `n_*` counts are integers; the rest are floats.

| Column | Type | Definition |
|---|---|---|
| `onda` | str | EPH wave, `YYYY_Tn` (e.g. `2022_T2`). 32 values. |
| `anio` | Int64 | Wave year (from `ANO4`). |
| `trimestre` | Int64 | Quarter 1-4 (from `TRIMESTRE`). |
| `ocupacion_cod` | str(5) | CNO-2001 code, five characters with leading zeros (from `PP04D_COD`, `.astype(str).str.zfill(5)`). |
| `c_aioe` | float | C-AIOE: AIOE adjusted by complementarity `theta` (from `c_aioe_final`). Scale of the original paper (AIOE 0-10). |
| `aioe` | float | Raw AIOE from O*NET / Felten et al. for that occupation (`aioe_final`). |
| `theta` | float | Pizzinelli's complementarity `theta` (`theta_final`). |
| `confiable` | bool | Flag inherited from the crosswalk: `n_obs >= 10` **and** index retention `>= 0.80`, estimated on the two 2015 waves (Q1 + Q2) used for the two-wave crosswalk. Yields 200 codes (against 159 in the one-wave crosswalk). |
| `n_observaciones` | float | Number of **employed** people in that occupation in that wave (unweighted). Stored as float by contract. |
| `empleo_ponderado` | float | Employment of the occupation in the wave: sum of `PONDERA` over the employed. Expanded persons. |
| `ln_empleo` | float | `log(empleo_ponderado)`. Never null. |
| `salario_horario_nominal` | float | Hourly earnings of the **main occupation of wage earners**, current pesos: weighted mean of `P21 / (PP3E_TOT × 52/12)`. See §3. |
| `salario_horario_real` | float | Same, deflated by the INDEC **regional CPI** of each person's region and quarter (base **December 2016 = 100**). See §5. |
| `horas_semanales_promedio` | float | Weighted average weekly hours of the main occupation (`PP3E_TOT`) over all employed with valid hours. See §4. |
| `tasa_informalidad` | float | Share (0-1) of wage earners without pension contributions: weighted `PP07H == 2` over wage earners with `PP07H ∈ {1,2}`. See §4. |
| `tasa_cuentapropismo` | float | Share (0-1) of self-employed (`CAT_OCUP == 2`) over employed with `CAT_OCUP ∈ {1,2,3,4}`. |

### Diagnostic columns (also versioned)

| Column | Type | Definition |
|---|---|---|
| `deflactor_ipc_region` | float | Weighted average of the quarterly regional index divided by 100. `salario_horario_real = salario_horario_nominal / deflactor_ipc_region` in every cell, so the panel can be rebased to another year. |
| `empleo_ponderado_asalariados` | float | Sum of `PONDERA` over wage earners (`CAT_OCUP == 3`) in the cell. Natural denominator of `tasa_informalidad`. |
| `n_asalariados`, `n_con_salario`, `n_con_horas`, `n_con_informalidad`, `n_con_cuentapropismo` | Int64 | Valid persons behind each variable; allows weighting robustness by sample size and spotting cells with 1-2 cases. |
| `retencion` | float | Average index retention in the crosswalk estimation. |
| `calificacion` | Int64 | Skill level 1-4 of the CNO code according to the official classifier (1 professional, 2 technical, 3 operational, 4 unskilled). |
| `cno_descripcion` | str | Official description of the CNO code (for tables and figures). |
| `edad_promedio`, `share_mujeres` | float | Weighted mean age and share of women in the cell: composition controls, not outcomes. |
| `flag_salario`, `flag_salario_real`, `flag_horas`, `flag_informalidad`, `flag_cuentapropismo` | bool | `True` if the variable has a value; `False` marks a registered missing. Nothing is imputed. |

## 3. Hourly wage

`salario_horario = P21 / (PP3E_TOT × 52/12)`, with `52/12 = 4.3333` weeks per month.

- Computed at the **person** level and only then averaged by occupation (weighting by `PONDERA`), so regional and hours composition do not contaminate the cell average.
- `P21` is monthly income of the main occupation; `P21 <= 0`, non-response codes (`-9`) and `0` are excluded.
- Universe: **wage earners** (`CAT_OCUP == 3`). The self-employed have mixed income (labour plus capital) and their hours are not comparable; use `n_con_salario` to see how many cases support each cell.
- Values are self-reported and not corrected for under-reporting: level comparisons across occupations are those of the EPH, and the panel is meant for variation over time.

## 4. Hours, informality and self-employment

- **Hours** (`PP3E_TOT`, main occupation): valid `0 < hours <= 84`. The EPH sentinel `999` ("does not know / no answer") and values `> 84` (more than 12 hours a day, seven days a week) are excluded. In total **3,085** person-wave observations were dropped across the 32 waves (max. 136 in one wave, min. 28). The count per wave is in `qa_ondas.csv` (`horas_excluidas_999_o_mayores_84`, `empleo_excluido_por_horas`). Nothing is imputed: the cell stays null if no valid case remains (`flag_horas == False`, 150 cells).
- **Informality**: official proxy (`PP07H`) over wage earners (`CAT_OCUP == 3`) with `PP07H ∈ {1,2}`; informal is `PP07H == 2` (no pension contribution). `PP07H == 0` means not applicable and is dropped. **2,941 cells** have no value because the occupation has no wage earner with the question answered (`flag_informalidad`).
- **Self-employment**: `CAT_OCUP == 2` over employed with `CAT_OCUP ∈ {1,2,3,4}` (1 employer, 2 self-employed, 3 wage earner, 4 unpaid family worker). No missing values.

All rates are `PONDERA`-weighted proportions (0-1), **never** a simple average of panel cells: aggregating the panel to the quarter requires reweighting by `empleo_ponderado` (self-employment) or `empleo_ponderado_asalariados` (wages and informality), as `panel_agregado_trimestral.csv` does.

## 5. Deflator: regional CPI, not national

| Item | Value |
|---|---|
| Source | INDEC regional CPI (`ipc_regional.csv` in `data/intermediate/ipc/`) |
| Base | **December 2016 = 100** |
| Coverage | 2018-01 to 2025-12, 6 regions, monthly |
| Transformation | simple average of the three months of the quarter, divided by 100 |

**EPH region → CPI region** (`REGION` column of the EPH):

| `REGION` | CPI region | Agglomerates |
|---|---|---|
| 1 | GBA | 32 (CABA), 33 (Greater Buenos Aires) |
| 40 | NOA | 18, 19, 22, 23, 25, 29 |
| 41 | NEA | 7, 8, 12, 15 |
| 42 | CUYO | 10, 26, 27 |
| 43 | PAMPAS | 2, 3, 4, 5, 6, 13, 14, 30, 34, 36, 38 |
| 44 | PATAGONIA | 9, 17, 20, 31, 91, 93 |

The mapping was verified against the weighted `REGION × AGLOMERADO` crosstab of the EPH itself (the six regions partition the 31 agglomerates with no overlap and no orphan), identifying each agglomerate through the microdata labels.

`salario_horario_real` is expressed in **December 2016 pesos**. To rebase to another period `t`, divide by `deflactor_ipc_region(t)` of the chosen cell. The deflator is applied person by person, before averaging, so each cell is already corrected by the regional composition of that occupation. No national CPI enters anywhere.

## 6. Filters and rules

1. `ESTADO == 1` (**employed**) before computing any total or share.
2. Every aggregate weighted by `PONDERA`.
3. Only CNO codes present in the validated crosswalk are kept (443 codes in the two-wave matrix). Codes observed in the EPH but absent from the crosswalk are dropped and **not imputed**; that is exactly the coverage loss reported per wave in `qa_ondas.csv` (mean 95.92%, never below 94.52%).
4. No imputation anywhere. Missing = `NaN` + `flag_*` in `False` + a record in `qa_ondas.csv`.
5. Codes are always read with `dtype=str` and `.zfill(5)`; project CSVs use `;` with decimal comma.

## 7. Registered missing values (not imputed)

| Variable | Null cells (of 11,111) | Reason |
|---|---|---|
| `salario_horario_nominal` / `salario_horario_real` / `deflactor_ipc_region` | 3,351 | No wage earner with valid income and hours in that wave (typical for pure self-employment and codes with 1-2 cases). |
| `tasa_informalidad` | 2,941 | No wage earners with `PP07H` answered in the cell. |
| `horas_semanales_promedio` | 150 | Every case in the cell had invalid `PP3E_TOT` (999 or > 84). |
| `calificacion` / `cno_descripcion` | 860 | The 47 CNO codes that the two-wave matrix adds have no skill level or description in the official classifier used by the script. See §8. |
| `tasa_cuentapropismo` | 0 | Always computable. |
| `ln_empleo`, `empleo_ponderado`, `n_observaciones` | 0 | Always computable. |

EPH columns used: `PP04D_COD`, `PONDERA`, `ESTADO`, `CAT_OCUP`, `PP3E_TOT`, `P21`, `PP07H`, `REGION`, `CH04`, `CH06`, `ANO4`, `TRIMESTRE`. All twelve are present in the **32 waves** (2018 Q1 to 2025 Q4) with the same definition. The individual file grows from 177 to **235 columns in 2023 Q4** (not 2024 Q4): 62 new questionnaire variables appear and 4 disappear. **None of the twelve columns used by the panel changes name, definition or category in that break**, so the panel is comparable across 2018-2025; what does change in 2023 Q4 is the income and underemployment questionnaire, which matters for interpretation and does not affect these columns. `qa_ondas.csv` reports `cols_faltantes`, empty in all 32 waves.

Note on the separator: `qa_ondas.csv` uses comma with decimal point, unlike the other project CSVs, which use `;` with decimal comma.

## 8. Warnings

- **Main specification is the two-wave matrix.** Every count in this document refers to the two-wave panel (11,111 rows, 436 CNO, 200 reliable). The one-wave variant (2015 Q2) is preserved as `panel_ocupacion_trimestre_una_onda.parquet`: its counts are 10,251 / 389 / 159 and are not the ones in these tables.
- **Do not filter by `confiable` up front.** The main panel is the complete one (436 CNO) and the robustness check is `confiable == True` (200 CNO, 91.43% of employment). The filtered version is `panel_ocupacion_trimestre_confiable.parquet` (6,148 rows); the flag is kept in the main file so the analyst can choose. The 236 non-reliable occupations are small codes (3,135 cells with `n_observaciones < 5`, out of 4,112 in the whole panel) accounting for 8.57% of weighted employment: weight every panel regression by `empleo_ponderado`, do not count cells.
- **`calificacion` and `cno_descripcion` have 860 null cells** (7.74% of cells; 1.15% of weighted employment). They belong to the 47 CNO codes the two-wave matrix adds, absent from the official classifier used by the script. **18 of those cells are inside the `_confiable` file**, so filtering by `confiable` does not solve it: if `calificacion` enters as a control, those `NaN` must be handled explicitly.
- **Classifier breaks to test before interpreting coefficients:** CNO-2018/SiCI (candidate 2018-2019) and the EPH redesign in **2024 Q4**. Crosswalk coverage moves between 94.5% and 97.2% without an abrupt drop, but that does not rule out a classifier change in the tail of rare codes.
- **Attenuation from measurement error** is around 23% of the variance lost when going from ISCO-08 to CNO. A null coefficient can be read as "no effect" only after that adjustment.
- Technical exposure ex ante is not observed impact. Nothing in this panel measures causality on its own.
- `n_observaciones == 1` in 1,611 cells; impose a minimum number of cases or weight by `empleo_ponderado`, never a simple average across cells.

## 9. Files

| File | Content |
|---|---|
| `panel_ocupacion_trimestre.parquet` | **Main panel (two-wave specification)**: 11,111 rows × 33 columns, 436 CNO. |
| `panel_ocupacion_trimestre_confiable.parquet` | Only `confiable == True` of the main panel (6,148 rows, 200 CNO). |
| `panel_ocupacion_trimestre_una_onda.parquet` | **Preserved robustness variant** (one-wave matrix): 10,251 rows, 389 CNO. |
| `panel_ocupacion_trimestre_una_onda_confiable.parquet` | Only `confiable == True` of the one-wave variant (5,004 rows, 159 CNO). |
| `qa_ondas.csv` | QA per wave of the main panel: occupations, crosswalk coverage, share of reliable employment, cells without each variable, excluded hours, regions, missing columns. |
| `qa_ondas_una_onda.csv` | QA per wave of the robustness variant. |
| `PROVENANCE.md` | sha256 of each file, origin run, which specification is main and which is robustness, known limitations. |
| `panel_agregado_trimestral.csv` | Aggregated quarterly series of the **one-wave** specification (13/09), pending regeneration. It is not produced by the panel script; do not use it to report the main panel. |
