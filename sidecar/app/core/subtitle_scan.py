"""Local text-region detection. Runs OpenCV in an isolated worker process."""
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

MODEL_NAME = "text_detection_ppocrv3.onnx"
MODEL_SHA = "03f550c6b406fda8bf54bd8327815f6c7e2edd98cea02348c93d879254366587"
VERSION = "ppocrv3-caption-regions-3"
WINDOW = 2
CREATE_HIDDEN = getattr(subprocess,"CREATE_NO_WINDOW",0)


def resources(root):
    python_path = os.environ.get("ISOM_OCR_PYTHON")
    model_path = os.environ.get("ISOM_OCR_MODEL")
    bases = [root,root.parent,root.parent.parent]
    model_candidates = ([Path(model_path)] if model_path else [
        root/"sidecar/vendor/ocr"/MODEL_NAME,
        *(d/"ShoppingShorts-benchmark/app/core/models"/MODEL_NAME for d in bases),
    ])
    model=next((p for p in model_candidates if p.is_file()),None)
    if python_path:
        python=Path(python_path)
    elif importlib.util.find_spec("cv2") and importlib.util.find_spec("numpy"):
        python=Path(sys.executable)
    else:
        python=next((d/"ShoppingShorts-benchmark/python/python.exe" for d in bases
                     if (d/"ShoppingShorts-benchmark/python/python.exe").is_file()),None)
    return python,model


def scan(root,ffmpeg,folder,clip):
    python,model=resources(root)
    if not python or not python.is_file() or not model:
        return {"status":"unavailable","boxes":[]}
    source=clip["source"]
    media=folder/source["path"]
    try:
        stat=media.stat()
        with media.open("rb") as source_file:
            source_hash=hashlib.file_digest(source_file,"sha256").hexdigest()
        fingerprint=json.dumps([VERSION,source_hash,stat.st_size,source["in"],source["out"]])
        cache=folder/"caption-scan"/(hashlib.sha256(fingerprint.encode()).hexdigest()+".json")
        if cache.is_file():
            return json.loads(cache.read_text(encoding="utf-8"))
        request=json.dumps([ffmpeg,str(model),str(media),source["in"],source["out"]],ensure_ascii=False)
        result=subprocess.run([str(python),"-I","-X","utf8",str(Path(__file__).resolve())],input=request,encoding="utf-8",
                              capture_output=True,timeout=50,creationflags=CREATE_HIDDEN)
        if result.returncode:
            return {"status":"unavailable" if result.returncode==2 else "failed","boxes":[]}
        payload={"status":"done","boxes":json.loads(result.stdout)}
        cache.parent.mkdir(exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=cache.parent,delete=False) as output:
            pending=Path(output.name)
            json.dump(payload,output)
        try:pending.replace(cache)
        finally:pending.unlink(missing_ok=True)
        return payload
    except (OSError,ValueError,subprocess.SubprocessError):
        return {"status":"failed","boxes":[]}


def similar(a,b):
    x,y,w,h=a
    X,Y,W,H=b
    overlap=max(0,min(x+w,X+W)-max(x,X))
    return abs(y+h/2-Y-H/2)<max(h,H)*.7 and overlap>.60*min(w,W)


def merge(a,b):
    x=min(a[0],b[0])
    y=min(a[1],b[1])
    return (x,y,max(a[0]+a[2],b[0]+b[2])-x,max(a[1]+a[3],b[1]+b[3])-y)


def regions(ffmpeg,model_path,media,first,last,cv2,np):
    model=Path(model_path).read_bytes()
    if hashlib.sha256(model).hexdigest()!=MODEL_SHA:
        raise ValueError("Invalid subtitle detection model")
    detector=cv2.dnn_TextDetectionModel_DB(cv2.dnn.readNetFromONNX(np.frombuffer(model,np.uint8)))
    detector.setBinaryThreshold(.3)
    detector.setPolygonThreshold(.5)
    detector.setUnclipRatio(1.6)
    detector.setMaxCandidates(200)

    observations={}
    def detect(at):
        at=round(at,4)
        if at in observations:
            return observations[at]
        raw=subprocess.run([ffmpeg,"-v","error","-ss",str(at),"-i",media,"-frames:v","1",
                            "-vf","scale=w='max(2,min(8192,trunc(iw*if(gt(sar,0),sar,1)/2)*2))':h=ih,setsar=1,scale=448:768:force_original_aspect_ratio=decrease",
                            "-threads:v","1","-c:v","png","-f","image2pipe","-"], capture_output=True,timeout=8,
                           creationflags=CREATE_HIDDEN).stdout
        if not raw:
            return []
        frame=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
        if frame is None:
            return []
        height,width=frame.shape[:2]
        detector.setInputParams(scale=1/255,size=(max(32,math.ceil(width/32)*32),max(32,math.ceil(height/32)*32)),
                                mean=(123.675,116.28,103.53),swapRB=True)
        points,_=detector.detect(frame)
        found=[]
        for poly in points:
            xx,yy,ww,hh=cv2.boundingRect(poly)
            if ww>=width*.075 and ww>=1.65*hh and .013<=hh/height<=.115:
                found.append((xx/width,yy/height,ww/width,hh/height))
        observations[at]=found
        return found

    stable=[]
    review=[]
    at=first
    while last-at >= .03 and len(stable)<40:
        end=min(last,at+WINDOW)
        samples=[detect(at+(end-at)*p) for p in (.14,.5,.86)]
        window=[]
        for index,left in enumerate(samples[:2]):
            for a in left:
                for b in (box for sample in samples[index+1:] for box in sample):
                    if not similar(a,b):
                        continue
                    box=merge(a,b)
                    if not any(similar(box,c) for c in window):
                        window.append(box)
                    break
        for box in sorted(window,key=lambda r:r[2],reverse=True)[:4]:
            previous=next((entry for entry in reversed(stable) if entry[2]==at and similar(entry[0],box)),None)
            if previous:
                previous[0]=merge(previous[0],box)
                previous[2]=end
            else:
                stable.append([box,at,end])
        for sample_index,boxes in enumerate(samples):
            if len(review)>=8:
                break
            moment=at+(end-at)*(.14,.5,.86)[sample_index]
            for box in sorted(boxes,key=lambda r:r[2],reverse=True):
                if not any(similar(box,row) for row in window) and not any(
                        begin<=moment<=stop and similar(box,row) for row,begin,stop in review):
                    review.append((box,max(at,moment-.3),min(end,moment+.3)))
                    break
        at=end
    result=[]
    for index,(box,start,end) in enumerate(stable):
        x,y,w,h=box
        # Refine the first few uncertain edges without scanning the entire source.
        if index<5:
            step=min(.35,(end-start)/5)
            for _ in range(2):
                if any(similar(box,row) for row in detect(start+.025)):
                    break
                start+=step
            for _ in range(2):
                if end-start<=step or any(similar(box,row) for row in detect(end-.025)):
                    break
                end-=step
        left=max(0,x-.010)
        top=max(0,y-.009)
        needs_review=w*h>.05 and .35<y+h/2<.65
        result.append({"id":f"auto-{index}","x":left,"y":top,"w":min(1,x+w+.010)-left,
                       "h":min(1,y+h+.009)-top,"start":start,"end":end,
                       **({"review":"화면 중앙의 넓은 글자 영역"} if needs_review else {})})
    for index,((x,y,w,h),start,end) in enumerate(review):
        result.append({"id":f"review-{index}","x":x,"y":y,"w":min(1-x,w),"h":min(1-y,h),
                       "start":start,"end":end,"review":"짧거나 위치가 바뀌는 글자 영역"})
    return result[:24]


if __name__=="__main__":
    try:
        import cv2
        import numpy as np
    except ImportError:
        sys.exit(2)
    cv2.setNumThreads(2)
    print(json.dumps(regions(*json.loads(sys.stdin.read()),cv2,np)))
