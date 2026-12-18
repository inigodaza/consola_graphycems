# Tests del reparto en máquinas y del orden manual (lógica pura + SQLite temporal).
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from produccion import base_datos
from produccion.avisos import evaluar_pedidos
from produccion.configuracion import cargar_configuracion
from produccion.maquinas import asignar_maquinas, mover_a_posicion

HOY = date(2026, 10, 14)


def _pedidos(cantidad_pedidos: int, **extra) -> list:
    return [
        {
            "id": i,
            "cliente": f"Cliente {i}",
            "referencia": f"PED-{i:03d}",
            "cantidad": 5000 * (1 + i % 3),
            "fecha_entrada": "2026-10-01",
            "fecha_envio": (date(2026, 11, 1) + timedelta(days=i)).isoformat(),
            "estado": "pendiente",
            **extra,
        }
        for i in range(1, cantidad_pedidos + 1)
    ]


def test_mover_a_posicion_desplaza_sin_desordenar():
    assert mover_a_posicion([1, 2, 3, 4, 5, 6], 6, 1) == [6, 1, 2, 3, 4, 5]
    assert mover_a_posicion([1, 2, 3, 4], 1, 3) == [2, 3, 1, 4]
    assert mover_a_posicion([1, 2, 3], 2, 99) == [1, 3, 2]  # fuera de rango: al final


def test_reparto_automatico_usa_todas_las_maquinas():
    configuracion = cargar_configuracion()
    asignacion = asignar_maquinas(_pedidos(30), configuracion)
    assert set(asignacion.values()) == {m["nombre"] for m in configuracion["maquinas"]}


def test_maquina_fijada_a_mano_manda():
    configuracion = cargar_configuracion()
    pedidos = _pedidos(10)
    destino = configuracion["maquinas"][-1]["nombre"]
    pedidos[0]["maquina"] = destino
    assert asignar_maquinas(pedidos, configuracion)[pedidos[0]["id"]] == destino


def test_maquina_inexistente_se_reasigna():
    configuracion = cargar_configuracion()
    pedidos = _pedidos(3, maquina="No existe")
    assert set(asignar_maquinas(pedidos, configuracion).values()) <= {
        m["nombre"] for m in configuracion["maquinas"]
    }


def test_evaluar_100_pedidos_numera_y_respeta_orden_manual():
    configuracion = cargar_configuracion()
    pedidos = _pedidos(100)
    automatico = evaluar_pedidos(pedidos, configuracion, HOY)
    assert [e["prioridad"] for e in automatico] == list(range(1, 101))

    # El que era el 6.º pasa a ser el 1.º y el resto se desplaza igual.
    ids = [e["id"] for e in automatico]
    nuevo = mover_a_posicion(ids, ids[5], 1)
    for posicion, id_pedido in enumerate(nuevo, start=1):
        next(p for p in pedidos if p["id"] == id_pedido)["orden"] = posicion
    manual = evaluar_pedidos(pedidos, configuracion, HOY)
    assert [e["id"] for e in manual] == nuevo


def test_persistencia_de_orden_y_migracion(tmp_path):
    ruta = str(tmp_path / "p.db")
    base_datos.cargar_pedidos_de_ejemplo(ruta)
    ids = [p["id"] for p in base_datos.listar_pedidos(ruta)]
    base_datos.guardar_prioridad(list(reversed(ids)), ruta)
    assert base_datos.obtener_pedido(ids[-1], ruta)["orden"] == 1
    base_datos.restablecer_planificacion_automatica(ruta)
    assert all(p["orden"] is None for p in base_datos.listar_pedidos(ruta))


def test_filtrar_filas_busca_por_texto_estado_y_maquina():
    from produccion.parrilla import filtrar_filas

    filas = [
        {"referencia": "PED-001 Novela", "cliente": "Pirineos", "etiqueta": "A tiempo", "maquina": "Offset 1"},
        {"referencia": "PED-002 Catálogo", "cliente": "Central", "etiqueta": "Retrasado", "maquina": "Digital"},
    ]
    assert len(filtrar_filas(filas, "")) == 2
    assert [f["referencia"] for f in filtrar_filas(filas, "pirineos")] == ["PED-001 Novela"]
    assert len(filtrar_filas(filas, "ped", ["Retrasado"])) == 1
    assert len(filtrar_filas(filas, "", [], ["Offset 1"])) == 1
    assert filtrar_filas(filas, "zzz") == []


def test_maquinas_en_bd_se_siembran_editan_y_renombran(tmp_path):
    import pytest
    from produccion.maquinas import normalizar_maquinas

    ruta = str(tmp_path / "m.db")
    configuracion = cargar_configuracion()
    semilla = normalizar_maquinas(configuracion)
    guardadas = base_datos.listar_maquinas(ruta, semilla)
    assert [m["nombre"] for m in guardadas] == [m["nombre"] for m in semilla]
    assert len(semilla) >= 4 and all(m["capacidad_diaria"] > 0 for m in guardadas)

    # Añadir y rechazar duplicados.
    base_datos.guardar_maquina(
        {"nombre": "Polar 115", "tipo": "Guillotina", "capacidad_diaria": 20000, "dias_preparacion": 0}, ruta
    )
    with pytest.raises(ValueError):
        base_datos.guardar_maquina(
            {"nombre": "Polar 115", "tipo": "Guillotina", "capacidad_diaria": 1, "dias_preparacion": 0}, ruta
        )

    # Renombrar: el pedido fijado a la máquina la sigue.
    primera = guardadas[0]
    id_pedido = base_datos.guardar_pedido(
        {"cliente": "C", "referencia": "R", "cantidad": 10, "fecha_entrada": "2026-10-01",
         "fecha_envio": "2026-11-01"}, ruta)
    base_datos.actualizar_pedido(id_pedido, {"maquina": primera["nombre"]}, ruta)
    base_datos.actualizar_maquinas([{**primera, "nombre": "Renombrada", "capacidad_diaria": 9999}], ruta)
    assert base_datos.obtener_pedido(id_pedido, ruta)["maquina"] == "Renombrada"
    assert [m for m in base_datos.listar_maquinas(ruta) if m["nombre"] == "Renombrada"][0]["capacidad_diaria"] == 9999


def test_capacidad_y_preparacion_propias_y_maquina_parada():
    configuracion = cargar_configuracion()
    configuracion["maquinas"] = [
        {"nombre": "Rápida", "capacidad_diaria": 10000, "dias_preparacion": 0},
        {"nombre": "Lenta", "capacidad_diaria": 1000, "dias_preparacion": 3, "activa": False},
    ]
    pedidos = _pedidos(5)
    assert set(asignar_maquinas(pedidos, configuracion).values()) == {"Rápida"}  # la parada no recibe
    evaluaciones = evaluar_pedidos(pedidos, configuracion, HOY)
    assert all(e["maquina"] == "Rápida" for e in evaluaciones)


# ---------------------------------------------------------------- optimizador
def _escenario(cantidad=120, presion=0.5, semilla=3):
    from produccion.simulacion import generar_pedidos

    datos = generar_pedidos(cantidad, HOY, semilla=semilla, presion=presion)
    return [{"id": i, "estado": "pendiente", **d} for i, d in enumerate(datos, start=1)]


def test_simulacion_es_reproducible_y_valida():
    from produccion.simulacion import generar_pedidos

    a, b = generar_pedidos(50, HOY, semilla=7), generar_pedidos(50, HOY, semilla=7)
    assert a == b and len(a) == 50
    assert all(p["referencia"].startswith("SIM-") and p["fecha_envio"] >= p["fecha_entrada"] for p in a)


def test_optimizador_nunca_empeora_y_mejora_una_cola_mal_repartida():
    from produccion.optimizador import optimizar

    configuracion = cargar_configuracion()
    pedidos = _escenario()
    # Reparto malo a propósito: todo fijado en la máquina más lenta.
    lenta = min(configuracion["maquinas"], key=lambda m: m["capacidad_diaria"])["nombre"]
    for p in pedidos:
        p["maquina"] = lenta
    propuesta = optimizar(pedidos, configuracion, HOY, respetar_fijado=False)
    assert propuesta["despues"]["no_llegan"] <= propuesta["antes"]["no_llegan"]
    assert propuesta["mejora"] and propuesta["despues"]["no_llegan"] < propuesta["antes"]["no_llegan"]
    assert len(propuesta["asignacion"]) == len(pedidos)


def test_optimizador_respeta_lo_fijado_y_lo_que_esta_en_marcha():
    from produccion.optimizador import optimizar

    configuracion = cargar_configuracion()
    pedidos = _escenario(60)
    nombres = [m["nombre"] for m in configuracion["maquinas"]]
    pedidos[0]["maquina"] = nombres[0]
    pedidos[1]["estado"], pedidos[1]["maquina"] = "en_produccion", nombres[1]
    propuesta = optimizar(pedidos, configuracion, HOY, respetar_fijado=True)
    assert propuesta["asignacion"][pedidos[0]["id"]] == nombres[0]
    assert propuesta["asignacion"][pedidos[1]["id"]] == nombres[1]
    # En marcha = el primero de su cola.
    assert propuesta["colas"][nombres[1]][0] == pedidos[1]["id"]


def test_aplicar_la_propuesta_reproduce_lo_prometido(tmp_path):
    from produccion.optimizador import optimizar

    configuracion = cargar_configuracion()
    ruta = str(tmp_path / "o.db")
    datos = _escenario(80)
    for d in datos:
        d.pop("id"), d.pop("estado")
    base_datos.guardar_pedidos(datos, ruta)
    pedidos = base_datos.listar_pedidos(ruta)
    propuesta = optimizar(pedidos, configuracion, HOY)

    base_datos.aplicar_plan(propuesta["asignacion"], propuesta["orden"], ruta)
    evaluaciones = evaluar_pedidos(base_datos.listar_pedidos(ruta), configuracion, HOY)
    no_llegan = sum(1 for e in evaluaciones if e["estado"] in ("retrasado", "no_llega"))
    assert no_llegan == propuesta["despues"]["no_llegan"]
    assert {e["id"]: e["maquina"] for e in evaluaciones} == propuesta["asignacion"]


def test_optimizador_con_300_pedidos_es_rapido():
    import time
    from produccion.optimizador import optimizar

    pedidos = _escenario(300, presion=0.4)
    inicio = time.monotonic()
    optimizar(pedidos, cargar_configuracion(), HOY)
    assert time.monotonic() - inicio < 5
