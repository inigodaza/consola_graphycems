"""
La consola: la aplicación funcionando, no un guion de pantallas.

El cambio respecto a la versión anterior
-----------------------------------------
Antes había un asistente de seis pasos con su barrita de progreso. Se entendía,
pero se entendía como una **demostración**, y lo que hay que enseñar es un
**producto**. La diferencia práctica es quién manda: en un asistente manda el
guion, y en un producto manda lo que está pasando.

Aquí el sistema ya está en marcha cuando alguien abre la pantalla. Ha leído los
documentos que había, ha contrastado cada pedido consigo mismo y tiene una cola
de alarmas abiertas. El operario no lo arranca: llega a algo que lleva rato
funcionando y se pone al mando de lo que ha ocurrido.

Las cuatro partes del esquema de Fabián
----------------------------------------
    FLUJO CONTINUO      `arrancar()` — entra documentación, se analiza, quedan
                        alarmas. Nadie ha pedido que se revise nada.
    HERRAMIENTAS        `analisis_*()` — incongruencias, diligencia y similitud.
                        Cada una hace algo de verdad o dice que no aplica.
    ONTOLOGÍA Y PERMISOS `contexto_operario()` — quién eres, dónde estás y qué te
                        deja hacer la alarma que tienes delante.
    APRENDIZAJE         `nucleo/memoria.py` — lo ya decidido vuelve como
                        precedente la próxima vez.

Lo que sigue sin fingirse
--------------------------
La salida del módulo de Juan se le entrega al sistema; no se va a buscar. La
cadena de validación reproduce la regla del módulo de Mencía, no su salida. Y el
histórico de similitud pertenece al dominio de otro cliente, así que la
herramienta lo dice en vez de disfrazarlo de respuesta sobre este pedido.
"""

import re
from datetime import date, timedelta

from modulos import auditoria, vigencia
from nucleo import autoridad as AUT
from nucleo import memoria as MEM

from . import flujo

# Las tres herramientas del esquema, en el orden en que las escribió Fabián.
ANALISIS = [
    {"id": "incongruencias", "nombre": "Análisis de incongruencias",
     "modulo": "Auditoría de pedidos · Juan Salas",
     "pregunta": "¿En qué exactamente no coinciden los documentos?"},
    # «Vigencia» y no «diligencia»: es como se llama el módulo de Martín
    # —Vigencia documental— y como lo llama la empresa. «Diligencia» era una
    # palabra mía, y el nombre de una herramienta lo pone quien la construye.
    {"id": "diligencia", "nombre": "Análisis de vigencia",
     "modulo": "Vigencia documental · Martín de Lucas",
     "pregunta": "¿Está en vigor el contrato con este cliente?"},
    {"id": "similitud", "nombre": "Análisis de similitud",
     "modulo": "Similitud de proyectos · Álvaro Subias",
     "pregunta": "¿Hemos hecho antes algo parecido?"},
]

# Lo que puede hacer el operario con una alarma delante.
#
# Son cuatro y no tres porque faltaba la más interesante. Con «aceptar el valor
# del cliente» y «corregir» se pueden resolver los errores, pero no se puede
# decir lo que un encargado dice diez veces al día: **«esto es tolerable, tira
# para adelante»**. Una cubierta de 250 g donde el cliente pidió 240 no es un
# error de nadie: es una diferencia que alguien con autoridad tolera. Sin esa
# cuarta opción había que fingirla escribiendo 250 a mano en «corregir», y en
# pantalla se leía como una corrección lo que era exactamente lo contrario.
ACCIONES = {
    "aceptar": ("Aceptar el valor del cliente",
                "Se da por buena la documentación de cliente y la orden se "
                "corrige a ese valor."),
    # «Tolerable» es la palabra de Juan, y por eso es la que se usa.
    #
    # Confirmado por él el 14 sep sobre este mismo caso —240 g contra 250 en
    # cubierta—: «sí, en el vídeo creo que le doy a tolerable, y eso lo deja
    # marcado; y si vuelve a salir ese mismo aviso en otro pedido sale como que
    # es un fallo tolerable». Su módulo ya tiene el concepto y ya tiene la
    # memoria. Poner aquí «dar por buena la orden» habría sido inventar
    # vocabulario nuevo para algo que en GraphyCems ya se llama de una manera.
    "dar_por_buena": ("Marcar como tolerable",
                      "La diferencia no es un error que corregir: se fabrica con "
                      "lo que dice la orden y queda constancia de quién la "
                      "toleró."),
    "corregir": ("Corregir con otro valor",
                 "Ni uno ni otro: el operario fija el valor correcto y queda "
                 "registrado quién lo hizo."),
    "escalar": ("Escalar a quien pueda decidir",
                "El operario no tiene autoridad sobre esta área, así que deja "
                "constancia y la alarma sigue abierta."),
}

# Cómo llama el módulo de Juan a cada nivel de gravedad.
#
# Su salida sobre el pedido 42805 —el mismo caso que enseña la demo— no da una
# lista de errores: da DOS categorías, «INCONGRUENCIA» y «A REVISAR», y mete el
# gramaje en la segunda. Nuestra escala interna de severidad no cambia; lo que
# cambia es cómo se rotula en pantalla, porque el nombre de una gravedad lo pone
# quien audita y no quien evalúa.
ETIQUETA_SEVERIDAD = {
    "critica": "INCONGRUENCIA",
    "alta": "INCONGRUENCIA",
    "media": "A REVISAR",
    "menor": "A REVISAR",
}


def etiqueta_severidad(discrepancia):
    return ETIQUETA_SEVERIDAD.get(
        (discrepancia.get("severidad_esperada") or "").lower(),
        (discrepancia.get("severidad_esperada") or "—").upper())


def nota_de_revision(discrepancia):
    """
    Por qué una diferencia sale «a revisar» y no como incongruencia.

    La hipótesis del redondeo es de Juan, literal de la salida de su módulo
    sobre el pedido 42805: «podría ser el redondeo estándar de GraphyCems, no
    necesariamente un error». No la he deducido yo, y por eso se puede enseñar
    sin asterisco. `None` cuando la diferencia no es de las pequeñas.
    """
    if (discrepancia.get("severidad_esperada") or "").lower() not in ("menor",
                                                                     "media"):
        return None
    # El hendido no sale del módulo de Juan: atribuirle «a revisar» sería
    # poner en su boca algo que su módulo no dice. Su explicación va aparte.
    if discrepancia.get("campo") == "hendido":
        return None
    if "gramaje" in (discrepancia.get("campo") or ""):
        return ("Podría ser el **redondeo estándar de GraphyCems**, no "
                "necesariamente un error. Si es tolerable lo decide producción, "
                "no el sistema.")
    return ("Diferencia pequeña: puede no ser un error. Si es tolerable lo "
            "decide quien manda sobre el área, no el sistema.")


def etiqueta_accion(accion, ctx):
    """
    Cómo se llama el botón para QUIEN lo tiene delante.

    Mencía lo dijo con estas palabras el 14 sep: «el encargado no puede
    corregir; lo único que puede hacer es proponérselo al superior». Por dentro
    el sistema ya hacía justo eso —su pulsación queda como propuesta y no cierra
    nada— pero el botón le decía «Corregir con otro valor», que en su pantalla
    es sencillamente falso. Un botón que nombra algo que quien lo pulsa no puede
    hacer enseña mal el permiso justo donde más importa que se entienda.
    """
    etiqueta = ACCIONES[accion][0]
    if accion == "escalar" or ctx.get("puede_validar"):
        return etiqueta
    return f"Proponer: {etiqueta[0].lower()}{etiqueta[1:]}"


# Las dos que cierran ACEPTANDO la diferencia en vez de arreglarla.
#
# Importan aparte porque son las dos en las que tiene sentido preguntar si lo
# decidido vale para la próxima: aceptar es decir «esta diferencia está bien», y
# eso es lo que se puede generalizar. Corregir a un tercer valor es resolver un
# caso concreto.
ACEPTACIONES = ("aceptar", "dar_por_buena")


# ---------------------------------------------------------------------------
# Flujo continuo
# ---------------------------------------------------------------------------

def _contractuales(docs):
    """
    Los documentos que se pueden situar en el tiempo.

    El criterio no lo pone esta pantalla: lo pone el módulo de vigencia, que es
    de quien es la pregunta. Un documento del que Martín sabe decir cuándo
    empieza o cuándo acaba es documentación contractual; una orden de
    fabricación, no.
    """
    salida = []
    for d in docs:
        campos = vigencia.extraer(d.get("texto") or "")
        if campos.get("fecha_inicio") or campos.get("fecha_caducidad"):
            salida.append({"doc": d, "campos": campos})
    return salida


def lotes(docs):
    """
    Los documentos repartidos en lotes tal como llegarían: por carpeta.

    En una empresa la documentación no entra de golpe ni ordenada por pedido:
    entra por tandas, según la va mandando el cliente o la va generando
    producción. Cada carpeta de la bandeja es una tanda, y poder recibirlas por
    separado es lo que permite enseñar el sistema **reaccionando** en vez de
    enseñar un resultado ya cocinado.
    """
    from pathlib import Path
    salida = {}
    for d in docs:
        ruta = d.get("ruta")
        carpeta = Path(ruta).parent.name if ruta else "sueltos"
        salida.setdefault(carpeta, []).append(d)
    return dict(sorted(salida.items()))


# ---------------------------------------------------------------------------
# La segunda clase de alarma: un documento del expediente que hay que atender
# ---------------------------------------------------------------------------
# Hasta el 27/09 la cola sólo sabía producir discrepancias entre documentos de un
# pedido. La vigencia estaba en la consola como **tarjeta consultable**: se abría
# desde la alarma de Juan y contestaba, pero nunca levantaba la mano por su
# cuenta. Eso dejaba el módulo de Martín en una posición falsa —parecía un anexo
# de la incidencia de otro— cuando lo que contesta es una pregunta propia, que
# además llega sola: *este contrato vence, y hay que avisar antes de tal día*.
#
# La regla de cuándo se avisa **no me la invento: es la suya**. `generar_alertas`
# de IAlert descarta el documento entero si no está vigente, y reutiliza su
# clasificador para saberlo. Consecuencia: un contrato sustituido por su prórroga
# deja de avisar en cuanto se sube la prórroga, sin que nadie apague nada. Aquí
# se respeta igual, y por el mismo motivo: si la consola reimplementara ese
# criterio con su propio `if fecha < hoy`, tendríamos dos reglas de vigencia en
# el mismo sistema y la integración estaría hecha al revés.

# Qué urgencia tiene cada motivo. El preaviso pesa más que el vencimiento, y no
# es una opinión: cuando el preaviso ha pasado, la decisión de no renovar **ya no
# se puede tomar**, mientras que un vencimiento próximo todavía se puede atender.
SEVERIDAD_VIGENCIA = {
    "preaviso_vencido": "alta",
    "preaviso_proximo": "alta",
    "vencido": "alta",
    "vence_pronto": "menor",
    "vigente": "ninguna",
    "sin_caducidad": "ninguna",
}

MOTIVOS_VIGENCIA = {
    "preaviso_vencido": ("Ha pasado la fecha límite para avisar de que no se "
                         "renueva: el contrato se prorroga salvo que ya se haya "
                         "comunicado"),
    "preaviso_proximo": ("Se acerca la fecha límite para avisar de que no se "
                         "renueva"),
    "vencido": "El documento ha vencido y no consta que se haya renovado",
    "vence_pronto": "El documento vence dentro de la ventana de aviso",
    # Lo que se dice cuando NO hay nada que decir. Existe porque un documento
    # correcto callándose y un documento que no se ha sabido leer se ven igual
    # en pantalla: las dos cosas son una pantalla vacía. Una herramienta de
    # vigencia que sólo habla cuando hay problema no deja comprobar que ha
    # mirado — y lo que Martín pide para la demo es exactamente eso: meter un
    # documento que está bien y que la aplicación lo diga.
    "vigente": "El documento está vigente y no hay ninguna fecha cerca",
    "sin_caducidad": ("El documento no declara fecha de caducidad: no hay "
                      "vigencia que vigilar"),
}

# Los motivos que NO son alarma. Se listan aparte para que ninguna pantalla los
# cuente como incidencia por descuido: son el estado tranquilo, y el estado
# tranquilo también se enseña.
MOTIVOS_SIN_ALARMA = ("vigente", "sin_caducidad")


def _motivo_vigencia(estado, dias_vence, dias_preaviso, ventana):
    """
    Por qué este documento merece una alarma, o None si no la merece.

    El orden es la regla: primero el preaviso, porque es la fecha que de verdad
    obliga a hacer algo, y sólo después el vencimiento.
    """
    if estado in ("obsoleto", "titulo_consumado", "no_aplica_vigencia"):
        return None            # su módulo tampoco avisa de éstos, y con razón
    if estado == "no_clasificado":
        # No es una alarma: es que no se ha sabido leer. Convertir mi ceguera en
        # una incidencia del documento sería acusar al expediente de un fallo
        # que es mío. Se declara aparte, en la bandeja de revisión.
        return None
    if dias_preaviso is not None:
        if dias_preaviso < 0:
            return "preaviso_vencido"
        if dias_preaviso <= ventana:
            return "preaviso_proximo"
    if estado == "caducado":
        return "vencido"
    if dias_vence is not None and 0 <= dias_vence <= ventana:
        return "vence_pronto"
    return None


def _superados_en_su_cadena(esperados):
    """
    Los documentos que tienen una versión posterior en su mismo expediente.

    Hace falta, y el motivo merece quedar escrito porque es una diferencia real
    entre el evaluador y el módulo que evalúa.

    `vigencia._cadenas` marca como obsoleto al documento superado **sólo si ya
    estaba caducado o sin clasificar**. Un arrendamiento que sigue en vigor y
    del que ya se ha firmado la prórroga se queda `vigente`, y visto como estado
    es lo más preciso: hasta el día del vencimiento el contrato original sigue
    produciendo efectos.

    Pero el módulo de Martín decide otra cosa, y para avisar tiene razón él: su
    `evaluar_vigencia_temporal` comprueba la anulación por cadena **en el paso 0,
    antes de mirar el tipo temporal**, así que un documento con versión posterior
    queda obsoleto sea cual sea su estado — y `generar_alertas`, que sólo avisa
    de los vigentes, deja de avisar de él sin que nadie apague nada. Su propio
    documento cuenta que ese orden fue un bug que tuvo que corregir: mientras la
    comprobación vivía dentro de la rama `con_plazo`, las cadenas de revisiones
    técnicas no se comparaban nunca.

    Así que la diferencia no se resuelve cambiando el estado —el veredicto del
    evaluador sigue siendo el suyo, que es más fino— sino **aquí, en la regla de
    silencio**, que es de quien produce la alerta. Firmada la prórroga, la
    decisión de renovar ya está tomada y el preaviso no tiene a quién avisar.
    """
    por_cadena = {}
    for e in esperados:
        cadena = e.get("cadena")
        if cadena:
            por_cadena.setdefault(cadena, []).append(e)

    def _cuando(x):
        return x.get("fecha_emision") or x.get("fecha_caducidad")

    superados = {}
    for grupo in por_cadena.values():
        fechados = [e for e in grupo if _cuando(e)]
        if len(fechados) < 2:
            continue
        fechados.sort(key=_cuando)
        activo = fechados[-1]
        for e in fechados[:-1]:
            superados[e["id_documento"]] = {
                "documento": e["id_documento"],
                "nombre": e.get("nombre"),
                "sustituido_por": activo.get("nombre") or activo["id_documento"],
                "cadena": e.get("cadena"),
            }
    return superados


def alarmas_de_vencimiento(contratos, fecha=None, ventana=None, esperados=None):
    """
    Las alarmas que levanta el expediente por sí solo. Devuelve (alarmas, sin_leer).

    `esperados` permite pasar los estados ya calculados —o los que haya declarado
    el propio módulo de Martín, cuando su salida esté cargada— en vez de
    recalcularlos aquí. Esa es la costura que importa: la consola **consume** el
    estado, no lo deduce. Mientras no haya salida suya se usa la lectura del
    evaluador y se dice, porque enseñar como «lo que dice IAlert» lo que ha
    calculado mi propio lector sería el mismo error que este bloque le reprocha
    a la pantalla de la cadena de validación.
    """
    fecha = fecha or date.today()
    ventana = vigencia.VENTANA_DIAS if ventana is None else ventana
    if esperados is None:
        docs = [c["doc"] for c in contratos]
        if not docs:
            return [], []
        esperados, _ctx = vigencia.verdad_de_campo(docs, fecha)
        fuente = "la lectura del evaluador"
    else:
        fuente = "la salida del módulo de vigencia"

    superados = _superados_en_su_cadena(esperados)

    alarmas, sin_leer = [], []
    for e in esperados:
        if e.get("sustituido_por") or e["id_documento"] in superados:
            # Sustituido por una versión posterior: su módulo lo silencia solo y
            # aquí también. Avisar de un contrato que ya tiene prórroga es ruido.
            continue
        campos = e.get("campos") or {}
        vence = e.get("fecha_caducidad")
        preaviso = campos.get("preaviso_dias")
        dias_vence = (vence - fecha).days if vence else None
        dias_preaviso = (dias_vence - int(preaviso)
                         if dias_vence is not None and str(preaviso or "").isdigit()
                         else None)

        if e.get("estado") == "no_clasificado" or e.get("abstiene"):
            sin_leer.append({"documento": e["id_documento"],
                             "motivo": e.get("motivo") or
                                       "No se ha podido determinar su vigencia."})
            continue

        clave = _motivo_vigencia(e.get("estado"), dias_vence, dias_preaviso, ventana)
        if not clave:
            continue

        d = {"campo": "vigencia_documental",
             "etiqueta": "Vigencia del documento",
             "severidad_esperada": SEVERIDAD_VIGENCIA[clave],
             "motivo_vigencia": clave,
             "estado": e.get("estado"),
             "fecha_caducidad": vence,
             "dias": dias_vence,
             "preaviso_dias": int(preaviso) if str(preaviso or "").isdigit() else None,
             "dias_preaviso": dias_preaviso,
             "documento": e["id_documento"],
             "valor_cliente": MOTIVOS_VIGENCIA[clave],
             "valor_orden": (vence.strftime("%d/%m/%Y") if vence else "sin fecha")}
        alarmas.append({
            "clase": "vencimiento",
            "referencia": e.get("cadena") or e["id_documento"],
            "etiqueta": e.get("nombre") or e["id_documento"],
            "documentos": [{"nombre": e.get("nombre"), "tipo": e.get("tipo"),
                            "via": e.get("via")}],
            "n": 1,
            "estado": "incidencia",
            "motivo": "",
            "discrepancias": [d],
            "principal": d,
            "id": f'{e["id_documento"]}·vigencia',
            "grupo": [c["doc"] for c in contratos
                      if (c["doc"].get("nombre") or "") == e.get("nombre")],
            "contexto": {"documento": e["id_documento"],
                         "cadena": e.get("cadena"),
                         "estado": e.get("estado"),
                         "fuente_estado": fuente},
        })
    alarmas.sort(key=lambda a: flujo.ORDEN_SEVERIDAD.get(
        a["principal"]["severidad_esperada"], 9))
    return alarmas, sin_leer


def panorama_vigencia(contratos, fecha=None, ventana=None, esperados=None):
    """
    El estado de vigencia de CADA expediente, levante alarma o no.

    Es lo que faltaba de la herramienta de Martín y lo que él mismo pidió para
    la demostración: meter un documento que está bien y que la aplicación
    conteste **«vigente, le quedan tantos días»** en vez de quedarse callada.

    El silencio es el peor resultado que puede dar una herramienta de vigilancia,
    porque un documento correcto y un documento que no se ha sabido leer
    producen la misma pantalla vacía: en las dos no pasa nada. Y la diferencia
    entre las dos es justo lo que esta herramienta existe para saber.

    Devuelve una entrada por cadena documental, con el documento **activo** —el
    último de su cadena, que es el que gobierna— y con la misma forma que una
    alarma, para que `analisis_vigencia` las trate igual sin saber cuál es cuál.
    `alarma` dice si además pide atención.
    """
    fecha = fecha or date.today()
    ventana = vigencia.VENTANA_DIAS if ventana is None else ventana
    if esperados is None:
        docs = [c["doc"] for c in contratos]
        if not docs:
            return []
        esperados, _ctx = vigencia.verdad_de_campo(docs, fecha)
        fuente = "la lectura del evaluador"
    else:
        fuente = "la salida del módulo de vigencia"

    superados = _superados_en_su_cadena(esperados)
    salida = []
    for e in esperados:
        # Los sustituidos no se enseñan por su cuenta: están dentro de su
        # cadena, y la cadena la gobierna el activo. Un contrato con prórroga
        # subida no es un documento vigente ni uno vencido — es un documento
        # superado, y eso se lee en el histórico.
        if e.get("sustituido_por") or e["id_documento"] in superados:
            continue
        # Lo que no se ha sabido leer no se declara vigente. Decir «todo
        # correcto» sobre un documento que el lector no ha entendido es
        # exactamente el falso negativo que este bloque existe para no cometer.
        if e.get("estado") == "no_clasificado" or e.get("abstiene"):
            continue

        campos = e.get("campos") or {}
        vence = e.get("fecha_caducidad")
        preaviso = campos.get("preaviso_dias")
        dias_vence = (vence - fecha).days if vence else None
        dias_preaviso = (dias_vence - int(preaviso)
                         if dias_vence is not None and str(preaviso or "").isdigit()
                         else None)

        clave = _motivo_vigencia(e.get("estado"), dias_vence, dias_preaviso, ventana)
        if clave is None:
            clave = "vigente" if vence else "sin_caducidad"

        d = {"campo": "vigencia_documental",
             "etiqueta": "Vigencia del documento",
             "severidad_esperada": SEVERIDAD_VIGENCIA[clave],
             "motivo_vigencia": clave,
             "estado": e.get("estado"),
             "fecha_caducidad": vence,
             "dias": dias_vence,
             "preaviso_dias": int(preaviso) if str(preaviso or "").isdigit() else None,
             "dias_preaviso": dias_preaviso,
             "documento": e["id_documento"],
             "valor_cliente": MOTIVOS_VIGENCIA[clave],
             "valor_orden": (vence.strftime("%d/%m/%Y") if vence else "sin fecha")}
        salida.append({
            "clase": "vencimiento",
            "referencia": e.get("cadena") or e["id_documento"],
            "etiqueta": e.get("nombre") or e["id_documento"],
            "documentos": [{"nombre": e.get("nombre"), "tipo": e.get("tipo"),
                            "via": e.get("via")}],
            "n": 1,
            "estado": "incidencia" if clave not in MOTIVOS_SIN_ALARMA else "conforme",
            "alarma": clave not in MOTIVOS_SIN_ALARMA,
            "motivo": "",
            "discrepancias": [d],
            "principal": d,
            "id": f'{e["id_documento"]}·vigencia',
            "grupo": [c["doc"] for c in contratos
                      if (c["doc"].get("nombre") or "") == e.get("nombre")],
            "contexto": {"documento": e["id_documento"],
                         "cadena": e.get("cadena"),
                         "estado": e.get("estado"),
                         "fuente_estado": fuente},
        })
    # Primero lo que pide atención; dentro de cada grupo, lo que vence antes.
    salida.sort(key=lambda a: (
        not a["alarma"],
        flujo.ORDEN_SEVERIDAD.get(a["principal"]["severidad_esperada"], 9),
        a["principal"]["dias"] if a["principal"]["dias"] is not None else 10**6))
    return salida


def arrancar(docs, clasificar=None, modo="determinista"):
    """
    Lo que el sistema ya ha hecho antes de que nadie mire.

    Devuelve el estado de la consola: cuántos documentos ha leído, cuántos
    pedidos ha cerrado sin incidencias, qué alarmas quedan abiertas y qué
    documentación contractual hay en el expediente.
    """
    contratos = _contractuales(docs)
    del_pedido = [d for d in docs
                  if not any(c["doc"] is d for c in contratos)]

    resultados = flujo.procesar(del_pedido, clasificar, modo)
    alarmas, limpios, incompletos = [], [], []
    for r in resultados:
        if r["estado"] == "incidencia":
            # UNA INCONGRUENCIA, UNA ALARMA.
            #
            # Antes un pedido con dos diferencias producía una sola alarma: la
            # más grave mandaba y el resto viajaba de paquete como «y 1
            # diferencia menor». Eso obliga a resolverlas juntas, y es
            # justamente lo que no se puede hacer: en el pedido 90002 la
            # cantidad (3.000 contra 30.000) es un error que hay que corregir, y
            # el gramaje de cubierta (240 contra 250) puede ser perfectamente
            # asumible. Son dos decisiones distintas, de dos personas
            # potencialmente distintas, y cada una deja su propio criterio.
            #
            # El pedido sigue siendo `etiqueta`, porque es lo que se enseña. Lo
            # que cambia es que la clave única pasa a ser `id`, pedido + campo.
            for d in sorted(r["discrepancias"],
                            key=lambda x: flujo.ORDEN_SEVERIDAD.get(
                                x.get("severidad_esperada"), 9)):
                alarmas.append({**r, "principal": d, "discrepancias": [d],
                                "id": f'{r["etiqueta"]}·{d["campo"]}'})
        elif r["estado"] == "limpio":
            limpios.append(r)
        else:
            incompletos.append(r)

    # El expediente también levanta la mano. Va después de las del pedido y
    # ordenado por severidad dentro de su propio grupo: son dos clases de
    # incidencia y mezclarlas en un único orden haría que un gramaje tolerable
    # adelantara a un preaviso que se acaba mañana.
    venc, sin_leer = alarmas_de_vencimiento(contratos)
    # Y los que están bien. Un expediente correcto también tiene estado, y sin
    # esta lista la herramienta de Martín sólo aparecía cuando algo iba mal:
    # meter un contrato en regla dejaba la pantalla igual que meter uno
    # ilegible. Se separan de las alarmas —no piden nada— pero se enseñan.
    _ya = {a["id"] for a in venc}
    conformes = [e for e in panorama_vigencia(contratos)
                 if not e["alarma"] and e["id"] not in _ya]
    # Y la tercera clase: un trabajo nuevo que quizá ya se ha fabricado.
    prec = alarmas_de_presupuesto(docs)

    # Qué alarmas se han callado solas, y por culpa de quién.
    #
    # Sin esto el mejor momento de la demostración pasa desapercibido: entra la
    # prórroga, la alarma desaparece y la pantalla se queda en blanco con todos
    # los contadores a cero. Quien lo mira no ve «el sistema ha entendido que ya
    # no hay nada que avisar»: ve que la aplicación se ha vaciado. Un sistema
    # que hace bien una cosa y no la cuenta es indistinguible de uno roto.
    silenciadas = []
    if contratos:
        try:
            _esp, _ = vigencia.verdad_de_campo([c["doc"] for c in contratos],
                                               date.today())
            silenciadas = list(_superados_en_su_cadena(_esp).values())
        except Exception:       # noqa: BLE001 — nunca a costa de la pantalla
            silenciadas = []

    return {
        "documentos": len(docs),
        "pedidos": len(resultados),
        # La cola es SÓLO de incidencias de pedido.
        #
        # El vencimiento de un contrato y el «esto ya lo hicimos» de un trabajo
        # nuevo no son incidencias: no hay nada que corregir ni nadie a quien
        # pedir explicaciones. Meterlos en la misma lista que una orden que
        # manda fabricar diez veces lo pedido igualaba dos cosas que se atienden
        # de forma distinta, y ensuciaba la cola con avisos que no piden
        # decisión. Se ofrecen como análisis disponibles, no como alarmas.
        "alarmas": alarmas,
        # Todas juntas, para poder localizar una por su id venga de donde venga.
        "todas_las_fichas": alarmas + venc + prec + conformes,
        "alarmas_pedido": alarmas,
        "alarmas_vigencia": venc,
        "alarmas_precedentes": prec,
        # Documentos del expediente cuya vigencia no se ha sabido leer. No son
        # alarmas: son el límite del lector, declarado. Convertirlo en incidencia
        # sería acusar al documento de un fallo que es mío.
        "vigencia_sin_leer": sin_leer,
        # Los expedientes en regla, con su estado y sus días. No son alarmas ni
        # análisis pendientes: son la respuesta afirmativa, que es la que
        # permite distinguir «lo he mirado y está bien» de «no he mirado».
        "vigencia_conformes": conformes,
        # Lo que se ha callado solo porque ha entrado una versión posterior.
        "vigencia_silenciadas": silenciadas,
        "documentos_expediente": len(contratos),
        "limpios": limpios,
        "incompletos": incompletos,
        "contratos": contratos,
        "resultados": resultados,
    }


# ---------------------------------------------------------------------------
# Ontología, permisos y actuación
# ---------------------------------------------------------------------------

def categoria_de(alarma):
    """A qué área de la empresa afecta esta alarma."""
    from . import caso
    lecturas = caso.LECTURAS_DE_CAMPO.get(alarma["principal"]["campo"])
    return lecturas[0][0] if lecturas else None


def contexto_operario(rol, alarma, onto=None, persona=None):
    """
    Quién es el operario, dónde está y qué le deja hacer ESTA alarma.

    Es el punto del esquema de Fabián que dice «la app chequea la ontología y
    determina quién es el operario». No es una comprobación de permisos genérica:
    depende de la alarma que se tenga delante, porque la misma persona puede
    cerrar una y no poder tocar otra.

    `persona` es quien ha iniciado sesión, y **no cambia ni un permiso**: la
    autoridad la lleva el puesto, no el nombre. Sirve sólo para firmar. Hoy la
    consola no la usa —se entra por puesto, no por persona— y el registro firma
    con la fila de la matriz; el día que la empresa conecte su directorio, el
    registro podrá guardar las dos cosas, que son las dos que hacen falta a los
    seis meses: a quién preguntarle por qué, y con qué autoridad lo hizo.
    """
    onto = onto if onto is not None else AUT.cargar()
    cat = categoria_de(alarma)
    ficha = next((r for r in (onto or {}).get("roles", []) if r["rol"] == rol),
                 None)
    validar, motivo_v = AUT.puede(rol, cat, "validar", onto)
    proponer, motivo_p = AUT.puede(rol, cat, "proponer", onto)
    return {
        "rol": rol,
        "persona": persona,
        "quien": f"{persona} ({rol})" if persona else rol,
        "nivel": ficha["nivel"] if ficha else None,
        "area": ficha["area"] if ficha else None,
        "categoria": cat,
        "area_afectada": AUT.area_de(cat),
        "puede_validar": validar,
        "puede_proponer": proponer,
        "motivo": motivo_v if validar is not None else motivo_p,
        "manda": [r["rol"] for r in AUT.quien_manda_sobre(cat, onto)],
    }


def acciones_para(ctx):
    """
    Qué botones tiene sentido enseñarle a este operario.

    Un botón que no se puede pulsar no se enseña apagado: se sustituye por el
    que sí corresponde. Enseñar «cerrar» a quien no puede cerrar y que falle al
    pulsarlo es una forma cara de explicar los permisos.
    """
    if ctx["puede_validar"]:
        return ["aceptar", "dar_por_buena", "corregir"]
    if ctx["puede_proponer"]:
        return ["aceptar", "dar_por_buena", "corregir", "escalar"]
    return ["escalar"]


def aviso_suave(alarma):
    """
    ¿Esta alarma es un aviso sin importancia? Devuelve el motivo o None.

    Dos casos, y los dos salen en la cola —alguien tiene que verlos— pero en
    verde y aparte de las incongruencias:

    · «habitual»: el hendido que la orden no menciona porque se da por hecho.
    · «tolerada»: la misma diferencia (cliente, campo y valores) ya se marcó
      como tolerable en otro pedido. Se enseña cuál y se pide confirmarlo: es
      el «sin regla general» del ejemplo 2 de Fabián.
    """
    p = alarma.get("principal") or {}
    if p.get("campo") == "hendido" and p.get("tipo") == "habitual":
        return {"motivo": "habitual"}
    if p.get("campo") == "hendido":
        return None
    try:
        previos = MEM.tolerada_antes(p, contexto_del_caso(alarma).get("cliente"),
                                     excepto=alarma.get("etiqueta"))
    except Exception:       # noqa: BLE001 — un aviso nunca a costa de la cola
        previos = []
    if previos:
        return {"motivo": "tolerada", "previos": previos, "ultimo": previos[-1]}
    return None


def es_error_de_pedido(alarma):
    """¿Es una incidencia de pedido que el módulo de errores precedentes mira?"""
    if not alarma or not alarma.get("principal"):
        return False
    if flujo.clase_de(alarma) in ("vencimiento", "presupuesto_nuevo"):
        return False
    p = alarma["principal"]
    # El hendido que la orden no menciona es lo normal, no un error.
    return not (p.get("campo") == "hendido" and p.get("tipo") == "habitual")


def errores_precedentes_de(alarma, historico=None):
    """
    La búsqueda de Álvaro lanzada sola sobre esta incidencia, con la decisión
    que se tomó en cada precedente (registro de validación, bloque de Mencía).
    None si la alarma no es un error de pedido.
    """
    from modulos import errores_precedentes as EP
    if not es_error_de_pedido(alarma):
        return None
    actual = EP.desde_alarma(alarma, contexto_del_caso(alarma))
    r = EP.buscar(actual, historico)
    for x in r["resultados"]:
        e = x["precedente"]
        x["decision"] = (MEM.decision_guardada(
            e.get("pedido_consola"),
            {"campo": e.get("campo_consola"), "valor_cliente": e.get("valor_pedido"),
             "valor_orden": e.get("valor_of")})
            if e.get("pedido_consola") and e.get("campo_consola") else None)
    # A igual nota, primero los que tienen decisión registrada: es lo que más
    # sirve a quien tiene la incidencia delante. La nota no cambia.
    r["resultados"].sort(key=lambda x: (-x["nota"], not x.get("decision")))
    return r


def contexto_del_caso(alarma):
    """
    Con qué se guarda el criterio para poder saber después si aplica.

    Es la columna «contexto de reutilización» del guion: cliente, producto, tipo
    de documento e incidencia. Sale de los documentos, no de una constante — si
    mañana entra otro cliente, el criterio no se le aplica solo.
    """
    from .plan_produccion import _columna
    cliente, producto = None, None
    for doc in alarma.get("grupo") or []:
        texto = doc.get("texto") or ""
        # La orden real pone «Cliente:» en una línea y el valor debajo, en su
        # columna. Leer «el resto de la línea» devolvía «Contacto: Fecha:», y
        # con eso como cliente ningún precedente casaba con nada.
        c = _columna(texto, "Cliente")
        if c and not cliente and ":" not in c:
            cliente = c.strip()
        m = re.search(r"Title:\s*(.+)", texto)
        if m and not producto:
            producto = m.group(1).strip()
        t = _columna(texto, "Titulo")
        if t and not producto and ":" not in t:
            producto = t.strip()
    # Los otros nombres del mismo pedido: con cualquiera de ellos tiene que
    # poder encontrarse después la decisión («la 42653», «el pedido
    # JAR-SEU-00047590-003», «SEL337662», el ISBN).
    refs = set()
    for doc in alarma.get("grupo") or []:
        texto = doc.get("texto") or ""
        for patron in (r"N[ºo°]\s*orden\s*cliente\s*:\s*(\S+)",
                       r"\b([A-Z]{2,}-[A-Z]{2,}-\d{5,}-\d{2,})\b",
                       r"\b(SEL\d{5,})\b"):
            refs |= set(re.findall(patron, texto))
        m = re.search(r"\b97[89](?:[-\s]?\d){10}\b", texto)
        if m:
            refs.add(re.sub(r"[^\d]", "", m.group(0)))
    if alarma.get("orden_de_fabricacion"):
        refs.add(str(alarma["orden_de_fabricacion"]))
    return {
        "cliente": cliente,
        "producto": producto,
        "referencias": sorted(refs),
        "tipo_documento": "orden de fabricación",
        "tipo_incidencia": "discrepancia entre documentos del mismo pedido",
        "campo": alarma["principal"]["campo"],
    }


def actuar(alarma, accion, ctx, valor=None, propuesta_previa=None,
           justificacion=None, diagnostico_clave=None, es_criterio=False,
           fuente=None):
    """
    El operario actúa. Devuelve qué ha pasado y si la alarma queda cerrada.

    La regla es la de siempre y no se duplica aquí: quien manda sobre el área
    cierra, quien sólo está en ella propone.

    Todo lo que se cierra queda anotado —eso es el historial— y `es_criterio`
    decide si además **vuelve** la próxima vez que aparezca una incidencia de la
    misma clase. No lo decide el sistema: se le pregunta a quien cierra, y sólo
    cuando la acción es una aceptación. Aceptar es decir «esta diferencia está
    bien», y eso es lo que se puede generalizar; corregir a un tercer valor
    resuelve un caso concreto y no dice nada de los siguientes.
    """
    principal = alarma["principal"]

    # La justificación se exige ANTES de mirar los permisos, y no es un detalle
    # de orden: el guion dice «el encargado propone **y justifica**». Una
    # propuesta sin motivo le deja al que valida el mismo trabajo que si no la
    # hubiera, y además no se puede reutilizar como criterio.
    if not (justificacion or "").strip():
        return {
            "cerrada": False, "accion": accion, "propuesta_por": None,
            "falta_justificacion": True, "registro": None,
            "mensaje": ("Falta la justificación. Una decisión sin motivo no se "
                        "puede reutilizar como criterio: dentro de seis meses "
                        "quedaría el número y nadie sabría por qué."),
        }

    # Corregir sin decir a qué no es corregir.
    #
    # Va aquí, junto a la justificación y antes de los permisos, por el mismo
    # motivo: son las dos formas de cerrar una alarma dejando el hueco donde
    # debería estar la decisión. Antes se cerraba igual y el pedido acababa
    # respondiendo «cantidad = », que es peor que no haberla atendido — la cola
    # queda limpia y el dato, vacío.
    if accion == "corregir" and not str(valor or "").strip():
        return {
            "cerrada": False, "accion": accion, "propuesta_por": None,
            "falta_valor": True, "registro": None,
            "mensaje": ("Falta el valor correcto. «Corregir» sin decir a qué "
                        "cerraría la alarma dejando el pedido sin dato: "
                        "escríbelo en «Corregir con otro valor», o acepta el "
                        "valor del cliente si es el bueno."),
        }

    if accion == "escalar" or not ctx["puede_validar"]:
        # La propuesta TAMBIÉN se anota.
        #
        # Antes sólo quedaba en la pantalla del que validaba después. Eso deja
        # fuera del registro justo lo que más cuesta reconstruir a los seis
        # meses: que alguien miró la incidencia, dijo qué haría y por qué, y no
        # pudo cerrarla. Trabajo que no consta es trabajo que no se hizo, y el
        # encargado de turno es el que más veces está en esa situación.
        registro = None
        if ctx["puede_proponer"]:
            registro = MEM.registrar(
                principal, accion, None, alarma["etiqueta"],
                propuesta_por=ctx["quien"],
                justificacion=justificacion.strip(),
                evidencias=[d["nombre"] for d in alarma.get("documentos") or []],
                contexto=contexto_del_caso(alarma),
                autorizados=ctx.get("manda") or [],
                diagnostico=diagnostico_clave,
                valor_decidido=(valor if accion == "corregir" else
                                principal["valor_orden"]
                                if accion == "dar_por_buena" else
                                principal["valor_cliente"]
                                if accion == "aceptar" else None),
                fase="propuesta", fuente=fuente)
        return {
            "cerrada": False,
            "accion": accion,
            "propuesta_por": ctx["quien"] if ctx["puede_proponer"] else None,
            "justificacion": justificacion.strip(),
            "mensaje": (
                f"Queda constancia de que {ctx['quien']} ha revisado la alarma, "
                f"pero **no se cierra**: sobre {ctx['area_afectada']} manda "
                f"{', '.join(ctx['manda']) or 'nadie declarado'}."
                if ctx["puede_proponer"] else
                f"{ctx['quien']} no puede intervenir en esta alarma. "
                f"{ctx['motivo']}."),
            "registro": registro,
        }

    # Qué valor prevalece, según lo que se haya decidido.
    decidido = {"aceptar": principal["valor_cliente"],
                "dar_por_buena": principal["valor_orden"],
                "corregir": valor}.get(accion, principal["valor_cliente"])
    # Sólo una aceptación puede dejar criterio; una corrección, no (ver arriba).
    criterio = bool(es_criterio) and accion in ACEPTACIONES
    diag = diagnostico(alarma) if diagnostico_clave is None else None
    registro = MEM.registrar(
        principal, accion, ctx["quien"], alarma["etiqueta"],
        propuesta_por=propuesta_previa,
        justificacion=justificacion.strip(),
        evidencias=[d["nombre"] for d in alarma.get("documentos") or []],
        contexto=contexto_del_caso(alarma),
        autorizados=ctx.get("manda") or [],
        diagnostico=diagnostico_clave or (diag or {}).get("clave"),
        es_criterio=criterio, valor_decidido=decidido, fuente=fuente)
    cola = ((" Queda marcado como **fallo tolerable**: si vuelve a salir este "
             "mismo aviso en otro pedido del mismo tipo de documento, saldrá ya "
             "como tolerable."
             if accion == "dar_por_buena" else
             " Queda además como criterio: la próxima incidencia de esta clase "
             "sobre el mismo tipo de documento llegará con esta decisión "
             "puesta.")
            if criterio else
            " Queda como decisión de este caso, **no** como criterio: no se "
            "propondrá en los siguientes.")
    return {
        "cerrada": True,
        "accion": accion,
        "valor": decidido,
        "es_criterio": criterio,
        "propuesta_por": propuesta_previa,
        "mensaje": (f"Alarma cerrada por {ctx['quien']}. El pedido "
                    f"{alarma['etiqueta']} responde ya con "
                    f"{principal['etiqueta'].lower()} = {decidido}." + cola),
        "registro": registro,
    }


# ---------------------------------------------------------------------------
# Las tres herramientas de análisis
# ---------------------------------------------------------------------------

def fragmento_de(texto, valor, ancho=90):
    """
    El trozo literal del documento donde aparece ese valor.

    Es lo que convierte una tabla en una evidencia. Un sistema que dice «la orden
    pone 30.000» y no enseña dónde lo pone está pidiendo que se le crea, y la
    tesis de este proyecto es justamente que nadie tenga que creerse nada.

    Se buscan las formas en que un mismo número puede estar escrito —30000,
    30.000, 30,000— porque el documento no tiene por qué haberlo escrito como lo
    normalizó el extractor. Si no se encuentra, se devuelve `None`: **no
    encontrarlo es un dato**, y aguas abajo se convierte en «evidencia
    insuficiente» en vez de en una cita inventada.
    """
    if valor is None or not texto:
        return None
    crudo = str(valor).strip()
    formas = {crudo}
    if crudo.replace(".", "").replace(",", "").isdigit():
        n = int(crudo.replace(".", "").replace(",", ""))
        formas |= {str(n), f"{n:,}".replace(",", "."), f"{n:,}"}
    for forma in sorted(formas, key=len, reverse=True):
        i = texto.find(forma)
        if i == -1:
            continue
        ini = max(0, i - ancho // 2)
        fin = min(len(texto), i + len(forma) + ancho // 2)
        trozo = " ".join(texto[ini:fin].split())
        return {"texto": trozo, "forma": forma,
                "linea": texto[:i].count("\n") + 1}
    return None


# Los cuatro estados de diagnóstico del guion de Fabián. El último no es un
# fallo del sistema: es la salida honesta cuando los tres primeros no encajan.
DIAGNOSTICOS = {
    "error_probable": (
        "Error probable",
        "Toda la documentación de cliente dice lo mismo y sólo la orden se "
        "aparta. Lo más probable es un error de transcripción al lanzarla."),
    "cambio_documentado": (
        "Cambio documentado",
        "La documentación de cliente no es unánime: hay un documento que "
        "respalda el valor de la orden. Puede ser un cambio acordado y no un "
        "error."),
    "evidencia_insuficiente": (
        "Evidencia insuficiente",
        "No se ha podido localizar el valor en el texto de alguno de los "
        "documentos, así que la discrepancia se declara pero no se sostiene "
        "con una cita."),
    "requiere_humana": (
        "Requiere decisión humana",
        "El sistema puede decir qué no cuadra, pero no cuál de los dos valores "
        "debe prevalecer. Eso lo decide una persona con autoridad."),
}


def diagnostico(alarma, discrepancia=None):
    """
    Qué clase de problema parece ser, con el motivo.

    No es una opinión: sale de comparar la documentación de cliente entre sí. Si
    el presupuesto y el pedido dicen lo mismo y sólo la orden se aparta, lo
    probable es un error al lanzarla. Si uno de los documentos de cliente
    respalda el valor de la orden, puede ser un cambio acordado — y entonces
    acusar de error sería precipitado.

    Devuelve siempre además `requiere_humana`, porque ninguno de los tres
    diagnósticos anteriores decide cuál de los dos valores vale.
    """
    d = discrepancia or alarma["principal"]
    campo = d["campo"]
    grupo = alarma.get("grupo") or []
    if campo == "hendido":
        return _diagnostico_hendido(alarma, d)

    apoyos = {"cliente": [], "orden": []}
    faltan = []
    for doc in grupo:
        tipo = doc.get("tipo") or auditoria.clasificar(doc["texto"])
        campos = (auditoria.campos_orden(doc["texto"]) if tipo == "orden"
                  else auditoria.campos_cliente(doc["texto"]))
        valor = campos.get(campo)
        if valor is None:
            continue
        frag = fragmento_de(doc["texto"], valor)
        if frag is None:
            faltan.append(doc.get("nombre"))
        entrada = {"documento": doc.get("nombre"), "tipo": tipo,
                   "valor": valor, "fragmento": frag}
        if str(valor) == str(d["valor_orden"]):
            apoyos["orden"].append(entrada)
        elif str(valor) == str(d["valor_cliente"]):
            apoyos["cliente"].append(entrada)

    # El pedido de cliente manda sobre el presupuesto como cita principal: es el
    # documento con el que el cliente encarga, no con el que se le ofertó.
    orden_tipos = {"pedido_cliente": 0, "presupuesto": 1, "orden": 0}
    for lado in apoyos.values():
        lado.sort(key=lambda e: orden_tipos.get(e["tipo"], 9))

    de_cliente_con_la_orden = [e for e in apoyos["orden"]
                               if e["tipo"] != "orden"]
    if faltan:
        clave = "evidencia_insuficiente"
    elif de_cliente_con_la_orden:
        clave = "cambio_documentado"
    elif len(apoyos["cliente"]) >= 1:
        clave = "error_probable"
    else:
        clave = "requiere_humana"

    etiqueta, por_que = DIAGNOSTICOS[clave]
    return {
        "clave": clave, "etiqueta": etiqueta, "por_que": por_que,
        "apoyan_cliente": apoyos["cliente"],
        "apoyan_orden": apoyos["orden"],
        "sin_fragmento": faltan,
        # Siempre, y no como excusa: el sistema puede decir qué no cuadra y no
        # cuál vale. Es la frase que más le va a servir a Íñigo delante de un
        # cliente que pregunte si esto sustituye a alguien.
        "y_ademas": DIAGNOSTICOS["requiere_humana"],
    }


def _diagnostico_hendido(alarma, d):
    """
    La evidencia del hendido: la línea del pedido que lo exige y, si la hay, la
    de la orden. Cuando la orden calla no hay cita que enseñar de ese lado, y
    eso es justo lo que hay que ver: el sistema no se inventa una frase de la
    orden, dice que no la hay.
    """
    hendido = ((alarma.get("acabados") or {}).get("hendido")) or {}

    def _linea(tipo, cita):
        for doc in alarma.get("grupo") or []:
            if (doc.get("tipo") or auditoria.clasificar(doc["texto"])) != tipo:
                continue
            for i, l in enumerate((doc.get("texto") or "").splitlines(), 1):
                if " ".join(l.split()) == cita:
                    return i
        return None
    nombres = {(doc.get("tipo") or auditoria.clasificar(doc["texto"])):
               doc.get("nombre") for doc in alarma.get("grupo") or []}
    cliente, orden = [], []
    if hendido.get("cita_cliente"):
        cliente.append({"documento": nombres.get("pedido_cliente")
                        or nombres.get("presupuesto"),
                        "tipo": "pedido_cliente", "valor": d["valor_cliente"],
                        "fragmento": {"texto": hendido["cita_cliente"],
                                      "forma": hendido["cita_cliente"],
                                      "linea": _linea("pedido_cliente",
                                                      hendido["cita_cliente"])}})
    if hendido.get("cita_orden"):
        orden.append({"documento": nombres.get("orden"), "tipo": "orden",
                      "valor": d["valor_orden"],
                      "fragmento": {"texto": hendido["cita_orden"],
                                    "forma": hendido["cita_orden"],
                                    "linea": _linea("orden",
                                                    hendido["cita_orden"])}})
    else:
        # La orden calla: no hay frase que citar, y eso es lo que se enseña.
        orden.append({"documento": nombres.get("orden"), "tipo": "orden",
                      "valor": d["valor_orden"],
                      "fragmento": {"texto": "La orden no dice nada del hendido "
                                             "(ni «hendido» ni «sin hendidos»).",
                                    "forma": "", "linea": None}})
    if d.get("tipo") == "habitual":
        etiqueta = "Lo normal en la planta"
        por_que = hendido.get("explicacion") or ""
    elif d.get("tipo") == "pregunta":
        etiqueta = "Pregunta a la planta"
        por_que = (hendido.get("explicacion") or
                   "La orden no menciona el hendido y el pedido lo exige.")
    else:
        etiqueta = "Incongruencia expresa"
        por_que = hendido.get("explicacion") or DIAGNOSTICOS["requiere_humana"][1]
    return {"clave": "requiere_humana", "etiqueta": etiqueta,
            "por_que": por_que, "apoyan_cliente": cliente,
            "apoyan_orden": orden, "sin_fragmento": [],
            "y_ademas": DIAGNOSTICOS["requiere_humana"]}


# Los pasos que da el sistema al auditar una tanda. Están aquí, enumerados,
# porque cada uno ocurre de verdad: no es una barra de progreso decorativa.
PASOS_AUDITORIA = [
    ("Leyendo los documentos", "capa de texto del PDF, u OCR si no la tiene"),
    ("Reconociendo de qué tipo es cada uno",
     "por señales del contenido, no por el nombre del fichero"),
    ("Extrayendo los campos", "cantidad, páginas, gramajes, ISBN y formato"),
    ("Agrupando por pedido", "usando el ISBN, que es lo que de verdad los une"),
    ("Contrastando cada pedido consigo mismo",
     "campo a campo, entre la orden y la documentación de cliente"),
]


def cotejo(resultado):
    """
    Campo a campo, qué dice cada lado del pedido y si coinciden.

    Sirve igual cuando hay incongruencia y cuando no, y esto último es lo que
    faltaba: un «sin incidencias» que no dice qué se ha mirado no tranquiliza a
    nadie. Lo que tranquiliza es ver los campos comparados.
    """
    ctx = resultado.get("contexto") or {}
    cliente, orden = ctx.get("cliente") or {}, ctx.get("orden") or {}
    rangos = cliente.get("rangos") or {}
    discrepantes = {d["campo"] for d in resultado.get("discrepancias") or []}

    filas = []
    for clave, (etiqueta, _sev) in auditoria.CAMPOS.items():
        a, b = cliente.get(clave), orden.get(clave)
        if a is None and b is None:
            continue
        nota = ""
        if a is None or b is None:
            # Que falte un lado no es que coincida: es que no se ha podido
            # comparar, y decirlo es la mitad del valor de esta tabla.
            coincide = None
            nota = ("sólo consta en la orden" if a is None
                    else "sólo consta en la documentación de cliente")
        elif clave in rangos:
            coincide = clave not in discrepantes
            nota = ("dentro de la horquilla que pide el cliente" if coincide
                    else "fuera de la horquilla")
        else:
            coincide = clave not in discrepantes
        filas.append({"campo": etiqueta,
                      "cliente": "—" if a is None else a,
                      "orden": "—" if b is None else b,
                      "coincide": coincide is not False,
                      "comparado": coincide is not None,
                      "nota": nota})
    return filas


def cuadros_del_caso(alarma_o_resultado, estado, con_incidencia=True):
    """
    Lo que cada una de las tres herramientas sabe de este caso.

    Es el panel que pide Fabián: un centro de control, no seis aplicaciones. La
    que le corresponde a la incidencia trae **los datos dentro** —la
    discrepancia con sus dos cifras— y las otras dos dicen qué harían y por qué
    no aplican aquí. Verlas apagadas es lo que hace entender que había dónde
    elegir y que eligió el sistema.
    """
    r = alarma_o_resultado
    a1, a2, a3 = ANALISIS

    # Quién atiende esta alarma lo decide la tabla de encaminado, no esta
    # función.
    #
    # Estaba escrito a mano —la de Juan siempre destacada— y con una sola clase
    # de incidencia nadie lo notaba. En cuanto el expediente empezó a levantar
    # alarmas de vencimiento, el panel de un contrato a punto de prorrogarse
    # seguía diciendo que le correspondía a Auditoría de pedidos y explicando
    # que era «una discrepancia entre la orden de fabricación y la documentación
    # de cliente». Delante de alguien, eso no es un texto mal puesto: es el
    # sistema afirmando que ha encaminado bien algo que ha encaminado mal.
    clase = flujo.clase_de(r if con_incidencia else None)
    herramienta, _motivo = (flujo.encaminar(r) if con_incidencia
                            else (None, ""))
    id_activo = {"auditoria": a1["id"], "vigencia": a2["id"],
                 "similitud": a3["id"]}.get(
                     (herramienta or {}).get("id"), a1["id"])

    lineas = []
    if con_incidencia and r.get("principal"):
        p = r["principal"]
        if clase == "vencimiento":
            # La ficha de un vencimiento no tiene «cliente» ni «orden»: tiene un
            # documento, una fecha en la que muere y otra —la que de verdad
            # obliga— en la que se acaba el plazo para decir que no se renueva.
            lineas = [("Documento", r.get("etiqueta", ""), False)]
            if p.get("fecha_caducidad"):
                lineas.append(("Vence el",
                               p["fecha_caducidad"].strftime("%d/%m/%Y"), False))
            if p.get("preaviso_dias"):
                lineas.append(("Preaviso que exige",
                               f'{p["preaviso_dias"]} días', False))
            if p.get("dias_preaviso") is not None:
                dias = p["dias_preaviso"]
                lineas.append(("Para avisar quedan",
                               f"{dias} días" if dias >= 0
                               else f"pasó hace {abs(dias)} días", True))
        else:
            lineas = [
                ("Pedido", r.get("etiqueta", ""), False),
                (f'{p["etiqueta"]} · cliente', str(p["valor_cliente"]), False),
                (f'{p["etiqueta"]} · orden', str(p["valor_orden"]), True),
            ]
            if len(r.get("discrepancias") or []) > 1:
                lineas.append(("Otras diferencias",
                               str(len(r["discrepancias"]) - 1), False))

    dil = analisis_diligencia(estado.get("contratos") or [])
    if dil["aplica"]:
        d = dil["documentos"][0]
        v_dil = (f'Contrato **{d["etiqueta"].lower()}**'
                 + (f', quedan {d["dias"]} días' if d["dias"] is not None else "")
                 + ".")
    else:
        v_dil = "No hay documentación contractual en este expediente."

    def _estado_cuadro(cid, cuando_toca):
        if not con_incidencia:
            return cuando_toca
        return "Le corresponde" if cid == id_activo else "Consultable"

    return [
        {"id": a1["id"], "nombre": a1["nombre"], "modulo": a1["modulo"],
         "descripcion": "Compara la orden de fabricación con la documentación "
                        "de cliente del mismo pedido y señala en qué campo "
                        "exactamente no coinciden.",
         "activo": con_incidencia and id_activo == a1["id"],
         "estado": _estado_cuadro(a1["id"], "Sin incidencias"),
         "lineas": lineas if id_activo == a1["id"] else [],
         "veredicto": (None if con_incidencia and id_activo == a1["id"] else
                       "Los documentos de este pedido dicen lo mismo."
                       if not con_incidencia else
                       "Esta incidencia no es una discrepancia entre documentos "
                       "de un pedido, así que aquí no hay nada que comparar.")},
        {"id": a2["id"], "nombre": a2["nombre"], "modulo": a2["modulo"],
         "descripcion": "Sitúa en el tiempo los contratos y anexos del cliente: "
                        "si están en vigor, cuándo vencen y con cuánto preaviso "
                        "hay que denunciarlos.",
         "activo": con_incidencia and id_activo == a2["id"],
         "estado": _estado_cuadro(a2["id"], "Consultable"),
         "lineas": lineas if id_activo == a2["id"] else [],
         "veredicto": (None if id_activo == a2["id"] and con_incidencia
                       else v_dil)},
        _cuadro_errores_precedentes(r, a3, con_incidencia) or
        {"id": a3["id"], "nombre": a3["nombre"], "modulo": a3["modulo"],
         "descripcion": "Busca en el histórico trabajos parecidos al que se "
                        "acaba de encargar, para reaprovechar lo que ya se "
                        "hizo y no presupuestar dos veces lo mismo.",
         # «Pendiente de conectar», y no «no puede contestar».
         #
         # Dicen lo mismo de distinta manera y la diferencia importa en una
         # demostración: «no puede contestar» suena a que el módulo de Álvaro
         # falla, y no falla — lo que pasa es que su histórico es de otro
         # dominio (equipos industriales, no libros) y todavía no está
         # enchufado a este expediente. El matiz no es cosmético: aquí se está
         # hablando del trabajo de un compañero delante de gente.
         "activo": False, "estado": "Pendiente de conectar",
         "veredicto": "Todavía no está enchufado a este expediente. El "
                      "histórico disponible es de otro dominio —equipos "
                      "industriales, no libros—, así que cuando se conecte "
                      "hará falta también el histórico de artes gráficas."},
    ]


def _cuadro_errores_precedentes(alarma, a3, con_incidencia):
    """
    La tarjeta de Similitud cuando la incidencia es un error de pedido: el
    módulo de errores precedentes de Álvaro ya ha buscado, y la tarjeta trae
    el resumen. None si no aplica (y entonces queda la tarjeta de siempre).
    """
    if not con_incidencia:
        return None
    try:
        r = errores_precedentes_de(alarma)
    except Exception:       # noqa: BLE001 — una tarjeta nunca a costa del panel
        return None
    if r is None:
        return None
    lineas = [("Errores en el histórico", str(r["n_total"]), False),
              ("Del mismo dato", str(r["n_campo"]), False),
              ("Cumplen los obligatorios", str(r["n_obligatorios"]), False)]
    if r["resultados"]:
        m = r["resultados"][0]
        e = m["precedente"]
        ver = (f'**{len(r["resultados"])} error(es) parecido(s).** El más '
               f'parecido: **{m["nota"]} %** · O.F. {e.get("id_encargo")}'
               + (" · con decisión registrada" if m.get("decision") else "") + ".")
    else:
        ver = "No hay errores parecidos en el histórico."
    return {"id": a3["id"], "nombre": a3["nombre"],
            "modulo": "Errores precedentes · Álvaro Subias",
            "descripcion": "¿Ha pasado esto antes? Busca en el histórico errores "
                           "parecidos a éste y enseña cómo fueron y qué se "
                           "decidió. Se ha lanzado solo con la incidencia.",
            "activo": False, "estado": "Consultable", "lineas": lineas,
            "veredicto": ver}


def analisis_incongruencias(alarma, respuesta_modulo=""):
    """Herramienta 1 — el detalle de la discrepancia, contrastado y con citas."""
    from . import caso
    reportados, avisos = auditoria.interpretar(respuesta_modulo or "",
                                               "determinista")
    obs = caso.observar(alarma["discrepancias"], reportados)
    return {"observacion": obs, "avisos": avisos, "reportados": reportados,
            "hay_salida": bool((respuesta_modulo or "").strip()),
            "diagnostico": diagnostico(alarma)}


def analisis_diligencia(contratos, fecha=None):
    """
    Herramienta 2 — ¿está en vigor el contrato con este cliente?

    Si no hay documentación contractual en el expediente, se dice. «No aplica a
    este caso» es una respuesta, y bastante mejor que un panel vacío.
    """
    fecha = fecha or date.today()
    if not contratos:
        return {"aplica": False,
                "motivo": "No hay documentación contractual en este expediente: "
                          "ningún documento de la bandeja se puede situar en el "
                          "tiempo."}
    salida = []
    for c in contratos:
        campos = c["campos"]
        estado, por_que = vigencia.estado_esperado(campos, fecha)
        dias = ((campos["fecha_caducidad"] - fecha).days
                if campos.get("fecha_caducidad") else None)
        salida.append({
            "nombre": c["doc"].get("nombre"),
            "estado": estado,
            "etiqueta": vigencia.ESTADOS.get(estado, estado),
            "por_que": por_que,
            "inicio": campos.get("fecha_inicio"),
            "fin": campos.get("fecha_caducidad"),
            "dias": dias,
            "preaviso": campos.get("preaviso_dias"),
            # El aviso útil de verdad: si hay que denunciar el contrato con N
            # días y quedan menos de N + margen, la ventana se está cerrando.
            "preaviso_urgente": bool(
                campos.get("preaviso_dias") and dias is not None
                and 0 < dias <= campos["preaviso_dias"] + 30),
        })
    return {"aplica": True, "fecha": fecha, "documentos": salida}


# ---------------------------------------------------------------------------
# La herramienta de vigencia, por dentro
# ---------------------------------------------------------------------------
# Hasta ahora «Abrir Vigencia» llevaba a una pantalla vacía que decía que el
# módulo no estaba conectado. Era honesto y era poco: con una alarma de
# vencimiento delante, entrar en la herramienta que le corresponde y no
# encontrar nada deja la impresión de que el módulo de Martín no hace nada, que
# es exactamente lo contrario de lo que pasa.
#
# Lo que se enseña aquí son **dos cosas de su API pública**, no invenciones mías:
#
#   · `dias_antelacion` — el ajuste global de con cuánta antelación se quiere
#     avisar, con su umbral fijo de crítico a 7 días. Es suyo, es configurable y
#     moverlo cambia la cola en directo.
#   · `obtener_historico_cadena` — los documentos del mismo expediente ordenados
#     del más antiguo al más nuevo, marcando cuál es el activo. Es lo que
#     explica por qué una alarma se calla sola cuando entra la prórroga.
#
# Lo que NO se hace es enseñar esto como si lo dijera IAlert: el estado lo ha
# calculado el lector del evaluador, y la pantalla lo declara.

# El umbral de «crítico» de su módulo. Fijo a propósito, igual que en el suyo:
# la ventana de aviso se configura, pero lo que está a punto de pasar no.
DIAS_LIMITE_CRITICO = 7
DIAS_ANTELACION_POR_DEFECTO = 30


def nivel_urgencia(dias_restantes, dias_antelacion=None):
    """
    La escala de urgencia de IAlert, con sus mismos cortes.

    `None` significa «todavía no toca avisar», y es una respuesta: un contrato
    que vence dentro de tres años no tiene por qué aparecer en ninguna lista.
    """
    if dias_restantes is None:
        return None
    antelacion = (DIAS_ANTELACION_POR_DEFECTO if dias_antelacion is None
                  else dias_antelacion)
    if dias_restantes < 0:
        return "vencido"
    if dias_restantes <= DIAS_LIMITE_CRITICO:
        return "critico"
    if dias_restantes <= antelacion:
        return "proximo"
    return None


def historico_de_cadena(contratos, cadena, fecha=None):
    """
    Los documentos del mismo expediente, del más antiguo al más nuevo.

    Devuelve una lista con el documento, su fecha de referencia y si es **el
    activo** —el último de la cadena—. Es la pantalla que hace visible el
    versionado: sin ella, que una alarma desaparezca al subir la prórroga parece
    magia o parece un fallo, y es ni una cosa ni la otra.
    """
    fecha = fecha or date.today()
    docs = [c["doc"] for c in contratos]
    if not docs:
        return []
    esperados, _ = vigencia.verdad_de_campo(docs, fecha)
    grupo = [e for e in esperados if (e.get("cadena") or "") == (cadena or "")]
    # Un documento que no pertenece a ninguna cadena es su propio expediente.
    #
    # Su módulo sólo agrupa cuando reconoce el nexo —la dirección del inmueble,
    # en los arrendamientos—, así que un contrato suelto sale con `cadena` a
    # None. Como la referencia de la alarma cae entonces en el id del
    # documento, el filtro de arriba comparaba ese id contra una cadena vacía y
    # no encontraba nada: el expediente salía EN BLANCO justo en el caso más
    # sencillo, un solo documento correcto.
    #
    # Y una pantalla en blanco es lo único que esta herramienta no se puede
    # permitir: es indistinguible de no haber mirado.
    if not grupo:
        grupo = [e for e in esperados
                 if e.get("id_documento") == cadena or e.get("nombre") == cadena]

    def _cuando(x):
        return x.get("fecha_emision") or x.get("fecha_caducidad") or date.min

    grupo.sort(key=_cuando)
    salida = []
    for i, e in enumerate(grupo):
        _v = e.get("fecha_caducidad")
        salida.append({
            "documento": e["id_documento"],
            "nombre": e.get("nombre"),
            "fecha": e.get("fecha_emision"),
            "vence": _v,
            # La cuenta atrás viaja con el documento. Es lo primero que pidió
            # Martín —«faltan tantos días»— y sin ella la ficha del activo
            # obliga a restar dos fechas mentalmente para saber si urge.
            "dias": (_v - fecha).days if _v else None,
            "estado": e.get("estado"),
            "activo": i == len(grupo) - 1,
        })
    return salida


def analisis_vigencia(alarma, contratos, fecha=None, dias_antelacion=None):
    """
    Lo que la herramienta de Martín sabe de ESTE documento. Devuelve un
    diccionario listo para pintar.

    `dias_antelacion` es el ajuste de su módulo: mueve la ventana de aviso y con
    ella lo que entra en la cola. No cambia ningún dato del documento —el
    preaviso de 60 días lo dice el contrato y no se toca— sino **cuándo se
    empieza a ver**. Son dos cosas distintas que su documentación insiste en no
    confundir, y aquí salen separadas por eso.
    """
    fecha = fecha or date.today()
    p = (alarma or {}).get("principal") or {}
    vence = p.get("fecha_caducidad")
    preaviso = p.get("preaviso_dias")
    dias_vence = p.get("dias")
    dias_preaviso = p.get("dias_preaviso")
    limite = (vence - timedelta(days=int(preaviso))
              if vence and preaviso else None)

    cadena = (alarma or {}).get("referencia")
    historico = historico_de_cadena(contratos, cadena, fecha)

    # La comprobación que evita fijar un aviso que llega tarde.
    #
    # Los dos números se confunden con facilidad —lo hace cualquiera que los vea
    # por primera vez— y confundirlos tiene una consecuencia concreta: si la
    # antelación con la que quiero enterarme es MENOR que el preaviso que exige
    # el contrato, el sistema me avisaría después de la fecha en la que ya no
    # puedo hacer nada. Con un preaviso de 90 días y una antelación de 60, la
    # alerta llega treinta días tarde y todo parece correcto: hay aviso, hay
    # fecha, hay registro, y la prórroga ya se ha producido.
    #
    # Es el fallo silencioso de este dominio, así que se calcula y se dice.
    antelacion = (DIAS_ANTELACION_POR_DEFECTO if dias_antelacion is None
                  else int(dias_antelacion))
    llega_tarde = bool(preaviso) and antelacion < int(preaviso)
    fecha_aviso = (vence - timedelta(days=antelacion)) if vence else None

    return {
        "aplica": bool(p),
        "documento": p.get("documento") or (alarma or {}).get("etiqueta"),
        "estado": p.get("estado"),
        "motivo": MOTIVOS_VIGENCIA.get(p.get("motivo_vigencia"), ""),
        "fecha_consulta": fecha,
        # Las dos fechas, y las dos cuentas atrás. La de abajo es la que manda.
        "vence": vence,
        "dias_vence": dias_vence,
        "preaviso_dias": int(preaviso) if preaviso else None,
        "fecha_limite_aviso": limite,
        "dias_limite_aviso": dias_preaviso,
        "urgencia_vencimiento": nivel_urgencia(dias_vence, dias_antelacion),
        "urgencia_aviso": nivel_urgencia(dias_preaviso, dias_antelacion),
        "dias_antelacion": antelacion,
        # La fecha en la que el sistema avisaría con la antelación elegida, y si
        # eso llega o no a tiempo de lo que exige el contrato.
        "fecha_aviso": fecha_aviso,
        "llega_tarde": llega_tarde,
        "dias_tarde": (int(preaviso) - antelacion) if llega_tarde else 0,
        "critico_en": DIAS_LIMITE_CRITICO,
        "cadena": cadena,
        "historico": historico,
        # De quién es el estado que se está enseñando. Mientras no haya
        # exportación de IAlert, es del lector del evaluador y se dice.
        "fuente": ((alarma or {}).get("contexto") or {}).get(
            "fuente_estado", "la lectura del evaluador"),
    }


# ---------------------------------------------------------------------------
# Fijar el aviso: la decisión que deja esta herramienta
# ---------------------------------------------------------------------------
# Una pantalla donde se mueve un deslizador y no pasa nada es un juguete. La
# antelación con la que se quiere avisar **es una decisión**: la toma una
# persona, por un motivo, y dentro de seis meses alguien preguntará por qué se
# eligió ése y no otro.
#
# Así que se guarda donde se guardan las demás —el registro de actividad, con su
# autor, su hora y su justificación— y sigue la misma regla que el resto de la
# consola: **la justificación es obligatoria** y **sólo vuelve lo que alguien
# marque como criterio**. Un número sin por qué no se puede auditar ni
# reutilizar, y convertir en regla cada decisión de un martes cualquiera es
# exactamente lo que este sistema evita en todo lo demás.

DECISION_AVISO = "fijar_aviso"


def _patron_de_aviso(documento):
    """La forma de esta decisión, para poder reconocerla otra vez."""
    return {"campo": "vigencia_documental",
            "etiqueta": "Antelación del aviso",
            "valor_cliente": "aviso por fijar",
            "valor_orden": str(documento)}


def fijar_aviso(analisis, quien, dias_antelacion, justificacion,
                es_criterio=False, ruta=None):
    """
    Deja escrito con cuánta antelación hay que avisar de este documento.

    Devuelve el registro guardado. La fecha se **calcula**, no se teclea: es el
    vencimiento menos la antelación elegida, por el mismo motivo por el que la
    calcula el módulo de Martín y no su modelo — una resta de fechas no se le
    pide a nadie que pueda equivocarse.
    """
    vence = analisis.get("vence")
    fecha = (vence - timedelta(days=int(dias_antelacion))) if vence else None
    preaviso = analisis.get("preaviso_dias")
    tarde = bool(preaviso) and int(dias_antelacion) < int(preaviso)
    return MEM.registrar(
        _patron_de_aviso(analisis.get("documento")),
        decision=DECISION_AVISO,
        quien=quien,
        pedido=analisis.get("documento"),
        justificacion=justificacion,
        valor_decidido=fecha.strftime("%d/%m/%Y") if fecha else "sin fecha",
        evidencias=[f'Vence el {vence.strftime("%d/%m/%Y")}' if vence else
                    "El documento no declara vencimiento",
                    f'El contrato exige un preaviso de '
                    f'{analisis.get("preaviso_dias")} días'
                    if analisis.get("preaviso_dias") else
                    "El contrato no declara preaviso"],
        contexto={"herramienta": "diligencia",
                  "documento": analisis.get("documento"),
                  "cadena": analisis.get("cadena"),
                  "dias_antelacion": int(dias_antelacion),
                  "preaviso_contrato": int(preaviso) if preaviso else None,
                  # Si se fija un aviso que llega tarde, queda escrito que se
                  # fijó sabiéndolo. Es lo contrario de impedirlo: la decisión
                  # es de quien manda, pero no puede parecer después que nadie
                  # lo advirtió.
                  "llega_tarde": tarde,
                  "dias_tarde": (int(preaviso) - int(dias_antelacion))
                                if tarde else 0,
                  "tipo_documento": "contrato",
                  "tipo_incidencia": "vencimiento de documento"},
        es_criterio=es_criterio,
        fase="cerrada",
        ruta=ruta)


def aviso_fijado(documento, ruta=None):
    """El último aviso fijado para este documento, o None."""
    previos = [r for r in MEM.historial(ruta)
               if r.get("decision") == DECISION_AVISO
               and (r.get("contexto") or {}).get("documento") == documento]
    return previos[-1] if previos else None


# ---------------------------------------------------------------------------
# La tercera clase de alarma: entra un trabajo nuevo y puede que ya esté hecho
# ---------------------------------------------------------------------------
# Mismo diagnóstico que con la vigencia, y misma cura. `flujo.HERRAMIENTAS`
# declaraba desde agosto que la similitud atiende la clase `presupuesto_nuevo`,
# y la consola no la generaba nunca: el módulo de Álvaro salía como tarjeta
# apagada, no porque le faltara un cable sino porque **nadie le hacía su
# pregunta**. La de la alarma ya la contesta Juan, y «¿esto ya se resolvió?» la
# contesta la memoria de la consola. La suya es otra: *¿hemos fabricado antes
# algo parecido a lo que nos acaban de encargar?*, y llega cuando entra un
# presupuesto, antes de que exista ninguna incidencia.

def _ruta_historico():
    from pathlib import Path as _P
    return _P(__file__).resolve().parent / "datos" / "precedentes_historico.json"


def historico_de_precedentes(ruta=None):
    """
    El archivo de órdenes ya fabricadas, con su ficha ya leída.

    Se guardan las FICHAS, no los PDF. Es la misma disciplina que con el resto
    de documentación de cliente —los PDF no se versionan— y aquí además la ficha
    es justo lo que hace falta: parámetros técnicos y la razón social de la
    editorial, sin una sola persona. El esquema de Álvaro lo exige por escrito y
    el lector se cambió para cumplirlo, porque leyendo el texto aplastado el
    cliente arrastraba el nombre del contacto.
    """
    import json
    from pathlib import Path as _P
    ruta = _P(ruta) if ruta else _ruta_historico()
    if not ruta.is_file():
        return []
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def buscar_precedentes(doc, historico=None, esquema=None, excluir=None):
    """
    ¿Hemos fabricado antes algo parecido a esto? Devuelve el resultado listo
    para pintar, o None si el documento no sirve como consulta.

    `excluir` quita del archivo la propia orden del trabajo que se consulta: un
    presupuesto y su orden son el MISMO trabajo, y ofrecerse a sí mismo como
    precedente no es un resultado, es un espejo.
    """
    from modulos import lectura_of
    from nucleo import precedentes as PR

    texto = doc.get("texto") or ""
    cruda, forma = lectura_of.ficha_de(texto)
    if cruda is None:
        return {"aplica": False, "motivo": forma}

    esquema = esquema or PR.cargar_esquema()
    consulta, avisos = PR.normalizar_ficha(esquema, cruda)
    archivo = [h for h in (historico if historico is not None
                           else historico_de_precedentes())
               if h.get("id") != excluir]
    r = PR.buscar(esquema, consulta, archivo)

    # ¿Alguna de las candidatas es ESTE MISMO trabajo?
    #
    # Un presupuesto y la orden que salió de él comparten ISBN, y esa orden
    # aparecerá la primera porque coincide consigo misma. No se esconde —una
    # reimpresión también comparte ISBN con su original y ésa SÍ es el mejor
    # precedente que hay— se marca, y que lo lea quien mira. Esconderla sería
    # decidir por él cuál de los dos casos es.
    isbn = cruda.get("_isbn")
    for x in r["resultados"]:
        suyo = (x.get("ficha_cruda") or {}).get("_isbn") or \
               (x.get("ficha") or {}).get("_isbn")
        x["mismo_isbn"] = bool(isbn and suyo and isbn == suyo)

    # Los requisitos obligatorios que NO se han podido comprobar.
    #
    # Es lo más importante de esta pantalla y lo que menos se ve. Un valor que
    # no está en la lista cerrada del esquema se queda en null, y un null no
    # descarta: el candidato pasa ese filtro **sin haberse comprobado**. Con el
    # presupuesto del 42805 pasa con dos de los seis —«Sewn paperback» y
    # «Artboard 1s», que el esquema no conoce en inglés— así que el sistema
    # devuelve dos precedentes sin haber mirado ni la encuadernación ni el
    # material de la cubierta. Acertó, pero no lo comprobó, y esas dos cosas no
    # son la misma.
    sin_comprobar = [a for a in avisos if a["dura"]]
    return {
        "aplica": True,
        "forma": forma,
        "consulta": consulta,
        "avisos": avisos,
        "sin_comprobar": sin_comprobar,
        "duros": [p["etiqueta"] for p in PR.duros(esquema)],
        "duros_totales": len(PR.duros(esquema)),
        "duros_leidos": sum(1 for p in PR.duros(esquema)
                            if consulta.get(p["nombre"]) is not None),
        "motivos": PR.resumen_de_descartes(r["descartados"]),
        "fuente": "el esquema de Álvaro, ejecutado por el evaluador",
        **r,
    }


def alarmas_de_presupuesto(docs, historico=None):
    """
    Un trabajo que entra y que quizá ya se hizo. Devuelve la lista de alarmas de
    clase `presupuesto_nuevo`, una por presupuesto reconocido.
    """
    from modulos import lectura_of
    from pathlib import Path as _P

    # Un presupuesto que llega CON su orden de fabricación no es un trabajo
    # nuevo: es un pedido completo, y la pregunta de ese pedido es la de Juan
    # —¿cuadran sus documentos?—, no la de Álvaro.
    #
    # La de Álvaro llega antes: alguien ha pedido precio, todavía no hay orden, y
    # la pregunta es si esto ya se fabricó. Por eso la alarma sólo salta cuando
    # el presupuesto viene SOLO. Sin esta condición, los dos presupuestos de la
    # bandeja de ejemplo —que llegan con su orden y su pedido— levantaban cada
    # uno su alarma de precedentes en mitad del recorrido de Rubén.
    con_orden = set()
    for d in docs or []:
        if lectura_of.es_orden(d.get("texto") or ""):
            con_orden.add(_P(d["ruta"]).parent.name if d.get("ruta") else None)

    salida = []
    for d in docs or []:
        texto = d.get("texto") or ""
        if not lectura_of.es_presupuesto(texto):
            continue
        lote = _P(d["ruta"]).parent.name if d.get("ruta") else None
        if lote in con_orden:
            continue
        r = buscar_precedentes(d, historico)
        if not r.get("aplica"):
            continue

        # Un documento del que apenas se lee nada no sirve como consulta, y
        # dejarlo pasar sería peor que no atenderlo.
        #
        # El motivo es la regla del propio esquema llevada al extremo: un dato
        # ausente no descarta, así que una ficha casi vacía **no filtra nada** y
        # el sistema devolvería el archivo entero como «precedentes», con toda
        # la pinta de ser un resultado. Se exige haber leído al menos la mitad
        # de los requisitos obligatorios; por debajo de eso, no hay alarma.
        if r["duros_leidos"] * 2 < r["duros_totales"]:
            continue
        n = r["n_resultados"]
        disc = {
            "campo": "precedente_reutilizable",
            "etiqueta": "Trabajo parecido ya fabricado",
            # Que HAYA precedentes no es una incidencia grave: es una
            # oportunidad. La severidad baja a propósito — esto no para una
            # tirada, ahorra trabajo.
            "severidad_esperada": "menor",
            "n_precedentes": n,
            "mejor": (r["resultados"][0]["nombre"] if r["resultados"] else None),
            "puntuacion": (r["resultados"][0]["puntuacion"] if r["resultados"] else None),
            "sin_comprobar": len(r["sin_comprobar"]),
            "valor_cliente": (f"{n} orden(es) anterior(es) parecida(s)" if n
                              else "ninguna orden anterior compatible"),
            "valor_orden": d.get("nombre") or "presupuesto",
        }
        salida.append({
            "clase": "presupuesto_nuevo",
            "referencia": d.get("nombre"),
            "etiqueta": d.get("nombre") or "presupuesto",
            "documentos": [{"nombre": d.get("nombre"), "tipo": "presupuesto"}],
            "n": 1, "estado": "incidencia", "motivo": "",
            "discrepancias": [disc], "principal": disc,
            "id": f'{d.get("nombre")}·precedentes',
            "grupo": [d],
            "contexto": {"documento": d.get("nombre"),
                         "precedentes": n,
                         "fuente_ranking": r["fuente"]},
        })
    return salida


# ---------------------------------------------------------------------------
# Guardar un precedente, y poder abrir la orden
# ---------------------------------------------------------------------------
# Encontrar el precedente no es el final del trabajo: es el principio. Lo que
# hace el operario después es abrir esa orden, mirarla y decidir si la
# reaprovecha. Las dos cosas —verla y dejar constancia de que sirve— son las que
# convierten una lista de resultados en una herramienta.
#
# Y el guardado sigue la misma regla que el resto de la consola: **la
# justificación es obligatoria**. Dentro de seis meses, «la 42942 servía» sin un
# motivo al lado no le dice nada a nadie; con el motivo, es un criterio que se
# puede discutir.

DECISION_PRECEDENTE = "reutilizar_precedente"

# Dónde buscar los PDF de las órdenes, si están. No se versionan —son
# documentación de cliente— así que la carpeta puede estar vacía y eso no es un
# fallo: la ficha completa se enseña igual, porque está extraída y guardada.
CARPETA_OF = "demo/datos/of"


def ruta_de_orden(id_orden, carpeta=None):
    """El PDF de una orden, si quien monta la demo lo ha dejado a mano."""
    from pathlib import Path as _P
    import os
    base = _P(carpeta or os.environ.get("CARPETA_OF") or CARPETA_OF)
    if not base.is_dir():
        return None
    for patron in (f"of{id_orden}.pdf", f"OF{id_orden}.pdf", f"{id_orden}.pdf"):
        candidata = base / patron
        if candidata.is_file():
            return candidata
    return None


def _patron_de_precedente(documento, candidata):
    return {"campo": "precedente_reutilizable",
            "etiqueta": "Precedente reutilizado",
            "valor_cliente": str(documento),
            "valor_orden": str(candidata)}


def guardar_precedente(consulta_doc, candidata, quien, justificacion,
                       es_criterio=False, ruta=None):
    """
    Deja constancia de que esta orden sirve como precedente de este trabajo.

    Se guarda en el registro de actividad, con su autor, su hora y su motivo,
    igual que cualquier otra decisión de la consola. La puntuación viaja como
    evidencia, no como justificación: un número no explica por qué alguien
    decidió reaprovechar un trabajo.
    """
    punt = candidata.get("puntuacion")
    detalle = [d for d in (candidata.get("detalle") or []) if d.get("comparable")]
    return MEM.registrar(
        _patron_de_precedente(consulta_doc, candidata.get("nombre")),
        decision=DECISION_PRECEDENTE,
        quien=quien,
        pedido=str(consulta_doc),
        justificacion=justificacion,
        valor_decidido=candidata.get("nombre"),
        evidencias=([f'Cercanía {punt:.0%} sobre {len(detalle)} parámetros '
                     f'comparables'] if punt is not None else
                    ["Sin puntuación: no había parámetros comparables"])
                   + [f'{d["etiqueta"]}: {d["valor_consulta"]} contra '
                      f'{d["valor_candidata"]} ({d["cercania"]:.0%})'
                      for d in sorted(detalle, key=lambda d: d["cercania"])[:3]],
        contexto={"herramienta": "similitud",
                  "documento": str(consulta_doc),
                  "precedente": candidata.get("nombre"),
                  "puntuacion": punt,
                  "mismo_trabajo": bool(candidata.get("mismo_isbn")),
                  "tipo_documento": "orden de fabricación",
                  "tipo_incidencia": "precedente reutilizable"},
        es_criterio=es_criterio,
        fase="cerrada",
        ruta=ruta)


def precedente_guardado(documento, candidata, ruta=None):
    """Si ya se guardó este precedente para este trabajo, el registro."""
    previos = [r for r in MEM.historial(ruta)
               if r.get("decision") == DECISION_PRECEDENTE
               and (r.get("contexto") or {}).get("documento") == str(documento)
               and (r.get("contexto") or {}).get("precedente") == candidata]
    return previos[-1] if previos else None


def por_que_sin_analisis(doc):
    """
    Por qué este documento no ha producido ningún análisis, o None si no era
    candidato a producirlo.

    Existe porque el modo de fallo peor de esta pantalla no es equivocarse: es
    **callarse**. Con un presupuesto dentro y sin análisis disponible, la
    consola no decía ni el botón ni el motivo, y un sistema que no puede hacer
    algo y no lo cuenta es indistinguible de uno roto. Esa frase está escrita
    por todo el proyecto como para que la pantalla principal la incumpla.
    """
    from modulos import lectura_of
    from nucleo import precedentes as PR

    texto = (doc or {}).get("texto") or ""
    es_pres = lectura_of.es_presupuesto(texto)
    es_ord = lectura_of.es_orden(texto)
    if not (es_pres or es_ord):
        if not texto.strip():
            return ("El PDF no tiene texto reconocible: está escaneado y este "
                    "sistema no hace reconocimiento óptico.")
        return None                       # no era candidato, no hay nada que decir

    if es_ord:
        return ("Es una orden de fabricación, no un presupuesto. La búsqueda de "
                "precedentes se lanza cuando entra un trabajo NUEVO — un "
                "presupuesto sin orden todavía —, porque lo que se busca "
                "reaprovechar son precisamente las órdenes ya fabricadas.")

    archivo = historico_de_precedentes()
    if not archivo:
        return ("No hay archivo histórico cargado: sin órdenes anteriores "
                "indexadas no hay dónde buscar precedentes.")

    r = buscar_precedentes(doc)
    if not r.get("aplica"):
        return r.get("motivo") or "No se ha podido leer como consulta."
    if r["duros_leidos"] * 2 < r["duros_totales"]:
        return (f"Sólo se han podido leer {r['duros_leidos']} de los "
                f"{r['duros_totales']} requisitos obligatorios del esquema, y "
                f"con menos de la mitad la búsqueda no filtra: devolvería el "
                f"archivo entero con pinta de resultado. Hace falta un "
                f"presupuesto con más datos técnicos.")
    return None


def analisis_similitud(ruta_ejemplo=None):
    """
    Herramienta 3 — ¿hemos hecho antes algo parecido?

    Y aquí el sistema tiene que ser honesto: el histórico que hay cargado es el
    de otro cliente y otro dominio —intercambiadores de calor, no libros—, así
    que **no puede contestar la pregunta sobre este pedido**. Lo dice, y enseña
    cómo responde el módulo sobre su propio caso, que es lo que se puede
    sostener. Disfrazar la salida de un dominio como si fuera del otro sería
    exactamente el tipo de cosa que este proyecto existe para detectar.
    """
    import json
    from pathlib import Path

    from modulos import similitud

    ruta = Path(ruta_ejemplo or (flujo.__file__ and
                                 Path(__file__).resolve().parent / "datos" /
                                 "similitud" / "caso1_syn0047_acierto.json"))
    if not ruta.is_file():
        return {"aplica": False,
                "motivo": "No hay histórico de proyectos cargado."}
    datos, _ = similitud.interpretar(ruta.read_text(encoding="utf-8"))
    if not datos:
        return {"aplica": False, "motivo": "El histórico no se ha podido leer."}
    return {
        "aplica": False,
        "motivo": ("El histórico cargado es de otro dominio —equipos "
                   "industriales, no libros—, así que la herramienta **no puede "
                   "contestar sobre este pedido**. Lo que sí se puede enseñar es "
                   "cómo responde el módulo sobre su propio caso."),
        "ejemplo": {
            "consulta": datos.get("pedido_consultado"),
            "resultados": (datos.get("resultados") or [])[:3],
            "descartados": len(datos.get("descartados") or []),
        },
    }
