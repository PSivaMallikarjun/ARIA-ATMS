"""Local ARIA API and static operator console. No external dispatch or enforcement.
Run with ARIA_TOKEN set; default binds loopback only. SQLite persists cases and audit.
"""
import os, sqlite3, json, time, uuid, math, hmac, pathlib, re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, unquote
from mimetypes import guess_type
from threading import Lock
from datetime import datetime, timezone
import network

ROOT=pathlib.Path(__file__).resolve().parents[1]
DB=pathlib.Path(os.getenv("ARIA_DB",str(ROOT/"aria.sqlite")))
FRAMES=pathlib.Path(os.getenv("ARIA_FRAMES",str(ROOT/"frames")))
PUBLIC=ROOT/"public"
TOKEN=os.getenv("ARIA_TOKEN","")
LOCK=Lock()
ALLOWED_ACTIONS=("Emergency coordination","Traffic police coordination","Vehicle recovery","Insurance claim draft")
def now(): return int(time.time()*1000)
def db():
    c=sqlite3.connect(DB,timeout=10);c.row_factory=sqlite3.Row
    return c
def init():
    DB.parent.mkdir(parents=True,exist_ok=True)
    with db() as c:
        c.executescript("""PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS cameras(id TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS readings(id INTEGER PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS incidents(id TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS providers(id TEXT PRIMARY KEY, data TEXT NOT NULL, token_hash TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, data TEXT NOT NULL);""")
def load(c,table,limit=1000):
    return [json.loads(r["data"]) for r in c.execute(f"SELECT data FROM {table} ORDER BY rowid DESC LIMIT ?",(limit,))]
def get(c,table,uid):
    r=c.execute(f"SELECT data FROM {table} WHERE id=?",(uid,)).fetchone()
    return json.loads(r["data"]) if r else None
def log(c,text,actor="Authorized operator"):
    c.execute("INSERT INTO audit(data) VALUES(?)",(json.dumps({"at":now(),"text":text,"actor":actor}),))
def string(v,name,n=160):
    if not isinstance(v,str) or not v.strip() or len(v)>n: raise ValueError(f"Invalid {name}")
    return v.strip()
def number(v,name,lo,hi):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo<=v<=hi: raise ValueError(f"Invalid {name}")
    return v
def identifier(v):
    s=string(v,"ID",80)
    if not re.fullmatch(r"[A-Za-z0-9_-]+",s):raise ValueError("ID must contain only letters, digits, underscore, hyphen")
    return s
def register_camera(p):
    camera={"id":identifier(p.get("id")),"region":string(p.get("region"),"region"),"corridor":string(p.get("corridor"),"corridor"),"label":string(p.get("label"),"location"),"lat":number(p.get("lat"),"latitude",-90,90),"lon":number(p.get("lon"),"longitude",-180,180),"limit":number(p.get("limit"),"configured limit",5,250),"source":"simulation" if p.get("simulation") is True else "authorized","online":False,"lastSeen":0}
    if p.get("authorized") is not True:raise ValueError("Explicit authorization required")
    with LOCK,db() as c:
        existing=get(c,"cameras",camera["id"])
        if existing:camera["lastSeen"]=existing.get("lastSeen",0)
        c.execute("INSERT OR REPLACE INTO cameras VALUES(?,?)",(camera["id"],json.dumps(camera)));log(c,"Registered camera "+camera["id"])
    return camera
def camera_heartbeat(p):
    cid=identifier(p.get("cameraId"))
    with LOCK,db() as c:
        cam=get(c,"cameras",cid)
        if not cam:raise ValueError("Unknown camera")
        cam["lastSeen"]=now();cam["online"]=True
        c.execute("UPDATE cameras SET data=? WHERE id=?",(json.dumps(cam),cid))
    return cam
def observation(p):
    cid=identifier(p.get("cameraId"));kmh=number(p.get("kmh"),"speed km/h",0,350)
    at=number(p.get("at",now()),"timestamp",0,now()+60000)
    if p.get("calibrated") is not True:raise ValueError("Speed requires calibrated measurement")
    with LOCK,db() as c:
        cam=get(c,"cameras",cid)
        if not cam:raise ValueError("Unknown camera")
        if "source" in p and p["source"] not in ("atms","experimental_vision","simulation"):raise ValueError("Unknown source")
        if cam["source"]=="simulation" and p.get("source")!="simulation":raise ValueError("Synthetic camera requires simulation source")
        r={"cameraId":cid,"region":cam["region"],"corridor":cam["corridor"],"at":at,"kmh":kmh,"limit":cam["limit"],"over":kmh>cam["limit"],"source":p.get("source","atms")}
        c.execute("INSERT INTO readings(data) VALUES(?)",(json.dumps(r),))
        c.execute("DELETE FROM readings WHERE id NOT IN (SELECT id FROM readings ORDER BY id DESC LIMIT 20000)")
        cam["lastSeen"]=now();cam["online"]=True;c.execute("UPDATE cameras SET data=? WHERE id=?",(json.dumps(cam),cid))
    return r
def create_incident(p):
    cid=identifier(p.get("cameraId"));severity=p.get("severity","medium")
    if severity not in ("low","medium","high","critical"):raise ValueError("Invalid severity")
    typ=string(p.get("type"),"candidate type")
    if p.get("source","atms") not in ("atms","experimental_vision","manual","simulation"):raise ValueError("Invalid source")
    with LOCK,db() as c:
        cam=get(c,"cameras",cid)
        if not cam:raise ValueError("Unknown camera")
        at=number(p.get("at",now()),"timestamp",0,now()+60000)
        lat=number(p.get("lat",cam["lat"]),"latitude",-90,90); lon=number(p.get("lon",cam["lon"]),"longitude",-180,180)
        brand=p.get("vehicleBrand",""); brand=string(brand,"vehicle brand",60) if brand else ""
        if cam["source"]=="simulation" and p.get("source")!="simulation":raise ValueError("Synthetic camera requires simulation source")
        e={"lat":lat,"lon":lon,"vehicleBrand":brand,"locationSource":"operator supplied" if "lat" in p or "lon" in p else "camera reference; not exact incident location","id":"INC-"+uuid.uuid4().hex[:12].upper(),"cameraId":cid,"region":cam["region"],"corridor":cam["corridor"],"location":cam["label"],"type":typ,"severity":severity,"source":p.get("source","atms"),"created":at,"status":"pending","steps":[],"timeline":[{"at":at,"text":"Candidate event recorded; verification required","actor":"Authorized integration"}]}
        c.execute("INSERT INTO incidents VALUES(?,?)",(e["id"],json.dumps(e)));log(c,"Candidate created "+e["id"],"Integration")
    return e
def action(uid,a):
    with LOCK,db() as c:
        e=get(c,"incidents",uid)
        if not e:raise KeyError("Case not found")
        if a=="confirm" and e["status"]=="pending":e["status"]="confirmed";e["steps"]=["Operator verification"];message="Incident confirmed by operator"
        elif a=="dismiss" and e["status"]=="pending":e["status"]="dismissed";message="Candidate dismissed"
        elif a=="close" and e["status"]=="confirmed":e["status"]="closed";message="Case closed"
        elif a in ALLOWED_ACTIONS and e["status"]=="confirmed" and a not in e["steps"]:
            e["steps"].append(a);message=a+" · internal draft only"
        else:raise ValueError("Action not permitted in current state")
        e["timeline"].append({"at":now(),"text":message,"actor":"Authorized operator"})
        c.execute("UPDATE incidents SET data=? WHERE id=?",(json.dumps(e),uid));log(c,uid+" · "+message)
    return e
def register_provider(p):
    provider=network.provider_record(p);secret=network.make_token()
    with LOCK,db() as c:
        c.execute("INSERT INTO providers VALUES(?,?,?)",(provider["id"],json.dumps(provider),network.token_hash(secret)));log(c,"Registered response provider "+provider["name"])
    return {"provider":provider,"providerToken":secret}
def provider_auth(token):
    with db() as c:
        for r in c.execute("SELECT data, token_hash FROM providers"):
            if network.valid_token(token,r["token_hash"]):return json.loads(r["data"])
    return None
def heartbeat(pr,p):
    status=p.get("availability")
    if status not in network.STATUSES:raise ValueError("Invalid availability")
    with LOCK,db() as c:
        current=get(c,"providers",pr["id"])
        current["availability"]=status;current["updatedAt"]=now()
        c.execute("UPDATE providers SET data=? WHERE id=?",(json.dumps(current),pr["id"]));log(c,"Provider availability updated: "+pr["name"],"Provider")
    return current
def create_job(p):
    with LOCK,db() as c:
        e=get(c,"incidents",identifier(p.get("incidentId")));pr=get(c,"providers",identifier(p.get("providerId")))
        if not e or not pr:raise ValueError("Unknown incident or provider")
        for job in load(c,"jobs",100000):
            if job["incidentId"]==e["id"] and job["providerId"]==pr["id"] and job["status"] not in ("completed","declined","cancelled"):raise ValueError("An active request already exists")
        j=network.assignment(e,pr);c.execute("INSERT INTO jobs VALUES(?,?)",(j["id"],json.dumps(j)));log(c,j["id"]+" · Internal request to "+pr["name"])
        e["timeline"].append({"at":now(),"text":"Internal response request created for "+pr["name"],"actor":"Operator"});c.execute("UPDATE incidents SET data=? WHERE id=?",(json.dumps(e),e["id"]))
    return j
def job_update(uid,p,provider=None):
    with LOCK,db() as c:
        j=get(c,"jobs",uid)
        if not j or (provider and j["providerId"]!=provider["id"]):raise KeyError("Job not found")
        j=network.advance(j,p.get("status"),"Provider: "+provider["name"] if provider else "Operator",position=p.get("position") if provider else None)
        c.execute("UPDATE jobs SET data=? WHERE id=?",(json.dumps(j),uid));log(c,uid+" · "+j["status"],"Provider" if provider else "Operator")
        e=get(c,"incidents",j["incidentId"])
        if e:e["timeline"].append({"at":now(),"text":j["providerName"]+" · "+j["status"].replace("_"," "),"actor":"Provider" if provider else "Operator"});c.execute("UPDATE incidents SET data=? WHERE id=?",(json.dumps(e),e["id"]))
    return j
def provider_jobs(pr):
    with db() as c:
        return [j for j in load(c,"jobs",100000) if j["providerId"]==pr["id"]]
def snapshot():
    with db() as c:
        cameras=load(c,"cameras",500)
        for camera in cameras:camera["online"]=now()-camera.get("lastSeen",0)<30000
        return {"cameras":cameras,"readings":load(c,"readings",1500),"events":load(c,"incidents",500),"audit":load(c,"audit",500),"providers":load(c,"providers",1000),"jobs":load(c,"jobs",1000)}
class Handler(BaseHTTPRequestHandler):
    server_version="ARIA/1.0"
    def send(self,status,body,kind="application/json"):
        if kind=="application/json":body=json.dumps(body).encode()
        self.send_response(status);self.send_header("Content-Type",kind);self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
        # Only local console origins, not arbitrary hosted sites.
        origin=self.headers.get("Origin","")
        allowed={x.strip() for x in os.getenv("ARIA_ALLOWED_ORIGINS","http://127.0.0.1:8000,http://localhost:8000,http://127.0.0.1:5173,http://localhost:5173").split(",")}
        if origin and origin in allowed:self.send_header("Access-Control-Allow-Origin",origin);self.send_header("Vary","Origin");self.send_header("Access-Control-Allow-Headers","Authorization, Content-Type");self.send_header("Access-Control-Allow-Methods","GET, POST, OPTIONS")
        self.end_headers();self.wfile.write(body)
    def auth(self):
        supplied=self.headers.get("Authorization","")
        if not TOKEN or not hmac.compare_digest(supplied.encode(),("Bearer "+TOKEN).encode()):self.send(401,{"detail":"Unauthorized"});return False
        return True
    def provider(self):
        supplied=self.headers.get("Authorization","")
        pr=provider_auth(supplied[7:]) if supplied.startswith("Bearer ") else None
        if not pr:self.send(401,{"detail":"Unauthorized provider"});return None
        return pr
    def do_OPTIONS(self):self.send(204,b"","text/plain")
    def do_GET(self):
        p=urlsplit(self.path).path
        if p=="/api/health":self.send(200,{"ok":True,"service":"aria-local","externalActions":False});return
        if p.startswith("/api/provider/"):
            pr=self.provider()
            if not pr:return
            if p=="/api/provider/jobs":self.send(200,{"jobs":provider_jobs(pr)});return
            self.send(404,{"detail":"Not found"});return
        if p.startswith("/api/"):
            if not self.auth():return
            if p=="/api/snapshot":self.send(200,snapshot());return
            if p.startswith("/api/frame/"):
                try:cid=identifier(unquote(p.rsplit("/",1)[1]));f=FRAMES/(cid+".jpg")
                except ValueError:self.send(400,{"detail":"Invalid camera ID"});return
                if f.is_file():self.send(200,f.read_bytes(),"image/jpeg")
                else:self.send(404,{"detail":"Frame unavailable"})
                return
            self.send(404,{"detail":"Not found"});return
        f=(PUBLIC/unquote(p.lstrip("/") or "index.html")).resolve()
        if PUBLIC.resolve() not in f.parents or not f.is_file():self.send(404,{"detail":"Not found"});return
        self.send(200,f.read_bytes(),("text/javascript" if f.suffix==".mjs" else guess_type(f.name)[0] or "application/octet-stream"))
    def do_POST(self):
        path=urlsplit(self.path).path
        provider=None
        if path.startswith("/api/provider/"):
            provider=self.provider()
            if not provider:return
        elif not self.auth():return
        try:
            n=int(self.headers.get("Content-Length","0"))
            if n<1 or n>65536:raise ValueError("Invalid body size")
            p=json.loads(self.rfile.read(n))
            if not isinstance(p,dict):raise ValueError("Expected object")
            path=urlsplit(self.path).path
            if path=="/api/provider/heartbeat":self.send(200,heartbeat(provider,p))
            elif re.fullmatch(r"/api/provider/jobs/[^/]+/status",path):self.send(200,job_update(identifier(path.split("/")[4]),p,provider))
            elif path.startswith("/api/provider/"):self.send(404,{"detail":"Not found"})
            elif path=="/api/providers":self.send(201,register_provider(p))
            elif path=="/api/jobs":self.send(201,create_job(p))
            elif re.fullmatch(r"/api/jobs/[^/]+/cancel",path):self.send(200,job_update(identifier(path.split("/")[3]),{"status":"cancelled"}))
            elif path=="/api/cameras":self.send(201,register_camera(p))
            elif path=="/api/camera-heartbeat":self.send(200,camera_heartbeat(p))
            elif path=="/api/observations":self.send(201,observation(p))
            elif path=="/api/incidents":self.send(201,create_incident(p))
            elif re.fullmatch(r"/api/incidents/[^/]+/action",path):self.send(200,action(identifier(path.split("/")[3]),p.get("action")))
            else:self.send(404,{"detail":"Not found"})
        except KeyError as e:self.send(404,{"detail":str(e)})
        except (ValueError,TypeError,json.JSONDecodeError) as e:self.send(400,{"detail":str(e)})
        except Exception:self.send(500,{"detail":"Engine operation failed"})
def main():
    if len(TOKEN)<20:raise SystemExit("Set ARIA_TOKEN to a random token of at least 20 characters.")
    init();FRAMES.mkdir(parents=True,exist_ok=True);port=int(os.getenv("ARIA_PORT","8000"))
    print(f"ARIA local engine: http://127.0.0.1:{port}",flush=True)
    ThreadingHTTPServer(("127.0.0.1",port),Handler).serve_forever()
if __name__=="__main__":main()
