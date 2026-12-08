import re, requests
from urllib.parse import urljoin
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"}
PAGES = {
 "lrt": ["https://www.lrt.lt/mediateka/tiesiogiai/lrt-radijas", "https://www.lrt.lt/mediateka/tiesiogiai/lrt-klasika"],
 "phr": ["https://powerhitradio.tv3.lt/", "https://www.powerhitradio.lt/"],
 "gold": ["https://powergold.tv3.lt/", "https://powerhitradio.tv3.lt/power-gold"],
 "jazz": ["https://jazzfm.lt/"],
 "m1dance": ["https://m-1dance.fm/", "https://www.m-1.fm/"],
 "lietus": ["https://lietus.fm/", "https://m-1.lt/", "https://www.m-1.fm/lietus"],
 "easy": ["https://www.ziniuradijas.lt/easy-fm/", "https://easyfm.lt/"],
}
KW = re.compile(r"(now[-_]?playing|nowplaying|current[-_]?song|currentsong|current[-_]?track|playlist|songinfo|song[-_]?info|metadata|onair|on[-_]?air|dabar|track|title|api/)", re.I)
URLRE = re.compile(r"""["'`]((?:https?:)?//[^"'`\s]+|/[a-z0-9_\-/\.]*(?:api|json|now|play|song|track|meta|onair)[^"'`\s]*)["'`]""", re.I)
seen = set()
def grab(u):
    try:
        r = requests.get(u, headers=UA, timeout=15)
        return r.status_code, r.url, r.text[:3000000]
    except Exception as e:
        return 0, u, ""
for name, urls in PAGES.items():
    for u in urls:
        code, final, html = grab(u)
        print("##", name, u, code, len(html))
        if not html: continue
        scripts = [urljoin(final, s) for s in re.findall(r'<script[^>]+src=["\']([^"\']+)', html)]
        texts = [(final, html)]
        for s in scripts[:25]:
            if any(x in s for x in ("google", "facebook", "gtag", "cookie", "jquery", "doubleclick", "adservice", "hotjar")): continue
            c, f, t = grab(s)
            if t: texts.append((s, t))
        for src, t in texts:
            for m in URLRE.findall(t):
                if KW.search(m) and m not in seen and not m.endswith((".css", ".png", ".jpg", ".svg", ".woff2", ".webp")):
                    seen.add(m)
                    print("@@", name, "|", src[-60:], "|", m[:200])
