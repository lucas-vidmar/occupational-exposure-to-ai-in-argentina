# Occupational exposure to artificial intelligence in Argentina

**An extension of Pizzinelli et al. (2023) with time series**

Lucas Tomás Vidmar · Tomás Donato D'Acciavo · 2026

---

## Abstract

This study measures occupational exposure to artificial intelligence (AI) in Argentina and examines whether exposure was associated with differential labor market trajectories after the spread of generative AI. From the two 2015 waves of Argentina's Permanent Household Survey (EPH) with dual occupational coding, a probabilistic crosswalk between CNO-2001 and ISCO-08 (443 validated codes) is estimated to map the AIOE and C-AIOE indices from Pizzinelli et al. (2023). In 2022, 42.8% of Argentine employment lies below the 40th percentile of C-AIOE and 25.4% above the 80th; Argentina sits between the United States and Brazil. Across a quarterly panel of 436 occupations (2016 Q2-2025 Q4), an event study finds no statistically significant shifts in employment, wages, hours, informality, or self-employment. After adjusting for measurement error, relative employment effects above 22.8% are ruled out.

**Keywords:** artificial intelligence; occupational exposure; Argentine labor market; Permanent Household Survey; event study.

**Interactive brief (EN / ES):** [lucas-vidmar.github.io/occupational-exposure-to-ai-in-argentina](https://lucas-vidmar.github.io/occupational-exposure-to-ai-in-argentina/)

**Paper:** [`paper/occupational_exposure_ai_argentina_2026_en.pdf`](paper/occupational_exposure_ai_argentina_2026_en.pdf) (English) · [`paper/occupational_exposure_ai_argentina_2026.pdf`](paper/occupational_exposure_ai_argentina_2026.pdf) (Spanish).

## What this repository contains

| Path | Content |
|---|---|
| `paper/` | The manuscript (34 pp.) |
| `data/inputs/` | Third-party inputs: INDEC occupational classifiers and the AIOE / C-AIOE / theta indices with their country curves |
| `data/intermediate/` | The crosswalk, the occupation × quarter panel and the chapter 5 estimation tables, each with its provenance |
| `data/results/` | 30 outputs of the crosswalk notebook: validated crosswalk, probability matrix, employment allocated to ISCO-08 cells, bootstrap intervals, coverage by wave, percentiles |
| `data/microdata/` | Note on how to obtain the EPH microdata (not distributed here) |
| `code/pipeline/` | Eight-stage reproducible pipeline: inputs check, crosswalk, temporal stability, bootstrap, panel, estimations, figures, integrity checks |
| `code/notebook/` | Notebook that builds and validates the CNO-2001 → ISCO-08 crosswalk |
| `code/helper_scripts/` | The scripts the pipeline invokes, as they were run |
| `code/figures/`, `code/paper_source/` | Figure builders and the LaTeX source of the manuscript |

Full documentation: [`data/README.md`](data/README.md) for every dataset and file, [`code/README.md`](code/README.md) for how to reproduce.

## Data sources

- **Microdata:** Permanent Household Survey (EPH), INDEC. Not redistributed: 2 GB of public files. `code/scripts/download_eph.py` fetches and verifies them; the manifest with the official URLs and the sha256 of each wave is `data/results/ondas_descargadas.csv`.
- **Occupational exposure indices:** Pizzinelli, C., Panton, A., Tavares, M. M., Fairey, G., and Shibata, I. (2023). *Labor Market Exposure to AI: Cross-country Differences and Distributional Implications.* IMF Working Paper WP/23/216. AIOE, C-AIOE and theta per ISCO-08 occupation.
- **Classifiers:** INDEC CNO-2001 (reduced version, 2009) and the official CNO-01 → ISCO-08 correspondence table.

## Replicating

```bash
cd code
pip install -r requirements.txt

bash replicate.sh --dry-run      # list the eight stages without running them
bash replicate.sh --etapa 05     # event study on the included panel
bash replicate.sh                # everything (requires the EPH microdata)
```

`replicate.sh` builds the working tree the scripts expect, links the data, and writes every product to a separate run directory: the published data is never modified. Stage 05 runs end to end on the data included here and regenerates the chapter 5 table byte for byte. Stages 01 to 04 estimate the crosswalk and the panel from the microdata, so they need the EPH files first.

Verified on 11 and 12 December 2026: the eight stages list without error, the 70 Python files compile, the notebook validates against nbformat 4.5, and stage 05 reproduces `tabla_capitulo5.csv` with an identical sha256 (`5b0ed0b0…`) without touching any data file under checksum control.

## Method in one paragraph

The CNO-2001 (the code the EPH observes) is not the ISCO-08 used by international exposure indices, and the correspondence is not one to one. The 2015 waves of the EPH carry both codings, so the crosswalk is estimated as a probability matrix over 443 validated CNO codes rather than a deterministic mapping. Exposure is obtained as a probability-weighted average over each code's ISCO-08 destinations, employment is allocated fractionally across ISCO-08 cells for the cross-country comparison, and the panel keeps the CNO unit so that wages, hours, informality and self-employment are observed rather than allocated. Scores per code erase within-code variance, which attenuates the estimates; the factor is quantified and reported.

## Citation

```bibtex
@unpublished{vidmar2026exposure,
  title  = {Occupational exposure to artificial intelligence in Argentina:
            an extension of Pizzinelli et al. (2023) with time series},
  author = {Vidmar, Lucas Tom{\'a}s and D'Acciavo, Tom{\'a}s Donato},
  year   = {2026},
  note   = {Working paper. Data and code:
            https://github.com/lucas-vidmar/occupational-exposure-to-ai-in-argentina}
}
```

See `CITATION.cff` for the machine-readable record.

## License

Code under MIT. Derived data (crosswalk, index applied to Argentina, panel, estimates) under MIT as well. Third-party inputs keep their own terms: the EPH is INDEC's, and `data/inputs/pizzinelli/AI_paper_data_for_Tomas.xlsx` is shared by the paper's author for academic use and is not to be redistributed. Details in [`LICENSE`](LICENSE).

## Scope

The indices measure technical exposure ex ante, not adoption and not observed impact. A high share of employment in the upper tail is not a forecast of job destruction, and a null result in the panel is not evidence that AI does not affect employment: it is the minimum effect size the design rules out.
