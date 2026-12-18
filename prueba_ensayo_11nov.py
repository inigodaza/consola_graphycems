"""
Pruebas de los ejemplos 1 y 4 del correo de Fabián (06/11/2026).

    python prueba_ensayo_11nov.py                      # sólo con textos de prueba
    python prueba_ensayo_11nov.py <carpeta_del_42653>  # además con los PDF reales
    python prueba_ensayo_11nov.py <carpeta_del_42653> <carpeta_ficticios>

Los PDF reales (pedido de Alba y O.F. 42653) son documentación de cliente y no
van al repositorio. Si se pasa la carpeta, se comprueba también con ellos y con
las copias de prueba (subcarpetas 4B, 4C y 4D).
"""

import glob
import pathlib
import sys
import tempfile

from modulos import acabados as AC
from nucleo import consulta as CON
from nucleo import criterios as CRIT
from nucleo import memoria as MEM

fallos, total = [], 0


def comprobar(cond, que, detalle=""):
    global total
    total += 1
    print(("  OK    " if cond else "  FALLA ") + que + (f"  [{detalle}]" if detalle and not cond else ""))
    if not cond:
        fallos.append(que)


tmp = pathlib.Path(tempfile.mkdtemp())
RM, RC = tmp / "memoria.json", tmp / "criterios.json"
CRITERIO = {"clave": "hendido_por_defecto", "fuente": {"quien": "Rubén (GraphyCems)"}}

PEDIDO_EXIGE = "Couverture ... 260g ... rainage obligatoire à tous\nles plis"
PEDIDO_SIN = "Couverture ... 260g ... sans rainage"
PEDIDO_CALLA = "Couverture ... 260g ... pelliculage mat"
ORDEN_CALLA = "ENCUADERNACION Rustica Cosido\n+ Solapas de 200 mm"
ORDEN_SIN = ORDEN_CALLA + "\n+ Sin hendidos"

print("\nEjemplo 4 · hendido")
r = AC.comprobar([PEDIDO_EXIGE], ORDEN_CALLA, None)
comprobar(r["estado"] == "pregunta" and r["discrepancia"]["tipo"] == "pregunta",
          "Sin el criterio de Rubén, pedido que exige hendido y orden que calla → se PREGUNTA")
comprobar(r["discrepancia"]["pregunta"] == "¿Está previsto hacer el hendido?",
          "La pregunta es la del correo de Fabián")
comprobar(r["discrepancia"]["fuera_de_auditoria"],
          "El hendido va marcado fuera de la auditoría de Juan (no le cuenta en su batería)")
r = AC.comprobar([PEDIDO_EXIGE], ORDEN_CALLA)
comprobar(r["estado"] == "habitual" and r["discrepancia"]["tipo"] == "habitual"
          and "lo normal" in r["explicacion"].lower(),
          "Con la forma de trabajar de la planta (de serie): pedido exige y orden calla → "
          "AVISO suave que dice que es lo normal")
comprobar(AC.CONVENCION["fuente"]["quien"].startswith("Rubén"),
          "La convención de serie dice de quién sale (Rubén)")
for crit in (None, AC.CONVENCION):
    r = AC.comprobar([PEDIDO_EXIGE], ORDEN_SIN, crit)
    comprobar(r["estado"] == "alerta" and r["discrepancia"]["tipo"] == "incongruencia",
              f'Pedido exige y orden dice «sin hendidos» → ALERTA ({"con" if crit else "sin"} convención)')
    r = AC.comprobar([PEDIDO_SIN], ORDEN_SIN, crit)
    comprobar(r["estado"] == "conforme" and r["discrepancia"] is None,
              f'Los dos dicen «sin hendidos» → no alerta ({"con" if crit else "sin"} convención)')
r = AC.comprobar([PEDIDO_SIN], ORDEN_CALLA)
comprobar(r["estado"] == "alerta" and r["discrepancia"]["tipo"] == "incongruencia"
          and "sin hendidos" in r["explicacion"],
          "El cliente pide «sans rainage» y la orden calla: se hendería → INCONGRUENCIA, "
          "y dice que hay que escribir «sin hendidos»")
comprobar(AC.comprobar([PEDIDO_CALLA], ORDEN_CALLA, None)["estado"] == "no_aplica",
          "Si el pedido no habla del hendido, no hay nada que comprobar")
comprobar(AC.en_pedido("sans rainage")[0] == AC.VALOR_SIN,
          "«sans rainage» no se lee como exigencia aunque contenga «rainage»")

print("\nCriterios de lectura")
try:
    CRIT.guardar("hendido_por_defecto", {"quien": ""}, "x", ruta=RC)
    comprobar(False, "Un criterio sin quién lo afirma no se guarda")
except ValueError:
    comprobar(True, "Un criterio sin quién lo afirma no se guarda")
c1 = CRIT.guardar("hendido_por_defecto", {"quien": "Rubén (GraphyCems)", "fecha": "06/11/2026"},
                  "Dir. Producción", ruta=RC)
c2 = CRIT.guardar("hendido_por_defecto", {"quien": "Rubén (GraphyCems)", "fecha": "07/11/2026"},
                  "Dir. Producción", ruta=RC)
comprobar(CRIT.activo("hendido_por_defecto", RC)["version"] == 2 and len(CRIT.cargar(RC)) == 2,
          "Guardar otra vez versiona: el anterior queda retirado, no borrado")
CRIT.retirar("hendido_por_defecto", "Dir. Producción", RC)
comprobar(CRIT.activo("hendido_por_defecto", RC) is None, "Retirar deja de aplicarlo")

print("\nEjemplo 1 · 260 → 250 g, confirmación de Rubén y consulta nueva")
disc = {"campo": "gramaje_cubierta", "etiqueta": "Gramaje de cubierta",
        "valor_cliente": 260, "valor_orden": 250}
resp = CON.responder("¿Por qué se aceptan 250 g?", ruta_memoria=RM, ruta_criterios=RC)
comprobar(not resp["encontrado"] and "pedir la aclaración" in resp["texto"],
          "Antes de decidir, la consulta dice que no hay nada guardado y que falta la aclaración")
MEM.registrar(disc, "dar_por_buena", "Dir. Producción", "O.F. 42653",
              justificacion="Sustitución aprobada", ruta=RM,
              fuente={"quien": "Rubén (GraphyCems)", "fecha": "06/11/2026",
                      "medio": "aclaraciones", "cita": "la sustitución estaba aprobada"})
comprobar(MEM.decision_guardada("O.F. 42653", disc, RM)["fuente"]["quien"] == "Rubén (GraphyCems)",
          "La decisión queda guardada con su fuente externa")
comprobar(MEM.decision_guardada("O.F. 42653", {**disc, "valor_orden": 240}, RM) is None,
          "Otra pareja de valores en el mismo pedido no se da por resuelta")
comprobar(MEM.decision_guardada("O.F. 99999", disc, RM) is None,
          "Otro pedido con la misma diferencia no se da por resuelto (eso es el ejemplo 2)")
resp = CON.responder("¿Por qué se aceptan 250 g?", ruta_memoria=RM, ruta_criterios=RC)
comprobar(resp["encontrado"] and "Rubén" in resp["texto"] and "250 g" in resp["texto"],
          "Una consulta nueva, que sólo lee lo guardado, contesta que lo confirmó Rubén")
comprobar(any("Rubén" in f for f in resp["fuentes"]) and any("Registro" in f for f in resp["fuentes"]),
          "Y enseña de dónde sale: la confirmación y el registro")
comprobar("no hace falta volver a pedir la aclaración" in resp["texto"],
          "Y dice que no hace falta volver a pedir la aclaración")
comprobar(CON.responder("¿Y la cantidad de la 42653?", ruta_memoria=RM, ruta_criterios=RC)["encontrado"] is False,
          "Lo que no se ha decidido no se contesta como si se hubiera decidido")

print("\nConsulta: identificadores y ambigüedad")
RM2 = tmp / "memoria2.json"
REFS = ["42653", "9780000001146", "JAR-SEU-00047590-003", "SEL337662"]
MEM.registrar(disc, "dar_por_buena", "Dir. Producción", "O.F. 42653",
              justificacion="Sustitución aprobada", contexto={"referencias": REFS},
              fuente={"quien": "Rubén"}, ruta=RM2)
for q in ("¿Por qué se aceptan 250 g en la OF 42653?",
          "¿Por qué 250 g en el pedido JAR-SEU-00047590-003?",
          "¿Por qué 250 g en SEL337662?", "¿Por qué 250 g en el 978-0-0000-0114-6?"):
    comprobar(CON.responder(q, ruta_memoria=RM2)["encontrado"],
              f"Encuentra la decisión por cualquier nombre del pedido: «{q}»")
comprobar(not CON.responder("¿Por qué se aceptan 240 g?", ruta_memoria=RM2)["encontrado"],
          "Una pregunta por 240 g no se contesta con la decisión de 250 g")
MEM.registrar(disc, "dar_por_buena", "Dir. Producción", "O.F. 94653",
              justificacion="Otra", contexto={"referencias": ["94653"]}, ruta=RM2)
r = CON.responder("¿Por qué se aceptan 250 g?", ruta_memoria=RM2)
comprobar(r.get("ambigua") and not r["encontrado"] and "¿De cuál hablas?" in r["texto"],
          "Si encajan dos pedidos y la pregunta no dice cuál, pregunta en vez de elegir")
comprobar(CON.responder("¿Por qué 250 g en la 42653?", ruta_memoria=RM2)["registro"]["pedido"] == "O.F. 42653",
          "Con el número de orden, deja de ser ambigua")

# --- Con los PDF reales, si se pasan
if len(sys.argv) > 1:
    from demo import consola
    from modulos import auditoria
    from nucleo import pdf

    base = pathlib.Path(sys.argv[1])
    CRIT.RUTA = RC          # que la consola lea los criterios de esta prueba
    CRIT.olvidar(RC)
    MEM.RUTA = tmp / "memoria_consola.json"
    MEM.olvidar(MEM.RUTA)

    def alarmas(carpeta):
        docs = [pdf.leer(p) for p in sorted(glob.glob(str(carpeta / "*.pdf")))]
        return {a["principal"]["campo"]: a for a in
                consola.arrancar(docs, auditoria.clasificar)["alarmas"]}

    print("\nCon el expediente real del 42653")
    a = alarmas(base)
    _docs = [pdf.leer(p) for p in sorted(glob.glob(str(base / "*.pdf")))]
    _esp, _ctx = auditoria.verdad_de_campo(_docs)
    comprobar(len(_ctx["comparables"]) == 6 and [d["campo"] for d in _esp] == ["gramaje_cubierta"],
              "Se comparan los seis campos (también ISBN y formato de la orden real) y sólo "
              "difiere la cubierta", f'{_ctx["comparables"]} · {[d["campo"] for d in _esp]}')
    comprobar(_ctx["orden"]["cantidad"] == 2500 and _ctx["cliente"]["cantidad"] == 2500,
              "La cantidad es 2.500 en los dos (no 39.975, 1.450 ni 2.665; no 2,5)")
    g = a["gramaje_cubierta"]
    comprobar(g["principal"]["valor_cliente"] == 260 and g["principal"]["valor_orden"] == 250
              and consola.aviso_suave(g) is None,
              "Caso 1: la cubierta 260 → 250 sale como incidencia (todavía no se ha tolerado nunca)")
    comprobar(set(consola.contexto_del_caso(g)["referencias"])
              >= {"42653", "JAR-SEU-00047590-003", "SEL337662", "9780000001146"},
              "La decisión se guardará con los cuatro nombres del pedido")
    comprobar(g["etiqueta"] == "O.F. 42653", "El pedido se llama O.F. 42653, no por su ISBN")
    comprobar(consola.contexto_del_caso(g)["cliente"] == "EDITORIAL ALBA",
              "El cliente se lee bien de la orden real (columna, no resto de línea)")
    comprobar((consola.aviso_suave(a.get("hendido", {})) or {}).get("motivo") == "habitual",
              "Caso 4: el hendido que la orden no menciona sale como aviso suave («lo normal»)")
    ctx = consola.contexto_operario("Dir. Producción", g)
    consola.actuar(g, "dar_por_buena", ctx, justificacion="Sustitución aprobada",
                   fuente={"quien": "Rubén (GraphyCems)", "fecha": "06/11/2026"})

    fic = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
    if fic:
        print("\nCon los documentos ficticios de la reunión")
        a1 = alarmas(next(fic.glob("caso1_*")))
        sv = consola.aviso_suave(a1.get("gramaje_cubierta", {})) or {}
        comprobar(list(a1) == ["gramaje_cubierta"] and sv.get("motivo") == "tolerada"
                  and sv["ultimo"]["pedido"] == "O.F. 42653",
                  "Caso 1 ficticio: la misma diferencia sale como aviso «ya tolerado antes» y "
                  "cita la O.F. 42653", f"{list(a1)} · {sv.get('motivo')}")
        a4 = alarmas(next(fic.glob("caso4_ficticio_sin_*")))
        h = a4.get("hendido", {}).get("principal", {})
        comprobar(list(a4) == ["hendido"] and h.get("tipo") == "incongruencia"
                  and h.get("valor_cliente") == AC.VALOR_SIN,
                  "Caso 4 ficticio: el cliente pide sin hendido y la orden calla → INCONGRUENCIA "
                  "(y nada más)", str(list(a4)))
        ctx4 = consola.contexto_operario("Dir. Producción", a4["hendido"])
        r = consola.actuar(a4["hendido"], "aceptar", ctx4,
                           justificacion="El cliente pide que no se hienda")
        comprobar(r["cerrada"] and r["valor"] == AC.VALOR_SIN,
                  "El operario indica «sin hendidos» y el pedido responde con eso")
        comprobar(alarmas(next(fic.glob("caso4_ficticio_orden_corregida*"))) == {},
                  "Con la orden ya corregida («Sin hendidos») no queda ninguna alarma")

print(f"\n{total - len(fallos)} de {total} en verde.")
sys.exit(1 if fallos else 0)
