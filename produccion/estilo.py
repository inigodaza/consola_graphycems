# Módulo de estilo: colores de GraphyCems y el poco CSS que necesita la
# pantalla. Así los colores se cambian en un único sitio.
#
# Paleta (ver CLAUDE.md): casi todo en blanco y blanco roto; el rojo solo en
# detalles y lo grave; el gris para el texto y algún elemento.
#
# IMPORTANTE para la integración: este CSS solo usa clases que empiezan por
# "ia-prod-". No cambia el tema general de la aplicación del compañero.
import html

ROJO = "#E53E3B"
GRIS = "#53565A"
BLANCO = "#FFFFFF"
BLANCO_ROTO = "#F7F5F2"
GRIS_CLARO = "#E4E2DE"  # bordes y fondos suaves

# Color de la etiqueta de cada estado. Es lo único que se sale de la paleta
# de marca, para que se entienda de un vistazo (rojo = grave, verde = bien).
COLOR_ESTADO = {
    "retrasado": ROJO,
    "no_llega": ROJO,
    "empezar_ya": "#E8833A",  # naranja suave
    "en_riesgo": "#D9A404",  # ámbar
    "en_produccion": GRIS,
    "a_tiempo": "#4C9A6A",  # verde apagado
    "terminado": "#9A9DA1",  # gris claro (pedido ya acabado)
}


def css() -> str:
    """Devuelve el bloque <style> de la pantalla, listo para st.markdown(..., unsafe_allow_html=True)."""
    return f"""
<style>
.ia-prod-titulo {{
    color: {ROJO};
    font-size: 0.8rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    margin: 1.2rem 0 0.4rem 0;
}}
.ia-prod-resumen {{
    background: {BLANCO_ROTO};
    border-left: 4px solid {GRIS};
    border-radius: 4px;
    padding: 0.7rem 1rem;
    color: {GRIS};
    font-weight: 600;
}}
.ia-prod-resumen.ia-prod-urgente {{
    border-left-color: {ROJO};
}}
.ia-prod-pastilla {{
    display: inline-block;
    color: {BLANCO};
    font-size: 0.75rem;
    font-weight: 700;
    border-radius: 999px;
    padding: 0.1rem 0.65rem;
    margin-right: 0.5rem;
    white-space: nowrap;
}}
.ia-prod-nombre {{
    font-weight: 700;
    color: {GRIS};
}}
.ia-prod-detalle {{
    color: {GRIS};
    font-size: 0.85rem;
    margin-top: 0.15rem;
}}
/* ---- Parrilla de línea de vida (ver parrilla.py) ---- */
.ia-prod-parrilla {{
    overflow: auto;
    max-height: 560px;  /* con muchos pedidos, la parrilla se recorre con scroll */
    border: 1px solid {GRIS_CLARO};
    border-radius: 6px;
    background: {BLANCO};
}}
.ia-prod-fila {{
    display: flex;
    align-items: center;
    min-width: 760px;
    border-bottom: 1px solid {BLANCO_ROTO};
}}
.ia-prod-cabecera {{
    background: {BLANCO_ROTO};
    position: sticky;  /* las fechas se quedan fijas al hacer scroll */
    top: 0;
    z-index: 3;
}}
.ia-prod-num {{
    display: inline-block;
    min-width: 1.6rem;
    margin-right: 0.4rem;
    padding: 0 0.3rem;
    border-radius: 4px;
    background: {BLANCO_ROTO};
    border: 1px solid {GRIS_CLARO};
    color: {GRIS};
    font-weight: 700;
    font-size: 0.75rem;
    text-align: center;
}}
.ia-prod-etiqueta {{
    flex: none;
    width: 250px;
    padding: 6px 10px;
    font-size: 0.8rem;
    color: {GRIS};
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    position: sticky;  /* con zoom y scroll horizontal, el nombre queda a la vista */
    left: 0;
    z-index: 2;
    background: inherit;
}}
.ia-prod-fila:not(.ia-prod-cabecera) {{ background: {BLANCO}; }}
.ia-prod-linea {{
    position: relative;
    flex: 1;
    height: 34px;
}}
.ia-prod-marca {{
    position: absolute;
    top: 9px;
    transform: translateX(-50%);
    font-size: 0.7rem;
    color: {GRIS};
}}
.ia-prod-barra {{
    position: absolute;
    top: 10px;
    height: 14px;
    border-radius: 3px;
}}
.ia-prod-espera {{
    top: 16px;
    height: 2px;
    background: {GRIS_CLARO};
}}
.ia-prod-prep {{
    background: repeating-linear-gradient(45deg, #B9BBBE, #B9BBBE 4px, #D6D7D9 4px, #D6D7D9 8px);
}}
.ia-prod-margen {{
    top: 16px;
    height: 0;
    border-top: 2px dotted #9A9DA1;
}}
.ia-prod-envio {{
    position: absolute;
    top: 9px;
    width: 0;
    height: 0;
    border-left: 7px solid transparent;
    border-right: 7px solid transparent;
    border-top: 13px solid {ROJO};
    transform: translateX(-50%);
}}
.ia-prod-hoy {{
    position: absolute;
    top: 0;
    bottom: 0;
    width: 2px;
    background: {ROJO};
    opacity: 0.45;
    pointer-events: none;
}}
.ia-prod-marca-hoy {{
    color: {ROJO};
    font-weight: 700;
    white-space: nowrap;
    background: {BLANCO_ROTO};
    padding: 0 4px;
    z-index: 1;
}}
.ia-prod-paginas {{
    text-align: center;
    font-size: 0.85rem;
    color: {GRIS};
}}
.ia-prod-leyenda {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem 1.2rem;
    padding: 8px 10px;
    font-size: 0.75rem;
    color: {GRIS};
}}
.ia-prod-leyenda i {{
    display: inline-block;
    width: 14px;
    height: 10px;
    margin-right: 5px;
    border-radius: 2px;
    vertical-align: middle;
}}
.ia-prod-espera-mini {{ height: 2px !important; background: {GRIS_CLARO}; }}
.ia-prod-prep-mini {{ background: repeating-linear-gradient(45deg, #B9BBBE, #B9BBBE 3px, #D6D7D9 3px, #D6D7D9 6px); }}
.ia-prod-margen-mini {{ height: 0 !important; border-top: 2px dotted #9A9DA1; border-radius: 0 !important; }}
.ia-prod-envio-mini {{ background: {ROJO}; clip-path: polygon(0 0, 100% 0, 50% 100%); }}
.ia-prod-hoy-mini {{ width: 2px !important; background: {ROJO}; opacity: 0.6; }}
/* ---- Panel de máquinas (ver panel_maquinas.py) ---- */
.ia-prod-maq-cab {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 0.5rem;
}}
.ia-prod-maq-nombre {{ font-weight: 800; color: {GRIS}; font-size: 1.05rem; }}
.ia-prod-maq-bloque {{
    border-radius: 6px;
    padding: 0.55rem 0.7rem;
    margin-bottom: 0.4rem;
    background: {BLANCO_ROTO};
    border-left: 5px solid {GRIS_CLARO};
    font-size: 0.85rem;
    color: {GRIS};
}}
.ia-prod-maq-ahora {{ border-left-color: {GRIS}; }}
.ia-prod-maq-libre {{ border-left-color: #D9A404; }}
.ia-prod-maq-rotulo {{
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: {ROJO};
    margin: 0.5rem 0 0.25rem 0;
}}
.ia-prod-progreso {{
    height: 8px;
    border-radius: 4px;
    background: {GRIS_CLARO};
    margin-top: 0.4rem;
    overflow: hidden;
}}
.ia-prod-progreso > div {{ height: 100%; background: {GRIS}; }}
.ia-prod-cola {{
    max-height: 250px;  /* con muchos pedidos en cola, la cola hace scroll */
    overflow-y: auto;
}}
.ia-prod-cola-item {{
    display: flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.35rem 0.5rem;
    margin-bottom: 0.25rem;
    border: 1px solid {GRIS_CLARO};
    border-radius: 6px;
    font-size: 0.8rem;
    color: {GRIS};
    background: {BLANCO};
}}
.ia-prod-cola-item.ia-prod-siguiente {{ border-color: {GRIS}; border-width: 2px; }}
.ia-prod-cola-item .ia-prod-pastilla {{ margin-right: 0; font-size: 0.68rem; }}
/* ---- Carriles por máquina (ver carriles.py) ---- */
.ia-prod-carriles {{
    overflow: auto;
    max-height: 420px;
    border: 1px solid {GRIS_CLARO};
    border-radius: 6px;
    background: {BLANCO};
}}
.ia-prod-carril {{
    display: flex;
    align-items: center;
    border-bottom: 1px solid {BLANCO_ROTO};
}}
.ia-prod-carril-cab {{ background: {BLANCO_ROTO}; position: sticky; top: 0; z-index: 3; }}
.ia-prod-carril-nombre {{
    flex: none;
    width: 170px;
    padding: 4px 8px;
    font-size: 0.75rem;
    font-weight: 700;
    color: {GRIS};
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    position: sticky;
    left: 0;
    z-index: 2;
    background: {BLANCO};
}}
.ia-prod-carril-cab .ia-prod-carril-nombre {{ background: {BLANCO_ROTO}; }}
.ia-prod-carril-nombre span {{ font-weight: 400; }}
.ia-prod-carril-linea {{ position: relative; flex: none; height: 38px; }}
.ia-prod-carril-marca {{ position: absolute; top: 4px; font-size: 0.68rem; color: {GRIS}; }}
.ia-prod-bloque {{
    position: absolute;
    top: 8px;
    height: 22px;
    border-radius: 3px;
    border-right: 1px solid {BLANCO};
}}
.ia-prod-cola-texto {{ flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
</style>
"""


def pastilla(estado: str, etiqueta: str) -> str:
    """HTML de la etiqueta de color de un estado (ej. 'Retrasado')."""
    color = COLOR_ESTADO.get(estado, GRIS)
    return f'<span class="ia-prod-pastilla" style="background:{color}">{html.escape(etiqueta)}</span>'


def titulo_seccion(texto: str) -> str:
    """HTML de un título de sección pequeño, en rojo y mayúsculas."""
    return f'<div class="ia-prod-titulo">{html.escape(texto)}</div>'


def resumen(mensaje: str, urgente: bool) -> str:
    """HTML del cuadro de resumen; con borde rojo si hay algo que atender."""
    clase = "ia-prod-resumen ia-prod-urgente" if urgente else "ia-prod-resumen"
    return f'<div class="{clase}">{html.escape(mensaje)}</div>'
