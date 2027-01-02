🇪🇸 [Español](README.md) · 🇬🇧 [English](README.en.md) · 🇫🇷 [Français](README.fr.md) · 🇮🇹 [Italiano](README.it.md) · 🇩🇪 [Deutsch](README.de.md)

# mcp-translate: lokaler Übersetzer für KASAII

Übersetzt kurze Texte zwischen Spanisch, Englisch, Französisch, Italienisch und Deutsch, offline und auch auf langsamen Laptops.

## Funktionen

- Übersetzt aus dem Chat, im eigenen Bereich und für andere Module.
- Verwendet standardmäßig die Modelle von Firefox Translations, die für Prozessoren ohne Grafikkarte gedacht sind.
- Etwa 50 weitere Sprachen lassen sich hinzufügen (Portugiesisch, Katalanisch, Galicisch, Arabisch, Chinesisch …), je etwa 50 MB.
- Auf schnellen Computern lässt sich mit dem Modell Hy-MT3 1.8B die hohe Qualität aktivieren.
- Gibt den Speicher der Engine nach 2 Minuten ohne Nutzung frei.

Es hilft, einen Text zu verstehen, und ist nicht für juristische oder medizinische Dokumente gedacht. Bei mehrdeutigen Wörtern kann es sich irren. Zwischen zwei Sprachen außer Englisch wird über Englisch übersetzt, dabei gehen Nuancen verloren.

## Screenshots

![Bereich des Übersetzers](assets/screenshot-1.png)

![Bereich des Übersetzers (2)](assets/screenshot-2.png)

## Installation über den KASAII-Store

Öffne den Store, suche nach „Übersetzer“ und klicke auf „Installieren“. KASAII lädt die Modelle herunter (etwa 200 MB).

## Manuelle Installation

Python 3.10 oder neuer ist erforderlich.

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

Das Installationsprogramm lädt auch die Modelle herunter. Öffne danach KASAII oder starte `start-mcp-translate.sh` (unter Windows `.bat`).

## Ersteinrichtung

Keine erforderlich. Um Sprachen hinzuzufügen, öffne den Bereich „Übersetzer“, klappe „Weitere Sprachen“ auf und klicke bei jeder Sprache auf das Download-Symbol. „Liste aktualisieren“ sucht nach neuen Sprachen von Mozilla. Für die hohe Qualität öffne den Bereich „Übersetzer“, klicke auf „Herunterladen“ (1,35 GB) und wähle „Hohe Qualität“.

## Werkzeuge

| Werkzeug | Funktion |
| --- | --- |
| `translate_text` | Übersetzt einen Text mit bis zu 1000 Zeichen |
| `detect_language` | Erkennt die Sprache eines Textes |
| `list_languages` | Listet die verfügbaren Sprachen auf |

### Nutzung durch andere Module

Es gibt eine lokale HTTP-API und einen Python-Client in einer einzigen Datei: [`docs/api.md`](docs/api.md) (auf Spanisch).

## Voraussetzungen

- Linux, macOS 11 oder neuer oder Windows, auf x64 oder ARM64.
- Etwa 500 MB Speicherplatz und beim Übersetzen etwa 500 MB Arbeitsspeicher.
- Hohe Qualität: weitere 1,35 GB Speicherplatz, etwa 4 GB freier Arbeitsspeicher und die KASAII-Engine.

## Lizenz

GPL-3.0-or-later. Komponenten von Dritten stehen in [`THIRD_PARTY.md`](THIRD_PARTY.md) (auf Spanisch).
