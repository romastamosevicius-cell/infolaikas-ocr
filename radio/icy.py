import json, re, requests
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"}
for st in ["lr", "radijas", "lrt-radijas", "klasika", "lrt-klasika", "opus", "lrt-opus", "LR", "LR1", "1", "2", "3"]:
    try:
        r = requests.get("https://www.lrt.lt/api/json/rds?station=" + st, headers=UA, timeout=10)
        print("@@ rds", st, r.status_code, r.text[:300].replace("\n", " "))
    except Exception as e:
        print("@@ rds", st, "ERR", e)
try:
    t = requests.get("https://www.lrt.lt/_next/static/chunks/2r8-70r4w6tep.js", headers=UA, timeout=15).text
    for m in re.finditer(r"rds\?station", t):
        print("@@ ctx", t[max(0, m.start() - 600):m.start() + 200].replace("\n", " "))
except Exception as e:
    print("@@ ctx ERR", e)

def icy(url):
    try:
        with requests.get(url, headers={"Icy-MetaData": "1", "User-Agent": "Mozilla/5.0"}, stream=True, timeout=(6, 8)) as r:
            mi = r.headers.get("icy-metaint")
            if not mi:
                return str(r.status_code) + " BE META " + (r.headers.get("content-type") or "")
            mi = int(mi); buf = b""
            for ch in r.raw.stream(4096, decode_content=False):
                buf += ch
                if len(buf) > mi + 4100: break
            n = buf[mi] * 16
            return "META " + buf[mi + 1: mi + 1 + n].decode("utf-8", "ignore").strip("\x00")
    except Exception as e:
        return "ERR " + type(e).__name__
for u in ["https://stream.rcs.revma.com/f31w7e0fveuvv", "https://stream.powerhitradio.lt/PHR_GOLD_AAC", "https://stream.powerhitradio.lt/PHR_AAC", "https://stream.powerhitradio.lt/PHR_MP3",
          "https://stream.m-1.fm/lietus/mp3", "https://stream.m-1.fm/lietus/aacp64", "https://radio.m-1.fm/lietus/mp3", "https://stream.m-1.fm/m-1dance/aac", "https://stream.m-1.fm/m1dance/aacp64", "https://radio.m-1.fm/m-1dance/mp3",
          "https://netradio.ziniur.lt/easyfm.mp3", "https://ice.leviracloud.eu/phr96-aac"]:
    print("@@ icy", u, "|", icy(u)[:200])
