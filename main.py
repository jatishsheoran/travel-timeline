import argparse,hashlib,json,math,os,subprocess
from datetime import datetime
import numpy as np, cv2
from PIL import Image,ImageDraw,ImageFont
import config as C
from data.timeline_processor import load,destinations
from mapping.satellite_map import merc,view

ap=argparse.ArgumentParser()
ap.add_argument("timeline",nargs="?",default="timeline.json")
ap.add_argument("--stills",action="store_true",help="render 3 test frames only")
args=ap.parse_args()
legs,visits=load(args.timeline)
if not legs: raise SystemExit("No movement segments found")
places=destinations(legs,visits)

for l in legs:
    p=np.array([merc(*x) for x in l["pts"]])
    if l["mode"]=="air":                                # arc, so flights read as flights
        a,b=p[0],p[-1]; u=np.linspace(0,1,60)[:,None]; d=b-a
        p=a+d*u+np.array([d[1],-d[0]])*(.12*np.sin(np.pi*u))*(1 if d[0]>0 else -1)
    l["p"]=p
    l["cum"]=np.r_[0,np.cumsum(np.hypot(*np.diff(p,axis=0).T))]

TOTAL=C.DURATION*C.FPS
n_in,n_out=C.INTRO*C.FPS,(C.OUTRO+C.HOLD)*C.FPS
n=TOTAL-n_in-n_out
w=np.array([l["km"]**.4*(1 if l["mode"]=="road" else 4) for l in legs]); edge=np.r_[0,np.cumsum(w)]/w.sum()*n   # flights and trains move slower

def box(pts,minspan):
    lo,hi=pts.min(0),pts.max(0)
    span=max((hi[0]-lo[0])*C.PADDING,(hi[1]-lo[1])*C.PADDING*C.W/C.H,minspan)
    return (*(lo+hi)/2,math.log(span))
full=box(np.vstack([l["p"] for l in legs]),C.MIN_SPAN_DEG/360)

idx=np.minimum(np.searchsorted(edge,np.arange(n),side="right")-1,len(legs)-1)
cam=np.array([box(legs[i]["p"],C.MIN_SPAN_DEG/360) for i in idx])
k=int(C.SMOOTH_S*C.FPS)
pad=np.pad(cam[:,2],k,mode="edge")
cam[:,2]=[pad[i:i+2*k+1].max() for i in range(n)]      # zoom out before a long leg
g=np.exp(-.5*(np.arange(-2*k,2*k+1)/(k*.7))**2); g/=g.sum()
cam=np.stack([np.convolve(np.pad(cam[:,c],2*k,mode="edge"),g,"valid") for c in range(3)],1)

ease=lambda u:u*u*(3-2*u)
mix=lambda a,b,u:np.array(a)+(np.array(b)-np.array(a))*ease(u)
wide=(full[0],full[1],full[2]+.35)

font=lambda s:ImageFont.truetype("assets/DejaVuSans-Bold.ttf",s)
F_KM,F_DATE,F_TITLE,F_LAB,F_SMALL=map(font,(C.FONT_KM,42,58,C.FONT_LABEL,24))

def text(d,xy,s,f,anchor="mm"):
    d.text(xy,s,font=f,fill="white",anchor=anchor,stroke_width=3,stroke_fill=(0,0,0))

ICON_W=230                                           # vehicle width in pixels
SHEET=Image.open("assets/vehicles.png").convert("RGBA")   # 7 vehicles x 30 frames, 240x110 each
ROWS={"IN_PASSENGER_VEHICLE":2,"IN_VEHICLE":0,"MOTORCYCLING":1,"IN_BUS":2,"IN_TRAIN":3,
      "IN_SUBWAY":3,"FLYING":4,"CYCLING":5,"WALKING":6}
KIND={datetime.fromisoformat(s["startTime"]):s["activity"].get("topCandidate",{}).get("type")
      for s in json.load(open(args.timeline,encoding="utf-8"))["semanticSegments"] if "activity" in s}

def vehicle(img,xy,ang,kind,i):
    row=ROWS.get(kind)
    if row is None:                                    # unknown activity: plain dot
        cv2.circle(img,tuple(xy.astype(int)),C.MARKER_R,(255,255,255),-1,cv2.LINE_AA); return
    f=i%30
    s=SHEET.crop((f*240,row*110,(f+1)*240,(row+1)*110)).resize((ICON_W,ICON_W*110//240),Image.LANCZOS)
    west=math.cos(ang)<0
    if west: s=s.transpose(Image.FLIP_LEFT_RIGHT)      # face the direction of travel
    if row==4:                                         # plane: gentle tilt and float
        tilt=math.degrees(math.asin(-math.sin(ang)))*.35
        s=s.rotate(-tilt if west else tilt,Image.BICUBIC,expand=True)
        xy=xy+(0,6*math.sin(i*2*math.pi/90))
    base=Image.fromarray(img)
    base.paste(s,(int(xy[0]-s.width/2),int(xy[1]-s.height*.6)),s)
    img[:]=np.array(base)

def frame(i):
    j=min(max(i-n_in,0),n-1)
    if i<n_in: c=mix(wide,cam[0],i/n_in)
    elif i<n_in+n: c=cam[j]
    else: c=mix(cam[-1],full,min(1,(i-n_in-n)/(C.OUTRO*C.FPS)))
    cx,cy,span=c[0],c[1],math.exp(c[2])
    img=np.array(view(cx,cy,span))
    scr=lambda p:((p-(cx,cy))/span*C.W+(C.W/2,C.H/2))
    pos=-1 if i<n_in else n if i>=n_in+n else j+1
    over=img.copy(); dist=0; head=None; when=legs[0]["t"]; ang=0; kind=None
    for m,l in enumerate(legs):
        if pos<=edge[m]: break
        u=min(1,(pos-edge[m])/(edge[m+1]-edge[m]))
        s=u*l["cum"][-1]; keep=l["p"][l["cum"]<=s]
        tip=np.array([np.interp(s,l["cum"],l["p"][:,a]) for a in (0,1)])
        line=(scr(np.vstack([keep,tip]))*16).astype(np.int32)
        cv2.polylines(over,[line],False,C.ROUTE_COLORS[l["mode"]],C.ROUTE_WIDTH,cv2.LINE_AA,4)
        dist+=l["km"]*u; head=scr(tip); when=l["t"]; kind=KIND.get(l["t"])
        a,b=(np.array([np.interp(v,l["cum"],l["p"][:,k]) for k in (0,1)])
             for v in (max(0,s-.08*l["cum"][-1]),min(l["cum"][-1],s+.08*l["cum"][-1])))
        ang=math.atan2(b[1]-a[1],b[0]-a[0])
    img=cv2.addWeighted(over,.85,img,.15,0)
    if head is not None and i<n_in+n:
        glow=img.copy(); xy=tuple(head.astype(int))
        cv2.circle(glow,xy,int(C.MARKER_R*(2.6+.5*math.sin(i/5))),(255,255,255),-1,cv2.LINE_AA)
        img=cv2.addWeighted(glow,.3,img,.7,0)
        vehicle(img,head,ang,kind,i)
    im=Image.fromarray(img); d=ImageDraw.Draw(im)
    used=[(0,0,C.W,430)]; shown=0
    for name,_,first,p in places:
        if shown>=C.MAX_LABELS or pos<0 or (pos<n and first>when): continue
        x,y=scr(np.array(merc(*p)))
        for dx,dy,an in ((0,-28,"mm"),(0,30,"mm"),(14,0,"lm"),(-14,0,"rm")):
            b=d.textbbox((x+dx,y+dy),name,font=F_LAB,anchor=an,stroke_width=3)
            if b[0]<10 or b[2]>C.W-10 or b[3]>C.H-120: continue
            if any(b[0]<r[2] and b[2]>r[0] and b[1]<r[3] and b[3]>r[1] for r in used): continue
            d.ellipse((x-5,y-5,x+5,y+5),fill="white",outline="black")
            text(d,(x+dx,y+dy),name,F_LAB,an); used.append(b); shown+=1; break
    text(d,(C.W/2,C.COUNTER_Y),f"{dist:,.0f} km",F_KM)
    date=when.strftime(C.DATE_FMT)
    if pos>=n: date=f"{legs[0]['t']:{C.DATE_FMT}} – {legs[-1]['t']:{C.DATE_FMT}}"
    text(d,(C.W/2,C.COUNTER_Y+95),date,F_DATE)
    text(d,(C.W/2,C.COUNTER_Y+190),C.TITLE,F_TITLE)
    credit={"esri":"Imagery © Esri, Maxar, Earthstar Geographics","mapbox":"© Mapbox © OpenStreetMap © Maxar",
            "preview":"Low-res preview · NASA Blue Marble"}[C.PROVIDER]
    text(d,(C.W/2,C.H-75),"Routes approximate · not to survey accuracy",F_SMALL)
    text(d,(C.W/2,C.H-40),credit+" · City names: GeoNames",F_SMALL)
    fade=min(1,(TOTAL-1-i)/(C.FADE*C.FPS))
    return im if fade==1 else Image.blend(Image.new("RGB",im.size),im,fade)

print(f"{len(legs)} legs, {sum(l['km'] for l in legs):,.0f} km, {len(places)} places")
os.makedirs("output",exist_ok=True)
if args.stills:
    for i in (n_in//2,n_in+n//2,TOTAL-2*C.FPS): frame(i).save(f"output/still_{i}.jpg")
    raise SystemExit
# resume cache is keyed to data + code + settings
key=b"".join(open(f,"rb").read() for f in (args.timeline,"config.py","main.py","mapping/satellite_map.py","data/timeline_processor.py","assets/vehicles.png"))
fd="cache/frames_"+hashlib.md5(key+C.PROVIDER.encode()).hexdigest()[:10]; os.makedirs(fd,exist_ok=True)
for i in range(TOTAL):
    f=f"{fd}/{i:05d}.jpg"
    if os.path.exists(f): continue
    frame(i).save(f+".tmp","JPEG",quality=93); os.replace(f+".tmp",f)
    if i%150==0: print(f"frame {i}/{TOTAL}",flush=True)
cmd=["ffmpeg","-y","-loglevel","error","-framerate",str(C.FPS),"-i",f"{fd}/%05d.jpg"]
if C.MUSIC: cmd+=["-stream_loop","-1","-i",C.MUSIC,"-af",f"volume=0.25,afade=t=out:st={C.DURATION-2}:d=2","-c:a","aac"]
cmd+=["-t",str(C.DURATION),"-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",
      "-vf","scale=out_range=tv","-movflags","+faststart",C.OUTPUT]
subprocess.run(cmd,check=True); print("Done:",C.OUTPUT)