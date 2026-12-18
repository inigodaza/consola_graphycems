# Pantalla única del módulo: función mostrar(), que la aplicación del
# compañero coloca como una pestaña.
#
# Muestra, de arriba abajo:
#   1. El selector de "fecha de hoy" (real o simulada, útil para la demo).
#   2. El resumen de avisos ("3 pedidos requieren acción: ...").
#   3. El desplegable "Nuevo pedido" (formulario_pedido.py).
#   4. La lista de pedidos con su estado de color, su mensaje y los
#      controles para cambiar el estado a mano o borrar el pedido.
#   5. La parrilla de "línea de vida" de cada pedido (parrilla.py).
#   6. Los pedidos terminados, recogidos aparte.
#
# Aquí no hay lógica de cálculo: todo viene de avisos.py, planificacion.py y
# base_datos.py. Esta pantalla solo pinta y recoge lo que hace el usuario.
import html
from datetime import date

import streamlit as st

import pandas as pd

from . import base_datos, estilo, formulario_pedido, panel_maquinas, panel_optimizador, parrilla
from .avisos import evaluar_pedidos, resumir_avisos
from .configuracion import cargar_configuracion
from .maquinas import mover_a_posicion, nombres_maquinas, normalizar_maquinas

CLAVE_MODO_MANUAL = "produccion_modo_manual"
CLAVE_VERSION_EDITOR = "produccion_version_editor"
# Alto (px) de la lista de pedidos y del editor: con muchos pedidos hacen scroll.
ALTO_LISTA = 420
PEDIDOS_POR_PAGINA = 25

# Nombre legible de los estados que el usuario puede poner a mano.
ETIQUETAS_ESTADO_MANUAL = {
    "pendiente": "Pendiente",
    "en_produccion": "En producción",
    "terminado": "Terminado",
}


def mostrar(ruta_bd: str = None, carpeta_pdfs: str = None, configuracion: dict = None):
    """Dibuja la pantalla de planificación de pedidos.

    Parámetros opcionales, para que la aplicación que integre este módulo
    pueda decidir dónde guardar los datos sin tocar el código:
      - ruta_bd: archivo SQLite de los pedidos (por defecto, datos/produccion.db).
      - carpeta_pdfs: carpeta donde guardar los PDFs subidos (por defecto,
        datos/pedidos/).
      - configuracion: diccionario como el de cargar_configuracion() (por
        defecto, se lee configuracion.toml).
    """
    st.markdown(estilo.css(), unsafe_allow_html=True)
    configuracion = configuracion or cargar_configuracion()
    # Las máquinas viven en la base de datos (editables desde la pantalla);
    # configuracion.toml solo las siembra la primera vez.
    configuracion = {
        **configuracion,
        "maquinas": base_datos.listar_maquinas(ruta_bd, normalizar_maquinas(configuracion)),
    }

    hoy = _mostrar_selector_fecha()
    pedidos = base_datos.listar_pedidos(ruta_bd)

    if pedidos:
        evaluaciones = evaluar_pedidos(pedidos, configuracion, hoy)
        _mostrar_resumen(evaluaciones)
    else:
        _mostrar_sin_pedidos(ruta_bd)

    # El formulario de nuevo pedido se ofrece siempre, haya o no pedidos.
    formulario_pedido.mostrar_nuevo_pedido(ruta_bd, carpeta_pdfs, hoy)
    panel_optimizador.mostrar_simulacion(pedidos, hoy, ruta_bd)

    if not pedidos:
        return

    modo_manual = _mostrar_selector_manual(pedidos, ruta_bd)
    panel_optimizador.mostrar_optimizador(pedidos, configuracion, hoy, ruta_bd)

    pestaña_pedidos, pestaña_maquinas = st.tabs(["Pedidos", "Máquinas"])
    with pestaña_pedidos:
        if modo_manual:
            _mostrar_editor_de_orden(evaluaciones, configuracion, ruta_bd)
        parrilla.mostrar_parrilla(evaluaciones, pedidos, hoy)
        _mostrar_lista_de_pedidos(evaluaciones, pedidos, ruta_bd)
        _mostrar_pedidos_terminados(pedidos, ruta_bd)
    with pestaña_maquinas:
        panel_maquinas.mostrar_panel(evaluaciones, pedidos, configuracion, hoy, ruta_bd)


def _mostrar_selector_fecha() -> date:
    """Pinta el control de la fecha de hoy y devuelve la fecha elegida.

    Por defecto es la fecha real. Para la demo se puede desmarcar y elegir
    otro día, y todos los avisos se recalculan como si fuera ese día.
    """
    usar_fecha_real = st.checkbox(
        "Usar la fecha real de hoy",
        value=True,
        key="produccion_usar_fecha_real",
        help="Desmárcalo para simular otro día y ver cómo cambian los avisos.",
    )
    if usar_fecha_real:
        return date.today()
    return st.date_input(
        "Fecha de hoy (simulada)",
        value=date.today(),
        key="produccion_fecha_simulada",
        format="DD/MM/YYYY",
    )


def _mostrar_selector_manual(pedidos: list, ruta_bd: str) -> bool:
    """Interruptor del modo manual. Devuelve True si está encendido.

    Apagado, los pedidos van por urgencia (o por el último orden fijado).
    Encendido, el operario puede cambiar el número de cada pedido y su máquina.
    """
    activos = [pedido for pedido in pedidos if pedido["estado"] != "terminado"]
    hay_ajustes = any(p.get("orden") is not None or p.get("maquina") for p in activos)

    columna_interruptor, columna_restablecer = st.columns([3, 2], vertical_alignment="center")
    with columna_interruptor:
        manual = st.toggle(
            "Modo manual: ordenar pedidos y asignar máquinas",
            key=CLAVE_MODO_MANUAL,
            help="Apagado: orden automático por urgencia y máquinas repartidas para que ninguna se pare. "
            "Encendido: edita el número de un pedido y el resto se desplaza sin desordenarse.",
        )
    with columna_restablecer:
        if hay_ajustes and st.button(
            "Volver al orden automático", key="produccion_restablecer_orden",
            help="Quita los números y las máquinas fijados a mano.",
        ):
            base_datos.restablecer_planificacion_automatica(ruta_bd)
            st.session_state[CLAVE_VERSION_EDITOR] = st.session_state.get(CLAVE_VERSION_EDITOR, 0) + 1
            st.rerun()
    if hay_ajustes:
        st.caption("Hay un orden o unas máquinas fijados a mano; los pedidos nuevos entran detrás, por urgencia.")
    return manual


def _mostrar_editor_de_orden(evaluaciones: list, configuracion: dict, ruta_bd: str):
    """Tabla editable: cambiar «Nº» recoloca el pedido; cambiar «Máquina» lo reasigna."""
    st.markdown(estilo.titulo_seccion("Ordenar pedidos (modo manual)"), unsafe_allow_html=True)
    st.caption("Cambia el número de un pedido: ocupa esa posición y los demás se desplazan sin reordenarse.")

    tabla = pd.DataFrame(
        {
            "Nº": [e["prioridad"] for e in evaluaciones],
            "Pedido": [e["referencia"] for e in evaluaciones],
            "Cliente": [e["cliente"] for e in evaluaciones],
            "Estado": [e["etiqueta"] for e in evaluaciones],
            "Máquina": [e["maquina"] for e in evaluaciones],
        }
    )
    version = st.session_state.setdefault(CLAVE_VERSION_EDITOR, 0)
    editada = st.data_editor(
        tabla,
        key=f"produccion_editor_orden_{version}",
        hide_index=True,
        height=ALTO_LISTA,
        width="stretch",
        disabled=["Pedido", "Cliente", "Estado"],
        column_config={
            "Nº": st.column_config.NumberColumn(
                "Nº", min_value=1, max_value=len(evaluaciones), step=1, format="%d", required=True
            ),
            "Máquina": st.column_config.SelectboxColumn(
                "Máquina", options=nombres_maquinas(configuracion), required=True
            ),
        },
    )

    ids = [e["id"] for e in evaluaciones]
    hay_cambios = False
    # Máquinas: cada cambio se guarda tal cual.
    for evaluacion, maquina in zip(evaluaciones, editada["Máquina"]):
        if maquina and maquina != evaluacion["maquina"]:
            base_datos.actualizar_pedido(evaluacion["id"], {"maquina": maquina}, ruta_bd)
            hay_cambios = True
    # Orden: se recoloca UN pedido (el primero cuyo número ha cambiado).
    for evaluacion, numero in zip(evaluaciones, editada["Nº"]):
        if pd.notna(numero) and int(numero) != evaluacion["prioridad"]:
            nuevo_orden = mover_a_posicion(ids, evaluacion["id"], int(numero))
            base_datos.guardar_prioridad(nuevo_orden, ruta_bd)
            hay_cambios = True
            break

    if hay_cambios:
        # Una versión nueva del editor descarta las ediciones ya aplicadas.
        st.session_state[CLAVE_VERSION_EDITOR] = version + 1
        st.rerun()


def _mostrar_sin_pedidos(ruta_bd: str):
    """Mensaje para cuando la base de datos está vacía, con el botón de ejemplos."""
    st.info("Todavía no hay pedidos guardados.")
    if st.button("Cargar pedidos de ejemplo", type="primary", key="produccion_cargar_ejemplos"):
        base_datos.cargar_pedidos_de_ejemplo(ruta_bd)
        st.rerun()


def _mostrar_resumen(evaluaciones: list):
    """Pinta el cuadro de resumen de avisos (borde rojo si algo es urgente)."""
    resumen = resumir_avisos(evaluaciones)
    st.markdown(
        estilo.resumen(resumen["mensaje"], urgente=resumen["requieren_accion"] > 0),
        unsafe_allow_html=True,
    )


def _mostrar_lista_de_pedidos(evaluaciones: list, pedidos: list, ruta_bd: str):
    """Pinta una fila por cada pedido activo, del más urgente al menos urgente."""
    st.markdown(estilo.titulo_seccion("Pedidos"), unsafe_allow_html=True)
    if not evaluaciones:
        st.caption("Todos los pedidos están terminados.")
        return

    pedidos_por_id = {pedido["id"]: pedido for pedido in pedidos}
    # Con muchos pedidos, la lista se pagina (cada fila lleva controles y
    # 300 filas harían lenta la pantalla) y hace scroll en su recuadro.
    visibles = evaluaciones
    if len(evaluaciones) > PEDIDOS_POR_PAGINA:
        paginas = -(-len(evaluaciones) // PEDIDOS_POR_PAGINA)
        pagina = st.number_input(
            f"Página (de {paginas})", min_value=1, max_value=paginas, value=1, step=1, key="produccion_pagina"
        )
        inicio = (pagina - 1) * PEDIDOS_POR_PAGINA
        visibles = evaluaciones[inicio:inicio + PEDIDOS_POR_PAGINA]
        st.caption(f"Pedidos {inicio + 1} a {inicio + len(visibles)} de {len(evaluaciones)}.")
    with st.container(height=ALTO_LISTA, border=False):
        for evaluacion in visibles:
            pedido = pedidos_por_id[evaluacion["id"]]
            # Ejemplo: "Empieza hoy · Envío 28/10/2026 · Offset 1"
            detalle = (
                f"{evaluacion['mensaje']} · Envío {_formatear_fecha(evaluacion['fecha_envio'])}"
                f" · {evaluacion['maquina']}"
            )
            _pintar_fila_pedido(
                pedido, evaluacion["estado"], evaluacion["etiqueta"], detalle, ruta_bd,
                prioridad=evaluacion["prioridad"],
            )


def _mostrar_pedidos_terminados(pedidos: list, ruta_bd: str):
    """Los pedidos terminados van recogidos aparte, para no ensuciar la lista."""
    terminados = [pedido for pedido in pedidos if pedido["estado"] == "terminado"]
    if not terminados:
        return
    with st.expander(f"Pedidos terminados ({len(terminados)})"):
        for pedido in terminados:
            detalle = f"Envío {_formatear_fecha(pedido['fecha_envio'])}"
            _pintar_fila_pedido(pedido, "terminado", "Terminado", detalle, ruta_bd)


def _pintar_fila_pedido(
    pedido: dict, estado_visual: str, etiqueta: str, detalle: str, ruta_bd: str, prioridad: int = None
):
    """Dibuja un pedido: número, etiqueta de estado, nombre, detalle y sus controles."""
    numero = f'<span class="ia-prod-num">{prioridad}</span>' if prioridad else ""
    id_pedido = pedido["id"]
    # Los textos del pedido pueden venir de un PDF o de la IA: se "escapan"
    # (html.escape) para que nunca se interpreten como código HTML.
    cantidad = f"{pedido['cantidad']:,}".replace(",", ".")  # 20000 -> 20.000

    with st.container(border=True):
        columna_info, columna_estado, columna_borrar = st.columns([6, 2, 1], vertical_alignment="center")

        with columna_info:
            st.markdown(
                f'{numero}{estilo.pastilla(estado_visual, etiqueta)}'
                f'<span class="ia-prod-nombre">{html.escape(pedido["referencia"])}</span>'
                f' · {cantidad} uds'
                f'<div class="ia-prod-detalle">{html.escape(pedido["cliente"])} · {html.escape(detalle)}</div>',
                unsafe_allow_html=True,
            )

        with columna_estado:
            # La clave incluye el estado actual: si el estado cambia en la base
            # de datos, el selector se vuelve a crear con el valor correcto.
            clave = f"produccion_estado_{id_pedido}_{pedido['estado']}"
            opciones = list(base_datos.ESTADOS_VALIDOS)
            st.selectbox(
                "Estado",
                options=opciones,
                index=opciones.index(pedido["estado"]),
                format_func=ETIQUETAS_ESTADO_MANUAL.get,
                key=clave,
                label_visibility="collapsed",
                on_change=_cambiar_estado,
                args=(id_pedido, clave, ruta_bd),
            )

        with columna_borrar:
            with st.popover("Borrar"):
                st.write("¿Borrar este pedido?")
                if st.button("Sí, borrar", type="primary", key=f"produccion_borrar_{id_pedido}"):
                    base_datos.eliminar_pedido(id_pedido, ruta_bd)
                    st.rerun()


def _cambiar_estado(id_pedido: int, clave: str, ruta_bd: str):
    """Se ejecuta al cambiar el selector de estado: guarda el nuevo estado."""
    nuevo_estado = st.session_state[clave]
    base_datos.actualizar_pedido(id_pedido, {"estado": nuevo_estado}, ruta_bd)


def _formatear_fecha(fecha_iso: str) -> str:
    """'2026-11-06' -> '06/11/2026'."""
    return date.fromisoformat(fecha_iso).strftime("%d/%m/%Y")
