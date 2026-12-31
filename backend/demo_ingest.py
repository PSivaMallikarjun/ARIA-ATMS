"""Send clearly synthetic partner events into the local engine for development."""
import os,urllib.request,json,time,random
token=os.environ["ARIA_TOKEN"];base=os.getenv("ARIA_ENGINE","http://127.0.0.1:8000")
def post(path,p):
    req=urllib.request.Request(base+path,data=json.dumps(p).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+token},method="POST")
    with urllib.request.urlopen(req,timeout=5) as r:return json.load(r)
cam=post("/api/cameras",{"id":"LAB-001","region":"in-ts","corridor":"Local simulation lab","label":"Synthetic source (not public road)","lat":17.38,"lon":78.49,"limit":100,"authorized":True,"simulation":True})
for n in range(8):post("/api/observations",{"cameraId":cam["id"],"kmh":random.randint(55,120),"calibrated":True,"source":"simulation"})
e=post("/api/incidents",{"cameraId":cam["id"],"type":"Synthetic collision exercise","severity":"high","source":"simulation"})
print("Local synthetic exercise created:",e["id"])
