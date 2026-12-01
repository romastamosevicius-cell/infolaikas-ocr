import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

from PIL import Image, ImageOps

STATE = "state.json"
MANIFEST = "manifest.json"
OUT = "results"
BUDGET = int(os.environ.get("IHAK_BUDGET", "2400"))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def fetch(url, ref):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ref, "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def ocr_image(raw):
    im = Image.open(io.BytesIO(raw)).convert("L")
    if im.width < 1800:
        f = 1800 / im.width
        im = im.resize((1800, int(im.height * f)), Image.LANCZOS)
    im = ImageOps.autocontrast(im)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as t:
        im.save(t.name)
        name = t.name
    try:
        out = subprocess.run(["tesseract", name, "-", "-l", "lit+eng", "--psm", "11"], capture_output=True, timeout=180)
        return out.stdout.decode("utf-8", "ignore")
    finally:
        os.unlink(name)


def rid(i):
    return hashlib.md5(i.encode()).hexdigest()


def main():
    if not os.path.exists(MANIFEST):
        print("Nera manifest.json")
        return
    man = json.load(open(MANIFEST))
    leaflets = man.get("leaflets", [])
    state = json.load(open(STATE)) if os.path.exists(STATE) else {}
    live = {l["id"] for l in leaflets}
    state = {k: v for k, v in state.items() if k in live}
    os.makedirs(OUT, exist_ok=True)
    keep = {rid(i) + ".json" for i in live}
    for f in os.listdir(OUT):
        if f not in keep:
            os.remove(os.path.join(OUT, f))
    todo = [l for l in leaflets if state.get(l["id"]) != l["sig"]]
    print(f"Leidiniu: {len(leaflets)}, nauju: {len(todo)}")
    t0 = time.time()
    for l in todo:
        if time.time() - t0 > BUDGET:
            print("Laiko limitas, likusieji kitame paleidime")
            break
        pages, errs = [], 0
        for n, urls in enumerate(l["pages"], 1):
            if isinstance(urls, str):
                urls = [urls]
            text, last = None, ""
            for u in urls:
                try:
                    text = ocr_image(fetch(u, l.get("ref", "https://infolaikas.lt/")))
                    break
                except Exception as e:
                    last = str(e)
            if text is None:
                errs += 1
                text = ""
                print(f"  psl. {n}: {last}")
            pages.append({"n": n, "text": text})
        print(f"{l['chain']} | {l['title']}: {len(pages) - errs}/{len(pages)} psl., {int(time.time() - t0)} s")
        json.dump({"id": l["id"], "sig": l["sig"], "errors": errs, "t": int(time.time()), "pages": pages}, open(os.path.join(OUT, rid(l["id"]) + ".json"), "w"), ensure_ascii=False)
        if errs == 0:
            state[l["id"]] = l["sig"]
    json.dump(state, open(STATE, "w"), indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
