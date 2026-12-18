"""
Comprueba la persistencia en Supabase sin conectarse a Supabase:
`python prueba_almacen.py`.

Sustituye la petición de red por una tabla en memoria que se comporta como la de
Supabase (insertar o sustituir, leer por clave, borrar por prefijo). Lo que se
comprueba es lo que importa para la memoria: que lo decidido en la consola
sobrevive a un «reinicio» —disco vacío y proceso nuevo— y que sin credenciales
la aplicación sigue funcionando con ficheros, como siempre.
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

from nucleo import almacen, criterios, historial, llm, memoria
from modulos import errores_precedentes as EP

fallos = []


def comprobar(cond, titulo):
    print(f"  {'OK  ' if cond else 'FALLA'}  {titulo}")
    if not cond:
        fallos.append(titulo)


# --- Supabase simulado -------------------------------------------------------
TABLA = {}
PETICIONES = []


class Respuesta:
    def __init__(self, datos=None, codigo=200):
        self.status_code, self._datos, self.text = codigo, datos, json.dumps(datos)

    def json(self):
        return self._datos


def falsa(metodo, params=None, cuerpo=None, extra=None):
    PETICIONES.append(metodo)
    if metodo == "GET":
        clave = params["clave"][3:]
        return Respuesta([{"valor": TABLA[clave]}] if clave in TABLA else [])
    if metodo == "POST":
        for fila in cuerpo:
            TABLA[fila["clave"]] = json.loads(json.dumps(fila["valor"]))
        return Respuesta(None, 201)
    if metodo == "DELETE":
        pre = params["clave"][5:-1]
        for k in [k for k in TABLA if k.startswith(pre)]:
            del TABLA[k]
        return Respuesta(None, 204)


def reinicio():
    """Lo que pasa en Streamlit Cloud: disco limpio y proceso nuevo."""
    for ruta in (memoria.RUTA, criterios.RUTA, EP.RUTA_HISTORICO):
        ruta.write_text("[]\n", encoding="utf-8")
    shutil.rmtree(historial.CARPETA, ignore_errors=True)
    llm._CACHE.clear()
    shutil.rmtree(llm.CARPETA_CACHE, ignore_errors=True)
    almacen._COPIA.clear()


copias = {r: r.read_text(encoding="utf-8") for r in (memoria.RUTA, criterios.RUTA, EP.RUTA_HISTORICO) if r.exists()}
cache_original = llm.CARPETA_CACHE
llm.CARPETA_CACHE = Path(tempfile.mkdtemp()) / "cache"
historial_original = historial.CARPETA
historial.CARPETA = Path(tempfile.mkdtemp()) / "historial"

try:
    print("\nSin credenciales: todo sigue en ficheros")
    almacen.configurar(None, None)
    comprobar(not almacen.activo(), "Supabase desactivado sin secrets")
    comprobar(almacen.estado()[0] == "ficheros", "La barra lateral avisa de que los datos se borran al reiniciar")
    memoria.olvidar()
    memoria.registrar({"campo": "gramaje_cubierta", "valor_cliente": 260, "valor_orden": 250,
                       "etiqueta": "42653"}, "dar_por_buena", "dir.jefe", "42653",
                      justificacion="aprobado", es_criterio=True)
    comprobar(len(memoria.cargar()) == 1, "La decisión se guarda en el fichero")
    memoria.olvidar()

    print("\nCon Supabase (simulado)")
    almacen.configurar("https://ejemplo.supabase.co", "clave-de-prueba")
    almacen._peticion = falsa
    comprobar(almacen.activo(), "Supabase activo con secrets")
    ok, msg = almacen.comprobar()
    comprobar(ok, f"El botón «Comprobar conexión» funciona ({msg})")

    memoria.registrar({"campo": "gramaje_cubierta", "valor_cliente": 260, "valor_orden": 250,
                       "etiqueta": "42653"}, "dar_por_buena", "dir.jefe", "42653",
                      justificacion="aprobado", es_criterio=True)
    criterios._escribir([{"clave": "hendido_por_defecto", "fuente": {"quien": "planta"}}])
    EP.registrar({"id_incidencia": "42653·gramaje_cubierta", "dato": "gramaje_cubierta"})
    historial.registrar({"id": "vigencia"},
                        {"fecha": "2026-12-02", "sujeto": "x",
                         "resumen": {"tasa": 1, "cobertura": 1, "pasa": 9, "no_pasa": 0}},
                        {"contraste": {"exhaustividad": 1, "precision": 1}, "casos": {}})
    llm._a_cache("huella-de-prueba", {"respuesta": 42})
    comprobar("memoria" in TABLA and len(TABLA["memoria"]) == 1, "La decisión llega a Supabase")
    comprobar("criterios" in TABLA, "Los criterios llegan a Supabase")
    comprobar("historico_errores" in TABLA, "El histórico de errores llega a Supabase")
    comprobar("historial/vigencia" in TABLA, "El historial de evaluaciones llega a Supabase")
    comprobar("cache_llm/huella-de-prueba" in TABLA, "La caché de la IA llega a Supabase")

    reinicio()
    comprobar(json.loads(memoria.RUTA.read_text()) == [], "Tras el reinicio el disco está vacío")
    comprobar(len(memoria.cargar()) == 1, "…y la decisión sigue ahí, leída de Supabase")
    comprobar(criterios.activo("hendido_por_defecto") is not None, "El criterio sigue ahí")
    comprobar(any(e["id_incidencia"] == "42653·gramaje_cubierta" for e in EP.cargar_historico()),
              "El histórico de errores sigue ahí (junto a la semilla)")
    comprobar(len(historial.leer("vigencia")) == 1, "El historial de evaluaciones sigue ahí")
    comprobar(llm._de_cache("huella-de-prueba") == {"respuesta": 42}, "La respuesta de IA ya pagada sigue ahí")

    antes = len(PETICIONES)
    for _ in range(50):
        memoria.cargar()
    comprobar(len(PETICIONES) == antes, "Releer 50 veces no hace 50 peticiones (copia en memoria)")

    memoria.olvidar()
    EP.olvidar()
    criterios.olvidar()
    comprobar(TABLA["memoria"] == [] and TABLA["historico_errores"] == [] and TABLA["criterios"] == [],
              "«Olvidar todo» vacía también Supabase")
    llm.vaciar_cache()
    comprobar(not any(k.startswith("cache_llm/") for k in TABLA), "Vaciar la caché la borra de Supabase")

    otra = Path(tempfile.mkdtemp()) / "memoria.json"
    memoria.registrar({"campo": "x", "valor_cliente": 1, "valor_orden": 2, "etiqueta": "t"},
                      "corregir", "a", "t", ruta=otra)
    comprobar(TABLA["memoria"] == [], "Una ruta distinta (pruebas) nunca toca Supabase")

    print("\nSi Supabase falla")

    def caida(*a, **k):
        raise ConnectionError("sin red")
    almacen._peticion = caida
    almacen._COPIA.clear()
    memoria.registrar({"campo": "cantidad", "valor_cliente": 3000, "valor_orden": 30000,
                       "etiqueta": "42805"}, "corregir", "dir.jefe", "42805")
    comprobar(len(json.loads(memoria.RUTA.read_text())) >= 1, "La decisión no se pierde: queda en el fichero")
    comprobar(almacen.estado()[0] == "error", "La barra lateral enseña el fallo")
finally:
    almacen.configurar(None, None)
    for r, t in copias.items():
        r.write_text(t, encoding="utf-8")
    llm.CARPETA_CACHE = cache_original
    historial.CARPETA = historial_original

print(f"\n{'Todo en verde' if not fallos else f'{len(fallos)} fallo(s)'}")
sys.exit(1 if fallos else 0)
