"""
Búsqueda de precedentes: las capas 1 y 2 del módulo de Álvaro, ejecutadas aquí.

Por qué esto vive en el evaluador
---------------------------------
Álvaro entregó el 27/09/2026 el esquema de GraphyCems y el prompt con el que
construyó su sistema, pero se quedó sin cuota de API y no pudo exportar ninguna
consulta. Sin salida suya, la consola no tenía nada que enseñar.

Lo que sí se puede hacer sin él: **sus capas 1 y 2 son deterministas y están
especificadas enteras en el fichero de configuración**. No hay que adivinar cómo
decide, está escrito. Así que aquí no se reproduce su criterio de memoria —que es
lo que se le reprocha a la pantalla de la cadena de validación de Mencía— sino
que **se ejecuta su configuración**, leída tal como la entregó.

La diferencia no es retórica y conviene poder defenderla: reproducir una regla es
mirar un vídeo y escribir lo que uno cree que hace el módulo; ejecutar una
configuración es correr el fichero que su autor ha entregado. Lo primero inventa,
lo segundo no. Y cuando llegue su exportación, el contraste es inmediato: mismos
parámetros, mismo corpus, dos ejecuciones que tienen que coincidir.

Lo que NO está aquí, a propósito
--------------------------------
- **La extracción.** Es suya y usa un modelo. La ficha que entra en estas
  funciones la calcula el evaluador por su cuenta leyendo los documentos, que es
  como funciona todo este bloque: no fiarse de lo que reporta el módulo.
- **La Capa 3**, la evaluación razonada. Llama a un modelo y él mismo declara que
  todavía no tiene vocabulario de artes gráficas.
- **Cualquier semántica.** Su diseño la descarta expresamente: midió el peso
  semántico, no discriminaba, y está a cero. No hay embeddings aquí ni los habrá.

Regla de oro del fichero
------------------------
**Ningún nombre de parámetro, ninguna tolerancia y ningún valor concreto aparece
en este código.** Todo sale del esquema. Es su requisito y además es lo que hace
que la rama valga para el día que GraphyCems cambie de criterio: se edita el
JSON, no esto.
"""

import json
import unicodedata
from pathlib import Path

RUTA_ESQUEMA = (Path(__file__).resolve().parent.parent / "referencia"
                / "esquema_similitud_graphycems.json")


class EsquemaInvalido(ValueError):
    """La configuración no se puede ejecutar, y se dice por qué."""


# ===========================================================================
# 1. El esquema
# ===========================================================================

def cargar_esquema(ruta=None):
    """Lee la configuración y comprueba que se puede ejecutar."""
    ruta = Path(ruta or RUTA_ESQUEMA)
    if not ruta.is_file():
        raise EsquemaInvalido(f"No está el esquema en {ruta}.")
    esquema = json.loads(ruta.read_text(encoding="utf-8"))
    parametros = esquema.get("parametros")
    if not parametros:
        raise EsquemaInvalido("El esquema no declara ningún parámetro.")
    for p in parametros:
        if not p.get("nombre") or p.get("tipo") not in ("categorico", "numerico"):
            raise EsquemaInvalido(
                f"Parámetro mal declarado: {p.get('nombre') or p!r}. "
                f"Cada uno necesita «nombre» y «tipo» categorico o numerico.")
        if p["tipo"] == "numerico" and not p.get("banda"):
            raise EsquemaInvalido(
                f"El parámetro numérico «{p['nombre']}» no declara banda de "
                f"tolerancia, así que no se puede decidir si dos valores están "
                f"cerca. Un numérico sin banda no se puede comparar.")
    _validar_pares(parametros)
    return esquema


def _validar_pares(parametros):
    """
    Un `par_sin_orden` sólo significa algo si los dos miembros se miden igual.

    Emparejar dos parámetros con bandas distintas produce una comparación que
    cambia de resultado según cuál de los dos valores llegue primero — y como
    el orden es justo lo que el par dice que da igual, el descarte saldría
    unas veces sí y otras no sobre los mismos dos documentos. Eso no se puede
    depurar mirando el resultado: se comprueba aquí y se dice por qué.
    """
    por_n = {p.get("nombre"): p for p in parametros}
    for p in parametros:
        par = p.get("par_sin_orden")
        if not par:
            continue
        otro = por_n.get(par.get("con"))
        if otro is None:
            raise EsquemaInvalido(
                f"«{p['nombre']}» se declara par sin orden con "
                f"«{par.get('con')}», que no existe en el esquema.")
        if p["tipo"] != "numerico" or otro["tipo"] != "numerico":
            raise EsquemaInvalido(
                f"El par sin orden «{p['nombre']}»/«{otro['nombre']}» sólo "
                f"vale entre numéricos: en un categórico no hay menor ni mayor.")
        if p.get("unidad") != otro.get("unidad"):
            raise EsquemaInvalido(
                f"El par sin orden «{p['nombre']}»/«{otro['nombre']}» mezcla "
                f"unidades ({p.get('unidad')} y {otro.get('unidad')}). "
                f"Intercambiar dos valores que no se miden igual no compara "
                f"nada.")
        if (p.get("banda") or {}) != (otro.get("banda") or {}):
            raise EsquemaInvalido(
                f"El par sin orden «{p['nombre']}»/«{otro['nombre']}» declara "
                f"bandas distintas. Con el orden dando igual, el descarte "
                f"dependería de cuál de los dos valores cayera en cuál lado.")
        if otro.get("par_sin_orden") and \
                (otro["par_sin_orden"] or {}).get("con") != p["nombre"]:
            raise EsquemaInvalido(
                f"«{otro['nombre']}» ya está emparejado con otro parámetro. "
                f"Un par sin orden tiene exactamente dos miembros.")


def pareja_de(esquema, nombre):
    """
    El otro miembro del par sin orden, y si este parámetro es el que lo declara.

    El par se declara una sola vez, en uno de los dos, así que hay que mirar en
    las dos direcciones: el declarante lo dice de sí mismo y el compañero se
    entera por él.
    """
    p = por_nombre(esquema, nombre)
    if p is None:
        return None, False
    par = p.get("par_sin_orden")
    if par and par.get("con"):
        return par["con"], True
    for otro in esquema["parametros"]:
        if (otro.get("par_sin_orden") or {}).get("con") == nombre:
            return otro["nombre"], False
    return None, False


def valores_a_comparar(esquema, parametro, consulta, candidata):
    """
    Los dos números que hay que enfrentar para este parámetro.

    Normalmente son los suyos y ya está. Cuando forma un par sin orden y los
    CUATRO valores constan, se enfrenta menor con menor y mayor con mayor: un
    presupuesto inglés escribe el formato alto × ancho y una orden de
    GraphyCems ancho × alto, y son los mismos milímetros del revés.

    Lo que no se toca es el dato. La ficha sigue diciendo lo que decía el
    documento —guardar siempre el menor como ancho convertiría un apaisado de
    verdad en vertical, y eso ya no se deshace—; lo que se ordena es la
    comparación, aquí y sólo aquí.

    Si a alguno de los dos lados le falta un valor del par, no hay pareja que
    ordenar y cada parámetro se compara con el suyo. Un dato ausente no
    descarta, y tampoco puede reordenar al otro.
    """
    nombre = parametro["nombre"]
    a, b = consulta.get(nombre), candidata.get(nombre)
    companero, es_declarante = pareja_de(esquema, nombre)
    if not companero:
        return a, b
    a2, b2 = consulta.get(companero), candidata.get(companero)
    if None in (a, b, a2, b2):
        return a, b
    escoger = min if es_declarante else max
    return escoger(float(a), float(a2)), escoger(float(b), float(b2))


def duros(esquema):
    return [p for p in esquema["parametros"] if p.get("dura")]


def blandos(esquema):
    return [p for p in esquema["parametros"] if not p.get("dura")]


def por_nombre(esquema, nombre):
    return next((p for p in esquema["parametros"] if p["nombre"] == nombre), None)


# ===========================================================================
# 2. Normalizar valores: del documento al vocabulario del esquema
# ===========================================================================

def _plano(s):
    s = unicodedata.normalize("NFKD", str(s or "").strip().lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def canonico(parametro, valor):
    """
    El valor canónico de un dato leído del documento, o None.

    Devolver None cuando el valor no está en la lista cerrada es la regla del
    propio esquema, y tiene una consecuencia que conviene tener presente: **un
    dato ausente no descarta**. Así que un alias que falte no produce un error
    visible, produce un candidato que pasa el filtro sin haber sido comprobado.
    Por eso `avisos_de_vocabulario` existe y por eso la interfaz lo enseña.
    """
    if valor is None or _plano(valor) in ("", "-", "—", "n/a", "none", "null"):
        return None
    if parametro["tipo"] == "numerico":
        try:
            return float(str(valor).replace(".", "").replace(",", ".")) \
                if isinstance(valor, str) else float(valor)
        except (TypeError, ValueError):
            return None

    texto = _plano(valor)
    # 1) ¿es ya un valor canónico?
    for v in parametro.get("valores_posibles") or []:
        if _plano(v) == texto:
            return v
    # 2) ¿es una de las formas en que aparece escrito en los documentos?
    for canon, alias in (parametro.get("grupos_compatibles") or {}).items():
        for a in alias:
            if _plano(a) == texto:
                return canon
    return None


def grupo_de(parametro, valor_canonico):
    """
    A qué grupo pertenece un valor. Un valor sin grupo sólo es compatible
    consigo mismo, que es la regla escrita en el esquema.
    """
    grupos = parametro.get("grupos_compatibles") or {}
    if valor_canonico in grupos:
        return valor_canonico
    for canon, alias in grupos.items():
        if valor_canonico in alias:
            return canon
    return None


def normalizar_ficha(esquema, ficha):
    """
    Pasa una ficha leída de un documento al vocabulario del esquema.

    Devuelve (ficha_canonica, avisos). Los avisos recogen lo que se ha perdido
    por no estar en una lista cerrada — que es exactamente lo que hay que
    pedirle al autor del esquema, no esconder.
    """
    fuera, avisos = {}, []
    for p in esquema["parametros"]:
        crudo = (ficha or {}).get(p["nombre"])
        valor = canonico(p, crudo)
        fuera[p["nombre"]] = valor
        if crudo not in (None, "") and valor is None and p["tipo"] == "categorico":
            avisos.append({
                "parametro": p["nombre"], "etiqueta": p["etiqueta"],
                "valor": crudo, "dura": bool(p.get("dura")),
                "motivo": (f"«{crudo}» no está en la lista cerrada de "
                           f"{p['etiqueta'].lower()}, así que se pierde. Y un "
                           f"dato ausente no descarta: este parámetro dejará "
                           f"pasar cualquier candidata sin comprobarse."),
            })
    return fuera, avisos


# ===========================================================================
# 3. Capa 1 — el filtro duro
# ===========================================================================

def _dentro_de_banda(parametro, a, b):
    """¿Están estos dos números dentro de la tolerancia declarada?"""
    banda = parametro.get("banda") or {}
    tipo = banda.get("tipo")
    margenes = []
    if tipo in ("absoluta", "mixta") and banda.get("absoluta") is not None:
        margenes.append(float(banda["absoluta"]))
    if tipo in ("porcentual", "mixta") and banda.get("porcentual") is not None:
        margenes.append(abs(float(a)) * float(banda["porcentual"]) / 100.0)
    if not margenes:
        return True, None
    # «mixta» acepta si cae dentro de la MÁS ANCHA, que es la que menos descarta.
    margen = max(margenes)
    return abs(float(a) - float(b)) <= margen, margen


def compatible(esquema, consulta, candidata):
    """
    ¿Sirve esta candidata? Devuelve (bool, motivo).

    El motivo lleva SIEMPRE los dos valores. No es depuración: es lo que
    convierte un descarte en información. Un descarte sin explicación parece un
    fallo del sistema, y a veces lo que revela es que el esquema está mal
    configurado — que es justo lo que ha pasado con el formato.
    """
    for p in duros(esquema):
        a, b = valores_a_comparar(esquema, p, consulta, candidata)
        if a is None or b is None:
            continue                      # un dato ausente no descarta
        if p["tipo"] == "numerico":
            ok, margen = _dentro_de_banda(p, a, b)
            if not ok:
                return False, {
                    "parametro": p["nombre"], "etiqueta": p["etiqueta"],
                    "valor_consulta": a, "valor_candidata": b,
                    "margen": margen, "unidad": p.get("unidad"),
                    "texto": (f'{p["etiqueta"]}: {_n(a)} contra {_n(b)}'
                              f'{" " + p["unidad"] if p.get("unidad") else ""}, '
                              f'y el margen admitido es de ±{_n(margen)}'
                              f'{" " + p["unidad"] if p.get("unidad") else ""}'),
                }
        elif p.get("filtrado") == "grupo_compatible":
            ga, gb = grupo_de(p, a) or a, grupo_de(p, b) or b
            if ga != gb:
                return False, _motivo_categorico(p, a, b)
        elif a != b:
            return False, _motivo_categorico(p, a, b)
    return True, None


def _motivo_categorico(p, a, b):
    return {"parametro": p["nombre"], "etiqueta": p["etiqueta"],
            "valor_consulta": a, "valor_candidata": b, "margen": None,
            "unidad": None,
            "texto": f'{p["etiqueta"]}: «{a}» contra «{b}», y tienen que coincidir'}


def _n(x):
    """Un número como se escribe, sin decimales de más."""
    try:
        f = float(x)
    except (TypeError, ValueError):
        return str(x)
    return str(int(f)) if f == int(f) else f"{f:g}"


# ===========================================================================
# 4. Capa 2 — la puntuación
# ===========================================================================

def cercania(parametro, a, b):
    """
    Entre 0 y 1, o None si no se puede comparar.

    En los categóricos, 1 si coinciden o comparten grupo, 0 si no. En los
    numéricos, 1 si son iguales y bajando hasta 0 en el borde de la banda. Lo
    que no se puede comparar devuelve None y **se excluye del promedio**: no
    cuenta como cero. Un hueco no es un desacuerdo.
    """
    if a is None or b is None:
        return None
    if parametro["tipo"] == "numerico":
        ok, margen = _dentro_de_banda(parametro, a, b)
        if not margen:
            return 1.0 if float(a) == float(b) else 0.0
        return max(0.0, 1.0 - abs(float(a) - float(b)) / float(margen))
    if parametro.get("filtrado") == "grupo_compatible":
        return 1.0 if (grupo_de(parametro, a) or a) == (grupo_de(parametro, b) or b) else 0.0
    return 1.0 if a == b else 0.0


def puntuar(esquema, consulta, candidata):
    """
    Devuelve (puntuacion, detalle). `detalle` lleva una línea por parámetro
    blando, con su cercanía o el motivo de que no se haya podido comparar.

    La puntuación es la media de lo comparable. No se normaliza contra el resto
    de candidatas: es la cercanía de ésta al pedido, y se puede leer sola.
    """
    detalle, valores = [], []
    for p in blandos(esquema):
        a, b = valores_a_comparar(esquema, p, consulta, candidata)
        c = cercania(p, a, b)
        detalle.append({
            "parametro": p["nombre"], "etiqueta": p["etiqueta"],
            "valor_consulta": a, "valor_candidata": b, "cercania": c,
            "comparable": c is not None,
            "motivo": None if c is not None else
                      ("no consta en el pedido" if a is None else
                       "no consta en la candidata"),
        })
        if c is not None:
            valores.append(c)
    return (round(sum(valores) / len(valores), 4) if valores else None), detalle


# ===========================================================================
# 5. La búsqueda completa
# ===========================================================================

def buscar(esquema, consulta, historico, tope=None):
    """
    Capa 1 + Capa 2 sobre un histórico de fichas. Devuelve un diccionario con
    `resultados`, `descartados` y el recuento.

    `historico` es una lista de {"id": ..., "nombre": ..., "ficha": {...}}.
    `consulta` es una ficha ya normalizada.

    Los descartados viajan enteros y con su motivo. La interfaz los enseña
    plegados; lo que no hace es esconderlos.
    """
    resultados, descartados = [], []
    for c in historico:
        ficha = c.get("ficha") or {}
        ok, motivo = compatible(esquema, consulta, ficha)
        if not ok:
            descartados.append({**{k: v for k, v in c.items() if k != "ficha"},
                                "motivo": motivo})
            continue
        punt, detalle = puntuar(esquema, consulta, ficha)
        resultados.append({**{k: v for k, v in c.items() if k != "ficha"},
                           "ficha": ficha, "puntuacion": punt,
                           "detalle": detalle})

    # Sin puntuación —ningún parámetro blando comparable— va al final: no es
    # que sea mala candidata, es que no se ha podido ordenar.
    resultados.sort(key=lambda r: (r["puntuacion"] is None,
                                   -(r["puntuacion"] or 0)))
    if tope:
        resultados = resultados[:tope]
    return {
        "resultados": resultados,
        "descartados": descartados,
        "n_candidatas": len(historico),
        "n_resultados": len(resultados),
        "n_descartados": len(descartados),
        # Con un solo superviviente no hay contra qué comparar la puntuación, y
        # eso se dice en vez de dar a entender que es «el mejor de muchos».
        "unico": len(resultados) == 1,
    }


def resumen_de_descartes(descartados):
    """Cuántos ha tirado cada parámetro. Es lo que delata un filtro mal puesto."""
    cuenta = {}
    for d in descartados:
        m = d.get("motivo") or {}
        clave = m.get("etiqueta") or m.get("parametro") or "sin motivo"
        cuenta[clave] = cuenta.get(clave, 0) + 1
    return dict(sorted(cuenta.items(), key=lambda kv: -kv[1]))
