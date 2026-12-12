#!/usr/bin/env bash
# =============================================================================
# replicate.sh - builds the working tree the scripts expect and runs the
# replication pipeline on the data included in this repository.
#
# Why it exists: the stages read `eph/salidas/`, `data/`, `avances/` and
# `scripts/` relative to a project root, and write every product to a separate
# run directory (never over the data). In this repository data and code live in
# separate trees, so the script assembles a mirror with links and points
# TESIS_PROYECTO at it.
#
# Links are made FILE BY FILE, not folder by folder: `pathlib.rglob`, which is
# how the notebook and stage 00 look for inputs, does not follow directory
# symlinks. With a folder-level link the files simply would not appear.
#
# Usage
#   bash replicate.sh --dry-run        list the eight stages without running them
#   bash replicate.sh                  run the whole pipeline
#   bash replicate.sh --etapa 05       run a single stage
#   bash replicate.sh --sin-pesadas    skip the stages that need microdata
#
# Environment
#   TESIS_PYTHON            interpreter (default: python3 on PATH)
#   TESIS_ENTREGA_TRABAJO   where the mirror is built (default ~/replication_run)
#   TESIS_RAIZ              local substrate read by some stages (default $WORK/sustrato)
#   TESIS_RUN               where products go (default $WORK/_runs)
#
# Data requirement: stages 01 to 04 read EPH microdata that is NOT included here
# (2 GB, public). See data/microdata/README.md.
# =============================================================================
set -uo pipefail

AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATOS="$(cd "$AQUI/../data" && pwd)"
TRABAJO="${TESIS_ENTREGA_TRABAJO:-$HOME/replication_run}"
PYTHON="${TESIS_PYTHON:-$(command -v python3 || true)}"

if [ -z "$PYTHON" ] || [ ! -x "$PYTHON" ]; then
  echo "FAIL: no Python interpreter found. Set TESIS_PYTHON." >&2
  exit 1
fi

# link_tree <source> <target>: mirrors <source> into <target> with one link per
# file (rglob does not traverse directory symlinks).
link_tree() {
  local origen="$1" destino="$2" rel
  [ -d "$origen" ] || return 0
  mkdir -p "$destino"
  while IFS= read -r -d '' f; do
    rel="${f#"$origen"/}"
    mkdir -p "$destino/$(dirname "$rel")"
    ln -sfn "$f" "$destino/$rel"
  done < <(find "$origen" -type f -print0)
}

# --- project mirror ---------------------------------------------------------
mkdir -p "$TRABAJO/eph"
link_tree "$DATOS/results"          "$TRABAJO/eph/salidas"
link_tree "$DATOS/inputs/classifiers" "$TRABAJO/eph/clasificadores"
link_tree "$DATOS/inputs/pizzinelli"  "$TRABAJO/eph/indices_pizzinelli"
link_tree "$DATOS/microdata"        "$TRABAJO/eph/ondas"

ln -sfn "$AQUI/notebook/cruce_CNO_CIUO08_v3.ipynb" "$TRABAJO/eph/cruce_CNO_CIUO08_v3.ipynb"
ln -sfn "$AQUI/helper_scripts" "$TRABAJO/avances"
ln -sfn "$AQUI/scripts"        "$TRABAJO/scripts"

mkdir -p "$TRABAJO/data"
ln -sfn "$DATOS/intermediate/panel"              "$TRABAJO/data/panel_ocupacion_trimestre"
ln -sfn "$DATOS/intermediate/ipc"                "$TRABAJO/data/ipc"
ln -sfn "$DATOS/intermediate/two_wave_inputs"    "$TRABAJO/data/two_wave_inputs"
ln -sfn "$DATOS/intermediate/chapter5"           "$TRABAJO/data/chapter5"
ln -sfn "$DATOS/intermediate/crosswalk_benchmark" "$TRABAJO/data/crosswalk_benchmark"

# --- local substrate --------------------------------------------------------
# Some stages read fixed locations inside a local substrate folder (a copy of
# the microdata, the panel, the deflator). It is assembled from this repository.
mkdir -p "$TRABAJO/sustrato/copia/eph" "$TRABAJO/sustrato/_datos/parquet" \
         "$TRABAJO/sustrato/VID-23" "$TRABAJO/sustrato/VID-9"
for d in salidas clasificadores indices_pizzinelli ondas; do
  case "$d" in
    salidas)             link_tree "$DATOS/results"             "$TRABAJO/sustrato/copia/eph/$d" ;;
    clasificadores)      link_tree "$DATOS/inputs/classifiers"  "$TRABAJO/sustrato/copia/eph/$d" ;;
    indices_pizzinelli)  link_tree "$DATOS/inputs/pizzinelli"   "$TRABAJO/sustrato/copia/eph/$d" ;;
    ondas)               link_tree "$DATOS/microdata"           "$TRABAJO/sustrato/copia/eph/$d" ;;
  esac
done

for f in panel_ocupacion_trimestre.parquet panel_ocupacion_trimestre_confiable.parquet; do
  [ -e "$DATOS/intermediate/panel/$f" ] && \
    ln -sfn "$DATOS/intermediate/panel/$f" "$TRABAJO/sustrato/VID-23/$f"
done
[ -e "$DATOS/intermediate/ipc/ipc_regional.csv" ] && \
  ln -sfn "$DATOS/intermediate/ipc/ipc_regional.csv" "$TRABAJO/sustrato/VID-9/ipc_regional.csv"
[ -f "$AQUI/helper_scripts/VID-23/script_panel.py" ] && \
  ln -sfn "$AQUI/helper_scripts/VID-23/script_panel.py" "$TRABAJO/sustrato/VID-23/script_panel.py"

# Chapter 5 reference products. COPIED, not linked: stage 05 rewrites its
# products in this folder and a link would modify the published data.
mkdir -p "$TRABAJO/sustrato/VID-24" "$TRABAJO/sustrato/VID-25"
[ -d "$DATOS/intermediate/chapter5/event_study" ] && \
  cp -a "$DATOS/intermediate/chapter5/event_study" "$TRABAJO/sustrato/VID-24/salidas"
[ -d "$DATOS/intermediate/chapter5/robustness" ] && \
  cp -a "$DATOS/intermediate/chapter5/robustness" "$TRABAJO/sustrato/VID-25/salidas"

# --- run --------------------------------------------------------------------
export TESIS_PROYECTO="$TRABAJO"
export TESIS_PYTHON="$PYTHON"
export TESIS_RAIZ="${TESIS_RAIZ:-$TRABAJO/sustrato}"
export TESIS_RUN="${TESIS_RUN:-$TRABAJO/_runs}"
# Keep __pycache__ out of the repository: it is distributed without generated files.
export PYTHONDONTWRITEBYTECODE=1

echo "working tree : $TRABAJO"
echo "substrate    : $TESIS_RAIZ"
echo "interpreter  : $PYTHON"
echo "products     : $TESIS_RUN"
echo

bash "$AQUI/pipeline/run_all.sh" "$@"
