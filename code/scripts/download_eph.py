"""
Descarga de microdatos trimestrales de la EPH (INDEC) para este trabajo.

Baja los ZIP oficiales de la EPH continua, verifica que el ZIP este integro y deja
las dos bases (individual y hogar) en `eph/ondas/<AAAA>_T<n>/`, que es la estructura
que espera `eph/cruce_CNO_CIUO08_v3.ipynb`.

Solo usa la biblioteca estandar, no necesita instalar nada.

Sobre los nombres, porque es un dolor de cabeza real del INDEC:
    - El nombre de los archivos DENTRO del ZIP cambia de onda en onda: aparece
      `usu_individual_t118.xls`, `USU_individual_t219.xls`, `usu_Individual_T419.xls`
      y hasta `EPH_usu_individual_T420.xlsx`. Por eso el emparejamiento es por
      subcadena y sin distinguir mayusculas ("individual" / "hogar"), no por nombre fijo.
    - 2018_T1 a 2019_T4 vienen en formato Excel viejo (.xls, OLE2) y desde 2020_T1
      en .xlsx. Este script normaliza el nombre y detecta el formato real leyendo los
      primeros bytes del archivo, asi que el nombre final siempre refleja el contenido:
      `usu_individual_T118.xls`, `usu_individual_T120.xlsx`, etc.

Uso:
    python scripts/descargar_eph.py                      # 2018Q1 a 2025Q4
    python scripts/descargar_eph.py --desde 2016Q1        # incluye 2016-2017
    python scripts/descargar_eph.py --solo-faltantes      # saltea las ondas completas
    python scripts/descargar_eph.py --listar              # no baja nada, verifica URLs
    python scripts/descargar_eph.py --normalizar          # renombra lo ya bajado
    python scripts/descargar_eph.py --verificar           # controla lo ya bajado

Estructura de salida:
    eph/ondas/2024_T1/usu_individual_T124.xlsx
    eph/ondas/2024_T1/usu_hogar_T124.xlsx
    eph/salidas/ondas_descargadas.csv   (manifiesto: URL, bytes, sha256, archivos)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

# ----------------------------------------------------------------------------
# Configuracion
# ----------------------------------------------------------------------------

RAIZ_POR_DEFECTO = Path(__file__).resolve().parent.parent
ONDA_POR_DEFECTO = RAIZ_POR_DEFECTO / "eph" / "ondas"
MANIFIESTO_POR_DEFECTO = RAIZ_POR_DEFECTO / "eph" / "salidas" / "ondas_descargadas.csv"

# INDEC cambio el nombre del ZIP en 2016: hasta 2015 es EPH_usuarios_*, desde 2016
# es EPH_usu_*. Se prueban los dos patrones por las dudas.
BASE = "https://www.indec.gob.ar/ftp/cuadros/menusuperior/eph"
PATRONES = [
    "{base}/EPH_usu_{q}_Trim_{anio}_xls.zip",
    "{base}/EPH_usuarios_{q}_Trim_{anio}_xls.zip",
]

# Las dos bases que interesan, por subcadena y en minusculas. Los ZIP tambien traen
# el diseno de registro en PDF, que no se usa.
CLAVES = ("individual", "hogar")
EXTENSIONES = (".xlsx", ".xls", ".csv", ".txt", ".dta", ".sav")

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) descargar_eph.py"
REINTENTOS = 3
TIMEOUT = 300


# ----------------------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------------------

def ondas_entre(desde: tuple[int, int], hasta: tuple[int, int]) -> list[tuple[int, int]]:
    """Lista de (anio, trimestre) inclusive, en orden cronologico."""
    a, q = desde
    a2, q2 = hasta
    salida = []
    while (a, q) <= (a2, q2):
        salida.append((a, q))
        q += 1
        if q == 5:
            a, q = a + 1, 1
    return salida


def parsear_trimestre(texto: str) -> tuple[int, int]:
    """'2024Q1' o '2024T1' -> (2024, 1)."""
    limpio = texto.upper().replace("T", "Q")
    if "Q" not in limpio:
        raise argparse.ArgumentTypeError(f"Trimestre invalido: {texto} (usar 2024Q1)")
    anio, q = limpio.split("Q")
    return int(anio), int(q)


def carpeta_onda(anio: int, q: int) -> str:
    return f"{anio}_T{q}"


def sufijo(anio: int, q: int) -> str:
    """2024,1 -> '124' (el INDEC usa el ultimo digito del anio en el nombre del archivo)."""
    return f"T{q}{anio % 100:02d}"


def url_candidatas(anio: int, q: int) -> list[str]:
    return [p.format(base=BASE, q=q, anio=anio) for p in PATRONES]


def pedir(url: str, metodo: str = "GET"):
    req = urllib.request.Request(url, method=metodo, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(req, timeout=TIMEOUT)


def existe(url: str) -> bool:
    """HEAD y, si el servidor no lo soporta, GET abortado enseguida."""
    try:
        with pedir(url, "HEAD"):
            return True
    except urllib.error.HTTPError as e:
        if e.code == 405:
            try:
                with pedir(url):
                    return True
            except Exception:
                return False
        return False
    except Exception:
        return False


def sha256(ruta: Path, bloque: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        while chunk := f.read(bloque):
            h.update(chunk)
    return h.hexdigest()


def formato_real(head: bytes) -> str:
    """Extension a partir de los primeros bytes, no del nombre del archivo."""
    if head[:2] == b"PK":
        return ".xlsx"
    if head[:4] == b"\xd0\xcf\x11\xe0":
        return ".xls"
    return ""


def descargar(url: str, destino: Path) -> int:
    """Baja con reintentos. Devuelve los bytes escritos."""
    for intento in range(1, REINTENTOS + 1):
        try:
            with pedir(url) as r, destino.open("wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            return destino.stat().st_size
        except Exception as e:
            if intento == REINTENTOS:
                raise
            espera = 5 * intento
            print(f"      reintento {intento}/{REINTENTOS - 1} en {espera}s ({e})")
            time.sleep(espera)
    raise RuntimeError("inalcanzable")


def elegir_miembros(z: zipfile.ZipFile) -> dict[str, zipfile.ZipInfo]:
    """Mapea 'individual'/'hogar' -> miembro del ZIP, sin depender del nombre exacto."""
    elegidos: dict[str, zipfile.ZipInfo] = {}
    for info in z.infolist():
        if info.is_dir():
            continue
        nombre = Path(info.filename).name.lower()
        if Path(nombre).suffix not in EXTENSIONES:
            continue
        for clave in CLAVES:
            if clave in nombre and clave not in elegidos:
                elegidos[clave] = info
    return elegidos


def extraer(zip_path: Path, destino: Path, s: str) -> tuple[list[str], list[str]]:
    """Verifica el ZIP y extrae individual y hogar con nombre canonico.

    Devuelve (archivos_escritos, claves_faltantes).
    """
    with zipfile.ZipFile(zip_path) as z:
        if z.testzip() is not None:
            raise zipfile.BadZipFile(f"{zip_path.name} esta corrupto")
        elegidos = elegir_miembros(z)
        if not elegidos:
            raise zipfile.BadZipFile(
                f"{zip_path.name} no trae ninguna base reconocible "
                f"(miembros: {[Path(i.filename).name for i in z.infolist()]})"
            )
        destino.mkdir(parents=True, exist_ok=True)
        escritos = []
        for clave in CLAVES:
            info = elegidos.get(clave)
            if info is None:
                continue
            with z.open(info) as origen:
                head = origen.read(8)
                ext = formato_real(head) or Path(info.filename).suffix.lower()
                salida_path = destino / f"usu_{clave}_{s}{ext}"
                with salida_path.open("wb") as salida:
                    salida.write(head)
                    shutil.copyfileobj(origen, salida, 1 << 20)
            escritos.append(salida_path.name)
        faltantes = [c for c in CLAVES if c not in elegidos]
        return escritos, faltantes


def archivos_onda(carpeta: Path, s: str) -> dict[str, Path]:
    """Archivos canonicos presentes en la carpeta de una onda."""
    encontrados = {}
    for clave in CLAVES:
        for ruta in sorted(carpeta.glob(f"usu_{clave}_{s}.*")):
            if ruta.suffix.lower() in EXTENSIONES and ruta.stat().st_size > 0:
                encontrados[clave] = ruta
                break
    return encontrados


def onda_completa(carpeta: Path, anio: int, q: int) -> list[str] | None:
    """Nombres de archivo si la onda tiene las dos bases, None si falta alguna."""
    if not carpeta.is_dir():
        return None
    encontrados = archivos_onda(carpeta, sufijo(anio, q))
    if len(encontrados) == len(CLAVES):
        return [p.name for p in encontrados.values()]
    return None


# ----------------------------------------------------------------------------
# Acciones
# ----------------------------------------------------------------------------

def accion_listar(ondas, manifiesto_previo: dict) -> None:
    print(f"Verificando disponibilidad de {len(ondas)} ondas en INDEC\n")
    print(f"{'onda':<10} {'estado':<14} url")
    faltantes = 0
    for anio, q in ondas:
        if manifiesto_previo.get(carpeta_onda(anio, q), {}).get("estado") == "no disponible":
            print(f"{carpeta_onda(anio, q):<10} {'sin publicar':<14} -")
            faltantes += 1
            continue
        encontrada = None
        for url in url_candidatas(anio, q):
            if existe(url):
                encontrada = url
                break
        estado = "OK" if encontrada else "NO DISPONIBLE"
        print(f"{carpeta_onda(anio, q):<10} {estado:<14} {encontrada or '-'}")
        if not encontrada:
            faltantes += 1
    print(f"\n{len(ondas) - faltantes} disponibles, {faltantes} sin publicar.")


def accion_verificar(ondas, ondas_dir: Path) -> int:
    print(f"Controlando {len(ondas)} ondas en {ondas_dir}\n")
    problemas = 0
    for anio, q in ondas:
        nombre = carpeta_onda(anio, q)
        carpeta = ondas_dir / nombre
        s = sufijo(anio, q)
        if not carpeta.is_dir():
            print(f"  [FALTA    ] {nombre}")
            problemas += 1
            continue
        encontrados = archivos_onda(carpeta, s)
        faltan = [c for c in CLAVES if c not in encontrados]
        if faltan:
            print(f"  [INCOMPLETA] {nombre}  falta {' y '.join(faltan)}")
            problemas += 1
            continue
        detalle = ", ".join(f"{p.name} {p.stat().st_size / 1e6:.1f} MB"
                            for p in encontrados.values())
        print(f"  [OK       ] {nombre}  {detalle}")
    print(f"\n{len(ondas) - problemas} ondas completas, {problemas} con problemas.")
    return problemas


def accion_normalizar(ondas, ondas_dir: Path) -> int:
    """Renombra los archivos ya bajados al nombre canonico, sin volver a descargar."""
    print(f"Normalizando nombres en {ondas_dir}\n")
    cambios = 0
    for anio, q in ondas:
        nombre = carpeta_onda(anio, q)
        carpeta = ondas_dir / nombre
        if not carpeta.is_dir():
            continue
        s = sufijo(anio, q)
        movidos = []
        for clave in CLAVES:
            candidatos = [p for p in carpeta.iterdir()
                          if p.is_file() and clave in p.name.lower()
                          and p.name.lower().startswith("usu")
                          and p.suffix.lower() in EXTENSIONES
                          and not p.name.startswith(f"usu_{clave}_{s}.")]
            for ruta in candidatos:
                with ruta.open("rb") as f:
                    ext = formato_real(f.read(8)) or ruta.suffix.lower()
                destino = carpeta / f"usu_{clave}_{s}{ext}"
                if destino.exists():
                    ruta.unlink()          # duplicado del mismo archivo
                else:
                    ruta.rename(destino)
                movidos.append(f"{ruta.name} -> {destino.name}")
                cambios += 1
        if movidos:
            print(f"  {nombre}: " + "; ".join(movidos))
    print(f"\n{cambios} archivos renombrados." if cambios else "\nNada para renombrar.")
    return 0


def accion_descargar(ondas, ondas_dir: Path, manifiesto_path: Path,
                     solo_faltantes: bool, staging: Path) -> int:
    filas = []
    fallos = 0
    t0 = time.time()

    for i, (anio, q) in enumerate(ondas, 1):
        nombre = carpeta_onda(anio, q)
        destino = ondas_dir / nombre
        s = sufijo(anio, q)
        prefijo = f"[{i:>2}/{len(ondas)}] {nombre}"

        if solo_faltantes:
            ya = onda_completa(destino, anio, q)
            if ya:
                print(f"{prefijo}  ya estaba, se saltea")
                filas.append(dict(onda=nombre, estado="existente", url="", bytes="",
                                  sha256="", archivos=";".join(ya)))
                continue

        url_usada, zip_path, bytes_desc = None, None, 0
        for url in url_candidatas(anio, q):
            zip_path = staging / f"{nombre}.zip"
            try:
                bytes_desc = descargar(url, zip_path)
                url_usada = url
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    continue
                raise
            except Exception as e:
                print(f"{prefijo}  error bajando {url}: {e}")
                continue

        if not url_usada:
            print(f"{prefijo}  NO DISPONIBLE en INDEC")
            filas.append(dict(onda=nombre, estado="no disponible", url="", bytes="",
                              sha256="", archivos=""))
            fallos += 1
            continue

        try:
            digest = sha256(zip_path)
            archivos, faltantes = extraer(zip_path, destino, s)
        except Exception as e:
            print(f"{prefijo}  error al extraer: {e}")
            filas.append(dict(onda=nombre, estado="error", url=url_usada,
                              bytes=bytes_desc, sha256="", archivos=str(e)[:200]))
            fallos += 1
            zip_path.unlink(missing_ok=True)
            continue

        zip_path.unlink(missing_ok=True)
        if faltantes:
            print(f"{prefijo}  {bytes_desc / 1e6:6.1f} MB  ->  {', '.join(archivos)}"
                  f"  (FALTA {' y '.join(faltantes)})")
            filas.append(dict(onda=nombre, estado=f"incompleta: falta {','.join(faltantes)}",
                              url=url_usada, bytes=bytes_desc, sha256=digest,
                              archivos=";".join(archivos)))
            fallos += 1
        else:
            print(f"{prefijo}  {bytes_desc / 1e6:6.1f} MB  ->  {', '.join(archivos)}")
            filas.append(dict(onda=nombre, estado="descargada", url=url_usada,
                              bytes=bytes_desc, sha256=digest, archivos=";".join(archivos)))

    manifiesto_path.parent.mkdir(parents=True, exist_ok=True)
    with manifiesto_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["onda", "estado", "url", "bytes", "sha256", "archivos"])
        w.writeheader()
        w.writerows(filas)

    ok = [f for f in filas if f["estado"] in ("descargada", "existente")]
    total_gb = sum(int(f["bytes"]) for f in filas if f["bytes"]) / 1e9
    print(f"\n{len(ok)}/{len(ondas)} ondas completas en {ondas_dir}")
    print(f"{total_gb:.2f} GB bajados en {(time.time() - t0) / 60:.1f} min")
    print(f"manifiesto: {manifiesto_path}")
    if fallos:
        print(f"ATENCION: {fallos} ondas sin completar (ver manifiesto)")
    return fallos


# ----------------------------------------------------------------------------

def main() -> int:
    p = argparse.ArgumentParser(description="Descarga de microdatos trimestrales de la EPH")
    p.add_argument("--desde", type=parsear_trimestre, default=(2018, 1),
                   help="primer trimestre, ej. 2018Q1 (por defecto 2018Q1)")
    p.add_argument("--hasta", type=parsear_trimestre, default=(2025, 4),
                   help="ultimo trimestre, ej. 2025Q4 (por defecto 2025Q4)")
    p.add_argument("--destino", type=Path, default=ONDA_POR_DEFECTO,
                   help=f"carpeta de ondas (por defecto {ONDA_POR_DEFECTO})")
    p.add_argument("--manifiesto", type=Path, default=MANIFIESTO_POR_DEFECTO)
    p.add_argument("--staging", type=Path, default=None,
                   help="carpeta temporal para los ZIP (por defecto, temporal del sistema)")
    p.add_argument("--solo-faltantes", action="store_true",
                   help="saltea las ondas que ya tienen las dos bases")
    p.add_argument("--listar", action="store_true",
                   help="no baja nada: verifica que URLs responden")
    p.add_argument("--normalizar", action="store_true",
                   help="renombra al nombre canonico lo ya descargado")
    p.add_argument("--verificar", action="store_true",
                   help="controla las ondas ya descargadas y sale")
    args = p.parse_args()

    ondas = ondas_entre(args.desde, args.hasta)
    anios = sorted({a for a, _ in ondas})
    print(f"EPH: {len(ondas)} trimestres ({anios[0]}-{anios[-1]}) -> {args.destino}\n")

    if args.verificar:
        return 1 if accion_verificar(ondas, args.destino) else 0

    if args.normalizar:
        return accion_normalizar(ondas, args.destino)

    if args.listar:
        previo = {}
        if args.manifiesto.is_file():
            with args.manifiesto.open(encoding="utf-8") as f:
                previo = {r["onda"]: r for r in csv.DictReader(f)}
        accion_listar(ondas, previo)
        return 0

    staging = args.staging or Path(tempfile.mkdtemp(prefix="eph_zip_"))
    staging.mkdir(parents=True, exist_ok=True)
    print(f"staging: {staging}\n")
    return 1 if accion_descargar(ondas, args.destino, args.manifiesto,
                                 args.solo_faltantes, staging) else 0


if __name__ == "__main__":
    sys.exit(main())
