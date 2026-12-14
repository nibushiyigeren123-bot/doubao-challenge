"""Fetch pinned upstream sources. By default never overwrite a modified local file."""
from pathlib import Path
import argparse, concurrent.futures as cf, json, hashlib,time
ref="262ec02493d111448c0db48a228c989d81ac7138"
base=f"https://raw.githubusercontent.com/kijinseija114/meow-ai-arena/{ref}/"
here=Path(__file__).resolve().parent
destination=here.parent/"upstream"
# Both manifests are already restricted to the files used by the challenge.
files=[e for name in ("tree","solo") for e in json.loads((here/f"{name}.json").read_text("utf8"))]

def one(e,offline):
    p=e["path"]
    out=(destination/p).resolve()
    if not out.is_relative_to(destination.resolve()):
        raise ValueError(p)
    def verify(data):
        if hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()!=e["sha"]:
            raise ValueError(f"Git blob mismatch: {p}")
    if out.exists() or offline:
        verify(out.read_bytes())
        return
    import requests
    for i in range(4):
        try:
            r=requests.get(base+p,timeout=25)
            r.raise_for_status()
            verify(r.content)
            break
        except Exception:
            if i==3:raise
            time.sleep(i+1)
    out.parent.mkdir(exist_ok=True,parents=True)
    with out.open("xb") as stream:
        stream.write(r.content)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--offline",action="store_true",help="只核对磁盘已有文件")
    args=ap.parse_args()
    with cf.ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda e:one(e,args.offline),files))
    print(f"{len(files)} files verified at {ref}")
