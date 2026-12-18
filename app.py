"""
Bloque de Evaluación y Calidad — TFG Íñigo Daza.

Esta capa sólo elige qué rama se ejecuta y pinta lo que devuelve. Toda la
evaluación vive en `nucleo/` y `modulos/`: la app es un selector.

Tres pantallas, y la primera es de otra clase que las otras dos:

  · Demo              — cómo funcionaría la APLICACIÓN: entran documentos por un
                        lado y sale por el otro una decisión con autor y rastro
  · Evaluar un módulo — este BLOQUE haciendo su trabajo: baterías, métricas,
                        severidad, veredicto e informe
  · Esquema           — por dónde circula un dato y qué hace cada módulo

La separación es deliberada. La demo enseña el producto que el equipo
construiría con las cinco piezas juntas; la evaluación enseña qué se sostiene
hoy con datos reales. Mezclarlas produciría una demostración bonita que no
distingue lo que funciona de lo que se ha ensayado, que es exactamente lo que
este proyecto le reprocha a los módulos que evalúa.
"""

import html
import json
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

# «Hoy» es el de Madrid, no el del servidor. Streamlit Cloud corre en UTC: de
# medianoche a las dos de la mañana (las doce a la una en invierno) el servidor
# todavía está en el día anterior, y la planificación —la línea roja de «hoy»,
# los avisos, los vencimientos— salía con un día de retraso.
import os as _os
_os.environ["TZ"] = "Europe/Madrid"
if hasattr(time, "tzset"):
    time.tzset()

import pandas as pd
import streamlit as st

# Las tres carpetas del proyecto, antes que nada.
#
# `import esquema` era la primera línea que tocaba `modulos`, así que cuando la
# subida a GitHub se dejaba una carpeta por el camino el traceback señalaba a
# `esquema.py` —un fichero que no tiene ninguna culpa— y no decía en ningún
# sitio la única palabra que importa: **falta una carpeta**.
#
# Importarlas aquí, a mano y una a una, cuesta cuatro líneas y convierte un
# `ModuleNotFoundError` en una frase que se puede leer y arreglar. Es la misma
# idea que la comprobación de piezas de más abajo, sólo que ésta tiene que ir
# antes: si la carpeta no está, no hay piezas que comprobar.
_CARPETAS = {
    "nucleo": "el núcleo común: lectura de PDF, contraste, veredicto",
    "modulos": "una rama por módulo evaluado",
    "demo": "el recorrido de demostración y los documentos de ejemplo",
}
_sin_subir = []
for _paquete, _para_que in _CARPETAS.items():
    try:
        __import__(_paquete)
    except ModuleNotFoundError:
        _sin_subir.append((_paquete, _para_que))

if _sin_subir:
    st.error("**Falta una carpeta entera del proyecto en el repositorio.** No es "
             "un error de código: la subida a GitHub se ha dejado carpetas por el "
             "camino, que es el fallo más frecuente de este despliegue.")
    for _paquete, _para_que in _sin_subir:
        st.markdown(f"- **`{_paquete}/`** — {_para_que}")
    st.info("Una carpeta sólo existe en GitHub si contiene ficheros, y el "
            "formulario web no sube carpetas si eliges los ficheros con el "
            "explorador: hay que **arrastrarlas**. La forma que no falla es "
            "GitHub Desktop, y está explicada paso a paso en `DESPLIEGUE.md`. "
            "Comprueba también que dentro de cada carpeta esté su `__init__.py`: "
            "sin él, la carpeta está pero el paquete no.")
    st.stop()

import modulos
import ui
from demo import caso, consola, flujo, guion, identidad, naturaleza, sesion
from demo import plan_produccion
from modulos import auditoria, contradicciones, similitud, vigencia
from nucleo import VERSION
from nucleo import asesor, autoridad, clasificacion, historial, llm, memoria, plantilla
from nucleo import consulta, criterios
from modulos import acabados
from modulos import errores_precedentes as EP
from nucleo import bateria as B_NUCLEO
from nucleo import pdf as P
from nucleo import veredicto as V

st.set_page_config(page_title="Evaluación y Calidad — TFG", layout="wide",
                   page_icon="◍", initial_sidebar_state="expanded")
ui.inyectar_estilo()

VERSION_REQUERIDA = 27

# Comprobación de coherencia al arrancar.
#
# Existe porque el fallo más frecuente de este proyecto no es un error de lógica:
# es subir a GitHub la mitad de los ficheros. Cuando `app.py` es nuevo y `ui.py`
# es viejo, Python revienta con un AttributeError críptico en mitad de un flujo,
# y el traceback señala la línea que llama, no el fichero que falta.
#
# Cada pieza declara qué necesita de las demás. Si algo no está, la app lo dice
# con el nombre del fichero que hay que subir, y no se ejecuta a medias.
#
# El 29/08 esta comprobación dejó pasar exactamente el fallo que existe para
# evitar. `ui.tabla_documentos` seguía existiendo en el fichero viejo —el
# `hasattr` decía que sí— pero admitía tres argumentos y `app.py` le pasaba
# cuatro. La app arrancó tan contenta y reventó al abrir el módulo de Martín.
# Desde entonces una pieza puede pedir además un **parámetro**, con la sintaxis
# `funcion:parametro`: comprobar que algo existe no es comprobar que encaja.
PIEZAS = [
    ("ui.py", ui, ["VERSION_UI", "bloque_evolucion", "bloque_asesor",
                   "bloque_severidad",
                   "bloque_procedencia", "barra_bateria", "medidor",
                   "franja_sistema", "franja_cifras", "fila_medidores",
                   "diagnostico_modelos", "selector_modo_lectura",
                   "tabla_documentos:extraer", "panel_contradicciones",
                   "panel_cambios", "linea_del_hilo", "cabecera_fase",
                   "lecturas_de_campo", "mapa_organizativo",
                   "sesion_iniciada", "organigrama", "cadena_de_custodia",
                   "barra_pasos",
                   "bandeja", "aviso_incidencia", "enfrentar",
                   "tarjeta_alarma:revisar", "tarjeta_alarma:repetida",
                   "tarjeta_alarma:suave", "aviso_incidencia:suave",
                   "precedente", "_fecha_hora",
                   "rejilla_herramientas", "consulta_pedido", "recibo",
                   "auditando", "cotejo", "cuadros_herramientas",
                   "cuadro_herramienta",
                   "barra_consola", "tarjeta_alarma", "naturaleza",
                   "ficha_sesion", "ficha_puesto", "permisos_del_puesto",
                   "registro_actividad", "expediente",
                   "evidencia_enfrentada",
                   "registro_criterio",
                   "contexto_del_operario", "precedente",
                   "panel_memoria"]),
    ("nucleo/bateria.py", B_NUCLEO, ["SEVERIDADES", "ORDEN_SEVERIDAD"]),
    ("nucleo/plantilla.py", plantilla, ["filas", "a_markdown", "severidad_de"]),
    ("nucleo/asesor.py", asesor, ["aconsejar", "verificar_anclaje"]),
    ("nucleo/historial.py", historial, ["comparar", "instantanea", "registrar"]),
    ("nucleo/llm.py", llm, ["conformar", "modelo_en_uso", "listar_modelos"]),
    ("modulos/similitud.py", similitud, ["cargar_contribuciones",
                                         "reproducir_ranking", "PESOS_DECLARADOS"]),
    ("modulos/vigencia.py", vigencia, ["conciliar_ids", "PRORROGAS",
                                       "SALIDA_IALERT_EJEMPLO", "SALIDA_IALERT_TODAS", "familia_de",
                                       "descartar_incoherentes", "FAMILIAS"]),
    ("demo/caso.py", caso, ["observar", "gobernar", "decidir", "comprobar",
                            "numero_de_pedido", "LECTURAS_DE_CAMPO", "REGLA"]),
    ("demo/sesion.py", sesion, ["entrar", "resumen", "nueva",
                                "PROPUESTA", "VALIDADA"]),
    ("demo/naturaleza.py", naturaleza, ["PANTALLAS", "capas_de",
                                        "resumen", "ACTUA"]),
    ("demo/consola.py", consola, ["arrancar", "lotes",
                                  "contexto_operario:persona",
                                  "acciones_para", "actuar",
                                  "analisis_incongruencias",
                                  "analisis_diligencia",
                                  "analisis_similitud", "ANALISIS", "cotejo",
                                  "cuadros_del_caso", "PASOS_AUDITORIA",
                                  "diagnostico", "fragmento_de",
                                  "contexto_del_caso", "ACEPTACIONES",
                                  "actuar:es_criterio", "actuar:fuente",
                                  "aviso_suave", "errores_precedentes_de",
                                  "es_error_de_pedido",
                                  "etiqueta_accion",
                                  "etiqueta_severidad", "nota_de_revision"]),
    ("nucleo/memoria.py", memoria, ["registrar:es_criterio", "historial",
                                    "precedentes",
                                    "sugerencia", "resumen",
                                    "olvidar", "clase_de",
                                    "aplica_a",
                                    "registrar:justificacion",
                                    "registrar:fuente", "decision_guardada",
                                    "tolerada_antes"]),
    ("nucleo/consulta.py", consulta, ["responder"]),
    ("nucleo/criterios.py", criterios, ["guardar", "activo", "activos",
                                        "retirar", "cita"]),
    ("modulos/errores_precedentes.py", EP, ["buscar", "comparar", "tipo_error",
                                            "registrar", "desde_alarma", "frase"]),
    ("modulos/acabados.py", acabados, ["comprobar", "en_pedido", "en_orden",
                                       "CONVENCION", "VALOR_SIN"]),
    ("demo/identidad.py", identidad, ["entrar", "ficha", "permisos",
                                      "usuarios", "PLANTILLA"]),
    ("demo/flujo.py", flujo, ["procesar", "primera_incidencia",
                              "encaminar", "impacto", "agrupar",
                              "PASOS", "HERRAMIENTAS"]),
    ("nucleo/autoridad.py", autoridad,
     ["tiene_autoridad", "quien_manda_sobre", "cargar", "confirmada",
      "categorias_confirmadas", "puede", "pertenece_al_area", "area_de"]),
    ("modulos/contradicciones.py · cadena", contradicciones,
     ["comparar_estados", "evaluar:estado_previo"]),
    ("nucleo/clasificacion.py", clasificacion,
     ["anotar_tipos", "tipo_de", "resumen"]),
    ("nucleo/llm.py · PDF y tipos", llm, ["leer_pdf",
                                          "clasificar_con_llm"]),
    ("nucleo/pdf.py", P, ["hay_ocr", "texto_ocr", "integridad",
                          "idiomas_ocr"]),
    ("nucleo/llm.py · anclaje", llm, ["anclar", "fragmento_presente"]),
]

def _falta(modulo, pieza):
    """
    ¿Le falta a este módulo la pieza que se le pide?

    `nombre` pregunta por existencia. `nombre:parametro` pregunta además por la
    firma: que la función admita ese argumento. Lo segundo es lo que distingue
    un fichero viejo que casualmente tiene el mismo nombre de función de un
    fichero al día.
    """
    nombre, _, parametro = pieza.partition(":")
    objeto = getattr(modulo, nombre, None)
    if objeto is None:
        return True
    if not parametro:
        return False
    try:
        import inspect
        return parametro not in inspect.signature(objeto).parameters
    except (TypeError, ValueError):
        return False


_faltan = []
for _fichero, _modulo, _piezas in PIEZAS:
    _ausentes = [x for x in _piezas if _falta(_modulo, x)]
    if _ausentes:
        _faltan.append((_fichero, _ausentes))

# El número propio de `ui.py`, que es el fichero que más cambia y el que más
# veces se ha quedado atrás al subirlo.
if getattr(ui, "VERSION_UI", 0) < 22:
    _faltan.append(("ui.py", [f"es la versión {getattr(ui, 'VERSION_UI', 'antigua')} "
                              f"y se necesita la 22"]))

if VERSION < VERSION_REQUERIDA or _faltan:
    st.error("**El repositorio está a medio subir.** Hay ficheros de versiones "
             "distintas conviviendo, y eso produce errores que parecen de código "
             "pero son de despliegue.")
    if VERSION < VERSION_REQUERIDA:
        st.markdown(f"- `nucleo/__init__.py` está en la versión **{VERSION}** y se "
                    f"necesita la **{VERSION_REQUERIDA}**")
    for _fichero, _ausentes in _faltan:
        st.markdown(f"- **`{_fichero}`** es de una versión anterior: le faltan "
                    f"`{'`, `'.join(_ausentes)}`")
    st.info("Sube el repositorio **completo**, no ficheros sueltos. En GitHub: "
            "borra las carpetas `nucleo/`, `modulos/` y `demo/` y vuelve a "
            "subirlas enteras, junto con `app.py` y `ui.py`.")
    st.stop()

def secreto(clave, defecto=None):
    """
    `st.secrets` no devuelve None cuando falta el fichero de secretos: levanta
    excepción y se lleva por delante la app entera. En local, sin
    `secrets.toml`, eso significa que no arranca. Aquí la ausencia de clave es
    una situación normal —el sistema funciona en determinista— así que no puede
    ser un error fatal.
    """
    try:
        return st.secrets.get(clave, defecto)
    except Exception:
        return defecto


# La clave vive en Settings → Secrets de la app, nunca en el repositorio. Si no
# está, no pasa nada: el sistema entero funciona en modo determinista y lo dice.
llm.configurar(api_key=secreto("GEMINI_API_KEY"), modelo=secreto("GEMINI_MODELO"))

# Los datos que tienen que sobrevivir a un reinicio van a Supabase si sus
# credenciales están en los secrets; si no, a ficheros del servidor, como antes.
from nucleo import almacen
almacen.configurar(secreto("SUPABASE_URL"), secreto("SUPABASE_KEY"))

if not P.hay_pdftotext():
    st.error("No se encuentra `pdftotext`. En Streamlit Cloud, añade un fichero "
             "`packages.txt` con la línea `poppler-utils` y vuelve a desplegar.")
    st.stop()

# El OCR no para la app —hay ramas que no leen documentos— pero sí condiciona por
# completo la de Martín: sus trece documentos reales son fotocopias y ninguno
# tiene capa de texto. Sin OCR, el veredicto correcto sobre todos ellos es «no se
# ha podido comprobar», que es honesto y no sirve para nada. Se avisa arriba y
# con el nombre del paquete que falta, porque el mensaje que sale abajo —«sin
# capa de texto extraíble»— describe el síntoma y no la causa.
SIN_OCR = not P.hay_ocr()
if SIN_OCR:
    st.warning(
        "**No hay OCR en este despliegue, y sin él los documentos escaneados no "
        "se pueden leer.** Los trece documentos reales de Martín son fotocopias "
        "sin capa de texto: sobre ellos el evaluador sólo podrá decir «no se ha "
        "podido comprobar».\n\n"
        "· **En Streamlit Cloud** — `packages.txt` tiene que contener "
        "`poppler-utils`, `tesseract-ocr` y `tesseract-ocr-spa`. Los paquetes de "
        "sistema **sólo se instalan al reconstruir el contenedor**: después de "
        "subirlo hay que ir a *Manage app → Reboot app*, no basta con que se "
        "vuelva a desplegar el código.\n"
        "· **En local** — `sudo apt install tesseract-ocr tesseract-ocr-spa "
        "poppler-utils`.")
elif "spa" not in P.idiomas_ocr():
    st.warning("El OCR está disponible pero **sin el idioma español** "
               "(`tesseract-ocr-spa`). Funcionará en inglés: reconoce las cifras "
               "y las fechas, pero come tildes y eñes, y eso hace fallar citas "
               "que son buenas.")


# ===========================================================================
# Navegación
# ===========================================================================

# Repositorio de demostración: sólo la consola de GraphyCems. Las pantallas de
# evaluación de módulos y el esquema del sistema se quedan en el repositorio
# del TFG; la consola sigue usando por dentro el núcleo y las ramas que necesita.

with st.sidebar:
    st.markdown('<div class="eyebrow">TFG · Íñigo Daza</div>'
                '<div style="font-size:1.15rem;font-weight:650;line-height:1.25;'
                'margin-bottom:.4rem">Consola de GraphyCems</div>'
                f'<div style="font-size:.8rem;color:var(--tinta-3);margin-bottom:1rem">'
                f'Demostración · núcleo v{VERSION}</div>',
                unsafe_allow_html=True)
    st.markdown("---")
    _ocr_ok = P.hay_ocr()
    _idiomas = P.idiomas_ocr()
    st.markdown(
        f'<div style="font-size:.8rem;color:var(--tinta-2);line-height:1.7">'
        f'<b>Lectura de documentos</b><br>'
        f'{"✓" if P.hay_pdftotext() else "✗"} pdftotext'
        f'<br>{"✓" if _ocr_ok else "✗"} OCR (tesseract)'
        f'<br>{"✓" if "spa" in _idiomas else "✗"} idioma español'
        f'</div>', unsafe_allow_html=True)
    if not _ocr_ok:
        st.caption("Sin OCR no se leen escaneos. Sube el `.ocr.txt` junto al PDF, "
                   "o instala `tesseract-ocr` y reinicia la app.")
    st.markdown("---")
    _tipo, _texto = almacen.estado()
    _color = {"supabase": "#1a7f37", "error": "#b42318"}.get(_tipo, "var(--tinta-2)")
    st.markdown(f'<div style="font-size:.8rem;line-height:1.6"><b>Datos</b><br>'
                f'<span style="color:{_color}">{_texto}</span></div>', unsafe_allow_html=True)
    if almacen.activo() and st.button("Comprobar conexión con Supabase", key="probar_supabase"):
        _ok, _msg = almacen.comprobar()
        (st.success if _ok else st.error)(_msg)
    st.markdown("---")
    ui.panel_ia()
    ui.diagnostico_modelos()


# ===========================================================================
# Utilidades de la consola
# ===========================================================================

# ===========================================================================
# Pantalla: demo
# ===========================================================================

ICONO = {"ejecutado": ("p-bien", "✓", "Ejecutado"),
         "a_medias": ("p-acento", "◐", "A medias"),
         "no_operativo": ("p-espera", "◌", "No operativo")}


def _pf(v):
    """Un valor de ficha como se escribe: sin el «.0» de los enteros leídos."""
    if v is None:
        return "—"
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return str(v)


def _miles(x):
    """
    3000 → «3.000». Las cantidades de una tirada se leen con separador.

    Ojo con el punto: aquí llegan dos cosas distintas. De los documentos llegan
    cadenas donde el punto son los miles («30.000») y del cálculo del impacto
    llegan números donde el punto es el decimal (27000.0). Quitar los puntos a
    ciegas convertía 27000.0 en 270.000 — un cero de más contando ceros de más,
    que es la errata más embarazosa posible en esta pantalla.
    """
    if isinstance(x, (int, float)):
        return f"{int(round(x)):,}".replace(",", ".")
    try:
        return f"{int(float(str(x).replace('.', '').replace(',', '.'))):,}".replace(",", ".")
    except (TypeError, ValueError):
        return str(x)


def _linea_de_tiempo(an):
    """
    Las tres fechas de un vencimiento, dibujadas.

    Dos métricas juntas dicen «65 días» y «5 días» y hay que hacer la cuenta
    mentalmente para entender que una es cómoda y la otra no. Dibujadas sobre la
    misma línea, la desproporción se ve sin explicarla: el tramo verde es el
    margen que queda para decidir, el rojo es el tiempo en que la decisión ya
    está tomada sola, y la marca azul —la única que se mueve con el deslizador—
    es desde cuándo el sistema lo enseña.

    Se pinta con HTML porque es una barra, no un gráfico: no hay datos que
    explorar, hay una proporción que entender de un vistazo.
    """
    vence, limite = an.get("vence"), an.get("fecha_limite_aviso")
    total = an.get("dias_vence")
    if not vence or total is None or total <= 0:
        return ""

    def _pct(dias):
        return max(0.0, min(100.0, (dias / total) * 100.0))

    p_limite = _pct(an["dias_limite_aviso"]) if an.get("dias_limite_aviso") is not None else 0
    p_ventana = _pct(total - an["dias_antelacion"])
    pasado = (an.get("dias_limite_aviso") or 0) < 0

    ROJO, VERDE, AZUL = "#d03b3b", "#006300", "#2a78d6"
    gris, tinta2 = "#e6e4e0", "#52514e"

    # El rótulo del límite va ENCIMA de la barra, y sólo él.
    #
    # Estaba debajo, centrado sobre su marca, junto a «hoy» y «vence». Con este
    # contrato la marca cae al 7,7 % —quedan 5 días de 95— y el rótulo se
    # montaba encima de «hoy»: se leía «líomyite para avisar» y dos fechas
    # superpuestas. Y no es un caso raro: la marca cae cerca del borde
    # izquierdo justo cuando el plazo está a punto de acabarse, que es
    # exactamente cuando esta pantalla importa.
    #
    # Arriba no hay con qué chocar, porque es el único rótulo de esa fila. Y
    # para que tampoco se salga por los lados, el anclaje cambia según dónde
    # caiga: pegado a la izquierda cerca del principio, a la derecha cerca del
    # final, y centrado en medio. La marca vertical lo une con la barra, así
    # que moverlo no lo desconecta de su punto.
    if p_limite <= 18:
        anclaje = f"left:{p_limite:.1f}%;text-align:left"
    elif p_limite >= 82:
        anclaje = f"right:{100 - p_limite:.1f}%;text-align:right"
    else:
        anclaje = f"left:{p_limite:.1f}%;transform:translateX(-50%);text-align:center"

    return f"""
<div style="margin:1.4rem 0 .4rem 0;font-family:inherit">
  <div style="position:relative;height:34px;font-size:.72rem;color:{ROJO}">
    <div style="position:absolute;bottom:6px;{anclaje};white-space:nowrap">
      <b>límite para avisar</b><br>{limite.strftime('%d/%m/%Y') if limite else '—'}
    </div>
    <div style="position:absolute;left:{p_limite:.1f}%;bottom:0;height:6px;
                width:2px;background:{ROJO}"></div>
  </div>
  <div style="position:relative;height:26px;background:{gris};
              border-radius:13px;overflow:hidden">
    <div style="position:absolute;left:0;top:0;bottom:0;width:{p_limite:.1f}%;
                background:{VERDE};opacity:.85"></div>
    <div style="position:absolute;left:{p_limite:.1f}%;top:0;bottom:0;
                right:0;background:{ROJO};opacity:.85"></div>
    <div style="position:absolute;left:{p_ventana:.1f}%;top:-4px;bottom:-4px;
                width:3px;background:{AZUL}"></div>
  </div>
  <div style="position:relative;height:34px;font-size:.72rem;color:{tinta2};
              margin-top:6px">
    <div style="position:absolute;left:0;text-align:left;white-space:nowrap">
      <b>hoy</b><br>{an['fecha_consulta'].strftime('%d/%m/%Y')}
    </div>
    <div style="position:absolute;right:0;text-align:right;white-space:nowrap">
      <b>vence</b><br>{vence.strftime('%d/%m/%Y')}
    </div>
  </div>
  <div style="font-size:.74rem;color:{tinta2};margin-top:.7rem;line-height:1.8">
    <span style="color:{VERDE}">■</span>
    {'ya no queda margen: el plazo para avisar pasó hace '
     + str(abs(an['dias_limite_aviso'])) + ' días'
     if pasado else
     'quedan <b>' + str(an['dias_limite_aviso']) + ' días</b> para decidir'}
    &nbsp;·&nbsp;
    <span style="color:{ROJO}">■</span> después, se prorroga solo
    &nbsp;·&nbsp;
    <span style="color:{AZUL}">▮</span> desde aquí te lo enseño
    ({an['dias_antelacion']} días de antelación)
  </div>
</div>
"""


def _tabla_precedente(x):
    """
    El desglose de una candidata, como una ficha de contraste y no como una
    lista de la compra.

    La versión anterior era una viñeta por parámetro —«Tirada: 3000 contra
    30000 — 0%»— y tenía dos problemas. El primero, que no se lee: hay que ir
    parámetro a parámetro para saber cuáles tiran de la nota hacia abajo. El
    segundo, más serio: no enseñaba de dónde sale la puntuación, así que un
    0,73 sobre un documento que parece idéntico se lee como un error del
    sistema. Y no lo es — es información.

    Aquí las filas van ordenadas de menor a mayor cercanía, así que lo que baja
    la nota sale arriba, y al pie se escribe la media que produce el número.
    """
    ROJO, VERDE, AMBAR = "#d03b3b", "#006300", "#b57d00"
    linea, tinta2, hueso = "#e6e4e0", "#52514e", "#faf9f7"

    comparables = [d for d in x["detalle"] if d["comparable"]]
    ausentes = [d for d in x["detalle"] if not d["comparable"]]
    filas = sorted(comparables, key=lambda d: d["cercania"])

    def _color(c):
        return VERDE if c >= 0.85 else (AMBAR if c >= 0.5 else ROJO)

    cuerpo = ""
    for d in filas:
        c = d["cercania"]
        cuerpo += f"""
    <tr>
      <td style="padding:.42rem .6rem;border-bottom:1px solid {linea}">
        {d["etiqueta"]}</td>
      <td style="padding:.42rem .6rem;border-bottom:1px solid {linea};
                 text-align:right;font-variant-numeric:tabular-nums">
        {_pf(d["valor_consulta"])}</td>
      <td style="padding:.42rem .6rem;border-bottom:1px solid {linea};
                 text-align:right;font-variant-numeric:tabular-nums">
        {_pf(d["valor_candidata"])}</td>
      <td style="padding:.42rem .6rem;border-bottom:1px solid {linea};width:34%">
        <div style="display:flex;align-items:center;gap:.5rem">
          <div style="flex:1;height:7px;background:{linea};border-radius:4px">
            <div style="width:{c*100:.0f}%;height:100%;background:{_color(c)};
                        border-radius:4px"></div></div>
          <span style="font-size:.78rem;color:{_color(c)};font-weight:600;
                       min-width:2.6rem;text-align:right">{c:.0%}</span>
        </div>
      </td>
    </tr>"""

    for d in ausentes:
        cuerpo += f"""
    <tr style="color:{tinta2}">
      <td style="padding:.42rem .6rem;border-bottom:1px solid {linea}">
        {d["etiqueta"]}</td>
      <td colspan="3" style="padding:.42rem .6rem;border-bottom:1px solid {linea};
                 font-size:.82rem;font-style:italic">
        no se compara — {d["motivo"]}</td>
    </tr>"""

    suma = sum(d["cercania"] for d in comparables)
    n = len(comparables)
    return f"""
<table style="width:100%;border-collapse:collapse;font-size:.88rem;
              background:{hueso};border-radius:6px;overflow:hidden">
  <thead>
    <tr style="font-size:.74rem;text-transform:uppercase;letter-spacing:.04em;
               color:{tinta2};background:#f2f0ec">
      <th style="padding:.5rem .6rem;text-align:left">Parámetro</th>
      <th style="padding:.5rem .6rem;text-align:right">Este pedido</th>
      <th style="padding:.5rem .6rem;text-align:right">La candidata</th>
      <th style="padding:.5rem .6rem;text-align:left">Cercanía</th>
    </tr>
  </thead>
  <tbody>{cuerpo}</tbody>
</table>
<p style="font-size:.8rem;color:{tinta2};margin:.6rem 0 0">
  Puntuación = media de los <b>{n}</b> parámetros comparables
  ({suma:.2f} ÷ {n} = <b>{x["puntuacion"]:.2f}</b>). Los que no constan en uno
  de los dos lados <b>se excluyen del promedio</b>: un hueco no es un
  desacuerdo, y contarlo como cero castigaría a la candidata por un dato que
  nadie ha escrito.
</p>"""


def _ficha_completa(x):
    """
    La orden entera, para que el operario la juzgue él.

    No es el PDF —las órdenes son documentación de cliente y no se versionan—
    pero sí es todo lo que el sistema ha sacado de él: los dieciséis parámetros
    del esquema tal como los escribe el documento. Es con lo que se decide si un
    precedente sirve, y enseñarlo es lo que permite darle la razón al sistema o
    quitársela.
    """
    linea, tinta2, hueso = "#e6e4e0", "#52514e", "#faf9f7"
    cruda = x.get("ficha_cruda") or {}
    canon = x.get("ficha") or {}
    if not cruda and not canon:
        return f'<p style="color:{tinta2}">No hay ficha guardada de esta orden.</p>'

    filas = ""
    for clave, valor in (cruda or canon).items():
        if clave.startswith("_"):
            continue
        # El valor canónico, cuando difiere del escrito, dice cómo lo ha
        # entendido el esquema. Verlos juntos es lo que permite detectar que un
        # alias falta: «Grapas» escrito y nada canónico es exactamente eso.
        c = canon.get(clave)
        distinto = c is not None and str(c) != str(valor)
        perdido = valor not in (None, "") and c is None
        filas += f"""
    <tr>
      <td style="padding:.34rem .6rem;border-bottom:1px solid {linea};
                 color:{tinta2};width:42%">{clave.replace("_", " ")}</td>
      <td style="padding:.34rem .6rem;border-bottom:1px solid {linea}">
        {_pf(valor)}{f' <span style="color:{tinta2};font-size:.8rem">→ {c}</span>'
                     if distinto else ''}
        {f'<span style="color:#d03b3b;font-size:.78rem"> · no está en el '
         f'vocabulario del esquema</span>' if perdido else ''}</td>
    </tr>"""
    return f"""
<table style="width:100%;border-collapse:collapse;font-size:.86rem;
              background:{hueso};border-radius:6px;overflow:hidden">
  <tbody>{filas}</tbody>
</table>"""


def _ya_ha_salido(alarma):
    """
    Lo que la memoria recuerda de ESTE error: mismo cliente, campo y valores.

    Sólo para las discrepancias de pedido; un vencimiento o un trabajo nuevo no
    son errores que se repitan. Devuelve la sugerencia de `memoria` o None.
    """
    if flujo.clase_de(alarma) in ("vencimiento", "presupuesto_nuevo"):
        return None
    return memoria.sugerencia(alarma["principal"],
                              contexto=consola.contexto_del_caso(alarma),
                              excepto=alarma["etiqueta"])


def _resultado_guardado(reg):
    """El resultado de cierre reconstruido a partir de una decisión guardada."""
    f = reg.get("fuente") or {}
    return {
        "cerrada": True, "recuperada": True,
        "accion": reg.get("decision"), "valor": reg.get("valor_decidido"),
        "es_criterio": reg.get("es_criterio"),
        "propuesta_por": reg.get("propuesta_por"),
        "cerrada_por": reg.get("validada_por"),
        "registro": reg,
        "mensaje": (f'Esta incidencia ya estaba resuelta: la cerró '
                    f'{reg.get("validada_por")} el '
                    f'{consulta._cuando(reg.get("cuando"))}'
                    + (f', con la confirmación de {f["quien"]}' if f.get("quien")
                       else "")
                    + '. No se vuelve a pedir la aclaración.'),
    }


def _bloque_consulta(clave, pedido=None):
    """
    «Pregúntale al sistema por un pedido.» La respuesta sale de lo guardado
    —registro de decisiones y criterios de lectura—, no de esta sesión: se
    puede cerrar el navegador, volver a entrar y preguntar lo mismo.
    """
    with st.container(border=True):
        st.markdown("**Consultar un pedido**")
        st.caption("Responde con lo que hay guardado: quién decidió, cuándo y "
                   "en qué se apoyó. No usa la conversación ni la sesión: "
                   "reiniciar la aplicación no cambia la respuesta.")
        c1, c2 = st.columns([5, 1])
        pregunta = c1.text_input(
            "Pregunta", key=f"consulta_{clave}", label_visibility="collapsed",
            placeholder="¿Por qué se aceptan 250 g en la 42653?")
        if c2.button("Consultar", key=f"consultar_{clave}",
                     use_container_width=True, type="primary") and pregunta:
            st.session_state[f"respuesta_{clave}"] = consulta.responder(
                pregunta, pedido=pedido)
        resp = st.session_state.get(f"respuesta_{clave}")
        if resp:
            if resp.get("encontrado"):
                st.success(resp["texto"])
            else:
                ui.nota(html.escape(resp["texto"]), tono="espera")
            for f in resp.get("fuentes") or []:
                st.caption(f"Fuente · {f}")


def _form_fuente(alarma_id):
    """
    Los campos de la confirmación externa. Devuelve el diccionario de fuente, o
    None si no se ha escrito quién confirma.
    """
    with st.expander("¿Se apoya en una confirmación de alguien de fuera? "
                     "(p. ej., Rubén)", expanded=False):
        st.caption("Quien cierra aquí no siempre es quien sabe. Si la decisión "
                   "sale de una confirmación —un correo, una llamada—, se "
                   "guarda con ella y la consulta posterior la cita.")
        c1, c2 = st.columns(2)
        quien = c1.text_input("Confirmado por", key=f"fuente_quien_{alarma_id}",
                              placeholder="Rubén (GraphyCems)")
        fecha = c2.text_input("Fecha", key=f"fuente_fecha_{alarma_id}",
                              placeholder="06/11/2026")
        medio = st.text_input("Medio", key=f"fuente_medio_{alarma_id}",
                              placeholder="aclaraciones enviadas a Fabián")
        cita = st.text_input("Lo que dijo", key=f"fuente_cita_{alarma_id}",
                             placeholder="la sustitución estaba aprobada")
    if not quien.strip():
        return None
    return {"quien": quien, "fecha": fecha, "medio": medio, "cita": cita}


def _bloque_criterio_hendido(alarma, ctx):
    """
    La pregunta del hendido y la forma de contestarla para todos los pedidos.

    Dos decisiones distintas, y la pantalla las separa: cerrar ESTA alarma
    (abajo, como cualquier otra) vale para este pedido; guardar el criterio de
    lectura (aquí) cambia cómo se leen todas las órdenes que no mencionan el
    hendido, y por eso pide quién lo afirma.
    """
    p = alarma["principal"]
    ui.nota(f'<b>Pregunta para la planta: {html.escape(p.get("pregunta") or "")}</b>'
            f'<br>El pedido exige hendido y la orden no lo menciona. El sistema '
            f'no sabe si eso es un olvido o la forma normal de trabajar, así '
            f'que pregunta en vez de dar la alarma por error.', tono="espera")
    with st.container(border=True):
        st.markdown("**Incorporar la respuesta como criterio de lectura**")
        st.caption("Vale para todos los pedidos, no sólo para éste. Una orden "
                   "que diga expresamente «sin hendidos» frente a un pedido que "
                   "lo exige seguirá avisando: el criterio sólo dice cómo leer "
                   "el silencio.")
        enunciado = st.text_area(
            "Criterio", height=70, key=f"crit_enun_{alarma['id']}",
            value=criterios.CONOCIDOS[acabados.CLAVE_CRITERIO]["enunciado"])
        c1, c2 = st.columns(2)
        quien = c1.text_input("Lo afirma", key=f"crit_quien_{alarma['id']}",
                              value="Rubén (GraphyCems)")
        fecha = c2.text_input("Fecha", key=f"crit_fecha_{alarma['id']}",
                              value="06/11/2026")
        medio = st.text_input("Medio", key=f"crit_medio_{alarma['id']}",
                              value="aclaraciones enviadas a Fabián")
        cita = st.text_input(
            "Lo que dijo", key=f"crit_cita_{alarma['id']}",
            value="el hendido es lo habitual; la orden indica expresamente "
                  "cuándo va «sin hendidos»")
        if not ctx["puede_validar"]:
            st.caption(f'Lo guarda quien manda sobre {ctx["area_afectada"]}: '
                       f'{", ".join(ctx["manda"]) or "nadie declarado"}.')
        elif st.button("Guardar el criterio", key=f"crit_ok_{alarma['id']}",
                       type="primary"):
            criterios.guardar(
                acabados.CLAVE_CRITERIO,
                {"quien": quien, "fecha": fecha, "medio": medio, "cita": cita},
                registrado_por=ctx["quien"], enunciado=enunciado,
                origen=f'{alarma["etiqueta"]} · hendido')
            st.session_state.consola_aviso = (
                f'Criterio guardado: «{enunciado.strip()}» ({quien}). Al '
                f'revisar otra vez el expediente, la alerta del hendido ya no '
                f'se repite.')
            st.session_state.consola_alarma = None
            st.rerun()


def _precedentes_resumen(alarma):
    """La búsqueda de errores precedentes de esta alarma, o None."""
    try:
        return consola.errores_precedentes_de(alarma)
    except Exception:       # noqa: BLE001 — un aviso nunca a costa de la pantalla
        return None


def _linea_precedentes(alarma):
    """Una línea para la tarjeta de la cola: «🔎 5 errores parecidos…»."""
    r = _precedentes_resumen(alarma)
    if not r or not r["resultados"]:
        return ""
    n_dec = sum(1 for x in r["resultados"] if x.get("decision"))
    return (f' 🔎 **{len(r["resultados"])} error(es) parecido(s) en el histórico**'
            + (f', {n_dec} con decisión registrada' if n_dec else "") + '.')


def _alerta_precedentes(alarma, donde):
    """
    El aviso del módulo de errores precedentes (Álvaro) dentro de la propia
    incidencia: en cuanto la auditoría detecta el error, se le pasa a su módulo
    y, si ya pasó antes, salta esto. Un botón lleva a su pantalla.
    """
    r = _precedentes_resumen(alarma)
    if not r or not r["resultados"]:
        return
    m = r["resultados"][0]
    e = m["precedente"]
    d = m.get("decision")
    texto = (f'<b>¿Ha pasado esto antes? Sí: {len(r["resultados"])} caso(s) en los '
             f'que ocurrió un error parecido.</b> El más parecido, al '
             f'<b>{m["nota"]} %</b>, es la O.F. {html.escape(str(e.get("id_encargo")))}')
    if d:
        f = d.get("fuente") or {}
        texto += (f': allí se decidió <b>{html.escape(consulta.ACCIONES.get(d.get("decision"), d.get("decision") or ""))}</b>'
                  + (f' («{html.escape(d["justificacion"])}»)' if d.get("justificacion") else "")
                  + (f', con la confirmación de {html.escape(f["quien"])}' if f.get("quien") else "")
                  + '.')
    else:
        texto += '. No consta qué se decidió entonces.'
    texto += ' <i>Errores precedentes · Álvaro Subias</i>'
    c1, c2 = st.columns([4, 1])
    with c1:
        ui.nota(texto, acento=True)
    if c2.button("Ver los precedentes", key=f'ver_prec_{donde}_{alarma["id"]}',
                 type="primary", use_container_width=True):
        st.session_state.consola_vista = "similitud"
        st.rerun()


def _boton_documento(etiqueta, nombre, clave, numero_of=None):
    """«Ver pedido» / «Ver orden de fabricación», si el PDF está a mano."""
    datos = (st.session_state.get("consola_ficheros") or {}).get(nombre or "")
    if datos is None and numero_of:
        ruta = consola.ruta_de_orden(numero_of)
        if ruta and Path(ruta).is_file():
            datos, nombre = Path(ruta).read_bytes(), Path(ruta).name
    if datos is None:
        st.button(etiqueta, key=clave, disabled=True, use_container_width=True,
                  help="El PDF no está en esta sesión. Son documentos de cliente: "
                       "no se guardan en el repositorio, se suben en la consola.")
        return
    st.download_button(etiqueta, data=datos, file_name=nombre or "documento.pdf",
                       mime="application/pdf", key=clave,
                       use_container_width=True)


def _pantalla_errores_precedentes(alarma):
    """
    La pantalla de resultados del módulo de errores precedentes de Álvaro.

    Es la única de su demostración que va en la aplicación: la de inicio y la de
    arrastrar tarjetas sólo simulaban el error que aquí llega solo desde la
    auditoría. Arriba el error, luego el embudo de la capa 1, y los precedentes
    ordenados por la nota de la capa 2, cada uno con la decisión que se tomó y
    el porqué del parecido parámetro a parámetro.
    """
    r = consola.errores_precedentes_de(alarma)
    a = r["actual"]
    u = a.get("unidad") or ""
    eti = EP.ETIQUETA_CAMPO.get(a["campo"], a["campo"])
    st.caption("Sin inteligencia artificial: reglas y cálculos. La búsqueda se "
               "ha lanzado sola con la incidencia; nadie ha tenido que elegir "
               "nada.")
    ui.aviso_incidencia(
        f'{eti.capitalize()} · Pedido {EP.mostrar(a["valor_pedido"], u)} → '
        f'OF {EP.mostrar(a["valor_of"], u)}',
        f'{EP.frase(a)} Tipo de error: **{EP.TIPOS[r["tipo"]].lower()}**.',
        etiqueta=f'Error buscado · {alarma["etiqueta"]}')

    c1, c2, c3 = st.columns(3)
    c1.metric("Errores revisados", r["n_total"])
    c2.metric(f"Del mismo dato ({eti})", r["n_campo"])
    c3.metric("Cumplen los obligatorios", r["n_obligatorios"],
              help="Mismo dato afectado y mismo tipo de error. Los demás se "
                   "descartan; la nota sólo ordena a los que pasan.")
    if r["descartados"]:
        st.caption("Del mismo dato pero descartados por el tipo de error: "
                   + "; ".join(f'encargo {d["precedente"].get("id_encargo")} '
                               f'({d["motivo"]})' for d in r["descartados"]) + ".")

    if not r["resultados"]:
        ui.nota("<b>No hay errores parecidos en el histórico.</b>", tono="espera")
    else:
        st.markdown(f'#### Precedentes ({len(r["resultados"])}), del más parecido '
                    f'al menos')
        st.caption("La nota es absoluta: la misma pareja de casos da siempre la "
                   "misma nota, se busque desde uno o desde el otro.")
    for i, x in enumerate(r["resultados"]):
        e = x["precedente"]
        ue = e.get("unidad") or u
        titulo = (f'{x["nota"]} % · Encargo {e.get("id_encargo")}'
                  + (f' · {e["titulo"]}' if e.get("titulo") else "")
                  + f' · {EP.mostrar(e.get("valor_pedido"), ue)} → '
                    f'{EP.mostrar(e.get("valor_of"), ue)}')
        with st.expander(titulo, expanded=(i == 0)):
            st.progress(x["nota"] / 100)
            st.markdown(EP.frase(e))
            _orig = {"juan": "documentos reales del 42805 (Juan)",
                     "alvaro": "precedente del histórico de Álvaro, sin confirmar "
                               "por la empresa",
                     "consola": "detectado por la auditoría de esta consola"}
            st.caption(" · ".join(x for x in [e.get("cliente"),
                                              _orig.get(e.get("origen"), "")] if x))

            # Lo que más valor aporta, según Álvaro: qué se hizo la última vez.
            d = x.get("decision")
            if d:
                f = d.get("fuente") or {}
                st.success(
                    f'**Qué se decidió:** {consulta.ACCIONES.get(d.get("decision"), d.get("decision"))}'
                    + (f' → {d["valor_decidido"]}' if d.get("valor_decidido") else "")
                    + (f'  \n**Por qué:** «{d["justificacion"]}»' if d.get("justificacion") else "")
                    + f'  \n**Quién y cuándo:** {d.get("validada_por")}, '
                      f'{consulta._cuando(d.get("cuando"))}'
                    + (f' · confirmado por {f["quien"]}'
                       + (f' ({f["fecha"]})' if f.get("fecha") else "")
                       if f.get("quien") else ""))
            else:
                ui.nota("<b>Sin decisión registrada.</b> Este caso no pasó por la "
                        "validación de la consola, así que no consta qué se hizo.",
                        tono="espera")

            st.markdown("**¿Por qué se parecen?**")
            st.dataframe(pd.DataFrame([{
                "Qué se compara": fl["que"],
                "Error actual": fl["actual"],
                "Precedente": fl["precedente"],
                "Resultado": fl["resultado"],
            } for fl in x["filas"]]), hide_index=True, use_container_width=True)
            st.caption(" · ".join(f'{fl["que"]}: {fl["detalle"]}'
                                  for fl in x["filas"] if fl.get("detalle"))
                       + f' · **Nota: {x["nota"]} %**')

            docs = e.get("documentos") or {}
            b1, b2 = st.columns(2)
            with b1:
                _boton_documento("Ver pedido", docs.get("pedido"),
                                 f'ep_ped_{alarma["id"]}_{i}')
            with b2:
                _boton_documento("Ver orden de fabricación", docs.get("of"),
                                 f'ep_of_{alarma["id"]}_{i}',
                                 numero_of=e.get("id_encargo"))

    st.caption("Los límites (25 %, 20 puntos, 30 y 10 días) son provisionales: "
               "los propuso Álvaro con pocos casos y está pendiente que los "
               "valide la empresa. El histórico junta los casos de partida (la "
               "42805 de Juan y los precedentes que enseña la demo de Álvaro) "
               "con cada error que detecta esta consola.")


def _consola_docs():
    """
    La bandeja de ejemplo, que es lo único que vive en el repositorio.

    Los documentos reales de los pedidos son documentación de cliente y **no se
    versionan**: entran por la pantalla de recepción, en la máquina de quien hace
    la demostración, y no dejan copia en GitHub. Es la misma disciplina que con
    los documentos de Juan, y no cambia porque ahora sean más bonitos.
    """
    return guion.documentos_de("ejemplo")


def _herramientas(alarma, estado):
    """
    La herramienta que le corresponde a esta alarma. Sólo ella.

    Antes se pintaban las tres, una debajo de otra, con sus desplegables. Era
    repetir el panel que se acaba de dejar atrás —donde ya están las tres y
    desde donde se elige— y además convertía la pantalla de la evidencia en un
    índice. Aquí se viene a mirar una cosa; las otras dos se abren desde el
    panel, que es donde tiene sentido compararlas.
    """
    a1 = consola.ANALISIS[0]

    # La pantalla 5 del guion: evidencia y diagnóstico.
    st.markdown(f'#### {a1["nombre"]}')
    st.caption(f'{a1["modulo"]} — {a1["pregunta"]}')
    diag = consola.diagnostico(alarma)
    ui.evidencia_enfrentada(diag["apoyan_cliente"], diag["apoyan_orden"])
    _sv_h = consola.aviso_suave(alarma)
    if _sv_h and _sv_h["motivo"] == "tolerada":
        # La evidencia es la misma, pero la lectura cambia: esta diferencia ya
        # se dio por buena en otro pedido, y llamarla «error probable» aquí
        # contradiría el aviso de arriba.
        _u = _sv_h["ultimo"]
        diag = {**diag, "clave": "tolerada", "etiqueta": "Ya tolerado antes",
                "por_que": (f'La misma diferencia (mismo cliente y mismos '
                            f'valores) se marcó como tolerable en el pedido '
                            f'{_u.get("pedido")}. Se enseña para confirmarla.')}
    pastilla = ("p-mal" if diag["clave"] == "error_probable" else
                "p-acento" if diag["clave"] in ("tolerada", "cambio_documentado")
                else "p-espera")
    st.markdown(
        ui.pastilla(diag["etiqueta"], pastilla, "◆")
        + f'&nbsp;&nbsp;<span style="font-size:.87rem;color:var(--tinta-2)">'
          f'{html.escape(diag["por_que"])}</span>', unsafe_allow_html=True)
    st.caption(f'Y en cualquier caso: {diag["y_ademas"][1]}')

    # Lo que su módulo dice de las diferencias pequeñas. Va aquí y no en el
    # diagnóstico del núcleo porque no es una lectura de la evidencia: es
    # conocimiento del oficio, y lo pone quien audita.
    _rev = (None if _sv_h else consola.nota_de_revision(alarma["principal"]))
    if _rev:
        ui.nota(f'<b>El módulo de auditoría la saca «a revisar», no como '
                f'incongruencia.</b> {_rev}', tono="espera")

    if len(alarma["discrepancias"]) > 1:
        st.markdown("**Las demás diferencias del mismo pedido**")
        st.dataframe(pd.DataFrame([{
            "Campo": d["etiqueta"],
            "Dice el cliente": _miles(d["valor_cliente"]),
            "Dice la orden": _miles(d["valor_orden"]),
            "Gravedad si se propaga": d["severidad_esperada"],
        } for d in alarma["discrepancias"]
            if d is not alarma["principal"]]), use_container_width=True,
            hide_index=True)

    # Aquí había un cuadro para pegar la salida del módulo de Juan y
    # contrastarla con la lectura propia del sistema. Se ha quitado de la
    # consola: en una demostración no aporta nada —nadie va a pegar un JSON
    # delante de un cliente— y cargaba la pantalla justo donde hay que
    # entender la evidencia. El contraste sigue existiendo donde le
    # corresponde, en «Evaluar un módulo», que es la pantalla que sirve
    # para eso.

    # Aquí venían también «Análisis de diligencia» y «Análisis de similitud»,
    # cada una en su desplegable. Se han ido al panel de la incidencia, que es
    # donde ya estaban las tres y desde donde se elige cuál abrir. Tenerlas otra
    # vez aquí era repetir el índice debajo del capítulo.


def _tarjeta_vigencia_del_pedido(cuadros, alarma):
    """
    La tarjeta de Vigencia del panel, cuando la incidencia es de un pedido.

    Dice lo que el módulo de Martín sabe de ESTE pedido —cuándo hay que
    empezar— en vez de hablar sólo del contrato. Se rellena aquí, encima de lo
    que devuelve `consola.cuadros_del_caso`, para no tocar la consola.
    """
    if (flujo.clase_de(alarma) in ("vencimiento", "presupuesto_nuevo")
            or not plan_produccion.disponible()):
        return
    p = plan_produccion.pedido_de(alarma, memoria.historial())
    escs = [] if p["motivo"] else plan_produccion.planificar(p)
    for c in cuadros:
        if c["id"] != "diligencia":
            continue
        c["descripcion"] = ("Sitúa el pedido en el tiempo: cuándo hay que "
                            "empezar a fabricarlo para que salga en su fecha "
                            "y en qué máquina de la planta.")
        if not escs:
            c["veredicto"] = ("No se puede planificar: " + p["motivo"] + "."
                              if p["motivo"] else c.get("veredicto"))
        elif len(escs) == 2:
            c["veredicto"] = (
                f'Sale el {p["fecha_envio"].strftime("%d/%m/%Y")}. Con '
                + " y con ".join(f'{plan_produccion.miles(e["cantidad"])} hay '
                                 f'que empezar el {_ddmm(e, "fecha_inicio_preparacion")}'
                                 + (f' en {e["maquina"]}' if e.get("maquina") else "")
                                 for e in escs) + ".")
        else:
            c["veredicto"] = (f'Sale el {p["fecha_envio"].strftime("%d/%m/%Y")}: '
                              f'{plan_produccion.frase(escs[0])}.')


def pantalla_planificacion(alarma, estado):
    """
    La herramienta de Vigencia sobre un pedido: el módulo de Martín para
    GraphyCems (IAlert Producción).

    En RALSA su vigencia eran contratos que vencen. En GraphyCems la pregunta
    temporal es la del pedido: **¿llega a tiempo?** — cuándo hay que empezar a
    fabricarlo para que salga en su fecha, y en qué máquina de la planta.
    Por eso vive aquí, en la tarjeta de Vigencia del panel, y no en una
    pantalla aparte.

    El módulo se integra **tal cual lo entregó**: se copia el paquete
    `produccion/` y se llama a `mostrar()`. Aquí no se reescribe nada de su
    cálculo —si apareciera aquí una comparación de la fecha de envío con la de
    hoy, la integración estaría mal hecha, por la misma razón que con la
    vigencia de contratos (`pruebas.py`, sección 47, lo vigila)—. La consola
    sólo le pasa lo que ya ha leído del pedido (`demo/plan_produccion.py`) y
    pone lo que su guía deja al anfitrión: las rutas de datos y la clave.
    """
    import os
    import sys

    if sys.version_info < (3, 11):
        st.error(f"El módulo de Martín necesita **Python 3.11 o superior** y "
                 f"esta app corre en {sys.version.split()[0]}. En Streamlit "
                 f"Cloud se cambia en Settings → General → Python version.")
        return
    try:
        import produccion
    except ModuleNotFoundError:
        st.error("**Falta la carpeta `produccion/` en el repositorio.** Es el "
                 "módulo de Martín; sin ella el resto de la consola funciona, "
                 "pero esta herramienta no.")
        return
    # La entrega del 17/10 añadió siete ficheros a `produccion/`. Si se sube la
    # carpeta a medias, su pantalla revienta con un ImportError en mitad del
    # panel; mejor decir cuál falta.
    import importlib
    _faltan_prod = []
    for _m in ("maquinas", "optimizador", "panel_maquinas", "panel_optimizador",
               "carriles", "simulacion", "catalogo_maquinas"):
        try:
            importlib.import_module(f"produccion.{_m}")
        except ModuleNotFoundError:
            _faltan_prod.append(f"produccion/{_m}.py")
    if _faltan_prod or not hasattr(plan_produccion, "configuracion_actual"):
        st.error("**La carpeta `produccion/` está a medio subir.** Falta: "
                 + ", ".join(f"`{f}`" for f in _faltan_prod
                             or ["demo/plan_produccion.py"])
                 + ". Sube la carpeta `produccion/` entera y "
                   "`demo/plan_produccion.py`.")
        return

    # La clave de Groq. Su módulo la lee de la variable de entorno
    # `GROQ_API_KEY`; aquí las claves viven en Settings → Secrets.
    if not os.environ.get("GROQ_API_KEY") and secreto("GROQ_API_KEY"):
        os.environ["GROQ_API_KEY"] = str(secreto("GROQ_API_KEY"))
    hay_clave = bool(os.environ.get("GROQ_API_KEY"))

    ui.naturaleza([
        (naturaleza.DETERMINISTA, naturaleza.ACTUA,
         "La fecha de inicio es una cuenta atrás en días laborables desde la "
         "salida: margen, producción según la capacidad de la máquina y "
         "preparación. El reparto entre máquinas es una regla fija: cada "
         "pedido va donde terminaría antes. Mismos datos, mismo resultado."),
        (naturaleza.HUMANA, naturaleza.ACTUA,
         "No elige la cantidad: si el pedido y la orden no coinciden, enseña "
         "las dos y decide quien cierra la incidencia. Nada se guarda solo, y "
         "su optimizador sólo propone: no cambia nada hasta que el operario "
         "acepta."),
        (naturaleza.IA,
         naturaleza.ACTUA if hay_clave else naturaleza.DISPONIBLE,
         "Su pantalla puede leer un pedido en PDF con IA (Groq)."
         + ("" if hay_clave else " Sin clave GROQ_API_KEY el alta es manual.")),
    ])

    # ---- 1 · Este pedido, en el tiempo -----------------------------------
    p = plan_produccion.pedido_de(alarma, memoria.historial())
    st.markdown(f'#### ¿Llega a tiempo el pedido {html.escape(p["etiqueta"])}?')
    if p["motivo"]:
        ui.nota(f'<b>No se puede planificar.</b> {html.escape(p["motivo"].capitalize())}.',
                tono="espera")
    else:
        escs = plan_produccion.planificar(p)
        ya = plan_produccion.guardado(p)
        st.markdown(
            f'**{html.escape(p["cliente"])}** · '
            f'{html.escape(p["referencia"].split(" · ", 1)[-1])} · sale de '
            f'planta el **{p["fecha_envio"].strftime("%d/%m/%Y")}**')
        st.caption(f'Fecha de salida leída de: {p["fuente_envio"]}.'
                   + (f' Se cuenta desde el '
                      f'{p["fecha_plan"].strftime("%d/%m/%Y")}: '
                      f'{p["razon_fecha"]}.' if p["razon_fecha"] else
                      f' Se cuenta desde hoy, '
                      f'{p["fecha_plan"].strftime("%d/%m/%Y")}.'))
        if len(escs) == 2:
            st.dataframe(pd.DataFrame([{
                "Si se fabrica": e["nombre"].capitalize(),
                "Ejemplares": plan_produccion.miles(e["cantidad"]),
                "Máquina": e.get("maquina") or "—",
                "Días de máquina": e.get("dias_maquina") or "—",
                "Hay que empezar el": _ddmm(e, "fecha_inicio_preparacion"),
                "Estado": (e["evaluacion"] or {}).get("etiqueta"),
            } for e in escs]), use_container_width=True, hide_index=True)
            ui.nota("<b>El pedido y la orden no coinciden en la cantidad, y la "
                    "planificación no elige.</b> Enseña lo que supone cada "
                    "opción. Cuando quien manda cierre la incidencia, el "
                    "pedido se planifica con la cantidad decidida.")
        else:
            for e in escs:
                st.markdown(
                    f'{plan_produccion.frase(e)}'
                    + (" · con la cantidad decidida al cerrar la incidencia"
                       if e["clave"] == "decidida" else ""))
        # Lo que más vale enseñar: las máquinas son compartidas, y un pedido
        # mal dimensionado no sólo cambia su fecha — empuja a los de los demás.
        for e in escs:
            for x in e["empujados"]:
                ui.nota(f'<b>Con {html.escape(e["nombre"])} '
                        f'({plan_produccion.miles(e["cantidad"])}), otro pedido '
                        f'de la planta cambia:</b> '
                        f'{html.escape(x["referencia"])} pasa de '
                        f'«{html.escape(x["antes"])}» a '
                        f'«{html.escape(x["despues"])}». '
                        f'{html.escape(x["mensaje"])}', tono="espera")
            # El reparto de Martín se rehace entero con cada pedido: meter uno
            # puede cambiar de máquina a otros (sin cambiarles el estado). Se
            # dice cuántos, sin listar la cascada entera.
            if e.get("movidos"):
                n = len(e["movidos"])
                st.caption(
                    f'Con {html.escape(e["nombre"])}, el reparto automático '
                    f'cambia de máquina a {n} pedido{"s" if n != 1 else ""} '
                    f'que ya estaba{"n" if n != 1 else ""}: '
                    + "; ".join(f'{html.escape(x["referencia"].split(" · ")[0])} '
                                f'pasa a {html.escape(x["despues"])}'
                                for x in e["movidos"]) + ".")
        if escs and not any(e["empujados"] for e in escs):
            st.caption(("Ninguna de las dos opciones cambia" if len(escs) == 2 else
                        "Meterlo no cambia") + " el estado de los pedidos que "
                       "ya estaban en la planta.")
        if ya:
            st.success(f'Está en la planificación con '
                       f'{plan_produccion.miles(ya["cantidad"])} ejemplares.')
        elif len(escs) == 1 and st.button(
                "Añadir a la planificación", type="primary",
                key=f'planificar_{p["etiqueta"]}'):
            plan_produccion.guardar(p, escs[0]["cantidad"])
            st.rerun()

    # El contrato del cliente, si lo hay: la otra mitad de la vigencia.
    dil = consola.analisis_diligencia(estado.get("contratos") or [])
    if dil.get("aplica"):
        d = dil["documentos"][0]
        st.caption(f'Contrato del cliente: {d["etiqueta"].lower()}'
                   + (f', quedan {d["dias"]} días.' if d["dias"] is not None
                      else "."))

    # ---- 2 · La planificación de Martín, entera y sin tocar --------------
    st.divider()
    st.markdown("#### La planificación completa · IAlert Producción")
    st.caption("La pantalla de Martín tal cual la entregó: todos los pedidos y "
               "sus avisos, la línea de vida (con buscador, filtros, zoom, "
               "scroll y páginas), las máquinas con sus colas y el optimizador, "
               "que sólo propone.")

    # Dos plantas: la línea real (13 órdenes del verano, la del caso 42805) y
    # la planta con carga, cientos de pedidos ficticios para ver cómo se
    # maneja la pantalla un día cualquiera en GraphyCems. La real es la de
    # siempre y no cambia; la otra es una copia aparte (`demo/carga_simulada.py`).
    con_carga = st.toggle(
        "Ver la planta con carga: GraphyCems un día cualquiera, con cientos de "
        "pedidos ficticios",
        key="consola_planta_con_carga",
        help="Apagado: la línea real, con sus 13 órdenes. Encendido: una copia "
             "aparte con unos 140 pedidos en curso y 150 ya servidos, todos "
             "inventados. El pedido de arriba se sigue planificando sobre la "
             "línea real.")
    if con_carga:
        from demo import carga_simulada
        ruta_bd = carga_simulada.asegurar()
        ui.nota("**Planta con carga simulada.** Unos 140 pedidos en curso y "
                "150 ya servidos, <b>todos inventados</b> (referencia «SIM-…»): "
                "editoriales, títulos y tiradas con la forma de los de "
                "GraphyCems, con las fechas contadas desde hoy. Las 13 órdenes "
                "reales van como terminadas, porque a día de hoy ya salieron. "
                "El cálculo es el de Martín; las máquinas, sus estimaciones. Se "
                "rehace sola cada día y no toca la línea real ni el caso de "
                "arriba. Está pensada para la fecha real: con «Usar la fecha "
                "real de hoy» marcado.", tono="espera")
        _, col_regenerar = st.columns([3, 1])
        if col_regenerar.button("Volver a generarla", key="consola_regenerar_carga",
                                 use_container_width=True,
                                 help="Deshace lo que se haya cambiado hoy en "
                                      "la planta con carga."):
            carga_simulada.generar()
            st.rerun()
    else:
        ruta_bd = plan_produccion.RUTA_BD
        if not p["motivo"] and p["razon_fecha"]:
            st.caption(f'Para verla como en el día de este pedido, desmarca «Usar '
                       f'la fecha real de hoy» y pon el '
                       f'{p["fecha_plan"].strftime("%d/%m/%Y")}.')
        ui.nota("**Pedidos reales, planta estimada.** La planificación lleva las "
                "órdenes reales de GraphyCems del verano de 2026 (cliente, cantidad, "
                "fecha de la orden y fecha de salida, leídos de cada orden). Las "
                "cinco máquinas, su capacidad y su preparación, y el margen, son "
                "estimaciones de Martín (pestaña «Máquinas» y "
                "<code>produccion/configuracion.toml</code>), pendientes de cerrar "
                "con GraphyCems. Los pedidos «SIM-…» de la simulación entran en la "
                "misma planificación: bórralos antes de enseñar un caso.",
                tono="espera")
    produccion.mostrar(ruta_bd=ruta_bd,
                       carpeta_pdfs=plan_produccion.CARPETA_PDFS)


def _ddmm(esc, campo):
    v = (esc["evaluacion"] or {}).get(campo)
    return date.fromisoformat(v).strftime("%d/%m/%Y") if v else "—"


def pantalla_consola():
    """
    La aplicación: un sistema que ya está funcionando y un operario que llega.

    Por qué no es un recorrido de pantallas
    ----------------------------------------
    La versión anterior era un asistente de seis pasos con su barra de progreso.
    Se entendía, pero se entendía como una demostración. Lo que hay que enseñar
    es un producto, y la diferencia práctica es quién manda: en un asistente
    manda el guion, y en un producto manda lo que está ocurriendo.

    Aquí el sistema ya ha leído la documentación que había, ha contrastado cada
    pedido consigo mismo y tiene una cola de alarmas abiertas antes de que nadie
    abra la pantalla. El operario no arranca nada: se pone al mando.

    Las cuatro partes del esquema
    ------------------------------
    · flujo continuo — la barra de arriba y la cola de alarmas
    · herramientas   — tres análisis sobre la alarma que se esté atendiendo
    · ontología      — quién eres y qué te deja hacer ESTA alarma
    · aprendizaje    — lo ya decidido vuelve como precedente
    """
    docs = _consola_docs()
    docs, avisos = clasificacion.anotar_tipos(
        docs, auditoria.clasificar, auditoria.TIPOS, "determinista",
        permiso=llm.permiso_de(auditoria.FICHA))

    # El sistema procesa lo que ha ENTRADO, no todo lo que haya en la carpeta.
    # La diferencia importa para que la demo se entienda: si la alarma ya está
    # ahí al abrir, no se ve de dónde sale.
    todos_lotes = consola.lotes(docs)
    recibidos = st.session_state.setdefault("consola_recibidos", set())
    entrados = ([d for lote, ds in todos_lotes.items() if lote in recibidos
                 for d in ds]
                + st.session_state.get("consola_subidos", []))
    estado = consola.arrancar(entrados, auditoria.clasificar)
    resueltas = st.session_state.setdefault("consola_resueltas", set())
    # Lo que ya se decidió no se vuelve a preguntar (ejemplo 1 de Fabián,
    # 06/11). La decisión se lee de la memoria guardada, no de la sesión: si se
    # reinicia la aplicación y entra otra vez el mismo expediente, la alarma
    # sale ya resuelta, con quién la cerró y en qué se apoyó.
    guardadas = {}
    for _a in estado["alarmas"]:
        _reg = memoria.decision_guardada(_a["etiqueta"], _a["principal"])
        if _reg:
            guardadas[_a["id"]] = _reg
            if _a["id"] not in resueltas:
                st.session_state.setdefault(
                    f'resultado_{_a["id"]}', _resultado_guardado(_reg))
    resueltas = resueltas | set(guardadas)
    abiertas = [a for a in estado["alarmas"] if a["id"] not in resueltas]
    # Cada error que detecta la auditoría entra solo en el histórico del
    # módulo de errores precedentes (Álvaro): así sirve de precedente al
    # siguiente sin que nadie lo copie a mano.
    for _a in estado["alarmas"]:
        if consola.es_error_de_pedido(_a):
            try:
                EP.registrar(EP.desde_alarma(_a, consola.contexto_del_caso(_a)))
            except Exception:       # noqa: BLE001 — nunca a costa de la consola
                pass

    onto = autoridad.cargar()
    todos = (onto or {}).get("roles", [])
    # De más bajo a más alto. El operario que abre la consola en una empresa no
    # suele ser el director general, y además así el primer intento enseña el
    # escalón que hay que enseñar.
    roles = [r["rol"] for r in sorted(todos, key=lambda r: -r["nivel"])]
    yo = identidad.ficha(st.session_state.get("consola_usuario"))
    operario = (yo or {}).get("rol") or st.session_state.get("consola_rol") \
        or (roles[0] if roles else None)

    # ------------------------------------------------- 1 · ENTRADA DEL USUARIO
    #
    # La pantalla 1 del guion de Fabián, y ahora con usuario y contraseña.
    #
    # Antes había aquí un desplegable de roles. Se entendía, pero se entendía
    # como lo que era —un menú de la demostración—, y eso contamina todo lo que
    # viene detrás: si el rol se elige de una lista, el permiso que el sistema
    # aplica más tarde parece elegido también. Una puerta con usuario y
    # contraseña no añade seguridad ninguna (ver `demo/identidad.py`), pero
    # cambia quién manda en la frase: ya no es «elijo ser director», es «soy
    # Jorge Hernández y la aplicación sabe lo que eso significa».
    if not st.session_state.get("consola_dentro"):
        st.markdown(
            '<div class="hero"><div class="eyebrow">GraphyCems · entrada</div>'
            '<h1>Inicia sesión</h1>'
            '<div class="meta">La identidad, el puesto y los permisos no se '
            'infieren ni se eligen: se leen de la ontología de la empresa, y de '
            'ellos depende qué vas a poder hacer con lo que encuentres.</div>'
            '</div>', unsafe_allow_html=True)
        if not roles:
            st.error("No hay organigrama cargado: sin él no se puede saber quién "
                     "es nadie ni qué puede hacer.")
            st.stop()

        c_form, c_lado = st.columns([3, 2])
        with c_form.form("consola_login", border=True):
            usuario = st.text_input("Usuario", key="login_usuario",
                                    placeholder="encargado.turno")
            clave = st.text_input("Contraseña", type="password",
                                  key="login_clave")
            enviado = st.form_submit_button("Entrar", type="primary",
                                            use_container_width=True)
        if enviado:
            quien, motivo = identidad.entrar(usuario, clave)
            if not quien:
                c_form.error(motivo)
            else:
                st.session_state.consola_usuario = quien["usuario"]
                st.session_state.consola_dentro = True
                st.rerun()

        with c_lado:
            ui.naturaleza(naturaleza.capas_de("sesion"))

        # La contraseña, a la vista. Esconderla en una demostración sugiere un
        # control de acceso que no existe; enseñarla deja claro qué es esto.
        with st.expander("Usuarios de la demostración"):
            st.caption(f'Esto **no es autenticación**: es la puerta de la '
                       f'demostración. La contraseña es `{identidad.CLAVE}` para '
                       f'todos. Lo que sí es real es lo que ocurre al pasar: el '
                       f'puesto y los permisos salen de la ontología, no de '
                       f'aquí.')
            st.dataframe(
                pd.DataFrame([{
                    "Usuario": p["usuario"], "Puesto": p["puesto"],
                    "Fila de la matriz de autoridad": p["rol"],
                } for p in identidad.usuarios()]),
                hide_index=True, use_container_width=True)
            st.caption("No hay nombres de personas: el usuario **es el puesto**. "
                       "La autoridad la lleva el puesto, no quien lo ocupa — la "
                       "matriz de Pablo no dice que fulano pueda validar, dice "
                       "que los Encargados de Turno pueden.")
            st.caption("Para ver los dos escalones de la decisión: entra como "
                       "**encargado.turno** (propone) y después como "
                       "**ingeniero.jefe** (valida y cierra).")
        return

    # ----------------------------------------------- EL REGISTRO DE ACTIVIDAD
    #
    # Pantalla propia, y no una sección más dentro del puesto.
    #
    # Es un sitio al que se va a mirar, no algo que se lee de paso: «¿qué se ha
    # hecho aquí desde ayer?», «¿quién tocó este pedido?». Metido debajo de la
    # ficha del puesto obligaba a pasarlo por encima cada vez que alguien entra
    # a subir documentos, y lo que se pasa por encima deja de leerse.
    #
    # Va antes que la recepción para que se pueda abrir desde cualquier punto
    # del recorrido sin perder lo que haya en marcha: la cola, las propuestas a
    # medias y la sesión siguen exactamente donde estaban al volver.
    if st.session_state.get("consola_pantalla") == "registro":
        acciones = memoria.historial()
        mem = memoria.resumen()
        st.markdown(
            '<div class="hero"><div class="eyebrow">GraphyCems · registro</div>'
            '<h1>Registro de actividad</h1>'
            '<div class="meta">Todo lo que se ha hecho sobre incidencias, lo '
            'más reciente primero: quién lo propuso o lo cerró, qué decidió, '
            'cuándo y por qué. Las propuestas cuentan — alguien miró la '
            'incidencia y dijo qué haría, aunque no pudiera cerrarla.</div>'
            '</div>', unsafe_allow_html=True)

        ui.franja_cifras([
            (mem["acciones"], "acciones registradas"),
            (mem["propuestas"], "propuestas"),
            (mem["decisiones"], "decisiones cerradas"),
            (mem["criterios"], "criterios guardados"),
        ])

        c_vol, c_ver, c_bor = st.columns([2, 2, 2])
        if c_vol.button("← Volver a la consola", type="primary",
                        use_container_width=True, key="reg_volver"):
            st.session_state.consola_pantalla = "consola"
            st.rerun()
        solo_criterios = c_ver.toggle("Ver sólo los criterios guardados",
                                      key="reg_solo_criterios")
        # Vaciar el registro no es una función de producto: en una empresa esto
        # no se borra. Está aquí porque una demostración se ensaya varias veces
        # y llega el día con el registro lleno de las pruebas de ayer — y lo que
        # se enseña entonces no es el sistema, es el ensayo.
        with c_bor.popover("Vaciar el registro", use_container_width=True):
            st.caption("Borra TODAS las acciones y los criterios guardados. "
                       "Existe para poder ensayar la demostración desde cero; "
                       "en un despliegue real un registro de decisiones no se "
                       "borra.")
            if st.button("Sí, vaciarlo", type="primary", key="reg_vaciar"):
                memoria.olvidar()
                EP.olvidar()
                st.session_state.consola_resueltas = set()
                for k in [k for k in st.session_state
                          if k.startswith(("propuesta_", "just_", "resultado_",
                                           "criterio_"))]:
                    st.session_state.pop(k, None)
                st.rerun()

        ui.registro_actividad(
            [a for a in acciones if a.get("es_criterio")] if solo_criterios
            else acciones)

        # Los criterios de lectura van aparte de las decisiones: no resuelven
        # ningún pedido, dicen cómo leer todos (ver `nucleo/criterios.py`).
        _crit = criterios.activos()
        st.markdown(f"### Criterios de lectura de la planta · {len(_crit)}")
        st.caption("Cómo trabaja la planta, dicho por alguien de la planta. Un "
                   "criterio cambia cómo se leen todas las órdenes; una "
                   "decisión resuelve un pedido. Por eso se guardan aparte.")
        if not _crit:
            _cv = acabados.CONVENCION
            with st.container(border=True):
                st.markdown(f'**{_cv["enunciado"]}**')
                st.caption(f'De serie · lo afirma {criterios.cita(_cv)} — '
                           f'«{_cv["fuente"]["cita"]}»')
        for _c in _crit:
            with st.container(border=True):
                c1, c2 = st.columns([5, 1])
                c1.markdown(f'**{_c["enunciado"]}**')
                _fc = _c.get("fuente") or {}
                c1.caption(f'Lo afirma {criterios.cita(_c)}'
                           + (f' — «{_fc["cita"]}»' if _fc.get("cita") else "")
                           + f' · incorporado por {_c.get("registrado_por")} el '
                             f'{consulta._cuando(_c.get("cuando"))}'
                           + (f' · desde {_c["origen"]}' if _c.get("origen")
                              else ""))
                if c2.button("Retirar", key=f'retirar_{_c["clave"]}',
                             use_container_width=True):
                    criterios.retirar(_c["clave"],
                                      st.session_state.get("consola_usuario")
                                      or "—")
                    st.rerun()

        if acciones:
            st.caption("Un criterio vuelve la próxima vez que aparezca una "
                       "incidencia de la misma clase sobre el mismo tipo de "
                       "documento. Una excepción y una propuesta, no: constan y "
                       "se quedan aquí.")
        return

    # --------------------------------------------- 2 · RECEPCIÓN Y PROCESAMIENTO
    #
    # La pantalla 2 del guion, y la que hace creíble todo lo demás. Una alarma
    # que ya está ahí cuando abres la aplicación no enseña de dónde sale; hay que
    # ver entrar los documentos y ver al sistema pararse en uno.
    #
    # Se puede volver aquí en cualquier momento y meter más: eso es lo que hace
    # que parezca un sistema en marcha y no un guion. En la demostración conviene
    # empezar por un pedido que cuadra —para que se vea que el sistema
    # distingue— y meter después el que no.
    pendientes = {k: v for k, v in todos_lotes.items() if k not in recibidos}

    if (st.session_state.get("consola_pantalla") == "recepcion"
            or not (recibidos or st.session_state.get("consola_subidos"))):
        st.markdown(
            '<div class="hero"><div class="eyebrow">GraphyCems · puesto de '
            'trabajo</div><h1>Tu puesto</h1>'
            '<div class="meta">Lo primero que ve quien entra no es una bandeja: '
            'es su sitio en la empresa. De ahí sale lo que podrá hacer más '
            'tarde con una alarma, y por eso va antes que la alarma.</div>'
            '</div>', unsafe_allow_html=True)

        # --- Quién eres ---------------------------------------------------
        if yo:
            ui.ficha_puesto(yo)
            if not yo["rol_en_la_matriz"]:
                ui.nota(
                    f'<b>Este puesto no tiene fila en la matriz de autoridad.</b> '
                    f'«{html.escape(yo["rol"])}» aparece en la ficha de puesto '
                    f'pero no entre los ocho roles que reparten el mando, así '
                    f'que el sistema no sabe qué le deja hacer. No es que no '
                    f'pueda: es que no consta, y son dos cosas distintas.',
                    tono="espera")
            st.markdown("**Lo que este puesto puede y lo que no**")
            st.caption("No está escrito a mano en ningún sitio: por cada área se "
                       "le pregunta a la ontología si este rol puede proponer y "
                       "si puede validar, y la respuesta se coloca donde "
                       "corresponde.")
            ui.permisos_del_puesto(yo["permisos"])

            # --- El organigrama de Pablo, dentro y con la piel de la app ---
            #
            # Antes se abría en otra pestaña, sirviendo su HTML original. Se
            # veía, pero se veía que era OTRA COSA: otra tipografía, otros
            # colores, otro sitio. Un organigrama que vive fuera se lee como
            # documentación adjunta; metido aquí se lee como lo que es — la
            # parte del sistema que decide quién puede cerrar una incidencia.
            with st.expander("Ver el organigrama de la empresa"):
                st.caption("La matriz de autoridad tal como la reparte Pablo. "
                           "Tu puesto va resaltado: de ahí sale lo de arriba, y "
                           "de ahí saldrá si puedes cerrar una incidencia o "
                           "sólo proponerla.")
                ui.organigrama(onto, rol_propio=yo.get("rol"))
            ui.naturaleza(naturaleza.capas_de("sesion"), pie=False)
            st.divider()

        # --- Y lo que entra por la puerta ---------------------------------
        st.markdown("### Entrada de documentación")
        st.caption("Así es como entra el trabajo: por tandas, según la manda el "
                   "cliente o la genera producción. El sistema las lee, agrupa "
                   "por pedido y contrasta cada grupo consigo mismo.")
        ui.naturaleza(naturaleza.capas_de("procesamiento"))

        if recibidos or st.session_state.get("consola_subidos"):
            st.caption(f'Ya auditados: {estado["pedidos"]} pedido(s), '
                       f'{len(estado["limpios"])} sin incidencias y '
                       f'{len(abiertas)} alarma(s) abierta(s).')

        nuevos = []
        origen = None

        st.markdown("**Añadir documentos**")
        st.caption("La orden de fabricación y la documentación de cliente del "
                   "mismo pedido. Se pueden soltar de dos en dos, que es como "
                   "llegan.")
        subidos = st.file_uploader(
            "Documentos en PDF", type=["pdf", "txt"],
            accept_multiple_files=True, key=f'up_{st.session_state.get("up_n", 0)}',
            label_visibility="collapsed")
        if subidos and st.button("Auditar documentos", type="primary",
                                 key="rec_auditar"):
            with tempfile.TemporaryDirectory() as tmp:
                nuevos = [d for d in P.leer_subidos(subidos, tmp, ocr=P.hay_ocr())
                          if not d.get("huerfano")]
            # Los PDF se quedan en la sesión para poder abrirlos desde los
            # precedentes («Ver pedido», «Ver orden de fabricación»). Sólo en la
            # sesión: son documentación de cliente y no se guardan en disco.
            st.session_state.setdefault("consola_ficheros", {}).update(
                {f.name: f.getvalue() for f in subidos})
            origen = "subidos"

        if pendientes:
            with st.expander(f'…o usar la bandeja de ejemplo '
                             f'({len(pendientes)} tanda(s) en espera)'):
                st.caption("Documentos inventados de principio a fin y marcados "
                           "como tales. Sirven para recorrer la consola sin "
                           "depender de documentación de cliente.")
                elegidos = []
                for lote, ds in pendientes.items():
                    etiqueta = (f'{lote} — {len(ds)} documento(s)'
                                if lote != "expediente" else
                                f'{lote} — contrato marco del cliente')
                    if st.checkbox(etiqueta, value=False, key=f"rec_{lote}"):
                        elegidos.append(lote)
                if elegidos and st.button("Auditar la selección",
                                          key="rec_procesar"):
                    nuevos = [d for l in elegidos for d in todos_lotes[l]]
                    origen = set(elegidos)

        if not nuevos:
            if recibidos or st.session_state.get("consola_subidos"):
                st.button("Volver a la consola", key="rec_volver",
                          on_click=lambda: st.session_state.update(
                              consola_pantalla="consola"))
            else:
                st.info("Sube los documentos de un pedido para empezar.")
            c_reg, c_sal, _ = st.columns([2, 2, 1])
            if c_reg.button(f'Registro de actividad '
                            f'({len(memoria.historial())})',
                            use_container_width=True, key="rec_registro"):
                st.session_state.consola_pantalla = "registro"
                st.rerun()
            if c_sal.button("Cerrar sesión", use_container_width=True,
                            key="rec_salir"):
                st.session_state.consola_dentro = False
                st.session_state.pop("consola_usuario", None)
                st.rerun()
            return

        # --- «Auditando documentos…»
        #
        # Los pasos se pintan de uno en uno con una pausa corta. Cada uno ocurre
        # de verdad; la pausa sólo los hace visibles. Un resultado que aparece
        # instantáneo parece una constante escrita a mano, y lo que hay que
        # entender es que detrás hay trabajo.
        hueco = st.empty()
        for i in range(len(consola.PASOS_AUDITORIA)):
            with hueco.container():
                ui.auditando(consola.PASOS_AUDITORIA, i)
            time.sleep(0.75)

        nuevos, avisos_n = clasificacion.anotar_tipos(
            nuevos, auditoria.clasificar, auditoria.TIPOS, "determinista",
            permiso=llm.permiso_de(auditoria.FICHA))
        paso = consola.arrancar(nuevos, auditoria.clasificar)
        with hueco.container():
            ui.auditando(consola.PASOS_AUDITORIA, len(consola.PASOS_AUDITORIA))

        for a in avisos_n:
            st.info(a)

        # --- El resultado, pedido a pedido
        for r in paso["resultados"]:
            filas = [{"nombre": d["nombre"], "tipo": d["tipo"],
                      "estado": "leído",
                      "dispara": r["estado"] == "incidencia" and d["tipo"] == "orden"}
                     for d in r["documentos"]]
            ui.recibo(f'Pedido {r["etiqueta"]}', filas, estado=r["estado"])

            if r["estado"] == "incompleto":
                ui.nota(f'<b>No se puede contrastar todavía.</b> {r["motivo"]}',
                        tono="espera")
                continue

            # Lo leído, campo a campo — también cuando todo cuadra. Un «sin
            # incidencias» que no dice qué se ha mirado no tranquiliza a nadie.
            st.markdown("**Lo que ha leído de cada documento**")
            ui.cotejo(consola.cotejo(r))
            comparados = sum(1 for f in consola.cotejo(r) if f["comparado"])

            if r["estado"] == "limpio":
                st.success(f'**Pedido {r["etiqueta"]}: todo correcto.** '
                           f'{comparados} campo(s) comparados entre la orden y '
                           f'la documentación de cliente, y coinciden todos. No '
                           f'hace falta que lo mire nadie.')
            else:
                p_ = r["discrepancias"][0]
                st.error(f'**Posible incongruencia · pedido {r["etiqueta"]}** — '
                         f'{p_["etiqueta"]}: {_miles(p_["valor_cliente"])} '
                         f'contra {_miles(p_["valor_orden"])}. '
                         f'{len(r["discrepancias"])} diferencia(s) sobre '
                         f'{comparados} campo(s) comparados.')

        if paso["contratos"]:
            ui.nota(f'<b>{len(paso["contratos"])} documento(s) contractual(es)</b> '
                    f'— no pertenecen a ningún pedido. Quedan en el expediente '
                    f'del cliente y los usa la herramienta de diligencia.',
                    tono="espera")

        # Se guarda lo auditado para que la consola lo tenga.
        if origen == "subidos":
            st.session_state.consola_subidos = (
                st.session_state.get("consola_subidos", []) + nuevos)
            st.session_state.up_n = st.session_state.get("up_n", 0) + 1
        elif origen:
            st.session_state.consola_recibidos = recibidos | origen
        st.session_state.consola_pantalla = "consola"

        # Lo que ha entrado y tiene análisis, dicho AQUÍ.
        #
        # Quien sube un presupuesto o un contrato está en esta pantalla, y si lo
        # único que ve es «ir a la consola» tiene que ir a buscar el botón en
        # otro sitio. El camino a la herramienta se ofrece donde está la
        # persona, no donde está la sección.
        _disp_rec = ((paso.get("alarmas_precedentes") or [])
                     + (paso.get("alarmas_vigencia") or []))
        for a in _disp_rec:
            _h, _ = flujo.encaminar(a)
            ui.nota(f'<b>{html.escape(a["principal"]["etiqueta"])}</b> — '
                    f'{html.escape(str(a["principal"]["valor_cliente"]))}. '
                    f'Lo atiende {html.escape(_h["nombre"]) if _h else "—"}.',
                    tono="espera")
            if st.button(f'Abrir el panel · {a["etiqueta"]}',
                         key=f'rec_disp_{a["id"]}', type="primary"):
                st.session_state.consola_alarma = a["id"]
                st.session_state.pop("consola_vista", None)
                st.session_state.consola_pantalla = "consola"
                st.rerun()

        n_alarmas = len(paso["alarmas"])
        if n_alarmas:
            st.button(f'Atender {n_alarmas} alarma(s)', type="primary",
                      key="rec_alarmas")
        else:
            st.button("Ir a la consola", type="primary", key="rec_sin")
        return

    ui.barra_consola(
        "GraphyCems · Consola de control",
        f'En marcha · {estado["documentos"]} documentos leídos',
        yo["puesto"] if yo else operario)

    mem = memoria.resumen()
    # El expediente cuenta.
    #
    # Las cuatro cifras eran todas de pedidos, y con una tanda que sólo trae
    # contratos la pantalla se quedaba en «0 pedidos analizados · 0
    # despachados», que se lee como que no ha pasado nada. Había pasado: se
    # habían leído dos contratos y se había cerrado una alarma sola.
    _n_exp = estado.get("documentos_expediente") or 0
    ui.franja_cifras([
        ((f'{estado["pedidos"]}+{_n_exp}' if _n_exp else estado["pedidos"]),
         "pedidos + expediente" if _n_exp else "pedidos analizados"),
        (len(estado["limpios"]) + len(resueltas), "despachados"),
        (len(abiertas), "alarmas abiertas"),
        (mem["decisiones"], "decisiones en memoria"),
    ])

    # Se puede volver a recepción en cualquier momento. Es lo que convierte la
    # demo en un sistema: metes otra tanda y la alarma salta delante de quien
    # está mirando, en vez de haber estado ahí desde el principio.
    c_rec, c_reg, c_sal = st.columns([2, 2, 2])
    if c_rec.button("Entra más documentación", use_container_width=True,
                    key="ir_recepcion"):
        st.session_state.consola_pantalla = "recepcion"
        st.rerun()
    if c_reg.button(f'Registro de actividad ({len(memoria.historial())})',
                    use_container_width=True, key="ir_registro"):
        st.session_state.consola_pantalla = "registro"
        st.rerun()
    # Cerrar sesión NO borra lo auditado ni las propuestas a medias: sólo
    # cambia quién está delante. Es lo que permite enseñar el escalón de
    # autoridad de verdad —el encargado propone, sale, y entra el director a
    # cerrar— en vez de simularlo cambiando una opción de un menú.
    if c_sal.button(f'Cerrar sesión ({(yo or {}).get("puesto", operario)})',
                    use_container_width=True, key="consola_salir"):
        st.session_state.consola_dentro = False
        st.session_state.pop("consola_usuario", None)
        st.session_state.pop("consola_alarma", None)
        st.session_state.pop("consola_vista", None)
        st.rerun()
    for a in avisos:
        st.info(a)

    # Una alarma recién cerrada NO desaparece de la pantalla: se queda enseñando
    # cómo quedó, con su rastro, hasta que el operario vuelve a la cola. Si se
    # cerrara sola se perdería justo el momento que hay que ver — el pedido
    # respondiendo ya con el valor decidido.
    # Las fichas que se pueden abrir: las de la cola y las de los análisis
    # disponibles, que ya no van en la cola pero sí se abren igual.
    _abribles = estado.get("todas_las_fichas") or estado["alarmas"]
    activa = st.session_state.get("consola_alarma")
    if activa and activa not in [a["id"] for a in _abribles]:
        activa = st.session_state.consola_alarma = None

    # ------------------------------------------------------------- LA COLA
    if not activa:
        # El marcador del guion: «4 correctos · 1 incidencia». Dice de un
        # vistazo que el sistema no avisa de todo lo que mira.
        _leido = []
        if estado["pedidos"]:
            _leido.append(f'los {estado["pedidos"]} pedidos')
        if _n_exp:
            _leido.append(f'{_n_exp} documento(s) del expediente')
        # Las alarmas abiertas se parten en dos: las incongruencias de verdad y
        # los avisos que no son un problema (ya tolerados antes, o la forma
        # normal de trabajar de la planta). Las dos se ven; no pesan igual.
        _suaves = {a["id"]: consola.aviso_suave(a) for a in abiertas}
        criticas = [a for a in abiertas if not _suaves[a["id"]]]
        avisos = [a for a in abiertas if _suaves[a["id"]]]
        st.markdown(
            f'**{len(estado["limpios"])} pedido(s) correcto(s) · '
            f'{len(criticas)} incidencia(s) abierta(s)'
            + (f' · {len(avisos)} aviso(s) sin importancia' if avisos else '')
            + f'** — el sistema ha '
            f'contrastado {" y ".join(_leido) or "lo que había"} de la bandeja'
            + (f' y ya se han resuelto {len(resueltas)}.' if resueltas else '.'))
        ui.naturaleza(naturaleza.capas_de("vigilancia"))
        _aviso = st.session_state.pop("consola_aviso", None)
        if _aviso:
            st.success(_aviso)

        # Lo que se ha callado solo, dicho en voz alta.
        #
        # Es el momento que más vale de todo el módulo de Martín y el que peor
        # se ve: la alarma desaparece y no queda ni rastro de por qué. Contarlo
        # convierte una pantalla vacía en el sistema explicando una decisión que
        # ha tomado él.
        for s in estado.get("vigencia_silenciadas") or []:
            st.success(
                f'**{s["nombre"]} ya no avisa, y nadie lo ha apagado.** Ha '
                f'entrado **{s["sustituido_por"]}**, que es posterior y del '
                f'mismo expediente, así que el anterior queda sustituido y su '
                f'aviso deja de tener a quién avisar.')
        st.markdown("### Incidencias abiertas")
        st.caption("Una fila por incongruencia, no por pedido. Un pedido puede "
                   "traer dos diferencias que no se deciden igual: una cantidad "
                   "diez veces mayor hay que corregirla, y diez gramos de más en "
                   "la cubierta puede darlos por buenos quien manda.")
        if not criticas:
            st.success("No queda ninguna incidencia abierta. El sistema sigue "
                       "leyendo lo que entre."
                       + (" Hay avisos debajo, pero ninguno es un problema."
                          if avisos else ""))
        for a in criticas:
            p = a["principal"]
            # Cada clase de alarma se cuenta con sus palabras. La plantilla de
            # la discrepancia —«el cliente pide N y la orden manda fabricar M»—
            # aplicada a un contrato producía una frase sin sentido.
            if flujo.clase_de(a) == "presupuesto_nuevo":
                n = p.get("n_precedentes") or 0
                ui.tarjeta_alarma(
                    consola.etiqueta_severidad(p),
                    f'Trabajo nuevo · {a["etiqueta"]}',
                    (f'{n} orden(es) anterior(es) parecida(s) en el archivo'
                     if n else "Ninguna orden anterior compatible"),
                    (f'La más parecida es **{p["mejor"]}**.' if p.get("mejor") else "")
                    + (f' {p["sin_comprobar"]} de los requisitos obligatorios no '
                       f'se han podido comprobar.' if p.get("sin_comprobar") else ""),
                    revisar=bool(p.get("sin_comprobar")))
            elif flujo.clase_de(a) == "vencimiento":
                _d = p.get("dias_preaviso")
                _cuando = ("se pasó hace %d días" % abs(_d) if _d is not None and _d < 0
                           else "quedan %d días" % _d if _d is not None
                           else "sin fecha de aviso")
                ui.tarjeta_alarma(
                    consola.etiqueta_severidad(p),
                    f'Expediente · {a["etiqueta"]}',
                    f'{p["valor_cliente"]}',
                    (f'Vence el {p["fecha_caducidad"].strftime("%d/%m/%Y")} y '
                     f'exige avisar con {p["preaviso_dias"]} días: {_cuando}.'
                     if p.get("fecha_caducidad") and p.get("preaviso_dias")
                     else f'Vence el {p["valor_orden"]}.'),
                    revisar=False)
            elif p.get("campo") == "hendido":
                ui.tarjeta_alarma(
                    consola.etiqueta_severidad(p),
                    f'Pedido {a["etiqueta"]} · hendido',
                    (f'Hendido: el pedido lo exige y la orden no lo menciona'
                     if p.get("tipo") == "pregunta" and p["valor_cliente"] == acabados.VALOR_EXIGE
                     else f'Hendido: el pedido dice «{p["valor_cliente"]}» y la '
                          f'orden «{p["valor_orden"]}»'),
                    (f'Pregunta para la planta: {p["pregunta"]}'
                     if p.get("tipo") == "pregunta" else
                     ((a.get("acabados") or {}).get("hendido") or {}).get(
                         "explicacion") or
                     "Incongruencia expresa entre los dos documentos."),
                    revisar=p.get("tipo") == "pregunta")
            else:
                imp = flujo.impacto(p)
                nota_rev = consola.nota_de_revision(p)
                _rep = _ya_ha_salido(a)
                ui.tarjeta_alarma(
                    consola.etiqueta_severidad(p),
                    f'Pedido {a["etiqueta"]} · {p["etiqueta"].lower()}',
                    f'{p["etiqueta"]}: el cliente pide {_miles(p["valor_cliente"])} '
                    f'y la orden manda fabricar {_miles(p["valor_orden"])}',
                    (f'**{_miles(imp["exceso"])} unidades de más**, '
                     f'{imp["veces"]:g} veces lo pedido.' if imp else "")
                    + (f' {nota_rev}' if nota_rev else "")
                    + _linea_precedentes(a),
                    revisar=bool(nota_rev),
                    repetida=(_rep or {}).get("casos") or 0)
            if st.button(f'Atender · {a["etiqueta"]} · {p["etiqueta"].lower()}',
                         key=f'atender_{a["id"]}', type="primary"):
                st.session_state.consola_alarma = a["id"]
                st.session_state.pop("consola_vista", None)
                st.rerun()

        # ------------------------------------------- AVISOS SIN IMPORTANCIA
        if avisos:
            st.markdown("### Avisos · no son un problema")
            st.caption("El sistema los ha visto y los enseña, pero no son "
                       "incongruencias: o ya se marcaron como tolerables en "
                       "otro pedido, o son la forma normal de trabajar de la "
                       "planta. Se confirman con un clic.")
        for a in avisos:
            p = a["principal"]
            sv = _suaves[a["id"]]
            if sv["motivo"] == "habitual":
                ui.tarjeta_alarma(
                    "Aviso · lo normal", f'Pedido {a["etiqueta"]} · hendido',
                    "Hendido: el pedido lo exige y la orden no lo menciona",
                    "Es lo normal: en las órdenes de fabricación el hendido se "
                    "da por hecho y sólo se escribe cuando **no** se hace («sin "
                    "hendidos»). No es un problema.", suave=True)
            else:
                u = sv["ultimo"]
                fu = u.get("fuente") or {}
                ui.tarjeta_alarma(
                    "Aviso · ya tolerado antes",
                    f'Pedido {a["etiqueta"]} · {p["etiqueta"].lower()}',
                    f'{p["etiqueta"]}: el cliente pide {_miles(p["valor_cliente"])} '
                    f'y la orden pone {_miles(p["valor_orden"])}',
                    f'Esta misma diferencia ya se marcó como **tolerable** en el '
                    f'pedido **{u.get("pedido")}** ({consulta._cuando(u.get("cuando"))[:10]}, '
                    f'{u.get("validada_por")}'
                    + (f', confirmado por {fu["quien"]}' if fu.get("quien") else "")
                    + '). No es un problema: basta con confirmarlo.',
                    suave=True)
            if st.button(f'Atender · {a["etiqueta"]} · {p["etiqueta"].lower()}',
                         key=f'atender_{a["id"]}'):
                st.session_state.consola_alarma = a["id"]
                st.session_state.pop("consola_vista", None)
                st.rerun()

        # Lo ya resuelto, con su fuente. Es la mitad del ejemplo 1: el sistema
        # no vuelve a preguntar lo que ya se contestó, y dice por qué no.
        _res = [a for a in estado["alarmas"] if a["id"] in resueltas]
        if _res:
            st.markdown("### Ya resueltas")
            for a in _res:
                p = a["principal"]
                reg = guardadas.get(a["id"]) or (
                    st.session_state.get(f'resultado_{a["id"]}') or {}
                ).get("registro") or {}
                f = reg.get("fuente") or {}
                with st.container(border=True):
                    c1, c2 = st.columns([4, 1])
                    c1.markdown(
                        f'**Pedido {a["etiqueta"]} · {p["etiqueta"].lower()}** — '
                        f'cliente {_miles(p["valor_cliente"])}, orden '
                        f'{_miles(p["valor_orden"])} → queda '
                        f'**{_miles(reg.get("valor_decidido") or "—")}**')
                    c1.caption(
                        f'Cerrada por {reg.get("validada_por") or "—"} · '
                        f'{consulta._cuando(reg.get("cuando"))}'
                        + (f' · confirmada por {f["quien"]}'
                           + (f' ({f["fecha"]})' if f.get("fecha") else "")
                           if f.get("quien") else "")
                        + (f' — «{reg["justificacion"]}»'
                           if reg.get("justificacion") else ""))
                    if c2.button("Ver", key=f'ver_res_{a["id"]}',
                                 use_container_width=True):
                        st.session_state.consola_alarma = a["id"]
                        st.session_state.pop("consola_vista", None)
                        st.rerun()

        # Lo que no avisa porque hay un criterio de la planta que lo explica.
        # Un aviso que se calla tiene que decir por qué, o no se distingue de
        # un sistema que no ha mirado.
        for _r in estado.get("resultados") or []:
            _h = (_r.get("acabados") or {}).get("hendido") or {}
            if _h.get("estado") == "conforme" and _h.get("criterio"):
                ui.nota(f'<b>Pedido {html.escape(_r["etiqueta"])} · hendido — '
                        f'sin alerta.</b> {html.escape(_h["explicacion"])} '
                        f'<br>Criterio de lectura: '
                        f'{html.escape(criterios.cita(_h["criterio"]))}.',
                        acento=True)

        _bloque_consulta("cola")

        if estado["limpios"]:
            with st.expander(f'Despachados sin incidencias '
                             f'({len(estado["limpios"])})'):
                st.caption("El sistema los ha contrastado y no ha encontrado "
                           "nada. No han molestado a nadie, y ésa es la mitad "
                           "del trabajo que hace.")
                for r in estado["limpios"]:
                    st.markdown(f'- **Pedido {r["etiqueta"]}** — '
                                f'{r["n"]} documentos, todos coinciden.')
        # ---------------------------------------- ANÁLISIS DISPONIBLES
        #
        # Lo que ha entrado y no produce incidencia, pero sí tiene quien lo
        # mire. Un contrato que vence y un trabajo que quizá ya se fabricó no
        # son incongruencias: nadie tiene que corregir nada. Enseñarlos como
        # alarmas igualaba dos cosas distintas y llenaba la cola de avisos que
        # no piden decisión — y, peor, hacía que «no hay incidencias» y «hay
        # algo que mirar» no pudieran ser verdad a la vez, que es justo el
        # estado normal de una planta.
        _disponibles = ((estado.get("alarmas_precedentes") or [])
                        + (estado.get("alarmas_vigencia") or []))

        # Y si NO hay análisis, decir por qué.
        #
        # Éste era el fallo de verdad: con un presupuesto dentro y sin análisis
        # disponible, la pantalla no decía absolutamente nada — ni el botón ni
        # el motivo de que no lo hubiera. Un sistema que no puede hacer algo y
        # se calla es indistinguible de uno roto, y esa frase se repite en todo
        # este proyecto como para que la pantalla principal la incumpla.
        if not _disponibles:
            # Una sola nota, aunque entren varias órdenes: repetida una vez por
            # documento llenaba la pantalla con el mismo párrafo y tapaba lo
            # que importa.
            _sin = [(_d, consola.por_que_sin_analisis(_d)) for _d in entrados]
            _sin = [(_d, _m) for _d, _m in _sin if _m]
            if _sin:
                _nombres = ", ".join(html.escape(_d.get("nombre") or "documento")
                                     for _d, _ in _sin)
                ui.nota(f'<b>Sin análisis de similitud disponible</b> '
                        f'({_nombres}). {html.escape(_sin[0][1])}',
                        tono="espera")

        if _disponibles:
            st.markdown("### Análisis disponibles")
            st.caption("No son incidencias: no hay nada que corregir. Son "
                       "preguntas que el sistema puede contestar sobre lo que "
                       "acaba de entrar, cada una con la herramienta del "
                       "compañero a quien le corresponde.")
            for a in _disponibles:
                p = a["principal"]
                herr, _pq = flujo.encaminar(a)
                with st.container(border=True):
                    c1, c2 = st.columns([4, 1])
                    with c1:
                        st.markdown(f'**{p["etiqueta"]}** · {a["etiqueta"]}')
                        st.caption(f'{p["valor_cliente"]} — lo atiende '
                                   f'{herr["nombre"]} ({herr["responsable"]})'
                                   if herr else str(p["valor_cliente"]))
                    if c2.button("Abrir el panel", key=f'abrir_disp_{a["id"]}',
                                 type="primary", use_container_width=True):
                        st.session_state.consola_alarma = a["id"]
                        st.session_state.pop("consola_vista", None)
                        st.rerun()

        # Lo que está en regla, dicho con todas las letras.
        #
        # Es lo que pidió Martín y es la mitad que le faltaba a su herramienta:
        # hasta ahora sólo hablaba cuando algo iba mal, así que un contrato
        # correcto y un contrato ilegible dejaban la misma pantalla. Las dos
        # eran silencio, y son lo contrario la una de la otra.
        #
        # Va con la cuenta atrás delante —«vigente, faltan 274 días»— porque es
        # lo que convierte «no hay alarma» en «lo he mirado, y esto es lo que
        # he visto». Un sistema de vigilancia que no sabe decir que ha mirado
        # no se puede distinguir de uno apagado.
        _conformes = estado.get("vigencia_conformes") or []
        if _conformes:
            st.markdown("### Expedientes en regla")
            st.caption("No levantan ninguna alarma, y eso es un resultado, no "
                       "una ausencia: el sistema ha leído la fecha, ha hecho "
                       "la cuenta y contesta. Se puede entrar igual para fijar "
                       "el aviso antes de que la fecha se acerque.")
            for a in _conformes:
                pr = a["principal"]
                with st.container(border=True):
                    c1, c2 = st.columns([4, 1])
                    with c1:
                        if pr["dias"] is not None:
                            st.markdown(
                                f'**{a["etiqueta"]}** — vigente, faltan '
                                f'**{pr["dias"]} días** '
                                f'(vence el {pr["valor_orden"]})')
                        else:
                            st.markdown(f'**{a["etiqueta"]}** — '
                                        f'sin fecha de caducidad')
                        _extra = (f' · fecha límite para avisar: '
                                  f'{pr["dias_preaviso"]} días '
                                  f'(preaviso de {pr["preaviso_dias"]} '
                                  f'que exige el contrato)'
                                  if pr["dias_preaviso"] is not None else "")
                        st.caption(f'{pr["valor_cliente"]}{_extra}')
                    if c2.button("Abrir el panel", key=f'abrir_ok_{a["id"]}',
                                 use_container_width=True):
                        st.session_state.consola_alarma = a["id"]
                        st.session_state.pop("consola_vista", None)
                        st.rerun()

        if estado["incompletos"]:
            with st.expander(f'Sin poder contrastar '
                             f'({len(estado["incompletos"])})'):
                for r in estado["incompletos"]:
                    ui.nota(f'<b>{r["etiqueta"]}</b> — {r["motivo"]}',
                            tono="espera")

        st.markdown("### Memoria del sistema")
        st.caption("Lo que se ha ido decidiendo. No hay ningún modelo "
                   "entrenado: hay precedente, que es lo que se puede abrir, "
                   "leer y discutir.")
        ui.panel_memoria(mem)
        _crit_vivos = criterios.activos()
        if _crit_vivos:
            st.caption(f'Y {len(_crit_vivos)} criterio(s) de lectura de la '
                       f'planta (cómo leer las órdenes, no decisiones sobre un '
                       f'pedido): ' + "; ".join(
                           f'«{c["enunciado"]}» — {criterios.cita(c)}'
                           for c in _crit_vivos)
                       + '. Se ven y se retiran en «Registro de actividad».')
        if mem["decisiones"] or _crit_vivos:
            if st.button("Olvidar todo (para repetir la demostración)",
                         key="consola_olvidar"):
                memoria.olvidar()
                criterios.olvidar()
                EP.olvidar()
                st.session_state.consola_resueltas = set()
                for k in [k for k in st.session_state
                          if k.startswith(("propuesta_", "just_", "resultado_",
                                           "criterio_", "respuesta_"))]:
                    st.session_state.pop(k, None)
                st.rerun()
        return

    # -------------------------------------------- EL DASHBOARD DE LA ALARMA
    alarma = next(a for a in (estado.get("todas_las_fichas")
                              or estado["alarmas"]) if a["id"] == activa)
    resultado = st.session_state.get(f'resultado_{alarma["id"]}')
    ya_cerrada = alarma["id"] in resueltas
    principal = alarma["principal"]
    imp = flujo.impacto(principal)

    if st.button("← Volver a la cola", key="consola_volver"):
        st.session_state.consola_alarma = None
        st.session_state.pop("consola_vista", None)
        st.rerun()

    # --------------------------------------- LOS MÓDULOS QUE NO ESTÁN AQUÍ
    #
    # Se abren y no enseñan nada, que es exactamente lo que hay. La tentación
    # sería pintarles una pantalla plausible —cuatro contratos, un ranking de
    # trabajos parecidos— y sería la mentira más barata de toda la demostración:
    # cualquiera que preguntara «¿y esto sale de vuestro módulo?» se llevaría un
    # «no» después de haberlo visto funcionar. Esto es un demostrador del
    # recorrido, no de los módulos de Martín y de Álvaro, y se dice.
    vista = st.session_state.get("consola_vista")
    if vista in ("diligencia", "similitud"):
        ficha_an = next(a for a in consola.ANALISIS if a["id"] == vista)
        st.markdown(f'### {ficha_an["nombre"]}')
        # Sobre un pedido, la pregunta de la vigencia es el plazo, no el
        # contrato: es lo que contesta el módulo de Martín para GraphyCems.
        _pregunta = ("¿Llega a tiempo este pedido?"
                     if vista == "diligencia" and flujo.clase_de(alarma)
                     not in ("vencimiento", "presupuesto_nuevo")
                     else ficha_an["pregunta"])
        if vista == "similitud" and consola.es_error_de_pedido(alarma):
            st.caption("Errores precedentes · Álvaro Subias · ¿Ha pasado esto "
                       "antes?")
        else:
            st.caption(f'{ficha_an["modulo"]} · {_pregunta}')

        # La herramienta de vigencia, cuando la alarma es suya, sí tiene qué
        # decir. La pantalla vacía tenía sentido mientras la consola sólo
        # producía discrepancias de pedido: entrar aquí era salirse del
        # recorrido. Con una alarma de vencimiento delante es lo contrario —
        # abrir la herramienta que le corresponde y no encontrar nada hace
        # pensar que el módulo de Martín no hace nada, que es justo al revés.
        if vista == "diligencia" and flujo.clase_de(alarma) == "vencimiento":
            # El expediente, lo primero.
            #
            # Antes estaba al final y sólo si había más de un documento, y era
            # justo al revés de como se lee esto: lo que un operario necesita
            # saber ANTES de mirar ninguna fecha es **qué documentos hay y cuál
            # manda**. Una fecha sin saber de qué documento sale no se puede
            # interpretar, y con dos versiones del mismo contrato encima de la
            # mesa la pregunta «¿cuál es el que vale?» va primero que ninguna.
            #
            # Se enseña siempre, también cuando el documento está solo, porque
            # «está solo en su expediente» es una respuesta y no encontrar nada
            # no lo es.
            _an0 = consola.analisis_vigencia(alarma,
                                             estado.get("contratos") or [])
            st.markdown("#### Expediente")
            _hist = _an0["historico"]
            if len(_hist) > 1:
                st.caption("Los documentos del mismo inmueble, del más antiguo "
                           "al más nuevo. El activo es el último: en cuanto "
                           "existe, los anteriores dejan de avisar solos.")
            else:
                st.caption("Un solo documento en este expediente: no hay "
                           "versión posterior que lo sustituya.")
            ui.expediente(_hist, color=ui.COLOR_MODULO["diligencia"])
            st.divider()

            antelacion = st.slider(
                "Avisarme con esta antelación", min_value=7, max_value=120,
                value=st.session_state.get("vig_antelacion",
                                           consola.DIAS_ANTELACION_POR_DEFECTO),
                step=1, key="vig_antelacion",
                help="Es el ajuste del propio módulo: cuántos días antes quiero "
                     "empezar a ver una fecha. No toca ningún dato del "
                     "documento — el preaviso de 60 días lo dice el contrato — "
                     "sino cuándo aparece en la cola.")
            an = consola.analisis_vigencia(alarma, estado.get("contratos") or [],
                                           dias_antelacion=antelacion)

            st.markdown(_linea_de_tiempo(an), unsafe_allow_html=True)
            st.caption(f'El tramo rojo es el que ya no se puede evitar: pasada '
                       f'la fecha límite, el contrato se prorroga solo. La '
                       f'marca azul es desde dónde el sistema empieza a '
                       f'enseñártelo — eso es lo que mueve el deslizador, y no '
                       f'toca ninguna fecha del contrato.')

            # El aviso que llegaría tarde.
            #
            # Es el fallo silencioso de este dominio y no se ve solo: hay aviso,
            # hay fecha y hay registro, y aun así la prórroga ya se ha
            # producido. Se dice antes de guardar, no después.
            if an["llega_tarde"]:
                st.error(
                    f'**Con {an["dias_antelacion"]} días de antelación te '
                    f'enterarías {an["dias_tarde"]} días tarde.** El contrato '
                    f'exige avisar con {an["preaviso_dias"]} días, o sea antes '
                    f'del {an["fecha_limite_aviso"].strftime("%d/%m/%Y")}, y '
                    f'con esta antelación el sistema no te lo enseñaría hasta '
                    f'el {an["fecha_aviso"].strftime("%d/%m/%Y")}. Para entonces '
                    f'el contrato ya se habría prorrogado solo.')
                st.caption(f'Son dos números distintos y se confunden con '
                           f'facilidad: **{an["preaviso_dias"]} días** es lo que '
                           f'exige el contrato y no se negocia; '
                           f'**{an["dias_antelacion"]} días** es con cuánto '
                           f'quieres enterarte tú. El segundo nunca debería ser '
                           f'menor que el primero.')

            c1, c2 = st.columns(2)
            c1.metric("Vence el",
                      an["vence"].strftime("%d/%m/%Y") if an["vence"] else "—",
                      f'{an["dias_vence"]} días'
                      if an["dias_vence"] is not None else None,
                      delta_color="off")
            c2.metric("Fecha límite para avisar",
                      an["fecha_limite_aviso"].strftime("%d/%m/%Y")
                      if an["fecha_limite_aviso"] else "—",
                      f'{an["dias_limite_aviso"]} días'
                      if an["dias_limite_aviso"] is not None else None,
                      delta_color="inverse")

            # --- Fijar el aviso, y que quede escrito -----------------------
            #
            # Mover el deslizador y que no pase nada es enseñar un juguete. La
            # antelación se elige, se firma y **queda en el registro** con su
            # autor, su hora y su motivo, igual que cualquier otra decisión de
            # la consola: dentro de seis meses, «avisamos con 45 días» sin un
            # motivo al lado no le sirve a nadie.
            ya = consola.aviso_fijado(an["documento"])
            if ya:
                _tarde = (ya.get("contexto") or {}).get("llega_tarde")
                (st.warning if _tarde else st.success)(
                    f'**Aviso fijado para el '
                    f'{ya["valor_decidido"]}** — {ya["contexto"].get("dias_antelacion")} '
                    f'días de antelación, por {ya["validada_por"]} el '
                    f'{ya["cuando"][:10]}. «{ya["justificacion"]}»'
                    + (f' · Se fijó sabiendo que llega '
                       f'{ya["contexto"].get("dias_tarde")} días tarde.'
                       if _tarde else ""))
            with st.form(f'fijar_aviso_{alarma["id"]}'):
                motivo = st.text_input(
                    "Por qué esta antelación",
                    placeholder="p. ej. el comité de dirección se reúne "
                                "mensualmente y hay que llevarlo con margen")
                criterio = st.checkbox(
                    "Que quede como criterio para los contratos de este tipo",
                    help="Si se marca, la próxima vez que entre un contrato "
                         "parecido llegará con esta antelación propuesta. Como "
                         "recomendación: sigue decidiendo quien tiene autoridad.")
                if an["llega_tarde"]:
                    st.caption("Se puede fijar igualmente — la decisión es de "
                               "quien manda, no del sistema — pero quedará "
                               "escrito en el registro que se fijó sabiendo que "
                               "llega tarde.")
                if st.form_submit_button(
                        f'Fijar el aviso para el '
                        f'{an["fecha_aviso"].strftime("%d/%m/%Y")}'
                        if an["fecha_aviso"] else "Fijar el aviso",
                        type="primary"):
                    if not motivo.strip():
                        st.error("Sin motivo no se registra nada. Un número sin "
                                 "por qué no se puede reutilizar ni auditar.")
                    else:
                        consola.fijar_aviso(
                            an, quien=(yo or {}).get("puesto") or operario,
                            dias_antelacion=antelacion,
                            justificacion=motivo.strip(), es_criterio=criterio)
                        st.rerun()

            # Las dos urgencias, juntas y distintas. Es lo que enseña este caso:
            # al vencimiento todavía le sobra tiempo, y al aviso no.
            _ROTULO = {"vencido": "VENCIDO", "critico": "CRÍTICO",
                       "proximo": "PRÓXIMO", None: "todavía no toca avisar"}
            st.markdown(
                f'- **Vencimiento** — {_ROTULO[an["urgencia_vencimiento"]]}\n'
                f'- **Aviso de no renovación** — '
                f'{_ROTULO[an["urgencia_aviso"]]}')
            st.caption(f'Ventana de aviso: {an["dias_antelacion"]} días · '
                       f'crítico por debajo de {an["critico_en"]}. El preaviso '
                       f'de {an["preaviso_dias"]} días lo exige el contrato y '
                       f'no se configura: lo que se configura es con cuánta '
                       f'antelación se quiere ver.')

            ui.nota(
                f'<b>El estado lo ha calculado {html.escape(an["fuente"])}</b>, '
                f'no la exportación de IAlert. La regla de cuándo avisar sí es '
                f'la suya —sólo avisa de los vigentes, y un documento '
                f'sustituido se calla solo— pero el veredicto sobre este '
                f'contrato es del evaluador mientras no esté cargada su salida.',
                tono="espera")
            st.button("← Volver al panel", key=f"volver_{vista}", type="primary",
                      on_click=lambda: st.session_state.update(consola_vista=None))
            return

        # La vigencia de un PEDIDO: el módulo de Martín para GraphyCems.
        #
        # En RALSA su vigencia eran contratos; aquí es el plazo del pedido —
        # cuándo hay que empezar para que salga a tiempo—, que es lo que su
        # IAlert Producción contesta. Antes esta tarjeta, sobre un pedido, sólo
        # podía hablar del contrato marco o quedarse vacía.
        if (vista == "diligencia"
                and flujo.clase_de(alarma) not in ("vencimiento",
                                                   "presupuesto_nuevo")):
            pantalla_planificacion(alarma, estado)
            st.button("← Volver al panel", key=f"volver_{vista}", type="primary",
                      on_click=lambda: st.session_state.update(consola_vista=None))
            return

        # La herramienta de Álvaro, cuando la alarma es suya.
        #
        # Lo que se enseña son SUS capas 1 y 2 ejecutadas sobre SU esquema, no
        # una reproducción de su criterio: el fichero de configuración lo firmó
        # él y aquí se corre tal cual. La extracción sí es del evaluador, y se
        # dice, porque la suya usa un modelo y este bloque no puede evaluar una
        # lectura con la misma lectura que evalúa.
        if vista == "similitud" and flujo.clase_de(alarma) == "presupuesto_nuevo":
            r = consola.buscar_precedentes(
                (alarma.get("grupo") or [{}])[0],
                excluir=(alarma.get("contexto") or {}).get("carpeta"))
            if not r.get("aplica"):
                ui.nota(f'<b>No se puede consultar con este documento.</b> '
                        f'{html.escape(r.get("motivo", ""))}', tono="espera")
            else:
                c1, c2, c3 = st.columns(3)
                c1.metric("Órdenes en el archivo", r["n_candidatas"])
                c2.metric("Precedentes", r["n_resultados"])
                c3.metric("Descartadas", r["n_descartados"])

                # Lo primero, antes que el resultado: qué NO se ha comprobado.
                #
                # Es el punto que este bloque existe para cazar. Un valor que el
                # esquema no conoce se queda en null, y un null no descarta: el
                # candidato pasa ese requisito sin haberse mirado. El resultado
                # sale igual de limpio que uno verificado, y no lo es.
                if r["sin_comprobar"]:
                    st.error(
                        "**"
                        + str(len(r["sin_comprobar"]))
                        + " de los "
                        + str(len(r["duros"]))
                        + " requisitos obligatorios no se han comprobado.** "
                        + " · ".join(f'{a["etiqueta"]}: «{a["valor"]}» no está '
                                     f'en el vocabulario del esquema'
                                     for a in r["sin_comprobar"])
                        + ". Un dato que falta no descarta, así que estas "
                          "candidatas han pasado ese filtro sin mirarse.")

                if r["resultados"]:
                    st.markdown(f'#### Precedentes encontrados '
                                f'({len(r["resultados"])})')
                    _abrir = st.toggle(
                        "Desplegar el detalle de todos",
                        key="prec_abrir_todos",
                        help="Abre las fichas de contraste de las tres "
                             "candidatas a la vez, para poder compararlas sin "
                             "ir abriendo una por una.")

                for i, x in enumerate(r["resultados"], 1):
                    _p = x["puntuacion"]
                    _rot = (f'{_p:.0%} de cercanía' if _p is not None
                            else "sin puntuación")
                    _tit = f'{i}.  {x["nombre"]}  ·  {_rot}'
                    if x.get("mismo_isbn"):
                        _tit += "   ⚠ mismo trabajo"
                    with st.expander(_tit, expanded=_abrir or i == 1):
                        # La orden de este mismo trabajo no es un precedente: es
                        # el trabajo. Se enseña y se dice, en vez de esconderla
                        # — una reimpresión también comparte ISBN con su
                        # original y ésa sí lo es, así que decidirlo por dentro
                        # sería elegir por quien mira cuál de los dos casos
                        # tiene delante.
                        if x.get("mismo_isbn"):
                            # Y por qué no puntúa 100 %, que es lo primero que
                            # pregunta cualquiera al ver un 0,73 sobre un
                            # documento del mismo trabajo.
                            #
                            # Porque la orden NO dice lo mismo que el
                            # presupuesto: lleva dentro la incongruencia. En el
                            # 42805 son la tirada —3.000 contra 30.000— y el
                            # gramaje de cubierta —240 contra 250—, que son
                            # exactamente las dos diferencias que encuentra el
                            # módulo de Juan. Dos herramientas distintas, por
                            # caminos distintos, señalando los mismos dos
                            # campos. Eso no se explica: se enseña.
                            _flojos = [d for d in x["detalle"]
                                       if d["comparable"] and d["cercania"] < 0.85]
                            _lista = ", ".join(
                                f'{d["etiqueta"].lower()} ({_pf(d["valor_consulta"])} '
                                f'contra {_pf(d["valor_candidata"])})'
                                for d in sorted(_flojos,
                                                key=lambda d: d["cercania"]))
                            st.warning(
                                "**Esta no es un precedente: es la orden de "
                                "este mismo trabajo.** Comparte ISBN con el "
                                "presupuesto. Si fuera una reimpresión, "
                                "compartir ISBN con el original sería justo lo "
                                "que se busca — por eso se marca en vez de "
                                "esconderse."
                                + (f'\n\nY no puntúa 100 % por una razón que '
                                   f'conviene mirar: **la orden no dice lo '
                                   f'mismo que el presupuesto**. Difieren en '
                                   f'{_lista}. Son exactamente las diferencias '
                                   f'que encuentra la herramienta de '
                                   f'incongruencias sobre este pedido: dos '
                                   f'módulos distintos, por caminos distintos, '
                                   f'señalando los mismos campos.'
                                   if _flojos else ""))
                        if _p is not None:
                            st.markdown(_tabla_precedente(x),
                                        unsafe_allow_html=True)

                        # --- Lo que hace el operario DESPUÉS ---------------
                        #
                        # Encontrar el precedente no es el final del trabajo, es
                        # el principio: se abre esa orden, se mira y se decide
                        # si sirve. Las dos cosas —verla y dejar constancia—
                        # son las que convierten una lista de resultados en una
                        # herramienta. Sin ellas, esta pantalla informa y se
                        # queda ahí.
                        st.divider()
                        _b1, _b2 = st.columns(2)

                        _abierta = st.session_state.get(f'ver_of_{x["id"]}')
                        if _b1.button(
                                ("Ocultar la orden" if _abierta
                                 else f'Ver la orden {x["id"]} completa'),
                                key=f'btn_of_{x["id"]}',
                                use_container_width=True):
                            st.session_state[f'ver_of_{x["id"]}'] = not _abierta
                            st.rerun()

                        _ya = consola.precedente_guardado(
                            (alarma.get("grupo") or [{}])[0].get("nombre"),
                            x["nombre"])
                        _b2.button(
                            ("Guardado en el registro ✓" if _ya
                             else "Guardar como precedente"),
                            key=f'btn_guardar_{x["id"]}',
                            disabled=bool(_ya), use_container_width=True,
                            type="secondary" if _ya else "primary",
                            on_click=lambda k=x["id"]: st.session_state.update(
                                {f"form_prec_{k}": True}))

                        if _abierta:
                            st.markdown(f'##### Orden de fabricación {x["id"]}')
                            st.caption("Los dieciséis parámetros del esquema, "
                                       "tal como los escribe el documento. Los "
                                       "ha leído el evaluador por su cuenta, "
                                       "sin llamar a ningún modelo.")
                            st.markdown(_ficha_completa(x), unsafe_allow_html=True)
                            _pdf = consola.ruta_de_orden(x["id"])
                            if _pdf:
                                st.download_button(
                                    f'Descargar {_pdf.name}',
                                    data=_pdf.read_bytes(),
                                    file_name=_pdf.name, mime="application/pdf",
                                    key=f'dl_{x["id"]}')
                            else:
                                st.caption(
                                    "El PDF original no está en el despliegue: "
                                    "las órdenes son documentación de cliente y "
                                    "no se versionan. La ficha de arriba sí, "
                                    "porque es lo que el sistema extrajo.")

                        if _ya:
                            st.caption(
                                f'Guardado por {_ya["validada_por"]} el '
                                f'{_ya["cuando"][:10]}: «{_ya["justificacion"]}»')
                        elif st.session_state.get(f'form_prec_{x["id"]}'):
                            with st.form(f'guardar_prec_{x["id"]}'):
                                _motivo = st.text_input(
                                    "Por qué sirve este precedente",
                                    placeholder="p. ej. mismo papel y misma "
                                                "encuadernación, se reaprovecha "
                                                "el montaje de pliego")
                                _crit = st.checkbox(
                                    "Que quede como criterio para trabajos "
                                    "parecidos")
                                if st.form_submit_button("Guardar",
                                                         type="primary"):
                                    if not _motivo.strip():
                                        st.error(
                                            "Sin motivo no se registra nada. "
                                            "Dentro de seis meses, «la "
                                            f'{x["id"]} servía» sin un porqué '
                                            "no le dice nada a nadie.")
                                    else:
                                        consola.guardar_precedente(
                                            (alarma.get("grupo") or [{}])[0]
                                            .get("nombre"), x,
                                            quien=(yo or {}).get("puesto")
                                                  or operario,
                                            justificacion=_motivo.strip(),
                                            es_criterio=_crit)
                                        st.session_state.pop(
                                            f'form_prec_{x["id"]}', None)
                                        st.rerun()
                if r["unico"]:
                    st.caption("Sólo ha sobrevivido una candidata, así que su "
                               "puntuación no está comparada con ninguna otra: "
                               "es su cercanía al pedido, a secas.")
                if not r["resultados"]:
                    st.info("Ninguna orden del archivo es compatible con este "
                            "trabajo. No es que el sistema no sepa: es que con "
                            "los requisitos obligatorios puestos como están, no "
                            "queda ninguna.")

                with st.expander(f'Descartadas ({r["n_descartados"]}) · con su '
                                 f'motivo'):
                    st.caption("Se enseñan a propósito. Un descarte sin "
                               "explicación parece un fallo; con el motivo "
                               "delante es información, y a veces delata que el "
                               "criterio está mal puesto.")
                    for d in r["descartados"]:
                        st.markdown(f'- **{d["nombre"]}** — {d["motivo"]["texto"]}')
                    if r["motivos"]:
                        st.markdown("**Quién descarta más:** "
                                    + " · ".join(f"{k}: {v}"
                                                 for k, v in r["motivos"].items()))

                ui.nota(
                    f'<b>El ranking lo ha calculado {html.escape(r["fuente"])}.</b> '
                    f'Sus capas 1 y 2 son deterministas y están escritas enteras '
                    f'en el fichero que entregó, así que aquí se ejecuta su '
                    f'configuración en vez de reproducir su criterio de memoria. '
                    f'La ficha sí la ha leído el evaluador por su cuenta: su '
                    f'extracción usa un modelo, y este bloque no puede evaluar '
                    f'una lectura con la misma lectura que evalúa.',
                    tono="espera")
            st.button("← Volver al panel", key=f"volver_{vista}", type="primary",
                      on_click=lambda: st.session_state.update(consola_vista=None))
            return

        if vista == "similitud" and consola.es_error_de_pedido(alarma):
            _pantalla_errores_precedentes(alarma)
            st.button("← Volver al panel", key=f"volver_{vista}", type="primary",
                      on_click=lambda: st.session_state.update(consola_vista=None))
            return

        ui.nota(
            f'<b>Este módulo no está conectado en el demostrador.</b> '
            f'La pantalla está vacía a propósito: el recorrido que se enseña '
            f'aquí es el de la incidencia de pedidos, y llenar ésta con datos '
            f'de ejemplo daría a entender que {html.escape(ficha_an["modulo"].split(" · ")[1])} '
            f'ya responde desde dentro de la consola, que no es el caso.',
            tono="espera")
        st.caption("Lo que este bloque sí ha medido de ese módulo está en "
                   "«Evaluar un módulo», con sus casos y su veredicto.")
        st.button("← Volver al panel", key=f"volver_{vista}", type="primary",
                  on_click=lambda: st.session_state.update(consola_vista=None))
        return

    # ------------------------------------------- 4 · EL PANEL DE HERRAMIENTAS
    #
    # Atender una alarma no lleva directamente al detalle: lleva al panel. Ver
    # las tres herramientas juntas —y ver que dos de ellas no aplican a este
    # caso— es lo que hace entender la frase de Fabián: «tengo un centro de
    # control único, no seis aplicaciones independientes».
    if vista != "detalle" and not ya_cerrada:
        _clase = flujo.clase_de(alarma)
        _sin_incidencia = _clase in ("vencimiento", "presupuesto_nuevo")
        _que = {"vencimiento": "expediente",
                "presupuesto_nuevo": "trabajo nuevo"}.get(_clase, "pedido")
        st.markdown(f'### Panel de análisis · {_que} {alarma["etiqueta"]}'
                    if _sin_incidencia else
                    f'### Panel de la incidencia · pedido {alarma["etiqueta"]}')
        _sug_panel = _ya_ha_salido(alarma)
        if _sug_panel and _sug_panel.get("casos"):
            ui.precedente(_sug_panel)
        ui.naturaleza(naturaleza.capas_de("panel"))
        if _sin_incidencia:
            # Decirlo antes que nada. Quien abre este panel viene de un botón,
            # no de una alarma, y lo primero que tiene que quedar claro es que
            # no hay ningún problema que resolver.
            st.success("**No se han detectado incongruencias en este "
                       "documento.** Lo que hay debajo no es una incidencia: "
                       "es lo que cada herramienta puede contar sobre él.")
        st.caption("Las tres herramientas del equipo, con lo que cada una sabe "
                   "de este caso. El sistema ya ha elegido cuál le corresponde.")
        # Las TRES se pueden abrir, no sólo la que toca.
        #
        # Un panel donde únicamente se puede pulsar el cuadro que el sistema ha
        # elegido no es un centro de control: es un pasillo con una puerta y dos
        # fotos de puertas. Que las tres se abran es lo que demuestra que había
        # dónde elegir y que eligió el sistema.
        #
        # Tarjeta y botón van en la MISMA columna a propósito: el CSS los cose
        # para que se lean —y reaccionen al ratón— como una sola pieza
        # pulsable. Por eso no se llama aquí a `ui.cuadros_herramientas()`, que
        # pinta las tres seguidas y dejaría los botones sueltos debajo.
        _alerta_precedentes(alarma, "panel")
        cuadros = consola.cuadros_del_caso(alarma, estado)
        _tarjeta_vigencia_del_pedido(cuadros, alarma)
        for col, c in zip(st.columns(len(cuadros)), cuadros):
            with col:
                ui.cuadro_herramienta(c)
                etiqueta = c["nombre"].replace("Análisis de ", "").capitalize()
                if st.button(f'Abrir {etiqueta}',
                             type="primary" if c.get("activo") else "secondary",
                             use_container_width=True,
                             key=f'abrir_{c["id"]}'):
                    st.session_state.consola_vista = (
                        "detalle" if c["id"] == "incongruencias" else c["id"])
                    st.rerun()
        # El pie lo escribe el encaminado, no una frase fija.
        #
        # Estaba escrito a mano y decía siempre que la destacada era la de
        # Auditoría de pedidos «porque es una discrepancia entre la orden de
        # fabricación y la documentación de cliente». Sobre una alarma de
        # vencimiento eso no era un texto desactualizado: era el sistema
        # explicando un encaminado que no había hecho.
        _herr, _por_que = flujo.encaminar(alarma)
        st.caption(f'El color distingue **la herramienta**, no el resultado: '
                   f'las tres se pueden abrir. {_por_que}')
        return

    # «Este error ya ha salido N veces», lo primero de todo: antes de leer la
    # alarma hay que saber si es nueva o si ya se decidió y cómo.
    sug = _ya_ha_salido(alarma)
    if sug and sug.get("casos"):
        ui.precedente(sug)

    _sv = consola.aviso_suave(alarma)
    _hend = (alarma.get("acabados") or {}).get("hendido") or {}
    if _sv and _sv["motivo"] == "habitual":
        _fc = acabados.CONVENCION["fuente"]
        ui.aviso_incidencia(
            f'Pedido {alarma["etiqueta"]}: hendido',
            f'El pedido exige hendido y la orden no lo menciona. **Es lo '
            f'normal**: en las órdenes de fabricación el hendido se da por '
            f'hecho y sólo se escribe cuando no se hace («sin hendidos»). No es '
            f'un problema. Lo explicó {_fc["quien"]} ({_fc["fecha"]}).',
            etiqueta="Aviso · lo normal en la planta", suave=True)
    elif _sv and _sv["motivo"] == "tolerada":
        _u = _sv["ultimo"]
        _fu = _u.get("fuente") or {}
        ui.aviso_incidencia(
            f'Pedido {alarma["etiqueta"]}: {principal["etiqueta"]} '
            f'{_miles(principal["valor_cliente"])} → {_miles(principal["valor_orden"])}',
            f'**Esta diferencia ya se marcó como tolerable** en el pedido '
            f'**{_u.get("pedido")}**, el {consulta._cuando(_u.get("cuando"))}, '
            f'por {_u.get("validada_por")}'
            + (f', con la confirmación de {_fu["quien"]}'
               + (f' («{_fu["cita"]}»)' if _fu.get("cita") else "")
               if _fu.get("quien") else "")
            + (f'. Motivo: «{_u["justificacion"]}»' if _u.get("justificacion") else "")
            + '. No es una incongruencia nueva: se enseña para confirmarla, no '
              'se aplica sola.'
            + (f' Ya se ha tolerado {len(_sv["previos"])} veces.'
               if len(_sv["previos"]) > 1 else ""),
            etiqueta="Aviso · ya tolerado antes", suave=True)
    else:
        ui.aviso_incidencia(
            f'Pedido {alarma["etiqueta"]}: la orden manda fabricar '
            f'{_miles(principal["valor_orden"])} de los '
            f'{_miles(principal["valor_cliente"])} que pidió el cliente'
            if imp else f'Pedido {alarma["etiqueta"]}: {principal["etiqueta"]}',
            (_hend.get("explicacion") if principal.get("campo") == "hendido"
             and _hend.get("explicacion") else
             "Nadie ha pedido que se revise este pedido: el sistema lo encontró "
             "al contrastar la orden con la documentación de cliente."))

    _alerta_precedentes(alarma, "detalle")

    ui.enfrentar(
        {"que": "Pidió el cliente", "valor": _miles(principal["valor_cliente"]),
         "fuente": next((d["nombre"] for d in alarma["documentos"]
                         if d["tipo"] == "pedido_cliente"), "")},
        {"que": "Iba a fabricarse", "valor": _miles(principal["valor_orden"]),
         "fuente": next((d["nombre"] for d in alarma["documentos"]
                         if d["tipo"] == "orden"), "")})

    # Aquí había un desplegable para escribir un coste unitario y ver el
    # importe de lo que se iba a fabrircar de más. Se ha quitado de la consola:
    # es un cálculo opcional que nadie usa delante de un cliente y metía un
    # campo de entrada justo entre la evidencia y la decisión, que son las dos
    # cosas que esta pantalla tiene que dejar claras.

    # --- Ontología: quién eres y qué te deja hacer esta alarma -------------
    st.markdown("#### Quién está al mando")
    # El operario ya NO se elige de una lista: es quien ha iniciado sesión.
    #
    # Es el cambio que hace creíble el escalón. Con un desplegable, pasar de
    # encargado a director era cambiar una opción; con la sesión iniciada hay
    # que salir y entrar como otra persona, que es exactamente lo que pasa en
    # una planta cuando el encargado no puede cerrar algo y avisa a su jefe. La
    # propuesta y su justificación siguen ahí cuando el director entra.
    rol = operario
    # Aquí iba además `ui.sesion_iniciada()`, que decía «Encargados de Turno,
    # nivel 3, Área de Producción, puede proponer pero no cerrar» — y justo
    # debajo `ui.contexto_del_operario()` volvía a decir lo mismo repartido en
    # tres cajas. Enseñar un dato dos veces seguidas no lo refuerza: hace dudar
    # de si son dos datos distintos.
    with st.popover("Ver el organigrama"):
        ui.mapa_organizativo(onto, "consola",
                             consola.categoria_de(alarma), autoridad)

    # Sin `persona`: aquí no hay personas, hay puestos, y la firma que queda en
    # el registro tiene que ser la fila de la matriz — que es lo único que
    # sostiene que quien cerró podía cerrar.
    ctx = consola.contexto_operario(rol, alarma, onto)
    ui.contexto_del_operario(ctx)

    # --- Aprendizaje: ¿esto ya ha pasado? ---------------------------------
    # El aviso de precedente ya va arriba del todo (ver `_ya_ha_salido`).
    if sug:
        if sug.get("descartados"):
            st.caption(f'{len(sug["descartados"])} caso(s) parecido(s) '
                       f'descartado(s): {sug["descartados"][0].get("descartado_porque", "")}.')

    _herramientas(alarma, estado)

    # --- Actuación --------------------------------------------------------
    if ya_cerrada:
        r = resultado or {}
        st.markdown("#### Cierre, memoria y aprendizaje")
        ui.naturaleza(naturaleza.capas_de("memoria"))
        st.success(r.get("mensaje", "Alarma cerrada."))
        if (principal.get("campo") == "hendido"
                and str(r.get("valor")) == acabados.VALOR_SIN):
            ui.aviso_incidencia(
                f'Pedido {alarma["etiqueta"]}: se fabrica SIN hendido',
                "Enviado a fabricación sin hendido, al revés de lo habitual, "
                "porque el cliente lo pide expresamente. Queda anotado «sin "
                "hendidos» en la orden de fabricación, con quién lo decidió y "
                "cuándo.", etiqueta="Enviado a fabricar", suave=True)
        _f = (r.get("registro") or {}).get("fuente") or {}
        ui.consulta_pedido(
            f'{principal["etiqueta"]} · pedido {alarma["etiqueta"]}',
            _miles(r.get("valor", principal["valor_cliente"])),
            "El pedido ya responde con el valor decidido y no vuelve a mostrar "
            "el conflicto. Lo que se guarda no es sólo el número: es **quién lo "
            "decidió y con qué autoridad**.",
            ["Detectada por el sistema al contrastar la orden con la "
             "documentación de cliente."]
            + ([f'Revisada antes por **{r["propuesta_por"]}**, que está en el '
                f'área pero no manda sobre ella.']
               if r.get("propuesta_por") else [])
            + [f'Cerrada por **{r.get("cerrada_por", ctx["quien"])}**, con '
               f'autoridad declarada sobre {ctx["area_afectada"]}.']
            + ([f'Se apoya en la confirmación de **{_f["quien"]}**'
                + (f' ({_f["fecha"]}' + (f', {_f["medio"]})' if _f.get("medio")
                                         else ")") if _f.get("fecha") else "")
                + (f': «{_f["cita"]}».' if _f.get("cita") else ".")]
               if _f.get("quien") else [])
            + ['Guardada como **criterio**: la próxima incidencia de esta clase '
               'llegará con esta decisión puesta.' if r.get("es_criterio") else
               'Guardada como **excepción**: consta en el historial y no se '
               'propondrá en los siguientes casos.'])

        if r.get("registro"):
            st.markdown("**Lo que queda guardado de esta decisión**")
            st.caption("Dos mitades, y las dos hacen falta. La izquierda permite "
                       "auditar la decisión dentro de seis meses; la derecha "
                       "permite saber si **aplica** a un caso nuevo. Un "
                       "precedente sin condiciones es una regla disfrazada.")
            ui.registro_criterio(r["registro"])

        _bloque_consulta(f'cierre_{alarma["id"]}', pedido=alarma["etiqueta"])

        # ------------------------------------------ LAS DOS LISTAS DEL CIERRE
        #
        # Historial y memoria, separados y a la vista. Arriba, todo lo que se ha
        # cerrado —qué pasó—; abajo, sólo lo que alguien marcó como criterio
        # —qué se aprendió—. Es la pantalla 8 de Fabián con la distinción que su
        # guion no hace: él da por guardado todo lo que se valida, y así una
        # excepción se convertiría en regla sin que nadie lo haya querido.
        st.divider()
        mem = memoria.resumen()
        todo = memoria.historial()
        st.markdown(f'### Registro de actividad · {len(todo)}')
        st.caption("Todo lo que se ha hecho sobre incidencias —propuesto y "
                   "cerrado—, con su autor, su hora y su motivo. Las "
                   "excepciones también: cerrar una incidencia siempre deja "
                   "rastro, aunque no deje criterio.")
        ui.registro_actividad(todo, limite=8)

        st.markdown(f'### Criterios guardados · {mem["criterios"]}')
        st.caption(f'De las {mem["decisiones"]} decisiones cerradas, '
                   f'{mem["criterios"]} se marcaron para volver y '
                   f'{mem["excepciones"]} se quedaron como excepción. Sólo las '
                   f'primeras reaparecen — y como recomendación, no como orden: '
                   f'sigue decidiendo quien tiene autoridad.')
        if mem["criterios"]:
            ui.panel_memoria(mem)
        else:
            ui.nota("Todavía no hay ningún criterio guardado. Todo lo cerrado "
                    "hasta ahora se ha decidido caso por caso, así que la "
                    "próxima incidencia parecida llegará igual de vacía que "
                    "ésta.", tono="espera")

        st.button("← Volver a la cola", key="consola_volver_pie",
                  type="primary",
                  on_click=lambda: st.session_state.update(
                      consola_alarma=None, consola_vista=None))
        return

    if principal.get("campo") == "hendido" and principal.get("tipo") == "pregunta":
        st.markdown("#### La pregunta")
        _bloque_criterio_hendido(alarma, ctx)
        st.caption("O, si sólo quieres resolver este pedido sin cambiar cómo se "
                   "leen los demás, ciérralo abajo como cualquier incidencia.")

    st.markdown("#### Actuación")
    posibles = consola.acciones_para(ctx)
    st.caption("Sólo aparecen las acciones que tu puesto permite.")

    propuesta = st.session_state.get(f'propuesta_{alarma["id"]}')

    # --- Resolver igual que la vez anterior -------------------------------
    #
    # Un botón, y no una resolución automática: el precedente vuelve como
    # recomendación y lo aplica quien tiene delante la alarma. Con su puesto:
    # si puede cerrar, cierra; si sólo puede proponer, propone lo mismo. Sólo
    # sale cuando todas las veces anteriores se resolvieron igual — con
    # desacuerdo, el sistema no elige por nadie.
    if (sug and sug.get("casos") and sug.get("unanime")
            and sug["ultimo"].get("decision") in posibles):
        _u = sug["ultimo"]
        _acc = _u["decision"]
        _valor_u = _u.get("valor_decidido") if _acc == "corregir" else None
        _txt = consola.etiqueta_accion(_acc, ctx)
        if st.button(f'↻ Resolver igual que la vez anterior · {_txt}'
                     + (f' ({_miles(_u.get("valor_decidido"))})'
                        if _u.get("valor_decidido") else ""),
                     key=f'igual_{alarma["id"]}', type="primary",
                     use_container_width=True):
            r = consola.actuar(
                alarma, _acc, ctx, _valor_u, propuesta,
                justificacion=(f'Igual que en el pedido {_u.get("pedido")} '
                               f'({ui._fecha_hora(_u.get("cuando"))[:10]}): '
                               f'{_u.get("justificacion") or "sin motivo escrito"}'),
                # Se resuelve IGUAL, también en eso: la vez anterior quedó como
                # criterio y ésta también. Sólo cuenta si quien pulsa cierra.
                es_criterio=_acc in consola.ACEPTACIONES)
            r["cerrada_por"] = ctx["quien"]
            st.session_state[f'resultado_{alarma["id"]}'] = r
            if r["cerrada"]:
                st.session_state.consola_resueltas = resueltas | {alarma["id"]}
            elif r.get("propuesta_por"):
                st.session_state[f'propuesta_{alarma["id"]}'] = r["propuesta_por"]
                st.session_state[f'just_{alarma["id"]}'] = r.get("justificacion")
            st.rerun()
        st.caption(f'Aplica la misma decisión que en el pedido {_u.get("pedido")}, '
                   f'con tu puesto y tu firma, y deja citado su motivo. '
                   f'O decide otra cosa debajo.')

    # --- Atajos para los avisos sin importancia y para el hendido ----------
    #
    # Un botón, con su motivo ya escrito, para lo que no tiene discusión: lo
    # que ya se toleró antes, lo que es la forma normal de trabajar, y escribir
    # «sin hendidos» cuando el cliente lo pide. Sigue firmando quien pulsa, con
    # su puesto; si sólo puede proponer, propone.
    _atajo = None
    _hay_igual = bool(sug and sug.get("casos") and sug.get("unanime"))
    if (_sv and _sv["motivo"] == "tolerada" and not _hay_igual
            and "dar_por_buena" in posibles):
        _u = _sv["ultimo"]
        _fu = _u.get("fuente") or {}
        _atajo = ("dar_por_buena",
                  f'✓ Marcar como tolerable, igual que en {_u.get("pedido")}',
                  (f'Igual que en el pedido {_u.get("pedido")} '
                   f'({consulta._cuando(_u.get("cuando"))[:10]}): '
                   f'{(_u.get("justificacion") or "se marcó como tolerable").rstrip(".")}.'
                   + (f' Lo confirmó entonces {_fu["quien"]}.' if _fu.get("quien")
                      else "")),
                  bool(_u.get("es_criterio")))
    elif _sv and _sv["motivo"] == "habitual" and "aceptar" in posibles:
        _atajo = ("aceptar", "✓ Confirmar: se hiende, como es lo normal",
                  "La orden no menciona el hendido porque en la planta se da "
                  "por hecho; sólo se escribe cuando no se hace (Rubén, "
                  "06/11/2026). Se hiende, como pide el cliente.", False)
    elif (principal.get("campo") == "hendido"
          and principal.get("valor_cliente") == acabados.VALOR_SIN
          and principal.get("tipo") == "incongruencia" and "aceptar" in posibles):
        # Al revés de lo habitual: una orden que calla se hiende, y aquí el
        # cliente pide lo contrario. El botón fuerza la fabricación SIN hendido
        # y lo deja escrito en la orden.
        _atajo = ("aceptar",
                  "🏭 Mandar a fabricar SIN hendido",
                  "El cliente pide expresamente que no se hienda («sans "
                  "rainage»). La orden no decía nada y, por defecto, se habría "
                  "hendido: se fuerza la fabricación sin hendido y se anota "
                  "«sin hendidos» en la orden.", False)
        ui.nota("<b>Al revés de lo habitual.</b> Si la orden no dice nada, en "
                "la planta se hiende. Este cliente pide expresamente que <b>no</b> "
                "se hienda, así que hay que forzarlo: el botón manda el pedido a "
                "fabricar sin hendido y lo deja escrito en la orden.",
                tono="espera")
    if _atajo:
        _acc_a, _txt_a, _just_a, _crit_a = _atajo
        if st.button(_txt_a, key=f'atajo_{alarma["id"]}', type="primary",
                     use_container_width=True):
            r = consola.actuar(alarma, _acc_a, ctx, None, propuesta,
                               justificacion=_just_a, es_criterio=_crit_a)
            r["cerrada_por"] = ctx["quien"]
            st.session_state[f'resultado_{alarma["id"]}'] = r
            if r["cerrada"]:
                st.session_state.consola_resueltas = resueltas | {alarma["id"]}
            elif r.get("propuesta_por"):
                st.session_state[f'propuesta_{alarma["id"]}'] = r["propuesta_por"]
                st.session_state[f'just_{alarma["id"]}'] = r.get("justificacion")
            st.rerun()
        st.caption(f'Firma con tu puesto y deja escrito el motivo: «{_just_a}» '
                   f'O decide otra cosa debajo.')

    if propuesta:
        just_previa = st.session_state.get(f'just_{alarma["id"]}')
        ui.nota(f'<b>Ya revisada por {html.escape(propuesta)}</b>, pendiente de '
                f'validación. Es el aviso que salta en el módulo de Mencía '
                f'cuando entra alguien con autoridad.'
                + (f'<br>Lo justificó así: «{html.escape(just_previa)}»'
                   if just_previa else ""), tono="espera")

    # La justificación no es un campo más: es lo que convierte una decisión en un
    # criterio reutilizable. Sin ella, dentro de seis meses queda un número y
    # nadie sabe por qué. Fabián lo dice explícito en la pantalla 7 —«el
    # encargado propone y justifica»— y el sistema no registra sin ella.
    justificacion = st.text_area(
        "Por qué decides esto", height=80,
        key=f'entrada_just_{alarma["id"]}',
        placeholder="El pedido y el presupuesto coinciden en 3.000; la orden "
                    "lleva un cero de más.")
    if sug and sug.get("ultimo", {}).get("justificacion"):
        st.caption(f'La vez anterior se justificó así: '
                   f'«{sug["ultimo"]["justificacion"]}»')

    valor = None
    if "corregir" in posibles:
        # Abierto, no plegado: «Corregir» es el botón que más se pulsa en la
        # demostración y el valor es obligatorio. Un campo obligatorio
        # escondido detrás de un desplegable sólo produce el error.
        with st.expander("Corregir con otro valor", expanded=True):
            valor = st.text_input(
                f'{principal["etiqueta"]} correcta', key="consola_valor",
                placeholder=str(principal["valor_cliente"]))

    # --- ¿Esto vale sólo para hoy, o vale para la próxima? ------------------
    #
    # La pregunta que convierte la memoria en una decisión en vez de un efecto
    # secundario. El guion de Fabián da por hecho que el criterio «ya se ha
    # guardado al validar», automático; y automático significa que una excepción
    # —«esta vez lo dejamos pasar»— se guardaría como regla, y la próxima vez el
    # sistema recomendaría hacer una excepción. Un contrasentido.
    #
    # Sólo sale en las aceptaciones. Aceptar es decir «esta diferencia está
    # bien», y eso es lo que se puede generalizar; corregir a un tercer valor
    # resuelve este caso y no dice nada de los siguientes.
    #
    # Y sólo se le pregunta a quien PUEDE CERRAR. El criterio nace al cerrar:
    # ofrecérselo a quien únicamente propone sería pedirle que decida algo que
    # su propuesta no decide — el sistema lo ignoraría, y una casilla que se
    # ignora es peor que no estar. Quien propone deja su motivo; quien cierra
    # decide si ese motivo vale para la próxima.
    es_criterio = False
    if ctx["puede_validar"] and any(a in consola.ACEPTACIONES for a in posibles):
        ctxc = consola.contexto_del_caso(alarma)
        es_criterio = st.checkbox(
            f'Dejarlo marcado para próximas incidencias de '
            f'{principal["etiqueta"].lower()} en {ctxc.get("tipo_documento", "este tipo de documento")}',
            key=f'criterio_{alarma["id"]}')
        st.caption(
            "Marcado, la próxima incongruencia de esta clase sobre el mismo "
            "tipo de documento llegará con esta decisión puesta como "
            "recomendación — y seguirá decidiendo quien tenga autoridad. Sin "
            "marcar queda como **excepción**: consta en el historial y no "
            "vuelve." if not es_criterio else
            f'Se guardará con sus condiciones de aplicación: cliente '
            f'«{ctxc.get("cliente", "—")}» y {ctxc.get("tipo_documento", "—")}. '
            f'Fuera de esas condiciones no se ofrecerá.')
    elif any(a in consola.ACEPTACIONES for a in posibles):
        st.caption("Si esta decisión debe valer para las próximas, lo marcará "
                   "quien la cierre: el criterio nace al validar, no al "
                   "proponer. Tu justificación viaja con la propuesta.")

    fuente = _form_fuente(alarma["id"])

    cols = st.columns(len(posibles))
    for col, acc in zip(cols, posibles):
        etiqueta = consola.etiqueta_accion(acc, ctx)
        if col.button(etiqueta, key=f'acc_{acc}', use_container_width=True,
                      type="primary" if acc == "aceptar" else "secondary"):
            r = consola.actuar(alarma, acc, ctx, valor, propuesta,
                               justificacion=justificacion,
                               es_criterio=es_criterio, fuente=fuente)
            r["cerrada_por"] = ctx["quien"]
            st.session_state[f'resultado_{alarma["id"]}'] = r
            if r["cerrada"]:
                st.session_state.consola_resueltas = resueltas | {alarma["id"]}
            elif r.get("propuesta_por"):
                st.session_state[f'propuesta_{alarma["id"]}'] = r["propuesta_por"]
                st.session_state[f'just_{alarma["id"]}'] = r.get("justificacion")
            st.rerun()

    r = st.session_state.get(f'resultado_{alarma["id"]}')
    if r and not r["cerrada"]:
        if r.get("falta_justificacion") or r.get("falta_valor"):
            st.error(f'**No se ha registrado nada.** {r["mensaje"]}')
        else:
            ui.nota(r["mensaje"], tono="espera")


pantalla_consola()
