"""Rank overlays and timed masks shared by the editor and the video renderer."""
import re

POSITIONS = {"upper": .32, "middle": .50, "lower": .70}
STRENGTH = {"light": 8, "medium": 16, "strong": 25}
DEFAULT = {"x": .06, "y": .50, "width": .40, "size": 48, "gap": .056}


def number(value, minimum, maximum):
    if type(value) not in (int,float) or not minimum <= value <= maximum:
        raise ValueError("자막 위치 또는 블러 범위를 확인하세요.")
    return round(value,6)


def options(value):
    if not isinstance(value,dict):
        raise ValueError("순위 자막 설정을 확인하세요.")
    position=value.get("position","middle")
    mode=value.get("blur","auto")
    if position not in POSITIONS or mode not in ("auto","off"):
        raise ValueError("순위 위치와 원본 자막 처리를 확인하세요.")
    return {"position":position,"blur":mode}


def tracks(timeline):
    return timeline["tracks"][0]["clips"],timeline["tracks"][1]["clips"]


def initialize(timeline, preset=None):
    preset=preset or options({})
    clips,texts=tracks(timeline)
    if len(clips)!=4 or len(texts)!=4:
        raise ValueError("순위 편집에는 네 개의 컷이 필요합니다.")
    edit=timeline["presets"]["edit"]
    if "rankLayout" not in edit:
        edit["rankLayout"]={**DEFAULT,"y":POSITIONS[preset["position"]]}
        for index,(clip,text) in enumerate(zip(clips,texts)):
            text["rank"]=4-index
            text["box"]={"x":DEFAULT["x"],"y":edit["rankLayout"]["y"],"w":DEFAULT["width"],"h":.23}
            clip["textBlur"]={"mode":preset["blur"],"strength":"medium","excluded":[],"status":"pending" if preset["blur"]=="auto" else "off"}
    return timeline


def position(value):
    if not isinstance(value,dict):
        raise ValueError("순위 자막 위치를 확인하세요.")
    return {"x":number(value.get("x"),.035,.55),"y":number(value.get("y"),.24,.78)}


def placement(timeline,text):
    layout=timeline["presets"]["edit"]["rankLayout"]
    return {**layout,**(text.get("rankPosition") or {})}


def clean_box(value,clip,origin):
    if not isinstance(value,dict) or not isinstance(value.get("id"),str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",value["id"]):
        raise ValueError("블러 박스를 확인하세요.")
    box={k:number(value.get(k),.01 if k in ("w","h") else 0,1) for k in ("x","y","w","h")}
    if box["x"]+box["w"]>1.000001 or box["y"]+box["h"]>1.000001:
        raise ValueError("블러 박스를 원본 화면 안에 놓으세요.")
    first,last=clip["source"]["in"],clip["source"]["out"]
    start=number(value.get("start"),first-1e-6,last)
    end=number(value.get("end"),first,last+1e-6)
    if end-start<.03:
        raise ValueError("블러 구간은 한 프레임 이상이어야 합니다.")
    return {"id":value["id"],"kind":"subtitleBlur","origin":origin,**box,"start":max(first,start),"end":min(last,end)}


def apply(timeline,data):
    clips,texts=tracks(timeline)
    clip,text=next(((v,t) for v,t in zip(clips,texts) if v["id"]==data.get("clipId")),(None,None))
    if clip is None:
        raise ValueError("현재 편에 있는 순위 컷을 선택하세요.")
    if "position" in data:
        scope=data.get("scope")
        supplied=data["position"]
        if scope=="all":
            timeline["presets"]["edit"]["rankLayout"].update(position(supplied if supplied is not None else DEFAULT))
            for other in texts:
                other.pop("rankPosition",None)
        elif scope=="clip":
            if supplied is None:
                text.pop("rankPosition",None)
            else:
                text["rankPosition"]=position(supplied)
        else:
            raise ValueError("자막을 적용할 범위를 선택하세요.")
    if "blur" in data:
        blur=data["blur"]
        if not isinstance(blur,dict) or blur.get("mode") not in ("auto","manual","off") or blur.get("strength") not in STRENGTH:
            raise ValueError("블러 방식과 강도를 확인하세요.")
        masks=blur.get("manual",[])
        excluded=blur.get("excluded",[])
        automatic=[x for x in clip["filters"] if x.get("kind")=="subtitleBlur" and x.get("origin")=="auto"]
        if not isinstance(masks,list) or len(masks)>12 or not isinstance(excluded,list) or len(excluded)>64 or not all(isinstance(x,str) for x in excluded):
            raise ValueError("블러 박스 수를 확인하세요.")
        manual=[clean_box(m,clip,"manual") for m in masks]
        if len({m["id"] for m in manual})!=len(manual):
            raise ValueError("중복 블러 박스가 있습니다.")
        clip["filters"]=[x for x in clip["filters"] if x.get("kind")!="subtitleBlur"]+automatic+manual
        valid={x["id"] for x in automatic}
        clip["textBlur"].update(mode=blur["mode"],strength=blur["strength"],excluded=[x for x in excluded if x in valid])
    for row in texts:
        loc=placement(timeline,row)
        row["box"].update(x=loc["x"],y=loc["y"],w=loc["width"])
    return clip


def masks(clip):
    mode=clip.get("textBlur",{}).get("mode","off")
    excluded=clip.get("textBlur",{}).get("excluded",[])
    return [m for m in clip["filters"] if m.get("kind")=="subtitleBlur"
            and (m["origin"]=="manual" or (mode=="auto" and m["id"] not in excluded))] if mode!="off" else []


def video_graph(clip,source,destination,prefix,offset=0):
    """Apply masks to the rotated display image before fitting it into the canvas."""
    active=[m for m in masks(clip) if offset==0 or m["start"]<=clip["source"]["in"]+offset<m["end"]]
    normalize="scale=w='max(2,min(8192,trunc(iw*if(gt(sar,0),sar,1)/2)*2))':h=ih,setsar=1"
    size="scale=1080:1920:force_original_aspect_ratio="
    framing=(size+"decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=0x101620" if clip.get("fit")=="contain"
             else size+"increase,crop=1080:1920")
    current=f"{prefix}base"
    rank_clip="textBlur" in clip
    chain=[f"[{source}]{normalize+',' if rank_clip else ''}setpts=PTS-STARTPTS[{current}]"]
    sigma=STRENGTH[clip.get("textBlur",{}).get("strength","medium")]
    for index,mask in enumerate(active):
        label=f"{prefix}m{index}"
        x,y,w,h=(mask[k] for k in ("x","y","w","h"))
        start=max(0,mask["start"]-clip["source"]["in"]-offset)
        end=mask["end"]-clip["source"]["in"]-offset
        chain.extend((
            f"[{current}]split[{label}b][{label}p]",
            f"[{label}p]crop=w='max(2,trunc(iw*{w}/2)*2)':h='max(2,trunc(ih*{h}/2)*2)':"
            f"x='trunc(iw*{x}/2)*2':y='trunc(ih*{y}/2)*2',gblur=sigma={sigma}[{label}g]",
            f"[{label}b][{label}g]overlay=x='trunc(main_w*{x}/2)*2':y='trunc(main_h*{y}/2)*2':"
            f"enable='gte(t,{start:.6f})*lt(t,{end:.6f})'[{label}o]",
        ))
        current=f"{label}o"
    duration=clip["duration"]
    tail="setsar=1" if offset else f"setsar=1,fps=30,trim=duration={duration},setpts=PTS-STARTPTS"
    chain.append(f"[{current}]{framing},{tail}[{destination}]")
    return chain


def ass_events(timeline,texts,ass_time,escape):
    result=[]
    colors=("&H67DCFF&","&HF1C987&","&H9E9BFF&","&H9ADD91&")
    for text in texts:
        style=placement(timeline,text)
        x=round(style["x"]*1080)
        rank=text["rank"]
        body=re.sub(r"^\s*[1-4]위\s*[·.:–-]?\s*","",text["text"]).strip()
        limit=max(7,int(style["width"]*1080/style["size"]))
        lines=[body[:limit]]
        if len(body)>limit:
            lines.append(body[limit:limit*2]+("…" if len(body)>limit*2 else ""))
        for row,color in enumerate(colors,1):
            y=round((style["y"]+(row-2.5)*style["gap"])*1920)
            tags=f"{{\\an4\\pos({x},{y})\\fs{style['size']}\\1c{color}\\bord4\\shad1}}"
            label=f"{row}."
            if row==rank and body:
                label+="{\\1c&HFFFFFF&} "+r"\N".join(escape(line) for line in lines)
            result.append(f"Dialogue: 0,{ass_time(text['start'])},{ass_time(text['start']+text['duration'])},Rank,,0,0,0,,{tags}{label}\n")
    return "".join(result)
