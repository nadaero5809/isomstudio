// These functions run inside the Studio tab under the temporary activeTab grant.
export function studioPage(raw) {
  try {
    const url = new URL(raw);
    return url.protocol === 'http:' && url.hostname === '127.0.0.1' && !url.username && !url.password;
  } catch { return false; }
}

export function currentBoard() {
  const board = document.querySelector('[data-isom-board]');
  if (location.protocol !== 'http:' || location.hostname !== '127.0.0.1' || !board ||
      !/^[a-f0-9-]{36}$/.test(board.dataset.isomBoard) || !/^\d+$/.test(board.dataset.episode)) return null;
  return {channel:board.dataset.isomBoard, number:board.dataset.episode};
}

export async function deliver(channel,text) {
  const node = document.querySelector('[data-isom-board]');
  if (location.protocol !== 'http:' || location.hostname !== '127.0.0.1' || !node || node.dataset.isomBoard !== channel)
    return {ok:false,message:'연결한 편이 닫혔거나 바뀌었습니다. 원하는 편에서 다시 연결하세요.'};
  const id=crypto.randomUUID();
  return new Promise(resolve=>{
    function finish(answer) {
      clearTimeout(timer);
      node.removeEventListener('isom-import-reply',receive);
      resolve(answer);
    }
    function receive(event) {
      let answer;
      try {answer=JSON.parse(event.detail);} catch {return;}
      if (answer?.id===id) finish(answer);
    }
    const timer=setTimeout(()=>finish({ok:false,message:'앱의 응답을 확인하지 못했습니다. 후보 보드를 확인한 뒤 다시 시도하세요.'}),15000);
    node.addEventListener('isom-import-reply',receive);
    node.dispatchEvent(new CustomEvent('isom-import',{detail:JSON.stringify({channel,text,id})}));
  });
}
