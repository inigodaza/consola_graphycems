# Módulo de ingesta: guarda el PDF de un pedido en local y extrae su texto.
#
# Es deliberadamente sencillo: la aplicación del compañero tendrá una ingesta
# mejor, así que extraccion.py solo necesita recibir TEXTO, venga de aquí o
# de donde venga.
#
# Usa "pdfplumber", que lee PDFs con texto seleccionable (los generados por
# ordenador). NO hace OCR: si el PDF es un escaneo (una foto de un papel),
# no tiene texto que leer y se avisa con un error claro.
import hashlib
import os
import re

import pdfplumber

# Carpeta donde se guardan los PDFs subidos si no se indica otra: "datos/pedidos/"
# junto al paquete "produccion/".
CARPETA_PDFS_POR_DEFECTO = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "datos",
    "pedidos",
)


class ErrorIngesta(Exception):
    """Error al leer un PDF. Su mensaje está en español y se puede mostrar
    tal cual al usuario en la pantalla."""


def guardar_pdf(contenido: bytes, nombre_original: str, carpeta: str = None) -> str:
    """Guarda el PDF en disco y devuelve la ruta donde ha quedado.

    - contenido: los bytes del archivo (lo que da el botón de subir de Streamlit).
    - nombre_original: el nombre que tenía el archivo al subirlo.
    - carpeta: dónde guardarlo (por defecto, datos/pedidos/).

    Al nombre se le pone delante un código corto calculado con el contenido
    (ej. "a3f9c21b_pedido.pdf"). Así dos PDFs distintos con el mismo nombre
    no se pisan, y subir dos veces el mismo PDF deja un solo archivo.
    """
    carpeta = carpeta or CARPETA_PDFS_POR_DEFECTO
    os.makedirs(carpeta, exist_ok=True)

    codigo = hashlib.sha256(contenido).hexdigest()[:8]
    nombre_seguro = _limpiar_nombre_archivo(nombre_original)
    ruta = os.path.join(carpeta, f"{codigo}_{nombre_seguro}")

    # Si ya existe es el mismo contenido (mismo código), no hace falta reescribirlo.
    if not os.path.exists(ruta):
        with open(ruta, "wb") as archivo:
            archivo.write(contenido)
    return ruta


def extraer_texto_pdf(ruta_pdf: str) -> str:
    """Lee un PDF y devuelve todo su texto, ya limpio.

    Lanza ErrorIngesta si el archivo no existe, no es un PDF válido o no
    tiene texto seleccionable (por ejemplo, un escaneo).
    """
    if not os.path.exists(ruta_pdf):
        raise ErrorIngesta(f"No se encuentra el archivo: {ruta_pdf}")

    paginas_con_texto = []
    try:
        with pdfplumber.open(ruta_pdf) as pdf:
            for pagina in pdf.pages:
                # extract_text() devuelve None si la página no tiene texto.
                texto_pagina = pagina.extract_text()
                if texto_pagina:
                    paginas_con_texto.append(texto_pagina)
    except Exception as error:
        # pdfplumber puede lanzar muchos tipos de error distintos según cómo
        # esté roto el archivo; aquí los unificamos en uno solo y claro.
        raise ErrorIngesta(
            "No se ha podido leer el archivo: no parece un PDF válido o está dañado."
        ) from error

    texto = _limpiar_texto("\n".join(paginas_con_texto))
    if not texto:
        raise ErrorIngesta(
            "Este PDF no contiene texto seleccionable (parece un escaneo). "
            "No se puede leer sin OCR."
        )
    return texto


def _limpiar_texto(texto: str) -> str:
    """Quita espacios sobrantes y líneas en blanco repetidas."""
    # Varios espacios o tabuladores seguidos pasan a ser uno solo.
    texto = re.sub(r"[ \t]+", " ", texto)
    # Se quitan los espacios al principio y al final de cada línea.
    lineas = [linea.strip() for linea in texto.splitlines()]
    texto = "\n".join(lineas)
    # Más de una línea en blanco seguida pasa a ser una sola.
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return texto.strip()


def _limpiar_nombre_archivo(nombre: str) -> str:
    """Deja solo caracteres seguros para un nombre de archivo en Windows/Linux."""
    # basename quita cualquier carpeta que venga incluida en el nombre
    # (protección contra nombres tipo "..\\..\\algo.pdf").
    nombre = os.path.basename(nombre.replace("\\", "/")) or "pedido.pdf"
    nombre = re.sub(r"[^\w.\- ]", "_", nombre)
    if not nombre.lower().endswith(".pdf"):
        nombre += ".pdf"
    return nombre
