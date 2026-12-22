// Unblurred captures of the LIVE site (main's index.html) with live public data.
const { chromium } = require('playwright');
const fs = require('fs'), http = require('http'), path = require('path');
const ROOT = path.resolve(process.argv[2]), OUT = path.resolve(process.argv[3]), SDK = process.env.FIREBASE_SDK_DIR;
const srv = http.createServer((q, r) => { const f = path.join(ROOT, decodeURIComponent(q.url.split('?')[0]).replace(/\/$/, '/index.html'));
  if (!fs.existsSync(f)) { r.writeHead(404); return r.end() } r.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); fs.createReadStream(f).pipe(r) }).listen(8124, '127.0.0.1');
(async () => {
  const proxy = process.env.HTTPS_PROXY || process.env.https_proxy;
  const br = await chromium.launch(proxy ? { proxy: { server: proxy, bypass: '127.0.0.1,localhost' } } : {});
  const ctx = await br.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true, locale: 'ar', reducedMotion: 'reduce' });
  const pg = await ctx.newPage(); const errors = []; pg.on('pageerror', e => errors.push(e.message));
  await pg.route(/www\.gstatic\.com\/firebasejs\/10\.14\.1\/(firebase-[a-z]+\.js)/, r => r.fulfill({ path: path.join(SDK, r.request().url().match(/(firebase-[a-z]+\.js)/)[1]), contentType: 'text/javascript' }));
  // never let the capture write anything
  await pg.route(/firestore\.googleapis\.com.*(:commit|:batchWrite|Write\/channel)/, r => r.abort());
  await pg.goto('http://127.0.0.1:8124/index.html');
  await pg.waitForFunction(() => document.querySelectorAll('#grid > *').length > 0, null, { timeout: 40000 });
  await pg.waitForFunction(() => { const n = [...document.querySelectorAll('#top .num')]; return n.length && n.every(e => e.textContent.trim() !== '0') }, null, { timeout: 20000 }).catch(() => {});
  await pg.waitForTimeout(3500);
  const meta = { capturedAt: new Date().toISOString() };
  const rect = s => pg.evaluate(s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height } }, s);
  await pg.screenshot({ path: OUT + '/home.png' });
  meta.header = await pg.evaluate(() => document.querySelector('header').getBoundingClientRect().height);
  meta.search = await rect('#top form');
  meta.stats = await rect('#top .stats');
  meta.counts = await pg.evaluate(() => [...document.querySelectorAll('#top .stat')].map(s => s.innerText.replace(/\n/g, ' ')));
  // product cards on their own (real photos, names, prices)
  await pg.evaluate(() => scrollTo(0, document.getElementById('grid').getBoundingClientRect().top + scrollY - 200));
  await pg.waitForTimeout(1500);
  const cards = await pg.$$('#grid > *'); meta.cards = [];
  for (let i = 0; i < Math.min(8, cards.length); i++) { await cards[i].scrollIntoViewIfNeeded(); await pg.waitForTimeout(500);
    await cards[i].screenshot({ path: `${OUT}/card_${i}.png` }); meta.cards.push(await cards[i].innerText()); }
  // category chips + products screen
  await pg.evaluate(() => scrollTo(0, document.getElementById('products').getBoundingClientRect().top + scrollY - 70)); await pg.waitForTimeout(1200);
  await pg.screenshot({ path: OUT + '/products.png' });
  const chips = await pg.$$('#cats > *'); meta.cats = [];
  for (let i = 0; i < chips.length; i++) { await chips[i].screenshot({ path: `${OUT}/chip_${i}.png` }); meta.cats.push((await chips[i].innerText()).trim()) }
  await pg.evaluate(() => { document.getElementById('cats').scrollLeft = 0 });
  // long strip of the product list
  const gTop = await pg.evaluate(() => document.getElementById('products').getBoundingClientRect().top + scrollY - 70);
  meta.stripTop = gTop;
  await pg.screenshot({ path: OUT + '/strip.png', fullPage: true, clip: { x: 0, y: gTop, width: 390, height: 2600 } });
  // product window: open the first product
  await pg.evaluate(() => scrollTo(0, document.getElementById('grid').getBoundingClientRect().top + scrollY - 200)); await pg.waitForTimeout(500);
  const first = await pg.$('#grid > * img, #grid > *'); await first.click(); await pg.waitForTimeout(2500);
  await pg.screenshot({ path: OUT + '/dlg.png' });
  meta.dlgTitle = await pg.evaluate(() => document.getElementById('dlgTitle').textContent);
  meta.dlgWho = await pg.evaluate(() => document.getElementById('dlgWho').textContent);
  // scroll inside the dialog to the order form
  await pg.evaluate(() => { const d = document.getElementById('dlg'); d.scrollTop = 0; });
  const btnInfo = await pg.evaluate(() => { const d = document.getElementById('dlg'); const b = [...d.querySelectorAll('button,a')].find(x => /اطلب|واتساب/.test(x.textContent)); if (!b) return null; b.scrollIntoView({ block: 'center' }); const r = b.getBoundingClientRect(); return { text: b.textContent.trim(), x: r.x, y: r.y, w: r.width, h: r.height } });
  await pg.waitForTimeout(500); meta.orderBtn = btnInfo;
  await pg.screenshot({ path: OUT + '/dlg_order.png' });
  await pg.keyboard.press('Escape'); await pg.waitForTimeout(400);
  // shop page
  const vid = await pg.evaluate(() => { const a = document.querySelector('#dlgWho a'); return a && a.getAttribute('href') });
  meta.shopHref = vid;
  await pg.evaluate(h => { location.hash = h.replace('#', '') }, vid); await pg.waitForTimeout(3500);
  await pg.evaluate(() => scrollTo(0, 0)); await pg.waitForTimeout(500);
  await pg.screenshot({ path: OUT + '/shop.png' });
  await pg.screenshot({ path: OUT + '/shop_full.png', fullPage: true });
  // sell section
  await pg.evaluate(() => { location.hash = 'top' }); await pg.waitForTimeout(1500);
  const sell = await pg.$('#sell'); await sell.scrollIntoViewIfNeeded(); await pg.waitForTimeout(500);
  await sell.screenshot({ path: OUT + '/sell.png' });
  meta.logoSvg = await pg.evaluate(() => document.querySelector('header .logo svg').outerHTML);
  meta.errors = errors;
  fs.writeFileSync(OUT + '/meta.json', JSON.stringify(meta, null, 1));
  await br.close(); srv.close(); console.log('ok', JSON.stringify({ cards: meta.cards.length, cats: meta.cats, dlg: meta.dlgTitle, who: meta.dlgWho, btn: meta.orderBtn, shop: meta.shopHref, counts: meta.counts, errors }));
})().catch(e => { console.error('ERR', e.message); process.exit(1) });
