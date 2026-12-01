import React, {useEffect, useRef, useState} from 'react';
import type {FamousProject} from './Famous';
import type {Api} from './StudioSettings';
import './famous-source-picker.css';

type Video = FamousProject['items'][number];
type CaptionCheck = {status: 'clear' | 'detected' | 'unavailable' | 'failed'; start?: number; end?: number};
const captionLabels: Record<CaptionCheck['status'], string> = {
  clear: '자막 미감지',
  detected: '화면 글자 감지',
  unavailable: '감지 도구 없음',
  failed: '확인 실패',
};

export function FamousSourcePicker({projectId, request, previewSource, submit, close}: {
  projectId: string;
  request: Api;
  previewSource: (projectId: string, sourceId: string) => Promise<string>;
  submit: (ids: string[]) => Promise<void>;
  close: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const scanRun = useRef<AbortController>(null);
  const [videos, setVideos] = useState<Video[]>([]);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<string[]>([]);
  const [checks, setChecks] = useState<Record<string, CaptionCheck>>({});
  const [checking, setChecking] = useState('');
  const [clearOnly, setClearOnly] = useState(false);
  const [previewId, setPreviewId] = useState('');
  const [preview, setPreview] = useState('');
  const [previewError, setPreviewError] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const sourcePath = `/api/projects/${projectId}/famous-sources`;

  useEffect(() => {
    const element = dialog.current!;
    element.showModal();
    return () => {
      scanRun.current?.abort();
      element.close();
    };
  }, []);

  useEffect(() => {
    let active = true;
    void request<Video[]>(sourcePath)
      .then(items => { if (active) setVideos(items); })
      .catch(reason => { if (active) setError(reason instanceof Error ? reason.message : String(reason)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [sourcePath, request]);

  const activeVideo = videos.find(item => item.id === previewId);
  useEffect(() => {
    if (!activeVideo) return;
    let active = true;
    void previewSource(projectId, activeVideo.id)
      .then(url => { if (active) setPreview(url); })
      .catch(() => { if (active) setPreviewError(true); });
    return () => { active = false; };
  }, [projectId, activeVideo?.id, activeVideo?.local_path, previewSource]);

  const selectedIds = selected.filter(id => videos.some(item => item.id === id));
  const displayed = videos.filter(item => !clearOnly || checks[item.id]?.status === 'clear');
  const previewCheck = activeVideo && checks[activeVideo.id];

  async function scan() {
    if (scanRun.current) return;
    const controller = new AbortController();
    scanRun.current = controller;
    try {
      for (const item of videos) {
        if (controller.signal.aborted) break;
        const existing = checks[item.id]?.status;
        if (existing === 'clear' || existing === 'detected') continue;
        setChecking(item.id);
        let result: CaptionCheck;
        try {
          result = await request<CaptionCheck>('/api/production/famous/check-caption', {projectId, sourceId: item.id});
        } catch {
          result = {status: 'failed'};
        }
        if (!controller.signal.aborted) setChecks(previous => ({...previous, [item.id]: result}));
      }
    } finally {
      scanRun.current = null;
      if (!controller.signal.aborted) setChecking('');
    }
  }

  function openPreview(id: string) {
    if (previewId === id) return;
    setPreview('');
    setPreviewError(false);
    setPreviewId(id);
  }

  async function confirm() {
    setSubmitting(true);
    setError('');
    try {
      await submit(selectedIds);
      close();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
      void request<Video[]>(sourcePath).then(setVideos).catch(() => {});
      setSubmitting(false);
    }
  }

  return <dialog ref={dialog} className="famous-source-picker" aria-labelledby="famous-source-title"
    onCancel={event => { event.preventDefault(); if (!submitting) close(); }}>
    <div className="famous-source-content">
      <header className="compact-row">
        <h2 id="famous-source-title">원본 영상 선택</h2>
        <span className="spacer"/>
        <button type="button" className="btn sm" onClick={close} disabled={submitting}>닫기</button>
      </header>
      <p>사용할 원본 4개를 선택하세요. 편집 예정 구간의 자막을 자동으로 확인한 뒤 미리보기에서 직접 확인할 수 있습니다.</p>
      <div className="compact-row wrap">
        <button type="button" className="btn sm" disabled={!!checking || submitting || !videos.length}
          onClick={() => void scan()}>후보 자막 확인</button>
        <label className="compact-row"><input type="checkbox" checked={clearOnly} onChange={event => setClearOnly(event.target.checked)}/>자막 미감지 영상만 보기</label>
        {checking && <small role="status">자막 확인 중 · {videos.find(item => item.id === checking)?.title || '원본 영상'}</small>}
      </div>
      <div className="famous-source-body">
        <ul className="famous-source-list">
          {!displayed.length && <li className="muted">{loading ? '원본 영상 불러오는 중…' : clearOnly ? '자막 미감지로 표시된 영상이 없습니다.' : '연결된 원본 영상이 없습니다.'}</li>}
          {displayed.map(item => {
            const checked = selectedIds.includes(item.id);
            const status = checks[item.id]?.status;
            return <li key={item.id} className={checked ? 'chosen' : ''}>
              <label className="famous-source-choice">
                <input type="checkbox" checked={checked} disabled={submitting || !checked && selectedIds.length >= 4}
                  onChange={() => setSelected(checked ? selectedIds.filter(id => id !== item.id) : [...selectedIds, item.id])}/>
                <span>
                  <strong>{item.title || '원본 영상'}</strong>
                  <small className={status === 'clear' ? 'famous-caption-clear' : 'muted'}>
                    {checking === item.id ? '확인 중' : status ? captionLabels[status] : '자막 미확인'}
                  </small>
                </span>
              </label>
              <button type="button" className="btn xs" aria-pressed={previewId === item.id}
                aria-label={`${item.title || '원본 영상'} 미리보기`} onClick={() => openPreview(item.id)}>미리보기</button>
            </li>;
          })}
        </ul>
        <div className="famous-source-preview">
          {!activeVideo && <p className="muted">후보의 미리보기를 눌러 영상을 확인하세요.</p>}
          {activeVideo && <div className="stack">
            <strong>{activeVideo.title || '원본 영상'}</strong>
            {previewCheck?.start !== undefined && previewCheck.end !== undefined &&
              <small>자막 확인 구간 · {previewCheck.start.toFixed(1)}~{previewCheck.end.toFixed(1)}초</small>}
            {previewError ? <small role="alert">원본 미리보기를 재생할 수 없습니다.</small> :
              preview ? <video key={preview} src={preview} controls playsInline preload="metadata" aria-label="원본 영상 재생"
                onLoadedMetadata={event => { if (previewCheck?.start) event.currentTarget.currentTime = previewCheck.start; }}
                onError={() => setPreviewError(true)}/> : <small role="status">미리보기 불러오는 중…</small>}
          </div>}
        </div>
      </div>
      {error && <p className="seller-result bad" role="alert">{error}</p>}
      <footer className="compact-row wrap">
        <span role="status">{selectedIds.length}/4개 선택{clearOnly && selectedIds.some(id => checks[id]?.status !== 'clear') ? ' · 숨겨진 선택 포함' : ''}</span>
        <span className="spacer"/>
        <button type="button" className="btn primary" disabled={submitting || !!checking || selectedIds.length !== 4}
          onClick={() => void confirm()}>{submitting ? '편집 요청 중…' : '선택한 4개로 만들기'}</button>
      </footer>
    </div>
  </dialog>;
}
