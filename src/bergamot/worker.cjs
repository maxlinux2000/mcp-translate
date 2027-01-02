// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 maxlinux2000
//
// Proceso hijo del servidor: traduce con los modelos de Firefox Translations (Bergamot, WebAssembly).
// Habla por stdin/stdout, una línea JSON por mensaje. Se cierra solo si se cierra stdin.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const zlib = require('node:zlib');
const vm = require('node:vm');
const readline = require('node:readline');

const GEMM = {
  int8_prepare_a: 'int8PrepareAFallback',
  int8_prepare_b: 'int8PrepareBFallback',
  int8_prepare_b_from_transposed: 'int8PrepareBFromTransposedFallback',
  int8_prepare_b_from_quantized_transposed: 'int8PrepareBFromQuantizedTransposedFallback',
  int8_prepare_bias: 'int8PrepareBiasFallback',
  int8_multiply_and_add_bias: 'int8MultiplyAndAddBiasFallback',
  int8_select_columns_of_b: 'int8SelectColumnsOfBFallback',
};

let M, service;
const models = new Map(); // fichero -> TranslationModel. No se descargan: para liberar memoria se cierra el proceso.

const send = (o) => fs.writeSync(1, JSON.stringify(o) + '\n');

function loadRuntime() {
  return new Promise((resolve, reject) => {
    const Module = (globalThis.Module = {
      print: () => {}, printErr: (s) => process.stderr.write(s + '\n'),
      instantiateWasm(info, accept) {
        const gemm = {};
        for (const [k, f] of Object.entries(GEMM)) gemm[k] = (...a) => Module.asm[f](...a);
        WebAssembly.instantiate(fs.readFileSync(path.join(__dirname, 'bergamot-translator-worker.wasm')),
          { ...info, wasm_gemm: gemm }).then(({ instance }) => accept(instance)).catch(reject);
        return {};
      },
      onRuntimeInitialized: () => resolve(Module),
    });
    // El código generado por Emscripten espera estar en un WebWorker.
    globalThis.self = globalThis;
    globalThis.importScripts = () => {};
    globalThis.location = { href: 'file:///bergamot-translator-worker.js' };
    vm.runInThisContext(fs.readFileSync(path.join(__dirname, 'bergamot-translator-worker.js'), 'utf8'));
  });
}

// Lee el paquete .tgz en memoria: no se descomprime nada en el disco.
function readTgz(file) {
  const plain = (b) => (b[0] === 0x1f && b[1] === 0x8b ? zlib.gunzipSync(b) : b);
  const tar = plain(fs.readFileSync(file));
  const out = {};
  for (let p = 0; p + 512 <= tar.length;) {
    const name = tar.toString('utf8', p, p + 100).replace(/\0.*$/s, '');
    if (!name) break;
    const size = parseInt(tar.toString('ascii', p + 124, p + 136).trim(), 8) || 0;
    out[path.posix.basename(name)] = plain(tar.subarray(p + 512, p + 512 + size));
    p += 512 + Math.ceil(size / 512) * 512;
  }
  return out;
}

function aligned(parts, size, alignment) {
  const mem = new M.AlignedMemory(size, alignment);
  const view = mem.getByteArrayView();
  let off = 0;
  for (const b of parts) { view.set(b, off); off += b.length; }
  if (off !== size) throw new Error('paquete de modelo incompleto');
  return mem;
}

function getModel(file) {
  if (models.has(file)) return models.get(file);
  const files = readTgz(file);
  const man = JSON.parse(files['manifest.json'].toString('utf8'));
  const mem = (key, al) => aligned(man.files[key].parts.map((p) => files[p.path]), man.files[key].size, al);
  const vocabs = new M.AlignedMemoryList();
  // Chino, japonés y coreano usan un vocabulario para cada idioma.
  for (const v of man.files.vocab ? ['vocab'] : ['srcvocab', 'trgvocab']) vocabs.push_back(mem(v, 64));
  const config = [
    'beam-size: 1', 'normalize: 1.0', 'word-penalty: 0', 'cpu-threads: 0', 'skip-cost: true',
    `gemm-precision: ${man.gemmPrecision || 'int8shiftAlphaAll'}`, 'alignment: soft', 'quiet: true',
    'quiet-translation: true', 'max-length-break: 128', 'mini-batch-words: 1024', 'workspace: 128',
    'max-length-factor: 2.0', '',
  ].join('\n');
  // Sin la lista corta de vocabulario (man.files.lex): acelera, pero en frases sueltas deja fuera la palabra
  // correcta y el modelo inventa otra («lentejas» -> «lents»).
  const m = new M.TranslationModel(config, mem('model', 256), null, vocabs, null);
  models.set(file, m);
  return m;
}

function translate({ file, texts }) {
  const model = getModel(file);
  const input = new M.VectorString();
  const opts = new M.VectorResponseOptions();
  for (const t of texts) {
    input.push_back(t);
    opts.push_back({ qualityScores: false, alignment: false, html: false });
  }
  let res;
  try {
    res = service.translate(model, input, opts);
    const out = [];
    for (let i = 0; i < res.size(); i++) out.push(res.get(i).getTranslatedText());
    return out;
  } finally {
    input.delete(); opts.delete(); if (res) res.delete();
  }
}

(async () => {
  M = await loadRuntime();
  service = new M.BlockingService({ cacheSize: 0 });
  send({ ready: true });
  const rl = readline.createInterface({ input: process.stdin });
  rl.on('line', (line) => {
    if (!line.trim()) return;
    let id = null;
    try {
      const msg = JSON.parse(line);
      id = msg.id;
      send({ id, texts: translate(msg) });
    } catch (e) {
      send({ id, error: String((e && e.message) || e) });
      // Un fallo dentro de WebAssembly deja el módulo inservible: el servidor lanza otro proceso.
      if (e instanceof WebAssembly.RuntimeError || typeof e === 'number' || /abort/i.test(String(e))) process.exit(3);
    }
  });
  rl.on('close', () => process.exit(0));
})().catch((e) => { process.stderr.write(String(e && e.stack || e) + '\n'); process.exit(2); });
