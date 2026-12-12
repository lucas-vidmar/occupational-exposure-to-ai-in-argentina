# -*- coding: utf-8 -*-
"""
_aislamiento.py - carga un script existente y redirige sus constantes de destino.

Para que sirve
--------------
Dos de los scripts de la ola 1 escriben en lugares que el pipeline no debe tocar:

  * `avances/VID-12/cobertura_por_onda_vid12.py` escribe en `eph/salidas/` del proyecto
    (carpeta de productos del usuario: el pipeline tiene prohibido escribir ahi).
  * `~/tesis-agentes/VID-23/script_panel.py` reescribe el panel compartido de VID-23,
    que otros agentes estan leyendo mientras corre este pipeline.

Como se resuelve sin editar nada
--------------------------------
Este modulo carga el script como modulo (con importlib, sin ejecutar su bloque
`__main__`), reemplaza EN MEMORIA las constantes de destino por rutas dentro del
directorio de corrida y recien entonces llama a su `main()`. El archivo en disco no se
modifica: la sustitucion vive solo en el proceso del pipeline. Es el mecanismo minimo
para poder correr esos dos scripts con aislamiento; para el resto de las etapas alcanza
con los argumentos que los scripts ya aceptan (--panel, carpeta de destino).

Si el script deja de exponer la constante (o la mueve), la sustitucion falla con un
mensaje explicito en vez de escribir en el lugar equivocado.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def cargar(ruta: Path, nombre_modulo: str):
    """Importa un .py por ruta, sin ejecutar su bloque __main__."""
    ruta = Path(ruta)
    if not ruta.is_file():
        raise FileNotFoundError(f"no existe el script a aislar: {ruta}")
    spec = importlib.util.spec_from_file_location(nombre_modulo, ruta)
    if spec is None or spec.loader is None:
        raise ImportError(f"no se pudo cargar {ruta} como modulo")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nombre_modulo] = mod
    spec.loader.exec_module(mod)   # solo definiciones: el trabajo esta en main()
    return mod


def sustituir(mod, sustituciones: dict) -> None:
    """Reemplaza constantes de destino del modulo por rutas del directorio de corrida."""
    faltantes = [n for n in sustituciones if not hasattr(mod, n)]
    if faltantes:
        raise AttributeError(
            f"el script {mod.__file__} ya no define {faltantes}: el aislamiento del pipeline "
            f"quedo desactualizado. Revisar pipeline/_aislamiento.py antes de correrlo, "
            f"para no escribir en la ruta equivocada."
        )
    for nombre, valor in sustituciones.items():
        viejo = getattr(mod, nombre)
        valor = Path(valor)
        valor.parent.mkdir(parents=True, exist_ok=True)
        setattr(mod, nombre, valor)
        print(f"  [aislamiento] {nombre}: {viejo}  ->  {valor}", flush=True)


def ejecutar_main(mod, argv: list):
    """Llama a mod.main() con el argv indicado y devuelve su codigo de salida."""
    if not hasattr(mod, "main"):
        raise AttributeError(f"el script {mod.__file__} no expone main(): no se puede aislar")
    previo = sys.argv
    sys.argv = [str(a) for a in argv]
    try:
        resultado = mod.main()
    finally:
        sys.argv = previo
    return 0 if resultado is None else int(resultado)
