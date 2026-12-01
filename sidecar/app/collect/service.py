"""Persistent collection sessions, no repeated calls after provider blocks."""
import json,threading
from concurrent.futures import ThreadPoolExecutor
from .providers import plan,youtube_search,ProviderError
from .public_search import PublicSearch

class Collector:
    def __init__(self,db,project,uid,now,digest,add_item,job_update,bus):
        self.db=db;self.project=project;self.uid=uid;self.now=now;self.digest=digest
        self.add_item=add_item;self.job_update=job_update;self.bus=bus
        self.pool=ThreadPoolExecutor(max_workers=2);self.mutex=threading.RLock()
        self.platform_gates={}
        self.public=PublicSearch()
    def decode(self,row):
        if not row:return None
        x=dict(row)
        x["queries"]=json.loads(x.pop("queries_json"));x["sources"]=json.loads(x.pop("state_json"))
        return x
    def get(self,sid):
        with self.db() as c:r=c.execute("SELECT * FROM board_sessions WHERE id=?",(sid,)).fetchone()
        if not r:raise ValueError("검색 세션을 찾을 수 없습니다")
        return self.decode(r)
    def latest(self,pid):
        with self.db() as c:r=c.execute("SELECT * FROM board_sessions WHERE project_id=? ORDER BY created_at DESC LIMIT 1",(pid,)).fetchone()
        return self.decode(r)
    def save_status(self,sid,platform,state,count=None,error=None,*,detail=None,observed=None):
        with self.mutex,self.db() as c:
            r=c.execute("SELECT state_json FROM board_sessions WHERE id=?",(sid,)).fetchone()
            if not r:return
            rows=json.loads(r[0])
            timestamp=self.now()
            row=next((row for row in rows if row["platform"]==platform),None)
            if not row:return
            event={"state":state,"count":count,"detail":detail or error,"observed":observed}
            previous=(row.get("activity") or [{}])[-1]
            if all(previous.get(key)==value for key,value in event.items()):return
            row["activity"]=(row.get("activity",[])+[{**event,"at":timestamp}])[-48:]
            row["state"]=state;row["error"]=error
            if count is not None:row["count"]=count
            c.execute("UPDATE board_sessions SET state_json=?,updated_at=? WHERE id=?",(json.dumps(rows,ensure_ascii=False),timestamp,sid))
        self.bus.emit("activity",{})
    def start(self,pid,body,*,query_language=None):
        p=self.project(pid)
        q,rows=plan(body.get("queries") or body.get("query") or p["title"],body.get("sources",[]),query_language=query_language)
        if body.get("browser"):
            for row in rows:
                if not (body.get("officialYouTube") and row["platform"]=="유튜브" and row["mode"]=="api"):
                    row.update(mode="browser",state="queued",label="로그인 브라우저",error=None)
        with self.mutex:
            latest=self.latest(pid)
            if latest and not body.get("force") and latest["queries"]==q and [x["platform"] for x in latest["sources"]]==[x["platform"] for x in rows] and latest["created_at"][:10]==self.now()[:10] and all(x["state"] not in ("error","interrupted") for x in latest["sources"]) and all(x["mode"]==y["mode"] for x,y in zip(latest["sources"],rows)):
                return latest
            if latest and any(x["state"] in ("queued","running") for x in latest["sources"]):raise ValueError("현재 검색이 끝난 후 새 검색을 시작하세요")
            sid=self.uid("bs")
            with self.db() as c:
                c.execute("INSERT INTO board_sessions VALUES(?,?,?,?,?,?)",(sid,pid,json.dumps(q,ensure_ascii=False),json.dumps(rows,ensure_ascii=False),self.now(),self.now()))
                c.execute("INSERT OR REPLACE INTO products(project_id,title,source_url,queries_json,updated_at) VALUES(?,?,?,?,?)",(pid,p["title"],p["product_url"],json.dumps(q,ensure_ascii=False),self.now()))
            for row in rows:
                if row["mode"] not in ("api","public"):continue
                jid=self.uid("job");payload={"sessionId":sid,"platform":row["platform"],"query":row["query"]}
                with self.db() as c:c.execute("INSERT INTO jobs(id,project_id,kind,status,progress,payload_hash,error,created_at,updated_at,output,payload_json) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(jid,pid,"collect.search:"+row["platform"],"queued",0,self.digest(payload),None,self.now(),self.now(),None,json.dumps(payload,ensure_ascii=False)))
                self.bus.emit("job",{"id":jid,"kind":"collect.search:"+row["platform"],"status":"queued","progress":0})
                self.pool.submit(self.run,jid,pid,sid,row)
        self.bus.emit("activity",{})
        return self.get(sid)
    def run(self,jid,pid,sid,row):
        platform=row["platform"]
        try:
            with self.mutex:
                gate=self.platform_gates.setdefault(platform,threading.Lock())
            with gate:
                self.save_status(sid,platform,"running")
                self.job_update(jid,"running",.15)
                if row["mode"]=="public":
                    result=self.public.search(platform,row["query"])
                    count=len(self.save_public_items(pid,platform,result,"public-search",row["query"]))
                else:
                    result=youtube_search(row["query"])
                    for item in result:
                        self.add_item(pid,item["title"],item["url"],platform=platform,origin="auto",metadata=item["metadata"],external_id=item["external_id"])
                    count=len(result)
                self.save_status(sid,platform,"ok",count)
                self.job_update(jid,"done",1)
        except ProviderError as e:
            state=e.state;self.save_status(sid,platform,state,count=0,error=str(e))
            self.job_update(jid,"blocked" if state in ("blocked","not_configured","browser_required") else "failed",0,str(e))
            if state=="blocked":self.bus.emit("risk",{"platform":platform,"jobId":jid,"kind":"provider_limit"})
        except Exception:
            self.save_status(sid,platform,"error",count=0,error="검색 결과 처리 오류")
            self.job_update(jid,"failed",0,"검색 결과 처리 오류")
    def save_public_items(self,pid,platform,rows,source,query="",session_id=None):
        ids=[]
        for row in rows:
            metadata={"source":source,"searchQuery":query,"shortLink":row["short"]}
            if session_id:metadata["searchSession"]=session_id
            if row.get("thumbnail"):metadata["thumbnail"]=row["thumbnail"]
            if row.get("shortFormUrl"):
                metadata.update(shortForm=True,shortFormUrl=row["shortFormUrl"])
            item=self.add_item(pid,row["title"],row["url"],platform=platform,
                               origin="auto" if source=="public-search" else "pick",
                               metadata=metadata,external_id=row["external_id"])
            ids.append(item["id"])
        return ids

    def import_public_results(self,pid,body):
        self.project(pid)
        platform=body.get("platform")
        groups=self.public.import_results(platform,body.get("html",""),body.get("text",""))
        ids=[];counts={};short_links=0
        for name,rows in groups.items():
            group_ids=self.save_public_items(pid,name,rows,"browser-search-import")
            ids.extend(group_ids)
            counts[name]=len(group_ids)
            short_links+=sum(row["short"] for row in rows)
        return {"itemIds":ids,"count":len(ids),"shortLinks":short_links,"platforms":counts}

    def recover(self):
        # An interrupted external call is not silently repeated; explicit search may retry it.
        with self.db() as c:
            rows=c.execute("SELECT * FROM board_sessions").fetchall()
            for r in rows:
                sources=json.loads(r["state_json"]);changed=False
                for s in sources:
                    if s["state"] in ("running","queued","browser_starting","opening","waiting","login","restricted","reading","retry_queued"):
                        s["state"]="interrupted";s["error"]="프로그램 재시작으로 중단됨. 다시 검색해 주세요.";changed=True
                        s["activity"]=(s.get("activity",[])+[{"at":self.now(),"state":s["state"],"detail":s["error"]}])[-48:]
                if changed:c.execute("UPDATE board_sessions SET state_json=?,updated_at=? WHERE id=?",(json.dumps(sources,ensure_ascii=False),self.now(),r["id"]))
