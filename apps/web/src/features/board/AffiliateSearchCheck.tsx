import React, {useEffect, useState} from 'react';

type Outcomes = {complete:number; pending:number; blocked:number; failed:number};
type SearchCheck = {
  query:string;
  checkedAt:string;
  elapsedMs:number;
  productCount:number;
  productsWithVideo:number;
  directVideoCount:number;
  selectedProducts:number;
  videoCandidates:number;
  scans:Outcomes & {noVideo:number};
  downloads:Outcomes & {notStarted:number};
};

export function AffiliateSearchCheck({projectId, revision, api}:{
  projectId:string;
  revision:string|null;
  api:<T>(path:string, body?:unknown)=>Promise<T>;
}) {
  const [check, setCheck] = useState<SearchCheck|null>(null);
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    let timer:ReturnType<typeof setTimeout>;
    const refresh = async () => {
      try {
        const result = await api<SearchCheck|null>('/api/collect/seller/catalog/live-check/' + projectId);
        if (active) {
          setCheck(result);
          setFailed(false);
        }
      } catch {
        if (active) setFailed(true);
      } finally {
        if (active) {
          setLoaded(true);
          timer = setTimeout(refresh, 2500);
        }
      }
    };
    void refresh();
    return () => { active = false; clearTimeout(timer); };
  }, [api, projectId, revision]);

  return <section className="seller-check" aria-label="알리 검색 진단">
    <div className="compact-row wrap">
      <b>최근 성공한 알리 검색</b>
      {check && <span className="tiny muted">{check.query} · {new Date(check.checkedAt).toLocaleString('ko-KR')} · {(check.elapsedMs / 1000).toFixed(1)}초</span>}
    </div>
    {check ? <>
      <div className="seller-overview">
        <span><b>{check.productCount}</b> 상품 후보</span>
        <span><b>{check.productsWithVideo}</b> 영상 주소 있는 상품</span>
        <span><b>{check.videoCandidates}</b> 등록된 영상 후보</span>
        <span><b>{check.downloads.complete}</b> 다운로드 성공</span>
      </div>
      <div className="stack seller-check-lines">
        <span>직접 영상 주소 {check.directVideoCount}개 · 수집에 넘긴 상품 {check.selectedProducts}개</span>
        <span>상세 검사 · 영상 발견 {check.scans.complete} · 영상 없음 {check.scans.noVideo} · 처리 중 {check.scans.pending} · 접근 제한 {check.scans.blocked} · 실패·중단 {check.scans.failed}</span>
        <span>다운로드 · 처리 중 {check.downloads.pending} · 접근 제한 {check.downloads.blocked} · 실패·중단 {check.downloads.failed} · 미요청 {check.downloads.notStarted}</span>
      </div>
    </> : <span className="tiny muted">{loaded ? '검색에 성공하면 후보 수와 수집 결과가 표시됩니다.' : '최근 검색 확인 중'}</span>}
    {failed && <span className="tiny muted">검색 진단을 갱신하지 못했습니다.</span>}
  </section>;
}
