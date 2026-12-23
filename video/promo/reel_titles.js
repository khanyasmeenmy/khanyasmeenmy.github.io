// Render the video's on-screen titles as transparent PNGs using a real browser
// (perfect Arabic shaping) and the website's own fonts. Every word's box is
// saved too, so the compositor can animate words one by one.
//
// All wording comes from the website itself (hero, search, seller section),
// except the closing invitation to visit the site.
// Usage: node titles.js <assetsDir>   (reads <assetsDir>/meta.json for the logo)
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const OUT = path.resolve(process.argv[2] || 'assets');
const meta = JSON.parse(fs.readFileSync(path.join(OUT, 'meta.json'), 'utf8'));

// [id, lines], each line: [text, style]. Styles: h = headline, g = gold headline,
// s = small, brand = brand name (site display face), url = address pill text.
const TITLES_DEFAULT = [
  ['brand', [['خان الياسمين', 'brand']]],
  ['tagline', [['سوق السوريين في ماليزيا', 's']]],
  ['k_hook', [['طعم البيت السوري', 'h'], ['صار قريب منك', 'g']]],
  ['k_real', [['أكل بيتي حقيقي', 'h'], ['من بائعين سوريين بماليزيا', 'g2']]],
  ['k_open', [['افتح المنتج', 'h'], ['وشوف كل التفاصيل', 'g2']]],
  ['k_order', [['اطلب مباشرة', 'h'], ['من البائع', 'g']]],
  ['k_shop', [['لكل محل', 'h'], ['صفحته الخاصة', 'g']]],
  ['k_cats', [['أكل وحلويات، مونة،', 'h3'], ['صابون، حرف وتطريز', 'g2']]],
  ['k_sell_eyebrow', [['عندك شغل من البيت؟', 's']]],
  ['k_sell', [['اعرض منتجاتك', 'h'], ['بخان الياسمين', 'g']]],
  ['t_visit', [['زوروا خان الياسمين', 'h2']]],
  ['url', [['khanyasmeenmy.github.io', 'url']]],
];
// TITLES_JSON=file.json renders another reel's titles (same [id, lines] format).
const TITLES = process.env.TITLES_JSON ? JSON.parse(fs.readFileSync(process.env.TITLES_JSON, 'utf8')) : TITLES_DEFAULT;

const CSS = `
@import url('https://fonts.googleapis.com/css2?family=Reem+Kufi:wght@600;700&family=IBM+Plex+Sans+Arabic:wght@500;600;700&display=block');
html,body{margin:0;background:transparent}
.t{display:inline-block;direction:rtl;text-align:center;padding:20px 30px;font-family:'IBM Plex Sans Arabic';color:#F6F1E6}
.l{display:block;white-space:nowrap}
.h{font-size:94px;font-weight:700;line-height:1.18}
.h3{font-size:80px;font-weight:700;line-height:1.2}
.h2{font-size:84px;font-weight:700;line-height:1.2}
.g{font-size:104px;font-weight:700;line-height:1.18;color:#E2C27A}
.g2{font-size:76px;font-weight:700;line-height:1.25;color:#E2C27A}
.s{font-size:46px;font-weight:600;color:#E9D9B2;letter-spacing:.2px}
.brand{font-family:'Reem Kufi','IBM Plex Sans Arabic';font-size:120px;font-weight:700;color:#F6F1E6;line-height:1.25}
.url{direction:ltr;font-size:50px;font-weight:700;color:#08241A;letter-spacing:.5px}
.n{font-size:60px;font-weight:700;color:#F6F1E6;line-height:1.25}
.big{font-size:150px;font-weight:700;color:#E2C27A;line-height:1.1}
.vs{font-family:'Reem Kufi','IBM Plex Sans Arabic';font-size:120px;font-weight:700;color:#08241A;line-height:1}
.w{display:inline-block}
`;

(async () => {
  const proxy = process.env.HTTPS_PROXY || process.env.https_proxy;
  const browser = await chromium.launch(proxy ? { proxy: { server: proxy, bypass: '127.0.0.1,localhost' } } : {});
  const pg = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  const info = {};
  for (const [id, lines] of TITLES) {
    const html = `<style>${CSS}</style><div class="t" id="t">${lines.map(([txt, st]) =>
      `<span class="l ${st}">${txt.split(' ').map(w => `<span class="w">${w}</span>`).join(' ')}</span>`).join('')}</div>`;
    await pg.setContent(html, { waitUntil: 'networkidle' });
    await pg.evaluate(() => document.fonts.ready);
    const el = await pg.$('#t');
    const box = await el.boundingBox();
    const words = await pg.evaluate(() => {
      const t = document.getElementById('t').getBoundingClientRect();
      return [...document.querySelectorAll('.w')].map((w, i) => {
        const r = w.getBoundingClientRect();
        return { i, line: [...w.parentElement.parentElement.children].indexOf(w.parentElement), x: r.left - t.left, y: r.top - t.top, w: r.width, h: r.height };
      });
    });
    await el.screenshot({ path: path.join(OUT, `title_${id}.png`), omitBackground: true });
    info[id] = { w: box.width, h: box.height, words };
  }
  // The real logo artwork from the site, rendered large.
  await pg.setContent(`<style>html,body{margin:0;background:transparent}</style><div id="l" style="width:520px;height:520px">${meta.logoSvg.replace(/width="44" height="44"/, 'width="520" height="520"')}</div>`);
  await (await pg.$('#l')).screenshot({ path: path.join(OUT, 'logo.png'), omitBackground: true });
  fs.writeFileSync(path.join(OUT, 'titles.json'), JSON.stringify(info, null, 1));
  await browser.close();
  console.log('rendered', Object.keys(info).length, 'titles + logo');
})().catch(e => { console.error(e.message); process.exit(1); });
