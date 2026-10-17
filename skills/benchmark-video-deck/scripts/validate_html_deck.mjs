#!/usr/bin/env node

import { mkdir, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import process from 'node:process';


const [deckArg, outArg] = process.argv.slice(2);
if (!deckArg || !outArg) {
  process.stderr.write('usage: validate_html_deck.mjs DECK_HTML OUTPUT_DIR\n');
  process.exit(2);
}

let chromium;
try {
  ({ chromium } = createRequire(import.meta.url)('playwright'));
} catch (error) {
  process.stderr.write(`Playwright is required: ${error.message}\n`);
  process.exit(2);
}

const deckPath = resolve(deckArg);
const outDir = resolve(outArg);
await mkdir(outDir, { recursive: true });

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
await page.goto(pathToFileURL(deckPath).href, { waitUntil: 'load' });
await page.evaluate(() => document.fonts?.ready);

const sceneCount = await page.locator('.scene').count();
const scenes = [];
for (let index = 0; index < sceneCount; index += 1) {
  await page.evaluate((activeIndex) => {
    const all = [...document.querySelectorAll('.scene')];
    all.forEach((scene, sceneIndex) => {
      const active = sceneIndex === activeIndex;
      scene.classList.toggle('is-active', active);
      scene.hidden = !active;
      scene.setAttribute('aria-hidden', String(!active));
    });
  }, index);
  await page.waitForTimeout(60);

  const result = await page.evaluate((activeIndex) => {
    const scene = document.querySelectorAll('.scene')[activeIndex];
    const rect = scene.getBoundingClientRect();
    const overflow = {
      left: rect.left < -1,
      top: rect.top < -1,
      right: rect.right > innerWidth + 1,
      bottom: rect.bottom > innerHeight + 1,
      scrollX: document.documentElement.scrollWidth > innerWidth + 1,
      scrollY: document.documentElement.scrollHeight > innerHeight + 1,
    };
    const media = [...scene.querySelectorAll('img, video')].map((node) => {
      const mediaRect = node.getBoundingClientRect();
      const intrinsicWidth = node instanceof HTMLImageElement ? node.naturalWidth : node.videoWidth;
      const intrinsicHeight = node instanceof HTMLImageElement ? node.naturalHeight : node.videoHeight;
      return {
        tag: node.tagName.toLowerCase(),
        src: node.currentSrc || node.getAttribute('src'),
        alt: node.getAttribute('alt') || '',
        loaded: intrinsicWidth > 0 && intrinsicHeight > 0,
        maxUpscale: intrinsicWidth && intrinsicHeight
          ? Math.max(mediaRect.width / intrinsicWidth, mediaRect.height / intrinsicHeight)
          : null,
      };
    });
    const tiny = [...scene.querySelectorAll('h1,h2,h3,h4,p,li,td,th,figcaption,code,span')]
      .filter((node) => node.textContent.trim())
      .filter((node) => !node.closest('.deck-controls,.source-note,.watermark'))
      .map((node) => ({
        text: node.textContent.trim().slice(0, 80),
        px: Number.parseFloat(getComputedStyle(node).fontSize),
      }))
      .filter((item) => item.px < 16);
    return {
      name: scene.dataset.name || `scene-${activeIndex + 1}`,
      overflow,
      media,
      tiny,
    };
  }, index);

  const number = String(index + 1).padStart(2, '0');
  await page.screenshot({ path: `${outDir}/scene-${number}.png`, fullPage: false });
  scenes.push({ number: index + 1, ...result });
}

await browser.close();
const failures = scenes.filter((scene) => (
  Object.values(scene.overflow).some(Boolean)
  || scene.media.some((item) => !item.loaded || (item.maxUpscale ?? 0) > 1.5)
  || scene.tiny.length > 0
));
const report = { schemaVersion: 1, deckPath, sceneCount, failures, scenes };
await writeFile(`${outDir}/validation.json`, `${JSON.stringify(report, null, 2)}\n`, 'utf8');
process.stdout.write(`${JSON.stringify({ sceneCount, failures: failures.length }, null, 2)}\n`);
if (failures.length) process.exitCode = 1;
