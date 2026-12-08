import hashlib, html, io, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlparse
import requests
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "stiliai.json")
LOGOS = os.path.join(HERE, "logos")
UA = {"User-Agent": "infolaikas.lt-radijas/1.0 (+https://infolaikas.lt/radijas/)"}
SERVERS = ["https://de1.api.radio-browser.info", "https://de2.api.radio-browser.info", "https://at1.api.radio-browser.info", "https://all.api.radio-browser.info"]
MAX, MIN, CAND = 40, 8, 90
SKIP_CC = {"RU", "BY", "LT"}
NAME_BLOCK = ["uganda", "iran", "maroc", "morocco", "quran", "coran", "islam", "radio rmf"]
KEYREQ = {
    "klasika": ["klassik", "classical", "classic fm", "opera", "orchestra", "symphon", "piano", "baroque", "classica", "classique", "klasyczn", "klassisk", "mozart", "bach", "beethoven", "chamber"],
}
NAMEKW = {
    "pop": ["pop", "hits", "top 40", "charts"], "sokiu-muzika": ["dance", "edm", "eurodance", "club", "party"],
    "elektronine-muzika": ["electro", "electronic", "electronica", "synth"], "house": ["house"], "techno": ["techno"], "trance": ["trance"],
    "drum-and-bass": ["drum and bass", "drum & bass", "drum&bass", "drum n bass", "drumandbass", "dnb", "d&b", "jungle"],
    "dubstep": ["dubstep", "bass"], "hiphop": ["hip hop", "hip-hop", "hiphop", "rap", "trap"], "rnb": ["rnb", "r&b", "r'n'b", "soul", "motown"],
    "funk": ["funk"], "disco": ["disco"], "afrobeat": ["afro"], "regis": ["reggae", "ska", "dub", "jamaica", "rasta", "roots"],
    "reggaeton": ["reggaeton", "reggaetón", "urbano", "perreo", "dembow"], "lotynu": ["latin", "latino", "salsa", "bachata", "cumbia", "merengue", "tropical"],
    "kpop": ["k-pop", "kpop", "k pop", "bts", "korea"], "80-uju-hitai": ["80", "eighties"], "90-uju-hitai": ["90", "nineties"],
    "2000-uju-hitai": ["2000", "00s", "00er"], "senieji-hitai": ["oldies", "60", "70", "gold", "golden", "classic hits"],
    "rokas": ["rock"], "alternatyvi-muzika": ["indie", "alternative", "alternativ"], "punk": ["punk"], "metalas": ["metal"], "bliuzas": ["blues"],
    "country": ["country", "americana", "bluegrass", "nashville", "outlaw"], "folk": ["folk", "acoustic", "celtic"],
    "chill": ["chill", "lounge", "downtempo", "relax"], "lofi": ["lofi", "lo-fi", "lo fi", "chillhop"], "ambient": ["ambient", "drone", "space", "sleep", "meditation"],
    "dziazas": ["jazz"], "klasika": ["classic", "klassik", "classical", "opera", "baroque", "symph", "piano", "mozart", "bach", "klasyka"],
    "soundtrack": ["movie", "film", "soundtrack", "cinema", "score", "kino"], "kaledine-muzika": ["christmas", "xmas", "weihnacht", "noel", "navidad", "santa", "holiday"],
}
FAR = {"IR", "DZ", "EG", "MA", "TN", "SA", "IQ", "SY", "JO", "LB", "PK", "IN", "CN", "TW", "HK", "MY", "ID", "TH", "ET", "TR", "KZ", "KG", "UZ", "BD", "VN", "PH", "AF", "AZ"}
FAR_OK = {"kpop", "afrobeat"}
NAMEREQ = {
    "kaledine-muzika": ["christmas", "xmas", "weihnacht", "noel", "navidad", "natale", "santa", "holiday", "jul", "kerst", "swieta", "carol"],
    "kpop": ["k-pop", "kpop", "k pop", "bts", "korea", "seoul", "popasia", "blackpink"],
    "afrobeat": ["afro", "africa", "naija", "lagos", "ghana", "nigeria"],
}
CC_BLOCK = {"funk": {"BR"}, "country": {"BR"}, "folk": {"RS", "BA", "HR", "AL", "MK", "RO", "HU", "SK", "BG", "ME", "KR", "ZM", "XK", "SI"}, "klasika": {"IR", "MA", "TN", "TR", "EG", "SA", "DZ", "IQ", "SY", "JO", "LB", "AE", "PK"}}
EXCL = {
    "rnb": ["rock", "classic rock", "country", "charts", "top 40", "africa", "african", "uganda", "afrobeat"],
    "hiphop": ["rock", "alternative", "metal", "indie", "lounge", "africa", "african", "uganda", "arabic"],
    "techno": ["pop", "charts", "top 40", "hits", "schlager"],
    "house": ["pop", "charts", "top 40", "hits", "schlager"],
    "trance": ["pop", "charts", "top 40", "hits"],
    "drum-and-bass": ["pop", "charts", "top 40"],
    "dubstep": ["pop", "charts", "top 40", "news", "talk", "house", "lounge", "hits"],
    "sokiu-muzika": ["news", "talk", "schlager", "religious", "rock", "folk", "arabic", "80s", "oldies", "retro", "latin"],
    "elektronine-muzika": ["news", "talk", "schlager", "religious", "pop", "top 40", "rock", "latin", "reggaeton", "russian"],
    "lofi": ["news", "talk", "malayalam", "indian", "bollywood"],
    "chill": ["news", "talk", "classic rock", "rock"],
    "ambient": ["news", "talk", "pop", "rock", "hits", "religious", "erotic", "jazz"],
    "dziazas": ["news", "talk", "rock", "pop"],
    "bliuzas": ["news", "talk", "pop", "top 40", "metal", "country", "soft rock", "pop rock"],
    "klasika": ["pop", "hits", "dance", "arabic", "arabic music", "persian", "iranian", "oriental", "rock", "religious", "news", "talk", "top 40", "quran", "islamic", "traditional", "folk", "world music", "world", "turkish", "classic hits", "oldies", "classic rock"],
    "soundtrack": ["news", "talk", "religious", "pop", "top 40", "christmas", "kids", "children"],
    "rokas": ["news", "talk", "pop", "hits", "top 40", "schlager", "metal", "heavy metal"],
    "alternatyvi-muzika": ["news", "talk", "schlager", "metal", "heavy metal", "top 40", "religious", "80s", "greek", "neue deutsche welle"],
    "punk": ["news", "talk", "pop", "top 40", "religious", "classic rock", "folk"],
    "metalas": ["pop", "hits", "news"],
    "country": ["news", "talk", "religious", "christian", "gospel", "pop", "top 40", "sertanejo", "chillwave"],
    "folk": ["news", "talk", "religious", "christian", "pop", "top 40", "schlager", "dance", "arabic", "quran", "islamic", "turkish", "indian", "bollywood", "volksmusik", "blasmusik", "heimat", "polka", "jazz", "lounge"],
    "regis": ["news", "talk", "pop", "top 40"],
    "lotynu": ["news", "talk", "religious"],
    "reggaeton": ["news", "talk", "religious", "rock"],
    "funk": ["news", "talk", "rock", "metal", "religious", "brazilian funk", "funk carioca", "baile funk", "60s", "oldies"],
    "disco": ["news", "talk", "religious", "rock", "metal", "schlager", "deep house", "lounge"],
    "afrobeat": ["news", "talk", "religious", "christian", "gospel"],
    "kpop": ["news", "talk", "religious"],
    "pop": ["news", "talk", "religious", "christian", "metal", "schlager", "folk", "arabic", "indian", "bollywood", "country", "kpop", "k-pop", "70s", "80s", "90s", "oldies", "retro", "persian", "chinese", "classic rock", "alternative", "indie"],
    "80-uju-hitai": ["news", "talk", "religious", "country", "schlager", "classic rock", "90s", "70s"],
    "90-uju-hitai": ["news", "talk", "religious", "country", "schlager", "classic rock", "slow rock", "80s", "70s"],
    "2000-uju-hitai": ["news", "talk", "religious", "country", "schlager", "classic rock", "80s", "70s"],
    "senieji-hitai": ["news", "talk", "religious", "schlager", "80s", "90s", "2000s", "indian", "bollywood", "chinese"],
    "kaledine-muzika": ["news", "talk"],
}

STYLES = [
    ("pop", "Pop muzika", ["pop", "top 40", "pop music"]),
    ("sokiu-muzika", "Šokių muzika", ["dance", "eurodance", "edm", "electronic dance music"]),
    ("elektronine-muzika", "Elektroninė muzika", ["electronic", "electronica", "electro"]),
    ("house", "House", ["house", "deep house", "tech house"]),
    ("techno", "Techno", ["techno", "minimal techno"]),
    ("trance", "Trance", ["trance", "progressive trance", "uplifting trance"]),
    ("drum-and-bass", "Drum & bass", ["drum and bass", "drum & bass", "dnb", "drum n bass"]),
    ("dubstep", "Dubstep", ["dubstep", "bass music", "brostep"]),
    ("hiphop", "Hip-hop ir repas", ["hip hop", "hip-hop", "hiphop", "rap"]),
    ("rnb", "RnB ir soul", ["rnb", "r&b", "soul", "rhythm and blues"]),
    ("funk", "Funk", ["funk", "funky"]),
    ("disco", "Disco", ["disco", "italo disco", "nu disco", "disco funk"]),
    ("afrobeat", "Afrobeat", ["afrobeat", "afrobeats", "afro"]),
    ("regis", "Regis", ["reggae", "dub", "ska"]),
    ("reggaeton", "Reggaeton", ["reggaeton", "urbano latino", "dembow"]),
    ("lotynu", "Lotynų muzika", ["latin", "salsa", "latino", "bachata", "cumbia"]),
    ("kpop", "K-pop", ["k-pop", "kpop", "korean pop"]),
    ("80-uju-hitai", "80-ųjų hitai", ["80s", "80er", "80's", "1980s"]),
    ("90-uju-hitai", "90-ųjų hitai", ["90s", "90er", "90's", "1990s"]),
    ("2000-uju-hitai", "2000-ųjų hitai", ["2000s", "00s", "2000er", "00er"]),
    ("senieji-hitai", "Senieji hitai", ["oldies", "60s", "70s", "golden oldies"]),
    ("rokas", "Rokas", ["rock", "classic rock", "hard rock"]),
    ("alternatyvi-muzika", "Indie ir alternatyvi muzika", ["indie", "alternative", "alternative rock", "indie rock"]),
    ("punk", "Pankrokas", ["punk", "punk rock", "pop punk", "hardcore punk"]),
    ("metalas", "Metalas", ["metal", "heavy metal"]),
    ("bliuzas", "Bliuzas", ["blues", "blues rock", "delta blues"]),
    ("country", "Kantri muzika", ["country", "classic country", "americana", "bluegrass"]),
    ("folk", "Folk muzika", ["folk", "folk rock", "acoustic", "singer-songwriter"]),
    ("chill", "Chill ir lounge", ["chillout", "chill", "lounge", "downtempo"]),
    ("lofi", "Lo-fi", ["lofi", "lo-fi", "lo fi", "chillhop"]),
    ("ambient", "Ambient", ["ambient", "dark ambient", "space music", "drone"]),
    ("dziazas", "Džiazas", ["jazz", "smooth jazz"]),
    ("klasika", "Klasikinė muzika", ["classical", "classical music"]),
    ("soundtrack", "Filmų muzika", ["soundtrack", "soundtracks", "film music", "movie soundtracks", "filmmusik", "score"]),
    ("kaledine-muzika", "Kalėdinė muzika", ["christmas", "christmas music", "xmas", "weihnachten", "holiday"]),
]

CC = {"DE": "Vokietija", "US": "JAV", "GB": "Jungtinė Karalystė", "FR": "Prancūzija", "NL": "Nyderlandai", "IT": "Italija", "ES": "Ispanija",
      "PL": "Lenkija", "CH": "Šveicarija", "AT": "Austrija", "BE": "Belgija", "CA": "Kanada", "BR": "Brazilija", "GR": "Graikija", "UA": "Ukraina",
      "LV": "Latvija", "EE": "Estija", "LT": "Lietuva", "SE": "Švedija", "NO": "Norvegija", "FI": "Suomija", "DK": "Danija", "CZ": "Čekija",
      "HU": "Vengrija", "RO": "Rumunija", "BG": "Bulgarija", "PT": "Portugalija", "IE": "Airija", "AU": "Australija", "NZ": "Naujoji Zelandija",
      "MX": "Meksika", "AR": "Argentina", "CO": "Kolumbija", "CU": "Kuba", "JP": "Japonija", "KR": "Pietų Korėja", "JM": "Jamaika", "TR": "Turkija",
      "RS": "Serbija", "HR": "Kroatija", "SK": "Slovakija", "SI": "Slovėnija", "LU": "Liuksemburgas", "IS": "Islandija", "CL": "Čilė", "PE": "Peru",
      "VE": "Venesuela", "DO": "Dominikos Respublika", "PR": "Puerto Rikas", "ZA": "Pietų Afrika", "IN": "Indija", "IL": "Izraelis", "CY": "Kipras",
      "MT": "Malta", "MC": "Monakas", "AD": "Andora", "TH": "Tailandas", "SG": "Singapūras", "EC": "Ekvadoras", "UY": "Urugvajus", "PA": "Panama", "MA": "Marokas", "TN": "Tunisas", "IR": "Iranas", "KG": "Kirgizija",
      "AL": "Albanija", "MY": "Malaizija", "AE": "Jungtiniai Arabų Emyratai", "NC": "Naujoji Kaledonija", "BO": "Bolivija", "UG": "Uganda", "CR": "Kosta Rika",
      "GT": "Gvatemala", "HN": "Hondūras", "SV": "Salvadoras", "NI": "Nikaragva", "PY": "Paragvajus", "PH": "Filipinai", "ID": "Indonezija", "CN": "Kinija", "TW": "Taivanas",
      "HK": "Honkongas", "EG": "Egiptas", "NG": "Nigerija", "KE": "Kenija", "GH": "Gana", "BA": "Bosnija ir Hercegovina", "MK": "Šiaurės Makedonija", "ME": "Juodkalnija", "MD": "Moldova", "GE": "Sakartvelas", "AM": "Armėnija", "AZ": "Azerbaidžanas", "KZ": "Kazachstanas"}

AUDIO = ("audio/", "application/ogg", "application/octet-stream", "video/mp2t")


API_FAIL = [0]


def api(path, params):
    for attempt in range(3):
        for base in SERVERS:
            try:
                r = requests.get(base + path, params=params, headers=UA, timeout=25)
                if r.ok:
                    return r.json()
            except Exception as e:
                print("API klaida", base, type(e).__name__)
        time.sleep(10)
    API_FAIL[0] += 1
    return []


def clean(s):
    s = (s or "").replace("​", "").replace("_", " ")
    s = re.sub(r"\((?:\d+\s*k(?:bps)?\s*)?(?:mp3|aac\+?|ogg)?\)", "", s, flags=re.I)
    s = re.sub(r"\b\d{2,3}\s*k(?:bps)?\b", "", s, flags=re.I)
    s = re.sub(r"\((?:low|high) quality\)", "", s, flags=re.I)
    s = re.sub(r"^[#\s*.\-|]+", "", s)
    s = re.sub(r"\s+", " ", s).strip(" -|@#*.")
    return s[:60]


def relevant(s, slug, tags):
    st = [t.strip().lower() for t in (s.get("tags") or "").split(",") if t.strip()]
    if not st or len(st) > 15:
        return False
    hit = [i for i, t in enumerate(st) if t in tags]
    name = (s.get("name") or "").lower()
    if not hit:
        return False
    kws = NAMEKW.get(slug, []) + list(tags)
    named = any(re.search(r"(?<![a-z0-9])" + re.escape(k), name) for k in kws)
    if slug == "klasika" and "rock" in name:
        return False
    if named:
        s["_tier"] = 0
    elif hit[0] == 0 and len(st) <= 5:
        s["_tier"] = 1
    else:
        return False
    cc = (s.get("countrycode") or "").upper()
    if cc in FAR and slug not in FAR_OK:
        return False
    nr = NAMEREQ.get(slug)
    if nr and not any(k in name for k in nr):
        return False
    if any(b in name for b in NAME_BLOCK):
        return False
    if (s.get("countrycode") or "").upper() in CC_BLOCK.get(slug, set()):
        return False
    req = KEYREQ.get(slug)
    if req and not any(k in name or any(k in x for x in st) for k in req):
        return False
    bad = EXCL.get(slug, [])
    if any(t in bad for t in st):
        return False
    return True


def check(url):
    try:
        with requests.get(url, headers=UA, stream=True, timeout=(6, 8), allow_redirects=True) as r:
            if r.status_code != 200 or not r.url.startswith("https://"):
                return None
            ct = (r.headers.get("content-type") or "").lower()
            if ct and not ct.startswith(AUDIO) and "mpeg" not in ct and "aac" not in ct:
                return None
            got = 0
            t0 = time.time()
            for chunk in r.iter_content(4096):
                got += len(chunk)
                if got >= 8192 or time.time() - t0 > 8:
                    break
            return r.url if got >= 4096 else None
    except Exception:
        return None


def grab(url, cap, kinds):
    t0 = time.time()
    try:
        with requests.get(url, headers=UA, stream=True, timeout=(5, 6), allow_redirects=True) as r:
            if not r.ok:
                return None, ""
            ct = (r.headers.get("content-type") or "").lower()
            if ct and not any(k in ct for k in kinds):
                return None, ""
            buf = b""
            for chunk in r.iter_content(16384):
                buf += chunk
                if len(buf) > cap or time.time() - t0 > 10:
                    return None, ""
            return buf, r.url
    except Exception:
        return None, ""


def fetch_img(url):
    try:
        data, _ = grab(url, 900000, ("image", "octet-stream", "icon"))
        if not data or len(data) < 200:
            return None
        im = Image.open(io.BytesIO(data))
        if getattr(im, "format", "") == "ICO":
            try:
                im.size = max(im.info.get("sizes") or [im.size])
            except Exception:
                pass
        im = im.convert("RGBA")
        if min(im.size) < 48:
            return None
        ex = im.convert("L").getextrema()
        if ex[1] - ex[0] < 12:
            return None
        return im
    except Exception:
        return None


def page_icons(home):
    if not home or not home.startswith("http"):
        return []
    data, final = grab(home, 600000, ("html", "xml"))
    if not data:
        return []
    doc = data.decode("utf-8", "ignore")
    out = []
    for tag in re.findall(r"<(?:link|meta)\b[^>]*>", doc, flags=re.I):
        low = tag.lower()
        m = re.search(r"(?:href|content)\s*=\s*[\"']([^\"']+)", tag, flags=re.I)
        if not m:
            continue
        u = urljoin(final, html.unescape(m.group(1)))
        if not u.startswith("http"):
            continue
        if "apple-touch-icon" in low:
            out.append((0, u))
        elif re.search(r"rel\s*=\s*[\"'][^\"']*icon", low):
            sz = re.search(r"sizes\s*=\s*[\"'](\d+)", low)
            out.append((1 if sz and int(sz.group(1)) >= 96 else 3, u))
        elif "og:image" in low or "twitter:image" in low:
            out.append((2, u))
    out.sort(key=lambda x: x[0])
    seen, res = set(), []
    for _, u in out:
        if u not in seen:
            seen.add(u)
            res.append(u)
    return res[:5]


def logo(uuid, fav, home):
    name = uuid.replace("-", "")[:14] + ".webp"
    path = os.path.join(LOGOS, name)
    tries = []
    if fav and fav.startswith("http"):
        tries.append(fav)
    tries += page_icons(home)
    host = urlparse(home or "").netloc
    if host:
        tries.append("https://t1.gstatic.com/faviconV2?client=SOCIAL&type=FAVICON&fallback_opts=TYPE,SIZE,URL&size=128&url=https://" + host)
    im = None
    for u in tries:
        im = fetch_img(u)
        if im is not None:
            break
    if im is None:
        return ""
    w, h = im.size
    if w / h > 2.6 or h / w > 2.6:
        return ""
    k = 112 / max(w, h)
    im = im.resize((max(1, round(w * k)), max(1, round(h * k))), Image.LANCZOS)
    bg = Image.new("RGBA", (128, 128), (255, 255, 255, 255))
    bg.paste(im, ((128 - im.width) // 2, (128 - im.height) // 2), im)
    buf = io.BytesIO()
    bg.convert("RGB").save(buf, "WEBP", quality=80, method=6)
    data = buf.getvalue()
    old = open(path, "rb").read() if os.path.exists(path) else b""
    if old != data:
        open(path, "wb").write(data)
    return name


def main():
    os.makedirs(LOGOS, exist_ok=True)
    prev_styles = {}
    if os.path.exists(OUT):
        try:
            prev_styles = {x["slug"]: x for x in json.load(open(OUT, encoding="utf-8")).get("styles", [])}
        except Exception:
            prev_styles = {}
    seen = set()
    out = []
    for slug, name, tags in STYLES:
        cand = {}
        for t in tags:
            rows = api("/json/stations/search", {"tag": t, "tagExact": "true", "hidebroken": "true", "order": "clickcount", "reverse": "true", "limit": 120})
            for s in rows:
                u = s.get("stationuuid")
                if not u or u in cand:
                    continue
                if (s.get("countrycode") or "").upper() in SKIP_CC:
                    continue
                if not relevant(s, slug, tags):
                    continue
                if str(s.get("lastcheckok")) != "1":
                    continue
                codec = (s.get("codec") or "").upper()
                if codec not in ("MP3", "AAC", "AAC+"):
                    continue
                br = int(s.get("bitrate") or 0)
                if 0 < br < 64:
                    continue
                cand[u] = s
        ranked = sorted(cand.values(), key=lambda s: (-s.get("_tier", 1), int(s.get("clickcount") or 0) * 3 + int(s.get("votes") or 0)), reverse=True)
        pool, names = [], set()
        for s in ranked[:CAND]:
            nm = clean(s.get("name"))
            key = re.sub(r"[^a-z0-9]", "", nm.lower())
            if not nm or key in names:
                continue
            urls = []
            for u in (s.get("url_resolved"), s.get("url")):
                if u and u.startswith("https://") and u not in urls:
                    urls.append(u)
            if not urls:
                continue
            names.add(key)
            pool.append((s, nm, urls))
        with ThreadPoolExecutor(16) as ex:
            checked = list(ex.map(lambda t: [g for g in (check(u) for u in t[2]) if g], pool))
        good = [(t[0], t[1], g) for t, g in zip(pool, checked) if g][:MAX]
        with ThreadPoolExecutor(12) as ex:
            logos = list(ex.map(lambda t: logo(t[0]["stationuuid"], t[0].get("favicon") or "", t[0].get("homepage") or ""), good))
        picked = []
        for (s, nm, g), lg in zip(good, logos):
            uuid = s["stationuuid"]
            cc = (s.get("countrycode") or "").upper()
            picked.append({
                "id": uuid.replace("-", "")[:14],
                "name": nm,
                "url": g[0],
                "alt": g[1] if len(g) > 1 and g[1] != g[0] else "",
                "cc": cc,
                "country": CC.get(cc, s.get("country") or ""),
                "codec": (s.get("codec") or "").upper(),
                "br": int(s.get("bitrate") or 0),
                "home": s.get("homepage") or "",
                "logo": lg,
                "tier": s.get("_tier", 1),
            })
        picked.sort(key=lambda p: (p["tier"], 0 if p["logo"] else 1))
        for p in picked:
            if p["logo"]:
                seen.add(p["logo"])
        print(slug, "kandidatu:", len(cand), "atrinkta:", len(picked), "su logo:", sum(1 for p in picked if p["logo"]))
        old = prev_styles.get(slug)
        if len(picked) < MIN and old and len(old.get("stations", [])) >= MIN and len(picked) < len(old["stations"]) // 2:
            print(slug, "- paliekamas ankstesnis sarasas")
            picked = old["stations"]
            for p in picked:
                if p.get("logo"):
                    seen.add(p["logo"])
        out.append({"slug": slug, "name": name, "on": len(picked) >= MIN, "stations": picked})
    if API_FAIL[0] > 5:
        print("Per daug API klaidu, failai nekeiciami")
        sys.exit(0)
    for f in os.listdir(LOGOS):
        if f not in seen:
            os.remove(os.path.join(LOGOS, f))
    body = {"v": 2, "styles": out}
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
    print("Atnaujinta", sig)


if __name__ == "__main__":
    main()
