from app.coverage import coverage
from app.main import app
from fastapi import Request
from fastapi.responses import JSONResponse
import httpx
@app.middleware("http")
async def restrict(request:Request,call_next):
    path=request.url.path
    if path not in ("/health","/api/v1/demo","/api/v1/finance/analyze","/search","/api/v1/coverage"):
        return JSONResponse({"detail":"Unavailable"},status_code=404)
    if int(request.headers.get("content-length",0))>64000:
        return JSONResponse({"detail":"Request too large"},status_code=413)
    if path.endswith("/analyze"):
        try:
            cfg=(await request.json())["routing"]
            if len(cfg["shelters"])<=30:
                err=coverage(cfg)
                if err:return JSONResponse({"detail":err},status_code=422)
                if float(cfg.get("road_distance_factor",1.2))<1.2:return JSONResponse({"detail":"Minimum road distance factor is 1.2"},status_code=422)
            if len(cfg["vehicles"])>10 or len(cfg["shelters"])>30 or float(cfg.get("solver_time_limit_seconds",3))>3:
                return JSONResponse({"detail":"Demo limits exceeded"},status_code=400)
        except Exception:
            return JSONResponse({"detail":"Invalid plan"},status_code=400)
    return await call_next(request)
@app.post("/search")
async def search(request:Request):
    try:
        q=(await request.json())["q"].strip()
        if not 3<=len(q)<=180: raise ValueError
        async with httpx.AsyncClient(timeout=8) as client:
            response=await client.get("https://photon.komoot.io/api/",params={"q":q,"countrycode":"IN","limit":3},headers={"User-Agent":"WarmMeal-Student-Demo/1.0"})
            response.raise_for_status()
            return {"features":response.json()["features"][:3]}
    except Exception:
        return JSONResponse({"error":"Search unavailable"},status_code=503)

@app.post("/api/v1/coverage")
async def check_pins(request:Request):
    try:
        data=await request.json()
        if len(data['shelters'])>30: raise ValueError
        error=coverage(data)
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError):
        error="Invalid location. Check the pin."
    return JSONResponse({"detail":error},status_code=422 if error else 200)
