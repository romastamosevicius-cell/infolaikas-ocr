import io
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

from PIL import Image, ImageOps

SITE = os.environ.get("IHAK_SITE", "https://infolaikas.lt").rstrip("/")
KEY = os.environ.get("IHAK_KEY", "")
STATE = "state.json"
BUDGET = int(os.environ.get("IHAK_BUDGET", "2400"))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def http(url, data=None, headers=None, timeout=60):
    h = {"User-Agent": UA}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def api(path, payload=None):
    url = SITE + "/wp-json/ihak/v1/" + path
    if payload is None:
        return json.loads(http(url + "?key=" + KEY))
    body = json.dumps(payload).encode()
    return json.loads(http(url, body, {"Content-Type": "application/json", "X-Ihak-Key": KEY}, 120))


def ocr_page(url, ref):
    raw = http(url, headers={"Referer": ref, "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"})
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


def main():
    if not KEY:
        print("Nera IHAK_KEY")
        sys.exit(1)
    state = json.load(open(STATE)) if os.path.exists(STATE) else {}
    man = api("ocr-manifest")
    todo = [l for l in man.get("leaflets", []) if state.get(l["id"]) != l["sig"]]
    print(f"Leidiniu: {len(man.get('leaflets', []))}, nauju: {len(todo)}")
    live = {l["id"] for l in man.get("leaflets", [])}
    state = {k: v for k, v in state.items() if k in live}
    t0 = time.time()
    for l in todo:
        if time.time() - t0 > BUDGET:
            print("Laiko limitas, likusieji kitame paleidime")
            break
        pages, errs = [], 0
        for n, url in enumerate(l["pages"], 1):
            try:
                pages.append({"n": n, "text": ocr_page(url, l.get("ref", SITE))})
            except Exception as e:
                errs += 1
                pages.append({"n": n, "text": ""})
                print(f"  {l['id']} psl. {n}: {e}")
        ok = len(pages) - errs
        print(f"{l['chain']} | {l['title']}: {ok}/{len(pages)} psl., {int(time.time() - t0)} s")
        try:
            r = api("ocr-result", {"id": l["id"], "sig": l["sig"], "pages": pages, "errors": errs})
            print("  issiusta:", r.get("ok"))
            if r.get("ok") and errs == 0:
                state[l["id"]] = l["sig"]
        except Exception as e:
            print("  nepavyko issiusti:", e)
    json.dump(state, open(STATE, "w"), indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
