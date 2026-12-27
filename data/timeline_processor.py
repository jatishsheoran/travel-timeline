import json,re,math,unicodedata
from datetime import datetime
from collections import defaultdict
import geonamescache
import config as C

def ll(s): return tuple(map(float,re.findall(r"-?\d+(?:\.\d+)?",s)[:2]))
def ts(s): return datetime.fromisoformat(s)
def km(a,b):
    la,lo,lb,lp=map(math.radians,(*a,*b))
    return 12742*math.asin(math.sqrt(math.sin((lb-la)/2)**2+math.cos(la)*math.cos(lb)*math.sin((lp-lo)/2)**2))

def load(path):
    segs=json.load(open(path,encoding="utf-8"))["semanticSegments"]
    track=sorted((ts(p["time"]),ll(p["point"])) for s in segs for p in s.get("timelinePath",[]))
    legs,visits,i=[],[],0
    for s in sorted(segs,key=lambda s:ts(s["startTime"])):
        t0,t1=ts(s["startTime"]),ts(s["endTime"])
        if "visit" in s:
            p=s["visit"].get("topCandidate",{}).get("placeLocation",{}).get("latLng")
            if p: visits.append((t0,ll(p),(t1-t0).total_seconds()/3600))
        a=s.get("activity")
        if not a or "start" not in a or "end" not in a: continue
        kind=a.get("topCandidate",{}).get("type","")
        mode="air" if kind=="FLYING" else "rail" if kind in("IN_TRAIN","IN_SUBWAY") else "road"
        if mode=="air" and not C.INCLUDE_FLIGHTS: continue
        p,q=ll(a["start"]["latLng"]),ll(a["end"]["latLng"])
        while i<len(track) and track[i][0]<t0: i+=1
        pts,last,j=[p],t0,i
        while mode!="air" and j<len(track) and track[j][0]<=t1:
            t,x=track[j]; j+=1
            d=km(pts[-1],x); h=max((t-last).total_seconds(),60)/3600
            if d>0.1 and d/h<200: pts.append(x); last=t     # drop duplicates and GPS jumps
        pts.append(q)
        path=sum(km(x,y) for x,y in zip(pts,pts[1:]))
        d=a.get("distanceMeters",0)/1000 or path
        hours=max((t1-t0).total_seconds(),60)/3600
        if d<0.1 or d/hours>(1100 if mode=="air" else 200): continue
        legs.append(dict(t=t0,mode=mode,pts=pts,km=d))
    def inside(t):
        day=t.date().isoformat()
        return (not C.START_DATE or day>=C.START_DATE) and (not C.END_DATE or day<=C.END_DATE)
    return [l for l in legs if inside(l["t"])],[v for v in visits if inside(v[0])]

def destinations(legs,visits):
    """Name each visit from the offline GeoNames list; rank by time spent."""
    cities=list(geonamescache.GeonamesCache().get_cities().values())
    out=defaultdict(lambda:[0,None,None])
    for t,p,hours in visits:
        near=[(km(p,(c["latitude"],c["longitude"])),c) for c in cities
              if abs(c["latitude"]-p[0])<.5 and abs(c["longitude"]-p[1])<.5]
        near=[x for x in near if x[0]<20]
        if not near: continue
        name=min(near,key=lambda x:x[0])[1]["name"]
        name="".join(ch for ch in unicodedata.normalize("NFKD",name) if not unicodedata.combining(ch))
        o=out[name]; o[0]+=min(hours,48)
        if o[1] is None: o[1],o[2]=t,p
    return sorted(((n,*v) for n,v in out.items()),key=lambda x:-x[1])
