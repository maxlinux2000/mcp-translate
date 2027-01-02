🇪🇸 [Español](README.md) · 🇬🇧 [English](README.en.md) · 🇫🇷 [Français](README.fr.md) · 🇮🇹 [Italiano](README.it.md) · 🇩🇪 [Deutsch](README.de.md)

# mcp-translate: traduttore locale per KASAII

Traduce testi brevi tra spagnolo, inglese, francese, italiano e tedesco, offline e anche su portatili lenti.

## Cosa fa

- Traduce dalla chat, dal proprio pannello e da altri moduli.
- Usa per impostazione predefinita i modelli di Firefox Translations, pensati per processori senza scheda grafica.
- Si possono aggiungere circa 50 altre lingue (portoghese, catalano, galiziano, arabo, cinese…), di circa 50 MB ciascuna.
- Sui computer veloci si può attivare l'alta qualità con il modello Hy-MT3 1.8B.
- Libera la memoria del motore dopo 2 minuti di inattività.

Serve a capire un testo, non per documenti legali o medici. Può sbagliare con le parole a doppio significato. Tra due lingue diverse dall'inglese traduce passando per l'inglese, e si perde qualche sfumatura.

## Schermate

![Pannello del traduttore](assets/screenshot-1.png)

![Pannello del traduttore (2)](assets/screenshot-2.png)

## Installazione dallo store di KASAII

Apri lo store, cerca «Traduttore» e premi «Installa». KASAII scarica i modelli (circa 200 MB).

## Installazione manuale

È necessario Python 3.10 o successivo.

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

Il programma di installazione scarica anche i modelli. Poi apri KASAII, oppure esegui `start-mcp-translate.sh` (`.bat` su Windows).

## Configurazione iniziale

Non è necessaria. Per aggiungere lingue, apri il pannello «Traduttore», espandi «Altre lingue» e premi l'icona di download di ciascuna. «Aggiorna elenco» cerca le nuove lingue di Mozilla. Per attivare l'alta qualità, apri il pannello «Traduttore», premi «Scarica» (1,35 GB) e scegli «Alta qualità».

## Strumenti

| Strumento | Cosa fa |
| --- | --- |
| `translate_text` | Traduce un testo fino a 1000 caratteri |
| `detect_language` | Dice in che lingua è un testo |
| `list_languages` | Elenca le lingue disponibili |

### Uso da altri moduli

Ci sono un'API HTTP locale e un client Python in un solo file: [`docs/api.md`](docs/api.md) (in spagnolo).

## Requisiti

- Linux, macOS 11 o successivo, o Windows, su x64 o ARM64.
- Circa 500 MB di disco e, durante la traduzione, circa 500 MB di memoria.
- Alta qualità: altri 1,35 GB di disco, circa 4 GB di memoria libera e il motore di KASAII.

## Licenza

GPL-3.0-or-later. I componenti di terze parti sono elencati in [`THIRD_PARTY.md`](THIRD_PARTY.md) (in spagnolo).
