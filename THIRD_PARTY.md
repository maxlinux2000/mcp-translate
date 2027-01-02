# Componentes de terceros

| Componente | Uso | Licencia | Origen | ¿Va en este repositorio? |
| --- | --- | --- | --- | --- |
| Bergamot Translator (WebAssembly, `src/bergamot/bergamot-translator-worker.*`) | Motor rápido | MPL-2.0 | Paquete npm `@mkljczk/bergamot-translator` 0.4.16. Código: https://codeberg.org/mkljczk/bergamot-translator y https://github.com/browsermt/bergamot-translator | Sí, sin cambios |
| Modelos de Firefox Translations (Mozilla) | Traducción | MPL-2.0 | https://github.com/mozilla/translations. Se descargan de los paquetes npm `@langle/mt-*`, que los contienen sin cambios; los idiomas añadidos, del almacén público de Mozilla (`storage.googleapis.com/moz-fx-translations-data--303e-prod-translations-data`) | No, se descargan |
| eld (Efficient Language Detector) | Detectar el idioma | Apache-2.0 | https://pypi.org/project/eld/ | No, lo instala pip |
| Node.js (`nodejs-wheel-binaries`) | Ejecuta el motor rápido | MIT y otras | https://pypi.org/project/nodejs-wheel-binaries/ | No, lo instala pip |
| Hy-MT3 1.8B (Tencent) | Alta calidad, opcional | Apache-2.0 | https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF | No, se descarga |
| llama.cpp (`llama-server`) | Ejecuta Hy-MT3 | MIT | El motor que instala KASAII | No |

El sha256 de los ocho modelos (`model.*.bin`) coincide con el que publica Mozilla en
https://github.com/mozilla/firefox-translations-models (`models/base-memory/*/metadata.json`).
