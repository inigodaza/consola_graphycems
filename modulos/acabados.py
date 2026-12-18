"""
Acabados que no son un número: el hendido.

Por qué está aparte de la auditoría de Juan
--------------------------------------------
`auditoria.py` compara seis campos —cantidad, páginas, ISBN, formato y los dos
gramajes— y sobre esos seis se evalúa el módulo de Juan. El hendido no está
entre ellos y su módulo no dice mirarlo. Meterlo en `CAMPOS` habría hecho que
el evaluador le reprochara a Juan no detectar algo que nunca prometió: el mismo
error que en el caso 5 se evitó separando «hallazgo de cobertura» de «caso
fallido».

Por eso la comprobación vive aquí, la consola la añade a las incidencias del
pedido marcada como `fuera_de_auditoria`, y la batería de Juan no la ve.

Por qué no basta con comparar
------------------------------
El pedido de Alba exige «rainage obligatoire à tous les plis» y la orden 42653
no dice nada del hendido. Comparando texto, eso es una diferencia. Pero que la
orden calle **no significa** que no se vaya a hendir: según Rubén, el hendido
es lo habitual y la orden pone «sin hendidos» cuando no se hace.

Esa forma de trabajar está incorporada de serie (`CONVENCION`, con Rubén
como fuente). Con ella, el silencio de la orden significa «se hiende»:

    pedido exige hendido · orden calla        → AVISO suave: es lo normal
    pedido «sin hendido» · orden calla         → INCONGRUENCIA: se hendiría;
                                                 hay que indicar «sin hendidos»
    pedido exige · orden «sin hendidos»        → INCONGRUENCIA
    los dos «sin hendidos»                     → nada que avisar

El aviso del primer caso no desaparece: sale en la cola, en verde, diciendo
que es lo normal. Quien lo ve sabe que el sistema ha mirado el hendido y por
qué no le preocupa; un aviso que se calla del todo no se distingue de un
sistema que no ha mirado.

Si no hubiera ninguna convención (`criterio=None`), el silencio no se sabría
leer y se preguntaría. Se mantiene para las pruebas y por si la planta
retirara la convención.
"""

import re

from nucleo.texto import plano

CAMPO = "hendido"
ETIQUETA = "Hendido"
CLAVE_CRITERIO = "hendido_por_defecto"

# Lo que dice el pedido. Primero las negaciones: «sans rainage» contiene
# «rainage», y leerlo como exigencia sería inventarse lo contrario de lo que
# pide el cliente.
_PEDIDO_SIN = [
    r"\bsans\s+rainages?\b", r"\bpas\s+de\s+rainages?\b",
    r"\bsin\s+hendid[oa]s?\b", r"\bno\s+(?:lleva\s+)?hendid[oa]s?\b",
    r"\bwithout\s+creas(?:e|es|ing)\b", r"\bno\s+creas(?:e|es|ing)\b",
]
_PEDIDO_CON = [
    r"\brainages?\b", r"\bhendid[oa]s?\b", r"\bhendir\b",
    r"\bcreas(?:e|es|ing)\b",
]

# Lo que dice la orden.
_ORDEN_SIN = [r"\bsin\s+hendid[oa]s?\b", r"\bno\s+(?:lleva\s+)?hendid[oa]s?\b"]
_ORDEN_CON = [r"\bcon\s+hendid[oa]s?\b", r"\bhendid[oa]s?\b", r"\bhendir\b"]

VALOR_EXIGE = "obligatorio"
VALOR_SIN = "sin hendidos"
VALOR_CON = "con hendido"
VALOR_CALLA = "no lo menciona"
# Lo que significa ese silencio con la convención de la planta.
VALOR_CALLA_HIENDE = "no lo menciona (se hiende)"

# Cómo trabaja la planta, según Rubén (correo de Fabián del 06/11/2026). Va de
# serie: no hay que guardarlo cada vez que se prepara la demostración.
CONVENCION = {
    "clave": CLAVE_CRITERIO,
    "campo": CAMPO,
    "enunciado": ("En las órdenes de fabricación el hendido se da por hecho: "
                  "lo normal es hendir y no se escribe. La orden sólo lo "
                  "menciona cuando NO se hace, poniendo «sin hendidos»."),
    "fuente": {"quien": "Rubén (GraphyCems)", "fecha": "06/11/2026",
               "medio": "aclaraciones enviadas a Fabián",
               "cita": "el hendido es lo habitual y la orden indica "
                       "expresamente cuándo va «sin hendidos»"},
    "registrado_por": "incorporado de serie",
    "de_serie": True,
}

PREGUNTA = "¿Está previsto hacer el hendido?"


def _linea_con(texto, patrones):
    """La primera línea del documento que casa con algún patrón, y cuál."""
    for linea in (texto or "").splitlines():
        p = plano(linea)
        for patron in patrones:
            if re.search(patron, p):
                return " ".join(linea.split()), patron
    return None, None


def en_pedido(texto):
    """
    Qué pide el cliente sobre el hendido: `(valor, cita)`.

    `valor` es «obligatorio», «sin hendidos» o None si el pedido no lo menciona.
    `cita` es la línea literal del documento, para enseñarla como evidencia.
    """
    linea, _ = _linea_con(texto, _PEDIDO_SIN)
    if linea:
        return VALOR_SIN, linea
    linea, _ = _linea_con(texto, _PEDIDO_CON)
    if linea:
        return VALOR_EXIGE, linea
    return None, None


def en_orden(texto):
    """Qué dice la orden: «sin hendidos», «con hendido» o «no lo menciona»."""
    linea, _ = _linea_con(texto, _ORDEN_SIN)
    if linea:
        return VALOR_SIN, linea
    linea, _ = _linea_con(texto, _ORDEN_CON)
    if linea:
        return VALOR_CON, linea
    return VALOR_CALLA, None


def _discrepancia(valor_cliente, valor_orden, tipo, severidad):
    return {
        "campo": CAMPO, "etiqueta": ETIQUETA,
        "valor_cliente": valor_cliente, "valor_orden": valor_orden,
        "severidad_esperada": severidad, "rango_cliente": None,
        "via_cliente": "regla", "via_orden": "regla",
        "apoyado_en_modelo": False,
        # «pregunta»: el sistema no sabe si hay error y lo pregunta.
        # «habitual»: es la forma normal de trabajar; aviso sin importancia.
        # «incongruencia»: los documentos dicen cosas incompatibles.
        "tipo": tipo,
        "pregunta": PREGUNTA if tipo == "pregunta" else None,
        # No entra en la evaluación del módulo de Juan: su módulo no dice
        # mirar el hendido (ver la cabecera).
        "fuera_de_auditoria": True,
    }


def comprobar(textos_cliente, texto_orden, criterio=CONVENCION):
    """
    Contrasta el hendido del pedido con el de la orden.

    `criterio` es el criterio de lectura vigente (de `nucleo/criterios.py`) o
    None. Devuelve un diccionario con:

        estado        "no_aplica" | "conforme" | "pregunta" | "alerta"
        discrepancia  la incidencia a añadir al pedido, o None
        explicacion   una frase con el porqué, siempre
        criterio      el criterio que se ha usado, si se ha usado alguno
        cita_cliente / cita_orden   las líneas literales
    """
    exige, cita_c = None, None
    for t in textos_cliente:
        exige, cita_c = en_pedido(t)
        if exige:
            break
    dice, cita_o = en_orden(texto_orden)
    base = {"cita_cliente": cita_c, "cita_orden": cita_o,
            "valor_cliente": exige, "valor_orden": dice, "criterio": None}

    if not exige:
        return {**base, "estado": "no_aplica", "discrepancia": None,
                "explicacion": "El pedido no dice nada del hendido."}

    # Lo que la orden dice expresamente manda sobre cualquier criterio.
    if dice == VALOR_SIN:
        if exige == VALOR_SIN:
            return {**base, "estado": "conforme", "discrepancia": None,
                    "explicacion": ("Pedido y orden dicen los dos «sin "
                                    "hendidos».")}
        return {**base, "estado": "alerta",
                "discrepancia": _discrepancia(exige, dice, "incongruencia",
                                              "alta"),
                "explicacion": ("El pedido exige hendido y la orden dice "
                                "expresamente «sin hendidos».")}
    if dice == VALOR_CON:
        if exige == VALOR_EXIGE:
            return {**base, "estado": "conforme", "discrepancia": None,
                    "explicacion": "El pedido exige hendido y la orden lo lleva."}
        return {**base, "estado": "alerta",
                "discrepancia": _discrepancia(exige, dice, "incongruencia",
                                              "alta"),
                "explicacion": ("El pedido pide «sin hendidos» y la orden lleva "
                                "hendido.")}

    # La orden calla. Aquí es donde la convención de la planta cambia la
    # lectura: callar es «se hiende».
    if criterio:
        quien = (criterio.get("fuente") or {}).get("quien") or "la planta"
        if exige == VALOR_EXIGE:
            return {**base, "estado": "habitual", "criterio": criterio,
                    "discrepancia": _discrepancia(exige, VALOR_CALLA_HIENDE,
                                                  "habitual", "menor"),
                    "explicacion": ("El pedido exige hendido y la orden no lo "
                                    "menciona. Es lo normal: en las órdenes de "
                                    "fabricación el hendido se da por hecho y "
                                    "sólo se escribe cuando no se hace («sin "
                                    f"hendidos»), según {quien}. No es un "
                                    "problema.")}
        # El cliente pide «sin hendidos» y la orden calla: con la convención,
        # la orden está diciendo «se hiende». Es justo lo contrario de lo que
        # pide el cliente, y sin conocer la convención ni se vería.
        return {**base, "estado": "alerta", "criterio": criterio,
                "discrepancia": _discrepancia(exige, VALOR_CALLA_HIENDE,
                                              "incongruencia", "alta"),
                "explicacion": ("El cliente pide expresamente que NO se hienda "
                                "y la orden no lo indica. Como en la planta el "
                                "hendido se da por hecho, se hendería. Hay que "
                                "escribir «sin hendidos» en la orden de "
                                "fabricación.")}

    return {**base, "estado": "pregunta",
            "discrepancia": _discrepancia(exige, VALOR_CALLA, "pregunta",
                                          "media"),
            "explicacion": ("El pedido " + ("exige hendido" if exige == VALOR_EXIGE
                                            else "pide «sin hendidos»")
                            + " y la orden no lo menciona. Sin saber cómo "
                              "trabaja la planta no se puede afirmar que haya "
                              "un error, así que se pregunta: "
                            + (PREGUNTA if exige == VALOR_EXIGE else
                               "¿Está previsto no hacer el hendido?"))}
