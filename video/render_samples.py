#!/usr/bin/env python3
"""Phase 1 test: render sample videos from generated sample photos.

No real vendor or product data is used. The two sample products mirror the
shape of the store's Firestore documents (products + vendor fields).
"""
import argparse
import json
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

import fetch_fonts
import render

HERE = os.path.dirname(os.path.abspath(__file__))

SAMPLES = [
    {   # Arabic description -> Arabic video
        "id": "sample_ar",
        "name_ar": "صابون الغار الحلبي",
        "name_en": "Aleppo laurel soap",
        "cat": "soap",
        "price": 18,
        "desc": "صابون حلبي تقليدي مصنوع يدوياً من زيت الزيتون وزيت الغار، ومعتّق لمدة سنتين. لطيف على البشرة ومناسب لكل العائلة.",
        "shop": "بيت الصابون (عينة)",
        "city": "كوالالمبور",
        "image": "soap",
    },
    {   # English description -> English video
        "id": "sample_en",
        "name_ar": "زعتر بلدي",
        "name_en": "Syrian Za'atar Blend, 250 g",
        "cat": "pantry",
        "price": 15.5,
        "desc": "Hand-blended za'atar with wild thyme, toasted sesame and tangy sumac. Perfect with olive oil and warm fresh bread.",
        "shop": "Sample Pantry",
        "city": "Shah Alam",
        "image": "zaatar",
    },
]


# ------------------------------------------------------------ sample photo art

def _wood(w, h, rnd):
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        k = y / h
        d.line([(0, y), (w, y)], fill=(int(150 - 40 * k), int(104 - 30 * k), int(66 - 22 * k)))
    for _ in range(120):
        y = rnd.uniform(0, h)
        c = rnd.randint(-22, 14)
        d.line([(0, y), (w, y + rnd.uniform(-8, 8))], fill=(120 + c, 82 + c, 50 + c), width=rnd.randint(1, 3))
    return im.filter(ImageFilter.GaussianBlur(1.2))


def _linen(w, h, rnd):
    im = Image.new("RGB", (w, h), (232, 222, 203))
    d = ImageDraw.Draw(im)
    for _ in range(4000):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        c = rnd.randint(-14, 10)
        d.point((x, y), fill=(232 + c, 222 + c, 203 + c))
    g = Image.radial_gradient("L").resize((w, h))
    return Image.composite(Image.new("RGB", (w, h), (196, 182, 156)), im, g.point(lambda v: int(v * 0.6)))


def _soft_shadow(size, box, blur, alpha):
    sh = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse(box, fill=(0, 0, 0, alpha))
    return sh.filter(ImageFilter.GaussianBlur(blur))


def _cube(d, x, y, s, top, left, right):
    """Isometric-ish soap bar at (x, y) top-front corner."""
    h = s * 0.62
    t = s * 0.36
    d.polygon([(x, y), (x + s, y), (x + s + t, y - t * 0.7), (x + t, y - t * 0.7)], fill=top)
    d.polygon([(x, y), (x + s, y), (x + s, y + h), (x, y + h)], fill=left)
    d.polygon([(x + s, y), (x + s + t, y - t * 0.7), (x + s + t, y + h - t * 0.7), (x + s, y + h)], fill=right)
    # stamped seal on the front face
    cx, cy, r = x + s / 2, y + h / 2, s * 0.2
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(left[0] - 30, left[1] - 30, left[2] - 25), width=max(2, int(s * 0.02)))
    d.ellipse((cx - r * 0.55, cy - r * 0.55, cx + r * 0.55, cy + r * 0.55), outline=(left[0] - 30, left[1] - 30, left[2] - 25), width=max(2, int(s * 0.015)))


def _leaf(img, cx, cy, length, angle, color):
    lw = int(length * 0.34)
    leaf = Image.new("RGBA", (int(length), lw), (0, 0, 0, 0))
    d = ImageDraw.Draw(leaf)
    d.ellipse((0, 0, length - 1, lw - 1), fill=color + (255,))
    d.line([(length * 0.05, lw / 2), (length * 0.95, lw / 2)], fill=(color[0] + 40, color[1] + 50, color[2] + 30, 255), width=3)
    leaf = leaf.rotate(angle, expand=True, resample=Image.BICUBIC)
    img.alpha_composite(leaf, (int(cx - leaf.width / 2), int(cy - leaf.height / 2)))


def sample_soap(path):
    rnd = random.Random(7)
    w, h = 900, 900
    img = _wood(w, h, rnd).convert("RGBA")
    back = Image.new("RGBA", (w, h), (52, 40, 30, 255))
    mask = Image.linear_gradient("L").resize((w, h)).point(lambda v: 255 - min(255, int(v * 2.2)))
    img = Image.composite(back, img, mask)
    img.alpha_composite(_soft_shadow((w, h), (150, 620, 800, 760), 30, 150))
    d = ImageDraw.Draw(img)
    top, left, right = (150, 142, 84), (126, 122, 66), (98, 94, 50)
    _cube(d, 210, 560, 260, top, left, right)
    _cube(d, 470, 600, 240, (160, 148, 88), (132, 126, 70), (104, 98, 54))
    _cube(d, 330, 400, 250, (170, 160, 96), (140, 136, 76), (110, 104, 58))
    for i, (cx, cy, ang) in enumerate([(700, 380, 30), (760, 450, -10), (650, 470, 60), (735, 320, 75), (800, 380, 15)]):
        _leaf(img, cx, cy, 170, ang, (52 + i * 4, 92 + i * 3, 46))
    img = img.convert("RGB").filter(ImageFilter.GaussianBlur(0.6))
    ImageDraw.Draw(img).text((18, h - 30), "SAMPLE IMAGE", fill=(235, 225, 205))
    img.save(path, quality=88)


def sample_zaatar(path):
    rnd = random.Random(11)
    w, h = 900, 1100
    img = _linen(w, h, rnd).convert("RGBA")
    img.alpha_composite(_soft_shadow((w, h), (180, 900, 760, 1020), 28, 140))
    d = ImageDraw.Draw(img)
    # glass jar
    jx0, jy0, jx1, jy1 = 250, 330, 650, 960
    d.rounded_rectangle((jx0, jy0, jx1, jy1), 60, fill=(120, 116, 66, 255))
    for _ in range(9000):  # speckled za'atar mix: thyme, sesame, sumac
        x, y = rnd.uniform(jx0 + 14, jx1 - 14), rnd.uniform(jy0 + 70, jy1 - 14)
        c = rnd.random()
        col = (235, 222, 180) if c < 0.12 else (140, 40, 40) if c < 0.22 else (rnd.randint(70, 110), rnd.randint(92, 120), rnd.randint(40, 60))
        r = rnd.uniform(1.2, 3.2)
        d.ellipse((x - r, y - r * 0.6, x + r, y + r * 0.6), fill=col + (255,))
    glass = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glass)
    gd.rounded_rectangle((jx0, jy0, jx1, jy1), 60, outline=(255, 255, 255, 120), width=6)
    gd.rounded_rectangle((jx0 + 30, jy0 + 90, jx0 + 70, jy1 - 60), 20, fill=(255, 255, 255, 60))
    img.alpha_composite(glass)
    # brass lid
    d.rounded_rectangle((jx0 - 10, jy0 - 70, jx1 + 10, jy0 + 20), 22, fill=(184, 145, 63, 255))
    for k in range(6):
        d.line([(jx0, jy0 - 50 + k * 12), (jx1, jy0 - 50 + k * 12)], fill=(160, 124, 50, 255), width=3)
    # label
    d.rounded_rectangle((jx0 + 70, 560, jx1 - 70, 760), 18, fill=(246, 241, 230, 255), outline=(184, 145, 63, 255), width=4)
    d.line([(jx0 + 110, 630), (jx1 - 110, 630)], fill=(8, 36, 26, 255), width=10)
    d.line([(jx0 + 140, 680), (jx1 - 140, 680)], fill=(200, 16, 46, 255), width=6)
    # small olive-oil bowl
    d.ellipse((600, 860, 840, 980), fill=(246, 241, 230, 255))
    d.ellipse((620, 872, 820, 950), fill=(170, 150, 40, 255))
    img = img.convert("RGB").filter(ImageFilter.GaussianBlur(0.5))
    ImageDraw.Draw(img).text((18, h - 30), "SAMPLE IMAGE", fill=(90, 80, 60))
    img.save(path, quality=88)


ART = {"soap": sample_soap, "zaatar": sample_zaatar}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    ap.add_argument("--only", help="render only this sample id")
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    fonts = os.path.join(HERE, "fonts")
    fetch_fonts.main(fonts)
    results = []
    for s in SAMPLES:
        if a.only and s["id"] != a.only:
            continue
        img = os.path.join(out, s["id"] + ".jpg")
        ART[s["image"]](img)
        info = render.render(s, img, os.path.join(out, s["id"] + ".mp4"), fonts, os.path.join(out, "work"))
        info["id"] = s["id"]
        results.append(info)
        print("rendered %s: %s, %s, %s" % (s["id"], info["lang"], info["size"], info["price"]))
    with open(os.path.join(out, "results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
