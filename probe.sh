UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
for u in https://www.promocashandcarry.lt/ https://www.vynoteka.lt/ https://www.ciamarket.lt/ https://www.ciamarket.lt/leidiniai https://expressmarket.lt/ https://www.expressmarket.lt/ https://kubas.lt/ https://www.kubas.lt/ https://gruste.lt/ https://www.gruste.lt/ https://elimart.lt/ https://www.tau.lt/ https://gulbele.lt/ https://www.gulbele.lt/ https://koops.lt/ https://www.koops.lt/; do
  echo "=== $u"
  curl -sL -m 25 -A "$UA" -o /tmp/p.html -w "code=%{http_code} final=%{url_effective} size=%{size_download}\n" "$u"
  grep -oiE '(href|src|data-src)="[^"]*"' /tmp/p.html | grep -iE 'leidin|katalog|\.pdf|issuu|flip|yumpu|akcij|publuu|calameo|heyzine' | sort -u | head -25
done
