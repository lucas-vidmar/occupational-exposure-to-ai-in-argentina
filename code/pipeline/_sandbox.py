# -*- coding: utf-8 -*-
"""
_sandbox.py - ejecuta un script de ticket SIN editarlo, redirigiendo sus rutas de lectura y
escritura EN MEMORIA.

Para que hace falta
-------------------
`_aislamiento.py` resuelve los scripts que exponen un `main()` y guardan sus rutas en
constantes: se sustituyen las constantes y se llama a `main()`. Pero `avances/VID-17/
repro_fig4_pizzinelli.py` y `fig_pizzinelli_fig4.py` son scripts con codigo a nivel de
modulo (no tienen `main()`): leen los insumos y escriben sus productos mientras se importan,
con las rutas calculadas al vuelo. No se pueden sustituir antes de que corran y el pipeline
tiene prohibido editarlos.

Este modulo los corre con un parche de proceso: se envuelven las funciones de E/S de pandas
y de matplotlib para que una ruta que empieza con un prefijo declarado se resuelva contra
otro directorio. Solo se redirige lo que matchea un prefijo; el resto del mundo queda igual.
La sustitucion vive solo en el proceso del pipeline y queda impresa en el log.

Uso
---
    import _sandbox as SB
    rc = SB.ejecutar(script,
                     lectura={MATRIZ_UNA_ONDA: MATRIZ_DOS_ONDAS},
                     escritura={VID17_SALIDAS: ETAPA.directorio},
                     cwd=script.parent, log=ETAPA.log)
"""
from __future__ import annotations

from pathlib import Path


def _redirigir(ruta, mapa: dict):
    """Devuelve la ruta sustituida si matchea un prefijo del mapa; si no, la ruta original."""
    if ruta is None or not mapa:
        return ruta
    if not isinstance(ruta, (str, Path)):
        return ruta            # file-like: no se toca
    s = str(ruta)
    for viejo, nuevo in mapa.items():
        if s == viejo:
            return nuevo
        if s.startswith(viejo.rstrip("/") + "/"):
            return str(nuevo) + s[len(viejo.rstrip("/")):]
    return ruta


def ejecutar(script: Path, lectura: dict = None, escritura: dict = None,
             cwd: Path = None, log=None, argv: list = None) -> int:
    """Corre el script con las redirecciones pedidas. Devuelve 0 si no levanto excepcion.

    `lectura` y `escritura` son mapas {prefijo_viejo: prefijo_nuevo}. Se redirigen las
    lecturas (pandas.read_csv/read_excel/read_parquet) y las escrituras (DataFrame.to_csv/
    to_parquet, Figure.savefig, Path.write_text, Path.mkdir, numpy.save).

    `argv` reemplaza a sys.argv durante la ejecucion: los scripts a nivel de modulo suelen leer
    sys.argv al arrancar (por ejemplo 03bis lee B y N_PARTICIONES como argumentos posicionales)
    y sin esto verian el argv del pipeline, no el suyo.
    """
    import os
    import sys
    from pathlib import Path as _Path

    import numpy as np
    import pandas as pd
    import matplotlib.figure as mfig

    lectura = {str(k): str(v) for k, v in (lectura or {}).items()}
    escritura = {str(k): str(v) for k, v in (escritura or {}).items()}
    for v in escritura.values():
        Path(v).mkdir(parents=True, exist_ok=True)

    def decir(texto: str) -> None:
        if log:
            log(texto)
        else:
            print(texto, flush=True)

    for k, v in lectura.items():
        decir(f"  [sandbox] lee    {k}  ->  {v}")
    for k, v in escritura.items():
        decir(f"  [sandbox] escribe {k}  ->  {v}")

    orig = {
        "read_csv": pd.read_csv,
        "read_excel": pd.read_excel,
        "read_parquet": pd.read_parquet,
        "to_csv": pd.DataFrame.to_csv,
        "to_parquet": pd.DataFrame.to_parquet,
        "savefig": mfig.Figure.savefig,
        "write_text": _Path.write_text,
        "mkdir": _Path.mkdir,
        "np_save": np.save,
    }

    def read_csv(filepath_or_buffer, *a, **kw):
        return orig["read_csv"](_redirigir(filepath_or_buffer, lectura), *a, **kw)

    def read_excel(io, *a, **kw):
        return orig["read_excel"](_redirigir(io, lectura), *a, **kw)

    def read_parquet(path, *a, **kw):
        return orig["read_parquet"](_redirigir(path, lectura), *a, **kw)

    def to_csv(self, path_or_buf=None, *a, **kw):
        return orig["to_csv"](self, _redirigir(path_or_buf, escritura), *a, **kw)

    def to_parquet(self, path=None, *a, **kw):
        return orig["to_parquet"](self, _redirigir(path, escritura), *a, **kw)

    def savefig(self, fname, *a, **kw):
        return orig["savefig"](self, _redirigir(fname, escritura), *a, **kw)

    def write_text(self, data, *a, **kw):
        """Path.write_text redirigido: los scripts a nivel de modulo escriben asi sus JSON."""
        nuevo = _redirigir(self, escritura)
        if str(nuevo) != str(self):
            nuevo = _Path(nuevo)
            nuevo.parent.mkdir(parents=True, exist_ok=True)
        return orig["write_text"](nuevo, data, *a, **kw)

    def mkdir(self, *a, **kw):
        """Path.mkdir redirigido: el script crea su carpeta de destino antes de escribir."""
        return orig["mkdir"](_Path(_redirigir(self, escritura)), *a, **kw)

    def np_save(file_, *a, **kw):
        """numpy.save redirigido: algunos scripts dejan intermedios (.npy) fuera del run."""
        return orig["np_save"](_redirigir(file_, escritura), *a, **kw)

    pd.read_csv, pd.read_excel, pd.read_parquet = read_csv, read_excel, read_parquet
    pd.DataFrame.to_csv, pd.DataFrame.to_parquet = to_csv, to_parquet
    mfig.Figure.savefig = savefig
    _Path.write_text, _Path.mkdir = write_text, mkdir
    np.save = np_save

    previo = None
    argv_previo = None
    try:
        if cwd is not None:
            previo = os.getcwd()
            os.chdir(str(cwd))
        if argv is not None:
            argv_previo = sys.argv
            sys.argv = [str(a) for a in argv]
        fuente = Path(script).read_text(encoding="utf-8")
        contexto = {"__name__": "__main__", "__file__": str(script), "__builtins__": __builtins__}
        exec(compile(fuente, str(script), "exec"), contexto)
        return 0
    except SystemExit as e:                      # el script termina con sys.exit(...)
        return int(e.code) if isinstance(e.code, int) else (0 if e.code is None else 1)
    except Exception as e:                       # noqa: BLE001 - se reporta, no se propaga
        import traceback

        decir(f"  [sandbox] EXCEPCION en {Path(script).name}: {type(e).__name__}: {e}")
        for linea in traceback.format_exc().splitlines()[-6:]:
            decir(f"    {linea}")
        return 1
    finally:
        pd.read_csv, pd.read_excel, pd.read_parquet = (orig["read_csv"], orig["read_excel"],
                                                       orig["read_parquet"])
        pd.DataFrame.to_csv, pd.DataFrame.to_parquet = orig["to_csv"], orig["to_parquet"]
        mfig.Figure.savefig = orig["savefig"]
        _Path.write_text, _Path.mkdir = orig["write_text"], orig["mkdir"]
        np.save = orig["np_save"]
        if argv_previo is not None:
            sys.argv = argv_previo
        if previo is not None:
            os.chdir(previo)
