# Módulo de planificación: calcula CUÁNDO hay que empezar cada pedido para
# llegar a la fecha de envío.
#
# Cómo funciona (en sencillo): se cuenta hacia ATRÁS desde la fecha de envío,
# solo con días laborables:
#   1. Se retrocede el margen de seguridad -> último día de producción.
#   2. Desde ahí se retroceden los días de producción (cantidad / capacidad
#      diaria, redondeado hacia arriba) -> primer día de producción.
#   3. Se retrocede la preparación -> día en que hay que EMPEZAR.
#
# Hay UNA SOLA línea de producción compartida: los pedidos no pueden
# producirse a la vez. Por eso planificar_todos() los coloca uno detrás de
# otro, empezando por el que se envía más tarde y yendo hacia atrás: cada
# pedido debe terminar antes de que empiece el siguiente. Así se ve si
# realmente caben todos.
#
# Las fechas entran y salen como texto "AAAA-MM-DD" (igual que en la base de
# datos). Nada se guarda: se recalcula cada vez, así si cambias la capacidad
# en configuracion.toml todas las fechas se actualizan solas.
import math
from datetime import date

from .calendario_laboral import (
    avanzar_dias_laborables,
    contar_dias_laborables,
    retroceder_dias_laborables,
)
from .configuracion import cargar_configuracion


def calcular_dias_produccion(cantidad: int, capacidad_diaria: int) -> int:
    """Días laborables necesarios para producir la cantidad (redondeo hacia arriba).

    Ejemplo: con 5.000 al día, 500 libros -> 1 día; 5.001 -> 2 días.
    """
    return math.ceil(cantidad / capacidad_diaria)


def planificar_pedido(
    pedido: dict,
    configuracion: dict = None,
    inicio_siguiente: str = None,
    hoy: date = None,
) -> dict:
    """Calcula las fechas de UN pedido.

    - pedido: diccionario con cantidad, fecha_entrada y fecha_envio.
    - configuracion: lo que devuelve cargar_configuracion() (si no se da, se
      lee configuracion.toml).
    - inicio_siguiente: fecha de inicio ("AAAA-MM-DD") del pedido que
      producimos justo DESPUÉS en la línea. Este pedido tiene que terminar
      antes de ese día. Si no hay pedido siguiente, se deja en None.
    - hoy: fecha de hoy. Si se indica, un pedido que todavía NO ha empezado
      no puede empezar antes de hoy (no se puede producir en el pasado). Los
      pedidos ya marcados como "en_produccion" no se ven afectados, porque
      ya empezaron. Si no se indica, solo se tiene en cuenta la fecha de
      entrada del pedido.

    Devuelve un diccionario con:
      - fecha_inicio_preparacion: el día en que hay que EMPEZAR (la fecha
        clave de la demo).
      - fecha_inicio_produccion y fecha_fin_produccion.
      - dias_produccion: días laborables de producción.
      - viable: False si habría que haber empezado antes de que entrase el
        pedido (no se llega a tiempo).
      - dias_de_retraso: cuántos días laborables faltan para que sea viable
        (0 si lo es).
    """
    configuracion = configuracion or cargar_configuracion()
    calendario = configuracion["calendario"]
    produccion = configuracion["produccion"]

    fecha_entrada = date.fromisoformat(pedido["fecha_entrada"])
    fecha_envio = date.fromisoformat(pedido["fecha_envio"])
    dias_produccion = calcular_dias_produccion(pedido["cantidad"], produccion["capacidad_diaria"])

    # Último día de producción: el envío menos el margen de seguridad...
    fin_produccion = retroceder_dias_laborables(fecha_envio, produccion["margen_seguridad"], calendario)
    # ...y, si hay un pedido detrás, también tiene que acabar el día laborable
    # anterior a que empiece su preparación (se coge la fecha más temprana).
    if inicio_siguiente:
        limite_por_el_siguiente = retroceder_dias_laborables(
            date.fromisoformat(inicio_siguiente), 1, calendario
        )
        fin_produccion = min(fin_produccion, limite_por_el_siguiente)

    # El primer día de producción cuenta como uno de los días de producción,
    # por eso se retrocede "dias_produccion - 1".
    inicio_produccion = retroceder_dias_laborables(fin_produccion, dias_produccion - 1, calendario)
    inicio_preparacion = retroceder_dias_laborables(
        inicio_produccion, produccion["dias_preparacion"], calendario
    )

    # ¿Se puede empezar de verdad ese día? Solo si el pedido ya había entrado:
    # el primer día posible es el primer día laborable desde la entrada.
    primer_dia_posible = avanzar_dias_laborables(fecha_entrada, 0, calendario)
    # Si el pedido aún no ha empezado, tampoco se puede empezar antes de hoy.
    if hoy is not None and pedido.get("estado") != "en_produccion":
        primer_dia_posible = max(primer_dia_posible, avanzar_dias_laborables(hoy, 0, calendario))
    viable = inicio_preparacion >= primer_dia_posible
    dias_de_retraso = 0 if viable else contar_dias_laborables(inicio_preparacion, primer_dia_posible, calendario)

    return {
        "fecha_inicio_preparacion": inicio_preparacion.isoformat(),
        "fecha_inicio_produccion": inicio_produccion.isoformat(),
        "fecha_fin_produccion": fin_produccion.isoformat(),
        "dias_produccion": dias_produccion,
        "viable": viable,
        "dias_de_retraso": dias_de_retraso,
    }


def clave_cola(pedido: dict) -> tuple:
    """Clave para ordenar la cola de una línea (de primero a último).

    Primero lo que ya está en producción (físicamente va el primero), luego
    los pedidos con orden manual (por su número) y después el resto por
    fecha de envío (el que antes se envía, antes).
    """
    orden = pedido.get("orden")
    return (
        pedido.get("estado") != "en_produccion",
        orden is None,
        orden if orden is not None else 0,
        pedido["fecha_envio"],
        pedido["id"],
    )


def planificar_todos(pedidos: list, configuracion: dict = None, hoy: date = None) -> dict:
    """Planifica varios pedidos sobre la misma línea de producción.

    - pedidos: lista de pedidos (como los devuelve base_datos.listar_pedidos;
      cada uno necesita "id"). Los de estado "terminado" se ignoran, porque
      ya no ocupan la línea.
    - hoy: fecha de hoy (opcional), ver planificar_pedido.

    Devuelve un diccionario {id_del_pedido: resultado de planificar_pedido}.

    Orden: se colocan de atrás hacia delante, empezando por el que se envía
    más tarde. Cada pedido debe acabar antes de que empiece el siguiente.
    Si la línea va justa, los primeros pedidos quedan como "no viables".
    """
    configuracion = configuracion or cargar_configuracion()

    activos = [pedido for pedido in pedidos if pedido.get("estado") != "terminado"]
    # De la cola al revés: el último de la cola se coloca primero. Sin orden
    # manual, la cola va por fecha de envío (y a igual fecha, por id).
    activos.sort(key=clave_cola, reverse=True)

    resultados = {}
    inicio_siguiente = None
    for pedido in activos:
        plan = planificar_pedido(pedido, configuracion, inicio_siguiente, hoy)
        resultados[pedido["id"]] = plan
        # El pedido que se coloque ahora, justo antes, debe acabar antes de
        # que empiece la preparación de este.
        inicio_siguiente = plan["fecha_inicio_preparacion"]
    return resultados
