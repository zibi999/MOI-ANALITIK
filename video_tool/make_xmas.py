#!/usr/bin/env python3
"""Рождественский ролик БЕЗ ЗВУКА, 47 с, 1080x1920 — по таймингу референса пользователя
(музыку пользователь ставит сам в TikTok, тот же звук, что в референсе).
0–6.5 с: обратный отсчёт лет по картинам исторических событий (от новых к древним) ->
6.5 с: Рождество -> слова (греческий перевод гимна референса) по слову, в те же моменты.
Только картины AIC (public domain). Склейки жёсткие, как в референсе; чёрные карточки — часть стиля референса."""
import subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS, TOTAL = 1080, 1920, 30, 47.0
POOL = Path(sys.argv[1]); OUT = sys.argv[2]
SERIF_I = "/usr/share/fonts/truetype/freefont/FreeSerifItalic.ttf"
SERIF = "/usr/share/fonts/truetype/freefont/FreeSerif.ttf"

# обратный отсчёт: (картина, год на экране) — от новых к древним
COUNT = [("aic71573", 2026), ("aic71573", 1915), ("aic111726", 1895), ("aic39496", 1888), ("aic20684", 1877),
         ("aic111736", 1870), ("aic80460", 1790), ("aic110872", 1550), ("aic16312", 1500),
         ("aic15468", 1434), ("aic16241", 1275), ("aic13208", 1099), ("aic111608", 628),
         ("aic58135", 130)]
CD_END = 6.5

# (start, end, картина|None, [(время, слово)], размер шрифта)
# слово, начинающееся с "\n", — с новой строки; "|" — очистить предыдущие слова
SEG = [
    (6.5, 8.5, "aic16205", [(7.0, "~4 π.Χ."), (7.5, "|Η Γέννηση"), (7.75, "του Χριστού")], 96),
    (8.5, 10.5, None, [(8.5, "Δόξα"), (9.0, "στον"), (9.25, "Θεό"), (9.5, "|λαοί,"), (10.0, "υμνήστε")], 92),
    (10.5, 11.25, "aic80530", [(10.5, "Χριστός"), (11.0, "γεννήθηκε")], 92),
    (11.25, 12.75, "aic111456", [(11.25, "Δόξα"), (11.75, "στον"), (12.0, "Θεό"), (12.25, "Πατέρα")], 92),
    (12.75, 14.75, "aic111441", [(13.75, "ψάλλουν"), (14.25, "ύμνους")], 92),
    (14.75, 17.25, None, [(14.75, "Δόξα"), (15.25, "στον"), (15.75, "Ιησού,"), (16.0, "\nέρχεται"), (16.25, "ο Σωτήρας")], 92),
    (17.25, 22.0, "aic109220", [], 92),
    (22.0, 22.5, "aic16212", [(22.0, "καλέ μου"), (22.25, "Ιησού")], 92),
]
# быстрая нарезка 22.5–26.25 по 0.25 с, как в референсе
FAST = ["aic184371", "aic21937", "aic100345", "aic15496", "aic16134", "aic16327", "aic16257", "aic16275",
        "aic37743", "aic16333", "aic16205", "aic111441", "aic80530", "aic111456", "aic16212"]
for i, k in enumerate(FAST):
    SEG.append((22.5 + i * 0.25, 22.75 + i * 0.25, k, [], 92))
SEG += [
    (26.25, 27.5, "aic111456", [], 92),
    (27.5, 28.75, "aic80530", [], 92),
    (28.75, 29.75, "aic16327", [], 92),
    (29.75, 31.0, "aic16134", [], 92),
    (31.0, 33.0, None, [(31.25, "ας"), (31.6, "ψάλλουμε"), (32.0, "μαζί"), (32.25, "\nστον"), (32.5, "Ιησού"), (32.75, "μας")], 92),
    (33.0, 35.0, None, [(33.25, "δρόμος"), (33.75, "αγάπης"), (34.25, "\nκαι"), (34.75, "φωτός")], 92),
    (35.0, 38.0, "aic184371", [], 92),
    (38.0, 41.0, "aic100345", [], 92),
    (41.0, 44.0, None, [(41.25, "Καλά"), (41.75, "Χριστούγεννα")], 100),
    (44.0, 47.0, "aic16212", [(43.0, "Καλά Χριστούγεννα")], 100),
]

def find(key):
    return next(POOL.glob(key + "__*"))

_cache = {}
def base(key):
    if key not in _cache:
        im = Image.open(find(key)).convert("RGB")
        s = max(W / im.width, H / im.height) * 1.12
        _cache[key] = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    return _cache[key]

def frame_of(key, p):
    """p 0..1: медленный наезд; у широких картин — панорама."""
    b = base(key)
    z = 1.0 + 0.07 * p
    sc = min(b.width / W, b.height / H) / z
    cw, ch = int(W * sc), int(H * sc)
    if b.width - cw > b.height - ch:
        x = int((b.width - cw) * (0.25 + 0.5 * p)); y = (b.height - ch) // 2
    else:
        x = (b.width - cw) // 2; y = int((b.height - ch) * (0.3 + 0.2 * p))
    return b.crop((x, y, x + cw, y + ch)).resize((W, H), Image.BILINEAR)

_fonts = {}
def font(path, size):
    if (path, size) not in _fonts:
        _fonts[(path, size)] = ImageFont.truetype(path, size)
    return _fonts[(path, size)]

def draw_lines(img, lines, fnt, y_center):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
    lh = fnt.size * 1.25; y0 = H * y_center - lh * len(lines) / 2
    for i, words in enumerate(lines):
        full = " ".join(w for w, _ in words); x = (W - d.textlength(full, font=fnt)) / 2; y = y0 + i * lh
        for w, a in words:  # по слову, чтобы новое слово проявлялось
            d.text((x, y), w, font=fnt, fill=(255, 255, 255, int(255 * a)))
            ds.text((x + 3, y + 4), w, font=fnt, fill=(0, 0, 0, int(140 * a)))
            x += d.textlength(w + " ", font=fnt)
    sh = sh.filter(ImageFilter.GaussianBlur(6))
    img = img.convert("RGBA"); img.alpha_composite(sh); img.alpha_composite(lay)
    return img.convert("RGB")

def layout(vis, fnt, maxw=W * 0.86):
    d = ImageDraw.Draw(Image.new("RGB", (1, 1))); lines = [[]]
    for w, a in vis:
        if w.startswith("\n"):
            lines.append([]); w = w[1:]
        test = " ".join(x for x, _ in lines[-1] + [(w, a)])
        if lines[-1] and d.textlength(test, font=fnt) > maxw:
            lines.append([])
        lines[-1].append((w, a))
    return [l for l in lines if l]

def render(t):
    if t < CD_END:
        n = len(COUNT); dt = CD_END / n; i = min(int(t / dt), n - 1)
        img = frame_of(COUNT[i][0], (t - i * dt) / dt)
        # число «катится» к году этой картины за первые 0.15 с кадра
        prev = 2026 if i == 0 else COUNT[i - 1][1]; q = min(1, (t - i * dt) / 0.15)
        year = int(round(prev + (COUNT[i][1] - prev) * q))
        return draw_lines(img, [[(str(year), 1.0)]], font(SERIF, 230), 0.42)
    seg = next(s for s in SEG if s[0] <= t < s[1])
    s, e, key, words, fs = seg
    p = (t - s) / (e - s)
    if key is None:
        img = Image.new("RGB", (W, H), (0, 0, 0))
    else:
        img = frame_of(key, p)
        k = 1.0 + 0.04 * (0.5 + 0.5 * np.sin(t * 2.1))  # тёплое «дыхание» — только осветление
        img = Image.fromarray(np.clip(np.asarray(img, np.float32) * k, 0, 255).astype(np.uint8))
    vis = []
    for tw, w in words:
        if t >= tw:
            if w.startswith("|"):
                vis = []; w = w[1:]
            vis.append((w, min(1.0, (t - tw) / 0.25)))
    if vis:
        fnt = font(SERIF_I, fs)
        img = draw_lines(img, layout(vis, fnt), fnt, 0.42)
    return img

proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                         "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                         "-pix_fmt", "yuv420p", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
for f in range(int(TOTAL * FPS)):
    proc.stdin.write(render(f / FPS).tobytes())
proc.stdin.close(); proc.wait()
print("Готово:", OUT)
