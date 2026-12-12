# Code

Two entry points: the pipeline (8 stages, one command) and the notebook that builds the crosswalk.

```
code/
├── pipeline/          8 numbered stages + shared modules + its own reference manual
├── notebook/          cruce_CNO_CIUO08_v3.ipynb: builds and validates the crosswalk
├── helper_scripts/    the scripts the pipeline invokes, as they were run
├── figures/           figure builders for the manuscript
├── paper_source/      LaTeX source of the manuscript
├── scripts/           EPH microdata downloader
├── requirements.txt
└── replicate.sh
```

Identifiers, comments and the pipeline's inner reference manual (`pipeline/README.md`) are in Spanish, following the project's convention: the data columns, the codes and the source documents are in Spanish, and mixing languages inside one artefact reads worse than keeping them consistent.

## The pipeline

| Stage | What it does |
|---|---|
| 00 | Verifies inputs: interpreter, libraries, microdata, crosswalk, panel |
| 01 | Runs the crosswalk notebook in an isolated copy and collects its products |
| 02 | Temporal stability of the CNO classifier across waves |
| 03 | Bootstrap of the crosswalk probabilities (one-wave matrix) |
| 03bis | Bootstrap on the two-wave matrix (443 codes) |
| 04 | Builds the occupation × quarter panel |
| 05 | Event study and robustness of chapter 5 |
| 06 | International comparison and figures |
| 07 | Final integrity checks |

Each stage writes its report and products to `$TESIS_RUN/<stage>/`, never to the data. `run_all.sh` runs them in order and stops on failure.

## Running it

```bash
cd code
pip install -r requirements.txt

bash replicate.sh --dry-run        # list the eight stages
bash replicate.sh --etapa 05       # one stage
bash replicate.sh                  # everything
bash replicate.sh --sin-pesadas    # skip the stages that need microdata
```

Environment variables, all optional:

| Variable | Meaning | Default |
|---|---|---|
| `TESIS_PYTHON` | interpreter | `python3` on `PATH` |
| `TESIS_ENTREGA_TRABAJO` | where the mirror is built | `~/replication_run` |
| `TESIS_RAIZ` | local substrate read by some stages | `$WORK/sustrato` |
| `TESIS_RUN` | where products go | `$WORK/_runs` |
| `TESIS_MATRIZ` | `una_onda` or `dos_ondas` | `una_onda` |

## What runs with the data in this repository

Stage 05 needs only the panel, which is included. Stages 01 to 04 estimate the crosswalk and the panel from the EPH microdata, so they need those files first (`scripts/download_eph.py`, see `../data/microdata/README.md`).

## Verified on 11 December 2026

- The eight stages list without error under `--dry-run`; stage 00 finds every input this repository ships (classifiers, indices) and reports as missing only the EPH microdata.
- Stage 05 runs in about 65 s on the included data and regenerates `data/intermediate/chapter5/event_study/tabla_capitulo5.csv` **byte for byte identical** to the published one (sha256 `5b0ed0b0…`), with `cotejos_identicos: 1` and `cotejos_que_difieren: 0`.
- None of the 87 files under checksum control in `data/` changes during that run.
- All 72 Python files compile; the notebook validates against nbformat 4.5.

## Helper scripts

`helper_scripts/` holds the per-work-unit scripts the pipeline calls, grouped in folders named after the original ticket that produced them (VID-12, 13, 17, 23, 24, 25, 36, 64, 68). Each folder corresponds to the stage that uses it:

| Folder | Used by | What it produces |
|---|---|---|
| `VID-12` | 02 | Crosswalk coverage by wave |
| `VID-13` | 03 | Bootstrap of the one-wave crosswalk |
| `VID-17` | 06 | International comparison, Figure 4 of the original paper |
| `VID-23` | 04 | The panel builder |
| `VID-24` | 05 | Event study estimates |
| `VID-25` | 05 | Robustness: pre-trends, placebos, subsamples |
| `VID-36`, `VID-64` | 03bis, 04 | Two-wave crosswalk construction and validation |
| `VID-68` | 03bis | Two-wave bootstrap and panel comparison |

## Notebook

`notebook/cruce_CNO_CIUO08_v3.ipynb` (91 cells, 44 with stored output) builds the probability matrix CNO-2001 → ISCO-08 from the dual-coded 2015 waves, validates codes against the official classifier, and computes AIOE and C-AIOE per code. It looks for its inputs by name in any subfolder of the project root, so `replicate.sh` only needs to place them.

## Figures and paper source

`figures/generar_figuras.py` rebuilds the five manuscript figures (PNG at 300 dpi plus vector PDF). `paper_source/` holds the LaTeX source; see its README.
