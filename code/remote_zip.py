"""Read members of a remote ZIP with HTTP range requests (no full download)."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import io, sys, zipfile, urllib.request, time
class HttpFile(io.RawIOBase):
    def __init__(s, url):
        s.url = url; s.pos = 0
        r = s._get("bytes=0-0"); s.size = int(r.headers["Content-Range"].split("/")[1])
    def _get(s, rng):
        for k in range(6):
            try:
                req = urllib.request.Request(s.url, headers={"Range": rng, "User-Agent": "research-client/1.0"})
                return urllib.request.urlopen(req, timeout=120)
            except Exception as e:
                time.sleep(10 * (k + 1)); err = e
        raise err
    def seekable(s): return True
    def readable(s): return True
    def tell(s): return s.pos
    def seek(s, o, w=0):
        s.pos = o if w == 0 else (s.pos + o if w == 1 else s.size + o); return s.pos
    def read(s, n=-1):
        if n is None or n < 0: n = s.size - s.pos
        if n == 0 or s.pos >= s.size: return b""
        end = min(s.size, s.pos + n) - 1
        b = s._get(f"bytes={s.pos}-{end}").read(); s.pos += len(b); return b
    def readinto(s, b):
        d = s.read(len(b)); b[:len(d)] = d; return len(d)
def open_zip(url): return zipfile.ZipFile(io.BufferedReader(HttpFile(url), buffer_size=1 << 20))
if __name__ == "__main__":
    z = open_zip(sys.argv[1]); names = z.namelist(); print(len(names))
    for n in names[:40]: print(n, z.getinfo(n).file_size)
