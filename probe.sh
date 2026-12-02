UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
mkdir -p pr; rm -f pr/*
i=0
true
for u in https://vynoteka.lt/akcijos https://vynoteka.lt/gerimu-leidinys-2026-24 https://vynoteka.lt/ziemos-katalogas-2026 https://www.ciamarket.lt/akciju-leidinys/ https://expressmarket.lt/akcijos/ https://gruste.lt/leidiniai https://www.elimart.lt/leidiniai https://gulbele.lt/leidiniai https://gulbele.lt/leidiniai/gulbeles-krautuves-leidinys-nr-22-2026 https://online.fliphtml5.com/xntmg/holy/javascript/config.js http://promocashandcarry.lt/ https://www.promocashandcarry.lt/leidiniai https://kubas.lt/ https://koops.lt/ https://www.koops.lt/; do
  i=$((i+1)); echo "=== $i $u"
  curl -sL -m 30 -A "$UA" -o pr/$i.html -D pr/$i.h -w "code=%{http_code} final=%{url_effective} size=%{size_download}\n" "$u"
done
# 1796213347
