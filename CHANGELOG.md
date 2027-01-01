# Cambios

## 1.0.4

- En macOS el servidor podía tardar más de 30 s en arrancar, por una consulta al DNS que no hacía falta. KASAII solo espera 25 s.

## 1.0.3

- El motor rápido ya no limita el vocabulario a una lista corta. En frases sueltas inventaba palabras («lentejas» salía como «lents»). Tarda algo más: unos 0,8 s por 1000 caracteres en lugar de 0,55 s.
- Botones para copiar el texto original y la traducción en el panel.

## 1.0.2

- El icono pasa de 🌐 a 🔤, para no coincidir con el de Wikipedia. Se cambia solo al actualizar.
- La tienda instala con `sh` en lugar de `bash`.
- Las pruebas del servidor se saltan las traducciones cuyos modelos no están descargados, y avisan si falta la carpeta.

## 1.0.1

- «3% left» ya no se traduce como «3% a la izquierda» en español ni en italiano.
- El nombre en inglés pasa de «Translator» a «Translate».
- `tools/publish_models.py`: copia los modelos a las Releases de un repositorio propio.

## 1.0.0

- Primera versión.
