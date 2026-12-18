"""
Carga la línea de producción de la planificación de Martín con pedidos REALES
de GraphyCems, en lugar de los siete inventados que traía su zip.

    python demo/generar_planificacion.py

De dónde salen
---------------
De las órdenes de fabricación de la carpeta «DATOS PEDIDOS DE EJEMPLO» que pasó
Juan (las mismas catorce del corpus de Álvaro). De cada una se ha leído la
cabecera: número, cliente, fecha de la orden, título, cantidad y «Fecha
Salida». Los PDF no van al repositorio —son documentación de cliente—, así que
aquí sólo queda lo leído, y se puede comprobar contra el papel.

Qué se carga y qué no
----------------------
- **Fecha de entrada** = la fecha de la orden. **Fecha de envío** = su «Fecha
  Salida», el día en que sale de planta, que es lo que planifica Martín.
- **La 42805 NO se carga.** Es el caso de la demo (3.000 contra 30.000): entra
  por la consola, se audita, y sólo pasa a la línea cuando alguien con autoridad
  ha decidido la cantidad y pulsa «Añadir a la planificación». Cargarla aquí con
  los 30.000 de la orden sería dar por buena justo la cifra que está en duda.
- Las máquinas (cinco, con su capacidad y su preparación) y el margen son las
  estimaciones de Martín (`produccion/configuracion.toml`). Las fechas y las
  cantidades son reales; el ritmo de la planta, no.

No se toca el código de Martín: se usa su `base_datos.guardar_pedido`.
"""

import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from produccion import base_datos  # noqa: E402
from produccion.configuracion import cargar_configuracion  # noqa: E402
from produccion.maquinas import normalizar_maquinas  # noqa: E402

RUTA_BD = os.path.join(RAIZ, "demo", "datos", "produccion", "produccion.db")

# (O.F., cliente, título, cantidad, fecha de la orden, Fecha Salida)
ORDENES = [
    ("42306", "EDITORIAL ALBA", "Cuaderno de taller", 5000, "2026-04-07", "2026-08-10"),
    ("42686", "Ediciones Brisa", "Muévete cada día", 5000, "2026-06-24", "2026-08-20"),
    ("42722", "Universidad del Norte", "Crónica del valle", 500, "2026-06-29", "2026-08-20"),
    ("42725", "Universidad del Norte", "Dos poetas", 1200, "2026-06-29", "2026-08-20"),
    ("42765", "Ediciones Tablero", "Ensayo sobre la política", 6000, "2026-07-03", "2026-08-11"),
    ("42790", "EDITORIAL CUMBRE", "Primeros Pasos 2 Activity Book", 1200, "2026-07-09", "2026-08-24"),
    ("42798", "Ediciones Faro", "Manual de fotografía", 7000, "2026-07-13", "2026-07-23"),
    ("42813", "LIBROS GALERA", "Sociedad hoy (Reprint 4)", 1000, "2026-07-13", "2026-07-30"),
    ("42935", "EDITORIAL CUMBRE", "Mente Activa 2E L6 SPBk", 1800, "2026-08-03", "2026-09-07"),
    ("42936", "EDITORIAL CUMBRE", "Mente Activa 2E L5 WB", 2500, "2026-08-03", "2026-09-04"),
    ("42938", "EDITORIAL NORTE", "Geometría 13.0 nivel 2 FLEX a", 600, "2026-08-03", "2026-08-28"),
    ("42940", "EDITORIAL NORTE", "Paso a paso 1.ª ed. nivel 1 ejercicios A", 800, "2026-08-03", "2026-08-28"),
    ("42942", "EDITORIAL NORTE", "Números 13.0 nivel 3 FLEX 2", 2000, "2026-08-03", "2026-08-28"),
]


def generar(ruta_bd=RUTA_BD):
    if os.path.exists(ruta_bd):
        os.remove(ruta_bd)
    for of, cliente, titulo, cantidad, entrada, salida in ORDENES:
        base_datos.guardar_pedido({
            "cliente": cliente,
            "referencia": f"O.F. {of} · {titulo}",
            "cantidad": cantidad,
            "fecha_entrada": entrada,
            "fecha_envio": salida,
        }, ruta_bd)
    # Las máquinas de la planta, sembradas desde `produccion/configuracion.toml`
    # como hace la pantalla de Martín la primera vez que se abre. Así la base de
    # datos del repositorio ya trae su tabla y nada se escribe al arrancar.
    base_datos.listar_maquinas(
        ruta_bd, normalizar_maquinas(cargar_configuracion()))
    return len(ORDENES)


if __name__ == "__main__":
    print(f"{generar()} órdenes reales cargadas en {RUTA_BD}")
