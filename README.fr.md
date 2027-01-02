🇪🇸 [Español](README.md) · 🇬🇧 [English](README.en.md) · 🇫🇷 [Français](README.fr.md) · 🇮🇹 [Italiano](README.it.md) · 🇩🇪 [Deutsch](README.de.md)

# mcp-translate : traducteur local pour KASAII

Traduit des textes courts entre l'espagnol, l'anglais, le français, l'italien et l'allemand, hors ligne et même sur un portable lent.

## Ce qu'il fait

- Traduit depuis le chat, depuis son propre panneau et depuis d'autres modules.
- Utilise par défaut les modèles de Firefox Translations, conçus pour les processeurs sans carte graphique.
- Une cinquantaine d'autres langues peuvent être ajoutées (portugais, catalan, galicien, arabe, chinois…), environ 50 Mo chacune.
- Sur les ordinateurs rapides, la haute qualité s'active avec le modèle Hy-MT3 1.8B.
- Libère la mémoire du moteur après 2 minutes sans utilisation.

Il sert à comprendre un texte, pas à traduire des documents juridiques ou médicaux. Il peut se tromper sur les mots à double sens. Entre deux langues autres que l'anglais, il passe par l'anglais et perd quelques nuances.

## Captures d'écran

![Panneau du traducteur](assets/screenshot-1.png)

![Panneau du traducteur (2)](assets/screenshot-2.png)

## Installation depuis la boutique de KASAII

Ouvrez la boutique, cherchez « Traducteur » et cliquez sur « Installer ». KASAII télécharge les modèles (environ 200 Mo).

## Installation manuelle

Python 3.10 ou une version ultérieure est requis.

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

L'installateur télécharge aussi les modèles. Ouvrez ensuite KASAII, ou lancez `start-mcp-translate.sh` (`.bat` sous Windows).

## Configuration initiale

Aucune n'est nécessaire. Pour ajouter des langues, ouvrez le panneau « Traducteur », dépliez « Plus de langues » et cliquez sur l'icône de téléchargement de chacune. « Actualiser la liste » recherche les nouvelles langues de Mozilla. Pour activer la haute qualité, ouvrez le panneau « Traducteur », cliquez sur « Télécharger » (1,35 Go) et choisissez « Haute qualité ».

## Outils

| Outil | Ce qu'il fait |
| --- | --- |
| `translate_text` | Traduit un texte de 1000 caractères maximum |
| `detect_language` | Indique la langue d'un texte |
| `list_languages` | Liste les langues disponibles |

### Utilisation depuis d'autres modules

Il existe une API HTTP locale et un client Python en un seul fichier : [`docs/api.md`](docs/api.md) (en espagnol).

## Configuration requise

- Linux, macOS 11 ou ultérieur, ou Windows, en x64 ou ARM64.
- Environ 500 Mo de disque et, pendant la traduction, environ 500 Mo de mémoire.
- Haute qualité : 1,35 Go de disque en plus, environ 4 Go de mémoire libre et le moteur de KASAII.

## Licence

GPL-3.0-or-later. Les composants tiers figurent dans [`THIRD_PARTY.md`](THIRD_PARTY.md) (en espagnol).
