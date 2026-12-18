"""
La planificación de Martín (IAlert Producción) sobre los pedidos que entran en
la consola.

Qué pone cada uno
------------------
El **cálculo es de Martín** y no se toca: la cuenta atrás en días laborables,
el reparto de los pedidos entre las máquinas de la planta (cada una con su
cola, su capacidad y su preparación) y los estados (`a_tiempo`, `en_riesgo`,
`empezar_ya`, `no_llega`, `retrasado`) salen de
`produccion.avisos.evaluar_pedidos`. Aquí no
hay ni una comparación de fechas propia — si apareciera, la integración estaría
mal hecha, igual que con su módulo de vigencia.

Lo que pone la consola es la **lectura**, que es lo que su guía deja al
anfitrión («la extracción está desacoplada: recibe texto, venga de donde
venga»). Los pedidos ya están leídos cuando llegan aquí: el cliente, la
cantidad que pide el cliente y la que manda la orden salen del contraste del
módulo de Juan; la fecha de envío, del pedido de cliente. Así la planificación
funciona sin clave de IA y sin volver a leer nada.

Por qué hay dos escenarios
---------------------------
Cuando el pedido de cliente y la orden no coinciden en la cantidad, la
planificación no puede elegir por nadie qué se va a fabricar. Enseña las dos:
lo que supone para la planta fabricar lo que pide el cliente y lo que supone
fabricar lo que manda la orden. Es el caso C de Fabián en pequeño —una
diferencia y la planificación vistas juntas— y la decisión sigue siendo de quien
cierra la incidencia. En cuanto alguien la cierra, se planifica con la cantidad
decidida y nada más.

Nada se guarda solo
--------------------
`guardar()` mete el pedido en la base de datos de Martín, y sólo cuando lo pide
una persona desde la consola. Es su regla («el usuario siempre revisa antes de
guardar») y la de todo el sistema.
"""

import os
import re
from datetime import date

# Dónde vive la base de datos de la planificación dentro del repositorio.
CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "datos", "produccion")
RUTA_BD = os.path.join(CARPETA, "produccion.db")
CARPETA_PDFS = os.path.join(CARPETA, "pedidos")

# Cómo vienen escritas las fechas en los documentos reales y en los de ejemplo.
_MESES = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"])}
_MESES.update({m: i + 1 for i, m in enumerate(
    ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
     "agosto", "septiembre", "octubre", "noviembre", "diciembre"])})
_FECHA_NUM = r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})"
_FECHA_LARGA = (r"(\d{1,2})(?:st|nd|rd|th)?\s+(?:de\s+)?([a-záéíóú]+)\s+(?:de\s+)?"
                r"(\d{4})")

# La fecha de envío en el pedido de cliente. Inglés y castellano, porque los
# pedidos de las editoriales llegan en los dos. «Stock date … by 10th August
# 2026» es como la escribe Libros Galera en el pedido real del 42805.
_ETIQUETAS_ENVIO_CLIENTE = [
    r"delivery\s+date", r"stock\s+date[^\n]*?\bby", r"deliver[^\n]*?\bby",
    r"fecha\s+de\s+(?:entrega|env[ií]o)",
]
_PATRON_TITULO = r"^\s*title\s*:\s*(.+)$"
_PATRON_CLIENTE = r"^\s*cliente\s*:\s*(.+)$"


def disponible():
    """Si el paquete de Martín está en el repositorio y se puede importar."""
    try:
        import produccion  # noqa: F401
        from produccion import avisos  # noqa: F401
        return True
    except Exception:       # noqa: BLE001 — falta la carpeta o Python < 3.11
        return False


# ---------------------------------------------------------------------------
# Lectura: lo que la consola ya sabe de cada pedido
# ---------------------------------------------------------------------------

def _textos(resultado, tipo):
    """Los textos de los documentos de un tipo dentro del pedido."""
    tipos = {d.get("nombre"): d.get("tipo")
             for d in resultado.get("documentos") or []}
    return [d.get("texto") or "" for d in resultado.get("grupo") or []
            if tipos.get(d.get("nombre")) == tipo]


def _primera(patron, textos):
    for t in textos:
        m = re.search(patron, t, re.IGNORECASE | re.MULTILINE)
        if m:
            return m
    return None


def _a_fecha(texto):
    """La primera fecha de un trozo de texto, en número o con letra."""
    if not texto:
        return None
    candidatos = []
    m = re.search(_FECHA_NUM, texto)
    if m:
        d, mes, a = (int(x) for x in m.groups())
        candidatos.append((m.start(), d, mes, a + 2000 if a < 100 else a))
    m = re.search(_FECHA_LARGA, texto, re.IGNORECASE)
    if m and m.group(2).lower() in _MESES:
        candidatos.append((m.start(), int(m.group(1)),
                           _MESES[m.group(2).lower()], int(m.group(3))))
    for _, d, mes, a in sorted(candidatos):
        try:
            return date(a, mes, d)
        except ValueError:
            continue
    return None


def _columna(texto, etiqueta):
    """
    El valor que va debajo de una etiqueta en una tabla de columnas.

    Las órdenes de fabricación reales ponen las etiquetas en una línea
    («Fecha Salida:   Fecha Entrega:») y los valores en la de abajo, alineados.
    Se busca el valor que empieza en la columna de la etiqueta y termina donde
    empieza la etiqueta siguiente.
    """
    lineas = (texto or "").splitlines()
    for i, linea in enumerate(lineas):
        m = re.search(re.escape(etiqueta) + r"\s*:", linea, re.IGNORECASE)
        if not m:
            continue
        col = m.start()
        siguientes = [x.start() for x in re.finditer(r"\S[^:]{0,25}:", linea)
                      if x.start() > col]
        fin = min(siguientes) if siguientes else None
        # «Cliente: Editorial Ficticia» — el valor en la misma línea.
        en_linea = linea[m.end():fin].strip()
        if en_linea:
            return en_linea
        for valor in lineas[i + 1:i + 4]:
            if not valor.strip():
                continue
            trozo = valor[max(col - 2, 0):fin].strip()
            if trozo:
                return trozo
            break
    return None


def fecha_de_envio(resultado):
    """
    Cuándo tiene que salir el pedido, y de dónde se ha sacado.

    Primero la orden de fabricación («Fecha Salida»), porque es el día en que
    el pedido sale de la planta, que es lo que planifica el módulo de Martín.
    Si la orden no la trae, la fecha que pide el cliente en su pedido.
    Devuelve (fecha, fuente) o (None, None).
    """
    for t in _textos(resultado, "orden"):
        f = _a_fecha(_columna(t, "Fecha Salida"))
        if f:
            return f, "orden de fabricación · Fecha Salida"
    for t in _textos(resultado, "pedido_cliente"):
        for etiqueta in _ETIQUETAS_ENVIO_CLIENTE:
            m = re.search(etiqueta + r"\s*[:\-]?\s*([^\n]{0,40})", t, re.IGNORECASE)
            f = _a_fecha(m.group(1)) if m else None
            if f:
                return f, "pedido de cliente"
    return None, None


def fecha_de_llegada(resultado):
    """
    El día en que el pedido estaba completo: la fecha del último de sus
    documentos (la carta del cliente, el presupuesto, la orden). None si
    ninguno trae fecha en la cabecera.
    """
    fechas = []
    for t in _textos(resultado, "orden"):
        f = _a_fecha(_columna(t, "Fecha"))
        if f:
            fechas.append(f)
    for tipo in ("pedido_cliente", "presupuesto"):
        for t in _textos(resultado, tipo):
            f = _a_fecha("\n".join(t.splitlines()[:6]))
            if f:
                fechas.append(f)
    return max(fechas) if fechas else None


def cantidad_decidida(etiqueta, historial):
    """
    La cantidad que ha quedado decidida para este pedido, si alguien ha cerrado
    ya su incidencia de cantidad. None si sigue abierta o no la hubo.
    """
    for h in historial or []:              # lo más reciente primero
        if h.get("campo") != "cantidad" or h.get("fase") != "cerrada":
            continue
        if str(h.get("pedido")) not in (etiqueta, etiqueta.replace("O.F. ", "")):
            continue
        # `valor_decidido` lo deja la propia consola al cerrar; los otros dos
        # son por si viene de un registro anterior a ese campo.
        valor = h.get("valor_decidido")
        if valor in (None, "", "None"):
            valor = {"aceptar": h.get("valor_cliente"),
                     "dar_por_buena": h.get("valor_orden")}.get(h.get("decision"))
        return _entero(valor)
    return None


def _entero(valor):
    """3000, «3000», «3000.0», «3.000» o «30,000» → entero. None si no lo es."""
    t = str(valor).strip()
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", t):    # separador de miles
        t = t.replace(".", "").replace(",", "")
    try:
        return int(float(t))
    except (TypeError, ValueError):
        pass
    try:
        return int(t.replace(".", "").replace(",", ""))
    except (TypeError, ValueError):
        return None


def pedido_de(resultado, historial=None):
    """
    Lo que la planificación necesita de un pedido de la consola, o el motivo
    por el que no se puede planificar. Nunca inventa un dato que falte.
    """
    ctx = resultado.get("contexto") or {}
    cli = (ctx.get("cliente") or {}).get("cantidad")
    orden = (ctx.get("orden") or {}).get("cantidad")
    etiqueta = resultado.get("etiqueta") or resultado.get("referencia") or "pedido"
    titulo = _primera(_PATRON_TITULO, _textos(resultado, "pedido_cliente")
                      + _textos(resultado, "presupuesto"))
    titulo = (titulo.group(1).strip() if titulo else
              next((v for v in (_columna(t, "Titulo")
                                for t in _textos(resultado, "orden")) if v), None))
    cliente = _primera(_PATRON_CLIENTE, _textos(resultado, "orden"))
    cliente = (next((v for v in (_columna(t, "Cliente")
                                 for t in _textos(resultado, "orden")) if v), None)
               or (cliente.group(1).strip() if cliente else None))
    envio, fuente = fecha_de_envio(resultado)
    llegada = fecha_de_llegada(resultado)

    # El día desde el que se cuenta. Normalmente hoy. Pero un pedido que ya
    # tendría que haber salido —el 42805 salió el 30/07/2026— contado desde
    # hoy sale siempre «retrasado», y eso no enseña nada: se planifica en el
    # día en que llegó su último documento, que es el momento que reproduce la
    # demo. Se dice en pantalla, para que nadie lo tome por la fecha real.
    hoy = date.today()
    if envio and envio < hoy and llegada and llegada <= envio:
        fecha_plan, razon = llegada, (
            f"el pedido ya tendría que haber salido, así que se planifica el "
            f"día en que llegó su último documento "
            f"({llegada.strftime('%d/%m/%Y')})")
    else:
        fecha_plan, razon = hoy, None

    p = {
        "etiqueta": etiqueta,
        "referencia": f"{etiqueta} · {titulo}" if titulo else etiqueta,
        "cliente": cliente or "Cliente sin leer",
        "fecha_envio": envio,
        "fuente_envio": fuente,
        "fecha_llegada": llegada,
        "fecha_plan": fecha_plan,
        "razon_fecha": razon,
        "cantidad_cliente": cli,
        "cantidad_orden": orden,
        "cantidad_decidida": cantidad_decidida(etiqueta, historial),
        "motivo": None,
    }
    if envio is None:
        p["motivo"] = ("ni la orden ni el pedido de cliente traen una fecha de "
                       "salida o de entrega que se pueda leer, y sin ella no hay "
                       "cuenta atrás que hacer")
    elif not (cli or orden or p["cantidad_decidida"]):
        p["motivo"] = "no se ha leído la cantidad ni en el pedido ni en la orden"
    return p


def escenarios(p):
    """
    Qué cantidades hay que planificar. Una si no hay duda; dos —la del cliente y
    la de la orden— si no coinciden y nadie ha decidido todavía.
    """
    if p["cantidad_decidida"]:
        return [("decidida", "la cantidad decidida", p["cantidad_decidida"])]
    cli, orden = p["cantidad_cliente"], p["cantidad_orden"]
    if cli and orden and cli != orden:
        return [("cliente", "lo que pide el cliente", cli),
                ("orden", "lo que manda la orden", orden)]
    q = cli or orden
    return [("pedido", "la cantidad del pedido", q)] if q else []


# ---------------------------------------------------------------------------
# Cálculo: el de Martín, sobre sus máquinas
# ---------------------------------------------------------------------------

def configuracion_actual(ruta_bd=RUTA_BD, base=None):
    """
    La configuración con la que calcula la pantalla de Martín: la de
    `configuracion.toml` y, encima, las máquinas guardadas en su base de datos.

    Su pantalla hace exactamente esto al arrancar (`pantalla.mostrar`): el
    `.toml` sólo siembra las máquinas la primera vez y después se editan desde
    la pestaña «Máquinas». Si la consola calculara con el `.toml`, en cuanto
    alguien cambiara una capacidad la tarjeta de Vigencia y la pantalla de
    Martín darían fechas distintas para el mismo pedido.
    """
    from produccion import base_datos
    from produccion.configuracion import cargar_configuracion
    from produccion.maquinas import normalizar_maquinas
    cfg = base or cargar_configuracion()
    return {**cfg, "maquinas": base_datos.listar_maquinas(
        ruta_bd, normalizar_maquinas(cfg))}


def _id_provisional(pedidos):
    """
    El id con el que se planifica el pedido antes de guardarlo: el que le dará
    SQLite al guardarlo (el siguiente al más alto).

    Martín desempata por id —a igual fecha de envío va antes el más antiguo— y
    con ese orden reparte las máquinas. Con un id inventado (antes era −1) el
    pedido se colocaba por delante de los que ya estaban y, una vez guardado,
    pasaba detrás: la consola anunciaba una fecha y la lista de Martín daba
    otra. (Puede no coincidir si se borró el último pedido, porque SQLite no
    reutiliza ids; da igual: sigue siendo el mayor.)
    """
    return max((x["id"] for x in pedidos), default=0) + 1


def guardado(p, ruta_bd=RUTA_BD):
    """El pedido tal y como está ya en la planificación, o None."""
    from produccion import base_datos
    for x in base_datos.listar_pedidos(ruta_bd):
        if x["referencia"].split(" · ")[0] == p["etiqueta"]:
            return x
    return None


def planificar(p, hoy=None, ruta_bd=RUTA_BD, configuracion=None):
    """
    Cada escenario del pedido, planificado con el cálculo de Martín junto a lo
    que ya está en la planta. Devuelve una lista de escenarios, cada uno con:

    - `evaluacion`: la de Martín para este pedido (fechas, estado y máquina).
    - `maquina` y `dias_maquina`: dónde lo pone su reparto y cuántos días de
      producción son con la capacidad de esa máquina.
    - `empujados`: los pedidos que ya estaban y cambian de estado por meterlo
      (un pedido nuevo no sólo tiene fecha propia, también empuja a los demás).
    - `movidos`: los que ya estaban y su reparto pasa a otra máquina.
    """
    from produccion import base_datos
    from produccion.avisos import evaluar_pedidos
    from produccion.maquinas import normalizar_maquinas
    from produccion.planificacion import calcular_dias_produccion

    if p.get("motivo"):
        return []
    hoy = hoy or p.get("fecha_plan") or date.today()
    cfg = configuracion or configuracion_actual(ruta_bd)
    # Con lo que una máquina no define (capacidad, preparación) completado
    # desde [produccion], como hace Martín al repartir.
    maquinas = {m["nombre"]: m for m in normalizar_maquinas(cfg)}
    ya = guardado(p, ruta_bd)
    todos = base_datos.listar_pedidos(ruta_bd)
    linea = [x for x in todos if not ya or x["id"] != ya["id"]]
    antes = {e["id"]: e for e in evaluar_pedidos(linea, cfg, hoy)}
    id_nuevo = ya["id"] if ya else _id_provisional(todos)

    salida = []
    for clave, nombre, cantidad in escenarios(p):
        nuevo = {"id": id_nuevo, "cliente": p["cliente"],
                 "referencia": p["referencia"], "cantidad": int(cantidad),
                 "fecha_entrada": _entrada(p, hoy),
                 "fecha_envio": p["fecha_envio"].isoformat(),
                 "estado": (ya or {}).get("estado", "pendiente"),
                 "orden": (ya or {}).get("orden"),
                 "maquina": (ya or {}).get("maquina")}
        despues = evaluar_pedidos(linea + [nuevo], cfg, hoy)
        propio = next((e for e in despues if e["id"] == id_nuevo), None)
        empujados = [
            {"referencia": e["referencia"], "antes": antes[e["id"]]["etiqueta"],
             "despues": e["etiqueta"], "mensaje": e["mensaje"]}
            for e in despues
            if e["id"] in antes and e["estado"] != antes[e["id"]]["estado"]]
        movidos = [
            {"referencia": e["referencia"], "antes": antes[e["id"]]["maquina"],
             "despues": e["maquina"]}
            for e in despues
            if e["id"] in antes and e["maquina"] != antes[e["id"]]["maquina"]]
        maquina = (propio or {}).get("maquina")
        dias = (calcular_dias_produccion(int(cantidad),
                                         maquinas[maquina]["capacidad_diaria"])
                if maquina in maquinas else None)
        salida.append({"clave": clave, "nombre": nombre,
                       "cantidad": int(cantidad), "evaluacion": propio,
                       "maquina": maquina, "dias_maquina": dias,
                       "empujados": empujados, "movidos": movidos})
    return salida


def guardar(p, cantidad, hoy=None, ruta_bd=RUTA_BD):
    """Mete el pedido en la planificación de Martín. Sólo a petición de alguien."""
    from produccion import base_datos
    hoy = hoy or p.get("fecha_plan") or date.today()
    if guardado(p, ruta_bd):
        return None
    return base_datos.guardar_pedido({
        "cliente": p["cliente"],
        "referencia": p["referencia"],
        "cantidad": int(cantidad),
        "fecha_entrada": _entrada(p, hoy),
        "fecha_envio": p["fecha_envio"].isoformat(),
    }, ruta_bd)


def _entrada(p, hoy):
    """
    La fecha de entrada para Martín: la de llegada del pedido si se ha leído,
    y si no, el día en que se planifica. Nunca posterior al envío, que su
    módulo rechazaría.
    """
    f = min(p.get("fecha_llegada") or hoy, hoy)
    return min(f, p["fecha_envio"]).isoformat()


def miles(n):
    return f"{int(n):,}".replace(",", ".")


def frase(esc):
    """
    «3.000 uds → Empieza el 20/11/2026 (A tiempo) · HP Indigo 7900», con las
    palabras de Martín y la máquina que le asigna su reparto.
    """
    e = esc["evaluacion"] or {}
    maquina = esc.get("maquina") or e.get("maquina")
    return (f'{miles(esc["cantidad"])} uds → '
            f'{str(e.get("mensaje", "sin plan")).rstrip(".")} '
            f'({e.get("etiqueta", "—")})'
            + (f' · {maquina}' if maquina else ""))
