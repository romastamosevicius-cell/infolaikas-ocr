import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageOps

STATE = "state.json"
MANIFEST = "manifest.json"
OUT = "results"
IMG = "pages"
BUDGET = int(os.environ.get("IHAK_BUDGET", "2400"))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


os.environ["OMP_THREAD_LIMIT"] = "1"


def flip_pages(url):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(user_agent=UA)
        pg.goto(url, wait_until="networkidle", timeout=90000)
        pg.wait_for_function("typeof fliphtml5_pages !== 'undefined' && fliphtml5_pages.length > 0", timeout=60000)
        names = pg.evaluate("fliphtml5_pages.map(function(x){return x.n})")
        b.close()
    base = url if url.endswith("/") else url + "/"
    out = []
    for n in names:
        n = n[0] if isinstance(n, list) else n
        out.append(n if n.startswith("http") else base + n.lstrip("./"))
    return out


def fetch_any(url, ref):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ref})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def fetch(url, ref):
    if not url.startswith("http"):
        with open(url, "rb") as fh:
            return fh.read()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ref, "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def ocr_image(raw):
    im = Image.open(io.BytesIO(raw)).convert("L")
    if im.width < 1600 or im.width > 2200:
        f = 1800 / im.width
        im = im.resize((1800, int(im.height * f)), Image.LANCZOS)
    im = ImageOps.autocontrast(im)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as t:
        im.save(t.name)
        name = t.name
    try:
        out = subprocess.run(["tesseract", name, "-", "-l", "lit+eng", "--psm", "11"], capture_output=True, timeout=120, env=dict(os.environ, OMP_THREAD_LIMIT="1"))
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
    if os.path.isdir(IMG):
        for f in os.listdir(IMG):
            if f + ".json" not in keep:
                subprocess.run(["rm", "-rf", os.path.join(IMG, f)])
    todo = sorted([l for l in leaflets if state.get(l["id"]) != l["sig"]], key=lambda l: len(l["pages"]))
    print(f"Leidiniu: {len(leaflets)}, nauju: {len(todo)}", flush=True)
    t0 = time.time()
    for l in todo:
        if time.time() - t0 > BUDGET:
            print("Laiko limitas, likusieji kitame paleidime")
            break
        ref = l.get("ref", "https://infolaikas.lt/")

        def one(arg):
            n, urls = arg
            if isinstance(urls, str):
                urls = [urls]
            last = ""
            for u in urls:
                try:
                    return n, ocr_image(fetch(u, ref)), ""
                except Exception as e:
                    last = str(e)
            return n, None, last

        src = list(enumerate(l["pages"], 1))
        tmpd = None
        imgs = 0
        if l.get("flip"):
            tmpd = tempfile.mkdtemp()
            try:
                urls = flip_pages(l["flip"])
                files = []
                for i, u in enumerate(urls, 1):
                    raw = fetch(u, l["flip"])
                    p = os.path.join(tmpd, f"p-{i}.jpg")
                    Image.open(io.BytesIO(raw)).convert("RGB").save(p, quality=92)
                    files.append(f"p-{i}.jpg")
                src = [(i, [os.path.join(tmpd, x)]) for i, x in enumerate(files, 1)]
                d = os.path.join(IMG, rid(l["id"]))
                subprocess.run(["rm", "-rf", d])
                os.makedirs(d, exist_ok=True)
                for i, x in enumerate(files, 1):
                    im = Image.open(os.path.join(tmpd, x)).convert("RGB")
                    if im.width > 1200:
                        im = im.resize((1200, int(im.height * 1200 / im.width)), Image.LANCZOS)
                    im.save(os.path.join(d, f"{i}.jpg"), quality=78, optimize=True, progressive=True)
                imgs = len(files)
            except Exception as e:
                print(f"  FlipHTML5 klaida: {e}", flush=True)
                src = []
        elif l.get("pdf"):
            tmpd = tempfile.mkdtemp()
            try:
                with open(os.path.join(tmpd, "l.pdf"), "wb") as fh:
                    fh.write(fetch_any(l["pdf"], ref))
                subprocess.run(["pdftoppm", "-r", "130", "-jpeg", os.path.join(tmpd, "l.pdf"), os.path.join(tmpd, "p")], check=True, timeout=900)
                files = sorted([x for x in os.listdir(tmpd) if x.startswith("p") and x.endswith(".jpg")], key=lambda x: int(x[2:-4]))
                src = [(i, [os.path.join(tmpd, x)]) for i, x in enumerate(files, 1)]
                d = os.path.join(IMG, rid(l["id"]))
                subprocess.run(["rm", "-rf", d])
                os.makedirs(d, exist_ok=True)
                for i, x in enumerate(files, 1):
                    im = Image.open(os.path.join(tmpd, x)).convert("RGB")
                    if im.width > 1200:
                        im = im.resize((1200, int(im.height * 1200 / im.width)), Image.LANCZOS)
                    im.save(os.path.join(d, f"{i}.jpg"), quality=78, optimize=True, progressive=True)
                imgs = len(files)
            except Exception as e:
                print(f"  PDF klaida: {e}", flush=True)
                src = []
        with ThreadPoolExecutor(max_workers=4) as ex:
            out = list(ex.map(one, src))
        if tmpd:
            subprocess.run(["rm", "-rf", tmpd])
        if not out:
            print(f"{l['chain']} | {l['title']}: nepavyko", flush=True)
            continue
        pages, errs = [], 0
        for n, text, last in out:
            if text is None:
                errs += 1
                text = ""
                print(f"  psl. {n}: {last}")
            pages.append({"n": n, "text": text})
        print(f"{l['chain']} | {l['title']}: {len(pages) - errs}/{len(pages)} psl., {int(time.time() - t0)} s", flush=True)
        json.dump({"id": l["id"], "sig": l["sig"], "errors": errs, "t": int(time.time()), "img": imgs, "pages": pages}, open(os.path.join(OUT, rid(l["id"]) + ".json"), "w"), ensure_ascii=False)
        if errs == 0:
            state[l["id"]] = l["sig"]
            tmp = l.get("tmp") or ""
            if tmp.startswith("norfa/") and os.path.isdir(tmp):
                subprocess.run(["git", "rm", "-r", "-q", "--ignore-unmatch", tmp])
        json.dump(state, open(STATE, "w"), indent=1, sort_keys=True)
        save(l["title"])
    json.dump(state, open(STATE, "w"), indent=1, sort_keys=True)


def save(msg):
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    subprocess.run(["git", "add", "-A", STATE, OUT] + ([IMG] if os.path.isdir(IMG) else []))
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        return
    subprocess.run(["git", "commit", "-q", "-m", "Nuskaityta: " + msg])
    for _ in range(3):
        if subprocess.run(["git", "pull", "--rebase", "-q"]).returncode == 0 and subprocess.run(["git", "push", "-q"]).returncode == 0:
            return
        time.sleep(5)


if __name__ == "__main__":
    main()
