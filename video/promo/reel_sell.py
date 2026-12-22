#!/usr/bin/env python3
"""Khan Al Yasmin seller reel: invites home sellers, using only the live site's own
seller section (offer, four steps, sign-up button), the real shop page of a seller
who consented, and the real order button. Titles come from sell_titles.js.

Usage: python3 reel_sell.py <assetsDir> out.mp4 [t1,t2,...]   (times -> test PNGs)
Optional env: REEL_AUDIO=voice.wav, REEL_WARP=warp.json (see promo.load_warp)."""
import math, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from promo import (W, H, FPS, NIGHT, BRASS, GOLD, SRC_W, SCR_W, SCR_H, PHONE_CY, CSS, PH_W, PH_H, BEZ, SB, clamp, prog, e_out,
                   e_inout, e_back, lerp, rounded_mask, paste, ring, tap, sweep, burst, shine, load_warp)
from reel import Reel, card_shadow
from PIL import Image, ImageDraw

DUR = 24.0
# boxes in sell.png (3x screenshot of the "sell with us" section), measured
X0, X1 = 48, 1122
OFFER = (216, 660)
STEPS = [(660, 903), (903, 1149), (1149, 1395), (1395, 1780)]
BTN = (2244, 2391)
BADGE = (862, 36, 988, 162)      # step number badge, relative to a step crop


def framed(im, r=34, outline=True):
    im = im.convert("RGBA")
    im.putalpha(rounded_mask(im.width, im.height, r))
    if outline:
        ImageDraw.Draw(im).rounded_rectangle((1, 1, im.width - 2, im.height - 2), r, outline=BRASS + (170,), width=3)
    return im


class SellReel(Reel):
    def __init__(self, d):
        super().__init__(d)
        raw = Image.open(os.path.join(d, "sell.png")).convert("RGB")
        self.offer = framed(raw.crop((X0, OFFER[0], X1, OFFER[1])))
        self.offer_sh = card_shadow(self.offer.width, self.offer.height, 34, 30, 170)
        self.steps = []
        for i, (a, b) in enumerate(STEPS):
            c = raw.crop((X0, a, X1, b)).convert("RGBA")
            c.putalpha(rounded_mask(c.width, c.height, 26))
            self.steps.append(c)
        self.step_sh = card_shadow(self.steps[0].width, self.steps[0].height, 26, 22, 140)
        b = raw.crop((X0, BTN[0], X1, BTN[1])).convert("RGBA")
        b.putalpha(rounded_mask(b.width, b.height, 34))
        self.cta = b
        self.cta_sh = card_shadow(b.width, b.height, 34, 24, 160)
        self.plate_for = {}

    def frame(self, t):
        fr = self.bg.frame(t)
        T = self.T

        # ---- 1. Hook: real product cards rise behind the question (0 - 3.4)
        if t < 3.6:
            a = 1 - e_inout(prog(t, 3.0, 3.5))
            paste(fr, self.photo_bg, (W - self.photo_bg.width) / 2, (H - self.photo_bg.height) / 2, a)
            n = min(5, len(self.cards))
            order = [4, 3, 1, 2, 0][:n]
            slots = {0: (0, 0, 0), 1: (-170, 50, -10), 2: (170, 50, 10), 3: (-320, 140, -19), 4: (320, 140, 19)}
            for k, i in enumerate(order):
                dx, dy, ang = slots[i]
                p = e_back(prog(t, 0.25 + k * 0.1, 0.95 + k * 0.1))
                if p <= 0:
                    continue
                c = self.cards[i]
                im = c.rotate(ang * p, expand=True, resample=Image.BICUBIC) if abs(ang * p) > 0.1 else c
                cx = W / 2 + dx * p
                cy = 1300 + dy + (1 - p) * 900 + 6 * math.sin(t * 1.6 + i) + e_inout(prog(t, 3.0, 3.5)) * 900
                paste(fr, im, cx - im.width / 2, cy - im.height / 2, clamp(p * 1.4) * a)
            T["s_hook"].draw(fr, W / 2, 250, t, 0.4, 3.0, stagger=0.08, rise=60)

        # ---- 2. The offer, straight from the site (3.2 - 7.2)
        if 3.2 <= t < 7.4:
            p = e_back(prog(t, 3.35, 4.1))
            out = e_inout(prog(t, 6.8, 7.3))
            s = lerp(0.6, 0.94, p) * (1 + 0.025 * prog(t, 4.1, 6.8))
            burst(fr, W / 2, 1080, prog(t, 3.5, 4.8))
            im = self.offer.resize((int(self.offer.width * s), int(self.offer.height * s)), Image.LANCZOS)
            im = shine(im, prog(t, 4.6, 5.6))
            cy = 1080 - out * 300
            sh = self.offer_sh.resize((int(self.offer_sh.width * s), int(self.offer_sh.height * s)))
            al = clamp(p * 1.5) * (1 - out)
            paste(fr, sh, W / 2 - sh.width / 2, cy - sh.height / 2 + 16, al)
            paste(fr, im, W / 2 - im.width / 2, cy - im.height / 2, al)
            T["s_free"].draw(fr, W / 2, 300, t, 3.5, 6.8, stagger=0.09)

        # ---- 3. Four steps, one by one (7.0 - 13.2)
        if 7.0 <= t < 13.4:
            T["s_steps"].draw(fr, W / 2, 150, t, 7.1, 12.7)
            s = 0.9
            y = 560
            out = e_inout(prog(t, 12.7, 13.3))
            for i, st in enumerate(self.steps):
                t0 = 7.5 + i * 1.15
                p = e_out(prog(t, t0, t0 + 0.6))
                w_, h_ = int(st.width * s), int(st.height * s)
                if p > 0:
                    im = st.resize((w_, h_), Image.LANCZOS)
                    x = W / 2 - w_ / 2 + (1 - p) * 260 + (-1 if i % 2 else 1) * out * 1300
                    sh = self.step_sh.resize((int(self.step_sh.width * s), int(self.step_sh.height * s * h_ / (self.steps[0].height * s))))
                    paste(fr, sh, x - 60 * s, y - 60 * s + 12, p * 0.8)
                    paste(fr, im, x, y, p)
                    bx0, by0, bx1, by1 = BADGE
                    ring(fr, (x + bx0 * s, y + by0 * s, x + bx1 * s, y + by1 * s), t,
                         alpha=e_out(prog(t, t0 + 0.4, t0 + 0.7)) * (1 - e_out(prog(t, t0 + 1.1, t0 + 1.4))), radius=24)
                y += h_ + 26

        # ---- 4. A real shop page (13.0 - 17.2)
        if 13.0 <= t < 17.4:
            p = e_out(prog(t, 13.0, 13.7))
            sc = e_inout(prog(t, 13.9, 16.8))
            off = int(sc * 1700)
            ex = e_inout(prog(t, 16.8, 17.3))
            self.phone(fr, self.shop_full, lerp(0.8, 1.0, p) * lerp(1, 0.8, ex), W / 2, PHONE_CY + (1 - p) * 900 - ex * 1500,
                       1.0, src_box=(0, off, SRC_W, off + 10), header=self.header)
            paste(fr, self.scrim, 0, 0, 1 - ex)
            T["s_shop"].draw(fr, W / 2, 150, t, 13.3, 16.8)
            sweep(fr, prog(t, 12.9, 13.6), 0.3)

        # ---- 5. Customers order straight from you (17.0 - 20.4)
        if 17.0 <= t < 20.6:
            p = e_out(prog(t, 17.0, 17.7))
            z = e_inout(prog(t, 17.5, 18.3))
            ex = e_inout(prog(t, 20.0, 20.5))
            s = lerp(1.0, 1.28, z)
            bx, by, bw_, bh_ = self.btn
            # zoom towards the real "send the order to the seller" button
            fx = (bx + bw_ / 2) * CSS - SCR_W / 2
            fy = (by + bh_ / 2) * CSS + SB - SCR_H / 2
            cx = W / 2 - fx * (s - 1)
            cy = lerp(PHONE_CY + (1 - p) * 900, 1250 - fy * s, z) + ex * 1500
            self.phone(fr, self.dlg2, s, cx, cy, 1 - ex * 0.3)
            left = cx - PH_W * s / 2 + BEZ * s
            top = cy - PH_H * s / 2 + BEZ * s + SB * s
            box = (left + bx * CSS * s, top + by * CSS * s, left + (bx + bw_) * CSS * s, top + (by + bh_) * CSS * s)
            ring(fr, box, t, alpha=e_out(prog(t, 18.3, 18.7)) * (1 - e_out(prog(t, 19.6, 19.9))), radius=int(30 * s))
            tap(fr, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, prog(t, 18.9, 19.5))
            paste(fr, self.scrim, 0, 0, 1 - ex)
            pa = e_out(prog(t, 17.3, 17.7)) * (1 - e_out(prog(t, 19.9, 20.3)))
            paste(fr, self.plate, (W - self.plate.width) / 2, 115, pa)
            T["s_order"].draw(fr, W / 2, 145, t, 17.4, 19.9)

        # ---- 6. Ready? The real sign-up button, logo and address (20.2 - 24)
        if t >= 20.2:
            T["s_ready"].draw(fr, W / 2, 230, t, 20.35, None, stagger=0.1)
            cy = 620
            pl = prog(t, 20.6, 21.3)
            burst(fr, W / 2, cy, prog(t, 20.7, 21.9))
            s = e_back(pl)
            if s > 0.01:
                lw = int(240 * s)
                lg = self.logo_glow
                paste(fr, lg.resize((int(lg.width * s * 0.8), int(lg.height * s * 0.8))), W / 2 - lg.width * s * 0.4,
                      cy - lg.height * s * 0.4, 0.5 + 0.4 * math.sin(t * 3))
                paste(fr, shine(self.logo, prog(t, 22.6, 23.3)).resize((lw, lw), Image.LANCZOS), W / 2 - lw / 2, cy - lw / 2, e_out(pl))
            T["brand"].draw(fr, W / 2, 770, t, 20.9, None, stagger=0.1)
            T["tagline"].draw(fr, W / 2, 940, t, 21.2, None)
            pb = prog(t, 21.4, 21.9)
            if pb > 0:
                s2 = 0.86 * e_back(pb) * (1 - 0.04 * math.sin(math.pi * prog(t, 22.3, 22.7)))
                im = self.cta.resize((max(1, int(self.cta.width * s2)), max(1, int(self.cta.height * s2))), Image.LANCZOS)
                by_ = 1180
                sh = self.cta_sh.resize((max(1, int(self.cta_sh.width * s2)), max(1, int(self.cta_sh.height * s2))))
                paste(fr, sh, W / 2 - sh.width / 2, by_ - sh.height / 2 + 14, e_out(pb) * 0.9)
                paste(fr, im, W / 2 - im.width / 2, by_ - im.height / 2, e_out(pb))
                bw2 = self.cta.width * 0.86
                ring(fr, (W / 2 - bw2 / 2, by_ - self.cta.height * 0.43, W / 2 + bw2 / 2, by_ + self.cta.height * 0.43), t,
                     alpha=e_out(prog(t, 21.9, 22.2)), radius=32)
                tap(fr, W / 2 + 120, by_, prog(t, 22.2, 22.8))
            pp = prog(t, 22.4, 22.9)
            if pp > 0:
                s3 = e_back(pp)
                pill = shine(self.pill, prog(t, 23.0, 23.7))
                pw, phh = max(1, int(pill.width * s3)), max(1, int(pill.height * s3))
                paste(fr, pill.resize((pw, phh), Image.LANCZOS), W / 2 - pw / 2, 1390 + (pill.height - phh) / 2, e_out(pp))

        a = e_out(prog(t, 0, 0.3))
        out = fr.convert("RGB")
        if a < 1:
            out = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), out, a)
        return out


def main():
    d, out = sys.argv[1], sys.argv[2]
    r = SellReel(d)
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
