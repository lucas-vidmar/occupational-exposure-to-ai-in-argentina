# Regional CPI: sources and base

Series used to deflate nominal wages: `ipc_regional.csv`, monthly, 2018-01 to 2025-12, seven regions (six EPH regions plus the national aggregate) × 96 months = **672 rows**.

Columns: `region`, `anio`, `mes`, `ipc_nivel`, `base`, `ipc_variacion_mensual_pct`, `ipc_variacion_interanual_pct`, `fuente`, `estado`. Separator `;`, decimal comma.

`ipc_region_eph.csv` holds the correspondence between CPI region and the EPH `REGION` code.

## 1. What was downloaded and from where

Two independent official INDEC publications, compared figure by figure.

| # | Source | URL (verified, HTTP 200) |
|---|---|---|
| A | INDEC / datos.gob.ar, dataset "Índice de Precios al Consumidor Nacional (IPC). Base diciembre 2016", distribution 145.3 "Nivel General. Base diciembre 2016. Valores mensuales" | `https://infra.datos.gob.ar/catalog/sspm/dataset/145/distribution/145.3/download/indice-precios-al-consumidor-nivel-general-base-diciembre-2016-mensual.csv` |
| B | INDEC, "Índice de precios al consumidor con cobertura nacional. Resultados por región", sheet "Índices aperturas" | `https://www.indec.gob.ar/ftp/cuadros/economia/sh_ipc_aperturas.xls` |

Source B carries the six regional blocks in one sheet (GBA, Pampas, Northwest, Northeast, Cuyo, Patagonia) with the general level and all divisions. Source A is the same CPI published as a long series by region; it already includes the monthly and accumulated variation columns, so it is the least error-prone route and B was used as an independent control.

## 2. Base period

**Single base for the whole period: December 2016 = 100.**

- INDEC declares it in the table header and in the series units.
- There is **no base change inside the 2018-2025 window**: the official series runs continuously from December 2016 on the same base, for the national total and for the six regions.
- December 2016 is the first month of the national series; 2017 months were used to compute the January 2018 variation.

**Do not chain series with different bases.** The previous CPI (IPC-GBA, base April 2008 = 100) is a different index and is not linkable to this one without a splicing coefficient. If INDEC later publishes the CPI on another base, the two series cannot be pasted directly: a link coefficient is required (INDEC documents the procedure in *Metodología INDEC N° 8*).

## 3. Regions and equivalence with the EPH

| CPI region | EPH `REGION` code (verified) |
|---|---|
| National (country aggregate) | — (not an EPH region) |
| GBA | **1** |
| NOA (Northwest) | **40** |
| NEA (Northeast) | **41** |
| CUYO | **42** |
| PAMPAS | **43** |
| PATAGONIA | **44** |

The mapping was **verified, not assumed**: the 31 EPH agglomerates are checked against the official INDEC record design (*"Diseño de Registro y Estructura para las bases preliminares"*, 2019 Q3 and the November 2025 edition after the 2024 redesign), both of which state `REGION N(2): 01 = Gran Buenos Aires, 40 = NOA, 41 = NEA, 42 = Cuyo, 43 = Pampeana, 44 = Patagonia`. Six of six codes match, zero discrepancies.

Cuyo is included on purpose: it exists in both sources (CPI and EPH, `REGION = 42`) and leaving it out would drop 3.7% of the expanded population and a whole region from the comparison.

## 4. Verification performed

1. **Cross-control between the two official sources**, month by month, for the six regions, 2016-12 to 2025-12: **maximum absolute difference = 0.000000**, zero months above 0.01.
2. **EPH `REGION` codes verified** against the official record design and against the 2022 Q2 microdata: the 31 agglomerates fall into six codes whose agglomerate composition matches the official regional assignment exactly.
3. **Boundary figures**: the national general level starts at 100.0 in 2016-12, and the monthly variations of the final file reproduce those of the August 2026 technical report.

## 5. Intended use

Deflate the hourly wage by region for chapter 5. The deflator is `ipc_nivel` of the corresponding EPH region; to compare real values across regions, normalise the index to the same month (for instance 2018-01 = 1) before dividing.
