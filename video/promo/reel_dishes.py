#!/usr/bin/env python3
"""Khan Al Yasmin "dishes" reel: one consenting seller's real dishes, as listed on the
live site (name, photo and price exactly as on the product cards), the shop's own cover
and logo, and the real order button. Titles: TITLES_JSON=dishes_titles.json reel_titles.js.

Usage: python3 reel_dishes.py <assetsDir> out.mp4 [t1,t2,...]   (times -> test PNGs)
Optional env: REEL_AUDIO=voice.wav, REEL_WARP=warp.json (see promo.load_warp)."""
import math, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from promo import (W, H, FPS, BRASS, GOLD, SCR_W, SCR_H, SB, CSS, PH_W, PH_H, BEZ, PHONE_CY, clamp, prog, e_out,
                   e_inout, e_back, lerp, rounded_mask, paste, ring, tap, sweep, burst, shine, load_warp)
from reel import Reel, card_shadow
from PIL import Image, ImageDraw, ImageEnhance

DUR = 22.0
COVER = (116, 964, 1054, 1274)    # shop cover in shop.png (3x), measured
LOGO = (812, 1316, 1040, 1540)    # shop logo in shop.png
N_DISH = 8
D0, DT = 5.4, 1.2                 # first dish, seconds per dish
CARD_W = 700
GAP = 640


class DishReel(Reel):
    def __init__(self, d):
        super().__init__(d)
        shop = Image.open(os.path.join(d, "shop.png")).convert("RGB")
        cv = shop.crop(COVER)
        cv = cv.resize((960, int(cv.height * 960 / cv.width)), Image.LANCZOS).convert("RGBA")
        cv.putalpha(rounded_mask(cv.width, cv.height, 44))
        ImageDraw.Draw(cv).rounded_rectangle((1, 1, cv.width - 2, cv.height - 2), 44, outline=BRASS + (190,), width=4)
        self.cover = cv
        self.cover_sh = card_shadow(cv.width, cv.height, 44, 34, 190)
        lg = shop.crop(LOGO).resize((300, 300), Image.LANCZOS).convert("RGBA")
        lg.putalpha(rounded_mask(300, 300, 64))
        self.shop_logo = lg
        self.shop_logo_sh = card_shadow(300, 300, 64, 24, 170)
        self.dishes = []
        for i in range(N_DISH):
            p = os.path.join(d, "card_%d.png" % i)
            if not os.path.exists(p):
                break
            c = Image.open(p).convert("RGBA")
            c = c.resize((CARD_W, int(c.height * CARD_W / c.width)), Image.LANCZOS)
            c.putalpha(rounded_mask(c.width, c.height, 34))
            self.dishes.append(c)
        self.dish_sh = card_shadow(CARD_W, self.dishes[0].height, 34, 30, 170)
        self.dim = {}

    def dish_pos(self, t):
        """Carousel position: holds on each dish, eases to the next."""
        k = (t - D0) / DT
        if k <= 0:
            return 0.0
        i = math.floor(k)
        f = k - i
        return min(i + e_inout(clamp((f - 0.62) / 0.38)), len(self.dishes) - 1)

    def frame(self, t):
        fr = self.bg.frame(t)
        T = self.T

        # ---- 1. Hook over the real food photo (0 - 2.9)
        if t < 3.1:
            a = 1 - e_inout(prog(t, 2.5, 3.0))
            z = 1 + 0.05 * t / 3
            bgp = self.photo_bg
            bw, bh = int(bgp.width * z), int(bgp.height * z)
            paste(fr, bgp.resize((bw, bh), Image.BILINEAR), (W - bw) / 2, (H - bh) / 2, a)
            pin = e_back(prog(t, 0.1, 0.9))
            s = lerp(0.8, 1.0, pin) * (1 + 0.035 * t) * (1 + 0.4 * e_inout(prog(t, 2.5, 3.0)))
            pc = self.photo_card
            w2, h2 = int(pc.width * s), int(pc.height * s)
            al = a * e_out(prog(t, 0.1, 0.6))
            sh = self.photo_sh
            paste(fr, sh.resize((int(sh.width * s), int(sh.height * s))), W / 2 - sh.width * s / 2, 1180 - sh.height * s / 2 + 20, al)
            paste(fr, shine(pc.resize((w2, h2), Image.BILINEAR), prog(t, 1.0, 1.9)), W / 2 - w2 / 2, 1180 - h2 / 2, al)
            T["d_hook"].draw(fr, W / 2, 250, t, 0.35, 2.5, stagger=0.1, rise=60)
            sweep(fr, prog(t, 2.45, 3.1), 0.45)

        # ---- 2. The shop: its own cover, logo and tagline (2.8 - 5.6)
        if 2.8 <= t < 5.8:
            p = e_back(prog(t, 2.85, 3.6))
            out = e_inout(prog(t, 5.0, 5.6))
            s = lerp(0.7, 1.0, p) * (1 + 0.03 * prog(t, 3.6, 5.0))
            cv = self.cover.resize((int(self.cover.width * s), int(self.cover.height * s)), Image.LANCZOS)
            cv = shine(cv, prog(t, 3.6, 4.5))
            cy = 1000 - out * 260
            al = clamp(p * 1.5) * (1 - out)
            burst(fr, W / 2, cy, prog(t, 3.0, 4.2))
            sh = self.cover_sh.resize((int(self.cover_sh.width * s), int(self.cover_sh.height * s)))
            paste(fr, sh, W / 2 - sh.width / 2, cy - sh.height / 2 + 20, al)
            paste(fr, cv, W / 2 - cv.width / 2, cy - cv.height / 2, al)
            pl = e_back(prog(t, 3.4, 4.0))
            if pl > 0.01:
                ls = 0.8 * pl
                lg = self.shop_logo.resize((max(1, int(300 * ls)), max(1, int(300 * ls))), Image.LANCZOS)
                ly = cy + cv.height / 2 + 60
                paste(fr, self.shop_logo_sh.resize((int(self.shop_logo_sh.width * ls), int(self.shop_logo_sh.height * ls))),
                      W / 2 - self.shop_logo_sh.width * ls / 2, ly - 60 * ls + 12, al)
                paste(fr, lg, W / 2 - lg.width / 2, ly, al)
            T["d_shop"].draw(fr, W / 2, 230, t, 3.0, 5.0, stagger=0.09)

        # ---- 3. Dish carousel: every card exactly as on the site (5.4 - 15.4)
        if 5.4 <= t < 15.6:
            pos = self.dish_pos(t)
            a_in = e_out(prog(t, 5.45, 6.05))
            out = e_inout(prog(t, 14.9, 15.5))
            T["d_tag"].draw(fr, W / 2, 170, t, 5.4, 14.9, stagger=0.09)
            cy = 1180 + (1 - a_in) * 500
            order = sorted(range(len(self.dishes)), key=lambda i: -abs(i - pos))
            for i in order:
                dd = i - pos
                if abs(dd) > 1.6:
                    continue
                s = 1 - 0.2 * min(abs(dd), 1.2)
                c = self.dishes[i]
                im = c.resize((int(c.width * s), int(c.height * s)), Image.BILINEAR)
                if abs(dd) > 0.05:
                    im = ImageEnhance.Brightness(im).enhance(1 - 0.35 * min(abs(dd), 1))
                    im = im.rotate(-dd * 6, expand=True, resample=Image.BICUBIC)
                x = W / 2 - dd * GAP
                y = cy + abs(dd) * 40 + 8 * math.sin(t * 1.5 + i) - out * 1500 * (1 if abs(dd) < 0.5 else 0.7)
                al = a_in * clamp(1.6 - abs(dd))
                if abs(dd) < 0.5:
                    sh = self.dish_sh
                    paste(fr, sh, x - sh.width / 2, y - sh.height / 2 + 18, al * 0.9)
                    im = shine(im, clamp((t - D0 - i * DT) / 0.7)) if t > D0 + i * DT else im
                paste(fr, im, x - im.width / 2, y - im.height / 2, al)

        # ---- 4. Order straight from the shop (15.2 - 18.8)
        if 15.2 <= t < 18.7:
            p = e_out(prog(t, 15.2, 15.9))
            z = e_inout(prog(t, 15.8, 16.6))
            ex = e_inout(prog(t, 18.05, 18.55))
            s = lerp(1.0, 1.28, z)
            bx, by, bw_, bh_ = self.btn
            fx = (bx + bw_ / 2) * CSS - SCR_W / 2
            fy = (by + bh_ / 2) * CSS + SB - SCR_H / 2
            cx = W / 2 - fx * (s - 1)
            cy = lerp(PHONE_CY + (1 - p) * 900, 1250 - fy * s, z) + ex * 1500
            self.phone(fr, self.dlg2, s, cx, cy, 1.0)
            left = cx - PH_W * s / 2 + BEZ * s
            top = cy - PH_H * s / 2 + BEZ * s + SB * s
            box = (left + bx * CSS * s, top + by * CSS * s, left + (bx + bw_) * CSS * s, top + (by + bh_) * CSS * s)
            ring(fr, box, t, alpha=e_out(prog(t, 16.6, 17.0)) * (1 - e_out(prog(t, 17.9, 18.2))), radius=int(30 * s))
            tap(fr, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, prog(t, 17.2, 17.8))
            paste(fr, self.scrim, 0, 0, 1 - ex)
            pa = e_out(prog(t, 15.5, 15.9)) * (1 - e_out(prog(t, 18.2, 18.6)))
            paste(fr, self.plate, (W - self.plate.width) / 2, 115, pa)
            T["d_order"].draw(fr, W / 2, 145, t, 15.6, 18.2)

        # ---- 5. End card (18.5 - 22)
        if t >= 18.5:
            cy = 620
            pl = prog(t, 18.6, 19.4)
            burst(fr, W / 2, cy, prog(t, 18.7, 20.0))
            s = e_back(pl)
            if s > 0.01:
                lw = int(280 * s)
                lg = self.logo_glow
                paste(fr, lg.resize((int(lg.width * s), int(lg.height * s))), W / 2 - lg.width * s / 2, cy - lg.height * s / 2,
                      0.5 + 0.4 * math.sin(t * 3))
                paste(fr, shine(self.logo, prog(t, 20.0, 20.7)).resize((lw, lw), Image.LANCZOS), W / 2 - lw / 2, cy - lw / 2, e_out(pl))
            T["brand"].draw(fr, W / 2, 800, t, 19.0, None, stagger=0.1)
            T["tagline"].draw(fr, W / 2, 980, t, 19.3, None)
            T["t_visit"].draw(fr, W / 2, 1130, t, 19.6, None)
            pp = prog(t, 20.0, 20.5)
            if pp > 0:
                s2 = e_back(pp)
                pill = shine(self.pill, prog(t, 20.5, 21.1))
                pw, phh = max(1, int(pill.width * s2)), max(1, int(pill.height * s2))
                paste(fr, pill.resize((pw, phh), Image.LANCZOS), W / 2 - pw / 2, 1320 + (pill.height - phh) / 2, e_out(pp))

        a = e_out(prog(t, 0, 0.3))
        out = fr.convert("RGB")
        if a < 1:
            out = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), out, a)
        return out


def main():
    d, out = sys.argv[1], sys.argv[2]
    r = DishReel(d)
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
