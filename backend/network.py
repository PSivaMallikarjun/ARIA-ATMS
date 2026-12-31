"""Privacy-conscious response-provider registry and internal assignment state machine.

A provider token can poll only its own jobs and update only its own status.
No external phone calls, traffic fines, claim submission or medical dispatch.
"""
import hashlib, hmac, math, secrets, json, uuid, time, re
KINDS=("hospital","ambulance","police","garage","tow","insurer")
STATUSES=("unknown","available","busy","offline")
NEXT={"requested":("acknowledged","declined","cancelled"),"acknowledged":("en_route","declined","cancelled"),"en_route":("arrived","cancelled"),"arrived":("completed","cancelled"),"completed":(),"declined":(),"cancelled":()}
FRESH_MS=15*60*1000
def now():return int(time.time()*1000)
def clean(v,n=160):
    if not isinstance(v,str) or not v.strip() or len(v)>n:raise ValueError("Invalid text value")
    return v.strip()
def coord(v,lo,hi):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError("Invalid coordinates")
    return v
def distance_km(lat1,lon1,lat2,lon2):
    a,b=map(math.radians,(lat1,lat2));dlat=b-a;dlon=math.radians(lon2-lon1)
    q=math.sin(dlat/2)**2+math.cos(a)*math.cos(b)*math.sin(dlon/2)**2
    return 6371.0088*2*math.asin(min(1,math.sqrt(max(0,q))))
def provider_record(p,t=None):
    if p.get("kind") not in KINDS:raise ValueError("Unknown provider type")
    if p.get("authorized") is not True:raise ValueError("Provider authorization must be confirmed")
    status=p.get("availability","unknown")
    if status not in STATUSES:raise ValueError("Invalid availability")
    brands=p.get("brands",[])
    if not isinstance(brands,list) or len(brands)>30:raise ValueError("Invalid brand list")
    return {"id":"PRV-"+uuid.uuid4().hex[:12].upper(),"name":clean(p.get("name")),"kind":p["kind"],"region":clean(p.get("region")),"lat":coord(p.get("lat"),-90,90),"lon":coord(p.get("lon"),-180,180),"brands":[clean(b,60) for b in brands],"availability":status,"updatedAt":t or now(),"source":"simulation" if p.get("simulation") is True else "operator registry","contact":clean(p.get("contact","Not provided"),160),"authorized":True}
def available(p,t=None):
    t=now() if t is None else t
    return p.get("availability")=="available" and 0<=t-p.get("updatedAt",0)<=FRESH_MS
def match_providers(providers,incident,radius=50,t=None):
    radius=coord(radius,1,500);lat=coord(incident.get("lat"),-90,90);lon=coord(incident.get("lon"),-180,180)
    brand=str(incident.get("vehicleBrand") or "").strip().casefold();results=[]
    for pr in providers:
        if pr.get("region")!=incident.get("region") or (pr.get("source")=="simulation")!=(incident.get("source")=="simulation"):continue
        d=distance_km(lat,lon,pr["lat"],pr["lon"])
        if d>radius:continue
        brands=[b.casefold() for b in pr.get("brands",[])]
        brand_match=pr["kind"]!="garage" or not brand or brand in brands or "all brands" in brands
        results.append(dict(pr,distanceKm=round(d,2),freshAvailable=available(pr,t),brandMatch=brand_match))
    return sorted(results,key=lambda x:(not x["brandMatch"],not x["freshAvailable"],x["distanceKm"]))
def assignment(incident,provider,t=None):
    if incident.get("status")!="confirmed":raise ValueError("Operator verification required")
    if not provider.get("authorized"):raise ValueError("Provider is not authorized")
    if provider.get("region")!=incident.get("region"):raise ValueError("Provider region mismatch")
    if (provider.get("source")=="simulation")!=(incident.get("source")=="simulation"):raise ValueError("Training and operational records cannot be mixed")
    if not incident.get("source"):raise ValueError("Incident source is required")
    t=now() if t is None else t
    return {"id":"JOB-"+uuid.uuid4().hex[:12].upper(),"incidentId":incident["id"],"providerId":provider["id"],"providerName":provider["name"],"kind":provider["kind"],"status":"requested","source":"training queue" if incident.get("source")=="simulation" else "internal queue","case":{"reference":incident["id"],"type":incident["type"],"severity":incident["severity"],"location":incident["location"],"lat":incident.get("lat"),"lon":incident.get("lon"),"locationSource":incident.get("locationSource","camera reference"),"vehicleBrand":incident.get("vehicleBrand",""),"eventAt":incident["created"]},"created":t,"updatedAt":t,"timeline":[{"at":t,"text":"Operator approved internal request; awaiting provider acknowledgment","actor":"Operator"}]}
def advance(job,status,actor,t=None,position=None):
    if status not in NEXT.get(job["status"],()):raise ValueError("Invalid status transition")
    if actor=="Operator" and status!="cancelled":raise ValueError("Only provider-reported acknowledgments and progress are accepted")
    t=now() if t is None else t
    j=json.loads(json.dumps(job));j["status"]=status;j["updatedAt"]=t
    if position is not None:
        if not isinstance(position,dict):raise ValueError("Invalid position")
        j["position"]={"lat":coord(position.get("lat"),-90,90),"lon":coord(position.get("lon"),-180,180),"at":t}
    j["timeline"].append({"at":t,"text":status.replace("_"," ").title(),"actor":actor})
    return j
def make_token():return secrets.token_urlsafe(32)
def token_hash(token):return hashlib.sha256(token.encode()).hexdigest()
def valid_token(token,digest):return isinstance(token,str) and hmac.compare_digest(token_hash(token),digest)
