# EPH microdata: obtain them, they are not distributed

## What is missing here

The raw microdata of Argentina's Permanent Household Survey (INDEC): **2.0 GB in 40 wave folders** (`2015_T2` and `2016_T2` through `2025_T4`), each with the individual and household files.

They are excluded for two reasons: they weigh two gigabytes, and they are public files that should be fetched from the source rather than redistributed.

## What is here instead

`../results/ondas_descargadas.csv`: the manifest of the 40 waves, with the official URL of each one, the bytes, the **sha256 of every ZIP**, the files it contains, the number of rows and columns of each base, the crosswalk coverage in that wave, and any anomaly. It is the control to verify that what you download is what was used.

One row as an example (2015 Q2, the wave with dual CNO + ISCO-08 coding that feeds the crosswalk):

```
wave: 2015_T2
url:  https://www.indec.gob.ar/ftp/cuadros/menusuperior/eph/t215_sav.rar
      https://www.indec.gob.ar/ftp/cuadros/menusuperior/eph/EPH_CIUO_215.rar
files: Individual_t215.sav, eph_ciuo_215.dta
```

## How to download

From the `code/` folder:

```bash
python scripts/download_eph.py --destino ../data/microdata \
                               --manifiesto /tmp/ondas_revisadas.csv

# useful variants
python scripts/download_eph.py --listar           # check URLs, download nothing
python scripts/download_eph.py --solo-faltantes   # skip complete waves
python scripts/download_eph.py --desde 2016Q1     # include 2016 and 2017
python scripts/download_eph.py --verificar        # verify what is on disk
```

The script leaves the bases in `<destino>/<YYYY>_T<n>/`, verifies each ZIP as it downloads and normalises the file name, because INDEC changes capitalisation and formats from wave to wave.

Compare the manifest it writes against the one in `../results/` before trusting a run:

```bash
diff <(cut -d';' -f1-5 /tmp/ondas_revisadas.csv) <(cut -d';' -f1-5 ../data/results/ondas_descargadas.csv)
```

**2015 Q2 is not downloaded by the script**: it is two `.rar` files (the individual base and the base with ISCO-08 coding) that must be unpacked by hand into `<destino>/2015_T2/` as `Individual_t215.sav` and `eph_ciuo_215.dta`. The URLs are in the manifest.

## Without the microdata

- Pipeline stages 01, 02, 03 and 04 (crosswalk, classifier stability, bootstrap, panel) cannot run.
- Stage 05 (event study) **does run**, because the panel it needs is included in `../intermediate/panel/`. Verified on 11 and 12 December 2026.
- The crosswalk notebook cannot run end to end, but its final products (`crosswalk_CNO_a_AIOE_validado.csv` and the probability matrix) are in `../results/`, so any downstream analysis can be done without re-estimating it.
