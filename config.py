import os
W,H,FPS=1080,1920,30
DURATION,INTRO,OUTRO,HOLD,FADE=60,4,6,3,1          # seconds
PROVIDER=os.getenv("MAP_PROVIDER","esri")          # esri | mapbox | preview
MAX_ZOOM=15
MIN_SPAN_DEG={"preview":5.0}.get(PROVIDER,0.45)    # closest camera width; lower = more zoom
PADDING=1.7
SMOOTH_S=0.9                                       # higher = calmer camera
ROUTE_COLORS={"road":(255,170,235),"rail":(150,230,120),"air":(120,210,255)}  # RGB
ROUTE_WIDTH,MARKER_R=4,11
START_DATE=""                                     # "YYYY-MM-DD", empty = from first record
END_DATE=""                                       # "YYYY-MM-DD" (inclusive), empty = to last record
INCLUDE_FLIGHTS=True
MAX_LABELS,FONT_LABEL,FONT_KM,COUNTER_Y=14,30,120,170
TITLE="My Travel Timeline 2026"
DATE_FMT="%b %Y"
OUTPUT="output/travel_timeline.mp4"
MUSIC=os.getenv("MUSIC","")                        # optional audio file
