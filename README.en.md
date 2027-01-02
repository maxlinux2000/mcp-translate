🇪🇸 [Español](README.md) · 🇬🇧 [English](README.en.md) · 🇫🇷 [Français](README.fr.md) · 🇮🇹 [Italiano](README.it.md) · 🇩🇪 [Deutsch](README.de.md)

# mcp-translate: local translator for KASAII

Translates short texts between Spanish, English, French, Italian and German, offline and even on slow laptops.

## What it does

- Translates from the chat, from its own panel and from other modules.
- By default it uses the Firefox Translations models, designed for processors without a graphics card.
- You can add about 50 more languages (Portuguese, Catalan, Galician, Arabic, Chinese…), about 50 MB each.
- On fast computers you can turn on high quality with the Hy-MT3 1.8B model.
- It frees the engine's memory after 2 minutes without use.

It helps you understand a text; it is not meant for legal or medical documents. It can get words with several meanings wrong. Between two languages other than English it translates through English, and some nuance is lost.

## Screenshots

![Translator panel](assets/screenshot-1.png)

![Translator panel (2)](assets/screenshot-2.png)

## Installing from the KASAII store

Open the store, search for “Translate” and press “Install”. KASAII downloads the models (about 200 MB).

## Manual installation

Python 3.10 or later is required.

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

The installer also downloads the models. Then open KASAII, or run `start-mcp-translate.sh` (`.bat` on Windows).

## Initial setup

None is needed. To add languages, open the “Translate” panel, expand “More languages” and press the download icon of each one. “Refresh list” looks for new languages from Mozilla. To turn on high quality, open the “Translate” panel, press “Download” (1.35 GB) and choose “High quality”.

## Tools

| Tool | What it does |
| --- | --- |
| `translate_text` | Translates a text of up to 1000 characters |
| `detect_language` | Tells which language a text is in |
| `list_languages` | Lists the available languages |

### Use from other modules

There is a local HTTP API and a single-file Python client: [`docs/api.md`](docs/api.md) (in Spanish).

## Requirements

- Linux, macOS 11 or later, or Windows, on x64 or ARM64.
- About 500 MB of disk and, while translating, about 500 MB of memory.
- High quality: 1.35 GB more of disk, about 4 GB of free memory and the KASAII engine.

## Licence

GPL-3.0-or-later. Third-party components are listed in [`THIRD_PARTY.md`](THIRD_PARTY.md) (in Spanish).
