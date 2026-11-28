import React from 'react';

type Quota={tier:'free'|'unknown';window:'day'|'minute'|'unallocated'|'unknown';at:number;retryAt?:number};
export type GeminiAttempt={model:string;http?:number;quota?:Quota};
export type GeminiSlot={
  slot:number;configured:boolean;state:string;masked:string;model?:string;
  selectedModel?:string;attempts?:GeminiAttempt[];inFlight?:boolean;
  source?:'saved'|'session'|'environment'|null;
};
export type ConnectionTest={state:'pending'|'ok'|'error';message:string};

export function ConnectionTestResult({result}:{result?:ConnectionTest}){
  if(!result)return null;
  return <div className={`api-test-result ${result.state}`} role={result.state==='error'?'alert':'status'}>
    {result.message}
  </div>;
}

const pacificDate=new Intl.DateTimeFormat('en-US',{timeZone:'America/Los_Angeles',year:'numeric',month:'numeric',day:'numeric'});
const pacificHour=new Intl.DateTimeFormat('en-US',{timeZone:'America/Los_Angeles',hour:'numeric',hourCycle:'h23'});
const localTime=new Intl.DateTimeFormat('ko-KR',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});

function nextPacificMidnight(at:number){
  const parts=Object.fromEntries(pacificDate.formatToParts(at).map(part=>[part.type,part.value]));
  const midnightPst=Date.UTC(+parts.year,+parts.month-1,+parts.day+1,8);
  return Number(pacificHour.format(midnightPst))===1?midnightPst-3600000:midnightPst;
}

const connectionLabels:Record<string,string>={
  configured:'연결됨',ok:'응답 성공',quota:'요청 제한',unavailable:'서비스 일시 중단',
  invalid:'키 확인 필요',denied:'접근 거부',error:'호출 오류',
};

export function GeminiKeyStatus({slot,selected,recent}:{slot?:GeminiSlot;selected:boolean;recent:boolean}){
  if(!slot?.configured)return <span className="muted">미연결</span>;
  const state=connectionLabels[slot.state]||'연결됨';
  const limits=slot.attempts?.filter(attempt=>attempt.quota)||[];
  return <>
    <div className="api-key-indicators">
      {selected&&<span className="tag g">현재 사용 키</span>}
      {slot.inFlight?<span className="tag b">요청 중</span>:recent&&<span className="tag b">최근 요청</span>}
      <span className={'api-key-state '+(slot.state==='quota'||slot.state==='unavailable'?'warn':'')}>{state}</span>
    </div>
    {limits.map(({model,quota},index)=>{
      if(!quota)return null;
      const prefix=quota.tier==='free'?'무료 ':'';
      const label=quota.window==='unallocated'?'할당량 없음':quota.window==='day'?'일일 한도 도달':
        quota.window==='minute'?'분당 한도 도달':'요청 한도 도달';
      const retry=Math.max(quota.retryAt||0,quota.window==='day'?nextPacificMidnight(quota.at):0);
      const timing=retry?(retry>Date.now()?localTime.format(retry)+(quota.window==='day'?' 초기화 기준':' 이후 재시도'):'대기 시간 경과 · 다시 테스트'):'';
      return <small className="api-key-quota" key={model+'-'+index} title={model}>
        {prefix}{label}{timing&&' · '+timing}
        {slot.model&&slot.model!==model&&slot.state==='ok'&&<span className="muted"> · {model}</span>}
      </small>;
    })}
    {slot.source==='saved'&&<small className="muted">PC에 저장됨</small>}
    {slot.source==='environment'&&<small className="muted">환경 변수 키 사용 중</small>}
    {!limits.length&&<small className="muted">한도 미확인</small>}
  </>;
}

type RowProps={
  name:string;number?:number;masked?:string;value:string;busy:boolean;configured:boolean;canClear?:boolean;
  selected?:boolean;onChange:(value:string)=>void;onSave:()=>void;onTest:()=>void;onClear:()=>void;
  status:React.ReactNode;
  testResult?:ConnectionTest;
};

export function ApiKeyRow({name,number,masked,value,busy,configured,canClear=configured,selected,onChange,onSave,onTest,onClear,status,testResult}:RowProps){
  return <div className={'keyrow api-key-row'+(selected&&configured?' act':'')} role="group" aria-label={name+' 설정'}>
    {number!==undefined&&<span className="no" aria-hidden="true">{number}</span>}
    <div className="api-key-field">
      <input aria-label={name} className="in" type="password" autoComplete="off" spellCheck={false}
        value={value} placeholder={masked?'등록된 키 '+masked:'API 키 붙여넣기'}
        onChange={event=>onChange(event.target.value)}/>
    </div>
    <div className="api-key-actions">
      <button className="btn sm" disabled={!value.trim()||busy} onClick={onSave}>연결</button>
      <button className="btn sm" disabled={!configured||busy} onClick={onTest}>테스트</button>
      <button className="btn sm ghost" disabled={!canClear||busy} onClick={onClear}>해제</button>
    </div>
    <div className="api-key-status">{status}</div>
    <ConnectionTestResult result={testResult}/>
  </div>;
}
