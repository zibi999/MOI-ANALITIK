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
ap.add_argument("--title", default=""); ap.add_argument("--gold", default=""); ap.add_argument("--seg", type=float, default=1.5)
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
    im = bg_src(k); sc = 1.0 + 0.06 * p
    sc *= z
    w, h = int(W / sc * 1.0), int(H / sc * 1.0)
    # панорама: чётные — вправо, нечётные — влево
    fx = (0.25 + 0.5 * p) if idx % 2 == 0 else (0.75 - 0.5 * p)
    x = int((im.width - w) * fx); y = int((im.height - h) * 0.45)
    return im.crop((x, y, x + w, y + h)).resize((W, H), Image.BILINEAR)

def background(t):
    n = int(t // A.seg); s = n * A.seg; p = (t - s) / A.seg
    k = KEYS[n % len(KEYS)]
    cur = bg_frame(k, p, 1.0 + 0.08 * (1 - ease((t - s) / 0.3)), n)
    if n > 0 and t - s < 0.22:
        prev = bg_frame(KEYS[(n - 1) % len(KEYS)], 1.0 + (t - s) / A.seg, 1.0, n - 1)
        cur = Image.blend(prev, cur, ease((t - s) / 0.22))
    return cur

# ---------- бюст ----------
bust = Image.open(A.bust).convert("RGBA")
BH = int(H * 0.60); bust = bust.resize((int(bust.width * BH / bust.height), BH), Image.LANCZOS)
if bust.width > W * 0.98:
    bw = int(W * 0.98); bust = bust.resize((bw, int(bust.height * bw / bust.width)), Image.LANCZOS)
if NOIR:
    r, g, b, al = bust.split(); gr = Image.merge("RGB", (r, g, b)).convert("L"); bust = Image.merge("RGBA", (gr, gr, gr, al))
al = bust.split()[3]
edge = Image.fromarray(np.clip(np.asarray(al.filter(ImageFilter.MaxFilter(9)), np.int16) - np.asarray(al.filter(ImageFilter.MinFilter(9)), np.int16), 0, 255).astype(np.uint8))
RIMC = (255, 236, 200) if NOIR else (255, 205, 120)
rim = Image.new("RGBA", bust.size, RIMC + (0,)); rim.putalpha(edge.filter(ImageFilter.GaussianBlur(6)).point(lambda v: int(v * 0.55)))
shadow = Image.new("RGBA", bust.size, (0, 0, 0, 0)); shadow.putalpha(al.filter(ImageFilter.GaussianBlur(30)).point(lambda v: int(v * 0.65)))

def place_bust(img, t):
    sc = 1.0 + 0.035 * ease(t / max(DUR, 1))  # медленное «дыхание»-наезд, без тряски
    size = (int(bust.width * sc), int(bust.height * sc))
    rise = 1 - ease(t / 3.0)  # статуя медленно поднимается снизу за 3 с
    x = (W - size[0]) // 2; y = H - size[1] + int(size[1] * 0.75 * rise)
    for lay, off in ((shadow, (0, 30)), (rim, (0, 0)), (bust, (0, 0))):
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

def caption(img, t):
    gi = None
    for i, g in enumerate(G):
        if g[0]["start"] <= t:
            gi = i
    if gi is None: return
    g = G[gi]
    if gi + 1 < len(G) and t >= G[gi + 1][0]["start"]: return
    if t > g[-1]["end"] + 0.6: return
    q = ease((t - g[0]["start"]) / 0.14)
    fnt = F("Inter.ttf", 96, [32, 900])
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    words = [UP(x["w"]) for x in g]
    line = " ".join(words)
    while d.textlength(line, font=fnt) > W * 0.9 and fnt.size > 60:
        fnt = F("Inter.ttf", fnt.size - 6, [32, 900])
    x = (W - d.textlength(line, font=fnt)) / 2; y = int(H * 0.705)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
    for wd, src in zip(words, g):
        col = GOLDC if strip(src["w"]) in GOLD else (255, 255, 255)
        d.text((x, y), wd, font=fnt, fill=col + (255,), stroke_width=3, stroke_fill=(20, 16, 12, 255))
        ds.text((x, y + 6), wd, font=fnt, fill=(0, 0, 0, 230))
        x += d.textlength(wd + " ", font=fnt)
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    comp = Image.alpha_composite(sh, lay)
    if q < 1:  # появление: из размытия и чуть крупнее
        sc = 1.12 - 0.12 * q
        comp = comp.filter(ImageFilter.GaussianBlur(6 * (1 - q)))
        cw, chh = int(W * sc), int(H * sc); cx, cy = W / 2, y + 50
        big = comp.resize((cw, chh), Image.BILINEAR)
        comp = Image.new("RGBA", (W, H), (0, 0, 0, 0)); comp.alpha_composite(big, (int(cx - cx * sc), int(cy - cy * sc)))
        comp.putalpha(comp.split()[3].point(lambda v: int(v * q)))
    img.alpha_composite(comp)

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
                      "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
for f in range(int(round(DUR * FPS))):
    p.stdin.write(frame(f / FPS).tobytes())
p.stdin.close(); p.wait()
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-i", A.audio, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac",
                "-b:a", "192k", "-t", f"{DUR:.3f}", A.out], check=True)
Path(tmp).unlink(); print("Готово:", A.out)
