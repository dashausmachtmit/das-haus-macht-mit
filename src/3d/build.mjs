// Builds custom_components/haus_macht_mit/frontend/haus3d-<version>.js
// from haus3d.js, furniture.json and three.js. With --check nothing is
// written, it only fails if the file in the repository differs.
import { readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

const integration = new URL('../../custom_components/haus_macht_mit/', import.meta.url);
const { version } = JSON.parse(await readFile(new URL('manifest.json', integration), 'utf8'));
const target = new URL(`frontend/haus3d-${version}.js`, integration);

const banner =
  '/*! Das Haus macht mit: Haus in 3D. MIT License, Copyright (c) 2026 Rene Staude. Source: src/3d */\n' +
  '/*! three.js, MIT License, Copyright 2010-2026 three.js authors, https://threejs.org/license */';

const { outputFiles } = await build({
  entryPoints: [fileURLToPath(new URL('haus3d.js', import.meta.url))],
  bundle: true,
  minify: true,
  format: 'iife',
  legalComments: 'none',
  banner: { js: banner },
  write: false,
});
const { text } = outputFiles[0];

if (process.argv.includes('--check')) {
  if ((await readFile(target, 'utf8')) !== text) {
    console.error(`frontend/haus3d-${version}.js does not match src/3d. Run "npm run build".`);
    process.exit(1);
  }
  console.log(`frontend/haus3d-${version}.js matches src/3d.`);
} else {
  await writeFile(target, text);
  console.log(`Wrote frontend/haus3d-${version}.js, ${Math.round(text.length / 1024)} KB.`);
}
