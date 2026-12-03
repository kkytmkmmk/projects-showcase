/* Export the generated public SVGs as PNGs for documents such as Loop.
   Run scripts/build.py first. Use an existing Playwright installation; this
   helper never installs a package/browser or connects to an application.
   SHOWCASE_PLAYWRIGHT_MODULE selects an existing @playwright/test module.
   SHOWCASE_BROWSER_CHANNEL optionally selects an installed browser channel. */
const { readFileSync } = require('node:fs');
const { resolve } = require('node:path');
const { createServer } = require('node:http');
const assert = require('node:assert/strict');
const { chromium } = require(process.env.SHOWCASE_PLAYWRIGHT_MODULE || '@playwright/test');
const root = resolve(__dirname, '..');
const keys = Object.keys(JSON.parse(readFileSync(resolve(root, 'diagrams/content.json'))));
assert.ok(keys.every(key => /^[a-z]+(?:-[a-z]+)*$/.test(key)));
const allowed = new Set(keys.map(key => '/diagrams/' + key + '.svg'));

(async () => {
  const server = createServer((req, res) => {
    const path = new URL(req.url, 'http://localhost').pathname;
    if (req.method !== 'GET' || !allowed.has(path)) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { 'Content-Type': 'image/svg+xml', 'Cache-Control': 'no-store' });
    res.end(readFileSync(resolve(root, '.' + path)));
  });
  await new Promise(done => server.listen(0, '127.0.0.1', done));
  const origin = 'http://127.0.0.1:' + server.address().port;
  let browser;
  try {
    browser = await chromium.launch({ headless: true, ...(process.env.SHOWCASE_BROWSER_CHANNEL ? { channel: process.env.SHOWCASE_BROWSER_CHANNEL } : {}) });
    for (const key of keys) {
      const context = await browser.newContext({ viewport: { width: 1240, height: 1000 }, deviceScaleFactor: 1.5, serviceWorkers: 'block' });
      const blocked = [], errors = [];
      try {
        await context.route('**/*', route => {
          const req = route.request(), url = new URL(req.url());
          if (url.origin === origin && req.method() === 'GET' && allowed.has(url.pathname)) return route.continue();
          blocked.push('Unexpected request'); return route.abort();
        });
        const page = await context.newPage();
        page.on('pageerror', error => errors.push(error.message));
        assert.equal((await page.goto(origin + '/diagrams/' + key + '.svg')).status(), 200);
        await page.evaluate(() => document.fonts.ready);
        assert.equal(await page.locator('script, foreignObject, image, a').count(), 0);
        // Check exported text stays inside its own SVG, including multi-line labels.
        assert.ok(await page.locator('svg').evaluate(svg => [...svg.querySelectorAll('text')].every(text => {
          const b = text.getBBox(); return b.x >= 0 && b.y >= 0 && b.x + b.width <= svg.viewBox.baseVal.width && b.y + b.height <= svg.viewBox.baseVal.height;
        })), key + ': clipped SVG text');
        assert.ok(await page.locator('svg').evaluate(svg => [...svg.querySelectorAll('g[data-step]')].every(group => {
          const rect = group.querySelector('rect').getBBox();
          return [...group.querySelectorAll('text')].every(text => {
            const b = text.getBBox(); return b.x >= rect.x && b.y >= rect.y && b.x + b.width <= rect.x + rect.width && b.y + b.height <= rect.y + rect.height;
          });
        })), key + ': text exceeds its step box');
        await page.locator('svg').screenshot({ path: resolve(root, 'diagrams', key + '.png') });
        assert.deepEqual(blocked, []); assert.deepEqual(errors, []); assert.deepEqual(await context.cookies(), []);
      } finally { await context.close(); }
    }
    console.log('Exported ' + keys.length + ' public diagram PNGs in isolated contexts; external requests 0.');
  } finally { await browser?.close(); await new Promise(done => server.close(done)); }
})().catch(error => { console.error(error); process.exitCode = 1; });
