"""Web Mercator imagery. World coordinates are 0..1 in both axes."""
import io,math,os,time
from functools import lru_cache
import requests
from PIL import Image
import config as C
Image.MAX_IMAGE_PIXELS=None

def merc(lat,lon):
    s=math.sin(math.radians(lat))
    return (lon+180)/360, 0.5-math.log((1+s)/(1-s))/(4*math.pi)

@lru_cache(maxsize=600)
def tile(z,x,y):
    f=f"cache/{C.PROVIDER}/{z}/{x}_{y}.jpg"
    if not os.path.exists(f):
        if C.PROVIDER=="mapbox":
            url=f"https://api.mapbox.com/v4/mapbox.satellite/{z}/{x}/{y}.jpg90?access_token={os.environ['MAPBOX_TOKEN']}"
        else:
            url=f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
        for n in range(4):
            try:
                r=requests.get(url,timeout=20); r.raise_for_status(); break
            except requests.RequestException:
                if n==3: raise SystemExit(f"Tile download failed at z{z}. Check network/token.")
                time.sleep(2**n)
        os.makedirs(os.path.dirname(f),exist_ok=True)
        open(f+".tmp","wb").write(r.content); os.replace(f+".tmp",f)
    return Image.open(f).convert("RGB")

@lru_cache(maxsize=1)
def blue_marble():
    """Low-res offline NASA Blue Marble, cropped around India, reprojected to Mercator."""
    from mpl_toolkits import basemap_data
    im=Image.open(os.path.join(list(basemap_data.__path__)[0],"bmng.jpg")).convert("RGB")
    k=im.width/360
    x0,x1=merc(0,40)[0],merc(0,130)[0]; y0,y1=merc(55,0)[1],merc(-25,0)[1]
    ow=2400; oh=int(ow*(y1-y0)/(x1-x0))
    out=Image.new("RGB",(ow,oh))
    for r in range(oh):
        lat=math.degrees(math.atan(math.sinh(math.pi*(1-2*(y0+(r+.5)/oh*(y1-y0))))))
        row=(90-lat)*k
        out.paste(im.resize((ow,1),Image.BILINEAR,box=(220*k,row,310*k,row+1)),(0,r))
    return out,(x0,y0,x1,y1)

def view(cx,cy,span):
    """Frame of width `span` (world units) centred on cx,cy."""
    hs=span*C.H/C.W; l,t=cx-span/2,cy-hs/2
    if C.PROVIDER=="preview":
        im,(x0,y0,x1,y1)=blue_marble(); k=im.width/(x1-x0)
        return im.resize((C.W,C.H),Image.BICUBIC,box=((l-x0)*k,(t-y0)*k,(l+span-x0)*k,(t+hs-y0)*k))
    z=max(2,min(C.MAX_ZOOM,math.ceil(math.log2(C.W/(256*span)))))
    n=2**z; px=256*n
    a,b,c,d=l*px,t*px,(l+span)*px,(t+hs)*px
    tx,ty=int(a//256),int(b//256)
    m=Image.new("RGB",((int(c//256)-tx+1)*256,(int(d//256)-ty+1)*256))
    for x in range(tx,int(c//256)+1):
        for y in range(ty,int(d//256)+1):
            if 0<=y<n: m.paste(tile(z,x%n,y),((x-tx)*256,(y-ty)*256))
    return m.resize((C.W,C.H),Image.LANCZOS,box=(a-tx*256,b-ty*256,c-tx*256,d-ty*256))
