import {RankEditor} from './RankEditor';
import React,{useEffect,useState,useRef} from 'react';
import {createRoot} from 'react-dom/client';
import {Production,type ProductionRecord} from './Production';
import {StudioSettings,ProjectMusic} from './StudioSettings';
import {PublicationEditor,PublicationSchedule,type SEO} from './Publication';
import {ActivityPanel} from './ActivityPanel';
import {PopularSearch} from './PopularSearch';
import {TtsSettings} from './TtsSettings';
import {ApiKeyRow,ConnectionTestResult,GeminiKeyStatus,type ConnectionTest,type GeminiSlot} from './ApiKeyRow';
import './prototype.css';import './live.css';
import {supportedLink} from './features/board/SellerPanel';
import {BoardSession,Queries,ProductReference,SourceItem,SortMode,sourcePlatforms,sortItems,metricText,productMatch,activeSearchStates,sourceStateLabel as sourceStates} from './features/board/collection';
import {SearchWorkspace} from './features/board/SearchWorkspace';
type Item=SourceItem;
type Clip={id:string;kind:string;start:number;duration:number;text?:string;source?:{path:string;in?:number};style?:{fontSize:number}};
type Timeline={schemaVersion:string;duration:number;tracks:{kind:string;clips:Clip[]}[];meta?:{titleLines?:string[];disclosure?:boolean};presets?:{edit?:Edit}};
type Edit={secondsPerLine:number;fontSize:number;subtitleY:number;outline:number;color:string;titleColor:string;title1:string;title2:string;adLabel:boolean;fit:string;subtitleBox:boolean;sceneItems:string[]};
type YouTubeKeyStatus={configured:boolean;masked:string;source:"saved"|"session"|"environment"|null};
type AIStatus={gemini:GeminiSlot[];model:string;lastUsedSlot?:number|null;codex:{configured:boolean;state:string}};
type VideoReference={recognized:false}|{recognized:true;frameCount?:number;title:string;evidence:string;queries:Queries};
type Job={id:string;kind:string;status:string;progress:number;created_at:string;updated_at:string;error?:string;output?:string;payload_json?:string};
type Project={production?:ProductionRecord;basket?:string[];referenceNote?:string;productReference?:ProductReference|null;id:string;project_no:number;title:string;product_url:string;stage:string;stageLabel:string;sample:number;created_at:string;updated_at:string;items:Item[];selection:{items:Item[]};script?:{text:string;voiceMode:string;voicePath?:string;createdAt?:string};timeline?:Timeline;seo?:SEO&{hashtags:string[];pinnedComment?:string};render?:{path:string;thumbnail?:string;bytes?:number};previousRender?:{path:string};jobs:Job[];board?:BoardSession|null};
type Connection={origin:string;token:string;webRoute?:string};
declare global{interface Window{isom?:{connect:()=>Promise<Connection>;openOutput:(id:string)=>Promise<string>;pickFolder?:()=>Promise<string>;openExternal:(url:string)=>Promise<void>}}}
let connection:Connection;
async function uploadMusic(file:File){
 const response=await fetch(apiUrl('/api/settings/bgm/file'),{method:'POST',headers:{...authHeaders(),'Content-Type':'application/octet-stream','X-File-Name':encodeURIComponent(file.name)},body:file});
 const result=await response.json();if(!result.ok)throw Error(result.error);return result.data;
}
const readTrack=(id:string)=>blob('/api/settings/bgm/'+id);
async function readTtsPreview(id:string){
  const response=await fetch(apiUrl('/api/settings/tts/preview'),{method:'POST',
    headers:{...authHeaders(),'Content-Type':'application/json'},
    body:JSON.stringify({provider:id==='local'?'local':'typecast',voiceId:id})});
  if(!response.ok){
    const result=await response.json().catch(()=>null);
    throw Error(result?.error||'미리 들을 음성을 불러오지 못했습니다.');
  }
  return response.blob();
}
function authHeaders():Record<string,string>{return connection.token?{Authorization:'Bearer '+connection.token}:{'X-Isom-Client':'web'}}
function apiUrl(path:string){return connection.origin+(connection.webRoute?'/isom-'+connection.webRoute:'')+path}
async function request<T>(path:string,body?:unknown,signal?:AbortSignal):Promise<T>{const r=await fetch(apiUrl(path),{method:body===undefined?'GET':'POST',headers:{...authHeaders(),'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),signal});const x=await r.json();if(!x.ok)throw Error(x.error);return x.data}
async function previewSource(projectId:string,sourceId:string){
  const result=await request<{path:string}>(`/api/projects/${projectId}/source-preview/${sourceId}`);
  return connection.origin+result.path;
}
async function upload(pid:string,f:File,sourceId?:string){const headers:Record<string,string>={...authHeaders(),'X-File-Name':encodeURIComponent(f.name),'Content-Type':'application/octet-stream'};if(sourceId)headers['X-Source-Id']=sourceId;const r=await fetch(apiUrl('/api/projects/'+pid+'/import'),{method:'POST',headers,body:f});const x=await r.json();if(!x.ok)throw Error(x.error);return x.data}
async function blob(path:string){const r=await fetch(apiUrl(path),{headers:authHeaders()});if(!r.ok)throw Error('미디어를 불러올 수 없습니다');return r.blob()}
const steps=['링크·검색','비슷한 제품','대본·음성','자동 편집','썸네일·제목','내보내기·업로드'];
const automaticVideoPlatforms=['유튜브','틱톡','인스타','더우인','샤오홍슈','타오바오'];
const stateLabels=['원본 모으기','전처리','대본·음성','자동 편집','완성','썸네일·제목·문구','끝'];
const sources=sourcePlatforms;
const defaultSearchSites=['더우인','샤오홍슈','타오바오'];
const platforms=['YouTube Shorts','TikTok','Instagram Reels','Threads','Facebook'];
async function openExternal(url:string){const u=new URL(url);if(!['http:','https:'].includes(u.protocol))return;if(window.isom)await window.isom.openExternal(u.href);else window.open(u.href,'_blank','noopener,noreferrer')}
const starter=(title:string)=>title.replace(' · 샘플','')+'을 찾고 계신가요?\n사용 장면과 크기를 먼저 살펴보세요.\n나에게 필요한 제품인지 확인해 보세요.';
const fmt=(no:number)=>'편 '+String(no).padStart(3,'0');
const platformUrls=['https://studio.youtube.com/','https://www.tiktok.com/upload','https://www.instagram.com/','https://www.threads.com/','https://www.facebook.com/'];
const defaultEdit:Edit={secondsPerLine:3,fontSize:54,subtitleY:.80,outline:4,color:'#FFFFFF',titleColor:'#FFD400',title1:'',title2:'',adLabel:false,fit:'cover',subtitleBox:false,sceneItems:[]};
function readPreset():Edit{try{return {...defaultEdit,...JSON.parse(localStorage.getItem('isom.editPreset')||'{}'),title1:'',title2:'',sceneItems:[]}}catch{return defaultEdit}}
function Panel({title,right,children}:{title:React.ReactNode;right?:React.ReactNode;children:React.ReactNode}){return <section className="panel live-panel"><div className="panel-h"><span className="h">{title}</span>{right&&<span className="r">{right}</span>}</div><div className="panel-b">{children}</div></section>}
function Field({label,children}:{label:string;children:React.ReactNode}){return <div className="field"><label className="fl">{label}</label>{children}</div>}
function Opt({label,children}:{label:string;children:React.ReactNode}){return <div className="opt"><span className="lb">{label}</span><div className="ct">{children}</div></div>}
function Switch({value,onChange}:{value:boolean;onChange:(v:boolean)=>void}){return <button type="button" className={'sw '+(value?'on':'')} role="switch" aria-checked={value} onClick={e=>{e.preventDefault();onChange(!value)}}/>}
function relativeTime(date:string){let m=Math.max(0,Math.round((Date.now()-Date.parse(date))/60000));return !Number.isFinite(m)?'—':m<1?'방금':m<60?m+'분 전':m<1440?Math.floor(m/60)+'시간 전':Math.floor(m/1440)+'일 전'}
function templateTitles(title:string){const t=title.replace(' · 샘플','');return [t+', 구매 전 체크할 점',t+' 어떤 제품일까?',t+' 사용 장면 살펴보기',t+' 비교할 때 확인할 것',t+' 구성과 크기 체크',t+' 선택 가이드',t+'가 필요할 때',t+' 상품 특징 정리',t+' 한눈에 보기',t+' 쇼핑 전 확인하기']}
function download(url:string,name:string){const a=document.createElement('a');a.href=url;a.download=name.replace(/[<>:"/\\|?*]/g,'_');a.click()}
const stepFor=(p:Project)=>({ST1:p.board?2:1,ST2:2,ST3:3,ST4:4,ST5:4,ST6:5,ST7:6,DONE:6}[p.stage]||1);
function Media({p,item,preview=false}:{p:Project;item?:Item;preview?:boolean}){const[url,setUrl]=useState('');useEffect(()=>{let active=true;let o='';setUrl('');if(item?.local_path)blob('/api/projects/'+p.id+'/media/'+item.id).then(b=>{o=URL.createObjectURL(b);if(active)setUrl(o);else URL.revokeObjectURL(o)}).catch(()=>{});return()=>{active=false;if(o)URL.revokeObjectURL(o)}},[p.id,item?.id,item?.local_path]);return url?(item?.kind==='video'?<video src={url} controls={preview} muted={!preview} playsInline/>:<img src={url} alt={item?.title}/>):item?.metadata?.thumbnail?<img src={item.metadata.thumbnail} alt={item.title} referrerPolicy="no-referrer"/>:<div className="placeholder"><span>{item?.metadata?.sellerVideo?'🎬':item?.kind==='link'?'🔗':'▧'}</span><small>{item?.local_path?'준비 중':item?.metadata?.sellerVideo?'공개 영상 후보':item?.kind==='link'?'링크 저장됨':'소재를 선택하세요'}</small></div>}
function App(){const[projects,setProjects]=useState<Project[]>([]),[pid,setPid]=useState(''),[page,setPage]=useState<number|string>(1),[ready,setReady]=useState(false),[busy,setBusy]=useState(''),[error,setError]=useState(''),[message,setMessage]=useState(''),[theme,setTheme]=useState(localStorage.getItem('isom.theme')||'dark'),[title,setTitle]=useState(''),[url,setUrl]=useState(''),[selected,setSelected]=useState<string[]>([]),[sourceChoice,setSourceChoice]=useState(defaultSearchSites),[filter,setFilter]=useState('전체'),[script,setScript]=useState(''),[voice,setVoice]=useState('none'),[seconds,setSeconds]=useState(3),[fontSize,setFontSize]=useState(54),[metaTitle,setMetaTitle]=useState(''),[description,setDescription]=useState(''),[tags,setTags]=useState(''),[previewIndex,setPreviewIndex]=useState(0),[finalUrl,setFinalUrl]=useState(''),[playingFinal,setPlayingFinal]=useState(false),[search,setSearch]=useState(''),[stateFilter,setStateFilter]=useState('전체'),[showInbox,setShowInbox]=useState(false),[sortMode,setSortMode]=useState<SortMode>('match'),[hideUsed,setHideUsed]=useState(true),[attachTarget,setAttachTarget]=useState<Item|null>(null),[caps,setCaps]=useState<{platform:string;mode:string;status:string;label:string}[]>([]);
const [homeSort,setHomeSort]=useState('number'),[queries,setQueries]=useState<Queries>({ko:'',zh:'',en:''}),[language,setLanguage]=useState('한국어'),[tone,setTone]=useState('정보형'),[goalDuration,setGoalDuration]=useState(30),[facts,setFacts]=useState(''),[title1,setTitle1]=useState(''),[title2,setTitle2]=useState(''),[titleColor,setTitleColor]=useState('#FFD400'),[subColor,setSubColor]=useState('#FFFFFF'),[subtitleY,setSubtitleY]=useState(.8),[outline,setOutline]=useState(4),[subtitleBox,setSubtitleBox]=useState(false),[adLabel,setAdLabel]=useState(false),[fit,setFit]=useState('cover'),[sceneAssignments,setSceneAssignments]=useState<Record<number,string>>({}),[editDirty,setEditDirty]=useState(false),[showAdvanced,setShowAdvanced]=useState(false),[titleSuggestions,setTitleSuggestions]=useState<string[]>([]),[hooks,setHooks]=useState<string[]>([]),[pinnedComment,setPinnedComment]=useState(''),[platformTab,setPlatformTab]=useState(0),[thumbUrl,setThumbUrl]=useState(''),[voiceUrl,setVoiceUrl]=useState(''),[provider,setProvider]=useState('gemini'),[keySlot,setKeySlot]=useState(1),[keyInputs,setKeyInputs]=useState<Record<number,string>>({}),[aiStatus,setAiStatus]=useState<AIStatus|null>(null);
const [materialStatus,setMaterialStatus]=useState<Record<string,string>>({});
const [trendTopic,setTrendTopic]=useState('');
const activeProject=useRef('');
const workRef=useRef<HTMLDivElement>(null);
const [aiAtStart, setAiAtStart] = useState(true);
const [geminiModels,setGeminiModels]=useState<Record<number,string[]>>({});
const [connectionTests,setConnectionTests]=useState<Record<string,ConnectionTest>>({});
const activeConnectionTest=useRef(false);
const testingConnection=Object.values(connectionTests).some(result=>result.state==='pending');
const settingsBusy=!!busy||testingConnection;
function refreshCodex(){void request<AIStatus>('/api/ai/keys').then(setAiStatus).catch(()=>{});}
const [platformFocus,setPlatformFocus]=useState('');
const [resultIds,setResultIds]=useState<Record<string,string>>({});
const [scheduleId,setScheduleId]=useState('');
const [resultSrc,setResultSrc]=useState('');
const [resultVersion,setResultVersion]=useState<{project:string;id:string}|null>(null);
const [resultInfo,setResultInfo]=useState<{version:string;latest?:string;versions:{id:string;at:string}[]}|null>(null);
const [browserCheck,setBrowserCheck]=useState<{ready:boolean;message:string}|null>(null);
const [youtubeKey,setYoutubeKey]=useState(""),[youtubeStatus,setYoutubeStatus]=useState<YouTubeKeyStatus|null>(null);
const [youtubeConsent,setYoutubeConsent] = useState('');
const primaryLink=url.trim().split(/\s+/).find(word=>/^https?:\/\//i.test(word))||'';
const youtubeLink=/^https:\/\/(?:youtu\.be\/[\w-]{11}(?:[?#]|$)|(?:(?:www|m)\.)?youtube\.com\/(?:watch\?|(?:shorts|live|embed)\/[\w-]{11}(?:[?#]|$)))/i.test(primaryLink);
const geminiSlot=aiStatus?.gemini.find(k=>k.slot===keySlot);
const geminiReady=!!geminiSlot?.configured;
const modelOptions=Array.from(new Set(['gemini-3.8-flash','gemini-3.5-flash-lite',...(geminiModels[keySlot]||[]),geminiSlot?.selectedModel||''].filter(Boolean)));
const [linkHint, setLinkHint] = useState('');
const referenceInput = useRef<HTMLInputElement>(null);
const [referenceFile, setReferenceFile] = useState<File|null>(null);
const [referenceAsset, setReferenceAsset] = useState('');
const [analyzeFrames, setAnalyzeFrames] = useState(false);

const aiCount=aiStatus?.gemini.filter(k=>k.configured).length||0;
const aiAvailable=!!(provider==='codex'?aiStatus?.codex.configured:aiStatus?.gemini.find(k=>k.slot===keySlot)?.configured);

const p=projects.find(x=>x.id===pid);const inputRef=useRef<HTMLInputElement>(null);const attachRef=useRef<HTMLInputElement>(null);const selectedItems=selected.map(id=>p?.items.find(x=>x.id===id)).filter((x):x is Item=>!!x);const currentJob=p?.jobs.find(j=>j.kind==='render.final'&&(j.status==='running'||j.status==='queued'));const errors=projects.flatMap(x=>x.jobs.filter(j=>['failed','interrupted','blocked'].includes(j.status)).slice(0,1).map(j=>({p:x,j})));
const refreshSequence=useRef({sent:0,applied:0});
async function refresh(){
 const sequence=++refreshSequence.current.sent;
 const list=await request<Project[]>('/api/projects');
 if(sequence>refreshSequence.current.applied){refreshSequence.current.applied=sequence;setProjects(list);}
 return list;
}
useEffect(()=>{(async()=>{try{if(window.isom)connection=await window.isom.connect();else{const token=new URLSearchParams(location.hash.slice(1)).get('token');connection={origin:location.origin,token:''};if(token){const res=await fetch('/api/session/bootstrap',{method:'POST',headers:{Authorization:'Bearer '+token,'X-Isom-Client':'web','Content-Type':'application/json'},body:'{}'});if(!res.ok)throw Error('브라우저 인증 실패. 실행 콘솔의 새 주소를 사용하세요.');const session=await res.json();const id=session.data?.route;if(typeof id!=='string'||! /^[a-f0-9]{32}$/.test(id))throw Error('브라우저 연결 정보 오류');connection.webRoute=id;history.replaceState(null,'','/?view='+id)}else{const id=new URLSearchParams(location.search).get('view');if(id&&/^[a-f0-9]{32}$/.test(id))connection.webRoute=id}try{await request('/api/session/status')}catch{throw Error('서버는 실행 중이지만 브라우저 연결이 만료됐습니다. 실행 콘솔의 주소를 다시 열어 주세요.')}}await refresh();setCaps(await request('/api/collect/capabilities'));setAiStatus(await request('/api/ai/keys'));setYoutubeStatus(await request('/api/collect/youtube/key'));setReady(true)}catch(e){setError(String(e));}})()},[]);
useEffect(()=>{
 if(!ready||page!=='settings'||busy)return;
 let active=true;
 async function readAIStatus(){
   try{const state=await request<AIStatus>('/api/ai/keys');if(active)setAiStatus(state);}catch{}
 }
 void readAIStatus();
 const timer=window.setInterval(readAIStatus,3000);
 return ()=>{active=false;window.clearInterval(timer);};
},[ready,page,busy]);
useEffect(()=>{document.documentElement.dataset.theme=theme;localStorage.setItem('isom.theme',theme)},[theme]);
useEffect(()=>{if(ready)void request<string>('/api/settings/theme').then(value=>{if(value)setTheme(value)}).catch(()=>{});},[ready]);
useEffect(()=>{if(!ready)return;const id=setInterval(()=>refresh().catch(()=>{}),2500);const controller=new AbortController();let last='';
let activityRefresh:number|undefined;
function refreshOnEvent(){if(activityRefresh===undefined)activityRefresh=window.setTimeout(()=>{activityRefresh=undefined;void refresh().catch(()=>{});},160);}
(async()=>{while(!controller.signal.aborted){try{const headers:Record<string,string>=authHeaders();if(last)headers['Last-Event-ID']=last;const res=await fetch(apiUrl('/api/events'),{headers,signal:controller.signal});const reader=res.body?.getReader();if(!reader)break;const dec=new TextDecoder();let buffer='';while(!controller.signal.aborted){const item=await reader.read();if(item.done)break;buffer+=dec.decode(item.value,{stream:true});let i;while((i=buffer.indexOf('\n\n'))>=0){const event=buffer.slice(0,i);buffer=buffer.slice(i+2);const idMatch=event.match(/^id: (.+)$/m);if(idMatch)last=idMatch[1];if(/event: (job|stage|risk|activity)/.test(event))refreshOnEvent();}}}catch{if(controller.signal.aborted)break;}await new Promise(r=>setTimeout(r,1200))}})();return()=>{clearInterval(id);window.clearTimeout(activityRefresh);controller.abort()}},[ready]);
useEffect(()=>{let obj='';let live=true;setFinalUrl('');setPlayingFinal(false);if(p?.render)blob('/api/projects/'+p.id+'/render').then(b=>{obj=URL.createObjectURL(b);if(live)setFinalUrl(obj);else URL.revokeObjectURL(obj)}).catch(()=>{});return()=>{live=false;if(obj)URL.revokeObjectURL(obj)}},[p?.id,p?.render?.path]);
function load(x:Project,next:number|string=stepFor(x)){setReferenceFile(null);setReferenceAsset('');setAnalyzeFrames(false);setYoutubeConsent('');activeProject.current=x.id;setPid(x.id);setPage(next);setTitle(x.title);setUrl(x.product_url||x.productReference?.sourceUrl||(x.title==='새 편'?'':x.title));setSelected(x.basket??x.selection.items.map(i=>i.id));setScript(x.script?.text||starter(x.title));setVoice(x.script?.voiceMode||'none');setMetaTitle(x.seo?.title||x.title.replace(' · 샘플','')+' 사용 전 확인할 점');setDescription(x.seo?.description||'제품의 주요 사용 장면을 확인해 보세요.\n이 게시물은 제휴 활동으로 일정액의 수수료를 제공받을 수 있습니다.');setTags(x.seo?.hashtags.join(' ')||'#쇼핑추천 #생활용품 #쇼츠');setPreviewIndex(0);setFilter('전체');setSortMode('match');setQueries(x.board?.queries||{ko:x.title==='새 편'?'':x.title.replace(' · 샘플',''),zh:'',en:''});setFacts('');setHooks([]);setTitleSuggestions([]);setPinnedComment(x.seo?.pinnedComment||'');loadEdit(x);setSourceChoice(x.board?.sources.filter(s=>sources.includes(s.platform)).map(s=>s.platform)??defaultSearchSites);setLinkHint('');setAttachTarget(null);setError('');setMessage('')}
async function action(label:string,fn:()=>Promise<void>){if(busy)return;setBusy(label);setError('');setMessage('');try{await fn();await refresh()}catch(e){setError(e instanceof Error?e.message:String(e))}finally{setBusy('')}}
async function newEpisode(){await action('새 편 생성',async()=>{const x=await request<Project>('/api/projects',{title:'새 편'});const list=await refresh();load(list.find(a=>a.id===x.id)!,1)})}
async function startDiscovery(readAgain=false){
 await action('제품 확인 · 검색 준비',async()=>{
  const parts=url.trim().split(/\s+/);
  const links=parts.filter(word=>/^https?:\/\//i.test(word)).map(word=>word.replace(/[，。】]+$/g,''));
  if(links.length>12)throw Error('링크는 한 번에 최대 12개까지 입력하세요.');
  const inputTitle=readAgain?'':(linkHint&&title&&title!=='새 편')?title:links.length?parts.filter(word=>!/^https?:\/\//i.test(word)).join(' ').trim():url.trim();
  const projectId=p?.id || (await request<Project>('/api/projects',{title:'새 편'})).id;
  if(!p){activeProject.current=projectId;setPid(projectId);await refresh();}
  let name=inputTitle.trim();
  let referenceLabel='';
  let videoQueries:Queries|undefined;
  let videoSourceId='';
  let productReference:ProductReference|undefined;
  const needsName=!name||name==='새 편'||/^(쿠팡|네이버|타오바오|알리|1688|아마존|더우인|샤오홍슈|유튜브|틱톡|인스타|빌리빌리|기타 링크) 상품$/.test(name);
  setLinkHint('');
  if(!sourceChoice.length)throw Error('비슷한 제품을 찾을 사이트를 한 곳 이상 선택하세요.');
  if(referenceFile){
   if(needsName&&(!analyzeFrames||!aiAvailable)){
    setLinkHint('상품명을 입력하거나, AI 제공자를 연결하고 영상 속 제품 파악을 선택하세요.');
    return;
   }
   videoSourceId=referenceAsset||((await upload(projectId,referenceFile)) as Item).id;
   setReferenceAsset(videoSourceId);
   if(needsName){
    try{
     const result=await request<VideoReference>('/api/start/video-reference',{projectId,sourceId:videoSourceId,provider,slot:keySlot,confirmed:analyzeFrames});
     if(!result.recognized){
      setLinkHint('영상에서 대표 제품을 확인하지 못했습니다. 상품명을 직접 입력하세요.');
      return;
     }
     name=result.title;
     videoQueries=result.queries;
     referenceLabel=`AI 추정 · 영상 장면 ${result.frameCount}장 · ${result.evidence} `;
    }catch(e){
     setLinkHint((e instanceof Error?e.message:String(e))+' 상품명을 직접 입력해 계속할 수 있습니다.');
     return;
    }
   }
  }
  {
   if(!referenceFile&&youtubeLink&&youtubeConsent===primaryLink&&geminiReady){
    try {
     const result=await request<VideoReference>('/api/start/video-reference',{projectId,url:primaryLink,provider:'gemini',slot:keySlot,confirmed:true});
     if(!result.recognized){setLinkHint('영상에서 대표 제품을 확인하지 못했습니다. 장면 분석 선택을 해제하고 상품명을 입력하거나 공개 제목으로 검색하세요.');return;}
     name=result.title;
     videoQueries=result.queries;
     referenceLabel='AI 추정 · 유튜브 영상 · '+result.evidence+' ';
    }catch(e){setLinkHint((e instanceof Error?e.message:String(e))+' 장면 분석 선택을 해제하면 공개 제목이나 입력한 상품명으로 검색합니다.');return;}
   }
   if(needsName&&!videoQueries){
    try{
     const body={projectId,url:links[0]||''};
     productReference=await request<ProductReference>('/api/start/product-reference',body);
     if(!productReference.title)throw Error('원본에서 이름을 확인하지 못했습니다.');
     name=productReference.title;
     referenceLabel=productReference.kind==='product'?'상세 페이지에서 확인한 상품명':'공개 게시물에서 확인한 제목';
    }catch(e){
     setLinkHint((e instanceof Error?e.message:String(e))+' 원본 또는 검색 브라우저를 확인한 뒤 다시 시도할 수 있습니다.');
     return;
    }
   }
   if(/https?:\/\/|www\./i.test(name))throw Error('제품명 칸에는 링크 대신 상품명을 입력하세요.');
  }
  const x=await request<Project>('/api/start/resolve',{projectId,title:name,url:links[0]||'',referenceNote:referenceLabel.trim()});
  if(links.length>1)await request('/api/collect/import',{projectId,text:links.slice(1).join('\n')});
  if(videoSourceId)await updateBasket(projectId,"add",[videoSourceId]);
  setProjects(old=>old.map(item=>item.id===x.id?x:item));
  setTitle(x.title);setUrl(x.product_url||x.title);setTitle1('');setTitle2('');
  const model=productReference?.model||x.productReference?.model;
  const keyword=model&&!x.title.toLowerCase().includes(model.toLowerCase())?(x.title.slice(0,Math.max(1,179-model.length))+' '+model):x.title;
  let nextQueries=videoQueries||{ko:keyword,zh:'',en:''};
  if(!videoQueries&&aiAtStart&&aiAvailable){
   try{
    const generated=await request<{result:Partial<Queries>;status:AIStatus}>('/api/ai/generate',{
     kind:'queries',provider,slot:keySlot,data:{product:keyword},
    });
    setAiStatus(generated.status);
    const usable=(word?:string)=>word?.trim()&&!/https?:\/\/|www\./i.test(word)?word.trim():'';
    const withModel=(phrase:string)=>phrase&&model&&!phrase.toLowerCase().includes(model.toLowerCase())?phrase.slice(0,179-model.length)+' '+model:phrase;
    nextQueries={ko:withModel(usable(generated.result.ko))||keyword,zh:withModel(usable(generated.result.zh)),en:withModel(usable(generated.result.en))};
   }catch{setMessage('AI 번역을 사용할 수 없어 입력한 이름으로 검색합니다.')}
  }
  setQueries(nextQueries);setScript(starter(x.title));setMetaTitle(x.title+' 사용 전 확인할 점');

  const board=await request<BoardSession>('/api/collect/browser/start',{projectId:x.id,queries:nextQueries,sources:sourceChoice,officialYouTube:true});
  setProjects(old=>old.map(item=>item.id===x.id?{...item,board}:item));
  setPage(2);
 });
}
async function importFiles(files:FileList|null){if(!p||!files)return;
await action('소재 가져오는 중',async()=>{const ids:string[]=[];for(const file of Array.from(files)){const x=await upload(p.id,file);ids.push(x.id)}await updateBasket(p.id,"add",ids);setPage(2);setMessage(ids.length+'개 로컬 소재를 가져왔습니다. 장바구니에서 순서를 확인하세요.')});if(inputRef.current)inputRef.current.value=''}
async function retrySite(platform:string){
 if(!p?.board)return;
 const projectId=p.id,sessionId=p.board.id;
 await action(platform+' 다시 검색',async()=>{
  const board=await request<BoardSession>('/api/collect/browser/retry',{projectId,sessionId,platform});
  setProjects(list=>list.map(x=>x.id===projectId?{...x,board}:x));
 });
}
async function scanSource(url:string){
 if(!p)return;
 await action('판매자 영상 찾기',async()=>{
  const result=await request<{errors:{error:string}[]}>('/api/collect/seller/scan',{projectId:p.id,urls:[url]});
  if(result.errors.length)throw Error(result.errors[0].error);
  setMessage('상품 페이지 검사 중입니다. 찾은 판매자 영상은 후보 목록에 추가됩니다.');
 });
}
async function automaticDownload(){
 if(!p||!attachTarget)return;
 await action('원본 받기 요청',async()=>{
  const id=attachTarget.id;
  await request('/api/collect/video/download',{projectId:p.id,sourceId:id});
  await updateBasket(p.id,'add',[id]);
  setMaterialStatus(x=>({...x,[id]:''}));
  setAttachTarget(null);
  setMessage('원본 받기를 요청했습니다. 장바구니에서 진행 내역을 확인하세요.');
 });
}
async function nativeDownload(){
 if(!p||!attachTarget)return;
 await action('열린 원본 탭에서 사이트의 동영상 다운로드를 누르세요',async()=>{
  const id=attachTarget.id;
  setMaterialStatus(x=>({...x,[id]:'받는 중'}));
  try {
    const item=await request<Item>('/api/collect/browser/download',{projectId:p.id,sourceId:id});
    await updateBasket(p.id,"add",[item.id]);
    setMaterialStatus(x=>({...x,[id]:''}));
    setAttachTarget(null);setMessage('사이트에서 받은 원본 파일을 장바구니에 연결했습니다.');
  } catch(e) {
    setMaterialStatus(x=>({...x,[id]:'받기 실패'}));
    throw e;
  }
 });
}
async function downloadSource(){
 if(!p||!attachTarget)return;
 await action('판매자 영상 받기',async()=>{
  const result=await request<{errors:{error:string}[]}>('/api/collect/seller/download',{projectId:p.id,ids:[attachTarget.id]});
  if(result.errors.length)throw Error(result.errors[0].error);
  await updateBasket(p.id,"add",[attachTarget.id]);
  setAttachTarget(null);setMessage('장바구니에 담았습니다. 다운로드가 끝나면 편집할 수 있습니다.');
 });
}
async function attachFile(file:File|undefined){if(!p||!attachTarget||!file)return;await action('출처 소재 연결',async()=>{const item:Item=await upload(p.id,file,attachTarget.id);await updateBasket(p.id,"add",[item.id]);setAttachTarget(null);setMessage('출처와 원본 파일을 동일한 후보에 연결했습니다.')});if(attachRef.current)attachRef.current.value=''}
async function updateBasket(projectId:string,operation:'add'|'remove'|'earlier',ids:string[]){
 const saved=await request<string[]>('/api/projects/'+projectId+'/basket',{operation,ids});
 if(activeProject.current===projectId)setSelected(saved);
 setProjects(list=>list.map(x=>x.id===projectId?{...x,basket:saved}:x));
}
function moveSelected(index:number){
 if(p&&index>0)void action('장바구니 순서 저장',()=>updateBasket(p.id,'earlier',[selected[index]]));
}
async function saveSelection(auto=false){
 if(!p)return;
 await action(auto?'편집 구성 중':'장바구니 저장',async()=>{
  const readyIds=selectedItems.filter(i=>i.local_path).map(i=>i.id);
  if(!readyIds.length)throw Error('장바구니에 편집 가능한 파일을 연결하세요.');
  await request('/api/board/'+p.id+'/select',{ids:readyIds});
  if(!auto){setPage(3);return;}
  let lines=(script||starter(p.title)).split('\n'),sceneItems:string[]=[];
  if(aiAvailable){
   const plan=await request<{lines:string[];sceneItems:string[]}>('/api/ai/cart-plan',{projectId:p.id,ids:readyIds,provider,slot:keySlot,confirmed:true});
   lines=plan.lines;sceneItems=plan.sceneItems;
  }
  const text=lines.join('\n');
  await request('/api/projects/'+p.id+'/script',{text,voiceMode:'none'});
  await request('/api/projects/'+p.id+'/timeline',{...editOptions(true),sceneItems});
  setScript(text);setVoice('none');setSceneAssignments(Object.fromEntries(sceneItems.map((id,i)=>[i,id])));
  setEditDirty(false);setPage(4);await request('/api/export/'+p.id,{kind:'mp4'});
  setMessage(aiAvailable?'AI가 정한 소재 순서와 자막으로 렌더합니다.':'템플릿 편집으로 렌더합니다.');
 });
}
function toggle(id:string){
 if(p)void action('장바구니 저장',()=>updateBasket(p.id,selected.includes(id)?'remove':'add',[id]));
}
const sceneItems=p?.selection.items.length?p.selection.items:selectedItems;
const clip=p?.timeline?.tracks.find(t=>t.kind==='text')?.clips[previewIndex];
const previewItem=sceneItems?.find(x=>x.id===sceneAssignments[previewIndex])||sceneItems?.[previewIndex%Math.max(1,sceneItems.length)];
const resultPage=page==='production'||page==='famous';
const resultProjects=projects.filter(item=>(item.render||item.previousRender)&&item.production&&(item.production.mode==='famous')===(page==='famous'));
const resultProject=resultPage?(resultProjects.find(item=>item.id===resultIds[String(page)])||resultProjects[0]):undefined;
useEffect(()=>{
  setResultSrc('');setResultInfo(null);
  if(!resultProject)return;
  let live=true;
  const version=resultVersion?.project===resultProject.id?'/'+resultVersion.id:'';
  void request<{path:string;version:string;latest?:string;versions:{id:string;at:string}[]}>('/api/projects/'+resultProject.id+'/preview'+version)
    .then(result=>{if(live){setResultSrc(connection.origin+result.path);setResultInfo(result)}}).catch(()=>{});
  return()=>{live=false}
},[resultProject?.id,resultProject?.render?.path,resultProject?.previousRender?.path,resultVersion]);
function chooseResult(id:string,showSchedule=false){
  setResultVersion(null);setResultIds(old=>({...old,[String(page)]:id}));
  setScheduleId(showSchedule?id:'');
}
function openSchedule(project:Project){
  const destination=project.production?.mode==='famous'?'famous':'production';
  setResultVersion(null);setResultIds(old=>({...old,[destination]:project.id}));setScheduleId(project.id);go(destination);
}
function go(n:number|string){if(typeof n==='number'&&!p){void newEpisode();return}setTrendTopic('');setPage(n);setError('');setMessage('')}
function next(n:number){go(n)}
function panelHead(n:number,desc:string){return <div className="screen-head"><div><div className="eyebrow">STEP {String(n).padStart(2,'0')} / 06</div><h1>{steps[n-1]}</h1><p>{desc}</p></div><span className="tag"> {p?fmt(p.project_no):''} · {p?.stageLabel}</span></div>}
const renderPath=p?.render?.path;
const scriptLines=script.split('\n').map(x=>x.trim()).filter(Boolean);
const visibleProjects=projects.filter(x=>(stateFilter==='전체'||stateFilter==='진행 중'&&!x.render&&x.stage!=='DONE'||stateFilter==='완성·끝'&&!!x.render||stateFilter==='막힘'&&errors.some(y=>y.p.id===x.id))&&(x.title.includes(search)||fmt(x.project_no).includes(search))).sort((a,b)=>homeSort==='recent'?b.updated_at.localeCompare(a.updated_at):homeSort==='stage'?stepFor(b)-stepFor(a):b.project_no-a.project_no);
const boardItems=sortItems((p?.items||[]).filter(x=>(p?.productReference?.kind!=='product'||x.url!==p.productReference.sourceUrl||x.local_path||selected.includes(x.id))&&(!x.metadata?.searchSession||x.metadata.searchSession===p?.board?.id||selected.includes(x.id))&&(filter==='전체'||x.platform===filter)&&(!hideUsed||!x.used_by?.length||selected.includes(x.id))),sortMode,queries);
const materialCount=p?.selection.items.filter(x=>x.local_path).length||0,materialTotal=p?.selection.items.length||0;
const materialBanner=<div className={'mat-banner '+(materialCount===0?'empty':'')}><span className="lb">{materialCount===materialTotal&&materialTotal?'✓ 소재 준비 완료':'⏳ 소재 준비'} · {materialCount}/{materialTotal}개</span><div className="bar"><i style={{width:(materialTotal?materialCount/materialTotal*100:0)+'%'}}/></div><span className="note">{materialCount===materialTotal&&materialTotal?'편집에 사용할 수 있어요':'로컬 원본을 연결하세요'}</span><button className="btn xs" style={{marginLeft:'auto'}} onClick={()=>go(2)}>②에서 보기</button></div>;
function head(n:number,desc:string,actions:React.ReactNode){return <div className="work-head"><div><div className="t">{['①','②','③','④','⑤','⑥'][n-1]} {steps[n-1]} <span className="step-badge">STEP {n}</span></div><div className="s">{desc}</div></div><div className="actions">{actions}</div></div>}
function loadEdit(x:Project){const e={...readPreset(),...(x.timeline?.presets?.edit||{})};setSeconds(e.secondsPerLine);setFontSize(e.fontSize);setSubtitleY(e.subtitleY);setOutline(e.outline);setSubColor(e.color);setTitleColor(e.titleColor);setTitle1(e.title1||x.timeline?.meta?.titleLines?.[0]||'');setTitle2(e.title2||x.timeline?.meta?.titleLines?.[1]||'');setAdLabel(e.adLabel);setFit(e.fit);setSubtitleBox(e.subtitleBox);const a:Record<number,string>={};x.timeline?.tracks.find(t=>t.kind==='video')?.clips.forEach((c,i)=>{const it=x.selection.items.find(j=>j.local_path===c.source?.path);if(it)a[i]=it.id});setSceneAssignments(a);setEditDirty(false)}
function editOptions(auto=false):Edit{return {secondsPerLine:seconds,fontSize,subtitleY,outline,color:subColor,titleColor,title1,title2,adLabel,fit,subtitleBox,sceneItems:auto?[]:scriptLines.map((_,i)=>sceneAssignments[i]||'')}}
async function saveScript(){if(!p)return;await action('대본·음성 저장',async()=>{await request('/api/projects/'+p.id+'/script',{text:script,voiceMode:voice});setEditDirty(true);go(4)})}
async function generateTimeline(){if(!p)return;await action('장면·대본 자동 맞추기',async()=>{if(p.script?.text!==script||p.script?.voiceMode!==voice)await request('/api/projects/'+p.id+'/script',{text:script,voiceMode:voice});await request('/api/projects/'+p.id+'/timeline',editOptions());setEditDirty(false);setMessage('타임라인과 편집 옵션을 적용했습니다.')})}
async function renderVideo(){if(!p)return;await action('렌더 요청',async()=>{await request('/api/export/'+p.id,{kind:'mp4'});setMessage('렌더 대기열 등록 완료')})}
async function saveMeta(){if(!p)return;await action('문구 저장',async()=>{await request('/api/projects/'+p.id+'/seo',{title:metaTitle,description,hashtags:tags,pinnedComment});go(6)})}
function platformCopy(i:number,saved=false){const t=saved?p?.seo?.title||'':metaTitle,d=saved?p?.seo?.description||'':description,h=saved?p?.seo?.hashtags.join(' ')||'':tags;return i===0?[t,d,h].join('\n\n'):[t,d,h].filter(Boolean).join('\n')}
async function generateAI(kind:'queries'|'script'|'seo'){if(!p)return;await action('AI 생성',async()=>{try{const a=await request<{result:{ko?:string;zh?:string;en?:string;lines?:string[];titleLines?:string[];hooks?:string[];titles?:string[];description?:string;hashtags?:string[];pinnedComment?:string};status:AIStatus}>('/api/ai/generate',{kind,provider,slot:keySlot,data:{product:p.title,facts,script,language,tone,duration:String(goalDuration)}});setAiStatus(a.status);const r=a.result;if(kind==='queries')setQueries({ko:r.ko||'',zh:r.zh||'',en:r.en||''});else if(kind==='script'){setScript(r.lines?.join('\n')||'');setTitle1(r.titleLines?.[0]||'');setTitle2(r.titleLines?.[1]||'');setHooks(r.hooks||[]);setEditDirty(true)}else{setTitleSuggestions(r.titles||[]);setDescription(r.description||'');setTags(r.hashtags?.join(' ')||'');setPinnedComment(r.pinnedComment||'')}setMessage('AI 초안 생성 완료 · 사실과 문구를 확인하고 저장하세요.')}finally{setAiStatus(await request('/api/ai/keys'))}})}
async function saveYoutubeKey(key:string){await action(key?'YouTube 검색 키 설정':'YouTube 검색 키 해제',async()=>{
  setYoutubeStatus(await request('/api/collect/youtube/key',{key}));
  setYoutubeKey('');
  setCaps(await request('/api/collect/capabilities'));
});}
function clearConnectionTest(id:string){
 setConnectionTests(previous=>{
   const next={...previous};
   delete next[id];
   return next;
 });
}
async function runConnectionTest(id:string,run:()=>Promise<string>){
 if(activeConnectionTest.current||busy)return;
 activeConnectionTest.current=true;
 setError('');
 setMessage('');
 setConnectionTests(previous=>({...previous,[id]:{state:'pending',message:'연결 테스트 중…'}}));
 try{
   const message=await run();
   setConnectionTests(previous=>({...previous,[id]:{state:'ok',message}}));
 }catch(error){
   const message=error instanceof Error?error.message:String(error);
   setConnectionTests(previous=>({...previous,[id]:{state:'error',message}}));
 }finally{activeConnectionTest.current=false;}
}
async function testAI(provider:'gemini'|'codex',slot:number){
 await runConnectionTest(provider==='gemini'?'gemini-'+slot:'codex',async()=>{
   try{
     const tested=await request<{status:AIStatus}>('/api/ai/generate',{kind:'test',provider,slot,data:{}});
     setAiStatus(tested.status);
     const model=provider==='gemini'?tested.status.gemini.find(key=>key.slot===slot)?.model:undefined;
     return provider==='gemini'?'생성 테스트 성공'+(model?' · '+model:''):'Codex CLI 연결 테스트 성공';
   }catch(error){
     try{setAiStatus(await request<AIStatus>('/api/ai/keys'));}catch{}
     throw error;
   }
 });
}
async function testGeminiKey(slot:number){
 await runConnectionTest('gemini-'+slot,async()=>{
   const signal=AbortSignal.timeout(7000);
   try{
     await request('/api/ai/gemini/test',{slot},signal);
   }catch(error){
     if(signal.aborted)throw Error('Gemini 키 확인 · 7초 안에 응답을 받지 못했습니다.');
     throw error;
   }
   return '키 연결 확인 · Google 모델 목록 응답 성공';
 });
}
useEffect(()=>{workRef.current?.scrollTo(0,0)},[page,pid]);
useEffect(()=>{let live=true,o='';setThumbUrl('');if(p?.render?.thumbnail)blob('/api/projects/'+p.id+'/thumbnail').then(b=>{o=URL.createObjectURL(b);if(live)setThumbUrl(o);else URL.revokeObjectURL(o)}).catch(()=>{});return()=>{live=false;if(o)URL.revokeObjectURL(o)}},[p?.id,p?.render?.thumbnail]);
useEffect(()=>{let live=true,o='';setVoiceUrl('');if(p?.script?.voicePath)blob('/api/projects/'+p.id+'/voice').then(b=>{o=URL.createObjectURL(b);if(live)setVoiceUrl(o);else URL.revokeObjectURL(o)}).catch(()=>{});return()=>{live=false;if(o)URL.revokeObjectURL(o)}},[p?.id,p?.script?.voicePath,p?.script?.createdAt]);

return <div className={"app "+(page===2?"results-layout":page===1?"entry-layout":"")}><header className="topbar"><div className="brand"><div className="logo">🛒</div><span className="name">Isom Studio</span><span className="sub">쇼츠 자동화</span><span className="ver">v0.23.3</span></div><button className="ep-chip" onClick={()=>go('home')}><span className="no">{p?fmt(p.project_no):'편 작업'}</span><span className="ttl">{p?.title||'작업 공간'}</span><span className="caret">▾</span></button><button className="btn-new" disabled={!ready||!!busy} onClick={newEpisode}>✚ 새로 시작</button><div className="spacer"/><button className={'pill '+(aiCount?'ai':'')} onClick={()=>go('settings')}><i className={'dot '+(aiCount?'g':'r')}/>AI {aiCount?'설정됨':'미연결'} · <b>키 {aiCount}개</b></button><span className="pill"><i className={'dot '+(ready?'g':'o')}/>엔진 {ready?'연결':'대기'}</span><span className="pill login-pill"><i className="dot o"/>로그인 미확인</span>{errors.length>0&&<button className="pill warn" onClick={()=>setShowInbox(!showInbox)}>⚠ 확인 필요 {errors.length}</button>}<div className="theme-seg">{[['dark','다크'],['light','화이트'],['midnight','미드나잇']].map(([v,l])=><button key={v} className={'tchip '+(theme===v?'on':'')} data-theme-set={v} onClick={()=>setTheme(v)}><span className="sw1"/>{l}</button>)}</div><span className="lang">🇰🇷 한국어</span><button className="icon-btn" title="설정" onClick={()=>go('settings')}>⚙️</button></header>
{showInbox&&<div className="live-inbox panel"><div className="panel-h"><b>⚠ 확인 필요</b><button className="btn xs" onClick={()=>setShowInbox(false)}>닫기</button></div><div className="panel-b stack">{errors.map(({p:x,j})=><button className="btn" key={j.id} onClick={()=>{load(x,j.kind.startsWith('collect.')?2:4);setShowInbox(false)}}>{fmt(x.project_no)} · {j.error}</button>)}</div></div>}
<div className="main"><aside className="sidebar"><div className="side-menu"><div className="side-brand"><span className="name">Isom Studio</span><span className="sub">· 쇼츠 자동화</span><span className="v">v0.23.3</span></div><button className={'nav '+(page==='home'?'on':'')} onClick={()=>go('home')}><span className="ico">🏠</span><span className="lbl">편 작업 홈</span><span className="tag n">{projects.length}</span></button><div className="nav-sec">만들기 순서</div>{steps.map((s,i)=>{const n=i+1,style=p?(n<stepFor(p)?'done':n===stepFor(p)?'cur':'lock'):'lock';return <button key={s} className={'nav '+style+' '+(page===n?'on':'')} onClick={()=>go(n)}><span className="stepno">{n}</span><span className="lbl">{s}</span>{style==='done'?<span className="chk">✓</span>:style==='cur'?<span className="st-tag cur">진행</span>:<span className="r">대기</span>}</button>})}<div className="nav-sep"/><div className="nav-sec">유틸 · 부가</div>{[['production','🎬','쇼츠 자동 제작'],['famous','★','바이럴 쇼츠 자동생성'],['popular','⌕','인기 검색어'],['stats','📊','내 성과'],['settings','⚙️','설정']].map(([k,ic,l])=><button key={k} className={'nav '+(page===k?'on':'')} onClick={()=>go(k)}><span className="ico">{ic}</span><span className="lbl">{l}</span>{k==='settings'?<span className="r">{aiCount}/5</span>:k==='stats'?<span className="tag n">{projects.length}</span>:null}</button>)}<div className="side-foot"><div className="feedback">● 로컬 데이터 자동 저장</div><div className="ver-block"><span><b>v0.23.3</b> · MVP</span><span className="tag b">preview</span></div></div></div>{ready&&<ActivityPanel projects={projects} openSettings={platform=>{setPlatformFocus(platform);go('settings');setTimeout(()=>document.getElementById('platform-settings')?.scrollIntoView({block:'nearest'}),50)}}/>}</aside>
<section className="work"><div className="work-scroll" ref={workRef}>
{(error||busy||message)&&<div className={'live-notice '+(error?'bad':busy?'':'good')} role={error?'alert':'status'}><span>{error?'⚠ ':busy?'◌ ':'✓ '}{error||busy||message}{busy?'…':''}</span><button className="btn xs ghost" onClick={()=>{setError('');setMessage('')}}>✕</button></div>}
{page==='home'&&<div className="screen on"><div className="work-head"><div><div className="t">편 작업 <span className="tag n">{projects.length}편</span></div><div className="s">편 번호는 발급 순서예요. 카드를 누르면 그 편의 지금 단계로 갑니다.</div></div><div className="actions"><button className="btn sm primary" onClick={newEpisode} disabled={!ready||!!busy}>✚ 새 편</button></div></div><div className="home-filter">{[['전체',projects.length],['진행 중',projects.filter(x=>x.stage!=='DONE'&&!x.render).length],['완성·끝',projects.filter(x=>x.render).length],['막힘',errors.length]].map(([v,c])=><button key={v} className={'chip '+(stateFilter===v?'on':'')} onClick={()=>setStateFilter(String(v))}>{v}<span className="c">{c}</span></button>)}<div className="spacer"/><div className="search">🔍 <input placeholder="편 이름·번호 검색" value={search} onChange={e=>setSearch(e.target.value)}/></div><select className="in mini-select" value={homeSort} onChange={e=>setHomeSort(e.target.value)}><option value="number">최신 번호</option><option value="recent">최근 수정</option><option value="stage">단계 빠른 순</option></select></div>{errors.length>0&&<div className="banner"><span>⛔ 막힌 편 <b>{errors.length}</b> — 확인이 필요합니다.</span><button className="btn xs" onClick={()=>setStateFilter('막힘')}>보기</button></div>}<div className="body-pad"><div className="panel soft sample-banner"><div><span className="tag o">빠른 체험</span> <b>처음이라면 샘플 편으로 시작하세요</b><p className="tiny muted">직접 만든 테스트 소재 3장 · 외부 연결 없이 MP4까지 확인</p></div><button className="btn sm primary" disabled={!projects.some(x=>x.sample)} onClick={()=>{const x=projects.find(a=>a.sample);if(x)load(x,2)}}>샘플 열기 →</button></div></div><div className="grid-cards">{visibleProjects.map(x=>{const st=x.stage==='DONE'?7:Number(x.stage.slice(2)),blocked=errors.some(y=>y.p.id===x.id);return <button key={x.id} className={'ep-card '+(x.id===pid?'sel':'')} onClick={()=>load(x)}><div className="top"><span className="no">{String(x.project_no).padStart(3,'0')}</span>{x.sample===1?<span className="tag b">샘플</span>:x.render?<span className="tag g">완성</span>:blocked?<span className="tag rd">막힘</span>:x.id===pid?<span className="tag o">현재</span>:null}<span className="thumb">{x.items.some(i=>i.local_path)?<Media p={x} item={x.items.find(i=>i.local_path)}/>:<>📦</>}</span></div><div className="nm" title={x.title}>{x.title}</div><div className="bars">{stateLabels.map((_,i)=><i key={i} className={x.stage==='DONE'||i+1<st?'d':i+1===st?blocked?'b':'c':''}/>)}</div><div className="foot"><span className={'st '+(blocked?'block':'')}>{x.stageLabel}</span><span className={'tag '+(x.render?'g':'n')}>{x.render?'렌더 완료':st+'/7'}</span><span className="tm">{relativeTime(x.updated_at)}</span></div><div className="meta">소재 {x.items.length}개 · 대본 {x.script?.text.split('\n').length||0}문장</div></button>})}<button className="ep-card new-episode" onClick={newEpisode}><span>＋</span> 새로운 편 만들기</button></div><div className="body-pad"><Panel title="작업 현황" right={<span className="tiny muted">실제 저장 데이터 기준</span>}><div className="stage-summary">{stateLabels.map((s,i)=><div key={s} className="stage-stat"><span>{String(i+1).padStart(2,'0')} · {s}</span><b>{projects.filter(x=>x.stage==='ST'+(i+1)).length}</b></div>)}</div></Panel></div></div>}
{page===1&&<div className="screen on simple-start">
  <div className="work-head"><div><h1>링크 넣기</h1><p>상품명이나 영상 링크로 비슷한 제품 영상을 찾으세요.</p></div></div>
  <div className="body-pad"><section className="start-card accent">
    <div className="sc-b stack"><label className="fl" htmlFor="product-input">상품명 또는 링크</label>
    <textarea id="product-input" className="in" rows={4} value={url} disabled={!!busy} placeholder={'예: 우주선 장난감 또는 상품·영상 공유 링크'} onChange={e=>{setUrl(e.target.value);setTitle('');setLinkHint('');setYoutubeConsent('')}}/>
    <div className="compact-row"><button className="btn sm" onClick={()=>referenceInput.current?.click()}>내 영상 선택</button>
    {referenceFile&&<button className="btn xs" onClick={()=>{setReferenceFile(null);setReferenceAsset('');setAnalyzeFrames(false)}}>{referenceFile.name} ×</button>}</div>
    <input ref={referenceInput} hidden type="file" aria-label="분석할 PC 영상" accept=".mp4,.mov,.webm,.mkv" onChange={e=>{setReferenceFile(e.target.files?.[0]||null);setReferenceAsset('');setAnalyzeFrames(false);e.target.value=''}}/>
    <div className="fl">검색할 사이트</div><div className="srcpick">{sources.map(s=><button key={s} className={'chip '+(sourceChoice.includes(s)?'sel':'')} aria-pressed={sourceChoice.includes(s)} disabled={!!busy} onClick={()=>setSourceChoice(a=>a.includes(s)?a.filter(x=>x!==s):[...a,s])}>{s==='인스타'?'인스타그램':s}</button>)}</div>
    {aiAvailable&&<label><input type="checkbox" checked={aiAtStart} onChange={e=>setAiAtStart(e.target.checked)}/> AI로 해외 검색어 만들기</label>}
    {youtubeLink&&geminiReady&&<label><input type="checkbox" checked={youtubeConsent===primaryLink} onChange={e=>setYoutubeConsent(e.target.checked?primaryLink:'')}/> Gemini에 공개 영상을 보내 제품 식별</label>}
    {referenceFile&&aiAvailable&&<label><input type="checkbox" checked={analyzeFrames} onChange={e=>setAnalyzeFrames(e.target.checked)}/> {provider}에 영상 장면을 보내 제품 식별</label>}
    {linkHint&&<div className="stack"><div className="tiny muted" role="status">{linkHint}</div><input aria-label="확인한 상품명" className="in" placeholder="원본에 나온 상품명" value={title==='새 편'?'':title} onChange={e=>setTitle(e.target.value)}/>{Boolean(url.match(/https?:\/\/[^\s]+/i))&&<div className="compact-row"><button className="btn xs" onClick={()=>void openExternal(url.match(/https?:\/\/[^\s]+/i)?.[0]||'')}>원본 탭 열기</button><button className="btn xs" onClick={()=>startDiscovery(true)}>상품 다시 읽기</button></div>}</div>}
    </div><div className="sc-f"><span className="tiny muted">검색 창에서 처음 한 번 로그인하세요.</span>
    <button className="btn primary" disabled={!!busy||!ready||!sourceChoice.length||(!url.trim()&&!referenceFile)} onClick={()=>void startDiscovery()}>영상 찾기 →</button></div>
  </section></div></div>}
{p&&page===2&&<div className="screen on simple-results">
  <div className="work-head"><div><h1>비슷한 제품</h1><p>{p.title}</p></div><button className="btn sm" onClick={()=>go(1)}>검색 조건 변경</button></div>
  <div className="body-pad"><div className="search-progress">{p.board?.sources.filter(s=>sources.includes(s.platform)).map(s=><button key={s.platform} className={'chip '+(filter===s.platform?'sel':'')} title={s.error||s.query} onClick={()=>setFilter(filter===s.platform?'전체':s.platform)}>{s.platform==='인스타'?'인스타그램':s.platform} · {s.state==='ok'?s.count+'개':sourceStates[s.state]||s.state}</button>)}
  {p.board?.sources.some(s=>s.mode==='browser'&&activeSearchStates.includes(s.state))&&<button className="btn xs" onClick={()=>action('검색 종료',async()=>{await request('/api/collect/browser/stop',{projectId:p.id,sessionId:p.board?.id})})}>검색 종료</button>}</div>
  {p.board?.sources.filter(s=>s.mode==='browser'&&['network','empty','closed','failed','interrupted','login_timeout'].includes(s.state)).map(s=>
   <div className="site-retry" key={s.platform}><span><b>{s.platform==='인스타'?'인스타그램':s.platform}</b> · {s.error||sourceStates[s.state]}</span>
   <button className="btn xs" disabled={!!busy} aria-label={s.platform+'만 다시 검색'} onClick={()=>retrySite(s.platform)}>다시 검색</button><button className="btn xs ghost" onClick={()=>void openExternal(s.searchUrl)}>사이트 열기 ↗</button></div>)}
  {p.productReference?.kind==='product'&&p.productReference.state==='resolved'&&<section className="panel soft reference-summary">
  <b>기준 상품 · {p.productReference.title}</b>
  <small>{[p.productReference.method==='browser'?'브라우저 상세 페이지':'공개 상세 페이지',p.productReference.productId&&'상품 '+p.productReference.productId,p.productReference.itemId&&'옵션 '+p.productReference.itemId,p.productReference.brand,p.productReference.model].filter(Boolean).join(' · ')}</small>
  {p.productReference.resolvedUrl&&<button className="btn xs" onClick={()=>void openExternal(p.productReference?.resolvedUrl||'')}>상품 상세 열기 ↗</button>}
  </section>}
  {p.referenceNote&&<small>{p.referenceNote}</small>}
  <SearchWorkspace key={p.id} projectId={p.id} number={p.project_no} title={p.title} items={p.items} api={request} refresh={refresh} open={openExternal} manualOnly/>
  </div>
{p.production?.mode==='famous'&&<div className="body-pad">
  <p className="tiny muted">찾은 후보의 편집용 영상 파일을 연결한 뒤 바이럴 쇼츠 자동생성 메뉴에서 제작을 이어가세요.</p>
  <button className="btn sm" onClick={()=>go('famous')}>바이럴 쇼츠 자동생성으로 돌아가기</button>
</div>}
<div className="board live-board">{boardItems.map(item=>{
const match=p.productReference?productMatch(item,p.productReference,p.board?.queries||queries):null;
return <article key={item.id} className={'vcard asset-card '+(selected.includes(item.id)?'picked':'')}><button className="vcard-select" disabled={!!busy} onClick={()=>toggle(item.id)}><div className="ph"><Media p={p} item={item}/><span className="ck">{selected.includes(item.id)?'✓':''}</span><span className="pl">{item.platform}</span>{item.metadata?.duration!=null&&<span className="dur">{Math.floor(item.metadata.duration/60)}:{String(item.metadata.duration%60).padStart(2,'0')}</span>}{!!item.used_by?.length&&<span className="reuse">{item.used_by.length}번 사용함</span>}</div><div className="info"><div className="tt">{item.title}</div>{item.metadata?.sellerVideo&&<span className="tag b seller-card-tag">상품 페이지 영상 후보</span>}{match&&<small className="product-match" title={match.reason}>{match.label} · {match.reason}</small>}<div className="mt"><span className="l">♥ {metricText(item.metadata?.likes)}</span><span>▶ {metricText(item.metadata?.views)}</span><span className="dt">{item.local_path?'준비됨':item.metadata?.downloadable?'받기 가능':'파일 필요'}</span></div></div></button><div className="candidate-actions">{item.url&&<button className="btn xs ghost" onClick={()=>void openExternal(item.url)}>출처 ↗</button>}{!item.metadata?.sellerVideo&&!item.local_path&&supportedLink(item.url)&&<button className="btn xs" disabled={!!busy} onClick={()=>scanSource(item.url)}>판매자 영상 찾기</button>}{item.url&&!item.local_path&&<button className="btn xs" onClick={()=>{setAttachTarget(item)}}>＋ 파일 연결</button>}{item.local_path&&<span className="tag g">편집 가능</span>}{item.metadata?.sellerVideo&&!item.local_path&&<button className="btn xs green" onClick={()=>{setAttachTarget(item)}}>담고 받기</button>}</div></article>})}{!boardItems.length&&<div className="empty-board"><span>🔎</span><b>선택할 후보가 아직 없어요</b><span className="tiny muted">열린 검색 탭을 확인하세요. 로그인이 끝나고 검색 결과가 보이면 후보가 여기에 표시됩니다.</span><button className="btn sm" onClick={()=>inputRef.current?.click()}>＋ 소재 가져오기</button></div>}</div></div>}
{p&&page===3&&<div className="screen on">{head(3,'한 줄 = 자막 한 줄 = 문장 하나. 이 규칙이 ④의 컷까지 정합니다.',<><button className="btn sm" disabled={!aiAvailable||!!busy} onClick={()=>generateAI('script')}>✨ AI 대본 다시</button><button className="btn sm primary" disabled={!script.trim()||!!busy} onClick={saveScript}>다음: 자동 편집 →</button></>)}<div className="body-pad">{materialBanner}<div className="panel soft slim-banner"><span className="tag o">영상 없이</span><span>제품 이름만으로 대본·음성 작성</span><span className="spacer"/><button className="btn sm" disabled={!aiAvailable||!!busy} onClick={()=>generateAI('script')}>AI 대본 쓰기</button><button className="btn sm" onClick={()=>setScript(starter(p.title))}>템플릿</button></div><div className="s3-grid"><div className="stack"><Panel title="대본 기본 설정"><div className="query-row"><Field label="영상 언어"><select className="in" value={language} onChange={e=>setLanguage(e.target.value)}>{['한국어','English','中文','日本語'].map(v=><option key={v}>{v}</option>)}</select></Field><Field label="톤"><select className="in" value={tone} onChange={e=>setTone(e.target.value)}>{['정보형','리뷰형','재미형','긴급형'].map(v=><option key={v}>{v}</option>)}</select></Field><Field label="목표 길이"><select className="in" value={goalDuration} onChange={e=>setGoalDuration(Number(e.target.value))}>{[15,22,30,45].map(v=><option key={v} value={v}>{v}초</option>)}</select></Field></div><Field label="확인한 상품 특징 (AI 생성에 사용)"><textarea className="in" rows={2} value={facts} onChange={e=>setFacts(e.target.value)} placeholder="실제 확인한 상품 사양·특징만 입력"/></Field></Panel><Panel title="제목 2줄 · 강조색" right={<span className="tiny muted">영상 상단 오버레이</span>}><div className="stack"><Field label="상단 제목 1줄"><input className="in" value={title1} onChange={e=>{setTitle1(e.target.value);setEditDirty(true)}}/></Field><Field label="상단 제목 2줄 (강조색)"><input className="in" style={{color:titleColor}} value={title2} onChange={e=>{setTitle2(e.target.value);setEditDirty(true)}}/></Field><div className="compact-row"><span className="tiny muted">색상</span><input type="color" value={titleColor} onChange={e=>{setTitleColor(e.target.value);setEditDirty(true)}}/><Switch value={adLabel} onChange={v=>{setAdLabel(v);setEditDirty(true)}}/><span className="tiny muted">(광고) 표시</span></div></div></Panel><Panel title="📝 대본" right={<button className="btn xs" onClick={()=>void navigator.clipboard.writeText(script)}>복사</button>}><div className="hook-row">{hooks.map((h,i)=><button key={i} className="chip" onClick={()=>setScript([h,...script.split('\n').slice(1)].join('\n'))}>{h}</button>)}</div><textarea className="in script-textarea" rows={9} value={script} onChange={e=>{setScript(e.target.value);setEditDirty(true)}}/><div className="counter" style={{marginTop:6}}>{scriptLines.length}문장 · <b>{script.length}자</b> · 예상 <b>{(scriptLines.length*seconds).toFixed(1)}초</b></div></Panel></div><div className="stack"><Panel title="🎙 목소리·음성" right={<span className={'tag '+(p.script?.voicePath?'g':'n')}>{p.script?.voicePath?'음성 있음':'대기'}</span>}><div className="tts-row"><label><input type="radio" checked={voice==='none'} onChange={()=>setVoice('none')}/> 자막 전용</label><label><input type="radio" checked={voice==='sapi'} onChange={()=>setVoice('sapi')}/> Windows 한국어 음성</label>{p.production?.ttsProvider==='typecast'&&<label><input type="radio" checked={voice==='typecast'} onChange={()=>setVoice('typecast')}/> 타입캐스트</label>}</div><p className="tiny muted" style={{margin:'9px 0'}}>{voice==='typecast'?'이 편에서 선택한 타입캐스트 음성으로 생성합니다.':'설치된 한국어 음성으로 생성합니다.'}</p>{voiceUrl&&<audio className="voice-player" controls src={voiceUrl}/>}<button className="btn sm green wide" disabled={!script.trim()||!!busy} onClick={()=>action('대본·음성 저장',async()=>{await request('/api/projects/'+p.id+'/script',{text:script,voiceMode:voice});setMessage('대본·음성 저장 완료')})}>음성·대본 저장</button></Panel><Panel title="자막 타이밍" right={<span className="tag n">{scriptLines.length}문장</span>}><div className="timeline-list">{scriptLines.map((line,i)=><div className="tl-row" key={i}><span className="t">{(i*seconds).toFixed(1)}–{((i+1)*seconds).toFixed(1)}s</span><span>{line}</span></div>)}</div><p className="tiny muted" style={{marginTop:8}}>예상 길이 · 음성 생성 시 실제 음성 길이 기준</p></Panel><Panel title="연결 상태"><div className="compact-row"><span className={'dot '+(aiAvailable?'g':'o')}/>{aiAvailable?'AI 제공자 설정됨':'AI 연결 전'}<span className="spacer"/><button className="btn xs" onClick={()=>go('settings')}>설정</button></div></Panel></div></div></div></div>}

{p&&page===4&&p.production?.mode==='famous'&&p.production.ranked?.length===4&&p.timeline&&
  <div className="screen on">{head(4,'순위 자막의 위치와 원본 글자 블러를 편집할 수 있습니다.',<button className="btn sm" onClick={()=>go('famous')}>제작물 보관함</button>)}
    <div className="body-pad"><ProjectMusic key={p.id} projectId={p.id} request={request} refresh={refresh}/><RankEditor key={p.id} projectId={p.id} request={request} refresh={refresh} renderPath={p.render?.path}
      readVideo={id=>blob('/api/projects/'+p.id+'/render-version/'+id)}/></div></div>}
{p&&page===4&&!(p.production?.mode==='famous'&&p.production.ranked?.length===4&&p.timeline)&&<div className="screen on">{head(4,'문장별로 소재를 바꾸고 원본의 사용 구간을 확인하세요.',<><button className="btn sm" disabled={!p.script||!!busy||!p.selection.items.length} onClick={generateTimeline}>🔁 장면·대본 자동 맞추기</button><button className="btn sm primary" disabled={!p.timeline||!!busy||!!currentJob||editDirty} onClick={renderVideo}>🎬 최종 영상 렌더</button></>)}<div className="body-pad">{materialBanner}{p.timeline&&<ProjectMusic key={p.id} projectId={p.id} request={request} refresh={refresh}/>}<div className="panel soft slim-banner"><span className={'dot '+(currentJob?'o':p.render?'g':'o')}/><span style={{color:'var(--orange-tx)'}}>{currentJob?'최종 영상 렌더링':p.render?'최종 영상 렌더 완료':p.timeline?'장면 매칭 완료':'장면 매칭 준비'}</span><div className="inline-progress"><i style={{width:currentJob?Math.round(currentJob.progress*100)+'%':p.timeline?'100%':'0%'}}/></div><span className="tiny muted">{p.timeline?.duration.toFixed(1)||'0.0'}초 · 1080×1920 · 30fps</span></div><div className="match-list">{scriptLines.map((line,i)=>{const t=p.timeline?.tracks.find(x=>x.kind==='text')?.clips[i],source=p.timeline?.tracks.find(x=>x.kind==='video')?.clips[i]?.source,it=p.selection.items.find(x=>x.id===sceneAssignments[i])||p.selection.items[i%Math.max(1,p.selection.items.length)];return <div className={'mcard '+(i===previewIndex?'cur':'')} key={i}><button className="txt line-pick" onClick={()=>{setPreviewIndex(i);setPlayingFinal(false)}}><div className="s">문장 {i+1} · {t?t.start.toFixed(1)+'~'+(t.start+t.duration).toFixed(1):(i*seconds).toFixed(1)+'~'+((i+1)*seconds).toFixed(1)}s</div><div className="q">{line}{i===0&&<span className="tm">★ 대표 영상</span>}</div></button><div className="clips"><span className="clip"><span className="cb">{it&&<Media p={p} item={it}/>}</span><span className="cd">{(t?.duration||seconds).toFixed(1)}s</span></span>{!editDirty&&it?.kind==='video'&&source?.path===it.local_path&&<span className="tiny muted">원본 {(source.in??0).toFixed(1)}초부터</span>}<select aria-label={'문장 '+(i+1)+' 소재'} className="in scene-choice" value={sceneAssignments[i]||it?.id||''} onChange={e=>{setSceneAssignments(a=>({...a,[i]:e.target.value}));setEditDirty(true)}}>{p.selection.items.map(s=><option key={s.id} value={s.id}>{s.title}</option>)}</select></div></div>})}</div>
<Panel title={<>⚙️ 편집 옵션 <span className="tag n">실제 렌더 반영</span></>} right={<><button className="btn xs" onClick={()=>setShowAdvanced(!showAdvanced)}>고급</button><button className="btn xs green" onClick={()=>{localStorage.setItem('isom.editPreset',JSON.stringify(editOptions()));setMessage('다음 편에 편집 설정을 저장했습니다.')}}>다음 영상에도 이 설정으로 ✓</button></>}><div className="opt-grid"><Opt label="대본 방식"><span className="tag n">원고·자막</span></Opt><Opt label="글꼴"><span className="tag n">맑은 고딕</span></Opt><Opt label="영상 언어"><span className="tiny">{language}</span></Opt><Opt label="자막 크기"><input type="range" min={24} max={100} value={fontSize} onChange={e=>{setFontSize(+e.target.value);setEditDirty(true)}}/><span className="imp">{fontSize}</span></Opt><Opt label="톤"><span className="tiny">{tone}</span></Opt><Opt label="자막 높이"><input type="range" min={20} max={90} value={Math.round(subtitleY*100)} onChange={e=>{setSubtitleY(+e.target.value/100);setEditDirty(true)}}/><span className="imp">{subtitleY.toFixed(2)}</span></Opt><Opt label="목표 길이"><span className="tiny">{goalDuration}초</span></Opt><Opt label="테두리 크기"><input type="range" min={0} max={10} value={outline} onChange={e=>{setOutline(+e.target.value);setEditDirty(true)}}/><span className="imp">{outline}</span></Opt><Opt label="목소리"><span className="tiny">{voice==='none'?'무음':voice==='typecast'?'타입캐스트':'Windows 한국어'}</span></Opt><Opt label="자막·제목 색"><input aria-label="자막 색" type="color" value={subColor} onChange={e=>{setSubColor(e.target.value);setEditDirty(true)}}/><input aria-label="제목 색" type="color" value={titleColor} onChange={e=>{setTitleColor(e.target.value);setEditDirty(true)}}/></Opt><Opt label="컷 길이"><input type="range" min={1} max={10} step={.2} value={seconds} onChange={e=>{setSeconds(+e.target.value);setEditDirty(true)}}/><span className="imp">{seconds.toFixed(1)}s</span></Opt><Opt label="자막 뒤 상자"><Switch value={subtitleBox} onChange={v=>{setSubtitleBox(v);setEditDirty(true)}}/></Opt><Opt label="영상 맞춤"><span className="tag n">반복 (loop)</span></Opt><Opt label="원본 소리"><span className="tag n">무음</span></Opt><Opt label="화면 구성"><select className="in" value={fit} onChange={e=>{setFit(e.target.value);setEditDirty(true)}}><option value="cover">꽉 채우기</option><option value="contain">원본 전체 맞추기</option></select></Opt><Opt label="(광고) 표시"><Switch value={adLabel} onChange={v=>{setAdLabel(v);setEditDirty(true)}}/><span className="imp">오른쪽 위</span></Opt><Opt label="상단 제목 1"><input className="in" value={title1} onChange={e=>{setTitle1(e.target.value);setEditDirty(true)}}/></Opt><Opt label="상단 제목 2"><input className="in" value={title2} onChange={e=>{setTitle2(e.target.value);setEditDirty(true)}}/></Opt></div>{showAdvanced&&<div className="live-disclaimer"><b>고급 기능 연결 예정</b><p>블러·OCR·BGM·속도·효과는 별도 개발 예정입니다.</p></div>}<div className="hr"/><div className="compact-row"><span className="tiny muted">{editDirty?'옵션 변경됨 · 타임라인에 다시 적용하세요.':'정본 타임라인 기반 편집'}</span><div className="spacer"/><button className="btn xs primary" disabled={!!busy||!p.script||!p.selection.items.length} onClick={generateTimeline}>옵션 적용</button><button className="btn xs" disabled={!!currentJob||!p.timeline||editDirty||!!busy} onClick={renderVideo}>🎬 최종 영상 렌더</button></div></Panel>
{p.jobs.filter(j=>j.kind==='render.final').slice(0,1).map(j=><div className="panel" key={j.id}><div className="panel-b compact-row"><span className={'tag '+(j.status==='done'?'g':j.status==='failed'?'rd':'o')}>{({done:'렌더 완료',running:'렌더 중',queued:'대기',failed:'실패',interrupted:'중단'} as Record<string,string>)[j.status]||j.status}</span><span className="tiny muted">{j.error||Math.round(j.progress*100)+'%'}</span>{renderPath&&<><div className="spacer"/><button className="btn sm" onClick={()=>setPlayingFinal(true)}>완성 영상 재생</button><button className="btn sm primary" onClick={()=>go(5)}>다음 →</button></>}</div></div>)}</div></div>}
{p&&page===5&&<div className="screen on">{head(5,'제목 후보와 썸네일·설명·플랫폼별 문구를 함께 준비합니다.',<><button className="btn sm" disabled={!aiAvailable||!!busy} onClick={()=>generateAI('seo')}>✨ 제목·설명 추천받기</button><button className="btn sm primary" disabled={!metaTitle.trim()||!!busy} onClick={saveMeta}>다음: 내보내기 →</button></>)}<div className="body-pad"><div className="panel soft slim-banner"><span className="tag b">업로드할 영상</span><span className="mono">{renderPath?.split('/').pop()||'렌더 전'}</span><span className="tiny muted">{p.timeline?.duration.toFixed(1)||'0'}초 · 1080×1920</span><span className="spacer"/><span className={'tag '+(renderPath?'g':'n')}>{renderPath?'렌더 완료':'준비 중'}</span></div><div className="s5-grid"><div className="stack"><Panel title={titleSuggestions.length?'AI 추천 제목':'제목 후보 · 템플릿'} right={<button className="btn xs" onClick={()=>setTitleSuggestions([])}>기본 후보</button>}><div className="title-list">{(titleSuggestions.length?titleSuggestions:templateTitles(p.title)).map((x,i)=><button className={'trow '+(metaTitle===x?'on':'')} key={i} onClick={()=>setMetaTitle(x)}><span className="rd"/><span className="tx">{x}</span><span className="tag n">{['문제제기','확인','활용','비교','정보','리뷰'][i%6]}</span></button>)}</div></Panel><Panel title="게시 문구"><div className="stack"><Field label="사용할 제목"><input className="in" value={metaTitle} onChange={e=>setMetaTitle(e.target.value)}/></Field><Field label="설명 · 제휴 고지"><textarea className="in" rows={4} value={description} onChange={e=>setDescription(e.target.value)}/></Field><Field label="해시태그"><input className="in" value={tags} onChange={e=>setTags(e.target.value)}/></Field><Field label="고정 댓글"><input className="in" value={pinnedComment} onChange={e=>setPinnedComment(e.target.value)}/></Field><div className="compact-row"><span className="tiny muted">{description.length}/5000</span><div className="spacer"/><button className="btn xs" onClick={()=>void navigator.clipboard.writeText(metaTitle+'\n'+description+'\n'+tags)}>문구 복사</button></div></div></Panel></div><div className="stack"><Panel title="🖼 썸네일 미리보기" right={<span className="tag n">9:16</span>}><div className="thumb-prev real-thumbnail">{thumbUrl?<img src={thumbUrl} alt="렌더 썸네일"/>:<><Media p={p} item={previewItem}/><div className="cap">{title1||p.title}<br/><em>{title2}</em></div></>}</div><button className="btn sm wide" style={{marginTop:8}} disabled={!thumbUrl} onClick={()=>download(thumbUrl,fmt(p.project_no)+'_thumbnail.jpg')}>썸네일 저장</button><p className="tiny muted" style={{marginTop:8}}>최종 MP4의 첫 프레임을 추출한 이미지입니다.</p></Panel><Panel title="플랫폼별 문구 미리보기"><div className="subtabs platform-tabs">{platforms.map((v,i)=><button key={v} className={'subtab '+(platformTab===i?'on':'')} onClick={()=>setPlatformTab(i)}>{['YT','TT','IG','TH','FB'][i]}</button>)}</div><p className="tiny muted" style={{margin:'8px 0'}}>{platforms[platformTab]} · 공통 문구 기준</p><textarea className="in" rows={5} readOnly value={platformCopy(platformTab)}/><button className="btn xs wide" style={{marginTop:6}} onClick={()=>void navigator.clipboard.writeText(platformCopy(platformTab))}>복사</button></Panel></div></div></div></div>}
{p&&page===6&&<div className="screen on">{head(6,'파일·제목·문구까지 준비하고, 실제 게시는 직접 확인하세요.',<><button className="btn sm" disabled={!finalUrl} onClick={()=>download(finalUrl,fmt(p.project_no)+'_'+p.title+'.mp4')}>영상 저장</button><button className="btn sm primary" disabled={p.stage!=='ST7'||!!busy} onClick={()=>action('편 완료',async()=>{await request('/api/projects/'+p.id+'/finish',{});go('home')})}>✓ 끝으로 표시</button></>)}<div className="body-pad"><Panel title="⬇ 내보내기 파일" right={<span className={'tag '+(renderPath?'g':'n')}>{renderPath?'렌더 완료':'렌더 대기'}</span>}><div className="compact-row wrap"><span className="mono">{renderPath?.split('/').pop()||'영상 미생성'}</span><span className="tiny muted">1080×1920 · 30fps · {p.timeline?.duration.toFixed(1)||0}초</span><div className="spacer"/><button className="btn xs" disabled={!finalUrl} onClick={()=>setPlayingFinal(true)}>▶ 재생</button><button className="btn xs" disabled={!window.isom||!renderPath} onClick={()=>window.isom?.openOutput(p.id)}>📁 폴더</button><button className="btn xs" disabled={!finalUrl} onClick={()=>download(finalUrl,fmt(p.project_no)+'.mp4')}>MP4 저장</button><button className="btn xs" disabled={!thumbUrl} onClick={()=>download(thumbUrl,fmt(p.project_no)+'_thumbnail.jpg')}>썸네일</button></div><div className="hr"/><div className="compact-row"><span className="tiny muted">다른 형식:</span><span className="chip on">MP4 (기본)</span><span className="chip">CapCut 초안 · 예정</span><span className="chip">OpenCut · 예정</span></div></Panel><Panel title="🔑 로그인 상태" right={<span className="tag n">앱 연결 미확인</span>}><div className="login-grid">{platforms.map((v,i)=><div className="lg" key={v}><span className="dot o"/>{v}<span className="r"><button className="btn xs" onClick={()=>void openExternal(platformUrls[i])}>열기 ↗</button></span></div>)}</div></Panel><Panel title="⬆ 업로드할 곳" right={<span className="tag y">직접 게시</span>}><div className="publish-list">{platforms.map((v,i)=><div className="publish-row" key={v}><div><strong>{v}</strong><p className="tiny muted">{p.seo?'공통 문구 · 복사 가능':'⑤ 문구 저장 필요'}</p></div><button className="btn xs" disabled={!p.seo} onClick={()=>void navigator.clipboard.writeText(platformCopy(i,true))}>문구 복사</button><button className="btn sm" onClick={()=>void openExternal(platformUrls[i])}>게시 페이지 ↗</button></div>)}</div></Panel><Panel title="게시 전 체크"><div className="compact-row wrap"><span className={'tag '+(p.render?'g':'rd')}>{p.render?'✓':'○'} MP4</span><span className={'tag '+(p.seo?'g':'rd')}>{p.seo?'✓':'○'} 문구</span><span className="tag n">출처·사용 권한 확인</span><span className="tag n">제휴 고지 확인</span></div><p className="tiny muted" style={{marginTop:8}}></p>{p.production&&p.render&&<button className="btn sm" onClick={()=>openSchedule(p)}>YouTube 게시 예약</button>}</Panel></div></div>}

{page==='stats'&&<><div className="work-head"><div><div className="t">📊 내 성과</div><div className="s">내 PC에 저장된 제작 기록 · 계정 성과는 연동 전</div></div></div><div className="body-pad"><Panel title="편 제작 현황"><div className="stage-summary">{[['전체 편',projects.length],['렌더 완료',projects.filter(x=>x.render).length],['끝',projects.filter(x=>x.stage==='DONE').length],['소재',projects.reduce((n,x)=>n+x.items.length,0)]].map(([l,v])=><div className="stage-stat" key={l}><span>{l}</span><b>{v}</b></div>)}</div></Panel></div></>}
{page==='settings'&&<div className="screen on"><div className="work-head settings-head"><div><div className="t">⚙️ 설정</div></div>
<div className="compact-row wrap" aria-label="화면 테마">{[['dark','다크'],['light','화이트'],['midnight','미드나잇']].map(([key,label])=><button className={'btn xs '+(theme===key?'primary':'')} aria-pressed={theme===key} key={key} onClick={()=>{setTheme(key);void request('/api/settings/theme',{theme:key}).catch(err=>setError(err.message))}}>{label}</button>)}</div></div><div className="body-pad stack"><Panel title="AI 제공자 · Gemini + Codex CLI" right={<span className="tag n">{aiCount}/5 설정</span>}><div className="query-row"><Field label="글 작업 제공자"><select className="in" value={provider} onChange={e=>setProvider(e.target.value)}><option value="gemini">Gemini API</option><option value="codex">Codex CLI</option></select></Field><Field label="사용 키 슬롯"><select className="in" aria-label="사용 키 슬롯" value={keySlot} onChange={e=>setKeySlot(+e.target.value)}>{[1,2,3,4,5].map(i=><option value={i} key={i}>키 #{i}</option>)}</select></Field></div><Field label="Gemini 모델">
  <div className="gemini-model-row">
  <select className="in" aria-label="Gemini 모델" disabled={provider!=='gemini'||settingsBusy||!aiStatus} value={geminiSlot?.selectedModel||''}
    onChange={event=>{const model=event.target.value;void action('Gemini 모델 변경',async()=>{setAiStatus(await request('/api/ai/gemini/model',{slot:keySlot,model}));clearConnectionTest('gemini-'+keySlot);});}}>
    <option value="">자동 선택</option>
    {modelOptions.map(model=><option key={model} value={model}>{model==='gemini-3.5-flash-lite'?'Gemini 3.5 Flash-Lite':model==='gemini-3.8-flash'?'Gemini 3.8 Flash':model}</option>)}
  </select>
  <div className="compact-row">
    <button className="btn xs" disabled={provider!=='gemini'||!geminiReady||settingsBusy} onClick={()=>action('Gemini 모델 조회',async()=>{
      const models=await request<string[]>('/api/ai/gemini/models',{slot:keySlot});
      setGeminiModels(previous=>({...previous,[keySlot]:models}));setMessage('이 키로 조회한 Flash 모델 '+models.length+'개');
    })}>모델 목록 조회</button>
    <button className="btn xs" disabled={provider!=='gemini'||!geminiReady||settingsBusy} onClick={()=>void testAI('gemini',keySlot)}>선택 키 생성 테스트</button>
    </div></div>
    <small className="muted">{geminiSlot?.model?'연결 모델 · '+geminiSlot.model:geminiSlot?.selectedModel?'요청 모델 · '+geminiSlot.selectedModel:'자동 · Google 모델 목록에서 선택'}</small>
  {!!geminiSlot?.attempts?.length&&<small className="muted">최근 요청 · {geminiSlot.attempts.map(attempt=>attempt.model+' '+(attempt.http?'HTTP '+attempt.http:'응답 없음')).join(' → ')}</small>}
</Field>
<div className="api-key-note tiny">
  <span>키 행의 테스트는 연결을 확인합니다. 실제 모델 응답과 생성 한도는 위의 생성 테스트에서 확인할 수 있습니다. Windows에서 연결한 키는 암호화해 저장하며, 해제하면 삭제합니다.</span>
  <a href="https://aistudio.google.com/rate-limit" target="_blank" rel="noreferrer"
    onClick={event=>{event.preventDefault();void openExternal(event.currentTarget.href);}}>AI Studio에서 프로젝트 한도 보기 ↗</a>
</div>
<div className="api-key-list">{[1,2,3,4,5].map(slot=>{
  const key=aiStatus?.gemini.find(item=>item.slot===slot);
  const selected=provider==='gemini'&&keySlot===slot;
  return <ApiKeyRow key={slot} number={slot} name={`Gemini 키 ${slot}`} masked={key?.masked}
    value={keyInputs[slot]||''} busy={settingsBusy} testResult={connectionTests['gemini-'+slot]} configured={!!key?.configured} canClear={!!key?.configured&&key.source!=='environment'} selected={selected}
    onChange={value=>setKeyInputs(previous=>({...previous,[slot]:value}))}
    onSave={()=>action('AI 키 설정',async()=>{
      setAiStatus(await request('/api/ai/keys/configure',{slot,key:keyInputs[slot]}));
      setKeyInputs(previous=>({...previous,[slot]:''}));setGeminiModels(previous=>({...previous,[slot]:[]}));setKeySlot(slot);clearConnectionTest('gemini-'+slot);
    })}
    onTest={()=>void testGeminiKey(slot)}
    onClear={()=>action('키 연결 해제',async()=>{
      setAiStatus(await request('/api/ai/keys/configure',{slot,key:''}));
      setKeyInputs(previous=>({...previous,[slot]:''}));setGeminiModels(previous=>({...previous,[slot]:[]}));clearConnectionTest('gemini-'+slot);
    })}
    status={<GeminiKeyStatus slot={key} selected={selected} recent={aiStatus?.lastUsedSlot===slot}/>}/>;
})}</div>
<div className="hr"/><StudioSettings section="codex" request={request} upload={uploadMusic} readTrack={readTrack} refreshCodex={refreshCodex}/></Panel><Panel title="YouTube Data API · 영상 검색">
  <div className="api-key-list"><ApiKeyRow name="YouTube Data API 키" masked={youtubeStatus?.masked} value={youtubeKey}
    busy={settingsBusy} testResult={connectionTests.youtube} configured={!!youtubeStatus?.configured} canClear={youtubeStatus?.source==='saved'||youtubeStatus?.source==='session'}
    onChange={setYoutubeKey} onSave={()=>{clearConnectionTest('youtube');void saveYoutubeKey(youtubeKey);}}
    onTest={()=>void runConnectionTest('youtube',async()=>{
      await request('/api/collect/youtube/test',{});return 'YouTube Data API 검색 테스트 성공';
    })}
    onClear={()=>{clearConnectionTest('youtube');void saveYoutubeKey('');}}
    status={<span className="st">{youtubeStatus?.source==='saved'?'PC에 저장됨':youtubeStatus?.configured?'키 등록됨':'미연결'}</span>}/></div>
  <p className="tiny muted">영상 검색과 바이럴 쇼츠의 주제 선정에 사용합니다. Windows에서 연결한 키는 앱을 다시 열면 자동으로 불러옵니다.</p>
  {youtubeStatus?.source==='environment'&&<p className="tiny muted">실행할 때 전달된 YouTube 키를 사용 중입니다.</p>}
</Panel><Panel title="TTS · 타입캐스트"><TtsSettings request={request}/></Panel><Panel title="수집 연결 상태" right={<button className="btn xs" disabled={settingsBusy} onClick={()=>action('검색 브라우저 점검 중',async()=>setBrowserCheck(await request('/api/collect/browser/diagnose')))}>검색 브라우저 확인</button>}>
{browserCheck&&<p className={browserCheck.ready?'muted':'seller-result bad'} role={browserCheck.ready?'status':'alert'}>{browserCheck.message}</p>}
<div id="platform-settings"><StudioSettings section="platforms" initialPlatform={platformFocus} request={request} upload={uploadMusic} readTrack={readTrack} refreshCodex={refreshCodex}/></div></Panel>
<StudioSettings section="files" request={request} upload={uploadMusic} readTrack={readTrack} refreshCodex={refreshCodex}/></div></div>}
{(page==='production'||page==='famous')&&<Production key={page} famous={page==='famous'} openSources={id=>{const x=projects.find(project=>project.id===id);if(x)load(x,2)}} projects={projects} request={request} refresh={refresh} aiAvailable={aiAvailable} provider={provider} slot={keySlot}
 open={id=>{const x=projects.find(project=>project.id===id);if(x)load(x,x.render?5:4)}}
 openRank={id=>{const x=projects.find(project=>project.id===id);if(x)load(x,4)}}
 previewSource={previewSource}
 readTrack={readTrack}
 readTtsPreview={readTtsPreview}
 initialTopic={trendTopic}
 select={chooseResult} selectedId={resultProject?.id} cover={id=>blob('/api/projects/'+id+'/cover')}
 play={async id=>{const file=await blob('/api/projects/'+id+'/render');const address=URL.createObjectURL(file);download(address,'isom-short-'+id+'.mp4');window.setTimeout(()=>URL.revokeObjectURL(address),60000)}}/>}
{page==='popular'&&ready&&<PopularSearch request={request} open={url=>void openExternal(url)} useTopic={keyword=>{go('famous');setTrendTopic(keyword);}}/>}
{typeof page==='string'&&!['home','stats','settings','production','famous','popular'].includes(page)&&<><div className="work-head"><div><div className="t">{({batch:'⚡ 대량·예약 제작',downloads:'⬇ 멀티 다운로더',eraser:'🧹 자막 지우개',linkpage:'🔗 쿠팡파트너스 꾸미기'} as Record<string,string>)[page]}</div><div className="s">후속 모듈 · 기능 연결 전</div></div><div className="actions"><button className="btn sm" onClick={()=>go('home')}>홈으로</button></div></div><div className="body-pad"><Panel title="준비 중" right={<span className="tag p">BETA 예정</span>}><p className="tiny muted">이 모듈은 아직 구현되지 않았습니다. 편 작업의 연결된 기능을 사용하세요.</p></Panel></div></>}
<input ref={inputRef} type="file" accept="video/*,image/*" multiple hidden onChange={e=>importFiles(e.target.files)}/>
</div>{p&&page===2&&<aside className="cart show live-cart"><h2>장바구니 <span>{selected.length}</span></h2>
  {!!selectedItems.length&&<p>편집 가능 {selectedItems.filter(x=>x.local_path).length}/{selectedItems.length}개 · 준비된 소재로 편집합니다.</p>}
  {!selectedItems.length&&<p>후보 카드를 눌러 편집할 영상을 담으세요.</p>}
  {selectedItems.map((item,i)=>{
    const job=p.jobs.find(j=>{
      if(!['collect.seller.download','collect.video.download'].includes(j.kind)||!j.payload_json)return false;
      try{return JSON.parse(j.payload_json).itemId===item.id;}catch{return false;}
    });
    const automatic=p.production?.downloads?.[item.id];
    const status=item.local_path?'편집 가능':materialStatus[item.id]||(
      (['queued','running'].includes(job?.status||'')||automatic?.state==='running')?'받는 중':
      (['blocked','failed','interrupted'].includes(job?.status||'')||automatic?.state==='failed')?'받기 실패':'파일 연결 필요');
    return <div key={item.id} className="basket-item"><div><b>{i===0?'★ ':''}{item.title}</b><small title={job?.error||automatic?.reason}>{status}{status==='받기 실패'&&(job?.error||automatic?.reason)?' · '+(job?.error||automatic?.reason):''}</small></div>
  {!item.local_path&&<button className="btn xs" disabled={!!busy||status==="받는 중"} onClick={()=>{setAttachTarget(item)}}>{status==='받기 실패'?'재시도':'파일 연결'}</button>}
  <button className="btn xs" aria-label="앞으로 이동" disabled={!i||!!busy} onClick={()=>moveSelected(i)}>↑</button><button className="btn xs" aria-label="장바구니에서 빼기" onClick={()=>toggle(item.id)}>×</button></div>})}
  <button className="btn sm" onClick={()=>inputRef.current?.click()}>＋ 내 동영상 추가</button>
  <button className="btn primary" disabled={!selectedItems.some(x=>x.local_path)||!!busy} onClick={()=>saveSelection()}>다음: 대본 쓰기 →</button>
  <button className="btn" title={aiAvailable?'선택한 소재의 대표 장면을 AI에 보내 편집 순서와 자막을 정합니다.':'저장된 대본과 기본 컷 순서를 사용합니다.'} disabled={!selectedItems.some(x=>x.local_path)||!!busy||(aiAvailable&&selectedItems.filter(x=>x.local_path).length>12)} onClick={()=>saveSelection(true)}>{aiAvailable?'장면을 AI에 보내 자동 편집':'템플릿 자동 편집'}</button>
  {aiAvailable&&selectedItems.filter(x=>x.local_path).length>12&&<small>AI 편집은 한 번에 최대 12개입니다.</small>}
  </aside>}</section>
{page==='popular'?null:resultPage?<aside className="preview production-preview"><div className="pv-head"><b>미리보기</b><span>9:16</span></div>
{resultProject&&<div className="production-preview-content stack"><b>{resultProject.seo?.title||resultProject.title}</b>{resultInfo&&resultInfo.versions.length>1&&<label>영상 버전 <select className="in" aria-label="미리보기 영상 버전" value={resultInfo.version}
  onChange={event=>setResultVersion({project:resultProject.id,id:event.target.value})}>{resultInfo.versions.map(version=><option key={version.id} value={version.id}>{version.id===resultInfo.latest?'최신 · ':''}{new Date(version.at).toLocaleString('ko-KR')}</option>)}</select></label>}
  {resultSrc&&<video aria-label="완성 영상 미리보기" className="famous-video-preview" controls playsInline src={resultSrc}/>}
<PublicationEditor key={resultProject.id} project={resultProject} request={request} refresh={refresh} provider={provider} slot={keySlot} cover={()=>blob('/api/projects/'+resultProject.id+'/cover')}/>
{scheduleId===resultProject.id&&<PublicationSchedule key={resultProject.id} project={resultProject} request={request} refresh={refresh}/>}</div>}</aside>:<aside className="preview"><div className="pv-head"><b>미리보기</b><span>9:16 · 540×960</span><span className="r"><button className="btn xs ghost" title="최종 영상 재생" disabled={!finalUrl} onClick={()=>setPlayingFinal(!playingFinal)}>⤢</button></span></div><div className="pv-body"><div className="phone live-phone">{playingFinal&&finalUrl?<video src={finalUrl} controls autoPlay playsInline/>:<><div className={'scene '+(fit==='contain'?'contain':'')}>{p&&previewItem?<Media p={p} item={previewItem}/>:<div className="phone-empty"><span>🎬</span><b>미리보기</b><small>편과 소재를 선택하세요</small></div>}</div>{p&&<>{adLabel&&<div className="adlabel">(광고)</div>}{(title1||title2)&&<div className="titlebar"><div className="t1">{title1}</div><div className="t2" style={{color:titleColor}}>{title2}</div></div>}<div className="hud"/>{(clip?.text||scriptLines[previewIndex])&&<div className="live-sub" style={{top:subtitleY*100+'%',color:subColor,fontSize:Math.max(8,fontSize/4.15),background:subtitleBox?'#0009':'transparent',textShadow:outline?'0 1px '+Math.max(1,outline/2)+'px #000':'none'}}>{clip?.text||scriptLines[previewIndex]}</div>}<div className="playbar"><i style={{width:Math.min(100,((previewIndex+1)/Math.max(1,scriptLines.length))*100)+'%'}}/></div></>}</>}</div><div className="pv-note"><span>장면 {p?previewIndex+1:0}/{p?Math.max(1,scriptLines.length,sceneItems?.length||0):0}</span><span>· 30fps</span><span className="spacer"/><button className="btn xs ghost" disabled={!p||previewIndex===0} onClick={()=>{setPlayingFinal(false);setPreviewIndex(x=>Math.max(0,x-1))}}>‹</button><button className="btn xs ghost" disabled={!p||previewIndex>=Math.max(1,scriptLines.length,sceneItems?.length||0)-1} onClick={()=>{setPlayingFinal(false);setPreviewIndex(x=>x+1)}}>›</button></div><div className="pv-row"><span className="sw-row"><Switch value={subtitleBox} onChange={v=>{setSubtitleBox(v);setEditDirty(true)}}/>자막 뒤 상자</span><span className="r">{subtitleY.toFixed(2)}</span></div><div className="pv-row"><span className="b">🎬 최종 영상 렌더</span><span className="r" style={{color:p?.render?'var(--green-tx)':'var(--tx3)'}}>{p?.render?'✓ 완성':currentJob?'렌더 중':'대기'}</span></div><div className="pv-render"><div className="t">최종 영상</div><div className="f"><span className={p?.render?'ok':'muted'}>●</span><span className="mono truncate">{renderPath?.split('/').pop()||'영상 준비 중'}</span><span className="spacer"/><span style={{color:'var(--orange-tx)'}}>{p?.timeline?.duration.toFixed(1)||'0.0'}초</span></div><div className="meta"><span>1080×1920 · 30fps</span><span>{p?.render?.bytes?((p.render.bytes/1024/1024).toFixed(2)+'MB'):'—'}</span></div><div className="compact-row" style={{marginTop:8}}><button className="btn xs" disabled={!finalUrl} onClick={()=>setPlayingFinal(true)}>▶ 재생</button><button className="btn xs" disabled={!finalUrl} onClick={()=>download(finalUrl,fmt(p!.project_no)+'.mp4')}>💾 저장</button><button className="btn xs primary" disabled={!p} onClick={()=>go(Math.min(6,typeof page==='number'?page+1:stepFor(p!)))}>다음 단계 →</button></div></div><div className="pv-next">▸ {p?'다음: '+steps[Math.min(5,typeof page==='number'?page:stepFor(p)-1)]:'편 작업에서 시작하세요'}</div><div className="pv-row" style={{flexDirection:'column',alignItems:'flex-start'}}><b className="b">소재·대본 상태</b><span className="tiny muted">소재 {p?.selection.items.length||0}개 · {p?.script?'대본 저장':'대본 준비'} · {p?.timeline?'타임라인 있음':'편집 전'}</span></div></div></aside>}</div>
{attachTarget&&<div className="modal-wrap on"><div className="modal narrow"><div className="modal-h"><span className="h">원본 소재 파일 연결</span><button className="x" onClick={()=>setAttachTarget(null)}>✕</button></div><div className="modal-b stack"><b>{attachTarget.title}</b><p className="tiny muted break-url">{attachTarget.url}</p><p className="tiny muted">사이트가 다운로드를 제공하면 원본 탭에서 영상을 저장하세요. 보유한 동영상도 연결할 수 있습니다.</p><input ref={attachRef} hidden type="file" accept="video/*,image/*" onChange={e=>void attachFile(e.target.files?.[0])}/></div><div className="modal-f"><div className="r"><button className="btn" onClick={()=>setAttachTarget(null)}>취소</button><button className="btn" disabled={!!busy} onClick={()=>attachRef.current?.click()}>파일 선택</button>{automaticVideoPlatforms.includes(attachTarget.platform)&&!attachTarget.metadata?.downloadable&&<button className="btn primary" disabled={!!busy} onClick={automaticDownload}>원본 받기</button>}{sources.includes(attachTarget.platform)&&!attachTarget.metadata?.downloadable&&<button className="btn primary" disabled={!!busy} onClick={nativeDownload}>{p?.board?.sources.some(s=>s.mode==='browser'&&activeSearchStates.includes(s.state))?'검색 종료 후 원본 탭에서 받기':'원본 탭에서 받기'}</button>}{attachTarget.metadata?.downloadable&&<button className="btn primary" disabled={!!busy} onClick={downloadSource}>판매자 영상 받기</button>}</div></div></div></div>}
</div>}
createRoot(document.getElementById('root')!).render(<App/>);
