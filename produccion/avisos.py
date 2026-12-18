# Módulo de avisos: decide, para cada pedido, en qué situación está HOY y qué
# mensaje se le muestra al usuario.
#
# planificacion.py sabe CUÁNDO hay que empezar cada pedido; este módulo lo
# compara con la fecha de hoy. No pinta nada ni elige colores (eso es de la
# pantalla): solo devuelve el estado, un mensaje en español y las fechas.
#
# Estados, de más a menos grave (los pedidos "terminado" se ignoran):
#   retrasado      -> ya pasó la fecha de envío y el pedido no está terminado.
#   no_llega       -> aunque se empiece hoy, no se llega (contando el margen
#                     de seguridad).
#   empezar_ya     -> pendiente, y hoy es el día de inicio.
#   en_riesgo      -> pendiente, y faltan pocos días para el inicio.
#   en_produccion  -> marcado a mano como en producción, sin problemas.
#   a_tiempo       -> todo lo demás.
#
# La fecha de "hoy" se puede pasar como parámetro: así los tests son exactos
# y la demo puede simular otro día.
from datetime import date

from .configuracion import cargar_configuracion
from .maquinas import planificar_en_maquinas

# Orden de gravedad: el primero es el más urgente. Se usa para ordenar.
ESTADOS = ("retrasado", "no_llega", "empezar_ya", "en_riesgo", "en_produccion", "a_tiempo")

# Estados que obligan a hacer algo ya (para el resumen y el pop-up).
ESTADOS_QUE_REQUIEREN_ACCION = ("retrasado", "no_llega", "empezar_ya")

# Nombre legible de cada estado, para mostrarlo en la pantalla.
ETIQUETAS_ESTADO = {
    "retrasado": "Retrasado",
    "no_llega": "No llega",
    "empezar_ya": "Empezar ya",
    "en_riesgo": "En riesgo",
    "en_produccion": "En producción",
    "a_tiempo": "A tiempo",
}


def evaluar_pedidos(pedidos: list, configuracion: dict = None, hoy: date = None) -> list:
    """Evalúa todos los pedidos y devuelve una lista de diccionarios, de más
    urgente a menos urgente.

    - pedidos: lista como la de base_datos.listar_pedidos (con "id").
    - configuracion: la de cargar_configuracion() (si no se da, se lee el .toml).
    - hoy: fecha de hoy (si no se da, la real).

    Cada resultado trae: id, cliente, referencia, cantidad, estado, etiqueta,
    mensaje, dias_hasta_inicio, fecha_envio y las fechas del plan
    (fecha_inicio_preparacion, fecha_inicio_produccion, fecha_fin_produccion).
    Los pedidos "terminado" no aparecen.
    """
    configuracion = configuracion or cargar_configuracion()
    hoy = hoy or date.today()
    dias_aviso = configuracion["avisos"]["dias_aviso_riesgo"]

    planes, asignacion = planificar_en_maquinas(pedidos, configuracion, hoy)

    evaluaciones = []
    for pedido in pedidos:
        plan = planes.get(pedido["id"])
        if plan is None:  # pedido terminado: no se evalúa
            continue

        estado, mensaje = _decidir_estado(pedido, plan, hoy, dias_aviso)
        inicio = date.fromisoformat(plan["fecha_inicio_preparacion"])
        evaluaciones.append(
            {
                "id": pedido["id"],
                "cliente": pedido["cliente"],
                "referencia": pedido["referencia"],
                "cantidad": pedido["cantidad"],
                "maquina": asignacion[pedido["id"]],
                "estado": estado,
                "etiqueta": ETIQUETAS_ESTADO[estado],
                "mensaje": mensaje,
                "dias_hasta_inicio": (inicio - hoy).days,
                "fecha_envio": pedido["fecha_envio"],
                "fecha_inicio_preparacion": plan["fecha_inicio_preparacion"],
                "fecha_inicio_produccion": plan["fecha_inicio_produccion"],
                "fecha_fin_produccion": plan["fecha_fin_produccion"],
            }
        )

    # Primero los más graves; a igual gravedad, el que antes tiene que empezar.
    evaluaciones.sort(
        key=lambda e: (ESTADOS.index(e["estado"]), e["fecha_inicio_preparacion"], e["id"])
    )

    # Orden manual del operario: los pedidos con número van primero, por su
    # número; el resto conserva el orden de urgencia (el sort es estable).
    orden_manual = {pedido["id"]: pedido.get("orden") for pedido in pedidos}
    evaluaciones.sort(
        key=lambda e: (orden_manual[e["id"]] is None, orden_manual[e["id"]] or 0)
    )
    # "prioridad" es la posición visible (1 = el primero) que se muestra a la
    # izquierda de cada pedido y que el operario puede editar.
    for posicion, evaluacion in enumerate(evaluaciones, start=1):
        evaluacion["prioridad"] = posicion
    return evaluaciones


def resumir_avisos(evaluaciones: list) -> dict:
    """Cuenta los pedidos por estado y prepara una frase corta de resumen.

    Devuelve: total, por_estado (cuántos hay de cada estado), requieren_accion
    (cuántos hay que atender ya) y mensaje (texto para la cabecera o un
    pop-up).
    """
    por_estado = {estado: 0 for estado in ESTADOS}
    for evaluacion in evaluaciones:
        por_estado[evaluacion["estado"]] += 1

    requieren_accion = sum(por_estado[estado] for estado in ESTADOS_QUE_REQUIEREN_ACCION)

    if requieren_accion == 0:
        mensaje = "Ningún pedido requiere acción hoy."
    else:
        detalle = ", ".join(
            f"{ETIQUETAS_ESTADO[estado]} {por_estado[estado]}"
            for estado in ESTADOS_QUE_REQUIEREN_ACCION
            if por_estado[estado] > 0
        )
        sujeto = "1 pedido requiere" if requieren_accion == 1 else f"{requieren_accion} pedidos requieren"
        mensaje = f"{sujeto} acción: {detalle}."

    return {
        "total": len(evaluaciones),
        "por_estado": por_estado,
        "requieren_accion": requieren_accion,
        "mensaje": mensaje,
    }


def _decidir_estado(pedido: dict, plan: dict, hoy: date, dias_aviso: int):
    """Devuelve (estado, mensaje) de un pedido. Se comprueba en orden de
    gravedad y gana la primera condición que se cumpla."""
    fecha_envio = date.fromisoformat(pedido["fecha_envio"])
    inicio = date.fromisoformat(plan["fecha_inicio_preparacion"])
    fin = date.fromisoformat(plan["fecha_fin_produccion"])

    if hoy > fecha_envio:
        dias = (hoy - fecha_envio).days
        return "retrasado", f"Envío vencido hace {_dias(dias)} (era el {_fecha(fecha_envio)})."

    if not plan["viable"]:
        return (
            "no_llega",
            "No llega a tiempo (contando el margen de seguridad): "
            f"faltan {_dias_laborables(plan['dias_de_retraso'])}.",
        )

    if pedido.get("estado") == "en_produccion":
        return "en_produccion", f"En producción hasta el {_fecha(fin)}."

    if hoy >= inicio:
        return "empezar_ya", "Hay que empezar hoy."

    dias_hasta_inicio = (inicio - hoy).days
    if dias_hasta_inicio <= dias_aviso:
        return "en_riesgo", f"Empieza en {_dias(dias_hasta_inicio)} (el {_fecha(inicio)})."

    return "a_tiempo", f"Empieza el {_fecha(inicio)}."


def _fecha(dia: date) -> str:
    """Formato español: 06/11/2026."""
    return dia.strftime("%d/%m/%Y")


def _dias(cantidad: int) -> str:
    """'1 día' / '3 días'."""
    return f"{cantidad} día" if cantidad == 1 else f"{cantidad} días"


def _dias_laborables(cantidad: int) -> str:
    """'1 día laborable' / '2 días laborables'."""
    return f"{cantidad} día laborable" if cantidad == 1 else f"{cantidad} días laborables"
