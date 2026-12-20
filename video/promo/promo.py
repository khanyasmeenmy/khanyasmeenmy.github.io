#!/usr/bin/env python3
"""Compose the Khan Al Yasmin website promo (1080x1920, 30 fps, silent).

Inputs are produced by capture.js (genuine screenshots of the website with live
public data) and titles.js (titles in the site's own fonts and wording).
Seller photos and the shop name are blurred until sellers opt in to advertising.

Pillow composes every frame; FFmpeg (libx264) encodes. Free tools only.
Usage: python3 promo.py <assetsDir> <out.mp4>
"""
import json
import math
import os
import random
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageChops

W, H, FPS = 1080, 1920, 30
DUR = 34.0

NIGHT = (8, 36, 26)
NIGHT2 = (14, 51, 36)
GREEN = (14, 90, 54)
BRASS = (184, 145, 63)
GOLD = (226, 194, 122)
IVORY = (246, 241, 230)
RED = (200, 16, 46)

# Phone geometry (base scale 1.0)
SCR_W, SCR_H = 660, 1428        # screen area (screenshots are 1170 x 2532)
BEZ = 20
PH_W, PH_H = SCR_W + 2 * BEZ, SCR_H + 2 * BEZ
SRC_W = 1170
K = SCR_W / SRC_W                # screenshot px -> screen px at scale 1
CSS = 3 * K                      # CSS px -> screen px at scale 1
PHONE_CY = 1215                  # phone centre y in the frame (base)
MAXS = 1.8                       # largest phone zoom
SB = 78                          # status bar height on the screen (screen px at scale 1)


# ------------------------------------------------------------------ easing

def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def prog(t, t0, t1):
    return clamp((t - t0) / (t1 - t0)) if t1 > t0 else (1.0 if t >= t1 else 0.0)


def e_out(x):
    return 1 - (1 - clamp(x)) ** 3


def e_inout(x):
    x = clamp(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def e_back(x):
    x = clamp(x)
    c1 = 1.70158
    return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2


def lerp(a, b, x):
    return a + (b - a) * x


# ------------------------------------------------------------------ helpers

def rounded_mask(w, h, r, ss=3):
    m = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), r * ss, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def with_alpha(im, a):
    if a >= 0.999:
        return im
    im = im.copy()
    im.putalpha(im.getchannel("A").point(lambda v, a=a: int(v * a)))
    return im


def paste(dst, src, x, y, alpha=1.0):
    """Alpha-composite src onto dst at (x, y), clipping at the frame edges."""
    if src is None or alpha <= 0.003:
        return
    x, y = int(round(x)), int(round(y))
    sx0, sy0 = max(0, -x), max(0, -y)
    sx1, sy1 = min(src.width, dst.width - x), min(src.height, dst.height - y)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    part = src.crop((sx0, sy0, sx1, sy1)) if (sx0 or sy0 or sx1 < src.width or sy1 < src.height) else src
    dst.alpha_composite(with_alpha(part, alpha), (x + sx0, y + sy0))


def glow_blob(r, color, a):
    im = Image.new("RGBA", (r * 2, r * 2), color + (0,))
    g = Image.radial_gradient("L").resize((r * 2, r * 2))
    im.putalpha(g.point(lambda v: int((255 - v) * a)))
    return im


def blur_regions(img, regions, scale=3, radius=26):
    """Blur seller photos / shop names (regions in CSS px)."""
    img = img.convert("RGB")
    for r in regions:
        pad = 4
        box = (max(0, int(r["x"] * scale) - pad), max(0, int(r["y"] * scale) - pad),
               min(img.width, int((r["x"] + r["w"]) * scale) + pad), min(img.height, int((r["y"] + r["h"]) * scale) + pad))
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        part = img.crop(box)
        small = part.resize((max(1, part.width // 8), max(1, part.height // 8)), Image.BILINEAR)
        part = small.resize(part.size, Image.BILINEAR).filter(ImageFilter.GaussianBlur(radius))
        img.paste(part, box[:2])
    return img


# ------------------------------------------------------------------ assets

class Assets:
    def __init__(self, d):
        self.d = d
        m = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
        self.meta = m
        L = lambda n: Image.open(os.path.join(d, n))
        self.home = L("home.png").convert("RGB")
        self.typing = [L("type_%d.png" % i).convert("RGB") for i in range(m["typeFrames"])]
        self.cats = blur_regions(L("cats.png"), m["catsBlur"])
        self.grid = blur_regions(L("grid.png"), m["gridBlur"])
        sell = L("sell.png").convert("RGB")
        # The sell section screenshot is the element only: put it on the page's background.
        self.sell = sell
        self.logo = L("logo.png").convert("RGBA")
        # The site's header stays pinned at the top while scrolling (sticky), so it
        # is kept on screen over scrolled content, as on a real phone.
        hh = int(round(m["header"]["h"] * 3))
        self.header = self.home.crop((0, 0, SRC_W, hh))
        # one continuous page from the category filters down the product list
        gs = int(round((m["gridTop"] - m["catsScrollY"]) * 3))
        self.long_gs = gs
        lp = Image.new("RGB", (SRC_W, gs + self.grid.height), (246, 241, 230))
        lp.paste(self.cats.crop((0, 0, SRC_W, gs)), (0, 0))
        lp.paste(self.grid, (0, gs))
        self.longpage = lp
        self.titles = json.load(open(os.path.join(d, "titles.json"), encoding="utf-8"))
        self.title_img = {k: L("title_%s.png" % k).convert("RGBA") for k in self.titles}
        # chips: the real category buttons, cut from the category screenshot
        self.chips = []
        for i in range(len(m["cats"])):
            c = L("chip_%d.png" % i).convert("RGBA")
            c.putalpha(rounded_mask(c.width, c.height, c.height // 2))  # real pill shape, no page corners
            self.chips.append(c)


# ------------------------------------------------------------------ phone

class Phone:
    def __init__(self):
        s = MAXS
        w, h = int(PH_W * s), int(PH_H * s)
        body = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(body)
        r_out = int(96 * s)
        d.rounded_rectangle((0, 0, w - 1, h - 1), r_out, fill=(18, 20, 19, 255))
        d.rounded_rectangle((3, 3, w - 4, h - 4), r_out - 3, outline=(120, 104, 70, 255), width=max(2, int(3 * s)))
        d.rounded_rectangle((int(6 * s), int(6 * s), w - int(6 * s), h - int(6 * s)), r_out - int(6 * s), outline=(40, 42, 40, 255), width=int(4 * s))
        self.body_hi = body
        self.mask_hi = rounded_mask(int(SCR_W * s), int(SCR_H * s), int(78 * s))
        isl = Image.new("RGBA", (int(190 * s), int(52 * s)), (0, 0, 0, 0))
        ImageDraw.Draw(isl).rounded_rectangle((0, 0, isl.width - 1, isl.height - 1), isl.height // 2, fill=(6, 6, 6, 255))
        self.island_hi = isl
        sh = Image.new("RGBA", (PH_W + 240, PH_H + 240), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((120, 150, 120 + PH_W, 150 + PH_H), 96, fill=(0, 0, 0, 170))
        self.shadow = sh.filter(ImageFilter.GaussianBlur(45))
        self._cache = {}

    @staticmethod
    def _status(scr, s, bg):
        d = ImageDraw.Draw(scr)
        light = sum(bg[:3]) < 380
        c = (250, 250, 250) if light else (20, 20, 20)
        y = int(30 * s)
        # time placeholder bars, signal, battery (simple icons, no text)
        x = int(64 * s)
        d.rounded_rectangle((x, y, x + int(58 * s), y + int(20 * s)), int(6 * s), fill=c)
        bx = scr.width - int(64 * s) - int(44 * s)
        d.rounded_rectangle((bx, y, bx + int(40 * s), y + int(20 * s)), int(6 * s), outline=c, width=max(1, int(3 * s)))
        d.rectangle((bx + int(5 * s), y + int(5 * s), bx + int(30 * s), y + int(15 * s)), fill=c)
        for k in range(4):
            hx = bx - int(56 * s) + k * int(10 * s)
            hh = int((6 + 4 * k) * s)
            d.rectangle((hx, y + int(20 * s) - hh, hx + int(6 * s), y + int(20 * s)), fill=c)

    def render(self, screen_src, s, src_box=None, header=None):
        """screen_src: full-res screenshot (1170 wide). src_box: crop in source px."""
        s = round(s, 3)
        key = s
        if key not in self._cache:
            if len(self._cache) > 6:
                self._cache.clear()
            w, h = int(PH_W * s), int(PH_H * s)
            self._cache[key] = (self.body_hi.resize((w, h), Image.BILINEAR),
                                self.mask_hi.resize((int(SCR_W * s), int(SCR_H * s)), Image.BILINEAR),
                                self.island_hi.resize((int(190 * s), int(52 * s)), Image.BILINEAR))
        body, mask, isl = self._cache[key]
        sb = int(SB * s)
        page_h = mask.size[1] - sb
        src_view = int(SRC_W * (SCR_H - SB) / SCR_W)
        if src_box is None:
            src_box = (0, 0, SRC_W, src_view)
        else:
            src_box = (src_box[0], src_box[1], src_box[2], src_box[1] + src_view)
        crop = screen_src.crop(src_box)
        if header is not None:
            crop = crop.copy()
            crop.paste(header, (0, 0))
        page = crop.resize((mask.size[0], page_h), Image.BICUBIC if s > 1.05 else Image.BILINEAR)
        # status bar in the colour of the top of the page (below the site's thin stripe)
        top_col = crop.getpixel((SRC_W // 2, 30))
        scr = Image.new("RGB", mask.size, top_col)
        scr.paste(page, (0, sb))
        self._status(scr, s, top_col)
        ph = body.copy()
        ph.paste(scr, (int(BEZ * s), int(BEZ * s)), mask)
        ph.alpha_composite(isl, ((ph.width - isl.width) // 2, int(BEZ * s + 22 * s)))
        return ph


# ------------------------------------------------------------------ titles

class Title:
    def __init__(self, img, info):
        self.img = img
        self.words = []
        for w in info["words"]:
            b = (int(w["x"]) - 6, int(w["y"]) - 4, int(w["x"] + w["w"]) + 6, int(w["y"] + w["h"]) + 6)
            b = (max(0, b[0]), max(0, b[1]), min(img.width, b[2]), min(img.height, b[3]))
            self.words.append((img.crop(b), b[0], b[1], w["line"]))
        a = img.getchannel("A").filter(ImageFilter.GaussianBlur(14))
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        sh.putalpha(a.point(lambda v: int(v * 0.55)))
        self.shadow = sh

    def draw(self, fr, cx, y, t, t_in, t_out=None, stagger=0.075, rise=46, scale=1.0):
        if t < t_in:
            return
        out = 1.0 - e_out(prog(t, t_out, t_out + 0.35)) if t_out else 1.0
        if out <= 0:
            return
        dy_out = (1 - out) * -40
        x0 = cx - self.img.width / 2
        a_all = e_out(prog(t, t_in, t_in + 0.5)) * out
        paste(fr, self.shadow, x0, y + 10 + dy_out, a_all)
        for i, (im, wx, wy, line) in enumerate(self.words):
            p = prog(t, t_in + i * stagger, t_in + i * stagger + 0.55)
            if p <= 0:
                continue
            a = e_out(p) * out
            dy = (1 - e_out(p)) * rise
            paste(fr, im, x0 + wx, y + wy + dy + dy_out, a)


# ------------------------------------------------------------------ background

class Background:
    def __init__(self):
        bw, bh = W + 240, H + 360
        bg = Image.new("RGB", (bw, bh), NIGHT)
        grad = Image.linear_gradient("L").resize((bw, bh))
        bg = Image.composite(Image.new("RGB", (bw, bh), NIGHT2), bg, grad)
        pat = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        d = ImageDraw.Draw(pat)
        step = 150
        for gy in range(-step, bh + step, step):
            for gx in range(-step, bw + step, step):
                ox = step // 2 if (gy // step) % 2 else 0
                cx, cy, r = gx + ox, gy, 46
                pts = []
                for k in range(16):  # 8-point star, like the site's lattice
                    a = math.pi * k / 8
                    rr = r if k % 2 == 0 else r * 0.62
                    pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
                d.polygon(pts, outline=BRASS + (34,), width=2)
        bg = bg.convert("RGBA")
        bg.alpha_composite(pat)
        vig = Image.radial_gradient("L").resize((bw, bh))
        bg = Image.composite(Image.new("RGBA", (bw, bh), (3, 16, 11, 255)), bg, vig.point(lambda v: int(clamp((v - 90) / 165) * 200)))
        self.bg = bg
        self.blobs = [(glow_blob(520, BRASS, 0.20), 0.07, 0.0), (glow_blob(460, GREEN, 0.35), 0.05, 2.0),
                      (glow_blob(380, RED, 0.08), 0.06, 4.0)]
        rnd = random.Random(3)
        self.parts = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(1.5, 4.2), rnd.uniform(18, 60), rnd.uniform(0, 6.28))
                      for _ in range(46)]

    def frame(self, t):
        ox = 120 + 60 * math.sin(t * 0.21)
        oy = 180 - t * 5.0
        fr = self.bg.crop((int(ox), int(oy), int(ox) + W, int(oy) + H))
        for i, (b, sp, ph) in enumerate(self.blobs):
            x = W * (0.5 + 0.42 * math.sin(t * sp * 6.28 + ph)) - b.width / 2
            y = H * (0.45 + 0.35 * math.cos(t * sp * 4.4 + ph * 1.3)) - b.height / 2
            paste(fr, b, x, y)
        d = ImageDraw.Draw(fr)
        for (x, y, r, sp, ph) in self.parts:
            yy = (y - t * sp) % H
            tw = 0.5 + 0.5 * math.sin(t * 2.2 + ph)
            a = int(40 + 120 * tw)
            d.ellipse((x - r, yy - r, x + r, yy + r), fill=GOLD + (a,))
        return fr


# ------------------------------------------------------------------ effects

def ring(fr, box, t, color=GOLD, width=6, radius=26, pulse=True, alpha=1.0):
    x0, y0, x1, y1 = box
    pad = 34
    w, h = int(x1 - x0) + 2 * pad, int(y1 - y0) + 2 * pad
    if w <= 0 or h <= 0 or alpha <= 0:
        return
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(lay).rounded_rectangle((pad, pad, w - pad, h - pad), radius, outline=color + (255,), width=width)
    glow = lay.filter(ImageFilter.GaussianBlur(12))
    p = 0.75 + 0.25 * math.sin(t * 7) if pulse else 1.0
    paste(fr, glow, x0 - pad, y0 - pad, alpha * p)
    paste(fr, glow, x0 - pad, y0 - pad, alpha * p * 0.6)
    paste(fr, lay, x0 - pad, y0 - pad, alpha)


def tap(fr, x, y, p):
    """Finger-tap ripple, p in 0..1."""
    if p <= 0 or p >= 1:
        return
    r = 18 + 70 * e_out(p)
    a = 1 - p
    lay = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.ellipse((100 - r, 100 - r, 100 + r, 100 + r), outline=IVORY + (int(230 * a),), width=6)
    rr = 26 * (1 - 0.4 * p)
    d.ellipse((100 - rr, 100 - rr, 100 + rr, 100 + rr), fill=IVORY + (int(170 * a),))
    paste(fr, lay, x - 100, y - 100)


def sweep(fr, p, strength=0.55):
    """Diagonal light sweep across the frame (transition accent)."""
    if p <= 0 or p >= 1:
        return
    band = Image.new("RGBA", (520, H + 800), (0, 0, 0, 0))
    row = [int(255 * strength * math.sin(math.pi * x / 519)) for x in range(520)]
    col = Image.new("L", (520, 1))
    col.putdata(row)
    band.putalpha(col.resize((520, H + 800)))
    band2 = Image.new("RGBA", band.size, (255, 240, 205, 0))
    band2.putalpha(band.getchannel("A"))
    rot = band2.rotate(-18, expand=True, resample=Image.BILINEAR)
    x = lerp(-rot.width, W, e_inout(p))
    paste(fr, rot, x, -400)


def burst(fr, cx, cy, p):
    """Expanding golden ring behind the logo."""
    if p <= 0 or p >= 1:
        return
    r = 120 + 520 * e_out(p)
    a = (1 - p) ** 1.5
    size = int(r * 2 + 60)
    lay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(lay).ellipse((30, 30, size - 30, size - 30), outline=GOLD + (int(220 * a),), width=7)
    paste(fr, lay.filter(ImageFilter.GaussianBlur(3)), cx - size / 2, cy - size / 2)


def shine(img, p):
    """Glossy shine across an RGBA image (logo, pill), p in 0..1."""
    if p <= 0 or p >= 1:
        return img
    w, h = img.size
    band = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(band)
    x = lerp(-w * 0.6, w * 1.3, p)
    d.polygon([(x, 0), (x + w * 0.22, 0), (x + w * 0.22 - h * 0.5, h), (x - h * 0.5, h)], fill=150)
    band = band.filter(ImageFilter.GaussianBlur(max(2, w // 40)))
    band = ImageChops.multiply(band, img.getchannel("A"))
    out = img.copy()
    out.alpha_composite(Image.merge("RGBA", (Image.new("L", (w, h), 255),) * 3 + (band,)))
    return out


# ------------------------------------------------------------------ scenes

class Promo:
    def __init__(self, assets_dir):
        self.A = Assets(assets_dir)
        self.bg = Background()
        self.ph = Phone()
        self.T = {k: Title(self.A.title_img[k], v) for k, v in self.A.titles.items()}
        logo = self.A.logo
        self.logo = logo.resize((300, 300), Image.LANCZOS)
        pad = Image.new("L", (520, 520), 0)
        pad.paste(self.logo.getchannel("A"), (110, 110))
        a = pad.filter(ImageFilter.GaussianBlur(48))
        g = Image.new("RGBA", pad.size, GOLD + (0,))
        g.putalpha(a.point(lambda v: int(v * 0.75)))
        self.logo_glow = g
        # Address pill
        url = self.A.title_img["url"]
        pw, phh = url.width + 90, url.height + 34
        pill = Image.new("RGBA", (pw, phh), (0, 0, 0, 0))
        ImageDraw.Draw(pill).rounded_rectangle((0, 0, pw - 1, phh - 1), phh // 2, fill=GOLD + (255,))
        pill.alpha_composite(url, ((pw - url.width) // 2, (phh - url.height) // 2))
        self.pill = pill
        m = self.A.meta
        self.search_css = m["search"]
        self.state_css = m["state"]
        self.order_btns = m["orderButtons"]
        # Long "page" used for the scroll from the homepage down to the product list.
        self.grid_h = self.A.grid.height
        # soft dark gradient behind captions at the top of the frame
        sc = Image.new("RGBA", (W, 620), NIGHT + (0,))
        sc.putalpha(Image.linear_gradient("L").resize((W, 620)).point(lambda v: int((255 - v) * 0.9)))
        self.scrim = sc
        tt = self.A.title_img["t_search"]
        pw, ph_ = tt.width + 80, tt.height + 40
        plate = Image.new("RGBA", (pw + 60, ph_ + 60), (0, 0, 0, 0))
        ImageDraw.Draw(plate).rounded_rectangle((30, 40, pw + 30, ph_ + 40), 44, fill=(0, 0, 0, 120))
        plate = plate.filter(ImageFilter.GaussianBlur(16))
        ImageDraw.Draw(plate).rounded_rectangle((30, 30, pw + 30, ph_ + 30), 44, fill=NIGHT + (235,), outline=BRASS + (200,), width=3)
        self.plate = plate

    # map CSS px on the phone screen to frame coordinates
    def screen_pt(self, cx, cy, s, css_x, css_y, scroll_px=0):
        left = cx - PH_W * s / 2 + BEZ * s
        top = cy - PH_H * s / 2 + BEZ * s + SB * s
        return left + css_x * CSS * s, top + (css_y * 3 - scroll_px) * K * s

    def phone_at(self, fr, screen, s, cx, cy, alpha=1.0, src_box=None, shadow=True, header=None):
        im = self.ph.render(screen, s, src_box, header)
        if shadow:
            sh = self.ph.shadow
            if abs(s - 1) > 0.01:
                sh = sh.resize((int(sh.width * s), int(sh.height * s)), Image.BILINEAR)
            paste(fr, sh, cx - sh.width / 2, cy - sh.height / 2 + 30 * s, alpha * 0.9)
        paste(fr, im, cx - im.width / 2, cy - im.height / 2, alpha)

    def frame(self, t):
        fr = self.bg.frame(t)
        A, T = self.A, self.T
        if 3.6 < t < 29.9:
            paste(fr, self.scrim, 0, 0, e_out(prog(t, 3.6, 4.2)) * (1 - e_out(prog(t, 29.4, 29.9))))
        view_h = int(SRC_W * (SCR_H - SB) / SCR_W)  # source px visible below the status bar

        # ---------- 1. Logo reveal (0 - 3.6)
        if t < 4.2:
            p_in = prog(t, 0.15, 1.0)
            p_out = prog(t, 3.0, 3.7)
            s = lerp(0.55, 1.0, e_back(p_in)) * lerp(1.0, 0.6, e_inout(p_out))
            cy = lerp(760, 330, e_inout(p_out))
            burst(fr, W / 2, cy, prog(t, 0.35, 1.6))
            burst(fr, W / 2, cy, prog(t, 0.6, 2.0))
            a = e_out(p_in) * (1 - e_out(prog(t, 3.2, 3.8)))
            lg = self.logo_glow
            paste(fr, lg.resize((int(lg.width * s), int(lg.height * s))), W / 2 - lg.width * s / 2, cy - lg.height * s / 2,
                  a * (0.6 + 0.4 * math.sin(t * 3)))
            logo = shine(self.logo, prog(t, 1.2, 2.1))
            lw = int(300 * s)
            paste(fr, logo.resize((lw, lw), Image.LANCZOS), W / 2 - lw / 2, cy - lw / 2, a)
            if t < 3.7:
                T["brand"].draw(fr, W / 2, 960, t, 0.9, 3.05, stagger=0.12)
                T["tagline"].draw(fr, W / 2, 1150, t, 1.5, 3.05, stagger=0.06)
            sweep(fr, prog(t, 3.1, 3.9), 0.35)

        # ---------- 2. Homepage (3.4 - 8.4)
        if 3.4 <= t < 8.9:
            p = prog(t, 3.4, 4.5)
            cy = lerp(H + 900, PHONE_CY, e_out(p))
            rot = lerp(-9, 0, e_out(p))
            s = lerp(0.86, 1.0, e_out(p))
            if t < 8.4:
                im = self.ph.render(A.home, s)
                if abs(rot) > 0.05:
                    im = im.rotate(rot, expand=True, resample=Image.BICUBIC)
                paste(fr, self.ph.shadow, W / 2 - self.ph.shadow.width / 2, cy - self.ph.shadow.height / 2 + 30, e_out(p))
                paste(fr, im, W / 2 - im.width / 2, cy - im.height / 2)
            T["t_home"].draw(fr, W / 2, 150, t, 3.9, 8.0)

        # ---------- 3. Search: zoom in, real typing, state filter (8.4 - 13.6)
        if 8.4 <= t < 13.6:
            sc = self.search_css
            focus_css = (sc["x"] + sc["w"] / 2, sc["y"] + sc["h"] / 2)
            z = e_inout(prog(t, 8.4, 9.3)) * (1 - e_inout(prog(t, 12.8, 13.6)))
            s = lerp(1.0, 1.42, z)
            # keep the search box centred around y=1180 while zoomed
            fx, fy = focus_css[0] * CSS - SCR_W / 2, focus_css[1] * CSS + SB - SCR_H / 2
            cx = W / 2 - fx * (s - 1)
            cy = lerp(PHONE_CY, 1230 - fy * s, z)
            # typing: type_0 = focused, then one letter at a time
            ti = 0
            for i, tt in enumerate([9.3, 9.75, 10.1, 10.45, 10.8][:len(A.typing)]):
                if t >= tt:
                    ti = i
            screen = A.typing[ti] if t >= 9.3 else A.home
            if t >= 12.8:
                screen = A.typing[-1]
            self.phone_at(fr, screen, s, cx, cy)
            box = lambda r: (*self.screen_pt(cx, cy, s, r["x"], r["y"]),
                             *self.screen_pt(cx, cy, s, r["x"] + r["w"], r["y"] + r["h"]))
            a_r1 = e_out(prog(t, 9.2, 9.6)) * (1 - e_out(prog(t, 11.2, 11.5)))
            ring(fr, box(sc), t, alpha=a_r1, radius=int(18 * s))
            st = self.state_css
            a_r2 = e_out(prog(t, 11.3, 11.7)) * (1 - e_out(prog(t, 12.7, 13.0)))
            ring(fr, box(st), t, alpha=a_r2, radius=int(14 * s))
            sx, sy = self.screen_pt(cx, cy, s, st["x"] + st["w"] * 0.7, st["y"] + st["h"] / 2)
            tap(fr, sx, sy, prog(t, 11.75, 12.35))
            pa = e_out(prog(t, 8.5, 9.0)) * (1 - e_out(prog(t, 13.1, 13.5)))
            paste(fr, self.plate, (W - self.plate.width) / 2, 120, pa)
            T["t_search"].draw(fr, W / 2, 150, t, 8.6, 13.2)

        # ---------- 4. Categories (13.6 - 18.6)
        if 13.6 <= t < 18.6:
            p = e_inout(prog(t, 13.6, 14.25))
            # page scroll: homepage slides up, category screen comes from below
            hh = A.header.height
            strip = Image.new("RGB", (SRC_W, view_h * 2), (246, 241, 230))
            strip.paste(A.typing[-1].crop((0, 0, SRC_W, view_h)), (0, 0))
            strip.paste(A.longpage.crop((0, hh, SRC_W, hh + view_h)), (0, view_h))
            off = int(p * (view_h - hh))
            q = e_inout(prog(t, 14.1, 14.8)) * (1 - e_inout(prog(t, 18.0, 18.6)))
            pcx, ps = lerp(W / 2, 330, q), lerp(1.0, 0.8, q)
            pcy = lerp(PHONE_CY, 1180, q)
            self.phone_at(fr, strip, ps, pcx, pcy, src_box=(0, off, SRC_W, off + view_h), header=A.header)
            # the real category buttons cascade in beside the phone
            out = 1 - e_out(prog(t, 17.9, 18.4))
            for i, ch in enumerate(A.chips):
                pc = prog(t, 14.6 + i * 0.17, 14.6 + i * 0.17 + 0.5)
                if pc <= 0:
                    continue
                sc_ = 0.72 * e_back(pc)
                cw, chh = max(1, int(ch.width * sc_)), max(1, int(ch.height * sc_))
                img = ch.resize((cw, chh), Image.LANCZOS)
                x = 815 - cw / 2 + (1 - e_out(pc)) * 120 + 6 * math.sin(t * 1.5 + i)
                y = 600 + i * 150 + 5 * math.cos(t * 1.2 + i)
                sh = Image.new("RGBA", (cw + 50, chh + 50), (0, 0, 0, 0))
                ImageDraw.Draw(sh).rounded_rectangle((25, 32, cw + 25, chh + 32), chh // 2, fill=(0, 0, 0, 130))
                paste(fr, sh.filter(ImageFilter.GaussianBlur(10)), x - 25, y - 25, out * e_out(pc))
                paste(fr, img, x, y, out * e_out(pc))
            T["t_cats"].draw(fr, W / 2, 150, t, 13.8, 18.2)

        # ---------- 5. Product list scroll + order (18.6 - 24.4)
        if 18.6 <= t < 24.4:
            p = e_inout(prog(t, 18.7, 24.2))
            lp = A.longpage
            max_off = int((lp.height - view_h) * 0.8)
            cur = int(p * max_off)
            self.phone_at(fr, lp, 1.0, W / 2, PHONE_CY, src_box=(0, cur, SRC_W, cur + view_h), header=A.header)
            p0 = 1.0
            # tap on a real "اطلب" (order) button while it is visible
            if p0 >= 1 and self.order_btns:
                cur_g = cur - A.long_gs   # scroll position relative to the product strip
                for b in self.order_btns:
                    by = b["y"] * 3 - cur_g
                    if 0.45 * view_h < by < 0.8 * view_h:
                        x, y = self.screen_pt(W / 2, PHONE_CY, 1.0, b["x"] + b["w"] / 2, b["y"] + b["h"] / 2, cur_g)
                        ring(fr, (x - b["w"] * CSS / 2, y - b["h"] * CSS / 2, x + b["w"] * CSS / 2, y + b["h"] * CSS / 2),
                             t, radius=22, alpha=0.9)
                        break
            T["t_order"].draw(fr, W / 2, 150, t, 18.8, 24.0)

        # ---------- 6. Sell on Khan Al Yasmin (24.4 - 29.8)
        if 24.4 <= t < 29.8:
            p = e_inout(prog(t, 24.4, 25.0))
            sv = A.sell
            sell_h = sv.height
            page = Image.new("RGB", (SRC_W, max(sell_h + A.header.height, view_h)), (246, 241, 230))
            page.paste(sv, (0, A.header.height))
            q = e_inout(prog(t, 25.2, 29.4))
            off = int(q * max(0, page.height - view_h))
            # horizontal slide between pages (like swiping to a new section)
            dx = (1 - p) * W * 1.1
            if p < 1:
                gpad = A.longpage
                goff = int((gpad.height - view_h) * 0.8)
                self.phone_at(fr, gpad, lerp(1.0, 0.9, p), W / 2 - p * W * 1.1, PHONE_CY,
                              src_box=(0, goff, SRC_W, goff + view_h), header=A.header)
                self.phone_at(fr, page, lerp(0.9, 1.0, p), W / 2 + dx, PHONE_CY, src_box=(0, off, SRC_W, off + view_h), header=A.header)
            else:
                self.phone_at(fr, page, 1.0, W / 2, PHONE_CY, src_box=(0, off, SRC_W, off + view_h), header=A.header)
            T["t_sell_eyebrow"].draw(fr, W / 2, 110, t, 24.6, 29.4)
            T["t_sell"].draw(fr, W / 2, 190, t, 24.8, 29.4)
            sweep(fr, prog(t, 24.2, 25.0), 0.3)

        # ---------- 7. End card (29.6 - 34)
        if t >= 29.6:
            p_out = e_inout(prog(t, 29.6, 30.4))
            if p_out < 1:
                page = Image.new("RGB", (SRC_W, max(A.sell.height + A.header.height, view_h)), (246, 241, 230))
                page.paste(A.sell, (0, A.header.height))
                off = max(0, page.height - view_h)
                self.phone_at(fr, page, lerp(1.0, 0.7, p_out), W / 2, lerp(PHONE_CY, H + 600, p_out),
                              src_box=(0, off, SRC_W, off + view_h), alpha=1 - p_out * 0.5, header=A.header)
            cy = 640
            pl = prog(t, 30.0, 30.9)
            burst(fr, W / 2, cy, prog(t, 30.1, 31.4))
            s = e_back(pl)
            if s > 0.01:
                lw = int(280 * s)
                lg = self.logo_glow
                paste(fr, lg.resize((int(lg.width * s), int(lg.height * s))), W / 2 - lg.width * s / 2, cy - lg.height * s / 2,
                      0.5 + 0.4 * math.sin(t * 3))
                logo = shine(self.logo, prog(t, 31.6, 32.4))
                paste(fr, logo.resize((lw, lw), Image.LANCZOS), W / 2 - lw / 2, cy - lw / 2, e_out(pl))
            T["brand"].draw(fr, W / 2, 820, t, 30.5, None, stagger=0.1)
            T["tagline"].draw(fr, W / 2, 1000, t, 30.9, None)
            T["t_visit"].draw(fr, W / 2, 1150, t, 31.4, None)
            pp = prog(t, 31.9, 32.5)
            if pp > 0:
                s2 = e_back(pp)
                pill = shine(self.pill, prog(t, 32.6, 33.4))
                pw, phh = max(1, int(pill.width * s2)), max(1, int(pill.height * s2))
                paste(fr, pill.resize((pw, phh), Image.LANCZOS), W / 2 - pw / 2, 1330 + (pill.height - phh) / 2, e_out(pp))
            sweep(fr, prog(t, 29.5, 30.3), 0.3)

        # global fade in
        a = e_out(prog(t, 0, 0.4))
        out = fr.convert("RGB")
        if a < 1:
            out = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), out, a)
        return out


def load_warp(path):
    """Optional time map: JSON {"points": [[out_t, src_t], ...]} (both increasing).
    Output time out_t shows the source animation at src_t (piecewise linear),
    so scenes can be re-timed to a voice-over without changing the design."""
    pts = json.load(open(path))["points"]
    def f(t):
        for (a0, b0), (a1, b1) in zip(pts, pts[1:]):
            if t <= a1:
                return b0 + (b1 - b0) * (t - a0) / (a1 - a0)
        return pts[-1][1]
    return f, pts[-1][0]


def main():
    assets, out = sys.argv[1], sys.argv[2]
    only = float(sys.argv[3]) if len(sys.argv) > 3 else None
    pr = Promo(assets)
    warp, dur = (lambda t: t), DUR
    if os.environ.get("PROMO_WARP"):
        warp, dur = load_warp(os.environ["PROMO_WARP"])
    if only is not None:  # preview a single frame (output time)
        pr.frame(warp(only)).save(out)
        return
    audio = os.environ.get("PROMO_AUDIO")
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-"]
    cmd += ["-i", audio, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-shortest"] if audio else ["-an"]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-profile:v", "high", "-level", "4.2",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(round(dur * FPS))
    for i in range(n):
        proc.stdin.write(pr.frame(warp(i / FPS)).tobytes())
        if i % 150 == 0:
            print("frame %d/%d" % (i, n), flush=True)
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ffmpeg failed")
    print("done:", out)


if __name__ == "__main__":
    main()
