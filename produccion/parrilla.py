# Parrilla de "línea de vida": una fila por pedido con una barra de tiempo
# que va desde que entra el pedido hasta que se envía, pasando por la
# preparación y la producción. Una línea roja vertical marca "hoy".
#
# Como solo hay UNA línea de producción compartida, ordenar la parrilla por
# "inicio de producción" equivale a la vista por máquina: se ve qué pedido
# pasa por la línea en cada momento.
#
# Se dibuja con HTML y CSS propios (sin librerías gráficas). Todo lo que
# viene del usuario se "escapa" para que nunca se interprete como HTML.
import html
from datetime import date, timedelta

import streamlit as st

from . import estilo

ORDENES = ("Prioridad", "Inicio de producción")
CLAVE_ORDEN = "produccion_orden_parrilla"

# Cada cuántos días se pone una marca de fecha arriba (7 = semanal; si el
# rango es muy largo, quincenal para que no se amontonen).
DIAS_ENTRE_MARCAS = 7
DIAS_ENTRE_MARCAS_RANGO_LARGO = 14
LIMITE_RANGO_LARGO = 70
# Como mucho estas fechas en la cabecera cuando la parrilla se ajusta al ancho.
MARCAS_MAXIMAS = 9

# Zoom: píxeles que ocupa cada día. "Ajustar" (None) reparte la parrilla en el
# ancho disponible, como antes; con zoom la parrilla se desplaza en horizontal.
CLAVE_ZOOM = "produccion_zoom_parrilla"
ZOOMS = (6, 10, 16, 24, 36, 52)
ZOOM_INICIAL = 2
ANCHO_ETIQUETA = 250

# Páginas: con muchos pedidos la parrilla se parte en páginas de este tamaño
# (además del scroll dentro de cada una). Cada página ajusta su eje de fechas
# a sus propios pedidos, para que las barras no queden aplastadas.
FILAS_POR_PAGINA = 40
CLAVE_PAGINA = "produccion_pagina_parrilla"
CLAVE_FIRMA_PAGINA = "produccion_pagina_parrilla_firma"

# Cuánta espera se dibuja como mucho antes del primer trabajo de la página.
DIAS_DE_ESPERA_VISIBLES = 14


def mostrar_parrilla(evaluaciones: list, pedidos: list, hoy: date):
    """Pinta la parrilla de los pedidos activos (los terminados no salen).

    - evaluaciones: lo que devuelve avisos.evaluar_pedidos (ya ordenado por
      prioridad: urgencia, o el orden manual del operario).
    - pedidos: lista de pedidos de la base de datos (de ahí sale la fecha de entrada).
    - hoy: fecha de hoy, real o simulada.
    """
    st.markdown(estilo.titulo_seccion("Línea de vida de los pedidos"), unsafe_allow_html=True)
    if not evaluaciones:
        st.caption("No hay pedidos activos que dibujar.")
        return

    todas = preparar_filas(evaluaciones, pedidos)

    # --- Buscador y filtros ---
    columna_busqueda, columna_estado, columna_maquina = st.columns([2, 2, 2])
    with columna_busqueda:
        texto = st.text_input("Buscar pedido", placeholder="Referencia o cliente", key="produccion_buscar")
    with columna_estado:
        etiquetas = list(dict.fromkeys(fila["etiqueta"] for fila in todas))
        estados = st.multiselect("Estado", etiquetas, key="produccion_filtro_estado")
    with columna_maquina:
        nombres = list(dict.fromkeys(fila["maquina"] for fila in todas))
        maquinas = st.multiselect("Máquina", nombres, key="produccion_filtro_maquina")
    filas = filtrar_filas(todas, texto, estados, maquinas)

    # --- Orden y zoom ---
    columna_orden, columna_zoom = st.columns([3, 2], vertical_alignment="bottom")
    with columna_orden:
        orden = st.radio("Ordenar por", ORDENES, horizontal=True, key=CLAVE_ORDEN)
    with columna_zoom:
        px_por_dia = _controles_zoom()
    if orden == "Inicio de producción":
        filas.sort(key=lambda fila: (fila["inicio_preparacion"], fila["id"]))

    st.caption(
        f"Mostrando {len(filas)} de {len(todas)} pedidos activos. "
        "Desplázate dentro de la parrilla (vertical y horizontal) para recorrerlos."
    )
    if not filas:
        st.info("Ningún pedido coincide con la búsqueda o los filtros.")
        return
    # Si cambian la búsqueda, los filtros o el orden, se vuelve a la página 1.
    pagina = _controles_pagina(len(filas), (texto, tuple(estados), tuple(maquinas), orden))
    inicio = (pagina - 1) * FILAS_POR_PAGINA
    visibles = filas[inicio:inicio + FILAS_POR_PAGINA]
    st.markdown(construir_html_parrilla(visibles, hoy, px_por_dia), unsafe_allow_html=True)


def filtrar_filas(filas: list, texto: str = "", etiquetas: list = (), maquinas: list = ()) -> list:
    """Aplica buscador (referencia o cliente) y filtros de estado y máquina."""
    texto = (texto or "").strip().lower()
    return [
        fila for fila in filas
        if (not texto or texto in fila["referencia"].lower() or texto in fila["cliente"].lower())
        and (not etiquetas or fila["etiqueta"] in etiquetas)
        and (not maquinas or fila["maquina"] in maquinas)
    ]


def paginar(total: int, pagina: int, por_pagina: int = FILAS_POR_PAGINA):
    """(página corregida, número de páginas): la página siempre entre 1 y el total."""
    paginas = max(1, -(-total // por_pagina))
    return min(max(int(pagina or 1), 1), paginas), paginas


def _controles_pagina(total: int, firma: tuple) -> int:
    """Botones « Anterior / Siguiente » si hace falta más de una página.
    Devuelve la página que se ve (1 = la primera)."""
    if st.session_state.get(CLAVE_FIRMA_PAGINA) != firma:
        st.session_state[CLAVE_FIRMA_PAGINA] = firma
        st.session_state[CLAVE_PAGINA] = 1
    pagina, paginas = paginar(total, st.session_state.get(CLAVE_PAGINA, 1))
    st.session_state[CLAVE_PAGINA] = pagina
    if paginas == 1:
        return 1

    def mover(paso):
        st.session_state[CLAVE_PAGINA] = paginar(total, st.session_state.get(CLAVE_PAGINA, 1) + paso)[0]

    inicio = (pagina - 1) * FILAS_POR_PAGINA
    anterior, centro, siguiente = st.columns([1, 2, 1], vertical_alignment="center")
    anterior.button("‹ Anterior", key="produccion_pagina_anterior", on_click=mover, args=(-1,),
                    disabled=pagina == 1, width="stretch")
    centro.markdown(
        f'<div class="ia-prod-paginas">Página <b>{pagina}</b> de {paginas} · '
        f"pedidos {inicio + 1}–{min(inicio + FILAS_POR_PAGINA, total)} de {total}</div>",
        unsafe_allow_html=True,
    )
    siguiente.button("Siguiente ›", key="produccion_pagina_siguiente", on_click=mover, args=(1,),
                     disabled=pagina == paginas, width="stretch")
    return pagina


def _controles_zoom():
    """Botones − / + / Ajustar. Devuelve los píxeles por día (None = ajustar al ancho)."""
    nivel = st.session_state.get(CLAVE_ZOOM)  # índice en ZOOMS, o None = ajustar

    def cambiar(paso):
        actual = st.session_state.get(CLAVE_ZOOM)
        base = actual if actual is not None else ZOOM_INICIAL
        st.session_state[CLAVE_ZOOM] = min(max(base + paso, 0), len(ZOOMS) - 1)

    def ajustar():
        st.session_state[CLAVE_ZOOM] = None

    menos, mas, ajuste = st.columns(3)
    menos.button("Zoom −", key="produccion_zoom_menos", on_click=cambiar, args=(-1,), width="stretch")
    mas.button("Zoom +", key="produccion_zoom_mas", on_click=cambiar, args=(1,), width="stretch")
    ajuste.button("Ajustar", key="produccion_zoom_ajustar", on_click=ajustar, width="stretch")
    return None if nivel is None else ZOOMS[nivel]


def preparar_filas(evaluaciones: list, pedidos: list) -> list:
    """Junta, para cada pedido activo, todas las fechas que hay que dibujar."""
    pedidos_por_id = {pedido["id"]: pedido for pedido in pedidos}
    filas = []
    for evaluacion in evaluaciones:
        pedido = pedidos_por_id[evaluacion["id"]]
        filas.append(
            {
                "id": evaluacion["id"],
                "prioridad": evaluacion["prioridad"],
                "maquina": evaluacion["maquina"],
                "referencia": pedido["referencia"],
                "cliente": pedido["cliente"],
                "estado": evaluacion["estado"],
                "etiqueta": evaluacion["etiqueta"],
                "entrada": date.fromisoformat(pedido["fecha_entrada"]),
                "inicio_preparacion": date.fromisoformat(evaluacion["fecha_inicio_preparacion"]),
                "inicio_produccion": date.fromisoformat(evaluacion["fecha_inicio_produccion"]),
                "fin_produccion": date.fromisoformat(evaluacion["fecha_fin_produccion"]),
                "envio": date.fromisoformat(pedido["fecha_envio"]),
            }
        )
    return filas


def construir_html_parrilla(filas: list, hoy: date, px_por_dia: int = None) -> str:
    """Devuelve el HTML completo de la parrilla (sin saltos de línea: el
    Markdown de Streamlit trataría las líneas con sangría como código).

    px_por_dia: zoom. None = ajustar al ancho disponible."""
    # Rango de fechas que cubre la parrilla: de la primera a la última fecha
    # que aparece en cualquier pedido (incluido hoy).
    fechas = [hoy]
    for fila in filas:
        fechas += [fila["entrada"], fila["inicio_preparacion"], fila["envio"], fila["fin_produccion"]]
    primer_dia, ultimo_dia = min(fechas), max(fechas)
    # La espera (desde la entrada) no estira el eje más de DIAS_DE_ESPERA_VISIBLES
    # antes del primer trabajo: un pedido que entró en abril aplastaba todas las
    # barras de julio contra la derecha. Esa espera se corta en el borde, y su
    # fecha de entrada sigue en el texto al pasar el ratón.
    trabajo = min([hoy] + [fila["inicio_preparacion"] for fila in filas])
    primer_dia = max(primer_dia, trabajo - timedelta(days=DIAS_DE_ESPERA_VISIBLES))
    total_dias = (ultimo_dia - primer_dia).days + 1

    def izquierda(dia: date) -> float:
        """Posición (en %) del comienzo de un día."""
        return (dia - primer_dia).days / total_dias * 100

    def ancho(dias: int) -> float:
        """Ancho (en %) de una cantidad de días."""
        return dias / total_dias * 100

    def centro(dia: date) -> float:
        """Posición (en %) del centro de un día."""
        return izquierda(dia) + ancho(1) / 2

    # Con zoom, cada fila mide etiqueta + días × px; sin zoom, se ajusta al ancho.
    estilo_fila = ""
    if px_por_dia:
        estilo_fila = f' style="width:{ANCHO_ETIQUETA + total_dias * px_por_dia}px"'

    partes = ['<div class="ia-prod-parrilla">']
    partes.append(_html_cabecera(primer_dia, total_dias, centro, px_por_dia, estilo_fila, hoy))

    for fila in filas:
        partes.append(f'<div class="ia-prod-fila"{estilo_fila}>')
        partes.append(
            f'<div class="ia-prod-etiqueta" title="{html.escape(fila["cliente"])} · {html.escape(fila["maquina"])}">'
            f'<span class="ia-prod-num">{fila["prioridad"]}</span>'
            f'{estilo.pastilla(fila["estado"], fila["etiqueta"])}{html.escape(fila["referencia"])}</div>'
        )
        partes.append('<div class="ia-prod-linea">')

        # 1) Espera: desde que entra el pedido hasta que empieza la preparación.
        desde = max(fila["entrada"], primer_dia)
        dias_espera = (fila["inicio_preparacion"] - desde).days
        if dias_espera > 0:
            partes.append(
                _barra("ia-prod-espera", izquierda(desde), ancho(dias_espera),
                       f"Espera desde la entrada ({_fecha(fila['entrada'])})")
            )
        # 2) Preparación de las máquinas.
        dias_preparacion = max((fila["inicio_produccion"] - fila["inicio_preparacion"]).days, 1)
        partes.append(
            _barra("ia-prod-prep", izquierda(fila["inicio_preparacion"]), ancho(dias_preparacion),
                   f"Preparación desde el {_fecha(fila['inicio_preparacion'])}")
        )
        # 3) Producción (del color del estado del pedido).
        dias_produccion = (fila["fin_produccion"] - fila["inicio_produccion"]).days + 1
        partes.append(
            _barra("ia-prod-prod", izquierda(fila["inicio_produccion"]), ancho(dias_produccion),
                   f"Producción: {_fecha(fila['inicio_produccion'])} a {_fecha(fila['fin_produccion'])}",
                   color=estilo.COLOR_ESTADO.get(fila["estado"], estilo.GRIS))
        )
        # 4) Margen de seguridad: desde el fin de producción hasta el envío.
        dias_margen = (fila["envio"] - fila["fin_produccion"]).days - 1
        if dias_margen > 0:
            partes.append(
                _barra("ia-prod-margen", izquierda(fila["fin_produccion"] + timedelta(days=1)), ancho(dias_margen),
                       "Margen de seguridad")
            )
        # 5) Marca del envío (triángulo rojo) y línea de "hoy".
        partes.append(
            f'<div class="ia-prod-envio" style="left:{centro(fila["envio"]):.3f}%" '
            f'title="Envío: {_fecha(fila["envio"])}"></div>'
        )
        partes.append(f'<div class="ia-prod-hoy" style="left:{centro(hoy):.3f}%" title="Hoy: {_fecha(hoy)}"></div>')

        partes.append("</div></div>")  # cierra la línea y la fila

    partes.append(_html_leyenda())
    partes.append("</div>")
    return "".join(partes)


def _html_cabecera(primer_dia: date, total_dias: int, centro, px_por_dia: int = None, estilo_fila: str = "",
                   hoy: date = None) -> str:
    """Fila superior con las marcas de fecha (cada semana, o cada dos si es
    largo; con zoom, tantas como quepan sin amontonarse) y la fecha de hoy."""
    if px_por_dia:
        paso = max(1, -(-48 // px_por_dia))  # al menos ~48 px entre marcas
    else:
        # Ajustado al ancho no se sabe cuántos píxeles hay: se limita el número
        # de fechas (como mucho MARCAS_MAXIMAS) para que nunca se amontonen.
        paso = DIAS_ENTRE_MARCAS_RANGO_LARGO if total_dias > LIMITE_RANGO_LARGO else DIAS_ENTRE_MARCAS
        while total_dias / paso > MARCAS_MAXIMAS:
            paso += DIAS_ENTRE_MARCAS
    # Las fechas van centradas en su día: las que caen pegadas a un borde se
    # cortaban a medias («4» por «07/04»). Se omiten las que no caben enteras.
    # Tampoco las que pisarían la etiqueta de «Hoy».
    dia_hoy = (hoy - primer_dia).days if hoy is not None else None

    # Dónde cae la etiqueta de «Hoy»: centrada, o apoyada hacia dentro si está
    # pegada a un borde (entonces ocupa todo su ancho hacia un solo lado).
    hay_hoy = dia_hoy is not None and 0 <= dia_hoy < total_dias
    if hay_hoy and px_por_dia:
        cerca_izq = (dia_hoy + 0.5) * px_por_dia < 40
        cerca_der = (total_dias - dia_hoy - 0.5) * px_por_dia < 40
    elif hay_hoy:
        cerca_izq, cerca_der = centro(hoy) < 6, centro(hoy) > 94

    def pisa_hoy(dia: int) -> bool:
        """Si la fecha de ese día se montaría sobre la etiqueta de «Hoy»."""
        if not hay_hoy:
            return False
        distancia = (dia - dia_hoy) * (px_por_dia or 1)
        # Margen hacia cada lado: en píxeles con zoom, en % del ancho sin él.
        corto, largo = (70, 120) if px_por_dia else (7 * total_dias / 100, 13 * total_dias / 100)
        izquierda = largo if cerca_der else (0 if cerca_izq else corto)
        derecha = largo if cerca_izq else (0 if cerca_der else corto)
        return -izquierda < distancia < derecha or (distancia == 0)

    def cabe(dia: int) -> bool:
        if pisa_hoy(dia):
            return False
        if px_por_dia:
            return (dia + 0.5) * px_por_dia >= 22 and (total_dias - dia - 0.5) * px_por_dia >= 22
        return 2.5 <= centro(primer_dia + timedelta(days=dia)) <= 97.5

    marcas = "".join(
        f'<div class="ia-prod-marca" style="left:{centro(primer_dia + timedelta(days=dia)):.3f}%">'
        f'{(primer_dia + timedelta(days=dia)).strftime("%d/%m")}</div>'
        for dia in range(0, total_dias, paso)
        if cabe(dia)
    )
    if hay_hoy:
        # Pegada a un borde, la etiqueta se apoya hacia dentro en vez de
        # centrarse, para que no la corte el borde ni la columna de nombres.
        ajuste = ";transform:translateX(-2px)" if cerca_izq else (";transform:translateX(-100%)" if cerca_der else "")
        marcas += (f'<div class="ia-prod-marca ia-prod-marca-hoy" style="left:{centro(hoy):.3f}%{ajuste}">'
                   f'Hoy {hoy.strftime("%d/%m")}</div>')
    return f'<div class="ia-prod-fila ia-prod-cabecera"{estilo_fila}><div class="ia-prod-etiqueta"></div><div class="ia-prod-linea">{marcas}</div></div>'


def _html_leyenda() -> str:
    """Pie con el significado de cada elemento de la parrilla."""
    return (
        '<div class="ia-prod-leyenda">'
        '<span><i class="ia-prod-espera-mini"></i>Espera</span>'
        '<span><i class="ia-prod-prep-mini"></i>Preparación</span>'
        f'<span><i style="background:{estilo.GRIS}"></i>Producción (el color indica el estado)</span>'
        '<span><i class="ia-prod-margen-mini"></i>Margen de seguridad</span>'
        f'<span><i class="ia-prod-envio-mini"></i>Envío</span>'
        '<span><i class="ia-prod-hoy-mini"></i>Hoy</span>'
        "</div>"
    )


def _barra(clase: str, izquierda: float, ancho: float, titulo: str, color: str = None) -> str:
    """HTML de una barra horizontal posicionada en porcentajes."""
    estilo_color = f"background:{color};" if color else ""
    return (
        f'<div class="ia-prod-barra {clase}" '
        f'style="left:{izquierda:.3f}%;width:{ancho:.3f}%;{estilo_color}" '
        f'title="{html.escape(titulo)}"></div>'
    )


def _fecha(dia: date) -> str:
    """Formato español: 06/11/2026."""
    return dia.strftime("%d/%m/%Y")
