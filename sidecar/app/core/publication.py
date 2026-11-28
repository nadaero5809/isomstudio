"""Copy fields and cover artwork for rendered shorts."""
import os
from pathlib import Path

LANGUAGES=("ko","en","ja","zh")


def fields(data):
    if not isinstance(data,dict):raise ValueError("게시 문구 형식을 확인하세요.")
    language=data.get("language","ko")
    if language not in LANGUAGES:raise ValueError("게시 문구 언어를 선택하세요.")
    result={"language":language}
    for field,limit in (("line1",45),("line2",45),("title",120),("description",5000)):
        value=data.get(field,"")
        if not isinstance(value,str):raise ValueError("게시 문구는 텍스트로 입력하세요.")
        result[field]=value.strip()[:limit]
    return result


def cover(project,render,seo,revision):
    from PIL import Image,ImageDraw,ImageFont
    if not render or not render.get("thumbnail") or not seo or not seo.get("coverText"):return None
    relative=f"renders/cover-{revision[:16]}.jpg"
    target=project/relative
    if target.is_file():return relative
    original=project/render["thumbnail"]
    with Image.open(original) as opened:
        image=opened.convert("RGB")
    draw=ImageDraw.Draw(image)
    width,height=image.size
    draw.rounded_rectangle((int(width*.07),int(height*.12),int(width*.93),int(height*.32)),
                           radius=18,fill=(18,23,32))
    font_path=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts/malgunbd.ttf"
    for index,line in enumerate(seo["coverText"]):
        if not line:continue
        size=46
        while True:
            try:font=ImageFont.truetype(str(font_path),size)
            except OSError:font=ImageFont.load_default(size=size)
            if draw.textlength(line,font=font)<width*.80 or size<=13:break
            size-=2
        draw.text((width/2,height*(.18+index*.075)),line,font=font,anchor="mm",
                  fill=(255,255,255) if index==0 else (255,177,80))
    temporary=target.with_suffix(".tmp")
    try:
        image.save(temporary,format="JPEG",quality=92)
        os.replace(temporary,target)
    finally:temporary.unlink(missing_ok=True)
    return relative
