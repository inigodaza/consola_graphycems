"""
Errores precedentes — el módulo de Álvaro Subias para GraphyCems.

Qué hace
--------
Cuando la auditoría detecta que el pedido y la orden de fabricación no
coinciden en un dato, este módulo busca en el histórico los errores parecidos
del pasado y los devuelve ordenados por parecido. Es distinto del módulo de
pedidos similares: aquél busca trabajos parecidos y no sabe nada de errores.

Se activa solo: la consola le pasa cada incidencia y la búsqueda se hace sin
que nadie pulse nada. No usa ningún modelo: reglas y cálculos.

Está escrito a partir de la especificación que mandó Álvaro el 23/11/2026, sin
inventar nada por encima. El esquema (qué filtra, qué puntúa y con qué
límites) vive en `referencia/esquema_errores_graphycems.json`, no aquí.

Cómo decide
-----------
Cinco parámetros por error, en dos grupos:

    Obligatorios (capa 1, filtran):  dato afectado · tipo de error
    Dan la nota  (capa 2, ordenan):  valor en el pedido · valor en la OF ·
                                     tamaño del error

No hay nota mínima: lo que decide si un caso sale son los obligatorios; la
nota sólo ordena. Y la nota es absoluta: la misma pareja da la misma nota se
busque desde un lado o desde el otro.

De dónde salen los datos
------------------------
· El error nuevo y el histórico: la auditoría de la consola. Cada incidencia
  que detecta entra sola en el histórico (`registrar`).
· Una semilla con los casos ya conocidos (`referencia/historico_errores_
  semilla.json`): la 42805 de Juan y los precedentes reales que enseña el
  vídeo de Álvaro. Si Álvaro manda su fichero de 35 incidencias en este mismo
  formato, se sustituye la semilla y no cambia nada más.
· La decisión de cada caso: el registro de validación (bloque de Mencía),
  cruzado por pedido y campo, que es el identificador común de la consola.
"""

import json
import re
from datetime import date, datetime, timezone
from pathlib import Path

from nucleo import almacen

RAIZ = Path(__file__).resolve().parent.parent
RUTA_ESQUEMA = RAIZ / "referencia" / "esquema_errores_graphycems.json"
RUTA_SEMILLA = RAIZ / "referencia" / "historico_errores_semilla.json"
RUTA_HISTORICO = RAIZ / "demo" / "datos" / "historico_errores.json"

# Los seis tipos, en el orden en que se comprueban: gana el primero que se
# cumple.
TIPOS = {
    "falta_en_of": "Dato que falta en la OF",
    "sobra_en_of": "Dato que sobra en la OF",
    "fecha_distinta": "Fecha distinta",
    "tecleo_numerico": "Tecleo numérico",
    "valor_distinto": "Valor distinto",
    "texto_distinto": "Valor no numérico distinto",
}

ETIQUETA_CAMPO = {
    "titulo": "título", "n_orden_cliente": "nº de pedido del cliente",
    "n_impresion": "nº de impresión", "referencia_cruzada": "ISBN",
    "cantidad": "cantidad", "paginas": "páginas", "formato": "formato",
    "papel_interior": "papel de interior", "papel_cubierta": "papel de cubierta",
    "papel_laminas": "papel de láminas", "gramaje_interior": "gramaje de interior",
    "gramaje_cubierta": "gramaje de cubierta", "sentido_fibra": "sentido de fibra",
    "encuadernacion": "encuadernación", "color_impresion": "color de impresión",
    "acabado": "acabado (hendido)", "fecha_entrega": "fecha de entrega",
    "direccion_entrega": "dirección de entrega", "embalaje": "embalaje",
    "reparto_destinos": "reparto de destinos", "copias_avanzadas": "copias avanzadas",
    "certificacion": "certificación",
}


# ---------------------------------------------------------------------------
# Esquema e histórico
# ---------------------------------------------------------------------------

def cargar_esquema(ruta=None):
    return json.loads(Path(ruta or RUTA_ESQUEMA).read_text(encoding="utf-8"))


def _leer_lista(ruta):
    ruta = Path(ruta)
    if not ruta.is_file():
        return []
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    if isinstance(datos, dict):
        datos = datos.get("errores") or []
    return datos if isinstance(datos, list) else []


def cargar_historico(ruta_semilla=None, ruta=None):
    """La semilla más lo que la consola ha ido registrando. Sin duplicados."""
    vistos, salida = set(), []
    for e in _leer_lista(ruta_semilla or RUTA_SEMILLA) + _historico(ruta):
        if e.get("id_incidencia") in vistos:
            continue
        vistos.add(e.get("id_incidencia"))
        salida.append(e)
    return salida


def _historico(ruta=None):
    """Lo registrado por la consola: de Supabase si está activo, si no del fichero."""
    ruta = Path(ruta or RUTA_HISTORICO)
    remoto = almacen.leer_lista("historico_errores", ruta, RUTA_HISTORICO)
    return remoto if remoto is not None else _leer_lista(ruta)


def registrar(error, ruta=None):
    """
    Guarda una incidencia en el histórico si no estaba. Devuelve True si es
    nueva. Es lo que hace que cada error detectado sirva de precedente al
    siguiente sin que nadie lo copie a mano.
    """
    ruta = Path(ruta or RUTA_HISTORICO)
    actuales = _historico(ruta)
    if any(e.get("id_incidencia") == error.get("id_incidencia") for e in actuales):
        return False
    actuales.append(error)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(actuales, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    almacen.guardar_lista("historico_errores", ruta, RUTA_HISTORICO, actuales)
    return True


def olvidar(ruta=None):
    """Vacía lo registrado por la consola (la semilla no se toca)."""
    ruta = Path(ruta or RUTA_HISTORICO)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("[]\n", encoding="utf-8")
    almacen.guardar_lista("historico_errores", ruta, RUTA_HISTORICO, [])


def desde_alarma(alarma, contexto=None, esquema=None):
    """
    La incidencia de la consola, en el formato que pide Álvaro.

    El identificador de incidencia es el de la consola (pedido·campo), el mismo
    con el que se guarda la decisión: es lo que permite juntar el error, sus
    documentos y lo que se decidió.
    """
    esquema = esquema or cargar_esquema()
    p = alarma["principal"]
    campo, unidad = (esquema.get("desde_la_consola") or {}).get(
        p["campo"], [p["campo"], ""])
    contexto = contexto or {}
    refs = contexto.get("referencias") or []
    n_pedido = next((r for r in refs if re.match(r"[A-Z]{2,}-", str(r))), None)
    docs = {d.get("tipo"): d.get("nombre") for d in alarma.get("documentos") or []}
    return {
        "id_incidencia": alarma["id"],
        "id_encargo": str(alarma.get("orden_de_fabricacion") or alarma["etiqueta"]),
        "n_pedido": n_pedido,
        "campo": campo,
        "valor_pedido": p.get("valor_cliente"),
        "valor_of": p.get("valor_orden"),
        "unidad": unidad,
        "titulo": contexto.get("producto"),
        "cliente": contexto.get("cliente"),
        "documentos": {"pedido": docs.get("pedido_cliente") or docs.get("presupuesto"),
                       "of": docs.get("orden")},
        # Para cruzar con el registro de decisiones de la consola.
        "pedido_consola": alarma["etiqueta"],
        "campo_consola": p["campo"],
        "origen": "consola",
        "detectado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


# ---------------------------------------------------------------------------
# Limpieza de valores
# ---------------------------------------------------------------------------

_FECHA_ISO = re.compile(r"^\s*(\d{4})-(\d{1,2})-(\d{1,2})\s*$")
_FECHA_ES = re.compile(r"^\s*(\d{1,2})/(\d{1,2})/(\d{2,4})\s*$")


def _vacio(v):
    return v is None or (isinstance(v, str) and not v.strip()) or (
        isinstance(v, str) and v.strip().lower() in ("no lo menciona", "—", "-"))


def a_fecha(v):
    if isinstance(v, date):
        return v
    m = _FECHA_ISO.match(str(v or ""))
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = _FECHA_ES.match(str(v or ""))
    if m:
        a = int(m[3]) + (2000 if len(m[3]) == 2 else 0)
        return date(a, int(m[2]), int(m[1]))
    return None


def a_numero(v):
    """«2.500», «2 500», «2500 ej.» y 2500 son el mismo número. None si no lo es."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    t = str(v or "").strip().lower()
    t = re.sub(r"\s*(g|gsm|gr|ej\.?|ejemplares|p[aá]ginas|pp|mm)\s*$", "", t)
    t = t.replace(" ", "").replace(" ", "")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")
    t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def formato_normal(v):
    """148 × 210, 210x148 y «210 x 148 mm» son el mismo formato: 148x210."""
    nums = re.findall(r"\d+(?:[.,]\d+)?", str(v or ""))
    if len(nums) == 2:
        a, b = sorted(float(n.replace(",", ".")) for n in nums)
        return f"{a:g}x{b:g}"
    return None


def limpio(v, campo=None, unidad=None):
    """El valor como se compara: número, fecha, formato ordenado o texto plano."""
    if _vacio(v):
        return None
    if unidad == "fecha" or campo == "fecha_entrega":
        f = a_fecha(v)
        if f:
            return f
    if campo == "formato":
        f = formato_normal(v)
        if f:
            return f
    n = a_numero(v)
    if n is not None:
        return n
    f = a_fecha(v)
    if f:
        return f
    return " ".join(str(v).lower().split())


# ---------------------------------------------------------------------------
# Tipo y tamaño del error
# ---------------------------------------------------------------------------

def _cifras(n):
    return sorted(str(int(n))) if float(n).is_integer() else None


def tipo_error(error):
    """Cómo es la diferencia. Gana el primero que se cumple, en este orden."""
    a = limpio(error.get("valor_pedido"), error.get("campo"), error.get("unidad"))
    b = limpio(error.get("valor_of"), error.get("campo"), error.get("unidad"))
    if a is not None and b is None:
        return "falta_en_of"
    if a is None and b is not None:
        return "sobra_en_of"
    if isinstance(a, date) and isinstance(b, date):
        return "fecha_distinta"
    if isinstance(a, float) and isinstance(b, float):
        if a != b and a and b:
            if _cifras(a) and _cifras(a) == _cifras(b):
                return "tecleo_numerico"
            mayor, menor = max(a, b), min(a, b)
            if any(abs(mayor - menor * k) < 1e-9 for k in (10, 100, 1000)):
                return "tecleo_numerico"
        return "valor_distinto"
    return "texto_distinto"


def tamano(error):
    """
    Cuánto se aleja la OF del pedido: % con signo para números, días para
    fechas, None si no tiene sentido (textos, datos que faltan).
    """
    t = tipo_error(error)
    a = limpio(error.get("valor_pedido"), error.get("campo"), error.get("unidad"))
    b = limpio(error.get("valor_of"), error.get("campo"), error.get("unidad"))
    if t == "fecha_distinta":
        return (b - a).days
    if t in ("tecleo_numerico", "valor_distinto") and a:
        return (b - a) / a * 100
    return None


# ---------------------------------------------------------------------------
# Comparar dos errores
# ---------------------------------------------------------------------------

def _puntuar(distancia, limite):
    return max(0.0, 1 - distancia / limite) if limite else 0.0


def resultado_de(puntuacion):
    if puntuacion >= 1:
        return "Igual"
    if puntuacion >= 0.80:
        return "Muy cerca"
    if puntuacion >= 0.50:
        return "Parecido"
    if puntuacion > 0:
        return "Lejos"
    return "Muy lejos, no suma"


def _num(v):
    """7.6923 → «7,7»; 10.0 → «10»."""
    t = f"{v:.1f}".replace(".", ",")
    return t[:-2] if t.endswith(",0") else t


def mostrar(valor, unidad=""):
    """El valor como se enseña: 2.500 ejemplares, 250 g, «sin hendidos»."""
    if _vacio(valor):
        return "no aparece"
    es_numero = isinstance(valor, (int, float)) and not isinstance(valor, bool)
    if isinstance(valor, str) and re.fullmatch(r"\s*[\d.,\s]+\s*", valor):
        es_numero = True
    n = a_numero(valor) if es_numero else None
    if n is not None:
        txt = f"{int(n):,}".replace(",", ".") if float(n).is_integer() else _num(n)
        return f"{txt} {unidad}".strip()
    f = a_fecha(valor)
    if f:
        return f.strftime("%d/%m/%Y")
    return f"«{valor}»"


def _limites(esquema):
    lim = {p["parametro"]: p.get("limite") for p in esquema.get("dan_nota") or []}
    fech = esquema.get("fechas") or {}
    return lim, fech.get("limite_valores_dias", 30), fech.get("limite_tamano_dias", 10)


def comparar(actual, precedente, esquema=None):
    """
    Los cinco parámetros, uno a uno. Devuelve si pasa la capa 1, la nota (0 a
    100) y las filas de «¿Por qué se parecen?».
    """
    esquema = esquema or cargar_esquema()
    lim, lim_dias, lim_tam_dias = _limites(esquema)
    filas = []

    mismo_campo = actual.get("campo") == precedente.get("campo")
    eti_a = ETIQUETA_CAMPO.get(actual.get("campo"), actual.get("campo"))
    eti_p = ETIQUETA_CAMPO.get(precedente.get("campo"), precedente.get("campo"))
    filas.append({"parametro": "campo_afectado", "que": "Dato afectado",
                  "actual": eti_a.capitalize(), "precedente": eti_p.capitalize(),
                  "resultado": "Igual · obligatorio" if mismo_campo else "Distinto · se descarta",
                  "puntuacion": None, "obligatorio": True})
    ta, tp = tipo_error(actual), tipo_error(precedente)
    filas.append({"parametro": "tipo_error", "que": "Tipo de error",
                  "actual": TIPOS[ta], "precedente": TIPOS[tp],
                  "resultado": "Igual · obligatorio" if ta == tp else "Distinto · se descarta",
                  "puntuacion": None, "obligatorio": True})
    if not (mismo_campo and ta == tp):
        return {"pasa": False, "nota": None, "filas": filas,
                "motivo": ("otro dato" if not mismo_campo
                           else f"otro tipo de error ({TIPOS[tp].lower()})")}

    campo, unidad = actual.get("campo"), actual.get("unidad") or ""
    va = {k: limpio(actual.get(k), campo, unidad) for k in ("valor_pedido", "valor_of")}
    vp = {k: limpio(precedente.get(k), campo, unidad) for k in ("valor_pedido", "valor_of")}
    puntos = []

    def fila(param, que, punt, detalle):
        puntos.append(punt)
        filas.append({"parametro": param, "que": que,
                      "actual": mostrar(actual.get(param), unidad),
                      "precedente": mostrar(precedente.get(param), unidad),
                      "resultado": resultado_de(punt), "puntuacion": round(punt, 2),
                      "detalle": detalle, "obligatorio": False})

    nombres = {"valor_pedido": "Valor en el pedido", "valor_of": "Valor en la OF"}
    if ta in ("falta_en_of", "sobra_en_of"):
        # Sólo hay un valor que comparar, y por coincidencia exacta.
        k = "valor_pedido" if ta == "falta_en_of" else "valor_of"
        igual = va[k] == vp[k]
        fila(k, nombres[k], 1.0 if igual else 0.0,
             "coincidencia exacta" if igual else "no coinciden")
    elif ta == "texto_distinto":
        for k in ("valor_pedido", "valor_of"):
            igual = va[k] == vp[k]
            fila(k, nombres[k], 1.0 if igual else 0.0,
                 "el mismo texto" if igual else "textos distintos")
    elif ta == "fecha_distinta":
        for k in ("valor_pedido", "valor_of"):
            d = abs((va[k] - vp[k]).days)
            fila(k, nombres[k], _puntuar(d, lim_dias),
                 f"se separan {d} días (límite {lim_dias})")
        sa, sp = tamano(actual), tamano(precedente)
        d = abs(sa - sp)
        filas_t = f"{sa:+d} días frente a {sp:+d} días: {d} días (límite {lim_tam_dias})"
        puntos.append(_puntuar(d, lim_tam_dias))
        filas.append({"parametro": "tamano_error", "que": "Tamaño del error",
                      "actual": f"{sa:+d} días", "precedente": f"{sp:+d} días",
                      "resultado": resultado_de(puntos[-1]),
                      "puntuacion": round(puntos[-1], 2), "detalle": filas_t,
                      "obligatorio": False})
    else:
        for k in ("valor_pedido", "valor_of"):
            a, b = va[k], vp[k]
            dist = abs(a - b) / max(abs(a), abs(b)) * 100 if max(abs(a), abs(b)) else 0.0
            fila(k, nombres[k], _puntuar(dist, lim.get(k, 25)),
                 f"se separan un {_num(dist)} % (límite {lim.get(k, 25)} %)")
        sa, sp = tamano(actual), tamano(precedente)
        d = abs(sa - sp)
        punt = _puntuar(d, lim.get("tamano_error", 20))
        puntos.append(punt)
        filas.append({"parametro": "tamano_error", "que": "Tamaño del error",
                      "actual": f"{sa:+.1f} %".replace(".", ","),
                      "precedente": f"{sp:+.1f} %".replace(".", ","),
                      "resultado": resultado_de(punt), "puntuacion": round(punt, 2),
                      "detalle": f"se separan {_num(d)} puntos (límite "
                                 f"{lim.get('tamano_error', 20)})",
                      "obligatorio": False})

    nota = int(sum(puntos) / len(puntos) * 100 + 0.5) if puntos else 0
    return {"pasa": True, "nota": nota, "filas": filas, "motivo": None}


def buscar(actual, historico=None, esquema=None):
    """
    Capa 1 y capa 2 sobre todo el histórico. Devuelve el embudo (cuántos había,
    cuántos del mismo dato, cuántos cumplen los obligatorios), los precedentes
    ordenados por nota y los descartados con su motivo.
    """
    esquema = esquema or cargar_esquema()
    historico = historico if historico is not None else cargar_historico()
    otros = [e for e in historico if e.get("id_incidencia") != actual.get("id_incidencia")]
    mismo_campo = [e for e in otros if e.get("campo") == actual.get("campo")]
    resultados, descartados = [], []
    for e in mismo_campo:
        c = comparar(actual, e, esquema)
        (resultados if c["pasa"] else descartados).append({**c, "precedente": e})
    resultados.sort(key=lambda r: (-r["nota"], str(r["precedente"].get("id_encargo"))))
    return {"actual": actual, "tipo": tipo_error(actual),
            "n_total": len(otros), "n_campo": len(mismo_campo),
            "n_obligatorios": len(resultados),
            "resultados": resultados, "descartados": descartados}


def frase(error):
    """«En el pedido pone 240 g de gramaje de cubierta y en la OF pone 250 g.»"""
    u = error.get("unidad") or ""
    eti = ETIQUETA_CAMPO.get(error.get("campo"), error.get("campo"))
    vp, vo = mostrar(error.get("valor_pedido"), u), mostrar(error.get("valor_of"), u)
    if vo == "no aparece":
        return f"En el pedido pone {vp} de {eti} y en la OF no aparece."
    if vp == "no aparece":
        return f"En la OF pone {vo} de {eti} y en el pedido no aparece."
    return f"En el pedido pone {vp} de {eti} y en la OF pone {vo}."
