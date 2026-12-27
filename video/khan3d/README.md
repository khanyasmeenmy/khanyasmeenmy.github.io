# Khan Al Yasmin 3D reel

`index.html` builds a real-time 3D scene with three.js. `render.js` drives it frame by frame (`window.renderAt(t)`) in headless Chromium (SwiftShader WebGL) and encodes the frames with FFmpeg. Everything is free.

Setup:
- An assets folder needs `node_modules/` with `three@0.170`, `world-atlas@2` and `topojson-client@3`.
- It also needs `img/card_0..5.jpg` and `img/photo_0..7.jpg`: real product cards and photos from the live site's captures, from a seller who consented.

Usage:
- Test frames: `node render.js <assets> out.png --t 1,5,9`
- Full video: `node render.js <assets> out.mp4 --dur 34`
- With a voice-over: add `[--audio voice.wav] [--warp warp.json]`.

The 3D objects are generic: a box, a bulb, a shutter, the khan's arch, stalls and a globe. The logo is the site's own. No product, price or seller is invented.
