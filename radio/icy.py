import requests, time
def icy(url):
    try:
        with requests.get(url, headers={"Icy-MetaData": "1", "User-Agent": "Mozilla/5.0"}, stream=True, timeout=(6, 8)) as r:
            mi = r.headers.get("icy-metaint")
            if not mi: return "%s BE META %s" % (r.status_code, r.headers.get("content-type"))
            mi = int(mi); buf = b""
            for ch in r.raw.stream(4096, decode_content=False):
                buf += ch
                if len(buf) > mi + 4100: break
            return "META " + buf[mi + 1: mi + 1 + buf[mi] * 16].decode("utf-8", "ignore").strip("\x00")
    except Exception as e:
        return "ERR " + type(e).__name__
U = ["https://stream4.radijas.lt/relaxfm", "https://stream4.radijas.lt/zipfm", "https://stream4.radijas.lt/rc", "https://stream4.radijas.lt/radiocentras", "https://stream4.radijas.lt/rockfm",
     "https://stream1.relaxfm.lt/relaxfm128.mp3", "https://stream1.zipfm.lt/zipfm128.mp3", "https://stream2.zipfm.lt/zipfm128.mp3", "https://stream2.rc.lt/rc128.mp3", "https://stream1.rc.lt/rc128.mp3"]
for rnd in range(2):
    for u in U: print("@@", rnd, u, "|", icy(u)[:150])
    if rnd == 0: time.sleep(240)
