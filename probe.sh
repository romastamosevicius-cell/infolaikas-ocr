UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
mkdir -p /tmp/pr
i=0
for u in https://vynoteka.lt/akcijos https://vynoteka.lt/gerimu-leidinys-2026-24 https://www.ciamarket.lt/akciju-leidinys/ https://expressmarket.lt/akcijos/ https://gruste.lt/leidiniai https://www.elimart.lt/leidiniai https://gulbele.lt/leidiniai https://gulbele.lt/leidiniai/gulbeles-krautuves-leidinys-nr-22-2026; do
  i=$((i+1)); echo "=== $i $u"
  curl -sL -m 30 -A "$UA" -o /tmp/pr/$i.html "$u"
done
python3 - <<'PY'
import re,html
def ctx(t,pat,w=350,n=6):
    out=[]
    for m in list(re.finditer(pat,t,re.I))[:n]:
        s=t[max(0,m.start()-w):m.end()+w]; s=re.sub(r'\s+',' ',s); out.append(s)
    return out
F=lambda i: open(f'/tmp/pr/{i}.html',encoding='utf-8',errors='replace').read()
print('#1 vynoteka akcijos'); [print('  >',x) for x in ctx(F(1),r'gerimu-leidinys-2026-24|ziemos-katalogas',300,4)]
t=F(2); print('#2 vyno leaflet');
[print('  >',x) for x in ctx(t,r'\.pdf|\.jpg|\.webp|flip|issuu|data-src|iframe|pages|leidinys-page',200,12)]
print('#3 cia'); [print('  >',x) for x in ctx(F(3),r'fliphtml5|leidin|galioja|\d{4}\.\d\d\.\d\d',250,6)]
print('#4 express'); [print('  >',x) for x in ctx(F(4),r'\.pdf',500,4)]
print('#5 gruste'); [print('  >',x) for x in ctx(F(5),r'\.pdf',300,6)]
t=F(6); print('#6 elimart');
for h in re.findall(r'<h[1-4][^>]*>(.*?)</h[1-4]>',t,re.S)[:30]: print('  H',re.sub('<[^>]+>','',h).strip()[:120])
[print('  >',x) for x in ctx(t,r'0001-1920w|leidinys|galioja',300,6)]
t=F(7); print('#7 gulbele list');
[print('  >',x) for x in ctx(t,r'data-url=',400,4)]
t=F(8); print('#8 gulbele leaflet');
for h in re.findall(r'<h[1-4][^>]*>(.*?)</h[1-4]>',t,re.S)[:10]: print('  H',re.sub('<[^>]+>','',h).strip()[:120])
[print('  >',x) for x in ctx(t,r'/img/publications/|galioja|\.pdf',250,6)]
PY
