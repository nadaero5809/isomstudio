"""Seller video collection and authorized download job coordinator."""
import json, hashlib, threading, time, shutil, os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from .seller_pages import product_url,media_url,parse_product,PublicTransport,PAGE_HOSTS,MEDIA_LIMIT
from .providers import ProviderError

class SellerCollector:
    def __init__(self,db,project,uid,now,digest,add_item,items,jobrow,job_update,project_dir,store_media,probe_video,bus,transport=None):
        self.db=db;self.project=project;self.uid=uid;self.now=now;self.digest=digest
        self.add_item=add_item;self.items=items;self.jobrow=jobrow;self.job_update=job_update
        self.project_dir=project_dir;self.store_media=store_media;self.probe_video=probe_video;self.bus=bus
        self.transport=transport or PublicTransport()
        self.pool=ThreadPoolExecutor(max_workers=1);self.lock=threading.RLock()
    def _new_job(self,pid,kind,payload,force=False,cache=False):
        h=self.digest(payload)
        with self.lock,self.db() as c:
            row=c.execute("SELECT * FROM jobs WHERE project_id=? AND kind=? AND payload_hash=? ORDER BY created_at DESC LIMIT 1",(pid,kind,h)).fetchone()
            if row and (row["status"] in ("queued","running") or (cache and not force and row["status"]=="done" and row["created_at"][:10]==self.now()[:10])):
                return dict(row),False
            jid=self.uid("job")
            c.execute("INSERT INTO jobs(id,project_id,kind,status,progress,payload_hash,error,created_at,updated_at,output,payload_json) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(jid,pid,kind,"queued",0,h,None,self.now(),self.now(),None,json.dumps(payload,ensure_ascii=False)))
        self.bus.emit("job",{"id":jid,"kind":kind,"status":"queued","progress":0})
        return self.jobrow(jid),True
    def status(self,pid):
        self.project(pid)
        with self.db() as c:
            rows=c.execute("SELECT * FROM jobs WHERE project_id=? AND kind LIKE 'collect.seller.%' ORDER BY created_at DESC LIMIT 60",(pid,)).fetchall()
        return [self.present(dict(r)) for r in rows]

    def check_outcomes(self, pid, direct_ids, scan_ids):
        """Count only video candidates linked to the recorded search selection."""
        videos = set(direct_ids)
        scans = dict.fromkeys(("complete", "noVideo", "pending", "blocked", "failed"), 0)
        downloads = dict.fromkeys(("complete", "pending", "blocked", "failed", "notStarted"), 0)
        with self.db() as c:
            if scan_ids:
                placeholders = ",".join("?" for _ in scan_ids)
                rows = c.execute(
                    f"""SELECT status, output FROM jobs
                    WHERE project_id=? AND kind='collect.seller.scan' AND id IN ({placeholders})""",
                    (pid, *scan_ids),
                )
                for row in rows:
                    if row["status"] == "done":
                        result = json.loads(row["output"] or "{}")
                        item_ids = result.get("itemIds", [])
                        videos.update(item_ids)
                        scans["complete" if item_ids else "noVideo"] += 1
                    else:
                        scans[self._check_status(row["status"])] += 1
            if videos:
                placeholders = ",".join("?" for _ in videos)
                rows = c.execute(
                    f"""SELECT json_extract(payload_json, '$.itemId') AS item_id, status
                    FROM jobs WHERE project_id=? AND kind='collect.seller.download'
                    AND json_extract(payload_json, '$.itemId') IN ({placeholders})
                    ORDER BY created_at DESC, rowid DESC""",
                    (pid, *videos),
                )
                latest = {}
                for row in rows:
                    latest.setdefault(row["item_id"], row["status"])
                for item_id in videos:
                    status = latest.get(item_id)
                    bucket = "complete" if status == "done" else self._check_status(status) if status else "notStarted"
                    downloads[bucket] += 1
        return {"videoCandidates": len(videos), "scans": scans, "downloads": downloads}

    @staticmethod
    def _check_status(status):
        if status in ("queued", "running"):
            return "pending"
        return "blocked" if status == "blocked" else "failed"

    def present(self,row):
        return {"id":row["id"],"kind":row["kind"],"status":row["status"],"progress":row["progress"],"error":row["error"],"createdAt":row["created_at"],
                "input":json.loads(row["payload_json"] or "{}"),"result":json.loads(row["output"]) if row["output"] else None}
    def scan(self,pid,urls,force=False):
        self.project(pid)
        if not isinstance(urls,list) or not 1<=len(urls)<=12:raise ValueError("상품 상세 링크를 한 번에 1~12개 입력하세요.")
        results=[];errors=[];seen=set();blocked=set()
        for i,u in enumerate(urls,1):
            try:platform,url,ident=product_url(u.strip() if isinstance(u,str) else u)
            except ValueError as e:errors.append({"line":i,"error":str(e)});continue
            if url in seen:continue
            seen.add(url)
            payload={"platform":platform,"productUrl":url,"productId":ident}
            row,created=self._new_job(pid,"collect.seller.scan",payload,force,cache=True)
            if created:self.pool.submit(self._scan,row["id"],pid,payload,blocked)
            results.append(self.present(row))
        return {"jobs":results,"errors":errors}
    def _register(self,pid,result):
        ids=[]
        for row in result["candidates"]:
            md={**row["metadata"],"collectedAt":self.now()}
            item=self.add_item(pid,row["title"],row["sourceUrl"],platform=row["platform"],origin="seller",metadata=md,external_id=row["externalId"])
            ids.append(item["id"])
        return {"platform":result["platform"],"productUrl":result["productUrl"],"productId":result["productId"],"title":result["title"],"count":len(ids),"itemIds":ids,"unavailableReferences":result["unavailableReferences"]}
    def _finish(self,jid,result):
        self.job_update(jid,"done",1,output=json.dumps(result,ensure_ascii=False))
    def _failure(self,jid,platform,e):
        state="blocked" if isinstance(e,ProviderError) and e.state=="blocked" else "failed"
        msg=str(e) if isinstance(e,(ValueError,ProviderError)) else "상품 영상 처리 과정에서 오류가 발생했습니다."
        self.job_update(jid,state,0,msg[:350])
        if state=="blocked":self.bus.emit("risk",{"platform":platform,"jobId":jid,"kind":"seller_access"})
    def _scan(self,jid,pid,payload,blocked):
        try:
            if payload["platform"] in blocked:raise ProviderError("blocked","같은 플랫폼에서 접근 제한이 확인되어 이번 검사 묶음을 중단했습니다.")
            self.job_update(jid,"running",.1)
            html=self.transport.fetch_page(payload["productUrl"])
            self.job_update(jid,"running",.6)
            result=parse_product(html,payload["productUrl"])
            self._finish(jid,self._register(pid,result))
        except Exception as e:
            if isinstance(e,ProviderError) and e.state=="blocked":blocked.add(payload["platform"])
            self._failure(jid,payload["platform"],e)
    def import_html(self,pid,url,html):
        self.project(pid);platform,source,ident=product_url(url)
        # User-saved material is parsed as text only; no requests or scripts.
        result=parse_product(html,source,"saved-html")
        payload={"platform":platform,"productUrl":source,"productId":ident,"htmlSha256":hashlib.sha256(html.encode()).hexdigest()}
        row,created=self._new_job(pid,"collect.seller.import",payload,cache=True)
        if created:
            try:self._finish(row["id"],self._register(pid,result))
            except Exception as e:self._failure(row["id"],platform,e)
        return self.present(self.jobrow(row["id"]))
    def import_feed(self,pid,records,source="seller-provided-feed",discovery=None):
        self.project(pid)
        if not isinstance(records,list) or not 1<=len(records)<=60:raise ValueError("상품 영상 정보는 1~60건을 입력하세요.")
        ids=[];errors=[]
        for i,row in enumerate(records,1):
            try:
                if not isinstance(row,dict):raise ValueError("상품·영상 주소 형식이 아닙니다.")
                platform,product,ident=product_url(row.get("productUrl"))
                u=media_url(row.get("mediaUrl"),product,platform)
                if not u:raise ValueError("플랫폼의 공개 직접 영상 파일 주소가 아닙니다.")
                title=" ".join(str(row.get("title") or platform+" 상품 영상").split())[:160]
                ref=hashlib.sha256((product+"\n"+u).encode()).hexdigest()
                official = source == "aliexpress-affiliate"
                md={"source":source,"sellerVideo":True,"sellerVerified":False,"productId":ident,"productUrl":product,"mediaUrl":u,"evidence":"product_video_url" if official else "provided-feed","captureMode":"official-api" if official else "seller-feed","license":None,"downloadable":True,"collectedAt":self.now()}
                if official:md["discoveryMethod"]=discovery or "keyword"
                item=self.add_item(pid,title,product,platform=platform,origin="seller",external_id="seller_"+ref[:32],metadata=md)
                if item["id"] not in ids:ids.append(item["id"])
            except ValueError as e:errors.append({"line":i,"error":str(e)})
        return {"itemIds":ids,"count":len(ids),"errors":errors}
    def download(self,pid,ids):
        self.project(pid)
        if not isinstance(ids,list) or not 1<=len(ids)<=20 or not all(isinstance(x,str) for x in ids) or len(set(ids))!=len(ids):raise ValueError("다운로드할 후보 1~20개를 선택하세요.")
        lookup={x["id"]:x for x in self.items(pid)};results=[];errors=[];blocked=set()
        for ident in ids:
            item=lookup.get(ident)
            if not item:errors.append({"id":ident,"error":"후보가 없습니다."});continue
            md=item["metadata"]
            if item["local_path"]:continue
            if item["origin"]!="seller" or not md.get("downloadable") or media_url(md.get("mediaUrl"),md.get("productUrl",""),item["platform"])!=md.get("mediaUrl"):
                errors.append({"id":ident,"error":"다운로드 가능한 공개 영상 후보가 아닙니다."});continue
            payload={"itemId":ident,"platform":item["platform"],"productUrl":md["productUrl"],"mediaUrl":md["mediaUrl"]}
            row,created=self._new_job(pid,"collect.seller.download",payload)
            if created:self.pool.submit(self._download,row["id"],pid,payload,blocked)
            results.append(self.present(row))
        return {"jobs":results,"errors":errors}
    def _download(self,jid,pid,payload,blocked):
        target=None;temp=None;stored=False
        try:
            if payload["platform"] in blocked:raise ProviderError("blocked","같은 플랫폼에서 접근 제한이 확인되어 이번 다운로드 묶음을 중단했습니다.")
            self.job_update(jid,"running",.05)
            base=self.project_dir(pid);folder=base/"media";folder.mkdir(parents=True,exist_ok=True)
            if shutil.disk_usage(base).free<3*1024**3+MEDIA_LIMIT:raise ValueError("여유 공간이 부족합니다.")
            # Paths are derived from generated IDs, never from remote filenames.
            ext=Path(urlsplit(payload["mediaUrl"]).path).suffix.lower()
            rel="media/"+self.uid("seller")+ext;target=base/rel;temp=folder/(self.uid("part")+".part")
            last=0.0
            def progress(done,total):
                nonlocal last
                now=time.monotonic()
                if now-last>=.5:
                    last=now;self.job_update(jid,"running",.10+.75*min(1,done/total) if total else .35)
            size=self.transport.download(payload["mediaUrl"],payload["platform"],temp,progress)
            self.job_update(jid,"running",.88)
            info=self.probe_video(temp)
            os.replace(temp,target)
            candidate=next(x for x in self.items(pid) if x["id"]==payload["itemId"])
            self.add_item(pid,candidate["title"],candidate["url"],platform=candidate["platform"],origin="seller",external_id=candidate["external_id"],metadata=info)
            item=self.store_media(pid,"seller"+ext,target,rel,"video",self.uid("src"),payload["itemId"],False)
            stored=True
            self._finish(jid,{"itemId":item["id"],"localPath":item["local_path"],"sha256":item["sha256"],"bytes":size,**info})
        except Exception as e:
            if isinstance(e,ProviderError) and e.state=="blocked":blocked.add(payload["platform"])
            self._failure(jid,payload["platform"],e)
        finally:
            if temp:temp.unlink(missing_ok=True)
            if target and not stored:
                # A late selection refresh must never remove an already-indexed file.
                with self.db() as c:
                    referenced=c.execute("SELECT 1 FROM media_assets WHERE project_id=? AND local_path=?",(pid,rel)).fetchone()
                if not referenced:target.unlink(missing_ok=True)
