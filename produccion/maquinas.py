# Reparto de pedidos entre máquinas y orden de las colas.
#
# Cada máquina tiene su propia cola de pedidos. La prioridad (el número que
# se ve a la izquierda de cada pedido) es global: la cola de cada máquina es
# simplemente "sus pedidos, por prioridad".
#
# Reparto automático (si el operario no ha fijado la máquina): se recorren
# los pedidos por prioridad y cada uno va a la máquina donde TERMINARÍA antes.
# Es un reparto voraz sencillo que mantiene todas las máquinas ocupadas; si
# más adelante se quiere un algoritmo de optimización de verdad, el único
# punto a sustituir es asignar_maquinas().
#
# Lo que el operario fija a mano (campo "maquina" y "orden" de cada pedido)
# siempre manda sobre el reparto automático.
import math
from datetime import date

from .configuracion import MAQUINAS_POR_DEFECTO
from .planificacion import clave_cola, planificar_todos


def listar_maquinas(configuracion: dict) -> list:
    """Lista de máquinas ({"nombre", ...}) de la configuración."""
    return configuracion.get("maquinas") or MAQUINAS_POR_DEFECTO


def normalizar_maquinas(configuracion: dict) -> list:
    """Máquinas con todos sus campos rellenos: lo que una máquina no define
    (capacidad, preparación) lo toma de [produccion]."""
    produccion = configuracion["produccion"]
    return [
        {
            **maquina,
            "tipo": maquina.get("tipo", ""),
            "capacidad_diaria": maquina.get("capacidad_diaria") or produccion["capacidad_diaria"],
            "dias_preparacion": maquina.get("dias_preparacion", produccion["dias_preparacion"]),
            "activa": maquina.get("activa", True),
        }
        for maquina in listar_maquinas(configuracion)
    ]


def nombres_maquinas(configuracion: dict) -> list:
    return [maquina["nombre"] for maquina in listar_maquinas(configuracion)]


def asignar_maquinas(pedidos: list, configuracion: dict) -> dict:
    """Devuelve {id_pedido: nombre_de_maquina} para los pedidos no terminados."""
    maquinas = {maquina["nombre"]: maquina for maquina in normalizar_maquinas(configuracion)}
    # Solo las máquinas en servicio reciben pedidos automáticamente (si todas
    # están paradas, se usan todas para no dejar los pedidos sin sitio).
    nombres = [n for n, m in maquinas.items() if m["activa"]] or list(maquinas)
    activos = [pedido for pedido in pedidos if pedido.get("estado") != "terminado"]

    def dias(pedido: dict, nombre: str) -> int:
        # La puesta a punto también ocupa la máquina (cada pedido la necesita).
        maquina = maquinas[nombre]
        return math.ceil(pedido["cantidad"] / maquina["capacidad_diaria"]) + maquina["dias_preparacion"]

    carga = {nombre: 0 for nombre in maquinas}
    asignacion = {}

    # 1) Lo fijado a mano (y que siga existiendo en la configuración).
    for pedido in activos:
        nombre = pedido.get("maquina")
        # Una máquina parada no admite pedidos nuevos, pero sigue con los que
        # ya tiene en producción.
        if nombre in maquinas and (maquinas[nombre]["activa"] or pedido.get("estado") == "en_produccion"):
            asignacion[pedido["id"]] = nombre
            carga[nombre] += dias(pedido, nombre)

    # 2) El resto, por prioridad, a la máquina donde acabaría antes.
    for pedido in sorted(activos, key=clave_cola):
        if pedido["id"] in asignacion:
            continue
        nombre = min(nombres, key=lambda n: (carga[n] + dias(pedido, n), nombres.index(n)))
        asignacion[pedido["id"]] = nombre
        carga[nombre] += dias(pedido, nombre)

    return asignacion


def configuracion_de_maquina(configuracion: dict, maquina: dict) -> dict:
    """La configuración con la capacidad y la preparación PROPIAS de la máquina."""
    return {
        **configuracion,
        "produccion": {
            **configuracion["produccion"],
            "capacidad_diaria": maquina["capacidad_diaria"],
            "dias_preparacion": maquina["dias_preparacion"],
        },
    }


def planificar_en_maquinas(pedidos: list, configuracion: dict, hoy: date = None):
    """Planifica cada máquina como una línea independiente.

    Devuelve (planes, asignacion): {id: plan} como planificar_todos, y
    {id: nombre_de_maquina}.
    """
    asignacion = asignar_maquinas(pedidos, configuracion)
    planes = {}
    for maquina in normalizar_maquinas(configuracion):
        grupo = [pedido for pedido in pedidos if asignacion.get(pedido["id"]) == maquina["nombre"]]
        if not grupo:
            continue
        configuracion_maquina = configuracion_de_maquina(configuracion, maquina)
        planes.update(planificar_todos(grupo, configuracion_maquina, hoy))
    return planes, asignacion


def mover_a_posicion(ids: list, id_pedido: int, posicion: int) -> list:
    """Coloca un pedido en la posición indicada (1 = primero); el resto se
    desplaza sin cambiar su orden relativo."""
    resto = [i for i in ids if i != id_pedido]
    indice = min(max(posicion, 1), len(resto) + 1) - 1
    resto.insert(indice, id_pedido)
    return resto
