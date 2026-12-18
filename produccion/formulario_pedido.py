# Formulario de nuevo pedido: permite subir el PDF de un pedido (se lee con
# ingesta.py y Groq extrae los datos con extraccion.py) o escribirlo a mano.
#
# Los datos detectados NUNCA se guardan solos: se vuelcan en un formulario
# editable, con los avisos de lo que falte o sea dudoso, y el pedido solo se
# guarda cuando el usuario pulsa "Guardar pedido".
from datetime import date, timedelta

import streamlit as st

from . import base_datos
from .extraccion import ErrorExtraccion, extraer_datos_pedido
from .ingesta import ErrorIngesta, extraer_texto_pdf, guardar_pdf

# Claves donde se recuerda, entre pulsaciones de botón, el borrador leído del
# PDF y un contador que "reinicia" los campos del formulario al cambiar.
CLAVE_BORRADOR = "produccion_borrador"
CLAVE_VERSION = "produccion_version_formulario"
CLAVE_MENSAJE = "produccion_mensaje_guardado"

# Si el PDF no trae fecha de envío, se propone la fecha de entrada + estos días.
DIAS_ENVIO_POR_DEFECTO = 14


def mostrar_nuevo_pedido(ruta_bd: str = None, carpeta_pdfs: str = None, hoy: date = None):
    """Pinta el desplegable "Nuevo pedido" con la subida de PDF y el formulario."""
    hoy = hoy or date.today()
    st.session_state.setdefault(CLAVE_VERSION, 0)

    # Mensaje de "pedido guardado": se muestra una vez, después de guardar.
    mensaje = st.session_state.pop(CLAVE_MENSAJE, None)
    if mensaje:
        st.success(mensaje)

    # Se abre solo si hay un borrador pendiente de revisar.
    with st.expander("Nuevo pedido", expanded=bool(st.session_state.get(CLAVE_BORRADOR))):
        _mostrar_subida_pdf(carpeta_pdfs)
        _mostrar_formulario(ruta_bd, hoy)


def _mostrar_subida_pdf(carpeta_pdfs: str):
    """Subida del PDF: lo guarda, lee su texto y le pide los datos a Groq."""
    version = st.session_state[CLAVE_VERSION]
    archivo = st.file_uploader(
        "Subir el pedido en PDF (opcional: también puedes escribirlo a mano abajo)",
        type=["pdf"],
        key=f"produccion_pdf_{version}",
    )
    if archivo is None:
        return

    if st.button("Leer pedido con IA", key="produccion_leer_pdf"):
        with st.spinner("Leyendo el pedido..."):
            try:
                ruta_pdf = guardar_pdf(archivo.getvalue(), archivo.name, carpeta_pdfs)
                texto = extraer_texto_pdf(ruta_pdf)
                datos = extraer_datos_pedido(texto)
            except (ErrorIngesta, ErrorExtraccion) as error:
                # Los errores ya vienen en español, listos para el usuario.
                st.error(str(error))
                return
        datos["archivo_pdf"] = ruta_pdf
        st.session_state[CLAVE_BORRADOR] = datos
        st.session_state[CLAVE_VERSION] += 1  # recarga el formulario con los datos nuevos
        st.rerun()


def _mostrar_formulario(ruta_bd: str, hoy: date):
    """Formulario editable (vacío, o rellenado con el borrador leído del PDF)."""
    borrador = st.session_state.get(CLAVE_BORRADOR) or {}
    version = st.session_state[CLAVE_VERSION]

    if borrador:
        st.caption("Datos leídos del PDF. Revísalos y corrígelos antes de guardar.")
        for aviso in borrador.get("avisos", []):
            st.warning(aviso)

    fecha_entrada_inicial = _a_fecha(borrador.get("fecha_entrada"), hoy)
    fecha_envio_inicial = _a_fecha(
        borrador.get("fecha_envio"), fecha_entrada_inicial + timedelta(days=DIAS_ENVIO_POR_DEFECTO)
    )

    with st.form(f"produccion_formulario_{version}"):
        cliente = st.text_input("Cliente", value=borrador.get("cliente") or "", key=f"produccion_cliente_{version}")
        referencia = st.text_input(
            "Referencia del pedido", value=borrador.get("referencia") or "", key=f"produccion_referencia_{version}"
        )
        cantidad = st.number_input(
            "Cantidad (unidades)",
            min_value=0,
            step=100,
            value=int(borrador.get("cantidad") or 0),
            key=f"produccion_cantidad_{version}",
        )
        columna_entrada, columna_envio = st.columns(2)
        with columna_entrada:
            fecha_entrada = st.date_input(
                "Fecha de entrada", value=fecha_entrada_inicial, format="DD/MM/YYYY", key=f"produccion_entrada_{version}"
            )
        with columna_envio:
            fecha_envio = st.date_input(
                "Fecha de envío", value=fecha_envio_inicial, format="DD/MM/YYYY", key=f"produccion_envio_{version}"
            )
        guardar = st.form_submit_button("Guardar pedido", type="primary", key="produccion_guardar_pedido")

    if guardar:
        datos = {
            "cliente": cliente,
            "referencia": referencia,
            "cantidad": cantidad,
            "fecha_entrada": fecha_entrada.isoformat(),
            "fecha_envio": fecha_envio.isoformat(),
            "archivo_pdf": borrador.get("archivo_pdf"),
        }
        _guardar_pedido(datos, ruta_bd)


def _guardar_pedido(datos: dict, ruta_bd: str):
    """Guarda el pedido; si algún dato no es válido, lo explica sin romper nada."""
    try:
        base_datos.guardar_pedido(datos, ruta_bd)
    except ValueError as error:
        st.error(str(error))
        return

    st.session_state.pop(CLAVE_BORRADOR, None)
    st.session_state[CLAVE_VERSION] += 1  # deja el formulario en blanco
    st.session_state[CLAVE_MENSAJE] = f"Pedido «{datos['referencia'].strip()}» guardado."
    st.rerun()


def _a_fecha(fecha_iso, por_defecto: date) -> date:
    """Convierte 'AAAA-MM-DD' en fecha; si no hay dato, usa la fecha por defecto."""
    if not fecha_iso:
        return por_defecto
    try:
        return date.fromisoformat(fecha_iso)
    except ValueError:
        return por_defecto
