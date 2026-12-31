#!/usr/bin/env python3
"""Поиск и скачивание картин (public domain, CC0) из Art Institute of Chicago.

python3 fetch_aic.py OUT_DIR "запрос 1" "запрос 2" ... [--per 6]
Скачивает до --per картин на запрос (только живопись) и печатает список.
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

UA = {"User-Agent": "video-builder/1.0 (educational script)", "AIC-User-Agent": "video-builder/1.0"}
API = "https://api.artic.edu/api/v1/artworks/search"


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def main():
    args = sys.argv[1:]
    per = 6
    if "--per" in args:
        i = args.index("--per")
        per = int(args[i + 1])
        del args[i:i + 2]
    out = Path(args[0])
    out.mkdir(parents=True, exist_ok=True)
    seen = {p.stem.split("__")[0] for p in out.glob("*.jpg")}
    for q in args[1:]:
        params = {"q": q, "query[term][is_public_domain]": "true", "limit": 40,
                  "fields": "id,title,artist_title,image_id,artwork_type_title,thumbnail"}
        data = json.loads(get(API + "?" + urllib.parse.urlencode(params)))["data"]
        n = 0
        for d in data:
            if n >= per:
                break
            if d.get("artwork_type_title") != "Painting" or not d.get("image_id"):
                continue
            th = d.get("thumbnail") or {}
            if th.get("width", 0) < 900 and th.get("height", 0) < 900:
                continue
            key = f"aic{d['id']}"
            if key in seen:
                continue
            seen.add(key)
            slug = re.sub(r"[^\w]+", "_", f"{d.get('artist_title') or 'unknown'}_{d['title']}")[:70]
            url = f"https://www.artic.edu/iiif/2/{d['image_id']}/full/1686,/0/default.jpg"
            try:
                (out / f"{key}__{slug}.jpg").write_bytes(get(url))
            except Exception as e:  # noqa
                print("FAIL", key, e)
                continue
            print(f"[{q}] {key}__{slug}.jpg")
            n += 1
            time.sleep(0.5)


if __name__ == "__main__":
    main()
