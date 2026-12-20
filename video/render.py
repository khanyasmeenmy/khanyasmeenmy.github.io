#!/usr/bin/env python3
"""Render a silent 1080x1920 product marketing video using only free local tools.

Pillow draws the moving picture layers (blurred backdrop, gently zooming product
photo, brand panels); FFmpeg + libass draw all text, which gives correct Arabic
shaping and right-to-left layout; libx264 encodes the result.

No network, no paid services, no API keys. Input is a product dict shaped like the
store's Firestore `products` document plus vendor fields (see render_samples.py).
"""
import math
import os
import re
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H, FPS = 1080, 1920, 30
DURATION = 14.0

NIGHT = (8, 36, 26)
NIGHT2 = (14, 51, 36)
IVORY = (246, 241, 230)
BRASS = (184, 145, 63)
BRASS_SOFT = (233, 217, 178)
RED = (200, 16, 46)

SITE = "khanyasmeenmy.github.io"
TEXT = {
    "ar": {"brand": "خان الياسمين", "tagline": "سوق السوريين في ماليزيا",
           "by": "من {shop}", "ask_price": "السعر عند التواصل",
           "cta": "اطلب الآن من موقعنا", "wa": "واتساب {wa}"},
    "en": {"brand": "Khan Al Yasmin", "tagline": "Syrian marketplace in Malaysia",
           "by": "By {shop}", "ask_price": "Price on request",
           "cta": "Order now on our website", "wa": "WhatsApp {wa}"},
}

ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
LATIN = re.compile(r"[A-Za-z]")

# Text timeline (seconds): when each element fades in.
T_BRAND, T_NAME, T_DESC, T_SHOP, T_PRICE, T_CTA = 0.5, 1.1, 2.3, 3.6, 5.0, 7.5


# ----------------------------------------------------------------- content helpers

def detect_lang(p):
    """One video per product, in the language its description is written in."""
    s = p.get("desc") or ""
    ar, la = len(ARABIC.findall(s)), len(LATIN.findall(s))
    if ar or la:
        return "ar" if ar >= la else "en"
    return "ar" if ARABIC.search(p.get("name_ar") or "") else "en"


def product_name(p, lang):
    ar, en = (p.get("name_ar") or "").strip(), (p.get("name_en") or "").strip()
    if lang == "ar":
        return ar if ARABIC.search(ar) else (en or ar)
    return en or ar


def price_text(p, lang):
    """Same format as the store's rm(): 'RM 18' or 'RM 18.50'; 0 means ask."""
    try:
        n = float(p.get("price") or 0)
    except (TypeError, ValueError):
        n = 0
    if n <= 0:
        return None
    s = ("%.2f" % n) if n % 1 else ("%d" % n)
    if "." not in s and n >= 1000:
        s = "{:,}".format(int(n))
    return "RM " + s


def clip(s, limit):
    s = re.sub(r"\s+", " ", s or "").strip()
    if len(s) <= limit:
        return s
    cut = s[:limit].rsplit(" ", 1)[0].rstrip(" ,.،؛;:-")
    return cut + "…"


def ass_escape(s):
    return (s or "").replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ")


# ----------------------------------------------------------------- drawing helpers

def ease_out(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def ease_out_back(x):
    x = min(1.0, max(0.0, x))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def ease_in_out(x):
    x = min(1.0, max(0.0, x))
    return 0.5 - 0.5 * math.cos(math.pi * x)


def rounded_mask(size, radius, scale=4):
    w, h = size
    m = Image.new("L", (w * scale, h * scale), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * scale - 1, h * scale - 1), radius * scale, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def rounded_rect(size, radius, fill, alpha=255, outline=None, width=0):
    w, h = size
    s = 4
    im = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w * s - 1, h * s - 1), radius * s, fill=fill + (alpha,),
                        outline=(outline + (255,)) if outline else None, width=width * s)
    return im.resize((w, h), Image.LANCZOS)


def logo_mark(size):
    """The store's jasmine logo (same geometry as the SVG in index.html)."""
    s = 8
    px = size * s / 44.0
    im = Image.new("RGBA", (size * s, size * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, size * s - 1, size * s - 1), 12 * px, fill=BRASS + (255,))
    c = 22 * px
    for k in range(5):
        a = math.radians(72 * k)
        pts = []
        for i in range(64):
            t = 2 * math.pi * i / 64
            x, y = 3.6 * math.cos(t), 9 * math.sin(t) - 7
            xr, yr = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
            pts.append((c + xr * px, c + yr * px))
        d.polygon(pts, fill=NIGHT + (255,))
    r = 3.4 * px
    d.ellipse((c - r, c - r, c + r, c + r), fill=RED + (255,))
    return im.resize((size, size), Image.LANCZOS)


def shadow(size, radius, blur, alpha):
    w, h = size
    pad = blur * 3
    im = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((pad, pad, pad + w, pad + h), radius, fill=(0, 0, 0, alpha))
    return im.filter(ImageFilter.GaussianBlur(blur)), pad


def fade_layer(layer, a):
    if a >= 1:
        return layer
    if a <= 0:
        return None
    l2 = layer.copy()
    l2.putalpha(l2.getchannel("A").point(lambda v: int(v * a)))
    return l2


# ----------------------------------------------------------------- layout

FONT_FILES = {
    "bold": "IBMPlexSansArabic-Bold.ttf",
    "medium": "IBMPlexSansArabic-Medium.ttf",
    "kufi": "ReemKufi-Bold.ttf",
}
# ASS family names of the files above (libass looks fonts up by family).
ASS_FAMILY = {"bold": ("IBM Plex Sans Arabic", True), "medium": ("IBM Plex Sans Arabic Medium", False),
              "kufi": ("Reem Kufi", True)}
TEXT_W = 840          # width of wrapped text lines inside the panel
LINE = 1.08           # line advance as a multiple of the ASS font size


class Measure:
    """Measures text with the real font files, using Pillow's basic layout so it
    behaves the same on every machine. ASS font sizes are line heights, so they
    are converted to em sizes first. Unshaped Arabic measures slightly wider than
    shaped Arabic, which errs on the safe side."""

    def __init__(self, fonts_dir):
        self.dir = fonts_dir
        self.cache = {}

    def font(self, key, ass_size):
        k = (key, ass_size)
        if k not in self.cache:
            path = os.path.join(self.dir, FONT_FILES[key])
            basic = ImageFont.Layout.BASIC
            ref = ImageFont.truetype(path, 1000, layout_engine=basic)
            asc, dsc = ref.getmetrics()
            em = max(1, int(round(ass_size * 1000.0 / (asc + dsc))))
            self.cache[k] = ImageFont.truetype(path, em, layout_engine=basic)
        return self.cache[k]

    def width(self, key, size, text):
        return self.font(key, size).getlength(text)

    def lines(self, key, size, text, width=TEXT_W):
        if not text:
            return 0
        f = self.font(key, size)
        n, cur = 1, ""
        for w in text.split(" "):
            trial = (cur + " " + w) if cur else w
            if cur and f.getlength(trial) > width:
                n, cur = n + 1, w
            else:
                cur = trial
        return n


class Layout:
    def __init__(self, photo, lang, name, desc, shop_line, wa_line, price, cta_text, meas):
        self.lang = lang
        self.logo_y, self.logo = 56, 112
        self.brand_y = self.logo_y + self.logo + 44          # centre of brand name
        self.tag_y = self.brand_y + 62                       # centre of tagline
        self.brand_size, self.tag_size = 72, 40
        self.brand_font = "kufi" if lang == "en" else "bold"  # Reem Kufi Bold lacks the dot of Arabic kha

        # Shrink long names / descriptions until they fit their line budget.
        for self.name_size in (88, 78, 68, 60):
            self.name_lines = meas.lines("bold", self.name_size, name)
            if self.name_lines <= 2:
                break
        self.name_lines = min(self.name_lines, 3)
        self.desc = desc
        for self.desc_size in (54, 49, 45):
            self.desc_lines = meas.lines("medium", self.desc_size, self.desc)
            if self.desc_lines <= 4:
                break
        while self.desc_lines > 4 and len(self.desc) > 40:
            self.desc = clip(self.desc, len(self.desc) - 15)
            self.desc_lines = meas.lines("medium", self.desc_size, self.desc)
        self.shop_size = 46
        self.shop_lines = meas.lines("bold", self.shop_size, shop_line)
        self.wa_lines = meas.lines("bold", self.shop_size, wa_line.replace("\u2066", "").replace("\u2069", ""))

        self.cta_size, self.site_size = 48, 36
        self.cta_h = 100
        self.cta_w = int(min(W - 200, max(620, meas.width("bold", self.cta_size, cta_text) + 140)))

        pad_top, gap, pad_bottom = 58, 26, 96
        h = pad_top
        self.name_y = h
        h += self.name_lines * self.name_size * LINE + gap
        self.desc_y = h
        if self.desc_lines:
            h += self.desc_lines * self.desc_size * LINE + gap
        self.shop_y = h
        h += self.shop_lines * self.shop_size * LINE
        self.wa_y = h
        h += self.wa_lines * self.shop_size * LINE
        if self.shop_lines or self.wa_lines:
            h += gap + 14
        self.cta_rel = h
        h += self.cta_h + pad_bottom
        self.panel_h = int(h)
        self.panel_x, self.panel_w = 60, W - 120
        self.panel_y = H - 56 - self.panel_h
        for k in ("name_y", "desc_y", "shop_y", "wa_y"):
            setattr(self, k, int(self.panel_y + getattr(self, k)))
        self.cta_box = ((W - self.cta_w) // 2, int(self.panel_y + self.cta_rel), self.cta_w, self.cta_h)
        self.site_y = self.cta_box[1] + self.cta_h + 44

        # Photo card fills the space between the brand block and the panel.
        top = self.tag_y + 56
        max_h = self.panel_y - 64 - top
        max_w = 940
        pw, ph = photo.size
        r = min(max_w / pw, max_h / ph)
        r = min(r, 1.3 * max(1.0, 900.0 / max(pw, ph)))  # don't over-stretch small photos
        self.card_w, self.card_h = int(pw * r), int(ph * r)
        self.card_x = (W - self.card_w) // 2
        self.card_y = top + (max_h - self.card_h) // 2

        self.price_size = 68
        self.badge_h = 116
        if not price.startswith("RM"):
            self.price_size = 52
        self.badge_w = int(max(300, meas.width("bold", self.price_size, price) + 110))
        side = self.card_x + self.card_w - self.badge_w // 2 - 28 if lang == "en" else self.card_x + self.badge_w // 2 + 28
        self.badge_center = (int(side), self.card_y + self.card_h - 4)


# ----------------------------------------------------------------- frames

def build_static(photo, lay):
    bg = ImageOps.fit(photo.convert("RGB"), (W, H), Image.LANCZOS)
    bg = bg.resize((W // 4, H // 4), Image.LANCZOS).filter(ImageFilter.GaussianBlur(10)).resize((W, H), Image.LANCZOS)
    tint = Image.new("RGB", (W, H), NIGHT)
    bg = Image.blend(bg, tint, 0.62)
    # soft vignette towards the bottom so the panel always reads well
    grad = Image.linear_gradient("L").resize((W, H))
    bg = Image.composite(Image.new("RGB", (W, H), NIGHT), bg, grad.point(lambda v: int(v * 0.55)))
    return bg.convert("RGBA")


def render_frames(photo, lay, has_price):
    """Yield RGB frame bytes."""
    base = build_static(photo, lay)
    cw, ch = lay.card_w, lay.card_h
    zoom_max = 1.12
    src = photo.convert("RGB").resize((int(cw * zoom_max) + 2, int(ch * zoom_max) + 2), Image.LANCZOS)
    mask = rounded_mask((cw, ch), 28)
    sh, pad = shadow((cw, ch), 28, 26, 150)
    border = rounded_rect((cw + 8, ch + 8), 32, NIGHT, alpha=0, outline=BRASS, width=3)
    logo = logo_mark(lay.logo)
    panel = rounded_rect((lay.panel_w, lay.panel_h), 34, NIGHT2, alpha=232, outline=BRASS, width=2)
    badge_w, badge_h = lay.badge_w, lay.badge_h
    badge = rounded_rect((badge_w, badge_h), badge_h // 2, RED, outline=BRASS_SOFT, width=3) if has_price else None
    cta = rounded_rect((lay.cta_w, lay.cta_h), lay.cta_h // 2, BRASS)

    # Pan direction alternates by language just for variety.
    pan = 1 if lay.lang == "en" else -1
    n = int(DURATION * FPS)
    for i in range(n):
        t = i / FPS
        fr = base.copy()
        # brand logo
        a = ease_out((t - 0.2) / 0.6)
        if a > 0:
            fr.alpha_composite(fade_layer(logo, a), ((W - lay.logo) // 2, lay.logo_y + int((1 - a) * -20)))
        # photo card: rise + fade in, then slow Ken Burns zoom/pan for the whole clip
        a = ease_out(t / 0.9)
        dy = int((1 - a) * 60)
        z = 1.0 + (zoom_max - 1.0) * ease_in_out(t / DURATION)
        vw, vh = cw * zoom_max / z, ch * zoom_max / z
        sw, sh_ = src.size
        cx = sw / 2 + pan * (sw - vw) / 2 * 0.6 * ease_in_out(t / DURATION)
        cy = sh_ / 2 - (sh_ - vh) / 2 * 0.3 * ease_in_out(t / DURATION)
        box = (cx - vw / 2, cy - vh / 2, cx + vw / 2, cy + vh / 2)
        view = src.transform((cw, ch), Image.EXTENT, box, Image.BICUBIC).convert("RGBA")
        view.putalpha(mask)
        if a > 0:
            fr.alpha_composite(fade_layer(sh, a * 0.9), (lay.card_x - pad, lay.card_y - pad + 18 + dy))
            fr.alpha_composite(fade_layer(view, a), (lay.card_x, lay.card_y + dy))
            fr.alpha_composite(fade_layer(border, a), (lay.card_x - 4, lay.card_y - 4 + dy))
        # text panel
        a = ease_out((t - 0.7) / 0.7)
        if a > 0:
            fr.alpha_composite(fade_layer(panel, a), (lay.panel_x, lay.panel_y + int((1 - a) * 40)))
        # price badge pops in
        if has_price:
            a = (t - T_PRICE) / 0.45
            if a > 0:
                s = max(0.05, ease_out_back(a))
                bw, bh = max(2, int(badge_w * s)), max(2, int(badge_h * s))
                b2 = badge.resize((bw, bh), Image.LANCZOS)
                bx, by = lay.badge_center
                fr.alpha_composite(fade_layer(b2, min(1, a * 2)), (int(bx - bw / 2), int(by - bh / 2)))
        # call-to-action pill
        a = ease_out((t - T_CTA) / 0.5)
        if a > 0:
            x, y, _, _ = lay.cta_box
            fr.alpha_composite(fade_layer(cta, a), (x, y + int((1 - a) * 20)))
        yield fr.convert("RGB").tobytes()


# ----------------------------------------------------------------- text (ASS)

def ass_time(t):
    t = max(0.0, t)
    h = int(t // 3600)
    m = int(t % 3600 // 60)
    s = t % 60
    return "%d:%02d:%05.2f" % (h, m, s)


def build_ass(lay, lang, name, shop_line, wa_line, price, cta_line):
    T = TEXT[lang]
    enc = "-1"  # libass: detect base direction per paragraph (Arabic = right-to-left)
    margin = (W - TEXT_W) // 2
    bf = lay.brand_font
    styles = [  # name, font key, size, colour, margin, alignment (8 = top centre, 5 = centre)
        ("Brand", bf, lay.brand_size, BRASS_SOFT, 0, 5),
        ("Tag", "medium", lay.tag_size, IVORY, 0, 5),
        ("Name", "bold", lay.name_size, IVORY, margin, 8),
        ("Desc", "medium", lay.desc_size, (222, 228, 220), margin, 8),
        ("Shop", "bold", lay.shop_size, BRASS_SOFT, margin, 8),
        ("Price", "bold", lay.price_size, (255, 255, 255), 0, 5),
        ("Cta", "bold", lay.cta_size, NIGHT, 0, 5),
        ("Site", "medium", lay.site_size, BRASS_SOFT, 0, 5),
    ]

    def col(rgb, a=0):
        return "&H%02X%02X%02X%02X" % (a, rgb[2], rgb[1], rgb[0])

    out = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: %d" % W, "PlayResY: %d" % H,
           "WrapStyle: 0", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
           "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
           "Alignment, MarginL, MarginR, MarginV, Encoding"]
    for nm, key, size, c, m, align in styles:
        fam, bold = ASS_FAMILY[key]
        out.append("Style: %s,%s,%d,%s,%s,%s,%s,%d,0,0,0,100,100,0,0,1,0,0,%d,%d,%d,0,%s" % (
            nm, fam, size, col(c), col(c), col((0, 0, 0)), col((0, 0, 0), 255),
            -1 if bold else 0, align, m, m, enc))
    out += ["", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    end = ass_time(DURATION)

    def ev(start, style, text, mv=0, tags="", fade=450):
        if text:
            out.append("Dialogue: 0,%s,%s,%s,,0,0,%d,,{\\fad(%d,0)%s}%s" % (
                ass_time(start), end, style, mv, fade, tags, ass_escape(text)))

    ev(T_BRAND, "Brand", T["brand"], tags="\\pos(%d,%d)" % (W // 2, lay.brand_y))
    ev(T_BRAND + 0.2, "Tag", T["tagline"], tags="\\pos(%d,%d)" % (W // 2, lay.tag_y))
    ev(T_NAME, "Name", name, mv=lay.name_y)
    ev(T_DESC, "Desc", lay.desc, mv=lay.desc_y)
    ev(T_SHOP, "Shop", shop_line, mv=lay.shop_y)
    ev(T_SHOP + 0.3, "Shop", wa_line, mv=lay.wa_y)
    bx, by = lay.badge_center
    ev(T_PRICE + 0.12, "Price", price,
       tags="\\pos(%d,%d)\\fscx60\\fscy60\\t(0,300,\\fscx100\\fscy100)" % (bx, by), fade=200)
    x, cy, cw, chh = lay.cta_box
    ev(T_CTA + 0.1, "Cta", cta_line, tags="\\pos(%d,%d)" % (W // 2, cy + chh // 2))
    ev(T_CTA + 0.3, "Site", SITE, tags="\\pos(%d,%d)" % (W // 2, lay.site_y))
    return "\n".join(out) + "\n"


# ----------------------------------------------------------------- public entry point

def render(product, image_path, out_path, fonts_dir, work_dir, ffmpeg="ffmpeg"):
    """Render one video. Returns a dict describing what was rendered."""
    lang = detect_lang(product)
    T = TEXT[lang]
    name = clip(product_name(product, lang), 60)
    desc = clip(product.get("desc"), 150 if lang == "ar" else 160)
    shop = clip(product.get("shop") or "", 40)
    city = clip(product.get("city") or "", 30)
    shop_line = T["by"].format(shop=shop) if shop else ""
    if shop_line and city:
        shop_line += " · " + city
    # WhatsApp only when the vendor has opted in to showing it (Phase 3 adds the opt-in).
    wa = re.sub(r"[^0-9+ ]", "", product.get("wa") or "").strip() if product.get("show_wa") else ""
    # Keep the number left-to-right inside Arabic text (Unicode isolate marks).
    wa_line = T["wa"].format(wa="\u2066" + wa + "\u2069") if wa else ""
    price = price_text(product, lang)
    badge_text = price or T["ask_price"]

    photo = Image.open(image_path)
    photo = ImageOps.exif_transpose(photo).convert("RGB")
    lay = Layout(photo, lang, name, desc, shop_line, wa_line, badge_text, T["cta"], Measure(fonts_dir))

    os.makedirs(work_dir, exist_ok=True)
    frames = render_frames(photo, lay, True)
    ass_path = os.path.join(work_dir, os.path.basename(out_path) + ".ass")
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(build_ass(lay, lang, name, shop_line, wa_line, badge_text, T["cta"]))

    def esc(p):  # escape a path for an FFmpeg filter argument
        return p.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")

    vf = "ass='%s':fontsdir='%s',fade=t=in:st=0:d=0.35,fade=t=out:st=%.2f:d=0.5" % (
        esc(ass_path), esc(fonts_dir), DURATION - 0.5)
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-",
           # A silent audio track: the video stays silent, but some platforms reject
           # files with no audio stream at all.
           "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
           "-vf", vf, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-profile:v", "high", "-level", "4.1", "-pix_fmt", "yuv420p", "-r", str(FPS),
           "-c:a", "aac", "-b:a", "64k", "-shortest", "-movflags", "+faststart", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for fb in frames:
            proc.stdin.write(fb)
    finally:
        proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    return {"lang": lang, "name": name, "price": badge_text, "shop": shop,
            "seconds": DURATION, "size": "%dx%d" % (W, H), "file": out_path}
