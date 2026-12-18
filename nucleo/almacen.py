"""
Dónde se guardan los datos que tienen que sobrevivir a un reinicio.

**El código vive en GitHub; los datos, no.** Hasta ahora las decisiones de la
consola, los criterios, el histórico de errores, el historial de evaluaciones y
la caché de la IA se escribían como ficheros en el disco del servidor de
Streamlit. Ese disco se vacía cada vez que la aplicación se reinicia (al subir un
cambio, al dormirse por falta de visitas, por mantenimiento), así que todo lo
decidido desaparecía.

Este módulo guarda esos datos en Supabase, una base de datos PostgreSQL alojada,
cuando la aplicación tiene sus credenciales en los «secrets»:

    SUPABASE_URL = "https://xxxxxxxx.supabase.co"
    SUPABASE_KEY = "sb_secret_…"   (la «secret key»; vale también la antigua service_role)

Sin credenciales, todo sigue como antes: ficheros en el disco. La aplicación no
depende de Supabase para funcionar; depende de Supabase para recordar.

Diseño, a propósito sencillo: **una sola tabla clave → documento JSON**
(`datos_app`). Cada antiguo fichero es una fila: `memoria`, `criterios`,
`historico_errores`, `historial/<módulo>`, `cache_llm/<huella>`. Así el paso de
fichero a base de datos no obliga a rediseñar ningún módulo, y la tabla se crea
con una sola instrucción SQL (ver `referencia/supabase_tablas.sql`).

Reglas:
- Se escribe **siempre** también en el fichero local. Si Supabase falla, la
  sesión sigue funcionando y el fallo se enseña en la barra lateral; nunca se
  pierde una decisión en silencio.
- Se lee primero de Supabase; si la clave no existe allí, del fichero (que en
  un arranque limpio es la versión del repositorio: la semilla).
- Hay una copia en memoria por proceso: la consola relee la memoria muchas veces
  en cada pantalla, y una petición de red por lectura la haría lenta. La copia
  es coherente porque todas las escrituras pasan por este mismo proceso.
- Solo se sube a Supabase lo que está en las rutas por defecto de la app. Una
  prueba que trabaja sobre una carpeta temporal nunca toca la base de datos.
"""

import json
import threading

TABLA = "datos_app"
TIEMPO_MAX = 8          # segundos por petición

_URL = None
_CLAVE = None
_COPIA = {}             # clave -> valor (o _NADA si se sabe que no existe)
_NADA = object()
_CERROJO = threading.Lock()
ULTIMO_ERROR = None     # texto del último fallo, para enseñarlo
ESCRITURAS = 0
LECTURAS_RED = 0


def configurar(url=None, clave=None):
    """Llamado una vez al arrancar, con los «secrets». Sin ellos, desactivado."""
    global _URL, _CLAVE
    _URL = (url or "").strip().rstrip("/") or None
    _CLAVE = (clave or "").strip() or None
    _COPIA.clear()


def activo():
    return bool(_URL and _CLAVE)


def estado():
    """Una línea para la barra lateral."""
    if not activo():
        return ("ficheros", "Datos en el disco del servidor: se borran al reiniciar")
    if ULTIMO_ERROR:
        return ("error", f"Supabase con fallos: {ULTIMO_ERROR}")
    return ("supabase", "Datos guardados en Supabase")


# ---------------------------------------------------------------------------
# Peticiones (API REST de Supabase, sin dependencias nuevas)
# ---------------------------------------------------------------------------

def _cabeceras(extra=None):
    # Las claves nuevas de Supabase (sb_secret_…) no son JWT y van solo en
    # «apikey». La antigua service_role sí es un JWT y admite además Bearer.
    h = {"apikey": _CLAVE, "Content-Type": "application/json"}
    if _CLAVE.startswith("eyJ"):
        h["Authorization"] = f"Bearer {_CLAVE}"
    h.update(extra or {})
    return h


def _peticion(metodo, params=None, cuerpo=None, extra=None):
    import requests      # viene con streamlit; importado aquí para no cargarlo sin uso
    r = requests.request(metodo, f"{_URL}/rest/v1/{TABLA}", params=params,
                         data=None if cuerpo is None else json.dumps(cuerpo, ensure_ascii=False).encode("utf-8"),
                         headers=_cabeceras(extra), timeout=TIEMPO_MAX)
    if r.status_code >= 300:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:160]}")
    return r


def _anotar_error(e):
    global ULTIMO_ERROR
    ULTIMO_ERROR = str(e)[:200]


# ---------------------------------------------------------------------------
# Lo que usan los módulos
# ---------------------------------------------------------------------------

def leer(clave):
    """El valor guardado en Supabase, o None si no hay (o si no está activo)."""
    global LECTURAS_RED, ULTIMO_ERROR
    if not activo():
        return None
    with _CERROJO:
        if clave in _COPIA:
            v = _COPIA[clave]
            return None if v is _NADA else v
    try:
        r = _peticion("GET", params={"clave": f"eq.{clave}", "select": "valor"})
        LECTURAS_RED += 1
        filas = r.json()
        valor = filas[0]["valor"] if filas else None
        ULTIMO_ERROR = None
    except Exception as e:
        _anotar_error(e)
        return None      # sin red, el llamante cae al fichero
    with _CERROJO:
        _COPIA[clave] = _NADA if valor is None else valor
    return valor


def escribir(clave, valor):
    """Guarda (o sustituye) el valor. Devuelve True si llegó a Supabase."""
    global ESCRITURAS, ULTIMO_ERROR
    if not activo():
        return False
    with _CERROJO:
        _COPIA[clave] = valor
    try:
        _peticion("POST", params={"on_conflict": "clave"},
                  cuerpo=[{"clave": clave, "valor": valor}],
                  extra={"Prefer": "resolution=merge-duplicates,return=minimal"})
        ESCRITURAS += 1
        ULTIMO_ERROR = None
        return True
    except Exception as e:
        _anotar_error(e)
        return False


def borrar_prefijo(prefijo):
    """Borra todas las claves que empiezan por el prefijo (p. ej. «cache_llm/»)."""
    if not activo():
        return False
    with _CERROJO:
        for k in [k for k in _COPIA if k.startswith(prefijo)]:
            del _COPIA[k]
    try:
        _peticion("DELETE", params={"clave": f"like.{prefijo}*"})
        return True
    except Exception as e:
        _anotar_error(e)
        return False


def comprobar():
    """Prueba la conexión de verdad: escribe y lee una fila de control."""
    if not activo():
        return False, "Supabase no está configurado en los «secrets»."
    from datetime import datetime, timezone
    marca = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _CERROJO:
        _COPIA.pop("_comprobacion", None)
    if not escribir("_comprobacion", {"hora": marca}):
        return False, f"No se pudo escribir: {ULTIMO_ERROR}"
    with _CERROJO:
        _COPIA.pop("_comprobacion", None)
    leido = leer("_comprobacion")
    if not leido or leido.get("hora") != marca:
        return False, f"Se escribió pero no se pudo leer: {ULTIMO_ERROR or 'valor distinto'}"
    return True, f"Conexión correcta ({marca})."


# ---------------------------------------------------------------------------
# Ayuda para los módulos que antes guardaban un fichero JSON
# ---------------------------------------------------------------------------

def leer_lista(clave, ruta, por_defecto):
    """
    Lista guardada bajo `clave` si la ruta es la de la app y Supabase está
    activo; si no, None (y el llamante lee su fichero como siempre).
    """
    if not (activo() and _misma_ruta(ruta, por_defecto)):
        return None
    v = leer(clave)
    return v if isinstance(v, list) else None


def guardar_lista(clave, ruta, por_defecto, valor):
    if activo() and _misma_ruta(ruta, por_defecto):
        escribir(clave, valor)


def _misma_ruta(ruta, por_defecto):
    try:
        from pathlib import Path
        return Path(ruta).resolve() == Path(por_defecto).resolve()
    except Exception:
        return False
