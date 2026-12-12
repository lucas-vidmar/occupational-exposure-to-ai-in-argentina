#!/usr/bin/env bash
# =============================================================================
# run_all.sh - Punto de entrada unico del pipeline reproducible de la tesis (VID-38).
#
# Corre las etapas numeradas en orden, cada una con su propio interprete y su
# directorio de corrida. Ninguna etapa escribe en `eph/salidas/` ni en `data/`
# del proyecto: todo producto cae en $TESIS_RUN (por defecto ~/tesis-agentes/VID-38/run).
#
# Uso
#   ./run_all.sh                      corre todo el pipeline, en orden
#   ./run_all.sh --etapa 03           corre solo la etapa 03
#   ./run_all.sh --etapas "02 03"     corre un subconjunto, en orden
#   ./run_all.sh --saltar "01 04"     corre todo menos esas etapas
#   ./run_all.sh --sin-pesadas        saltea las etapas pesadas (01 02 03 04)
#   ./run_all.sh --dry-run            lista lo que haria, sin ejecutar nada
#   ./run_all.sh --desde 02           corre de la 02 en adelante
#
# Variables de entorno
#   TESIS_PYTHON   interprete (default ~/tesis-agentes/.venv/bin/python)
#   TESIS_RUN      directorio de corrida (default ~/tesis-agentes/VID-38/run)
#   TESIS_RAIZ     raiz del espacio de trabajo local (default ~/tesis-agentes)
#   TESIS_PROYECTO carpeta del proyecto en OneDrive
#   TESIS_MATRIZ   especificacion de la matriz CNO->CIUO: `una_onda` (default, la de
#                  2015 T2, 394 codigos) o `dos_ondas` (2015 T1+T2, universo validado
#                  de 443 codigos). Con `dos_ondas` se corren 00, 03bis, 04, 05, 06 y 07
#                  (01, 02 y 03 estiman la matriz con 2015 T2 y se saltean); con
#                  `una_onda` corre 03 y no 03bis. Ver pipeline/README.md.
#
# Codigos de salida
#   0  todas las etapas terminaron OK (o simuladas con --dry-run)
#   n  cantidad de etapas que terminaron con problemas (PARCIAL o FALLO)
# =============================================================================
set -uo pipefail

AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="${TESIS_PYTHON:-/home/lucas/tesis-agentes/.venv/bin/python}"
RAIZ="${TESIS_RAIZ:-/home/lucas/tesis-agentes}"
RUN_DIR="${TESIS_RUN:-$RAIZ/VID-38/run}"
MATRIZ="${TESIS_MATRIZ:-una_onda}"

if [ "$MATRIZ" != "una_onda" ] && [ "$MATRIZ" != "dos_ondas" ]; then
  echo "FALLO: TESIS_MATRIZ='$MATRIZ' no es valido (usar una_onda o dos_ondas)"
  exit 1
fi
# Se exporta para que las etapas (subprocesos) lean la misma especificacion.
export TESIS_MATRIZ="$MATRIZ"

# etapa|archivo|que hace|pesada(1/0)
ETAPAS=(
  "00|00_verificar_insumos.py|Verifica microdatos, crosswalk, matriz, panel y scripts|0"
  "01|01_crosswalk.py|Corre el notebook del crosswalk en copia aislada (Parte 7)|1"
  "02|02_estabilidad.py|Cobertura del clasificador CNO por onda (VID-12)|1"
  "03|03_bootstrap.py|Bootstrap por conglomerados del crosswalk (VID-13)|1"
  "03bis|03bis_bootstrap_dos_ondas.py|Bootstrap de la matriz de dos ondas (VID-68)|1"
  "04|04_panel.py|Panel ocupacion x trimestre 2018Q1-2025Q4 (VID-23)|1"
  "05|05_estimaciones.py|Event study y robustez del panel (VID-24 / VID-25)|0"
  "06|06_figuras.py|Figura 4 y tabla de percentiles (VID-17)|0"
  "07|07_chequeos.py|Chequeos de integridad finales de la corrida|0"
)

DRY_RUN=0
SIN_PESADAS=0
SOLO_ETAPA=""
SOLO_ETAPAS=""
SALTAR=""
DESDE=""

uso() { sed -n '2,40p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --sin-pesadas) SIN_PESADAS=1 ;;
    --etapa) SOLO_ETAPA="${2:-}"; shift ;;
    --etapas) SOLO_ETAPAS="${2:-}"; shift ;;
    --saltar) SALTAR="${2:-}"; shift ;;
    --desde) DESDE="${2:-}"; shift ;;
    --run-dir) RUN_DIR="${2:-}"; shift ;;
    -h|--help) uso; exit 0 ;;
    *) echo "opcion desconocida: $1 (usar --help)"; exit 2 ;;
  esac
  shift
done

if [ ! -x "$PYTHON" ]; then
  echo "FALLO: no encuentro el interprete $PYTHON"
  echo "  -> definir TESIS_PYTHON o revisar el venv del espacio de trabajo local."
  exit 1
fi

mkdir -p "$RUN_DIR"
SELLO="$(date +%Y%m%d-%H%M%S)"
BITACORA="$RUN_DIR/bitacora_$SELLO.txt"

incluye() {  # incluye <num> <lista>
  local n="$1" lista="$2"
  [ -z "$lista" ] && return 1
  for x in $lista; do [ "$x" = "$n" ] && return 0; done
  return 1
}

numero_de() {  # '03bis' -> '03': el numero base de la etapa, para comparar con --desde
  printf '%s' "${1%%[!0-9]*}"
}

echo "======================================================================" | tee -a "$BITACORA"
echo "PIPELINE TESIS IA (VID-38)  inicio $(date '+%Y-%m-%d %H:%M:%S')" | tee -a "$BITACORA"
echo "  interprete : $PYTHON" | tee -a "$BITACORA"
echo "  corrida    : $RUN_DIR" | tee -a "$BITACORA"
echo "  matriz     : $MATRIZ" | tee -a "$BITACORA"
[ "$MATRIZ" = "dos_ondas" ] && echo "  -> matriz de dos ondas (2015 T1+T2, universo validado de 443 codigos): se saltean 01/02/03 (estiman la de una onda) y corre 03bis" | tee -a "$BITACORA"
[ "$MATRIZ" != "dos_ondas" ] && echo "  -> matriz de una onda (default): corre 03; 03bis (bootstrap de la matriz de dos ondas) se saltea" | tee -a "$BITACORA"
[ "$DRY_RUN" = 1 ] && echo "  MODO --dry-run: no se ejecuta nada" | tee -a "$BITACORA"
[ "$SIN_PESADAS" = 1 ] && echo "  --sin-pesadas: se saltean las etapas pesadas" | tee -a "$BITACORA"
echo "======================================================================" | tee -a "$BITACORA"

programadas=()
salteadas=()
for fila in "${ETAPAS[@]}"; do
  IFS='|' read -r num archivo que_hace pesada <<< "$fila"
  case "$MATRIZ:$num" in
    dos_ondas:01|dos_ondas:02|dos_ondas:03)
      # 01/02/03 estiman la matriz con la onda 2015 T2 (notebook, cobertura y bootstrap del
      # crosswalk): con la matriz de dos ondas el insumo viene de VID-36/VID-64, no del
      # notebook. La incertidumbre de ESA matriz la mide la 03bis.
      salteadas+=("$num"); continue ;;
    una_onda:03bis)
      # 03bis mide la incertidumbre de la matriz de dos ondas (443 codigos): con la matriz de
      # una onda esa medicion es la de la etapa 03 (VID-13). No se corre para no pisarla.
      salteadas+=("$num"); continue ;;
  esac
  if [ -n "$SOLO_ETAPA" ] && [ "$num" != "$SOLO_ETAPA" ]; then salteadas+=("$num"); continue
  elif [ -n "$SOLO_ETAPAS" ] && ! incluye "$num" "$SOLO_ETAPAS"; then salteadas+=("$num"); continue
  elif incluye "$num" "$SALTAR"; then salteadas+=("$num"); continue
  elif [ "$SIN_PESADAS" = 1 ] && [ "$pesada" = 1 ]; then salteadas+=("$num"); continue
  elif [ -n "$DESDE" ] && [ "$(numero_de "$num")" -lt "$DESDE" ]; then salteadas+=("$num"); continue
  fi
  programadas+=("$fila")
done

if [ "${#programadas[@]}" -eq 0 ]; then
  echo "No hay etapas para correr con esos filtros (revisar --etapa/--etapas/--saltar)."
  exit 2
fi

echo "Etapas programadas: ${#programadas[@]} | salteadas: ${salteadas[*]:-ninguna}" | tee -a "$BITACORA"
echo

n_fallos=0
n_parcial=0
n_problemas=0
resumen=()
for fila in "${programadas[@]}"; do
  IFS='|' read -r num archivo que_hace pesada <<< "$fila"
  etiqueta="$que_hace"
  [ "$pesada" = 1 ] && etiqueta="$que_hace [pesada]"
  echo "----------------------------------------------------------------------" | tee -a "$BITACORA"
  echo ">> etapa $num: $etiqueta" | tee -a "$BITACORA"
  echo "----------------------------------------------------------------------" | tee -a "$BITACORA"
  args=(--run-dir "$RUN_DIR")
  [ "$DRY_RUN" = 1 ] && args+=(--dry-run)
  inicio=$(date +%s)
  "$PYTHON" "$AQUI/$archivo" "${args[@]}" 2>&1 | tee -a "$BITACORA"
  rc=${PIPESTATUS[0]}
  fin=$(date +%s)
  segundos=$((fin - inicio))
  case "$rc" in
    0) estado="OK" ;;
    2) estado="PARCIAL"; n_parcial=$((n_parcial + 1)) ;;   # advertencia, no falla el runner
    *) estado="FALLO(rc=$rc)"; n_fallos=$((n_fallos + 1)) ;;
  esac
  resumen+=("$num|$estado|${segundos}s|$archivo|$rc")
  echo ">> etapa $num: $estado en ${segundos} s" | tee -a "$BITACORA"
  echo
done

echo "======================================================================" | tee -a "$BITACORA"
echo "RESUMEN DE LA CORRIDA" | tee -a "$BITACORA"
echo "======================================================================" | tee -a "$BITACORA"
printf '%-4s %-12s %-8s %s\n' "etapa" "estado" "tiempo" "archivo" | tee -a "$BITACORA"
for r in "${resumen[@]}"; do
  IFS='|' read -r num estado segundos archivo rc <<< "$r"
  printf '%-4s %-12s %-8s %s\n' "$num" "$estado" "$segundos" "$archivo" | tee -a "$BITACORA"
done
echo "----------------------------------------------------------------------" | tee -a "$BITACORA"
echo "etapas con FALLO: $n_fallos | etapas PARCIAL (advertencia documentada): $n_parcial" | tee -a "$BITACORA"
echo "codigo de salida: $n_fallos (solo cuentan los FALLO; un PARCIAL justificado no rompe la cadena)" | tee -a "$BITACORA"
echo "bitacora completa: $BITACORA" | tee -a "$BITACORA"
if [ "$DRY_RUN" != 1 ]; then
  echo "informe de chequeos: $RUN_DIR/07_chequeos/chequeos_finales.md" | tee -a "$BITACORA"
fi
echo "======================================================================" | tee -a "$BITACORA"

[ "$DRY_RUN" = 1 ] && exit 0
exit "$n_fallos"
