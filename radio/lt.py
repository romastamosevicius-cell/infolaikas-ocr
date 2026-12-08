import hashlib, html, json, os, re, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "lt-stations.json")
OUT = os.path.join(HERE, "lt.json")
UA = {"User-Agent": "Mozilla/5.0 (compatible; infolaikas.lt-radijas/1.0)"}
SERVERS = ["https://de1.api.radio-browser.info", "https://de2.api.radio-browser.info", "https://at1.api.radio-browser.info", "https://all.api.radio-browser.info"]
AUDIO = ("audio/", "application/ogg", "application/octet-stream", "video/mp2t")


def norm(s):
    s = (s or "").lower()
    for a, b in (("ž", "z"), ("š", "s"), ("č", "c"), ("ų", "u"), ("ū", "u"), ("ė", "e"), ("ę", "e"), ("į", "i"), ("ą", "a")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]", "", s)


GEN = {"radijas", "radio", "stotis", "radijo", "fm", "the", "lt"}
QUAL = r"(128|192|256|320|64|mp3|aac|hq|lq|lithuania|lietuva|kbps|k)"


def tokens(st):
    t = set()
    for w in re.split(r"[\s\-]+", st["name"]) + st["slug"].split("-"):
        n = norm(w)
        if len(n) >= 3 and n not in GEN:
            t.add(n)
    j = norm(st["slug"])
    if len(j) >= 4:
        t.add(j)
    return t


def same_name(a, b):
    x, y = norm(a), norm(b)
    y = re.sub(QUAL + "+$", "", y)
    return x == y


def check(url):
    if not url or not url.startswith("https://"):
        return None
    t0 = time.time()
    try:
        with requests.get(url, headers=UA, stream=True, timeout=(6, 8), allow_redirects=True) as r:
            if r.status_code != 200 or not r.url.startswith("https://"):
                return None
            ct = (r.headers.get("content-type") or "").lower()
            if ".m3u8" in r.url.lower() or "mpegurl" in ct:
                body = r.raw.read(4096, decode_content=True) or b""
                return r.url if b"#EXTM3U" in body else None
            if ct and not ct.startswith(AUDIO) and "mpeg" not in ct and "aac" not in ct:
                return None
            if r.headers.get("content-length"):
                return None
            got = 0
            for chunk in r.iter_content(4096):
                got += len(chunk)
                if got >= 8192 or time.time() - t0 > 10:
                    break
            return r.url if got >= 4096 else None
    except Exception:
        return None


def rb(name):
    out = []
    for base in SERVERS:
        try:
            r = requests.get(base + "/json/stations/search", params={"name": name, "countrycode": "LT", "hidebroken": "true", "order": "clickcount", "reverse": "true", "limit": 15}, headers=UA, timeout=20)
            if r.ok:
                for s in r.json():
                    if same_name(name, s.get("name")):
                        for u in (s.get("url_resolved"), s.get("url")):
                            if u:
                                out.append(u.replace("http://", "https://", 1) if u.startswith("http://") else u)
                                out.append(u)
                return out
        except Exception:
            continue
    return out


def scrape(home):
    if not home:
        return []
    try:
        with requests.get(home, headers=UA, stream=True, timeout=(6, 8)) as r:
            if not r.ok or "html" not in (r.headers.get("content-type") or "").lower():
                return []
            buf = b""
            for ch in r.iter_content(16384):
                buf += ch
                if len(buf) > 800000:
                    break
            doc = html.unescape(buf.decode("utf-8", "ignore")).replace("\\/", "/")
            base = r.url
    except Exception:
        return []
    found = re.findall(r"https?://[^\s\"'<>()]+", doc)
    keep = []
    for u in found:
        low = u.lower()
        if any(k in low for k in (".mp3", ".aac", ".m3u8", "/stream", "/listen", "icecast", "shoutcast", "radioboss", "revma", "/live", "aacp", "mp3320", "128.mp3", ":8000", ":8001", ":8443")):
            if not any(low.endswith(x) for x in (".js", ".css", ".png", ".jpg", ".svg", ".webp")):
                keep.append(urljoin(base, u))
    return keep[:25]


OTHERS = []


def foreign(u, st):
    n = norm(u)
    own = norm(st["slug"])
    return any(o != own and len(o) >= 4 and o in n and (own not in n or (own in o and len(o) > len(own))) for o in OTHERS)


def one(st):
    cur = [u for u in (st.get("url"), st.get("alt")) if u]
    cand = []
    for u in cur:
        cand.append(u)
        if u.startswith("http://"):
            cand.append("https://" + u[7:])
    tk = tokens(st)
    j = norm(st["slug"])
    words = tk - {j}
    cand += rb(st["name"]) + [u for u in scrape(st.get("home")) if (len(j) >= 4 and j in norm(u)) or (words and all(t in norm(u) for t in words))]
    seen, ok, res = set(), [], {}
    for u in cand:
        if u in seen or (u not in cur and foreign(u, st)):
            continue
        seen.add(u)
        g = check(u)
        res[u] = bool(g)
        if g and ".m3u8" in g:
            g = g.split("?")[0] if "DVR" in g else g
        if g and g not in ok:
            ok.append(u if u.startswith("https://") and "m3u8" not in g else g)
        if len(ok) >= 4:
            break
    ok.sort(key=lambda u: 1 if ".m3u8" in u.lower() else 0)
    return st["slug"], {"name": st["name"], "urls": ok, "cur_ok": bool(res.get(st.get("url") or "", False))}


def main():
    sts = json.load(open(SRC, encoding="utf-8"))
    OTHERS.extend(norm(x["slug"]) for x in sts)
    with ThreadPoolExecutor(8) as ex:
        res = dict(ex.map(one, sts))
    for k, v in res.items():
        print(k, "OK" if v["urls"] else "NERA", v["urls"][:2])
    body = {"v": 1, "stations": res}
    sig = hashlib.sha1(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    prev = {}
    if os.path.exists(OUT):
        try:
            prev = json.load(open(OUT, encoding="utf-8"))
        except Exception:
            prev = {}
    if prev.get("sig") == sig:
        print("Pakeitimu nera")
        return
    body["sig"] = sig
    body["t"] = int(time.time())
    json.dump(body, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
