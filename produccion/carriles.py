# Vista de "carriles": una fila por máquina con los pedidos colocados en el
# tiempo (preparación + producción), para ver de un vistazo cómo está
# repartida la carga, dónde hay huecos y qué pedidos no llegan.
#
# Se usa en la pestaña Máquinas (plan actual) y en el optimizador (antes y
# después). Se dibuja con HTML/CSS propio y todo texto se "escapa".
import html
from datetime import date, timedelta

from . import estilo

ANCHO_ETIQUETA = 170
PX_POR_DIA = 12


def construir_html_carriles(carriles: dict, hoy: date) -> str:
    """HTML de los carriles.

    carriles: {maquina: [bloque]}, con bloque = {"referencia", "inicio",
    "fin", "envio", "problema"} (fechas tipo date).
    """
    bloques = [b for lista in carriles.values() for b in lista]
    fechas = [hoy] + [b["inicio"] for b in bloques] + [b["fin"] for b in bloques]
    primer_dia, ultimo_dia = min(fechas) - timedelta(days=1), max(fechas) + timedelta(days=1)
    total_dias = (ultimo_dia - primer_dia).days + 1
    ancho_linea = total_dias * PX_POR_DIA
    ancho_total = ANCHO_ETIQUETA + ancho_linea

    def x(dia: date) -> float:
        return (dia - primer_dia).days * PX_POR_DIA

    marcas = "".join(
        f'<div class="ia-prod-carril-marca" style="left:{x(primer_dia + timedelta(days=d)):.0f}px">'
        f'{(primer_dia + timedelta(days=d)).strftime("%d/%m")}</div>'
        for d in range(0, total_dias, 7)
    )
    partes = [
        '<div class="ia-prod-carriles">',
        f'<div class="ia-prod-carril ia-prod-carril-cab" style="width:{ancho_total}px">'
        '<div class="ia-prod-carril-nombre"></div>'
        f'<div class="ia-prod-carril-linea" style="width:{ancho_linea}px;height:22px">{marcas}</div></div>',
    ]
    for nombre, lista in carriles.items():
        cuerpo = []
        for bloque in lista:
            color = estilo.ROJO if bloque["problema"] else estilo.COLOR_ESTADO["a_tiempo"]
            ancho = max((bloque["fin"] - bloque["inicio"]).days + 1, 1) * PX_POR_DIA
            titulo = (
                f'{bloque["referencia"]} · {bloque["inicio"].strftime("%d/%m")}–{bloque["fin"].strftime("%d/%m")}'
                f' · envío {bloque["envio"].strftime("%d/%m")}'
                + (" · NO LLEGA" if bloque["problema"] else "")
            )
            cuerpo.append(
                f'<div class="ia-prod-bloque" style="left:{x(bloque["inicio"]):.0f}px;'
                f'width:{max(ancho - 1, 2):.0f}px;background:{color}" title="{html.escape(titulo)}"></div>'
            )
        cuerpo.append(f'<div class="ia-prod-hoy" style="left:{x(hoy) + PX_POR_DIA / 2:.0f}px"></div>')
        partes.append(
            f'<div class="ia-prod-carril" style="width:{ancho_total}px">'
            f'<div class="ia-prod-carril-nombre" title="{html.escape(nombre)}">{html.escape(nombre)}'
            f'<span> · {len(lista)}</span></div>'
            f'<div class="ia-prod-carril-linea" style="width:{ancho_linea}px">{"".join(cuerpo)}</div></div>'
        )
    partes.append(
        '<div class="ia-prod-leyenda">'
        f'<span><i style="background:{estilo.COLOR_ESTADO["a_tiempo"]}"></i>Llega</span>'
        f'<span><i style="background:{estilo.ROJO}"></i>No llega / retrasado</span>'
        '<span><i class="ia-prod-hoy-mini"></i>Hoy</span>'
        '<span>Cada bloque = preparación + producción. Pasa el ratón para ver el pedido.</span></div>'
    )
    partes.append("</div>")
    return "".join(partes)


def carriles_desde_evaluaciones(evaluaciones: list, nombres: list) -> dict:
    """Carriles del plan actual a partir de avisos.evaluar_pedidos."""
    carriles = {n: [] for n in nombres}
    for e in evaluaciones:
        carriles[e["maquina"]].append(
            {
                "id": e["id"],
                "referencia": e["referencia"],
                "inicio": date.fromisoformat(e["fecha_inicio_preparacion"]),
                "fin": date.fromisoformat(e["fecha_fin_produccion"]),
                "envio": date.fromisoformat(e["fecha_envio"]),
                "problema": e["estado"] in ("retrasado", "no_llega"),
            }
        )
    for lista in carriles.values():
        lista.sort(key=lambda b: (b["inicio"], b["id"]))
    return carriles
