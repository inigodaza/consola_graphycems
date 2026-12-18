"""
Pruebas del módulo de errores precedentes (especificación de Álvaro, 23/11/2026).

    python prueba_errores_precedentes.py
"""

import pathlib
import sys
import tempfile

from modulos import errores_precedentes as EP
from nucleo import memoria as MEM

fallos, total = [], 0


def comprobar(cond, que, detalle=""):
    global total
    total += 1
    print(("  OK    " if cond else "  FALLA ") + que + (f"  [{detalle}]" if detalle and not cond else ""))
    if not cond:
        fallos.append(que)


def err(id_, campo, vp, vo, u="g", **k):
    return {"id_incidencia": id_, "id_encargo": id_, "campo": campo,
            "valor_pedido": vp, "valor_of": vo, "unidad": u, **k}


print("\nEl ejemplo completo del mensaje de Álvaro")
actual = err("nuevo", "gramaje_cubierta", 260, 250)
c = EP.comparar(actual, err("a", "gramaje_cubierta", 255, 250))
comprobar(c["pasa"] and c["nota"] == 94, "255 → 250 frente a 260 → 250 da 94 %", c["nota"])
c = EP.comparar(actual, err("b", "gramaje_cubierta", 280, 250))
comprobar(c["pasa"] and c["nota"] == 79, "280 → 250 frente a 260 → 250 da 79 %", c["nota"])
c = EP.comparar(actual, err("c", "gramaje_cubierta", 260, None))
comprobar(not c["pasa"], "Si el gramaje falta en la OF, es otro tipo de error y se descarta")
comprobar(EP.comparar(actual, err("d", "cantidad", 260, 250, "ejemplares"))["pasa"] is False,
          "Un error de gramaje sólo se compara con errores de gramaje")

print("\nTipos de error, en su orden")
for vp, vo, campo, tipo in [
        (260, None, "gramaje_cubierta", "falta_en_of"),
        (None, "PEFC", "certificacion", "sobra_en_of"),
        ("2026-09-18", "2026-09-25", "fecha_entrega", "fecha_distinta"),
        (216, 261, "paginas", "tecleo_numerico"),
        ("3.000", 30000, "cantidad", "tecleo_numerico"),
        (240, 250, "gramaje_cubierta", "valor_distinto"),
        ("Munken Print Cream", "Chorus Natural", "papel_interior", "texto_distinto")]:
    t = EP.tipo_error(err("x", campo, vp, vo))
    comprobar(t == tipo, f"{vp} → {vo}: {EP.TIPOS[tipo].lower()}", t)
comprobar(EP.limpio("2.500") == 2500 and EP.limpio("2 500") == 2500,
          "Los puntos y espacios de miles se quitan antes de comparar")
comprobar(EP.limpio("210 x 148", "formato") == EP.limpio("148x210", "formato"),
          "En los formatos, las dos medidas se ordenan de menor a mayor")
comprobar(abs(EP.tamano(err("x", "gramaje_cubierta", 260, 250)) + 3.85) < 0.01
          and abs(EP.tamano(err("x", "gramaje_cubierta", 240, 250)) - 4.17) < 0.01,
          "Tamaño del error con signo: 260 → 250 es −3,8 %; 240 → 250 es +4,2 %")

print("\nNota y etiquetas")
a, b = err("A", "gramaje_cubierta", 260, 250), err("B", "gramaje_cubierta", 240, 250)
comprobar(EP.comparar(a, b)["nota"] == EP.comparar(b, a)["nota"],
          "La nota es absoluta: la misma desde un lado que desde el otro")
c = EP.comparar(a, b)
comprobar(abs([f for f in c["filas"] if f["parametro"] == "tamano_error"][0]["puntuacion"] - 0.6) < 0.01,
          "−3,8 % y +4,2 % están a 8 puntos, no a 0: el signo cuenta")
comprobar([EP.resultado_de(x) for x in (1, 0.85, 0.6, 0.2, 0)] ==
          ["Igual", "Muy cerca", "Parecido", "Lejos", "Muy lejos, no suma"],
          "Etiquetas de la columna Resultado")
comprobar(all(f["resultado"] == "Igual · obligatorio" for f in c["filas"] if f["obligatorio"]),
          "Los obligatorios dicen «Igual · obligatorio»")
t = EP.comparar(err("A", "papel_interior", "Munken", "Chorus", ""),
                err("B", "papel_interior", "Munken", "Holmen", ""))
comprobar(t["nota"] == 50 and not any(f["parametro"] == "tamano_error" for f in t["filas"]),
          "Datos no numéricos: valores iguales o no, y el tamaño no cuenta", t["nota"])
f = EP.comparar(err("A", "fecha_entrega", "2026-09-18", "2026-09-25", "fecha"),
                err("B", "fecha_entrega", "2026-09-18", "2026-09-25", "fecha"))
comprobar(f["nota"] == 100, "Fechas: se miden en días; la misma pareja da 100 %")

print("\nHistórico y búsqueda")
tmp = pathlib.Path(tempfile.mkdtemp())
semilla, hist = tmp / "semilla.json", tmp / "hist.json"
semilla.write_text('{"errores": []}', encoding="utf-8")
EP.olvidar(hist)
comprobar(EP.registrar(err("O.F. 1·g", "gramaje_cubierta", 255, 250), hist) is True
          and EP.registrar(err("O.F. 1·g", "gramaje_cubierta", 255, 250), hist) is False,
          "Cada incidencia entra una vez en el histórico")
EP.registrar(err("O.F. 2·g", "gramaje_cubierta", 280, 250), hist)
EP.registrar(err("O.F. 3·g", "gramaje_cubierta", 260, None), hist)
EP.registrar(err("O.F. 4·c", "cantidad", 3000, 30000, "ejemplares"), hist)
r = EP.buscar(actual, EP.cargar_historico(semilla, hist))
comprobar((r["n_total"], r["n_campo"], r["n_obligatorios"]) == (4, 3, 2),
          "Embudo: 4 revisados → 3 del mismo dato → 2 cumplen los obligatorios",
          (r["n_total"], r["n_campo"], r["n_obligatorios"]))
comprobar([x["nota"] for x in r["resultados"]] == [94, 79],
          "Ordenados de mayor a menor nota")
comprobar(EP.buscar(err("nuevo", "paginas", 208, 280, "páginas"),
                    EP.cargar_historico(semilla, hist))["resultados"] == [],
          "Sin precedentes, la lista sale vacía (la pantalla dice que no los hay)")
comprobar(EP.frase(err("x", "gramaje_cubierta", 240, 250)) ==
          "En el pedido pone 240 g de gramaje de cubierta y en la OF pone 250 g.",
          "La frase del encargo, como la pide Álvaro")
comprobar(EP.buscar(err("O.F. 1·g", "gramaje_cubierta", 255, 250),
                    EP.cargar_historico(semilla, hist))["n_total"] == 3,
          "Una incidencia no sale como precedente de sí misma")

print("\nCon la semilla del repositorio")
r = EP.buscar(actual)
comprobar(r["n_obligatorios"] >= 5 and all(x["nota"] == 76 for x in r["resultados"]),
          "La O.F. 42653 (260 → 250 g) encuentra los cinco 240 → 250 g con un 76 %",
          [x["nota"] for x in r["resultados"]])

print("\nLa decisión, desde el registro de validación (Mencía)")
from demo import consola
MEM.RUTA = tmp / "memoria.json"
MEM.olvidar(MEM.RUTA)
d = {"campo": "gramaje_cubierta", "etiqueta": "Gramaje de cubierta",
     "valor_cliente": 260, "valor_orden": 250}
MEM.registrar(d, "dar_por_buena", "Dir. Producción", "O.F. 42653",
              justificacion="Sustitución aprobada", fuente={"quien": "Rubén"})
EP.RUTA_HISTORICO = hist
EP.registrar({**err("O.F. 42653·gramaje_cubierta", "gramaje_cubierta", 260, 250),
              "pedido_consola": "O.F. 42653", "campo_consola": "gramaje_cubierta",
              "id_encargo": "42653"}, hist)
alarma = {"id": "O.F. 90653·gramaje_cubierta", "etiqueta": "O.F. 90653",
          "orden_de_fabricacion": "90653", "grupo": [], "documentos": [],
          "principal": {**d, "severidad_esperada": "menor"}, "discrepancias": [d]}
r = consola.errores_precedentes_de(alarma)
m = r["resultados"][0]
comprobar(m["nota"] == 100 and m["precedente"]["id_encargo"] == "42653",
          "La 90653 (260 → 250) encuentra la 42653 con un 100 %")
comprobar(m["decision"] and m["decision"]["fuente"]["quien"] == "Rubén",
          "Y trae qué se decidió, por qué y con la confirmación de Rubén")

print(f"\n{total - len(fallos)} de {total} en verde.")
sys.exit(1 if fallos else 0)
