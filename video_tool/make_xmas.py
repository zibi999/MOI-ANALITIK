#!/usr/bin/env python3
"""Рождественский ролик без звука (по мотивам референса пользователя):
быстрый обратный отсчёт лет по искусству разных веков -> Рождество ->
слова кондака «Χριστός γεννάται, δοξάσατε...» появляются по слову.
Только картины AIC (public domain). Без затемнений-фейдов: чёрные карточки — жёсткие склейки."""
import subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS, TOTAL = 1080, 1920, 30, 47.0
POOL = Path(sys.argv[1]); OUT = sys.argv[2]
SERIF_I = "/usr/share/fonts/truetype/freefont/FreeSerifItalic.ttf"
SERIF = "/usr/share/fonts/truetype/freefont/FreeSerif.ttf"

# обратный отсчёт: (файл, год картины)
COUNT = [("aic71573", 1915), ("aic80499", 1898), ("aic20684", 1877), ("aic110872", 1550),
         ("aic25740", 1490), ("aic129756", 1435), ("aic15468", 1434), ("aic25770", 1370),
         ("aic16241", 1275), ("aic58135", 130)]
CD_END = 7.0
# сегменты: (start, end, файл|None=чёрная карточка, [(t, слово)], строка-предисловие)
SEG = [
    (7.0, 10.5, "aic16205", [(7.2, "~4 π.Χ."), (8.2, "\nΗ Γέννηση του Χριστού")]),
    (10.5, 13.0, None, [(10.7, "Χριστός"), (11.6, "γεννάται,")]),
    (13.0, 16.5, "aic16212", [(12.0, "Χριστός γεννάται,"), (13.3, "δοξάσατε")]),
    (16.5, 19.0, None, [(16.7, "Χριστός"), (17.4, "εξ"), (17.9, "ουρανών,")]),
    (19.0, 22.5, "aic111441", [(18.0, "Χριστός εξ ουρανών,"), (19.3, "απαντήσατε")]),
    (22.5, 25.0, None, [(22.7, "Χριστός"), (23.4, "επί"), (23.9, "γης,")]),
    (25.0, 28.5, "aic184371", [(24.0, "Χριστός επί γης,"), (25.3, "υψώθητε")]),
    (28.5, 31.5, "aic80530", []),
    (31.5, 34.5, "aic21937", []),
    (34.5, 37.5, "aic111456", []),
    (37.5, 40.5, "aic100345", []),
    (40.5, 43.5, None, [(40.7, "Καλά"), (41.4, "Χριστούγεννα")]),
    (43.5, 47.0, "aic16134", [(42.5, "Καλά Χριστούγεννα")]),
]
XF = 0.5  # мягкий переход между соседними картинами (не через чёрное)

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
    """p 0..1 — прогресс сегмента: медленный наезд, у широких картин — панорама."""
    b = base(key)
    z = 1.0 + 0.07 * p
    # размер окна в координатах base
    sc = (b.height / H) / z if b.width / b.height > W / H else (b.width / W) / z
    cw, ch = int(W * sc), int(H * sc)
    if b.width - cw > b.height - ch:  # широкая — панорама слева направо
        x = int((b.width - cw) * (0.2 + 0.6 * p)); y = (b.height - ch) // 2
    else:
        x = (b.width - cw) // 2; y = int((b.height - ch) * (0.35 + 0.15 * p))
    return b.crop((x, y, x + cw, y + ch)).resize((W, H), Image.BILINEAR)

f_word = ImageFont.truetype(SERIF_I, 92)
f_num = ImageFont.truetype(SERIF, 250)
f_sub = ImageFont.truetype(SERIF_I, 80)

def draw_text(img, lines, font, alpha_last=1.0, y_center=0.5):
    """lines: список строк; последняя строка может проявляться (alpha_last)."""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
    lh = font.size * 1.25; y0 = H * y_center - lh * len(lines) / 2
    for i, (txt, a) in enumerate(lines):
        tw = d.textlength(txt, font=font); x = (W - tw) / 2; y = y0 + i * lh
        d.text((x, y), txt, font=font, fill=(255, 255, 255, int(255 * a)))
        ds.text((x + 3, y + 4), txt, font=font, fill=(0, 0, 0, int(150 * a)))
    sh = sh.filter(ImageFilter.GaussianBlur(6))
    img = img.convert("RGBA"); img.alpha_composite(sh); img.alpha_composite(lay)
    return img.convert("RGB")

def wrap(words, font, maxw=W * 0.86):
    d = ImageDraw.Draw(Image.new("RGB", (1, 1))); lines = [[]]
    for w, a in words:
        if w.startswith("\n"):
            lines.append([]); w = w[1:]
        test = " ".join(x for x, _ in lines[-1] + [(w, a)])
        if lines[-1] and d.textlength(test, font=font) > maxw:
            lines.append([])
        lines[-1].append((w, a))
    out = []
    for ln in lines:
        txt = " ".join(x for x, _ in ln); a = min(a for _, a in ln) if ln else 1
        out.append((txt, a))
    return out

def year_at(t):
    ks = [(i * CD_END / len(COUNT), y) for i, (_, y) in enumerate(COUNT)]
    if t < ks[0][0] + 0.15:
        return 2025 + (ks[0][1] - 2025) * (t / 0.15)
    for (t0, y0), (t1, y1) in zip(ks, ks[1:] + [(CD_END, 0)]):
        if t0 <= t < t1:
            return y0 + (y1 - y0) * min(1, (t - t0) / 0.35)
    return 0

def render(t):
    if t < CD_END:
        i = int(t / (CD_END / len(COUNT)))
        key = COUNT[i][0]; p = (t - i * CD_END / len(COUNT)) / (CD_END / len(COUNT))
        img = frame_of(key, p)
        return draw_text(img, [(f"{int(round(year_at(t)))}", 1.0)], f_num, y_center=0.42)
    for si, (s, e, key, words) in enumerate(SEG):
        if s <= t < e:
            break
    p = (t - s) / (e - s)
    if key is None:
        img = Image.new("RGB", (W, H), (0, 0, 0))
    else:
        img = frame_of(key, p)
        # мягкий переход в следующую картину
        if si + 1 < len(SEG) and SEG[si + 1][2] and e - t < XF:
            n = SEG[si + 1]; q = 1 - (e - t) / XF
            img = Image.blend(img, frame_of(n[2], 0.0), q)
        # тёплое «дыхание» света — только осветление
        k = 1.0 + 0.04 * (0.5 + 0.5 * np.sin(t * 2.1))
        img = Image.fromarray(np.clip(np.asarray(img, np.float32) * k, 0, 255).astype(np.uint8))
    vis = [(w, min(1.0, (t - tw) / 0.3)) for tw, w in words if t >= tw]
    if vis:
        font = f_word
        if key == "aic16205":
            font = f_sub
        img = draw_text(img, wrap(vis, font), font, y_center=0.40)
    return img

proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                         "-pix_fmt", "yuv420p", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
for f in range(int(TOTAL * FPS)):
    proc.stdin.write(render(f / FPS).tobytes())
proc.stdin.close(); proc.wait()
print("Готово:", OUT)
