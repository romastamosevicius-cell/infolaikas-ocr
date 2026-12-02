UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
mkdir -p /tmp/pr
i=0
for u in https://vynoteka.lt/akcijos https://vynoteka.lt/gerimu-leidinys-2026-24 https://vynoteka.lt/nr-24-kainos-galioja-2026-11-23-2026-12-06 https://expressmarket.lt/akcijos/ https://gulbele.lt/leidiniai https://online.fliphtml5.com/xntmg/holy/javascript/config.js https://www.elimart.lt/leidiniai; do
  i=$((i+1)); echo "=== $i $u"; curl -sL -m 30 -A "$UA" -o /tmp/pr/$i.html -w "code=%{http_code}\n" "$u"
done
python3 - <<'PY'
import re,html
F=lambda i: open(f'/tmp/pr/{i}.html',encoding='utf-8',errors='replace').read()
t=html.unescape(F(1)); m=re.search(r'\[\{"url":"\\?/[^\]]*\]',t); print('#1',m.group(0)[:1500] if m else 'none')
for k in (2,3):
    t=F(k); m=re.search(r'<Flyer[^>]*>',t,re.S); print('#',k,html.unescape(m.group(0))[:1200] if m else 'noflyer')
    for x in re.findall(r'<h1[^>]*>.*?</h1>',t,re.S)[:2]: print('  H1',re.sub(r'<[^>]+>|\s+',' ',x)[:200])
    print('  img hosts',set(re.findall(r'https?://[^"\' ]+/(?:[^"\' /]+/)*328_slide_1\.jpg',t))|set(re.findall(r'https?://[^"\' ]+slide[^"\' ]*\.jpg',t)[:3]))
    print('  any base',re.findall(r'(?:base-url|baseUrl|path|folder|dir)[=:]\s*"[^"]{0,150}"',html.unescape(t))[:5])
t=F(4)
for x in re.finditer(r'\.pdf',t):
    s=re.sub(r'<[^>]+>',' ',t[max(0,x.start()-2500):x.start()]); print('#4 txt', re.sub(r'\s+',' ',s)[-600:]); break
t=F(5)
cards=re.findall(r'<div class="card">.*?</div>\s*</div>',t,re.S)
print('#5 cards',len(cards))
for c in re.findall(r'<h5 class="card-title">(.*?)</h5>\s*<p class="card-text">(.*?)</p>',t,re.S): print('  ',c[0].strip(),'|',c[1].strip())
print('  imgs',len(re.findall(r'/img/publications/[^"]+\.jpg',t)), re.findall(r'data-group="([^"]*)"',t)[:3])
t=F(6); m=re.search(r'"title":"[^"]*"',t); print('#6',m.group(0) if m else 'none', re.search(r'"pageCount":\d+',t))
t=F(7)
for m in re.finditer(r'Elimart Tau leidinys&nbsp;\s*<br/>([\d.\- ]+)',t):
    seg=t[m.end():m.end()+6000]; p=re.search(r'href="(https://irp[^"]+\.pdf)"',seg); print('#7',m.group(1),p.group(1) if p else None); 
    if m.start()>200000: break
PY
