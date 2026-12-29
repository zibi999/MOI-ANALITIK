#!/usr/bin/env python3
"""Стиль «HOST» по референсам (young_w1ld / sp1rit_guide / modernstoicpath):
один постоянный «ведущий» — большой бюст по центру, за ним каждые ~1.5 с меняются
картины-сцены (битвы, пиры, руины, шторм). Крупные субтитры 1–3 слова на груди бюста,
ключевые — золотом, золотой заголовок-цитата сверху, водяной знак канала.
Улучшения против референсов: контровой свет по контуру бюста, глубина (фон слегка размыт
и движется), переход «наезд+растворение», дыхание бюста, слово появляется из размытия.

make_host.py POOL AUDIO WORDS OUT --keys k1,k2,.. [--mode color|noir] [--dur 10]
             [--bust assets/marcus_aurelius.png] [--title "..."] [--gold w1,w2] [--test t1 t2 ..]"""
import argparse, json, subprocess, unicodedata
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
HERE = Path(__file__).parent
FD = HERE / "assets" / "fonts"
ap = argparse.ArgumentParser()
ap.add_argument("pool"); ap.add_argument("audio"); ap.add_argument("words"); ap.add_argument("out")
ap.add_argument("--keys", required=True); ap.add_argument("--mode", default="color")
ap.add_argument("--dur", type=float, default=0); ap.add_argument("--bust", default=str(HERE / "assets" / "marcus_aurelius.png"))
ap.add_argument("--title", default=""); ap.add_argument("--gold", default=""); ap.add_argument("--seg", type=float, default=2.0)
ap.add_argument("--trans", default="light"); ap.add_argument("--subs", default="marker")
ap.add_argument("--starts", default="", help="времена начала картин через запятую (иначе равные --seg)")
ap.add_argument("--bust-h", type=float, default=0.60)
ap.add_argument("--text-y", type=float, default=0.69)
ap.add_argument("--crop-top", type=float, default=1.0, help="оставить верхнюю долю статуи")
ap.add_argument("--bust-x", type=int, default=0)
ap.add_argument("--surreal", default="", help="sky | shatter")
ap.add_argument("--sky-img", default="")
ap.add_argument("--surreal-start", type=float, default=4.0)
ap.add_argument("--handle", default="@mysoulbeats999"); ap.add_argument("--test", nargs="*")
A = ap.parse_args()
POOL = Path(A.pool); KEYS = A.keys.split(","); NOIR = A.mode == "noir"
WORDS = json.load(open(A.words))
DUR = A.dur or float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", A.audio]))
GOLD = {g.strip().lower() for g in A.gold.split(",") if g.strip()}
GOLDC = (240, 196, 92)

def UP(x):
    return "".join(c for c in unicodedata.normalize("NFD", x.upper()) if unicodedata.category(c) != "Mn")
def ease(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def strip(w):
    return w.strip(".,;:!?«»\"'·").lower()

_f = {}
def F(name, size, var=None):
    k = (name, size, tuple(var) if var else None)
    if k not in _f:
        f = ImageFont.truetype(str(FD / name), size)
        if var:
            try: f.set_variation_by_axes(var)
            except Exception: pass
        _f[k] = f
    return _f[k]

# ---------- фон ----------
_bg = {}
def bg_src(k):
    if k not in _bg:
        im = Image.open(next(POOL.glob(k + "__*"))).convert("RGB")
        s = max(W * 1.25 / im.width, H * 1.12 / im.height)
        im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
        a = np.asarray(im, np.float32) / 255
        if NOIR:
            g = a @ np.array([0.3, 0.59, 0.11]); g = 0.5 + (g - 0.5) * 1.25; g = g * 0.78 + 0.06
            a = np.stack([g, g, g * 0.98], -1)
        else:
            a = 0.5 + (a - 0.5) * 1.1
            a = a * np.array([1.04, 1.0, 0.93]) * 0.86 + np.array([0.0, 0.01, 0.03])  # тёплые света, чуть приглушено ради бюста
        _bg[k] = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    return _bg[k]

def bg_frame(k, p, z=1.0, idx=0):
    im = bg_src(k); sc = 1.0 + 0.05 * p
    sc *= z
    w, h = int(W / sc * 1.0), int(H / sc * 1.0)
    # панорама: чётные — вправо, нечётные — влево
    fx = 0.3 + 0.3 * p  # одно направление у всех картин — движение не «ломается» на стыке
    x = int((im.width - w) * fx); y = int((im.height - h) * 0.45)
    return im.crop((x, y, x + w, y + h)).resize((W, H), Image.BILINEAR)

TR = 1.0  # длительность перехода (длинная = плавная)
def ease5(x):
    x = max(0.0, min(1.0, x)); return x * x * x * (x * (6 * x - 15) + 10)
_noise = {}
def ink_mask(n, q):
    """органичная «чернильная» маска: шум + радиальный градиент из случайной точки"""
    if n not in _noise:
        r = np.random.default_rng(100 + n)
        lo = r.random((12, 7)).astype(np.float32)
        nz = np.asarray(Image.fromarray((lo * 255).astype(np.uint8)).resize((W // 4, H // 4), Image.BICUBIC), np.float32) / 255
        lo2 = r.random((48, 27)).astype(np.float32)
        nz2 = np.asarray(Image.fromarray((lo2 * 255).astype(np.uint8)).resize((W // 4, H // 4), Image.BICUBIC), np.float32) / 255
        cx, cy = r.uniform(0.2, 0.8), r.uniform(0.15, 0.5)
        yy, xx = np.mgrid[0:H // 4, 0:W // 4]
        rad = np.hypot(xx / (W / 4) - cx, (yy / (H / 4) - cy) * 1.78) / 1.9
        _noise[n] = rad * 0.7 + nz * 0.2 + nz2 * 0.1
    f = _noise[n]; th = q * 1.15 - 0.05
    m = np.clip((th - f) / 0.06, 0, 1)
    return Image.fromarray((m * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)

def hblur(im, amt):
    if amt < 2: return im
    a = np.asarray(im, np.float32); acc = np.zeros_like(a); k = 6
    for i in range(k):
        acc += np.roll(a, int((i - k / 2) * amt / k), axis=1)
    return Image.fromarray((acc / k).astype(np.uint8))

STARTS = [float(x) for x in A.starts.split(",")] if A.starts else None
def seg_at(t):
    if not STARTS:
        n = int(t // A.seg); return n, n * A.seg, A.seg
    n = max(i for i, x in enumerate(STARTS) if x <= t + 1e-6)
    e = STARTS[n + 1] if n + 1 < len(STARTS) else DUR
    return n, STARTS[n], max(e - STARTS[n], 0.5)

def background(t):
    n, s, L = seg_at(t); p = (t - s) / L
    k = KEYS[n % len(KEYS)]
    cur = bg_frame(k, p, 1.0, n)
    if n == 0 or t - s >= TR: return cur
    q = ease5((t - s) / TR)
    prev = bg_frame(KEYS[(n - 1) % len(KEYS)], 1.0 + (t - s) / max(seg_at(s - 0.01)[2], 0.5), 1.0, n - 1)
    if A.trans == "ink":
        return Image.composite(cur, prev, ink_mask(n, (t - s) / TR))
    if A.trans == "slide":  # параллакс-пуш с размытием движения
        v = 4 * q * (1 - q)  # скорость (пик в середине)
        out = Image.new("RGB", (W, H))
        out.paste(hblur(prev, 90 * v), (int(-W * 0.4 * q), 0))
        out.paste(hblur(cur, 90 * v), (int(W * (1 - q)), 0))
        return out
    if A.trans == "light":  # диагональная шторка с мягким краем и золотой световой линией
        yy, xx = np.mgrid[0:H // 4, 0:W // 4].astype(np.float32)
        d = (xx * 4 / W) * 0.6 + (1 - yy * 4 / H) * 0.4  # 0..1 по диагонали
        pos = q * 1.6 - 0.3
        m = np.clip((pos - d) / 0.28, 0, 1); m = m * m * (3 - 2 * m)
        glow = np.exp(-((d - pos + 0.14) / 0.09) ** 2) * 0.32 * np.sin(np.pi * q)
        M = Image.fromarray((m * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)
        out = np.asarray(Image.composite(cur, prev, M), np.float32)
        g = np.asarray(Image.fromarray((glow * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), np.float32)[..., None] / 255
        out = 255 - (255 - out) * (1 - g * np.array([1.0, 0.82, 0.5]))  # screen золотом
        return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    return Image.blend(prev, cur, q)

# ---------- бюст ----------
bust = Image.open(A.bust).convert("RGBA")
if A.crop_top < 1: bust = bust.crop((0, 0, bust.width, int(bust.height * A.crop_top)))
BH = int(H * A.bust_h); bust = bust.resize((int(bust.width * BH / bust.height), BH), Image.LANCZOS)
if bust.width > W * 0.98:
    bw = int(W * 0.98); bust = bust.resize((bw, int(bust.height * bw / bust.width)), Image.LANCZOS)
if NOIR:
    r, g, b, al = bust.split(); gr = Image.merge("RGB", (r, g, b)).convert("L"); bust = Image.merge("RGBA", (gr, gr, gr, al))
al = bust.split()[3]
edge = Image.fromarray(np.clip(np.asarray(al.filter(ImageFilter.MaxFilter(9)), np.int16) - np.asarray(al.filter(ImageFilter.MinFilter(9)), np.int16), 0, 255).astype(np.uint8))
RIMC = (255, 236, 200) if NOIR else (255, 205, 120)
rim = Image.new("RGBA", bust.size, RIMC + (0,)); rim.putalpha(edge.filter(ImageFilter.GaussianBlur(6)).point(lambda v: int(v * 0.55)))
shadow = Image.new("RGBA", bust.size, (0, 0, 0, 0)); shadow.putalpha(al.filter(ImageFilter.GaussianBlur(30)).point(lambda v: int(v * 0.65)))

import surreal
SKY = Image.open(A.sky_img).convert("RGB") if A.sky_img else None
def place_bust(img, t):
    sc = 1.0 + 0.035 * ease(t / max(DUR, 1))  # медленное «дыхание»-наезд, без тряски
    size = (int(bust.width * sc), int(bust.height * sc))
    rise = 1 - ease(t / 3.0)  # статуя медленно поднимается снизу за 3 с
    x = (W - size[0]) // 2 + A.bust_x; y = H - size[1] + int(size[1] * 0.75 * rise)
    if A.surreal != "shatter": img.alpha_composite(shadow.resize(size, Image.BILINEAR), (x, y + 30))
    if A.surreal == "sky":
        img.alpha_composite(rim.resize(size, Image.BILINEAR), (x, y))
        img.alpha_composite(surreal.sky_inside(bust, t, SKY).resize(size, Image.BILINEAR), (x, y)); return
    if A.surreal == "shatter":  # статуя собирается из осколков в начале и рассыпается в конце
        x = (W - size[0]) // 2 + A.bust_x; y = H - size[1]
        T = 6.0 * (1 - ease(t / A.surreal_start)) + 6.0 * ease((t - (DUR - 3.0)) / 3.0)
        lay = surreal.shatter(bust, T)
        pad = lay.height - bust.height
        lay = lay.resize((size[0], int(lay.height * sc)), Image.BILINEAR)
        img.alpha_composite(lay, (x, y - int(pad * sc))); return
    for lay, off in ((rim, (0, 0)), (bust, (0, 0))):
        img.alpha_composite(lay.resize(size, Image.BILINEAR), (x + off[0], y + off[1]))

# ---------- субтитры ----------
def groups():
    g, cur = [], []
    for w in WORDS:
        cur.append(w)
        end = w["w"][-1] in ".,;:!?" or len(cur) == 3 or sum(len(x["w"]) for x in cur) > 16
        if end:
            g.append(cur); cur = []
    if cur: g.append(cur)
    return g
G = groups()

def cur_group(t):
    gi = None
    for i, g in enumerate(G):
        if g[0]["start"] <= t: gi = i
    if gi is None: return None
    g = G[gi]
    if t > g[-1]["end"] + 0.6 and not (gi + 1 < len(G)): return None
    if t > g[-1]["end"] + 0.6: return None
    return g

def soft_shadow(lay, blur=12, op=0.75, dy=6):
    a = lay.split()[3].filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * op))
    sh = Image.new("RGBA", lay.size, (0, 0, 0, 0)); sh.putalpha(a)
    out = Image.new("RGBA", lay.size, (0, 0, 0, 0)); out.alpha_composite(sh, (0, dy)); out.alpha_composite(lay)
    return out

def layout(words, fonts, maxw, gap):
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    lines, cur, cw = [], [], 0
    for i, (w, f) in enumerate(zip(words, fonts)):
        ww = d.textlength(w, font=f)
        if cur and cw + gap + ww > maxw:
            lines.append((cur, cw)); cur, cw = [], 0
        cur.append((i, ww)); cw += (gap if len(cur) > 1 else 0) + ww
    if cur: lines.append((cur, cw))
    return lines

def caption(img, t):
    g = cur_group(t)
    if not g: return
    Y = int(H * A.text_y)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    if A.subs == "serif":  # модерн: sans + золотой курсив-серифа, слова выезжают по одному из-под маски
        raw = [x["w"] for x in g]
        fonts = [F("NotoSerifDisplay-Italic.ttf", 118, [100, 600]) if strip(w) in GOLD else F("Inter.ttf", 92, [32, 760]) for w in raw]
        lines = layout(raw, fonts, W * 0.86, 26)
        y = Y
        for ln, lw in lines:
            x = (W - lw) / 2
            for i, ww in ln:
                w, f, src = raw[i], fonts[i], g[i]
                q = ease((t - src["start"]) / 0.22)
                if q > 0:
                    col = GOLDC if strip(w) in GOLD else (255, 255, 255)
                    wl = Image.new("RGBA", (int(ww) + 40, 170), (0, 0, 0, 0))
                    ImageDraw.Draw(wl).text((20, int(28 + 60 * (1 - q)) - (18 if f.size > 100 else 0)), w, font=f, fill=col + (int(255 * min(1, q * 1.4)),))
                    lay.alpha_composite(wl, (int(x) - 20, y - 20))
                x += ww + 26
            y += 122
        img.alpha_composite(soft_shadow(lay, 14, 0.8, 5)); return
    if A.subs == "glass":  # «стеклянная» карточка: матовое стекло, будущие слова полупрозрачные
        raw = [x["w"] for x in g]; f = F("Inter.ttf", 84, [32, 800])
        lines = layout(raw, [f] * len(raw), W * 0.78, 22)
        bw = max(lw for _, lw in lines) + 90; bh = 110 * len(lines) + 60
        q = ease((t - g[0]["start"]) / 0.18); sc = 0.92 + 0.08 * q
        x0, y0 = (W - bw) / 2, Y - 30
        box = (int(x0), int(y0), int(x0 + bw), int(y0 + bh))
        base = img.convert("RGB").crop(box).filter(ImageFilter.GaussianBlur(26))
        base = Image.blend(base, Image.new("RGB", base.size, (40, 34, 30)), 0.35).convert("RGBA")
        m = Image.new("L", base.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, base.width - 1, base.height - 1), 40, fill=int(255 * q))
        card = Image.new("RGBA", base.size, (0, 0, 0, 0)); card.paste(base, (0, 0), m)
        dc = ImageDraw.Draw(card)
        dc.rounded_rectangle((0, 0, base.width - 1, base.height - 1), 40, outline=(255, 255, 255, int(70 * q)), width=2)
        yy = 30
        for ln, lw in lines:
            xx = (bw - lw) / 2
            for i, ww in ln:
                said = t >= g[i]["start"]
                col = (GOLDC if strip(raw[i]) in GOLD else (255, 255, 255)) if said else (255, 255, 255)
                dc.text((xx, yy), raw[i], font=f, fill=col + (int((255 if said else 95) * q),))
                xx += ww + 22
            yy += 110
        if sc < 1:
            card = card.resize((int(card.width * sc), int(card.height * sc)), Image.BILINEAR)
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sh.alpha_composite(card, (int(W / 2 - card.width / 2), int(y0 + bh / 2 - card.height / 2)))
        img.alpha_composite(soft_shadow(sh, 30, 0.5, 14)); return
    if A.subs == "pop":  # Fira Black: толстая обводка, текущее слово жёлтое и «выпрыгивает»
        raw = [UP(x["w"]) for x in g]; f = F("FiraSansExtraCondensed-Black.ttf", 132)
        lines = layout(raw, [f] * len(raw), W * 0.9, 26)
        y = Y
        for ln, lw in lines:
            x = (W - lw) / 2
            for i, ww in ln:
                src = g[i]; nxt = g[i + 1]["start"] if i + 1 < len(g) else src["end"] + 0.6
                if t < src["start"]:
                    x += ww + 26; continue
                active = t < nxt
                q = ease((t - src["start"]) / 0.14); sc = 1.0 + 0.22 * (1 - q) if active else 1.0
                col = (255, 216, 74) if active else ((255, 255, 255) if strip(src["w"]) not in GOLD else (255, 236, 170))
                wl = Image.new("RGBA", (int(ww) + 60, 190), (0, 0, 0, 0))
                ImageDraw.Draw(wl).text((30, 20), raw[i], font=f, fill=col + (255,), stroke_width=9, stroke_fill=(0, 0, 0, 255))
                if sc != 1.0:
                    wl = wl.resize((int(wl.width * sc), int(wl.height * sc)), Image.BILINEAR)
                lay.alpha_composite(wl, (int(x + ww / 2 - wl.width / 2), int(y + 75 - wl.height / 2)))
                x += ww + 26
            y += 140
        img.alpha_composite(soft_shadow(lay, 16, 0.6, 8)); return
    if A.subs == "box":  # белые плашки как в сторис, чёрный текст, текущее слово — цветной фон
        raw = [x["w"] for x in g]; f = F("Inter.ttf", 78, [32, 800])
        lines = layout(raw, [f] * len(raw), W * 0.84, 18)
        q0 = ease((t - g[0]["start"]) / 0.2); y = Y
        for ln, lw in lines:
            x = (W - lw) / 2
            d.rounded_rectangle((x - 28, y - 14 + 20 * (1 - q0), x + lw + 28, y + 100 + 20 * (1 - q0)), 22, fill=(255, 255, 255, int(245 * q0)))
            for i, ww in ln:
                src = g[i]; nxt = g[i + 1]["start"] if i + 1 < len(g) else src["end"] + 0.6
                yy = y + 20 * (1 - q0)
                if src["start"] <= t < nxt:
                    d.rounded_rectangle((x - 10, yy - 4, x + ww + 10, yy + 90), 14, fill=(196, 40, 52, int(255 * q0)))
                    d.text((x, yy), raw[i], font=f, fill=(255, 255, 255, int(255 * q0)))
                else:
                    d.text((x, yy), raw[i], font=f, fill=(18, 18, 18, int(255 * q0)))
                x += ww + 18
            y += 118
        img.alpha_composite(soft_shadow(lay, 18, 0.45, 10)); return
    # marker: КАПС, текущее слово на золотом мазке-маркере, который «рисуется» слева направо
    raw = [UP(x["w"]) for x in g]; f = F("Inter.ttf", 96, [32, 900])
    lines = layout(raw, [f] * len(raw), W * 0.88, 30)
    y = Y
    for ln, lw in lines:
        x = (W - lw) / 2
        for i, ww in ln:
            src = g[i]; active = src["start"] <= t < (g[i + 1]["start"] if i + 1 < len(g) else src["end"] + 0.6)
            if active:
                q = ease((t - src["start"]) / 0.16)
                st = Image.new("RGBA", (int(ww) + 60, 150), (0, 0, 0, 0)); ds = ImageDraw.Draw(st)
                ex = int(20 + (ww + 20) * q)
                ds.rounded_rectangle((10, 22, ex, 132), 18, fill=GOLDC + (255,))
                for j in range(0, ex, 14):  # рваный край кисти
                    ds.ellipse((j, 14 + (j * 7) % 11, j + 16, 30 + (j * 7) % 11), fill=GOLDC + (255,))
                    ds.ellipse((j, 124 - (j * 5) % 9, j + 16, 140 - (j * 5) % 9), fill=GOLDC + (255,))
                st = st.rotate(-2, resample=Image.BICUBIC, expand=False)
                lay.alpha_composite(st, (int(x) - 25, y - 14))
                d.text((x, y), raw[i], font=f, fill=(24, 18, 12, 255))
            else:
                d.text((x, y), raw[i], font=f, fill=(255, 255, 255, 255), stroke_width=3, stroke_fill=(20, 16, 12, 255))
            x += ww + 30
        y += 124
    img.alpha_composite(soft_shadow(lay, 10, 0.7, 6))

def header(img, t):
    if not A.title: return
    d = ImageDraw.Draw(img)
    a = ease(t / 0.6)
    fnt = F("NotoSerifDisplay-Italic.ttf", 92, [100, 700])
    tw = d.textlength(A.title, font=fnt)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    dl.text(((W - tw) / 2 + 4, 186), A.title, font=fnt, fill=(0, 0, 0, int(160 * a)))
    dl.text(((W - tw) / 2, 180), A.title, font=fnt, fill=GOLDC + (int(255 * a),))
    lw = int((tw * 0.5 + 40) * ease((t - 0.2) / 0.8))
    dl.line((W / 2 - lw, 312, W / 2 + lw, 312), fill=GOLDC + (int(200 * a),), width=3)
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0)))

def watermark(img):
    d = ImageDraw.Draw(img); fnt = F("Inter.ttf", 34, [32, 700])
    tw = d.textlength(A.handle, font=fnt)
    d.text(((W - tw) / 2, H - 120), A.handle, font=fnt, fill=(255, 255, 255, 150))

rng = np.random.default_rng(5)
GR = [np.asarray(Image.fromarray(np.uint8(np.clip(rng.normal(128, 40, (H // 2, W // 2)), 0, 255))).resize((W, H)), np.float32)[..., None] - 128 for _ in range(4)]
def frame(t):
    img = background(t).convert("RGBA")
    place_bust(img, t); header(img, t); caption(img, t); watermark(img)
    a = np.asarray(img.convert("RGB"), np.float32) + GR[int(t * 12) % 4] * 0.05
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

if A.test:
    for tt in A.test:
        frame(float(tt)).save(f"{A.out}_{float(tt):05.2f}.png")
    raise SystemExit
tmp = A.out + ".v.mp4"
p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                      "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-maxrate", "6M", "-bufsize", "12M", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
for f in range(int(round(DUR * FPS))):
    p.stdin.write(frame(f / FPS).tobytes())
p.stdin.close(); p.wait()
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-i", A.audio, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac",
                "-b:a", "192k", "-movflags", "+faststart", "-t", f"{DUR:.3f}", A.out], check=True)
Path(tmp).unlink(); print("Готово:", A.out)
