# Generador de pedidos de SIMULACIÓN: crea muchos pedidos verosímiles para
# probar la parrilla, las máquinas y el optimizador con carga real.
#
# Todos los pedidos simulados llevan la referencia "SIM-nnn ..." para poder
# borrarlos de una vez (base_datos.eliminar_pedidos_simulados) sin tocar los
# pedidos reales. Con la misma semilla se obtienen siempre los mismos pedidos.
import math
import random
from datetime import date, timedelta

PREFIJO_SIMULADO = "SIM-"

CLIENTES = [
    "Editorial Pirineos", "Librería Central", "Ayuntamiento de Calatayud", "Editorial Moncayo",
    "Grupo Educa", "Bodegas del Ebro", "Cartelería Aragón", "Diputación de Zaragoza",
    "Universidad de Zaragoza", "Hotel Las Arcadas", "Cooperativa Agrícola Jalón", "Museo del Cierzo",
    "Turismo del Moncayo", "Fundación Vía Láctea", "Calzados Aragón", "Mutua del Ebro",
]

# (producto, cantidad mínima, cantidad máxima): rangos típicos de tirada.
PRODUCTOS = [
    ("Libro de texto", 3000, 25000),
    ("Novela", 500, 8000),
    ("Catálogo", 1000, 15000),
    ("Folletos promocionales", 2000, 50000),
    ("Revista", 5000, 40000),
    ("Carteles", 200, 5000),
    ("Cuadernos de actividades", 3000, 30000),
    ("Calendario", 1000, 12000),
]


def generar_pedidos(
    cantidad: int,
    hoy: date,
    semilla: int = 0,
    presion: float = 0.3,
    primer_numero: int = 1,
    capacidad_referencia: int = 8000,
) -> list:
    """Devuelve "cantidad" pedidos inventados (listos para guardar_pedidos).

    - presion (0 a 1): proporción de pedidos con plazo muy justo. Con valores
      altos hay muchos que no llegan y el optimizador tiene trabajo.
    - capacidad_referencia: ejemplares/día de una máquina típica, para que el
      plazo sea proporcional al tamaño del pedido.
    """
    azar = random.Random(semilla)
    pedidos = []
    for numero in range(primer_numero, primer_numero + cantidad):
        producto, minimo, maximo = azar.choice(PRODUCTOS)
        # Las tiradas pequeñas son más frecuentes que las enormes.
        unidades = int(minimo + (maximo - minimo) * azar.random() ** 2)
        unidades = max(100, round(unidades, -2))

        entrada = hoy + timedelta(days=azar.randint(-10, 30))
        dias_trabajo = math.ceil(unidades / capacidad_referencia)
        if azar.random() < presion:
            # Muy justo: producción + preparación + margen de seguridad y poco más.
            plazo = dias_trabajo + 7 + azar.randint(0, 5)
        else:
            plazo = int(dias_trabajo * 1.5) + azar.randint(14, 45)  # con holgura
        pedidos.append(
            {
                "cliente": azar.choice(CLIENTES),
                "referencia": f"{PREFIJO_SIMULADO}{numero:03d} {producto}",
                "cantidad": unidades,
                "fecha_entrada": entrada.isoformat(),
                "fecha_envio": (entrada + timedelta(days=plazo)).isoformat(),
            }
        )
    return pedidos
