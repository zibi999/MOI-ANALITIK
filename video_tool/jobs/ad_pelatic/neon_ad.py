#!/usr/bin/env python3
"""Реклама pelatic.gr в стиле «Неоновая линия». Тайминги = words.json.
python3 neon_ad.py [до_секунды] out.mp4"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import pictogram as pg
from pictogram import (W, FLOOR, figure, dashed, floor_line, icon, ring,
                       prog, back_out, ease_out, clamp, render, burn_subs)

THEME = "vase"
pg.set_theme(THEME)
WHITE, GOLD, DIM = pg.WHITE, pg.GOLD, pg.DIM

TOTAL = 25.0
CUTS = [0, 3.95, 8.4, 11.0, 12.6, 17.9, 21.8, TOTAL]
TR = 0.35  # длительность «перелистывания» вбок


def pop(t, t0):
    p = prog(t, t0, 0.32)
    return back_out(p) if p > 0 else 0


def mix(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def head_y():
    return FLOOR - 175 * pg.FIG


# ------------------------------------------------------------ сцены
def s1(dr, t, ox):  # Κάνε share στον φίλο που δεν έχει μπει ακόμα στη σωστή ψηφιακή εποχή
    you, fr = 780 + ox, 300 + ox
    if pop(t, 0.0):
        figure(dr, you, 1.0, WHITE, -1, arm=clamp((t - 0.3) / 0.3), god="zeus")
    icon(dr, "share", you, head_y() - 70, pop(t, 0.3), GOLD)
    dashed(dr, you - 50, head_y() - 70, fr + 60, head_y() - 70, ease_out(prog(t, 0.65, 0.6)), GOLD)
    k = prog(t, 3.2, 0.35)
    if pop(t, 0.9):
        figure(dr, fr, pop(t, 0.9), mix(DIM, WHITE, k), 1)
    if k < 1:
        icon(dr, "hourglass", fr, head_y() - 190, pop(t, 1.35) * (1 - k), DIM)
    icon(dr, "bolt", fr, head_y() - 190, pop(t, 3.25), GOLD)
    ring(dr, fr, FLOOR - 70, prog(t, 3.2, 0.7), GOLD)


def s2(dr, t, ox):  # Σε ψάχνουν στο Google… αλλά βρίσκουν τους ανταγωνιστές σου;
    cust = [100, 250, 400]
    for i, x in enumerate(cust):
        if pop(t, 4.0 + 0.12 * i):
            figure(dr, x + ox, 1.0, WHITE, 1)
        icon(dr, "search", x + ox, head_y() - 70, pop(t, 4.3 + 0.15 * i) * 0.7)
    you, comp = 650 + ox, 950 + ox
    if pop(t, 5.9):
        figure(dr, you, 1.0, DIM, -1)
    if pop(t, 6.7):
        figure(dr, comp, 1.0, WHITE, -1)
    icon(dr, "store", comp, head_y() - 90, pop(t, 6.9), GOLD)
    for i, x in enumerate(cust):
        dashed(dr, x + ox, head_y() - 120, comp - 40, head_y() - 160, ease_out(prog(t, 6.2 + 0.15 * i, 0.6)), WHITE, 10, 12, 4)
    icon(dr, "x", you, head_y() - 80, pop(t, 7.6), WHITE)


def s3(dr, t, ox):  # Το τηλέφωνο χτυπάει όλη μέρα;
    x = 540 + ox
    figure(dr, x, 1.0, WHITE, 1, arm=clamp((t - 8.7) / 0.3))
    icon(dr, "phone", x, head_y() - 90, pop(t, 8.5) * 1.1, GOLD)
    for k in range(6):
        ring(dr, x, head_y() - 90, ((t - 8.7 - k * 0.45) % 2.7) / 0.9 if t > 8.7 + k * 0.45 else 0, GOLD, 50, 140)
    spots = [(260, 760, 9.3), (820, 720, 9.6), (230, 560, 9.85), (860, 520, 10.1), (540, 430, 10.3)]
    for bx, by, t0 in spots:
        icon(dr, "bubble", bx + ox, by, pop(t, t0) * 0.8)


def s4(dr, t, ox):  # Η Pelatic φτιάχνει:
    x = 400 + ox
    if pop(t, 11.0):
        figure(dr, x, pop(t, 11.0) * 1.1, GOLD, 1, arm=0.7, god="hermes")
    ring(dr, x, FLOOR - 90, prog(t, 11.3, 0.8), GOLD, 60, 260)
    if pop(t, 11.9):
        figure(dr, 720 + ox, pop(t, 11.9), WHITE, -1, arm=0.6, god="athena")


SERV = [("browser", 12.7), ("cart", 13.5), ("calendar", 14.2), ("pin", 15.3), ("gear", 16.9)]


def s5(dr, t, ox):  # Ιστοσελίδες, E-shop, Online κρατήσεις, Google Business Profile, Αυτοματισμοί
    x = 540 + ox
    figure(dr, x, 1.1, GOLD, 1, arm=0.6, god="hermes")
    slots = [140, 340, 540, 740, 940]
    for i, (k, t0) in enumerate(SERV):
        p = pop(t, t0)
        if not p:
            continue
        m = ease_out(prog(t, t0 + 0.45, 0.35))  # из центра — в ряд
        cx = 540 + (slots[i] - 540) * m + ox
        cy = 560 + (300 - 560) * m
        icon(dr, k, cx, cy, p * (1.6 - 0.9 * m), GOLD if m < 1 else WHITE)
        if m >= 1:
            dashed(dr, cx, cy + 60, x, head_y() - 30, 1.0, DIM, 8, 10, 3)
    # клиенты подходят, когда всё готово
    for i, cxp in enumerate((180, 300, 780, 900)):
        if pop(t, 17.0 + 0.1 * i):
            figure(dr, cxp + ox, 0.9, WHITE, 1 if cxp < 540 else -1)
            icon(dr, "heart", cxp + ox, head_y() - 40, pop(t, 17.3 + 0.1 * i) * 0.5)


def s6(dr, t, ox):  # Ιστοσελίδα από 200 € · Έτοιμη σε 7 ημέρες
    x = 540 + ox
    figure(dr, x, 1.0, GOLD, 1, arm=0.5, god="hermes")
    icon(dr, "browser", x - 230, 520, pop(t, 18.0) * 1.0, WHITE)
    icon(dr, "euro", x + 230, 520, pop(t, 19.0) * 1.3, GOLD)
    ring(dr, x + 230, 520, prog(t, 19.0, 0.8), GOLD, 60, 200)
    for d in range(7):  # 7 дней — точки загораются по очереди
        px = 240 + d * 100 + ox
        on = t >= 20.7 + d * 0.11
        r = 14 if on else 9
        col = GOLD if on else DIM
        if t >= 20.1:
            dr.ellipse([px - r, 760 - r, px + r, 760 + r], fill=col)
    if t >= 21.5:
        icon(dr, "check", x, head_y() - 80, pop(t, 21.5), GOLD)


def s7(dr, t, ox):  # Δωρεάν κλήση γνωριμίας + pelatic.gr
    you, pel = 300 + ox, 780 + ox
    figure(dr, you, 1.0, WHITE, 1, arm=0.5)
    figure(dr, pel, 1.1, GOLD, -1, arm=0.5, god="hermes")
    icon(dr, "phone", you, head_y() - 80, pop(t, 22.3) * 0.8)
    icon(dr, "phone", pel, head_y() - 80, pop(t, 22.3) * 0.8, GOLD)
    dashed(dr, you + 50, head_y() - 80, pel - 50, head_y() - 80, ease_out(prog(t, 22.5, 0.7)), GOLD)
    icon(dr, "heart", (you + pel) / 2, head_y() - 200, pop(t, 23.3) * 0.8, GOLD)
    ring(dr, (you + pel) / 2, head_y() - 200, prog(t, 23.3, 0.8), GOLD)


SCENES = [s1, s2, s3, s4, s5, s6, s7]


def draw(dr, t):
    floor_line(dr, ease_out(prog(t, 0, 0.5)))
    for i, fn in enumerate(SCENES):
        a, b = CUTS[i], CUTS[i + 1]
        if a - TR <= t < b + TR:
            ox = 0.0
            if i > 0 and t < a + TR and t >= a:   # въезжает справа
                ox = W * (1 - ease_out((t - a) / TR))
            elif i > 0 and t < a:
                continue
            if i < len(SCENES) - 1 and t >= b:     # уезжает влево
                ox = -W * ease_out((t - b) / TR)
                if t >= b + TR:
                    continue
            fn(dr, t, ox)


if __name__ == "__main__":
    upto = float(sys.argv[1]) if len(sys.argv) > 2 else TOTAL
    out = Path(sys.argv[-1])
    here = Path(__file__).resolve().parent
    raw = out.with_name(out.stem + "_raw.mp4")
    render(draw, upto, raw)
    burn_subs(raw, here / "words.json", out, endcard="pelatic.gr", endcard_at=21.8,
              endcard_col="&HFFFFFF&" if THEME == "vase" else "&H92B8CD&")
    raw.unlink()
    print("ok", out)
