#!/usr/bin/env python3
"""Сборка вертикального ролика: картины с медленным зумом + персонаж внизу +
пословные субтитры в такт озвучке.

Пример:
  python3 build.py --audio voice.mp3 --text script.txt \
      --images paintings/ --character bust.png --out out.mp4

Тайминг слов берётся (по приоритету):
  1) --words words.json  ([{"w": "слово", "start": 0.0, "end": 0.4}, ...])
  2) whisper, если установлен (pip install openai-whisper) и есть --text не нужен
  3) --text + выравнивание по паузам в аудио (без нейросетей)
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
W, H, FPS = 1080, 1920, 30
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"Ошибка команды:\n{' '.join(map(str, cmd))}\n{r.stderr[-3000:]}")
    return r


def duration(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)])
    return float(r.stdout.strip())


# ---------------------------------------------------------------- тайминг слов
def speech_segments(audio, total, noise_db=-35, min_sil=0.18):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(audio), "-af",
                        f"silencedetect=n={noise_db}dB:d={min_sil}", "-f", "null", "-"],
                       capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    segs, cur = [], 0.0
    for s, e in zip(starts, ends + [total] * (len(starts) - len(ends))):
        if s - cur > 0.05:
            segs.append((cur, s))
        cur = e
    if total - cur > 0.05:
        segs.append((cur, total))
    return segs or [(0.0, total)]


def align_by_pauses(words, segs):
    """Разбивает слова на группы по участкам речи (динамическое программирование:
    длина группы ~ длине участка, паузы предпочтительно после знаков препинания),
    внутри участка раскладывает слова пропорционально длине."""
    import math
    weights = [len(re.sub(r"\W", "", w)) + 1.5 for w in words]
    N, S = len(words), len(segs)
    if S > N:
        segs = sorted(sorted(segs, key=lambda x: x[1] - x[0])[-N:])
        S = N
    k = sum(e - s for s, e in segs) / sum(weights)
    pre = [0.0]
    for w in weights:
        pre.append(pre[-1] + w)
    punct = [bool(re.search(r"[.,!?;:…»·]$", w)) for w in words]
    INF = float("inf")
    dp = [[INF] * (N + 1) for _ in range(S + 1)]
    bk = [[0] * (N + 1) for _ in range(S + 1)]
    dp[0][0] = 0.0
    for j in range(1, S + 1):
        seg_d = max(segs[j - 1][1] - segs[j - 1][0], 0.05)
        for i in range(j, N - (S - j) + 1):
            pen = 0.0 if (i == N or punct[i - 1]) else 0.35
            for t in range(j - 1, i):
                if dp[j - 1][t] == INF:
                    continue
                exp_d = (pre[i] - pre[t]) * k
                c = dp[j - 1][t] + math.log(exp_d / seg_d) ** 2 + pen
                if c < dp[j][i]:
                    dp[j][i], bk[j][i] = c, t
    bounds, i = [], N
    for j in range(S, 0, -1):
        t = bk[j][i]
        bounds.append((t, i))
        i = t
    bounds.reverse()
    out = []
    for (a, b), (ss, se) in zip(bounds, segs):
        tot = pre[b] - pre[a]
        acc = ss
        for idx in range(a, b):
            d = (se - ss) * weights[idx] / tot
            out.append({"w": words[idx], "start": round(acc, 3), "end": round(acc + d, 3)})
            acc += d
    return out


def words_whisper(audio, lang):
    import whisper  # noqa
    model = whisper.load_model("small")
    res = model.transcribe(str(audio), language=lang, word_timestamps=True)
    return [{"w": w["word"].strip(), "start": w["start"], "end": w["end"]}
            for seg in res["segments"] for w in seg.get("words", []) if w["word"].strip()]


def get_words(args, total):
    if args.words:
        return json.loads(Path(args.words).read_text(encoding="utf-8"))
    if args.text:
        text = Path(args.text).read_text(encoding="utf-8")
        tokens = []
        for t in text.split():
            if tokens and not re.search(r"\w", t):
                tokens[-1] += " " + t if t not in ",.!?;:…" else t
            else:
                tokens.append(t)
        emph = [t.strip("«»\"'.,!?;:…").startswith("*") or "*" in t for t in tokens]
        tokens = [t.replace("*", "") for t in tokens]
        words = align_by_pauses(tokens, speech_segments(args.audio, total))
        for w, e in zip(words, emph):
            w["e"] = e
        return words
    try:
        return words_whisper(args.audio, args.lang)
    except Exception as e:  # noqa
        sys.exit(f"Нет --text/--words, а whisper недоступен ({e}). Дайте текст озвучки через --text.")


# ---------------------------------------------------------------- субтитры
def chunk_words(words, max_words=3, max_chars=16, gap=0.35):
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        chars = sum(len(x["w"]) for x in cur)
        if (nxt is None or len(cur) >= max_words or re.search(r"[.,!?;:…»\"]$", w["w"])
                or nxt["start"] - w["end"] > gap
                or chars + len(nxt["w"]) > max_chars):
            chunks.append(cur)
            cur = []
    return chunks


def ass_time(t):
    t = max(0, t)
    h, m = int(t // 3600), int(t % 3600 // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def greek_upper(s):
    import unicodedata
    u = unicodedata.normalize("NFD", s.upper())
    return unicodedata.normalize("NFC", "".join(c for c in u if c not in "\u0301\u0308\u0342"))


def ass_escape(s):
    return s.replace("\\", "").replace("{", "(").replace("}", ")")


def _tiktok_events_unused(words, text_x, text_y, upper, size):
    """Стиль 7: по одному слову (короткие слова склеиваются со следующим),
    круглый толстый шрифт, белые буквы, цветная обводка — цвет меняется на каждой
    фразе; слово падает сверху с отскоком; ключевые слова жёлтые и крупнее."""
    palette = ["&H008B3DFF&", "&H00FFD100&", "&H0084DC3D&", "&H00008AFF&", "&H00FF5C9B&"]
    units, cur, phrase, ph_of = [], [], 0, []
    for w in words:
        cur.append(w)
        letters = len(re.sub(r"\W", "", w["w"]))
        if letters > 2 or re.search(r"[.,!?;:…»]$", w["w"]):
            units.append(cur)
            ph_of.append(phrase)
            cur = []
        if re.search(r"[.,!?;:…»]$", w["w"]):
            phrase += 1
    if cur:
        units.append(cur)
        ph_of.append(phrase)
    out = []
    for i, u in enumerate(units):
        st = u[0]["start"]
        en = units[i + 1][0]["start"] if i + 1 < len(units) else u[-1]["end"] + 0.6
        en = min(en, u[-1]["end"] + 0.7)
        if en - st < 0.04:
            continue
        col = palette[ph_of[i] % len(palette)]
        txt_parts = []
        for x in u:
            t = ass_escape(greek_upper(x["w"]) if upper else x["w"])
            if x.get("e"):
                txt_parts.append("{\\c&H0000E1FF&\\fscx130\\fscy130}%s{\\c&H00FFFFFF&\\fscx100\\fscy100}" % t)
            else:
                txt_parts.append(t)
        anim = ("{\\an5\\move(%d,%d,%d,%d,0,130)\\fad(60,0)\\bord9\\shad4\\3c%s\\4c&H80000000&"
                "\\t(130,190,\\fscx112\\fscy88)\\t(190,260,\\fscx100\\fscy100)}"
                % (text_x, text_y - 90, text_x, text_y, col))
        out.append(f"Dialogue: 0,{ass_time(st)},{ass_time(en)},Cap,,0,0,0,,{anim}{' '.join(txt_parts)}")
    return out


def build_ass(words, path, font, size, text_y, upper, text_x=W // 2, sub_style="classic"):
    YEL, WHT, RED = "&H002ED5FF&", "&H00FFFFFF&", "&H003A3AFF&"
    lines = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}",
        "WrapStyle: 2", "", "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Cap,{font},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,"
        "0,0,0,0,100,100,0,0,1,6,3,5,40,40,0,1",
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    chunks = chunk_words(words)
    for ci, ch in enumerate(chunks):
        chunk_end = chunks[ci + 1][0]["start"] if ci + 1 < len(chunks) else ch[-1]["end"] + 0.6
        chunk_end = min(chunk_end, ch[-1]["end"] + 0.8)
        for wi, w in enumerate(ch):
            st = w["start"]
            en = ch[wi + 1]["start"] if wi + 1 < len(ch) else chunk_end
            if en - st < 0.04:
                continue
            parts = []
            for j, x in enumerate(ch[:wi + 1]):
                txt = ass_escape(greek_upper(x["w"]) if upper else x["w"])
                col = YEL if j == wi else WHT
                big = 125 if x.get("e") else 100
                if x.get("e"):
                    col = RED
                if j == wi and sub_style == "tiktok":  # новое слово падает сверху с отскоком
                    parts.append("{\\c%s\\alpha&HFF&\\fscx%d\\fscy%d\\frz0\\fry0"
                                 "\\t(0,60,\\alpha&H00&)"
                                 "\\t(0,120,\\fscx%d\\fscy%d)"
                                 "\\t(120,180,\\fscx%d\\fscy%d)"
                                 "\\t(180,250,\\fscx%d\\fscy%d)}%s"
                                 % (col, big, big * 160 // 100, big + 6, big - 14, big - 6, big + 10, big, big, txt))
                elif j == wi:  # новое слово: «выпрыгивает» и проявляется
                    parts.append("{\\c%s\\alpha&HFF&\\fscx70\\fscy70"
                                 "\\t(0,120,\\alpha&H00&\\fscx%d\\fscy%d)"
                                 "\\t(120,200,\\fscx%d\\fscy%d)}%s" % (col, big + 8, big + 8, big, big, txt))
                else:
                    parts.append("{\\c%s\\alpha&H00&\\fscx%d\\fscy%d}%s" % (col, big, big, txt))
            text = "{\\an5\\pos(%d,%d)}" % (text_x, text_y) + "\\N".join(parts)
            lines.append(f"Dialogue: 0,{ass_time(st)},{ass_time(en)},Cap,,0,0,0,,{text}")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return chunks


# ---------------------------------------------------------------- сцены
def plan_scenes(chunks, total, n_images, cut):
    n = max(1, min(n_images, round(total / cut)))
    bounds = [c[0]["start"] for c in chunks[1:]]
    cuts = []
    for k in range(1, n):
        target = total * k / n
        best = min(bounds, key=lambda b: abs(b - target)) if bounds else target
        if (not cuts or best - cuts[-1] > 0.8) and 0.8 < best < total - 0.8:
            cuts.append(best)
    times = [0.0] + cuts + [total]
    return [(times[i], times[i + 1]) for i in range(len(times) - 1)]


MOVES = ["zoom_in", "pan_lr", "tilt_down", "zoom_out", "pan_rl", "diag"]


def render_scene(img, dur, out, zoom, idx, fx=0.5, punches=(), move=None):
    """Каждый кадр считается отдельно (PIL, субпиксельная точность) — плавное
    заметное движение: наезд, отъезд, панорамы, диагональ; плюс «толчок» на словах."""
    import math
    from PIL import Image
    frames = max(1, round(dur * FPS))
    im = Image.open(img).convert("RGB")
    w0, h0 = im.size
    # окно 9:16 максимального размера
    if w0 / h0 > W / H:
        mh, mw = h0, h0 * W / H
    else:
        mw, mh = w0, w0 * H / W
    k = min(1.0, (H * 1.6) / mh)  # уменьшаем исходник — быстрее и без потери качества
    if k < 1:
        im = im.resize((round(w0 * k), round(h0 * k)), Image.LANCZOS)
        w0, h0, mw, mh = im.size[0], im.size[1], mw * k, mh * k
    wide = w0 - mw > 0.35 * mw
    if move is None:
        if wide:
            move = "pan_lr" if idx % 2 == 0 else "pan_rl"
        else:
            move = ["zoom_in", "tilt_down", "zoom_out", "diag"][idx % 4]
    amp = max(zoom, 0.1) * 2.8  # сила движения (по умолчанию ~0.28)
    ease = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                             "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(out)],
                            stdin=subprocess.PIPE)
    for n in range(frames):
        t = ease(n / max(1, frames - 1))
        cx, cy = fx, 0.5
        if move == "zoom_in":
            sc = 1.0 - amp * t
        elif move == "zoom_out":
            sc = 1.0 - amp + amp * t
        elif move in ("pan_lr", "pan_rl"):
            sc = 0.92
            cx = t if move == "pan_lr" else 1 - t
        elif move == "tilt_down":
            sc, cy = 0.78, 0.15 + 0.7 * t
        else:  # diag
            sc = 1.0 - amp * 0.8 * t
            cx, cy = fx - 0.15 + 0.3 * t, 0.65 - 0.3 * t
        for kf in punches:
            if n >= kf:
                sc *= 1 - 0.14 * math.exp(-(n - kf) / 10)
        ww, hh = mw * sc, mh * sc
        # cx, cy — доля свободного хода (0..1)
        x0 = (w0 - ww) * min(max(cx, 0), 1)
        y0 = (h0 - hh) * min(max(cy, 0), 1)
        fr = im.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + ww, y0 + hh))
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit(f"Ошибка рендера сцены {img}")


def scenes_from_file(path, words, total, base):
    """Строки файла: <первые слова сцены> | <картинка>. Слова ищутся по порядку."""
    norm = lambda x: re.sub(r"[^\w]", "", x.lower())
    wn = [norm(w["w"]) for w in words]
    starts, imgs, pos, fxs, moves = [], [], 0, [], []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if "|" not in line:
            continue
        parts = [x.strip() for x in line.split("|")]
        phrase, img = parts[0], parts[1]
        fxs.append(float(parts[2]) if len(parts) > 2 and parts[2] else 0.5)
        moves.append(parts[3] if len(parts) > 3 and parts[3] else None)
        pw = [norm(x) for x in phrase.split() if norm(x)]
        for i in range(pos, len(wn) - len(pw) + 1):
            if wn[i:i + len(pw)] == pw:
                break
        else:
            sys.exit(f"В тексте не найдено начало сцены: {phrase}")
        starts.append(0.0 if not starts else words[i]["start"])
        imgs.append(Path(base) / img)
        pos = i + len(pw)
    times = starts + [total]
    return [(times[j], times[j + 1]) for j in range(len(starts))], imgs, fxs, moves


def make_dust(total, out, n=70, seed=7):
    """Пыль/частицы в воздухе: мягкие светлые точки медленно плывут вверх и мерцают.
    Рисуется на чёрном в 540x960, потом накладывается режимом «экран» (только осветляет)."""
    import numpy as np
    rng = np.random.default_rng(seed)
    w, h = W // 2, H // 2
    frames = int(total * FPS) + 2
    x = rng.uniform(0, w, n); y = rng.uniform(0, h, n)
    vx = rng.uniform(-6, 6, n) / FPS; vy = -rng.uniform(8, 30, n) / FPS
    r = rng.uniform(1.0, 3.2, n); br = rng.uniform(0.35, 1.0, n)
    ph = rng.uniform(0, 6.28, n); fr = rng.uniform(0.3, 1.2, n)
    sprites = {}
    def sprite(rad):
        k = round(rad * 2) / 2
        if k not in sprites:
            R = int(k * 3) + 1
            yy, xx = np.mgrid[-R:R + 1, -R:R + 1]
            sprites[k] = np.exp(-(xx ** 2 + yy ** 2) / (2 * (k ** 2)))
        return sprites[k]
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray",
                             "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                             "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(out)],
                            stdin=subprocess.PIPE)
    for f in range(frames):
        img = np.zeros((h, w), np.float32)
        a = br * (0.55 + 0.45 * np.sin(ph + f / FPS * fr * 6.28))
        for i in range(n):
            sp = sprite(r[i]); R = sp.shape[0] // 2
            cx, cy = int(x[i]), int(y[i])
            x0, x1, y0, y1 = max(cx - R, 0), min(cx + R + 1, w), max(cy - R, 0), min(cy + R + 1, h)
            if x0 >= x1 or y0 >= y1:
                continue
            img[y0:y1, x0:x1] += sp[y0 - cy + R:y1 - cy + R, x0 - cx + R:x1 - cx + R] * a[i] * 200
        x += vx + 0.15 * np.sin(f / FPS + ph) / FPS * 10
        y += vy
        y[y < -5] += h + 10
        x %= w
        proc.stdin.write(np.clip(img, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    proc.wait()


def make_rays(total, out, seed=3):
    """Лучи света сверху (божественные лучи): медленно «дышат» и плывут.
    Только осветляют кадр (накладываются режимом «экран»)."""
    import numpy as np
    w, h = W // 4, H // 4
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    sx, sy = 0.78 * w, -0.18 * h
    th = np.arctan2(yy - sy, xx - sx)
    d = np.hypot(xx - sx, yy - sy)
    fall = np.exp(-d / (0.75 * h)) * np.clip(1.15 - yy / (0.85 * h), 0, 1)
    col = np.array([255, 214, 150], np.float32)
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-vf", f"scale={W}:{H}:flags=bicubic",
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(out)],
                            stdin=subprocess.PIPE)
    for f in range(int(total * FPS) + 2):
        t = f / FPS
        a = th + 0.06 * np.sin(t * 0.35)
        i = (0.6 * (0.5 + 0.5 * np.sin(a * 23 + t * 0.5)) ** 4
             + 0.4 * (0.5 + 0.5 * np.sin(a * 41 - t * 0.37 + 1.3)) ** 6)
        i *= fall * (0.8 + 0.2 * np.sin(t * 0.9))
        proc.stdin.write(np.clip(i[..., None] * col, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    proc.wait()


def make_bokeh(total, out, n=11, seed=11):
    """Тёплые огоньки боке: крупные мягкие круги медленно плывут и мерцают.
    Только осветляют кадр (режим «экран»), ничего не затемняют."""
    import numpy as np
    rng = np.random.default_rng(seed)
    w, h = W // 4, H // 4
    x = rng.uniform(0, w, n); y = rng.uniform(0, h, n)
    vx = rng.uniform(-2.5, 2.5, n) / FPS; vy = -rng.uniform(2, 7, n) / FPS
    r = rng.uniform(5, 14, n); br = rng.uniform(0.3, 0.7, n)
    ph = rng.uniform(0, 6.28, n); fr = rng.uniform(0.08, 0.25, n)
    cols = np.array([[255, 196, 110], [255, 170, 90], [255, 225, 160]], np.float32)
    ci = rng.integers(0, 3, n)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-vf", f"scale={W}:{H}:flags=bicubic",
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(out)],
                            stdin=subprocess.PIPE)
    for f in range(int(total * FPS) + 2):
        img = np.zeros((h, w, 3), np.float32)
        a = br * (0.6 + 0.4 * np.sin(ph + f / FPS * fr * 6.28))
        for i in range(n):
            R = int(r[i] * 1.3) + 2
            cx, cy = int(x[i]), int(y[i])
            x0, x1, y0, y1 = max(cx - R, 0), min(cx + R + 1, w), max(cy - R, 0), min(cy + R + 1, h)
            if x0 >= x1 or y0 >= y1:
                continue
            d = np.hypot(xx[y0:y1, x0:x1] - x[i], yy[y0:y1, x0:x1] - y[i])
            disk = np.clip((r[i] - d) / 2.2 + 0.5, 0, 1) * (0.55 + 0.45 * (d / r[i]) ** 2)
            img[y0:y1, x0:x1] += disk[..., None] * cols[ci[i]] * a[i]
        x += vx; y += vy
        y[y < -20] += h + 40
        x %= w
        proc.stdin.write(np.clip(img, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    proc.wait()


def make_sweep(total, cuts, out, dur=0.7):
    """Блик-«вспышка света» на склейках: тёплая диагональная полоса проходит по кадру.
    Только осветляет (режим «экран»), ничего не затемняет."""
    import numpy as np
    w, h = W // 4, H // 4
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    diag = (xx / w * 0.55 + yy / h * 0.45)  # 0..1 по диагонали
    col = np.array([255, 226, 170], np.float32)
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-vf", f"scale={W}:{H}:flags=bicubic",
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(out)],
                            stdin=subprocess.PIPE)
    blank = np.zeros((h, w, 3), np.uint8).tobytes()
    for f in range(int(total * FPS) + 2):
        t = f / FPS
        act = [c for c in cuts if c - 0.15 <= t < c - 0.15 + dur]
        if not act:
            proc.stdin.write(blank)
            continue
        p = (t - (act[0] - 0.15)) / dur  # 0..1
        pos = -0.25 + 1.5 * p
        band = np.exp(-((diag - pos) / 0.07) ** 2) * 0.85 + np.exp(-((diag - pos) / 0.22) ** 2) * 0.25
        a = np.sin(np.pi * p)
        proc.stdin.write(np.clip(band[..., None] * col * a, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    proc.wait()


def make_sand(total, out, n=150, seed=5):
    """Золотой песок песочных часов: мелкие тёплые песчинки медленно падают вниз и мерцают.
    Только осветляют кадр (режим «экран»)."""
    import numpy as np
    rng = np.random.default_rng(seed)
    w, h = W // 2, H // 2
    x = rng.uniform(0, w, n); y = rng.uniform(0, h, n)
    vy = rng.uniform(25, 70, n) / FPS; vx = rng.uniform(-3, 3, n) / FPS
    r = rng.uniform(1.4, 3.4, n); br = rng.uniform(0.55, 1.0, n)
    ph = rng.uniform(0, 6.28, n); fr = rng.uniform(0.5, 1.5, n)
    col = np.array([255, 200, 110], np.float32)
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                             "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(out)],
                            stdin=subprocess.PIPE)
    for f in range(int(total * FPS) + 2):
        img = np.zeros((h, w), np.float32)
        a = br * (0.6 + 0.4 * np.sin(ph + f / FPS * fr * 6.28))
        for i in range(n):
            R = int(r[i] * 3) + 1
            cx, cy = int(x[i]), int(y[i])
            x0, x1, y0, y1 = max(cx - R, 0), min(cx + R + 1, w), max(cy - R - 4, 0), min(cy + R + 1, h)
            if x0 >= x1 or y0 >= y1:
                continue
            yy, xx = np.mgrid[y0:y1, x0:x1]
            d2 = (xx - x[i]) ** 2 + ((yy - y[i]) * 0.6) ** 2  # чуть вытянуты по вертикали — след падения
            img[y0:y1, x0:x1] += np.exp(-d2 / (2 * r[i] ** 2)) * a[i] * 230
        y += vy; x += vx
        y[y > h + 5] -= h + 10
        x %= w
        proc.stdin.write(np.clip(img[..., None] * col / 255, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    proc.wait()


def make_flare(total, out, seed=13):
    """Утренний блик объектива: тёплое мягкое солнце с длинной горизонтальной (анаморфной) полосой
    медленно плывёт по верхней части кадра и слегка «дышит». Только осветляет (режим «экран»)."""
    import numpy as np
    w, h = W // 4, H // 4
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    col_core = np.array([255, 225, 170], np.float32); col_streak = np.array([255, 170, 90], np.float32)
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-vf", f"scale={W}:{H}:flags=bicubic",
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(out)],
                            stdin=subprocess.PIPE)
    for f in range(int(total * FPS) + 2):
        t = f / FPS
        cx = w * (0.15 + 0.7 * (0.5 + 0.5 * np.sin(t * 0.09 * 6.28 - 1.57)))
        cy = h * (0.16 + 0.04 * np.sin(t * 0.13 * 6.28))
        k = 0.8 + 0.2 * np.sin(t * 0.5 * 6.28)
        dx, dy = xx - cx, yy - cy
        core = np.exp(-(dx ** 2 + dy ** 2) / (2 * (w * 0.06) ** 2)) * 0.9
        halo = np.exp(-(dx ** 2 + dy ** 2) / (2 * (w * 0.28) ** 2)) * 0.35
        streak = np.exp(-(dy ** 2) / (2 * (h * 0.006) ** 2)) * np.exp(-(dx ** 2) / (2 * (w * 0.55) ** 2)) * 0.7
        img = (core[..., None] * col_core + halo[..., None] * col_core + streak[..., None] * col_streak) * k
        proc.stdin.write(np.clip(img, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    proc.wait()


def make_embers(total, out, n=70, seed=11):
    """Искры костра: тёплые оранжевые искорки поднимаются снизу вверх, покачиваясь и мерцая.
    Только осветляют кадр (режим «экран»)."""
    import numpy as np
    rng = np.random.default_rng(seed)
    w, h = W // 2, H // 2
    x = rng.uniform(0, w, n); y = rng.uniform(0, h, n)
    vy = rng.uniform(40, 95, n) / FPS; sw = rng.uniform(4, 12, n); sf = rng.uniform(0.3, 0.8, n)
    r = rng.uniform(1.6, 3.6, n); br = rng.uniform(0.6, 1.0, n)
    ph = rng.uniform(0, 6.28, n); fr = rng.uniform(1.0, 3.0, n)
    col = np.array([255, 150, 60], np.float32)
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                             "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(out)],
                            stdin=subprocess.PIPE)
    for f in range(int(total * FPS) + 2):
        t = f / FPS
        img = np.zeros((h, w), np.float32)
        a = br * (0.55 + 0.45 * np.sin(ph + t * fr * 6.28))
        xs = x + sw * np.sin(ph + t * sf * 6.28)
        for i in range(n):
            R = int(r[i] * 3) + 1
            cx, cy = int(xs[i]), int(y[i])
            x0, x1, y0, y1 = max(cx - R, 0), min(cx + R + 1, w), max(cy - R, 0), min(cy + R + 6, h)
            if x0 >= x1 or y0 >= y1:
                continue
            yy, xx = np.mgrid[y0:y1, x0:x1]
            d2 = (xx - xs[i]) ** 2 + ((yy - y[i]) * 0.5) ** 2  # хвостик вниз — след подъёма
            img[y0:y1, x0:x1] += np.exp(-d2 / (2 * r[i] ** 2)) * a[i] * 240
        y -= vy
        y[y < -5] += h + 10
        proc.stdin.write(np.clip(img[..., None] * col / 255, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    proc.wait()


def make_leaks(total, out, seed=9):
    """Плёночные засветки (light leaks): большие мягкие тёплые пятна медленно плывут по краям кадра
    и «дышат». Только осветляют (режим «экран»), ничего не затемняют."""
    import numpy as np
    rng = np.random.default_rng(seed)
    w, h = W // 8, H // 8
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cols = np.array([[255, 140, 60], [255, 90, 70], [255, 200, 120]], np.float32)
    k = 3
    ph = rng.uniform(0, 6.28, (k, 3)); sp = rng.uniform(0.05, 0.12, (k, 3))
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-vf", f"scale={W}:{H}:flags=bicubic",
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(out)],
                            stdin=subprocess.PIPE)
    for f in range(int(total * FPS) + 2):
        t = f / FPS
        img = np.zeros((h, w, 3), np.float32)
        for i in range(k):
            # центр пятна ходит по краю кадра
            ang = ph[i, 0] + t * sp[i, 0] * 6.28
            cx = w * (0.5 + 0.62 * np.cos(ang)); cy = h * (0.5 + 0.55 * np.sin(ang * 0.8 + ph[i, 1]))
            rad = w * (0.45 + 0.15 * np.sin(t * sp[i, 1] * 6.28 + ph[i, 2]))
            a = 0.35 + 0.3 * (0.5 + 0.5 * np.sin(t * sp[i, 2] * 6.28 + ph[i, 1]))
            g = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * rad ** 2))
            img += g[..., None] * cols[i] * a
        proc.stdin.write(np.clip(img, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    proc.wait()


def make_glow(character, width, out, margin=60, color=(255, 205, 120)):
    """Золотое сияние по контуру персонажа (PNG с прозрачностью, шире на margin со всех сторон)."""
    from PIL import Image, ImageFilter
    ch = Image.open(character).convert("RGBA")
    ch = ch.resize((width, round(ch.height * width / ch.width)), Image.LANCZOS)
    a = Image.new("L", (ch.width + 2 * margin, ch.height + 2 * margin), 0)
    a.paste(ch.split()[3], (margin, margin))
    a = a.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(margin / 2.2))
    a = a.point(lambda v: min(255, int(v * 1.6)))
    g = Image.new("RGBA", a.size, color + (0,))
    g.putalpha(a)
    g.save(out)
    return ch.height


# ---------------------------------------------------------------- main
def main():
    p = argparse.ArgumentParser()
    p.add_argument("--audio", required=True)
    p.add_argument("--images", required=True, help="папка с картинами (порядок = по имени)")
    p.add_argument("--character", help="PNG персонажа с прозрачным фоном")
    p.add_argument("--text", help="текст озвучки (.txt)")
    p.add_argument("--words", help="готовые тайминги слов (.json)")
    p.add_argument("--music", help="фоновая музыка (необязательно)")
    p.add_argument("--music-volume", type=float, default=0.12)
    p.add_argument("--lang", default="el")
    p.add_argument("--cut", type=float, default=2.4, help="средняя длина сцены, сек")
    p.add_argument("--zoom", type=float, default=0.10, help="сила приближения за сцену")
    p.add_argument("--char-width", type=float, default=0.66, help="ширина персонажа, доля кадра")
    p.add_argument("--font", default="Roboto Black Italic")
    p.add_argument("--font-size", type=int, default=96)
    p.add_argument("--text-y", type=float, default=0.44, help="высота субтитров, доля кадра")
    p.add_argument("--upper", action="store_true", help="субтитры капсом")
    p.add_argument("--char-height", type=float, help="высота персонажа, доля кадра (вместо ширины)")
    p.add_argument("--scenes", help="раскадровка: строки «первые слова | картинка»")
    p.add_argument("--char-top", type=float, help="верх персонажа, доля кадра (низ уходит за кадр)")
    p.add_argument("--char-x", type=float, default=0.0, help="сдвиг персонажа по горизонтали, доля кадра")
    p.add_argument("--sub-style", default="classic", choices=["classic", "tiktok"],
                   help="стиль субтитров: classic (столбик, жёлтое текущее слово) или tiktok (стиль 7)")
    p.add_argument("--dust", action="store_true", help="пыль/частицы в воздухе")
    p.add_argument("--bokeh", action="store_true", help="тёплые огоньки боке (только осветляют)")
    p.add_argument("--xfade", type=float, default=0, help="мягкий переход между картинами, сек (0 = склейка)")
    p.add_argument("--sweep", action="store_true", help="тёплый блик-полоса на склейках (только осветляет)")
    p.add_argument("--flare", action="store_true", help="утренний анаморфный блик плывёт по верху кадра (только осветляет)")
    p.add_argument("--embers", action="store_true", help="искры костра поднимаются вверх (только осветляют)")
    p.add_argument("--sand", action="store_true", help="золотой песок песочных часов (падает вниз, только осветляет)")
    p.add_argument("--leaks", action="store_true", help="плёночные тёплые засветки по краям (только осветляют)")
    p.add_argument("--rays", action="store_true", help="лучи света сверху")
    p.add_argument("--glow", action="store_true", help="золотое пульсирующее сияние вокруг статуи")
    p.add_argument("--progress", action="store_true", help="полоса прогресса внизу")
    p.add_argument("--hook", help="крупный заголовок-хук сверху в начале")
    p.add_argument("--endcard", help="крупная надпись в конце (например адрес сайта)")
    p.add_argument("--endcard-at", type=float, help="с какой секунды показывать надпись в конце")
    p.add_argument("--hook-dur", type=float, default=2.5)
    p.add_argument("--punch", action="store_true", help="толчок камеры на словах *в звёздочках*")
    p.add_argument("--flash", action="store_true", help="белая вспышка на склейках")
    p.add_argument("--texture", action="store_true", help="фактура холста: зерно, виньетка, приглушённые цвета")
    p.add_argument("--style", choices=["bust", "full"], help="пресет: bust = бюст внизу, full = статуя в полный рост")
    p.add_argument("--out", default="out.mp4")
    p.add_argument("--keep", action="store_true", help="сохранить words.json и subs.ass рядом с out")
    args = p.parse_args()
    if args.sub_style == "tiktok" and args.font == "Roboto Black Italic":
        args.font = "Rounded Mplus 1c Black"
    if args.style == "full":
        args.char_height = args.char_height or 0.80
        args.char_top = 0.20 if args.char_top is None else args.char_top
        args.text_y, args.texture = 0.50, True
        args.font_size = min(args.font_size, 84)

    total = duration(args.audio)
    images = sorted(x for x in Path(args.images).iterdir() if x.suffix.lower() in IMG_EXT)
    if not images:
        sys.exit("В папке --images нет картинок")

    tmp = Path(tempfile.mkdtemp(prefix="vb_"))
    words = get_words(args, total)
    ass = tmp / "subs.ass"
    chunks = build_ass(words, ass, args.font, args.font_size, int(H * args.text_y), args.upper,
                       int(W * (0.5 + args.char_x)), args.sub_style)
    if args.scenes:
        scenes, images, fxs, moves = scenes_from_file(args.scenes, words, total, args.images)
    else:
        fxs, moves = None, None
        scenes = plan_scenes(chunks, total, len(images), args.cut)
    print(f"Длительность {total:.1f} с, слов {len(words)}, сцен {len(scenes)}, картин {len(images)}")
    if len(images) > len(scenes):
        print(f"  (использованы первые {len(scenes)} картин; для более частых склеек уменьшите --cut)")

    if args.flash:
        box = "{\\an7\\pos(0,0)\\bord0\\shad0\\1c&HFFFFFF&\\alpha&H10&\\t(0,230,\\alpha&HFF&)\\p1}"
        box += f"m 0 0 l {W} 0 {W} {H} 0 {H}"
        with ass.open("a", encoding="utf-8") as f:
            for a, _ in scenes[1:]:
                f.write(f"Dialogue: 1,{ass_time(a)},{ass_time(a + 0.25)},Cap,,0,0,0,,{box}\n")
    XF = args.xfade
    segs = []
    lst = tmp / "list.txt"
    with lst.open("w") as f:
        for i, (a, b) in enumerate(scenes):
            seg = tmp / f"s{i:03d}.mp4"
            segs.append(seg)
            pk = [round((w["start"] - a) * FPS) for w in words
                  if args.punch and w.get("e") and a <= w["start"] < b - 0.2]
            render_scene(images[i], b - a + (XF if i < len(scenes) - 1 else XF / 2), seg, args.zoom, i, fxs[i] if fxs else 0.5, pk,
                         moves[i] if moves else None)
            f.write(f"file '{seg}'\n")
            print(f"  сцена {i+1}/{len(scenes)}: {a:5.1f}-{b:5.1f}  {images[i].name}")
    bg = tmp / "bg.mp4"
    if XF > 0 and len(segs) > 1:
        # мягкое растворение картины в картину (без чёрного): переход по центру склейки
        xin, xfc, last = [], [], "[0:v]"
        for j, sg in enumerate(segs):
            xin += ["-i", str(sg)]
        for k in range(len(segs) - 1):
            o = scenes[k][1] - XF / 2
            nm = f"[x{k}]"
            xfc.append(f"{last}[{k + 1}:v]xfade=transition=fade:duration={XF}:offset={o:.3f}{nm}")
            last = nm
        run(["ffmpeg", "-y", "-v", "error", *xin, "-filter_complex", ";".join(xfc), "-map", last,
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", str(bg)])
    else:
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
             "-c", "copy", str(bg)])

    inputs = ["-i", str(bg), "-i", str(args.audio)]
    fc, vlast, ai = [], "[0:v]", 2
    if args.texture:
        fc.append(f"{vlast}eq=saturation=0.85:contrast=1.04,"
                  "noise=alls=16:allf=t+u[vt]")
        vlast = "[vt]"
    if args.dust:
        dust = tmp / "dust.mp4"
        make_dust(total, dust)
        inputs += ["-i", str(dust)]
        fc.append(f"[{ai}:v]scale={W}:{H},format=gbrp[du];{vlast}format=gbrp[bgr];"
                  f"[bgr][du]blend=all_mode=screen:all_opacity=0.9,format=yuv420p[vd]")
        vlast, ai = "[vd]", ai + 1
    if args.bokeh:
        bk = tmp / "bokeh.mp4"
        make_bokeh(total, bk)
        inputs += ["-i", str(bk)]
        fc.append(f"[{ai}:v]format=gbrp[bk];{vlast}format=gbrp[bgr3];"
                  f"[bgr3][bk]blend=all_mode=screen:all_opacity=0.8,format=yuv420p[vb]")
        vlast, ai = "[vb]", ai + 1
    if args.sweep:
        sw = tmp / "sweep.mp4"
        make_sweep(total, [a for a, _ in scenes[1:]], sw)
        inputs += ["-i", str(sw)]
        fc.append(f"[{ai}:v]format=gbrp[sw];{vlast}format=gbrp[bgr4];"
                  f"[bgr4][sw]blend=all_mode=screen:all_opacity=0.75,format=yuv420p[vs]")
        vlast, ai = "[vs]", ai + 1
    if args.sand:
        sd = tmp / "sand.mp4"
        make_sand(total, sd)
        inputs += ["-i", str(sd)]
        fc.append(f"[{ai}:v]scale={W}:{H},format=gbrp[sd];{vlast}format=gbrp[bgr5];"
                  f"[bgr5][sd]blend=all_mode=screen:all_opacity=0.9,format=yuv420p[vsd]")
        vlast, ai = "[vsd]", ai + 1
    if args.flare:
        fl = tmp / "flare.mp4"
        make_flare(total, fl)
        inputs += ["-i", str(fl)]
        fc.append(f"[{ai}:v]format=gbrp[fl];{vlast}format=gbrp[bgr8];"
                  f"[bgr8][fl]blend=all_mode=screen:all_opacity=0.6,format=yuv420p[vfl]")
        vlast, ai = "[vfl]", ai + 1
    if args.embers:
        em = tmp / "embers.mp4"
        make_embers(total, em)
        inputs += ["-i", str(em)]
        fc.append(f"[{ai}:v]scale={W}:{H},format=gbrp[em];{vlast}format=gbrp[bgr7];"
                  f"[bgr7][em]blend=all_mode=screen:all_opacity=0.9,format=yuv420p[vem]")
        vlast, ai = "[vem]", ai + 1
    if args.leaks:
        lk = tmp / "leaks.mp4"
        make_leaks(total, lk)
        inputs += ["-i", str(lk)]
        fc.append(f"[{ai}:v]format=gbrp[lk];{vlast}format=gbrp[bgr6];"
                  f"[bgr6][lk]blend=all_mode=screen:all_opacity=0.55,format=yuv420p[vlk]")
        vlast, ai = "[vlk]", ai + 1
    if args.rays:
        rays = tmp / "rays.mp4"
        make_rays(total, rays)
        inputs += ["-i", str(rays)]
        fc.append(f"[{ai}:v]format=gbrp[ry];{vlast}format=gbrp[bgr2];"
                  f"[bgr2][ry]blend=all_mode=screen:all_opacity=0.55,format=yuv420p[vr]")
        vlast, ai = "[vr]", ai + 1
    if args.character and args.glow and not args.char_height:
        gw = int(W * args.char_width)
        glow = tmp / "glow.png"
        make_glow(args.character, gw, glow)
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{total + 0.5:.2f}", "-i", str(glow)]
        fc.append(f"[{ai}:v]format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':"
                  f"a='alpha(X,Y)*(0.55+0.45*sin(2*PI*T/2.8))'[gl]")
        fc.append(f"{vlast}[gl]overlay=(W-w)/2+{int(W * args.char_x)}:H-h+60:shortest=1[vg]")
        vlast, ai = "[vg]", ai + 1
    if args.character:
        inputs += ["-i", args.character]
        size = (f"-1:{int(H * args.char_height)}" if args.char_height
                else f"{int(W * args.char_width)}:-1")
        fc.append(f"[{ai}:v]scale={size}[ch]")
        ypos = f"{int(H * args.char_top)}" if args.char_top is not None else "H-h"
        fc.append(f"{vlast}[ch]overlay=(W-w)/2+{int(W * args.char_x)}:{ypos}[v1]")
        vlast, ai = "[v1]", ai + 1
    if args.progress:
        inputs += ["-f", "lavfi", "-i", f"color=c=0xFFD52E:s={W}x10:r={FPS}:d={total + 1:.2f}"]
        fc.append(f"{vlast}[{ai}:v]overlay=x='-w+w*t/{total:.3f}':y=H-10:shortest=1[vp]")
        vlast, ai = "[vp]", ai + 1
    if args.hook:
        hk = ("{\\an8\\pos(%d,%d)\\fs%d\\bord8\\shad3\\fscx60\\fscy60\\alpha&HFF&"
              "\\t(0,180,\\fscx106\\fscy106\\alpha&H00&)\\t(180,280,\\fscx100\\fscy100)"
              "\\fad(0,250)}%s") % (W // 2, int(H * 0.12), int(min(args.font_size * 1.45, 960 / (0.42 * max(1, len(args.hook))))),
                                     ass_escape(greek_upper(args.hook)))
        with ass.open("a", encoding="utf-8") as f:
            f.write(f"Dialogue: 2,{ass_time(0)},{ass_time(args.hook_dur)},Cap,,0,0,0,,{hk}\n")
    if args.endcard:
        ea = args.endcard_at if args.endcard_at is not None else max(0, total - 3)
        ec = ("{\\an5\\pos(%d,%d)\\fs%d\\bord9\\shad4\\1c&H002ED5FF&\\fscx40\\fscy40\\alpha&HFF&"
              "\\t(0,220,\\fscx112\\fscy112\\alpha&H00&)\\t(220,360,\\fscx100\\fscy100)}%s") % (
            W // 2, int(H * 0.30), int(args.font_size * 1.6), ass_escape(args.endcard))
        with ass.open("a", encoding="utf-8") as f:
            f.write(f"Dialogue: 2,{ass_time(ea)},{ass_time(total)},Cap,,0,0,0,,{ec}\n")
    fonts_dir = str(HERE / "fonts")
    fc.append(f"{vlast}ass={ass}:fontsdir={fonts_dir}[v]")
    amap = "1:a"
    if args.music:
        inputs += ["-stream_loop", "-1", "-i", args.music]
        fc.append(f"[{ai}:a]volume={args.music_volume}[m];[1:a][m]amix=inputs=2:duration=first:normalize=0[a]")
        amap = "[a]"
    run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(fc),
         "-map", "[v]", "-map", amap, "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-maxrate", "9M", "-bufsize", "18M",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}",
         "-movflags", "+faststart", args.out])
    if args.keep:
        o = Path(args.out)
        Path(o.with_suffix(".words.json")).write_text(
            json.dumps(words, ensure_ascii=False, indent=1), encoding="utf-8")
        shutil.copy(ass, o.with_suffix(".ass"))
    shutil.rmtree(tmp, ignore_errors=True)
    print("Готово:", args.out)


if __name__ == "__main__":
    main()
