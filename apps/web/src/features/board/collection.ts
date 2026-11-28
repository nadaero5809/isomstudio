export type Queries={ko:string;zh:string;en:string};
export type ProductReference={state:'checking'|'failed'|'resolved';sourceUrl:string;resolvedUrl?:string;title?:string;kind?:'product'|'post';method?:'public'|'browser';productId?:string;itemId?:string;vendorItemId?:string;brand?:string;model?:string;gtin?:string;image?:string};
export type SourceState={platform:string;query:string;searchUrl:string;mode:'api'|'manual'|'public'|'browser';status:string;state:string;count:number;error?:string;label:string;
  activity?:{at:string;state:string;count?:number|null;detail?:string|null;observed?:number|null}[]};
export type BoardSession={id:string;project_id:string;queries:Queries;sources:SourceState[];created_at:string;updated_at:string};
export type Metadata={searchSession?:string;sellerVideo?:boolean;sellerVerified?:boolean;productId?:string;productUrl?:string;productTitle?:string;brand?:string;model?:string;gtin?:string;mediaUrl?:string;evidence?:string;captureMode?:string;downloadable?:boolean;width?:number;height?:number;collectedAt?:string;author?:string;thumbnail?:string;publishedAt?:string;duration?:number;views?:number|null;likes?:number|null;comments?:number|null;sales?:number|null;orders?:number|null;license?:string;source?:string;isShorts?:boolean|null;shortForm?:boolean;shortFormUrl?:string;orientation?:string};
export type SourceItem={id:string;title:string;platform:string;url:string;url_norm?:string;local_path:string|null;kind:string;origin:string;order?:number;metadata?:Metadata;rights_confirmed?:number;sha256?:string;created_at?:string;used_by?:{id:string;project_no:number}[]};
export const sourcePlatforms=['더우인','샤오홍슈','타오바오','틱톡','유튜브','인스타'];
export const sourceStateLabel:Record<string,string>={retry_queued:'다른 탭 완료 후 재검색',login_timeout:'확인 대기 종료',network:'연결 실패',browser_starting:'브라우저 준비 중',opening:'검색 탭 여는 중',login:'로그인 대기',restricted:'사용자 확인 대기',waiting:'검색 화면 대기',reading:'결과 확인 중',empty:'후보 없음',closed:'탭 닫힘',failed:'브라우저 오류',manual:'직접 검색',not_configured:'키 미설정',queued:'검색 대기',running:'검색 중',ok:'검색 완료',error:'연결 오류',blocked:'접근 제한',browser_required:'브라우저에서 검색',interrupted:'검색 중단'};
export const activeSearchStates=['queued','running','browser_starting','opening','waiting','login','restricted','reading','retry_queued'];
export type SortMode='source'|'likes'|'views'|'duration'|'composite'|'latest'|'match';
const valid=(x:unknown):x is number=>typeof x==='number'&&Number.isFinite(x);
export function metricText(x:number|null|undefined){if(!valid(x))return '—';if(x>=10000)return (x/10000).toFixed(x>=100000?0:1).replace(/\.0$/,'')+'만';if(x>=1000)return x.toLocaleString('ko-KR');return String(x)}
export function relevance(title:string,query:string){const words=query.toLocaleLowerCase().split(/\s+/).filter(Boolean);if(!words.length)return 0;return words.filter(w=>title.toLocaleLowerCase().includes(w)).length/words.length}
export function productMatch(item:SourceItem,reference:ProductReference,query:Queries){
  if(reference.kind!=='product'||reference.state!=='resolved'||!reference.title)return null;
  const evidence=item.metadata;
  const normalize=(value?:string)=>value?.normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]/gu,'')||'';
  const matches=(first?:string,second?:string)=>Boolean(normalize(first)&&normalize(first)===normalize(second));
  if(evidence?.gtin&&reference.gtin&&!matches(evidence.gtin,reference.gtin))return {label:'확인 필요',reason:'GTIN이 서로 다릅니다'};
  if(matches(evidence?.gtin,reference.gtin))return {label:'동일 제품',reason:'상품 식별번호 GTIN 일치'};
  if(matches(evidence?.brand,reference.brand)&&matches(evidence?.model,reference.model))
    return {label:'동일 제품',reason:'브랜드와 모델 일치'};
  const same=reference.resolvedUrl&&(item.url===reference.resolvedUrl||evidence?.productUrl===reference.resolvedUrl);
  if(same)return {label:'동일 제품',reason:'기준 상품 상세 주소 일치'};
  const normalizedTitle=item.title.normalize('NFKC').toLowerCase();
  const references=[reference.title,query.ko,query.zh,query.en].filter(phrase=>phrase.trim().length>=4);
  if(reference.model&&normalizedTitle.includes(reference.model.normalize('NFKC').toLowerCase()))
    return {label:'유사 후보',reason:'후보 제목에서 모델명 확인'};
  if(titleMatch(item.title,references)>=.66)
    return {label:'유사 후보',reason:'상품명 또는 검색어와 제목 일치'};
  return {label:'확인 필요',reason:'제목에서 상품 일치 근거가 부족합니다'};
}
function titleMatch(title:string, phrases:string[]) {
  const normalized=title.normalize('NFKC').toLowerCase();
  const terms=normalized.match(/[\p{L}\p{N}]+/gu)??[];
  const latinWords=new Set(terms);
  let best=0;
  for(const phrase of phrases){
    const words=phrase.normalize('NFKC').toLowerCase().match(/[\p{L}\p{N}]+/gu)??[];
    if(!words.length)continue;
    let hits=0;
    for(const word of words){
      if(/^\p{Script=Han}{3,}$/u.test(word)){
        // Chinese search phrases often contain no spaces. Count adjacent character pairs.
        const chars=Array.from(word);
        let pairs=0;
        for(let i=1;i<chars.length;i++)if(normalized.includes(chars[i-1]+chars[i]))pairs++;
        hits+=pairs/(chars.length-1);
      }else if(/^[a-z0-9]+$/.test(word)?latinWords.has(word):normalized.includes(word)){hits++;}
    }
    best=Math.max(best,hits/words.length);
  }
  return best;
}
export function sortItems(items:SourceItem[],mode:SortMode,query:string|Queries){
  const phrases=typeof query==='string'?[query]:[query.ko,query.zh,query.en];
  const score=new Map<string,number>();
  if(mode==='match'){
    for(const item of items)score.set(item.id,titleMatch(item.title,phrases));
    return [...items].sort((a,b)=>(score.get(b.id)??0)-(score.get(a.id)??0));
  }
  if(mode==='composite'){
  const groups=new Map<string,SourceItem[]>();for(const x of items){const g=groups.get(x.platform)||[];g.push(x);groups.set(x.platform,g)}
  for(const [platform,list] of groups){const key=platform==='타오바오'?'sales':platform==='알리'?'orders':'likes';const nums=list.map(x=>x.metadata?.[key]).filter(valid).sort((a,b)=>a-b);
    const rank=(n:number)=> nums.length<=1?0.5:nums.reduce((count,x)=>count+(x<=n?1:0),0)/nums.length;
    for(const x of list){const rel=titleMatch(x.title,phrases),n=x.metadata?.[key];score.set(x.id,valid(n)?(rel*.6+rank(n)*.4):rel*.6)}
  }
}
const number=(x:SourceItem)=>mode==='duration'?x.metadata?.duration:mode==='likes'?x.metadata?.likes:mode==='views'?x.metadata?.views:null;
const sourceOrder=(p:string)=>{const n=sourcePlatforms.indexOf(p);return n<0?sourcePlatforms.length:n};
return [...items].sort((a,b)=>{
 if(mode==='composite')return (score.get(b.id)||0)-(score.get(a.id)||0)||a.id.localeCompare(b.id);
 if(mode==='latest')return String(b.metadata?.publishedAt||b.created_at||'').localeCompare(String(a.metadata?.publishedAt||a.created_at||''))||a.id.localeCompare(b.id);
 // Counts from different platform events are not silently combined.
 const group=sourceOrder(a.platform)-sourceOrder(b.platform)||a.platform.localeCompare(b.platform);if(group)return group;
 const av=number(a),bv=number(b);if(valid(av)&&valid(bv))return bv-av||a.id.localeCompare(b.id);if(valid(av))return -1;if(valid(bv))return 1;
 return String(a.created_at||'').localeCompare(String(b.created_at||''))||a.id.localeCompare(b.id);
})}
