# -*- coding: utf-8 -*-
"""
VID-64 - Parseo de las dos fuentes oficiales del clasificador CNO-2001.

Fuente B (primero, porque aporta el vocabulario limpio):
  CONVERSION_CNO-01_CIUO-08.xls  (tabla oficial de conversion, INDEC)
  -> 594 filas: CNO-2001 (5 digitos) -> grupo CIUO-08 + descripciones limpias.
     El grupo CIUO-08 viene a nivel mixto: gran grupo de un digito (valores "2(2)",
     "3(2)", "7(2)", "8 (2)", cuya descripcion oficial coincide con la del gran grupo)
     o sub-grupo principal de dos digitos ("01".."96").

Fuente A (despues):
  EPHcontinua_CNO2001_reducido_09.pdf  (clasificador reducido para EPH)
  -> universo de 985 codigos NN.J.T.C + descripcion del bloque padre NN.J.T.
     El texto del PDF trae espacios insertados dentro de palabras por el justificado
     ("co n o peración", "judic ial"); se reparan con la regla declarada en `limpiar`,
     que usa como vocabulario de contraste las descripciones limpias de la tabla oficial
     y las palabras que en el propio PDF aparecen tres veces o mas.

Salidas: data/universo_pdf.csv y data/tabla_conversion.csv (+ el texto crudo del PDF).
"""
import re
import unicodedata
from pathlib import Path

import pandas as pd
from pypdf import PdfReader

BASE = Path("/home/lucas/tesis-agentes")
CLAS = BASE / "copia/eph/clasificadores"
DATA = BASE / "VID-64/data"
DATA.mkdir(parents=True, exist_ok=True)

# =============================================================== B. tabla de conversion
RUTA_XLS = CLAS / "CONVERSION_CNO-01_CIUO-08.xls"
conv_raw = pd.read_excel(RUTA_XLS, sheet_name="CNO-01 | CIUO-08", header=1)
col_cno = [c for c in conv_raw.columns if "CNO" in str(c).upper() and "escrip" not in str(c)][0]
col_ciu = [c for c in conv_raw.columns if "CIUO" in str(c).upper() and "escrip" not in str(c)][0]
col_des_c = [c for c in conv_raw.columns if "escrip" in str(c).lower() and "CNO" in str(c).upper()][0]
col_des_i = [c for c in conv_raw.columns if "escrip" in str(c).lower() and "CIUO" in str(c).upper()][0]
conv = conv_raw.dropna(subset=[col_cno]).copy()
conv["cno5"] = (conv[col_cno].astype(str).str.replace(".", "", regex=False)
                .str.strip().str.zfill(5))
conv = conv[conv.cno5.str.fullmatch(r"\d{5}")].copy()
conv["ciuo08_raw"] = conv[col_ciu].astype(str).str.strip()
conv["ciuo08_grupo"] = conv["ciuo08_raw"].str.extract(r"(\d+)")[0]
conv["ciuo08_nivel"] = conv["ciuo08_grupo"].str.len()
conv = conv.rename(columns={col_des_c: "descripcion_cno", col_des_i: "descripcion_ciuo08"})
conv = conv[["cno5", "ciuo08_raw", "ciuo08_grupo", "ciuo08_nivel",
             "descripcion_cno", "descripcion_ciuo08"]]
assert conv.cno5.is_unique, "la tabla de conversion tiene CNO repetidos"

# ============================================================================ A. PDF
RUTA_PDF = CLAS / "EPHcontinua_CNO2001_reducido_09.pdf"
texto = "\n".join(p.extract_text() for p in PdfReader(RUTA_PDF).pages)
(DATA / "clasificador_pdf_texto.txt").write_text(texto, encoding="utf-8")
lineas = [l.rstrip() for l in texto.split("\n")]

PATRON = r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+"


def _vocabulario(conv, texto):
    """Vocabulario de contraste: descripciones limpias de la tabla oficial + palabras que
    en el PDF aparecen tres veces o mas. Nada fuera del proyecto."""
    from collections import Counter
    limpio = set()
    for s in list(conv.descripcion_cno.dropna()) + list(conv.descripcion_ciuo08.dropna()):
        limpio.update(w.lower() for w in re.findall(PATRON, str(s)))
    c = Counter(w.lower() for w in re.findall(PATRON, texto))
    frecuentes = {w for w, n in c.items() if n >= 3 and len(w) >= 3}
    comunes = {"de", "la", "el", "en", "al", "lo", "un", "su", "se", "ni", "si"}
    voc = limpio | frecuentes | comunes
    # estos salen del encabezado de la tabla de conversion, no de una ocupacion
    voc -= {"conversion", "descripcion", "codigo"}
    return voc, limpio


VOCAB, LIMPIO = _vocabulario(conv, texto)


def limpiar(s):
    """Colapsa espacios y repara los espacios insertados dentro de una palabra.

    Regla, no discrecion: se fusiona un token con el siguiente si y solo si (a) la
    concatenacion de solo letras, en minuscula, es una palabra de VOCAB, y (b) no son las
    dos palabras del vocabulario limpio, lo que bloquea los pares reales ("de la",
    "sin operación", "con operación", "y a"). El token de la izquierda se limita a 8
    caracteres. Ademas se cierra el hueco de la barra en "y /o".
    """
    s = re.sub(r"\s*/\s*", "/", s)
    s = re.sub(r"\s+", " ", s).strip()
    partes = s.split(" ")
    out, i = [], 0
    while i < len(partes):
        if i + 1 < len(partes):
            izq, der = partes[i], partes[i + 1]
            ci = re.sub(r"[^A-Za-zÁÉÍÓÚÜÑáéíóúüñ]", "", izq).lower()
            cd = re.sub(r"[^A-Za-zÁÉÍÓÚÜÑáéíóúüñ]", "", der).lower()
            dos_palabras = ci in LIMPIO and cd in LIMPIO
            if 1 <= len(izq) <= 8 and (ci + cd) in VOCAB and not dos_palabras:
                out.append(izq + der)
                i += 2
                continue
        out.append(partes[i])
        i += 1
    return unicodedata.normalize("NFC", " ".join(out))


# Patron de encabezado de nivel: "00.0" / "00.0.0" / "00.0.0.1" seguido de texto
RE_NIVEL = re.compile(r"^\s*(\d{2})\.(\d)(?:\.(\d))?(?:\.(\d))?\s*(.*)$")

desc_3 = {}      # "XX.J.T"  -> descripcion del bloque
codigos = {}     # "XXJTC"   -> dict con campos
for i, l in enumerate(lineas):
    m = RE_NIVEL.match(l)
    if not m:
        continue
    c2, j, t, cal, cola = m.groups()
    if t is None:          # nivel 2: "XX.J"
        continue
    if cal is None:        # nivel 3: "XX.J.T"
        clave = f"{c2}.{j}.{t}"
        partes = [cola.strip()]
        for k in range(i + 1, min(i + 8, len(lineas))):
            sig = lineas[k].strip()
            if not sig or RE_NIVEL.match(lineas[k]):
                break
            partes.append(sig)
        desc_3.setdefault(clave, limpiar(" ".join(partes)))
    else:                  # nivel 4: hoja "XX.J.T.C"
        cod = f"{c2}{j}{t}{cal}"
        codigos[cod] = {
            "cno5": cod, "caracter": c2, "jerarquia": j,
            "tecnologia": t, "calificacion_nivel": cal,
            "jerarquia_lbl": limpiar(cola),
            "descripcion_pdf": desc_3.get(f"{c2}.{j}.{t}"),
        }

caracter_lbl = {}
for cod, lab in re.findall(r"\n\s*(\d{2})\s+((?:Ocupaciones|Funcionarios|Directivos)[^\n]*)", texto):
    if cod not in caracter_lbl:
        caracter_lbl[cod] = limpiar(lab)
caracter_lbl["11"] = "Ocupaciones de la gestion juridico-legal."

pdf = pd.DataFrame(codigos.values())
pdf["caracter_lbl"] = pdf["caracter"].map(caracter_lbl)
pdf = pdf.drop_duplicates("cno5").sort_values("cno5").reset_index(drop=True)

# ------------------------------------------------------------------------------ salidas
pdf.to_csv(DATA / "universo_pdf.csv", index=False, sep=";", decimal=",")
conv.to_csv(DATA / "tabla_conversion.csv", index=False, sep=";", decimal=",")

# --------------------------------------------------- control de calidad de la reparacion
frag = [c for c, d in zip(pdf.cno5, pdf.descripcion_pdf.fillna(""))
        if re.search(r"\b[b-df-hj-nñp-tv-z]\b", d)]
print("PDF  : codigos", len(pdf), "| con descripcion", pdf.descripcion_pdf.notna().sum(),
      "| descriptores con fragmento de una letra no vocal:", len(frag))
print("      ejemplos:", frag[:10])
print("      vocabulario: ", len(VOCAB), "palabras (", len(LIMPIO), "de la tabla oficial )")
print("CONV : filas", len(conv), "| CNO unicos", conv.cno5.nunique(),
      "| niveles de CIUO-08", conv.ciuo08_nivel.value_counts().to_dict())
print("      gran grupo (1 digito):", sorted(conv.loc[conv.ciuo08_nivel == 1, "ciuo08_raw"].unique()),
      "->", sorted(conv.loc[conv.ciuo08_nivel == 1, "ciuo08_grupo"].unique()))
print("PDF ∩ CONV :", len(set(pdf.cno5) & set(conv.cno5)))
print("CONV \\ PDF :", sorted(set(conv.cno5) - set(pdf.cno5)))
print("PDF \\ CONV :", len(set(pdf.cno5) - set(conv.cno5)))
print("Universo combinado:", len(set(pdf.cno5) | set(conv.cno5)))
