#!/usr/bin/env python3
""""هاد ولا هاد؟" — a this-or-that voting reel. Full-screen split photos of one consenting
seller's real dishes (photos and names exactly as on the live site), a countdown each round,
and a call to vote in the comments. No phone mock-ups: a different look from the other reels.
Titles: TITLES_JSON=vote_titles.json node reel_titles.js <assetsDir>.

Usage: python3 reel_vote.py <assetsDir> out.mp4 [t1,t2,...]   (times -> test PNGs)
Optional env: REEL_AUDIO=voice.wav, REEL_WARP=warp.json (see promo.load_warp)."""
import json, math, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from promo import (W, H, FPS, NIGHT, GREEN, BRASS, GOLD, IVORY, clamp, prog, e_out, e_inout, e_back, lerp,
                   rounded_mask, paste, Title, Background, burst, shine, sweep, load_warp)
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

DUR = 21.5
PAIRS = [(0, 1), (2, 3), (5, 4), (6, 7)]     # card indexes per round
R0, RL = 2.4, 3.4                            # first round start, round length
HALF = (H - 16) // 2                         # each photo half; a 16 px gold divider between
MED_R = 118


def L(d, n):
    return Image.open(os.path.join(d, n))


def cover_fit(im, w, h):
    s = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * s + 0.5), int(im.height * s + 0.5)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def plate(img, badge=None, pad=(36, 18)):
    """Dark rounded plate behind a title image, with an optional gold number badge on the right."""
    bw = 0 if badge is None else badge.height + 26
    w, h = img.width + pad[0] * 2 + bw, max(img.height, badge.height if badge else 0) + pad[1] * 2
    p = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(p)
    d.rounded_rectangle((20, 28, w + 20, h + 28), h // 2, fill=(0, 0, 0, 110))
    p = p.filter(ImageFilter.GaussianBlur(10))
    d = ImageDraw.Draw(p)
    d.rounded_rectangle((20, 20, w + 20, h + 20), h // 2, fill=NIGHT + (225,), outline=BRASS + (200,), width=3)
    p.alpha_composite(img, (20 + pad[0], 20 + (h - img.height) // 2))
    if badge is not None:
        r = badge.height // 2 + 6
        cx, cy = 20 + w - pad[0] // 2 - r, 20 + h // 2
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=GOLD + (255,))
        p.alpha_composite(badge, (cx - badge.width // 2, cy - badge.height // 2))
    return p


class Vote:
    def __init__(self, d):
        self.bg = Background()
        info = json.load(open(os.path.join(d, "titles.json"), encoding="utf-8"))
        self.timg = {k: L(d, "title_%s.png" % k).convert("RGBA") for k in info}
        self.T = {k: Title(self.timg[k], v) for k, v in info.items()}
        self.photos = []
        for i in range(8):
            c = L(d, "card_%d.png" % i).convert("RGB")
            ph = c.crop((6, 6, c.width - 6, 798))
            self.photos.append(cover_fit(ph, int(W * 1.08), int(HALF * 1.08)))
        # number badges (small) and medallion texts
        small = lambda k, s: self.timg[k].resize((int(self.timg[k].width * s), int(self.timg[k].height * s)), Image.LANCZOS)
        self.b1, self.b2 = small("one", 0.5), small("two", 0.5)
        self.plates = {}
        for a, b in PAIRS:
            self.plates[a] = plate(self.timg["n%d" % a], self.b1)
            self.plates[b] = plate(self.timg["n%d" % b], self.b2)
        self.rlabel = {i: plate(self.timg["r%d" % (i + 1)], pad=(30, 8)) for i in range(4)}
        med = Image.new("RGBA", (MED_R * 2 + 60, MED_R * 2 + 60), (0, 0, 0, 0))
        dm = ImageDraw.Draw(med)
        dm.ellipse((30, 42, 30 + MED_R * 2, 42 + MED_R * 2), fill=(0, 0, 0, 140))
        med = med.filter(ImageFilter.GaussianBlur(12))
        dm = ImageDraw.Draw(med)
        dm.ellipse((30, 30, 30 + MED_R * 2, 30 + MED_R * 2), fill=GOLD + (255,), outline=IVORY + (255,), width=6)
        self.med = med
        self.vs = small("vs", 0.62)
        # countdown digits in night colour on the medallion
        self.digits = {}
        for k in ("c3", "c2", "c1"):
            im = self.timg[k]
            dark = Image.new("RGBA", im.size, NIGHT + (0,))
            dark.putalpha(im.getchannel("A"))
            self.digits[k] = dark.resize((int(im.width * 0.78), int(im.height * 0.78)), Image.LANCZOS)
        # top / bottom shades so the plates read on any photo
        g = Image.linear_gradient("L").resize((W, 420))
        self.shade_top = Image.new("RGBA", (W, 420), (0, 0, 0, 0))
        self.shade_top.putalpha(g.point(lambda v: int((255 - v) * 0.62)))
        self.shade_bot = self.shade_top.transpose(Image.FLIP_TOP_BOTTOM)
        # collage for the comment call
        tiles = [cover_fit(self.photos[i], W // 2, H // 4) for i in range(8)]
        col = Image.new("RGB", (W, H))
        for i, tl in enumerate(tiles):
            col.paste(tl, ((i % 2) * (W // 2), (i // 2) * (H // 4)))
        self.collage = ImageEnhance.Brightness(col.filter(ImageFilter.GaussianBlur(6))).enhance(0.38).convert("RGBA")
        self.collage_sharp = col
        logo = L(d, "logo.png").convert("RGBA")
        self.logo = logo.resize((260, 260), Image.LANCZOS)
        url = self.timg["url"]
        pw, phh = url.width + 90, url.height + 34
        pill = Image.new("RGBA", (pw, phh), (0, 0, 0, 0))
        ImageDraw.Draw(pill).rounded_rectangle((0, 0, pw - 1, phh - 1), phh // 2, fill=GOLD + (255,))
        pill.alpha_composite(url, ((pw - url.width) // 2, (phh - url.height) // 2))
        self.pill = pill

    def half(self, fr, idx, top, t, p_in, ex):
        """One photo half: slides in from the side, slow push-in, slides out at the end."""
        im = self.photos[idx]
        z = 1 + 0.06 * clamp(t)
        w, h = int(W * z), int(HALF * z)
        src = im.resize((w, h), Image.BILINEAR) if abs(z - 1.08) > 0.002 else im
        src = src.crop(((src.width - W) // 2, (src.height - HALF) // 2, (src.width - W) // 2 + W, (src.height - HALF) // 2 + HALF))
        dx = (1 - p_in) * W * (1 if top else -1) + ex * W * (-1 if top else 1)
        y = 0 if top else H - HALF
        paste(fr, src.convert("RGBA"), dx, y)

    def frame(self, t):
        fr = self.bg.frame(t)

        # ---- hook: fast flashes of the real dishes behind the question (0 - 2.5)
        if t < 2.6:
            k = int(t / 0.16) % 8
            ph = cover_fit(self.photos[k], W, H)
            ph = ImageEnhance.Brightness(ph).enhance(0.45).convert("RGBA")
            paste(fr, ph, 0, 0, 1 - e_inout(prog(t, 2.2, 2.55)))
            self.T["v_hook"].draw(fr, W / 2, 560, t, 0.2, 2.2, stagger=0.12, rise=80)
            self.T["v_hook2"].draw(fr, W / 2, 1060, t, 0.9, 2.2)
            sweep(fr, prog(t, 2.15, 2.65), 0.5)

        # ---- four rounds
        for r, (a, b) in enumerate(PAIRS):
            t0 = R0 + r * RL
            if not (t0 - 0.05 <= t < t0 + RL + 0.05):
                continue
            lt = (t - t0) / RL
            p_in = e_out(prog(t, t0, t0 + 0.45))
            ex = e_inout(prog(t, t0 + RL - 0.32, t0 + RL))
            gold = Image.new("RGBA", (W, 16), GOLD + (255,))
            paste(fr, gold, 0, HALF, p_in * (1 - ex))
            self.half(fr, a, True, lt, p_in, ex)
            self.half(fr, b, False, lt, p_in, ex)
            paste(fr, self.shade_top, 0, 0, p_in * (1 - ex))
            paste(fr, self.shade_bot, 0, H - 420, p_in * (1 - ex))
            # name plates
            pa = e_back(prog(t, t0 + 0.3, t0 + 0.75)) * (1 - ex)
            for idx, y in ((a, 150), (b, H - 150 - self.plates[b].height)):
                pl = self.plates[idx]
                if pa > 0.01:
                    s = lerp(0.7, 1.0, pa)
                    im = pl.resize((int(pl.width * s), int(pl.height * s)), Image.LANCZOS)
                    paste(fr, im, W / 2 - im.width / 2, y + (pl.height - im.height) / 2, clamp(pa))
            rl = self.rlabel[r]
            paste(fr, rl, W / 2 - rl.width / 2, 36, e_out(prog(t, t0 + 0.2, t0 + 0.5)) * (1 - ex))
            # medallion with "ولا", then a 3-2-1 countdown
            pm = e_back(prog(t, t0 + 0.2, t0 + 0.6)) * (1 - ex)
            if pm > 0.01:
                cx, cy = W / 2, HALF + 8
                pulse = 1 + 0.06 * math.sin(math.pi * clamp((lt * RL - 1.0) % 0.6 / 0.6)) if lt * RL > 1.0 else 1
                s = pm * pulse
                med = self.med.resize((int(self.med.width * s), int(self.med.height * s)), Image.LANCZOS)
                paste(fr, med, cx - med.width / 2, cy - med.height / 2)
                el = t - t0
                key = None if el < 1.0 else ("c3" if el < 1.6 else "c2" if el < 2.2 else "c1")
                glyph = self.vs if key is None else self.digits[key]
                gp = 1.0 if key is None else e_back(clamp(((el - 1.0) % 0.6) / 0.25))
                gs = s * lerp(0.6, 1.0, gp)
                gi = glyph.resize((max(1, int(glyph.width * gs)), max(1, int(glyph.height * gs))), Image.LANCZOS)
                paste(fr, gi, cx - gi.width / 2, cy - gi.height / 2 + (4 if key else 0), clamp(gp * 1.3))
                # countdown ring
                if el > 1.0:
                    ring = Image.new("RGBA", (MED_R * 2 + 40, MED_R * 2 + 40), (0, 0, 0, 0))
                    frac = clamp((el - 1.0) / 1.8)
                    ImageDraw.Draw(ring).arc((8, 8, MED_R * 2 + 32, MED_R * 2 + 32), -90, -90 + 360 * (1 - frac), fill=IVORY + (255,), width=10)
                    paste(fr, ring, cx - ring.width / 2, cy - ring.height / 2, 1 - ex)
            if t > t0 + RL - 0.4:
                flash = Image.new("RGBA", (W, H), (255, 255, 255, 255))
                paste(fr, flash, 0, 0, 0.35 * (1 - abs(prog(t, t0 + RL - 0.4, t0 + RL + 0.05) * 2 - 1)))

        # ---- vote in the comments (16.0 - 18.4)
        tc = R0 + 4 * RL
        if tc <= t < tc + 2.5:
            a = e_out(prog(t, tc, tc + 0.4)) * (1 - e_inout(prog(t, tc + 2.1, tc + 2.5)))
            z = 1 + 0.04 * prog(t, tc, tc + 2.5)
            col = self.collage.resize((int(W * z), int(H * z)), Image.BILINEAR)
            paste(fr, col, (W - col.width) / 2, (H - col.height) / 2, a)
            self.T["v_cmt"].draw(fr, W / 2, 640, t, tc + 0.15, tc + 2.1, stagger=0.07)
            for k, (bd, x) in enumerate(((self.b1, W / 2 + 150), (self.b2, W / 2 - 150))):
                p = e_back(prog(t, tc + 0.7 + k * 0.15, tc + 1.1 + k * 0.15))
                if p > 0.01:
                    r = 90 * p
                    disc = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
                    ImageDraw.Draw(disc).ellipse((10, 10, 190, 190), fill=GOLD + (255,), outline=IVORY + (255,), width=5)
                    disc.alpha_composite(bd.resize((int(bd.width * 1.5), int(bd.height * 1.5)), Image.LANCZOS),
                                         (100 - int(bd.width * 0.75), 100 - int(bd.height * 0.75)))
                    disc = disc.resize((max(1, int(2 * r * 200 / 180)), max(1, int(2 * r * 200 / 180))), Image.LANCZOS)
                    yb = 1150 + 14 * math.sin(t * 5 + k * 1.5)
                    paste(fr, disc, x - disc.width / 2, yb - disc.height / 2, a)

        # ---- end card (18.2 - 21.5)
        te = tc + 2.25
        if t >= te:
            burst(fr, W / 2, 900, prog(t, te + 0.5, te + 1.8))
            self.T["v_end"].draw(fr, W / 2, 330, t, te + 0.1, None, stagger=0.08)
            pl = e_back(prog(t, te + 0.5, te + 1.1))
            if pl > 0.01:
                lw = int(260 * pl)
                paste(fr, shine(self.logo, prog(t, te + 1.6, te + 2.3)).resize((lw, lw), Image.LANCZOS), W / 2 - lw / 2, 900 - lw / 2)
            self.T["v_end2"].draw(fr, W / 2, 1080, t, te + 0.8, None)
            pp = prog(t, te + 1.2, te + 1.7)
            if pp > 0:
                s3 = e_back(pp)
                pill = shine(self.pill, prog(t, te + 1.8, te + 2.4))
                pw, phh = max(1, int(pill.width * s3)), max(1, int(pill.height * s3))
                paste(fr, pill.resize((pw, phh), Image.LANCZOS), W / 2 - pw / 2, 1290 + (pill.height - phh) / 2, e_out(pp))

        a = e_out(prog(t, 0, 0.25))
        out = fr.convert("RGB")
        if a < 1:
            out = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), out, a)
        return out


def main():
    d, out = sys.argv[1], sys.argv[2]
    r = Vote(d)
    warp, dur = (lambda t: t), DUR
    if os.environ.get("REEL_WARP"):
        warp, dur = load_warp(os.environ["REEL_WARP"])
    if len(sys.argv) > 3:
        for ts in sys.argv[3].split(","):
            r.frame(warp(float(ts))).save(out.replace(".png", "_%s.png" % ts))
        return
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
           "-r", str(FPS), "-i", "-"]
    audio = os.environ.get("REEL_AUDIO")
    if audio:
        cmd += ["-i", audio, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-profile:v", "high", "-level", "4.2",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart"] + ([] if audio else ["-an"]) + [out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(dur * FPS)
    for i in range(n):
        proc.stdin.write(r.frame(warp(i / FPS)).tobytes())
        if i % 150 == 0:
            print("frame %d/%d" % (i, n), flush=True)
    proc.stdin.close()
    sys.exit(proc.wait())


if __name__ == "__main__":
    main()
