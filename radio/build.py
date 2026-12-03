import hashlib, io, json, os, re, sys, time
import requests
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "stiliai.json")
LOGOS = os.path.join(HERE, "logos")
UA = {"User-Agent": "infolaikas.lt-radijas/1.0 (+https://infolaikas.lt/radijas/)"}
SERVERS = ["https://de1.api.radio-browser.info", "https://fi1.api.radio-browser.info", "https://nl1.api.radio-browser.info", "https://de2.api.radio-browser.info"]
MAX, MIN, CAND = 20, 8, 45
SKIP_CC = {"RU", "BY", "LT"}
NAME_BLOCK = ["uganda", "iran", "maroc", "morocco", "quran", "coran", "islam", "radio rmf"]
KEYREQ = {
    "klasika": ["klassik", "classical", "classic fm", "opera", "orchestra", "symphon", "piano", "baroque", "classica", "classique", "klasyczn", "klassisk", "mozart", "bach", "beethoven", "chamber"],
}
CC_BLOCK = {"klasika": {"IR", "MA", "TN", "TR", "EG", "SA", "DZ", "IQ", "SY", "JO", "LB", "AE", "PK"}}
EXCL = {
    "rnb": ["rock", "classic rock", "country", "charts", "top 40", "africa", "african", "uganda", "afrobeat"],
    "hiphop": ["rock", "alternative", "metal", "indie", "lounge", "africa", "african", "uganda", "arabic"],
    "techno": ["pop", "charts", "top 40", "hits", "schlager"],
    "house": ["pop", "charts", "top 40", "hits", "schlager"],
    "trance": ["pop", "charts", "top 40", "hits"],
    "drum-and-bass": ["pop", "charts", "top 40"],
    "lofi": ["news", "talk", "malayalam", "indian", "bollywood"],
    "chill": ["news", "talk", "classic rock", "rock"],
    "dziazas": ["news", "talk", "rock", "pop"],
    "klasika": ["pop", "hits", "dance", "arabic", "arabic music", "persian", "iranian", "oriental", "rock", "religious", "news", "talk", "top 40", "quran", "islamic", "traditional", "folk", "world music", "world", "turkish", "classic hits", "oldies", "classic rock"],
    "rokas": ["news", "talk", "pop", "hits", "top 40", "schlager", "metal", "heavy metal"],
    "metalas": ["pop", "hits", "news"],
    "regis": ["news", "talk", "pop", "top 40"],
    "lotynu": ["news", "talk", "religious"],
    "80-90": ["news", "talk"],
}

STYLES = [
    ("rnb", "RnB ir soul", ["rnb", "r&b", "soul", "rhythm and blues"]),
    ("hiphop", "Hip-hop ir repas", ["hip hop", "hip-hop", "hiphop", "rap"]),
    ("techno", "Techno", ["techno", "minimal techno"]),
    ("house", "House", ["house", "deep house", "tech house"]),
    ("trance", "Trance", ["trance", "progressive trance", "uplifting trance"]),
    ("drum-and-bass", "Drum & bass", ["drum and bass", "drum & bass", "dnb", "drum n bass"]),
    ("lofi", "Lo-fi", ["lofi", "lo-fi", "lo fi", "chillhop"]),
    ("chill", "Chill ir lounge", ["chillout", "chill", "lounge", "downtempo"]),
    ("dziazas", "Džiazas", ["jazz", "smooth jazz"]),
    ("klasika", "Klasikinė muzika", ["classical", "classical music"]),
    ("rokas", "Rokas", ["rock", "classic rock", "alternative rock"]),
    ("metalas", "Metalas", ["metal", "heavy metal"]),
    ("regis", "Regis", ["reggae", "dub", "ska"]),
    ("lotynu", "Lotynų muzika", ["latin", "salsa", "reggaeton", "latino"]),
    ("80-90", "80-ųjų ir 90-ųjų hitai", ["80s", "90s"]),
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


def api(path, params):
    for base in SERVERS:
        try:
            r = requests.get(base + path, params=params, headers=UA, timeout=25)
            if r.ok:
                return r.json()
        except Exception as e:
            print("API klaida", base, e)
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
    if hit[0] > 3 and not any(t in name for t in tags):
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
            for chunk in r.iter_content(4096):
                got += len(chunk)
                if got >= 8192:
                    break
            return r.url if got >= 4096 else None
    except Exception:
        return None


def logo(uuid, url):
    if not url or not url.startswith("http"):
        return ""
    name = uuid.replace("-", "")[:14] + ".webp"
    path = os.path.join(LOGOS, name)
    try:
        r = requests.get(url, headers=UA, timeout=8)
        if not r.ok or len(r.content) > 600000 or len(r.content) < 200:
            return ""
        im = Image.open(io.BytesIO(r.content))
        im = im.convert("RGBA")
        if min(im.size) < 32:
            return ""
        im.thumbnail((128, 128))
        bg = Image.new("RGBA", (128, 128), (255, 255, 255, 255))
        bg.paste(im, ((128 - im.width) // 2, (128 - im.height) // 2), im)
        buf = io.BytesIO()
        bg.convert("RGB").save(buf, "WEBP", quality=78, method=6)
        data = buf.getvalue()
        old = open(path, "rb").read() if os.path.exists(path) else b""
        if old != data:
            open(path, "wb").write(data)
        return name
    except Exception:
        return ""


def main():
    os.makedirs(LOGOS, exist_ok=True)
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
        ranked = sorted(cand.values(), key=lambda s: (int(s.get("clickcount") or 0) * 3 + int(s.get("votes") or 0)), reverse=True)
        picked, names = [], set()
        for s in ranked[:CAND * 2]:
            if len(picked) >= MAX:
                break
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
            good = [g for g in (check(u) for u in urls) if g]
            if not good:
                continue
            names.add(key)
            uuid = s["stationuuid"]
            cc = (s.get("countrycode") or "").upper()
            picked.append({
                "id": uuid.replace("-", "")[:14],
                "name": nm,
                "url": good[0],
                "alt": good[1] if len(good) > 1 and good[1] != good[0] else "",
                "cc": cc,
                "country": CC.get(cc, s.get("country") or ""),
                "codec": (s.get("codec") or "").upper(),
                "br": int(s.get("bitrate") or 0),
                "home": s.get("homepage") or "",
                "logo": logo(uuid, s.get("favicon") or ""),
            })
            time.sleep(0.2)
        for p in picked:
            if p["logo"]:
                seen.add(p["logo"])
        print(slug, "kandidatu:", len(cand), "atrinkta:", len(picked))
        out.append({"slug": slug, "name": name, "on": len(picked) >= MIN, "stations": picked})
    for f in os.listdir(LOGOS):
        if f not in seen:
            os.remove(os.path.join(LOGOS, f))
    body = {"v": 1, "styles": out}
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
