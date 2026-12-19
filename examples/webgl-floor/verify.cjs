// Usage: node verify.cjs URL report-base clear|quad|stock|canvas
const { chromium } = require('playwright');
const { PNG } = require('pngjs');
const fs = require('node:fs');

async function main() {
  const [, , url, output, scene] = process.argv;
  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--disable-background-networking']
  });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
    const errors = [];
    const messages = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('console', m => {
      const s = m.text().slice(0, 350);
      if (m.type() === 'error' || /unable to find method|uncaught exception|shader error/i.test(s)) errors.push(s);
      if (/error|warning|URP|shader|pipeline|OpenGL|engine version|exception/i.test(s)) messages.push(s);
    });
    page.on('dialog', async d => { errors.push(d.message()); await d.dismiss(); });
    await page.goto(url);
    await page.waitForFunction(() => ['ready', 'failed'].includes(window.probe), null, { timeout: 60000 });
    await page.waitForTimeout(850);
    const png = PNG.sync.read(await page.locator('canvas').screenshot({ path: output + '.png' }));
    function pixel(x, y) {
      const i = (Math.floor(png.width * x) + Math.floor(png.height * y) * png.width) * 4;
      return [...png.data.slice(i, i + 4)];
    }
    const edge = pixel(.1, .1), center = pixel(.5, .5);
    let green = 0, pink = 0;
    for (let i = 0; i < png.data.length; i += 4) {
      const r = png.data[i], g = png.data[i+1], b = png.data[i+2];
      if (g > r + 60 && g > b + 20) green++;
      if (r > 200 && b > 200 && g < 40) pink++;
    }
    const stats = await page.evaluate(() => {
      const canvas = document.querySelector('canvas');
      return { ready: window.probe, webgl2: !!canvas.getContext('webgl2'),
               size: [canvas.width, canvas.height], id: navigator.userAgent };
    });
    const frac = green / (png.width * png.height);
    const blue = edge[2] > edge[0] && edge[2] > edge[1] && edge.join() === pixel(.9, .9).join();
    const draw = scene === 'clear' ? center.join() === edge.join() && !green :
      frac > .18 && frac < .19 && center[1] > center[0] + 60;
    const valid = stats.ready === 'ready' && stats.webgl2 && stats.size.join() === '1280,720' &&
      blue && draw && !pink && !errors.length;
    const report = { valid, edge, center, green, pink, frac, errors, messages, ...stats };
    fs.writeFileSync(output + '.json', JSON.stringify(report, null, 2));
    console.log(JSON.stringify({ valid, edge, center, green, pink, errors: errors.slice(0, 2) }));
    if (!valid) process.exitCode = 2;
  } finally {
    await browser.close();
  }
}
main().catch(e => { console.error(e); process.exitCode = 1; });
