# Paneles de "Optimizar producción" y de "Simulación de pedidos".
#
# El optimizador solo PROPONE: se calcula, se enseña la comparación antes /
# después (cifras, carriles y lista de cambios) y no se toca nada hasta que
# el operario pulsa "Aplicar propuesta".
from datetime import date

import pandas as pd
import streamlit as st

from . import base_datos, carriles, estilo
from .optimizador import optimizar
from .simulacion import generar_pedidos, PREFIJO_SIMULADO

CLAVE_PROPUESTA = "produccion_propuesta_optimizador"
CLAVE_VERSION_EDITOR = "produccion_version_editor"


def _firma(pedidos: list) -> tuple:
    """Huella de los pedidos: si cambia, una propuesta guardada ya no vale."""
    return tuple(
        sorted(
            (p["id"], p["estado"], p.get("orden"), p.get("maquina"), p["cantidad"], p["fecha_envio"])
            for p in pedidos
        )
    )


def mostrar_optimizador(pedidos: list, configuracion: dict, hoy: date, ruta_bd: str):
    guardada = st.session_state.get(CLAVE_PROPUESTA)
    with st.expander("Optimizar producción", expanded=guardada is not None):
        st.caption(
            "Prueba mover a otra máquina los pedidos que no llegan y propone el plan con menos "
            "pedidos tardíos y menos retraso. Solo propone: no cambia nada hasta que lo aceptes."
        )
        respetar = st.checkbox(
            "Respetar las máquinas que he fijado a mano", value=True, key="produccion_opt_respetar",
            help="Los pedidos «En producción» nunca cambian de máquina.",
        )

        if st.button("Calcular propuesta", type="primary", key="produccion_opt_calcular"):
            with st.spinner("Buscando un plan mejor..."):
                propuesta = optimizar(pedidos, configuracion, hoy, respetar_fijado=respetar)
            st.session_state[CLAVE_PROPUESTA] = {"propuesta": propuesta, "firma": _firma(pedidos), "hoy": hoy}
            st.rerun()

        guardada = st.session_state.get(CLAVE_PROPUESTA)
        if guardada is None:
            return
        if guardada["firma"] != _firma(pedidos) or guardada["hoy"] != hoy:
            st.session_state.pop(CLAVE_PROPUESTA, None)
            st.warning("Los pedidos o la fecha han cambiado desde que se calculó la propuesta. Vuelve a calcularla.")
            return
        _mostrar_propuesta(guardada["propuesta"], pedidos, hoy, ruta_bd)


def _mostrar_propuesta(propuesta: dict, pedidos: list, hoy: date, ruta_bd: str):
    antes, despues = propuesta["antes"], propuesta["despues"]
    columnas = st.columns(3)
    columnas[0].metric(
        "Pedidos que no llegan", despues["no_llegan"], delta=despues["no_llegan"] - antes["no_llegan"],
        delta_color="inverse",
    )
    columnas[1].metric(
        "Días de retraso", despues["retraso"], delta=despues["retraso"] - antes["retraso"], delta_color="inverse",
    )
    columnas[2].metric(
        "Carga de la máquina más ocupada (días)", despues["carga_max"],
        delta=despues["carga_max"] - antes["carga_max"], delta_color="inverse",
    )
    st.caption(f"{propuesta['iteraciones']} alternativas probadas.")

    if not propuesta["mejora"] or not propuesta["cambios"]:
        st.success("No he encontrado un plan mejor que el actual: se mantiene como está.")
        if st.button("Cerrar", key="produccion_opt_cerrar"):
            st.session_state.pop(CLAVE_PROPUESTA, None)
            st.rerun()
        return

    st.markdown(estilo.titulo_seccion("Antes"), unsafe_allow_html=True)
    st.markdown(carriles.construir_html_carriles(propuesta["carriles_antes"], hoy), unsafe_allow_html=True)
    st.markdown(estilo.titulo_seccion("Propuesta"), unsafe_allow_html=True)
    st.markdown(carriles.construir_html_carriles(propuesta["carriles_despues"], hoy), unsafe_allow_html=True)

    st.markdown(estilo.titulo_seccion(f"Cambios propuestos ({len(propuesta['cambios'])})"), unsafe_allow_html=True)
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Pedido": c["referencia"],
                    "Máquina antes": c["de_maquina"],
                    "Pos. antes": c["de_posicion"],
                    "Máquina propuesta": c["a_maquina"],
                    "Pos. propuesta": c["a_posicion"],
                }
                for c in propuesta["cambios"]
            ]
        ),
        hide_index=True,
        width="stretch",
        height=min(300, 40 + 35 * len(propuesta["cambios"])),
    )

    aplicar, descartar = st.columns(2)
    if aplicar.button("Aplicar propuesta", type="primary", key="produccion_opt_aplicar", width="stretch"):
        base_datos.aplicar_plan(propuesta["asignacion"], propuesta["orden"], ruta_bd)
        st.session_state.pop(CLAVE_PROPUESTA, None)
        st.session_state[CLAVE_VERSION_EDITOR] = st.session_state.get(CLAVE_VERSION_EDITOR, 0) + 1
        st.rerun()
    if descartar.button("Descartar", key="produccion_opt_descartar", width="stretch"):
        st.session_state.pop(CLAVE_PROPUESTA, None)
        st.rerun()


def mostrar_simulacion(pedidos: list, hoy: date, ruta_bd: str):
    """Genera (o borra) pedidos de simulación para probar con mucha carga."""
    simulados = [p for p in pedidos if p["referencia"].startswith(PREFIJO_SIMULADO)]
    with st.expander(f"Simulación de pedidos ({len(simulados)} simulados)"):
        st.caption(
            "Crea pedidos inventados (referencia «SIM-…») para probar la parrilla, las máquinas y el "
            "optimizador con mucha carga. Se pueden borrar todos de una vez sin tocar los reales."
        )
        columna_n, columna_semilla, columna_presion = st.columns(3)
        with columna_n:
            cantidad = st.number_input("Nº de pedidos", 10, 500, 100, step=10, key="produccion_sim_n")
        with columna_semilla:
            semilla = st.number_input("Semilla", 0, 9999, 1, key="produccion_sim_semilla",
                                      help="La misma semilla genera siempre los mismos pedidos.")
        with columna_presion:
            presion = st.slider(
                "Plazos ajustados (%)", 0, 100, 30, key="produccion_sim_presion",
                help="Porcentaje de pedidos con una fecha de envío muy justa.",
            )

        generar, borrar = st.columns(2)
        if generar.button("Generar pedidos", type="primary", key="produccion_sim_generar", width="stretch"):
            ultimo = max((int(p["referencia"][len(PREFIJO_SIMULADO):len(PREFIJO_SIMULADO) + 3])
                          for p in simulados if p["referencia"][len(PREFIJO_SIMULADO):len(PREFIJO_SIMULADO) + 3].isdigit()),
                         default=0)
            base_datos.guardar_pedidos(
                generar_pedidos(int(cantidad), hoy, int(semilla), presion / 100, primer_numero=ultimo + 1),
                ruta_bd,
            )
            st.rerun()
        if borrar.button(
            "Borrar pedidos simulados", key="produccion_sim_borrar", width="stretch", disabled=not simulados
        ):
            base_datos.eliminar_pedidos_simulados(ruta_bd)
            st.rerun()
