# Módulo de configuración: lee las estimaciones de producción del archivo
# configuracion.toml y se las ofrece al resto del código.
#
# Idea: los números (capacidad diaria, días de preparación...) NO están
# escritos dentro del código, sino en un archivo aparte que se puede cambiar
# sin saber Python. Si a ese archivo le falta algún valor, aquí se usa uno
# "por defecto" para que la aplicación nunca se rompa.
#
# "tomllib" viene incluido con Python 3.11 o superior: no hay que instalar nada.
import os
import tomllib

# Ruta del archivo de configuración que viene con el módulo (está en la
# misma carpeta que este archivo).
RUTA_CONFIGURACION_POR_DEFECTO = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "configuracion.toml"
)

# Valores de seguridad por si falta algo en el archivo .toml. Tienen la
# misma forma que el archivo: secciones con sus valores dentro.
VALORES_POR_DEFECTO = {
    "produccion": {
        "capacidad_diaria": 5000,
        "dias_preparacion": 1,
        "margen_seguridad": 2,
    },
    "calendario": {
        "dias_laborables": [0, 1, 2, 3, 4],  # lunes a viernes
        "dias_festivos": [],
    },
    "avisos": {
        "dias_aviso_riesgo": 3,
    },
}


# Máquinas por defecto: una sola línea compartida (el comportamiento de
# siempre). Cada máquina es {"nombre": ..., "capacidad_diaria": ... (opcional)}.
MAQUINAS_POR_DEFECTO = [{"nombre": "Línea 1"}]


def cargar_configuracion(ruta_archivo: str = None) -> dict:
    """Lee el archivo .toml y devuelve un diccionario con todas las secciones.

    - ruta_archivo: ruta de otro archivo .toml (útil para los tests o para que
      la aplicación del compañero use el suyo). Si no se indica, se usa el
      configuracion.toml que viene con el módulo.

    Si el archivo no existe, devuelve directamente los valores por defecto.
    Si existe pero le faltan valores, esos se rellenan con los por defecto.
    """
    ruta = ruta_archivo or RUTA_CONFIGURACION_POR_DEFECTO

    datos_leidos = {}
    if os.path.exists(ruta):
        # "rb" = leer en modo binario; tomllib lo exige así.
        with open(ruta, "rb") as archivo:
            datos_leidos = tomllib.load(archivo)

    # Se parte de una copia de los valores por defecto y se sobrescribe con
    # lo que haya en el archivo, sección por sección.
    configuracion = {}
    for seccion, valores_defecto in VALORES_POR_DEFECTO.items():
        configuracion[seccion] = dict(valores_defecto)
        configuracion[seccion].update(datos_leidos.get(seccion, {}))

    # Las máquinas son una lista de tablas [[maquinas]], no una sección.
    maquinas = datos_leidos.get("maquinas") or MAQUINAS_POR_DEFECTO
    configuracion["maquinas"] = [dict(maquina) for maquina in maquinas]

    _validar(configuracion)
    return configuracion


def _validar(configuracion: dict) -> None:
    """Comprueba que los números tienen sentido; si no, avisa con un error claro."""
    produccion = configuracion["produccion"]
    calendario = configuracion["calendario"]

    # La capacidad es un divisor en el cálculo de días: no puede ser 0 ni negativa.
    if produccion["capacidad_diaria"] <= 0:
        raise ValueError("configuracion.toml: 'capacidad_diaria' debe ser mayor que 0.")
    if produccion["dias_preparacion"] < 0 or produccion["margen_seguridad"] < 0:
        raise ValueError(
            "configuracion.toml: 'dias_preparacion' y 'margen_seguridad' no pueden ser negativos."
        )
    # Sin ningún día laborable el cálculo de fechas no terminaría nunca.
    if not calendario["dias_laborables"]:
        raise ValueError("configuracion.toml: 'dias_laborables' no puede estar vacío.")
    for dia in calendario["dias_laborables"]:
        if dia not in range(7):
            raise ValueError("configuracion.toml: 'dias_laborables' solo admite números del 0 al 6.")

    nombres = [str(maquina.get("nombre", "")).strip() for maquina in configuracion["maquinas"]]
    if not all(nombres) or len(set(nombres)) != len(nombres):
        raise ValueError("configuracion.toml: cada [[maquinas]] necesita un 'nombre' distinto.")
    for maquina in configuracion["maquinas"]:
        if maquina.get("capacidad_diaria", 1) <= 0:
            raise ValueError("configuracion.toml: la 'capacidad_diaria' de una máquina debe ser mayor que 0.")
