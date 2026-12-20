import json
import glob, math, os, re, time, unicodedata, difflib
import requests
from shapely.geometry import LineString, Point, shape
from shapely.ops import polygonize, unary_union, linemerge
from shapely.strtree import STRtree
from shapely.prepared import prep

D = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(D, 'cache')
os.makedirs(CACHE, exist_ok=True)
UA = {'User-Agent': 'infolaikas-places/1.0 (https://infolaikas.lt)'}
WD = 'https://query.wikidata.org/sparql'
OP = ['https://overpass-api.de/api/interpreter', 'https://maps.mail.ru/osm/tools/overpass/api/interpreter', 'https://overpass.private.coffee/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']
NOW = int(time.time())
T0 = time.time()
GEO_LEFT = [0]
LOG = []


def log(*a):
    s = ' '.join(str(x) for x in a)
    print(s, flush=True)
    LOG.append(s)


def cache_load(n):
    p = os.path.join(CACHE, n + '.json')
    try:
        return json.load(open(p, encoding='utf-8'))
    except Exception:
        return {}


def cache_save(n, d):
    json.dump(d, open(os.path.join(CACHE, n + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))


def wd(q, tries=5):
    for i in range(tries):
        try:
            r = requests.post(WD, data={'query': q, 'format': 'json'}, headers=UA, timeout=180)
            if r.status_code == 200:
                return r.json()['results']['bindings']
            log('wikidata', r.status_code)
        except Exception as e:
            log('wikidata klaida', e)
        time.sleep(15 * (i + 1))
    raise SystemExit('Wikidata nepasiekiama')


def op(q, tries=6):
    for i in range(tries):
        for u in OP:
            try:
                r = requests.post(u, data={'data': q}, headers=UA, timeout=400)
                if r.status_code == 200:
                    return r.json().get('elements', [])
                log('overpass', u, r.status_code)
            except Exception as e:
                log('overpass klaida', u, e)
            time.sleep(10)
        time.sleep(60 * (i + 1))
    raise SystemExit('Overpass nepasiekiamas')


def api(url, params, tries=4):
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=60)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:
                return None
        except Exception:
            pass
        time.sleep(5 * (i + 1))
    return None


def hav(a, b, c, d):
    p = math.pi / 180
    x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))


def fold(s):
    s = unicodedata.normalize('NFKD', s.lower())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return s


def slugify(s):
    s = re.sub(r'[^a-z0-9]+', '-', fold(s)).strip('-')
    return s[:80].strip('-')


STOP = {'apzvalgos', 'bokstas', 'aiksteles', 'aikstele', 'piliakalnis', 'dvaras', 'dvaro', 'sodyba', 'muziejus', 'baznycia', 'paminklas', 'akmuo', 'azuolas', 'pusis', 'parkas', 'sv', 'svc', 'svento', 'sventosios', 'svenciausios', 'buv', 'kalnas', 'vadinamas', 'su', 'ir', 'ka', 'kopa', 'takas', 'pazintinis'}


def nkey(s):
    s = re.sub(r'[^a-z0-9 ]+', ' ', fold(s))
    return ' '.join(w for w in s.split() if w not in STOP) or s.strip()


def same_name(a, b):
    a, b = fold(a), fold(b)
    a2, b2 = re.sub(r'[^a-z0-9]+', ' ', a).strip(), re.sub(r'[^a-z0-9]+', ' ', b).strip()
    if a2 == b2:
        return True
    ka, kb = nkey(a), nkey(b)
    if ka and kb and ka == kb and len(ka) >= 4:
        return True
    if len(a2) >= 6 and len(b2) >= 6 and (a2 in b2 or b2 in a2):
        return True
    return difflib.SequenceMatcher(None, a2, b2).ratio() >= 0.86


class Grid:
    def __init__(self, cell=0.02):
        self.c, self.g = cell, {}

    def k(self, la, lo):
        return (int(la / self.c), int(lo / self.c))

    def add(self, la, lo, v):
        self.g.setdefault(self.k(la, lo), []).append((la, lo, v))

    def near(self, la, lo, km):
        r = int(km / (111 * self.c)) + 1
        i, j = self.k(la, lo)
        out = []
        for a in range(i - r, i + r + 1):
            for b in range(j - r, j + r + 1):
                for x in self.g.get((a, b), ()):
                    d = hav(la, lo, x[0], x[1])
                    if d <= km:
                        out.append((d, x[2]))
        out.sort(key=lambda t: t[0])
        return out


TYPES = json.load(open(os.path.join(D, 'types.json'), encoding='utf-8'))
ORDER = [t['slug'] for t in TYPES['types']]
RANK = {s: i for i, s in enumerate(ORDER)}
TW = {t['slug']: t.get('w', 5) for t in TYPES['types']}
MUNIS = TYPES['munis']
RESERVED = set(ORDER) | {'marsrutai', 'zemelapis', 'salia-manes', 'paieska'}


def better_type(a, b):
    if a == 'kitos':
        return b
    if b == 'kitos':
        return a
    return a if RANK.get(a, 99) <= RANK.get(b, 99) else b


def wd_items():
    items = {}
    for t in TYPES['types']:
        for q in t.get('wd', []):
            rows = wd('''SELECT ?i (SAMPLE(?l) AS ?lab) (SAMPLE(?c) AS ?co) (SAMPLE(?im) AS ?img) (SAMPLE(?art) AS ?wiki)
              (SAMPLE(?herL) AS ?her) (SAMPLE(?t) AS ?inc) (SAMPLE(?pr) AS ?prec) (SAMPLE(?h) AS ?hei) (SAMPLE(?web) AS ?site)
              (SAMPLE(?cat) AS ?ccat) (SAMPLE(?sl) AS ?links) (SAMPLE(?protL) AS ?prot) (SAMPLE(?osmr) AS ?osm) WHERE {
              ?i wdt:P31/wdt:P279* wd:%s; wdt:P17 wd:Q37; wdt:P625 ?c.
              OPTIONAL { ?i rdfs:label ?l FILTER(lang(?l)='lt') }
              OPTIONAL { ?i wdt:P18 ?im }
              OPTIONAL { ?art schema:about ?i; schema:isPartOf <https://lt.wikipedia.org/> }
              OPTIONAL { ?i wdt:P1435 ?hh. ?hh rdfs:label ?herL FILTER(lang(?herL)='lt') }
              OPTIONAL { ?i p:P571/psv:P571 [ wikibase:timeValue ?t; wikibase:timePrecision ?pr ] }
              OPTIONAL { ?i wdt:P2048 ?h }
              OPTIONAL { ?i wdt:P856 ?web }
              OPTIONAL { ?i wdt:P373 ?cat }
              OPTIONAL { ?i wikibase:sitelinks ?sl }
              OPTIONAL { ?i wdt:P3018 ?pp. ?pp rdfs:label ?protL FILTER(lang(?protL)='lt') }
              OPTIONAL { ?i wdt:P402 ?osmr }
            } GROUP BY ?i''' % q)
            n = 0
            for r in rows:
                v = lambda k: r[k]['value'] if k in r else ''
                name = v('lab')
                m = re.match(r'Point\(([-\d.]+) ([-\d.]+)\)', v('co'))
                if not name or not m:
                    continue
                qid = v('i').rsplit('/', 1)[1]
                o = items.get(qid)
                if o:
                    o['t'] = better_type(o['t'], t['slug'])
                    continue
                o = {'id': qid, 'wd': qid, 'n': name, 't': t['slug'], 'lat': round(float(m.group(2)), 6), 'lon': round(float(m.group(1)), 6), 'osm': []}
                if v('img'):
                    o['_file'] = requests.utils.unquote(v('img').rsplit('/', 1)[1]).replace('_', ' ')
                if v('wiki'):
                    o['_wiki'] = requests.utils.unquote(v('wiki').rsplit('/', 1)[1]).replace('_', ' ')
                if v('her'):
                    o['her'] = v('her')
                if v('inc') and v('prec') and int(v('prec')) >= 9:
                    y = int(re.match(r'-?\d+', v('inc')).group(0))
                    if 0 < y <= 2100:
                        o['inc'] = y
                if v('hei'):
                    try:
                        h = float(v('hei'))
                        if 0 < h < 500:
                            o['h'] = round(h, 1)
                    except ValueError:
                        pass
                if v('site'):
                    o['web'] = v('site')
                if v('ccat'):
                    o['_cat'] = v('ccat')
                if v('links'):
                    o['sl'] = int(v('links'))
                if v('prot'):
                    o['prot'] = v('prot')
                if v('osm'):
                    o['osm'].append('r' + v('osm'))
                items[qid] = o
                n += 1
            log('wikidata', t['slug'], q, n)
            time.sleep(2)
    return items


def osm_type(tg):
    for t in TYPES['types']:
        for rule in t.get('osm', []):
            ok = True
            for k, val in rule.items():
                if k == 'name~':
                    if not re.search(val, fold(tg.get('name', ''))):
                        ok = False
                elif val == '*':
                    if k not in tg:
                        ok = False
                elif tg.get(k) != val:
                    ok = False
            if ok:
                return t['slug']
    return None


def osm_items():
    sels = []
    for t in TYPES['types']:
        for rule in t.get('osm', []):
            s = ''.join('["%s"]' % k if v == '*' else '["%s"="%s"]' % (k, v) for k, v in rule.items() if k != 'name~')
            sels.append('nwr' + s + '["name"](area.a);')
    sels = sorted(set(sels))
    els = op('[out:json][timeout:600];area["ISO3166-1"="LT"][admin_level=2]->.a;(' + ''.join(sels) + ');out tags center;')
    out = []
    for e in els:
        tg = e.get('tags', {})
        t = osm_type(tg)
        if not t:
            continue
        c = e.get('center') or {'lat': e.get('lat'), 'lon': e.get('lon')}
        if c.get('lat') is None:
            continue
        out.append({'oid': e['type'][0] + str(e['id']), 'tags': tg, 't': t, 'lat': round(c['lat'], 6), 'lon': round(c['lon'], 6)})
    log('osm objektai', len(out))
    return out


def trails():
    els = op('[out:json][timeout:600];area["ISO3166-1"="LT"][admin_level=2]->.a;rel["route"="hiking"]["name"](area.a);out body geom;')
    out = []
    for e in els:
        lines = []
        for m in e.get('members', []):
            g = m.get('geometry')
            if m.get('type') == 'way' and g and len(g) > 1:
                lines.append(LineString([(p['lon'], p['lat']) for p in g]))
        if not lines:
            continue
        mg = linemerge(lines)
        km = 0.0
        parts = list(mg.geoms) if hasattr(mg, 'geoms') else [mg]
        for ln in parts:
            cs = list(ln.coords)
            km += sum(hav(cs[i][1], cs[i][0], cs[i + 1][1], cs[i + 1][0]) for i in range(len(cs) - 1))
        if km < 0.3 or km > 80:
            continue
        simp = []
        for ln in parts:
            s = ln.simplify(0.0002)
            simp.append([[round(y, 5), round(x, 5)] for x, y in s.coords])
        p0 = parts[0].coords[0]
        tg = e.get('tags', {})
        tg.setdefault('route', 'hiking')
        out.append({'oid': 'r' + str(e['id']), 'tags': tg, 't': 'pazintiniai-takai', 'lat': round(p0[1], 6), 'lon': round(p0[0], 6), 'trail': simp, 'km': round(km, 1)})
    log('takai', len(out))
    return out


def boundaries(suffix):
    ids = [e['id'] for e in op('[out:json][timeout:300];area["ISO3166-1"="LT"][admin_level=2]->.a;rel["boundary"="administrative"]["name"~"%s$"](area.a);out ids;' % suffix)]
    log('ribu', suffix, len(ids))
    els = []
    for i in range(0, len(ids), 4):
        els += op('[out:json][timeout:300];rel(id:%s);out body geom;' % ','.join(str(x) for x in ids[i:i + 4]))
        time.sleep(2)
    out = []
    for e in els:
        outer, inner = [], []
        for m in e.get('members', []):
            g = m.get('geometry')
            if m.get('type') != 'way' or not g or len(g) < 2:
                continue
            ln = LineString([(p['lon'], p['lat']) for p in g])
            (inner if m.get('role') == 'inner' else outer).append(ln)
        po = unary_union(list(polygonize(unary_union(outer)))) if outer else None
        if po is None or po.is_empty:
            log('tuscia riba', e.get('tags', {}).get('name', ''), len(e.get('members', [])))
            continue
        if inner:
            pi = unary_union(list(polygonize(unary_union(inner))))
            if not pi.is_empty:
                po = po.difference(pi)
        out.append({'name': e['tags'].get('name', ''), 'geom': po})
    return out


def muni_key(name):
    f = fold(name)
    for m in MUNIS:
        g = fold(m['gen'])
        if m['k'] == 'r' and f.startswith(g + ' rajono'):
            return m
        if m['k'] == 'm' and f.startswith(g + ' miesto'):
            return m
        if m['k'] == 's' and f.startswith(g + ' savivaldybe'):
            return m
    return None


def county_slug(name):
    return slugify(name)


def points(sel):
    els = op('[out:json][timeout:600];area["ISO3166-1"="LT"][admin_level=2]->.a;(' + sel + ');out tags center qt;')
    out = []
    for e in els:
        c = e.get('center') or {'lat': e.get('lat'), 'lon': e.get('lon')}
        if c.get('lat') is not None:
            out.append((c['lat'], c['lon'], e.get('tags', {})))
    return out


def commons_meta(files):
    cache = cache_load('commons')
    need = [f for f in files if f not in cache or NOW - cache[f].get('at', 0) > 60 * 86400]
    log('commons uzklausu', len(need))
    for i in range(0, len(need), 40):
        chunk = need[i:i + 40]
        j = api('https://commons.wikimedia.org/w/api.php', {'action': 'query', 'prop': 'imageinfo', 'iiprop': 'url|extmetadata|mime|size', 'iiurlwidth': '1280', 'titles': '|'.join('File:' + f for f in chunk), 'format': 'json'})
        if not j:
            continue
        norm = {n['to']: n['from'] for n in j.get('query', {}).get('normalized', [])}
        for p in j.get('query', {}).get('pages', {}).values():
            title = p.get('title', '')
            src = norm.get(title, title)
            f = src[5:] if src.startswith('File:') else src
            ii = (p.get('imageinfo') or [{}])[0]
            em = ii.get('extmetadata', {})
            g = lambda k: re.sub(r'<[^>]+>', '', (em.get(k) or {}).get('value', '')).strip()
            cache[f] = {'at': NOW, 'url': ii.get('thumburl') or ii.get('url', ''), 'w': ii.get('thumbwidth') or ii.get('width', 0), 'h': ii.get('thumbheight') or ii.get('height', 0), 'mime': ii.get('mime', ''),
                        'page': ii.get('descriptionurl', ''), 'author': re.sub(r'\s+', ' ', g('Artist'))[:120], 'lic': g('LicenseShortName'), 'licurl': g('LicenseUrl')}
        time.sleep(0.5)
    cache_save('commons', cache)
    return cache


GEO_BAD = re.compile(r'(\.svg$|\.pdf$|\.tif|map|žemėlap|zemelap|herb|coat_of_arms|coat of arms|flag|vėliav|logo|schema|plan\b|diagram|location|locator)', re.I)


def bearing(la1, lo1, la2, lo2):
    y = math.sin(math.radians(lo2 - lo1)) * math.cos(math.radians(la2))
    x = math.cos(math.radians(la1)) * math.sin(math.radians(la2)) - math.sin(math.radians(la1)) * math.cos(math.radians(la2)) * math.cos(math.radians(lo2 - lo1))
    return int(round((math.degrees(math.atan2(y, x)) % 360) / 45)) % 8


def geo_photos(ents):
    cache = cache_load('geo')
    todo = [o for o in ents if (o['id'] not in cache or NOW - cache[o['id']].get('at', 0) > 120 * 86400)]
    log('geo paieska', len(todo))
    fails = 0
    for k, o in enumerate(todo):
        if time.time() - T0 > 110 * 60 or fails >= 25:
            GEO_LEFT[0] = len(todo) - k
            log('geo sustabdyta, liko', GEO_LEFT[0], 'klaidu is eiles', fails)
            break
        j = api('https://commons.wikimedia.org/w/api.php', {'action': 'query', 'list': 'geosearch', 'gscoord': '%s|%s' % (o['lat'], o['lon']), 'gsradius': '150', 'gsnamespace': '6', 'gslimit': '12', 'format': 'json'})
        res = []
        for g in ((j or {}).get('query', {}).get('geosearch', []) if j else []):
            t = g.get('title', '')
            if not t.startswith('File:') or GEO_BAD.search(t):
                continue
            res.append([t[5:], round(g.get('dist', 999))])
        if j is None:
            fails += 1
            time.sleep(10)
            continue
        fails = 0
        cache[o['id']] = {'at': NOW, 'r': res}
        if k % 200 == 199:
            cache_save('geo', cache)
            log('geo', k + 1, 'is', len(todo))
        time.sleep(0.15)
    cache_save('geo', cache)
    return cache


def geo_pick(o, cand):
    words = [w for w in re.findall(r'[a-z0-9]+', fold(o['n'])) if len(w) >= 4 and w not in ('poilsiaviete', 'stovyklaviete', 'piliakalnis', 'baznycia', 'papludimys', 'kitos', 'vieta', 'apzvalgos', 'aikstele', 'takas', 'pazintinis', 'parkas', 'dvaras', 'akmuo', 'muziejus')]
    near = (o.get('near') or [''])[0]
    nw = [w for w in re.findall(r'[a-z0-9]+', fold(near)) if len(w) >= 4]
    best = None
    for f, d in cand:
        ff = fold(f)
        name_hit = any(w[:6] in ff for w in words)
        near_hit = any(w[:6] in ff for w in nw)
        if name_hit and d <= 150:
            sc = 3
        elif near_hit and d <= 60:
            sc = 2
        elif d <= 25:
            sc = 1
        else:
            continue
        key = (sc, -d)
        if best is None or key > best[0]:
            best = (key, f)
    return best[1] if best else None


SETTLE = re.compile(r'^.{1,120}?\s[–-]\s+((?:[a-ząčęėįšųūž]+\s+){0,3})(miestas|miestelis|kaimas|gyvenvietė|viensėdis|kurortas|bažnytkaimis|vienkiemis|užusienis|kolonija)\b', re.I)
TYPEW = re.compile(r'(piliakaln|pilkap|dvar|pil(is|ies)|bažnyč|koplyč|muziej|park|ąžuol|egl|akmen|tak|bokšt|kalv|kop|vienuolyn|paminkl|krioklys|paplūdim|stovyklav|poilsiav|sodyb|malūn|kapin|aikštel|ežer)', re.I)


def geo_gal(o, cand):
    words = [w for w in re.findall(r'[a-z0-9]+', fold(o['n'])) if len(w) >= 4]
    out = []
    for f, d in cand:
        ff = fold(f)
        if (any(w[:6] in ff for w in words) and d <= 150) or d <= 40:
            out.append((0 if any(w[:6] in ff for w in words) else 1, d, f))
    out.sort()
    return [x[2] for x in out[:8]]


def lic_ok(l):
    return bool(re.match(r'^\s*(cc[ -]?by|cc0|public domain|pd\b|pd-)', l or '', re.I))


def cat_files(cats):
    cache = cache_load('cats')
    need = [c for c in cats if c not in cache or NOW - cache[c].get('at', 0) > 60 * 86400]
    log('commons kategoriju', len(need))
    for c in need:
        j = api('https://commons.wikimedia.org/w/api.php', {'action': 'query', 'list': 'categorymembers', 'cmtitle': 'Category:' + c, 'cmtype': 'file', 'cmlimit': '20', 'format': 'json'})
        f = None
        if j:
            for m in j.get('query', {}).get('categorymembers', []):
                t = m['title'][5:]
                if re.search(r'\.(jpe?g)$', t, re.I) and not re.search(r'map|zemelap|schema|plan|coat|herb|flag|logo', fold(t)):
                    f = t
                    break
        cache[c] = {'at': NOW, 'f': f}
        time.sleep(0.3)
    cache_save('cats', cache)
    return cache


def wiki_extracts(titles):
    cache = cache_load('wiki')
    need = [t for t in titles if t not in cache or NOW - cache[t].get('at', 0) > 45 * 86400]
    log('vikipedijos uzklausu', len(need))
    for i in range(0, len(need), 20):
        chunk = need[i:i + 20]
        j = api('https://lt.wikipedia.org/w/api.php', {'action': 'query', 'prop': 'extracts', 'exintro': '1', 'explaintext': '1', 'exlimit': '20', 'redirects': '1', 'titles': '|'.join(chunk), 'format': 'json'})
        if not j:
            continue
        q = j.get('query', {})
        back = {}
        for n in q.get('normalized', []) + q.get('redirects', []):
            back[n['to']] = back.get(n['from'], n['from'])
        for p in q.get('pages', {}).values():
            t = back.get(p.get('title', ''), p.get('title', ''))
            x = (p.get('extract') or '').strip()
            x = re.sub(r'\s*\([^()]*\)', '', x, count=1) if x else x
            x = re.split(r'\n', x)[0].strip()
            cache[t] = {'at': NOW, 'x': x[:900], 'title': p.get('title', t)}
        time.sleep(0.5)
    cache_save('wiki', cache)
    return cache


def merge(wdi, osm):
    ents = list(wdi.values())
    by_osm, by_wd = {}, {o['wd']: o for o in ents}
    for o in ents:
        for x in o['osm']:
            by_osm[x] = o
    grid = Grid()
    for o in ents:
        grid.add(o['lat'], o['lon'], o)
    merged = 0
    for e in osm:
        tg = e['tags']
        tgt = by_osm.get(e['oid']) or by_wd.get(tg.get('wikidata', ''))
        if not tgt:
            rad = 1.0 if e['t'] in ('pilys', 'dvarai', 'pramogos', 'parkai', 'pazintiniai-takai') else 0.35
            for d, o in grid.near(e['lat'], e['lon'], rad):
                if same_name(o['n'], tg['name']) and (o['t'] == e['t'] or 'kitos' in (o['t'], e['t']) or {o['t'], e['t']} <= {'apzvalgos-bokstai', 'kopos-kalvos'}):
                    tgt = o
                    break
        if tgt:
            merged += 1
            if e['oid'] not in tgt['osm']:
                tgt['osm'].append(e['oid'])
            tgt['t'] = better_type(tgt['t'], e['t'])
            tgt.setdefault('_tags', {}).update({k: v for k, v in tg.items() if k not in tgt.get('_tags', {})})
            if e.get('trail') and not tgt.get('trail'):
                tgt['trail'], tgt['km'] = e['trail'], e['km']
            continue
        o = {'id': 'osm-' + e['oid'], 'n': tg['name'].strip(), 't': e['t'], 'lat': e['lat'], 'lon': e['lon'], 'osm': [e['oid']], '_tags': dict(tg)}
        if e.get('trail'):
            o['trail'], o['km'] = e['trail'], e['km']
        ents.append(o)
        grid.add(o['lat'], o['lon'], o)
    log('sujungta su esamais', merged, 'is viso', len(ents))
    return dedupe(ents)


def exact_name(s):
    return re.sub(r'[^a-z0-9]+', ' ', fold(s)).strip()


def qnum(o):
    return int(o['id'][1:]) if re.match(r'^Q[0-9]+$', o['id']) else 10 ** 12


def dedupe(ents):
    groups = {}
    for o in ents:
        groups.setdefault(exact_name(o['n']), []).append(o)
    gone = set()
    for g in groups.values():
        if len(g) < 2:
            continue
        g.sort(key=qnum)
        for i, a in enumerate(g):
            if a['id'] in gone:
                continue
            for b in g[i + 1:]:
                if b['id'] in gone or hav(a['lat'], a['lon'], b['lat'], b['lon']) > 0.3:
                    continue
                gone.add(b['id'])
                ALIAS[b['id']] = a['id']
                a['t'] = better_type(a['t'], b['t'])
                for x in b.get('osm', []):
                    if x not in a.setdefault('osm', []):
                        a['osm'].append(x)
                a.setdefault('_tags', {})
                for k, v in b.get('_tags', {}).items():
                    a['_tags'].setdefault(k, v)
                for k, v in b.items():
                    if k not in a:
                        a[k] = v
    log('dubliai sujungti', len(gone))
    return [o for o in ents if o['id'] not in gone]


ALIAS = {}

GONE = []
FROZEN = ('n', 't', 'lat', 'lon', 'm', 'c', 'inc', 'h', 'ele', 'km', 'her', 'slug', 'trail', 'wd', 'near', 'near_t', 'tw')
KEEP = ('oh', 'fee', 'web', 'wc', 'amen', 'img')


def stabilize(ents):
    old = {}
    for f in glob.glob(os.path.join(D, 'data', 'm', '*.json')):
        try:
            old.update(json.load(open(f, encoding='utf-8')))
        except Exception:
            pass
    if not old:
        return ents
    live = {o['id'] for o in ents}
    kept = back = 0
    for o in ents:
        p = old.get(o['id'])
        if not p:
            continue
        for k in FROZEN:
            if k in p:
                o[k] = p[k]
        for k in KEEP:
            if p.get(k) and not o.get(k):
                o[k] = p[k]
        if p.get('img'):
            o['img'] = p['img']
        if p.get('gal'):
            seen = {g['f'] for g in p['gal']}
            o['gal'] = (p['gal'] + [g for g in (o.get('gal') or []) if g['f'] not in seen])[:5]
        pw, nw = p.get('wiki') or {}, o.get('wiki') or {}
        if pw and (not nw or len(nw.get('x', '')) < len(pw.get('x', '')) * 0.6):
            o['wiki'] = pw
        kept += 1
    for i, p in old.items():
        if i in live or i in ALIAS or not p.get('path'):
            continue
        q = dict(p)
        q.pop('path', None)
        ents.append(q)
        GONE.append([i, p.get('n', ''), p.get('path', '')])
        back += 1
    log('stabilizuota', kept, 'grazinta dingusiu', back)
    return ents

DRV_FROM = [(54.68715, 25.27964), (54.89685, 23.89236), (55.71034, 21.13107)]


def drive(ents):
    c = cache_load('drv')
    todo = []
    for o in ents:
        k = '%.4f,%.4f' % (o['lat'], o['lon'])
        if k in c:
            if c[k]:
                o['drv'] = c[k]
        else:
            todo.append((k, o))
    t1 = time.time()
    done = 0
    for i in range(0, len(todo), 90):
        if time.time() - t1 > 1800:
            log('keliai sustabdyti, liko', len(todo) - i)
            GEO_LEFT[0] += len(todo) - i
            break
        part = todo[i:i + 90]
        pts = ';'.join('%.5f,%.5f' % (lo, la) for la, lo in DRV_FROM) + ';' + ';'.join('%.5f,%.5f' % (o['lon'], o['lat']) for k, o in part)
        r = api('https://router.project-osrm.org/table/v1/driving/' + pts + '?sources=0;1;2&destinations=' + ';'.join(str(j + 3) for j in range(len(part))) + '&annotations=distance,duration', None)
        time.sleep(1.2)
        if not r or r.get('code') != 'Ok':
            continue
        for j, (k, o) in enumerate(part):
            snap = ((r.get('destinations') or [{}] * len(part))[j] or {}).get('distance', 0) or 0
            if snap > 1500:
                c[k] = None
                continue
            v = []
            for si in range(3):
                d = (r.get('distances') or [[None]])[si][j]
                t = (r.get('durations') or [[None]])[si][j]
                v.append([round(d / 1000), round(t / 60)] if d is not None and t is not None else None)
            c[k] = v
            o['drv'] = v
            done += 1
    cache_save('drv', c)
    log('keliai', done, 'nauju, viso su keliais', sum(1 for o in ents if o.get('drv')))


def dedupe_near(ents):
    first = {}
    gone = set()
    for o in ents:
        k = (exact_name(o['n']), o.get('m', ''), o['t'], (o.get('near') or [''])[0])
        a = first.get(k)
        lim = 0 if o['t'] in ('stovyklavietes', 'poilsiavietes', 'papludimiai') else (1.0 if (a and (a['id'][0] == 'Q') != (o['id'][0] == 'Q')) else 0.6)
        if a and hav(a['lat'], a['lon'], o['lat'], o['lon']) <= lim:
            gone.add(o['id'])
            ALIAS[o['id']] = a['id']
            for k2, v in o.items():
                if k2 not in a:
                    a[k2] = v
            continue
        if not a:
            first[k] = o
    log('dubliai salia sujungti', len(gone))
    return [o for o in ents if o['id'] not in gone]


def enrich_tags(o):
    tg = o.pop('_tags', {})
    if not tg:
        return
    if not o.get('_file'):
        c = tg.get('wikimedia_commons', '')
        if c.startswith('File:'):
            o['_file'] = c[5:]
        elif c.startswith('Category:') and not o.get('_cat'):
            o['_cat'] = c[9:]
        img = tg.get('image', '')
        m = re.search(r'commons\.wikimedia\.org/wiki/File:(.+)$', img)
        if not o.get('_file') and m:
            o['_file'] = requests.utils.unquote(m.group(1)).replace('_', ' ')
    if not o.get('_wiki'):
        w = tg.get('wikipedia', '')
        if w.startswith('lt:'):
            o['_wiki'] = w[3:]
    for k, dst in (('opening_hours', 'oh'), ('fee', 'fee'), ('wheelchair', 'wc'), ('website', 'web'), ('contact:website', 'web'), ('ele', 'ele'), ('height', 'h')):
        if tg.get(k) and not o.get(dst):
            v = tg[k]
            if dst in ('ele', 'h'):
                try:
                    v = round(float(re.sub(r'[^0-9.]', '', v)), 1)
                except ValueError:
                    continue
                if not 0 < v < 400:
                    continue
            o[dst] = v
    if o['t'] == 'apzvalgos-bokstai':
        o['st'] = 'bokstas' if tg.get('man_made') == 'tower' or 'bokst' in fold(o['n']) else 'aikstele'
    if tg.get('historic') == 'archaeological_site' and tg.get('heritage') and not o.get('her'):
        o['her'] = 'kultūros paveldo objektas'


def score(o):
    s = 30 if o.get('img') else 0
    s += 15 if o.get('wiki') else 0
    s += min(o.get('sl', 0), 10) * 2
    s += 8 if o.get('her') else 0
    s += TW.get(o['t'], 5)
    s += 5 if o.get('trail') else 0
    s += 3 if o.get('oh') else 0
    return min(100, s)


def tsp(pts):
    if len(pts) < 3:
        return pts
    rest, path = pts[1:], [pts[0]]
    while rest:
        c = path[-1]
        nxt = min(rest, key=lambda p: hav(c['lat'], c['lon'], p['lat'], p['lon']))
        path.append(nxt)
        rest.remove(nxt)
    dist = lambda a, b: hav(a['lat'], a['lon'], b['lat'], b['lon'])
    improved = True
    while improved:
        improved = False
        for i in range(1, len(path) - 2):
            for j in range(i + 1, len(path) - 1):
                if dist(path[i - 1], path[i]) + dist(path[j], path[j + 1]) > dist(path[i - 1], path[j]) + dist(path[i], path[j + 1]) + 1e-9:
                    path[i:j + 1] = path[i:j + 1][::-1]
                    improved = True
    return path


def route_obj(slug, kind, title, stops, area):
    stops = tsp(stops)
    legs = [round(hav(stops[i]['lat'], stops[i]['lon'], stops[i + 1]['lat'], stops[i + 1]['lon']), 1) for i in range(len(stops) - 1)]
    return {'slug': slug, 'kind': kind, 'title': title, 'area': area, 'stops': [s['id'] for s in stops], 'legs': legs, 'km': round(sum(legs), 1)}


def pick_diverse(c, n):
    out, seen = [], {}
    for o in c:
        if seen.get(o['t'], 0) >= 2:
            continue
        out.append(o)
        seen[o['t']] = seen.get(o['t'], 0) + 1
        if len(out) >= n:
            break
    return out


def routes(ents, munis, counties):
    good = [o for o in ents if o.get('img') and o['t'] not in TYPES['no_page']]
    good.sort(key=lambda o: -o['score'])
    out = []
    for m in munis:
        c = [o for o in good if o['m'] == m['slug']]
        s = pick_diverse(c, 7)
        if len(s) >= 4:
            out.append(route_obj(m['slug'] + '-1-diena', 'muni', '', s, m['slug']))
    for cs, cn in counties.items():
        c = [o for o in good if o.get('c') == cs]
        s = pick_diverse(c, 12)
        if len(s) >= 8:
            r = route_obj(cs + '-2-dienos', 'county', '', s, cs)
            h = len(r['stops']) // 2
            r['days'] = [r['stops'][:h], r['stops'][h:]]
            out.append(r)
        for th in TYPES['themes']:
            c2 = [o for o in c if o['t'] == th]
            if len(c2) < 5:
                continue
            seed = c2[0]
            near = sorted(c2, key=lambda o: hav(seed['lat'], seed['lon'], o['lat'], o['lon']))
            s = [o for o in near if hav(seed['lat'], seed['lon'], o['lat'], o['lon']) <= 60][:7]
            if len(s) >= 5:
                out.append(route_obj(th + '-' + cs, 'theme', th, s, cs))
    log('marsrutai', len(out))
    return out


def main():
    t0 = time.time()
    try:
        ps = json.load(open(os.path.join(D, 'stats.json'), encoding='utf-8'))
    except Exception:
        ps = {}
    if os.environ.get('GITHUB_EVENT_NAME') == 'schedule' and time.gmtime().tm_mday != 3 and not ps.get('geo_liko'):
        print('nieko nereikia', flush=True)
        return
    munis_geo = boundaries('savivaldybė')
    mlist = []
    for b in munis_geo:
        m = muni_key(b['name'])
        if m:
            mlist.append(dict(m, geom=b['geom']))
        else:
            log('nepazinta savivaldybe', b['name'])
    log('savivaldybes', len(mlist))
    if len(mlist) < 55:
        raise SystemExit('Per mazai savivaldybiu ribu')
    counties_geo = boundaries('apskritis')
    counties = {county_slug(b['name']): b['name'] for b in counties_geo}
    log('apskritys', len(counties))

    wdi = wd_items()
    log('wikidata viso', len(wdi))
    osm = osm_items() + trails()
    ents = merge(wdi, osm)

    mtree = STRtree([m['geom'] for m in mlist])
    mprep = [prep(m['geom']) for m in mlist]
    ctree = STRtree([b['geom'] for b in counties_geo])
    cprep = [prep(b['geom']) for b in counties_geo]
    keep = []
    for o in ents:
        p = Point(o['lon'], o['lat'])
        mm = None
        for i in mtree.query(p):
            if mprep[i].contains(p):
                mm = mlist[i]
                break
        if not mm:
            continue
        o['m'] = mm['slug']
        for i in ctree.query(p):
            if cprep[i].contains(p):
                o['c'] = county_slug(counties_geo[i]['name'])
                break
        enrich_tags(o)
        keep.append(o)
    log('Lietuvoje', len(keep), 'atmesta uz ribu', len(ents) - len(keep))
    ents = keep

    places = points('node["place"~"^(city|town|village)$"]["name"](area.a);')
    pg = Grid(0.05)
    tg_ = Grid(0.1)
    for la, lo, tg in places:
        pg.add(la, lo, (tg['name'], tg.get('place')))
        if tg.get('place') in ('city', 'town'):
            tg_.add(la, lo, (tg['name'], la, lo))
    amen = TYPES['amenities']
    ag = {}
    for k, sel in amen.items():
        pts = points(sel)
        g = Grid(0.02)
        for la, lo, tg in pts:
            g.add(la, lo, tg.get('name', ''))
        ag[k] = g
        log('patogumai', k, len(pts))
        time.sleep(3)

    for o in ents:
        n = pg.near(o['lat'], o['lon'], 25)
        if n:
            o['near'] = [n[0][1][0], round(n[0][0], 1)]
            o['near_t'] = n[0][1][1]
        tw = tg_.near(o['lat'], o['lon'], 60)
        if tw:
            o['tw'] = [tw[0][1][0], round(tw[0][0], 1), bearing(tw[0][1][1], tw[0][1][2], o['lat'], o['lon'])]
        a = {}
        for k, g in ag.items():
            r = g.near(o['lat'], o['lon'], 1.5)
            if r:
                a[k] = round(r[0][0], 2)
        if a:
            o['amen'] = a

    files = sorted({o['_file'] for o in ents if o.get('_file')})
    meta = commons_meta(files)
    cats = sorted({o['_cat'] for o in ents if o.get('_cat') and not (o.get('_file') and lic_ok(meta.get(o['_file'], {}).get('lic')))})
    cmeta = cat_files(cats)
    meta = commons_meta(sorted({v['f'] for v in cmeta.values() if v.get('f')} | set(files)))
    wk = wiki_extracts(sorted({o['_wiki'] for o in ents if o.get('_wiki')}))
    for o in ents:
        f = o.get('_file')
        c = o.get('_cat')
        has = (f and lic_ok(meta.get(f, {}).get('lic'))) or (c and cmeta.get(c, {}).get('f') and lic_ok(meta.get(cmeta[c]['f'], {}).get('lic')))
        if has:
            o['_has'] = 1
    geo = geo_photos([o for o in ents if o['t'] not in TYPES['no_page']])
    gpick = {}
    for o in ents:
        if o.get('_has'):
            continue
        g = geo.get(o['id'], {}).get('r') or []
        f = geo_pick(o, g) if g else None
        if f:
            gpick[o['id']] = f
    gcand = {}
    for o in ents:
        g = geo.get(o['id'], {}).get('r') or []
        if g:
            gcand[o['id']] = geo_gal(o, g)
    allf = set(gpick.values()) | {f for v in gcand.values() for f in v}
    if allf:
        meta = commons_meta(sorted(allf | (set(meta.keys()) & set(files))))
    log('geo nuotraukos', len(gpick))

    for o in ents:
        o.pop('_has', None)
        f = o.pop('_file', None)
        c = o.pop('_cat', None)
        if not f and o['id'] in gpick:
            f = gpick[o['id']]
        cand = [f] if f else []
        if c and cmeta.get(c, {}).get('f'):
            cand.append(cmeta[c]['f'])
        for x in cand:
            mt = meta.get(x)
            if mt and mt.get('url') and lic_ok(mt.get('lic')) and mt.get('mime', '').startswith('image/'):
                o['img'] = {'f': x, 'u': mt['url'], 'w': mt['w'], 'h': mt['h'], 'a': mt['author'], 'l': mt['lic'], 'lu': mt['licurl'], 'p': mt['page']}
                break
        if o.get('img'):
            gal = []
            for x in gcand.get(o['id'], []):
                mt = meta.get(x)
                if x == o['img']['f'] or not mt or not mt.get('url') or not lic_ok(mt.get('lic')) or not mt.get('mime', '').startswith('image/'):
                    continue
                gal.append({'f': x, 'u': mt['url'], 'w': mt['w'], 'h': mt['h'], 'a': mt['author'], 'l': mt['lic'], 'lu': mt['licurl'], 'p': mt['page']})
                if len(gal) >= 5:
                    break
            if gal:
                o['gal'] = gal
        w = o.pop('_wiki', None)
        if w and wk.get(w, {}).get('x') and len(wk[w]['x']) > 60:
            o['wiki'] = {'t': wk[w]['title'], 'x': wk[w]['x']}
        o['score'] = score(o)
        o['slug'] = slugify(o['n']) or o['id'].lower()

    keep = []
    for o in ents:
        m = SETTLE.match((o.get('wiki') or {}).get('x', ''))
        if m and not TYPEW.search(m.group(1)):
            if TYPEW.search(o['n']):
                o.pop('wiki', None)
                o['score'] = score(o)
            else:
                continue
        keep.append(o)
    log('gyvenvietes atmestos', len(ents) - len(keep))
    ents = keep
    ents.sort(key=lambda o: (-o['score'], o['n']))
    ents = dedupe_near(ents)
    ents = stabilize(ents)
    prev_path = {}
    try:
        pj = json.load(open(os.path.join(D, 'data', 'idx.json'), encoding='utf-8'))
        for r in pj['rows']:
            if r[1]:
                prev_path[r[0]] = r[1]
    except Exception:
        pass
    used = set(prev_path.values())
    for o in ents:
        o['p'] = 1 if (o['t'] not in TYPES['no_page'] and (o.get('img') or o.get('wiki'))) else 0
        if o['id'] in prev_path:
            o['path'] = prev_path[o['id']]
            continue
        base = o['slug'] or 'vieta'
        if base in RESERVED:
            base += '-' + o['t']
        cand = [base]
        if o.get('near'):
            cand.append(base + '-' + slugify(o['near'][0]))
        cand += [base + '-' + str(i) for i in range(2, 50)]
        for c in cand:
            pth = o['m'] + '/' + c
            if pth not in used:
                used.add(pth)
                o['path'] = pth
                break
    munis = [{k: v for k, v in m.items() if k != 'geom'} for m in mlist]
    for m in munis:
        c = mlist[[x['slug'] for x in mlist].index(m['slug'])]['geom'].representative_point()
        m['lat'], m['lon'] = round(c.y, 5), round(c.x, 5)
        m['n_all'] = sum(1 for o in ents if o['m'] == m['slug'])
    rts = routes(ents, munis, counties)

    prev = {}
    try:
        prev = json.load(open(os.path.join(D, 'stats.json'), encoding='utf-8'))
    except Exception:
        pass
    by_t = {}
    for o in ents:
        b = by_t.setdefault(o['t'], {'viso': 0, 'foto': 0, 'wiki': 0})
        b['viso'] += 1
        b['foto'] += 1 if o.get('img') else 0
        b['wiki'] += 1 if o.get('wiki') else 0
    import hashlib
    hsh = hashlib.md5(json.dumps([[o['id'], o.get('path', ''), o['n'], o['t'], o['m'], o.get('img', {}).get('f', ''), bool(o.get('wiki')), o.get('p')] for o in ents], ensure_ascii=False).encode('utf-8')).hexdigest()
    stats = {'at': prev.get('at') if prev.get('hash') == hsh and prev.get('at') else time.strftime('%Y-%m-%d %H:%M'), 'hash': hsh, 'viso': len(ents), 'su_nuotrauka': sum(1 for o in ents if o.get('img')), 'su_vikipedija': sum(1 for o in ents if o.get('wiki')), 'su_galerija': sum(1 for o in ents if o.get('gal')), 'galerijos_nuotr': sum(len(o.get('gal') or []) for o in ents),
             'tipai': by_t, 'savivaldybes': {m['slug']: m['n_all'] for m in munis}, 'marsrutai': len(rts), 'geo_liko': GEO_LEFT[0], 'dingusios': GONE, 'pries': {'viso': prev.get('viso'), 'at': prev.get('at')}, 'trukme_min': round((time.time() - t0) / 60, 1), 'log': LOG[-80:]}

    pv = prev.get('viso') or 0
    if pv and len(ents) < pv * 0.9:
        raise SystemExit('Vietu sumazejo per daug: %d -> %d, duomenys neisaugoti' % (pv, len(ents)))
    pf = prev.get('su_nuotrauka') or 0
    if pf and stats['su_nuotrauka'] < pf * 0.85:
        raise SystemExit('Nuotrauku sumazejo per daug: %d -> %d, duomenys neisaugoti' % (pf, stats['su_nuotrauka']))
    out_dir = os.path.join(D, 'data')
    os.makedirs(os.path.join(out_dir, 'm'), exist_ok=True)
    w = lambda n, d: json.dump(d, open(os.path.join(out_dir, n), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    idx = []
    shards = {}
    for o in ents:
        pg = 1 if o.get('path') else 0
        th = ''
        if o.get('img'):
            th = re.sub(r'/(\d+)px-', '/500px-', o['img']['u']) if '/thumb/' in o['img']['u'] else o['img']['u']
        idx.append([o['id'], o.get('path', ''), o['n'], o['t'], o['m'], o['lat'], o['lon'], o['score'], pg, th, (o.get('near') or ['', 0])[0], (o.get('near') or ['', 0])[1], o.get('st', ''), o.get('c', ''), o.get('near_t', ''), 1 if o.get('p') else 0, len(o.get('gal') or [])])
        shards.setdefault(o['m'], {})[o['id']] = o
    try:
        old_alias = json.load(open(os.path.join(D, 'data', 'aliases.json'), encoding='utf-8'))
    except Exception:
        old_alias = {}
    live = {o['id'] for o in ents}
    al = {k: v for k, v in old_alias.items() if k not in live}
    al.update({k: v for k, v in ALIAS.items() if k not in live})
    w('aliases.json', al)
    try:
        old_lm = json.load(open(os.path.join(D, 'data', 'lm.json'), encoding='utf-8'))
    except Exception:
        old_lm = {}
    today = time.strftime('%Y-%m-%d')
    lm = {}
    for o in ents:
        hx = hashlib.md5(json.dumps(o, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()[:12]
        pv = old_lm.get(o['id'])
        lm[o['id']] = pv if pv and pv[0] == hx else [hx, today]
    w('lm.json', lm)
    w('idx.json', {'at': stats['at'], 'cols': ['id', 'path', 'n', 't', 'm', 'lat', 'lon', 'score', 'page', 'thumb', 'near', 'near_km', 'st', 'c', 'nt', 'q', 'g'], 'rows': idx})
    for m in munis:
        w('m/' + m['slug'] + '.json', shards.get(m['slug'], {}))
    w('munis.json', {'munis': munis, 'counties': [{'slug': k, 'n': v} for k, v in sorted(counties.items())]})
    w('routes.json', {'routes': rts})
    json.dump(stats, open(os.path.join(D, 'stats.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('baigta', len(ents))


if __name__ == '__main__':
    main()
