"""
La planta con carga: muchos pedidos FICTICIOS para ver la planificación de
Martín como se vería en GraphyCems un día cualquiera.

Para qué
--------
La línea real que va en el repositorio tiene 13 órdenes del verano de 2026, y
con la fecha real todas salen «Retrasado». Eso sirve para el caso 42805, pero
no enseña cómo se maneja la pantalla con cientos de pedidos: el scroll de la
línea de vida, las páginas, los filtros, las colas de las máquinas y el
optimizador. Para eso está esta carga.

Qué es y qué no
---------------
- **Todo es inventado.** Editoriales, títulos y tiradas tienen la forma de lo
  que imprime GraphyCems (libro de editorial europea, de 300 a 30.000
  ejemplares), pero ninguna existe. Cada referencia empieza por «SIM-», que es
  el prefijo que Martín usa para la simulación: su botón «Borrar pedidos
  simulados» los reconoce.
- **No toca la línea real.** Se escribe en otra base de datos
  (`produccion_carga.db`, que no va al repositorio): una copia de la real, con
  sus 13 órdenes y sus 5 máquinas, más la carga. Las 13 órdenes ya salieron de
  planta a la fecha real, así que en la copia van como terminadas, que es como
  estarían en la empresa.
- **Se genera para hoy.** Las fechas se cuentan desde el día en que se abre,
  con una semilla fija: el mismo día, la misma planta. Al día siguiente se
  vuelve a generar sola, para que no envejezca (si no, en una semana todo
  saldría retrasado).
- **El cálculo es de Martín.** Aquí sólo se escriben pedidos con su
  `base_datos`; las fechas de inicio, el reparto y los avisos salen de su
  módulo, como siempre.
"""

import os
import random
import shutil
import sqlite3
from datetime import date, timedelta

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "datos", "produccion")
RUTA_REAL = os.path.join(CARPETA, "produccion.db")
RUTA_CARGA = os.path.join(CARPETA, "produccion_carga.db")

PREFIJO = "SIM-"          # el de Martín (produccion/simulacion.py)
SEMILLA = 2026

# Cuántos pedidos. Los activos son los que están en la planta ahora; los
# terminados, lo que salió en las semanas anteriores.
ACTIVOS = 140
TERMINADOS = 150
# Parte de los pedidos en curso que llega con el plazo justo.
PLAZO_JUSTO = 0.08

# Editoriales inventadas, con la mezcla de países de los clientes reales de
# GraphyCems (Francia, Irlanda y Reino Unido, Países Bajos, España). Cada una
# publica en su idioma, y sus títulos se escriben en él.
EDITORIALES = {
    "fr": ["Éditions du Quai Gris", "Éditions Lumière d'Encre",
           "Presses de la Garonne", "Éditions Atelier Nord",
           "Éditions Petit Ruisseau"],
    "en": ["Harbour Lane Books", "Liffey Street Press",
           "Atlantic Shore Publishing", "Kestrel House Education",
           "Thistle & Fern Publishers", "Meridian Schoolbooks"],
    "nl": ["Uitgeverij Noorderlicht", "Uitgeverij De Waterkant",
           "Polder Educatief"],
    "es": ["Ediciones Cierzo", "Editorial Bahía Clara"],
}
# Peso de cada idioma en la cartera: como en las órdenes reales, sobre todo
# francés e inglés.
PESO_IDIOMA = {"fr": 4, "en": 4, "nl": 2, "es": 1}

IDIOMAS = {
    "fr": {
        "materias": ["Mathématiques", "Histoire-Géographie", "Physique-Chimie",
                     "Français", "SVT", "Anglais"],
        "niveles": ["6e", "5e", "4e", "3e", "CE2", "CM1", "CM2"],
        "libro": "livre de l'élève", "cuaderno": "cahier d'activités",
        "reimpresion": "(réimpression)", "guia": "Guide de", "atlas": "Atlas de",
        "bolsillo": "édition de poche",
        "temas": ["Le jardin des tempêtes", "Les oiseaux de Loire",
                  "La cuisine des saisons", "Petite histoire du papier",
                  "Mémoires d'un typographe", "Le grand livre du vélo",
                  "Les cathédrales de France", "Carnets de Bretagne"],
        "lugares": ["la Bretagne", "la Loire", "Provence", "Paris"],
    },
    "en": {
        "materias": ["Maths", "English Skills", "Science", "Geography",
                     "History", "Religious Education"],
        "niveles": ["1", "2", "3", "4", "5", "6", "Junior Cycle",
                    "Leaving Cert"],
        "libro": "Student's Book", "cuaderno": "Activity Book",
        "reimpresion": "(Reprint)", "guia": "Guide to", "atlas": "Atlas of",
        "bolsillo": "Pocket Edition",
        "temas": ["The Salt Road", "Stones of the West", "Irish Folk Tales",
                  "Atlantic Lighthouses", "Walking the Burren",
                  "The Tide Tables", "Modern Gardening", "A Year in Connemara"],
        "lugares": ["the Wild Atlantic Way", "Ireland", "the Lake District",
                    "Norte"],
    },
    "nl": {
        "materias": ["Geometría", "Nederlands", "Geschiedenis", "Biologie",
                     "Aardrijkskunde", "Frans"],
        "niveles": ["vmbo 1", "vmbo 2", "havo 3", "vwo 1", "vwo 2",
                    "vmbo-k 3"],
        "libro": "leerboek", "cuaderno": "werkboek",
        "reimpresion": "(herdruk)", "guia": "Gids voor", "atlas": "Atlas van",
        "bolsillo": "pocketeditie",
        "temas": ["Een zomer in Zeeland", "Het verloren kanaal",
                  "De kunst van het kijken", "Fietsen langs de dijk"],
        "lugares": ["Nederland", "Zeeland", "Amsterdam"],
    },
    "es": {
        "materias": ["Matemáticas", "Lengua", "Geografía e Historia",
                     "Biología", "Inglés"],
        "niveles": ["1º ESO", "2º ESO", "3º ESO", "4º ESO", "5º Primaria"],
        "libro": "libro del alumno", "cuaderno": "cuaderno de actividades",
        "reimpresion": "(reimpresión)", "guia": "Guía de",
        "atlas": "Atlas de", "bolsillo": "edición de bolsillo",
        "temas": ["Cartas desde el faro", "El viento del Moncayo",
                  "Cocina de temporada", "La ruta de la sal"],
        "lugares": ["los Pirineos", "Aragón", "la costa cantábrica"],
    },
}

# (forma del título, tirada mínima, tirada máxima, peso). Lo que más se repite
# es el libro de texto y el cuaderno, como en las órdenes reales. Las tiradas
# siguen a las 13 órdenes reales (de 500 a 7.000, mediana 1.800), con alguna
# grande de vez en cuando, como los 30.000 del 42805.
TITULOS = [
    ("{materia} {nivel} · {libro}", 800, 9000, 6),
    ("{materia} {nivel} · {cuaderno}", 600, 8000, 5),
    ("{tema} {reimpresion}", 300, 3000, 4),
    ("{tema}", 500, 5000, 4),
    ("{guia} {lugar}", 800, 6000, 2),
    ("{atlas} {lugar}", 1000, 8000, 1),
    ("{tema} · {bolsillo}", 3000, 30000, 1),
]


def _pedido_inventado(azar):
    """(editorial, título, tirada) de un pedido inventado, todo en un idioma."""
    idioma = azar.choices(list(PESO_IDIOMA), weights=list(PESO_IDIOMA.values()))[0]
    d = IDIOMAS[idioma]
    plantilla, minimo, maximo, _ = azar.choices(
        TITULOS, weights=[t[3] for t in TITULOS])[0]
    titulo = plantilla.format(
        materia=azar.choice(d["materias"]), nivel=azar.choice(d["niveles"]),
        tema=azar.choice(d["temas"]), lugar=azar.choice(d["lugares"]),
        libro=d["libro"], cuaderno=d["cuaderno"], reimpresion=d["reimpresion"],
        guia=d["guia"], atlas=d["atlas"], bolsillo=d["bolsillo"])
    # Tiradas: las pequeñas son las más frecuentes, como en las órdenes reales.
    tirada = minimo + (maximo - minimo) * azar.random() ** 2.2
    return (azar.choice(EDITORIALES[idioma]), titulo,
            max(300, int(round(tirada, -2))))


def generar_pedidos(hoy, activos=ACTIVOS, terminados=TERMINADOS, semilla=SEMILLA):
    """
    Los pedidos inventados de la planta a fecha `hoy`, listos para
    `base_datos.guardar_pedidos` de Martín.

    - Activos: salen de una semana a dos meses vista y entraron entre tres y
      diez semanas antes (nunca después de hoy). Una parte, con el plazo justo.
    - Terminados: entraron y salieron antes de hoy.
    """
    azar = random.Random(semilla)
    pedidos = []
    numero = 1

    def nuevo(entrada, salida, estado):
        nonlocal numero
        cliente, titulo, tirada = _pedido_inventado(azar)
        pedidos.append({
            "cliente": cliente,
            "referencia": f"{PREFIJO}{numero:04d} · {titulo}",
            "cantidad": tirada,
            "fecha_entrada": entrada.isoformat(),
            "fecha_envio": salida.isoformat(),
            "estado": estado,
        })
        numero += 1

    for _ in range(terminados):
        entrada = hoy - timedelta(days=azar.randint(35, 120))
        salida = entrada + timedelta(days=azar.randint(10, 30))
        nuevo(entrada, min(salida, hoy - timedelta(days=1)), "terminado")

    for _ in range(activos):
        # Primero cuándo sale (de una semana a dos meses vista) y luego cuándo
        # entró (de tres a diez semanas antes, nunca después de hoy). Una
        # parte llega con el plazo justo.
        if azar.random() < PLAZO_JUSTO:
            salida = hoy + timedelta(days=azar.randint(4, 9))
        else:
            salida = hoy + timedelta(days=azar.randint(12, 65))
        entrada = min(salida - timedelta(days=azar.randint(21, 70)), hoy)
        nuevo(entrada, salida, "pendiente")
    return pedidos


def _generada_para(ruta):
    """El día para el que se generó la carga, o None."""
    try:
        with sqlite3.connect(ruta) as c:
            fila = c.execute("SELECT valor FROM carga_simulada "
                             "WHERE clave = 'generada_para'").fetchone()
        return date.fromisoformat(fila[0]) if fila else None
    except (sqlite3.Error, ValueError):
        return None


def generar(hoy=None, ruta_carga=RUTA_CARGA, ruta_real=RUTA_REAL):
    """
    Rehace la base de datos de la planta con carga a fecha `hoy` y devuelve
    cuántos pedidos ficticios lleva.
    """
    from produccion import base_datos
    from produccion.avisos import evaluar_pedidos

    hoy = hoy or date.today()
    if os.path.exists(ruta_carga):
        os.remove(ruta_carga)
    shutil.copy(ruta_real, ruta_carga)

    # Las órdenes reales que ya salieron de planta, terminadas: así estarían.
    for x in base_datos.listar_pedidos(ruta_carga):
        if date.fromisoformat(x["fecha_envio"]) < hoy:
            base_datos.actualizar_pedido(x["id"], {"estado": "terminado"},
                                         ruta_carga)

    nuevos = generar_pedidos(hoy)
    base_datos.guardar_pedidos(nuevos, ruta_carga)

    # Lo que ya está en máquina. En una planta de verdad cada máquina tiene
    # algo puesto: un pedido cuyo plan cae sobre hoy pasa a «En producción»,
    # fijado a esa máquina (lo mismo que hace el botón «Iniciar siguiente» de
    # Martín). Se comprueba con su cálculo que, ya puesto, sigue en marcha hoy
    # —que no «terminó» la semana pasada—; si no, se prueba con el siguiente.
    configuracion = _configuracion(ruta_carga)

    def evaluar():
        return evaluar_pedidos(base_datos.listar_pedidos(ruta_carga),
                               configuracion, hoy)

    for maquina in base_datos.listar_maquinas(ruta_carga):
        nombre = maquina["nombre"]
        candidatos = sorted(
            (e for e in evaluar() if e["maquina"] == nombre
             and e["estado"] in ("empezar_ya", "en_riesgo", "a_tiempo")),
            key=lambda e: abs((date.fromisoformat(e["fecha_inicio_preparacion"])
                               - hoy).days))[:6]
        for e in candidatos:
            base_datos.actualizar_pedido(
                e["id"], {"estado": "en_produccion", "maquina": nombre},
                ruta_carga)
            ahora = next(x for x in evaluar() if x["id"] == e["id"])
            if (date.fromisoformat(ahora["fecha_inicio_preparacion"]) <= hoy
                    <= date.fromisoformat(ahora["fecha_fin_produccion"])):
                break
            base_datos.actualizar_pedido(
                e["id"], {"estado": "pendiente", "maquina": None}, ruta_carga)

    # Poner uno en marcha mueve el reparto de los demás, y con él el plan de
    # lo que ya estaba puesto en otra máquina. Se repasa al final: lo que ya
    # no cae sobre hoy vuelve a la cola (esa máquina queda libre, con su
    # botón «Iniciar siguiente»).
    for _ in range(3):
        fuera = [e for e in evaluar() if e["estado"] == "en_produccion"
                 and not (date.fromisoformat(e["fecha_inicio_preparacion"]) <= hoy
                          <= date.fromisoformat(e["fecha_fin_produccion"]))]
        if not fuera:
            break
        for e in fuera:
            base_datos.actualizar_pedido(
                e["id"], {"estado": "pendiente", "maquina": None}, ruta_carga)

    with sqlite3.connect(ruta_carga) as c:
        c.execute("CREATE TABLE IF NOT EXISTS carga_simulada "
                  "(clave TEXT PRIMARY KEY, valor TEXT)")
        c.execute("INSERT OR REPLACE INTO carga_simulada VALUES "
                  "('generada_para', ?)", (hoy.isoformat(),))
    return len(nuevos)


def asegurar(hoy=None, ruta_carga=RUTA_CARGA, ruta_real=RUTA_REAL):
    """
    La ruta de la planta con carga, generándola si no existe o si es de otro
    día. Lo que se haga en ella durante el día (iniciar pedidos, aplicar el
    optimizador, añadir o borrar) se conserva hasta el día siguiente.
    """
    hoy = hoy or date.today()
    if _generada_para(ruta_carga) != hoy:
        generar(hoy, ruta_carga, ruta_real)
    return ruta_carga


def _configuracion(ruta_bd):
    from demo import plan_produccion
    return plan_produccion.configuracion_actual(ruta_bd)


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    print(f"{generar()} pedidos ficticios en {RUTA_CARGA}")
