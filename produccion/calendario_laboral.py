# Módulo de calendario laboral: pequeñas ayudas para trabajar con "días
# laborables" (los días en que se trabaja de verdad, sin fines de semana ni
# festivos). No sabe nada de pedidos: solo de fechas.
#
# Todas las funciones reciben "calendario", que es la sección [calendario] de
# configuracion.toml ya leída por configuracion.py, es decir, un diccionario
# con:
#   - "dias_laborables": lista de números (0 = lunes ... 6 = domingo)
#   - "dias_festivos": lista de textos "AAAA-MM-DD"
from datetime import date, timedelta


def es_laborable(dia: date, calendario: dict) -> bool:
    """Dice si en esa fecha se trabaja (día de la semana laborable y no festivo)."""
    return (
        dia.weekday() in calendario["dias_laborables"]
        and dia.isoformat() not in _festivos(calendario)
    )


def retroceder_dias_laborables(desde: date, cantidad: int, calendario: dict) -> date:
    """Va hacia ATRÁS en el calendario contando solo días laborables.

    - cantidad > 0: devuelve el día laborable que queda "cantidad" días
      laborables antes de "desde" (sin contar "desde" mismo).
      Ejemplo: retroceder 2 desde el viernes -> el miércoles.
    - cantidad = 0: devuelve "desde" si es laborable; si no, el día
      laborable anterior más cercano (un sábado -> el viernes).
    """
    return _mover_dias_laborables(desde, cantidad, -1, calendario)


def avanzar_dias_laborables(desde: date, cantidad: int, calendario: dict) -> date:
    """Igual que retroceder_dias_laborables, pero hacia ADELANTE.

    Con cantidad = 0 devuelve "desde" si es laborable; si no, el siguiente
    día laborable (un sábado -> el lunes).
    """
    return _mover_dias_laborables(desde, cantidad, +1, calendario)


def contar_dias_laborables(inicio: date, fin: date, calendario: dict) -> int:
    """Cuenta los días laborables entre dos fechas, incluyendo "inicio" pero
    SIN incluir "fin". Si inicio >= fin, devuelve 0."""
    total = 0
    dia = inicio
    while dia < fin:
        if es_laborable(dia, calendario):
            total += 1
        dia += timedelta(days=1)
    return total


def _mover_dias_laborables(desde: date, cantidad: int, sentido: int, calendario: dict) -> date:
    """Mueve la fecha día a día (sentido -1 = atrás, +1 = adelante) hasta
    haber contado "cantidad" días laborables."""
    if cantidad < 0:
        raise ValueError("La cantidad de días no puede ser negativa.")

    dia = desde
    if cantidad == 0:
        # Si ya es laborable nos quedamos; si no, buscamos el más cercano.
        while not es_laborable(dia, calendario):
            dia += timedelta(days=sentido)
        return dia

    restantes = cantidad
    while restantes > 0:
        dia += timedelta(days=sentido)
        if es_laborable(dia, calendario):
            restantes -= 1
    return dia


def _festivos(calendario: dict) -> set:
    """Devuelve los festivos como conjunto de textos (búsqueda rápida)."""
    return set(calendario.get("dias_festivos", []))
