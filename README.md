🇪🇸 [Español](README.md) · 🇬🇧 [English](README.en.md) · 🇫🇷 [Français](README.fr.md) · 🇮🇹 [Italiano](README.it.md) · 🇩🇪 [Deutsch](README.de.md)

# mcp-translate: traductor local para KASAII

Traduce textos cortos entre español, inglés, francés, italiano y alemán, sin conexión y también en portátiles lentos.

## Qué hace

- Traduce desde el chat, desde su propio panel y desde otros módulos.
- Usa por defecto los modelos de Firefox Translations, pensados para procesadores sin tarjeta gráfica.
- Se pueden añadir unos 50 idiomas más (portugués, catalán, gallego, árabe, chino…), de unos 50 MB cada uno.
- En equipos rápidos se puede activar la alta calidad con el modelo Hy-MT3 1.8B.
- Libera la memoria del motor tras 2 minutos sin uso.

Sirve para entender un texto, no para documentos legales o médicos. Puede equivocarse con palabras de doble sentido. Entre dos idiomas que no sean el inglés traduce pasando por el inglés, y se pierde algo de matiz.

## Capturas

![Panel del traductor](assets/screenshot-1.png)

![Panel del traductor (2)](assets/screenshot-2.png)

## Instalación desde la tienda de KASAII

Abre la tienda, busca «Traductor» y pulsa «Instalar». KASAII descarga los modelos (unos 200 MB).

## Instalación a mano

Hace falta Python 3.10 o posterior.

Linux / macOS:

```sh
git clone https://github.com/maxlinux2000/mcp-translate
cd mcp-translate
./install.sh --home ~/IA/MCP/translate -y
```

Windows (PowerShell):

```powershell
git clone https://github.com/maxlinux2000/mcp-translate
cd mcp-translate
powershell -ExecutionPolicy Bypass -File install.ps1 -Target "$HOME\IA\MCP\translate"
```

El instalador descarga también los modelos. Después, abre KASAII, o ejecuta `start-mcp-translate.sh` (`.bat` en Windows).

## Configuración inicial

No hace falta ninguna. Para añadir idiomas, abre el panel «Traductor», despliega «Más idiomas» y pulsa el icono de descarga de cada uno. «Actualizar lista» busca los idiomas nuevos de Mozilla. Para activar la alta calidad, abre el panel «Traductor», pulsa «Descargar» (1,35 GB) y elige «Alta calidad».

## Herramientas

| Herramienta | Qué hace |
| --- | --- |
| `translate_text` | Traduce un texto de hasta 1000 caracteres |
| `detect_language` | Dice en qué idioma está un texto |
| `list_languages` | Lista los idiomas disponibles |

### Uso desde otros módulos

Hay una API HTTP local y un cliente de Python de un solo fichero: [`docs/api.md`](docs/api.md).

## Requisitos

- Linux, macOS 11 o posterior, o Windows, en x64 o ARM64.
- Unos 500 MB de disco y, mientras traduce, unos 500 MB de memoria.
- Alta calidad: 1,35 GB más de disco, unos 4 GB de memoria libre y el motor de KASAII.

## Licencia

GPL-3.0-or-later. Los componentes de terceros están en [`THIRD_PARTY.md`](THIRD_PARTY.md).
