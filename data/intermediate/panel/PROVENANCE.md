# Provenance of the occupation × quarter panel

This folder contains **two specifications of the same panel**, and every file declares which one it belongs to. Reading them without distinguishing the two reproduces the common mistake of reporting the robustness specification as the main one.

## 1. Which specification is the main one

| Role | Specification | CNO-2001 → ISCO-08 matrix | Files |
|---|---|---|---|
| **Main** | **Two waves** (2015 Q1 + Q2, validated universe of 443 CNO codes) | `data/intermediate/two_wave_inputs/crosswalk_CNO_a_AIOE_validado.csv` (sha `2bab6d726ff93e70…`) | `panel_ocupacion_trimestre.parquet`, `panel_ocupacion_trimestre_confiable.parquet` |
| Robustness | One wave (2015 Q2) | One-wave crosswalk, 394 codes (`data/results/crosswalk_CNO_a_AIOE_validado.csv`) | `panel_ocupacion_trimestre_una_onda.parquet`, `panel_ocupacion_trimestre_una_onda_confiable.parquet` |

## 2. Checksums of the published files

Computed on the files in this folder; re-run `sha256sum *` to verify.

| File | Rows | CNO codes | sha256 | Origin |
|---|---|---|---|---|
| `panel_ocupacion_trimestre.parquet` | 11,111 | 436 | `73e86cf8c8e8edcc37bb6b6ced16c678a25e98c4ac3fce58f70192c0520c6f73` | two-wave run |
| `panel_ocupacion_trimestre_confiable.parquet` | 6,148 | 200 | `ec49190d6d715119e6f7b5c3a912e846257d3231aaa0590f78291bbd3f76db1b` | two-wave run |
| `panel_ocupacion_trimestre_una_onda.parquet` | 10,251 | 389 | `8dd2dda3f9ced69292512ff47683a5f5eb5943d1b9b4457e4e868a82fa212118` | one-wave run, preserved as-is |
| `panel_ocupacion_trimestre_una_onda_confiable.parquet` | 5,004 | 159 | `f709cbc83fa66a12090fe6797b7f4f177275d38b7f953e6a70b8e6fb085f58f9` | one-wave run, preserved as-is |
| `qa_ondas.csv` | 32 | - | `916f16e1b609ca491ca3e24bd465209de9472f6066937b42d2fa124635c00507` | two-wave run |
| `qa_ondas_una_onda.csv` | 32 | - | `0d57dbbf2d77a33021da11478ff4ee42116d9bc18fbaf9dc9e9ec725b1a0806a` | one-wave run, preserved as-is |

The published files are **copies**, not reconstructions: their checksums match the run that produced them byte by byte. The build itself never writes into `data/`; products go to a run directory and are copied here.

## 3. How the main panel was built

| Item | Value |
|---|---|
| Stage | 04 of the pipeline (`code/pipeline/04_panel.py`, which runs `code/helper_scripts/VID-23/script_panel.py`) |
| Input crosswalk | Two-wave matrix, 443 codes, 200 reliable (`data/intermediate/two_wave_inputs/`) |
| Window | 2018 Q1 to 2025 Q4, 32 waves, no gaps |
| Type contract | verified in the run and re-verified on the published file |
| Duration / return code | 9.1 s / 0 |

## 4. Why the one-wave specification is preserved

The chapter 5 artifacts were computed with the one-wave panel. To keep the exact input behind those numbers recoverable, that file is kept with its original checksum intact and the `_una_onda` suffix declaring its specification. It is not deleted and not overwritten.

## 5. Known limitation: skill metadata

The two-wave matrix adds **47 CNO codes** (436 vs 389). Those codes have **no `calificacion` or `cno_descripcion`** in the official classifier used by the script, so they are `NaN` in 860 cells of the main panel. Some of them are `confiable == True`: there are **18 cells with null metadata inside `panel_ocupacion_trimestre_confiable.parquet`**.

Consequence: `calificacion` is not usable as a control without handling those `NaN` (860 cells = 7.74% of cells; 1.15% of weighted employment). It is a metadata coverage issue of the two-wave crosswalk, not a problem in the outcome data.

## 6. Type contract (re-verified on the published file)

`onda` str; `anio`/`trimestre` Int64; `ocupacion_cod` str of exactly 5 characters with leading zeros; `confiable` bool; `cno_descripcion` str; `n_asalariados`/`n_con_salario`/`n_con_horas`/`n_con_informalidad`/`n_con_cuentapropismo`/`calificacion` Int64; `flag_*` bool; the rest float64.

## 7. Two commands to verify

```bash
cd data/intermediate/panel
sha256sum panel_ocupacion_trimestre.parquet panel_ocupacion_trimestre_una_onda.parquet

python -c "
import pandas as pd
d = pd.read_parquet('panel_ocupacion_trimestre.parquet')
print(len(d), d.ocupacion_cod.nunique(), d.onda.nunique(), d.confiable.sum())
print(d.dtypes.astype(str).to_dict())
"
```

Expected: main sha `73e86cf8c8e8edcc…`, one-wave sha `8dd2dda3f9ced692…`, and `11111 436 32 6148` with the type contract intact.
