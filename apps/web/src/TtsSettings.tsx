import React,{useEffect,useState} from 'react';
import {ApiKeyRow,type ConnectionTest} from './ApiKeyRow';
import type {Api} from './StudioSettings';

const route='/api/settings/tts';
type Status={configured:boolean;masked:string;source:'saved'|'session'|'environment'|null};
export type TypecastVoice={id:string;name:string};

export function TtsSettings({request}:{request:Api}){
  const [status,setStatus]=useState<Status>();
  const [key,setKey]=useState('');
  const [result,setResult]=useState<ConnectionTest>();
  useEffect(()=>{
    let active=true;
    void request<Status>(route).then(value=>{if(active)setStatus(value);}).catch(reason=>{
      if(active)setResult({state:'error',message:String(reason instanceof Error?reason.message:reason)});
    });
    return ()=>{active=false;};
  },[request]);

  async function run(message:string,operation:()=>Promise<string>){
    setResult({state:'pending',message});
    try{setResult({state:'ok',message:await operation()});}
    catch(reason){setResult({state:'error',message:String(reason instanceof Error?reason.message:reason)});}
  }

  async function configure(value:string){
    const connection=await request<Status>(route,{key:value});
    setStatus(connection);
    setKey('');
    return value?'타입캐스트 연결 성공 · 음성 목록 확인':connection.configured?'등록한 키를 해제했습니다. 실행 환경의 키를 사용합니다.':'타입캐스트 연결을 해제했습니다.';
  }
  return <div className="stack">
    <ApiKeyRow name="타입캐스트 API 키" masked={status?.masked} value={key} onChange={setKey}
      configured={!!status?.configured} canClear={status?.source==='saved'||status?.source==='session'}
      busy={result?.state==='pending'} testResult={result}
      onSave={()=>void run('타입캐스트 연결 확인 중',()=>configure(key.trim()))}
      onClear={()=>void run('타입캐스트 키 해제 중',()=>configure(''))}
      onTest={()=>void run('타입캐스트 음성 목록 확인 중',async()=>{
        const {voices}=await request<{voices:number}>(route+'/test',{});
        return `타입캐스트 연결 테스트 성공 · 음성 ${voices}개`;
      })}
      status={<span>{status?.source==='saved'?'PC에 저장됨':status?.source==='environment'?'환경 변수 키 사용 중':status?.configured?'키 등록됨':'미연결'}</span>}/>
    <p className="tiny muted">연결 테스트에서 음성 목록을 확인합니다. 바이럴 쇼츠에서 타입캐스트를 고르면 내레이션 문구가 타입캐스트로 전송됩니다.</p>
  </div>;
}
