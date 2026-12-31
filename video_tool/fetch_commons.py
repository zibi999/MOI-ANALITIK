import urllib.parse,hashlib,urllib.request,sys,time
from pathlib import Path
out=Path(sys.argv[1]); out.mkdir(parents=True,exist_ok=True)
UA={"User-Agent":"video-builder/1.0 (educational script)"}
names=[l.strip() for l in open(sys.argv[2]) if l.strip()]
for n in names:
    n=n.replace(" ","_"); h=hashlib.md5(n.encode()).hexdigest()
    base=f"https://upload.wikimedia.org/wikipedia/commons"
    n2=urllib.parse.quote(n); urls=[f"{base}/thumb/{h[0]}/{h[:2]}/{n2}/{w}px-{n2}" for w in (1920,1280)]+[f"{base}/{h[0]}/{h[:2]}/{n2}"]
    for u in urls:
        try:
            data=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read()
            dst=out/(Path(n).stem[:60]+Path(n).suffix.lower()); dst.write_bytes(data)
            print("OK",len(data)//1024,"KB",u.split('/')[-1][:80]); break
        except Exception as e:
            err=str(e)
        time.sleep(1.0)
    else: print("FAIL",n,err)
