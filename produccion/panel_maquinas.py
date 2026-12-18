# Panel de máquinas: una tarjeta por máquina de GraphyCems con
#   - lo que se está produciendo AHORA (y cuánto lleva),
#   - la COLA de pedidos que van entrando después, en orden,
#   - si la máquina está libre y qué pedido puede entrar.
#
# Aquí no hay cálculo: las evaluaciones (con su máquina y su prioridad)
# vienen de avisos.py. Este archivo solo pinta y recoge los dos botones
# "Iniciar siguiente" y "Marcar terminado".
import html
from datetime import date

import pandas as pd
import streamlit as st

from . import base_datos, carriles, estilo
from .catalogo_maquinas import TIPOS_MAQUINA
from .maquinas import nombres_maquinas, normalizar_maquinas

TARJETAS_POR_FILA = 3


def mostrar_panel(evaluaciones: list, pedidos: list, configuracion: dict, hoy: date, ruta_bd: str):
    """Pinta la parrilla de máquinas con su pedido actual y su cola."""
    st.markdown(estilo.titulo_seccion("Máquinas en producción"), unsafe_allow_html=True)
    pedidos_por_id = {pedido["id"]: pedido for pedido in pedidos}
    maquinas = normalizar_maquinas(configuracion)
    nombres = nombres_maquinas(configuracion)
    paradas = {m["nombre"] for m in maquinas if not m["activa"]}

    # Cada máquina con sus pedidos, ya en orden de prioridad.
    colas = {nombre: [] for nombre in nombres}
    for evaluacion in evaluaciones:
        colas[evaluacion["maquina"]].append(evaluacion)

    divisiones = {nombre: dividir_cola(colas[nombre], pedidos_por_id) for nombre in nombres}
    en_uso = sum(1 for actual, _ in divisiones.values() if actual is not None)
    libres_con_cola = sum(
        1 for nombre, (actual, espera) in divisiones.items()
        if actual is None and espera and nombre not in paradas
    )
    st.markdown(
        estilo.resumen(
            f"{en_uso} de {len(nombres)} máquinas en uso · {libres_con_cola} libres con pedidos esperando · "
            f"{len(evaluaciones)} pedidos activos.",
            urgente=libres_con_cola > 0,
        ),
        unsafe_allow_html=True,
    )

    for inicio in range(0, len(nombres), TARJETAS_POR_FILA):
        columnas = st.columns(TARJETAS_POR_FILA)
        for columna, nombre in zip(columnas, nombres[inicio:inicio + TARJETAS_POR_FILA]):
            with columna:
                actual, espera = divisiones[nombre]
                maquina = next(m for m in maquinas if m["nombre"] == nombre)
                _mostrar_tarjeta(nombre, actual, espera, hoy, ruta_bd, maquina)

    st.markdown(estilo.titulo_seccion("Plan por máquina en el tiempo"), unsafe_allow_html=True)
    st.markdown(
        carriles.construir_html_carriles(carriles.carriles_desde_evaluaciones(evaluaciones, nombres), hoy),
        unsafe_allow_html=True,
    )

    _mostrar_gestion(maquinas, ruta_bd)


def dividir_cola(cola: list, pedidos_por_id: dict):
    """Separa la cola de una máquina en (pedido en producción o None, los que esperan)."""
    actual = next((e for e in cola if pedidos_por_id[e["id"]]["estado"] == "en_produccion"), None)
    espera = [e for e in cola if e is not actual]
    return actual, espera


def _mostrar_tarjeta(nombre: str, actual: dict, espera: list, hoy: date, ruta_bd: str, maquina: dict = None):
    with st.container(border=True):
        st.markdown(construir_html_tarjeta(nombre, actual, espera, hoy, maquina), unsafe_allow_html=True)

        if actual is not None:
            if st.button("Marcar terminado", key=f"produccion_maq_terminar_{actual['id']}"):
                base_datos.actualizar_pedido(actual["id"], {"estado": "terminado"}, ruta_bd)
                st.rerun()
        elif espera:
            siguiente = espera[0]
            if st.button(
                "Iniciar siguiente", type="primary", key=f"produccion_maq_iniciar_{siguiente['id']}",
                help="Pasa el primer pedido de la cola a «En producción» en esta máquina.",
            ):
                # Se fija también la máquina, para que el reparto automático
                # no la cambie mientras el pedido está en marcha.
                base_datos.actualizar_pedido(
                    siguiente["id"], {"estado": "en_produccion", "maquina": nombre}, ruta_bd
                )
                st.rerun()


def construir_html_tarjeta(nombre: str, actual: dict, espera: list, hoy: date, maquina: dict = None) -> str:
    """HTML de una tarjeta de máquina (sin saltos de línea, ver parrilla.py)."""
    en_uso = actual is not None
    if maquina is not None and not maquina["activa"]:
        estado_maquina = estilo.pastilla("retrasado", "Parada")
    else:
        estado_maquina = estilo.pastilla("en_produccion" if en_uso else "a_tiempo", "En uso" if en_uso else "Libre")
    partes = [
        f'<div class="ia-prod-maq-cab"><span class="ia-prod-maq-nombre">{html.escape(nombre)}</span>{estado_maquina}</div>',
    ]
    if maquina is not None:
        tipo = f'{html.escape(maquina["tipo"])} · ' if maquina["tipo"] else ""
        partes.append(
            f'<div class="ia-prod-detalle">{tipo}{_miles(maquina["capacidad_diaria"])} uds/día'
            f' · preparación {maquina["dias_preparacion"]} d</div>'
        )
    partes.append('<div class="ia-prod-maq-rotulo">Ahora</div>')

    if en_uso:
        partes.append(
            '<div class="ia-prod-maq-bloque ia-prod-maq-ahora">'
            f'{estilo.pastilla(actual["estado"], actual["etiqueta"])}'
            f'<span class="ia-prod-nombre">{html.escape(actual["referencia"])}</span> · {_unidades(actual)}'
            f'<div class="ia-prod-detalle">{html.escape(actual["cliente"])} · '
            f'termina {_fecha(actual["fecha_fin_produccion"])} · envío {_fecha(actual["fecha_envio"])}</div>'
            f'<div class="ia-prod-progreso"><div style="width:{_progreso(actual, hoy):.0f}%"></div></div>'
            "</div>"
        )
    elif espera:
        partes.append(
            '<div class="ia-prod-maq-bloque ia-prod-maq-libre">'
            f'<b>Máquina libre.</b> Puede entrar <b>{html.escape(espera[0]["referencia"])}</b>.</div>'
        )
    else:
        partes.append('<div class="ia-prod-maq-bloque">Libre y sin pedidos en cola.</div>')

    partes.append(f'<div class="ia-prod-maq-rotulo">Cola ({len(espera)})</div>')
    if espera:
        partes.append('<div class="ia-prod-cola">')
        for indice, evaluacion in enumerate(espera):
            clase = "ia-prod-cola-item ia-prod-siguiente" if indice == 0 else "ia-prod-cola-item"
            partes.append(
                f'<div class="{clase}">'
                f'<span class="ia-prod-num">{evaluacion["prioridad"]}</span>'
                f'<span class="ia-prod-cola-texto" title="{html.escape(evaluacion["cliente"])}">'
                f'{html.escape(evaluacion["referencia"])} · {_unidades(evaluacion)}</span>'
                f'<span>{_fecha_corta(evaluacion["fecha_inicio_preparacion"])}</span>'
                f'{estilo.pastilla(evaluacion["estado"], evaluacion["etiqueta"])}'
                "</div>"
            )
        partes.append("</div>")
    else:
        partes.append('<div class="ia-prod-detalle">Nada esperando.</div>')
    return "".join(partes)


def _progreso(evaluacion: dict, hoy: date) -> float:
    """Porcentaje (0-100) de producción transcurrido, por fechas."""
    inicio = date.fromisoformat(evaluacion["fecha_inicio_produccion"])
    fin = date.fromisoformat(evaluacion["fecha_fin_produccion"])
    total = (fin - inicio).days + 1
    return min(max((hoy - inicio).days + 1, 0) / total, 1) * 100


def _miles(numero: int) -> str:
    return f"{numero:,}".replace(",", ".")


def _unidades(evaluacion: dict) -> str:
    return _miles(evaluacion["cantidad"]) + " uds"


def _mostrar_gestion(maquinas: list, ruta_bd: str):
    """Añadir máquinas nuevas y ajustar capacidad, preparación y servicio."""
    with st.expander("Gestionar máquinas: añadir y ajustar tiempos"):
        st.caption(
            "Capacidad = ejemplares por día laborable. Preparación = días laborables de puesta a punto "
            "antes de producir. Una máquina parada no recibe pedidos nuevos. Valores orientativos."
        )
        _mostrar_formulario_nueva(ruta_bd)
        _mostrar_tabla_ajustes(maquinas, ruta_bd)
        _mostrar_borrado(maquinas, ruta_bd)


def _mostrar_formulario_nueva(ruta_bd: str):
    st.markdown("**Añadir máquina**")
    # Fuera de un st.form: al cambiar el tipo se recargan los valores típicos.
    tipo = st.selectbox("Tipo de máquina", list(TIPOS_MAQUINA), key="produccion_nueva_maq_tipo")
    tipico = TIPOS_MAQUINA[tipo]
    if tipico["ejemplo"]:
        st.caption(f"Ejemplo del sector: {tipico['ejemplo']}. Valores típicos propuestos; ajústalos.")
    columna_nombre, columna_capacidad, columna_preparacion = st.columns([3, 2, 2])
    with columna_nombre:
        nombre = st.text_input("Nombre", value=tipico["ejemplo"], key=f"produccion_nueva_maq_nombre_{tipo}")
    with columna_capacidad:
        capacidad = st.number_input(
            "Capacidad (uds/día)", min_value=1, step=500, value=tipico["capacidad_diaria"],
            key=f"produccion_nueva_maq_cap_{tipo}",
        )
    with columna_preparacion:
        preparacion = st.number_input(
            "Preparación (días)", min_value=0, step=1, value=tipico["dias_preparacion"],
            key=f"produccion_nueva_maq_prep_{tipo}",
        )
    if st.button("Añadir máquina", type="primary", key="produccion_nueva_maq_anadir"):
        try:
            base_datos.guardar_maquina(
                {"nombre": nombre, "tipo": tipo, "capacidad_diaria": capacidad,
                 "dias_preparacion": preparacion, "activa": True},
                ruta_bd,
            )
        except ValueError as error:
            st.error(str(error))
        else:
            st.rerun()


def _mostrar_tabla_ajustes(maquinas: list, ruta_bd: str):
    st.markdown("**Ajustar máquinas existentes**")
    tipos = list(TIPOS_MAQUINA)
    tabla = pd.DataFrame(
        {
            "id": [m["id"] for m in maquinas],
            "Nombre": [m["nombre"] for m in maquinas],
            "Tipo": [m["tipo"] if m["tipo"] in tipos else "Otra" for m in maquinas],
            "Capacidad (uds/día)": [m["capacidad_diaria"] for m in maquinas],
            "Preparación (días)": [m["dias_preparacion"] for m in maquinas],
            "En servicio": [m["activa"] for m in maquinas],
        }
    )
    version = st.session_state.setdefault("produccion_version_tabla_maquinas", 0)
    editada = st.data_editor(
        tabla,
        key=f"produccion_tabla_maquinas_{version}",
        hide_index=True,
        width="stretch",
        disabled=["id"],
        column_config={
            "id": None,
            "Tipo": st.column_config.SelectboxColumn("Tipo", options=tipos, required=True),
            "Capacidad (uds/día)": st.column_config.NumberColumn(min_value=1, step=500, format="%d", required=True),
            "Preparación (días)": st.column_config.NumberColumn(min_value=0, step=1, format="%d", required=True),
        },
    )
    if st.button("Guardar cambios", key="produccion_guardar_maquinas"):
        try:
            base_datos.actualizar_maquinas(
                [
                    {
                        "id": int(fila["id"]),
                        "nombre": fila["Nombre"],
                        "tipo": fila["Tipo"],
                        "capacidad_diaria": fila["Capacidad (uds/día)"],
                        "dias_preparacion": fila["Preparación (días)"],
                        "activa": bool(fila["En servicio"]),
                    }
                    for _, fila in editada.iterrows()
                ],
                ruta_bd,
            )
        except ValueError as error:
            st.error(str(error))
        else:
            st.session_state["produccion_version_tabla_maquinas"] = version + 1
            st.rerun()


def _mostrar_borrado(maquinas: list, ruta_bd: str):
    with st.popover("Eliminar una máquina"):
        por_nombre = {m["nombre"]: m["id"] for m in maquinas}
        elegida = st.selectbox("Máquina", list(por_nombre), key="produccion_borrar_maq_nombre")
        st.caption("Sus pedidos fijados vuelven al reparto automático.")
        if st.button("Sí, eliminar", type="primary", key="produccion_borrar_maq"):
            try:
                base_datos.eliminar_maquina(por_nombre[elegida], ruta_bd)
            except ValueError as error:
                st.error(str(error))
            else:
                st.rerun()


def _fecha(fecha_iso: str) -> str:
    return date.fromisoformat(fecha_iso).strftime("%d/%m/%Y")


def _fecha_corta(fecha_iso: str) -> str:
    return date.fromisoformat(fecha_iso).strftime("%d/%m")
