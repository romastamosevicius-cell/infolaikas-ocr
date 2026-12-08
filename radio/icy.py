import requests, re
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36", "X-Requested-With": "XMLHttpRequest"}
for u in ["https://relaxfm.lt/wp-content/uploads/rfm_cache/relaxfm_current.json", "https://relaxfm.lt/wp-content/uploads/rfm_cache/stations.json",
          "https://zipfm.lt/wp-content/uploads/rfm_cache/zipfm_current.json", "https://rc.lt/wp-content/uploads/rfm_cache/rc_current.json",
          "https://powerhitradio.tv3.lt/Pwr/lastSong/", "https://powerhitradio.tv3.lt/Pwr/lastSong", "https://eteris.startfm.lt/status-json.xsl",
          "https://api-m1play.15min.lt/api/public/stations", "https://api-m1play.15min.lt/api/public/now-playing", "https://api-m1play.15min.lt/api/public/channels"]:
    try:
        r = requests.get(u, headers=UA, timeout=15)
        print("@@", u, r.status_code, r.headers.get("content-type"), "|", r.text[:1500].replace("\n", " "))
    except Exception as e:
        print("@@", u, "ERR", e)
for site in ["https://zipfm.lt/", "https://rc.lt/"]:
    t = requests.get(site, headers=UA, timeout=15).text
    for m in set(re.findall(r"""["']([^"'\s]*(?:rfm_cache|_current|current\.json|nowplaying|now_playing|dabar)[^"'\s]*)["']""", t)):
        print("@@ ref", site, m[:200])
t = requests.get("https://powerhitradio.tv3.lt/", headers=UA, timeout=15).text
for m in re.finditer(r"lastSong", t):
    print("@@ ctx phr", t[max(0, m.start()-500):m.start()+400].replace("\n", " "))
