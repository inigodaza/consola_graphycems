# Consola de GraphyCems — demostración

Repositorio de demostración del TFG de Iñigo Daza Arteche (ETSII, UPM):
*Confianza y calidad como condición de adopción de la Inteligencia Artificial en
PYMEs*.

Contiene solo la **consola de GraphyCems**, la parte de la aplicación trabajada
con la empresa: un puesto de trabajo en el que entran los documentos de un pedido
(presupuesto, pedido del cliente y orden de fabricación), el sistema detecta las
diferencias entre ellos y una persona con autoridad sobre el área decide qué
hacer con cada una.

**Todos los documentos son ficticios.** Los pedidos de ejemplo están inventados de
principio a fin, y en los datos de planta los nombres de clientes, títulos e ISBN
se han sustituido por otros inventados.

## Cómo probarla

1. Arranca la app (ver `DESPLIEGUE.md`) y entra con cualquiera de los usuarios de
   la demostración. La contraseña es `graphycems`; por ejemplo, `ingeniero.jefe`.
2. En «Añadir documentos», abre **«…o usar la bandeja de ejemplo»**, marca los
   tres lotes y pulsa **«Auditar la selección»**.
3. El pedido 90001 se despacha sin incidencias. El 90002 levanta dos alarmas: la
   cantidad (30.000 en la orden frente a 3.000 pedidos) y el gramaje de cubierta
   (250 g frente a 240 g). Desde cada alarma se puede consultar a los otros
   módulos (precedentes, incongruencias, vigencia, similitud) y cerrarla.
4. Para ver el error repetido: cierra el gramaje del 90002 como tolerable,
   guárdalo como criterio y sube a mano los tres PDF de `demo/datos/caso_b/90004/`.
   La consola avisa de que ese error ya ha salido antes.

## Dónde están los documentos de prueba

| Carpeta | Qué contiene |
| --- | --- |
| `demo/datos/ejemplo/` | Bandeja de ejemplo: pedidos 90001 y 90002 y el contrato marco del cliente |
| `demo/datos/caso_b/90004/` | Pedido para enseñar un error repetido (se sube a mano) |
| `demo/datos/vigencia_demo/` | Contrato y prórroga de un local, para la vigencia |
| `demo/datos/precedentes_historico.json` | Fichas de órdenes anteriores para buscar precedentes (anonimizadas) |
| `demo/datos/produccion/produccion.db` | Pedidos y máquinas para la planificación (anonimizados) |

## Estructura

```
app.py, ui.py          la aplicación y su estilo
demo/                  la consola, el inicio de sesión y los datos de ejemplo
nucleo/                lectura de PDF, contraste, criterios, memoria y almacén
modulos/               lo que la consola consulta de cada módulo del equipo
produccion/            planificación de pedidos (IAlert Producción)
referencia/            reglas, autoridad por puesto y SQL de Supabase
tests/, prueba_*.py    comprobaciones
```

## Datos que se guardan

Lo que se decide en la consola (incidencias cerradas, criterios, histórico de
errores) se guarda en Supabase si están configuradas sus claves, y si no en
ficheros de `demo/datos/`, que se pierden al reiniciar la app en Streamlit Cloud.
Los PDF subidos no se guardan: viven solo en la sesión.
