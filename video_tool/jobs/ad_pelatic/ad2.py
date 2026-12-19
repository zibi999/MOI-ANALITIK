#!/usr/bin/env python3
"""Реклама pelatic.gr — стиль «Амфора»: боги и смертные на меандре.
Проблема — палитра «Ночь», решение (с появлением Pelatic) — «Олива».
Тайминги — words.json (выровнены по voice.mp3).  python3 ad2.py [до_сек] out.mp4"""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import pictogram as pg
from pictogram import W, H, FPS, FLOOR, figure, dashed, icon, ring, prog, back_out, ease_out, clamp

FONT = str(HERE.parents[1] / "fonts" / "MPLUSRounded1c-Black.ttf")
_fonts = {}
WT = {w["w"].strip(".,;!…"): w["start"] for w in reversed(json.loads((HERE / "words.json").read_text()))}


def at(word, k=0):
    """Время слова (первое вхождение); k — номер повтора."""
    ws = [w for w in json.loads((HERE / "words.json").read_text()) if w["w"].strip(".,;!…") == word]
    return ws[k]["start"]


def font(sz):
    sz = max(8, int(sz))
    if sz not in _fonts:
        _fonts[sz] = ImageFont.truetype(FONT, sz)
    return _fonts[sz]


def pop(t, t0):
    p = prog(t, t0, 0.32)
    return back_out(p) if p > 0 else 0


def text(dr, s, cx, cy, size, sc, col, stroke=None):
    if sc <= 0.02:
        return
    f = font(size * sc)
    kw = {"stroke_width": int(6 * sc), "stroke_fill": stroke} if stroke else {}
    dr.text((cx, cy), s, font=f, fill=col, anchor="mm", **kw)


def hy():
    return FLOOR - 175 * pg.FIG


def walker(t, x0, x1, t0, d):
    """Плавный проход фигуры (без тряски кадра)."""
    k = ease_out(prog(t, t0, d))
    return x0 + (x1 - x0) * k


def sparkles(dr, cx, cy, t, t0, col, n=10, rad=200, dur=0.9, seed=1):
    """Золотые искры-звёздочки разлетаются и гаснут."""
    p = (t - t0) / dur
    if p <= 0 or p >= 1:
        return
    rng = np.random.default_rng(seed + int(t0 * 10))
    for k in range(n):
        a = rng.uniform(0, 2 * math.pi)
        d = rad * rng.uniform(0.5, 1.0) * ease_out(p)
        x, y = cx + d * math.cos(a), cy + d * math.sin(a) * 0.8
        r = 14 * (1 - p) * rng.uniform(0.6, 1.2)
        dr.polygon([(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y), (x + r * 0.28, y + r * 0.28),
                    (x, y + r), (x - r * 0.28, y + r * 0.28), (x - r, y), (x - r * 0.28, y - r * 0.28)], fill=col)


def lighten(C, k):
    return tuple(int(a + (b - a) * k) for a, b in zip(C.bg, C.acc))


def sunburst(dr, cx, cy, t, col, k=1.0):
    """Медленно вращающиеся лучи за богом (только светлее фона)."""
    if k <= 0:
        return
    for i in range(16):
        a = i * math.pi / 8 + t * 0.15
        L = 700 * k
        pts = [(cx, cy), (cx + L * math.cos(a - 0.07), cy + L * math.sin(a - 0.07)),
               (cx + L * math.cos(a + 0.07), cy + L * math.sin(a + 0.07))]
        dr.polygon(pts, fill=col)


# ------------------------------------------------------------ сцены
def s_lose(dr, t, ox, C):   # Κάθε μέρα χάνεις πελάτες. Και δεν το ξέρεις καν.
    you = 260 + ox
    figure(dr, you, 1.0, C.ink, 1)
    icon(dr, "store", you, hy() - 60, pop(t, 0.0), C.acc)
    for i in range(3):      # клиенты стоят у лавки, потом разворачиваются и уходят
        t0 = at("χάνεις") + i * 0.15
        x = walker(t, 560 + i * 160, 1300 + i * 160, t0, 1.5) + ox
        figure(dr, x, 0.9, C.ink, -1 if t < t0 else 1)
        icon(dr, "x", x, hy() - 20, pop(t, at("πελάτες") + i * 0.1) * 0.55, C.acc)
    icon(dr, "hourglass", you + 170, hy() - 170, pop(t, at("ξέρεις")) * 0.7, C.dim)
    icon(dr, "bubble", you + 30, hy() - 220, pop(t, at("καν")) * 0.6, C.dim)


def s_google(dr, t, ox, C):  # Σε ψάχνουν στο Google… και βρίσκουν τους ανταγωνιστές σου.
    cust = [100, 250, 400]
    for i, x in enumerate(cust):
        if pop(t, at("Σε") + 0.1 * i):
            figure(dr, x + ox, 0.95, C.ink, 1)
        icon(dr, "search", x + ox, hy() - 20, pop(t, at("ψάχνουν") + 0.15 * i) * 0.7, C.ink)
    you, comp = 650 + ox, 950 + ox
    if pop(t, at("και")):
        figure(dr, you, 1.0, C.dim, -1)
    if pop(t, at("βρίσκουν")):
        figure(dr, comp, 1.0, C.ink, -1)
    icon(dr, "store", comp, hy() - 60, pop(t, at("ανταγωνιστές")), C.acc)
    for i, x in enumerate(cust):
        dashed(dr, x + ox, hy() - 90, comp - 30, hy() - 110,
               ease_out(prog(t, at("βρίσκουν") + 0.12 * i, 0.6)), C.ink, 10, 12, 4)
    icon(dr, "x", you, hy() - 40, pop(t, at("σου")), C.acc)


def s_build(dr, t, ox, C):   # Η Pelatic φτιάχνει ιστοσελίδες, e-shop και online κρατήσεις
    x = 300 + ox
    sunburst(dr, x, FLOOR - 250, t, lighten(C, 0.10), ease_out(prog(t, at("Pelatic"), 0.6)))
    if pop(t, at("Pelatic")):
        figure(dr, x, pop(t, at("Pelatic")) * 1.05, C.acc, 1, arm=0.7, god="hermes")
    ring(dr, x, FLOOR - 140, prog(t, at("Pelatic") + 0.1, 0.8), C.acc, 60, 300)
    sparkles(dr, x, FLOOR - 300, t, at("Pelatic"), C.acc, n=12, rad=230)
    if pop(t, at("φτιάχνει")):
        figure(dr, 780 + ox, pop(t, at("φτιάχνει")), C.ink, -1, arm=0.6, god="athena")
    serv = [("browser", at("ιστοσελίδες")), ("cart", at("e-shop")), ("calendar", at("κρατήσεις"))]
    for i, (k, t0) in enumerate(serv):
        p = pop(t, t0)
        if not p:
            continue
        m = ease_out(prog(t, t0 + 0.4, 0.35))
        cx = 540 + ([230, 540, 850][i] - 540) * m + ox
        cy = 330 + (300 - 330) * m
        icon(dr, k, cx, cy, p * (1.5 - 0.6 * m), C.acc if m < 1 else C.ink)


def s_found(dr, t, ox, C):   # για να σε βρίσκουν οι πελάτες σου.
    you = 540 + ox
    figure(dr, you, 1.05, C.ink, 1, arm=0.6)
    icon(dr, "store", you, hy() - 60, 1.0, C.acc)
    for i, (x0, x1) in enumerate([(-150, 170), (-300, 330), (1230, 760), (1380, 920)]):
        x = walker(t, x0, x1, at("βρίσκουν", 1) + 0.1 * i, 1.0) + ox
        figure(dr, x, 0.9, C.ink, 1 if x1 < 540 else -1)
        icon(dr, "heart", x, hy() - 10, pop(t, at("πελάτες", 1) + 0.1 * i) * 0.55, C.acc)


def s_price(dr, t, ox, C):   # Ιστοσελίδα από 200 ευρώ, έτοιμη σε 7 ημέρες.
    x = 200 + ox
    sunburst(dr, 640 + ox, 560, t, lighten(C, 0.08), ease_out(prog(t, at("200"), 0.6)))
    figure(dr, x, 1.0, C.acc, 1, arm=0.5, god="hermes")
    icon(dr, "browser", 620 + ox, 330, pop(t, at("Ιστοσελίδα")) * 1.1, C.ink)
    text(dr, f"{int(round(200 * ease_out(prog(t, at('200'), 0.7))))}€", 640 + ox, 560, 190, pop(t, at("200")), C.acc)
    sparkles(dr, 640 + ox, 560, t, at("200") + 0.6, C.acc)
    ring(dr, 640 + ox, 560, prog(t, at("200"), 0.8), C.acc, 80, 260)
    if t >= at("έτοιμη"):
        for d in range(7):
            px = 440 + d * 72 + ox
            on = t >= at("7") + d * 0.1
            r = 15 if on else 9
            dr.ellipse([px - r, 800 - r, px + r, 800 + r], fill=C.acc if on else C.dim)
    icon(dr, "check", 640 + ox, 920, pop(t, at("ημέρες")) * 0.8, C.acc)


def s_sale(dr, t, ox, C):    # Και τώρα, 15% έκπτωση ... mysoulmind, μέχρι 15 Ιανουαρίου.
    x = 160 + ox
    sunburst(dr, 620 + ox, 330, t, lighten(C, 0.10), ease_out(prog(t, at("15%"), 0.6)))
    figure(dr, x, 1.0, C.acc, 1, arm=clamp((t - at("τώρα")) / 0.4), god="hermes")
    text(dr, f"-{int(round(15 * ease_out(prog(t, at('15%'), 0.6))))}%", 620 + ox, 330, 250, pop(t, at("15%")), C.acc, C.ink)
    sparkles(dr, 620 + ox, 330, t, at("15%") + 0.5, C.acc, n=14, rad=260)
    ring(dr, 620 + ox, 330, prog(t, at("15%"), 0.9), C.acc, 120, 380)
    text(dr, "σε όλες τις υπηρεσίες", 620 + ox, 500, 56, pop(t, at("όλες")), C.ink)
    p = pop(t, at("κωδικό"))
    if p:
        bw, bh = 300 * p, 62 * p
        dashed(dr, 620 + ox - bw, 660 - bh, 620 + ox + bw, 660 - bh, 1, C.acc, 16, 10, 5)
        dashed(dr, 620 + ox - bw, 660 + bh, 620 + ox + bw, 660 + bh, 1, C.acc, 16, 10, 5)
        dashed(dr, 620 + ox - bw, 660 - bh, 620 + ox - bw, 660 + bh, 1, C.acc, 16, 10, 5)
        dashed(dr, 620 + ox + bw, 660 - bh, 620 + ox + bw, 660 + bh, 1, C.acc, 16, 10, 5)
    code = "MYSOULMIND"
    nchar = int(clamp((t - at("mysoulmind")) / 0.7) * len(code) + 0.999)
    if nchar:
        dr.text((620 + ox - font(84).getlength(code) / 2, 662), code[:nchar], font=font(84), fill=C.acc, anchor="lm")
    text(dr, "έως 15 Ιανουαρίου", 620 + ox, 790, 58, pop(t, at("Ιανουαρίου")), C.ink)


def s_call(dr, t, ox, C):    # Πάρε τηλέφωνο ή μπες στο pelatic.gr.
    you, pel = 260 + ox, 820 + ox
    figure(dr, you, 1.0, C.ink, 1, arm=0.5)
    figure(dr, pel, 1.05, C.acc, -1, arm=0.5, god="hermes")
    icon(dr, "phone", you, hy() - 40, pop(t, at("τηλέφωνο")) * 0.75, C.ink)
    dashed(dr, you + 50, hy() - 40, pel - 70, hy() - 40, ease_out(prog(t, at("τηλέφωνο") + 0.2, 0.6)), C.acc)
    text(dr, "+30 694 519 0344", 540 + ox, 300, 96, pop(t, at("τηλέφωνο")), C.ink)
    sparkles(dr, 540 + ox, 300, t, at("τηλέφωνο"), C.acc)


def s_share(dr, t, ox, C):   # Και κάνε share στον φίλο που δεν έχει μπει ακόμα στη σωστή ψηφιακή εποχή!
    you, fr = 790 + ox, 300 + ox
    t_sh, t_dig = at("share"), at("ψηφιακή")
    figure(dr, you, 1.0, C.ink, -1, arm=clamp((t - t_sh) / 0.3), god="zeus")
    icon(dr, "share", you, hy() - 120, pop(t, t_sh), C.acc)
    dashed(dr, you - 60, hy() - 120, fr + 60, hy() - 120, ease_out(prog(t, at("φίλο"), 0.6)), C.acc)
    k = prog(t, t_dig, 0.35)
    if pop(t, at("φίλο")):
        figure(dr, fr, pop(t, at("φίλο")), tuple(int(a + (b - a) * k) for a, b in zip(C.dim, C.ink)), 1)
    if k < 1:
        icon(dr, "hourglass", fr, hy() - 130, pop(t, at("δεν", 1)) * (1 - k) * 0.8, C.dim)
    icon(dr, "bolt", fr, hy() - 130, pop(t, t_dig + 0.05) * 0.9, C.acc)
    ring(dr, fr, FLOOR - 140, prog(t, t_dig, 0.8), C.acc, 60, 300)
    text(dr, "+30 694 519 0344", 540 + ox, 300, 80, 1.0, C.ink)


# ------------------------------------------------------------ субтитры и кнопка
KEY = {"Google…", "Pelatic", "200", "15%", "mysoulmind,", "pelatic.gr.", "share", "e-shop", "online"}
SUB_Y = 1390
CREAM, INKD = (255, 255, 255), (22, 20, 16)


def make_chunks():
    sys.path.insert(0, str(HERE.parents[1]))
    import build
    ws = json.loads((HERE / "words.json").read_text())
    return build.chunk_words(ws, max_words=3, max_chars=18)


def draw_subs(dr, t, chunks, acc, y=SUB_Y):
    cur_ch = None
    for ch in chunks:
        if ch[0]["start"] <= t:
            cur_ch = ch
    if cur_ch is None or t > cur_ch[-1]["end"] + 0.4:
        return
    items = [(w["w"].rstrip(",.;"), 118 if w["w"] in KEY else 100, w) for w in cur_ch]
    gap = 26
    k = min(1.0, 980 / (sum(font(sz).getlength(word) for word, sz, _ in items) + gap * (len(items) - 1)))
    items = [(word, sz * k, w) for word, sz, w in items]
    rw = sum(font(sz).getlength(word) for word, sz, _ in items) + gap * (len(items) - 1)
    x = W / 2 - rw / 2
    for word, sz, w in items:
        full = font(sz).getlength(word)
        if t >= w["start"]:
            p = back_out(prog(t, w["start"], 0.22))
            f = font(sz * (0.6 + 0.4 * p))
            wl = f.getlength(word)
            cx = x + full / 2
            if w["start"] <= t < w["end"] + 0.02:   # текущее слово — в золотой плашке
                pad = 18
                dr.rounded_rectangle([cx - wl / 2 - pad, y - sz * 0.6, cx + wl / 2 + pad, y + sz * 0.6],
                                     radius=int(sz * 0.32), fill=acc)
                dr.text((cx, y), word, font=f, fill=INKD, anchor="mm")
            else:
                dr.text((cx, y), word, font=f, fill=CREAM, anchor="mm", stroke_width=7, stroke_fill=INKD)
        x += full + gap


def draw_cta(dr, t, t0, acc, layer):
    """Кнопка внизу: прыгающие стрелки вниз + «pelatic.gr» с бликом."""
    p = back_out(prog(t, t0, 0.35))
    if p <= 0:
        return
    cx, cy = W / 2, 1700
    bw, bh = 330 * p, 78 * p
    dr.rounded_rectangle([cx - bw, cy - bh, cx + bw, cy + bh], radius=int(bh), fill=acc)
    dr.text((cx, cy + 2), "pelatic.gr", font=font(86 * p), fill=INKD, anchor="mm")
    # блик
    ph = ((t - t0) % 2.2) / 2.2
    if p >= 1 and ph < 0.45:
        sx = cx - bw + (2 * bw) * (ph / 0.45)
        band = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        bd = ImageDraw.Draw(band)
        bd.polygon([(sx - 30, cy + bh), (sx + 10, cy - bh), (sx + 60, cy - bh), (sx + 20, cy + bh)], fill=(255, 255, 255, 110))
        m = Image.new("L", layer.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([cx - bw, cy - bh, cx + bw, cy + bh], radius=int(bh), fill=255)
        band.putalpha(Image.fromarray(np.minimum(np.asarray(band.split()[3]), np.asarray(m))))
        layer.alpha_composite(band)
    # стрелки вниз
    for k in range(3):
        bounce = 14 * math.sin((t - t0) * 6 - k * 0.7)
        yy = 1545 + k * 34 + bounce
        a = int(255 * (0.45 + 0.55 * (k + 1) / 3))
        dr.line([(cx - 40, yy - 18), (cx, yy + 14), (cx + 40, yy - 18)], fill=acc + (a,), width=11, joint="curve")
    dr.text((cx, 1470), "ΠΑΤΑ ΕΔΩ", font=font(62 * p), fill=CREAM, anchor="mm", stroke_width=6, stroke_fill=INKD)


class Pal:
    def __init__(self, name):
        self.name = name
        self.bg, self.ink, self.acc, self.dim = pg.PALETTES[name]


NIGHT, OLIVE = Pal("night"), Pal("olive")


def build_scenes():
    c = [0, at("Σε") - 0.05, at("Pelatic") - 0.15, at("για") - 0.05, at("Ιστοσελίδα") - 0.05,
         at("Και", 1) - 0.05, at("Πάρε") - 0.05, at("Και", 2) - 0.05]
    fns = [(s_lose, NIGHT), (s_google, NIGHT), (s_build, OLIVE), (s_found, OLIVE), (s_price, OLIVE),
           (s_sale, OLIVE), (s_call, OLIVE), (s_share, OLIVE)]
    return [(fn, pal, c[i], c[i + 1] if i + 1 < len(c) else 1e9) for i, (fn, pal) in enumerate(fns)]


TR = 0.38


def base_image(pal):
    rng = np.random.default_rng(5)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    light = 1 + 0.12 * np.exp(-(((xx - W / 2) / (W * 0.6)) ** 2 + ((yy - FLOOR) / (H * 0.45)) ** 2))
    grain = rng.normal(0, 6, (H, W)).astype(np.float32)
    b = np.clip(np.array(pal.bg, np.float32)[None, None] * light[..., None] + grain[..., None], 0, 255)
    return b.astype(np.uint8)


def main():
    upto = float(sys.argv[1]) if len(sys.argv) > 2 else None
    out = Path(sys.argv[-1])
    sys.path.insert(0, str(HERE.parents[1]))
    import build
    total = build.duration(HERE / "voice.mp3")
    upto = upto or total
    scenes = build_scenes()
    chunks = make_chunks()
    bases = {p.name: base_image(p) for p in (NIGHT, OLIVE)}
    raw = out.with_name(out.stem + "_raw.mp4")
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                             "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(raw)],
                            stdin=subprocess.PIPE)
    for n in range(int(round(upto * FPS))):
        t = n / FPS
        vis = []
        for i, (fn, pal, a, b) in enumerate(scenes):
            if a <= t < b:
                ox = W * (1 - ease_out((t - a) / TR)) if (i > 0 and t < a + TR) else 0.0
                vis.append((fn, pal, ox))
            elif b <= t < b + TR and i + 1 < len(scenes):
                vis.append((fn, pal, -W * ease_out((t - b) / TR)))
        # фон: граница сдвигается вместе со сценами
        if len(vis) == 2:
            split = int(clamp(vis[1][2] / W) * W)
            bg = np.concatenate([bases[vis[0][1].name][:, :split], bases[vis[1][1].name][:, split:]], axis=1)
        else:
            bg = bases[vis[0][1].name]
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dr = ImageDraw.Draw(layer)
        for fn, pal, ox in vis:
            pg.set_theme("vase", pal.name)
            pg.BG = pal.bg
            # меандр-пол едет вместе со сценой
            save = pg.WHITE
            pg.meander(dr, FLOOR + 6, 1.0, col=pal.ink) if False else None
            sub = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            sd = ImageDraw.Draw(sub)
            fn(sd, t, ox, pal)
            pg.meander(sd, FLOOR + 6, 1.0, col=pal.ink)
            if ox:
                sub = sub.transform(sub.size, Image.AFFINE, (1, 0, 0, 0, 1, 0)) if False else sub
                # пол рисуется на всю ширину — обрезаем по своей половине
                m = Image.new("L", (W, H), 0)
                x0 = int(max(0, ox)) if ox > 0 else 0
                x1 = int(min(W, W + ox)) if ox < 0 else W
                ImageDraw.Draw(m).rectangle([x0, 0, x1, H], fill=255)
                a = np.minimum(np.asarray(sub.split()[3]), np.asarray(m))
                sub.putalpha(Image.fromarray(a))
            layer.alpha_composite(sub)
            pg.WHITE = save
        sd2 = ImageDraw.Draw(layer)
        draw_subs(sd2, t, chunks, OLIVE.acc if t >= at("Pelatic") else NIGHT.acc,
                  1300 if t >= at("Πάρε") else SUB_Y)
        draw_cta(sd2, t, at("Πάρε"), OLIVE.acc, layer)
        fr = Image.fromarray(bg)
        fr.paste(layer, (0, 0), layer)
        proc.stdin.write(fr.convert("RGB").tobytes())
    proc.stdin.close()
    proc.wait()
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-i", str(HERE / "voice.mp3"),
                    "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    "-movflags", "+faststart", str(out)], check=True)
    raw.unlink()
    print("ok", out)


if __name__ == "__main__":
    main()
