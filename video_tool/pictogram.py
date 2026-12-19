#!/usr/bin/env python3
"""Стиль «Неоновая линия» (Pelatic): светящиеся человечки-пиктограммы на пунктирной
линии, неоновые значки появляются на каждое слово. Тёмный фон, золотой акцент.

Сцена описывается списком элементов с временем появления. Рендер кадров в PIL +
мягкое свечение (numpy), потом субтитры через ASS (build.py).
"""
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H, FPS = 1080, 1920, 30
BG = (21, 21, 20)          # #151514 — фон сайта pelatic
WHITE = (245, 243, 238)
GOLD = (205, 184, 146)     # #cdb892 — акцент сайта
DIM = (95, 92, 86)
FLOOR = 1080
LW = 7


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(t):
    return 1 - (1 - t) ** 3


def back_out(t, s=1.9):
    t -= 1
    return 1 + t * t * ((s + 1) * t + s)


def prog(t, t0, d=0.28):
    return clamp((t - t0) / d)


# ---------------------------------------------------------------- примитивы
def figure(dr, x, scale=1.0, col=WHITE, face=1, arm=0.0):
    """Человечек как в пиктограммах: круглая голова, капсула-тело, короткая рука."""
    s = scale
    hr, bw, bh = 21 * s, 30 * s, 96 * s
    top = FLOOR - bh
    dr.rounded_rectangle([x - bw / 2, top, x + bw / 2, FLOOR], radius=bw / 2, fill=col)
    dr.ellipse([x - hr, top - 2 * hr - 8 * s, x + hr, top - 8 * s], fill=col)
    # рука: arm=0 — опущена вперёд, 1 — поднята
    ax0, ay0 = x + face * bw * 0.35, top + 26 * s
    ang = math.radians(60 - 110 * arm)
    ax1, ay1 = ax0 + face * 34 * s * math.sin(ang), ay0 + 34 * s * math.cos(ang)
    dr.line([ax0, ay0, ax1, ay1], fill=col, width=int(10 * s))
    return x, top - 2 * hr - 8 * s  # точка над головой


def dashed(dr, x0, y0, x1, y1, p=1.0, col=WHITE, dash=14, gap=12, w=5):
    L = math.hypot(x1 - x0, y1 - y0) * p
    if L <= 0:
        return
    ux, uy = (x1 - x0) / math.hypot(x1 - x0, y1 - y0), (y1 - y0) / math.hypot(x1 - x0, y1 - y0)
    d = 0.0
    while d < L:
        e = min(d + dash, L)
        dr.line([x0 + ux * d, y0 + uy * d, x0 + ux * e, y0 + uy * e], fill=col, width=w)
        d += dash + gap


def floor_line(dr, p=1.0):
    dashed(dr, 0, FLOOR + 4, W * p, FLOOR + 4, 1.0, WHITE, 18, 10, 4)


def icon(dr, kind, cx, cy, sc=1.0, col=WHITE):
    """Значки в квадрате ~110 px. sc — масштаб (для «выпрыгивания»)."""
    if sc <= 0.01:
        return
    r = 48 * sc
    w = max(2, int(LW * sc))
    box = [cx - r, cy - r, cx + r, cy + r]
    if kind == "bubble":
        dr.rounded_rectangle([cx - r, cy - r * 0.75, cx + r, cy + r * 0.55], radius=14 * sc, outline=col, width=w)
        dr.polygon([(cx - r * 0.35, cy + r * 0.5), (cx - r * 0.55, cy + r * 0.95), (cx - r * 0.05, cy + r * 0.52)], fill=col)
        for k, ln in enumerate((0.55, 0.4)):
            yy = cy - r * 0.32 + k * r * 0.42
            dr.line([cx - r * ln, yy, cx + r * ln, yy], fill=col, width=w)
    elif kind == "heart":
        pts = [(cx + r * 0.9 * 16 * math.sin(a) ** 3 / 16,
                cy - r * 0.9 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)) / 16)
               for a in np.linspace(0, 2 * math.pi, 60)]
        dr.line(pts + [pts[0]], fill=col, width=w, joint="curve")
    elif kind in ("x", "check", "share", "search", "phone", "hourglass", "cart", "calendar",
                  "gear", "euro", "store", "pin", "seven", "browser", "bolt", "people"):
        if kind not in ("search", "browser", "store"):
            dr.ellipse(box, outline=col, width=w)
        q = r * 0.42
        if kind == "x":
            dr.line([cx - q, cy - q, cx + q, cy + q], fill=col, width=w)
            dr.line([cx - q, cy + q, cx + q, cy - q], fill=col, width=w)
        elif kind == "check":
            dr.line([cx - q, cy, cx - q * 0.2, cy + q * 0.8, cx + q, cy - q * 0.7], fill=col, width=w, joint="curve")
        elif kind == "share":
            pts = [(cx + q, cy - q * 0.9), (cx - q, cy), (cx + q, cy + q * 0.9)]
            dr.line([pts[0], pts[1], pts[2]], fill=col, width=max(2, w - 2))
            for px, py in pts:
                dr.ellipse([px - 9 * sc, py - 9 * sc, px + 9 * sc, py + 9 * sc], fill=col)
        elif kind == "search":
            rr = r * 0.62
            dr.ellipse([cx - rr - 8 * sc, cy - rr - 8 * sc, cx + rr - 8 * sc, cy + rr - 8 * sc], outline=col, width=w)
            dr.line([cx + rr * 0.55, cy + rr * 0.55, cx + r, cy + r], fill=col, width=w + 3)
        elif kind == "phone":
            dr.rounded_rectangle([cx - q * 0.75, cy - q * 1.25, cx + q * 0.75, cy + q * 1.25], radius=8 * sc, outline=col, width=max(2, w - 2))
            dr.line([cx - q * 0.25, cy + q * 0.9, cx + q * 0.25, cy + q * 0.9], fill=col, width=max(2, w - 3))
        elif kind == "hourglass":
            dr.line([cx - q, cy - q, cx + q, cy - q, cx - q, cy + q, cx + q, cy + q, cx - q, cy - q], fill=col, width=max(2, w - 2), joint="curve")
        elif kind == "cart":
            dr.line([cx - q * 1.2, cy - q, cx - q * 0.8, cy - q, cx - q * 0.4, cy + q * 0.4, cx + q, cy + q * 0.4, cx + q * 1.15, cy - q * 0.5, cx - q * 0.65, cy - q * 0.5], fill=col, width=max(2, w - 2), joint="curve")
            for px in (cx - q * 0.25, cx + q * 0.8):
                dr.ellipse([px - 7 * sc, cy + q * 0.75, px + 7 * sc, cy + q * 0.75 + 14 * sc], fill=col)
        elif kind == "calendar":
            dr.rounded_rectangle([cx - q * 1.1, cy - q * 0.8, cx + q * 1.1, cy + q * 1.05], radius=6 * sc, outline=col, width=max(2, w - 2))
            dr.line([cx - q * 1.1, cy - q * 0.3, cx + q * 1.1, cy - q * 0.3], fill=col, width=max(2, w - 2))
            for i in range(3):
                for j in range(2):
                    px, py = cx - q * 0.6 + i * q * 0.6, cy + q * 0.1 + j * q * 0.5
                    dr.ellipse([px - 5 * sc, py - 5 * sc, px + 5 * sc, py + 5 * sc], fill=col)
        elif kind == "gear":
            for k in range(8):
                a = k * math.pi / 4
                dr.line([cx + q * 0.7 * math.cos(a), cy + q * 0.7 * math.sin(a),
                         cx + q * 1.15 * math.cos(a), cy + q * 1.15 * math.sin(a)], fill=col, width=w + 2)
            dr.ellipse([cx - q * 0.8, cy - q * 0.8, cx + q * 0.8, cy + q * 0.8], outline=col, width=max(2, w - 2))
            dr.ellipse([cx - q * 0.3, cy - q * 0.3, cx + q * 0.3, cy + q * 0.3], fill=col)
        elif kind == "euro":
            dr.arc([cx - q, cy - q, cx + q, cy + q], 45, 315, fill=col, width=max(2, w - 1))
            for yy in (-0.2, 0.2):
                dr.line([cx - q * 1.2, cy + q * yy, cx + q * 0.2, cy + q * yy], fill=col, width=max(2, w - 3))
        elif kind == "store":
            dr.rectangle([cx - r * 0.85, cy - r * 0.2, cx + r * 0.85, cy + r * 0.85], outline=col, width=w)
            dr.polygon([(cx - r, cy - r * 0.2), (cx - r * 0.75, cy - r * 0.8), (cx + r * 0.75, cy - r * 0.8), (cx + r, cy - r * 0.2)], outline=col, width=w)
            dr.rectangle([cx - r * 0.25, cy + r * 0.25, cx + r * 0.25, cy + r * 0.85], outline=col, width=max(2, w - 2))
        elif kind == "pin":
            dr.ellipse([cx - q * 0.5, cy - q * 0.8, cx + q * 0.5, cy + q * 0.2], outline=col, width=max(2, w - 2))
            dr.line([cx - q * 0.75, cy - q * 0.1, cx, cy + q * 1.1, cx + q * 0.75, cy - q * 0.1], fill=col, width=max(2, w - 2))
        elif kind == "browser":
            dr.rounded_rectangle([cx - r * 1.3, cy - r, cx + r * 1.3, cy + r], radius=12 * sc, outline=col, width=w)
            dr.line([cx - r * 1.3, cy - r * 0.55, cx + r * 1.3, cy - r * 0.55], fill=col, width=w)
            for k in range(3):
                px = cx - r * 1.1 + k * 22 * sc
                dr.ellipse([px - 5 * sc, cy - r * 0.8 - 5 * sc, px + 5 * sc, cy - r * 0.8 + 5 * sc], fill=col)
        elif kind == "bolt":
            dr.polygon([(cx + q * 0.2, cy - q * 1.1), (cx - q * 0.6, cy + q * 0.15), (cx, cy + q * 0.15),
                        (cx - q * 0.2, cy + q * 1.1), (cx + q * 0.6, cy - q * 0.15), (cx, cy - q * 0.15)], fill=col)


def ring(dr, x, y, p, col=WHITE, r0=40, r1=150):
    """Расходящееся кольцо-импульс (как в референсе)."""
    if p <= 0 or p >= 1:
        return
    r = r0 + (r1 - r0) * ease_out(p)
    a = int(255 * (1 - p))
    c = tuple(int(v * a / 255 + b * (255 - a) / 255) for v, b in zip(col, BG))
    dr.ellipse([x - r, y - r, x + r, y + r], outline=c, width=5)


# ---------------------------------------------------------------- рендер
def render(draw_fn, total, out, glow=14):
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                             "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(out)],
                            stdin=subprocess.PIPE)
    bg = np.array(BG, np.float32)
    for n in range(int(round(total * FPS))):
        t = n / FPS
        layer = Image.new("RGB", (W, H), (0, 0, 0))
        draw_fn(ImageDraw.Draw(layer), t)
        a = np.asarray(layer, np.float32)
        small = layer.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(glow / 4))
        g = np.asarray(small.resize((W, H), Image.BILINEAR), np.float32)
        img = bg + a + g * 1.25
        proc.stdin.write(np.clip(img, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ошибка рендера")


def burn_subs(video, words_json, out, audio=None, font="Rounded Mplus 1c Black", size=92, text_y=0.70,
              endcard=None, endcard_at=None):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import json
    import build
    words = json.loads(Path(words_json).read_text(encoding="utf-8"))
    ass = Path(out).with_suffix(".ass")  # временный файл субтитров
    build.build_ass(words, ass, font, size, int(H * text_y), False, W // 2, "tiktok")
    total = build.duration(video)
    if endcard:
        ec = ("{\\an5\\pos(%d,%d)\\fs%d\\bord8\\shad3\\1c&H92B8CD&\\fscx40\\fscy40\\alpha&HFF&"
              "\\t(0,220,\\fscx112\\fscy112\\alpha&H00&)\\t(220,360,\\fscx100\\fscy100)}%s") % (
            W // 2, int(H * 0.30), int(size * 1.7), build.ass_escape(endcard))
        with ass.open("a", encoding="utf-8") as f:
            f.write(f"Dialogue: 2,{build.ass_time(endcard_at)},{build.ass_time(total)},Cap,,0,0,0,,{ec}\n")
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(video)]
    if audio:
        cmd += ["-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-vf", f"ass={ass}:fontsdir={Path(__file__).resolve().parent / 'fonts'}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
            "-t", f"{total:.3f}", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
