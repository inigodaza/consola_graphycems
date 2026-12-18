"""
Los dos documentos con los que se enseña el módulo de vigencia.

Por qué existen
---------------
La bandeja de ejemplo traía un solo contrato, vigente hasta marzo de 2027 con
preaviso de 60 días. Con eso la herramienta de Martín **contesta** —dice el
estado y los días que quedan— pero nunca **levanta la mano**: a su fecha crítica
le faltan más de noventa días, así que no entra en la ventana de aviso y no hay
alarma que enseñar.

Y con el corpus real de RALSA pasa lo mismo por el motivo contrario: el contrato
vigente más próximo vence dentro de 1.206 días. Medido el 27/09/2026, de los 19
documentos disponibles sólo disparan tres, y los tres por estar ya vencidos.

Un vencimiento que ya pasó no enseña lo que hace este módulo. Lo que lo enseña
es el momento anterior: **el contrato sigue en vigor y la fecha para decir que no
se renueva se está acabando**. Eso es lo que nadie mira a tiempo, y es la razón
de ser de IAlert.

Los dos documentos
------------------
    1. CONTRATO_LOCAL_CADIZ_9.pdf    arrendamiento vigente, vence el 31/12/2026,
                                     prórroga tácita y preaviso de **90 días**
                                     -> fecha límite para avisar: 02/10/2026

    2. PRORROGA_LOCAL_CADIZ_9.pdf    la prórroga del mismo local, tres años más

Dos y no tres. Hubo un tercer contrato —una nave en regla, para enseñar la
respuesta afirmativa— y se retiró: la demostración se hace con **un solo
expediente**, y meter un inmueble más obligaba a explicar por qué había dos
historias en marcha a la vez.

La respuesta afirmativa no se pierde por eso, sale mejor: al entrar la prórroga,
el activo de la cadena pasa a ser ella y la aplicación contesta **«vigente,
faltan 1.189 días»**. Así el estado en regla no es un caso suelto al principio,
es el DESENLACE del mismo expediente — que es lo que de verdad enseña el módulo
de Martín.

Son dos y no uno porque el segundo enseña lo que ningún panel explica bien: al
entrar la prórroga, el contrato anterior **deja de avisar solo**. Nadie apaga la
alarma. Es la anulación por cadena de su módulo —comparten dirección, luego
comparten expediente— y es la mitad del valor de tener versionado documental.

Ambos van marcados como sintéticos en la primera línea. Un documento inventado
que se pudiera confundir con uno de cliente sería un problema, no una comodidad.

    python demo/generar_vigencia.py
"""

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

DESTINO = Path(__file__).resolve().parent / "datos" / "vigencia_demo"

AVISO = "DOCUMENTO SINTETICO - GENERADO PARA LA DEMOSTRACION - NO ES REAL"

# Las partes y el inmueble son los mismos en los dos documentos, y la dirección
# se escribe igual en ambos: es lo que hace que el módulo los reconozca como el
# mismo expediente sin que nadie los agrupe a mano.
CONTRATO = f"""{AVISO}

CONTRATO DE ARRENDAMIENTO DE LOCAL DE NEGOCIO

ENTRE: Inmuebles Ficticios del Ebro S.L., como ARRENDADOR
Y: Artes Graficas Ficticias S.A., como ARRENDATARIO

Inmueble objeto del contrato: Calle Cadiz, numero 9, bajo, Zaragoza.

En Zaragoza, a treinta y uno de diciembre de 2.021.

EXPONEN

Que el ARRENDADOR es titular del local sito en Calle Cadiz, numero 9, bajo, de
Zaragoza, y lo cede en arrendamiento al ARRENDATARIO para destinarlo a nave de
almacenaje y expedicion de producto impreso.

CLAUSULAS

PRIMERA. Objeto. Se arrienda el local descrito en el expositivo anterior.

SEGUNDA. Duracion. El plazo de duracion del presente arrendamiento sera de cinco
anos, comenzando el treinta y uno de diciembre de 2.021 y finalizando el treinta
y uno de diciembre de 2.026.

TERCERA. Prorroga. Llegado el vencimiento, el contrato se prorrogara tacitamente
por periodos anuales salvo denuncia de cualquiera de las partes comunicada por
escrito con un preaviso de 90 dias de antelacion a la fecha de finalizacion.

CUARTA. Renta. La renta mensual se fija en 2.400 euros, revisable anualmente
conforme a la variacion del Indice de Precios al Consumo.

QUINTA. Fianza. El ARRENDATARIO entrega dos mensualidades en concepto de fianza.
"""

PRORROGA = f"""{AVISO}

PRORROGA DEL CONTRATO DE ARRENDAMIENTO DE LOCAL DE NEGOCIO

ENTRE: Inmuebles Ficticios del Ebro S.L., como ARRENDADOR
Y: Artes Graficas Ficticias S.A., como ARRENDATARIO

Inmueble objeto del contrato: Calle Cadiz, numero 9, bajo, Zaragoza.

En Zaragoza, a veinticinco de septiembre de 2.026.

EXPONEN

Que ambas partes suscribieron el treinta y uno de diciembre de 2.021 contrato de
arrendamiento sobre el local sito en Calle Cadiz, numero 9, bajo, de Zaragoza,
cuyo plazo finaliza el treinta y uno de diciembre de 2.026, y que es voluntad de
las dos continuar la relacion arrendaticia.

CLAUSULAS

PRIMERA. Objeto. Se prorroga el contrato de arrendamiento referido en el
expositivo, que continuara vigente en todos sus terminos salvo en lo modificado
por el presente documento.

SEGUNDA. Duracion. El plazo de duracion de la presente prorroga sera de tres
anos, comenzando el treinta y uno de diciembre de 2.026 y finalizando el treinta
y uno de diciembre de 2.029.

TERCERA. Prorroga. Llegado el nuevo vencimiento, el contrato se prorrogara
tacitamente por periodos anuales salvo denuncia comunicada por escrito con un
preaviso de 90 dias de antelacion.

CUARTA. Renta. La renta mensual queda fijada en 2.520 euros.
"""


def escribir(ruta, texto):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(ruta), pagesize=A4)
    y = 800
    for linea in texto.splitlines():
        c.setFont("Helvetica-Bold" if linea == AVISO else "Helvetica", 9)
        c.drawString(56, y, linea[:110])
        y -= 13
        if y < 60:
            c.showPage()
            y = 800
    c.save()


def main():
    escribir(DESTINO / "CONTRATO_LOCAL_CADIZ_9.pdf", CONTRATO)
    escribir(DESTINO / "PRORROGA_LOCAL_CADIZ_9.pdf", PRORROGA)
    (DESTINO / "LEEME.md").write_text(
        "# Expediente del local de Calle Cádiz 9\n\n"
        "Dos documentos sintéticos, generados por `demo/generar_vigencia.py`, "
        "para enseñar el módulo de vigencia de Martín.\n\n"
        "- **CONTRATO_LOCAL_CADIZ_9.pdf** — arrendamiento de cinco años que "
        "vence el 31/12/2026. Prórroga tácita y preaviso de 90 días, así que la "
        "fecha límite para decir que no se renueva es el **02/10/2026**. Es el "
        "documento que levanta la alarma.\n"
        "- **PRORROGA_LOCAL_CADIZ_9.pdf** — la prórroga del mismo local, tres "
        "años más. Al entrar, el contrato anterior queda sustituido y **deja de "
        "avisar solo**: nadie apaga la alarma.\n"
        "\n"
        "Comparten dirección, que es lo que hace que el sistema los reconozca "
        "como el mismo expediente sin que nadie los agrupe a mano.\n",
        encoding="utf-8")
    print(f"Escritos en {DESTINO}")


if __name__ == "__main__":
    main()
