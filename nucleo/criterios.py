"""
Criterios de lectura: cómo trabaja la planta, dicho por alguien de la planta.

Qué es un criterio de lectura y qué no es
------------------------------------------
Una **decisión** resuelve una incidencia de un pedido: «en la 42653 se aceptan
250 g». Queda en `memoria.py`, con su pedido, su autor y su motivo.

Un **criterio de lectura** no resuelve ningún pedido: dice cómo hay que leer
los documentos de todos. El ejemplo es el de Rubén sobre el hendido (correo de
Fabián del 06/11/2026): «el hendido es lo habitual, y la orden indica
expresamente cuándo va *sin hendidos*». Con eso, una orden que no menciona el
hendido no está callando nada: está diciendo «se hiende», como siempre.

Son dos cosas distintas y por eso van en dos ficheros. Si el criterio se
guardara como una decisión más, sólo valdría para el pedido en que se tomó; y
si una decisión se guardara como criterio, una excepción de un martes se
convertiría en la forma de leer todos los pedidos.

Quién lo dice
-------------
Un criterio sin fuente es una suposición del sistema. Por eso se guarda
siempre quién lo afirmó, cuándo y por qué medio, y se enseña cada vez que el
criterio evita una alerta: «no se avisa porque Rubén dijo…», con su fecha.

Se retira, no se borra
----------------------
Si la planta cambia de forma de trabajar, el criterio se retira y queda en el
fichero marcado como retirado. Así se puede saber por qué un pedido de octubre
no avisó y uno de diciembre sí.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from nucleo import almacen

RUTA = Path(__file__).resolve().parent.parent / "demo" / "datos" / "criterios.json"

# Los criterios que el sistema sabe aplicar. Un criterio que se pudiera escribir
# en texto libre y que nadie leyera sería decoración: cada uno de éstos cambia
# de verdad una comprobación, y la comprobación lo cita.
CONOCIDOS = {
    "hendido_por_defecto": {
        "campo": "hendido",
        "enunciado": ("El hendido es lo habitual: si la orden de fabricación no "
                      "lo menciona, se hiende. La orden indica expresamente "
                      "«sin hendidos» cuando no se hace."),
    },
}


def _ahora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def cargar(ruta=None):
    ruta = Path(ruta or RUTA)
    remoto = almacen.leer_lista("criterios", ruta, RUTA)
    if remoto is not None:
        return remoto
    if not ruta.is_file():
        return []
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return datos if isinstance(datos, list) else []


def _escribir(registros, ruta=None):
    ruta = Path(ruta or RUTA)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(registros, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    almacen.guardar_lista("criterios", ruta, RUTA, registros)


def activo(clave, ruta=None):
    """El criterio vigente con esa clave, o None si no hay ninguno."""
    vivos = [r for r in cargar(ruta)
             if r.get("clave") == clave and not r.get("retirado")]
    return vivos[-1] if vivos else None


def activos(ruta=None):
    return [r for r in cargar(ruta) if not r.get("retirado")]


def guardar(clave, fuente, registrado_por, enunciado=None, ruta=None,
            origen=None):
    """
    Incorpora un criterio de lectura. Devuelve lo guardado.

    `fuente` es un diccionario con quién lo afirma (`quien`), cuándo (`fecha`)
    y de dónde sale (`medio`, `cita`). Sin `quien` no se guarda: un criterio que
    no dice de quién es no se puede contrastar con nadie.

    Si ya había uno vivo con la misma clave, se retira y queda el nuevo como
    versión siguiente.
    """
    if clave not in CONOCIDOS:
        raise ValueError(f"Criterio desconocido: {clave!r}. El sistema sólo "
                         f"guarda criterios que sabe aplicar.")
    fuente = {k: (str(v).strip() if v is not None else "")
              for k, v in (fuente or {}).items()}
    if not fuente.get("quien"):
        raise ValueError("Falta quién lo afirma. Un criterio sin fuente es una "
                         "suposición del sistema.")
    registros = cargar(ruta)
    version = 1
    for r in registros:
        if r.get("clave") == clave and not r.get("retirado"):
            r["retirado"] = _ahora()
            r["retirado_por"] = registrado_por
            version = (r.get("version") or 1) + 1
    nuevo = {
        "clave": clave,
        "campo": CONOCIDOS[clave]["campo"],
        "enunciado": (enunciado or "").strip() or CONOCIDOS[clave]["enunciado"],
        "fuente": fuente,
        "registrado_por": registrado_por,
        "cuando": _ahora(),
        "version": version,
        # De qué incidencia salió, si salió de una. Sirve para contarlo: «se
        # aprendió atendiendo el hendido de la O.F. 42653».
        "origen": origen,
        "retirado": None,
    }
    registros.append(nuevo)
    _escribir(registros, ruta)
    return nuevo


def retirar(clave, quien, ruta=None):
    """Retira el criterio vivo con esa clave. Devuelve True si había alguno."""
    registros = cargar(ruta)
    hubo = False
    for r in registros:
        if r.get("clave") == clave and not r.get("retirado"):
            r["retirado"] = _ahora()
            r["retirado_por"] = quien
            hubo = True
    if hubo:
        _escribir(registros, ruta)
    return hubo


def olvidar(ruta=None):
    """Vacía el fichero (lo deja con `[]`, por el mismo motivo que la memoria)."""
    _escribir([], ruta)


def cita(criterio):
    """Una línea con quién lo dijo y cuándo, para enseñar junto al resultado."""
    if not criterio:
        return ""
    f = criterio.get("fuente") or {}
    partes = [f.get("quien") or "—"]
    if f.get("fecha"):
        partes.append(f["fecha"])
    if f.get("medio"):
        partes.append(f["medio"])
    return " · ".join(partes)
