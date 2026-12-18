# Paquete "produccion": módulo de gestión temporal de pedidos de GraphyCems.
# Es autocontenido: se copia esta carpeta entera a la aplicación del
# compañero y se usa así, desde su pestaña:
#
#     from produccion import mostrar
#     mostrar()
#
# "mostrar" se importa solo cuando se usa (import perezoso), así el resto del
# paquete (cálculo de fechas, avisos, base de datos...) se puede usar sin
# tener Streamlit instalado, por ejemplo en los tests.


def mostrar(*args, **kwargs):
    """Dibuja la pantalla de planificación. Ver pantalla.mostrar para los parámetros."""
    from .pantalla import mostrar as _mostrar

    return _mostrar(*args, **kwargs)
