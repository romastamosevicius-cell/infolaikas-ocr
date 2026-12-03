UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
B=https://infolaikas.lt
curl -sL -m 30 -A "$UA" -o /tmp/p.html "$B/vairuotojams/keliu-bukle/a1/"
echo "=== size"; wc -c /tmp/p.html; head -c 1500 /tmp/p.html; echo; curl -sI -m 20 -A "$UA" "$B/vairuotojams/keliu-bukle/a1/" | head -15; curl -sI -m 20 -A "$UA" "$B/vairuotojams/keliu-bukle/" | head -5
echo "=== classes"; grep -oE 'class="[^"]*"' /tmp/p.html | tr ' "' '\n\n' | grep -E '^(ihvr|ih-)' | sort | uniq -c | sort -rn | head -80
echo "=== assets"; grep -oE '(src|href)="[^"]*infolaikas-vairuotojams[^"]*"' /tmp/p.html
echo "=== inads"; grep -oE 'ihInads[^;]{0,120}' /tmp/p.html | head -3; grep -c 'ih-inad-tpl' /tmp/p.html
echo "=== tags"; grep -oE '<(table|ul|ol|section|details)[^>]*>' /tmp/p.html | sort | uniq -c | sort -rn | head -30
for u in $(grep -oE '(src|href)="[^"]*infolaikas-vairuotojams[^"]*\.(js|css)[^"]*"' /tmp/p.html | cut -d'"' -f2 | sort -u); do echo "=== FILE $u"; curl -sL -m 30 -A "$UA" "$u"; echo; done
mt=$(grep -oE 'src="[^"]*infolaikas-hub-theme[^"]*main[^"]*\.js[^"]*"' /tmp/p.html | head -1 | cut -d'"' -f2); echo "=== THEME $mt"; curl -sL -m 30 -A "$UA" "$mt" | grep -oE '.{0,300}ih-inad-tpl.{0,1500}' | head -5
