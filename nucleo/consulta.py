"""
Preguntarle al sistema por un pedido después de haberlo resuelto.

Para qué sirve
--------------
Es el ejemplo 1 de Fabián (06/11/2026): se resuelve la diferencia de gramaje
de la O.F. 42653 con la confirmación de Rubén y, **en una consulta nueva**, se
pregunta «¿Por qué se aceptan 250 g?». El sistema tiene que contestar que la
sustitución estaba aprobada según Rubén, enseñar de dónde sale y no volver a
pedir la aclaración.

Lo importante es de dónde sale la respuesta: **de lo guardado**, no de la
conversación. Esta función no recibe ningún historial de chat; recibe la
pregunta y lee `memoria.json` y `criterios.json`. Si se reinicia la aplicación,
contesta lo mismo. Si no hay nada guardado, dice que no lo hay y que la
aclaración sigue pendiente, en vez de rellenar el hueco.

Por qué sin modelo
------------------
No hay clave de modelo en la demostración, y además no hace falta: la pregunta
se reduce a «qué campo, de qué pedido» y la respuesta es un registro con autor,
fecha y fuente. Un modelo podría redactarla mejor; no podría hacerla más
verdadera, y sí podría inventarse un motivo que nadie dio.
"""

import re
from datetime import datetime
from zoneinfo import ZoneInfo

from nucleo import criterios as CRIT
from nucleo import memoria as MEM
from nucleo.texto import plano

# Qué campo pregunta cada palabra. El orden importa: «gramaje de interior»
# tiene que caer en interior antes de que «gramaje» lo mande a cubierta.
PALABRAS = [
    ("hendido", [r"hendid", r"\brainage", r"\bcreas"]),
    ("gramaje_interior", [r"\binterior"]),
    ("gramaje_cubierta", [r"\bcubierta", r"\bcartulina", r"\bgramaje",
                          r"\bgsm\b", r"\d+\s*g\b", r"\bgramos\b"]),
    ("cantidad", [r"\bcantidad", r"\bejemplares", r"\btirada", r"\bunidades"]),
    ("paginas", [r"\bpaginas?\b"]),
    ("formato", [r"\bformato"]),
    ("isbn", [r"\bisbn\b"]),
]

ETIQUETAS = {
    "hendido": "hendido", "gramaje_interior": "gramaje de interior",
    "gramaje_cubierta": "gramaje de cubierta", "cantidad": "cantidad",
    "paginas": "páginas", "formato": "formato", "isbn": "ISBN",
}
UNIDAD = {"gramaje_cubierta": " g", "gramaje_interior": " g",
          "cantidad": " ej.", "paginas": " págs."}

ZONA = ZoneInfo("Europe/Madrid")

ACCIONES = {"dar_por_buena": "marcada como tolerable (vale la orden)",
            "aceptar": "vale el valor del cliente",
            "corregir": "corregida a otro valor", "escalar": "escalada"}


def campo_de(pregunta):
    p = plano(pregunta)
    for campo, patrones in PALABRAS:
        if any(re.search(x, p) for x in patrones):
            return campo
    return None


_IDS = [r"\b97[89](?:[-\s]?\d){10}\b",          # ISBN, con o sin guiones
        r"\b[A-Z]{2,}-[A-Z]{2,}-\d{5,}-\d{2,}\b",  # nº de pedido del cliente
        r"\bSEL\d{5,}\b",                          # código del título
        r"\b\d{5}\b"]                              # número de O.F.


def identificadores_de(pregunta):
    """
    Los nombres de pedido que trae la pregunta: «42653», «JAR-SEU-00047590-003»,
    «SEL337662» o el ISBN. Devuelve (identificadores, pregunta sin ellos); lo
    segundo sirve para no confundir el número de un pedido con un gramaje.
    """
    resto, ids = pregunta or "", []
    for patron in _IDS:
        for m in re.findall(patron, resto, re.IGNORECASE):
            ids.append(re.sub(r"[-\s]", "", m) if m[:3] in ("978", "979")
                       and re.sub(r"[-\s]", "", m).isdigit() else m.upper())
        resto = re.sub(patron, " ", resto, flags=re.IGNORECASE)
    return ids, resto


def pedido_de(pregunta):
    """El primer identificador de pedido de la pregunta, o None."""
    ids, _ = identificadores_de(pregunta)
    return ids[0] if ids else None


def _casa(registro, ident):
    refs = [str(registro.get("pedido") or "").upper()] + [
        str(x).upper() for x in (registro.get("contexto") or {}).get("referencias") or []]
    return any(ident == r or ident in r for r in refs)


def numeros_de(pregunta):
    return {MEM._valor_plano(n) for n in re.findall(r"\d+(?:[.,]\d+)?",
                                                     pregunta or "")}


def _cuando(iso):
    try:
        return (datetime.fromisoformat(iso).astimezone(ZONA)
                .strftime("%d/%m/%Y a las %H:%M"))
    except (TypeError, ValueError):
        return iso or "—"


def _con_unidad(campo, v):
    return f"{v}{UNIDAD.get(campo, '')}" if v not in (None, "") else "—"


def _texto_fuente(f):
    if not f:
        return None
    t = f'**{f["quien"]}**'
    if f.get("fecha"):
        t += f' ({f["fecha"]}'
        t += f', {f["medio"]})' if f.get("medio") else ")"
    elif f.get("medio"):
        t += f' ({f["medio"]})'
    return t


def _de_registro(r, pregunta_campo):
    campo = r.get("campo") or pregunta_campo
    eti = ETIQUETAS.get(campo, campo)
    vc, vo = r.get("valor_cliente"), r.get("valor_orden")
    decidido = r.get("valor_decidido")
    accion = r.get("decision")
    if accion == "dar_por_buena":
        que = (f'Se acepta {_con_unidad(campo, vo)} de {eti} en el pedido '
               f'{r.get("pedido")} aunque el cliente pidió '
               f'{_con_unidad(campo, vc)}')
    elif accion == "aceptar":
        que = (f'En el pedido {r.get("pedido")} vale lo que pidió el cliente, '
               f'{_con_unidad(campo, vc)} de {eti}, y no los '
               f'{_con_unidad(campo, vo)} de la orden')
    else:
        que = (f'En el pedido {r.get("pedido")} el {eti} se fijó en '
               f'{_con_unidad(campo, decidido)} (cliente '
               f'{_con_unidad(campo, vc)}, orden {_con_unidad(campo, vo)})')

    fuente = _texto_fuente(r.get("fuente"))
    motivo = (r.get("justificacion") or "").strip().rstrip(".")
    partes = [que + "."]
    if fuente:
        partes.append(f"La razón: lo confirmó {fuente}."
                      + (f" Se anotó así: «{motivo}»." if motivo else ""))
    elif motivo:
        partes.append(f"La razón anotada: «{motivo}».")
    partes.append(f'Lo registró {r.get("validada_por") or "—"} el '
                  f'{_cuando(r.get("cuando"))}'
                  + (f', a propuesta de {r["propuesta_por"]}'
                     if r.get("propuesta_por") else "") + ".")
    partes.append("La diferencia ya está resuelta y no hace falta volver a "
                  "pedir la aclaración.")
    return {
        "encontrado": True, "tipo": "decision", "campo": campo,
        "texto": " ".join(partes),
        "registro": r,
        "fuentes": [x for x in [
            (f'Confirmación externa: {r["fuente"]["quien"]}'
             + (f' · {r["fuente"]["fecha"]}' if r["fuente"].get("fecha") else "")
             + (f' · {r["fuente"]["medio"]}' if r["fuente"].get("medio") else "")
             + (f' — «{r["fuente"]["cita"]}»' if r["fuente"].get("cita") else ""))
            if r.get("fuente") else None,
            f'Registro de actividad: {r.get("validada_por")} · '
            f'{_cuando(r.get("cuando"))} · decisión: '
            f'{ACCIONES.get(accion, accion)}',
            ("Documentos: " + ", ".join(r.get("evidencias") or []))
            if r.get("evidencias") else None,
        ] if x],
    }


def _de_criterio(c):
    f = c.get("fuente") or {}
    texto = (f'Que la orden no mencione el hendido no es un problema porque '
             f'es la forma normal de trabajar de la planta: «{(c.get("enunciado") or "").rstrip(".")}». '
             f'Lo afirmó {_texto_fuente(f) or "—"}'
             + (f' — «{f["cita"]}»' if f.get("cita") else "")
             + ("" if c.get("de_serie") else
                f'. Lo incorporó {c.get("registrado_por") or "—"} el '
                f'{_cuando(c.get("cuando"))}')
             + '. La orden sigue mandando: si pone «sin hendidos» y el pedido '
               'lo exige, o el cliente pide «sin hendido» y la orden no lo '
               'indica, se avisa como incongruencia.')
    return {"encontrado": True, "tipo": "criterio", "campo": c.get("campo"),
            "texto": texto, "registro": c,
            "fuentes": [f'Forma de trabajar de la planta: {CRIT.cita(c)}'
                        + (f' — «{f["cita"]}»' if f.get("cita") else ""),
                        ("Incorporada de serie en la aplicación"
                         if c.get("de_serie") else
                         f'Incorporado por {c.get("registrado_por")} · '
                         f'{_cuando(c.get("cuando"))} · versión '
                         f'{c.get("version")}')]}


def responder(pregunta, pedido=None, ruta_memoria=None, ruta_criterios=None):
    """
    Contesta una pregunta sobre un pedido con lo que hay guardado.

    `pedido` es la etiqueta del pedido que se está mirando («O.F. 42653»), si
    la pregunta no lo dice. Devuelve un diccionario con `encontrado`, `texto`
    (la respuesta, en una o dos frases) y `fuentes` (de dónde sale cada cosa).
    """
    if not (pregunta or "").strip():
        return {"encontrado": False, "texto": "Escribe una pregunta.",
                "fuentes": []}
    campo = campo_de(pregunta)
    ids, sin_ids = identificadores_de(pregunta)
    num_pedido = ids[0] if ids else None
    if not campo:
        return {"encontrado": False, "campo": None, "fuentes": [],
                "texto": ("No sé a qué campo se refiere la pregunta. Prueba "
                          "nombrándolo: gramaje de cubierta, cantidad, hendido…")}

    registros = [r for r in MEM.cargar(ruta_memoria)
                 if r.get("fase", "cerrada") == "cerrada"
                 and r.get("campo") == campo]
    if ids:
        registros = [r for r in registros if any(_casa(r, i) for i in ids)]
    elif pedido:
        propios = [r for r in registros if r.get("pedido") == pedido]
        registros = propios or registros
    # Los números que quedan son valores («250 g»). Si los hay, tienen que
    # casar: una pregunta por 240 g no se contesta con la decisión de 250 g.
    nums = numeros_de(sin_ids)
    if nums:
        registros = [r for r in registros
                     if nums & {MEM._valor_plano(r.get(k)) for k in
                                ("valor_cliente", "valor_orden",
                                 "valor_decidido")}]
    pedidos = list(dict.fromkeys(r.get("pedido") for r in registros))
    if len(pedidos) > 1:
        # Varios pedidos encajan: elegir uno sería contestar sobre el pedido
        # equivocado con toda seguridad. Se pregunta.
        return {"encontrado": False, "ambigua": True, "campo": campo,
                "pedidos": pedidos, "fuentes": [],
                "texto": (f"Hay decisiones guardadas sobre el "
                          f"{ETIQUETAS.get(campo, campo)} en {len(pedidos)} "
                          f"pedidos: {', '.join(pedidos)}. ¿De cuál hablas?")}
    if registros:
        return _de_registro(registros[-1], campo)

    if campo == "hendido":
        from modulos import acabados
        c = (CRIT.activo("hendido_por_defecto", ruta_criterios)
             or acabados.CONVENCION)
        if c:
            return _de_criterio(c)

    sobre = (f"del pedido {num_pedido}" if num_pedido else
             f"del pedido {pedido}" if pedido else "de este pedido")
    return {"encontrado": False, "campo": campo, "fuentes": [],
            "texto": (f"No hay ninguna decisión guardada sobre el "
                      f"{ETIQUETAS.get(campo, campo)} {sobre}. Si hay una "
                      f"diferencia, sigue sin resolver y hay que pedir la "
                      f"aclaración.")}
