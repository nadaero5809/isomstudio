import {collectIsomLinks, formatClipboard} from './extract.mjs';
import {studioPage, currentBoard, deliver} from './board.mjs';

const copy=document.querySelector('#copy');
const send=document.querySelector('#send');
const connect=document.querySelector('#connect');
const status=document.querySelector('#status');
const result=document.querySelector('#result');
let tab, board, binding;

async function run(operation) {
  for (const button of [copy,send,connect]) button.disabled=true;
  try {await operation();}
  catch {status.textContent='탭 연결을 확인하지 못했습니다. 이솜스튜디오의 비슷한 제품 화면에서 다시 연결하거나 링크 복사를 사용하세요.';}
  finally {for (const button of [copy,send,connect]) button.disabled=false;}
}

async function collect(toBoard) {
  result.hidden=true;
  const [{result:scan}]=await chrome.scripting.executeScript({target:{tabId:tab.id},func:collectIsomLinks});
  if (!scan?.rows?.length) {
    status.textContent=scan?.state==='restricted'?'브라우저에서 로그인이나 접근 확인을 완료하세요.':'현재 탭에 가져올 상품·영상 링크가 보이지 않습니다.';
    return;
  }
  const text=formatClipboard(scan.rows);
  if (toBoard) {
    if (scan.reference) {status.textContent='쿠팡 상품명은 링크 복사로 가져와 새 편의 원본에 붙여넣으세요.';return;}
    const [{result:reply}]=await chrome.scripting.executeScript({target:{tabId:binding.tabId},func:deliver,args:[binding.channel,text]});
    status.textContent=reply?.ok?`편 ${binding.number}의 후보 보드에 ${reply.count}개를 반영했습니다.`:reply?.message||'결과 전송 실패';
  } else {
    result.value=text;
    try {await navigator.clipboard.writeText(text);status.textContent=scan.reference?'상품명을 복사했습니다. 앱의 원본 입력칸에 붙여넣으세요.':`후보 ${scan.rows.length}개를 복사했습니다.`;}
    catch {result.hidden=false;result.select();status.textContent='선택된 목록을 Ctrl+C로 복사하세요.';}
  }
}
connect.onclick=()=>run(async()=>{
  await chrome.storage.session.set({binding:{...board,tabId:tab.id}});
  status.textContent=`편 ${board.number}에 연결했습니다. 검색 탭에서 확장 프로그램을 열고 후보를 보내세요.`;
});
copy.onclick=()=>run(()=>collect(false));
send.onclick=()=>run(()=>collect(true));
run(async()=>{
  [tab]=await chrome.tabs.query({active:true,currentWindow:true});
  if (!tab?.id) return;
  if (studioPage(tab.url)) {
    [{result:board}]=await chrome.scripting.executeScript({target:{tabId:tab.id},func:currentBoard});
    if (!board) {status.textContent='이솜스튜디오에서 ② 비슷한 제품 화면을 여세요.';return;}
    connect.hidden=false;
    status.textContent=`현재 편 ${board.number}으로 검색 결과를 가져옵니다.`;
  } else if (collectIsomLinks(tab.url)) {
    ({binding}=await chrome.storage.session.get('binding'));
    copy.hidden=false;
    if (binding) {send.hidden=false;send.textContent=`편 ${binding.number}에 후보 보내기`;}
    else status.textContent='직접 보내려면 이솜스튜디오 탭에서 먼저 이 편에 연결을 누르세요.';
  } else {status.textContent='이솜스튜디오 또는 지원 사이트의 검색 결과 페이지에서 열어 주세요.';}
});
