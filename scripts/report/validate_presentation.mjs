#!/usr/bin/env node

import playwright from '/Users/jack/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.js';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const scriptDir = dirname(fileURLToPath(import.meta.url));
const { chromium } = playwright;
const root = join(scriptDir, '..', '..');
const dashboardDir = join(root, 'artifacts', 'interactive-dashboard');
const outputDir = join(dashboardDir, 'review-1920x1080');
await mkdir(outputDir, { recursive: true });

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
const report = { demos: [], scenes: [], interactionStates: { metrics: [], comparisons: [] } };

async function inspectActiveScene() {
  return page.evaluate(() => {
    const active = document.querySelector('.scene.active');
    const nodes = [...active.querySelectorAll('*')];
    const tiny = nodes.filter(node => {
      const text = node.textContent.trim();
      if (!text || node.children.length) return false;
      return Number.parseFloat(getComputedStyle(node).fontSize) < 14;
    }).slice(0, 12).map(node => ({
      tag: node.tagName,
      text: node.textContent.trim().slice(0, 60),
      size: getComputedStyle(node).fontSize,
    }));
    const overflow = {
      horizontal: active.scrollWidth > active.clientWidth + 2,
      vertical: active.scrollHeight > active.clientHeight + 2,
      scroll: [active.scrollWidth, active.scrollHeight],
      client: [active.clientWidth, active.clientHeight],
    };
    const media = [...active.querySelectorAll('img')].map(img => {
      const rect = img.getBoundingClientRect();
      const style = getComputedStyle(img);
      let clippingAncestor = null;
      for (let node = img.parentElement; node && node !== active.parentElement; node = node.parentElement) {
        const nodeStyle = getComputedStyle(node);
        if (['hidden', 'clip'].includes(nodeStyle.overflow)
          || ['hidden', 'clip'].includes(nodeStyle.overflowX)
          || ['hidden', 'clip'].includes(nodeStyle.overflowY)) {
          clippingAncestor = node.className || node.tagName;
          break;
        }
      }
      const visibleWidth = Math.max(0, Math.min(rect.right, innerWidth) - Math.max(rect.left, 0));
      const visibleHeight = Math.max(0, Math.min(rect.bottom, innerHeight) - Math.max(rect.top, 0));
      const visibleArea = visibleWidth * visibleHeight;
      const renderedArea = rect.width * rect.height;
      return {
        src: img.getAttribute('src'),
        alt: img.getAttribute('alt') || '',
        loaded: img.complete && img.naturalWidth > 0,
        natural: [img.naturalWidth, img.naturalHeight],
        rendered: [Math.round(rect.width), Math.round(rect.height)],
        position: [Math.round(rect.left), Math.round(rect.top)],
        objectFit: style.objectFit,
        objectPosition: style.objectPosition,
        transform: style.transform,
        intentionalCrop: Boolean(clippingAncestor && style.transform !== 'none'),
        clippingAncestor,
        viewportVisibleRatio: renderedArea ? Number((visibleArea / renderedArea).toFixed(3)) : 0,
        maxUpscale: img.naturalWidth && img.naturalHeight
          ? Number(Math.max(rect.width / img.naturalWidth, rect.height / img.naturalHeight).toFixed(3))
          : null,
      };
    });
    return { name: active.dataset.name, tiny, overflow, media };
  });
}

async function captureButtonStates({ selector, outputPrefix, target, sceneNumber }) {
  const buttons = page.locator(selector);
  const count = await buttons.count();
  for (let index = 0; index < count; index += 1) {
    const button = buttons.nth(index);
    const label = (await button.innerText()).trim();
    await button.click();
    await page.waitForTimeout(250);
    const slug = label.toLowerCase().replace(/[^a-z0-9\u4e00-\u9fff]+/g, '-').replace(/^-|-$/g, '') || String(index + 1);
    const filename = `${outputPrefix}-${String(index + 1).padStart(2, '0')}-${slug}.png`;
    const state = await inspectActiveScene();
    await page.screenshot({ path: join(outputDir, filename) });
    target.push({ scene: sceneNumber, index, label, filename, ...state });
  }
}

for (const group of ['ocean', 'product', 'dashboard']) {
  for (const version of ['preview', 'cloud', '0731']) {
    const name = `${group}-${version}`;
    const errors = [];
    const onConsole = message => { if (message.type() === 'error') errors.push(message.text()); };
    const onPageError = error => errors.push(error.message);
    page.on('console', onConsole);
    page.on('pageerror', onPageError);
    await page.goto(pathToFileURL(join(dashboardDir, 'demos', name, 'standalone.html')).href, { waitUntil: 'load' });
    await page.waitForTimeout(group === 'ocean' ? 2500 : 1000);
    const state = await page.evaluate(() => ({
      title: document.title,
      text: document.body.innerText.trim().slice(0, 160),
      children: document.body.children.length,
      background: getComputedStyle(document.body).backgroundColor,
      canvas: document.querySelectorAll('canvas').length,
    }));
    await page.screenshot({ path: join(outputDir, `demo-${name}.png`) });
    report.demos.push({ name, ...state, errors });
    page.off('console', onConsole);
    page.off('pageerror', onPageError);
  }
}

const presentationUrl = pathToFileURL(join(dashboardDir, 'presentation.html')).href;
await page.goto(presentationUrl, { waitUntil: 'load' });
await page.waitForTimeout(500);
const sceneCount = await page.locator('.scene').count();
for (let scene = 1; scene <= sceneCount; scene += 1) {
  await page.goto(`${presentationUrl}?scene=${scene}`, { waitUntil: 'load' });
  await page.waitForTimeout(250);
  const state = await inspectActiveScene();
  await page.screenshot({ path: join(outputDir, `scene-${String(scene).padStart(2, '0')}.png`) });
  report.scenes.push({ scene, ...state });

  if (await page.locator('.scene.active .metric-switch button').count()) {
    await captureButtonStates({
      selector: '.scene.active .metric-switch button',
      outputPrefix: `scene-${String(scene).padStart(2, '0')}-metric`,
      target: report.interactionStates.metrics,
      sceneNumber: scene,
    });
  }
  if (await page.locator('.scene.active .showcase-tabs button').count()) {
    await captureButtonStates({
      selector: '.scene.active .showcase-tabs button',
      outputPrefix: `scene-${String(scene).padStart(2, '0')}-comparison`,
      target: report.interactionStates.comparisons,
      sceneNumber: scene,
    });
  }
}

await browser.close();
await writeFile(join(outputDir, 'validation.json'), `${JSON.stringify(report, null, 2)}\n`);
const demoFailures = report.demos.filter(item => item.errors.length || (!item.text && !item.canvas));
const sceneFailures = report.scenes.filter(item => item.overflow.horizontal || item.overflow.vertical);
const allMediaStates = [
  ...report.scenes.map(item => ({ scene: item.scene, state: 'default', media: item.media })),
  ...report.interactionStates.metrics.map(item => ({ scene: item.scene, state: item.label, media: item.media })),
  ...report.interactionStates.comparisons.map(item => ({ scene: item.scene, state: item.label, media: item.media })),
];
const mediaFailures = allMediaStates.flatMap(item => item.media
  .filter(media => !media.loaded || !media.alt
    || (media.viewportVisibleRatio < 0.99 && !media.intentionalCrop)
    || media.maxUpscale > 1.5)
  .map(media => ({ scene: item.scene, state: item.state, ...media })));
process.stdout.write(JSON.stringify({
  sceneCount,
  demoFailures,
  sceneFailures,
  mediaFailures,
  interactionStateCounts: {
    metrics: report.interactionStates.metrics.length,
    comparisons: report.interactionStates.comparisons.length,
  },
  tinyScenes: report.scenes.filter(item => item.tiny.length).map(item => ({ scene: item.scene, tiny: item.tiny })),
}, null, 2));
if (demoFailures.length || sceneFailures.length || mediaFailures.length) process.exitCode = 1;
