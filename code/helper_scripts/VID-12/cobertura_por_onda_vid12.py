"""
VID-12 - Test de estabilidad temporal del clasificador CNO por onda (2015-2025).

Pregunta del ticket: la cobertura del crosswalk CNO-2001 -> CIUO-08 cae de 99,3 % (2015 T2,
onda donde se estimo el crosswalk) a 95,2 % (2022 T2), y el notebook marca la diferencia con
advertencia. Este script corre la misma logica de `asignar_empleo_a_ciuo` del notebook
(cruce_CNO_CIUO08_v3.ipynb, Parte 5.0) sobre TODAS las ondas disponibles, tabula la cobertura
del empleo ponderado onda por onda, distingue el escenario principal (todos los codigos del
crosswalk validado) de la variante de robustez (solo codigos `confiable`), identifica caidas
abruptas de cobertura y deja documentada la ventana pre-tratamiento viable para el panel.

Reglas del proyecto respetadas:
  - Base: `matriz_CNO_CIUO_probabilidad.csv` (matriz larga VALIDADA, nunca la cruda).
  - Asignacion fraccional: se reusa la logica de `asignar_empleo_a_ciuo` (reparto del empleo
    ponderado del CNO sobre celdas CIUO-08 por `probabilidad`), no un promedio de scores.
  - Umbral unico del proyecto: retencion >= 0.80 y n_obs >= 10 -> columna `confiable`.
    No se define ningun umbral nuevo.
  - Codigos de ocupacion siempre `.astype(str).str.strip().str.zfill(5)`.
  - Cobertura ponderada por `PONDERA` de la EPH, nunca conteos simples.

Fuente de datos: parquet por onda generados por `scripts/ondas_a_parquet.py`
(/home/lucas/tesis-agentes/_datos/parquet). Se procesa UNA onda a la vez y se escribe el CSV
parcial despues de cada una (restriccion de memoria: ~6 GB con 9 agentes corriendo).

Uso:
    /home/lucas/tesis-agentes/.venv/bin/python cobertura_por_onda_vid12.py
    /home/lucas/tesis-agentes/.venv/bin/python cobertura_por_onda_vid12.py --desde 2024 --hasta 2025

Salidas (nunca sobrescribe archivos del proyecto):
    eph/salidas/cobertura_por_onda_vid12.csv           tabla principal, una fila por onda
    eph/salidas/cobertura_por_onda_vid12_codigos.csv   detalle por codigo CNO x onda
    eph/salidas/fig_cobertura_por_onda_vid12.pdf       serie temporal + quiebres candidatos
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------- rutas
RAIZ = Path("/home/lucas/tesis-agentes")
PARQUET = RAIZ / "_datos" / "parquet"
SALIDAS_COPIA = RAIZ / "copia" / "eph" / "salidas"          # insumos validados
ONEDRIVE = Path("/home/lucas/OneDrive/Documentos/Economia UADE/Tesis")
SALIDAS_OD = ONEDRIVE / "eph" / "salidas"                   # destino de los productos nuevos
MI_CARPETA = RAIZ / "VID-12"

MATRIZ_CSV = SALIDAS_COPIA / "matriz_CNO_CIUO_probabilidad.csv"
CROSSWALK_CSV = SALIDAS_COPIA / "crosswalk_CNO_a_AIOE_validado.csv"
UNIVERSO_CSV = SALIDAS_COPIA / "universo_cno2001.csv"

# El umbral NO es nuevo: es el del notebook (UMBRAL_RETENCION = 0.80 + n_obs >= 10),
# materializado en la columna `confiable` del crosswalk y de la matriz larga.
UMBRAL_ADVERTENCIA_PP = 3.0   # pp de caida entre ondas consecutivas que el notebook ya usa
ONDA_ANCLA = "2015_T2"        # unica onda con doble codificacion (origen del crosswalk)
INICIO_REDISENO_EPH = 2024    # rediseno muestral de la EPH: candidato a quiebre de nivel

# Los tres quiebres candidatos que el ticket pide distinguir, con la fuente de cada uno.
# Los dos primeros NO son la misma cosa: el cambio de cuestionario del individual (177 -> 235
# columnas) ocurre en 2023_T4, un ano antes del rediseno muestral de la EPH.
QUIEBRES_CANDIDATOS = {
    "2018_T4": "publicacion del CNO-2018 y actualizacion del SiCI (ventana 2018-2019)",
    "2019_T1": "publicacion del CNO-2018 y actualizacion del SiCI (ventana 2018-2019)",
    "2023_T4": "cambio de cuestionario del individual (177 -> 235 columnas)",
    "2024_T4": "rediseno muestral de la EPH",
}


def periodo(onda: str) -> str:
    """Regimen del instrumento, para no mezclar niveles entre disenos distintos.

    Cortes verificados en el inventario de columnas (cobertura_por_onda_vid12_columnas.csv):
    2018_T1..2023_T3 traen 177 columnas; desde 2023_T4 traen 235 (cambio de cuestionario);
    el rediseno muestral se aplica desde 2024_T4.
    """
    o = int(onda[:4]) * 10 + int(onda[-1])
    if o < 20234:
        return "cuestionario_viejo_2018T1_2023T3"
    if o < 20244:
        return "cuestionario_nuevo_2023T4_2024T3"
    return "rediseno_EPH_2024T4+"

COLS = ["PP04D_COD", "ESTADO", "PONDERA"]


# ---------------------------------------------------------------- insumos
def cargar_insumos() -> tuple[pd.DataFrame, set[str], set[str], set[str], dict[str, str]]:
    """Devuelve (matriz_validada, cnos_matriz, cnos_confiables, universo, descripcion)."""
    matriz = pd.read_csv(MATRIZ_CSV, sep=";", decimal=",", dtype={"pp04d_cod": str, "pp04d_ciuo": str})
    matriz["pp04d_cod"] = matriz["pp04d_cod"].astype(str).str.strip().str.zfill(5)
    matriz["pp04d_ciuo"] = matriz["pp04d_ciuo"].astype(str).str.strip().str.zfill(4)
    cnos_matriz = set(matriz["pp04d_cod"])

    cw = pd.read_csv(CROSSWALK_CSV, sep=";", decimal=",", dtype={"pp04d_cod": str})
    cw["pp04d_cod"] = cw["pp04d_cod"].astype(str).str.strip().str.zfill(5)
    # coherencia matriz <-> crosswalk en la bandera de confiabilidad (debe ser identica)
    flag_matriz = matriz.drop_duplicates("pp04d_cod").set_index("pp04d_cod")["confiable"].astype(bool)
    flag_cw = cw.set_index("pp04d_cod")["confiable"].astype(bool)
    comunes = flag_matriz.index.intersection(flag_cw.index)
    disc = int((flag_matriz[comunes] != flag_cw[comunes]).sum())
    if disc:
        print(f"AVISO: {disc} codigos con bandera `confiable` distinta entre matriz y crosswalk.")
    cnos_confiables = set(flag_matriz[flag_matriz].index)

    universo = set(pd.read_csv(UNIVERSO_CSV, sep=";", dtype=str)["cno5"].astype(str).str.zfill(5))
    descripcion = (cw.set_index("pp04d_cod")["descripcion"].astype(str).to_dict())

    print(f"matriz validada : {len(matriz):>5} filas, {len(cnos_matriz)} codigos CNO, "
          f"{matriz.pp04d_ciuo.nunique()} celdas CIUO-08")
    print(f"confiables      : {len(cnos_confiables):>5} codigos (retencion >= 0.80 y n_obs >= 10)")
    print(f"universo CNO-2001: {len(universo)} codigos validos segun el clasificador oficial")
    return matriz, cnos_matriz, cnos_confiables, universo, descripcion


# ---------------------------------------------------------------- lectura de una onda
def leer_onda(ruta: Path) -> pd.DataFrame:
    """Lee individual de una onda. Las columnas del parquet son texto (PONDERA aparte)."""
    df = pd.read_parquet(ruta, columns=COLS)
    df = df.rename(columns={c: c.lower() for c in df.columns})
    df["estado"] = pd.to_numeric(df["estado"], errors="coerce")
    df["pondera"] = pd.to_numeric(df["pondera"], errors="coerce")
    return df


def leer_onda_2015(ruta: Path) -> pd.DataFrame:
    """Onda ancla 2015 T2: .sav (INDEC). Solo para la referencia de doble codificacion.

    Ojo: el .sav de 2015 trae los nombres de columna en MINUSCULA y sin sufijo de ano
    (pondera, estado, pp04d_cod), y pyreadstat con usecols en mayuscula devuelve 0 columnas
    sin avisar. Se leen solo 3 columnas para no cargar 173.
    """
    import pyreadstat
    df, _ = pyreadstat.read_sav(str(ruta), usecols=["estado", "pondera", "pp04d_cod"])
    df.columns = [c.lower() for c in df.columns]
    df["estado"] = pd.to_numeric(df["estado"], errors="coerce")
    df["pondera"] = pd.to_numeric(df["pondera"], errors="coerce")
    return df


# Columnas que la Parte 5 del notebook necesita y que por lo tanto tienen que estar presentes
# en TODAS las ondas del panel. Si una onda las pierde, el panel no es comparable aunque la
# cobertura del crosswalk se vea bien.
COLS_CRITICAS = {
    "PP04D_COD": "codigo de ocupacion CNO-2001",
    "ESTADO": "condicion de actividad (1 = ocupado)",
    "PONDERA": "ponderador",
    "PP07H": "proxy de informalidad (aporte jubilatorio, Seccion 5.5)",
    "CAT_OCUP": "categoria ocupacional",
    "PP3E_TOT": "horas trabajadas en la ocupacion principal",
    "P21": "ingreso de la ocupacion principal",
    "TOT_P12": "ingreso total individual",
    "CH06": "edad",
    "NIVEL_ED": "nivel educativo",
    "PP04B_COD": "rama de actividad (CAES)",
    "INTENSI": "intensidad de la ocupacion",
    "CH04": "sexo",
    "REGION": "region",
    "AGLOMERADO": "aglomerado",
}


def inventario_columnas(rutas: list[tuple[str, Path]]) -> pd.DataFrame:
    """
    Chequeo de cuestionario: cuantas columnas trae el individual de cada onda y si estan las
    criticas. Solo lee el esquema del parquet (barato, no carga datos).
    """
    import pyarrow.parquet as pq
    filas = []
    for onda, ruta in rutas:
        if ruta.suffix != ".parquet":
            filas.append(dict(onda=onda, n_columnas=np.nan, formato=ruta.suffix,
                              cols_criticas_presentes=np.nan, cols_criticas_faltantes="(no verificado: .sav)"))
            continue
        try:
            cols = set(pq.read_schema(ruta).names)
        except Exception as e:
            filas.append(dict(onda=onda, n_columnas=np.nan, formato=ruta.suffix,
                              cols_criticas_presentes=np.nan, cols_criticas_faltantes=f"ERROR {e}"))
            continue
        faltan = [c for c in COLS_CRITICAS if c not in cols]
        filas.append(dict(
            onda=onda, n_columnas=len(cols), formato=ruta.suffix,
            cols_criticas_presentes=len(COLS_CRITICAS) - len(faltan),
            cols_criticas_faltantes=", ".join(faltan) if faltan else "",
        ))
    inv = pd.DataFrame(filas).sort_values("onda").reset_index(drop=True)
    inv["cambio_de_cuestionario"] = (inv["n_columnas"].diff().fillna(0) != 0) & inv["n_columnas"].notna()
    return inv


# ---------------------------------------------------------------- metricas
def metricas_onda(df: pd.DataFrame, onda: str, cnos_matriz: set[str], cnos_confiables: set[str],
                  universo: set[str]) -> tuple[dict, pd.DataFrame]:
    """
    Reusa la logica de `asignar_empleo_a_ciuo` del notebook (Parte 5.0):

        b      = base[estado == 1]
        cod5   = pp04d_cod.astype(str).str.strip().str.zfill(5)
        emp    = b.groupby(cod5).pondera.sum()
        j      = matriz.merge(emp, on="pp04d_cod", how="inner")      # <- universo cubierto
        cov    = 100 * emp[cod in matriz].sum() / emp.sum()

    y ademas separa la variante de robustez (solo `confiable`) y clasifica los codigos fuera
    de la matriz para poder leer QUE tipo de quiebre es.
    """
    oc = df.loc[df["estado"] == 1].copy()
    es_texto = oc["pp04d_cod"].dtype == object or str(oc["pp04d_cod"].dtype).startswith(("string", "large_string"))
    oc["cod5"] = oc["pp04d_cod"].astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
    oc.loc[oc["pp04d_cod"].isna(), "cod5"] = np.nan
    oc["cod5"] = oc["cod5"].where(oc["cod5"].notna() & (oc["cod5"] != "nan") & (oc["cod5"] != ""), np.nan)
    oc["cod5"] = oc["cod5"].str.zfill(5)

    sin_codigo = oc["cod5"].isna()
    emp_por_cod = (oc.loc[~sin_codigo].groupby("cod5", as_index=False)["pondera"].sum()
                   .rename(columns={"pondera": "empleo"}))
    emp_por_cod["cod5"] = emp_por_cod["cod5"].astype(str).str.zfill(5)
    total = float(oc["pondera"].sum())
    total_sin_codigo = float(oc.loc[sin_codigo, "pondera"].sum())

    emp_por_cod["en_matriz"] = emp_por_cod["cod5"].isin(cnos_matriz)
    emp_por_cod["confiable"] = emp_por_cod["cod5"].isin(cnos_confiables)
    emp_por_cod["en_universo"] = emp_por_cod["cod5"].isin(universo)
    emp_por_cod["onda"] = onda

    def clasificar(r):
        if r["en_matriz"]:
            return "cubierto_confiable" if r["confiable"] else "cubierto_no_confiable"
        if r["cod5"] in {"99997", "99999", "99998"}:
            return "residual_sin_ocupacion"
        if r["en_universo"]:
            return "valido_sin_matriz_2015"
        return "fuera_del_universo_cno2001"

    emp_por_cod["clase"] = emp_por_cod.apply(clasificar, axis=1)

    s = emp_por_cod.groupby("clase")["empleo"].sum()
    emp_cubierto = float(s.get("cubierto_confiable", 0.0) + s.get("cubierto_no_confiable", 0.0))
    emp_confiable = float(s.get("cubierto_confiable", 0.0))
    emp_no_confiable = float(s.get("cubierto_no_confiable", 0.0))
    emp_valido_sin_matriz = float(s.get("valido_sin_matriz_2015", 0.0))
    emp_residual = float(s.get("residual_sin_ocupacion", 0.0))
    emp_fuera_universo = float(s.get("fuera_del_universo_cno2001", 0.0))

    cod_obs = int(emp_por_cod["cod5"].nunique())
    cod_matriz = int(emp_por_cod.loc[emp_por_cod["en_matriz"], "cod5"].nunique())
    cod_confiable = int(emp_por_cod.loc[emp_por_cod["confiable"], "cod5"].nunique())
    cod_sin_matriz = cod_obs - cod_matriz
    cod_valido_sin_matriz = int(emp_por_cod.loc[emp_por_cod["clase"] == "valido_sin_matriz_2015", "cod5"].nunique())

    # celdas CIUO-08 alcanzadas (asignacion fraccional, igual que el notebook)
    ancho = int(emp_por_cod.loc[emp_por_cod["en_matriz"], "cod5"].nunique())

    fila = dict(
        onda=onda,
        anio=int(onda[:4]),
        trimestre=int(onda[-1]),
        ocupados=int(len(oc)),
        empleo_ponderado=round(total),
        # --- escenario principal: todos los codigos del crosswalk validado ---
        empleo_cubierto_ponderado=round(emp_cubierto),
        cobertura_principal_pct=round(100 * emp_cubierto / total, 3) if total else np.nan,
        # --- variante de robustez: solo codigos `confiable` ---
        empleo_cubierto_confiable_ponderado=round(emp_confiable),
        cobertura_confiable_pct=round(100 * emp_confiable / total, 3) if total else np.nan,
        # --- calidad de la cobertura ---
        empleo_no_confiable_ponderado=round(emp_no_confiable),
        empleo_no_confiable_pct_del_total=round(100 * emp_no_confiable / total, 3) if total else np.nan,
        empleo_no_confiable_pct_de_lo_cubierto=(round(100 * emp_no_confiable / emp_cubierto, 3)
                                                if emp_cubierto else np.nan),
        # --- composicion de lo NO cubierto ---
        empleo_sin_codigo_pct=round(100 * total_sin_codigo / total, 3) if total else np.nan,
        empleo_valido_sin_matriz_pct=round(100 * emp_valido_sin_matriz / total, 3) if total else np.nan,
        empleo_residual_9999x_pct=round(100 * emp_residual / total, 3) if total else np.nan,
        empleo_fuera_universo_pct=round(100 * emp_fuera_universo / total, 3) if total else np.nan,
        # --- conteo de codigos ---
        codigos_cno_observados=cod_obs,
        codigos_cno_en_matriz=cod_matriz,
        codigos_cno_en_matriz_confiable=cod_confiable,
        codigos_cno_no_mapeados=cod_sin_matriz,
        codigos_cno_no_mapeados_confiable=cod_obs - cod_confiable,
        codigos_validos_sin_matriz=cod_valido_sin_matriz,
        # techo: cobertura que se alcanzaria imputando los codigos validos ausentes en la
        # muestra 2015 (Parte 5.4 del notebook). Separa "el crosswalk no cubre" de "el
        # clasificador cambio": si el techo se mantiene estable, no hay cambio de clasificador.
        cobertura_techo_imputando_validos_pct=(round(100 * (emp_cubierto + emp_valido_sin_matriz) / total, 3)
                                              if total else np.nan),
        n_celdas_ciuo_alcanzadas=0,   # se completa en el script principal
    )
    return fila, emp_por_cod


def main() -> int:
    p = argparse.ArgumentParser(description="VID-12 cobertura del clasificador CNO por onda")
    p.add_argument("--desde", type=int, default=2018)
    p.add_argument("--hasta", type=int, default=2025)
    p.add_argument("--incluir-2015", action="store_true", default=True,
                   help="incluir la onda ancla 2015 T2 (doble codificacion)")
    args = p.parse_args()

    for d in (MI_CARPETA, SALIDAS_OD):
        d.mkdir(parents=True, exist_ok=True)

    print("=" * 100)
    print("VID-12  estabilidad temporal del clasificador CNO (cobertura del crosswalk por onda)")
    print("=" * 100)
    matriz, cnos_matriz, cnos_confiables, universo, descripcion = cargar_insumos()

    archivos = sorted(PARQUET.glob("*_individual.parquet"))
    if not archivos:
        print(f"No hay parquet en {PARQUET}.")
        return 1

    tareas: list[tuple[str, Path, str]] = []
    sav_2015 = SALIDAS_COPIA.parent / "ondas" / "2015_T2" / "Individual_t215.sav"
    if args.incluir_2015 and sav_2015.is_file():
        tareas.append((ONDA_ANCLA, sav_2015, "sav"))
    for a in archivos:
        onda = a.name.replace("_individual.parquet", "")
        if args.desde <= int(onda[:4]) <= args.hasta:
            tareas.append((onda, a, "parquet"))
    tareas = sorted(set(tareas), key=lambda t: t[0])
    print(f"\nondas a procesar: {len(tareas)}  ({tareas[0][0]} .. {tareas[-1][0]})\n")

    # --- chequeo de cuestionario (columnas por onda, sin cargar datos) ---
    inv = inventario_columnas([(o, r) for o, r, _ in tareas])
    if len(inv):
        inv = inv.sort_values("onda").reset_index(drop=True)
        inv.to_csv(SALIDAS_OD / "cobertura_por_onda_vid12_columnas.csv", index=False, sep=";", decimal=",")
        inv.to_csv(MI_CARPETA / "cobertura_por_onda_vid12_columnas.csv", index=False, sep=";", decimal=",")
        print("inventario de columnas por onda:")
        print(inv[inv["onda"] != ONDA_ANCLA].to_string(index=False))
        criticas_ok = inv.loc[inv["cols_criticas_faltantes"] == ""]
        print(f"ondas con TODAS las columnas criticas presentes: {len(criticas_ok)} de {len(inv)}")
        cambios = inv.loc[inv["cambio_de_cuestionario"] == True, "onda"].tolist()  # noqa: E712
        print(f"cambios de cantidad de columnas en: {cambios}\n")

    filas, detalles = [], []
    t0 = time.time()
    for i, (onda, ruta, tipo) in enumerate(tareas, 1):
        t1 = time.time()
        try:
            df = leer_onda_2015(ruta) if tipo == "sav" else leer_onda(ruta)
            fila, emp = metricas_onda(df, onda, cnos_matriz, cnos_confiables, universo)
            del df
            # celdas CIUO-08 alcanzadas: subconjunto de la matriz sobre los codigos observados
            obs = set(emp.loc[emp["en_matriz"], "cod5"])
            fila["n_celdas_ciuo_alcanzadas"] = int(
                matriz.loc[matriz["pp04d_cod"].isin(obs), "pp04d_ciuo"].nunique()
            )
            fila["origen"] = "doble_codificacion_2015" if onda == ONDA_ANCLA else "EPH_continua"
            fila["archivo"] = ruta.name
            fila["segundos"] = round(time.time() - t1, 1)
        except Exception as e:  # una onda rota no debe tumbar la serie entera
            print(f"[{i:>2}/{len(tareas)}] {onda}  ERROR: {type(e).__name__}: {e}")
            filas.append(dict(onda=onda, anio=int(onda[:4]), trimestre=int(onda[-1]),
                              origen="ERROR", archivo=ruta.name, error=f"{type(e).__name__}: {e}"[:200]))
            continue

        filas.append(fila)
        detalles.append(emp)
        print(f"[{i:>2}/{len(tareas)}] {onda}  ocupados {fila['ocupados']:>6,}  "
              f"cobertura {fila['cobertura_principal_pct']:>6.2f} %  "
              f"confiables {fila['cobertura_confiable_pct']:>6.2f} %  "
              f"no confiable {fila['empleo_no_confiable_pct_del_total']:>5.2f} %  "
              f"cod {fila['codigos_cno_observados']:>4} (sin mapa {fila['codigos_cno_no_mapeados']:>3})  "
              f"({fila['segundos']:>4.1f}s)")

        # escritura parcial: si la corrida se corta, lo ya hecho queda en disco
        pd.DataFrame(filas).to_csv(MI_CARPETA / "_parcial_cobertura_por_onda_vid12.csv",
                                   index=False, sep=";", decimal=",")

    tabla = pd.DataFrame(filas)
    detalle = pd.concat(detalles, ignore_index=True) if detalles else pd.DataFrame()

    # ------------------------------------------------ quiebres
    t = tabla.dropna(subset=["cobertura_principal_pct"]).sort_values("onda").reset_index(drop=True)
    t["clave_trim"] = t["anio"] * 10 + t["trimestre"]
    t["gap_trimestres_vs_onda_previa"] = t["clave_trim"].diff()
    t["delta_pp_vs_onda_previa"] = t["cobertura_principal_pct"].diff().round(3)
    t["delta_confiable_pp_vs_onda_previa"] = t["cobertura_confiable_pct"].diff().round(3)
    # solo cuenta como quiebre de serie si la onda previa es el trimestre inmediato anterior:
    # el salto 2015_T2 -> 2018_T1 cubre 12 trimestres sin datos y no es un cambio abrupto
    # entre ondas contiguas (2016 y 2017 no estan descargadas).
    contiguo = t["gap_trimestres_vs_onda_previa"] == 1
    t["quiebre_abrupto"] = contiguo & (t["delta_pp_vs_onda_previa"].abs() >= UMBRAL_ADVERTENCIA_PP)
    t["quiebre_caida_abrupta"] = contiguo & (t["delta_pp_vs_onda_previa"] <= -UMBRAL_ADVERTENCIA_PP)
    # comparacion contra el mismo trimestre del año anterior (controla estacionalidad)
    t["delta_pp_vs_mismo_trimestre_anio_previo"] = (
        t["cobertura_principal_pct"] - t.groupby("trimestre")["cobertura_principal_pct"].shift(1)
    ).round(3)
    t["delta_pp_vs_ancla_2015"] = (t["cobertura_principal_pct"] - t.loc[0, "cobertura_principal_pct"]).round(3)
    # los tres quiebres candidatos que el ticket pide distinguir
    t["quiebre_candidato"] = t["onda"].map(QUIEBRES_CANDIDATOS).fillna("")
    t["periodo_eph"] = t["onda"].map(periodo)
    tabla = t

    cols_orden = [
        "onda", "anio", "trimestre", "origen", "archivo", "ocupados", "empleo_ponderado",
        "cobertura_principal_pct", "empleo_cubierto_ponderado",
        "cobertura_confiable_pct", "empleo_cubierto_confiable_ponderado",
        "empleo_no_confiable_ponderado", "empleo_no_confiable_pct_del_total",
        "empleo_no_confiable_pct_de_lo_cubierto",
        "empleo_sin_codigo_pct", "empleo_valido_sin_matriz_pct", "empleo_residual_9999x_pct",
        "empleo_fuera_universo_pct",
        "codigos_cno_observados", "codigos_cno_en_matriz", "codigos_cno_en_matriz_confiable",
        "codigos_cno_no_mapeados", "codigos_cno_no_mapeados_confiable", "codigos_validos_sin_matriz",
        "cobertura_techo_imputando_validos_pct", "n_celdas_ciuo_alcanzadas",
        "delta_pp_vs_onda_previa", "delta_confiable_pp_vs_onda_previa",
        "delta_pp_vs_mismo_trimestre_anio_previo", "delta_pp_vs_ancla_2015",
        "gap_trimestres_vs_onda_previa",
        "quiebre_abrupto", "quiebre_caida_abrupta", "quiebre_candidato", "periodo_eph",
        "segundos", "error",
    ]
    tabla = tabla[[c for c in cols_orden if c in tabla.columns]]

    salida = SALIDAS_OD / "cobertura_por_onda_vid12.csv"
    tabla.to_csv(salida, index=False, sep=";", decimal=",")
    tabla.to_csv(MI_CARPETA / "cobertura_por_onda_vid12.csv", index=False, sep=";", decimal=",")

    if len(detalle):
        detalle = detalle[["onda", "cod5", "empleo", "clase", "en_matriz", "confiable", "en_universo"]]
        detalle["empleo"] = detalle["empleo"].round(1)
        detalle.to_csv(SALIDAS_OD / "cobertura_por_onda_vid12_codigos.csv",
                       index=False, sep=";", decimal=",")
        detalle.to_csv(MI_CARPETA / "cobertura_por_onda_vid12_codigos.csv",
                       index=False, sep=";", decimal=",")

    # ------------------------------------------------ resumenes por consola
    print(f"\n{len(tabla)} ondas procesadas en {(time.time() - t0) / 60:.1f} min")
    print(f"salida: {salida}")

    ok = tabla.dropna(subset=["cobertura_principal_pct"])
    print("\n-- cobertura principal por onda (%, empleo ponderado) --")
    for r in ok.itertuples():
        marca = " <== CAIDA ABRUPTA" if r.quiebre_caida_abrupta else ""
        print(f"  {r.onda}  {r.cobertura_principal_pct:>6.2f}  confiables {r.cobertura_confiable_pct:>6.2f}  "
              f"delta {r.delta_pp_vs_onda_previa if not np.isnan(r.delta_pp_vs_onda_previa) else float('nan'):>7.2f}{marca}")

    q = ok[ok["quiebre_abrupto"]]
    print("\n-- quiebres detectados (|delta| >= 3 pp vs onda previa, umbral ya usado por el notebook) --")
    if len(q):
        print(q[["onda", "cobertura_principal_pct", "delta_pp_vs_onda_previa",
                 "delta_pp_vs_mismo_trimestre_anio_previo",
                 "quiebre_candidato"]].to_string(index=False))
    else:
        print("  ninguno")

    print("\n-- quiebres CANDIDATOS: la cobertura se movio de forma abrupta? --")
    for onda, motivo in QUIEBRES_CANDIDATOS.items():
        fila = ok[ok["onda"] == onda]
        if not len(fila):
            print(f"  {onda}: no procesada")
            continue
        r = fila.iloc[0]
        d = r["delta_pp_vs_onda_previa"]
        veredicto = ("CAIDA ABRUPTA" if (pd.notna(d) and d <= -UMBRAL_ADVERTENCIA_PP) else
                     "salto al alza" if (pd.notna(d) and d >= UMBRAL_ADVERTENCIA_PP) else "SIN QUIEBRE")
        print(f"  {onda}: cobertura {r['cobertura_principal_pct']:.2f} %  delta {d:+.2f} pp  -> {veredicto}  "
              f"({motivo})")

    print("\n-- medias por regimen del instrumento --")
    print(ok.groupby("periodo_eph")[["cobertura_principal_pct", "cobertura_confiable_pct",
                                     "empleo_no_confiable_pct_del_total",
                                     "codigos_cno_observados", "codigos_cno_no_mapeados"]]
          .agg(["mean", "min", "max", "count"]).round(3).to_string())

    print("\n-- comparacion mismo trimestre, anio contra anio (controla estacionalidad) --")
    piv = ok.pivot_table(index="trimestre", columns="anio", values="cobertura_principal_pct")
    print(piv.round(2).to_string())

    # ------------------------------------------------ figura
    try:
        hacer_figura(ok, SALIDAS_OD / "fig_cobertura_por_onda_vid12.pdf")
        hacer_figura(ok, MI_CARPETA / "fig_cobertura_por_onda_vid12.pdf")
    except Exception as e:
        print(f"AVISO: no se pudo generar la figura: {e}")

    return 0


def hacer_figura(ok: pd.DataFrame, destino: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    d = ok.sort_values("onda").reset_index(drop=True)
    x = np.arange(len(d))
    etiquetas = [f"{int(a)}T{int(t)}" for a, t in zip(d["anio"], d["trimestre"])]

    fig, (ax, ax2) = plt.subplots(
        2, 1, figsize=(15, 8.5), sharex=True, gridspec_kw={"height_ratios": [3, 1.15]}
    )
    ancla = d["origen"] == "doble_codificacion_2015"

    # banda de robustez: entre la cobertura de solo confiables y la principal
    ax.fill_between(x, d["cobertura_confiable_pct"], d["cobertura_principal_pct"],
                    color="#9ecae1", alpha=0.45, label="rango principal - solo confiables")
    ax.plot(x, d["cobertura_principal_pct"], "o-", color="#08519c", lw=2, ms=5,
            label="principal (todos los codigos del crosswalk validado)")
    ax.plot(x, d["cobertura_confiable_pct"], "s--", color="#3182bd", lw=1.7, ms=4,
            label="robustez (solo codigos `confiable`)")
    ax.plot(x[ancla], d.loc[ancla, "cobertura_principal_pct"], "*", color="black", ms=15,
            zorder=5, label="2015 T2 (onda ancla, doble codificacion)")

    # marcar caidas abruptas detectadas
    for i, r in d.iterrows():
        if r["origen"] == "doble_codificacion_2015" or pd.isna(r["cobertura_principal_pct"]):
            continue
        if bool(r["quiebre_caida_abrupta"]):
            ax.axvspan(i - 0.5, i + 0.5, color="#fcbba1", alpha=0.55, zorder=0)
            ax.annotate(f"caida {r['delta_pp_vs_onda_previa']:.1f} pp",
                        xy=(i, r["cobertura_principal_pct"]), xytext=(i, r["cobertura_principal_pct"] - 2.6),
                        ha="center", fontsize=8.5, color="#a50f15",
                        arrowprops=dict(arrowstyle="->", color="#a50f15", lw=1))

    # margen superior para que los rotulos de los quiebres no pisen la serie
    ax.set_ylim(d["cobertura_confiable_pct"].min() - 1.5, d["cobertura_principal_pct"].max() + 2.6)

    # los tres quiebres candidatos del ticket: aunque la cobertura no se mueva,
    # se marcan para poder leer si el clasificador se movio o no
    marcas = {"2018_T4": ("2018-19\nCNO-2018 / SiCI", "#6a51a3"),
              "2023_T4": ("2023 T4\ncambio de\ncuestionario\n(177 -> 235 col.)", "#e6550d"),
              "2024_T4": ("2024 T4\nrediseno\nmuestral EPH", "#238b45")}
    for onda, (texto, color) in marcas.items():
        pos = np.where(d["onda"] == onda)[0]
        if not len(pos):
            continue
        j = int(pos[0])
        ax.axvline(j - 0.5, color=color, ls=":", lw=1.8)
        # la primera marca se rotula a la izquierda de su linea para no chocar con el titulo
        a_izq = onda == "2018_T4"
        ax.annotate(texto, xy=(j, 0.995), xycoords=("data", "axes fraction"),
                    xytext=(j + (-0.18 if a_izq else 0.15), 0.99), textcoords=("data", "axes fraction"),
                    fontsize=8, color=color, va="top", ha="right" if a_izq else "left",
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=color, lw=0.6, alpha=0.85))

    ax.set_ylabel("cobertura del empleo ocupado (% ponderado)")
    ax.set_title("VID-12  Cobertura del crosswalk CNO-2001 $\\rightarrow$ CIUO-08 por onda de EPH "
                 "(2015 T2 ancla + 2018 T1 - 2025 T4)", fontsize=12)
    ax.grid(alpha=0.3)
    ax.legend(loc="lower left", fontsize=9, framealpha=0.9)

    # panel inferior: empleo cubierto por codigos no confiables
    ax2.bar(x, d["empleo_no_confiable_pct_del_total"], color="#fdae6b", width=0.6)
    ax2.set_ylabel("% empleo en\ncodigos no confiables", fontsize=9)
    ax2.grid(alpha=0.3)
    ax2.set_xticks(x)
    ax2.set_xticklabels(etiquetas, rotation=90, fontsize=7.5)
    ax2.set_xlim(-0.6, len(d) - 0.4)

    fig.tight_layout()
    fig.savefig(destino, bbox_inches="tight")
    fig.savefig(str(destino).replace(".pdf", ".png"), bbox_inches="tight", dpi=140)
    plt.close(fig)
    print(f"figura: {destino}")


if __name__ == "__main__":
    sys.exit(main())
