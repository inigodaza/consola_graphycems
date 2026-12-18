"""
La ficha de una orden de fabricación o de un presupuesto, leída con reglas.

Por qué existe, y por qué no la hace el modelo
----------------------------------------------
El módulo de Álvaro extrae la ficha con un modelo de lenguaje guiado por las
`pista_extraccion` del esquema. Eso está bien para su sistema y es lo que le
permite cambiar de sector sin tocar código.

Pero este bloque no puede evaluarlo con la misma lectura que evalúa. Si la ficha
del pedido y la del candidato salen las dos de su extractor, lo único que se
mediría es que su sistema es coherente consigo mismo. **El evaluador calcula la
verdad de campo por su cuenta, leyendo los documentos de origen, y sólo entonces
contrasta.** Es la misma arquitectura que en auditoría y en vigencia.

Que se pueda es un hallazgo del 27/09/2026: la plantilla de la orden de
fabricación de GraphyCems es constantísima, y sobre las catorce órdenes reales
que entregó Juan estas reglas sacan **los dieciséis parámetros en las catorce**,
sin una sola llamada.

Dos formatos, dos lectores
--------------------------
- **Orden de fabricación** (`of42805.pdf`): cabecera con Cliente, Cantidad,
  Pags. y Formato, la etiqueta suelta `ENCUADERNACION`, y las tablas MATERIALES e
  IMPRESION con sus filas Interiores / Cubiertas / Láminas.
- **Presupuesto** (`GC26-1795499.pdf`): media página en inglés, con `TPS`,
  `Extent`, `Inside:`, `Cover:`, `Binding` y `Finishing`.

El presupuesto hace falta porque es **el documento con el que se consulta**: el
caso de uso que describe Álvaro es «llega un encargo por correo y lo arrastras a
la pantalla», y lo que llega por correo es un presupuesto, no una orden — la
orden es lo que se fabrica después, y es justamente lo que se quiere reaprovechar.

Nada de esto conoce el esquema. Devuelve los valores **tal como los escribe el
documento**; traducirlos al vocabulario canónico es trabajo de
`nucleo.precedentes.normalizar_ficha`, que sí lee el esquema. Mantenerlo separado
es lo que permite que un alias que falta se vea como un aviso en vez de
desaparecer aquí dentro.
"""

import re

# La lectura de un PDF es lo único que necesita una librería. Se importa dentro
# de la función para que el resto del módulo se pueda usar —y probar— sobre
# texto ya extraído, sin depender de nada.


def texto_de_pdf(ruta):
    """El texto de un PDF conservando las tablas. Devuelve '' si no se puede."""
    try:
        import pdfplumber
    except ImportError:
        return ""
    try:
        with pdfplumber.open(str(ruta)) as pdf:
            return "\n".join((p.extract_text() or "") for p in pdf.pages)
    except Exception:                                          # noqa: BLE001
        return ""


# ---------------------------------------------------------------------------
# Leer por columnas, no por texto aplastado
# ---------------------------------------------------------------------------
# La primera versión de este lector trabajaba sobre el texto plano, y se le
# colaron dos cosas que conviene contar porque son el motivo de que ahora lea la
# maquetación:
#
#   · **El cliente arrastraba el nombre del contacto.** En el texto aplastado, la
#     fila de la cabecera queda «42935 EDITORIAL CUMBRE Ana
#     Martín 09/09/2026», y no hay forma de saber dónde acaba la razón social y
#     empieza la persona. El esquema de Álvaro lo prohíbe expresamente —«devuelve
#     SOLO la razón social, NUNCA el nombre de la persona de contacto»— y su
#     `_meta` declara que el esquema no contiene datos de personas. Meter nombres
#     de empleados de un cliente en una ficha indexada no es un fallo de lectura:
#     es sacar datos personales de donde estaban.
#   · **La marca del papel arrastraba la familia.** «Offset ahuesado volumen
#     Munken Print» se partía mal y daba la marca como «ahuesado Munken Print».
#
# Las dos se arreglan igual: leyendo las columnas. La tabla MATERIALES y la
# IMPRESION las devuelve `extract_tables()` con sus celdas separadas, y en la
# cabecera se usa la posición horizontal de la etiqueta «Cliente:» y de la
# siguiente, «Contacto:», para recortar exactamente esa columna.

def _valor_bajo(palabras, etiquetas, cual, siguiente, alto=16):
    """
    El valor que hay debajo de una etiqueta de la cabecera, recortado por la
    columna de la etiqueta siguiente. Devuelve None si no están las dos.
    """
    a, b = etiquetas.get(cual), etiquetas.get(siguiente)
    if not a or not b:
        return None
    x0, x1, arriba = a["x0"] - 2, b["x0"] - 2, a["bottom"]
    dentro = [w for w in palabras
              if arriba - 1 <= w["top"] < arriba + alto
              and w["x0"] >= x0 and w["x1"] <= x1 + 2]
    return " ".join(w["text"] for w in sorted(dentro, key=lambda w: w["x0"])) or None


ETIQUETAS_CABECERA = ("OF", "Cliente", "Contacto", "Fecha", "Titulo",
                      "Cantidad", "Pags.", "ISBN", "Formato", "Comercial")


def _cabecera(pagina):
    palabras = pagina.extract_words()
    etiquetas = {}
    for w in palabras:
        t = w["text"].rstrip(":")
        if t in ETIQUETAS_CABECERA:
            etiquetas.setdefault(t, w)
    return palabras, etiquetas


def _celda(c):
    """
    El valor de una celda, con los saltos de línea aplanados.

    Importa más de lo que parece: la columna Calidad parte «Munken Print Cream
    2.0» en dos líneas, y la Familia parte «Offset ahuesado volúmen». El esquema
    escribe esos alias en una sola línea, así que con el salto dentro el valor no
    casa con ninguno, se queda en null y —como un null no descarta— el parámetro
    deja de comprobarse sin que nadie lo note.
    """
    t = re.sub(r"\s+", " ", (c or "").strip())
    return t or None


def _fila_con(tabla, destino):
    """La primera fila de una tabla cuya columna Destino sea la que se pide."""
    if not tabla or len(tabla) < 2:
        return None
    cabeza = [(c or "").strip() for c in tabla[0]]
    if "Destino" not in cabeza:
        return None
    i = cabeza.index("Destino")
    for fila in tabla[1:]:
        if i < len(fila) and (fila[i] or "").strip() == destino:
            return dict(zip(cabeza, [_celda(c) for c in fila]))
    return None


def ficha_de_pdf(ruta):
    """
    La ficha de una orden de fabricación leyendo su maquetación.

    Es el camino bueno: las tablas por columnas y la cabecera por posición. Si
    el PDF no se puede abrir o no es una orden, cae al lector de texto, que
    funciona igual pero no distingue las columnas de la cabecera.
    """
    try:
        import pdfplumber
    except ImportError:
        return ficha_de_orden(texto_de_pdf(ruta))
    try:
        with pdfplumber.open(str(ruta)) as pdf:
            texto = "\n".join((p.extract_text() or "") for p in pdf.pages)
            if not es_orden(texto):
                return ficha_de(texto)[0]
            f = ficha_de_orden(texto)          # lo que se lee bien del texto
            pagina = pdf.pages[0]
            palabras, etiquetas = _cabecera(pagina)

            cliente = _valor_bajo(palabras, etiquetas, "Cliente", "Contacto")
            if cliente:
                f["cliente"] = cliente         # sin el nombre de la persona

            tablas = pagina.extract_tables()
            materiales = next((t for t in tablas if t and t[0]
                               and "Familia" in [(c or "").strip() for c in t[0]]), None)
            impresion = next((t for t in tablas if t and t[0]
                              and "Color" in [(c or "").strip() for c in t[0]]), None)
            if materiales:
                interior = _fila_con(materiales, "Interiores")
                if interior:
                    f["tipo_papel_interior"] = interior.get("Familia")
                    f["marca_papel_interior"] = interior.get("Calidad")
                    f["gramaje_interior"] = _numero(interior.get("Gramaje"))
                cubierta = _fila_con(materiales, "Cubiertas")
                if cubierta:
                    f["tipo_material_cubierta"] = cubierta.get("Familia")
                    f["gramaje_cubierta"] = _numero(cubierta.get("Gramaje"))
            if impresion:
                interior = _fila_con(impresion, "Interiores")
                if interior:
                    f["colores_interior"] = interior.get("Color")
                cubierta = _fila_con(impresion, "Cubiertas")
                if cubierta:
                    f["colores_cubierta"] = cubierta.get("Color")
            return f
    except Exception:                                          # noqa: BLE001
        return ficha_de_orden(texto_de_pdf(ruta))


def _numero(s):
    if s is None:
        return None
    t = str(s).strip().replace(".", "").replace(",", ".")
    try:
        f = float(t)
    except ValueError:
        return None
    return int(f) if f == int(f) else f


def es_orden(texto):
    """¿Esto es una orden de fabricación de GraphyCems?"""
    return bool(re.search(r"Orden\s+de\s+Fabricacion", texto or "", re.IGNORECASE))


def es_presupuesto(texto):
    """¿Y un presupuesto? Se reconoce por su frase de apertura y por TPS."""
    t = texto or ""
    return bool(re.search(r"our\s+prices\s+for\s+the\s+project", t, re.IGNORECASE)
                or re.search(r"\bTPS\s+\d{2,3}\s*x\s*\d{2,3}\s*mm", t, re.IGNORECASE))


# ---------------------------------------------------------------------------
# La orden de fabricación
# ---------------------------------------------------------------------------

def _color_de_fila(fila):
    """
    El color de una fila de la tabla IMPRESION.

    La fila trae varios pares `n/n` y sólo uno es el color: «Cubiertas 1/3 4/0 4
    1.667» lleva las Formas (1/3) ANTES del Color (4/0). Quedarse con el primero
    —que es lo que hacía la primera versión— daba 1/3 como color de cubierta en
    media docena de órdenes. Se toma el último par cuyos dos dígitos sean 0-5,
    que es el rango de tintas que tiene sentido en una máquina.
    """
    pares = [(a, b) for a, b in re.findall(r"(\d)/(\d)", fila or "")
             if int(a) <= 5 and int(b) <= 5]
    return f"{pares[-1][0]}/{pares[-1][1]}" if pares else None


def ficha_de_orden(texto):
    """Los dieciséis parámetros del esquema, tal como los escribe la orden."""
    f = {}

    # En la MISMA línea: el campo puede venir vacío, y con `\s*` la
    # expresión saltaba a la línea siguiente y se traía «LOGÍSTICA» de la
    # cabecera de la página 2 como si fuera un nivel de calidad.
    m = re.search(r"Nivel de calidad:[^\S\n]*([A-Za-zÁÉÍÓÚáéíóú]{4,})", texto)
    f["nivel_calidad"] = m.group(1) if m else None

    # Cabecera: la etiqueta va en una línea y el valor en la de debajo.
    m = re.search(r"N OF:.*\n\s*(\d{4,6})\s+(.+)", texto)
    if m:
        f["_of"] = m.group(1)
        # El cliente va entre el N OF y el contacto; la fecha cierra la línea.
        bruto = re.sub(r"\s+\d{2}/\d{2}/\d{4}.*$", "", m.group(2))
        f["cliente"] = re.sub(r"\s{2,}.*$", "", bruto).strip() or None

    m = re.search(r"Titulo:.*?Pags\.:\s*\n(.+)", texto, re.S)
    if m:
        # «... 5.000 240» — la tirada y las páginas cierran la línea del título.
        g = re.search(r"([\d.]+)\s+(\d+)\s*$", m.group(1).splitlines()[0])
        if g:
            f["tirada"], f["paginas"] = _numero(g.group(1)), _numero(g.group(2))

    # El Formato de la CABECERA, no el de la tabla MATERIALES: ése es el tamaño
    # del pliego de papel, que es otra cosa y mide distinto.
    m = re.search(r"Formato:.*\n.*?(\d{2,3})\s*x\s*(\d{2,3})", texto)
    if m:
        f["formato_ancho_mm"] = _numero(m.group(1))
        f["formato_alto_mm"] = _numero(m.group(2))

    m = re.search(r"ENCUADERNACION\s+(.+)", texto)
    f["encuadernacion"] = m.group(1).strip() if m else None

    # El ISBN no es un parámetro del esquema de Álvaro y no puntúa: sirve para
    # otra cosa, y hace falta. Un presupuesto y la orden de SU mismo trabajo
    # comparten ISBN, y ofrecer esa orden como «precedente» sería un espejo con
    # la puntuación más alta de todas. Pero una reimpresión también comparte
    # ISBN con su original, y ésa sí es un precedente — el mejor que hay. Así
    # que no se excluye: se marca, y que lo lea quien mira.
    m = re.search(r"((?:97[89][-\s]?)?(?:\d[-\s]?){9}[\dXx])", texto)
    f["_isbn"] = re.sub(r"[^0-9Xx]", "", m.group(1)) if m else None

    # De qué orden es reimpresión, si lo es. No es un parámetro del esquema: es
    # la verdad de campo que regala el propio documento — el precedente que la
    # empresa YA usó, dicho por ella.
    m = re.search(r"PREIMPRESION\s+(REIMPRESION|NUEVA)\s*-?\s*(\d{4,6})?", texto)
    f["_origen"] = m.group(1).lower() if m else None
    f["_reimpresion_de"] = m.group(2) if m and m.group(2) else None

    bloque = re.search(r"MATERIALES\n(.*?)(?:\nIMPRESION|\nAvisar|\Z)", texto, re.S)
    for fila in (bloque.group(1).splitlines() if bloque else []):
        if "Interiores" in fila and "tipo_papel_interior" not in f:
            g = re.search(r"^(\S+)\s+(.+?)\s+\d{2,3}\s*x\s*\d{2,3}\s+.*?(\d{2,3})\s+Interiores",
                          fila)
            if g:
                f["tipo_papel_interior"] = g.group(1)
                f["marca_papel_interior"] = g.group(2).strip()
                f["gramaje_interior"] = _numero(g.group(3))
        if "Cubiertas" in fila and "tipo_material_cubierta" not in f:
            g = re.search(r"^(\S+)\s+(.+?)\s+\d{2,3}\s*x\s*\d{2,3}\s+.*?(\d{2,3})\s+Cubiertas",
                          fila)
            if g:
                f["tipo_material_cubierta"] = g.group(1)
                f["gramaje_cubierta"] = _numero(g.group(3))

    bloque = re.search(r"IMPRESION\n(.*?)(?:\nPágina|\Z)", texto, re.S)
    for fila in (bloque.group(1).splitlines() if bloque else []):
        if re.match(r"^Interiores\b", fila) and "colores_interior" not in f:
            f["colores_interior"] = _color_de_fila(fila)
        if re.match(r"^Cubiertas\b", fila) and "colores_cubierta" not in f:
            f["colores_cubierta"] = _color_de_fila(fila)

    f["lleva_laminas"] = "si" if re.search(r"\bL[áa]minas\b", texto) else "no"

    # El acabado. «TBC» es «por confirmar» y NO es un acabado: se deja en None,
    # que es lo que dice el esquema. Tomarlo por un valor sería inventarse una
    # decisión que la imprenta todavía no ha tomado.
    m = re.search(r"Acabado de cubierta\s+(.+)", texto)
    acabado = (m.group(1).strip() if m else None)
    f["acabado_cubierta"] = None if not acabado or acabado.upper().startswith("TBC") \
        else acabado
    return f


# ---------------------------------------------------------------------------
# El presupuesto
# ---------------------------------------------------------------------------

def ficha_de_presupuesto(texto):
    """
    Lo mismo, leído del presupuesto que manda el comercial.

    Viene en inglés y con otro vocabulario —`TPS`, `Extent`, `Sewn paperback`,
    `Artboard`— que este lector devuelve tal cual. Traducirlo es trabajo del
    esquema, y lo que el esquema no cubra saldrá como aviso en vez de perderse
    aquí sin que nadie se entere.
    """
    f = {}
    m = re.search(r"\bTPS\s+(\d{2,3})\s*x\s*(\d{2,3})\s*mm", texto, re.IGNORECASE)
    if m:
        f["formato_ancho_mm"] = _numero(m.group(1))
        f["formato_alto_mm"] = _numero(m.group(2))

    m = re.search(r"\bExtent\s+(\d{2,4})\s*pp", texto, re.IGNORECASE)
    f["paginas"] = _numero(m.group(1)) if m else None

    # «3000 cps. = EUR 2,75 /cp» — la primera cantidad es la tirada base.
    m = re.search(r"([\d.,]+)\s*cps?\.", texto, re.IGNORECASE)
    f["tirada"] = _numero(m.group(1)) if m else None

    # «Inside: 4/4 80gsm. Offset» — color, gramaje y familia en una línea.
    m = re.search(r"Inside:\s*(\d/\d)?\s*(\d{2,3})\s*gsm\.?\s*([A-Za-z0-9 ]+)?",
                  texto, re.IGNORECASE)
    if m:
        f["colores_interior"] = m.group(1)
        f["gramaje_interior"] = _numero(m.group(2))
        f["tipo_papel_interior"] = (m.group(3) or "").strip().rstrip("*").strip() or None

    m = re.search(r"Cover:\s*(\d/\d)?\s*(\d{2,3})\s*gsm\.?\s*([A-Za-z0-9 ]+)?",
                  texto, re.IGNORECASE)
    if m:
        f["colores_cubierta"] = m.group(1)
        f["gramaje_cubierta"] = _numero(m.group(2))
        f["tipo_material_cubierta"] = (m.group(3) or "").strip().rstrip("*").strip() or None

    m = re.search(r"Ref:\s*((?:97[89][-\s]?)?(?:\d[-\s]?){9}[\dXx])",
                  texto, re.IGNORECASE)
    f["_isbn"] = re.sub(r"[^0-9Xx]", "", m.group(1)) if m else None

    m = re.search(r"Binding\s*\n\s*(.+)", texto, re.IGNORECASE)
    f["encuadernacion"] = m.group(1).strip() if m else None

    m = re.search(r"Finishing\s*\n\s*(.+)", texto, re.IGNORECASE)
    f["acabado_cubierta"] = m.group(1).strip() if m else None

    # El presupuesto no lleva ni el cliente como razón social ni el nivel de
    # calidad ni las láminas. Se dejan en None a propósito: un hueco declarado
    # es una respuesta, y el esquema dice que un hueco no descarta.
    for k in ("cliente", "nivel_calidad", "lleva_laminas", "marca_papel_interior"):
        f.setdefault(k, None)
    return f


def ficha_de(texto):
    """El lector que corresponda, o (None, motivo) si no se reconoce."""
    if es_orden(texto):
        return ficha_de_orden(texto), "orden de fabricación"
    if es_presupuesto(texto):
        return ficha_de_presupuesto(texto), "presupuesto"
    if not (texto or "").strip():
        return None, ("el PDF no tiene texto: está escaneado y este sistema no "
                      "hace reconocimiento óptico")
    return None, "no se reconoce como orden de fabricación ni como presupuesto"
