UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
for u in https://vynoteka.lt/ https://www.ciamarket.lt/ https://expressmarket.lt/ https://gruste.lt/ https://gulbele.lt/ https://www.elimart.lt/; do
  echo "=== $u"; curl -sL -m 30 -A "$UA" -o /tmp/h.html "$u"
  grep -oiE '<img[^>]+>' /tmp/h.html | grep -iE 'logo' | head -3
  grep -oiE '<meta[^>]+(og:image|theme-color)[^>]*>' /tmp/h.html | head -2
  grep -oiE '(href|src)="[^"]*logo[^"]*\.(svg|png|jpg|webp)[^"]*"' /tmp/h.html | sort -u | head -4
done
