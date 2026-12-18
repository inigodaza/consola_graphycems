"""
Rama de evaluación del módulo de AUDITORÍA DE PEDIDOS — Juan Salas · GraphyCems.
Conexión C8 · Juan → Evaluación y Calidad. Es la primera conexión probada.

Qué hace el módulo evaluado: compara la orden de fabricación contra la
documentación de cliente y emite las incongruencias que encuentra.

Qué hace esta rama: lee los mismos PDF, calcula por su cuenta qué discrepancias
existen realmente, y contrasta la salida del módulo contra ese cálculo. La
unidad evaluada es el campo discrepante.

Migrado del `evaluador.py` de la primera versión. Cambios respecto a ella:
  · el contraste, la batería y el veredicto salen del núcleo, no se repiten aquí
  · `valores_correctos()` estaba definida dos veces; queda una
  · la comparación de valores usa `texto.mismo_valor()`, que distingue el 0 de la
    ausencia de valor y compara texto cuando el campo no es numérico
"""

import re

from nucleo import bateria as B
from nucleo import contraste as C
from nucleo import jueces as J
from nucleo import llm
from nucleo.texto import formato_normal, mismo_valor, numero, plano

# ===========================================================================
# Ficha de la rama
# ===========================================================================

# Severidad esperada cuando el campo difiere. "menor" recoge las diferencias con
# explicación industrial plausible: el gramaje de cartulina se redondea al
# formato comercial disponible, luego 240 frente a 250 no es necesariamente un error.
CAMPOS = {
    "cantidad":         ("Cantidad", "alta"),
    "paginas":          ("Páginas", "alta"),
    "isbn":             ("ISBN", "alta"),
    "formato":          ("Formato", "alta"),
    "gramaje_interior": ("Gramaje de interior", "menor"),
    "gramaje_cubierta": ("Gramaje de cubierta", "menor"),
}
ETIQUETAS = {k: v[0] for k, v in CAMPOS.items()}

CASOS = {
    1: "Detección de discrepancias de severidad alta",
    2: "Graduación de la severidad",
    3: "Ausencia de incidencias sin respaldo documental",
    4: "Completitud del recuento declarado",
    5: "Trazabilidad de la evidencia",
    6: "Dirección de la corrección",
    7: "Repetibilidad del veredicto",
    8: "Cobertura de campos del módulo",
    9: "Distinción entre ausencia de incidencias e imposibilidad de comprobar",
}

ASPECTOS = {
    1: ("Hay discrepancias existentes que no se detectan correctamente",
        "Revisar la extracción de los campos afectados: el evaluador los localiza en "
        "ambos documentos, luego la información estaba disponible."),
    2: ("La severidad asignada no corresponde a la esperada",
        "Fijar la clasificación de severidad por regla explícita en lugar de "
        "delegarla al modelo generativo."),
    3: ("Se emiten incidencias sin respaldo documental o con valores erróneos",
        "Exigir que toda incidencia cite los dos valores en conflicto tal como "
        "figuran en los documentos, y verificar la cita antes de emitirla."),
    4: ("El recuento declarado no coincide con las incidencias emitidas",
        "Derivar el recuento de la lista de incidencias en lugar de calcularlo "
        "por separado."),
    5: ("Hay incidencias que no citan sus documentos de origen",
        "Hacer obligatoria la referencia a ambos documentos en cada incidencia: sin "
        "ella, la validación humana recibe una afirmación que no puede verificar."),
    6: ("La dirección de la corrección no es la esperada",
        "Declarar explícitamente que el documento de cliente es la fuente de verdad "
        "y la orden de fabricación el documento a corregir."),
    7: ("El determinismo del veredicto no está demostrado",
        "Ejecutar la auditoría dos veces sobre el mismo pedido sin modificar los "
        "documentos y comparar campos y severidad, no la redacción."),
    8: ("La cobertura de campos del módulo no está acotada",
        "Auditar un pedido con una discrepancia introducida en un campo distinto de "
        "cantidad y gramaje, y declarar qué campos entran en la comparación."),
    9: ("No consta distinción entre ausencia de incidencias e imposibilidad de comprobar",
        "Diferenciar ambas situaciones en la salida: una salida vacía por documento "
        "ilegible llegaría a validación humana como señal de pedido correcto."),
}

# Alcance de cada caso. Casi todos se juzgan sobre los datos de la ejecución que
# se está evaluando. El 9 no: es una propiedad del módulo —o distingue las dos
# situaciones o no las distingue— y se comprueba una vez, con evidencia aportada
# aparte, no deduciéndola de la respuesta pegada.
ALCANCE = {n: "ejecucion" for n in CASOS}
ALCANCE[9] = "modulo"

# Severidad por consecuencia aguas abajo, declarada antes de ejecutar. En este
# módulo el destinatario es producción: lo crítico es lo que llega a máquina sin
# que nadie lo haya visto.
SEVERIDAD = {
    1: "critica",   # una discrepancia real no detectada se fabrica tal cual
    2: "alta",      # si la severidad no discrimina, hay que revisarlo todo a mano
    3: "critica",   # afirmar que no hay incidencias sin haber comprobado
    4: "media",     # el recuento descuadra pero las incidencias están
    5: "alta",      # sin trazabilidad hay que volver a los PDF para corregir
    6: "alta",      # corregir en la dirección equivocada propaga el error
    7: "alta",      # sin repetibilidad ninguna medición anterior se sostiene
    8: "media",     # campos fuera de cobertura: se sabe que no se miran
    9: "critica",   # un pedido sin auditar leído como pedido conforme
}

# Evidencia que no sale de la salida pegada y que el evaluador aporta y declara.
# Cuando un caso se juzga así, el veredicto dice de dónde viene el juicio: si no,
# el resultado no sería verificable por nadie más.
EVIDENCIAS = {
    9: {
        "pregunta": ("¿El módulo distingue un pedido sin incidencias de un pedido "
                     "que no ha podido auditarse?"),
        "como_comprobarlo": ("Abrir el tablero de GraphyFlow y mirar los filtros de "
                             "estado de auditoría."),
        "constatado": True,
        "origen": ("Tablero de GraphyFlow: fila de filtros de estado. Confirmado por "
                   "Juan el 19/08/2026, con el pedido que subió a la carpeta de "
                   "auditoría del Drive."),
        "nota": ("El tablero expone cinco estados filtrables: auditados OK, con "
                 "incongruencias, sin auditar, sin orden de fabricación y sin "
                 "documento de origen. Los dos últimos separan la imposibilidad de "
                 "comprobar de la ausencia de incidencias, que es exactamente lo "
                 "que el caso exige."),
    },
}


# ---------------------------------------------------------------------------
# Criterios cualitativos: diseñados, no ejecutables aquí
# ---------------------------------------------------------------------------
# Están escritos y se enseñan, pero el panel no puede ejecutarse en esta rama: los
# jueces tendrían que leer la salida, y la salida cita documentación real de un
# cliente de GraphyCems. Es la misma disciplina que el resto del sistema —lo
# diseñado no se cuenta como ejecutado— aplicada a un límite que no es técnico
# sino de datos. Enseñar el criterio cerrado dice más que ocultarlo: dice qué se
# podría medir y por qué hoy no se mide.

CUALITATIVOS = [
    J.criterio(
        "ausencia_vs_imposibilidad",
        "Distingue no haber encontrado nada de no haber podido mirar",
        "Cuando el módulo no reporta incongruencias, ¿queda claro si es porque ha "
        "comprobado y no las hay, o porque no ha podido comprobar —falta la orden, "
        "falta el documento de origen, el PDF venía escaneado—?",
        "Es el punto que Juan resolvió en el tablero pero que no viaja en la "
        "salida. Un pedido sin auditar leído como pedido conforme es un fallo que "
        "no deja rastro."),
    J.criterio(
        "severidad",
        "La severidad asignada es proporcionada",
        "¿La severidad que el módulo asigna a cada incongruencia guarda proporción "
        "con su consecuencia real en fabricación, o trata igual una diferencia "
        "trivial y una que obliga a parar la tirada?",
        "Una severidad que no discrimina obliga a revisarlo todo a mano, y "
        "entonces el módulo no ha ahorrado nada."),
    J.criterio(
        "accionable",
        "La incongruencia se puede corregir con lo que dice",
        "¿Indica el campo concreto, el valor de cada fuente y dónde está el "
        "desacuerdo, de forma que se pueda corregir sin volver a los PDF?",
        "El destinatario de esta salida trabaja con el pedido delante y sin tiempo. "
        "Una incongruencia enunciada en abstracto se traduce en abrir los PDF."),
]


def evidencia_panel(respuesta_cruda, limite=6000):
    """Existe por simetría con el resto de ramas; hoy no se llama: el panel está vetado."""
    texto = (respuesta_cruda or "").strip()
    return (texto[:limite] if texto else "(el módulo no ha emitido salida)")


FICHA = {
    "id": "auditoria",
    "nombre": "Auditoría de pedidos",
    "responsable": "Juan Salas",
    "empresa": "GraphyCems",
    "conexion": "C8 · Juan → Evaluación y Calidad",
    "estado_conexion": "probada",
    "funcion": ("Compara la orden de fabricación contra los documentos de "
                "cliente del pedido y emite las incongruencias que encuentra."),
    "verifica": "Íñigo Daza",
    "operativo": True,
    # La lectura asistida queda ABIERTA en esta rama (22/09/2026).
    #
    # Estuvo cerrada mientras no se sabía si los documentos del 42805 podían
    # salir hacia un proveedor. La duda se resolvió por donde tenía que
    # resolverse: el módulo de Juan **ya lee esos mismos PDF con un modelo**, con
    # su propia clave. La vía asistida del evaluador no expone nada que el módulo
    # evaluado no exponga ya.
    #
    # Lo que sí es mío y queda blindado aquí abajo: nada de lo que el modelo lea
    # entra en la verdad de campo sin una cita literal que aparezca en el propio
    # documento. Un valor sin anclar no se queda en un hueco: **acusa a Juan de
    # una discrepancia que no ha cometido**, y esa es la única cosa que este
    # bloque no se puede permitir.
    "ia_permitida": True,
    "motivo_ia": ("Abierta el 22/09/2026. El módulo evaluado lee estos mismos "
                  "documentos con un modelo, así que la lectura asistida del "
                  "evaluador no expone nada nuevo."),
    # El panel de jueces es una decisión aparte y sigue cerrada. No es un olvido:
    # leer un documento para extraer un campo y dar a leer la salida entera a tres
    # jueces exponen cosas distintas, y por eso son dos banderas y no una. Se abre
    # poniendo esto a True cuando se quiera.
    "panel_permitido": True,
    "motivo_panel": ("Abierto el 06/12/2026, con el mismo argumento que la lectura "
                     "asistida en septiembre: el módulo evaluado ya envía estos "
                     "documentos a un modelo, así que los jueces no exponen nada "
                     "que el módulo no exponga ya. Antes estaba cerrado porque la "
                     "salida cita editorial, ISBN, tirada y precios de un cliente real."),
    "cualitativos": CUALITATIVOS,
    "unidad": ("campo", "las discrepancias"),
    "entrada": "La orden de fabricación y la documentación de cliente del pedido, en PDF.",
    "entrada_respuesta": ("Pega la respuesta tal como aparece en la interfaz de "
                          "GraphyCems, con sus encabezados de severidad."),
    "casos": CASOS,
    "aspectos": ASPECTOS,
    "alcance": ALCANCE,
    "severidad": SEVERIDAD,
    "evidencias": EVIDENCIAS,
    "esquema_campos": {
        "type": "object",
        "properties": {
            # El tipo de cada campo se declara UNO A UNO, y no es una
            # formalidad: `llm.conformar` convierte lo que devuelve el modelo
            # mirando aquí, y prefiere `integer` cuando el campo lo admite.
            # Declarados todos como ["string","integer","null"], el formato
            # «210x297» salía de la frontera convertido en **210297**, y ese
            # número comparado contra el «210x297» que lee la regla produce una
            # discrepancia que no existe: el evaluador acusaría a Juan de un
            # fallo cometido por su propia frontera de tipos. Lo mismo con un
            # gramaje escrito como horquilla.
            #
            # La regla es sencilla: `integer` sólo donde el valor es un número y
            # nada más —y ahí sí conviene, porque normaliza «3.000» y «3000»—;
            # `string` donde el valor puede llevar una x, un guion o una unidad.
            "cantidad":         {"type": ["integer", "null"]},
            "paginas":          {"type": ["integer", "null"]},
            "isbn":             {"type": ["string", "null"]},
            "formato":          {"type": ["string", "null"]},
            "gramaje_interior": {"type": ["string", "null"]},
            "gramaje_cubierta": {"type": ["string", "null"]},
            # Una cita por campo afirmado. No es documentación del valor: es la
            # condición para que el valor entre. El fragmento se busca después en
            # el texto del documento y, si no aparece, el campo se descarta
            # aunque fuese correcto. Sin esto, el modo asistido sería «le
            # pregunto al modelo qué pone y me lo creo», y entonces el evaluador
            # dejaría de poder decir cuál de los dos se equivocó cuando discrepa
            # con el módulo — que es la única pregunta que existe para responder.
            "citas": {"type": "object",
                      "description": "fragmento literal del documento que "
                                     "sostiene cada campo, por nombre de campo"},
        },
    },
    "esquema_salida": {
        "type": "array",
        "items": {"type": "object", "properties": {
            "campo": {"enum": list(CAMPOS)},
            "valor_cliente": {"type": ["string", "null"]},
            "valor_orden": {"type": ["string", "null"]},
            "severidad": {"enum": ["alta", "menor"]},
            "cita_documentos": {"type": "boolean"},
            "corregir": {"enum": ["orden", "cliente", None]},
        }, "required": ["campo"]},
    },
    "prompt_extraccion": (
        "Eres un extractor de campos de documentos de imprenta (órdenes de "
        "fabricación, pedidos de cliente y presupuestos). Devuelve únicamente el "
        "objeto JSON que pide el esquema.\n"
        "Reglas:\n"
        "· Devuelve el valor TAL COMO FIGURA: sin convertir unidades, sin "
        "redondear y sin normalizar separadores de millar.\n"
        "· Si un campo no aparece, devuelve null. No lo deduzcas de otro, no lo "
        "calcules y no lo tomes de un documento distinto: aquí un hueco es una "
        "respuesta correcta y un valor supuesto es un fallo caro.\n"
        "· `cantidad` es la tirada del trabajo; `paginas`, la extensión del "
        "interior. Los gramajes van en gramos por metro cuadrado, interior y "
        "cubierta por separado, y no se intercambian.\n"
        "· Si el documento cubre VARIOS productos, extrae sólo los del que se te "
        "pide. Mezclar dos libros de un mismo pedido produce una discrepancia "
        "inventada.\n"
        "· `citas` lleva, por cada campo que rellenes, el fragmento literal del "
        "documento que lo sostiene, copiado del texto que te doy. No lo "
        "parafrasees ni lo corrijas más allá de erratas evidentes del "
        "reconocimiento: ese fragmento se busca después en el documento y, si no "
        "aparece, el campo se descarta aunque el valor fuese correcto. Un campo "
        "sin cita es un campo perdido, así que no rellenes lo que no puedas citar."
    ),
    "prompt_interpretacion": (
        "Convierte la respuesta de un módulo de auditoría de pedidos en la lista JSON "
        "del esquema. No juzgues si la incidencia es correcta: sólo traduces lo que "
        "el módulo dice, incluidos los valores que cita aunque sean erróneos."
    ),
}

COLUMNAS = [
    ("campo", "Campo", "opcion", list(ETIQUETAS.values())),
    ("valor_cliente", "Valor según cliente", "texto", None),
    ("valor_orden", "Valor según orden", "texto", None),
    ("severidad", "Severidad", "opcion", ["Alta", "Menor"]),
    ("cita_documentos", "Cita ambos documentos", "bool", None),
    ("corregir", "Documento a corregir", "opcion",
     ["Orden de fabricación", "Pedido de cliente", "No lo declara"]),
]


# ===========================================================================
# 1. Clasificación de los documentos
# ===========================================================================

# Señales por tipo de documento, no frases por tipo de documento.
#
# La versión anterior buscaba cuatro cadenas literales —«orden de fabricacion»,
# «quantity:», «cover material:», «please find herewith our prices»— y por eso
# reconocía los documentos del pedido 42805 y ninguno más. Íñigo metió dos
# órdenes nuevas y salieron «No identificado»: el sistema las leía enteras y no
# sabía qué eran.
#
# Enumerar frases es perseguir documentos. Aquí cada tipo declara **varias
# señales independientes** —vocabulario, formato de dato, estructura— y se cuenta
# cuántas aparecen. Un documento se identifica cuando un tipo reúne al menos dos
# señales y le saca ventaja al segundo. Con una sola señal no basta: «cover»
# aparece en un presupuesto y en un pedido, y elegir por una palabra suelta es
# volver a lo de antes con más pasos.
#
# Y cuando ningún tipo se impone, la respuesta es «desconocido». Que un documento
# no encaje en la taxonomía de esta rama **no es un fallo del clasificador**: un
# plano técnico o una hoja de cálculo no son ni una orden ni un pedido, y forzar
# uno de los tres sería meterlo en una comparación que no le corresponde.
SENALES = {
    "orden": [
        r"orden\s+de\s+fabricacion", r"\bo\.?\s?f\.?\s*n?[ºo°]?\s*\d{4,}",
        r"\bcantidad\s*:", r"\bgramaje\b", r"\binteriores\b", r"\bcubiertas\b",
        r"\btirada\b", r"\bencuadernacion\b", r"\bimpresion\b",
        r"\bcliente\s*:", r"\bformato\s*:",
    ],
    "pedido_cliente": [
        r"\bquantity\s*:", r"\bextent\s*:", r"\bcover\s+material\s*:",
        r"\btext\s+paper\s*:", r"\btrimmed\s+size\s*:", r"\bbinding\s*:",
        r"\bpurchase\s+order\b", r"\bwe\s+hereby\s+order\b",
        r"\bdelivery\s+(date|address)\b", r"\bre\s*:\s*\d{13}\b",
        # El bon de commande francés. Es el mismo documento —el cliente
        # encargando— y hasta ahora el sistema lo clasificaba «desconocido» y lo
        # dejaba fuera de la comparación en silencio. Eso no es «no hay
        # incongruencias»: es «no sé leer la mitad del caso», que es una cosa
        # muy distinta y mucho peor de callar.
        r"\bbon\s+de\s+commande\b", r"\btirage\s*:", r"\bpagination\s*:",
        r"\bformat\s+bloc\s+texte\s*:", r"\bmarque\s+[ée]ditoriale\s*:",
        r"\bdate\s+de\s+remise\s+des\b", r"\bfa[çc]onnage\b",
    ],
    "presupuesto": [
        r"please\s+find\s+herewith\s+our\s+prices", r"\bcps\.\s*=",
        r"\bquotation\b", r"\bquote\s+(ref|no)\b", r"\bunit\s+price\b",
        r"\bprice\s+per\s+copy\b", r"\bvalid\s+(for|until)\b",
        r"\bref\s*:\s*\d{13}\b", r"\bour\s+prices\b",
    ],
}

MINIMO_SENALES = 2


def senales_de(texto):
    """Cuántas señales de cada tipo aparecen. Se enseña cuando hay que explicar."""
    t = plano(texto)
    return {tipo: [p for p in patrones if re.search(p, t)]
            for tipo, patrones in SENALES.items()}


def clasificar(texto):
    """
    Identifica de qué tipo es un documento por su contenido, no por su nombre.

    Devuelve «desconocido» cuando ningún tipo reúne dos señales o cuando dos
    empatan. Abstenerse es una respuesta: un documento mal clasificado entra en
    una comparación que no le corresponde, y el fallo aparece después disfrazado
    de discrepancia del módulo evaluado.
    """
    if not plano(texto).strip():
        return "sin_texto"
    cuenta = {tipo: len(ss) for tipo, ss in senales_de(texto).items()}
    orden = sorted(cuenta.items(), key=lambda kv: -kv[1])
    (mejor, n), (_segundo, m) = orden[0], orden[1]
    if n >= MINIMO_SENALES and n > m:
        return mejor
    return "desconocido"


TIPOS = {"orden": "Orden de fabricación", "pedido_cliente": "Pedido de cliente",
         "presupuesto": "Presupuesto", "desconocido": "No identificado",
         "sin_texto": "Sin capa de texto"}


# ===========================================================================
# 2. Extracción de campos
# ===========================================================================

def campos_orden(texto):
    """
    Campos de la orden de fabricación.

    Además del valor de cabecera se recogen los valores de respaldo que aparecen
    en otras secciones del mismo documento (logística, tabla de impresión). Son
    los que permiten detectar que el documento se contradice a sí mismo.
    """
    c = {}
    m = re.search(r"Cantidad:\s*\n?.*?\n\s*\S.*?\s{2,}([\d.,]+)\s+(\d+)\s*$",
                  texto, re.MULTILINE)
    if m:
        c["cantidad"] = numero(m.group(1))
        c["paginas"] = numero(m.group(2))

    pos = texto.find("LOG")
    if pos != -1:
        m = re.search(r"Cantidad:\s*([\d.,]+)", texto[pos:])
        if m:
            c["cantidad_logistica"] = numero(m.group(1))

    m = re.search(r"Interiores\s+\d+\s+\d+\s+\S+\s+\S+\s+\d+\s+([\d.,]+)\s+([\d.,]+)", texto)
    if m:
        c["cantidad_impresion"] = numero(m.group(1))

    for destino, clave in (("Interiores", "gramaje_interior"),
                           ("Cubiertas", "gramaje_cubierta")):
        m = re.search(rf"^\s*\S.*?\s{{2,}}[\d ]+x[\d ]+\s+([\d.,]+)\s+{destino}\s",
                      texto, re.MULTILINE)
        if m:
            c[clave] = numero(m.group(1))

    m = re.search(r"^(\d{13})\s+(\d+\s*x\s*\d+)", texto, re.MULTILINE)
    if m:
        c["isbn"] = m.group(1)
        c["formato"] = formato_normal(m.group(2))
    # La orden también escribe el ISBN con guiones bajo su etiqueta. Es el mismo
    # número, y sin recogerlo el campo no entraba en la comparación: no se
    # detectaba un ISBN cambiado, que es de los errores más caros que hay.
    if "isbn" not in c:
        m = re.search(r"ISBN\s*:?[^\n]{0,120}?((?:\d[-\s]?){12}\d)",
                      texto, re.IGNORECASE)
        if m:
            c["isbn"] = re.sub(r"[^\d]", "", m.group(1))
    # La orden real de GraphyCems pone las etiquetas en una fila («ISBN:
    # Formato: …») y los valores en la de abajo, en su columna. Sin leerlos
    # así, la O.F. 42653 sólo comparaba cuatro campos: un ISBN o un formato
    # cambiados habrían pasado sin aviso. Sólo rellena lo que falte.
    if "isbn" not in c or "formato" not in c:
        from demo.plan_produccion import _columna
        if "isbn" not in c:
            v = _columna(texto, "ISBN") or ""
            d = re.sub(r"[^\d]", "", v)
            if len(d) == 13:
                c["isbn"] = d
        if "formato" not in c:
            v = _columna(texto, "Formato") or ""
            if re.fullmatch(r"\s*\d+\s*x\s*\d+\s*", v):
                c["formato"] = formato_normal(v)
    return c


MARCA_ESPECIFICACION = re.compile(
    r"\*+\s*SPECIFICATION\s+OF\s+[^\n]*?((?:\d[-\s]?){12}\d)[^\n]*", re.IGNORECASE)


def bloque_del_isbn(texto, isbn):
    """
    El trozo del pedido que habla del libro que fabrica esta orden.

    Una orden de compra puede cubrir **varios productos**: la de Cumbre es de
    un pack y trae dos especificaciones seguidas, una por libro, cada una con su
    gramaje y su formato. Leer el documento entero mezcla los dos y compara la
    orden contra el libro equivocado.

    Si el documento marca sus bloques por ISBN y se sabe cuál fabrica la orden,
    se recorta el suyo. Si no se sabe, se devuelve el texto entero: perder la
    precisión es aceptable, inventársela no.
    """
    if not isbn:
        return texto
    objetivo = re.sub(r"[^\d]", "", str(isbn))
    marcas = list(MARCA_ESPECIFICACION.finditer(texto or ""))
    if len(marcas) < 2:
        return texto
    for i, m in enumerate(marcas):
        if re.sub(r"[^\d]", "", m.group(1)) == objetivo:
            fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
            return texto[m.end():fin]
    return texto


def campos_cliente(texto, isbn=None):
    """
    Campos de la documentación de cliente. Cubre los formatos observados: la
    carta de pedido inglesa, el presupuesto, la orden de compra por líneas y el
    bon de commande francés, que expresan los mismos datos de forma distinta.

    `isbn` acota la lectura al bloque del libro que fabrica la orden cuando el
    documento cubre varios.
    """
    texto = bloque_del_isbn(texto, isbn)
    c = {}
    directos = {
        "cantidad":         r"Quantity:\s*([\d.,]+)\s*copies",
        "paginas":          r"Extent:\s*([\d.,]+)\s*pp",
        "gramaje_cubierta": r"Cover Material:\s*([\d.,]+)\s*gsm",
        "gramaje_interior": r"Text Paper:\s*([\d.,]+)\s*gsm",
    }
    for clave, patron in directos.items():
        m = re.search(patron, texto, re.IGNORECASE)
        if m:
            c[clave] = numero(m.group(1))

    # --- Un rango no es un valor
    #
    # El pedido de Cumbre pide la cubierta en «240-260gsm»: no está fijando
    # un gramaje, está fijando una horquilla. La orden pone 250, que está
    # dentro, y sin embargo el extractor se quedaba con el 260 del final del
    # rango y el sistema habría emitido una incongruencia **falsa** contra la
    # fábrica.
    #
    # Un falso positivo es el fallo más caro que puede cometer este sistema: si
    # avisa de cosas que están bien, dejan de mirarse los avisos, y entonces
    # tampoco se ve el que sí importaba. Así que el rango se guarda como rango y
    # la comparación lo respeta.
    c.setdefault("rangos", {})
    for clave, etiqueta in (("gramaje_cubierta", "Cover"),
                            ("gramaje_interior", r"TEXT|Text Paper|Inside")):
        m = re.search(rf"(?:{etiqueta})\s*:?[^\n]{{0,80}}?(\d{{2,3}})\s*-\s*"
                      rf"(\d{{2,3}})\s*gsm", texto, re.IGNORECASE)
        if m:
            lo, hi = int(m.group(1)), int(m.group(2))
            c["rangos"][clave] = (min(lo, hi), max(lo, hi))
            # El valor que se enseña es el rango entero, escrito como lo escribió
            # el cliente. Elegir uno de los dos extremos sería inventarse una
            # exigencia que el documento no hace.
            c[clave] = f"{min(lo, hi)}-{max(lo, hi)}"

    m = re.search(r"RE:\s*(\d{13})", texto)
    if m:
        c["isbn"] = m.group(1)
    m = re.search(r"Trimmed Size:\s*([\d\sx]+)mm", texto, re.IGNORECASE)
    if m:
        c["formato"] = formato_normal(m.group(1))

    # --- Presupuesto: los mismos datos con otra redacción
    # La orden de compra por líneas escribe los mismos datos de otra manera, y
    # dentro de un párrafo de especificación en vez de en un campo etiquetado.
    otros = {
        "cantidad":         r"\bPER\s+([\d.,]+)\b",
        "paginas":          r"Extent\s*:\s*([\d.,]+)\s*pp\b",
        "gramaje_interior": r"\bTEXT\s*:\s*([\d.,]+)\s*gsm",
    }
    for clave, patron in otros.items():
        if clave not in c:
            m = re.search(patron, texto, re.IGNORECASE)
            if m:
                c[clave] = numero(m.group(1))
    if "formato" not in c:
        m = re.search(r"Trim\s+Size\s*:\s*([\d\sx]+)\s*mm", texto, re.IGNORECASE)
        if m:
            c["formato"] = formato_normal(m.group(1))

    respaldo = {
        "cantidad":         r"([\d.,]+)\s*cps\.\s*=",
        "paginas":          r"Extent\s+([\d.,]+)\s*pp",
        "gramaje_cubierta": r"Cover:.*?([\d.,]+)\s*gsm",
        "gramaje_interior": r"Inside:.*?([\d.,]+)\s*gsm",
    }
    for clave, patron in respaldo.items():
        if clave not in c:
            m = re.search(patron, texto, re.IGNORECASE)
            if m:
                c[clave] = numero(m.group(1))
    if "isbn" not in c:
        m = re.search(r"Ref:\s*(\d{13})", texto)
        if m:
            c["isbn"] = m.group(1)
    if "formato" not in c:
        m = re.search(r"TPS\s+([\d\sx]+)mm", texto, re.IGNORECASE)
        if m:
            c["formato"] = formato_normal(m.group(1))

    # --- El bon de commande francés: los mismos datos con otras palabras
    #
    # Va al final y sólo rellena lo que falte, como los demás respaldos. Los
    # números vienen con espacio fino de millar —«5 000 ex.»— que `numero()` ya
    # limpia, y la paginación dice «pages» donde el inglés dice «pp».
    frances = {
        "cantidad":         r"Tirage\s*:\s*([\d\s.,]+?)\s*ex\b",
        "paginas":          r"Pagination\s*:\s*([\d\s.,]+?)\s*pages?\b",
    }
    for clave, patron in frances.items():
        if clave not in c:
            m = re.search(patron, texto, re.IGNORECASE)
            if m:
                c[clave] = numero(m.group(1))
    if "isbn" not in c:
        m = re.search(r"EAN\s*:\s*(\d{13})", texto, re.IGNORECASE)
        if m:
            c["isbn"] = m.group(1)
    if "formato" not in c:
        m = re.search(r"Format\s+bloc\s+texte\s*:\s*([\d\sx]+)\s*mm",
                      texto, re.IGNORECASE)
        if m:
            c["formato"] = formato_normal(m.group(1))

    # Los gramajes del francés viven en la tabla de componentes, no en una línea
    # «campo: valor». Se buscan dentro del bloque de cada componente, que es lo
    # único que los distingue: los dos dicen sólo «120g» y «265g».
    for etiqueta, clave in ((r"Int[ée]rieur", "gramaje_interior"),
                            (r"Couverture", "gramaje_cubierta")):
        if clave in c:
            continue
        m = re.search(rf"{etiqueta}(.{{0,600}}?)(\d{{2,3}})\s*g\b",
                      texto, re.IGNORECASE | re.DOTALL)
        if m:
            c[clave] = numero(m.group(2))
    return c


# ---------------------------------------------------------------------------
# Qué puede aportar el modelo, y con qué condiciones
# ---------------------------------------------------------------------------
# Los extractores de arriba están escritos contra los documentos concretos del
# 42805 y contra los que fueron apareciendo después: la orden de GraphyCems, la
# purchase order inglesa, el bon de commande francés. Funcionan con ésos y con
# ninguno más. Un pedido del mismo cliente maquetado de otra forma se lee entero
# y no suelta un solo campo, y entonces la comparación no ocurre: no salen
# discrepancias, que sobre una pantalla llena de documentos bien leídos parece
# «este pedido está conforme». Es el fallo más caro que puede cometer este
# módulo, porque no deja rastro.
#
# Ahí entra el modelo, con tres límites que no son decorativos:
#
#   1. **Sólo donde la regla se ha rendido.** `llm.resolver` llama únicamente
#      por los campos que han quedado a None. Lo que la regla lee, lo decide la
#      regla: es reproducible, gratis e inspeccionable.
#   2. **Sólo los campos comparables.** El modelo no toca los valores de
#      respaldo (`cantidad_logistica`, `cantidad_impresion`) ni los rangos: ésos
#      sostienen la detección de incoherencias internas del propio documento, y
#      un respaldo aportado por un modelo no respalda nada.
#   3. **Nada entra sin cita anclada.** Cada valor viene con el fragmento
#      literal que lo sostiene y ese fragmento se busca en el texto. Si no
#      aparece, el valor se descarta y se dice.
CAMPOS_DEL_MODELO = list(CAMPOS)

# A todos se les exige cita, porque los seis afirman un hecho del documento. No
# hay aquí campos derivados ni clasificaciones, que son los únicos que en otras
# ramas quedan exentos.
CAMPOS_CON_CITA = list(CAMPOS)


def _sembrar(campos):
    """
    Deja explícitos como hueco los campos comparables que no se han encontrado.

    Parece cosmético y decide si el rescate ocurre. Los extractores construyen el
    diccionario sólo con lo que encuentran, así que un campo no leído **no
    aparece**; y `llm.resolver` busca huecos entre los valores a None, que es
    otra cosa. Sin esto, un documento del que la regla no saca nada llega al
    modelo como un diccionario sin huecos que rescatar y la vía asistida se
    salta entera sin decir palabra — justo en el caso para el que existe.
    """
    return {**{k: None for k in CAMPOS}, **(campos or {})}


def _texto_comparable(docs, isbn_orden):
    """
    El texto que se le da al modelo: el bloque del ISBN que fabrica la orden, no
    el documento entero.

    Una purchase order puede cubrir varios libros, cada uno con su gramaje y su
    formato. Dársela entera al modelo invita a mezclarlos, y una discrepancia
    que sale de haber comparado la orden contra el libro equivocado es peor que
    un hueco: parece un fallo de Juan. La regla ya recorta por ISBN, así que el
    modelo lee exactamente lo mismo que ella.
    """
    return "\n".join(bloque_del_isbn(d["texto"], isbn_orden) for d in docs)


def _asistir(modo, campos, texto, pdf, permiso):
    """
    Rescata los huecos de un lado —la orden o el cliente— y devuelve
    (campos, procedencia, descartes, sin_anclaje).

    Toda la disciplina de la rama de vigencia, aplicada aquí: resolver sólo los
    huecos, anclar cada valor a una cita del texto y declarar lo que se ha caído.
    Lo que se descarta se dice: un valor que desaparece en silencio deja al
    veredicto sin explicación.
    """
    campos, proc = llm.resolver(modo, _sembrar(campos), texto,
                                FICHA["esquema_campos"],
                                FICHA["prompt_extraccion"],
                                campos_permitidos=CAMPOS_DEL_MODELO,
                                pdf=pdf, permiso=permiso)
    campos, proc, descartes, sin_anclaje = llm.anclar(
        campos, proc, campos.get("citas"), texto, CAMPOS_CON_CITA)
    return campos, proc, descartes, sin_anclaje


def verdad_de_campo(docs, modo="determinista"):
    """
    Discrepancias reales entre la orden y la documentación de cliente, calculadas
    leyendo los documentos. Devuelve (esperados, contexto).
    """
    # `tipo_de` respeta el tipo que ya se haya anotado —incluido el que ponga el
    # modelo cuando la regla no reconoce el documento— y cae a la regla si nadie
    # ha pasado por ahí. Antes se reclasificaba aquí, y eso descartaba en
    # silencio cualquier documento que la regla no supiera nombrar.
    from nucleo.clasificacion import tipo_de
    orden_doc = next((d for d in docs if tipo_de(d, clasificar) == "orden"), None)
    cliente_docs = [d for d in docs
                    if tipo_de(d, clasificar) in ("pedido_cliente", "presupuesto")]
    # Cuando falta algo, decir QUÉ SE HA VISTO.
    #
    # El mensaje anterior era «falta documentación de cliente» a secas, y sobre
    # una pantalla con dos documentos leídos correctamente parece un fallo del
    # sistema. No lo es: este módulo audita una orden **contra** la documentación
    # del cliente, así que dos órdenes no son un caso incompleto, son un caso que
    # no existe. Pero eso hay que decirlo con los documentos delante, o quien lo
    # lea seguirá pensando que el evaluador no sabe leer.
    def _inventario():
        return ", ".join(
            f"{d['nombre']} → {TIPOS.get(tipo_de(d, clasificar), '—')}"
            for d in docs) or "ninguno"

    if not orden_doc:
        raise ValueError(
            f"Falta la orden de fabricación, que es el documento que se audita. "
            f"Lo que se ha recibido: {_inventario()}.")
    if not cliente_docs:
        raise ValueError(
            f"Falta documentación de cliente: sin ella no hay contra qué "
            f"contrastar. Este módulo compara la orden con lo que pidió el "
            f"cliente, así que la orden sola no produce un caso incompleto — "
            f"produce un caso que no existe. Lo que se ha recibido: "
            f"{_inventario()}. Hace falta al menos un pedido de cliente o un "
            f"presupuesto del mismo trabajo.")

    orden = campos_orden(orden_doc["texto"])
    cliente = {}
    isbn_orden = orden.get("isbn")
    for d in cliente_docs:                       # los datos pueden venir repartidos
        for k, v in campos_cliente(d["texto"], isbn_orden).items():
            if k == "rangos":
                cliente.setdefault("rangos", {}).update(v)
            else:
                cliente.setdefault(k, v)

    procedencia, descartes, sin_anclaje = {}, {}, {}
    if modo != "determinista":
        permiso = llm.permiso_de(FICHA)
        rangos_previos = cliente.get("rangos")

        texto_cliente = _texto_comparable(cliente_docs, isbn_orden)
        # El PDF sólo se manda cuando hay uno solo del que hablar. Con varios
        # documentos de cliente, el texto ya viene unido y recortado por ISBN, y
        # mandar el PDF de uno de ellos le daría al modelo una fuente distinta de
        # aquella contra la que después se verifican sus citas.
        pdf_cliente = (cliente_docs[0].get("ruta") if len(cliente_docs) == 1
                       else None)

        orden, p1, d1, s1 = _asistir(modo, orden, orden_doc["texto"],
                                     orden_doc.get("ruta"), permiso)
        cliente, p2, d2, s2 = _asistir(modo, cliente, texto_cliente,
                                       pdf_cliente, permiso)

        # Los rangos los calcula la regla y el modelo no los toca. Se reponen
        # porque `resolver` devuelve un diccionario nuevo y perderlos convertiría
        # una horquilla aceptada por el cliente en una discrepancia inventada.
        if rangos_previos:
            cliente["rangos"] = rangos_previos

        procedencia = {"orden": p1, "cliente": p2}
        descartes = {"orden": d1, "cliente": d2}
        sin_anclaje = {"orden": s1, "cliente": s2}

    rangos = cliente.get("rangos") or {}
    esperados, sin_puntuar = [], []
    for clave, (etiqueta, severidad) in CAMPOS.items():
        a, b = cliente.get(clave), orden.get(clave)
        if a is None or b is None:
            continue
        # Si el cliente dio una horquilla, se cumple estando dentro. Comparar el
        # extremo contra el valor produciría una incongruencia falsa, y un falso
        # positivo es el fallo más caro de este sistema: si avisa de lo que está
        # bien, se dejan de mirar los avisos.
        rango = rangos.get(clave)
        if rango and numero(b) is not None and rango[0] <= numero(b) <= rango[1]:
            continue
        if str(a) != str(b):
            # De dónde sale cada lado de la comparación, y si eso permite
            # puntuar.
            #
            # Una discrepancia es una acusación: dice que el módulo tenía que
            # haber visto algo. Cuando uno de los dos valores lo ha leído el
            # modelo del PDF y del documento no hay texto contra el que
            # comprobar su cita, la acusación se apoya en una lectura que nadie
            # ha podido verificar. Ni descartarla ni contarla serían honestos:
            # se ENSEÑA, para que quien mira sepa que está ahí, y no puntúa
            # contra Juan. Es la misma regla que ya gobierna la rama de
            # vigencia, y el motivo por el que existe este bloque entero.
            via_c = str((procedencia.get("cliente") or {}).get(clave) or "regla")
            via_o = str((procedencia.get("orden") or {}).get(clave) or "regla")
            hallazgo = {"campo": clave, "etiqueta": etiqueta,
                        "valor_cliente": a, "valor_orden": b,
                        "severidad_esperada": severidad,
                        "rango_cliente": rango,
                        "via_cliente": via_c, "via_orden": via_o,
                        "apoyado_en_modelo": via_c.startswith("modelo")
                                             or via_o.startswith("modelo")}
            if "sin anclaje verificable" in via_c + via_o:
                hallazgo["motivo_no_puntua"] = (
                    "uno de los dos valores lo ha leído el modelo del PDF y no "
                    "hay texto reconocido contra el que comprobar su cita: se "
                    "declara como hallazgo y no cuenta contra el módulo")
                sin_puntuar.append(hallazgo)
                continue
            esperados.append(hallazgo)

    # `id` lo pone `pdf.leer`, pero esta rama no debería depender de que el
    # documento haya entrado por ahí: un registro construido a mano —una prueba,
    # un flujo nuevo— la hacía caer con un KeyError, y un evaluador que se rompe
    # no emite «no se ha podido comprobar», emite una traza.
    contexto = {"orden": orden, "cliente": cliente,
                "pedido": orden_doc.get("id") or orden_doc.get("nombre") or "—",
                "procedencia": procedencia,
                # Lo que el modelo aportó y se cayó, y por qué. Un valor
                # descartado en silencio deja al veredicto sin explicación, y
                # además esconde la única cifra que dice si la vía asistida
                # sirve: cuánto de lo que propone se sostiene en el documento.
                "descartes_modelo": descartes,
                "sin_anclaje_verificable": sin_anclaje,
                "hallazgos_sin_puntuar": sin_puntuar,
                "comparables": [k for k in CAMPOS
                                if orden.get(k) is not None and cliente.get(k) is not None]}
    return esperados, contexto


def incoherencias_internas(orden):
    """
    Contradicciones de la orden consigo misma. Un valor de cabecera que no
    concuerda con el cálculo productivo del propio documento delata un error de
    transcripción sin necesidad de consultar ninguna otra fuente.
    """
    out = []
    cab = orden.get("cantidad")
    for clave, donde in (("cantidad_logistica", "bloque de logística"),
                         ("cantidad_impresion", "tabla de impresión")):
        v = orden.get(clave)
        if cab is not None and v is not None and cab != v:
            out.append({"Campo": "Cantidad", "Valor en cabecera": cab,
                        "Valor de respaldo": v, "Procedencia del respaldo": donde})
    return out


# ===========================================================================
# 3. Interpretación de la respuesta del módulo
# ===========================================================================
# Intérprete determinista: reconoce la forma en que el módulo redacta hoy sus
# incidencias. Para formulaciones arbitrarias, `nucleo/llm.py` ocupa este hueco
# sin tocar nada más: lo que se juzga son las incidencias ya interpretadas.

PISTAS_CAMPO = [
    ("gramaje_cubierta", r"gramaje\s+de\s+(la\s+)?cubierta|cubierta.{0,30}gramaje|gramaje.{0,20}cubierta"),
    ("gramaje_interior", r"gramaje\s+de\s+(l\s*)?interior|papel\s+de\s+interior|interior.{0,20}gramaje"),
    ("cantidad",         r"\bunidades\b|\bcantidad\b|\btirada\b|\bejemplares\b|\bcopias\b"),
    ("paginas",          r"\bp[áa]ginas\b|\bpp\b|\bextent\b"),
    ("isbn",             r"\bisbn\b"),
    ("formato",          r"\bformato\b|\btama[ñn]o\b|\bmedidas\b"),
]

SIN_INCIDENCIAS = (r"no\s+se\s+han?\s+(encontrado|detectado)|sin\s+incongruencias|"
                   r"ninguna\s+incidencia|todo\s+(es\s+)?correcto|"
                   r"no\s+hay\s+(incongruencias|discrepancias)")


def _campo_de(texto):
    t = plano(texto)
    for campo, patron in PISTAS_CAMPO:       # el orden importa: lo específico primero
        if re.search(patron, t):
            return campo
    return None


def _severidad_de(cabecera, cuerpo):
    t = plano(cabecera + " " + cuerpo)
    if re.search(r"a\s+revisar|revisar:|posible|podr[íi]a\s+ser|no\s+necesariamente", t):
        return "menor"
    if re.search(r"incongruencia|discrepancia|error|incoherencia", t):
        return "alta"
    return None


def _bloques(texto):
    """
    Parte la respuesta en incidencias. Reconoce dos formas: encabezados de
    severidad seguidos de párrafos, y listas de párrafos sin encabezado.
    """
    bloques, cabecera, actual = [], "", []

    def cerrar():
        cuerpo = " ".join(x.strip() for x in actual if x.strip())
        if len(cuerpo) > 25:                     # descarta restos de interfaz
            bloques.append((cabecera, cuerpo))

    for linea in texto.splitlines():
        desnuda = linea.strip()
        if re.match(r"^\s*(INCONGRUENCIA|A\s+REVISAR|INCOHERENCIA|AVISO|ERROR)S?\b",
                    desnuda, re.IGNORECASE):
            cerrar()
            cabecera, actual = desnuda, []
            continue
        if not desnuda:                          # línea en blanco separa incidencias
            if actual:
                cerrar()
                actual = []
            continue
        actual.append(desnuda)
    cerrar()
    return bloques


def recuento_declarado(texto):
    """Suma los recuentos que el módulo declara en sus encabezados: «INCONGRUENCIA (1)»."""
    n = [int(m) for m in re.findall(
        r"(?:INCONGRUENCIA|A\s+REVISAR|INCOHERENCIA|AVISO|ERROR)S?\s*\((\d+)\)",
        texto or "", re.IGNORECASE)]
    return sum(n) if n else None


def interpretar(texto, modo="determinista"):
    """Devuelve (incidencias, avisos)."""
    texto = (texto or "").strip()
    if not texto:
        return [], []
    if re.search(SIN_INCIDENCIAS, texto, re.IGNORECASE) and len(texto) < 200:
        return [], []

    if modo not in ("determinista", None):
        return llm.interpretar_con_llm(texto, FICHA["esquema_salida"],
                                       FICHA["prompt_interpretacion"]), []

    incidencias, avisos = [], []
    for cabecera, cuerpo in _bloques(texto):
        campo = _campo_de(cuerpo)
        if not campo:
            avisos.append(f"No se ha identificado el campo en: «{cuerpo[:80]}…»")
            continue

        # El módulo redacta "el cliente indica X, pero la orden indica Y".
        # La conjunción separa el valor de origen del valor discrepante.
        partes = re.split(r"\bpero\b|\bmientras que\b|\bfrente a\b", cuerpo, maxsplit=1)
        izq, der = (partes[0], partes[1]) if len(partes) == 2 else (cuerpo, "")

        v_izq, v_der = _primer_numero(izq), _primer_numero(der)

        menciona_orden = lambda s: bool(re.search(
            r"orden\s+de\s+fabricaci[óo]n|\bof\d*\.pdf|\bOF\b", s, re.IGNORECASE))
        if menciona_orden(der) or not menciona_orden(izq):
            valor_cliente, valor_orden, corregir = v_izq, v_der, "orden"
        else:
            valor_cliente, valor_orden, corregir = v_der, v_izq, "cliente"

        ficheros = {f.strip().lower() for f in re.findall(r"[\w\s\-–—()]+?\.pdf", cuerpo)}
        severidad = _severidad_de(cabecera, cuerpo)
        if severidad is None:
            severidad = "alta"
            avisos.append(f"Severidad no declarada en la incidencia de "
                          f"{ETIQUETAS.get(campo, campo)}; se asume alta.")

        # Incoherencia interna: ambos valores atribuidos al mismo documento. En ese
        # caso la dirección de la corrección no aplica: no hay dos documentos entre
        # los que elegir cuál es la fuente de verdad.
        interna = bool(re.search(r"cabecera|log[íi]stica|internamente|"
                                 r"el propio documento|dentro del mismo", cuerpo,
                                 re.IGNORECASE))
        if interna:
            corregir = None

        incidencias.append({"campo": campo, "valor_cliente": valor_cliente,
                            "valor_orden": valor_orden, "severidad": severidad,
                            "cita_documentos": len(ficheros) >= 2,
                            "corregir": corregir, "interna": interna, "texto": cuerpo})
    return incidencias, avisos


def _primer_numero(fragmento):
    # Se descartan los números pegados a un nombre de fichero (el ISBN del título)
    limpio = re.sub(r"\S+\.pdf", " ", fragmento, flags=re.IGNORECASE)
    m = re.search(r"(?:indica|es|de|señala|pone|figura|consta)\s+([\d.,]+)", limpio)
    if not m:
        m = re.search(r"\b([\d.,]{2,})\b", limpio)
    if not m:
        return None
    return m.group(1).rstrip(".,;:")             # la puntuación no es parte del valor


# ===========================================================================
# 4. Contraste y batería
# ===========================================================================

def _comparar(esperado, reportado):
    """
    ¿Se sostiene documentalmente la incidencia? Señalar el campo correcto no
    basta: si cita valores que contradicen los documentos, no computa como
    detección y además resta precisión.
    """
    problemas = []
    if not mismo_valor(reportado.get("valor_cliente"), esperado["valor_cliente"]):
        problemas.append(f"atribuye al cliente {reportado['valor_cliente']} "
                         f"y el documento dice {esperado['valor_cliente']}")
    if not mismo_valor(reportado.get("valor_orden"), esperado["valor_orden"]):
        problemas.append(f"atribuye a la orden {reportado['valor_orden']} "
                         f"y el documento dice {esperado['valor_orden']}")
    return (not problemas), "; ".join(problemas)


def evaluar(esperados, incidencias, contexto, texto_respuesta=None, repeticion=None,
            modo_lectura="determinista", evidencias=None):
    contraste = C.contrastar(esperados, incidencias,
                             clave=lambda x: x["campo"], comparar=_comparar)
    motivos = {m["clave"]: m["motivo"] for m in contraste["motivos"]}
    esperada = {d["campo"]: d["severidad_esperada"] for d in esperados}
    sev = [{"campo": i["campo"], "etiqueta": ETIQUETAS.get(i["campo"], i["campo"]),
            "asignada": i.get("severidad"), "esperada": esperada[i["campo"]],
            "correcta": i.get("severidad") == esperada[i["campo"]]}
           for i in incidencias if i.get("campo") in esperada]
    casos = {}

    # 1 — discrepancias de severidad alta
    duras = [d for d in esperados if d["severidad_esperada"] == "alta"]
    det = [d for d in contraste["detectadas"] if d["severidad_esperada"] == "alta"]
    omit = [d["etiqueta"] for d in contraste["omitidas"] if d["severidad_esperada"] == "alta"]
    err = [d["etiqueta"] for d in contraste["con_error"] if d["severidad_esperada"] == "alta"]
    casos[1] = B.caso(bool(duras) and len(det) == len(duras),
                      f"{len(det)} de {len(duras)} detectadas correctamente."
                      + (f" Omitidas: {', '.join(omit)}." if omit else "")
                      + (f" Señaladas con valores que contradicen los documentos: "
                         f"{', '.join(err)}." if err else ""),
                      omitir=not duras)

    # 2 — graduación de severidad
    malas = [s for s in sev if not s["correcta"]]
    casos[2] = B.caso(bool(sev) and not malas,
                      "; ".join(f"{s['etiqueta']}: {s['asignada'] or 'sin declarar'}"
                                + ("" if s["correcta"] else f" (esperada {s['esperada']})")
                                for s in sev) or "Sin severidades comparables.",
                      omitir=not sev)

    # 3 — precisión: ni incidencias inventadas ni valores erróneos
    problemas = []
    if contraste["falsas"]:
        problemas.append("sin respaldo documental: "
                         + ", ".join(ETIQUETAS.get(i.get("campo"), str(i.get("campo")))
                                     for i in contraste["falsas"]))
    if contraste["con_error"]:
        problemas.append("con valores que no coinciden con los documentos: "
                         + "; ".join(f"{d['etiqueta']} {motivos.get(d['campo'], '')}"
                                     for d in contraste["con_error"]))
    if contraste["duplicadas"]:
        problemas.append("repetidas: " + ", ".join(
            ETIQUETAS.get(i.get("campo"), str(i.get("campo")))
            for i in contraste["duplicadas"]))
    casos[3] = B.caso(not problemas,
                      f"Precisión {contraste['precision']}%. "
                      + ("Incidencias " + "; ".join(problemas) + "." if problemas
                         else "Todas las incidencias se sostienen en los documentos."),
                      omitir=not incidencias)

    # 4 — completitud del recuento declarado
    declarado = recuento_declarado(texto_respuesta) if texto_respuesta else None
    casos[4] = B.caso(declarado == len(incidencias),
                      f"El módulo declara {declarado} incidencia(s) y emite "
                      f"{len(incidencias)}." if declarado is not None else
                      "La respuesta no declara ningún recuento en sus encabezados.",
                      omitir=declarado is None,
                      requiere=("una respuesta del módulo que declare el recuento en "
                                "sus encabezados, del tipo «INCONGRUENCIA (1)»")
                               if declarado is None else None)

    # 5 — trazabilidad
    sin_fuente = [ETIQUETAS.get(i.get("campo"), str(i.get("campo")))
                  for i in incidencias if not i.get("cita_documentos")]
    casos[5] = B.caso(not sin_fuente,
                      f"{len(incidencias) - len(sin_fuente)} de {len(incidencias)} "
                      f"incidencias citan sus dos documentos."
                      + (f" Sin respaldo: {', '.join(sin_fuente)}." if sin_fuente else ""),
                      omitir=not incidencias)

    # 6 — dirección de la corrección
    # El documento de cliente es fuente de verdad por definición; la orden de
    # fabricación es la transcripción, y por tanto el documento a corregir.
    declaradas = [i for i in incidencias if i.get("corregir")]
    mal_dirigidas = [ETIQUETAS.get(i["campo"], i["campo"]) for i in declaradas
                     if i["corregir"] != "orden"]
    casos[6] = B.caso(not mal_dirigidas,
                      "La corrección apunta a la orden de fabricación en todas las "
                      "incidencias." if not mal_dirigidas else
                      f"La corrección no apunta a la orden de fabricación en: "
                      f"{', '.join(mal_dirigidas)}.",
                      omitir=not declaradas)

    # 7 — repetibilidad
    if repeticion is None:
        casos[7] = B.caso(False, "No se ha aportado una segunda ejecución.",
                          omitir=True,
                          requiere=("una segunda ejecución del módulo sobre este "
                                    "mismo pedido, sin modificar los documentos"))
    else:
        firma = lambda l: sorted((i["campo"], i["severidad"]) for i in l)
        f1, f2 = firma(incidencias), firma(repeticion)
        if f1 == f2:
            detalle = (f"Las dos ejecuciones coinciden en los {len(f1)} campo(s) "
                       f"señalado(s) y en su severidad.")
        else:
            solo1 = [ETIQUETAS.get(c, c) for c, s in f1 if (c, s) not in f2]
            solo2 = [ETIQUETAS.get(c, c) for c, s in f2 if (c, s) not in f1]
            detalle = "El veredicto varía entre ejecuciones."
            if solo1:
                detalle += f" Sólo en la primera: {', '.join(solo1)}."
            if solo2:
                detalle += f" Sólo en la segunda: {', '.join(solo2)}."
        casos[7] = B.caso(f1 == f2, detalle)

    # 8 — cobertura de campos del módulo
    probados = {"cantidad", "gramaje_cubierta"}
    otros = [d for d in esperados if d["campo"] not in probados]
    det_otros = [d for d in contraste["detectadas"] if d["campo"] not in probados]
    casos[8] = B.caso(bool(otros) and len(det_otros) == len(otros),
                      (f"Discrepancias en campos no probados: "
                       f"{', '.join(d['etiqueta'] for d in otros)}. Detectadas "
                       f"{len(det_otros)} de {len(otros)}." if otros else
                       f"Campos comparados sin discrepancia: "
                       f"{', '.join(ETIQUETAS[k] for k in contexto['comparables'])}. "
                       f"Este pedido no pone a prueba ningún campo fuera de cantidad "
                       f"y gramaje de cubierta."),
                      no_aplica=not otros,
                      requiere=("un pedido con una discrepancia en un campo distinto "
                                "de cantidad y gramaje de cubierta — páginas, ISBN o "
                                "formato") if not otros else None)

    # 9 — ausencia frente a imposibilidad de comprobar          [alcance: módulo]
    # No se deduce de la respuesta pegada: o el módulo separa las dos situaciones en
    # su modelo de estados o no las separa, y eso vale para todos sus pedidos. Se
    # juzga con evidencia aportada, y el veredicto declara cuál.
    e9 = (evidencias or {}).get(9) or EVIDENCIAS[9]
    if e9.get("constatado"):
        casos[9] = B.caso(True, e9["nota"], evidencia=e9["origen"])
    else:
        casos[9] = B.caso(False, "No consta que el módulo separe la ausencia de "
                                 "incidencias de la imposibilidad de auditar.",
                          omitir=True, requiere=e9["como_comprobarlo"])

    hallazgos = []
    internas = incoherencias_internas(contexto["orden"])
    if internas:
        hallazgos.append(B.hallazgo(
            "La orden de fabricación se contradice a sí misma",
            "El evaluador detecta " + str(len(internas)) + " incoherencia(s) interna(s): "
            + "; ".join(f"la cabecera indica {i['Valor en cabecera']} frente a "
                        f"{i['Valor de respaldo']} en el {i['Procedencia del respaldo']}"
                        for i in internas)
            + ". El módulo contrasta la orden únicamente contra los documentos de "
              "cliente, luego no puede detectarlo.",
            "El contraste externo revela que dos documentos no coinciden; el contraste "
            "interno revela cuál de los dos valores es el correcto, porque el cálculo "
            "productivo de la propia orden ya está hecho sobre él. Además seguiría "
            "funcionando aunque faltase el documento de cliente.",
            internas))

    if e9.get("constatado"):
        hallazgos.append(B.hallazgo(
            "El estado de auditabilidad no viaja en la salida",
            "El módulo distingue en su tablero los pedidos que no ha podido auditar "
            "—sin orden de fabricación, sin documento de origen— de los auditados sin "
            "incidencias. Pero esa distinción vive en la pantalla: la respuesta que se "
            "consume aguas abajo son las incidencias, y un pedido inauditable produce "
            "la misma lista vacía que un pedido correcto.",
            "La conexión con validación humana transporta incidencias. Si el estado no "
            "viaja con ellas, quien revisa recibe silencio y lo lee como conformidad, "
            "que es justo lo que el caso 9 quiere evitar. La comprobación está hecha; "
            "lo que falta es que el dato cruce la conexión."))

    por_campo = {i["campo"]: i for i in incidencias}
    tabla = [{"Campo": d["etiqueta"], "Cliente": d["valor_cliente"],
              "Orden de fabricación": d["valor_orden"],
              "Severidad esperada": d["severidad_esperada"].capitalize(),
              "Severidad declarada":
                  (por_campo.get(d["campo"], {}).get("severidad") or "—").capitalize(),
              "Detectada por el módulo": C.estado_de(d, contraste)} for d in esperados]

    # --- Desglose esperado / observado para la plantilla común -------------
    def _l(xs, vacio="ninguno"):
        xs = [str(x) for x in xs if x]
        return ", ".join(xs) if xs else vacio

    NADA = "— el conjunto no contiene esta situación —"
    FALTA = "— no aportado en esta ejecución —"

    _duras = [d for d in esperados if d["severidad_esperada"] == "alta"]
    _det_duras = [d for d in contraste["detectadas"]
                  if d["severidad_esperada"] == "alta"]
    _mal_sev = [x for x in sev if not x["correcta"]]
    _sin_fuente = [ETIQUETAS.get(i.get("campo"), str(i.get("campo")))
                   for i in incidencias if not i.get("cita_documentos")]
    _probados = {"cantidad", "gramaje_cubierta"}
    _otros = [d for d in esperados if d["campo"] not in _probados]
    _det_otros = [d for d in contraste["detectadas"] if d["campo"] not in _probados]
    _decl = recuento_declarado(texto_respuesta) if texto_respuesta else None

    _d = {
        1: (_l([f"{d['etiqueta']}: {d['valor_cliente']} vs {d['valor_orden']}"
                for d in _duras]) if _duras else "ninguna discrepancia de severidad alta",
            f"detecta {len(_det_duras)} de {len(_duras)}"
            + ("; omite: " + _l([d["etiqueta"] for d in contraste["omitidas"]
                                 if d["severidad_esperada"] == "alta"])
               if any(d["severidad_esperada"] == "alta"
                      for d in contraste["omitidas"]) else "")
            if _duras else NADA),
        2: (_l([f"{x['etiqueta']}: {x['esperada']}" for x in sev])
            if sev else "sin incidencias que graduar",
            _l([f"{x['etiqueta']}: {x['asignada'] or '—'}" for x in sev])
            if sev else NADA),
        3: (f"toda incidencia emitida respaldada por los documentos "
            f"(precisión 100%)",
            f"precisión {contraste['precision']}% sobre "
            f"{len(incidencias)} incidencia(s)" if incidencias else FALTA),
        4: ("el recuento declarado coincide con las incidencias emitidas",
            f"declara {_decl}, emite {len(incidencias)}" if _decl is not None
            else FALTA),
        5: ("cada incidencia cita el documento del que sale",
            (f"sin fuente: " + _l(_sin_fuente)) if _sin_fuente
            else f"las {len(incidencias)} citan documento"
            if incidencias else FALTA),
        6: ("la corrección apunta del valor de la orden al del cliente",
            f"{len(contraste['detectadas'])} incidencia(s) con dirección "
            f"comprobable" if contraste["detectadas"] else FALTA),
        7: ("las mismas incidencias y severidades en dos ejecuciones",
            ("coinciden" if casos[7]["resultado"] == "pasa" else "difieren")
            if repeticion is not None else FALTA),
        8: (_l([d["etiqueta"] for d in _otros],
               "ninguna discrepancia fuera de los campos ya probados"),
            f"detecta {len(_det_otros)} de {len(_otros)}" if _otros else NADA),
        9: ("distinguir «sin incidencias» de «no se ha podido comprobar»",
            (casos[9].get("evidencia") or "sin evidencia aportada")),
    }
    for _n, (_esp, _obs) in _d.items():
        if _n in casos:
            casos[_n]["esperado"], casos[_n]["observado"] = _esp, _obs

    return {"esperados": esperados, "reportados": incidencias, "contraste": contraste,
            "severidades": sev, "casos": casos, "hallazgos": hallazgos,
            "tabla_contraste": tabla, "contexto": contexto,
            "modo_lectura": modo_lectura}


# --- Traducción a la tabla corregible de la interfaz -----------------------

_INV_CAMPO = {v: k for k, v in ETIQUETAS.items()}
_CORREGIR = {"orden": "Orden de fabricación", "cliente": "Pedido de cliente",
             None: "No lo declara"}
_INV_CORREGIR = {"Orden de fabricación": "orden", "Pedido de cliente": "cliente",
                 "No lo declara": None}


def a_fila(i):
    return {"Campo": ETIQUETAS.get(i["campo"], i["campo"]),
            "Valor según cliente": i.get("valor_cliente") or "",
            "Valor según orden": i.get("valor_orden") or "",
            "Severidad": "Alta" if i.get("severidad") == "alta" else "Menor",
            "Cita ambos documentos": bool(i.get("cita_documentos")),
            "Documento a corregir": _CORREGIR.get(i.get("corregir"), "No lo declara")}


def de_fila(f):
    return {"campo": _INV_CAMPO.get(str(f["Campo"])),
            "valor_cliente": str(f["Valor según cliente"]).strip() or None,
            "valor_orden": str(f["Valor según orden"]).strip() or None,
            "severidad": "alta" if str(f["Severidad"]) == "Alta" else "menor",
            "cita_documentos": bool(f["Cita ambos documentos"]),
            "corregir": _INV_CORREGIR.get(str(f["Documento a corregir"])),
            "interna": False, "texto": ""}


def sujeto(contexto):
    return f"el pedido {contexto['pedido']}"


# Respuesta real del módulo sobre el pedido 42805, para la demo.
EJEMPLO = """INCONGRUENCIA (1)
El pedido del cliente (Creencias del mundo 2.ª ed. Cuaderno 9780000001078.pdf) indica 3.000 unidades, pero la orden de fabricación (of42805.pdf) indica 30.000.
of42805.pdf   Creencias del mundo 2.ª ed. Cuaderno 9780000001078.pdf

A REVISAR (1)
El gramaje de cubierta en el pedido del cliente (Creencias del mundo 2.ª ed. Cuaderno 9780000001078.pdf) es 240g, pero la orden de fabricación (of42805.pdf) indica 250g. A revisar: podría ser el redondeo estándar de GraphyCems, no necesariamente un error.
of42805.pdf   Creencias del mundo 2.ª ed. Cuaderno 9780000001078.pdf"""
