import json, os, time, urllib.request, datetime, zipfile

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
BASE = 'https://atvira.sodra.lt/imones/downloads/'
OUT = os.path.dirname(os.path.abspath(__file__))
y = datetime.date.today().year
status = {'t': int(time.time()), 'files': {}}
ok = 0
for yy in (y - 2, y - 1, y):
    name = 'monthly-%d.csv.zip' % yy
    url = BASE + '%d/%s' % (yy, name)
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': '*/*', 'Referer': 'https://atvira.sodra.lt/imones/rinkiniai/index.html'})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            data = r.read()
        tmp = os.path.join(OUT, name + '.tmp')
        with open(tmp, 'wb') as fh:
            fh.write(data)
        with zipfile.ZipFile(tmp) as z:
            z.testzip()
        os.replace(tmp, os.path.join(OUT, name))
        status['files'][name] = {'code': 200, 'bytes': len(data)}
        ok += 1
        print(name, 'OK', len(data))
    except urllib.error.HTTPError as e:
        status['files'][name] = {'code': e.code}
        print(name, 'HTTP', e.code)
    except Exception as e:
        status['files'][name] = {'code': 0, 'err': str(e)[:200]}
        print(name, 'ERR', e)
with open(os.path.join(OUT, 'status.json'), 'w') as fh:
    json.dump(status, fh, indent=1)
if ok == 0:
    raise SystemExit('Nepavyko atsisiusti ne vieno Sodros failo')
