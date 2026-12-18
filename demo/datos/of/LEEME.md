# Órdenes de fabricación en PDF

**Esta carpeta está vacía en el repositorio a propósito.**

Las órdenes de fabricación de GraphyCems son documentación real de cliente y no
se versionan, igual que los documentos del pedido 42805. Lo que sí está en el
repositorio es `demo/datos/precedentes_historico.json`: las fichas ya extraídas
—parámetros técnicos y razón social de la editorial, ninguna persona—, que es lo
que necesita la búsqueda de precedentes para funcionar.

## Para la demostración

Si dejas aquí los PDF con el nombre `ofNNNNN.pdf` (`of42805.pdf`, `of42942.pdf`…),
la herramienta de similitud añade un botón para descargar la orden que ha salido
como precedente, y el operario puede abrirla y juzgarla él mismo.

Si no están, la pantalla enseña igualmente la **ficha completa** de esa orden —los
dieciséis parámetros tal como los escribe el documento— y dice por qué no hay PDF.
Un hueco declarado, no un fallo.

También se puede apuntar a otra carpeta con la variable de entorno `CARPETA_OF`.
