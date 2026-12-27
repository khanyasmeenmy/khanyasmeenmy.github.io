// Renders index.html frame by frame (window.renderAt(t)) to an MP4, or test frames.
// Usage: node render.js <assetsDir: node_modules/ and img/> out.mp4 [--page newyear.html] [--dur 34] [--t 1,2,3]
// Optional: --audio voice.wav  --warp warp.json ({"points":[[out_t,src_t],...]})
const { chromium } = require('playwright');
const http = require('http'), fs = require('fs'), path = require('path'), { spawn } = require('child_process');
const A = process.argv.slice(2), opt = k => { const i = A.indexOf(k); return i >= 0 ? A[i + 1] : null; };
const ASSETS = path.resolve(A[0]), OUT = path.resolve(A[1]), HERE = __dirname, FPS = 30;
const PAGE = opt('--page') || 'index.html';   // or newyear.html
const types = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.jpg': 'image/jpeg', '.png': 'image/png' };
const srv = http.createServer((q, r) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  const page = path.join(HERE, PAGE);
  const f = u === '/' || u === '/' + PAGE ? page : path.join(ASSETS, u);
  if (!f.startsWith(ASSETS) && f !== page) { r.writeHead(403); return r.end(); }
  fs.readFile(f, (e, b) => { if (e) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': types[path.extname(f)] || 'application/octet-stream' }); r.end(b); });
}).listen(8131);
let warp = t => t, dur = parseFloat(opt('--dur') || '34');
if (opt('--warp')) {
  const pts = JSON.parse(fs.readFileSync(opt('--warp'), 'utf8')).points;
  warp = t => { for (let i = 1; i < pts.length; i++) if (t <= pts[i][0]) { const [a0, b0] = pts[i - 1], [a1, b1] = pts[i]; return b0 + (b1 - b0) * (t - a0) / (a1 - a0); } return pts[pts.length - 1][1]; };
  dur = pts[pts.length - 1][0];
}
(async () => {
  const proxy = process.env.HTTPS_PROXY;
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'], ...(proxy ? { proxy: { server: proxy, bypass: '127.0.0.1,localhost' } } : {}) });
  const pg = await b.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  pg.on('pageerror', e => console.error('pageerror', e.message));
  await pg.goto('http://127.0.0.1:8131/' + PAGE);
  await pg.waitForFunction(() => document.title === 'ready', null, { timeout: 120000 });
  if (opt('--t')) {
    for (const ts of opt('--t').split(',')) { await pg.evaluate(t => window.renderAt(t), warp(parseFloat(ts))); await pg.screenshot({ path: OUT.replace('.png', `_${ts}.png`) }); }
  } else {
    const args = ['-y', '-hide_banner', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-'];
    if (opt('--audio')) args.push('-i', opt('--audio'), '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '192k', '-shortest');
    args.push('-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart');
    if (!opt('--audio')) args.push('-an');
    args.push(OUT);
    const ff = spawn('ffmpeg', args, { stdio: ['pipe', 'inherit', 'inherit'] });
    const n = Math.round(dur * FPS);
    for (let i = 0; i < n; i++) {
      await pg.evaluate(t => window.renderAt(t), warp(i / FPS));
      const buf = await pg.screenshot({ type: 'jpeg', quality: 94 });
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      if (i % 60 === 0) console.log(`frame ${i}/${n}`);
    }
    ff.stdin.end(); await new Promise(r => ff.on('close', r));
  }
  await b.close(); srv.close();
})().catch(e => { console.error(e); process.exit(1); });
