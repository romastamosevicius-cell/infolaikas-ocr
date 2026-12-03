UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
P=https://infolaikas.lt/wp-content/plugins/infolaikas-vairuotojams
for f in assets/vairuotojams.js assets/vairuotojams.css; do echo "=== FILE $f"; curl -sL -m 30 -A "$UA" -w '\nHTTP %{http_code} %{size_download}\n' "$P/$f?ver=1.10.15" | head -c 200000; echo; done
