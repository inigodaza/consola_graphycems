# Optimizador de la producción (versión sencilla): PROPONE un plan mejor, no
# lo aplica.
#
# Algoritmo, en cinco pasos y sin bucles:
#   1. Cola de cada máquina por fecha de envío (regla EDD); lo que ya está en
#      producción va el primero.
#   2. Cada pedido, en ese orden, a la máquina donde terminaría antes
#      (producción + preparación). Es el reparto que ya hace la aplicación.
#   3. Se planifica cada máquina hacia atrás y se detectan los pedidos que no
#      llegan.
#   4. UNA pasada de reparación: cada pedido que no llega se prueba en las
#      demás máquinas, en el sitio que le toca por su fecha de envío, y solo se
#      mueve si el objetivo mejora (menos pedidos que no llegan; a igualdad,
#      menos días de retraso).
#   5. Se devuelve una propuesta con su comparación antes/después.
#
# Reglas de control humano:
#   - Un pedido "en producción" no cambia de máquina.
#   - Con respetar_fijado=True, tampoco cambia de máquina lo que el operario
#     fijó a mano.
#   - Nunca devuelve un plan peor que el actual.
#   - Solo se aplica cuando el operario lo acepta (panel_optimizador.py).
from datetime import date

from .maquinas import asignar_maquinas, configuracion_de_maquina, normalizar_maquinas
from .planificacion import clave_cola, planificar_todos


class _Evaluador:
    """Planifica la cola de una máquina y mide su coste (con memoria)."""

    def __init__(self, pedidos_por_id: dict, maquinas: dict, configuracion: dict, hoy: date):
        self.pedidos = pedidos_por_id
        self.maquinas = maquinas
        self.configuracion = configuracion
        self.hoy = hoy
        self._cache = {}

    def planes(self, nombre: str, ids: tuple) -> dict:
        """{id: plan} de una cola concreta (el orden de "ids" es el de la cola)."""
        grupo = [{**self.pedidos[i], "orden": posicion} for posicion, i in enumerate(ids, start=1)]
        configuracion = configuracion_de_maquina(self.configuracion, self.maquinas[nombre])
        return planificar_todos(grupo, configuracion, self.hoy)

    def coste(self, nombre: str, ids: tuple):
        """(pedidos que no llegan, días de retraso, carga en días, ids que no llegan)."""
        clave = (nombre, ids)
        if clave not in self._cache:
            planes = self.planes(nombre, ids)
            problemas = frozenset(
                i for i, plan in planes.items()
                if not plan["viable"] or self.hoy > date.fromisoformat(self.pedidos[i]["fecha_envio"])
            )
            retraso = sum(plan["dias_de_retraso"] for plan in planes.values())
            carga = sum(plan["dias_produccion"] for plan in planes.values())
            carga += self.maquinas[nombre]["dias_preparacion"] * len(ids)
            self._cache[clave] = (len(problemas), retraso, carga, problemas)
        return self._cache[clave]


def _objetivo(costes: dict) -> tuple:
    """Lo que se minimiza, en este orden: pedidos que no llegan y días de retraso."""
    return (sum(c[0] for c in costes.values()), sum(c[1] for c in costes.values()))


def optimizar(pedidos: list, configuracion: dict, hoy: date = None, respetar_fijado: bool = True) -> dict:
    """Calcula la propuesta. Devuelve:

      - antes / despues: {"no_llegan", "retraso", "carga_max", "cargas": {maquina: días}}
      - colas: {maquina: [ids en orden]} del plan propuesto.
      - asignacion: {id: maquina} y orden: [ids] (la prioridad global 1..N).
      - cambios: lo que se mueve (de qué máquina/posición a cuál).
      - carriles_antes / carriles_despues: {maquina: [bloques]} para dibujar.
      - mejora: True si el objetivo mejora; iteraciones = alternativas probadas.
    """
    hoy = hoy or date.today()
    maquinas = {m["nombre"]: m for m in normalizar_maquinas(configuracion)}
    nombres = list(maquinas)
    activos = [p for p in pedidos if p.get("estado") != "terminado"]
    pedidos_por_id = {p["id"]: p for p in activos}
    evaluador = _Evaluador(pedidos_por_id, maquinas, configuracion, hoy)

    # --- Pasos 1 a 3: el plan actual (el que se está mostrando) ---
    asignacion_actual = asignar_maquinas(activos, configuracion)
    colas_actuales = {n: [] for n in nombres}
    for pedido in sorted(activos, key=clave_cola):
        colas_actuales[asignacion_actual[pedido["id"]]].append(pedido["id"])
    colas = {n: list(ids) for n, ids in colas_actuales.items()}
    costes_actuales = {n: evaluador.coste(n, tuple(colas[n])) for n in nombres}
    costes = dict(costes_actuales)

    # --- Qué pedidos no pueden cambiar de máquina ---
    inmoviles = {
        p["id"] for p in activos
        if p.get("estado") == "en_produccion" or (respetar_fijado and p.get("maquina") in maquinas)
    }
    en_marcha = {i for i in pedidos_por_id if pedidos_por_id[i].get("estado") == "en_produccion"}

    def posicion_edd(cola: list, id_pedido: int) -> int:
        """Sitio de la cola que le toca por su fecha de envío (tras lo que está en marcha)."""
        base = sum(1 for i in cola if i in en_marcha)
        envio = pedidos_por_id[id_pedido]["fecha_envio"]
        return base + sum(1 for i in cola[base:] if pedidos_por_id[i]["fecha_envio"] <= envio)

    # --- Paso 4: una pasada de reparación ---
    iteraciones = 0
    problemas = sorted(
        (i for n in nombres for i in costes[n][3] if i not in inmoviles),
        key=lambda i: (pedidos_por_id[i]["fecha_envio"], i),
    )
    for id_pedido in problemas:
        origen = next(n for n in nombres if id_pedido in colas[n])
        sin_el = [i for i in colas[origen] if i != id_pedido]
        mejor_valor, mejor = _objetivo(costes), None
        for destino in nombres:
            if destino == origen:
                continue
            nueva = list(colas[destino])
            nueva.insert(posicion_edd(nueva, id_pedido), id_pedido)
            candidatos = dict(costes)
            candidatos[origen] = evaluador.coste(origen, tuple(sin_el))
            candidatos[destino] = evaluador.coste(destino, tuple(nueva))
            iteraciones += 1
            valor = _objetivo(candidatos)
            if valor < mejor_valor:
                mejor_valor, mejor = valor, (destino, nueva, candidatos)
        if mejor is not None:
            destino, nueva, costes = mejor
            colas[origen], colas[destino] = sin_el, nueva

    asignacion = {i: n for n in nombres for i in colas[n]}
    # Prioridad global: por posición en la cola y, a igual posición, por máquina.
    orden = [
        colas[n][posicion]
        for posicion in range(max((len(v) for v in colas.values()), default=0))
        for n in nombres
        if posicion < len(colas[n])
    ]

    return {
        "antes": _metricas(costes_actuales, nombres),
        "despues": _metricas(costes, nombres),
        "colas": colas,
        "asignacion": asignacion,
        "orden": orden,
        "cambios": _cambios(colas_actuales, colas, pedidos_por_id),
        "carriles_antes": _carriles(evaluador, colas_actuales, nombres),
        "carriles_despues": _carriles(evaluador, colas, nombres),
        "mejora": _objetivo(costes) < _objetivo(costes_actuales),
        "iteraciones": iteraciones,
    }


def _metricas(costes: dict, nombres: list) -> dict:
    return {
        "no_llegan": sum(c[0] for c in costes.values()),
        "retraso": sum(c[1] for c in costes.values()),
        "carga_max": max((c[2] for c in costes.values()), default=0),
        "cargas": {n: costes[n][2] for n in nombres},
    }


def _cambios(antes: dict, despues: dict, pedidos_por_id: dict) -> list:
    """Pedidos cuya máquina o posición en la cola cambia."""
    posicion_antes = {i: (n, p) for n, ids in antes.items() for p, i in enumerate(ids, start=1)}
    cambios = []
    for nombre, ids in despues.items():
        for posicion, id_pedido in enumerate(ids, start=1):
            anterior = posicion_antes[id_pedido]
            if anterior != (nombre, posicion):
                cambios.append(
                    {
                        "id": id_pedido,
                        "referencia": pedidos_por_id[id_pedido]["referencia"],
                        "de_maquina": anterior[0],
                        "de_posicion": anterior[1],
                        "a_maquina": nombre,
                        "a_posicion": posicion,
                    }
                )
    return cambios


def _carriles(evaluador: _Evaluador, colas: dict, nombres: list) -> dict:
    """Bloques de tiempo de cada pedido en cada máquina, para dibujarlos."""
    carriles = {}
    for nombre in nombres:
        ids = tuple(colas[nombre])
        planes = evaluador.planes(nombre, ids)
        problemas = evaluador.coste(nombre, ids)[3]
        carriles[nombre] = [
            {
                "id": i,
                "referencia": evaluador.pedidos[i]["referencia"],
                "inicio": date.fromisoformat(planes[i]["fecha_inicio_preparacion"]),
                "fin": date.fromisoformat(planes[i]["fecha_fin_produccion"]),
                "envio": date.fromisoformat(evaluador.pedidos[i]["fecha_envio"]),
                "problema": i in problemas,
            }
            for i in colas[nombre]
        ]
    return carriles
