# API HTTP de mcp-translate (versión 1)

Para que KASAII y otros módulos traduzcan sin pasar por el modelo de IA.

## Encontrar el servidor

El puerto puede cambiar en cada arranque. Se lee de `$IA_DIR/MCP/translate/mcp.json`:

```json
"services": {"translate": {"version": 1, "url": "http://127.0.0.1:10030/v1"}}
```

El token es `MCP_TRANSLATE_TOKEN`, en `$IA_DIR/MCP/translate/mcp-translate.env`. Todas las llamadas llevan
`Authorization: Bearer <token>`, salvo `GET /v1/status`. Solo se aceptan conexiones de este equipo.

En Python basta con copiar [`clients/kasaii_translate.py`](../clients/kasaii_translate.py):

```python
from kasaii_translate import translate
translate("Low battery", "es")        # "Batería baja"; si el traductor falla, "Low battery"
```

## POST /v1/translate

```json
{"text": "Low battery", "source": "en", "target": "es"}
```

| Campo | Por defecto | Qué es |
| --- | --- | --- |
| `text` o `texts` | obligatorio | un texto, o una lista de hasta 100 (se devuelve en el mismo orden) |
| `target` | obligatorio | `es`, `en`, `fr`, `it`, `de` o cualquier idioma añadido (ver `GET /v1/languages`) |
| `source` | `auto` | idioma de origen. Indícalo siempre que lo sepas: en textos muy cortos la detección puede fallar. Con `texts`, se supone que todos están en el mismo idioma |
| `format` | `text` | `markdown` conserva código, enlaces, tablas, listas y títulos. La negrita se conserva si abarca toda la línea o es una etiqueta inicial; dentro de una frase se quita |
| `quality` | `auto` | `fast`, `high`, o `auto` (lo que haya elegido el usuario) |
| `keep` | `[]` | palabras que no se traducen, como nombres propios |
| `timeout` | `120` | segundos, de 1 a 600 |

Respuesta:

```json
{"text": "Batería baja", "source": "en", "target": "es", "detected": false, "engine": "bergamot", "ms": 74}
```

- `engine`: `bergamot`, `hy-mt3`, o `none` si el origen y el destino son el mismo idioma (se devuelve el texto sin tocar).
- `warning: "high_unavailable"`: se pidió alta calidad y se ha usado la rápida.
- Máximo: 20 000 caracteres por llamada (`MCP_TRANSLATE_API_MAX_CHARS`). Las herramientas del chat, 1000 (`MCP_TRANSLATE_MAX_CHARS`).

## Otras llamadas

| Llamada | Para qué |
| --- | --- |
| `GET /v1/status` | `ready`, `sources` y `targets` (idiomas desde los que se puede traducir y a los que se puede traducir), pares disponibles, calidad elegida y estado de la descarga |
| `GET /v1/languages` | idiomas y pares disponibles |
| `POST /v1/detect` `{"text"}` | `{"language": "es", "reliable": true, "other": null}`. `other` es el idioma detectado si no está instalado |
| `POST /v1/preload` `{"source","target"}` | carga el modelo por adelantado, para que la primera traducción no espere |
| `POST /v1/settings` `{"quality"}` | cambia la calidad por defecto: `fast` o `high` |
| `GET /v1/catalog` | idiomas que se pueden añadir: `code`, `size`, `installed`, `reads` (se traduce desde él) y `writes` (se traduce a él) |
| `POST /v1/catalog/refresh` | vuelve a leer la lista del registro de Mozilla |
| `POST /v1/languages/add` `{"code"}` | descarga un idioma, o lo pone en cola si ya hay otra descarga |
| `POST /v1/languages/cancel` `{"code"}` | lo saca de la cola o para su descarga |
| `POST /v1/languages/remove` `{"code"}` | lo borra del equipo |
| `POST /v1/download` `{"group"}` | descarga los modelos `fast` o `high`. El progreso y la cola salen en `/v1/status`, en `download` |

## Errores

`{"error": {"code": "...", "message": "..."}}`. El mensaje sale en el idioma de `X-Kasaii-Lang`; el código no cambia nunca.

| Código | HTTP | Qué hacer |
| --- | --- | --- |
| `bad_request` | 400 | revisar la petición |
| `unsupported_language`, `undetected_language` | 400 | mostrar el original, o indicar `source` |
| `unauthorized` | 401 | releer el token |
| `too_long` | 413 | partir el texto por párrafos |
| `engine_error` | 500 | mostrar el original |
| `catalog_failed` | 502 | no hay conexión con el registro: sirve la lista anterior |
| `model_missing`, `engine_missing`, `shutting_down` | 503 | mostrar el original |
| `timeout` | 504 | mostrar el original |

## Ajustes (`mcp-translate.env`)

| Clave | Por defecto | Qué hace |
| --- | --- | --- |
| `MCP_TRANSLATE_IDLE_SECONDS` | 120 | tiempo sin uso tras el que se libera la memoria del motor |
| `MCP_TRANSLATE_MAX_MODELS` | 1, o 2 si hay más de 12 GB de RAM | modelos cargados a la vez. Con 2, ir y volver entre dos idiomas es más rápido |
| `MCP_TRANSLATE_THREADS` | los que elija llama.cpp | hilos de Hy-MT3 |
| `MCP_TRANSLATE_MAX_CHARS`, `MCP_TRANSLATE_API_MAX_CHARS` | 1000, 20000 | límites de texto |
