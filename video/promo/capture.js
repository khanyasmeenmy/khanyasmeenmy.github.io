// Capture genuine phone-size screenshots of the Khan Al Yasmin website.
//
// Serves this repository's own index.html (the same page GitHub Pages serves)
// on localhost, loads the live public data from Firestore exactly as a visitor's
// browser does, and saves viewport screenshots at 3x (1170 x 2532).
//
// The official Firebase web SDK files normally fetched from www.gstatic.com are
// served from the identical npm package (FIREBASE_SDK_DIR), because that host
// is not reachable from every build machine. Nothing is written to Firebase.
//
// Usage: node capture.js <outDir>   (env FIREBASE_SDK_DIR=<npm firebase package dir>)
const { chromium } = require('playwright');
const fs = require('fs');
const http = require('http');
const path = require('path');

const OUT = path.resolve(process.argv[2] || 'assets');
const ROOT = path.resolve(__dirname, '..', '..');
const SDK = process.env.FIREBASE_SDK_DIR;
const SEARCH_WORD = 'مونة'; // a real category word on the site

function serve() {
  return new Promise(res => {
    const srv = http.createServer((q, r) => {
      const f = path.join(ROOT, decodeURIComponent(q.url.split('?')[0]).replace(/\/$/, '/index.html'));
      if (!f.startsWith(ROOT) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); }
      r.writeHead(200, { 'content-type': f.endsWith('.html') ? 'text/html; charset=utf-8' : 'application/octet-stream' });
      fs.createReadStream(f).pipe(r);
    }).listen(0, '127.0.0.1', () => res(srv));
  });
}

// Regions inside the current viewport/clip that show seller photos or the shop name.
const blurRegions = ([top, height]) => {
  const out = [];
  const add = (r, k) => {
    const y = r.top + scrollY - top;
    if (y < height && y + r.height > 0 && r.width > 0) out.push({ k, x: r.left, y, w: r.width, h: r.height });
  };
  document.querySelectorAll('#grid img, #show img, #vendorList img').forEach(i => add(i.getBoundingClientRect(), 'img'));
  document.querySelectorAll('body *').forEach(n => {
    if (n.children.length === 0 && /سفرة السلطان/.test(n.textContent)) add(n.getBoundingClientRect(), 'txt');
  });
  return out;
};

(async () => {
  if (!SDK || !fs.existsSync(path.join(SDK, 'firebase-app.js'))) throw new Error('Set FIREBASE_SDK_DIR to the npm firebase@10.14.1 package directory.');
  fs.mkdirSync(OUT, { recursive: true });
  const srv = await serve();
  const proxy = process.env.HTTPS_PROXY || process.env.https_proxy;
  const browser = await chromium.launch(proxy ? { proxy: { server: proxy, bypass: '127.0.0.1,localhost' } } : {});
  // Reduced motion makes the site show every section fully revealed (its own setting).
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true, locale: 'ar', reducedMotion: 'reduce' });
  const pg = await ctx.newPage();
  const errors = [];
  pg.on('pageerror', e => errors.push(e.message));
  await pg.route(/www\.gstatic\.com\/firebasejs\/10\.14\.1\/(firebase-[a-z]+\.js)/, r => {
    const f = r.request().url().match(/(firebase-[a-z]+\.js)/)[1];
    r.fulfill({ path: path.join(SDK, f), contentType: 'text/javascript' });
  });
  await pg.goto(`http://127.0.0.1:${srv.address().port}/index.html`);
  await pg.waitForFunction(() => document.querySelectorAll('#grid > *').length > 0, null, { timeout: 30000 });
  // wait for the homepage counters (products / shops / states) to finish counting up
  await pg.waitForFunction(() => { const n = [...document.querySelectorAll('#top *')].filter(e => e.children.length === 0 && /^[0-9]+$/.test(e.textContent.trim())); return n.length > 0 && n.every(e => e.textContent.trim() !== '0'); }, null, { timeout: 20000 }).catch(() => {});
  await pg.waitForTimeout(3000);
  const meta = { capturedAt: new Date().toISOString(), viewport: [390, 844], scale: 3 };
  const rect = (sel) => pg.evaluate(s => { const r = document.querySelector(s).getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height }; }, sel);

  // 1. Homepage, top of page, exactly as a phone visitor sees it.
  await pg.screenshot({ path: path.join(OUT, 'home.png') });
  meta.homeBlur = await pg.evaluate(blurRegions, [0, 844]);
  meta.search = await rect('#top form');
  meta.header = await pg.evaluate(() => { const h = document.querySelector('header'); return { h: h.getBoundingClientRect().height, position: getComputedStyle(h).position }; });
  meta.state = await rect('#top select');

  // 2. Typing into the real search box (no results are shown on this screen).
  const inp = await pg.$('#top input');
  await inp.focus();
  await pg.waitForTimeout(250);
  await pg.screenshot({ path: path.join(OUT, 'type_0.png') });
  for (let i = 1; i <= SEARCH_WORD.length; i++) {
    await inp.fill(SEARCH_WORD.slice(0, i));
    await pg.waitForTimeout(200);
    await pg.screenshot({ path: path.join(OUT, `type_${i}.png`) });
  }
  meta.typeFrames = SEARCH_WORD.length + 1;
  await inp.fill('');
  await pg.evaluate(() => document.activeElement.blur());

  // 3. Category filters at the top of the product list.
  await pg.evaluate(() => scrollTo(0, document.getElementById('products').getBoundingClientRect().top + scrollY - 70));
  await pg.waitForTimeout(600);
  await pg.screenshot({ path: path.join(OUT, 'cats.png') });
  meta.catsBlur = await pg.evaluate(blurRegions, [await pg.evaluate(() => scrollY), 844]);
  meta.cats = await pg.evaluate(() => [...document.querySelectorAll('#cats > *')].map(c => c.innerText.trim()));
  // each real category button on its own (the row scrolls sideways on phones)
  const chips = await pg.$$('#cats > *');
  for (let i = 0; i < chips.length; i++) await chips[i].screenshot({ path: path.join(OUT, `chip_${i}.png`) });
  await pg.evaluate(() => { document.getElementById('cats').scrollLeft = 0; scrollTo(0, document.getElementById('products').getBoundingClientRect().top + scrollY - 70); });
  await pg.waitForTimeout(400);
  await pg.screenshot({ path: path.join(OUT, 'cats.png') });

  // 4. A tall strip of the real product list (for a smooth scroll), with blur regions.
  meta.catsScrollY = await pg.evaluate(() => scrollY);
  const gTop = await pg.evaluate(() => document.getElementById('grid').getBoundingClientRect().top + scrollY - 20);
  meta.gridTop = gTop;
  const GH = 1900;
  await pg.screenshot({ path: path.join(OUT, 'grid.png'), fullPage: true, clip: { x: 0, y: gTop, width: 390, height: GH } });
  meta.gridBlur = await pg.evaluate(blurRegions, [gTop, GH]);
  meta.orderButtons = await pg.evaluate(([top, h]) => [...document.querySelectorAll('#grid a, #grid button')].filter(b => /اطلب/.test(b.textContent)).map(b => { const r = b.getBoundingClientRect(); return { x: r.left, y: r.top + scrollY - top, w: r.width, h: r.height }; }).filter(r => r.y < h), [gTop, GH]);

  // 5. The "sell on Khan Al Yasmin" section.
  const sell = await pg.$('#sell');
  await sell.scrollIntoViewIfNeeded();
  await pg.waitForTimeout(400);
  await sell.screenshot({ path: path.join(OUT, 'sell.png') });

  // 6. The real logo artwork and the site's own wording used in captions.
  meta.logoSvg = await pg.evaluate(() => document.querySelector('header .logo svg').outerHTML);
  meta.siteText = await pg.evaluate(() => ({
    eyebrow: document.querySelector('#top').innerText.split('\n').map(s => s.trim()).filter(Boolean).slice(0, 4),
    sellTitle: document.querySelector('#sell h2, #sell h3') && document.querySelector('#sell h2, #sell h3').innerText.trim(),
  }));
  meta.errors = errors;
  fs.writeFileSync(path.join(OUT, 'meta.json'), JSON.stringify(meta, null, 1));
  await browser.close();
  srv.close();
  console.log('captured', fs.readdirSync(OUT).length, 'files; page errors:', errors.length);
})().catch(e => { console.error(e.message); process.exit(1); });
