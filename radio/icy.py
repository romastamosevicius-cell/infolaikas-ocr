import json, os, re, socket, ssl, time
from urllib.parse import urlparse
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sts = json.load(open(os.path.join(HERE, "lt-stations.json"), encoding="utf-8"))
lt = json.load(open(os.path.join(HERE, "lt.json"), encoding="utf-8"))["stations"]


def icy(url):
    try:
        with requests.get(url, headers={"Icy-MetaData": "1", "User-Agent": "Mozilla/5.0"}, stream=True, timeout=(6, 8)) as r:
            mi = r.headers.get("icy-metaint")
            h = {k: v for k, v in r.headers.items() if k.lower().startswith(("icy", "ice", "content-type"))}
            if not mi:
                return "BE icy-metaint", h
            mi = int(mi)
            buf = b""
            for ch in r.raw.stream(4096, decode_content=False):
                buf += ch
                if len(buf) > mi + 4100:
                    break
            n = buf[mi] * 16
            meta = buf[mi + 1: mi + 1 + n].decode("utf-8", "ignore")
            return "META: " + meta.strip("\x00"), h
    except Exception as e:
        return "KLAIDA " + type(e).__name__, {}


for st in sts:
    url = (lt.get(st["slug"], {}).get("urls") or [st["url"]])[0]
    res, h = icy(url)
    print("@@", st["slug"], "|", url, "|", res[:160], "|", json.dumps(h)[:300])
