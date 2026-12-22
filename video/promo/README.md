# Website promo pipeline (free tools only)

1. `capture.js` – opens this repository's own `index.html` (the page GitHub Pages
   serves) in Chromium at phone size (390x844 @3x) with the **live public data**,
   and saves real screenshots: homepage, typing in the real search box, category
   buttons, product list, the "sell on Khan Al Yasmin" section, plus the real logo SVG.
   Nothing is written to Firebase. The Firebase web SDK is served from the official
   npm package (`npm pack firebase@10.14.1`) because www.gstatic.com may be blocked.
2. `titles.js` – renders the on-screen titles in the site's fonts (IBM Plex Sans
   Arabic, Reem Kufi). Wording comes from the site, except "زوروا خان الياسمين".
3. `promo.py` – composes every frame with Pillow (phone mock-up, motion, highlights,
   word-by-word titles, light effects) and encodes H.264 with FFmpeg. No audio track.

Seller photos and the shop name are **blurred** until sellers opt in to appearing
in adverts. Nothing is invented: no products, sellers, prices or features.

```
npm pack firebase@10.14.1 && tar xzf firebase-10.14.1.tgz      # once
FIREBASE_SDK_DIR=$PWD/package node capture.js assets
node titles.js assets
python3 promo.py assets promo.mp4            # or: python3 promo.py assets frame.png 12.5
```
Needs Node with Playwright + Chromium, Python 3 with Pillow 10+, FFmpeg.

## Reel v5 (unblurred, seller consented)

Captures the live page (pass the folder holding the live `index.html`), with no blur
(سفرة السلطان agreed), plus a product window and the shop page. Nothing is written to Firebase.

```
FIREBASE_SDK_DIR=$PWD/package node reel_capture.js <siteDir> a5
node reel_titles.js a5
python3 reel.py a5 reel.mp4            # or: python3 reel.py a5 f.png 3.1,9.0  (still frames)
```
