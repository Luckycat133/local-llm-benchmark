#!/usr/bin/env node

import { readFile, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const scriptDir = dirname(fileURLToPath(import.meta.url));
const dashboardDir = join(scriptDir, '..', '..', 'artifacts', 'interactive-dashboard');
const demosDir = join(dashboardDir, 'demos');
const demos = [
  'ocean-preview', 'ocean-cloud', 'ocean-0731',
  'product-preview', 'product-cloud', 'product-0731',
  'dashboard-preview', 'dashboard-cloud', 'dashboard-0731',
];

const escapeClosingTag = (value, tag) => value.replace(new RegExp(`</${tag}`, 'gi'), `<\\/${tag}`);

// Read and render every demo before replacing any existing output.
const prepared = [];
for (const demo of demos) {
  const demoDir = join(demosDir, demo);
  let html = await readFile(join(demoDir, 'index.html'), 'utf8');

  const cssMatch = html.match(/<link[^>]+href=["']([^"']+\.css)["'][^>]*>/i);
  const jsMatch = html.match(/<script[^>]+src=["']([^"']+\.js)["'][^>]*><\/script>/i);
  if (!cssMatch || !jsMatch) throw new Error(`${demo}: 找不到本地 CSS 或 JS 资源`);

  const resolveAsset = value => join(demoDir, value.replace(/^\.\//, '').replace(/^\//, ''));
  const css = escapeClosingTag(await readFile(resolveAsset(cssMatch[1]), 'utf8'), 'style');
  const js = escapeClosingTag(await readFile(resolveAsset(jsMatch[1]), 'utf8'), 'script');

  html = html
    .replace(cssMatch[0], () => `<style>\n${css}\n</style>`)
    .replace(jsMatch[0], () => `<script type="module">\n${js}\n</script>`)
    .replace(/\s+crossorigin(?:=["'][^"']*["'])?/gi, '')
    .replace(/href=["']\/favicon\.svg["']/gi, 'href="favicon.svg"');

  prepared.push({ demo, demoDir, html });
}

for (const { demo, demoDir, html } of prepared) {
  await writeFile(join(demoDir, 'standalone.html'), html);
  process.stdout.write(`built ${demo}/standalone.html\n`);
}
