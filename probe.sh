UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
for u in https://vynoteka.lt/gerimu-leidinys-2026-24 "https://vynoteka.lt/gerimu-leidinys-2026-24?pdf=1" https://vynoteka.lt/akcijos https://www.ciamarket.lt/akciju-leidinys https://www.ciamarket.lt/leidinys.html https://expressmarket.lt/akcijos/ https://gruste.lt/leidiniai https://www.elimart.lt/leidiniai https://gulbele.lt/leidiniai https://promocashandcarry.lt/ https://www.promo.lt/ https://www.promocc.lt/ https://kubas.lt/leidiniai http://kubas.lt/ https://www.koops.lt/leidiniai http://koops.lt/ https://koopsas.lt/; do
  echo "=== $u"
  curl -sL -m 25 -A "$UA" -o /tmp/p.html -D /tmp/h.txt -w "code=%{http_code} final=%{url_effective} size=%{size_download} type=%{content_type}\n" "$u"
  grep -oiE '<title>[^<]*' /tmp/p.html | head -1
  grep -oiE '(href|src|data-src|data-url|data-pdf)="[^"]*"' /tmp/p.html | grep -iE 'leidin|katalog|\.pdf|issuu|flip|yumpu|publuu|calameo|heyzine|iframe|\.jpg|\.webp' | grep -viE 'logo|icon|favicon' | sort -u | head -30
  grep -oiE '<iframe[^>]*>' /tmp/p.html | head -5
done
