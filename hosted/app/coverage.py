"""Delivery limits. State geometry derived from geoBoundaries IND ADM1 93758946."""
import json, zlib, math
from functools import lru_cache
from types import SimpleNamespace
from .config import DATA_DIR
from .services.routing import haversine_km

LIMIT = 15000

@lru_cache(maxsize=1)
def boundaries():
    return json.loads(zlib.decompress((DATA_DIR/'states.z').read_bytes()))

def inside(x,y,ring):
    odd=False
    a,b=ring[-1]
    for c,d in ring:
        if (b>y)!=(d>y) and x < (c-a)*(y-b)/(d-b)+a:
            odd=not odd
        a,b=c,d
    return odd

@lru_cache(maxsize=4096)
def region(lat,lon):
    x,y=lon*100000,lat*100000
    matches=set()
    for code,(west,south,east,north),rings in boundaries():
        if west<=x<=east and south<=y<=north and inside(x,y,rings[0]) and not any(inside(x,y,r) for r in rings[1:]):
            matches.add(code)
    return next(iter(matches)) if len(matches)==1 else None

def point(s):
    lat,lon=float(s['latitude']),float(s['longitude'])
    if not (6<=lat<=38 and 68<=lon<=98): raise ValueError
    return SimpleNamespace(latitude=lat,longitude=lon)

def coverage(cfg):
    k=point(cfg['kitchen'])
    state=region(k.latitude,k.longitude)
    if not state:return "Cannot verify the kitchen state. Move the kitchen pin inland or check its coordinates."
    if cfg['kitchen'].get('region',state)!=state:return "Kitchen pin does not match its selected state. Check the state and pin."
    factor=max(1.2,float(cfg.get('road_distance_factor',1.2)))
    for i,s in enumerate(cfg['shelters'],1):
        v=point(s)
        if s.get("region",state)!=state or region(v.latitude,v.longitude)!=state:
            return f"Stop {i} must be inside the kitchen’s state or union territory. Check the pin and state."
        metres=math.ceil(round(haversine_km(k,v)*factor*1000,7))
        if metres>LIMIT:return f"Stop {i} is {metres/1000:.3f} km away by estimate. Choose a stop within 15 km of the kitchen."
    return None
