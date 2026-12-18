"""
Capa de presentación: estilo, componentes y bloques de resultado.

Aquí no hay ninguna decisión de evaluación. Sólo se pinta lo que devuelve el
núcleo. Si algo de esta capa influyera en el veredicto, el veredicto dejaría de
ser reproducible fuera de la app y `pruebas.py` no podría comprobarlo.

Los colores no son decorativos. Los tres estados de un caso —superado, fallido,
pendiente— y los tres de una conexión —probada, documentada, sin documentar— son
información, y por eso van siempre con su glifo y su palabra al lado: el color
acompaña, nunca carga solo con el significado.
"""

import html
import re

import pandas as pd
import streamlit as st

# Versión de ESTE fichero, aparte de la del paquete.
#
# La comprobación de arranque miraba sólo `nucleo/__init__.py`, y por eso dejó
# pasar el fallo del 29/08: `app.py` era nuevo, `ui.py` era viejo, y como el
# viejo también tenía todas las funciones por nombre, la comprobación dio el
# visto bueno. Lo que había cambiado era la **firma** de una de ellas, no su
# existencia. Un número por fichero detecta lo que un `hasattr` no ve.
VERSION_UI = 27

from nucleo import bateria as B  # noqa: F401  (lo usa app.py)
from nucleo import asesor as AS
from nucleo import historial as H
from nucleo import informe as INF
from nucleo import jueces as J
from nucleo import plantilla as PL
from nucleo import llm
from nucleo import veredicto as V

# ===========================================================================
# Estilo
# ===========================================================================

ESTILO = """
<style>
/* Los cuatro estados y por qué son estos colores
   ----------------------------------------------
   · superado   verde oscuro #006300
   · fallido    rojo claro   #e34948
   · pendiente  azul pizarra #3c5a80
   · no aplica  gris pizarra #475569

   Dos decisiones que no son de gusto:

   1) Pendiente NO es ámbar. El ámbar significa «esto va casi mal», y en este
      sistema un pendiente no es un suspenso a medias: es una pregunta abierta
      que dice qué le falta para cerrarse. Pintarlo de ámbar contaría en
      pantalla lo contrario de lo que dice el informe. Va en azul —información—
      y «no aplica» va en gris apagado, porque que no llame la atención es
      justamente la información.

   2) El verde es oscuro y el rojo es claro a propósito. La pareja habitual
      (#0ca30c contra #d03b3b) tiene una separación de ΔE 4.1 para un
      deuteranope: una de cada doce personas ve el mismo color en «superado» y
      en «fallido». Separándolos también por claridad sube a 7.8 y se distinguen
      incluso en blanco y negro. Aun así 7.8 sigue exigiendo que el color no
      viaje solo: por eso cada pastilla lleva su glifo y su palabra.

   Por eso hay dos rojos y dos grises, y no es un descuido. Un color de MARCA
   —el relleno de una barra, un borde de 4px, un arco— sólo tiene que separarse
   del fondo (3:1) y de sus vecinos; ahí manda la legibilidad para daltónicos y
   gana el rojo claro. Un color de TEXTO tiene que llegar a 4.5:1 sobre su
   propio fondo pálido, y ahí el rojo claro se queda corto. `--mal` es el de
   escribir, `--mal-marca` el de pintar. Mezclarlos rompe uno de los dos. */
/* La mitad de arriba es el aspecto y se puede cambiar; la de abajo es el
   significado y no. Los estados van medidos y hay comprobaciones en
   `pruebas.py` que los fijan: cambiarlos a ojo pone los tests en rojo antes de
   que se note en pantalla, que es el orden correcto de enterarse. */
:root{
  /* Aspecto — grises fríos (Slate) y azul corporativo (Blue 600) */
  --superficie:#f8fafc; --plano:#f1f5f9; --tinta:#0f172a; --tinta-2:#334155;
  --tinta-3:#64748b; --linea:#e2e8f0; --borde:rgba(15,23,42,.10);
  --radio:.5rem;
  --acento:#2563eb; --acento-fuerte:#1d4ed8; --acento-suave:#eff6ff;
  --acento-borde:#bfdbfe;
  /* Significado — los cuatro desenlaces, revalidados sobre el fondo nuevo */
  --bien:#006300; --bien-marca:#006300; --bien-fondo:#e7f4ea;
  --bien-borde:#bcdcc4;
  --mal:#b8302f; --mal-marca:#e34948; --mal-fondo:#fdeceb;
  --mal-borde:#f6c9c6;
  --espera:#3c5a80; --espera-marca:#3c5a80; --espera-fondo:#eef2f8;
  --espera-borde:#ccd8e6;
  --nulo:#475569; --nulo-marca:#cbd5e1; --nulo-fondo:#f1f5f9;
}

.stApp { background: var(--superficie); }
.block-container { padding-top: 3.4rem; max-width: 1180px; }

/* El texto base es Slate 700 (`--tinta-2`, el `foreground` de la paleta) y lo
   pone Streamlit desde `config.toml`. Los titulares suben a Slate 900 para que
   la jerarquía no dependa sólo del tamaño. */
h1, h2, h3, h4 { letter-spacing: -.015em; color: var(--tinta); }
h1 { font-weight: 650 !important; }

/* --- Cabecera de sección ------------------------------------------------ */
.eyebrow{
  font-size:.72rem; font-weight:650; letter-spacing:.09em; text-transform:uppercase;
  color:var(--acento); margin-bottom:.35rem;
}
.hero{ border-bottom:1px solid var(--linea); padding-bottom:1rem; margin-bottom:1.4rem; }
.hero h1{ margin:0 0 .3rem 0; font-size:1.85rem; }
.hero .meta{ color:var(--tinta-2); font-size:.92rem; }

/* --- Medidores de arco -------------------------------------------------- */
.medidores{ display:flex; gap:.7rem; flex-wrap:wrap; margin:.2rem 0 1rem 0; }
.medidor{
  flex:1 1 165px; background:#fff; border:1px solid var(--borde); border-radius:var(--radio);
  padding:.85rem .7rem .7rem .7rem; text-align:center;
}
.medidor svg{ display:block; margin:0 auto; }
.medidor .m-et{
  font-size:.72rem; font-weight:650; letter-spacing:.06em; text-transform:uppercase;
  color:var(--tinta-2); margin-top:.35rem;
}
.medidor .m-n{ font-size:.74rem; color:var(--tinta-3); line-height:1.35; margin-top:.2rem; }
.m-cifra{ font-size:1.5rem; font-weight:680; letter-spacing:-.02em; }
.m-sub{ font-size:.72rem; font-weight:600; fill:var(--tinta-3); }

/* --- Barra apilada de la batería ---------------------------------------- */
.barra-envoltura{
  background:#fff; border:1px solid var(--borde); border-radius:var(--radio);
  padding:.9rem 1rem 1rem 1rem; margin:.2rem 0 1rem 0;
}
.barra{
  display:flex; height:26px; border-radius:var(--radio); overflow:hidden;
  border:1px solid var(--borde); background:var(--plano);
}
.barra .seg{
  display:flex; align-items:center; justify-content:center; color:#fff;
  font-size:.74rem; font-weight:650; min-width:0; transition:flex-basis .3s ease;
}
.barra .seg span{ padding:0 .3rem; white-space:nowrap; overflow:hidden; }
.leyenda{ display:flex; gap:1.1rem; flex-wrap:wrap; margin-top:.6rem; }
.leyenda .it{ display:flex; align-items:center; gap:.4rem; font-size:.79rem;
  color:var(--tinta-2); }
.leyenda .sw{ width:11px; height:11px; border-radius:3px; flex:none; }
.barra-pie{ font-size:.79rem; color:var(--tinta-3); margin-top:.55rem; line-height:1.5; }

/* --- Franja de estado del sistema --------------------------------------- */
.franja{
  background:linear-gradient(180deg,#fff 0%, var(--plano) 100%);
  border:1px solid var(--borde); border-radius:var(--radio);
  padding:1rem 1.15rem; margin:0 0 1.3rem 0;
}
.franja-cifras{ display:flex; gap:1.9rem; flex-wrap:wrap; margin-bottom:.9rem; }
.franja-cifras .f-b{ min-width:88px; }
.franja-cifras .f-v{ font-size:1.55rem; font-weight:680; letter-spacing:-.02em;
  line-height:1.1; }
.franja-cifras .f-e{ font-size:.73rem; font-weight:600; letter-spacing:.05em;
  text-transform:uppercase; color:var(--tinta-3); }
.cadena{ display:flex; align-items:stretch; gap:0; flex-wrap:wrap; }
.cadena .esl{
  flex:1 1 0; min-width:118px; background:#fff; border:1px solid var(--borde);
  border-top:3px solid var(--tinta-3); border-radius:var(--radio); padding:.5rem .6rem;
  margin-right:.4rem;
}
.cadena .esl:last-child{ margin-right:0; }
.cadena .e-n{ font-size:.82rem; font-weight:650; line-height:1.25; }
.cadena .e-q{ font-size:.72rem; color:var(--tinta-3); margin-top:.15rem; }
.cadena .e-s{ font-size:.71rem; font-weight:600; margin-top:.35rem; }

/* --- Desglose esperado / observado -------------------------------------- */
.desglose{ display:flex; gap:.9rem; flex-wrap:wrap; margin-top:.45rem; }
.desglose > div{ flex:1 1 240px; font-size:.81rem; color:var(--tinta-2);
  background:var(--plano); border-radius:var(--radio); padding:.35rem .55rem; line-height:1.4; }
.desglose span{ display:block; font-size:.68rem; font-weight:700; letter-spacing:.06em;
  text-transform:uppercase; color:var(--tinta-3); margin-bottom:.1rem; }
.sev{ margin-top:.35rem; font-size:.7rem; font-weight:700; letter-spacing:.05em;
  text-transform:uppercase; text-align:center; border:1px solid; border-radius:var(--radio);
  padding:.1rem .35rem; }

/* --- Pastillas ---------------------------------------------------------- */
.pastilla{
  display:inline-flex; align-items:center; gap:.38rem; padding:.16rem .58rem;
  border-radius:999px; font-size:.76rem; font-weight:600; line-height:1.5;
  border:1px solid var(--borde); white-space:nowrap;
}
.pastilla .punto{ font-size:.62rem; line-height:1; }
.p-bien{ background:var(--bien-fondo); color:var(--bien);
         border-color:var(--bien-borde); }
.p-mal{ background:var(--mal-fondo); color:var(--mal);
        border-color:var(--mal-borde); }
.p-espera{ background:var(--espera-fondo); color:var(--espera);
           border-color:var(--espera-borde); }
.p-acento{ background:var(--acento-suave); color:var(--acento-fuerte);
           border-color:var(--acento-borde); }
.p-neutro{ background:var(--plano); color:var(--tinta-2); }
/* «No aplica» y «no valorable» son lo único que debe verse APAGADO a
   propósito: borde discontinuo y tinta baja, para que el ojo pase de largo.
   `p-neutro` sigue siendo la pastilla informativa de toda la vida. */
.p-nulo{ background:var(--nulo-fondo); color:var(--nulo);
         border-style:dashed; border-color:var(--nulo-marca); }

/* --- Tarjetas de módulo ------------------------------------------------- */
div[data-testid="stVerticalBlockBorderWrapper"]{
  border-radius:var(--radio)!important; border:1px solid var(--borde) !important;
  background:#fff; transition:box-shadow .15s ease, transform .15s ease;
}
div[data-testid="stVerticalBlockBorderWrapper"]:hover{
  box-shadow:0 6px 20px rgba(15,23,42,.07); transform:translateY(-1px);
}
.tarjeta-nombre{ font-size:1.02rem; font-weight:650; margin:.1rem 0 .1rem 0; }
.tarjeta-quien{ color:var(--tinta-2); font-size:.83rem; margin-bottom:.55rem; }
.tarjeta-funcion{ color:var(--tinta-2); font-size:.86rem; line-height:1.45;
                  min-height:3.7rem; }
.tarjeta-pie{ color:var(--tinta-3); font-size:.76rem; border-top:1px solid var(--linea);
              padding-top:.5rem; margin-top:.55rem; }

/* --- Botones ------------------------------------------------------------ */
div.stButton > button{ border-radius:var(--radio); font-weight:600; border:1px solid var(--borde); }
div.stButton > button[kind="primary"]{ border:none; box-shadow:0 1px 2px rgba(15,23,42,.14); }
div.stButton > button:disabled{ color:var(--tinta-3); }

/* --- KPI ---------------------------------------------------------------- */
.kpis{ display:flex; gap:.7rem; flex-wrap:wrap; margin:.2rem 0 1rem 0; }
.kpi{ flex:1 1 150px; background:#fff; border:1px solid var(--borde);
      border-radius:var(--radio); padding:.75rem .9rem; }
.kpi .k-et{ font-size:.74rem; color:var(--tinta-2); font-weight:600;
            text-transform:uppercase; letter-spacing:.05em; }
.kpi .k-v{ font-size:1.75rem; font-weight:650; line-height:1.25; margin-top:.15rem; }
.kpi .k-n{ font-size:.76rem; color:var(--tinta-3); }
.kpi--acento{ border-color:var(--acento-borde);
              background:linear-gradient(180deg,var(--acento-suave),#fff); }
.kpi--acento .k-v{ color:var(--acento-fuerte); }

/* --- Casos -------------------------------------------------------------- */
.caso{ display:flex; gap:.8rem; align-items:flex-start; padding:.7rem .9rem;
       border:1px solid var(--borde); border-left-width:4px; border-radius:var(--radio);
       background:#fff; margin-bottom:.45rem; }
.caso--pasa{ border-left-color:var(--bien-marca); }
.caso--no_pasa{ border-left-color:var(--mal-marca); }
.caso--pendiente{ border-left-color:var(--espera); }
.caso--no_aplica{ border-left-color:var(--linea); background:var(--nulo-fondo); }
.caso .requiere{ color:var(--tinta-3); font-size:.8rem; margin-top:.3rem;
                 font-style:italic; }
.caso .n{ font-variant-numeric:tabular-nums; color:var(--tinta-3); font-weight:650;
          font-size:.86rem; min-width:1.4rem; padding-top:.12rem; }
.caso .cuerpo{ flex:1; }
.caso .titulo{ font-weight:600; font-size:.94rem; margin-bottom:.15rem; }
.caso .obs{ color:var(--tinta-2); font-size:.85rem; line-height:1.5; }
.caso .origen{ color:var(--tinta-3); font-size:.74rem; font-weight:500;
               margin-left:.45rem; }

/* --- Avisos ------------------------------------------------------------- */
.nota{ background:var(--plano); border-left:3px solid var(--tinta-3);
       padding:.6rem .85rem; border-radius:0 var(--radio) var(--radio) 0; color:var(--tinta-2);
       font-size:.87rem; line-height:1.5; margin:.4rem 0 .9rem 0; }
.nota--espera{ background:var(--espera-fondo); border-left-color:var(--espera-marca);
               color:var(--espera); }
.nota--espera b{ font-weight:680; }
.nota--acento{ background:var(--acento-suave); border-left-color:var(--acento);
               color:var(--acento-fuerte); }

/* --- La línea del hilo --------------------------------------------------- */
/* La espina vertical no se rellena al hacer scroll, se rellena con los DATOS:
   el tramo sólido llega hasta donde llega el hilo de verdad y a partir de ahí
   la línea se vuelve discontinua. En el componente del que viene esta forma el
   degradado es decoración que reacciona al ratón; aquí, si la línea se pintara
   entera, estaría afirmando que el recorrido está completo. */
.hilo{ position:relative; margin:.6rem 0 1rem 0; padding:0; list-style:none; }
.hilo-paso{ position:relative; padding:0 0 1.5rem 3.1rem; }
.hilo-paso:last-child{ padding-bottom:.2rem; }
/* El tramo que SALE de cada paso. Sólido mientras el hilo se puede recorrer;
   discontinuo desde el paso que se queda a medias hacia abajo. Un tramo por
   paso —en vez de una sola barra con un porcentaje— hace que el corte caiga
   exactamente donde está, sin depender de lo alto que sea cada bloque. */
.hilo-paso::before{
  content:""; position:absolute; left:13px; top:26px; bottom:-2px; width:2px;
  background:var(--tinta-3);
}
.hilo-paso:last-child::before{ display:none; }
.hilo-paso--corte::before{
  background:repeating-linear-gradient(to bottom, var(--espera-borde) 0 5px,
             transparent 5px 10px);
}
.hilo-punto{
  position:absolute; left:6px; top:11px; width:16px; height:16px;
  border-radius:50%; background:var(--superficie); border:2px solid var(--tinta-3);
  box-shadow:0 0 0 4px var(--superficie); z-index:1;
}
.hilo-paso--ejecutable .hilo-punto{ background:var(--tinta); border-color:var(--tinta); }
.hilo-paso--parcial .hilo-punto{
  border-color:var(--espera-marca); border-style:dashed; background:var(--superficie);
}
.hilo-fase{
  font-size:.72rem; font-weight:700; letter-spacing:.14em; text-transform:uppercase;
  color:var(--tinta-3); line-height:1;
}
.hilo-tit{ font-size:1.12rem; font-weight:650; letter-spacing:-.01em;
           margin:.3rem 0 .12rem 0; }
.hilo-quien{ font-size:.8rem; color:var(--tinta-3); margin-bottom:.55rem; }
.hilo-cuerpo p{ font-size:.9rem; color:var(--tinta-2); line-height:1.6;
                margin:0 0 .5rem 0; }
.hilo-cuerpo p b{ color:var(--tinta); font-weight:640; }
.hilo-falta{
  background:var(--espera-fondo); border:1px solid var(--espera-borde);
  border-left:3px solid var(--espera-marca); border-radius:0 var(--radio) var(--radio) 0;
  padding:.55rem .8rem; font-size:.85rem; color:var(--espera); line-height:1.55;
  margin-top:.55rem;
}
.hilo-falta b{ font-weight:680; }
@media (min-width:900px){
  .hilo-paso{ display:grid; grid-template-columns:150px 1fr; column-gap:1.6rem; }
  .hilo-fase{ font-size:.95rem; letter-spacing:.1em; padding-top:.55rem;
              text-align:right; }
  .hilo-cuerpo{ min-width:0; }
}
.hilo-regla{
  border-top:1px solid var(--linea); margin-top:1.2rem; padding-top:1rem;
  font-size:1.02rem; font-weight:620; color:var(--tinta); line-height:1.5;
}
.hilo-regla span{ display:block; font-size:.8rem; font-weight:500;
                  color:var(--tinta-3); margin-top:.3rem; }

/* --- Cabecera de fase (la pantalla del caso) ----------------------------- */
.fase{
  display:flex; align-items:flex-start; gap:.9rem; margin:1.9rem 0 .5rem 0;
  padding-top:1.1rem; border-top:1px solid var(--linea);
}
.fase-n{
  flex:none; width:30px; height:30px; border-radius:50%; display:flex;
  align-items:center; justify-content:center; font-size:.86rem; font-weight:700;
  background:var(--tinta); color:#fff; font-variant-numeric:tabular-nums;
}
.fase--pendiente .fase-n{ background:var(--superficie); color:var(--espera);
  border:2px dashed var(--espera-marca); }
.fase--parcial .fase-n{ background:var(--espera); color:#fff; }
.fase-txt{ flex:1; min-width:0; }
.fase-nombre{ font-size:.72rem; font-weight:700; letter-spacing:.14em;
              text-transform:uppercase; color:var(--tinta-3); }
.fase-tit{ font-size:1.22rem; font-weight:650; letter-spacing:-.015em;
           margin:.12rem 0 .1rem 0; }
.fase-quien{ font-size:.82rem; color:var(--tinta-3); }

/* --- Mapa organizativo (la ontología de Pablo, clicable) ----------------- */
/* Un JSON con ocho roles no se lee: se cree o no se cree. Dibujado por áreas y
   niveles se ve de un vistazo por qué un administrativo no puede cerrar lo que
   un director sí, que es justo lo que hay que entender antes de la fase 3. */
.org-cab{ display:flex; gap:.45rem; margin:.5rem 0 .35rem 0; }
.org-cab div{
  flex:1 1 0; text-align:center; font-size:.7rem; font-weight:700;
  letter-spacing:.09em; text-transform:uppercase; color:var(--tinta-3);
  padding:.3rem 0; border-bottom:2px solid var(--linea);
}
.org-nivel{
  font-size:.68rem; font-weight:700; letter-spacing:.09em; text-transform:uppercase;
  color:var(--tinta-3); margin:.55rem 0 .1rem 0;
}
.org-pie{ font-size:.76rem; color:var(--tinta-3); line-height:1.5;
          margin-top:.5rem; }
.org-tu{
  display:flex; align-items:center; gap:.6rem; flex-wrap:wrap;
  background:var(--acento-suave); border:1px solid var(--acento-borde);
  border-radius:var(--radio); padding:.6rem .85rem; margin:.6rem 0 .2rem 0;
}
.org-tu .t-e{ font-size:.7rem; font-weight:700; letter-spacing:.08em;
              text-transform:uppercase; color:var(--acento-fuerte); }
.org-tu .t-r{ font-size:1rem; font-weight:650; color:var(--tinta); }
.org-tu .t-a{ font-size:.8rem; color:var(--tinta-2); }

/* --- Cadena de custodia (los dos escalones) ------------------------------ */
.cadena-pasos{ display:flex; gap:.5rem; flex-wrap:wrap; margin:.5rem 0 .8rem 0; }
.cadena-pasos .cp{
  flex:1 1 220px; background:#fff; border:1px solid var(--borde);
  border-left:3px solid var(--nulo-marca); border-radius:0 var(--radio) var(--radio) 0;
  padding:.6rem .8rem;
}
.cadena-pasos .cp--hecho{ border-left-color:var(--bien-marca); }
.cadena-pasos .cp--espera{ border-left-color:var(--espera-marca);
                           background:var(--espera-fondo); }
.cadena-pasos .cp-e{ font-size:.68rem; font-weight:700; letter-spacing:.09em;
                     text-transform:uppercase; color:var(--tinta-3); }
.cadena-pasos .cp-q{ font-size:.95rem; font-weight:650; margin-top:.12rem;
                     color:var(--tinta); }
.cadena-pasos .cp-p{ font-size:.79rem; color:var(--tinta-2); margin-top:.2rem;
                     line-height:1.45; }

/* Las dos lecturas de un mismo campo, enfrentadas */
.lecturas{ display:flex; gap:.7rem; flex-wrap:wrap; margin:.3rem 0 .6rem 0; }
.lectura{
  flex:1 1 260px; background:#fff; border:1px solid var(--borde);
  border-left:3px solid var(--espera-marca); border-radius:0 var(--radio) var(--radio) 0;
  padding:.65rem .8rem;
}
.lectura .l-a{ font-size:.72rem; font-weight:700; letter-spacing:.06em;
               text-transform:uppercase; color:var(--tinta-3); }
.lectura .l-m{ font-size:.95rem; font-weight:650; margin:.15rem 0 .25rem 0; }
.lectura .l-p{ font-size:.81rem; color:var(--tinta-2); line-height:1.5; }

/* --- La consola ---------------------------------------------------------- */
/* La barra de arriba existe para una sola cosa: que se vea que el sistema NO
   está esperando a que alguien pulse algo. Lleva rato funcionando y quien abre
   la pantalla llega a lo que ya ha ocurrido. */
.consola-barra{
  display:flex; align-items:center; gap:1rem; flex-wrap:wrap;
  background:#fff; border:1px solid var(--borde); border-radius:var(--radio);
  padding:.6rem .95rem; margin:0 0 .8rem 0;
}
.consola-barra .c-marca{ font-weight:680; letter-spacing:-.01em;
                         color:var(--tinta); font-size:.98rem; }
.consola-barra .c-sep{ flex:1 1 auto; }
.vivo{ display:inline-flex; align-items:center; gap:.45rem; font-size:.8rem;
       color:var(--bien); font-weight:600; }
.vivo .punto{
  width:8px; height:8px; border-radius:50%; background:var(--bien-marca);
  box-shadow:0 0 0 0 rgba(0,99,0,.5); animation:latido 2s infinite;
}
@keyframes latido{
  0%{ box-shadow:0 0 0 0 rgba(0,99,0,.45); }
  70%{ box-shadow:0 0 0 7px rgba(0,99,0,0); }
  100%{ box-shadow:0 0 0 0 rgba(0,99,0,0); }
}
@media (prefers-reduced-motion: reduce){ .vivo .punto{ animation:none; } }
.consola-barra .c-op{ font-size:.82rem; color:var(--tinta-2); }
.consola-barra .c-op b{ color:var(--tinta); }

/* Una alarma en la cola */
.alarma{
  background:#fff; border:1px solid var(--borde);
  border-left:4px solid var(--mal-marca); border-radius:0 var(--radio) var(--radio) 0;
  padding:.75rem .95rem; margin-bottom:.5rem;
}
.alarma .al-c{ display:flex; align-items:baseline; gap:.6rem; flex-wrap:wrap; }
.alarma .al-p{ font-size:.72rem; font-weight:700; letter-spacing:.09em;
               text-transform:uppercase; color:var(--mal); }
.alarma .al-r{ font-size:.78rem; color:var(--tinta-3); }
.alarma .al-t{ font-size:1.02rem; font-weight:650; color:var(--tinta);
               margin:.15rem 0 .1rem 0; }
.alarma .al-d{ font-size:.85rem; color:var(--tinta-2); line-height:1.5; }
/* «A revisar» NO es «incongruencia», y en la cola no puede salir del mismo rojo.
   Una diferencia que el módulo de auditoría marca como posible redondeo y una
   cantidad diez veces mayor pintadas igual le dicen al que mira que las dos son
   lo mismo, y todo el recorrido de mañana consiste en que no lo son. */
.alarma--revisar{ border-left-color:var(--espera-marca); }
.alarma--revisar .al-p{ color:var(--espera); }
/* Un aviso que NO es un problema: ya se toleró antes, o es la forma normal de
   trabajar de la planta. Sale en la cola —alguien tiene que verlo— pero en
   verde, para que se vea de un vistazo que no es una incongruencia. */
.alarma.alarma--suave{ border-left-color:var(--bien-marca);
                       background:linear-gradient(90deg,var(--bien-fondo),#fff 55%); }
.alarma--suave .al-p{ color:var(--bien); }

/* Quién eres y qué puedes hacer con esta alarma */
.ctx{
  display:flex; gap:.6rem; flex-wrap:wrap; margin:.3rem 0 .8rem 0;
}
.ctx > div{
  flex:1 1 190px; background:var(--plano); border-radius:var(--radio);
  padding:.6rem .8rem;
}
.ctx .x-e{ font-size:.66rem; font-weight:700; letter-spacing:.1em;
           text-transform:uppercase; color:var(--tinta-3); }
.ctx .x-v{ font-size:.95rem; font-weight:650; color:var(--tinta);
           margin-top:.1rem; line-height:1.3; }
.ctx .x-n{ font-size:.76rem; color:var(--tinta-3); margin-top:.15rem;
           line-height:1.4; }
.ctx .x--puede{ background:var(--bien-fondo); }
.ctx .x--puede .x-v{ color:var(--bien); }
.ctx .x--no{ background:var(--espera-fondo); }
.ctx .x--no .x-v{ color:var(--espera); }

/* El precedente */
.precedente{
  background:linear-gradient(180deg,var(--acento-suave),#fff 70%);
  border:1px solid var(--acento-borde); border-left:4px solid var(--acento);
  border-radius:0 var(--radio) var(--radio) 0; padding:.8rem 1rem;
  margin:.3rem 0 .8rem 0;
}
.precedente .pr-e{ font-size:.68rem; font-weight:700; letter-spacing:.1em;
                   text-transform:uppercase; color:var(--acento-fuerte); }
.precedente .pr-t{ font-size:1.02rem; font-weight:650; color:var(--tinta);
                   margin:.12rem 0 .2rem 0; }
.precedente .pr-d{ font-size:.85rem; color:var(--tinta-2); line-height:1.55; }

/* «Este error ya ha salido N veces». Violeta, que no usa ninguna otra pieza de
   la consola: una alarma repetida no puede confundirse con una nueva (rojo), con
   una a revisar (azul) ni con una herramienta (ámbar, verde). */
.repetido{
  background:#f5f3ff; border:1px solid #ddd6fe; border-left:6px solid #6d28d9;
  border-radius:0 var(--radio) var(--radio) 0; padding:.9rem 1.1rem;
  margin:.4rem 0 1rem 0;
}
.repetido .rp-e{ font-size:.7rem; font-weight:700; letter-spacing:.1em;
                 text-transform:uppercase; color:#6d28d9; }
.repetido .rp-t{ font-size:1.25rem; font-weight:700; color:#2e1065;
                 margin:.15rem 0 .5rem 0; }
.repetido .rp-v{ background:#fff; border:1px solid #ede9fe; border-radius:.4rem;
                 padding:.55rem .75rem; margin-top:.45rem; font-size:.88rem;
                 color:var(--tinta-2); line-height:1.55; }
.repetido .rp-v b{ color:var(--tinta); }
.repetido .rp-n{ display:inline-block; min-width:1.4rem; font-weight:700;
                 color:#6d28d9; }
.repetido .rp-p{ font-size:.82rem; color:var(--tinta-3); margin-top:.55rem; }
.alarma .al-rep{ display:inline-block; font-size:.72rem; font-weight:700;
                 color:#fff; background:#6d28d9; border-radius:1rem;
                 padding:.05rem .55rem; letter-spacing:.02em; }
.alarma.alarma--repetida{ border-left-color:#6d28d9; border-left-width:6px;
                          background:#faf8ff; }

/* La memoria */
.memoria{ background:#fff; border:1px solid var(--borde);
          border-radius:var(--radio); overflow:hidden; }
.mem-fila{ display:flex; gap:.7rem; align-items:baseline; padding:.45rem .8rem;
           border-bottom:1px solid var(--linea); font-size:.84rem; }
.mem-fila:last-child{ border-bottom:none; }
.mem-fila .m-p{ font-weight:650; color:var(--tinta); flex:none;
                font-variant-numeric:tabular-nums; }
.mem-fila .m-q{ color:var(--tinta-2); flex:1 1 auto; }
.mem-fila .m-w{ color:var(--tinta-3); font-size:.76rem; flex:none; }

/* --- Recepción: los documentos entrando ---------------------------------- */
/* Cada documento aparece con su tipo y lo que se ha leído de él. La fila que
   dispara una alarma se marca en rojo: lo que hay que ver es el momento exacto
   en que el sistema se da cuenta, no el resultado ya cocinado. */
.recibo{
  background:#fff; border:1px solid var(--borde); border-radius:var(--radio);
  overflow:hidden; margin:.3rem 0 .8rem 0;
}
.recibo-cab{
  display:flex; align-items:baseline; gap:.7rem; background:var(--plano);
  padding:.5rem .8rem; border-bottom:1px solid var(--linea);
}
.recibo-cab .r-t{ font-size:.74rem; font-weight:700; letter-spacing:.08em;
                  text-transform:uppercase; color:var(--tinta-3); }
.recibo-cab .r-n{ font-size:.78rem; color:var(--tinta-3); margin-left:auto; }
.recibo-fila{
  display:flex; align-items:center; gap:.7rem; padding:.45rem .8rem;
  border-bottom:1px solid var(--linea); font-size:.85rem;
}
.recibo-fila:last-child{ border-bottom:none; }
.recibo-fila .f-i{ width:1.2rem; text-align:center; flex:none; }
.recibo-fila .f-n{ flex:1 1 auto; min-width:0; color:var(--tinta);
                   overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.recibo-fila .f-c{ font-size:.78rem; color:var(--tinta-3); flex:none;
                   font-variant-numeric:tabular-nums; }
.recibo-fila .f-e{ font-size:.72rem; font-weight:700; letter-spacing:.05em;
                   text-transform:uppercase; flex:none; }
.recibo-fila .f--ok .f-e, .recibo-fila.f--ok .f-e{ color:var(--bien); }
.recibo-fila.f--mal{ background:var(--mal-fondo); }
.recibo-fila.f--mal .f-e{ color:var(--mal); }
.recibo-fila.f--espera .f-e{ color:var(--espera); }

/* --- Cotejo: lo que se ha leído de cada lado ----------------------------- */
/* Cuando NO hay incongruencia hay que enseñar igual lo leído. Un «todo
   correcto» sin decir qué se ha mirado no vale nada: lo que tranquiliza no es
   el veredicto, es ver los cuatro campos comparados. */
.cotejo{ width:100%; border-collapse:collapse; background:#fff;
         border:1px solid var(--borde); border-radius:var(--radio);
         overflow:hidden; font-size:.86rem; }
.cotejo th{
  text-align:left; font-size:.66rem; font-weight:700; letter-spacing:.09em;
  text-transform:uppercase; color:var(--tinta-3); background:var(--plano);
  padding:.45rem .8rem; border-bottom:1px solid var(--linea);
}
.cotejo td{ padding:.45rem .8rem; border-bottom:1px solid var(--linea);
            color:var(--tinta); }
.cotejo tr:last-child td{ border-bottom:none; }
.cotejo .c-ok{ color:var(--bien); font-weight:700; width:2.2rem;
               text-align:center; }
.cotejo .c-no{ color:var(--mal); font-weight:700; width:2.2rem;
               text-align:center; }
.cotejo .c-nota{ color:var(--tinta-3); font-size:.78rem; }
.cotejo tr.f--no td{ background:var(--mal-fondo); }

/* --- Auditando: los pasos que va dando ----------------------------------- */
.audit{ background:#fff; border:1px solid var(--borde);
        border-radius:var(--radio); padding:.85rem 1rem; margin:.3rem 0 .8rem 0; }
.audit .a-t{ font-size:.95rem; font-weight:680; color:var(--tinta);
             margin-bottom:.5rem; display:flex; align-items:center; gap:.5rem; }
.audit .a-p{ display:flex; align-items:center; gap:.6rem; font-size:.86rem;
             color:var(--tinta-2); padding:.18rem 0; }
.audit .a-p .g{ width:1.1rem; text-align:center; flex:none; }
.audit .a-p.p--hecho{ color:var(--tinta); }
.audit .a-p.p--hecho .g{ color:var(--bien); }
.audit .a-p.p--curso .g{ color:var(--acento); }
.audit .a-p.p--espera{ color:var(--tinta-3); }
.audit .a-d{ font-size:.78rem; color:var(--tinta-3); margin-left:1.7rem; }

/* --- Los tres cuadros del panel ------------------------------------------ */
/*
   Los colores de este panel son IDENTIDAD, no veredicto.
   ------------------------------------------------------
   En el resto de la aplicación el color afirma algo —verde pasa, rojo no pasa,
   azul pendiente— y por eso aquí hacen falta tres tonos que NO sean ninguno de
   ésos y que no se usen nunca como fondo de la tarjeta: sólo banda superior,
   icono y nombre del módulo. Así cada herramienta se reconoce a distancia sin
   que el verde de similitud parezca decir «este análisis ha salido bien».

   Lo que sí es un estado —«le corresponde», «pendiente de conectar»— sigue
   viajando en la etiqueta de texto de arriba, que es lo que se lee en gris o en
   negro y no depende de distinguir colores.
*/
:root{
  /* Los tres pasan 4.5:1 sobre blanco y sobre su propio fondo, porque no sólo
     pintan la banda: también escriben el rótulo del botón. El ámbar 600
     (#d97706) y el esmeralda 600 (#059669) se quedaban en 3.2:1 y 3.8:1 —
     suficiente para una línea de color, no para una palabra proyectada. */
  --mod-auditoria:#2563eb;   /* Blue 600    · 5.2:1 sobre blanco */
  --mod-diligencia:#b45309;  /* Amber 700   · 5.0:1 */
  --mod-similitud:#047857;   /* Emerald 700 · 5.5:1, y distinto del --bien
                                del veredicto (#006300) para que no se lea
                                como «este análisis ha salido bien» */
}
.cuadros{ display:flex; gap:.7rem; flex-wrap:wrap; margin:.4rem 0 .6rem 0; }
.cuadro{
  flex:1 1 280px; background:#fff; border:1px solid var(--borde);
  border-top:4px solid var(--mod, var(--nulo-marca));
  border-radius:var(--radio) var(--radio) 0 0;
  padding:1rem 1.1rem .9rem 1.1rem; display:flex; flex-direction:column;
  height:100%; transition:box-shadow .15s ease, transform .15s ease;
}
.cuadro--activo{ box-shadow:0 4px 16px rgba(15,23,42,.09); }
.cuadro .q-ico{ display:flex; align-items:center; gap:.5rem;
                color:var(--mod, var(--tinta-3)); margin-bottom:.45rem; }
.cuadro .q-ico svg{ width:22px; height:22px; flex:0 0 22px; }
.cuadro .q-e{ font-size:.64rem; font-weight:750; letter-spacing:.11em;
              text-transform:uppercase; color:var(--tinta-3); }
.cuadro--activo .q-e{ color:var(--mod); }
.cuadro .q-n{ font-size:1.12rem; font-weight:700; color:var(--tinta);
              margin:.1rem 0 .05rem 0; line-height:1.22;
              letter-spacing:-.01em; }
.cuadro .q-m{ font-size:.76rem; color:var(--tinta-3); }
.cuadro .q-d{ font-size:.85rem; color:var(--tinta-2); line-height:1.5;
              margin-top:.55rem; }
.cuadro .q-c{ margin-top:.7rem; border-top:1px solid var(--linea);
              padding-top:.6rem; }
.cuadro .q-c .l{ display:flex; justify-content:space-between; gap:.6rem;
                 font-size:.85rem; padding:.16rem 0; }
.cuadro .q-c .l b{ color:var(--tinta); font-variant-numeric:tabular-nums; }
.cuadro .q-c .l .mal{ color:var(--mal); font-weight:700; }
.cuadro .q-v{ font-size:.78rem; color:var(--tinta-3); margin-top:.55rem; }
/* Empuja el veredicto al pie para que las tres tarjetas terminen a la vez. */
.cuadro .q-v:last-child{ margin-top:auto; padding-top:.55rem; }

/* --- La tarjeta ENTERA es el botón --------------------------------------- */
/*
   Streamlit no deja convertir un `div` en botón, así que la tarjeta y el botón
   van en la misma columna y se cosen con CSS: el botón hereda el borde, pierde
   la esquina de arriba y se pega a la tarjeta (margen negativo de 1px). El
   `:hover` cuelga de la COLUMNA —no del botón— para que al pasar por encima
   reaccionen los dos a la vez y se lea como una sola pieza pulsable.
*/
/* Las tres a la misma altura, o el panel se lee como tres cosas distintas.
   Hay que estirar toda la cadena de contenedores que Streamlit mete entre la
   columna y el `div` de la tarjeta; con que uno se quede a su altura natural,
   los botones dejan de alinearse. */
[data-testid="stColumn"]:has(.cuadro) > [data-testid="stVerticalBlock"]{
  height:100%; gap:0;
}
[data-testid="stColumn"]:has(.cuadro)
  [data-testid="stElementContainer"]:has(.cuadro),
[data-testid="stColumn"]:has(.cuadro) [data-testid="stMarkdown"]:has(.cuadro),
[data-testid="stColumn"]:has(.cuadro)
  [data-testid="stMarkdown"]:has(.cuadro) > div,
[data-testid="stColumn"]:has(.cuadro)
  [data-testid="stMarkdownContainer"]:has(.cuadro){
  display:flex; flex-direction:column; flex:1 1 auto; width:100%;
}
[data-testid="stColumn"]:has(.cuadro) .stButton > button{
  border-top-left-radius:0; border-top-right-radius:0;
  border-top:0; margin-top:-1px; box-shadow:none;
  font-weight:660; padding-top:.6rem; padding-bottom:.6rem;
}
/* Cada botón lleva el color de SU herramienta, que es lo que remata la pieza:
   la banda de arriba, el icono y la puerta de abajo dicen lo mismo. El color
   viaja por una clase de la tarjeta y se recoge con `:has()`, porque una
   variable CSS no sube de la tarjeta a la columna. */
[data-testid="stColumn"]:has(.mod-diligencia) .stButton > button{
  color:var(--mod-diligencia); border-color:#f2c98d;
  background:#fffbeb;
}
[data-testid="stColumn"]:has(.mod-diligencia) .stButton > button:hover{
  background:#fef3c7; border-color:var(--mod-diligencia); }
[data-testid="stColumn"]:has(.mod-similitud) .stButton > button{
  color:var(--mod-similitud); border-color:#96dfc0;
  background:#ecfdf5;
}
[data-testid="stColumn"]:has(.mod-similitud) .stButton > button:hover{
  background:#d1fae5; border-color:var(--mod-similitud); }
[data-testid="stColumn"]:has(.cuadro):hover .cuadro{
  transform:translateY(-2px);
  box-shadow:0 10px 24px rgba(15,23,42,.12);
}
[data-testid="stColumn"]:has(.cuadro):hover .stButton > button{
  transform:translateY(-2px);
}
[data-testid="stColumn"]:has(.cuadro) .stButton{ margin-top:0; }

/* --- Naturaleza: qué capa resuelve cada pantalla ------------------------- */
/* Del customer journey de Fabián. No es decoración: es una afirmación sobre el
   sistema, y por eso las etiquetas se leen distinto según sea algo que actúa
   hoy, algo disponible pero apagado, o algo previsto y no hecho. */
.nat{ display:flex; gap:.4rem; flex-wrap:wrap; align-items:center;
      margin:.15rem 0 .6rem 0; }
.nat .n-e{
  display:inline-flex; align-items:center; gap:.35rem; border-radius:999px;
  padding:.1rem .55rem; font-size:.68rem; font-weight:700; letter-spacing:.06em;
  text-transform:uppercase; border:1px solid;
}
.nat .n--ia{ color:#6b21a8; border-color:#e9d5ff; background:#faf5ff; }
.nat .n--det{ color:var(--acento-fuerte); border-color:var(--acento-borde);
              background:var(--acento-suave); }
.nat .n--hum{ color:#92400e; border-color:#fde3c0; background:#fff7ed; }
/* Lo que no corre hoy se ve que no corre: discontinuo y sin fondo. */
.nat .n--off{ background:transparent; border-style:dashed; opacity:.75; }
.nat-pie{ font-size:.76rem; color:var(--tinta-3); line-height:1.5;
          margin:-.3rem 0 .8rem 0; }

/* --- Ficha de sesión ----------------------------------------------------- */
.sesion{
  background:linear-gradient(180deg,#fff,var(--plano));
  border:1px solid var(--borde); border-radius:var(--radio);
  padding:1.1rem 1.3rem; margin:.3rem 0 1rem 0;
}
.sesion .s-n{ font-size:1.45rem; font-weight:680; letter-spacing:-.02em;
              color:var(--tinta); line-height:1.2; }
.sesion .s-r{ font-size:.9rem; color:var(--tinta-2); margin-top:.15rem; }
.sesion-campos{ display:flex; gap:1.6rem; flex-wrap:wrap; margin-top:.9rem; }
.sesion-campos > div{ min-width:120px; }
.sesion-campos .s-e{ font-size:.66rem; font-weight:700; letter-spacing:.1em;
                     text-transform:uppercase; color:var(--tinta-3); }
.sesion-campos .s-v{ font-size:.92rem; font-weight:650; color:var(--tinta);
                     margin-top:.1rem; }

/* Un enlace que se abre fuera, con aspecto de botón secundario. No es un botón
   de Streamlit a propósito: tiene que ser un `<a target="_blank">` de verdad
   para que el navegador abra pestaña y la consola no se recargue. */
.boton-enlace{
  display:inline-block; text-decoration:none !important;
  background:#fff; border:1px solid var(--acento-borde);
  color:var(--acento) !important; font-weight:640; font-size:.9rem;
  padding:.5rem 1rem; border-radius:var(--radio); margin:.2rem 0 .1rem 0;
}
.boton-enlace:hover{ background:var(--acento-suave);
                     border-color:var(--acento); }

/* --- Puesto de trabajo: quién eres, qué haces, qué te deja hacer --------- */
.puesto{
  background:linear-gradient(180deg,#fff,var(--plano));
  border:1px solid var(--borde); border-radius:var(--radio);
  padding:1.2rem 1.35rem; margin:.3rem 0 .9rem 0;
}
.puesto .p-cab{ display:flex; align-items:baseline; gap:.7rem; flex-wrap:wrap; }
.puesto .p-nom{ font-size:1.5rem; font-weight:700; letter-spacing:-.02em;
                color:var(--tinta); line-height:1.15; }
.puesto .p-rol{ font-size:.95rem; font-weight:650; color:var(--acento); }
.puesto .p-meta{ font-size:.85rem; color:var(--tinta-3); margin-top:.25rem; }
.puesto .p-com{ font-size:.95rem; color:var(--tinta-2); line-height:1.55;
                margin-top:.85rem; padding-top:.85rem;
                border-top:1px solid var(--linea); }
.puesto .p-com b{ color:var(--tinta); }
.puesto .p-manda{ font-size:.82rem; color:var(--tinta-3); line-height:1.5;
                  margin-top:.5rem; font-style:italic; }

.permisos{ display:flex; gap:.6rem; flex-wrap:wrap; margin:.2rem 0 .9rem 0; }
.permisos > div{
  flex:1 1 260px; background:#fff; border:1px solid var(--borde);
  border-radius:var(--radio); padding:.85rem .95rem;
}
.permisos .pm-t{ font-size:.68rem; font-weight:700; letter-spacing:.09em;
                 text-transform:uppercase; margin-bottom:.5rem; }
.permisos .pm-l{ font-size:.87rem; line-height:1.5; color:var(--tinta-2);
                 padding-left:1.15rem; text-indent:-1.15rem; margin:.3rem 0; }
.permisos .pm-g{ font-weight:700; margin-right:.4rem; }
.permisos .pm-vacia{ font-size:.85rem; color:var(--tinta-3); font-style:italic; }
.pm--si{ border-color:var(--bien-borde); background:var(--bien-fondo); }
.pm--si .pm-t, .pm--si .pm-g{ color:var(--bien); }
.pm--no{ border-color:var(--mal-borde); background:var(--mal-fondo); }
.pm--no .pm-t, .pm--no .pm-g{ color:var(--mal); }
/* Lo que no consta NO es un no: azul de espera, nunca el rojo de al lado. */
.pm--nc{ border-color:var(--espera-borde); background:var(--espera-fondo); }
.pm--nc .pm-t, .pm--nc .pm-g{ color:var(--espera); }

/* --- Organigrama de Pablo, con la piel de la aplicación ------------------ */
/* Su lámina original vivía fuera, en otra pestaña y con otra tipografía, y se
   leía como documentación adjunta. La estructura es la suya —dos puestos de
   nivel 1, el CEO sobre las tres áreas, y cada área con su director y su mando
   operativo— y lo único que se añade es dónde está quien mira. */
.organigrama{ margin:.4rem 0 .6rem 0; }
.og-fila{ display:flex; gap:.7rem; flex-wrap:wrap; align-items:stretch; }
.og-fila > .og-t{ flex:1 1 260px; }
/* Rejilla y no columna suelta: con `1fr` en la fila del director, las tres
   tarjetas de nivel 2 crecen hasta la misma altura y las flechas de «manda
   directamente sobre» quedan a la misma línea en las tres áreas. En columnas
   independientes cada una terminaba donde le tocaba y el dibujo parecía
   descuadrado. */
.og-col{ flex:1 1 280px; display:grid; grid-template-rows:auto 1fr auto auto;
         gap:.4rem; border:1px solid var(--linea); border-radius:var(--radio);
         padding:.6rem; background:var(--plano); }
.og-col--propia{ border-color:var(--acento-borde); background:var(--acento-suave); }
.og-area{ font-size:.66rem; font-weight:750; letter-spacing:.1em;
          text-transform:uppercase; color:var(--tinta-3);
          text-align:center; padding:.25rem 0 .1rem 0; }
.og-col--propia .og-area{ color:var(--acento); }
.og-t{ background:#fff; border:1px solid var(--borde); border-radius:var(--radio);
       padding:.7rem .85rem; }
.og-t--propio{ border-color:var(--acento); box-shadow:0 0 0 2px var(--acento-suave); }
.og-c{ display:flex; justify-content:space-between; align-items:baseline;
       gap:.5rem; }
.og-r{ font-size:.97rem; font-weight:680; color:var(--tinta); line-height:1.2; }
.og-n{ font-size:.66rem; font-weight:700; letter-spacing:.08em;
       color:var(--tinta-3); white-space:nowrap; }
.og-a{ font-size:.79rem; color:var(--acento); font-weight:640; margin-top:.15rem; }
.og-m{ font-size:.8rem; color:var(--tinta-2); line-height:1.45; margin-top:.3rem; }
.og-tu{ display:inline-block; margin-top:.45rem; font-size:.62rem;
        font-weight:750; letter-spacing:.1em; color:#fff;
        background:var(--acento); border-radius:999px; padding:.15rem .5rem; }
.og-p{ font-size:.74rem; color:var(--tinta-3); margin-top:.4rem;
       padding-top:.35rem; border-top:1px solid var(--linea); }
.og-p--si{ color:var(--bien); font-weight:640; }
.og-p--no{ color:var(--nulo); }
.og-banda{ font-size:.72rem; font-weight:700; letter-spacing:.06em;
           text-transform:uppercase; color:var(--tinta-3); text-align:center;
           background:var(--plano); border:1px solid var(--linea);
           border-radius:var(--radio); padding:.4rem; margin:.55rem 0; }
.og-flecha{ font-size:.64rem; font-weight:700; letter-spacing:.09em;
            text-transform:uppercase; color:var(--tinta-3); text-align:center;
            padding:.1rem 0; }

/* --- Expediente: el documento que manda --------------------------------- */
/* De todo lo que hay en esta pantalla, lo primero que alguien necesita saber
   es CUÁL de los documentos vale. Una fecha sin saber de qué documento sale no
   se puede interpretar, y con dos versiones del mismo contrato encima de la
   mesa ésa es la pregunta que va antes que ninguna.
   Así que el activo no es una línea más de una lista: es una ficha, con el
   nombre grande y las fechas en columnas rotuladas, en el color de la
   herramienta que lo dice. Los superados van debajo, en gris y tachados de
   jerarquía, para que la comparación se vea sin leer. */
.exp{ display:flex; flex-direction:column; gap:.45rem; margin:.2rem 0 .9rem 0; }
.exp-act{
  --exp-mod:var(--mod-diligencia);
  position:relative; background:#fff;
  border:1px solid var(--borde); border-left:5px solid var(--exp-mod);
  border-radius:var(--radio); padding:1rem 1.15rem 1.05rem 1.15rem;
  box-shadow:0 1px 2px rgba(15,23,42,.06), 0 4px 14px rgba(15,23,42,.05);
}
.exp-act .e-tag{
  display:inline-flex; align-items:center; gap:.4rem;
  font-size:.66rem; font-weight:800; letter-spacing:.11em;
  text-transform:uppercase; color:var(--exp-mod); margin-bottom:.5rem;
}
.exp-act .e-tag::before{
  content:""; width:.42rem; height:.42rem; border-radius:50%;
  background:var(--exp-mod);
}
.exp-act .e-n{
  font-size:1.32rem; line-height:1.25; font-weight:750; color:var(--tinta);
  word-break:break-word; margin-bottom:.8rem;
}
.exp-act .e-campos{
  display:flex; flex-wrap:wrap; gap:.4rem 2.4rem;
  border-top:1px solid var(--linea); padding-top:.7rem;
}
.exp-act .e-c{ display:flex; flex-direction:column; gap:.12rem; }
.exp-act .e-k{
  font-size:.64rem; font-weight:750; letter-spacing:.09em;
  text-transform:uppercase; color:var(--tinta-3);
}
.exp-act .e-v{
  font-size:1.02rem; font-weight:650; color:var(--tinta);
  font-variant-numeric:tabular-nums;
}
.exp-act .e-v.e-destaca{ color:var(--exp-mod); }
/* Los superados: mismo sitio, media voz. No se esconden —hacen falta para
   entender por qué el de arriba manda— pero no compiten con él. */
.exp-sup{
  display:flex; flex-wrap:wrap; align-items:baseline; gap:.3rem .9rem;
  background:var(--plano); border:1px solid var(--linea);
  border-left:3px solid var(--nulo-marca); border-radius:var(--radio);
  padding:.55rem .85rem; color:var(--tinta-3);
}
.exp-sup .s-n{ font-size:.92rem; font-weight:650; color:var(--tinta-2); }
.exp-sup .s-f{ font-size:.84rem; font-variant-numeric:tabular-nums; }
.exp-sup .s-e{
  font-size:.66rem; font-weight:750; letter-spacing:.08em;
  text-transform:uppercase; color:var(--nulo);
  background:#fff; border:1px solid var(--linea);
  border-radius:999px; padding:.1rem .5rem;
}

/* --- Historial de resueltas ---------------------------------------------- */
/* La marca distingue CRITERIO de EXCEPCIÓN, y no por color solamente: lleva la
   palabra. Son las dos cosas que este cierre tiene que dejar claras y no se
   pueden confiar a un matiz de tono. */
.hlista{ display:flex; flex-direction:column; gap:.5rem; margin:.3rem 0 .8rem 0; }
.hres{
  --hres-mod:var(--nulo-marca);
  background:#fff; border:1px solid var(--hres-mod);
  border-left:3px solid var(--hres-mod); border-radius:var(--radio);
  padding:.7rem .9rem;
}
.hres--crit{ background:var(--bien-fondo); }
.hres--prop{ background:var(--espera-fondo); }
/* La herramienta que produjo la acción, en el propio contorno y además
   escrita: el color la reconoce de un vistazo, la palabra la deja constar en
   el expediente aunque se imprima en blanco y negro. */
.hres .hr-h{ font-size:.62rem; font-weight:750; letter-spacing:.09em;
             color:var(--hres-mod); text-transform:uppercase; }
.hres--prop .hr-m{ color:var(--espera); }
.hres .hr-v{ color:var(--tinta-3); font-weight:400; font-size:.88em; }
.hres .hr-c{ display:flex; justify-content:space-between; align-items:baseline;
             gap:.6rem; }
.hres .hr-p{ font-size:.76rem; font-weight:700; color:var(--tinta-3);
             letter-spacing:.02em; }
.hres .hr-m{ font-size:.62rem; font-weight:750; letter-spacing:.1em;
             color:var(--nulo); }
.hres--crit .hr-m{ color:var(--bien); }
.hres .hr-t{ font-size:.95rem; color:var(--tinta); margin-top:.2rem; }
.hres .hr-t b{ font-variant-numeric:tabular-nums; }
.hres .hr-f{ font-size:.78rem; color:var(--tinta-2); margin-top:.3rem; }
.hres .hr-j{ font-size:.79rem; color:var(--tinta-3); margin-top:.25rem;
             font-style:italic; line-height:1.45; }
.memoria .m-d{ color:var(--tinta-3); font-weight:400; font-size:.85em; }

/* --- Evidencia: las dos afirmaciones con su cita ------------------------- */
.evi{ display:flex; gap:.6rem; flex-wrap:wrap; margin:.4rem 0 .5rem 0; }
.evi > div{
  flex:1 1 260px; background:#fff; border:1px solid var(--borde);
  border-top:3px solid var(--nulo-marca); border-radius:var(--radio);
  padding:.75rem .9rem;
}
.evi .ev--cli{ border-top-color:var(--acento); }
.evi .ev--ord{ border-top-color:var(--mal-marca); }
.evi .e-q{ font-size:.66rem; font-weight:700; letter-spacing:.1em;
           text-transform:uppercase; color:var(--tinta-3); }
.evi .e-v{ font-size:1.5rem; font-weight:680; letter-spacing:-.02em;
           color:var(--tinta); line-height:1.25; }
.evi .ev--ord .e-v{ color:var(--mal); }
.evi .e-d{ font-size:.75rem; color:var(--tinta-3); margin:.1rem 0 .4rem 0;
           overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.cita{
  font-family:ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size:.75rem; line-height:1.55; color:var(--tinta-2);
  background:var(--plano); border-left:2px solid var(--linea);
  border-radius:0 6px 6px 0; padding:.4rem .55rem; margin-top:.2rem;
  overflow-x:auto; white-space:nowrap;
}
.cita b{ color:var(--tinta); background:#fde68a; padding:0 .12rem;
         border-radius:2px; }
.cita-pie{ font-size:.7rem; color:var(--tinta-3); margin-top:.2rem; }

/* --- Registro de criterio ------------------------------------------------ */
.criterio{ display:flex; gap:.7rem; flex-wrap:wrap; margin:.4rem 0 .6rem 0; }
.criterio > div{
  flex:1 1 280px; background:#fff; border:1px solid var(--borde);
  border-radius:var(--radio); padding:.8rem .95rem;
}
.criterio .c-t{ font-size:.9rem; font-weight:680; color:var(--tinta);
                margin-bottom:.4rem; }
.criterio dl{ margin:0; }
.criterio dt{ font-size:.66rem; font-weight:700; letter-spacing:.09em;
              text-transform:uppercase; color:var(--tinta-3); margin-top:.45rem; }
.criterio dd{ margin:.05rem 0 0 0; font-size:.85rem; color:var(--tinta);
              line-height:1.45; }

/* --- El recorrido de la demo -------------------------------------------- */
.pasos{ display:flex; gap:.35rem; margin:.2rem 0 1.4rem 0; flex-wrap:wrap; }
.pasos .p{
  flex:1 1 120px; padding:.45rem .6rem .5rem .6rem; border-radius:var(--radio);
  background:var(--plano); border:1px solid transparent;
}
.pasos .p--hecho{ background:var(--bien-fondo); }
.pasos .p--aqui{ background:#fff; border-color:var(--acento);
                 box-shadow:0 2px 10px rgba(37,99,235,.14); }
.pasos .p-n{ font-size:.66rem; font-weight:700; letter-spacing:.1em;
             text-transform:uppercase; color:var(--tinta-3); }
.pasos .p--aqui .p-n{ color:var(--acento-fuerte); }
.pasos .p-t{ font-size:.82rem; font-weight:650; color:var(--tinta);
             line-height:1.25; margin-top:.1rem; }
.pasos .p--hecho .p-t{ color:var(--bien); }

/* Bandeja: cada documento leído */
.doc-linea{
  display:flex; align-items:center; gap:.7rem; padding:.42rem .7rem;
  border-bottom:1px solid var(--linea); font-size:.86rem;
}
.doc-linea:last-child{ border-bottom:none; }
.doc-linea .d-i{ font-size:.9rem; width:1.2rem; text-align:center; flex:none; }
.doc-linea .d-n{ flex:1 1 auto; color:var(--tinta); min-width:0;
                 overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.doc-linea .d-t{ color:var(--tinta-3); font-size:.78rem; flex:none; }
.bandeja{ background:#fff; border:1px solid var(--borde);
          border-radius:var(--radio); overflow:hidden; margin:.3rem 0 .8rem 0; }
.bandeja-cab{ background:var(--plano); padding:.45rem .7rem; font-size:.72rem;
              font-weight:700; letter-spacing:.08em; text-transform:uppercase;
              color:var(--tinta-3); border-bottom:1px solid var(--linea); }

/* El aviso */
.aviso{
  border:1px solid var(--mal-borde); border-left:5px solid var(--mal-marca);
  background:linear-gradient(180deg,var(--mal-fondo),#fff 65%);
  border-radius:0 var(--radio) var(--radio) 0; padding:1.1rem 1.3rem;
  margin:.4rem 0 1rem 0;
}
.aviso .a-e{ font-size:.7rem; font-weight:700; letter-spacing:.11em;
             text-transform:uppercase; color:var(--mal); }
.aviso .a-t{ font-size:1.4rem; font-weight:680; letter-spacing:-.02em;
             color:var(--tinta); margin:.15rem 0 .35rem 0; line-height:1.25; }
.aviso .a-d{ font-size:.92rem; color:var(--tinta-2); line-height:1.6; }
.aviso.aviso--suave{ border-color:var(--bien-borde); border-left-color:var(--bien-marca);
                     background:linear-gradient(180deg,var(--bien-fondo),#fff 65%); }
.aviso--suave .a-e{ color:var(--bien); }
.enfrentado{ display:flex; gap:.6rem; flex-wrap:wrap; margin:.8rem 0 .2rem 0; }
.enfrentado > div{
  flex:1 1 200px; background:#fff; border:1px solid var(--borde);
  border-radius:var(--radio); padding:.7rem .85rem;
}
.enfrentado .e-q{ font-size:.7rem; font-weight:700; letter-spacing:.08em;
                  text-transform:uppercase; color:var(--tinta-3); }
.enfrentado .e-v{ font-size:1.7rem; font-weight:680; letter-spacing:-.02em;
                  line-height:1.2; color:var(--tinta); }
.enfrentado .e-f{ font-size:.75rem; color:var(--tinta-3); margin-top:.15rem;
                  overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.enfrentado .e--mal .e-v{ color:var(--mal); }

/* Panel de herramientas */
.herr{ display:flex; gap:.6rem; flex-wrap:wrap; margin:.4rem 0 .3rem 0; }
.herr .h{
  flex:1 1 210px; background:#fff; border:1px solid var(--borde);
  border-radius:var(--radio); padding:.8rem .9rem; opacity:.55;
}
.herr .h--elegida{
  opacity:1; border-color:var(--acento); border-top:3px solid var(--acento);
  box-shadow:0 4px 16px rgba(37,99,235,.12);
}
.herr .h-e{ font-size:.66rem; font-weight:700; letter-spacing:.1em;
            text-transform:uppercase; color:var(--acento-fuerte); }
.herr .h-n{ font-size:1rem; font-weight:650; color:var(--tinta); margin:.1rem 0; }
.herr .h-q{ font-size:.78rem; color:var(--tinta-3); }
.herr .h-a{ font-size:.8rem; color:var(--tinta-2); margin-top:.35rem;
            line-height:1.45; }

/* La consulta final */
.consulta{
  background:#fff; border:1px solid var(--bien-borde);
  border-left:5px solid var(--bien-marca);
  border-radius:0 var(--radio) var(--radio) 0; padding:1rem 1.2rem;
  margin:.4rem 0 .8rem 0;
}
.consulta .c-p{ font-size:.8rem; color:var(--tinta-3); }
.consulta .c-v{ font-size:2rem; font-weight:680; letter-spacing:-.025em;
                color:var(--bien); line-height:1.2; margin:.1rem 0 .1rem 0; }
.consulta .c-m{ font-size:.87rem; color:var(--tinta-2); line-height:1.55; }
.rastro{ font-size:.83rem; color:var(--tinta-2); line-height:1.7;
         background:var(--plano); border-radius:var(--radio);
         padding:.6rem .85rem; margin-top:.5rem; }
.rastro b{ color:var(--tinta); }

/* --- Esquema ------------------------------------------------------------ */
.esquema{ width:100%; background:#fff; border:1px solid var(--borde);
          border-radius:var(--radio); padding:.5rem; overflow-x:auto; }
</style>
"""

TONO_CASO = {"pasa": ("p-bien", "✓", "Superado"),
             "no_pasa": ("p-mal", "✕", "Fallido"),
             "pendiente": ("p-espera", "◌", "Pendiente"),
             "no_aplica": ("p-nulo", "–", "No aplica")}

TONO_CONEXION = {"probada": ("p-bien", "●"),
                 "documentada": ("p-acento", "●"),
                 "sin documentar": ("p-neutro", "○")}

TONO_CRITERIO = {"cumple": ("p-bien", "✔", "Cumple"),
                 "no_cumple": ("p-mal", "✖", "No cumple"),
                 "discrepancia": ("p-espera", "≠", "Discrepancia"),
                 "no_valorable": ("p-nulo", "○", "No valorable")}


def inyectar_estilo():
    st.markdown(ESTILO, unsafe_allow_html=True)


def _e(x):
    return html.escape(str(x))


def pastilla(texto, clase="p-neutro", glifo="●"):
    return (f'<span class="pastilla {clase}"><span class="punto">{glifo}</span>'
            f'{_e(texto)}</span>')


def nota(texto, acento=False, tono=None):
    """
    Un aviso. `tono="espera"` para lo que está **pendiente**.

    Existe porque `st.warning` pinta en ámbar y `st.error` en rojo, y en este
    sistema casi nada de lo que queda abierto es un aviso ni un fallo: es una
    pregunta que sigue sin respuesta. Usar los colores de Streamlit para eso
    contaría en pantalla justo lo contrario de lo que dice el informe —que un
    pendiente no es un suspenso a medias— y la pantalla siempre gana.
    """
    clase = ("nota nota--espera" if tono == "espera"
             else "nota nota--acento" if acento else "nota")
    # Las negritas de `**así**` se convierten, igual que en el resto de piezas.
    # Antes no: el que llamaba tenía que escribir `<b>` a mano, y en cuanto un
    # texto venía de otro sitio —una nota del módulo de auditoría, por ejemplo—
    # los asteriscos salían en pantalla tal cual.
    cuerpo = _NEGRITA.sub(r"<b>\1</b>", texto or "")
    st.markdown(f'<div class="{clase}">{cuerpo}</div>', unsafe_allow_html=True)


def kpi(etiqueta, valor, nota_pie="", acento=False):
    return (f'<div class="kpi{" kpi--acento" if acento else ""}">'
            f'<div class="k-et">{_e(etiqueta)}</div>'
            f'<div class="k-v">{_e(valor)}</div>'
            f'<div class="k-n">{_e(nota_pie)}</div></div>')


def fila_kpis(items):
    st.markdown('<div class="kpis">' + "".join(items) + '</div>',
                unsafe_allow_html=True)


# ===========================================================================
# Piezas visuales: medidores y barra apilada
# ===========================================================================
# Un porcentaje escrito hay que leerlo; un arco se ve. Pero el arco nunca va
# solo: lleva la cifra dentro y la explicación debajo, porque quien lea esto
# tiene que poder citarlo, no sólo mirarlo.

def medidor(etiqueta, porcentaje, pie="", color=None, sufijo="%"):
    """Arco de 270° con la cifra dentro. `porcentaje` None se dibuja vacío."""
    r, cx, cy = 46, 60, 58
    vacio = porcentaje is None
    p = 0 if vacio else max(0.0, min(100.0, float(porcentaje)))
    if color is None:
        # Colores de marca (el arco es un trazo grueso, no texto). Mismos cuatro
        # tonos que la barra de la batería para que un 55 % no se vea de un color
        # aquí y de otro tres centímetros más abajo.
        color = ("#006300" if p >= 90 else "#2563eb" if p >= 70
                 else "#ec835a" if p >= 50 else "#e34948")
    # 270° de recorrido, empezando abajo-izquierda: el hueco de abajo evita que
    # el arco parezca un anillo cerrado y ya completo.
    largo = 2 * 3.14159265 * r * 0.75
    avance = largo * p / 100
    return (
        f'<div class="medidor">'
        f'<svg viewBox="0 0 120 116" width="120" height="116" role="img" '
        f'aria-label="{_e(etiqueta)}: {"sin dato" if vacio else f"{p:g}%"}">'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#e2e8f0" '
        f'stroke-width="11" stroke-linecap="round" '
        f'stroke-dasharray="{largo:.1f} 999" transform="rotate(135 {cx} {cy})"/>'
        + (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" '
           f'stroke-width="11" stroke-linecap="round" '
           f'stroke-dasharray="{avance:.1f} 999" transform="rotate(135 {cx} {cy})"/>'
           if not vacio else "")
        + f'<text x="{cx}" y="{cy + 5}" text-anchor="middle" class="m-cifra" '
          f'fill="{"var(--tinta-3)" if vacio else "#0b0b0b"}">'
          f'{"—" if vacio else f"{p:g}{sufijo}"}</text>'
        + f'</svg>'
        f'<div class="m-et">{_e(etiqueta)}</div>'
        + (f'<div class="m-n">{_e(pie)}</div>' if pie else "")
        + '</div>')


def fila_medidores(items):
    st.markdown('<div class="medidores">' + "".join(items) + '</div>',
                unsafe_allow_html=True)


def barra_bateria(r):
    """
    Los cuatro desenlaces de la batería en una sola barra proporcional.

    Es la pieza que más rápido cuenta el estado de una evaluación, y la que más
    cuidado necesita: superado, fallido, pendiente y no aplicable no se pueden
    fundir en un «porcentaje de éxito». Por eso los cuatro tramos van con su
    número dentro, su palabra en la leyenda y las dos tasas explicadas debajo.
    """
    # Colores de MARCA, no de texto (ver la cabecera de ESTILO). El número que
    # va dentro del tramo se repite en la leyenda, así que ningún dato depende
    # de leerlo ahí; aun así los dos tramos claros llevan tinta oscura para que
    # se lea, y los dos oscuros la llevan blanca.
    tramos = [("pasa", "Superados", "#006300"),
              ("no_pasa", "Fallidos", "#e34948"),
              ("pendiente", "Pendientes", "#3c5a80"),
              ("no_aplica", "No aplicables", "#d8d6d0")]
    TINTA_OSCURA = {"no_pasa", "no_aplica"}
    total = max(1, r["total"])

    segmentos = ""
    for clave, _, color in tramos:
        n = r[clave]
        if not n:
            continue
        ancho = 100 * n / total
        segmentos += (f'<div class="seg" style="flex:0 0 {ancho:.2f}%;'
                      f'background:{color};'
                      f'{"color:#0b0b0b;" if clave in TINTA_OSCURA else ""}">'
                      f'<span>{n}</span></div>')

    leyenda = "".join(
        f'<div class="it"><span class="sw" style="background:{color}"></span>'
        f'{etiqueta} · {r[clave]}</div>' for clave, etiqueta, color in tramos)

    pie = (f'<b>Tasa de acierto {r["tasa"]}%</b> — superados entre los '
           f'{r["con_evidencia"]} casos con evidencia; mide el módulo. '
           if r["tasa"] is not None else "Sin casos con evidencia. ")
    pie += (f'<b>Cobertura {r["cobertura"]}%</b> — casos con evidencia entre los '
            f'{r["total"]} diseñados; mide el banco de pruebas del evaluador, no el '
            f'módulo.' if r["cobertura"] is not None else "")

    st.markdown(f'<div class="barra-envoltura"><div class="barra">{segmentos}</div>'
                f'<div class="leyenda">{leyenda}</div>'
                f'<div class="barra-pie">{pie}</div></div>',
                unsafe_allow_html=True)


_NEGRITA = re.compile(r"\*\*(.+?)\*\*", re.S)


def _texto(t):
    """Escapa el texto y respeta sólo las negritas: el resto es literal."""
    return _NEGRITA.sub(r"<b>\1</b>", _e(t or ""))


def _cifra(x):
    """
    30000 → «30.000». Una tirada sin separador no se lee, se descifra.

    Sólo toca lo que es un entero limpio: si ya trae puntos o comas, se deja tal
    cual, porque entonces alguien ya decidió cómo se escribe y no le corresponde
    a la capa de pintura discutírselo.

    Y un dato que falta devuelve cadena vacía, no «None». Parece una tontería y
    no lo es: `str(None)` es `"None"`, que es una cadena con contenido, así que
    cualquier `_cifra(x) or otra_cosa` se quedaba enseñando la palabra «None» en
    pantalla en vez de la alternativa. Pasaba con los registros antiguos, que no
    guardaban el valor decidido.
    """
    if x is None or x == "":
        return ""
    t = str(x)
    if not t.isdigit():
        return t
    return f"{int(t):,}".replace(",", ".")


def linea_del_hilo(pasos, regla=None):
    """
    Las fases del hilo en una sola espina vertical.

    Por qué así y no con una tarjeta por paso
    ------------------------------------------
    Cuatro tarjetas sueltas cuentan cuatro cosas. Lo que hay que enseñar es que
    son **un solo recorrido**, y eso lo dice la línea que las une, no el texto de
    dentro. La forma viene de los `timeline` al uso; lo que cambia es qué
    significa la línea: en el original se rellena al hacer scroll —es decoración
    que reacciona al ratón— y aquí se rellena con los datos. El tramo sólido
    llega hasta donde llega el hilo de verdad y se vuelve discontinuo en el paso
    que se queda a medias.

    Ese detalle no es estético. Una línea pintada entera afirmaría que el
    recorrido está completo, y hoy no lo está: falta la exportación de Mencía
    para este pedido. La pantalla tiene que decir lo mismo que el informe.

    Los colores tampoco decoran. El punto de una fase completa es tinta sólida;
    el de la fase que se corta es el azul de «pendiente», hueco y con el borde
    discontinuo — el mismo azul que ese estado tiene en toda la aplicación,
    porque es el mismo estado.

    Los campos de texto son opcionales a propósito. Esta misma línea sirve para
    el recorrido que se acaba de ejecutar —donde el estado de cada fase lo
    calcula `demo/caso.py` y no hay relato que contar— y para cualquier guion que
    quiera acompañarla con explicaciones.
    """
    INCOMPLETAS = {"parcial", "pendiente"}
    trozos = []
    for i, paso in enumerate(pasos):
        estado = paso.get("estado", "ejecutada")
        # El tramo que sale de esta fase se rompe si ésta no se completa, o si ya
        # venía roto de más arriba: el corte se hereda hacia abajo.
        roto = any(p.get("estado") in INCOMPLETAS for p in pasos[:i + 1])
        clases = (f"hilo-paso hilo-paso--"
                  f"{'parcial' if estado in INCOMPLETAS else 'ejecutable'}"
                  + (" hilo-paso--corte" if roto else ""))

        falta = ""
        if paso.get("requiere"):
            encabezado = ("Esta fase no se ha podido ejecutar."
                          if estado == "pendiente" else
                          "Esta fase está a medias." if estado == "parcial" else
                          "Funciona, pero queda algo abierto.")
            falta = (f'<div class="hilo-falta"><b>{encabezado}</b> '
                     f'Falta {_texto(paso["requiere"])}.</div>')

        cuerpo = ""
        for etiqueta, clave in (("", "que_pasa"),
                                ("Quién lo dice.", "quien_lo_dice"),
                                ("Qué hace el evaluador.", "que_hace_el_evaluador")):
            if paso.get(clave):
                marca = f"<b>{etiqueta}</b> " if etiqueta else ""
                cuerpo += f'<p>{marca}{_texto(paso[clave])}</p>'

        numero = (f'{_e(paso["n"])} · ' if paso.get("n") else f'{i + 1} · ')
        trozos.append(
            f'<li class="{clases}"><span class="hilo-punto"></span>'
            f'<div class="hilo-fase">{_e(paso["fase"])}</div>'
            f'<div class="hilo-cuerpo">'
            + (f'<div class="hilo-tit">{_e(paso["titulo"])}</div>'
               if paso.get("titulo") else "")
            + f'<div class="hilo-quien">{numero}'
              f'{_e(paso.get("responsable", ""))}</div>'
            + cuerpo + falta + '</div></li>')

    pie = ""
    if regla:
        pie = (f'<div class="hilo-regla">«{_e(regla)}»'
               f'<span>La regla del flujo que dibujó el equipo. Las tres palabras '
               f'son tres módulos distintos, y la última es este bloque.</span></div>')

    st.markdown(f'<ol class="hilo">{"".join(trozos)}</ol>{pie}',
                unsafe_allow_html=True)


def cabecera_fase(n, fase, titulo, responsable, estado="ejecutada"):
    """El encabezado de una fase dentro de la pantalla del caso."""
    st.markdown(
        f'<div class="fase fase--{_e(estado)}"><div class="fase-n">{_e(n)}</div>'
        f'<div class="fase-txt"><div class="fase-nombre">{_e(fase)}</div>'
        f'<div class="fase-tit">{_e(titulo)}</div>'
        f'<div class="fase-quien">{_e(responsable)}</div></div></div>',
        unsafe_allow_html=True)


def auditando(pasos, hecho_hasta):
    """
    Los pasos que el sistema va dando mientras audita.

    No es una barra de progreso decorativa: cada línea es un paso que ocurre de
    verdad —leer, reconocer el tipo, extraer, agrupar, contrastar— y verlos
    caer uno a uno es lo que hace entender que hay trabajo detrás. Un resultado
    que aparece instantáneo parece una constante escrita a mano.
    """
    filas = []
    for i, (texto, detalle) in enumerate(pasos):
        if i < hecho_hasta:
            clase, glifo = "p--hecho", "✓"
        elif i == hecho_hasta:
            clase, glifo = "p--curso", "▸"
        else:
            clase, glifo = "p--espera", "·"
        filas.append(f'<div class="a-p {clase}"><div class="g">{glifo}</div>'
                     f'<div>{_e(texto)}</div></div>')
        if i == hecho_hasta and detalle:
            filas.append(f'<div class="a-d">{_e(detalle)}</div>')
    st.markdown(
        f'<div class="audit"><div class="a-t">'
        f'<span class="punto" style="width:8px;height:8px;border-radius:50%;'
        f'background:var(--acento);display:inline-block"></span>'
        f'Auditando documentos…</div>{"".join(filas)}</div>',
        unsafe_allow_html=True)


def cotejo(filas):
    """
    Campo a campo, lo que dice cada lado y si coinciden.

    Se enseña **también cuando todo cuadra**, y ésa es la gracia. Un «sin
    incidencias» sin decir qué se ha mirado no tranquiliza a nadie: lo que
    tranquiliza es ver los cuatro campos comparados y que cuadran.
    """
    cuerpo = ""
    for f in filas:
        ok = f.get("coincide", True)
        # Un campo que sólo consta en un documento NO lleva visto bueno: no se
        # ha comparado. Pintarlo en verde diría que cuadra, y lo que pasa es que
        # no se sabe — que es la distinción que sostiene todo este proyecto.
        if not f.get("comparado", True):
            marca, clase = "–", "c-nota"
        else:
            marca, clase = ("✓", "c-ok") if ok else ("✕", "c-no")
        cuerpo += (
            f'<tr class="{"" if ok else "f--no"}">'
            f'<td>{_e(f["campo"])}</td>'
            f'<td>{_e(f.get("cliente", "—"))}</td>'
            f'<td>{_e(f.get("orden", "—"))}</td>'
            f'<td class="{clase}" style="text-align:center">{marca}</td>'
            f'<td class="c-nota">{_e(f.get("nota", ""))}</td></tr>')
    st.markdown(
        '<table class="cotejo"><thead><tr><th>Campo</th>'
        '<th>Dice el cliente</th><th>Dice la orden</th><th></th>'
        '<th></th></tr></thead>'
        f'<tbody>{cuerpo}</tbody></table>', unsafe_allow_html=True)


# Un icono por herramienta, dibujado y no de una fuente de emojis.
#
# Los emojis los pinta cada sistema operativo a su manera y en una demostración
# proyectada desde un portátil ajeno salen de otro color y de otro tamaño. Estos
# son trazos que heredan el color del módulo y escalan con la tarjeta.
ICONO_MODULO = {
    # Dos flechas enfrentadas: dos documentos que no dicen lo mismo.
    "incongruencias":
        '<path d="M3 8h14l-3-3M21 16H7l3 3"/>',
    # Un reloj: lo que sitúa los contratos en el tiempo.
    "diligencia":
        '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
    # Dos círculos que se solapan: lo parecido a lo ya hecho.
    "similitud":
        '<circle cx="9" cy="12" r="6"/><circle cx="15" cy="12" r="6"/>',
}

COLOR_MODULO = {
    "incongruencias": "var(--mod-auditoria)",
    "diligencia": "var(--mod-diligencia)",
    "similitud": "var(--mod-similitud)",
}


def _icono(clave):
    trazos = ICONO_MODULO.get(clave)
    if not trazos:
        return ""
    return (f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" '
            f'stroke-linejoin="round">{trazos}</svg>')


def cuadro_herramienta(c):
    """
    Una de las tres herramientas, como tarjeta suelta.

    Va suelta —y no las tres de una vez— porque cada una lleva debajo su propio
    botón, y para que la tarjeta y el botón se lean como una sola pieza pulsable
    tienen que caer en la misma columna. Ver el bloque «la tarjeta ENTERA es el
    botón» del CSS.
    """
    color = COLOR_MODULO.get(c["id"], "var(--nulo-marca)")
    contenido = ""
    if c.get("lineas"):
        filas = "".join(
            f'<div class="l"><span>{_e(k)}</span>'
            f'<b class="{"mal" if destacar else ""}">{_e(v)}</b></div>'
            for k, v, destacar in c["lineas"])
        contenido = f'<div class="q-c">{filas}</div>'
    veredicto = (f'<div class="q-v">{_texto(c["veredicto"])}</div>'
                 if c.get("veredicto") else "")
    st.markdown(
        f'<div class="cuadro mod-{_e(c["id"])} '
        f'{"cuadro--activo" if c.get("activo") else ""}" '
        f'style="--mod:{color}">'
        f'<div class="q-ico">{_icono(c["id"])}'
        f'<span class="q-e">{_e(c.get("estado", "No aplica a este caso"))}</span>'
        f'</div>'
        f'<div class="q-n">{_e(c["nombre"])}</div>'
        f'<div class="q-m">{_e(c.get("modulo", ""))}</div>'
        f'<div class="q-d">{_e(c["descripcion"])}</div>'
        f'{contenido}{veredicto}</div>', unsafe_allow_html=True)


def cuadros_herramientas(cuadros):
    """
    Las tres herramientas del equipo, cada una con lo que sabe de este caso.

    El que le corresponde a la incidencia va destacado y trae **los datos
    dentro**: no un enlace a otra pantalla, sino la discrepancia con sus dos
    cifras. Los otros dos no se ocultan — verlos es lo que hace entender que
    esto es un centro de control y no una herramienta suelta.
    """
    st.markdown('<div class="cuadros">', unsafe_allow_html=True)
    for c in cuadros:
        cuadro_herramienta(c)
    st.markdown('</div>', unsafe_allow_html=True)


GLIFO_ESTADO = {"limpio": "✓", "incidencia": "✕", "incompleto": "◌",
                "leyendo": "·"}


def recibo(titulo, filas, pie=None, estado=None):
    """
    Un lote de documentos entrando, con lo que se ha leído de cada uno.

    Es la pantalla 2 del guion —entrada y procesamiento— y su valor está en el
    tiempo: los documentos aparecen de uno en uno y la alarma salta al final,
    delante de quien mira. Una tabla que aparece entera cuenta el resultado; esto
    cuenta **el trabajo**, que es lo que hay que ver para creérselo.
    """
    clase = {"incidencia": "f--mal", "limpio": "f--ok",
             "incompleto": "f--espera"}.get(estado, "")
    cuerpo = "".join(
        f'<div class="recibo-fila {clase if f.get("dispara") else ""}">'
        f'<div class="f-i">{GLIFO_TIPO.get(f.get("tipo"), "·")}</div>'
        f'<div class="f-n">{_e(f["nombre"])}</div>'
        f'<div class="f-c">{_e(f.get("leido") or "")}</div>'
        f'<div class="f-e">{_e(f.get("estado") or "")}</div></div>'
        for f in filas)
    cab = (f'<div class="recibo-cab"><div class="r-t">{_e(titulo)}</div>'
           f'<div class="r-n">{len(filas)} documentos</div></div>')
    st.markdown(f'<div class="recibo">{cab}{cuerpo}</div>',
                unsafe_allow_html=True)
    if pie:
        st.markdown(pie)


CLASE_CAPA = {"IA": "n--ia", "Determinista": "n--det", "Humana": "n--hum"}


def naturaleza(capas, glosa_estado=None, pie=True):
    """
    Qué capa resuelve esta pantalla: IA, reglas o persona.

    La idea es de Fabián y su valor está en el detalle: una etiqueta apagada —en
    discontinuo— significa «aquí iría, y hoy no está». Marcar como IA algo que
    resuelve una expresión regular haría la demo más vendible y la conversación
    más pobre, porque lo que él está intentando decidir es **dónde hace falta**.
    """
    if not capas:
        return
    trozos = []
    for capa, estado, _que in capas:
        apagada = estado != "actúa"
        trozos.append(
            f'<span class="n-e {CLASE_CAPA.get(capa, "n--det")}'
            f'{" n--off" if apagada else ""}">{_e(capa)}'
            + (f' · {_e(estado)}' if apagada else "") + '</span>')
    st.markdown(f'<div class="nat">{"".join(trozos)}</div>',
                unsafe_allow_html=True)
    if pie:
        lineas = [f'<b>{_e(c)}</b> — {_texto(q)}' for c, _e_, q in capas]
        st.markdown(f'<div class="nat-pie">{"<br>".join(lineas)}</div>',
                    unsafe_allow_html=True)


def ficha_sesion(rol, nivel, area, empresa, permisos, actividad=None):
    """
    Quién eres, en cuanto entras.

    «La aplicación sabe quién soy y qué puedo hacer» — la comprensión que Fabián
    pide de esta pantalla. No se infiere de nada: sale de la ontología, y por eso
    se puede enseñar el dato al lado del permiso.
    """
    campos = [("Empresa", empresa), ("Área", area), ("Nivel", nivel),
              ("Permisos", permisos)]
    if actividad:
        campos.append(("Actividad reciente", actividad))
    cuerpo = "".join(
        f'<div><div class="s-e">{_e(k)}</div><div class="s-v">{_e(v)}</div></div>'
        for k, v in campos if v)
    st.markdown(
        f'<div class="sesion"><div class="s-n">{_e(rol)}</div>'
        f'<div class="s-r">Sesión iniciada · identidad y permisos leídos de la '
        f'ontología de la empresa</div>'
        f'<div class="sesion-campos">{cuerpo}</div></div>',
        unsafe_allow_html=True)


def _plano_ui(s):
    """Sin acentos ni mayúsculas, para comparar dos etiquetas sin pelearse."""
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c)).strip()


def ficha_puesto(f):
    """
    La pantalla del empleado: quién es, qué tiene que hacer, qué manda.

    Es la traducción a persona de lo que antes era un desplegable de roles. La
    diferencia no es estética: un desplegable dice «elige un rol» y esto dice
    «éste eres tú», que es lo que ocurre cuando alguien entra en la aplicación
    de su empresa un martes por la mañana.

    Recibe la ficha de `demo.identidad.ficha()` entera.

    Lo que encabeza es el **puesto**, no una persona. La autoridad la lleva el
    puesto: la matriz de Pablo no dice que fulano pueda validar, dice que los
    Encargados de Turno pueden. Poner un nombre arriba afirmaría algo que la
    ontología no afirma en ninguna parte.
    """
    meta = " · ".join(str(x) for x in [
        f'Nivel {f["nivel"]}' if f.get("nivel") else None,
        f.get("area"),
        f.get("tipo_de_autoridad"),
    ] if x)
    # El título del puesto y la fila de la matriz que lo gobierna son dos datos.
    # Cuando no se llaman igual —«Ingeniero Jefe» / «Dir. Producción»— se
    # enseñan los dos, porque es de la segunda de donde salen los permisos.
    fila = (f'<div class="p-rol">según la matriz: {_e(f["rol"])}</div>'
            if _plano_ui(f.get("puesto")) != _plano_ui(f.get("rol")) else "")
    st.markdown(
        f'<div class="puesto"><div class="p-cab">'
        f'<div class="p-nom">{_e(f.get("puesto") or f["rol"])}</div>{fila}</div>'
        f'<div class="p-meta">GraphyCems'
        + (f' · {_e(meta)}' if meta else "") + '</div>'
        + (f'<div class="p-com"><b>Lo que tiene que hacer.</b> '
           f'{_e(f["cometido"])}</div>' if f.get("cometido") else "")
        + (f'<div class="p-manda">Manda sobre: {_e(f["manda_sobre"])}</div>'
           if f.get("manda_sobre") else "")
        + '</div>', unsafe_allow_html=True)


def permisos_del_puesto(perm):
    """
    Lo que puede y lo que no, en tres columnas y no en dos.

    La tercera columna es la que suele faltar en estas pantallas. Un permiso que
    la ontología no sabe resolver **no es un permiso denegado**: enseñarlo en
    rojo junto a los denegados convertiría un hueco del organigrama en una
    decisión del sistema, que es justo lo que este proyecto no hace.
    """
    bloques = [
        ("si", "Lo que puede hacer", "✓", perm["puede"],
         "Este puesto no puede intervenir en ninguna contradicción."),
        ("no", "Lo que no puede hacer", "✕", perm["no_puede"],
         "No hay nada que la ontología le niegue."),
        ("nc", "Lo que no consta", "?", perm["no_consta"],
         "Todo lo suyo está resuelto en la ontología."),
    ]
    trozos = []
    for clave, titulo, glifo, filas, vacia in bloques:
        if not filas and clave == "nc":
            continue                      # sin huecos no hace falta la columna
        cuerpo = "".join(
            f'<div class="pm-l"><span class="pm-g">{glifo}</span>'
            f'{_e(x["frase"])}</div>' for x in filas
        ) or f'<div class="pm-vacia">{_e(vacia)}</div>'
        trozos.append(f'<div class="pm--{clave}"><div class="pm-t">{_e(titulo)}'
                      f'</div>{cuerpo}</div>')
    st.markdown(f'<div class="permisos">{"".join(trozos)}</div>',
                unsafe_allow_html=True)


# Cómo se lee cada decisión cuando se cuenta en pasado.
#
# Las claves internas —`dar_por_buena`— no se enseñan nunca: en una lista de
# decisiones humanas, una etiqueta con guiones bajos delata que lo que se está
# enseñando es una fila de base de datos y no lo que hizo una persona.
VERBO_DECISION = {
    "aceptar": "acepta el valor del cliente",
    "dar_por_buena": "da por buena la orden",
    "corregir": "corrige",
    "escalar": "escala",
}


def _verbo(decision):
    return VERBO_DECISION.get(decision, decision or "")


# Cada acción del registro se guarda con el color de la herramienta que la
# produjo, el mismo de su tarjeta en el panel. El registro es el sitio donde
# las tres ramas se mezclan, y sin esa marca una línea de Álvaro y una de
# Martín se leen igual.
#
# La herramienta la deja dicha quien registra (`contexto.herramienta`). Lo de
# abajo es sólo para las acciones guardadas antes de que eso existiera: se
# deduce del campo, que en esas dos es fijo.
HERRAMIENTA_DE_CAMPO = {
    "vigencia_documental": "diligencia",
    "precedente_reutilizable": "similitud",
}
NOMBRE_MODULO = {
    "incongruencias": "Incongruencias",
    "diligencia": "Vigencia documental",
    "similitud": "Precedentes",
}


def herramienta_de(fila):
    """Qué herramienta produjo esta acción del registro."""
    ctx = fila.get("contexto") or {}
    dicha = ctx.get("herramienta")
    if dicha in COLOR_MODULO:
        return dicha
    return HERRAMIENTA_DE_CAMPO.get(str(fila.get("campo") or ""),
                                    "incongruencias")


def expediente(historico, color=None):
    """
    La cadena documental, con el documento que manda en grande.

    Es la primera pregunta de esta pantalla —**¿cuál de estos documentos
    vale?**— y hasta ahora se contestaba con una línea de lista igual que las
    demás. Una fecha sin saber de qué documento sale no se puede interpretar, y
    delante de un contrato y su prórroga eso es justo lo que había que resolver
    antes de mirar ninguna otra cosa.

    El activo va como ficha: nombre grande, fechas en columnas rotuladas y el
    color de la herramienta que lo afirma. Los superados van debajo, en media
    voz — se enseñan porque son los que explican por qué el de arriba manda,
    pero no compiten con él.

    `historico` es lo que devuelve `consola.historico_de_cadena`.
    """
    filas = list(historico or [])
    if not filas:
        st.caption("No hay ningún documento en este expediente.")
        return
    color = color or COLOR_MODULO["diligencia"]
    activos = [h for h in filas if h.get("activo")]
    superados = [h for h in filas if not h.get("activo")]

    trozos = ['<div class="exp">']
    for h in activos:
        campos = [("Emitido", _fecha_corta(h.get("fecha")), False),
                  ("Vence", _fecha_corta(h.get("vence")), False),
                  ("Faltan", _cuenta_atras(h.get("dias")), True),
                  ("Estado", _titulo_estado(h.get("estado")), False)]
        celdas = "".join(
            f'<div class="e-c"><div class="e-k">{_e(k)}</div>'
            f'<div class="e-v{" e-destaca" if fuerte and v != "—" else ""}">'
            f'{_e(v)}</div></div>'
            for k, v, fuerte in campos)
        trozos.append(
            f'<div class="exp-act" style="--exp-mod:{color}">'
            f'<div class="e-tag">Documento activo de la cadena</div>'
            f'<div class="e-n">{_e(h.get("nombre") or h.get("documento"))}</div>'
            f'<div class="e-campos">{celdas}</div></div>')
    for h in superados:
        trozos.append(
            f'<div class="exp-sup">'
            f'<span class="s-n">{_e(h.get("nombre") or h.get("documento"))}</span>'
            f'<span class="s-f">{_e(_fecha_corta(h.get("fecha")))}'
            + (f' → vence {_e(_fecha_corta(h.get("vence")))}'
               if h.get("vence") else "")
            + '</span>'
            f'<span class="s-e">superado</span></div>')
    trozos.append("</div>")
    st.markdown("".join(trozos), unsafe_allow_html=True)


def _fecha_corta(f):
    try:
        return f.strftime("%d/%m/%Y")
    except AttributeError:
        return "—"


def _cuenta_atras(dias):
    """
    `274` → «274 días». Y si ya pasó, se dice que pasó.

    Un número negativo de días no lo lee nadie bien a la primera: «-90» obliga
    a pararse a pensar qué significa, y significa lo más urgente que puede
    decir esta pantalla.
    """
    if dias is None:
        return "—"
    d = int(dias)
    if d < 0:
        return f'venció hace {abs(d)} días' if abs(d) != 1 else "venció ayer"
    if d == 0:
        return "vence hoy"
    return f'{d} días' if d != 1 else "1 día"


def _titulo_estado(e):
    """`sin_caducidad` → «Sin caducidad». El guion bajo no se enseña."""
    t = str(e or "").replace("_", " ").strip()
    return (t[:1].upper() + t[1:]) if t else "—"


def registro_actividad(filas, limite=None, detalle=True):
    """
    Las últimas acciones: qué se propuso, qué se cerró, quién y cuándo.

    Es el registro que pide la pantalla 8 de Fabián y el que Mencía llama
    «resueltas» en su módulo, con una diferencia: aquí entran también las
    **propuestas**. Un encargado que mira una incidencia, dice qué haría y por
    qué, y no puede cerrarla ha hecho un trabajo — y si no consta, a los seis
    meses parece que no lo hizo nadie.

    Cada fila lleva la marca de lo que es: PROPUESTA, CRITERIO o EXCEPCIÓN. En
    palabras y no sólo en color, porque es la única cosa que esta lista tiene
    que dejar clara.

    Con `detalle`, debajo de cada fila va **todo lo que queda guardado de esa
    acción** —las dos columnas de la pantalla 8— a la vista y no detrás de un
    desplegable. Un expediente que hay que pulsar para ver es un expediente que
    en una demostración no se ve.
    """
    filas = list(filas or [])
    if not filas:
        st.caption("Todavía no se ha registrado ninguna acción.")
        return
    total = len(filas)
    if limite:
        filas = filas[:limite]
    for i, f in enumerate(filas):
        propuesta = f.get("fase") == "propuesta"
        criterio = f.get("es_criterio")
        marca = ("PROPUESTA" if propuesta else
                 "CRITERIO" if criterio else "EXCEPCIÓN")
        clase = ("hres--prop" if propuesta else
                 "hres--crit" if criterio else "")
        herramienta = herramienta_de(f)
        color = COLOR_MODULO.get(herramienta, "var(--nulo-marca)")
        quien = (f.get("propuesta_por") if propuesta
                 else f.get("validada_por"))
        firmas = " · ".join(x for x in [
            f'{"Propone" if propuesta else "Cierra"} {quien}' if quien else None,
            (f'antes lo propuso {f["propuesta_por"]}'
             if not propuesta and f.get("propuesta_por") else None),
        ] if x)
        decidido = _cifra(f.get("valor_decidido")) or _verbo(f.get("decision"))
        st.markdown(
            f'<div class="hres {clase}" style="--hres-mod:{color}">'
            f'<div class="hr-c">'
            f'<div class="hr-p">{_e(f.get("pedido", ""))}</div>'
            f'<div class="hr-m">{_e(marca)}</div></div>'
            f'<div class="hr-h">{_e(NOMBRE_MODULO.get(herramienta, ""))}</div>'
            f'<div class="hr-t">{_e(f.get("etiqueta", f.get("campo", "")))}: '
            f'{_e(_cifra(f.get("valor_cliente")))} contra '
            f'{_e(_cifra(f.get("valor_orden")))} → '
            f'<b>{_e(decidido)}</b> '
            f'<span class="hr-v">({_e(_verbo(f.get("decision")))})</span></div>'
            f'<div class="hr-f">{_e(firmas)}'
            + (f' · {_e(_fecha_hora(f.get("cuando")))}' if f.get("cuando") else "")
            + '</div>'
            + (f'<div class="hr-j">«{_e(f["justificacion"])}»</div>'
               if f.get("justificacion") else "")
            + '</div>', unsafe_allow_html=True)
        # Debajo de cada fila, TODO lo que queda guardado de esa acción: las dos
        # columnas de la pantalla 8. La tarjeta de arriba es el titular —lo que
        # se lee de un vistazo— y esto es el expediente, que es lo que hace
        # falta cuando alguien pregunta seis meses después por qué se decidió
        # aquello.
        #
        # A la vista y no detrás de un desplegable: un expediente que hay que
        # pulsar para ver es un expediente que en una demostración no se ve.
        if detalle:
            registro_criterio(f)
    if limite and total > limite:
        st.caption(f'Se muestran las {limite} últimas de {total} acciones '
                   f'registradas.')


def _fecha_hora(iso):
    """`2026-09-14T17:05:00+00:00` → `14/09/2026 · 17:05`."""
    t = str(iso or "")
    if len(t) < 16:
        return t[:10]
    return f"{t[8:10]}/{t[5:7]}/{t[0:4]} · {t[11:16]}"


def _cita_html(fragmento):
    """El trozo del documento con el valor resaltado dentro."""
    if not fragmento:
        return ('<div class="cita">— no se ha localizado el valor en el texto '
                'del documento —</div>')
    texto, forma = fragmento["texto"], fragmento["forma"]
    escapado = (_e(texto).replace(_e(forma), f"<b>{_e(forma)}</b>", 1)
                if forma else _e(texto))
    # Sin línea no hay pie: es una constatación («la orden no dice nada»), no
    # una cita, y «línea None» sería inventarse una referencia.
    if fragmento.get("linea") is None:
        return f'<div class="cita">{escapado}</div>'
    return (f'<div class="cita">…{escapado}…</div>'
            f'<div class="cita-pie">línea {_e(fragmento["linea"])} del '
            f'documento</div>')


def evidencia_enfrentada(lado_cliente, lado_orden):
    """
    Las dos afirmaciones, cada una con el fragmento literal que la sostiene.

    Es lo que convierte una tabla en una evidencia. Un sistema que dice «la orden
    pone 30.000» sin enseñar dónde lo pone está pidiendo que se le crea, y este
    proyecto existe para que nadie tenga que creerse nada.
    """
    def caja(lado, clase, titulo):
        if not lado:
            return (f'<div class="{clase}"><div class="e-q">{_e(titulo)}</div>'
                    f'<div class="e-d">sin documento que lo sostenga</div></div>')
        e = lado[0]
        return (f'<div class="{clase}"><div class="e-q">{_e(titulo)}</div>'
                f'<div class="e-v">{_e(_cifra(e["valor"]))}</div>'
                f'<div class="e-d">{_e(e["documento"])}</div>'
                + _cita_html(e["fragmento"]) + '</div>')

    st.markdown(
        '<div class="evi">'
        + caja(lado_cliente, "ev--cli", "Dice la documentación de cliente")
        + caja(lado_orden, "ev--ord", "Dice la orden de fabricación")
        + '</div>', unsafe_allow_html=True)


def registro_criterio(reg):
    """
    Todo lo que queda guardado de una acción, en las dos columnas del guion.

    Son las dos listas de la pantalla 8 de Fabián, y las dos hacen falta por
    motivos distintos. El **registro trazable** —patrón, evidencias, decisión,
    justificación, responsable, fecha y versión— permite auditar la decisión
    dentro de seis meses. El **contexto de reutilización** —cliente, producto,
    tipo de documento e incidencia, condiciones y roles— permite saber si el
    criterio *aplica* a un caso nuevo.

    Dos cosas que antes no se decían y ahora sí:

    · Las **condiciones de aplicación** salían como dos datos sueltos —cliente y
      tipo de documento— sin decir que son precisamente los que deciden si el
      criterio vuelve. `memoria.aplica_a()` comprueba esos dos y descarta el
      precedente que no encaje; si en pantalla no se rotulan, nadie puede saber
      que ése es su papel.

    · Las **relaciones semánticas** que pide el guion no existen todavía: lo que
      guardamos son campos planos, y conectarlos como entidades es la pieza de
      Pablo. Se declara en vez de omitirse, porque un hueco callado parece un
      dato que no hace falta.
    """
    ctx = reg.get("contexto") or {}
    propuesta = reg.get("fase") == "propuesta"
    cond = [v for v in (ctx.get("cliente"), ctx.get("tipo_documento")) if v]

    # La cadena entera, que es lo que el guion llama «trazabilidad»: de dónde
    # salió la incidencia y por cuántas manos pasó hasta quedar cerrada.
    cadena = " → ".join(x for x in [
        "Detectada por el sistema al contrastar los documentos",
        f'propuesta por {reg["propuesta_por"]}' if reg.get("propuesta_por") else None,
        (f'cerrada por {reg["validada_por"]}' if reg.get("validada_por")
         else "pendiente de que la cierre quien tenga autoridad"),
    ] if x)

    trazable = [
        ("Estado de la incidencia",
         "Pendiente de validación" if propuesta else "Resuelta"),
        ("Situación o patrón detectado",
         f'{reg.get("etiqueta") or reg.get("campo")} · '
         f'{str(reg.get("clase") or "").replace("|", " · ")}'),
        ("Lo que dicen los documentos",
         f'cliente {_cifra(reg.get("valor_cliente"))} contra orden '
         f'{_cifra(reg.get("valor_orden"))}'),
        ("Diagnóstico del sistema", reg.get("diagnostico")),
        ("Decisión", _verbo(reg.get("decision"))
         + (f' → {_cifra(reg.get("valor_decidido"))}'
            if _cifra(reg.get("valor_decidido")) else "")),
        ("Justificación", reg.get("justificacion")),
        ("Propuesta por", reg.get("propuesta_por")),
        ("Persona responsable del cierre",
         reg.get("validada_por") or ("— sin cerrar todavía —" if propuesta
                                     else None)),
        ("Evidencias utilizadas", ", ".join(reg.get("evidencias") or [])),
        ("Trazabilidad", cadena),
        ("Fecha y hora", _fecha_hora(reg.get("cuando"))),
        ("Versión del criterio",
         f'v{reg["version"]}' if reg.get("version") else
         "— una propuesta no versiona ningún criterio —"),
    ]
    reutil = [
        ("Cliente", ctx.get("cliente")),
        ("Producto", ctx.get("producto")),
        ("Tipo de documento", ctx.get("tipo_documento")),
        ("Tipo de incidencia", ctx.get("tipo_incidencia")),
        ("Condiciones para reutilizarlo",
         (" · ".join(cond) if cond else "sin condiciones declaradas: valdría "
          "para cualquier cliente y documento")
         + (". Fuera de ellas no se ofrecerá." if cond else "")),
        ("Roles autorizados", ", ".join(reg.get("autorizados") or [])),
        ("¿Vuelve en casos futuros?",
         "Sí: está guardado como criterio" if reg.get("es_criterio") else
         ("No: es una propuesta, todavía no ha decidido nada" if propuesta
          else "No: se cerró como excepción, vale sólo para este caso")),
        ("Relaciones semánticas",
         "— pendientes: hoy se guardan campos planos; conectarlos como "
         "entidades es la pieza de la ontología —"),
    ]

    def col(titulo, pares):
        cuerpo = "".join(f'<dt>{_e(k)}</dt><dd>{_e(v)}</dd>'
                         for k, v in pares if v)
        return f'<div><div class="c-t">{_e(titulo)}</div><dl>{cuerpo}</dl></div>'

    st.markdown('<div class="criterio">'
                + col("Registro trazable", trazable)
                + col("Contexto de reutilización", reutil)
                + '</div>', unsafe_allow_html=True)


def barra_consola(marca, estado, operario=None):
    """
    La barra de la consola, con el indicador de que el sistema está rodando.

    El punto que late no es adorno: es la única forma de decir en una pantalla
    quieta que **esto no está esperando a que pulses nada**. Quien llega, llega a
    algo que lleva rato funcionando, y esa es la diferencia entre un producto y
    una demostración.
    """
    quien = (f'<div class="c-op">Operario: <b>{_e(operario)}</b></div>'
             if operario else
             '<div class="c-op">Sin identificar</div>')
    st.markdown(
        f'<div class="consola-barra"><div class="c-marca">{_e(marca)}</div>'
        f'<div class="vivo"><span class="punto"></span>{_e(estado)}</div>'
        f'<div class="c-sep"></div>{quien}</div>', unsafe_allow_html=True)


def tarjeta_alarma(prioridad, referencia, titulo, detalle, revisar=False,
                   repetida=0, suave=False):
    """
    Una incidencia en la cola.

    `revisar` la pinta en azul de espera en vez de en rojo: es lo que el módulo
    de auditoría saca «a revisar» y no como incongruencia. Pintar las dos igual
    diría que son lo mismo, y todo el recorrido consiste en que no lo son.

    `repetida` es cuántas veces ha salido ya este mismo error marcado como
    criterio. Con alguna, la tarjeta va en violeta y lo dice: en la cola tiene
    que verse cuál es nueva y cuál ya se conoce.
    """
    clase = " ".join(c for c, si in (("alarma--revisar", revisar and not suave),
                                      ("alarma--repetida", repetida and not suave),
                                      ("alarma--suave", suave)) if si)
    st.markdown(
        f'<div class="alarma {clase}">'
        f'<div class="al-c">'
        f'<div class="al-p">{_e(prioridad)}</div>'
        f'<div class="al-r">{_e(referencia)}</div>'
        + (f'<div class="al-rep">↻ Ya ha salido {_veces(repetida)}</div>'
           if repetida else "")
        + '</div>'
        f'<div class="al-t">{_e(titulo)}</div>'
        f'<div class="al-d">{_texto(detalle)}</div></div>',
        unsafe_allow_html=True)


def contexto_del_operario(ctx):
    """
    Lo que la ontología dice de quien tiene la alarma delante.

    Tres cajas: quién eres, a qué área afecta la alarma, y qué te deja hacer eso.
    La tercera cambia de color, y es la que convierte el organigrama de Pablo en
    algo que se nota al usar la aplicación en vez de un fichero que hay que
    creerse.
    """
    if ctx["puede_validar"]:
        clase, que, pie = ("x--puede", "Puedes cerrarla",
                           "Tu puesto manda sobre el área afectada.")
    elif ctx["puede_proponer"]:
        clase, que, pie = ("x--no", "Puedes proponer",
                           f'Cerrarla le corresponde a '
                           f'{", ".join(ctx["manda"]) or "nadie declarado"}.')
    else:
        clase, que, pie = ("x--no", "No te corresponde",
                           ctx["motivo"] or "Esta alarma no es de tu área.")
    st.markdown(
        f'<div class="ctx">'
        f'<div><div class="x-e">Operario</div>'
        f'<div class="x-v">{_e(ctx["rol"])}</div>'
        f'<div class="x-n">nivel {_e(ctx["nivel"])} · {_e(ctx["area"])}</div></div>'
        f'<div><div class="x-e">Afecta a</div>'
        f'<div class="x-v">{_e(ctx["area_afectada"] or "área sin determinar")}</div>'
        f'<div class="x-n">según la ontología de la empresa</div></div>'
        f'<div class="{clase}"><div class="x-e">Permisos</div>'
        f'<div class="x-v">{_e(que)}</div>'
        f'<div class="x-n">{_e(pie)}</div></div></div>',
        unsafe_allow_html=True)


def _veces(n):
    return "1 vez" if n == 1 else f"{n} veces"


# Cómo se cerró, con el nombre del botón que se pulsó. «Da por buena la orden»
# es el verbo del registro; en el aviso se lee mejor lo que vio quien cerró.
_COMO = {"aceptar": "Aceptar el valor del cliente",
         "dar_por_buena": "Marcar como tolerable",
         "corregir": "Corregir",
         "escalar": "Escalar"}


def precedente(sug):
    """
    «Este error ya ha salido N veces», con cada vez a la vista.

    Va en violeta y arriba del todo porque tiene que distinguirse a simple
    vista de una alarma nueva: quien la abre tiene que saber, antes de leer
    nada más, que esto ya se decidió y cómo. Por cada vez, lo que hace falta
    para juzgar si vale también ahora: el pedido, la fecha, quién lo cerró,
    cómo y por qué.

    Sólo cuentan las veces que se marcaron como criterio (mismo cliente, campo
    y valores). Las excepciones están en el registro de actividad, no aquí.
    """
    previos = sug.get("previos") or [sug["ultimo"]]
    filas = "".join(
        f'<div class="rp-v"><span class="rp-n">{i}.</span> '
        f'Pedido <b>{_e(r.get("pedido"))}</b> · {_e(_fecha_hora(r.get("cuando")))}'
        f' · lo cerró <b>{_e(r.get("validada_por") or "—")}</b>'
        + (f' (propuesto por {_e(r["propuesta_por"])})'
           if r.get("propuesta_por") else "")
        + f'<br>Cómo: <b>{_e(_COMO.get(r.get("decision"), _verbo(r.get("decision"))))}</b>'
        + (f' → {_e(_cifra(r.get("valor_decidido")))}'
           if _cifra(r.get("valor_decidido")) else "")
        + f' ({_e(_cifra(r.get("valor_cliente")))} del cliente frente a '
          f'{_e(_cifra(r.get("valor_orden")))} de la orden)'
        + f'<br>Motivo: «{_e(r.get("justificacion") or "sin motivo escrito")}»'
          f'</div>'
        for i, r in enumerate(previos, 1))
    st.markdown(
        f'<div class="repetido"><div class="rp-e">↻ Error repetido · no es una '
        f'alarma nueva</div>'
        f'<div class="rp-t">Este error ya ha salido {_veces(len(previos))}</div>'
        f'{filas}'
        f'<div class="rp-p">Mismo cliente, mismo campo y mismos valores. '
        f'{_texto(sug.get("motivo", ""))} Vuelve como recomendación: decide '
        f'quien tiene autoridad.</div></div>', unsafe_allow_html=True)


def panel_memoria(res):
    """
    Lo que el sistema ha APRENDIDO, en crudo y auditable.

    Sólo criterios. Lo cerrado como excepción está en el historial y no aquí:
    mezclarlos haría que la memoria pareciera más llena de lo que está, y sobre
    todo daría a entender que una excepción va a volver — que es exactamente lo
    que alguien decidió que no pasara al no marcarla.
    """
    criterios = res.get("ultimos_criterios", res.get("ultimas") or [])
    if not criterios:
        nota("Todavía no hay ningún criterio guardado. La memoria se llena con "
             "lo que alguien marque para la próxima, y a partir de ahí las "
             "incidencias parecidas llegan con su precedente puesto.",
             tono="espera")
        return
    filas = "".join(
        f'<div class="mem-fila"><div class="m-p">{_e(r["pedido"])}</div>'
        f'<div class="m-q">{_e(r["etiqueta"] or r["campo"])}: '
        f'{_e(_cifra(r["valor_cliente"]))} contra '
        f'{_e(_cifra(r["valor_orden"]))} → '
        f'<b>{_e(_cifra(r.get("valor_decidido")) or _verbo(r.get("decision")))}'
        f'</b> <span class="m-d">({_e(_verbo(r.get("decision")))})</span></div>'
        f'<div class="m-w">{_e(r["validada_por"])}</div></div>'
        for r in criterios)
    st.markdown(f'<div class="memoria">{filas}</div>', unsafe_allow_html=True)


def barra_pasos(pasos, actual):
    """Las seis pantallas del recorrido, con dónde estás."""
    trozos = []
    for i, (clave, nombre, pie) in enumerate(pasos, 1):
        estado = ("aqui" if clave == actual else
                  "hecho" if [p[0] for p in pasos].index(clave)
                  < [p[0] for p in pasos].index(actual) else "")
        trozos.append(f'<div class="p{" p--" + estado if estado else ""}">'
                      f'<div class="p-n">{i} · {_e(nombre)}</div>'
                      f'<div class="p-t">{_e(pie)}</div></div>')
    st.markdown(f'<div class="pasos">{"".join(trozos)}</div>',
                unsafe_allow_html=True)


GLIFO_TIPO = {"orden": "▣", "pedido_cliente": "✉", "presupuesto": "€",
              "desconocido": "?", "sin_texto": "⌀"}


def bandeja(titulo, documentos, tipos):
    """Los documentos de un pedido, leídos, con lo que se ha reconocido."""
    filas = "".join(
        f'<div class="doc-linea"><div class="d-i">'
        f'{GLIFO_TIPO.get(d["tipo"], "·")}</div>'
        f'<div class="d-n">{_e(d["nombre"])}</div>'
        f'<div class="d-t">{_e(tipos.get(d["tipo"], d["tipo"]))}'
        + (f' · {_e(d["paginas"])} pág.' if d.get("paginas") else "")
        + '</div></div>' for d in documentos)
    st.markdown(f'<div class="bandeja"><div class="bandeja-cab">{_e(titulo)}'
                f'</div>{filas}</div>', unsafe_allow_html=True)


def aviso_incidencia(titulo, detalle, etiqueta="Incidencia detectada",
                     suave=False):
    st.markdown(f'<div class="aviso{" aviso--suave" if suave else ""}">'
                f'<div class="a-e">{_e(etiqueta)}</div>'
                f'<div class="a-t">{_e(titulo)}</div>'
                f'<div class="a-d">{_texto(detalle)}</div></div>',
                unsafe_allow_html=True)


def enfrentar(izq, der):
    """Dos cifras cara a cara: lo que se pidió contra lo que se iba a hacer."""
    def caja(x, mal=False):
        return (f'<div class="{"e--mal" if mal else ""}">'
                f'<div class="e-q">{_e(x["que"])}</div>'
                f'<div class="e-v">{_e(x["valor"])}</div>'
                f'<div class="e-f">{_e(x.get("fuente", ""))}</div></div>')
    st.markdown(f'<div class="enfrentado">{caja(izq)}{caja(der, True)}</div>',
                unsafe_allow_html=True)


def rejilla_herramientas(herramientas, elegida_id):
    """
    Las herramientas del equipo, con la que el sistema ha elegido en primer plano.

    Las demás no se ocultan: verlas apagadas es lo que hace entender que había
    dónde elegir y que la elección la ha hecho el sistema, no quien mira.
    """
    trozos = []
    for h in herramientas:
        elegida = h["id"] == elegida_id
        trozos.append(
            f'<div class="h{" h--elegida" if elegida else ""}">'
            + (f'<div class="h-e">Le corresponde</div>' if elegida else
               '<div class="h-e" style="color:var(--tinta-3)">No aplica aquí</div>')
            + f'<div class="h-n">{_e(h["nombre"])}</div>'
              f'<div class="h-q">{_e(h["responsable"])}</div>'
              f'<div class="h-a">{_e(h["atiende"])}</div></div>')
    st.markdown(f'<div class="herr">{"".join(trozos)}</div>',
                unsafe_allow_html=True)


def consulta_pedido(campo, valor, mensaje, rastro=None):
    """Cómo responde el sistema cuando se le vuelve a preguntar por el pedido."""
    pie = ""
    if rastro:
        pie = f'<div class="rastro">{"<br>".join(_texto(r) for r in rastro)}</div>'
    st.markdown(f'<div class="consulta"><div class="c-p">{_e(campo)}</div>'
                f'<div class="c-v">{_e(valor)}</div>'
                f'<div class="c-m">{_texto(mensaje)}</div>{pie}</div>',
                unsafe_allow_html=True)


def organigrama(onto, rol_propio=None, categoria=None, autoridad=None):
    """
    La matriz de autoridad de Pablo, dibujada con los estilos de la aplicación.

    Antes se servía su HTML original en otra pestaña. Funcionaba, pero se veía
    que era **otra cosa**: otra tipografía, otros colores, otro sitio. Un
    organigrama que vive fuera de la aplicación se lee como documentación
    adjunta; metido dentro y con la misma piel se lee como lo que es — la parte
    del sistema que decide quién puede cerrar una incidencia.

    La estructura es la suya, sin reinterpretar: los dos puestos de nivel 1
    arriba, el CEO mandando sobre las tres direcciones, y cada área con su
    director y su mando operativo debajo. Lo único que se añade es el resalte
    del puesto de quien está mirando, que es lo que convierte una lámina en una
    respuesta a «¿y yo dónde estoy?».
    """
    if not onto:
        nota("No hay matriz de autoridad cargada, así que no hay organigrama "
             "que enseñar.", tono="espera")
        return

    roles = onto["roles"]
    area_propia = next((r["area"] for r in roles if r["rol"] == rol_propio), None)

    def tarjeta(r, propio=False):
        puede = None
        if categoria and autoridad:
            puede, _ = autoridad.puede(r["rol"], categoria, "validar", onto)
        pie = ""
        if puede is True:
            pie = '<div class="og-p og-p--si">Puede cerrar esta incidencia</div>'
        elif puede is False:
            prop, _ = autoridad.puede(r["rol"], categoria, "proponer", onto)
            pie = ('<div class="og-p">Puede proponer, no cerrar</div>' if prop
                   else '<div class="og-p og-p--no">Fuera de su área</div>')
        return (f'<div class="og-t {"og-t--propio" if propio else ""}">'
                f'<div class="og-c"><div class="og-r">{_e(r["rol"])}</div>'
                f'<div class="og-n">Nivel {_e(r["nivel"])}</div></div>'
                f'<div class="og-a">{_e(r["tipo_de_autoridad"])}</div>'
                f'<div class="og-m">{_e(r["manda_sobre"])}</div>'
                + ('<div class="og-tu">TU PUESTO</div>' if propio else "")
                + pie + '</div>')

    n1 = [r for r in roles if r["nivel"] == 1]
    areas = ["Área de Producción", "Área Comercial", "Área Financiera"]

    columnas = []
    for a in areas:
        dentro = []
        for nivel in (2, 3):
            r = next((x for x in roles if x["nivel"] == nivel and x["area"] == a),
                     None)
            if r:
                if nivel == 3:
                    dentro.append('<div class="og-flecha">manda directamente '
                                  'sobre ↓</div>')
                dentro.append(tarjeta(r, r["rol"] == rol_propio))
        columnas.append(
            f'<div class="og-col {"og-col--propia" if a == area_propia else ""}">'
            f'<div class="og-area">{_e(a)}</div>{"".join(dentro)}</div>')

    st.markdown(
        '<div class="organigrama">'
        + f'<div class="og-fila">{"".join(tarjeta(r, r["rol"] == rol_propio) for r in n1)}</div>'
        + '<div class="og-banda">El CEO ostenta el mando máximo sobre las tres '
          'direcciones departamentales</div>'
        + f'<div class="og-fila">{"".join(columnas)}</div>'
        + '</div>', unsafe_allow_html=True)

    # Lo que la matriz NO dice, dicho donde se mira la matriz.
    if not (onto or {}).get("roles"):
        return
    faltan = [r for r in roles if r["nivel"] == 3]
    st.caption(
        f'Fuente: {_e((onto or {}).get("fuente", "matriz de autoridad"))}. '
        f'Los {len(faltan)} puestos de nivel 3 proponen y no cierran: es la '
        f'regla de la que depende toda la cadena de validación.')


def mapa_organizativo(onto, clave, categoria=None, autoridad=None):
    """
    La ontología de Pablo dibujada por áreas y niveles, y clicable.

    Es la contribución de Pablo hecha visible. Un JSON con ocho roles no se lee:
    se cree o no se cree. Puesto en su rejilla —tres áreas, tres niveles— se ve
    de un vistazo por qué un administrativo puede proponer y no cerrar, que es lo
    que hay que entender antes de mirar la cadena de validación.

    Devuelve el rol elegido, o `None`. El botón del puesto elegido va en primario
    y los que no pueden ni proponer sobre esta categoría van deshabilitados: la
    imposibilidad se ve **antes** de intentarlo, en vez de después con un error.
    """
    if not onto:
        nota("No hay matriz de autoridad cargada, así que no hay organigrama que "
             "enseñar.", tono="espera")
        return None

    roles = onto["roles"]
    areas = ["Área de Producción", "Área Comercial", "Área Financiera"]
    elegido = st.session_state.get(f"org_{clave}")

    def _boton(rol, col):
        puede = None
        if categoria and autoridad:
            puede, _ = autoridad.puede(rol["rol"], categoria, "proponer", onto)
        marca = "●" if elegido == rol["rol"] else "○"
        pulsado = col.button(
            f'{marca}  {rol["rol"]}', key=f'org_{clave}_{rol["rol"]}',
            use_container_width=True, disabled=(puede is False),
            type="primary" if elegido == rol["rol"] else "secondary",
            help=(rol["manda_sobre"] if puede is not False else
                  f'{rol["rol"]} es de {rol["area"]}: esta contradicción no es '
                  f'de su área, así que no puede ni proponer.'))
        if pulsado:
            st.session_state[f"org_{clave}"] = rol["rol"]
            st.rerun()

    st.markdown('<div class="org-nivel">Nivel 1 · dirección general</div>',
                unsafe_allow_html=True)
    n1 = [r for r in roles if r["nivel"] == 1]
    cols = st.columns(max(len(n1), 1))
    for r, c in zip(n1, cols):
        _boton(r, c)

    st.markdown('<div class="org-cab">'
                # «Área de Producción» quitando sólo «Área » deja «de Producción»,
                # que en una cabecera de columna se lee como un error.
                + "".join(f"<div>{_e(a.replace('Área de ', '').replace('Área ', ''))}"
                          f"</div>" for a in areas)
                + "</div>", unsafe_allow_html=True)

    for nivel, etiqueta in ((2, "Nivel 2 · dirección de área"),
                            (3, "Nivel 3 · mando operativo")):
        st.markdown(f'<div class="org-nivel">{etiqueta}</div>',
                    unsafe_allow_html=True)
        cols = st.columns(len(areas))
        for area, c in zip(areas, cols):
            r = next((x for x in roles
                      if x["nivel"] == nivel and x["area"] == area), None)
            if r:
                _boton(r, c)
            else:
                c.caption("—")

    return elegido


def sesion_iniciada(rol, onto, categoria=None, autoridad=None):
    """Quién eres ahora mismo, y qué te deja hacer el organigrama."""
    ficha = next((r for r in (onto or {}).get("roles", []) if r["rol"] == rol), None)
    if not ficha:
        return
    puede = ""
    if categoria and autoridad:
        v, _ = autoridad.puede(rol, categoria, "validar", onto)
        p, _ = autoridad.puede(rol, categoria, "proponer", onto)
        puede = ("puede validar y cerrar" if v else
                 "puede proponer, pero no cerrar" if p else
                 "no puede intervenir en esta contradicción")
    st.markdown(
        f'<div class="org-tu"><div><div class="t-e">Sesión iniciada como</div>'
        f'<div class="t-r">{_e(ficha["rol"])}</div>'
        f'<div class="t-a">nivel {_e(ficha["nivel"])} · {_e(ficha["area"])}'
        + (f' · {_e(puede)}' if puede else "") + '</div></div></div>',
        unsafe_allow_html=True)


def cadena_de_custodia(res):
    """Los dos escalones de la decisión: quién propuso y quién validó."""
    pasos = [
        ("Propuesta", res.get("propuesta_por"),
         "Quien está en el área pero no manda sobre ella deja constancia. "
         "La decisión queda a la vista y **no cierra** la contradicción."),
        ("Validación", res.get("validada_por"),
         "Quien manda sobre el área la cierra. A partir de ahí el pedido "
         "responde con el valor decidido y no vuelve a mostrar el conflicto."),
    ]
    trozos = []
    for etiqueta, quien, explicacion in pasos:
        clase = "cp--hecho" if quien else (
            "cp--espera" if etiqueta == "Validación" and res.get("propuesta_por")
            else "")
        trozos.append(
            f'<div class="cp {clase}"><div class="cp-e">{etiqueta}</div>'
            f'<div class="cp-q">{_e(quien) if quien else "— sin hacer —"}</div>'
            f'<div class="cp-p">{_texto(explicacion)}</div></div>')
    st.markdown(f'<div class="cadena-pasos">{"".join(trozos)}</div>',
                unsafe_allow_html=True)


def lecturas_de_campo(lecturas):
    """
    Las lecturas posibles de un mismo campo, una al lado de otra.

    Se enseñan las dos en vez de elegir una porque el desacuerdo **es** el
    hallazgo: si el evaluador escogiera en silencio, convertiría una suposición
    suya en un veredicto sobre el trabajo de otro.
    """
    trozos = []
    for l in lecturas:
        manda = ", ".join(l["manda"]) or "nadie declarado"
        trozos.append(
            f'<div class="lectura"><div class="l-a">Si «{_e(l["categoria"])}» '
            f'· {_e(l["area"] or "área sin declarar")}</div>'
            f'<div class="l-m">Manda {_e(manda)}</div>'
            f'<div class="l-p">{_texto(l["por_que"])}</div></div>')
    st.markdown(f'<div class="lecturas">{"".join(trozos)}</div>',
                unsafe_allow_html=True)


# ===========================================================================
# Cabeceras y tarjetas
# ===========================================================================

def cabecera(ficha):
    clase, glifo = TONO_CONEXION.get(ficha["estado_conexion"], ("p-neutro", "○"))
    pastillas = pastilla(f"Conexión {ficha['estado_conexion']}", clase, glifo)
    if ficha.get("modulo_evaluado"):
        pastillas += " " + pastilla(ficha["modulo_evaluado"], "p-neutro", "▣")
    pastillas += " " + pastilla(f"{len(ficha['casos'])} casos", "p-neutro", "≡")
    st.markdown(
        f'<div class="hero"><div class="eyebrow">Módulo evaluado</div>'
        f'<h1>{_e(ficha["nombre"])}</h1>'
        f'<div class="meta">{_e(ficha["responsable"])}'
        + (f' · {_e(ficha["empresa"])}' if ficha.get("empresa") else "")
        + f' · {_e(ficha["conexion"])}</div>'
        f'<div style="margin-top:.6rem">{pastillas}</div></div>',
        unsafe_allow_html=True)


def franja_cifras(items):
    """
    Una banda de cifras grandes con su etiqueta. Es la misma pieza que encabeza la
    rejilla de módulos, sin la cadena de eslabones: sirve para que un recorrido
    empiece por su resultado en vez de por su primer paso.
    """
    cuerpo = "".join(
        f'<div class="f-b"><div class="f-v">{_e(v)}</div>'
        f'<div class="f-e">{_e(et)}</div></div>' for v, et in items)
    st.markdown(f'<div class="franja"><div class="franja-cifras" '
                f'style="margin-bottom:0">{cuerpo}</div></div>',
                unsafe_allow_html=True)


def franja_sistema(fichas, estados_conexion):
    """
    El estado del sistema entero, arriba del todo y de un vistazo.

    Enseña la cadena de valor tal cual está —no como debería estar— porque el
    dato que importa aquí no es cuántos módulos hay, es cuántas conexiones han
    llegado a probarse. Una conexión documentada y una probada se parecen mucho
    sobre el papel y no se parecen en nada en la práctica.
    """
    con_bateria = [f for f in fichas if f.get("casos")]
    operativos = [f for f in fichas if f.get("operativo")]
    casos = sum(len(f.get("casos") or {}) for f in fichas)
    cualitativos = sum(len(f.get("cualitativos") or []) for f in fichas)
    probadas = sum(1 for f in fichas if f.get("estado_conexion") == "probada")

    cifras = "".join(
        f'<div class="f-b"><div class="f-v">{v}</div><div class="f-e">{e}</div></div>'
        for v, e in [(f"{len(operativos)}/{len(fichas)}", "módulos evaluables"),
                     (casos, "casos diseñados"),
                     (cualitativos, "criterios cualitativos"),
                     (f"{probadas}/{len(fichas)}", "conexiones probadas")])

    eslabones = ""
    for f in fichas:
        estado = f.get("estado_conexion", "sin documentar")
        etiqueta, color, _ = estados_conexion.get(estado, ("—", "var(--tinta-3)", ""))
        _, glifo = TONO_CONEXION.get(estado, ("p-neutro", "○"))
        eslabones += (
            f'<div class="esl" style="border-top-color:{color}">'
            f'<div class="e-n">{_e(f["nombre"])}</div>'
            f'<div class="e-q">{_e(f["responsable"])}</div>'
            f'<div class="e-s" style="color:{color}">{glifo} {_e(etiqueta)}</div>'
            f'</div>')

    st.markdown(f'<div class="franja"><div class="franja-cifras">{cifras}</div>'
                f'<div class="cadena">{eslabones}</div></div>',
                unsafe_allow_html=True)


def tarjeta_modulo(ficha, columna):
    """Tarjeta de un módulo. Devuelve True si se ha pulsado su botón."""
    clase, glifo = TONO_CONEXION.get(ficha["estado_conexion"], ("p-neutro", "○"))
    with columna:
        with st.container(border=True):
            estado = (pastilla("Evaluable", "p-bien", "✓") if ficha["operativo"]
                      else pastilla("No operativo", "p-espera", "◌"))
            st.markdown(
                f'<div style="margin-bottom:.5rem">{estado} '
                f'{pastilla(ficha["estado_conexion"].capitalize(), clase, glifo)}</div>'
                f'<div class="tarjeta-nombre">{_e(ficha["nombre"])}</div>'
                f'<div class="tarjeta-quien">{_e(ficha["responsable"])}'
                + (f' · {_e(ficha["empresa"])}' if ficha.get("empresa") else "")
                + f'</div><div class="tarjeta-funcion">{_e(ficha["funcion"])}</div>'
                f'<div class="tarjeta-pie">'
                + (f'{len(ficha["casos"])} casos en la batería'
                   if ficha["casos"] else "Sin batería diseñada")
                + '</div>', unsafe_allow_html=True)
            return st.button(
                "Abrir" if ficha["operativo"] else "Ver estado",
                key=f"card_{ficha['id']}", use_container_width=True,
                type="primary" if ficha["operativo"] else "secondary")


# ===========================================================================
# Piezas del flujo de evaluación
# ===========================================================================

def selector_modo_lectura(ficha, clave):
    """
    El conmutador de la vía de lectura.

    Los modos que necesitan el modelo se enseñan siempre, aunque estén cerrados:
    lo que falta tiene que verse. Y una rama puede tener la IA vetada por una
    razón que no es técnica —los datos que maneja— así que el veto se enseña con
    su motivo, no escondiendo la opción.
    """
    est = llm.estado()
    permitida = ficha.get("ia_permitida", False)

    with st.expander("Vía de lectura de los documentos", expanded=False):
        for modo, explicacion in llm.MODOS.items():
            libre = modo == "determinista" or (est["disponible"] and permitida)
            st.markdown(f"**{modo}**{'' if libre else '  ·  no disponible aquí'} — "
                        f"{explicacion}")

        if not permitida:
            nota(f"<b>Modo IA cerrado en este módulo.</b> "
                 f"{_e(ficha.get('motivo_ia', 'Sin motivo declarado.'))}")
        elif not est["disponible"]:
            nota(f"<b>El componente de IA no está conectado.</b> {_e(est['motivo'])}")
        else:
            nota(f"<b>Conectado a {_e(est['proveedor'])} · modelo "
                 f"<code>{_e(est['modelo'])}</code>.</b> Temperatura 0, versión "
                 f"anclada y caché por contenido: el mismo documento se lee una vez "
                 f"y las siguientes salen de memoria. El juicio sigue siendo "
                 f"determinista — el modelo sólo lee.", acento=True)
            if est.get("aviso_modelo"):
                st.warning(est["aviso_modelo"])

        opciones = (list(llm.MODOS) if (est["disponible"] and permitida)
                    else ["determinista"])
        return st.radio("Modo", opciones, horizontal=True, key=f"modo_{clave}",
                        label_visibility="collapsed")


def panel_ia():
    """Estado y gasto del componente de IA, para el lateral."""
    est = llm.estado()
    if est["disponible"]:
        cuerpo = (f'<b style="color:#006300">IA conectada</b><br>'
                  f'<code>{_e(est["modelo"])}</code><br>'
                  f'{est["llamadas"]} llamada(s) · {est["cache"]} de caché'
                  + (f' · {est["esperas"]} espera(s)' if est.get("esperas") else "")
                  + (f' · <span style="color:var(--mal)">{est["errores"]} error(es)'
                     f'</span>' if est["errores"] else "")
                  + f'<br><span style="color:var(--tinta-3)">límite gratuito: '
                    f'{llm.LIMITE_POR_MINUTO}/min</span>')
        if est.get("aviso_modelo"):
            cuerpo += (f'<br><span style="color:var(--mal)">modelo sustituido — '
                       f'anclado: <code>{_e(est["modelo_anclado"])}</code></span>')
    else:
        cuerpo = '<b>IA no conectada</b><br>evaluación en modo determinista'
    st.markdown(f'<div style="font-size:.8rem;color:var(--tinta-2);line-height:1.7">'
                f'{cuerpo}</div>', unsafe_allow_html=True)


def diagnostico_modelos():
    """
    Qué modelos alcanza la clave. Va en el lateral, plegado, porque sólo hace
    falta cuando algo falla — y cuando falla, adivinar el nombre del modelo es
    exactamente lo que no hay que hacer.
    """
    if not llm.esta_disponible():
        return
    with st.expander("Modelos disponibles"):
        st.caption("Cuesta una llamada de catálogo, no de generación. Fija el que "
                   "quieras en `GEMINI_MODELO` dentro de Secrets para anclarlo sin "
                   "volver a desplegar.")
        if st.button("Consultar al proveedor", key="btn_modelos",
                     use_container_width=True):
            try:
                st.session_state["modelos"] = llm.listar_modelos()
            except llm.NoDisponible as e:
                st.error(str(e))
        for m in st.session_state.get("modelos", []):
            st.markdown(f"- `{m}`" + ("  ← en uso" if m == llm.modelo_en_uso() else ""))


VIAS_LECTURA = {
    "capa_texto": ("Texto del PDF", "p-bien", "▤"),
    "ocr": ("Reconocido por OCR", "p-acento", "◍"),
    "ninguna": ("No se ha podido leer", "p-mal", "✕"),
}


def tabla_documentos(docs, tipos, clasificar, extraer=None):
    """
    Qué ha podido leer el evaluador de cada documento, y por qué vía.

    Es la pantalla que faltaba, y faltaba en el peor sitio: sin ella, un aviso de
    «sin capa de texto» convivía con un hallazgo que citaba el pie de página del
    mismo documento —dos afirmaciones incompatibles sobre la misma hoja— y no
    había forma de saber cuál creerse. La causa era que este panel miraba `capa`,
    que sólo dice si el PDF traía texto, en vez de `legible`, que dice si el
    evaluador ha conseguido leerlo. Desde que hay OCR no son lo mismo.

    Enseña tres cosas por documento: **por dónde** ha entrado el texto, **cuánto**
    ha salido, y **qué campos** se han podido extraer. Y deja ver el texto
    reconocido tal cual, porque cuando una fecha no cuadra lo primero que hay que
    poder mirar es qué leyó exactamente la máquina.
    """
    def _tipo_de(d):
        legible = d.get("legible", d.get("capa"))
        from nucleo.clasificacion import tipo_de
        etiqueta = tipos.get(tipo_de(d, clasificar) if legible else "sin_texto", "—")
        # Si lo ha puesto el modelo, se dice. Un tipo decidido por el modelo y
        # uno decidido por la regla no valen lo mismo, y quien lea el veredicto
        # tiene derecho a distinguirlos de un vistazo.
        return etiqueta + ("  · según el modelo" if d.get("tipo_via") == "modelo"
                           else "")

    # Sin extractor de campos —la rama de auditoría no tiene ninguno— este panel
    # sólo puede decir por dónde ha entrado cada documento, y para eso una tabla
    # basta. Cuando sí lo hay, la tabla sobra: repetiría fila a fila las mismas
    # tres cifras que ya encabezan el bloque de cada documento, y lo que Íñigo
    # pidió es ver **lo que se ha sacado de ese documento**, no un resumen de
    # todos junto a él.
    if extraer is None:
        filas = []
        for d in docs:
            legible = d.get("legible", d.get("capa"))
            via = d.get("via", "capa_texto" if d.get("capa") else "ninguna")
            etiqueta, _, glifo = VIAS_LECTURA.get(via, VIAS_LECTURA["ninguna"])
            integ = d.get("integridad") or {}
            filas.append({
                "Documento": d["nombre"],
                "Lectura": f"{glifo} {etiqueta}",
                "Texto leído": (f"{len(d.get('texto') or ''):,} caracteres"
                                .replace(",", ".") if legible else "—"),
                "Páginas": (f"{integ.get('paginas_fichero') or '—'}"
                            + (f" de {integ['paginas_declaradas']}"
                               if integ.get("paginas_declaradas") else "")),
                "Identificado como": _tipo_de(d),
            })
        st.dataframe(pd.DataFrame(filas), use_container_width=True,
                     hide_index=True)

    leidos = [d for d in docs if d.get("legible", d.get("capa"))]
    porocr = [d for d in leidos if d.get("via") == "ocr"]
    ilegibles = [d for d in docs if not d.get("legible", d.get("capa"))]

    fila_kpis([
        kpi("Documentos leídos", f"{len(leidos)}/{len(docs)}",
            "con texto que el evaluador puede usar"),
        kpi("Por OCR", len(porocr), "escaneos sin capa de texto",
            acento=bool(porocr)),
        kpi("Sin leer", len(ilegibles), "no producen «sin incidencias»"),
    ])

    if ilegibles:
        st.error("**No se ha podido leer:** "
                 + ", ".join(d["nombre"] for d in ilegibles)
                 + ". Un documento escaneado que no se lee no produce «sin "
                   "incidencias»: produce «no se ha podido comprobar», y el "
                   "veredicto las separa.")
        for d in ilegibles:
            for f in (d.get("fallos_lectura") or []):
                st.caption(f"· {d['nombre']}: {f}")

    if not leidos or extraer is None:
        return

    CAMPOS_LEIDOS = [("fecha_emision", "Fecha de firma"),
                     ("fecha_inicio", "Fecha de inicio"),
                     ("anios_pactados", "Plazo (años)"),
                     ("fecha_caducidad", "Fecha de vencimiento"),
                     ("prorroga_tipo", "Prórroga"),
                     ("antelacion", "Preaviso"),
                     ("familia", "Familia documental"),
                     ("direccion_objeto", "Cadena documental")]

    st.markdown("**Qué ha sacado el evaluador de cada documento**")
    st.caption("Un bloque por documento, con lo que ha podido leer de él y lo que "
               "no. Un «no lo ha encontrado» **no acusa al módulo de nada**: es un "
               "límite de esta lectura, y el veredicto lo declara como tal en vez "
               "de contarlo contra quien escribió el módulo.")

    for d in leidos:
        via = d.get("via", "capa_texto")
        etiqueta, _tono, glifo = VIAS_LECTURA.get(via, VIAS_LECTURA["ninguna"])
        integ = d.get("integridad") or {}
        campos = {}
        if extraer is not None:
            try:
                campos = extraer(d["texto"])
            except Exception:
                campos = {}

        filas, encontrados = [], 0
        for clave, titulo in CAMPOS_LEIDOS:
            v = campos.get(clave)
            if clave == "antelacion" and isinstance(v, dict):
                v = f"{v['cantidad']} {v['unidad']} ({v['dias']} días)"
            vacio = v in (None, "", "no_consta", {}, [])
            encontrados += not vacio
            filas.append({"Campo": titulo,
                          "Lo que ha leído el evaluador":
                              "— no lo ha encontrado —" if vacio else str(v)})

        cabecera = (f"{d['nombre']}  ·  {encontrados} de {len(CAMPOS_LEIDOS)} "
                    f"campos leídos")
        with st.expander(cabecera, expanded=len(leidos) <= 3):
            c1, c2, c3, c4 = st.columns(4)
            c1.markdown(f"**Lectura**  \n{glifo} {etiqueta}")
            c2.markdown(f"**Texto**  \n"
                        f"{len(d.get('texto') or ''):,}".replace(",", ".")
                        + " caracteres")
            c3.markdown("**Páginas**  \n"
                        + f"{integ.get('paginas_fichero') or '—'}"
                        + (f" de {integ['paginas_declaradas']}"
                           if integ.get("paginas_declaradas") else ""))
            c4.markdown(f"**Identificado como**  \n{_tipo_de(d)}")

            st.dataframe(pd.DataFrame(filas), use_container_width=True,
                         hide_index=True)

            if campos.get("ambiguedades"):
                st.warning("**No se ha elegido entre varios valores posibles:** "
                           + " · ".join(campos["ambiguedades"])
                           + ". Ante dos candidatos el evaluador se abstiene: "
                             "acertar la mayoría de las veces no sirve cuando "
                             "quien lee el veredicto no sabe cuál de las veces le "
                             "ha tocado.")

            for clave, titulo in (("cita_duracion", "duración"),
                                  ("cita_prorroga_tipo", "prórroga"),
                                  ("cita_emision", "fecha de firma")):
                if campos.get(clave):
                    st.caption(f"Cláusula de {titulo}: «"
                               + str(campos[clave])[:260].strip() + "…»")

            if via == "ocr":
                st.caption("Leído por OCR: lo que se compara con el módulo es una "
                           "lectura contra otra lectura, y el veredicto lo dice.")

            st.markdown("**Texto reconocido**")
            st.text_area("Texto reconocido", (d.get("texto") or "")[:20000],
                         height=220, key=f"txt_{d['nombre']}",
                         label_visibility="collapsed")
            if len(d.get("texto") or "") > 20000:
                st.caption(f"Se muestran los primeros 20.000 de "
                           f"{len(d['texto']):,} caracteres.".replace(",", "."))


def panel_contradicciones(datos, esperados, ctx):
    """
    Una contradicción por bloque, con los dos hechos enfrentados.

    Nace de una queja justa de Íñigo: «lo de los archivos JSON no me gusta, me
    parece mucho menos visual». Tenía razón a medias. La exportación nunca se
    enseña —se elige de un desplegable y la app pinta tablas—, pero una tabla de
    hechos con una columna «Activo: sí / sí» esconde justo lo que hay que ver.

    Aquí se ve. Los dos documentos dicen cosas distintas sobre el mismo campo, uno
    al lado del otro, con el fragmento que lo sostiene y quién decidió. Y el fallo
    del caso 7 —el valor descartado sigue vivo después de que una persona eligiera
    el otro— deja de ser una fila y pasa a ser una pastilla roja debajo de la
    decisión que debería haberlo apagado.

    Es el mismo movimiento que el panel por documento de la rama de vigencia: el
    sistema no enseña lo que ha recibido, enseña **lo que ha entendido**.
    """
    if not esperados:
        st.info("Ningún campo tiene dos documentos que digan cosas distintas: "
                "no hay contradicción que derivar de estos hechos.")
        return

    por_id = {h["id"]: h for h in datos["hechos"]}
    emitidas = {}
    for c in datos["contradicciones"]:
        emitidas[frozenset({c["hecho_a"], c["hecho_b"]})] = c

    st.markdown("**Qué ha encontrado el evaluador por su cuenta**")
    st.caption("Un bloque por contradicción, derivada de los hechos **sin mirar** "
               "la tabla que emite el módulo. Sólo después se compara.")

    for e in esperados:
        ids = sorted(e["hechos"])
        hechos = [por_id.get(i, {}) for i in ids]
        emitida = emitidas.get(frozenset(e["hechos"]))
        resol = (emitida or {}).get("resolucion")

        cabecera = f"{e['campo']}  ·  {' vs '.join(str(v) for v in e['valores'])}"
        with st.expander(cabecera, expanded=True):
            fila_kpis([
                kpi("¿La ve el módulo?", "Sí" if emitida else "NO",
                    "se compara por los hechos que señala, no por el campo",
                    acento=not emitida),
                kpi("Severidad declarada",
                    (emitida or {}).get("severidad") or "—",
                    (emitida or {}).get("metodo") or "sin método declarado"),
                kpi("¿Ha decidido alguien?", "Sí" if resol else "No",
                    (resol or {}).get("revisor") or "sin revisión registrada"),
            ])

            cols = st.columns(len(hechos))
            for col, h in zip(cols, hechos):
                gana = bool(resol) and _mismo_texto(resol.get("valor"), h.get("valor"))
                if resol:
                    etiqueta = "Confirmado" if gana else "Descartado"
                    tono = "p-bien" if gana else "p-mal"
                else:
                    etiqueta, tono = "Sin decidir", "p-neutro"
                col.markdown(
                    f"<div class='p {tono}'>{'✓' if gana else '·'} {etiqueta}</div>",
                    unsafe_allow_html=True)
                col.markdown(f"**{h.get('valor')}**")
                col.caption(f"{h.get('documento') or '—'}  ·  hecho #{h.get('id')}")
                if h.get("etiqueta"):
                    col.caption(f"«{h['etiqueta']}»")
                col.markdown(
                    f"Estado del hecho: **{'activo' if h.get('activo') else 'inactivo'}**")
                if h.get("evidencia"):
                    col.caption("Fragmento: " + str(h["evidencia"])[:220])

            if resol:
                st.caption(
                    f"Decidido por **{resol.get('revisor') or 'sin identificar'}**"
                    + (f" el {resol['momento']}" if resol.get("momento") else "")
                    + f" · se queda con «{resol.get('valor')}»"
                    + (" · rol identificado" if resol.get("revisor_rol_id")
                       else " · **el rol no se identifica**: el rastro apunta a un "
                            "cargo, no a una persona"))

                # El caso 7, hecho visible. Es el único fallo abierto de esta rama
                # y en la tabla de hechos no se ve: son dos «sí» en una columna.
                vivos = [h for h in hechos
                         if h.get("activo")
                         and not _mismo_texto(resol.get("valor"), h.get("valor"))]
                if vivos:
                    st.error(
                        "**El valor descartado sigue activo.** Una persona eligió "
                        f"«{resol.get('valor')}», y «{vivos[0].get('valor')}» "
                        "continúa marcado como vigente. Quien consulte los hechos "
                        "del pedido recupera los dos sin saber cuál ganó, salvo "
                        "que atraviese la tabla de resoluciones. Conservar el "
                        "valor descartado es correcto; no marcarlo, no.")
                else:
                    st.success("El valor descartado queda marcado como tal: la "
                               "consulta posterior recupera una sola verdad.")


def _mismo_texto(a, b):
    from nucleo.texto import plano
    return plano(a) == plano(b) and a is not None


def panel_cambios(antes, despues, comparar):
    """
    Qué ha pasado entre dos exportaciones del mismo pedido.

    Tres columnas y en este orden, que no es casual: primero lo que cambió,
    después **lo que no debía cambiar**, y al final lo que se perdió. La segunda
    columna es la que nadie mira y la que decide si una decisión se puede
    auditar dentro de seis meses: la resolución se pone ENCIMA de la evidencia,
    nunca en su lugar.
    """
    c = comparar(antes, despues)

    st.markdown("**Qué ha cambiado entre las dos exportaciones**")

    perdidas = c["resoluciones_retiradas"] + [x["contradiccion"]
                                              for x in c["detalle_cambios"]]
    intactos = (c["hechos_alterados"] + c["hechos_desaparecidos"]
                + c["contradicciones_alteradas"]
                + c["contradicciones_desaparecidas"])
    fila_kpis([
        kpi("Decisiones nuevas", len(c["resoluciones_nuevas"]),
            "alguien ha resuelto", acento=bool(c["resoluciones_nuevas"])),
        kpi("Evidencia tocada", len(intactos),
            "hechos o contradicciones que han cambiado"),
        kpi("Decisiones perdidas", len(perdidas),
            "ya no aparecen en la exportación"),
    ])

    for i in c["resoluciones_nuevas"]:
        st.success(f"**Contradicción {i}:** aparece una decisión que antes no "
                   f"estaba. Eso es lo que tenía que pasar.")

    for cambio in c["detalle_cambios"]:
        a, d = cambio["antes"], cambio["despues"]
        st.error(
            f"**Contradicción {cambio['contradiccion']}: la decisión anterior ya "
            f"no está.** Antes constaba «{a['revisor']}» con el valor "
            f"«{a['valor']}»; ahora consta «{d['revisor']}» con «{d['valor']}», y "
            f"de la primera no queda rastro en la exportación. Conservar el valor "
            f"descartado está bien; perder **quién había decidido antes** deja sin "
            f"auditar la parte que más importa: que hubo un desacuerdo entre dos "
            f"personas y cómo se resolvió.")

    if c["hechos_desactivados"]:
        st.success(f"Hechos que pasan a inactivos: {c['hechos_desactivados']}. El "
                   f"valor descartado queda marcado como descartado, que es "
                   f"exactamente la corrección que pedía el caso 7.")
    if c["hechos_reactivados"]:
        st.warning(f"Hechos que vuelven a activarse: {c['hechos_reactivados']}. "
                   f"Conviene saber quién y por qué.")

    if intactos:
        st.error(
            f"**La evidencia ha cambiado al resolver.** Hechos alterados: "
            f"{c['hechos_alterados'] or '—'} · desaparecidos: "
            f"{c['hechos_desaparecidos'] or '—'} · contradicciones alteradas: "
            f"{c['contradicciones_alteradas'] or '—'} · desaparecidas: "
            f"{c['contradicciones_desaparecidas'] or '—'}. Una decisión se pone "
            f"encima de la evidencia, no en su lugar: si la evidencia se mueve, "
            f"el veredicto se apoya en algo que ya no existe.")
    else:
        st.info("La evidencia no se ha movido: los mismos hechos con los mismos "
                "valores y las mismas contradicciones detectadas. La decisión se "
                "ha puesto encima, no en su lugar.")

    if c["contradicciones_nuevas"]:
        st.caption(f"Contradicciones que no estaban antes: "
                   f"{c['contradicciones_nuevas']}. Puede ser un documento nuevo, "
                   f"o el módulo detectando algo que antes se le pasó.")


def editor(registros, rama, clave):
    """
    Enseña lo que el intérprete ha entendido y deja corregirlo antes de puntuar.
    Las columnas salen de `rama.COLUMNAS`, así que la interfaz no sabe nada del
    módulo concreto que está mostrando.
    """
    if not registros:
        return []
    base = pd.DataFrame([rama.a_fila(r) for r in registros])
    config = {}
    for _, etiqueta, tipo, opciones in rama.COLUMNAS:
        if etiqueta not in base.columns:
            continue
        if tipo == "opcion":
            config[etiqueta] = st.column_config.SelectboxColumn(options=opciones)
        elif tipo == "bool":
            config[etiqueta] = st.column_config.CheckboxColumn()
    editadas = st.data_editor(base, num_rows="dynamic", use_container_width=True,
                              hide_index=True, key=clave, column_config=config)
    salida = []
    for _, f in editadas.iterrows():
        try:
            r = rama.de_fila(f)
        except Exception:
            continue
        if r.get("campo") or r.get("id_documento"):
            salida.append(r)
    return salida


def bloque_procedencia(procedencias, modo):
    """
    Qué dato lo ha puesto una regla y cuál un modelo — y cuál ha rechazado el
    evaluador.

    Sin esto, el modo asistido sería una caja negra justo donde más falta hace
    verla: un veredicto que se apoya en una fecha leída por un modelo tiene que
    poder decir que esa fecha la leyó un modelo. Y cuando el modelo devuelve algo
    que no encaja con el esquema de la rama —un campo inventado, una fecha que no
    es una fecha— el valor no entra: se descarta y se enseña descartado.
    """
    if modo == "determinista" or not procedencias:
        return

    filas, descartes, sin_anclar = [], [], []
    for documento, campos in sorted(procedencias.items()):
        for campo, origen in sorted(campos.items()):
            if origen.startswith("modelo (descartado"):
                descartes.append({"Documento": documento, "Campo": campo,
                                  "Motivo del descarte": origen.split(": ", 1)[-1]
                                                              .rstrip(")")})
            elif "sin anclaje verificable" in origen:
                # Ni aceptado del todo ni descartado: leído del PDF sobre
                # un documento del que no hay texto contra el que
                # comprobar la cita. Se usa para leer y no puntúa contra
                # el compañero, así que va en su propia lista.
                sin_anclar.append({"Documento": documento, "Campo": campo,
                                   "Lo ha puesto": origen})
            else:
                filas.append({"Documento": documento, "Campo": campo,
                              "Lo ha puesto": origen})

    with st.expander(f"Procedencia de cada dato · lectura en modo {modo}",
                     expanded=bool(descartes)):
        st.caption("Un veredicto que se apoya en un dato leído por un modelo tiene "
                   "que poder decirlo. La regla manda siempre que encuentra el "
                   "valor; el modelo sólo rellena huecos.")
        del_modelo = sum(1 for f in filas if f["Lo ha puesto"] == "modelo")
        fila_kpis([
            kpi("Datos por regla", sum(1 for f in filas if f["Lo ha puesto"] == "regla"),
                "deterministas y reproducibles"),
            kpi("Datos por modelo", del_modelo, "leídos por el modelo",
                acento=bool(del_modelo)),
            kpi("Descartados", len(descartes), "no han superado un control"),
            kpi("Sin anclaje verificable", len(sin_anclar),
                "no puntúan contra el módulo", acento=bool(sin_anclar)),
        ])
        if sin_anclar:
            st.warning(
                f"**{len(sin_anclar)} valor(es) leídos del PDF que no se "
                f"han podido comprobar.** El modelo ha leído estas páginas "
                f"por su cuenta y del documento no hay texto reconocido "
                f"contra el que verificar la cita. No falta la cita: falta "
                f"el patrón contra el que medirla. Se usan para leer el "
                f"documento y **no puntúan contra el módulo** — aceptarlos "
                f"como verificados sería llamar comprobado a lo que nadie "
                f"ha comprobado.")
            st.dataframe(pd.DataFrame(sin_anclar),
                         use_container_width=True, hide_index=True)
        if descartes:
            # Tres controles distintos, y conviene no confundirlos al leerlos: el
            # primero mira la forma del dato, el segundo si el documento lo dice y
            # el tercero si el documento se contradice. Sólo el segundo y el
            # tercero hablan de si el valor es CIERTO.
            CONTROLES = [
                ("no aparece en el documento", "Anclaje",
                 "el fragmento que el modelo cita para sostener el valor no está "
                 "en el texto. El valor no entra aunque fuese correcto: lo que "
                 "no se puede comprobar no se puede afirmar."),
                ("daría", "Aritmética",
                 "el valor no cuadra con los otros datos del propio documento."),
                ("posterior", "Aritmética",
                 "el valor no cuadra con los otros datos del propio documento."),
            ]
            for f in descartes:
                m = f["Motivo del descarte"]
                f["Control"] = next((n for clave, n, _ in CONTROLES if clave in m),
                                    "Esquema")
            st.warning(
                "**Valores que el modelo propuso y el evaluador no ha aceptado.** "
                "No es un fallo del módulo evaluado ni cuenta contra él: es el "
                "evaluador negándose a sostener un dato que no puede comprobar. "
                "Un valor sin respaldo circulando por el núcleo es peor que un "
                "hueco, porque el hueco se ve y el otro no.")
            st.dataframe(pd.DataFrame(descartes)[
                ["Documento", "Campo", "Control", "Motivo del descarte"]],
                use_container_width=True, hide_index=True)
            st.caption("**Esquema** — el valor no tenía la forma declarada. "
                       "**Anclaje** — la cita que lo sostenía no está en el "
                       "documento. **Aritmética** — contradice a los demás datos "
                       "del mismo documento.")
        if filas:
            st.dataframe(pd.DataFrame(filas), use_container_width=True,
                         hide_index=True)


def bloque_contraste(ficha, ev):
    c = ev["contraste"]
    uni, unis = ficha["unidad"]
    st.subheader("Contraste independiente")
    st.caption("El evaluador calcula el resultado correcto leyendo los documentos. "
               "Las cifras siguientes no proceden del módulo evaluado.")

    fila_medidores([
        medidor("Exhaustividad", c["exhaustividad"],
                f"de {unis} que el evaluador determina por su cuenta"),
        medidor("Precisión", c["precision"],
                "de lo emitido se sostiene documentalmente"),
    ])
    fila_kpis([
        kpi("Calculado por el evaluador", c["n_esperados"], "de forma independiente"),
        kpi("Emitido por el módulo", c["n_reportados"], "registros interpretados"),
    ])

    if ev.get("tabla_contraste"):
        st.dataframe(pd.DataFrame(ev["tabla_contraste"]),
                     use_container_width=True, hide_index=True)
        st.caption("Señalar la unidad correcta no basta: si lo emitido cita valores "
                   "que contradicen los documentos, no cuenta como acierto.")

    if c["omitidas"]:
        st.error("No reportado por el módulo: " + _listar(c["omitidas"]))
    if c["con_error"]:
        st.error("Reportado con valores que contradicen los documentos: "
                 + "; ".join(f"{_nombre(m['esperado'])} {m['motivo']}"
                             for m in c["motivos"]))
    if c["falsas"]:
        st.error("Emitido sin respaldo documental: " + _listar(c["falsas"]))
    if c["duplicadas"]:
        st.warning("Emitido más de una vez: " + _listar(c["duplicadas"]))


def _nombre(x):
    return x.get("etiqueta") or x.get("id_documento") or x.get("campo") or "—"


def _listar(xs):
    return ", ".join(_nombre(x) for x in xs)


def bloque_hallazgos(ev):
    if not ev.get("hallazgos"):
        return
    st.subheader("Hallazgos de cobertura")
    st.caption("No puntúan en la batería. O son comprobaciones que el módulo no "
               "realiza —y no hacer algo no equivale a hacerlo mal— o son "
               "observaciones sobre el dato que viaja aguas abajo.")
    for h in ev["hallazgos"]:
        with st.expander(h["titulo"], expanded=True):
            st.write(h["detalle"])
            st.markdown(f"**Por qué importa:** {h['porque_importa']}")
            if h.get("tabla"):
                st.dataframe(pd.DataFrame(h["tabla"]), use_container_width=True,
                             hide_index=True)


def bloque_casos(ficha, ev):
    st.subheader("Resultado caso a caso")
    r = B.resumen(ev["casos"])
    barra_bateria(r)

    origen = ficha.get("origen_casos", {})
    filas = []
    for n, caso in sorted(ev["casos"].items()):
        clase, glifo, palabra = TONO_CASO[caso["resultado"]]
        marca = (f'<span class="origen">· {_e(origen[n])}</span>'
                 if n in origen else "")
        pie = ""
        if caso.get("requiere"):
            pie = (f'<div class="requiere">Para ejercitarlo hace falta: '
                   f'{_e(caso["requiere"])}</div>')
        elif caso.get("evidencia"):
            pie = (f'<div class="requiere">Evidencia: {_e(caso["evidencia"])}</div>')

        # Esperado y observado, uno al lado del otro. La observación explica el
        # porqué; esto deja ver la comparación sin leerla.
        desglose = ""
        if caso.get("esperado") and caso.get("observado"):
            desglose = (f'<div class="desglose">'
                        f'<div><span>Esperado</span>{_e(caso["esperado"])}</div>'
                        f'<div><span>Observado</span>{_e(caso["observado"])}</div>'
                        f'</div>')

        # La severidad sólo se enseña donde significa algo: en un fallo. Un caso
        # pendiente o no aplicable no tiene fallo que graduar, y pintarle un riesgo
        # lo haría parecer un problema del módulo.
        sev = PL.severidad_de(ficha, n)
        marca_sev = ""
        if caso["resultado"] == "no_pasa" and sev in B.SEVERIDADES:
            nombre, _, color = B.SEVERIDADES[sev]
            marca_sev = (f'<div class="sev" style="color:{color};'
                         f'border-color:{color}33">{_e(nombre)}</div>')

        filas.append(
            f'<div class="caso caso--{caso["resultado"]}">'
            f'<div class="n">{n}</div><div class="cuerpo">'
            f'<div class="titulo">{_e(ficha["casos"][n])}{marca}</div>'
            f'<div class="obs">{_e(caso["observacion"])}</div>{desglose}{pie}</div>'
            f'<div>{pastilla(palabra, clase, glifo)}{marca_sev}</div></div>')
    st.markdown("".join(filas), unsafe_allow_html=True)

    st.caption("**Pendiente** es un caso que aplica a estos datos y al que le falta "
               "algo que puedo conseguir sin cambiar de pedido. **No aplica** es un "
               "caso que mide una situación que este conjunto no contiene: no dice "
               "nada del módulo, dice qué le falta al banco de pruebas. Ninguno de "
               "los dos entra en la tasa de acierto.")

    return pd.DataFrame(PL.filas(ficha, ev))


def bloque_evidencia(rama, clave):
    """
    Los casos de alcance «módulo» no se deducen de la salida pegada: o el módulo
    tiene esa propiedad o no la tiene, y eso vale para todos sus pedidos. Se
    declaran aquí, y el veredicto dice de dónde sale el juicio — si no, el
    resultado no sería verificable por nadie más.
    """
    evidencias = dict(getattr(rama, "EVIDENCIAS", {}) or {})
    if not evidencias:
        return {}
    with st.expander("Evidencia sobre el módulo · casos que no se leen de la salida",
                     expanded=False):
        st.caption("Estos casos no dependen del pedido concreto que estés evaluando. "
                   "Se comprueban una vez sobre el módulo y el resultado vale para "
                   "todos sus pedidos.")
        salida = {}
        for n, e in sorted(evidencias.items()):
            st.markdown(f"**Caso {n} · {rama.FICHA['casos'][n]}**")
            st.caption(e["pregunta"] + "  ·  Cómo comprobarlo: " + e["como_comprobarlo"])
            constatado = st.checkbox("Constatado", value=e.get("constatado", False),
                                     key=f"ev_{clave}_{n}")
            nota_txt = st.text_area("Qué se ha observado", value=e.get("nota", ""),
                                    key=f"evn_{clave}_{n}", height=90)
            origen = st.text_input("De dónde sale esta evidencia",
                                   value=e.get("origen", ""), key=f"evo_{clave}_{n}")
            salida[n] = {**e, "constatado": constatado, "nota": nota_txt,
                         "origen": origen}
        return salida


def bloque_requisitos(ficha, er):
    """Lo que hay que pedir para poder ejercitar la batería entera."""
    if not er.get("requisitos"):
        return
    st.subheader("Qué falta para ejercitar la batería completa")
    st.caption("Ninguno de estos puntos es un defecto del módulo: son datos que el "
               "banco de pruebas todavía no tiene. Esta lista es la que hay que "
               "mandarle al compañero.")
    st.dataframe(pd.DataFrame([{
        "Caso": q["caso"], "Título": ficha["casos"].get(q["caso"], ""),
        "Estado": B.TEXTO[q["estado"]], "Qué haría falta": q["requiere"],
    } for q in er["requisitos"]]), use_container_width=True, hide_index=True)


def bloque_veredicto(er):
    st.subheader("EvaluationResult")
    st.write(er["valoracion"])
    if er["aspectos"]:
        st.markdown("**Aspectos a mejorar**")
        for i, a in enumerate(er["aspectos"], 1):
            etq = B.ETIQUETA_CASO[a["estado"]]
            with st.expander(f"{i}.  {a['titulo']}   ·   caso {a['caso']} ({etq})"):
                st.write(a["detalle"])
                st.markdown(f"**Corrección propuesta:** {a['correccion']}")
    else:
        st.success("No se han emitido aspectos a mejorar.")


# ===========================================================================
# Panel de jueces
# ===========================================================================

def _tabla_criterios(panel):
    filas = []
    for c in panel["criterios"]:
        _, glifo, palabra = TONO_CRITERIO[c["veredicto"]]
        filas.append({
            "Criterio": c["titulo"],
            "Veredicto": f"{glifo} {palabra}",
            "Acuerdo": f"{int(c['acuerdo'] * 100)}%",
            **{p: f"{J.GLIFO[v['veredicto']]} {J.TEXTO[v['veredicto']]}"
               for p, v in zip(panel["perspectivas"], c["votos"])},
        })
    return pd.DataFrame(filas)


def _panel_criterios(ficha, evidencia, clave):
    """
    Los criterios que ninguna regla alcanza, sometidos a un panel de jueces.

    Se enseña siempre, incluso cuando no puede ejecutarse: un criterio diseñado y
    cerrado dice qué se podría medir y por qué hoy no se mide. Lo que nunca se
    hace es inventar un resultado para rellenar el hueco.
    """
    criterios = ficha.get("cualitativos") or []
    if not criterios:
        return None

    st.markdown("**Criterios cualitativos · panel de jueces**")
    st.caption("Lo que ninguna regla puede comprobar: si la salida es accionable, "
               "si justifica lo que afirma, si distingue lo que sabe de lo que "
               "supone. Tres jueces independientes con lentes declaradas, "
               "temperatura 0 y unanimidad obligatoria para puntuar. Estos "
               "criterios se informan aparte y no alteran las métricas "
               "deterministas.")

    permitido = ficha.get("panel_permitido", False)
    est = llm.estado()

    if not permitido:
        nota(f"<b>Panel cerrado en este módulo.</b> "
             f"{_e(ficha.get('motivo_panel', 'Sin motivo declarado.'))}")
    elif not est["disponible"]:
        nota(f"<b>El componente de IA no está conectado.</b> {_e(est['motivo'])} "
             f"Los criterios quedan diseñados y sin ejecutar.")

    with st.expander(f"Los {len(criterios)} criterios y por qué están en la batería"):
        for c in criterios:
            st.markdown(f"**{c['titulo']}**  \n{c['pregunta']}")
            st.caption(f"Por qué importa: {c['porque_importa']}")

    if not (permitido and est["disponible"]):
        return None

    guardado = st.session_state.get(f"panel_{clave}")
    if guardado is None:
        c = J.coste(criterios, evidencia)
        st.caption(f"Coste: **{c['nuevas']} llamada(s)** — un juez, una llamada, "
                   f"con los {len(criterios)} criterios de golpe. "
                   + (f"{c['en_cache']} sale(n) de caché. " if c["en_cache"] else "")
                   + f"El nivel gratuito da {llm.LIMITE_POR_MINUTO} peticiones por "
                     f"minuto, así que el sistema espera entre llamadas si hace "
                     f"falta: puede tardar unos segundos.")
        if not st.button("Convocar al panel", key=f"btn_panel_{clave}"):
            return None
        with st.spinner("Los jueces están leyendo la salida… "
                "(el sistema espera entre llamadas para no agotar la cuota)"):
            try:
                guardado = J.evaluar_panel(criterios, evidencia)
            except llm.NoDisponible as e:
                st.error(f"El panel no ha podido ejecutarse: {e}")
                return None
        st.session_state[f"panel_{clave}"] = guardado

    panel = guardado
    f = panel.get("fleiss") or {}
    fila_kpis([
        kpi("Criterios con acuerdo", f"{panel['puntuables']}/{panel['total']}",
            f"regla: {panel['regla']}"),
        kpi("Cumple", panel["cumple"],
            f"{panel['tasa']}% de los que puntúan" if panel["tasa"] is not None
            else "sin criterios puntuables", acento=True),
        kpi("En discrepancia", panel["discrepancia"], "requieren arbitraje"),
        kpi("κ de Fleiss",
            f["kappa"] if f.get("kappa") is not None else "—",
            f.get("lectura", "no definida")),
    ])

    st.dataframe(_tabla_criterios(panel), use_container_width=True, hide_index=True)

    for c in panel["criterios"]:
        _, glifo, palabra = TONO_CRITERIO[c["veredicto"]]
        with st.expander(f"{glifo}  {c['titulo']}   ·   {palabra}"
                         f"   ·   acuerdo {int(c['acuerdo'] * 100)}%"):
            st.write(c["justificacion"] or "—")
            if c["cita"]:
                st.markdown("**Se apoya en:**")
                st.code(c["cita"], language=None)
            if c["veredicto"] == "discrepancia":
                st.warning(f"El panel no coincide ({', '.join(c['discrepan'])}). "
                           f"El criterio no se resuelve por mayoría: queda "
                           f"declarado. {c['requiere']}")
            st.caption(f"Por qué importa: {c['porque_importa']}")
            st.markdown("**Voto por voto**")
            for p, v in zip(panel["perspectivas"], c["votos"]):
                st.markdown(f"- *{p}* → **{J.TEXTO[v['veredicto']]}** — "
                            f"{v['justificacion'] or '—'}")

    if f.get("kappa") is not None:
        nota(f"<b>κ = {f['kappa']}</b> ({_e(f['lectura'])}). El acuerdo bruto es "
             f"{int(f['acuerdo_bruto'] * 100)}%, pero {int(f['esperado_por_azar'] * 100)}% "
             f"saldría solo por cómo se reparten los votos; kappa descuenta esa "
             f"parte. Un panel que dijera «cumple» a todo tendría acuerdo perfecto "
             f"y κ = 0: no estaría discriminando nada.", acento=True)
    elif f.get("motivo"):
        nota(_e(f["motivo"]))

    return panel


# ===========================================================================
# Informe redactado
# ===========================================================================

def bloque_evolucion(ficha, er, ev, clave):
    """
    Qué ha cambiado desde la última evaluación registrada.

    Es la mitad que faltaba para poder decir que la evaluación produce aprendizaje
    y no sólo medida. Un fallo detectado demuestra que el evaluador discrimina; un
    fallo detectado, comunicado y **después corregido**, con el cambio medido por
    el mismo banco que lo encontró, demuestra que ha servido para algo.
    """
    hist = H.leer(ficha["id"])
    anterior = hist[-1] if hist else None
    comp = H.comparar(anterior, H.instantanea(ficha, er, ev), ficha)

    st.subheader("Evolución")
    if comp and (comp["mejoras"] or comp["regresiones"]):
        for m in comp["mejoras"]:
            st.success(f"**Caso {m['caso']} · {_e(m['titulo'])}** — "
                       f"{H.TEXTO_CAMBIO[m['cambio']]}")
        for r in comp["regresiones"]:
            st.error(f"**Caso {r['caso']} · {_e(r['titulo'])}** — "
                     f"{H.TEXTO_CAMBIO[r['cambio']]}")
        if comp["deltas"]:
            fila_kpis([kpi(k.capitalize(),
                           f"{d['antes']} → {d['ahora']}",
                           f"{'+' if d['delta'] > 0 else ''}{d['delta']}",
                           acento=d["delta"] > 0)
                       for k, d in sorted(comp["deltas"].items())])
    st.caption(H.texto_evolucion(comp, ficha["nombre"]))

    c1, c2 = st.columns([2, 1])
    nota_txt = c1.text_input("Nota de esta evaluación (opcional)",
                             key=f"nota_{clave}",
                             placeholder="p.ej. tras la corrección del is_active")
    if c2.button("Registrar esta evaluación", key=f"btn_hist_{clave}",
                 use_container_width=True):
        H.registrar(ficha, er, ev, nota_txt)
        st.rerun()
    st.caption("Registrar es afirmar que esta evaluación cuenta. Se hace a mano a "
               "propósito: si el historial se llenara de pruebas a medias, el "
               "antes/después dejaría de significar nada.")

    if hist:
        with st.expander(f"Historial completo · {len(hist)} evaluación(es) registradas"):
            st.dataframe(pd.DataFrame([{
                "Fecha": x["fecha"], "Evaluado": x["sujeto"],
                "Tasa": f"{x['metricas']['tasa']}%",
                "Cobertura": f"{x['metricas']['cobertura']}%",
                "Exhaustividad": f"{x['metricas']['exhaustividad']}%",
                "Precisión": f"{x['metricas']['precision']}%",
                "Nota": x.get("nota", "")} for x in hist]),
                use_container_width=True, hide_index=True)
            st.download_button("Descargar el historial (Markdown)",
                               H.a_markdown(ficha, hist).encode("utf-8"),
                               file_name=f"historial_{ficha['id']}.md",
                               mime="text/markdown", key=f"dl_hist_{clave}",
                               use_container_width=True)
    return comp


def bloque_asesor(ficha, er, ev, evidencia, clave, nombre):
    """
    El último eslabón: qué hacer con lo que la evaluación ha encontrado.

    Aquí se juntan las dos mitades. Los fallos deterministas dicen qué está mal
    con evidencia dura; el panel de jueces dice si la salida falla en algo que
    ninguna regla mide. El asesor recibe las dos cosas y produce lo único que no
    sale de ninguna de ellas por separado: un diagnóstico y un orden.

    El panel ya no tiene bloque propio. Su resultado entra aquí porque ésa es su
    función: alimentar el consejo, no vivir en una tabla al lado.
    """
    st.subheader("Qué mejorar")
    st.caption("El veredicto ya está calculado. Esto no lo cambia: lo interpreta. "
               "Agrupa por causa, cruza lo que miden las reglas con lo que sólo "
               "puede juzgarse leyendo, y ordena por lo que más daño hace aguas "
               "abajo. Cada recomendación va anclada al caso que la sostiene.")

    r = B.resumen(ev["casos"])
    if not (r["no_pasa"] or r["pendiente"]):
        st.success("Todos los casos con evidencia se superan. No hay nada que "
                   "recomendar sobre esta ejecución: lo que queda es ampliar el "
                   "banco de pruebas.")
        return None

    # 1 — lo cualitativo, si la rama lo permite y hay IA
    panel = _panel_criterios(ficha, evidencia, clave)

    # 2 — el consejo
    guardado = st.session_state.get(f"asesor_{clave}")
    if guardado is None:
        est = llm.estado()
        if est["disponible"]:
            c = AS.coste(ficha, er, ev, panel)
            st.caption("Coste: 1 llamada." if c["nuevas"] else
                       "Coste: 0 llamadas, este consejo ya está en caché.")
        if not st.button("Pedir el plan de mejora", key=f"btn_asesor_{clave}",
                         type="primary"):
            return panel
        with st.spinner("Cruzando fallos y criterios…"):
            guardado = AS.aconsejar(ficha, er, ev, panel)
        st.session_state[f"asesor_{clave}"] = guardado

    res = guardado
    if res.get("aviso"):
        st.warning(res["aviso"])

    if res["origen"] == "modelo":
        nota("<b>Recomendaciones sobre el veredicto ya calculado.</b> El modelo no "
             "ve los documentos: sólo casos, severidades y hallazgos. Y cada "
             "recomendación tiene que citar un caso fallido o pendiente — si no lo "
             "cita, se descarta entera en vez de corregirla.", acento=True)

    if res.get("diagnostico"):
        st.markdown(f"**{_e(res['diagnostico'])}**")

    for i, rec in enumerate(res["recomendaciones"], 1):
        sevs = [PL.severidad_de(ficha, n) for n in rec.get("casos") or []]
        peor = next((x for x in B.ORDEN_SEVERIDAD if x in sevs), None)
        color = B.SEVERIDADES[peor][2] if peor in B.SEVERIDADES else "var(--tinta-3)"
        with st.container(border=True):
            st.markdown(
                f'<div style="border-left:4px solid {color};padding-left:.75rem">'
                f'<b>{i}. {_e(rec["titulo"])}</b><br>'
                f'<span style="font-size:.78rem;color:var(--tinta-3)">'
                f'casos {", ".join(str(c) for c in rec["casos"])}'
                + (f' · criterios: {_e(", ".join(rec["criterios"]))}'
                   if rec.get("criterios") else "")
                + (f' · severidad {_e(B.SEVERIDADES[peor][0].lower())}'
                   if peor in B.SEVERIDADES else "")
                + '</span></div>', unsafe_allow_html=True)
            if rec.get("por_que_primero"):
                st.caption(rec["por_que_primero"])
            st.markdown(f"**Qué cambiar:** {_e(rec['que_cambiar'])}")
            st.markdown(f"**Cómo comprobar que quedó arreglado:** "
                        f"{_e(rec['como_comprobarlo'])}")

    if res.get("descartadas"):
        with st.expander(f"{len(res['descartadas'])} recomendación(es) descartadas "
                         f"por no anclarse a ningún caso"):
            st.caption("Un consejo sin evidencia que lo sostenga es justo el tipo de "
                       "afirmación que este sistema le reprocha a los módulos que "
                       "evalúa. No se corrigen: se descartan y se cuentan.")
            for d in res["descartadas"]:
                st.markdown(f"- **{_e(d.get('titulo', '—'))}** — {_e(d['motivo'])}")

    st.download_button("Descargar el plan de mejora (Markdown)",
                       AS.a_markdown(ficha, er, res).encode("utf-8"),
                       file_name=f"plan_mejora_{nombre}.md", mime="text/markdown",
                       key=f"dl_asesor_{clave}", use_container_width=True)
    return panel


def bloque_informe(ficha, er, ev, panel, clave, nombre):
    """
    El informe que se le manda al compañero.

    El veredicto ya está calculado: aquí sólo se redacta. Y lo redactado pasa por
    un control determinista de cifras antes de entregarse, porque el riesgo real
    de un texto generado no es que escriba mal, es que escriba un porcentaje que
    nadie calculó.
    """
    st.subheader("Informe para el responsable del módulo")
    st.caption("El veredicto ya está calculado; el modelo sólo lo redacta. Después "
               "se verifica automáticamente que toda cifra del texto exista en los "
               "resultados. Sin IA disponible el informe se genera igual, con "
               "plantilla determinista, y lo declara.")

    est = llm.estado()
    incluir = bool(ficha.get("ia_permitida", False))
    if est["disponible"] and not incluir:
        nota(f"<b>Redacción con detalle recortado.</b> Los documentos de este "
             f"módulo no pueden salir del sistema, así que al redactor sólo le "
             f"llegan métricas, títulos de caso y correcciones propuestas: las "
             f"observaciones que citan valores del documento se quedan fuera. El "
             f"detalle completo sigue estando en el EvaluationResult exportable.")

    guardado = st.session_state.get(f"informe_{clave}")
    if guardado is None:
        if est["disponible"]:
            c = INF.coste(ficha, er, ev, panel)
            st.caption("Coste: 1 llamada." if c["nuevas"] else
                       "Coste: 0 llamadas, este informe ya está en caché.")
        if not st.button("Redactar el informe", key=f"btn_informe_{clave}",
                         type="primary"):
            return
        with st.spinner("Redactando…"):
            guardado = INF.generar(ficha, er, ev, panel)
        st.session_state[f"informe_{clave}"] = guardado

    inf = guardado
    if inf.get("aviso"):
        st.warning(inf["aviso"])

    v = inf.get("verificacion")
    if v and not v["ok"]:
        st.error(f"Control de cifras: el texto contiene {len(v['intrusas'])} "
                 f"número(s) que no figuran en los resultados calculados "
                 f"({', '.join(v['intrusas'])}). El informe se entrega marcado; "
                 f"revísalos antes de enviarlo.")
    elif v:
        st.success(f"Control de cifras superado: las {v['cifras_en_texto']} cifras "
                   f"del texto figuran en los resultados calculados.")

    with st.container(border=True):
        st.markdown(inf["texto"])

    st.download_button("Descargar el informe (Markdown)",
                       inf["texto"].encode("utf-8"),
                       file_name=f"informe_{nombre}.md", mime="text/markdown",
                       key=f"dl_informe_{clave}", use_container_width=True)


def bloque_severidad(ficha, ev):
    """
    Los fallos ordenados por lo que provocan aguas abajo, no por número de caso.

    Dos fallos no pesan igual. Uno que se propaga sin dejar rastro y otro que
    obliga a rehacer trabajo a mano son problemas distintos, y una lista numerada
    los presenta como si fueran el mismo. La severidad va declarada en la ficha de
    la rama **antes** de ejecutar: si se asignara al ver el resultado, dejaría de
    clasificar el riesgo para justificar la nota.
    """
    sev = PL.fallos_por_severidad(ficha, ev)
    if not sev["peor"] and not sev["sin_declarar"]:
        return

    st.subheader("Fallos por severidad")
    st.caption("La severidad mide qué ocurre aguas abajo si el fallo pasa "
               "desapercibido, no cuánto molesta. Se declara al diseñar el caso, "
               "antes de saber si el módulo lo supera.")

    for clave in B.ORDEN_SEVERIDAD:
        grupo = sev["grupos"][clave]
        if not grupo:
            continue
        nombre, criterio, color = B.SEVERIDADES[clave]
        st.markdown(f'<div style="border-left:4px solid {color};padding-left:.8rem;'
                    f'margin:.7rem 0 .4rem 0"><b style="color:{color}">{_e(nombre)}'
                    f'</b><div style="font-size:.84rem;color:var(--tinta-2)">'
                    f'{_e(criterio)}</div></div>', unsafe_allow_html=True)
        for x in grupo:
            with st.container(border=True):
                st.markdown(f"**Caso {x['caso']} · {_e(x['titulo'])}**")
                if x["esperado"] and x["observado"]:
                    a, b = st.columns(2)
                    a.markdown(f"<span style='font-size:.7rem;font-weight:700;"
                               f"letter-spacing:.06em;color:var(--tinta-3)'>ESPERADO</span>"
                               f"<br>{_e(x['esperado'])}", unsafe_allow_html=True)
                    b.markdown(f"<span style='font-size:.7rem;font-weight:700;"
                               f"letter-spacing:.06em;color:var(--tinta-3)'>OBSERVADO</span>"
                               f"<br>{_e(x['observado'])}", unsafe_allow_html=True)
                st.caption(x["detalle"])

    if sev["sin_declarar"]:
        st.warning("Estos casos fallan y la rama no ha declarado su severidad. Es "
                   "una deuda del evaluador, no del módulo: "
                   + ", ".join(f"caso {x['caso']}" for x in sev["sin_declarar"]))


def exportar(ficha, er, ev, df, nombre, panel=None, entradas=""):
    st.subheader("Exportar")
    cob = PL.cobertura_severidad(ficha, ev)
    st.caption(f"La plantilla común lleva las cinco columnas acordadas: entradas, "
               f"resultado esperado, resultado observado, severidad y pasa/no pasa. "
               f"Severidad declarada en {cob['severidad']} de {cob['total']} casos; "
               f"esperado y observado desglosados en {cob['desglose']} de "
               f"{cob['total']}.")
    p1, p2 = st.columns(2)
    p1.download_button("Plantilla de evaluación (Markdown)",
                       PL.a_markdown(ficha, er, ev, entradas).encode("utf-8"),
                       file_name=f"plantilla_{nombre}.md", mime="text/markdown",
                       use_container_width=True, type="primary")
    p2.download_button("Plantilla de evaluación (CSV)",
                       pd.DataFrame(PL.filas(ficha, ev, entradas))
                       .to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"plantilla_{nombre}.csv", mime="text/csv",
                       use_container_width=True)
    e1, e2 = st.columns(2)
    e1.download_button("EvaluationResult (Markdown)",
                       V.a_markdown(ficha, er, ev, panel).encode("utf-8"),
                       file_name=f"evaluationresult_{nombre}.md",
                       mime="text/markdown", use_container_width=True)
    e2.download_button("Resultado caso a caso (CSV)",
                       df.to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"casos_{nombre}.csv", mime="text/csv",
                       use_container_width=True)
