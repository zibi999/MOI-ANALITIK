#!/usr/bin/env python3
"""Демо новых стилей (10 с каждый) на начале озвучки gr_75.
A  EDITORIAL  — журнальная вёрстка: кремовая бумага, картина в рамке, крупный Didot, текущее слово курсивом.
B  CREATOR    — современная подача: картина на весь кадр, плавный «кинокамерный» наезд на лицо,
               жирный Inter, текущее слово в скруглённой плашке, лёгкая плёнка/засветка, бюст внизу.
C  PARALLAX   — 2.5D-коллаж: фон — размытая картина, вырезанные фигуры с белым «стикер»-контуром двигаются
               глубже/ближе (параллакс), огромные сжатые заголовки по одному слову, ключевое — золотом.
Использование: make_styles.py POOL CUTS AUDIO WORDS OUTDIR"""
import json, math, subprocess, sys
from pathlib import Path
import numpy as np, unicodedata
def UP(x):
    return "".join(c for c in unicodedata.normalize("NFD", x.upper()) if unicodedata.category(c) != "Mn")
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS, DUR = 1080, 1920, 30, 10.0
POOL, CUTS, AUDIO, WORDS, OUTD = map(Path, sys.argv[1:6])
FD = Path(__file__).parent / "assets" / "fonts"
BUST = Path(__file__).parent / "assets" / "marcus_aurelius.png"
words = [w for w in json.load(open(WORDS)) if w["start"] < DUR]
SCENES = [(0.0, 3.2, "aic94123"), (3.2, 8.2, "aic93900"), (8.2, 10.0, "aic59894")]
KEY = {"προσβολή.", "εαυτό", "παρεξήγησε.", "προσβάλλει,"}

def ease(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

_f = {}
def F(name, size, var=None):
    k = (name, size, tuple(var) if var else None)
    if k not in _f:
        f = ImageFont.truetype(str(FD / name), size)
        if var:
            try:
                f.set_variation_by_axes(var)
            except Exception:
                pass
        _f[k] = f
    return _f[k]

_img = {}
def pic(key):
    if key not in _img:
        _img[key] = Image.open(next(POOL.glob(key + "__*"))).convert("RGB")
    return _img[key]

def cover(im, w, h, z=1.0, fx=0.5, fy=0.4):
    s = max(w / im.width, h / im.height) * z
    r = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.BILINEAR)
    x = int((r.width - w) * fx); y = int((r.height - h) * fy)
    return r.crop((x, y, x + w, y + h))

def scene_at(t):
    for i, (s, e, k) in enumerate(SCENES):
        if s <= t < e:
            return i, s, e, k
    return len(SCENES) - 1, *SCENES[-1]

def cur_word(t):
    i = 0
    for j, w in enumerate(words):
        if w["start"] <= t:
            i = j
    return i

def chunk(t, n=3):
    """группы по n слов; возвращает (слова группы, индекс текущего внутри)"""
    i = cur_word(t); g = i // n
    return [w["w"] for w in words[g * n:(g + 1) * n]], i - g * n, words[i]

rng = np.random.default_rng(3)
GRAIN = [rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32) for _ in range(6)]
def grain(img, t, amt=7):
    g = GRAIN[int(t * 12) % 6]
    g = np.asarray(Image.fromarray(np.uint8(np.clip(g * 40 + 128, 0, 255))).resize((W, H)), np.float32) - 128
    a = np.asarray(img, np.float32) + g[..., None] * amt / 40
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

# ---------------- A: EDITORIAL ----------------
PAPER = None
def paper():
    global PAPER
    if PAPER is None:
        n = rng.normal(0, 1, (H // 3, W // 3)).astype(np.float32)
        n = np.asarray(Image.fromarray(np.uint8(np.clip(n * 18 + 128, 0, 255))).resize((W, H), Image.BICUBIC), np.float32) - 128
        base = np.array([238, 231, 217], np.float32)
        PAPER = Image.fromarray(np.clip(base + n[..., None] * 0.35, 0, 255).astype(np.uint8))
    return PAPER.copy()

def style_a(t):
    img = paper(); d = ImageDraw.Draw(img)
    ink = (28, 24, 20)
    # шапка журнала
    d.text((80, 90), "ΣΤΩΙΚΙΣΜΟΣ", font=F("Inter.ttf", 34, [500, 14]), fill=ink)
    d.text((W - 80 - d.textlength("Νο 75", font=F("Inter.ttf", 34, [500, 14])), 90), "Νο 75", font=F("Inter.ttf", 34, [500, 14]), fill=ink)
    d.line((80, 145, W - 80, 145), fill=ink, width=2)
    # картина в рамке, смена — шторка-вытеснение слева направо
    fx0, fy0, fw, fh = 80, 190, W - 160, 1000
    i, s, e, k = scene_at(t); p = (t - s) / (e - s)
    fr = cover(pic(k), fw, fh, 1.04 + 0.05 * p, 0.5, 0.35)
    img.paste(fr, (fx0, fy0))
    if i > 0 and t - s < 0.45:
        q = ease((t - s) / 0.45)
        prev = cover(pic(SCENES[i - 1][2]), fw, fh, 1.09, 0.5, 0.35)
        cut = int(fw * q); img.paste(prev.crop((cut, 0, fw, fh)), (fx0 + cut, fy0))
        d.line((fx0 + cut, fy0, fx0 + cut, fy0 + fh), fill=ink, width=4)
    d.rectangle((fx0 - 1, fy0 - 1, fx0 + fw, fy0 + fh), outline=ink, width=2)
    # подпись к картине
    cap = ["Ζαν-Πιερ Τρεμολιέρ", "Ζαν-Ονορέ Φραγκονάρ", "Εργαστήριο του Φρανς Χαλς"][i]
    d.text((fx0, fy0 + fh + 18), cap.upper(), font=F("Inter.ttf", 24, [400, 14]), fill=(110, 100, 90))
    d.text((W - 80 - 60, fy0 + fh + 18), f"0{i + 1}/03", font=F("Inter.ttf", 24, [400, 14]), fill=(110, 100, 90))
    # фирменный бюст — коллажем у правого края рамки
    b = Image.open(BUST).convert("RGBA"); b = b.resize((300, int(300 * b.height / b.width)))
    img = img.convert("RGBA"); img.alpha_composite(b, (W - 80 - 300 + 40, fy0 + fh - b.height + 60)); img = img.convert("RGB")
    d = ImageDraw.Draw(img)
    # текст: 3 слова, текущее — курсивом
    ws, ci, cw = chunk(t, 3)
    fr_ = F("GFSDidot-Regular.ttf", 104); fi = F("NotoSerifDisplay-Italic.ttf", 104, [100, 500])
    y = 1340; x = 80
    for j, w in enumerate(ws):
        fnt = fi if j == ci else fr_
        col = ink if j <= ci else (190, 180, 165)
        if x + d.textlength(w, font=fnt) > W - 80:
            x = 80; y += 130
        d.text((x, y), w, font=fnt, fill=col); x += d.textlength(w + " ", font=fnt)
    # хук первые 1.5 с — крупная «обложка»
    if t < 1.6:
        a = 1 - ease((t - 1.2) / 0.4)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
        dl.rectangle((80, 560, W - 80, 860), fill=(238, 231, 217, int(235 * a)))
        f1 = F("GFSDidot-Regular.ttf", 120)
        tx = "Μην απαντάς."; dl.text(((W - dl.textlength(tx, font=f1)) / 2, 620), tx, font=f1, fill=ink + (int(255 * a),))
        img = img.convert("RGBA"); img.alpha_composite(lay); img = img.convert("RGB")
    return grain(img, t, 4)

# ---------------- B: CREATOR ----------------
def grade(im):
    a = np.asarray(im, np.float32) / 255
    a = a * np.array([1.03, 1.0, 0.95]) + np.array([0.01, 0.0, 0.02])  # тёплые света, лёгкий холод в тенях
    a = 0.5 + (a - 0.5) * 1.08
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))

def style_b(t):
    i, s, e, k = scene_at(t); p = (t - s) / (e - s)
    # «камера»: на втором кадре плавный наезд на лицо, на остальных — медленный дрейф
    if k == "aic93900":
        z = 1.05 + 0.55 * ease((t - s - 1.2) / 1.6); fx, fy = 0.38, 0.12 + 0.05 * ease((t - s - 1.2) / 1.6)
    else:
        z = 1.05 + 0.08 * p; fx, fy = 0.3 + 0.4 * p, 0.35
    img = grade(cover(pic(k), W, H, z, fx, fy))
    if i > 0 and t - s < 0.35:  # мягкое растворение
        prev = grade(cover(pic(SCENES[i - 1][2]), W, H, 1.13, 0.7, 0.35))
        img = Image.blend(prev, img, ease((t - s) / 0.35))
    img = img.convert("RGBA")
    # бюст — фирменный знак
    b = Image.open(Path(__file__).parent / "assets" / "puritan_statue.png").convert("RGBA")
    bh = int(H * 0.36); b = b.resize((int(bh * b.width / b.height), bh))
    img.alpha_composite(b, ((W - b.width) // 2, H - bh))
    # прогресс сверху
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((60, 70, W - 60, 78), 4, fill=(255, 255, 255, 90))
    d.rounded_rectangle((60, 70, 60 + int((W - 120) * t / DUR), 78), 4, fill=(255, 255, 255, 255))
    # субтитры: группа 2 слова, текущее в плашке, «поп» при появлении
    ws, ci, cw = chunk(t, 2)
    fnt = F("Inter.ttf", 92, [32, 850]); lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    widths = [dl.textlength(w, font=fnt) for w in ws]; gap = 26
    total = sum(widths) + gap * (len(ws) - 1); x = (W - total) / 2; y = int(H * 0.40)
    pop = 0.88 + 0.12 * ease((t - cw["start"]) / 0.12)
    for j, (w, ww) in enumerate(zip(ws, widths)):
        if j == ci:
            pad = 18
            dl.rounded_rectangle((x - pad, y - 8, x + ww + pad, y + 112), 22, fill=(255, 205, 60, 255))
            dl.text((x, y), w, font=fnt, fill=(20, 18, 16, 255))
        else:
            dl.text((x, y), w, font=fnt, fill=(255, 255, 255, 255), stroke_width=6, stroke_fill=(0, 0, 0, 200))
        x += ww + gap
    if pop < 1:
        cx, cy = W / 2, y + 50
        lay = lay.resize((int(W * pop), int(H * pop)), Image.BILINEAR)
        big = Image.new("RGBA", (W, H), (0, 0, 0, 0)); big.alpha_composite(lay, (int(cx - cx * pop), int(cy - cy * pop))); lay = big
    img.alpha_composite(lay)
    # хук сверху первые 2 с
    if t < 2.2:
        a = 1 - ease((t - 1.8) / 0.4); fh = F("Inter.ttf", 64, [32, 900])
        tx = "ΜΗΝ ΑΠΑΝΤΑΣ"; tw = d.textlength(tx, font=fh)
        hl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dh = ImageDraw.Draw(hl)
        dh.rounded_rectangle(((W - tw) / 2 - 30, 150, (W + tw) / 2 + 30, 250), 26, fill=(255, 255, 255, int(240 * a)))
        dh.text(((W - tw) / 2, 160), tx, font=fh, fill=(20, 18, 16, int(255 * a)))
        img.alpha_composite(hl)
    return grain(img.convert("RGB"), t, 6)

# ---------------- C: PARALLAX ----------------
_cut = {}
def cutout(k):
    if k not in _cut:
        c = Image.open(CUTS / f"cut_{k}.png").convert("RGBA")
        from scipy import ndimage
        m = np.asarray(c.split()[3]) > 140
        m = ndimage.binary_opening(m, iterations=4)
        lab, n = ndimage.label(m)
        if n > 1:
            sizes = ndimage.sum(m, lab, range(1, n + 1)); m = lab == (1 + int(np.argmax(sizes)))
        m = ndimage.binary_fill_holes(m)
        a = Image.fromarray(np.uint8(m) * 255).filter(ImageFilter.GaussianBlur(1.5))
        ring = a.filter(ImageFilter.MaxFilter(17))  # белый «стикер»-контур
        st = Image.new("RGBA", c.size, (255, 255, 255, 0)); st.putalpha(ring)
        sh = Image.new("RGBA", c.size, (0, 0, 0, 0)); sh.putalpha(ring.point(lambda v: v * 0.45).filter(ImageFilter.GaussianBlur(14)))
        c.putalpha(a)
        _cut[k] = (sh, st, c)
    return _cut[k]

_blur = {}
def bg_blur(k):
    if k not in _blur:
        b = cover(pic(k), W, H, 1.25).filter(ImageFilter.GaussianBlur(28))
        a = np.asarray(b, np.float32); a = a * 0.75 + 255 * 0.25  # светлее, не темнее
        _blur[k] = Image.fromarray(a.astype(np.uint8))
    return _blur[k]

def style_c(t):
    i, s, e, k = scene_at(t); p = (t - s) / (e - s)
    bg = bg_blur(k); dx = int(-40 * p)  # дальний план
    img = Image.new("RGB", (W, H)); img.paste(bg, (dx, 0)); img.paste(bg.crop((0, 0, -dx + 1, H)), (W + dx, 0)) if dx < 0 else None
    img = img.convert("RGBA")
    # огромное слово ЗА фигурой (слой глубины)
    wi = cur_word(t); w = UP(words[wi]["w"].rstrip(".,"))
    gold = words[wi]["w"] in KEY
    fz = 300
    fnt = F("FiraSansExtraCondensed-Black.ttf", fz)
    d = ImageDraw.Draw(img)
    while d.textlength(w, font=fnt) > W * 0.94 and fz > 120:
        fz -= 10; fnt = F("FiraSansExtraCondensed-Black.ttf", fz)
    q = ease((t - words[wi]["start"]) / 0.18)
    tw = d.textlength(w, font=fnt); y = int(H * 0.17 + 30 * (1 - q))
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    dl.text(((W - tw) / 2, y), w, font=fnt, fill=(255, 196, 64, int(255 * q)) if gold else (255, 255, 255, int(255 * q)),
            stroke_width=8, stroke_fill=(20, 16, 12, int(255 * q)))
    img.alpha_composite(lay)
    # фигура ближе (ближний план движется быстрее)
    sh, st, c = cutout(k)
    sc = (H * 0.62) / c.height if c.width / c.height < 1.2 else (W * 0.96) / c.width
    sc *= 1.0 + 0.06 * p
    size = (int(c.width * sc), int(c.height * sc))
    ox = (W - size[0]) // 2 + int(30 * (0.5 - p)); oy = H - size[1] - int(H * 0.12)
    if i > 0 and t - s < 0.4:  # фигура въезжает снизу
        oy += int(500 * (1 - ease((t - s) / 0.4)))
    for layer, off in ((sh, (14, 22)), (st, (0, 0)), (c, (0, 0))):
        img.alpha_composite(layer.resize(size, Image.BILINEAR), (ox + off[0], oy + off[1]))
    # бюст-логотип маленький в углу
    b = Image.open(BUST).convert("RGBA"); b = b.resize((170, int(170 * b.height / b.width)))
    img.alpha_composite(b, (W - 200, 60))
    # подстрочник: всё предложение мелко внизу
    ws, ci, cw = chunk(t, 4); fs = F("Inter.ttf", 44, [32, 600]); line = " ".join(ws)
    d = ImageDraw.Draw(img)
    d.text(((W - d.textlength(line, font=fs)) / 2, H - 150), line, font=fs, fill=(255, 255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0, 230))
    return grain(img.convert("RGB"), t, 6)

def render(fn, out):
    tmp = str(out) + ".v.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for f in range(int(DUR * FPS)):
        p.stdin.write(fn(f / FPS).tobytes())
    p.stdin.close(); p.wait()
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-t", str(DUR), "-i", str(AUDIO), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(out)], check=True)
    Path(tmp).unlink()
    print("Готово:", out)

if __name__ == "__main__":
    which = sys.argv[6] if len(sys.argv) > 6 else "ABC"
    if len(sys.argv) > 7:  # проверочные кадры
        fn = {"A": style_a, "B": style_b, "C": style_c}[which]
        for tt in sys.argv[7:]:
            fn(float(tt)).save(OUTD / f"st{which}_{float(tt):05.2f}.png")
        sys.exit()
    for s in which:
        render({"A": style_a, "B": style_b, "C": style_c}[s], OUTD / f"style_{s}.mp4")
