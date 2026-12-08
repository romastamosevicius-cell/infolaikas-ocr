import re, requests, json
from urllib.parse import urljoin
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"}
PAGES = {"zip": ["https://zipfm.lt/"], "rc": ["https://rc.lt/"], "relax": ["https://relaxfm.lt/"], "start": ["https://startfm.lt/"], "phr": ["https://powerhitradio.tv3.lt/"], "m1": ["https://m1play.15min.lt/m1dance"]}
URLRE = re.compile(r"""["'`]((?:https?:)?//[^"'`\s<>]+|/[A-Za-z0-9_\-/\.]*(?:api|json|now|play|song|track|meta|onair|current|ws|socket)[^"'`\s<>]*)["'`]""", re.I)
KW = re.compile(r"(now|playing|current|song|track|onair|on-air|playlist|meta|title|api|json|socket|wss)", re.I)
def grab(u):
    try:
        r = requests.get(u, headers=UA, timeout=15); return r.url, r.text[:4000000]
    except Exception: return u, ""
seen = set()
for name, urls in PAGES.items():
    for u in urls:
        final, html = grab(u); print("##", name, final, len(html))
        texts = [(final, html)]
        for s in [urljoin(final, x) for x in re.findall(r'<script[^>]+src=["\']([^"\']+)', html)][:30]:
            if any(b in s for b in ("google", "facebook", "gtag", "cookie", "doubleclick", "hotjar", "gemius", "adform")): continue
            f, t = grab(s)
            if t: texts.append((s, t))
        for src, t in texts:
            for m in URLRE.findall(t):
                if KW.search(m) and m not in seen and not re.search(r"\.(css|png|jpe?g|svg|woff2?|webp|gif|ico)(\?|$)", m):
                    seen.add(m); print("@@", name, "|", src[-50:], "|", m[:220])
for u in ["https://klausyk.radijas.lt/api/nowplaying", "https://klausyk.upsoradijas.lt/api/nowplaying"]:
    try:
        r = requests.get(u, headers=UA, timeout=15); print("@@ az", u, r.status_code, r.text[:600])
    except Exception as e: print("@@ az", u, e)
