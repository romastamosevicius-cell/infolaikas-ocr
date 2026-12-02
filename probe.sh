UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
mkdir -p /tmp/pr
curl -sL -m 30 -A "$UA" -o /tmp/pr/2.html https://vynoteka.lt/gerimu-leidinys-2026-24
curl -sL -m 30 -A "$UA" -o /tmp/pr/3.html https://vynoteka.lt/nr-24-kainos-galioja-2026-11-23-2026-12-06
for s in vendor app main flyer; do :; done
python3 - <<'PY'
import re,html
for k in (2,3):
    t=open(f'/tmp/pr/{k}.html',encoding='utf-8',errors='replace').read()
    print('##',k,len(t))
    for pat in [r'\.pdf',r'<iframe[^>]*>',r'slide',r'publication',r'flyer',r'issuu|fliphtml|yumpu|calameo|heyzine|publuu']:
        ms=list(re.finditer(pat,t,re.I))
        print(' pat',pat,len(ms))
        for m in ms[:3]:
            if pat=='slide' and m.start()<t.find('<Flyer')+3000 and t.find('<Flyer')>0 and m.start()>t.find('<Flyer'): continue
            print('   ',re.sub(r'\s+',' ',html.unescape(t[max(0,m.start()-200):m.end()+250])))
    print(' scripts',re.findall(r'<script[^>]+src="([^"]+)"',t)[:12])
PY
