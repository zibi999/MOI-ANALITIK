#!/usr/bin/env python3
"""Сюрреалистические статуи из обычной вырезки (без ИИ-генерации).
sky      — «небо внутри» (Магритт): внутри силуэта статуи плывут облака/картина, мрамор по краям.
shatter  — верх статуи распадается на мраморные осколки, которые медленно улетают вверх.
kintsugi — золотые светящиеся трещины (кинцуги) по мрамору + статуя парит, под ней летают камни.
Функция make(kind, statue_rgba, t, sky_img) -> RGBA того же размера (+поля сверху для осколков)."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

def _lum(im):
    return np.asarray(im.convert("L"), np.float32) / 255

_sky = {}
def sky_inside(st, t, sky, speed=18):
    """внутри силуэта — облака, которые медленно плывут (speed px/с)"""
    a = st.split()[3]
    w, h = st.size
    key = (id(st), id(sky))
    if key not in _sky:
        sk = sky.crop((0, 0, sky.width, int(sky.height * 0.45)))  # только облака
        s = max(w * 2.2 / sk.width, h * 1.0 / sk.height)
        from PIL import ImageOps, ImageEnhance
        sk = sk.resize((int(sk.width * s), int(sk.height * s)), Image.LANCZOS).convert("RGB")
        sk = ImageEnhance.Color(ImageOps.autocontrast(sk, cutoff=1)).enhance(1.25)
        L = _lum(st)[..., None]
        inner = np.asarray(a.filter(ImageFilter.MinFilter(11)).filter(ImageFilter.GaussianBlur(6)), np.float32)[..., None] / 255
        marble = np.asarray(st.convert("RGB"), np.float32) / 255
        _sky[key] = (np.asarray(sk, np.float32) / 255, L, inner, marble)
    sk, L, inner, marble = _sky[key]
    ox = int(min(sk.shape[1] - w - 1, (sk.shape[1] - w) * 0.25 + speed * t))
    skn = sk[:h, ox:ox + w]
    mix = np.clip(skn * (0.55 + 0.65 * L), 0, 1)
    out = marble * (1 - inner) + mix * inner
    rgb = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))
    rgb.putalpha(a)
    return rgb

def _cells(w, h, n, seed):
    r = np.random.default_rng(seed)
    pts = np.c_[r.uniform(0, w, n), r.uniform(0, h, n)]
    yy, xx = np.mgrid[0:h // 4, 0:w // 4] * 4
    d = (xx[..., None] - pts[:, 0]) ** 2 + (yy[..., None] - pts[:, 1]) ** 2
    lab = np.argmin(d, -1)
    return np.asarray(Image.fromarray(lab.astype(np.uint8)).resize((w, h), Image.NEAREST)), pts

_cache = {}
def shatter(st, t, cut=0.45, n=140, pad=500):
    """осколки с центром выше `cut` высоты улетают вверх; остальное стоит; t — секунды"""
    w, h = st.size
    key = (id(st), n)
    arr = np.asarray(st)
    if key not in _cache:
        lab, pts = _cells(w, h, n, 7)
        r = np.random.default_rng(11)
        fly = pts[:, 1] < h * cut
        vel = np.c_[r.uniform(-30, 30, n), r.uniform(-110, -40, n)]
        rot = r.uniform(-15, 15, n)
        delay = (pts[:, 1] / (h * cut)) * 2.5 + r.uniform(0, 0.6, n)  # сверху начинают раньше
        stay = arr.copy(); stay[..., 3] = (arr[..., 3] * ~np.isin(lab, np.nonzero(fly)[0])).astype(np.uint8)
        pieces = []
        for i in np.nonzero(fly)[0]:
            m = lab == i; ys, xs = np.nonzero(m & (arr[..., 3] > 10))
            if len(xs) < 30: continue
            x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
            pc = arr[y0:y1, x0:x1].copy(); pc[..., 3] = (pc[..., 3] * m[y0:y1, x0:x1]).astype(np.uint8)
            pieces.append((i, x0, y0, Image.fromarray(pc)))
        _cache[key] = (Image.fromarray(stay), pieces, vel, rot, delay)
    stay, pieces, vel, rot, delay = _cache[key]
    out = Image.new("RGBA", (w, h + pad), (0, 0, 0, 0))
    out.alpha_composite(stay, (0, pad))
    for i, x0, y0, pim in pieces:
        tt = max(0.0, t - delay[i])
        dx, dy = vel[i] * tt; dy -= 8 * tt * tt
        if tt > 0:
            pim = pim.rotate(rot[i] * tt, resample=Image.BICUBIC, expand=True)
        out.alpha_composite(pim, (int(x0 + dx), int(y0 + dy + pad)))
    return out

def kintsugi(st, t, seed=3):
    w, h = st.size
    key = ("k", id(st))
    if key not in _cache:
        a = np.asarray(st.split()[3]) > 128
        r = np.random.default_rng(seed)
        lines = Image.new("L", (w, h), 0); d = ImageDraw.Draw(lines)
        ys, xs = np.nonzero(a)
        for _ in range(34):
            i = r.integers(len(xs)); x, y = float(xs[i]), float(ys[i])
            ang = r.uniform(0, 2 * np.pi); pts = [(x, y)]
            for _ in range(r.integers(8, 22)):
                ang += r.normal(0, 0.7); x += 9 * np.cos(ang); y += 9 * np.sin(ang)
                if not (0 <= int(x) < w and 0 <= int(y) < h and a[int(y), int(x)]): break
                pts.append((x, y))
                if r.random() < 0.06:  # ответвление
                    bx, by, ba = x, y, ang + r.choice([-1, 1]) * r.uniform(0.6, 1.2)
                    bp = [(bx, by)]
                    for _ in range(r.integers(5, 15)):
                        ba += r.normal(0, 0.4); bx += 10 * np.cos(ba); by += 10 * np.sin(ba); bp.append((bx, by))
                    d.line(bp, fill=220, width=4)
            if len(pts) > 2: d.line(pts, fill=255, width=5, joint="curve")
        lines = Image.fromarray((np.asarray(lines) * a).astype(np.uint8))
        _cache[key] = lines
    lines = _cache[key]
    pulse = 0.75 + 0.25 * np.sin(t * 2.0)
    glow = np.asarray(lines.filter(ImageFilter.GaussianBlur(16)), np.float32) / 255 * 2.2 * pulse
    core = np.asarray(lines, np.float32) / 255
    rgb = np.asarray(st.convert("RGB"), np.float32)
    gold = np.array([255, 196, 90], np.float32)
    rgb = rgb * (1 - core[..., None]) + gold * core[..., None]
    rgb = 255 - (255 - rgb) * (1 - np.clip(glow, 0, 1)[..., None] * np.array([1.0, 0.8, 0.45]))
    out = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)); out.putalpha(st.split()[3])
    return out
