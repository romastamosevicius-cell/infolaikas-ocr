import json, time, requests

UA = {'User-Agent': 'infolaikas-places/0.1 (https://infolaikas.lt)'}
WD = 'https://query.wikidata.org/sparql'
OP = ['https://overpass-api.de/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']

WD_TYPES = {
    'pilys': 'Q23413', 'piliakalniai': 'Q744099', 'dvarai': 'Q879050', 'bažnyčios': 'Q16970',
    'vienuolynai': 'Q44613', 'muziejai': 'Q33506', 'apžvalgos bokštai': 'Q1440300', 'ežerai': 'Q23397',
    'kriokliai': 'Q34038', 'rieduliai': 'Q1191669', 'medžiai': 'Q10884', 'parkai': 'Q22698',
    'paplūdimiai': 'Q40080', 'zoologijos sodai': 'Q43501', 'botanikos sodai': 'Q167346',
    'skansenai': 'Q756102', 'kalvos': 'Q54050', 'kopos': 'Q25391', 'nacionaliniai parkai': 'Q46169',
    'draustiniai': 'Q179049', 'saugomos teritorijos': 'Q473972', 'pažintiniai takai': 'Q2143825',
    'lankytinos vietos': 'Q570116', 'paminklai': 'Q4989906', 'piliavietės': 'Q839954',
}

def wd(q, tries=4):
    for i in range(tries):
        try:
            r = requests.get(WD, params={'query': q, 'format': 'json'}, headers=UA, timeout=120)
            if r.status_code == 200:
                return r.json()['results']['bindings']
            print('wd', r.status_code)
        except Exception as e:
            print('wd err', e)
        time.sleep(10 * (i + 1))
    return None

def op(q, tries=3):
    for i in range(tries):
        for u in OP:
            try:
                r = requests.post(u, data={'data': q}, headers=UA, timeout=200)
                if r.status_code == 200:
                    return r.json()
                print('op', u, r.status_code)
            except Exception as e:
                print('op err', u, e)
        time.sleep(20)
    return None

out = {'wikidata': {}, 'osm': {}, 'at': time.strftime('%Y-%m-%d %H:%M')}

tot = wd('SELECT (COUNT(DISTINCT ?i) AS ?n) (COUNT(DISTINCT ?j) AS ?m) WHERE { ?i wdt:P17 wd:Q37; wdt:P625 ?c. OPTIONAL { ?i wdt:P18 ?im. BIND(?i AS ?j) } }')
if tot:
    out['wikidata']['_visi_su_koordinatemis'] = int(tot[0]['n']['value'])
    out['wikidata']['_visi_su_nuotrauka'] = int(tot[0]['m']['value'])

for name, q in WD_TYPES.items():
    rows = wd('''SELECT ?i ?l ?im WHERE { ?i wdt:P17 wd:Q37; wdt:P625 ?c; wdt:P31/wdt:P279* wd:%s.
      OPTIONAL { ?i wdt:P18 ?im } OPTIONAL { ?i rdfs:label ?l FILTER(lang(?l)='lt') } }''' % q)
    if rows is None:
        out['wikidata'][name] = 'klaida'
        continue
    ids = {}
    for r in rows:
        k = r['i']['value']
        d = ids.setdefault(k, {'l': '', 'im': False})
        if 'l' in r: d['l'] = r['l']['value']
        if 'im' in r: d['im'] = True
    out['wikidata'][name] = {
        'viso': len(ids),
        'su_nuotrauka': sum(1 for d in ids.values() if d['im']),
        'su_lt_pavadinimu': sum(1 for d in ids.values() if d['l']),
        'pvz': [d['l'] for d in ids.values() if d['l']][:8],
    }
    print(name, out['wikidata'][name]['viso'])
    time.sleep(2)

OSM = {
    'lankytinos vietos (attraction)': 'nwr["tourism"="attraction"]',
    'apžvalgos aikštelės (viewpoint)': 'nwr["tourism"="viewpoint"]',
    'apžvalgos bokštai': 'nwr["man_made"="tower"]["tower:type"="observation"]',
    'muziejai': 'nwr["tourism"="museum"]',
    'stovyklavietės': 'nwr["tourism"="camp_site"]',
    'pikniko vietos': 'nwr["tourism"="picnic_site"]',
    'zoo': 'nwr["tourism"="zoo"]',
    'pramogų parkai': 'nwr["tourism"="theme_park"]',
    'pilys': 'nwr["historic"="castle"]',
    'archeologija (piliakalniai ir kt.)': 'nwr["historic"="archaeological_site"]',
    'dvarai': 'nwr["historic"="manor"]',
    'paminklai': 'nwr["historic"="monument"]',
    'paplūdimiai': 'nwr["natural"="beach"]',
    'kriokliai': 'nwr["waterway"="waterfall"]',
    'gamtos paminklai medžiai': 'nwr["natural"="tree"]["denotation"="natural_monument"]',
    'akmenys': 'nwr["natural"="stone"]',
    'draustiniai/rezervatai': 'nwr["leisure"="nature_reserve"]',
    'pėsčiųjų maršrutai': 'relation["route"="hiking"]',
    'dviračių maršrutai': 'relation["route"="bicycle"]',
}
for name, sel in OSM.items():
    j = op('[out:json][timeout:180];area["ISO3166-1"="LT"][admin_level=2]->.a;(%s(area.a););out tags center 2000;' % sel)
    if j is None:
        out['osm'][name] = 'klaida'
        continue
    el = j.get('elements', [])
    out['osm'][name] = {
        'viso': len(el),
        'su_pavadinimu': sum(1 for e in el if e.get('tags', {}).get('name')),
        'su_nuotrauka': sum(1 for e in el if any(k in e.get('tags', {}) for k in ('image', 'wikimedia_commons', 'wikidata'))),
        'pvz': [e['tags']['name'] for e in el if e.get('tags', {}).get('name')][:8],
    }
    print(name, len(el))
    time.sleep(5)

json.dump(out, open('places/probe.json', 'w'), ensure_ascii=False, indent=1)
