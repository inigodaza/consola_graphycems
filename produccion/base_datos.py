# Módulo de base de datos: guarda los pedidos de GraphyCems en un SQLite
# PROPIO del módulo (no toca la base de datos de la aplicación del compañero).
#
# Cada pedido se guarda con los datos que detecta extraccion.py (cliente,
# referencia, cantidad y fechas) más la ruta del PDF original y un estado
# manual. La fecha de INICIO de producción NO se guarda aquí: la calcula
# planificacion.py cada vez, así si cambias la capacidad en configuracion.toml
# todas las fechas se actualizan solas.
#
# Las fechas se guardan como texto con formato "AAAA-MM-DD" (por ejemplo
# "2026-11-15"). Es el formato que SQLite entiende y que permite ordenar por
# fecha sin problemas.
#
# Todas las funciones aceptan "ruta_bd" (opcional) para usar otro archivo de
# base de datos, útil para los tests y para la integración con otra app.
import os
import sqlite3
from datetime import date, datetime

# Dónde se guarda la base de datos si no se indica otra ruta: en la carpeta
# "datos/" junto al paquete "produccion/". Se puede cambiar desde fuera con
# la variable de entorno IALERT_PRODUCCION_BD.
RUTA_BD_POR_DEFECTO = os.environ.get(
    "IALERT_PRODUCCION_BD",
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "datos",
        "produccion.db",
    ),
)

# Estados que el usuario puede poner a mano a un pedido. Sirven para que un
# pedido ya terminado no siga generando avisos de "empezar ya".
ESTADOS_VALIDOS = ("pendiente", "en_produccion", "terminado")

# Campos que se pueden modificar con actualizar_pedido (lista cerrada, por
# seguridad: así nunca se puede tocar el id o la fecha de creación).
CAMPOS_EDITABLES = (
    "cliente",
    "referencia",
    "cantidad",
    "fecha_entrada",
    "fecha_envio",
    "archivo_pdf",
    "estado",
    "orden",    # prioridad manual (1 = primero); None = orden automático
    "maquina",  # máquina asignada a mano; None = reparto automático
)


def _conectar(ruta_bd: str = None) -> sqlite3.Connection:
    """Abre la base de datos (la crea, con su carpeta y su tabla, si no existe)."""
    ruta = ruta_bd or RUTA_BD_POR_DEFECTO
    carpeta = os.path.dirname(ruta)
    if carpeta:
        os.makedirs(carpeta, exist_ok=True)

    conexion = sqlite3.connect(ruta)
    # row_factory permite leer cada fila como un diccionario (por nombre de
    # columna) en vez de una tupla.
    conexion.row_factory = sqlite3.Row
    conexion.execute(
        """
        CREATE TABLE IF NOT EXISTS pedidos (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente        TEXT    NOT NULL,
            referencia     TEXT    NOT NULL,
            cantidad       INTEGER NOT NULL,
            fecha_entrada  TEXT    NOT NULL,
            fecha_envio    TEXT    NOT NULL,
            archivo_pdf    TEXT,
            estado         TEXT    NOT NULL DEFAULT 'pendiente',
            fecha_creacion TEXT    NOT NULL
        )
        """
    )
    conexion.execute(
        """
        CREATE TABLE IF NOT EXISTS maquinas (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre           TEXT    NOT NULL UNIQUE,
            tipo             TEXT    NOT NULL DEFAULT '',
            capacidad_diaria INTEGER NOT NULL,
            dias_preparacion INTEGER NOT NULL,
            activa           INTEGER NOT NULL DEFAULT 1
        )
        """
    )
    # Migración: bases de datos creadas antes de existir las máquinas y el
    # orden manual no tienen estas columnas.
    columnas = {fila["name"] for fila in conexion.execute("PRAGMA table_info(pedidos)")}
    for columna, tipo in (("orden", "INTEGER"), ("maquina", "TEXT")):
        if columna not in columnas:
            conexion.execute(f"ALTER TABLE pedidos ADD COLUMN {columna} {tipo}")
    conexion.commit()
    return conexion


def guardar_pedido(datos: dict, ruta_bd: str = None) -> int:
    """Guarda un pedido nuevo y devuelve su id.

    "datos" debe traer: cliente, referencia, cantidad, fecha_entrada y
    fecha_envio. Opcionales: archivo_pdf y estado (por defecto "pendiente").
    Lanza ValueError si algún dato no tiene sentido.
    """
    _validar_pedido(datos)

    conexion = _conectar(ruta_bd)
    try:
        cursor = conexion.execute(
            """
            INSERT INTO pedidos
                (cliente, referencia, cantidad, fecha_entrada, fecha_envio,
                 archivo_pdf, estado, fecha_creacion)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                datos["cliente"].strip(),
                datos["referencia"].strip(),
                int(datos["cantidad"]),
                datos["fecha_entrada"],
                datos["fecha_envio"],
                datos.get("archivo_pdf"),
                datos.get("estado", "pendiente"),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        conexion.commit()
        return cursor.lastrowid
    finally:
        conexion.close()


def listar_pedidos(ruta_bd: str = None) -> list:
    """Devuelve todos los pedidos (lista de diccionarios), por fecha de envío."""
    conexion = _conectar(ruta_bd)
    try:
        filas = conexion.execute(
            "SELECT * FROM pedidos ORDER BY fecha_envio ASC, id ASC"
        ).fetchall()
        return [dict(fila) for fila in filas]
    finally:
        conexion.close()


def obtener_pedido(id_pedido: int, ruta_bd: str = None):
    """Devuelve un pedido (diccionario) o None si no existe."""
    conexion = _conectar(ruta_bd)
    try:
        fila = conexion.execute(
            "SELECT * FROM pedidos WHERE id = ?", (id_pedido,)
        ).fetchone()
        return dict(fila) if fila else None
    finally:
        conexion.close()


def actualizar_pedido(id_pedido: int, cambios: dict, ruta_bd: str = None) -> bool:
    """Modifica algunos campos de un pedido. Devuelve True si existía.

    "cambios" solo puede contener campos de CAMPOS_EDITABLES. Se vuelve a
    validar el pedido completo ya con los cambios aplicados.
    """
    campos_desconocidos = set(cambios) - set(CAMPOS_EDITABLES)
    if campos_desconocidos:
        raise ValueError(f"Campos no editables: {sorted(campos_desconocidos)}")

    actual = obtener_pedido(id_pedido, ruta_bd)
    if actual is None:
        return False

    # Se mezcla lo que había con lo nuevo y se valida el resultado final.
    pedido_nuevo = {**actual, **cambios}
    _validar_pedido(pedido_nuevo)

    if not cambios:
        return True

    asignaciones = ", ".join(f"{campo} = ?" for campo in cambios)
    valores = list(cambios.values()) + [id_pedido]

    conexion = _conectar(ruta_bd)
    try:
        # Los nombres de campo vienen de la lista cerrada de arriba (nunca
        # del usuario), y los valores van como parámetros "?".
        conexion.execute(f"UPDATE pedidos SET {asignaciones} WHERE id = ?", valores)
        conexion.commit()
        return True
    finally:
        conexion.close()


def guardar_prioridad(ids_en_orden: list, ruta_bd: str = None) -> None:
    """Guarda el orden manual: el primer id pasa a ser el 1, el segundo el 2..."""
    conexion = _conectar(ruta_bd)
    try:
        conexion.executemany(
            "UPDATE pedidos SET orden = ? WHERE id = ?",
            [(posicion, id_pedido) for posicion, id_pedido in enumerate(ids_en_orden, start=1)],
        )
        conexion.commit()
    finally:
        conexion.close()


def guardar_pedidos(lista: list, ruta_bd: str = None) -> int:
    """Guarda varios pedidos de golpe (todos o ninguno). Devuelve cuántos."""
    for datos in lista:
        _validar_pedido(datos)
    conexion = _conectar(ruta_bd)
    try:
        ahora = datetime.now().isoformat(timespec="seconds")
        conexion.executemany(
            "INSERT INTO pedidos (cliente, referencia, cantidad, fecha_entrada, fecha_envio, "
            "archivo_pdf, estado, fecha_creacion) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (d["cliente"].strip(), d["referencia"].strip(), int(d["cantidad"]), d["fecha_entrada"],
                 d["fecha_envio"], d.get("archivo_pdf"), d.get("estado", "pendiente"), ahora)
                for d in lista
            ],
        )
        conexion.commit()
        return len(lista)
    finally:
        conexion.close()


def eliminar_pedidos_simulados(ruta_bd: str = None) -> int:
    """Borra los pedidos de simulación (referencia que empieza por "SIM-")."""
    conexion = _conectar(ruta_bd)
    try:
        cursor = conexion.execute("DELETE FROM pedidos WHERE referencia LIKE 'SIM-%'")
        conexion.commit()
        return cursor.rowcount
    finally:
        conexion.close()


def aplicar_plan(asignacion: dict, orden_ids: list, ruta_bd: str = None) -> None:
    """Guarda un plan completo: máquina de cada pedido y prioridad 1..N."""
    conexion = _conectar(ruta_bd)
    try:
        posiciones = {id_pedido: pos for pos, id_pedido in enumerate(orden_ids, start=1)}
        conexion.executemany(
            "UPDATE pedidos SET maquina = ?, orden = ? WHERE id = ?",
            [(maquina, posiciones[i], i) for i, maquina in asignacion.items()],
        )
        conexion.commit()
    finally:
        conexion.close()


def restablecer_planificacion_automatica(ruta_bd: str = None) -> None:
    """Quita el orden y las máquinas manuales: vuelve el reparto automático."""
    conexion = _conectar(ruta_bd)
    try:
        conexion.execute("UPDATE pedidos SET orden = NULL, maquina = NULL")
        conexion.commit()
    finally:
        conexion.close()


def listar_maquinas(ruta_bd: str = None, semilla: list = None) -> list:
    """Devuelve las máquinas (lista de diccionarios con id, nombre, tipo,
    capacidad_diaria, dias_preparacion y activa).

    Si la tabla está vacía y se da "semilla" (las máquinas de
    configuracion.toml ya normalizadas), se cargan como punto de partida.
    """
    conexion = _conectar(ruta_bd)
    try:
        filas = conexion.execute("SELECT * FROM maquinas ORDER BY id").fetchall()
        if not filas and semilla:
            for maquina in semilla:
                _validar_maquina(maquina)
                conexion.execute(
                    "INSERT INTO maquinas (nombre, tipo, capacidad_diaria, dias_preparacion, activa) "
                    "VALUES (?, ?, ?, ?, ?)",
                    _valores_maquina(maquina),
                )
            conexion.commit()
            filas = conexion.execute("SELECT * FROM maquinas ORDER BY id").fetchall()
        return [{**dict(fila), "activa": bool(fila["activa"])} for fila in filas]
    finally:
        conexion.close()


def guardar_maquina(datos: dict, ruta_bd: str = None) -> int:
    """Añade una máquina nueva y devuelve su id (ValueError si no es válida)."""
    _validar_maquina(datos)
    conexion = _conectar(ruta_bd)
    try:
        try:
            cursor = conexion.execute(
                "INSERT INTO maquinas (nombre, tipo, capacidad_diaria, dias_preparacion, activa) "
                "VALUES (?, ?, ?, ?, ?)",
                _valores_maquina(datos),
            )
        except sqlite3.IntegrityError:
            raise ValueError(f"Ya existe una máquina llamada «{datos['nombre'].strip()}».")
        conexion.commit()
        return cursor.lastrowid
    finally:
        conexion.close()


def actualizar_maquinas(maquinas: list, ruta_bd: str = None) -> None:
    """Guarda los cambios de varias máquinas existentes (cada una con su "id").

    Si se cambia el nombre de una máquina, los pedidos que tenían fijada la
    antigua pasan a la nueva. Se valida todo antes de guardar nada.
    """
    nombres = [str(m.get("nombre", "")).strip() for m in maquinas]
    for maquina in maquinas:
        _validar_maquina(maquina)
    if len(set(n.lower() for n in nombres)) != len(nombres):
        raise ValueError("Dos máquinas no pueden tener el mismo nombre.")

    conexion = _conectar(ruta_bd)
    try:
        antiguos = {f["id"]: f["nombre"] for f in conexion.execute("SELECT id, nombre FROM maquinas")}
        # Dos pasos con nombres temporales: permite intercambiar nombres sin
        # chocar con la restricción de nombre único.
        for maquina in maquinas:
            conexion.execute("UPDATE maquinas SET nombre = ? WHERE id = ?", (f"__tmp_{maquina['id']}", maquina["id"]))
        for maquina in maquinas:
            valores = _valores_maquina(maquina)
            conexion.execute(
                "UPDATE maquinas SET nombre = ?, tipo = ?, capacidad_diaria = ?, dias_preparacion = ?, activa = ? "
                "WHERE id = ?",
                (*valores, maquina["id"]),
            )
        # Los pedidos fijados a una máquina renombrada la siguen.
        for maquina in maquinas:
            antiguo, nuevo = antiguos.get(maquina["id"]), str(maquina["nombre"]).strip()
            if antiguo and antiguo != nuevo:
                conexion.execute("UPDATE pedidos SET maquina = ? WHERE maquina = ?", (f"__mv_{maquina['id']}", antiguo))
        for maquina in maquinas:
            conexion.execute(
                "UPDATE pedidos SET maquina = ? WHERE maquina = ?",
                (str(maquina["nombre"]).strip(), f"__mv_{maquina['id']}"),
            )
        conexion.commit()
    finally:
        conexion.close()


def eliminar_maquina(id_maquina: int, ruta_bd: str = None) -> bool:
    """Borra una máquina (siempre debe quedar al menos una). Sus pedidos
    fijados vuelven al reparto automático. Devuelve True si existía."""
    conexion = _conectar(ruta_bd)
    try:
        if conexion.execute("SELECT COUNT(*) FROM maquinas").fetchone()[0] <= 1:
            raise ValueError("Tiene que quedar al menos una máquina.")
        fila = conexion.execute("SELECT nombre FROM maquinas WHERE id = ?", (id_maquina,)).fetchone()
        if fila is None:
            return False
        conexion.execute("UPDATE pedidos SET maquina = NULL WHERE maquina = ?", (fila["nombre"],))
        conexion.execute("DELETE FROM maquinas WHERE id = ?", (id_maquina,))
        conexion.commit()
        return True
    finally:
        conexion.close()


def _valores_maquina(maquina: dict) -> tuple:
    return (
        str(maquina["nombre"]).strip(),
        str(maquina.get("tipo") or "").strip(),
        int(maquina["capacidad_diaria"]),
        int(maquina["dias_preparacion"]),
        1 if maquina.get("activa", True) else 0,
    )


def _validar_maquina(maquina: dict) -> None:
    if not str(maquina.get("nombre", "")).strip():
        raise ValueError("Cada máquina necesita un nombre.")
    try:
        capacidad = int(maquina.get("capacidad_diaria"))
        preparacion = int(maquina.get("dias_preparacion"))
    except (TypeError, ValueError):
        raise ValueError("La capacidad y los días de preparación deben ser números enteros.")
    if capacidad <= 0:
        raise ValueError("La capacidad diaria debe ser mayor que 0.")
    if preparacion < 0:
        raise ValueError("Los días de preparación no pueden ser negativos.")


def eliminar_pedido(id_pedido: int, ruta_bd: str = None) -> bool:
    """Borra un pedido. Devuelve True si existía. No borra el PDF del disco."""
    conexion = _conectar(ruta_bd)
    try:
        cursor = conexion.execute("DELETE FROM pedidos WHERE id = ?", (id_pedido,))
        conexion.commit()
        return cursor.rowcount > 0
    finally:
        conexion.close()


def cargar_pedidos_de_ejemplo(ruta_bd: str = None) -> int:
    """Carga unos pedidos INVENTADOS para la demo. Devuelve cuántos ha añadido.

    Solo actúa si la tabla está vacía, para no duplicar pedidos si se llama
    dos veces. Se sustituirán por pedidos reales de GraphyCems más adelante.
    """
    if listar_pedidos(ruta_bd):
        return 0

    for pedido in PEDIDOS_DE_EJEMPLO:
        guardar_pedido(pedido, ruta_bd)
    return len(PEDIDOS_DE_EJEMPLO)


def _validar_pedido(datos: dict) -> None:
    """Comprueba que los datos de un pedido tienen sentido (si no, ValueError)."""
    for campo in ("cliente", "referencia"):
        if not str(datos.get(campo, "")).strip():
            raise ValueError(f"El campo '{campo}' no puede estar vacío.")

    try:
        cantidad = int(datos.get("cantidad"))
    except (TypeError, ValueError):
        raise ValueError("La 'cantidad' debe ser un número entero.")
    if cantidad <= 0:
        raise ValueError("La 'cantidad' debe ser mayor que 0.")

    fechas = {}
    for campo in ("fecha_entrada", "fecha_envio"):
        try:
            fechas[campo] = date.fromisoformat(str(datos.get(campo)))
        except ValueError:
            raise ValueError(f"'{campo}' debe tener formato AAAA-MM-DD (ej. 2026-11-15).")
    if fechas["fecha_envio"] < fechas["fecha_entrada"]:
        raise ValueError("La fecha de envío no puede ser anterior a la de entrada.")

    orden = datos.get("orden")
    if orden is not None and (not isinstance(orden, int) or orden < 1):
        raise ValueError("'orden' debe ser un número entero a partir de 1.")

    if datos.get("estado", "pendiente") not in ESTADOS_VALIDOS:
        raise ValueError(f"'estado' debe ser uno de {ESTADOS_VALIDOS}.")


# Pedidos inventados para la demo: de pequeños (500) a muy grandes (20.000),
# con envíos entre mediados de octubre y mediados de noviembre de 2026. Los
# dos primeros ya están terminados y el último es urgente a propósito.
PEDIDOS_DE_EJEMPLO = [
    {
        "cliente": "Editorial Pirineos",
        "referencia": "PED-001 Novela de bolsillo",
        "cantidad": 500,
        "fecha_entrada": "2026-10-05",
        "fecha_envio": "2026-10-15",
        "estado": "terminado",  # ya entregado: no genera avisos
    },
    {
        "cliente": "Librería Central",
        "referencia": "PED-002 Catálogo de otoño",
        "cantidad": 3000,
        "fecha_entrada": "2026-10-06",
        "fecha_envio": "2026-10-20",
        "estado": "terminado",
    },
    {
        "cliente": "Ayuntamiento de Calatayud",
        "referencia": "PED-003 Programa de fiestas",
        "cantidad": 8000,
        "fecha_entrada": "2026-10-07",
        "fecha_envio": "2026-10-28",
    },
    {
        "cliente": "Editorial Moncayo",
        "referencia": "PED-004 Libro de texto 1º ESO",
        "cantidad": 20000,
        "fecha_entrada": "2026-10-08",
        "fecha_envio": "2026-11-06",
    },
    {
        "cliente": "Grupo Educa",
        "referencia": "PED-005 Cuadernos de actividades",
        "cantidad": 12000,
        "fecha_entrada": "2026-10-08",
        "fecha_envio": "2026-11-10",
    },
    {
        "cliente": "Bodegas del Ebro",
        "referencia": "PED-006 Folletos promocionales",
        "cantidad": 1500,
        "fecha_entrada": "2026-10-09",
        "fecha_envio": "2026-11-15",
    },
    {
        # Pedido apretado a propósito: sirve para enseñar un aviso de
        # "No llega" en la demo.
        "cliente": "Cartelería Aragón",
        "referencia": "PED-007 Carteles de feria (urgente)",
        "cantidad": 15000,
        "fecha_entrada": "2026-10-20",
        "fecha_envio": "2026-10-30",
    },
]
