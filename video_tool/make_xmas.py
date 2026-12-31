#!/usr/bin/env python3
"""Рождественский ролик БЕЗ ЗВУКА, 47 с, 1080x1920, в стиле motion graphics,
по таймингу референса пользователя (звук пользователь ставит сам в TikTok).

0–6.5 с  : 26 кадров по 0.25 с. Механическое табло года (цифры прокручиваются) 2026 -> 14,
           золотая линия времени внизу, метка бежит к Вифлеемской звезде.
6.5–8.5  : вспыхивает звезда с лучами, «~4 π.Χ.» собирается из разлетевшихся букв, «Η Γέννηση του Χριστού».
8.5–35   : слова гимна (греческий перевод гимна из референса) выплывают по одному в моменты пения;
           фон слов — ночное небо с плывущими золотыми огоньками; быстрая нарезка картин в золотых рамках.
35–47    : финал «Καλά Χριστούγεννα».
Без тряски, вспышек и затемнений: всё наложение — только осветление/графика."""
import math, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS, TOTAL = 1080, 1920, 30, 47.0
POOL = Path(sys.argv[1]); OUT = sys.argv[2]
SERIF_I = "/usr/share/fonts/truetype/freefont/FreeSerifItalic.ttf"
SERIF = "/usr/share/fonts/truetype/freefont/FreeSerif.ttf"
GOLD = (255, 214, 140)

# ---------- данные ----------
COUNT = [(None, 2026), ("aic71573", 1915), ("aic80499", 1898), ("aic111726", 1895), ("aic39496", 1888),
         ("aic20684", 1877), ("aic111736", 1870), ("aic69538", 1830), ("aic80460", 1790), ("aic863", 1664),
         ("aic110872", 1550), ("aic16312", 1500), ("aic16313", 1498), ("aic16307", 1496), ("aic16321", 1494),
         ("aic25740", 1490), ("aic129756", 1435), ("aic15468", 1430), ("aic88793", 1300), ("aic16241", 1275),
         ("aic13208", 1099), ("aic111608", 628), ("aic58135", 138), ("aic13852", 130), ("aic286", 120),
         ("augustus", 14)]
SLOT = 0.25; CD_END = SLOT * len(COUNT)  # 6.5

# (start, end, картина|None=ночное небо, [(время, слово)], стиль)
SEG = [
    (6.5, 8.5, "aic16205", [], "birth"),
    (8.5, 10.5, None, [(8.5, "Δόξα"), (9.0, "στον"), (9.25, "*Θεό"), (9.5, "|λαοί,"), (10.0, "υμνήστε")], "sky"),
    (10.5, 11.25, "aic80530", [(10.5, "*Χριστός"), (11.0, "γεννήθηκε")], "paint"),
    (11.25, 12.75, "aic111456", [(11.25, "Δόξα"), (11.75, "στον"), (12.0, "*Θεό"), (12.25, "*Πατέρα")], "paint"),
    (12.75, 14.75, "aic15496", [(13.75, "ψάλλουν"), (14.25, "ύμνους")], "paint"),
    (14.75, 17.25, None, [(14.75, "Δόξα"), (15.25, "στον"), (15.75, "*Ιησού,"), (16.0, "\nέρχεται"), (16.25, "ο"), (16.4, "*Σωτήρας")], "sky"),
    (17.25, 22.0, "aic109220", [], "paint"),
    (22.0, 22.5, "aic16212", [(22.0, "καλέ μου"), (22.25, "*Ιησού")], "paint"),
]
FAST = ["aic184371", "aic21937", "aic100345", "aic15496", "aic16134", "aic16327", "aic16257", "aic16275",
        "aic37743", "aic16333", "aic16205", "aic109220", "aic80530", "aic111456", "aic16212"]
for i, k in enumerate(FAST):
    SEG.append((22.5 + i * 0.25, 22.75 + i * 0.25, k, [], "card"))
SEG += [
    (26.25, 27.5, "aic111456", [], "card"),
    (27.5, 28.75, "aic80530", [], "card"),
    (28.75, 29.75, "aic16327", [], "card"),
    (29.75, 31.0, "aic16134", [], "card"),
    (31.0, 33.0, None, [(31.25, "ας"), (31.6, "ψάλλουμε"), (32.0, "μαζί"), (32.25, "\nστον"), (32.5, "*Ιησού"), (32.75, "μας")], "sky"),
    (33.0, 35.0, None, [(33.25, "δρόμος"), (33.75, "*αγάπης"), (34.25, "\nκαι"), (34.75, "*φωτός")], "sky"),
    (35.0, 38.0, "aic184371", [], "paint"),
    (38.0, 41.0, "aic100345", [], "paint"),
    (41.0, 44.0, None, [], "final"),
    (44.0, 47.0, "aic16212", [], "final_paint"),
]

# ---------- утилиты ----------
_fonts = {}
def font(path, size):
    k = (path, int(size))
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(path, int(size))
    return _fonts[k]

def ease(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

def find(key):
    return next(POOL.glob(key + "__*"))

_cache = {}
def base(key, cover=True):
    ck = (key, cover)
    if ck not in _cache:
        im = Image.open(find(key)).convert("RGB")
        if cover:
            s = max(W / im.width, H / im.height) * 1.12
        else:
            s = min(W * 0.84 / im.width, H * 0.62 / im.height) * 1.06
        _cache[ck] = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    return _cache[ck]

def ken(key, p, cover=True, out=(W, H)):
    """медленный наезд, у широких — панорама"""
    b = base(key, cover); ow, oh = out
    z = 1.0 + 0.06 * p
    sc = min(b.width / ow, b.height / oh) / z if cover else 1 / z * min(b.width / ow, b.height / oh)
    cw, ch = int(ow * sc), int(oh * sc)
    if b.width - cw > b.height - ch:
        x = int((b.width - cw) * (0.25 + 0.5 * p)); y = (b.height - ch) // 2
    else:
        x = (b.width - cw) // 2; y = int((b.height - ch) * (0.3 + 0.2 * p))
    return b.crop((x, y, x + cw, y + ch)).resize(out, Image.BILINEAR)

def breathe(img, t):
    k = 1.0 + 0.04 * (0.5 + 0.5 * math.sin(t * 2.1))
    return Image.fromarray(np.clip(np.asarray(img, np.float32) * k, 0, 255).astype(np.uint8))

# ночное небо с золотыми огоньками (боке)
rng = np.random.default_rng(7)
SW, SH = W // 4, H // 4
NP = 70
px = rng.uniform(0, SW, NP); py = rng.uniform(0, SH, NP); pr = rng.uniform(1.0, 5.0, NP)
pb = rng.uniform(0.25, 0.9, NP); pv = rng.uniform(2, 7, NP); pph = rng.uniform(0, 6.28, NP)
YY, XX = np.mgrid[0:SH, 0:SW].astype(np.float32)
def sky(t):
    img = np.zeros((SH, SW, 3), np.float32)
    img[:] = np.array([7, 7, 16], np.float32) + (YY[..., None] / SH) * np.array([10, 6, 4], np.float32)
    for i in range(NP):
        y = (py[i] - pv[i] * t) % SH; x = px[i] + 3 * math.sin(t * 0.4 + pph[i])
        R = int(pr[i] * 3) + 2; x0, x1 = max(int(x) - R, 0), min(int(x) + R + 1, SW); y0, y1 = max(int(y) - R, 0), min(int(y) + R + 1, SH)
        if x0 >= x1 or y0 >= y1:
            continue
        g = np.exp(-((XX[y0:y1, x0:x1] - x) ** 2 + (YY[y0:y1, x0:x1] - y) ** 2) / (2 * pr[i] ** 2))
        a = pb[i] * (0.6 + 0.4 * math.sin(t * 1.3 + pph[i]))
        img[y0:y1, x0:x1] += g[..., None] * np.array(GOLD, np.float32) * a
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)

def star_poly(cx, cy, r, rot=0.0):
    pts = []
    for i in range(16):  # 8 лучей
        rr = r if i % 2 == 0 else r * 0.38
        if i % 4 == 2:
            rr = r * 0.62 if i % 2 == 0 else rr
        a = rot + i * math.pi / 8 - math.pi / 2
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts

def draw_star(lay, cx, cy, r, alpha=1.0, glow=True, rot=0.0):
    if r < 2:
        return
    if glow:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dg = ImageDraw.Draw(g)
        dg.ellipse((cx - r * 2.2, cy - r * 2.2, cx + r * 2.2, cy + r * 2.2), fill=GOLD + (int(110 * alpha),))
        g = g.filter(ImageFilter.GaussianBlur(r * 0.9)); lay.alpha_composite(g)
    d = ImageDraw.Draw(lay)
    d.polygon(star_poly(cx, cy, r, rot), fill=(255, 244, 214, int(255 * alpha)))

def rays(img, cx, cy, t, strength):
    """лучи от звезды — только осветление (screen)"""
    w, h = W // 4, H // 4
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx, dy = xx - cx / 4, yy - cy / 4
    ang = np.arctan2(dy, dx); dist = np.sqrt(dx ** 2 + dy ** 2) + 1
    beams = (0.5 + 0.5 * np.cos(ang * 12 + t * 0.6)) ** 6
    fall = np.exp(-dist / (w * 0.55))
    core = np.exp(-dist ** 2 / (2 * (w * 0.05) ** 2))
    m = np.clip((beams * fall * 0.8 + core) * strength, 0, 1)
    L = np.stack([m * GOLD[0], m * GOLD[1], m * GOLD[2]], -1)
    L = np.asarray(Image.fromarray(L.astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32)
    A = np.asarray(img, np.float32)
    return Image.fromarray((255 - (255 - A) * (255 - L) / 255).astype(np.uint8))

def text_shadowed(lay, xy, txt, fnt, fill, alpha=1.0, shadow=True):
    if shadow:
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((xy[0] + 3, xy[1] + 4), txt, font=fnt, fill=(0, 0, 0, int(150 * alpha)))
        lay.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
    ImageDraw.Draw(lay).text(xy, txt, font=fnt, fill=fill[:3] + (int(255 * alpha),))

def tracked(lay, txt, fnt, cy, q, fill=(255, 255, 255), spread=60):
    """буквы собираются из разлёта (трекинг от широкого к нормальному)"""
    d = ImageDraw.Draw(lay)
    sp = spread * (1 - ease(q)); a = ease(q * 1.4)
    widths = [d.textlength(ch, font=fnt) for ch in txt]
    total = sum(widths) + sp * (len(txt) - 1); x = (W - total) / 2
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
    for ch, w in zip(txt, widths):
        ds.text((x + 3, cy + 4), ch, font=fnt, fill=(0, 0, 0, int(150 * a)))
        d.text((x, cy), ch, font=fnt, fill=fill + (int(255 * a),))
        x += w + sp
    lay.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)), (0, 0)) if False else None

def kinetic(lay, words, t, fs=96, cy=0.42):
    """слова выплывают снизу по одному; '*' — золотое слово; '|' — очистить; '\\n' — новая строка"""
    vis = []
    for tw, w in words:
        if t >= tw:
            if w.startswith("|"):
                vis = []; w = w[1:]
            vis.append((tw, w))
    if not vis:
        return
    fnt = font(SERIF_I, fs); d = ImageDraw.Draw(lay)
    lines = [[]]
    for tw, w in vis:
        if w.startswith("\n"):
            lines.append([]); w = w[1:]
        lines[-1].append((tw, w))
    lh = fs * 1.3; y0 = H * cy - lh * len(lines) / 2
    for li, ln in enumerate(lines):
        clean = [w.lstrip("*") for _, w in ln]
        full = " ".join(clean); x = (W - d.textlength(full, font=fnt)) / 2; y = y0 + li * lh
        for (tw, w), c in zip(ln, clean):
            q = ease((t - tw) / 0.3)
            col = GOLD if w.startswith("*") else (255, 255, 255)
            text_shadowed(lay, (x, y + 40 * (1 - q)), c, fnt, col, alpha=q)
            x += d.textlength(c + " ", font=fnt)

# табло года: цифры прокручиваются вертикально
def odometer(lay, prev, cur, q, cy):
    fnt = font(SERIF, 230); d = ImageDraw.Draw(lay)
    a, b = str(prev), str(cur); n = max(len(a), len(b)); a, b = a.rjust(n), b.rjust(n)
    cw = d.textlength("0", font=fnt); dh = int(fnt.size * 1.15)
    x = (W - cw * len(b.strip())) / 2 - cw * (n - len(b.strip()))
    q = ease(q)
    for i in range(n):
        tile = Image.new("RGBA", (int(cw) + 4, dh * 2), (0, 0, 0, 0)); dt = ImageDraw.Draw(tile)
        if a[i] == b[i]:
            if b[i] != " ":
                dt.text((0, dh * 0.05), b[i], font=fnt, fill=(255, 255, 255, 255))
            crop = tile.crop((0, 0, tile.width, dh))
        else:
            if a[i] != " ":
                dt.text((0, dh * 0.05), a[i], font=fnt, fill=(255, 255, 255, 255))
            if b[i] != " ":
                dt.text((0, dh + dh * 0.05), b[i], font=fnt, fill=(255, 255, 255, 255))
            off = int(dh * q); crop = tile.crop((0, off, tile.width, off + dh))
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sh.paste(crop, (int(x + 4), int(cy + 5)), crop)
        sh = Image.fromarray((np.asarray(sh) * np.array([0, 0, 0, 0.55])).astype(np.uint8)).filter(ImageFilter.GaussianBlur(7))
        lay.alpha_composite(sh); lay.alpha_composite(crop, (int(x), int(cy)))
        x += cw
    # тонкая золотая подпись
    small = font(SERIF_I, 52); lab = "μ.Χ."
    d.text(((W - d.textlength(lab, font=small)) / 2, cy + dh + 4), lab, font=small, fill=GOLD + (230,))

def timeline(lay, year, t):
    d = ImageDraw.Draw(lay); y = int(H * 0.84); x0, x1 = int(W * 0.1), int(W * 0.86)
    d.line((x0, y, x1, y), fill=(255, 255, 255, 120), width=3)
    for yr in range(2000, -1, -250):
        xx = x0 + (x1 - x0) * (2026 - yr) / 2026
        d.line((xx, y - 10, xx, y + 10), fill=(255, 255, 255, 140), width=2)
    xm = x0 + (x1 - x0) * (2026 - year) / 2026
    d.line((x0, y, xm, y), fill=GOLD + (255,), width=5)
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(g).ellipse((xm - 22, y - 22, xm + 22, y + 22), fill=GOLD + (160,))
    lay.alpha_composite(g.filter(ImageFilter.GaussianBlur(10)))
    d.ellipse((xm - 9, y - 9, xm + 9, y + 9), fill=(255, 250, 230, 255))
    draw_star(lay, x1 + 46, y, 30 + 4 * math.sin(t * 6), glow=True)

def card(t, key, p):
    bg = sky(t)
    b = base(key, cover=False)
    cw, ch = min(b.width, int(W * 0.84)), min(b.height, int(H * 0.62))
    im = ken(key, p, cover=False, out=(cw, ch))
    im = breathe(im, t)
    lay = bg.convert("RGBA"); x, y = (W - cw) // 2, int(H * 0.44 - ch / 2)
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(g).rectangle((x - 18, y - 18, x + cw + 18, y + ch + 18), fill=GOLD + (90,))
    lay.alpha_composite(g.filter(ImageFilter.GaussianBlur(22)))
    lay.paste(im, (x, y))
    ImageDraw.Draw(lay).rectangle((x - 6, y - 6, x + cw + 5, y + ch + 5), outline=GOLD + (255,), width=4)
    return lay

# ---------- кадр ----------
def render(t):
    if t < CD_END:
        i = min(int(t / SLOT), len(COUNT) - 1); key, yr = COUNT[i]; p = (t - i * SLOT) / SLOT
        prev = COUNT[i - 1][1] if i else 2026
        if key == "augustus":  # вырезанная статуя Августа на ночном небе
            lay = sky(t).convert("RGBA")
            st = Image.open(Path(__file__).parent / "assets" / "augustus_full.png").convert("RGBA")
            st = st.crop((0, 0, st.width, int(st.height * 0.62)))
            sc = H * 0.78 / st.height * (1 + 0.05 * p); st = st.resize((int(st.width * sc), int(st.height * sc)), Image.LANCZOS)
            lay.alpha_composite(st, ((W - st.width) // 2 + 40, H - st.height))
        else:
            img = sky(t) if key is None else breathe(ken(key, p), t)
            lay = img.convert("RGBA")
        q = min(1, (t - i * SLOT) / 0.14)
        odometer(lay, prev, yr, q, int(H * 0.30))
        timeline(lay, prev + (yr - prev) * ease(q), t)
        return lay.convert("RGB")
    seg = next(s for s in SEG if s[0] <= t < s[1]); s, e, key, words, style = seg
    p = (t - s) / (e - s); lt = t - s
    if style == "birth":
        img = breathe(ken(key, p), t)
        sx, sy = W / 2, H * 0.17
        img = rays(img, sx, sy, t, ease(lt / 0.6) * 0.9)
        lay = img.convert("RGBA")
        draw_star(lay, sx, sy, 70 * ease(lt / 0.45), rot=0.15 * lt)
        if lt < 1.0:
            tracked(lay, "~4 π.Χ.", font(SERIF_I, 130), int(H * 0.36), (lt - 0.5) / 0.45)
        else:
            tracked(lay, "Η Γέννηση", font(SERIF_I, 112), int(H * 0.34), (lt - 1.0) / 0.4, spread=40)
            tracked(lay, "του Χριστού", font(SERIF_I, 112), int(H * 0.34 + 140), (lt - 1.25) / 0.4, fill=GOLD, spread=40)
        return lay.convert("RGB")
    if style == "sky":
        lay = sky(t).convert("RGBA"); kinetic(lay, words, t); return lay.convert("RGB")
    if style == "card":
        lay = card(t, key, p); return lay.convert("RGB")
    if style == "final":
        img = rays(sky(t), W / 2, H * 0.24, t, ease(lt / 0.8) * 0.7)
        lay = img.convert("RGBA")
        draw_star(lay, W / 2, H * 0.24, 80 * ease(lt / 0.5), rot=0.1 * lt)
        tracked(lay, "Καλά", font(SERIF_I, 140), int(H * 0.38), (lt - 0.25) / 0.5)
        tracked(lay, "Χριστούγεννα", font(SERIF_I, 140), int(H * 0.38 + 170), (lt - 0.75) / 0.5, fill=GOLD)
        f2 = font(SERIF, 60); d = ImageDraw.Draw(lay); a = ease((lt - 1.4) / 0.5)
        d.text(((W - d.textlength("2026", font=f2)) / 2, H * 0.38 + 380), "2026", font=f2, fill=(255, 255, 255, int(200 * a)))
        return lay.convert("RGB")
    if style == "final_paint":
        img = rays(breathe(ken(key, p), t), W / 2, H * 0.14, t, 0.6)
        lay = img.convert("RGBA"); draw_star(lay, W / 2, H * 0.14, 64, rot=0.1 * t)
        tracked(lay, "Καλά Χριστούγεννα", font(SERIF_I, 104), int(H * 0.72), 1.0, fill=GOLD)
        return lay.convert("RGB")
    img = breathe(ken(key, p), t); lay = img.convert("RGBA"); kinetic(lay, words, t)
    return lay.convert("RGB")

if __name__ == "__main__":
    only = [float(x) for x in sys.argv[3:]]  # для проверки: отдельные кадры
    if only:
        for tt in only:
            render(tt).save(f"{OUT}_{tt:05.2f}.png")
        sys.exit()
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                             "-pix_fmt", "yuv420p", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    for f in range(int(TOTAL * FPS)):
        proc.stdin.write(render(f / FPS).tobytes())
    proc.stdin.close(); proc.wait()
    print("Готово:", OUT)
