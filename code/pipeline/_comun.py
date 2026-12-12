# -*- coding: utf-8 -*-
"""
_comun.py - utilidades compartidas por las etapas del pipeline reproducible (VID-38).

Por que existe
--------------
Las ocho etapas comparten las mismas rutas, la misma regla de escritura (todo producto
en el directorio de corrida), el mismo formato de reporte y el mismo modo --dry-run.
Tenerlo en un solo modulo evita que cada etapa invente su propio camino.

Reglas que implementa esta capa
-------------------------------
1. El pipeline NUNCA escribe en `eph/salidas/` ni en `data/` del proyecto, ni en la
   carpeta del notebook: todos los productos caen en el directorio de corrida
   (`$TESIS_RUN`, por defecto `~/tesis-agentes/VID-38/run/<etapa>/`).
2. Los scripts existentes se invocan desde donde viven (scripts/ y avances/VID-XX/):
   no se copian, no se renombran y no se editan.
3. Los tiempos que se reportan son medidos con time.perf_counter, nunca estimados.
4. Los CSV del proyecto se leen siempre con `dtype=str`, separador ';' y coma decimal:
   convertir a numero destruye las claves con ceros a la izquierda (pp04d_cod).

Uso desde una etapa
-------------------
    import _comun as C
    ETAPA = C.Etapa("02", "estabilidad", "Estabilidad temporal del clasificador CNO")
    def main():
        ap = ETAPA.argumentos()
        args = ap.parse_args()
        ...
        return ETAPA.terminar()
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Rutas (todas sobreescribibles por variable de entorno, ver README)
# ---------------------------------------------------------------------------
RAIZ = Path(os.environ.get("TESIS_RAIZ", "/home/lucas/tesis-agentes"))
PROYECTO = Path(
    os.environ.get("TESIS_PROYECTO", str(Path(__file__).resolve().parents[1]))
)
COPIA = RAIZ / "copia"                       # copia local con los microdatos enlazados
PARQUET = RAIZ / "_datos" / "parquet"        # sustrato parquet de las ondas EPH
PYTHON = Path(os.environ.get("TESIS_PYTHON", str(RAIZ / ".venv" / "bin" / "python")))
RUN_DEFECTO = Path(os.environ.get("TESIS_RUN", str(RAIZ / "VID-38" / "run")))

AVANCES = PROYECTO / "avances"
SALIDAS_PROYECTO = PROYECTO / "eph" / "salidas"
DATOS_PROYECTO = PROYECTO / "data"
NOTEBOOK = PROYECTO / "eph" / "cruce_CNO_CIUO08_v3.ipynb"
SALIDAS_COPIA = COPIA / "eph" / "salidas"
ONDAS_COPIA = COPIA / "eph" / "ondas"
PANEL_VID23 = RAIZ / "VID-23" / "panel_ocupacion_trimestre.parquet"
IPC_REGIONAL = RAIZ / "VID-9" / "ipc_regional.csv"

# ---------------------------------------------------------------------------
# Scripts de la ola 1 que invoca el pipeline, en su ubicacion actual.
# Un solo diccionario para que la etapa 00 (verificacion de insumos) y el README
# hablen exactamente de las mismas rutas.
# ---------------------------------------------------------------------------
SCRIPTS_OLA1 = {
    "notebook": NOTEBOOK,
    "vid12_cobertura": AVANCES / "VID-12" / "cobertura_por_onda_vid12.py",
    "vid13_bootstrap": AVANCES / "VID-13" / "bootstrap_crosswalk_VID13.py",
    # Bootstrap de la matriz de DOS ondas (VID-68 / 03bis): mismo diseno de remuestreo que
    # VID-13 pero sobre 2015 T1 + T2 (universo validado de 443 codigos). Es la etapa 03bis:
    # con `TESIS_MATRIZ=dos_ondas` reemplaza a la 03 (que estima la matriz de una onda).
    "vid68_bootstrap_dos_ondas": AVANCES / "VID-68" / "bootstrap_dos_ondas"
                                 / "03bis_bootstrap_dos_ondas.py",
    "vid17_repro_fig4": AVANCES / "VID-17" / "repro_fig4_pizzinelli.py",
    "vid17_figura_fig4": AVANCES / "VID-17" / "fig_pizzinelli_fig4.py",
    "vid17_consolidar": AVANCES / "VID-17" / "consolidar_y_entregar.py",
    "vid24_estimaciones": AVANCES / "VID-24" / "estimaciones_ia.py",
    "vid24_correr": AVANCES / "VID-24" / "correr_vid24.py",
    "vid25_robustez": AVANCES / "VID-25" / "robustez_ia.py",
    "vid25_correr": AVANCES / "VID-25" / "correr_vid25.py",
    "vid25_flag_publico": AVANCES / "VID-25" / "construir_flag_publico.py",
    "vid23_panel": RAIZ / "VID-23" / "script_panel.py",
}

# Insumos que el notebook requiere por nombre (los busca con rglob: no sigue symlinks de directorio)
NOMBRES_NOTEBOOK = [
    "eph_ciuo_215.dta",                  # 2015_T2 con doble codificacion CNO + CIUO-08
    "Individual_t215.sav",               # EPH 2015_T2 individual
    "AIOE_CAIOE_theta_for_sharing.xlsx",  # indices de Pizzinelli et al. (2023)
    "EPHcontinua_CNO2001_reducido_09.pdf",  # clasificador oficial CNO-2001
    "CONVERSION_CNO-01_CIUO-08.xls",     # tabla oficial de correspondencia (2 digitos)
]
NOMBRE_2022 = "usu_individual_T222.xlsx"  # EPH 2022_T2, ano de la comparacion internacional


# ---------------------------------------------------------------------------
# Utilidades de archivos
# ---------------------------------------------------------------------------
def a_numero(serie):
    """Convierte a numero texto de los CSV del proyecto, que mezclan coma y punto decimal."""
    import pandas as pd

    s = pd.Series(serie).astype(str).str.strip()
    con_coma = s.str.contains(",", regex=False)
    s = s.where(~con_coma, s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    return pd.to_numeric(s, errors="coerce")


def comparar_tabla(nueva: Path, referencia: Path, claves: list, columnas: list,
                   etiqueta: str = "") -> dict:
    """Coteja dos tablas del proyecto por clave, comparando solo columnas sustantivas.

    Se usa para las tablas que traen columnas volatiles (por ejemplo los segundos de lectura
    de cada onda): comparar el archivo entero daria 'difiere' siempre y taparia las
    diferencias que importan. Compara filas (por clave) y valores (con tolerancia 1e-9).
    """
    nueva, referencia = Path(nueva), Path(referencia)
    if not nueva.is_file():
        return {"etiqueta": etiqueta, "estado": "sin_producto_nuevo"}
    if not referencia.is_file():
        return {"etiqueta": etiqueta, "estado": "sin_referencia"}
    a, b = leer_csv_proyecto(nueva), leer_csv_proyecto(referencia)
    for d in (a, b):
        for c in claves:
            d[c] = d[c].astype(str).str.strip()
    fa = set(map(tuple, a[claves].values.tolist()))
    fb = set(map(tuple, b[claves].values.tolist()))
    reg = {"etiqueta": etiqueta, "filas_nuevo": len(a), "filas_referencia": len(b),
           "filas_solo_nuevo": len(fa - fb), "filas_solo_referencia": len(fb - fa),
           "columnas_comparadas": list(columnas), "max_dif": None, "columna_peor": None,
           "columnas_con_diferencias": []}
    if fa != fb:
        reg["estado"] = "difiere_en_filas"
        return reg
    ia = a.set_index(claves)
    ib = b.set_index(claves)
    peor, col_peor = 0.0, None
    con_dif = []
    for c in columnas:
        if c not in ia.columns or c not in ib.columns:
            continue
        va = a_numero(ia[c]).reindex(ib.index)
        vb = a_numero(ib[c])
        dif = (va - vb).abs()
        mx = float(dif.max()) if dif.notna().any() else 0.0
        if mx > 1e-9:
            con_dif.append(c)
        if mx > peor:
            peor, col_peor = mx, c
    reg.update({"estado": "identico" if not con_dif else "difiere_en_valores",
                "max_dif": peor, "columna_peor": col_peor,
                "columnas_con_diferencias": con_dif})
    return reg


def comparar_numerico_por_orden(nueva: Path, referencia: Path, etiqueta: str,
                                columnas: list = None) -> dict:
    """Coteja dos tablas fila por fila (mismo orden) comparando todas las columnas numericas."""
    nueva, referencia = Path(nueva), Path(referencia)
    if not nueva.is_file():
        return {"etiqueta": etiqueta, "estado": "sin_producto_nuevo"}
    if not referencia.is_file():
        return {"etiqueta": etiqueta, "estado": "sin_referencia"}
    a, b = leer_csv_proyecto(nueva), leer_csv_proyecto(referencia)
    reg = {"etiqueta": etiqueta, "filas_nuevo": len(a), "filas_referencia": len(b),
           "columnas_comparadas": [], "max_dif": None, "columna_peor": None,
           "columnas_con_diferencias": []}
    if a.shape != b.shape:
        reg["estado"] = "difiere_en_forma"
        return reg
    cols = columnas or [c for c in a.columns if c in b.columns]
    peor, col_peor, con_dif, comparadas = 0.0, None, [], []
    for c in cols:
        va, vb = a_numero(a[c]), a_numero(b[c])
        if va.isna().all() and vb.isna().all():
            continue        # columna de texto: no se compara aca
        comparadas.append(c)
        dif = (va - vb).abs()
        mx = float(dif.max()) if dif.notna().any() else 0.0
        if mx > 1e-9:
            con_dif.append(c)
        if mx > peor:
            peor, col_peor = mx, c
    reg.update({"estado": "identico" if not con_dif else "difiere_en_valores",
                "max_dif": peor, "columna_peor": col_peor,
                "columnas_comparadas": comparadas, "columnas_con_diferencias": con_dif})
    return reg


def sha256_normalizado(ruta: Path, bloque: int = 1 << 20) -> str:
    """sha256 ignorando los CR: los CSV escritos en Windows traen CRLF y el mismo contenido LF.

    El proyecto tiene productos generados en la maquina Windows (Lenovo) y corridas posteriores
    en Linux: comparar bytes crudos marcaria diferencias que no existen.
    """
    h = hashlib.sha256()
    resto = b""
    with open(ruta, "rb") as fh:
        for trozo in iter(lambda: fh.read(bloque), b""):
            trozo = resto + trozo
            resto = b""
            h.update(trozo.replace(b"\r\n", b"\n").replace(b"\r", b"\n"))
    return h.hexdigest()


def comparar_texto(nueva: Path, referencia: Path, etiqueta: str) -> dict:
    """Coteja dos archivos de texto por contenido, ignorando el tipo de salto de linea."""
    nueva, referencia = Path(nueva), Path(referencia)
    fn = info_archivo(nueva, con_sha=False)
    fr = info_archivo(referencia, con_sha=False)
    if not fn.get("existe"):
        return {"etiqueta": etiqueta, "estado": "sin_producto_nuevo"}
    if not fr.get("existe"):
        return {"etiqueta": etiqueta, "estado": "sin_referencia"}
    sn, sr = sha256_normalizado(nueva), sha256_normalizado(referencia)
    return {"etiqueta": etiqueta, "estado": "identico" if sn == sr else "difiere",
            "filas_nuevo": fn.get("filas"), "filas_referencia": fr.get("filas"),
            "bytes_nuevo": fn.get("bytes"), "bytes_referencia": fr.get("bytes"),
            "sha_normalizado_nuevo": sn, "sha_normalizado_referencia": sr,
            "nota": "comparacion con CR normalizado (contenido identico salvo salto de linea)"}


def comparar_json_numerico(nuevo: Path, referencia: Path, etiqueta: str,
                           ignorar: tuple = ()) -> dict:
    """Compara dos JSON campo por campo, ignorando campos volatiles (fechas, tiempos, entorno)."""
    IGNORAR = {"fecha_corrida", "panel", "ruta_panel", "entorno", "tiempo_total_s"} | set(ignorar)
    if not (Path(nuevo).is_file() and Path(referencia).is_file()):
        return {"etiqueta": etiqueta, "estado": "sin_comparar",
                "motivo": "falta el json nuevo o el de referencia"}
    a = json.loads(Path(nuevo).read_text(encoding="utf-8"))
    b = json.loads(Path(referencia).read_text(encoding="utf-8"))
    diferencias, iguales = [], [0]

    def caminar(x, y, ruta):
        if isinstance(x, dict) and isinstance(y, dict):
            for k in sorted(set(x) | set(y)):
                if k in IGNORAR:
                    continue
                caminar(x.get(k), y.get(k), ruta + [str(k)])
        elif isinstance(x, list) and isinstance(y, list):
            if len(x) != len(y):
                diferencias.append({"campo": ".".join(ruta), "nuevo": len(x),
                                    "referencia": len(y), "motivo": "distinto largo"})
            for i, (xi, yi) in enumerate(zip(x, y)):
                caminar(xi, yi, ruta + [str(i)])
        elif isinstance(x, (int, float)) and isinstance(y, (int, float)):
            if abs(float(x) - float(y)) > 1e-9:
                diferencias.append({"campo": ".".join(ruta), "nuevo": x, "referencia": y})
            else:
                iguales[0] += 1
        elif x != y:
            diferencias.append({"campo": ".".join(ruta), "nuevo": str(x)[:60],
                                "referencia": str(y)[:60]})

    caminar(a, b, [])
    return {"etiqueta": etiqueta, "estado": "identico" if not diferencias else "difiere",
            "campos_iguales": iguales[0], "campos_distintos": len(diferencias),
            "campos": [d["campo"] for d in diferencias],
            "diferencias": diferencias[:12]}


def sha256(ruta: Path, bloque: int = 1 << 20) -> str:
    """sha256 de un archivo, en streaming (los CSV de bootstrap pesan cientos de MB sumados)."""
    h = hashlib.sha256()
    with open(ruta, "rb") as fh:
        for trozo in iter(lambda: fh.read(bloque), b""):
            h.update(trozo)
    return h.hexdigest()


def filas(ruta: Path):
    """Cantidad de filas de datos de un CSV (';') o de un parquet. None si no se puede."""
    ruta = Path(ruta)
    if not ruta.is_file():
        return None
    try:
        if ruta.suffix.lower() == ".parquet":
            try:
                import pyarrow.parquet as pq

                return int(pq.ParquetFile(ruta).metadata.num_rows)
            except Exception:
                import pandas as pd

                return int(len(pd.read_parquet(ruta)))
        if ruta.suffix.lower() == ".csv":
            import pandas as pd

            df = pd.read_csv(ruta, sep=";", dtype=str, usecols=[0])
            return int(len(df))
    except Exception:
        return None
    return None


def info_archivo(ruta: Path, con_sha: bool = True, con_filas: bool = True) -> dict:
    """Ficha de un archivo: existencia, bytes, mtime, filas y sha256."""
    ruta = Path(ruta)
    if not ruta.is_file():
        return {"ruta": str(ruta), "existe": False}
    st = ruta.stat()
    d = {
        "ruta": str(ruta),
        "existe": True,
        "bytes": st.st_size,
        "mtime": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
    }
    if con_filas:
        d["filas"] = filas(ruta)
    if con_sha:
        d["sha256"] = sha256(ruta)
    return d


def leer_csv_proyecto(ruta: Path, **kw):
    """Lee un CSV del proyecto: separador ';', coma decimal y codigos como texto.

    Se limpia el BOM del encabezado: varios productos de la ola 1 se escribieron en Windows y
    arrancan con UTF-8 BOM, y sin esto la primera columna se llama '\\ufeffvariable' y cualquier
    busqueda por nombre de columna falla en silencio.
    """
    import pandas as pd

    kw.setdefault("sep", ";")
    kw.setdefault("decimal", ",")
    kw.setdefault("dtype", str)
    df = pd.read_csv(ruta, **kw)
    df.columns = [str(c).replace("\ufeff", "").strip() for c in df.columns]
    return df


def manifestar(rutas: list, con_sha: bool = True) -> dict:
    """Manifiesto {ruta: ficha} para detectar modificaciones de archivos del proyecto.

    Lo usa la etapa 00 (estado previo) y la 07 (estado posterior): si algo cambio en
    OneDrive, la copia local o data/ durante la corrida, sale en el reporte final.
    """
    manifiesto = {}
    for r in rutas:
        r = Path(r)
        if r.is_file():
            manifiesto[str(r)] = info_archivo(r, con_sha=con_sha, con_filas=False)
    return manifiesto


def listar_archivos(carpetas: list, patrones: list = None, max_bytes: int = None) -> list:
    """Lista recursiva de archivos de varias carpetas, filtrando por sufijo."""
    salida = []
    for c in carpetas:
        c = Path(c)
        if not c.exists():
            continue
        for p in sorted(c.rglob("*")):
            if not p.is_file():
                continue
            if patrones and p.suffix.lower() not in patrones:
                continue
            if max_bytes is not None:
                try:
                    if p.stat().st_size > max_bytes:
                        continue
                except OSError:
                    continue
            salida.append(p)
    return salida


def _fmt(v):
    """Formatea un numero o lista para los prints de las etapas."""
    if isinstance(v, float):
        return f"{v:,.4f}".replace(",", " ")
    if isinstance(v, list):
        return ", ".join(str(x) for x in v[:8]) + (" ..." if len(v) > 8 else "")
    return str(v)


# ---------------------------------------------------------------------------
# La etapa
# ---------------------------------------------------------------------------
@dataclass
class Etapa:
    """Contexto de una etapa: directorio de corrida, log, comandos, productos y reporte."""

    numero: str
    nombre: str
    titulo: str
    ticket: str = "VID-38"
    pesada: bool = False
    run: Path = None
    dry_run: bool = False
    inicio: float = field(default_factory=time.perf_counter)
    comandos: list = field(default_factory=list)
    productos: list = field(default_factory=list)
    numeros: dict = field(default_factory=dict)
    comparaciones: list = field(default_factory=list)
    avisos: list = field(default_factory=list)
    advertencias: list = field(default_factory=list)
    haberes: list = field(default_factory=list)
    procedencias: list = field(default_factory=list)
    planes: list = field(default_factory=list)
    plan: list = field(default_factory=list)
    estado_manual: str = None

    # --------------------------------------------------------------- infraestructura
    @property
    def run_dir(self) -> Path:
        return Path(self.run or RUN_DEFECTO)

    @property
    def directorio(self) -> Path:
        """Directorio de la etapa dentro de la corrida: run/<numero>_<nombre>/."""
        d = self.run_dir / f"{self.numero}_{self.nombre}"
        d.mkdir(parents=True, exist_ok=True)
        return d

    @property
    def archivo_log(self) -> Path:
        return self.directorio / "log.txt"

    def log(self, mensaje: str = "") -> None:
        """Imprime y agrega al log de la etapa (deja rastro de cada corrida)."""
        texto = str(mensaje)
        print(texto, flush=True)
        with open(self.archivo_log, "a", encoding="utf-8") as fh:
            fh.write(texto + "\n")

    def bloque(self, titulo: str) -> None:
        self.log("")
        self.log("-" * 78)
        self.log(titulo)
        self.log("-" * 78)

    def planear(self, texto: str) -> None:
        """Anota lo que la etapa haria (modo --dry-run)."""
        self.plan.append(texto)
        self.log(f"  [plan] {texto}")

    def avisar(self, texto: str) -> None:
        """Problema real: deja la etapa en PARCIAL."""
        self.avisos.append(texto)
        self.log(f"  AVISO: {texto}")

    def nota(self, texto: str) -> None:
        """Observacion informativa (diferencia esperada, referencia ausente): no afecta el estado."""
        self.haberes.append(texto)
        self.log(f"  NOTA: {texto}")

    def advertir(self, texto: str) -> None:
        """Diferencia explicada que hay que dejar escrita: NO deja la etapa en PARCIAL.

        Se usa cuando el cotejo contra la ola 1 difiere por una causa verificable (por ejemplo,
        un insumo que se reconstruyo sobre un sustrato distinto). Va al reporte, al resumen y al
        informe de cierre, pero el estado de la etapa queda OK.
        """
        self.advertencias.append(texto)
        self.log(f"  ADVERTENCIA: {texto}")

    def procedencia(self, auxiliar: Path, ondas: list, fuente: str, nota: str = "") -> Path:
        """Deja constancia de con que lista de ondas se construyo un auxiliar.

        Un auxiliar que se reconstruye recorriendo el sustrato parquet cambia cuando el sustrato
        crece (VID-37 agrego 2016-2017 en medio de esta corrida). Sin esta constancia, una
        diferencia de numeros parece un bug en vez de un cambio de insumo.
        """
        import json

        auxiliar = Path(auxiliar)
        registro = {
            "auxiliar": auxiliar.name,
            "ruta": str(auxiliar),
            "existe": auxiliar.is_file(),
            "filas": filas(auxiliar) if auxiliar.is_file() else None,
            "sha256": sha256(auxiliar) if auxiliar.is_file() else None,
            "ondas_fuente": list(ondas),
            "n_ondas_fuente": len(list(ondas)),
            "fuente_de_la_lista": fuente,
            "nota": nota,
            "fecha": datetime.now().isoformat(timespec="seconds"),
        }
        destino = self.directorio / f"procedencia_{auxiliar.stem}.json"
        destino.write_text(json.dumps(registro, indent=2, ensure_ascii=False), encoding="utf-8")
        self.procedencias.append(registro)
        self.log(f"  procedencia: {auxiliar.name} con {len(registro['ondas_fuente'])} ondas "
                 f"({fuente}) -> {destino.name}")
        return destino

    # ------------------------------------------------------------------- ejecucion
    def correr(self, comando: list, cwd: Path = None, env: dict = None,
               descripcion: str = "", tolerar_error: bool = False) -> dict:
        """Corre un comando externo midiendo el tiempo y guardando su salida completa."""
        comando = [str(c) for c in comando]
        cwd = Path(cwd) if cwd else Path.cwd()
        if self.dry_run:
            self.planear(f"ejecutaria {descripcion or ''}: {' '.join(comando)}  (cwd={cwd})")
            return {"comando": comando, "cwd": str(cwd), "rc": 0, "segundos": 0.0,
                    "simulado": True}
        entorno = dict(os.environ)
        entorno.setdefault("PYTHONUNBUFFERED", "1")
        if env:
            entorno.update(env)
        self.log(f"  $ {' '.join(comando)}")
        self.log(f"    cwd: {cwd}")
        t0 = time.perf_counter()
        proc = subprocess.Popen(comando, cwd=str(cwd), env=entorno,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, bufsize=1)
        with open(self.archivo_log, "a", encoding="utf-8") as fh:
            for linea in proc.stdout:
                print("    " + linea.rstrip("\n"), flush=True)
                fh.write("    " + linea.rstrip("\n") + "\n")
        rc = proc.wait()
        segundos = time.perf_counter() - t0
        registro = {"comando": comando, "cwd": str(cwd), "rc": rc,
                    "segundos": round(segundos, 2), "descripcion": descripcion}
        self.comandos.append(registro)
        if rc != 0:
            mensaje = f"{descripcion or comando[0]} termino con codigo {rc} en {segundos:.1f} s"
            if tolerar_error:
                self.avisar(mensaje)
            else:
                self.avisos.append(mensaje)
                self.log(f"  FALLO: {mensaje}")
        else:
            self.log(f"    -> rc=0 en {segundos:.1f} s")
        return registro

    def medir(self, etiqueta: str):
        """Context manager que mide un bloque interno y lo agrega a comandos."""
        etapa = self
        t0 = time.perf_counter()

        class _M:
            def __enter__(self_inner):
                return self_inner

            def __exit__(self_inner, *exc):
                segundos = time.perf_counter() - t0
                etapa.comandos.append({"descripcion": etiqueta, "interno": True,
                                       "segundos": round(segundos, 2),
                                       "rc": 0 if exc[0] is None else 1})
                etapa.log(f"    -> {etiqueta}: {segundos:.1f} s")
                return False

        return _M()

    # -------------------------------------------------------------- productos y cotejo
    def producto(self, ruta: Path, nota: str = "", con_sha: bool = True) -> dict:
        """Registra un producto de la etapa (existe o no) para el reporte."""
        ficha = info_archivo(Path(ruta), con_sha=con_sha)
        if nota:
            ficha["nota"] = nota
        self.productos.append(ficha)
        if ficha.get("existe"):
            filas_txt = f" filas={ficha['filas']}" if ficha.get("filas") is not None else ""
            self.log(f"    producto: {Path(ruta).name}{filas_txt} ({ficha['bytes']} bytes)")
        else:
            self.avisar(f"producto esperado ausente: {ruta}")
        return ficha

    def comparar(self, etiqueta: str, nueva: Path, referencia: Path,
                 con_sha: bool = True) -> dict:
        """Compara un producto recien generado contra el producto ya existente (ola 1)."""
        nueva, referencia = Path(nueva), Path(referencia)
        fn = info_archivo(nueva, con_sha=con_sha)
        fr = info_archivo(referencia, con_sha=con_sha)
        if not fn.get("existe"):
            estado = "sin_producto_nuevo"
        elif not fr.get("existe"):
            estado = "sin_referencia"
        elif con_sha and fn.get("sha256") == fr.get("sha256"):
            estado = "identico"
        else:
            estado = "difiere"
        reg = {
            "etiqueta": etiqueta,
            "producto_nuevo": str(nueva),
            "referencia": str(referencia),
            "estado": estado,
            "filas_nuevo": fn.get("filas"),
            "filas_referencia": fr.get("filas"),
            "bytes_nuevo": fn.get("bytes"),
            "bytes_referencia": fr.get("bytes"),
            "sha_nuevo": fn.get("sha256"),
            "sha_referencia": fr.get("sha256"),
        }
        self.comparaciones.append(reg)
        detalle = f"filas {fn.get('filas')} vs {fr.get('filas')}"
        self.log(f"    cotejo {etiqueta}: {estado} ({detalle})")
        return reg

    # ---------------------------------------------------------------- argumentos/reporte
    def argumentos(self, descripcion: str = "") -> argparse.ArgumentParser:
        """Parser con los argumentos comunes: --run-dir y --dry-run."""
        ap = argparse.ArgumentParser(
            description=f"[{self.numero}] {self.titulo}. {descripcion}".strip())
        ap.add_argument("--run-dir", default=str(self.run_dir),
                        help=f"directorio de la corrida (default: {self.run_dir})")
        ap.add_argument("--dry-run", action="store_true",
                        help="lista lo que haria, sin ejecutar ni escribir productos")
        return ap

    def usar(self, args) -> "Etapa":
        """Toma los valores parseados (--run-dir, --dry-run) y abre el log de la etapa."""
        self.run = Path(args.run_dir)
        self.dry_run = bool(args.dry_run)
        self.directorio.mkdir(parents=True, exist_ok=True)
        self.log("=" * 78)
        self.log(f"ETAPA {self.numero} - {self.titulo}")
        self.log(f"ticket de respaldo: {self.ticket}"
                 + ("  [etapa pesada]" if self.pesada else ""))
        self.log(f"inicio: {datetime.now().isoformat(timespec='seconds')}")
        self.log(f"directorio de corrida: {self.run_dir}")
        if self.dry_run:
            self.log("MODO --dry-run: no se ejecuta nada ni se escriben productos")
        return self

    def terminado(self) -> str:
        """Estado de la etapa: FALLO si hubo avisos con error, si no OK/SIMULADO."""
        if self.estado_manual:
            return self.estado_manual
        if self.dry_run:
            return "SIMULADO"
        if any(a for a in self.avisos):
            return "PARCIAL"
        return "OK"

    def terminar(self, estado: str = None, codigo_fallo: int = 1) -> int:
        """Escribe reporte.json, imprime el resumen de la etapa y devuelve el exit code."""
        if estado:
            self.estado_manual = estado
        estado = self.terminado()
        segundos = time.perf_counter() - self.inicio
        reporte = {
            "etapa": f"{self.numero}_{self.nombre}",
            "titulo": self.titulo,
            "ticket": self.ticket,
            "pesada": self.pesada,
            "estado": estado,
            "dry_run": self.dry_run,
            "inicio": datetime.fromtimestamp(time.time() - segundos).isoformat(timespec="seconds"),
            "fin": datetime.now().isoformat(timespec="seconds"),
            "segundos": round(segundos, 2),
            "comandos": self.comandos,
            "numeros": self.numeros,
            "productos": self.productos,
            "comparaciones": self.comparaciones,
            "avisos": self.avisos,
            "advertencias": self.advertencias,
            "procedencias": self.procedencias,
            "notas": self.haberes,
            "plan": self.plan,
            "entorno": {
                "python": str(PYTHON),
                "raiz_local": str(RAIZ),
                "proyecto": str(PROYECTO),
                "copia": str(COPIA),
            },
        }
        destino = self.directorio / "reporte.json"
        destino.write_text(json.dumps(reporte, indent=2, ensure_ascii=False), encoding="utf-8")

        self.log("")
        self.log(f"== ETAPA {self.numero} {estado} en {segundos:.1f} s")
        for k, v in self.numeros.items():
            self.log(f"   {k}: {_fmt(v)}")
        for a in self.advertencias:
            self.log(f"   ADVERTENCIA (no afecta el estado): {a}")
        for a in self.avisos:
            self.log(f"   AVISO: {a}")
        self.log(f"== reporte: {destino}")
        if estado in ("OK", "SIMULADO"):
            return 0
        if estado == "PARCIAL":
            return 2          # corrio, pero dejo algo pendiente: no es lo mismo que fallar
        return codigo_fallo


# ---------------------------------------------------------------------------
# Modo --dry-run: las etapas que necesitan listar planes antes de ejecutar
# ---------------------------------------------------------------------------
def exigir(camino: Path, que_es: str) -> None:
    """Corta con un mensaje util si falta un insumo imprescindible de la etapa."""
    if not Path(camino).exists():
        raise SystemExit(
            f"FALTA {que_es}: {camino}\n"
            f"  -> correr primero `python pipeline/00_verificar_insumos.py` para ver que falta."
        )


def python_ok() -> bool:
    import importlib.util

    return Path(PYTHON).is_file() and os.access(PYTHON, os.X_OK)


def version_entorno() -> dict:
    """Version del interprete y de las librerias clave, para dejar constancia en el reporte."""
    try:
        import pandas
        import numpy

        return {"python": str(PYTHON), "pandas": pandas.__version__,
                "numpy": numpy.__version__}
    except Exception as e:  # pragma: no cover
        return {"python": str(PYTHON), "error": repr(e)}


def copiar_productos(origenes: list, destino: Path, etiqueta: str = "") -> list:
    """Copia productos ajenos dentro del directorio de corrida (nunca al reves).

    Salta los archivos que ya estan en el destino: copiar un archivo sobre si mismo levanta
    SameFileError y haria fallar la etapa sin motivo.
    """
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    copiados = []
    for o in origenes:
        o = Path(o)
        if not o.is_file():
            continue
        d = destino / o.name
        if o.resolve() == d.resolve():
            continue
        shutil.copy2(o, d)
        copiados.append(d)
    return copiados


def imprimir_tabla(filas_tabla: list, encabezados: list) -> None:
    """Tabla simple de texto para los resumenes por consola."""
    anchos = [len(h) for h in encabezados]
    for f in filas_tabla:
        for i, c in enumerate(f):
            anchos[i] = max(anchos[i], len(str(c)))
    print("  " + " | ".join(h.ljust(anchos[i]) for i, h in enumerate(encabezados)))
    print("  " + "-+-".join("-" * a for a in anchos))
    for f in filas_tabla:
        print("  " + " | ".join(str(c).ljust(anchos[i]) for i, c in enumerate(f)))


def main_stub(etapa: Etapa) -> int:
    """Ayuda para etapas sin logica (no se usa hoy, se deja para extensiones)."""
    ap = etapa.argumentos()
    return etapa.usar(ap.parse_args()).terminar()
