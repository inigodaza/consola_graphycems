# Despliegue

La guía completa, paso a paso, es la **guía breve de la aplicación** que acompaña a
este repositorio. Aquí solo queda lo imprescindible.

## Estructura que tiene que verse en GitHub

```
app.py  ui.py  requirements.txt  packages.txt  README.md  DESPLIEGUE.md
.streamlit/config.toml
demo/        consola, inicio de sesión y datos de ejemplo
nucleo/      núcleo común
modulos/     lo que la consola consulta de cada módulo
produccion/  planificación de pedidos
referencia/  reglas, autoridad por puesto y SQL de Supabase
tests/
```

Si aparecen ficheros de `nucleo/`, `modulos/` o `demo/` sueltos en la raíz, la
subida se ha aplanado y la app no arrancará: cada fichero tiene que estar en su
carpeta.

## Arranque en Streamlit Community Cloud

1. *Create app* → este repositorio, rama `main`, fichero `app.py`.
2. *Advanced settings* → Python 3.11 o superior.
3. *Settings → Secrets* (todas son opcionales):

```
GEMINI_API_KEY = "clave de Google AI Studio"
GEMINI_MODELO  = "gemini-3.6-flash"
SUPABASE_URL   = "https://<proyecto>.supabase.co"
SUPABASE_KEY   = "sb_secret_..."
```

Sin Gemini, la consola funciona solo con reglas. Sin Supabase, guarda los datos
en el disco del servidor y los pierde al reiniciarse.

4. Para Supabase: ejecutar `referencia/supabase_tablas.sql` entero en el *SQL
   Editor* del proyecto y usar la *secret key*, no la *publishable*.

## Primera prueba

Entrar como `ingeniero.jefe` (contraseña `graphycems`) → «…o usar la bandeja de
ejemplo» → marcar los tres lotes → «Auditar la selección». El pedido 90002 tiene
que levantar dos alarmas: la cantidad y el gramaje de cubierta.

## Comprobaciones

```
python prueba_errores_precedentes.py
python prueba_almacen.py
python prueba_ensayo_11nov.py
python -m pytest tests
```
