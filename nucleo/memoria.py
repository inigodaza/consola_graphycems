"""
Lo que el sistema recuerda de las decisiones ya tomadas.

Qué es «aprender», aquí
------------------------
No hay ningún modelo que se entrene. Lo que hay es **precedente**: cada vez que
alguien resuelve una incidencia, se guarda qué clase de incidencia era, qué se
decidió, quién lo decidió y cuándo. Cuando aparece otra de la misma clase, el
sistema la reconoce y ofrece lo que se hizo la vez anterior.

Esa distinción no es una modestia: es la diferencia entre algo que se puede
auditar y algo que no. Un precedente se puede abrir, leer y discutir —«esto lo
decidiste tú el martes, y así»— y una predicción de un modelo, no. En un sistema
cuyo argumento entero es que ninguna discrepancia se convierte en verdad sin
evidencia, meter una caja negra en el último paso sería contradecirse.

Qué se guarda y qué no
-----------------------
Se guarda la **clase** de la incidencia (qué campo, en qué dirección discrepaba)
y la decisión. No se guarda el documento ni su contenido: la memoria es un
registro de decisiones, no un archivo de documentación de cliente.

Dónde se guarda
----------------
En un JSON al lado de los datos de la demo. En un despliegue de verdad esto
sería la base de datos de la empresa o la propia ontología —que es donde Fabián
lo sitúa— y el fichero se sustituiría por una tabla sin tocar nada de lo demás:
todo lo que sabe el resto del sistema sobre la memoria son las cuatro funciones
de abajo.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from nucleo import almacen

RUTA = Path(__file__).resolve().parent.parent / "demo" / "datos" / "memoria.json"

# Cuántos precedentes hacen falta para que el sistema se atreva a sugerir.
#
# Uno basta para **enseñar** el precedente («esto ya pasó»), pero no para
# proponer aplicarlo sin más: una sola vez es una anécdota. A partir de dos, la
# sugerencia se ofrece como atajo — y aun así hay que pulsarla, porque quien
# responde de la decisión sigue siendo la persona.
MINIMO_PARA_SUGERIR = 2


def _ahora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _valor_plano(v):
    """Un valor tal como entra en la clave: 3.000, 3,000 y 3000 son el mismo."""
    txt = str(v if v is not None else "").strip()
    try:
        n = float(txt.replace(".", "").replace(",", "."))
        return f"{n:g}"
    except ValueError:
        return " ".join(txt.lower().split())


def clase_de(discrepancia, cliente=None):
    """
    La «forma» de una incidencia, que es lo que permite reconocerla otra vez.

    Dos incidencias son la misma si coinciden **cliente, campo y valores**:
    el mismo cliente, el mismo campo y la misma pareja cliente/orden.

    Antes la clave era sólo el campo y la dirección (la orden dice más, o
    menos), y eso hacía pasar por el mismo error cosas que no lo son. Que se
    tolerara 240 g frente a 250 no dice nada de 230 frente a 250, y lo que un
    cliente acepta no lo ha aceptado otro. Un precedente que se aplica donde no
    toca es peor que no tenerlo.

    `cliente` puede venir aparte (lo normal: sale del contexto del caso) o dentro
    de la propia discrepancia. Si no hay cliente en ningún sitio, la clave lo
    deja vacío y sólo casa con otra que tampoco lo tenga.
    """
    campo = discrepancia.get("campo")
    cli = " ".join(str(cliente or discrepancia.get("cliente") or "").split())
    return (f'{cli}|{campo}|{_valor_plano(discrepancia.get("valor_cliente"))}'
            f'|{_valor_plano(discrepancia.get("valor_orden"))}')


def cargar(ruta=None):
    ruta = Path(ruta or RUTA)
    remoto = almacen.leer_lista("memoria", ruta, RUTA)
    if remoto is not None:
        return remoto
    if not ruta.is_file():
        return []
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return datos if isinstance(datos, list) else []


def registrar(discrepancia, decision, quien, pedido, propuesta_por=None,
              justificacion=None, evidencias=None, contexto=None,
              autorizados=None, diagnostico=None, es_criterio=False,
              valor_decidido=None, fase="cerrada", ruta=None, fuente=None):
    """
    Anota una decisión resuelta. Devuelve lo guardado.

    `decision` es la acción del operario: «aceptar» el valor del cliente,
    «dar_por_buena» la orden, «corregir» poniendo otro valor, o «escalar».

    `fase` distingue una PROPUESTA de un CIERRE
    -------------------------------------------
    Las dos son acciones y las dos dejan rastro. Antes sólo se anotaba el
    cierre, y eso dejaba fuera del registro justo lo que más cuesta reconstruir
    a los seis meses: que alguien miró la incidencia, dijo qué haría y por qué,
    y no pudo cerrarla. Una propuesta que no se anota es trabajo que no consta.

    Una propuesta nunca es criterio: no ha cerrado nada. Por eso no entra en
    `precedentes()` aunque se marcara.

    `es_criterio` separa dos cosas que antes iban juntas
    ----------------------------------------------------
    **Todo lo que se cierra se anota.** Eso es el historial: qué pasó, quién lo
    resolvió y cuándo, y sirve para poder mirar atrás.

    **Sólo lo que alguien marca como criterio vuelve.** Eso es la memoria: lo
    que el sistema ofrecerá la próxima vez que aparezca una incidencia de la
    misma clase.

    Antes se guardaba todo como criterio, y eso convertía cada decisión de un
    martes cualquiera en una regla para el futuro sin que nadie lo hubiera
    querido. Una excepción —«esta vez lo dejamos pasar»— es justamente lo
    contrario de un criterio, y el sistema no puede confundirlas: si las
    confunde, la segunda vez recomienda hacer una excepción, que es un
    contrasentido.

    Quien decide cuál de las dos cosas es no es el sistema: es la persona que
    cierra, y se le pregunta.

    Lo que se guarda son las dos columnas del guion de Fabián, y las dos hacen
    falta por razones distintas:

    **Registro trazable** —patrón, evidencias, decisión, justificación, persona
    y versión— es lo que permite auditar la decisión después. Sin la
    justificación, dentro de seis meses hay un número y nadie sabe por qué.

    **Contexto de reutilización** —cliente, producto, tipo de incidencia,
    condiciones, roles— es lo que permite saber si el criterio *aplica* a un caso
    nuevo. Un precedente sin contexto es una regla disfrazada: se acabaría
    aplicando donde no toca, que es peor que no tenerlo.

    La versión no es decorativa: si mañana se decide otra cosa para el mismo
    patrón, el criterio anterior no se borra. Se versiona, y se puede ver que
    cambió y cuándo.
    """
    ruta = Path(ruta or RUTA)
    registros = cargar(ruta)
    clase = clase_de(discrepancia, (contexto or {}).get("cliente"))
    # La versión cuenta CRITERIOS de esta clase, no decisiones. Dos excepciones
    # seguidas no son «la versión 3 del criterio»: son dos veces que no hubo
    # criterio ninguno.
    version = sum(1 for r in registros
                  if r.get("clase") == clase and r.get("es_criterio")) + 1
    if fase != "cerrada":
        version = None          # una propuesta no versiona ningún criterio
    registro = {
        # --- Registro trazable
        "clase": clase,
        "campo": discrepancia.get("campo"),
        "etiqueta": discrepancia.get("etiqueta"),
        "pedido": pedido,
        "decision": decision,
        "justificacion": justificacion,
        "diagnostico": diagnostico,
        "valor_cliente": str(discrepancia.get("valor_cliente")),
        "valor_orden": str(discrepancia.get("valor_orden")),
        "evidencias": list(evidencias or []),
        "validada_por": quien,
        "propuesta_por": propuesta_por,
        "cuando": _ahora(),
        "fase": fase,
        "version": version,
        "valor_decidido": (None if valor_decidido is None
                           else str(valor_decidido)),
        # ¿Esto vuelve la próxima vez, o se queda como lo que pasó aquel día?
        # Una propuesta no vuelve nunca: todavía no ha decidido nada.
        "es_criterio": bool(es_criterio) and fase == "cerrada",
        # --- De dónde sale la decisión, cuando no sale de quien la registra.
        #
        # Quien cierra en la aplicación no siempre es quien sabe: en la 42653
        # cierra dir.jefe, pero lo que permite aceptar 250 g es que **Rubén**
        # confirmó que la sustitución estaba aprobada. Sin esto la consulta
        # posterior sólo podría decir «lo cerró dir.jefe», que es verdad y no
        # contesta a «¿por qué?».
        "fuente": _fuente_limpia(fuente),
        # --- Contexto de reutilización
        "contexto": dict(contexto or {}),
        "autorizados": list(autorizados or []),
    }
    registros.append(registro)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(registros, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    almacen.guardar_lista("memoria", ruta, RUTA, registros)
    return registro


def _fuente_limpia(fuente):
    """La fuente externa, sin campos vacíos; None si no dice quién."""
    if not fuente:
        return None
    f = {k: str(v).strip() for k, v in dict(fuente).items()
         if v is not None and str(v).strip()}
    return f if f.get("quien") else None


def decision_guardada(pedido, discrepancia, ruta=None):
    """
    La última decisión CERRADA sobre esta misma incidencia de este pedido.

    Es lo que permite no volver a preguntar lo que ya se contestó. Antes, que
    una alarma estuviera resuelta vivía sólo en la sesión del navegador: se
    reiniciaba la aplicación, se volvía a subir el mismo expediente y la alarma
    salía otra vez abierta, como si nadie la hubiera mirado. La decisión
    estaba guardada; lo que faltaba era leerla.

    Casa por pedido, campo y los dos valores. Si la orden cambia —otro gramaje—
    es otra incidencia y no se da por resuelta.
    """
    campo = discrepancia.get("campo")
    vc = _valor_plano(discrepancia.get("valor_cliente"))
    vo = _valor_plano(discrepancia.get("valor_orden"))
    hechas = [r for r in cargar(ruta)
              if r.get("fase", "cerrada") == "cerrada"
              and r.get("pedido") == pedido and r.get("campo") == campo
              and _valor_plano(r.get("valor_cliente")) == vc
              and _valor_plano(r.get("valor_orden")) == vo]
    return hechas[-1] if hechas else None


def tolerada_antes(discrepancia, cliente=None, excepto=None, ruta=None):
    """
    Las veces que esta MISMA incidencia —mismo cliente, campo y valores— se
    cerró ya como tolerable en otro pedido. La más reciente al final.

    Es el ejemplo 2 de Fabián «sin regla general»: enseñar que hubo un pedido
    anterior aprobado, pero pedir validación para el nuevo. Por eso cuentan las
    decisiones cerradas como «dar por buena» aunque no se marcaran como
    criterio: no se aplican solas, sólo cambian cómo se presenta el aviso. Sigue
    decidiendo una persona, ahora sabiendo que la otra vez no fue un problema.
    """
    clase = clase_de(discrepancia, cliente)
    return [r for r in cargar(ruta)
            if r.get("clase") == clase and r.get("decision") == "dar_por_buena"
            and r.get("fase", "cerrada") == "cerrada"
            and r.get("pedido") != excepto]


def precedentes(discrepancia, ruta=None, excepto=None, cliente=None):
    """
    Las veces que ya se resolvió una incidencia de esta misma clase.

    `excepto` saca de la lista el pedido que se está mirando. Sin eso, en cuanto
    se cierra una alarma su propio registro vuelve como «precedente» de sí misma
    — que es cierto y es inútil: un caso no se sienta precedente a sí mismo.

    Sólo cuentan los registros marcados como criterio. Una decisión cerrada como
    excepción está en el historial y **no** aquí: para eso se marcó como
    excepción.

    Y sólo los del mismo cliente, campo y valores (ver `clase_de`).
    """
    clase = clase_de(discrepancia, cliente)
    return [r for r in cargar(ruta)
            if r.get("clase") == clase and r.get("es_criterio")
            and r.get("pedido") != excepto]


def historial(ruta=None):
    """
    Todo lo que se ha cerrado, lo más reciente primero.

    Es la otra mitad de `precedentes()`: aquí está **lo que pasó** —excepciones
    incluidas— y allí está **lo que se aprendió**. Son dos preguntas distintas y
    por eso son dos listas distintas; si fueran la misma, una de las dos
    pantallas del cierre sobraría.
    """
    return list(reversed(cargar(ruta)))


def sugerencia(discrepancia, ruta=None, contexto=None, excepto=None):
    """
    Qué se hizo las otras veces, y si hay bastante acuerdo para ofrecerlo.

    Devuelve `None` cuando no hay precedentes. Cuando los hay pero no coinciden
    entre sí, se dicen los dos números y **no se sugiere nada**: que el sistema
    recuerde no le da derecho a resolver el desacuerdo entre dos decisiones
    humanas anteriores.

    Si se pasa el `contexto` del caso actual, los precedentes cuyas condiciones
    de aplicación no se cumplen **se descartan y se dice por qué**. Es la
    diferencia entre recordar y aplicar a ciegas.
    """
    todos = precedentes(discrepancia, ruta, excepto=excepto,
                        cliente=(contexto or {}).get("cliente"))
    previos, descartados = [], []
    for r in todos:
        vale, por_que = aplica_a(r, contexto) if contexto else (True, "")
        (previos if vale else descartados).append(
            r if vale else {**r, "descartado_porque": por_que})
    if not previos:
        if descartados:
            return {"casos": 0, "previos": [], "descartados": descartados,
                    "ofrecer": False,
                    "decision": None, "unanime": False, "reparto": {},
                    "ultimo": descartados[-1],
                    "motivo": ("Hay casos parecidos, pero sus condiciones de "
                               "aplicación no se cumplen aquí.")}
        return None
    cuenta = {}
    for r in previos:
        cuenta[r["decision"]] = cuenta.get(r["decision"], 0) + 1
    mayoritaria, n = max(cuenta.items(), key=lambda kv: kv[1])
    unanime = len(cuenta) == 1
    return {
        "casos": len(previos),
        # Cada vez que ya salió, en orden: pedido, fecha, quién, cómo y por
        # qué. Es lo que enseña el aviso «Este error ya ha salido N veces».
        "previos": previos,
        "descartados": descartados,
        "decision": mayoritaria,
        "unanime": unanime,
        "reparto": cuenta,
        "ultimo": previos[-1],
        "ofrecer": unanime and len(previos) >= MINIMO_PARA_SUGERIR,
        "motivo": ("Se ha resuelto igual todas las veces."
                   if unanime else
                   "Se ha resuelto de formas distintas: el sistema lo enseña "
                   "pero no elige por nadie."),
    }


def aplica_a(registro, contexto):
    """
    ¿Este criterio vale para el caso que hay delante?

    Un precedente sin condiciones de aplicación es una regla disfrazada: se
    acabaría aplicando donde no toca. Aquí se comprueban las que el registro
    declaró — hoy el cliente y el tipo de documento — y **la ausencia de
    condición no bloquea**: un criterio que no declaró cliente vale para
    cualquiera, porque así se guardó.
    """
    guardado = registro.get("contexto") or {}
    for clave in ("cliente", "tipo_documento"):
        esperado, actual = guardado.get(clave), (contexto or {}).get(clave)
        if esperado and actual and esperado != actual:
            return False, (f"el criterio se guardó para {clave} «{esperado}» y "
                           f"este caso es «{actual}»")
    return True, "las condiciones con las que se guardó se cumplen"


def resumen(ruta=None):
    """Para el panel de memoria: cuánto sabe el sistema y de qué."""
    registros = cargar(ruta)
    cerradas = [r for r in registros if r.get("fase", "cerrada") == "cerrada"]
    propuestas = [r for r in registros if r.get("fase") == "propuesta"]
    criterios = [r for r in registros if r.get("es_criterio")]
    clases = {}
    for r in criterios:
        clases.setdefault(r["clase"], []).append(r)
    return {
        "acciones": len(registros),
        "decisiones": len(cerradas),
        "propuestas": len(propuestas),
        "criterios": len(criterios),
        "excepciones": len(cerradas) - len(criterios),
        "clases": len(clases),
        "ultimas": list(reversed(registros[-5:])),
        "ultimos_criterios": list(reversed(criterios[-5:])),
        "por_clase": {k: len(v) for k, v in clases.items()},
    }


def olvidar(ruta=None):
    """
    Vacía la memoria. Existe para poder repetir la demostración limpia.

    **Deja el fichero, vacío, en vez de borrarlo.** Parece un detalle y no lo
    es: este proyecto se sube a GitHub arrastrando la carpeta, y arrastrar
    añade y actualiza ficheros pero **no borra los que faltan**. Con `unlink()`,
    un `memoria.json` con las decisiones de un ensayo anterior se quedaba vivo
    en el repositorio para siempre y reaparecía en el despliegue por mucho que
    aquí no estuviera. Un fichero con `[]` sí lo pisa.
    """
    ruta = Path(ruta or RUTA)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("[]\n", encoding="utf-8")
    almacen.guardar_lista("memoria", ruta, RUTA, [])
