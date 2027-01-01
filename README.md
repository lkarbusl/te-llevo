# ¿Te llevo?

App Android para cotizar y registrar viajes. Muestra la ruta en el mapa, calcula los costos y prepara la cotización para el cliente.

## Instalar

Descarga [te-llevo.apk](te-llevo.apk) en el teléfono y ábrelo. Necesita Android 8 o superior.

## Peajes

`peajes.json` se actualiza solo: GitHub ejecuta `actualizar_peajes.py` cada lunes, y a diario en enero, para leer las [tarifas del MOP](https://concesiones.mop.gob.cl/peajes-y-porticos/). Si algo no calza, conserva el precio anterior y abre un aviso en Issues. Para ejecutarlo a mano: Actions, Actualizar peajes, Run workflow.

Posición de las plazas: Overture Maps y © colaboradores de OpenStreetMap (ODbL).

## Cambios

### Versión 1.4

- Las tarifas de peaje se actualizan solas: un robot en tu GitHub lee las del MOP y la app las recibe.
- Si cambia el año y aún no hay tarifa nueva, o no tienes señal, la app estima el reajuste y te lo indica.
- Corregidos los peajes de la zona de Antofagasta.

### Versión 1.3

- La app detecta los peajes de tu ruta, de ida y de vuelta, y los suma al precio con las tarifas del MOP.
- La cotización del cliente muestra cuánto es de peajes. Puedes ocultarlo en Ajustes.
- Puedes corregir el precio de un peaje, y la app lo recuerda.
- Si pasas por una autopista con TAG, te avisa para que agregues ese cobro.

### Versión 1.2

- Anota tus cargas de combustible en Resumen y la app calcula los km por litro reales de cada auto.
- Con un toque, tus cotizaciones usan el rendimiento medido.
- Las actualizaciones también pueden venir de GitHub.

### Versión 1.1

- El precio de la bencina y el diésel se obtiene solo, de la Copec o Shell más cercana. Si no se puede, la app te lo pregunta.
- Puedes elegir si usas bencina 93, 95 o 97.
- La app se actualiza desde Ajustes y te muestra los cambios de cada versión.

### Versión 1.0

- Primera versión.
