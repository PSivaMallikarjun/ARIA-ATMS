"""Experimental calibrated speed estimator with OpenCV DNN SSD detection.
Requires operator-supplied compatible SSD model and labels, calibrated road-plane
homography and an authorized source. Does not detect collisions or issue tickets.
No plate OCR, identity or external dispatch. Vehicle track IDs are transient.
"""
import argparse,json,time,math,os,pathlib,urllib.request
from collections import deque
def estimate_kmh(a,b,dt):
    if dt<=0:raise ValueError("Timestamp must increase")
    return math.dist(a,b)/dt*3.6
def post(base,token,path,p):
    r=urllib.request.Request(base+path,data=json.dumps(p).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+token},method="POST")
    with urllib.request.urlopen(r,timeout=5) as res:return json.load(res)
def main():
    p=argparse.ArgumentParser();p.add_argument("--config",required=True);p.add_argument("--engine",default="http://127.0.0.1:8000");args=p.parse_args()
    import cv2,numpy as np
    cfg=json.loads(pathlib.Path(args.config).read_text());token=os.environ.get("ARIA_TOKEN","")
    if not token or cfg.get("authorized") is not True:raise SystemExit("Authorized camera and ARIA_TOKEN required")
    if cfg.get("calibrated") is not True:raise SystemExit("Verified road-plane calibration required")
    frame_points=np.array(cfg["image_points"],dtype=np.float32);world_points=np.array(cfg["road_points_m"],dtype=np.float32)
    if frame_points.shape!=(4,2) or world_points.shape!=(4,2):raise ValueError("Exactly four image and surveyed road points required")
    H=cv2.getPerspectiveTransform(frame_points,world_points)
    if not np.all(np.isfinite(H)) or abs(np.linalg.det(H))<1e-10:raise ValueError("Invalid calibration")
    camera=post(args.engine,token,"/api/cameras",cfg);model=cv2.dnn.readNet(cfg["model"],cfg.get("model_config",""))
    cap=cv2.VideoCapture(cfg["source"])
    if not cap.isOpened():raise SystemExit("Unable to open authorized video source")
    vehicle_classes=set(cfg["vehicle_class_ids"]);tracks={};next_id=0;last_sent={};fps=cap.get(cv2.CAP_PROP_FPS);frame_index=0
    min_dist=float(cfg.get("max_tracking_distance_px",75));frames=pathlib.Path(os.getenv("ARIA_FRAMES",str(pathlib.Path(__file__).resolve().parents[1]/"frames")));frames.mkdir(parents=True,exist_ok=True)
    last_heartbeat=0
    save_frame=cfg.get("allow_local_preview",False) is True
    try:
      while True:
        ok,frame=cap.read()
        if not ok:break
        if time.monotonic()-last_heartbeat>5:
            try:post(args.engine,token,"/api/camera-heartbeat",{"cameraId":camera["id"]});last_heartbeat=time.monotonic()
            except Exception as ex:print("Camera heartbeat failed:",type(ex).__name__)
        frame_index+=1;ts=(frame_index/fps if cfg.get("recorded_file") and fps>0 else time.monotonic())
        height,width=frame.shape[:2]
        if [width,height]!=cfg["calibration_resolution"]:raise ValueError("Video resolution differs from calibrated resolution")
        model.setInput(cv2.dnn.blobFromImage(frame,float(cfg.get("scale",0.007843)),tuple(cfg.get("input_size",[300,300])),tuple(cfg.get("mean",[127.5,127.5,127.5])),swapRB=bool(cfg.get("swap_rb",False))))
        det=model.forward()
        if det.ndim!=4 or det.shape[-1]!=7:raise ValueError("Expected SSD detection output [1,1,N,7]")
        seen=set()
        for d in det.reshape(-1,7):
            cls,confidence=int(d[1]),float(d[2])
            if cls not in vehicle_classes or confidence<float(cfg.get("confidence_threshold",.65)):continue
            x1,y1,x2,y2=map(int,[d[3]*width,d[4]*height,d[5]*width,d[6]*height])
            if x1<0 or y1<0 or x2>width or y2>height or x1>=x2 or y1>=y2:continue
            center=((x1+x2)/2,y2)
            # Reject out-of-calibration area; do not extrapolate.
            if cv2.pointPolygonTest(frame_points,center,False)<0:continue
            pt=tuple(map(float,cv2.perspectiveTransform(np.array([[center]],dtype=np.float32),H)[0,0]))
            viable=[(math.dist(center,tr["pixel"]),tid) for tid,tr in tracks.items() if tid not in seen and ts-tr["last"]<.7]
            dis,tid=min(viable,default=(math.inf,-1))
            if dis>min_dist:tid=next_id;next_id+=1;tracks[tid]={"points":deque(maxlen=90),"pixel":center,"last":ts}
            tr=tracks[tid];seen.add(tid);tr["pixel"]=center;tr["last"]=ts;tr["points"].append((ts,pt))
            while tr["points"] and ts-tr["points"][0][0]>2.0:tr["points"].popleft()
            t0,p0=tr["points"][0];dt=ts-t0
            if dt>=.7 and ts-last_sent.get(tid,-100)>2:
                speed=estimate_kmh(p0,pt,dt)
                if 0<=speed<=350:
                    try:post(args.engine,token,"/api/observations",{"cameraId":camera["id"],"kmh":round(speed,1),"calibrated":True,"source":"experimental_vision"});last_sent[tid]=ts
                    except Exception as ex:print("Observation send failed:",type(ex).__name__)
            if save_frame:
                cv2.rectangle(frame,(x1,y1),(x2,y2),(0,210,165),1);cv2.putText(frame,"Vehicle candidate",(x1,max(y1-4,12)),cv2.FONT_HERSHEY_SIMPLEX,.4,(0,210,165),1)
        for tid in list(tracks):
            if ts-tracks[tid]["last"]>2:tracks.pop(tid);last_sent.pop(tid,None)
        if save_frame and frame_index%5==0:
            ok,data=cv2.imencode(".jpg",frame,[cv2.IMWRITE_JPEG_QUALITY,65])
            if ok:
                temp=frames/(camera["id"]+".tmp");temp.write_bytes(data.tobytes());temp.replace(frames/(camera["id"]+".jpg"))
    finally:cap.release()
if __name__=="__main__":main()
