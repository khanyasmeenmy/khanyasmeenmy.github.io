#!/usr/bin/env python3
"""Khan Al Yasmin reel v5: real, unblurred screenshots of the live site (seller consented)."""
import json, math, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from promo import load_warp
from promo import (W, H, FPS, NIGHT, GREEN, BRASS, GOLD, IVORY, SRC_W, SCR_W, SCR_H, SB, K, CSS, PH_W, PH_H, BEZ,
                   PHONE_CY, clamp, prog, e_out, e_inout, e_back, lerp, rounded_mask, paste, Phone, Title,
                   Background, ring, tap, sweep, burst, shine)
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

DUR = 26.0


def L(d, n):
    return Image.open(os.path.join(d, n))


def card_shadow(w, h, r, blur=26, a=150):
    sh = Image.new("RGBA", (w + 120, h + 120), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((60, 78, 60 + w, 78 + h), r, fill=(0, 0, 0, a))
    return sh.filter(ImageFilter.GaussianBlur(blur))


class Reel:
    def __init__(self, d):
        m = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
        self.m = m
        self.bg = Background()
        self.ph = Phone()
        info = json.load(open(os.path.join(d, "titles.json"), encoding="utf-8"))
        self.T = {k: Title(L(d, "title_%s.png" % k).convert("RGBA"), v) for k, v in info.items()}
        self.timg = {k: L(d, "title_%s.png" % k).convert("RGBA") for k in info}
        self.logo = L(d, "logo.png").convert("RGBA").resize((300, 300), Image.LANCZOS)
        pad = Image.new("L", (520, 520), 0)
        pad.paste(self.logo.getchannel("A"), (110, 110))
        g = Image.new("RGBA", pad.size, GOLD + (0,))
        g.putalpha(pad.filter(ImageFilter.GaussianBlur(48)).point(lambda v: int(v * 0.75)))
        self.logo_glow = g
        url = self.timg["url"]
        pw, phh = url.width + 90, url.height + 34
        pill = Image.new("RGBA", (pw, phh), (0, 0, 0, 0))
        ImageDraw.Draw(pill).rounded_rectangle((0, 0, pw - 1, phh - 1), phh // 2, fill=GOLD + (255,))
        pill.alpha_composite(url, ((pw - url.width) // 2, (phh - url.height) // 2))
        self.pill = pill
        # screens
        self.home = L(d, "home.png").convert("RGB")
        self.dlg = L(d, "dlg.png").convert("RGB")
        self.dlg2 = L(d, "dlg_order.png").convert("RGB")
        # the window scrolled by exactly DLG_D source px between the two captures (measured)
        self.dlg_d, cut = 1404, 2300
        tall = Image.new("RGB", (SRC_W, cut + self.dlg2.height - (cut - self.dlg_d)))
        tall.paste(self.dlg.crop((0, 0, SRC_W, cut)), (0, 0))
        tall.paste(self.dlg2.crop((0, cut - self.dlg_d, SRC_W, self.dlg2.height)), (0, cut))
        self.dlg_tall = tall
        self.shop_full = L(d, "shop_full.png").convert("RGB")
        hh = int(round(m["header"] * 3))
        self.header = self.home.crop((0, 0, SRC_W, hh))
        sell = L(d, "sell.png").convert("RGB")
        self.sell = Image.new("RGB", (SRC_W, sell.height + hh), (246, 241, 230))
        self.sell.paste(sell, (0, hh))
        # product cards (real), rounded
        self.cards = []
        for i in range(6):
            p = os.path.join(d, "card_%d.png" % i)
            if not os.path.exists(p):
                break
            c = Image.open(p).convert("RGBA")
            cw = 440
            c = c.resize((cw, int(c.height * cw / c.width)), Image.LANCZOS)
            c.putalpha(rounded_mask(c.width, c.height, 26))
            self.cards.append(c)
        self.card_sh = card_shadow(self.cards[0].width, self.cards[0].height, 26)
        # hero photo: the product photo from the first card (top of the card)
        c0 = Image.open(os.path.join(d, "card_0.png")).convert("RGB")
        photo = c0.crop((0, 0, c0.width, int(c0.height * 0.47)))
        self.photo = photo
        bw = photo.resize((W // 4, int(photo.height * (W // 4) / photo.width)))
        bgp = bw.resize((int(H * bw.width / bw.height) + 40, H + 40), Image.BILINEAR).filter(ImageFilter.GaussianBlur(18))
        bgp = ImageEnhance.Brightness(bgp).enhance(0.42)
        self.photo_bg = bgp.convert("RGBA")
        pc = photo.resize((900, int(photo.height * 900 / photo.width)), Image.LANCZOS).convert("RGBA")
        pc.putalpha(rounded_mask(pc.width, pc.height, 40))
        self.photo_card = pc
        self.photo_sh = card_shadow(pc.width, pc.height, 40, 36, 190)
        # category chips
        self.chips = []
        for i in range(len(m["cats"])):
            c = L(d, "chip_%d.png" % i).convert("RGBA")
            c.putalpha(rounded_mask(c.width, c.height, c.height // 2))
            self.chips.append(c)
        sc = Image.new("RGBA", (W, 640), NIGHT + (0,))
        sc.putalpha(Image.linear_gradient("L").resize((W, 640)).point(lambda v: int((255 - v) * 0.92)))
        self.scrim = sc
        self.btn = (44, 576, 302, 48)
        tt = self.timg.get("k_order") or self.timg.get("s_order") or self.timg["d_order"]
        pw, ph_ = tt.width + 80, tt.height + 30
        plate = Image.new("RGBA", (pw + 60, ph_ + 60), (0, 0, 0, 0))
        ImageDraw.Draw(plate).rounded_rectangle((30, 40, pw + 30, ph_ + 40), 44, fill=(0, 0, 0, 120))
        plate = plate.filter(ImageFilter.GaussianBlur(16))
        ImageDraw.Draw(plate).rounded_rectangle((30, 30, pw + 30, ph_ + 30), 44, fill=NIGHT + (238,), outline=BRASS + (200,), width=3)
        self.plate = plate   # "send the order to the seller" button, CSS px in dlg_order

    def screen_pt(self, cx, cy, s, x, y):
        left = cx - PH_W * s / 2 + BEZ * s
        top = cy - PH_H * s / 2 + BEZ * s + SB * s
        return left + x * CSS * s, top + y * CSS * s - (SB * s) * 0 

    def phone(self, fr, screen, s, cx, cy, alpha=1.0, src_box=None, header=None, rot=0.0):
        im = self.ph.render(screen, s, src_box, header)
        sh = self.ph.shadow
        if abs(s - 1) > 0.01:
            sh = sh.resize((int(sh.width * s), int(sh.height * s)), Image.BILINEAR)
        if abs(rot) > 0.05:
            im = im.rotate(rot, expand=True, resample=Image.BICUBIC)
        paste(fr, sh, cx - sh.width / 2, cy - sh.height / 2 + 30 * s, alpha * 0.9)
        paste(fr, im, cx - im.width / 2, cy - im.height / 2, alpha)

    def frame(self, t):
        fr = self.bg.frame(t)
        T = self.T

        # ---- 1. Hook over the real food photo (0 - 3.1)
        if t < 3.3:
            a = 1 - e_inout(prog(t, 2.75, 3.25))
            z = 1 + 0.05 * t / 3
            bgp = self.photo_bg
            bw, bh = int(bgp.width * z), int(bgp.height * z)
            paste(fr, bgp.resize((bw, bh), Image.BILINEAR), (W - bw) / 2, (H - bh) / 2, a)
            pin = e_back(prog(t, 0.1, 0.9))
            s = lerp(0.8, 1.0, pin) * (1 + 0.035 * t) * (1 + 0.5 * e_inout(prog(t, 2.75, 3.25)))
            pc = self.photo_card
            w2, h2 = int(pc.width * s), int(pc.height * s)
            cy = 1140
            paste(fr, self.photo_sh.resize((int(self.photo_sh.width * s), int(self.photo_sh.height * s))),
                  W / 2 - self.photo_sh.width * s / 2, cy - self.photo_sh.height * s / 2 + 20, a * e_out(prog(t, 0.1, 0.6)))
            paste(fr, shine(pc.resize((w2, h2), Image.BILINEAR), prog(t, 1.0, 1.9)), W / 2 - w2 / 2, cy - h2 / 2, a * e_out(prog(t, 0.1, 0.6)))
            T["k_hook"].draw(fr, W / 2, 230, t, 0.45, 2.7, stagger=0.09, rise=60)
            sweep(fr, prog(t, 2.7, 3.4), 0.45)

        # ---- 2. Brand (3.0 - 5.6)
        if 3.0 <= t < 5.8:
            p_in = prog(t, 3.05, 3.8)
            p_out = prog(t, 5.1, 5.7)
            s = lerp(0.5, 1.0, e_back(p_in)) * lerp(1, 0.4, e_inout(p_out))
            cy = lerp(760, 360, e_inout(p_out))
            burst(fr, W / 2, cy, prog(t, 3.2, 4.4))
            a = e_out(p_in) * (1 - e_out(prog(t, 5.3, 5.7)))
            lg = self.logo_glow
            paste(fr, lg.resize((int(lg.width * s), int(lg.height * s))), W / 2 - lg.width * s / 2, cy - lg.height * s / 2, a * 0.85)
            lw = int(300 * s)
            paste(fr, shine(self.logo, prog(t, 3.9, 4.7)).resize((lw, lw), Image.LANCZOS), W / 2 - lw / 2, cy - lw / 2, a)
            if t < 5.5:
                T["brand"].draw(fr, W / 2, 960, t, 3.45, 5.1, stagger=0.1)
                T["tagline"].draw(fr, W / 2, 1150, t, 3.9, 5.1, stagger=0.05)

        # ---- 3. Fan of real product cards (5.4 - 9.0)
        if 5.3 <= t < 9.3:
            T["k_real"].draw(fr, W / 2, 150, t, 5.35, 8.6, stagger=0.07)
            n = min(5, len(self.cards))
            order = [4, 3, 1, 2, 0][:n]  # draw the centre card (0) last
            slots = {0: (0, 0, 0), 1: (-150, 40, -9), 2: (150, 40, 9), 3: (-290, 120, -17), 4: (290, 120, 17)}
            out = e_inout(prog(t, 8.5, 9.2))
            for k, i in enumerate(order):
                dx, dy, ang = slots[i]
                p = e_back(prog(t, 5.4 + k * 0.12, 6.1 + k * 0.12))
                if p <= 0:
                    continue
                breathe = 6 * math.sin(t * 1.6 + i)
                cx = W / 2 + dx * p + (0 if i == 0 else math.copysign(1, dx) * 700 * out)
                cy = 1230 + dy + (1 - p) * 900 + breathe
                ang2 = ang * p
                s = 1.0
                if i == 0:
                    s = 1 + 0.12 * out
                    cy = lerp(cy, PHONE_CY, out)
                c = self.cards[i]
                im = c if abs(s - 1) < 0.01 else c.resize((int(c.width * s), int(c.height * s)), Image.BILINEAR)
                sh = self.card_sh
                if abs(ang2) > 0.1:
                    im = im.rotate(ang2, expand=True, resample=Image.BICUBIC)
                    sh = sh.rotate(ang2, expand=True, resample=Image.BILINEAR)
                a = clamp(p * 1.4) * (1 - (out if i == 0 else 0) * 0.0)
                if i == 0 and out > 0:
                    a *= 1 - e_out(prog(t, 8.9, 9.25))
                paste(fr, sh, cx - sh.width / 2, cy - sh.height / 2 + 14, a * 0.9)
                paste(fr, im, cx - im.width / 2, cy - im.height / 2, a)

        # ---- 4. Product window (8.8 - 11.8)
        if 8.8 <= t < 11.6:
            p = e_out(prog(t, 8.8, 9.5))
            s = lerp(0.78, 1.0, p)
            a = clamp(prog(t, 8.8, 9.2))
            push = 1 + 0.03 * prog(t, 9.5, 11.8)
            x_out = e_inout(prog(t, 11.6, 12.0))
            scr = self.dlg
            self.phone(fr, scr, s * push, W / 2, PHONE_CY + (1 - p) * 120, a)
            paste(fr, self.scrim, 0, 0, a)
            T["k_open"].draw(fr, W / 2, 150, t, 9.1, 11.5)

        # ---- 5. Order straight from the seller (11.6 - 14.8)
        if 11.6 <= t < 14.9:
            z = e_inout(prog(t, 12.3, 13.0)) * (1 - e_inout(prog(t, 14.3, 14.85)))
            s = lerp(1.03, 1.32, z)
            bx, by, bw_, bh_ = self.btn
            fx = (bx + bw_ / 2) * CSS - SCR_W / 2
            fy = (by + bh_ / 2) * CSS + SB - SCR_H / 2
            cx = W / 2 - fx * (s - 1)
            cy = lerp(PHONE_CY, 1250 - fy * s, z)
            # quick "scroll" from the top of the window down to the order form
            q = e_inout(prog(t, 11.6, 12.15))
            off = int(q * self.dlg_d)   # real scroll inside the product window
            self.phone(fr, self.dlg_tall, s, cx, cy, src_box=(0, off, SRC_W, off + 10))
            left = cx - PH_W * s / 2 + BEZ * s
            top = cy - PH_H * s / 2 + BEZ * s + SB * s
            box = (left + bx * CSS * s, top + by * CSS * s, left + (bx + bw_) * CSS * s, top + (by + bh_) * CSS * s)
            ring(fr, box, t, alpha=e_out(prog(t, 12.8, 13.2)) * (1 - e_out(prog(t, 14.1, 14.4))), radius=int(30 * s))
            tap(fr, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, prog(t, 13.4, 14.0))
            paste(fr, self.scrim, 0, 0)
            pa = e_out(prog(t, 11.9, 12.3)) * (1 - e_out(prog(t, 14.4, 14.8)))
            paste(fr, self.plate, (W - self.plate.width) / 2, 115, pa)
            T["k_order"].draw(fr, W / 2, 145, t, 12.0, 14.4)

        # ---- 6. The seller's own page (14.7 - 17.9)
        if 14.7 <= t < 18.1:
            p = e_inout(prog(t, 14.7, 15.4))
            sc = e_inout(prog(t, 15.6, 17.6))
            off = int(sc * 1500)
            rot = lerp(7, 0, p)
            ex = e_inout(prog(t, 17.6, 18.1))
            if p < 1:   # previous phone leaves to the left
                self.phone(fr, self.dlg2, lerp(1.03, 0.9, p), W / 2 - p * W * 1.1, PHONE_CY, 1.0, rot=-rot)
            self.phone(fr, self.shop_full, lerp(0.9, 1.0, p), W / 2 + (1 - p) * W * 1.1, PHONE_CY + ex * 1400,
                       1.0, src_box=(0, off, SRC_W, off + 10), header=self.header, rot=rot)
            paste(fr, self.scrim, 0, 0, 1 - ex)
            T["k_shop"].draw(fr, W / 2, 150, t, 15.0, 17.6)
            sweep(fr, prog(t, 14.6, 15.4), 0.3)

        # ---- 7. Every category (17.8 - 20.6)
        if 17.7 <= t < 20.8:
            T["k_cats"].draw(fr, W / 2, 230, t, 17.75, 20.2)
            chips = self.chips[1:]   # the six real categories (without "all")
            rows = [chips[0:2], chips[2:4], chips[4:6]]
            out = e_inout(prog(t, 20.1, 20.7))
            k = 0
            for r, row in enumerate(rows):
                sc_ = 0.95
                ws = [int(c.width * sc_) for c in row]
                total = sum(ws) + 34 * (len(row) - 1)
                x = W / 2 + total / 2
                for c, w_ in zip(row, ws):
                    p = e_back(prog(t, 17.9 + k * 0.13, 18.4 + k * 0.13))
                    if p > 0:
                        im = c.resize((max(1, int(c.width * sc_ * p)), max(1, int(c.height * sc_ * p))), Image.LANCZOS)
                        cx = x - w_ / 2 + (math.copysign(1, (k % 2) - 0.5) * 900 * out)
                        cy = 760 + r * 230 + 8 * math.sin(t * 1.4 + k)
                        sh = Image.new("RGBA", (im.width + 60, im.height + 60), (0, 0, 0, 0))
                        ImageDraw.Draw(sh).rounded_rectangle((30, 38, im.width + 30, im.height + 38), im.height // 2, fill=(0, 0, 0, 120))
                        paste(fr, sh.filter(ImageFilter.GaussianBlur(10)), cx - im.width / 2 - 30, cy - im.height / 2 - 30, clamp(p))
                        paste(fr, im, cx - im.width / 2, cy - im.height / 2, clamp(p))
                    x -= w_ + 34
                    k += 1

        # ---- 8. Sell with us (20.5 - 23.5)
        if 20.5 <= t < 23.7:
            p = e_out(prog(t, 20.5, 21.2))
            q = e_inout(prog(t, 21.3, 23.2))
            off = int(q * max(0, self.sell.height - int(SRC_W * (SCR_H - SB) / SCR_W)))
            ex = e_inout(prog(t, 23.1, 23.6))
            self.phone(fr, self.sell, lerp(0.8, 1.0, p) * lerp(1, 0.75, ex), W / 2, PHONE_CY + (1 - p) * 900 + ex * 1300,
                       1.0, src_box=(0, off, SRC_W, off + 10), header=self.header)
            paste(fr, self.scrim, 0, 0, 1 - ex)
            T["k_sell_eyebrow"].draw(fr, W / 2, 105, t, 20.7, 23.1)
            T["k_sell"].draw(fr, W / 2, 190, t, 20.9, 23.1)

        # ---- 9. End card (23.3 - 26)
        if t >= 23.3:
            cy = 640
            pl = prog(t, 23.4, 24.2)
            burst(fr, W / 2, cy, prog(t, 23.5, 24.8))
            s = e_back(pl)
            if s > 0.01:
                lw = int(280 * s)
                lg = self.logo_glow
                paste(fr, lg.resize((int(lg.width * s), int(lg.height * s))), W / 2 - lg.width * s / 2, cy - lg.height * s / 2,
                      0.5 + 0.4 * math.sin(t * 3))
                paste(fr, shine(self.logo, prog(t, 24.8, 25.5)).resize((lw, lw), Image.LANCZOS), W / 2 - lw / 2, cy - lw / 2, e_out(pl))
            T["brand"].draw(fr, W / 2, 820, t, 23.8, None, stagger=0.1)
            T["tagline"].draw(fr, W / 2, 1000, t, 24.1, None)
            T["t_visit"].draw(fr, W / 2, 1150, t, 24.4, None)
            pp = prog(t, 24.8, 25.3)
            if pp > 0:
                s2 = e_back(pp)
                pill = shine(self.pill, prog(t, 25.3, 25.9))
                pw, phh = max(1, int(pill.width * s2)), max(1, int(pill.height * s2))
                paste(fr, pill.resize((pw, phh), Image.LANCZOS), W / 2 - pw / 2, 1330 + (pill.height - phh) / 2, e_out(pp))

        a = e_out(prog(t, 0, 0.3))
        out = fr.convert("RGB")
        if a < 1:
            out = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), out, a)
        return out


def main():
    d, out = sys.argv[1], sys.argv[2]
    r = Reel(d)
    if len(sys.argv) > 3:
        warp = load_warp(os.environ["REEL_WARP"])[0] if os.environ.get("REEL_WARP") else (lambda t: t)
        for ts in sys.argv[3].split(","):
            r.frame(warp(float(ts))).save(out.replace(".png", "_%s.png" % ts))
        return
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
           "-r", str(FPS), "-i", "-"]
    # optional voice-over: REEL_AUDIO=voice.wav, and REEL_WARP=warp.json to re-time the scenes to it
    warp, dur = (lambda t: t), DUR
    if os.environ.get("REEL_WARP"):
        warp, dur = load_warp(os.environ["REEL_WARP"])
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
