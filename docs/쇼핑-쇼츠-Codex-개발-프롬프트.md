# Isom Studio — 쇼츠 자동화 윈도우 앱 · 페이즈별 Codex 개발 프롬프트 (v3.0 동기화)

> **앱 이름**: **`Isom Studio`** · 부제 **`쇼츠 자동화`** — 상단 헤더·좌측 사이드바 최상단·설치본·문서·커밋 메시지가 같은 이름을 쓴다.
> **화면 문구**: 설계안 §0.1의 표를 따른다. `역산`·`재사용 2`·`글자 자리`·`장면 분석 & 대본 매칭` 같은 내부·개발자 용어를 화면에 내보내지 않는다(화면에는 `국내 인기 릴스로 찾기`·`2번 사용함`·`원본 자막 위치 찾기`·`장면·대본 자동 맞추기`).

> **기준 문서**: `docs/쇼핑-쇼츠-윈도우앱-설계안.md` **v3.0 정본** (2026-11-25, 약 2,300줄)
> 이 문서의 모든 `§번호`·결정 번호(D1~D44)·단계 용어(6단계·ST1~ST7·D1~D9)·스파이크(S1~S7)·파일 경로·DDL/API/환경변수 표는 **설계안 v3.0을 그대로 인용**한다. 어긋나면 **설계안이 우선**이며, 설계안이 요약표로만 적어 둔 부분의 해석 규칙만 §부록 C에 적었다.
> 프롬프트는 **위에서 아래로 하나씩** 실행한다. 한 프롬프트 = 한 커밋/PR. 앞 Step의 완료 기준을 통과하지 못하면 다음 Step으로 넘어가지 않는다.

| 구간 | 프롬프트 수 | 성격 | 끝났을 때 |
|---|---|---|---|
| **Phase 0** | **S1~S7 스파이크 · 20 Step** | 즉시 실행형(스파이크·판정) | S1~S7 판정 + G1 판정 + `docs/adr/0001-phase0-결과.md` |
| **Phase 1** | **W1~W6 · 26 Step** | 즉시 실행형(MVP 구현) | ①~⑥ 6단계 화면 + 「편 작업」 홈 + Gemini 키 풀 + `final_{hash}.mp4` — 링크 1개 → MP4 **10분 1편**, 편 30개 홈 관리 |
| **Phase 2** | 5개 | 참고용 초안 | 멀티트랙 편집기(셸 G2)·프리셋·배치 5편·OpenCut exporter·대량·예약·`내 성과` |
| **Phase 3** | 4개 | 참고용 초안 | **다뿌려 업로드 5플랫폼**(마지막 게시 수동)·캡컷/젠잉 초안·개인 링크 페이지 (P3-4는 Phase 4 예고) |

**3계층 번호 규칙 (설계안 §0·§16.4)** — 화면·카드·코드·커밋 메시지에서 섞지 않는다.

| 층 | 번호 | 뜻 | 이 문서에서 쓰는 곳 |
|---|---|---|---|
| 화면 | **6단계** | ① 링크·검색 ② 비슷한 제품 ③ 대본·음성 ④ 자동 편집 ⑤ 썸네일·제목 ⑥ 내보내기·업로드 | Step 제목·라우팅·컴포넌트 |
| 편 상태 | **ST1~ST7** | 원본 모으기 · 전처리 · 대본·음성 · 자동 편집 · 완성 · 썸네일·제목·문구 · 끝 | 홈 카드·`compute_state()` |
| 내부 초안 | **D1~D9** | 대본 · 문장 분해 · TTS · 자막 정렬 · 샷 분석 · 씬 배분 · 오버레이·클린 · 조립 · 썸네일·프리뷰 | 파이프라인·`draft_stages` 캐시 |
| 스파이크 | **S1~S7** | Phase 0 판정 항목(§14.2) | `S1`~`S7` |
| 일정 | **Phase 0~4** | 2주 / 5.5~6주 / 4~6주 / 3~4주 / 이후 | 구간 제목 |

> 이 문서의 `§0`~`§6`은 **이 프롬프트 문서의 장**이고, 본문의 `설계안 §x`는 **설계안 v3.0의 절**이다. 두 번호를 섞어 읽지 않는다.

**v0.1 → v3.0 동기화에서 바뀐 것**

| # | v0.1(설계안 v2.1 기준) | v3.0 동기화 |
|---|---|---|
| 1 | 기준 v2.1, 스파이크 S1~S6, 결정 D1~D30 | 기준 **v3.0**, 스파이크 **S1~S7**, 결정 **D1~D44** |
| 2 | 상단 **5단계 레일**(분석·수집·제작·SEO·내보내기) + 5단계 위저드 | **6단계**(① 링크·검색 ~ ⑥ 내보내기·업로드) + **「편 작업」 홈** + 우측 고정 미리보기 |
| 3 | 편 상태 `E1~E7`, 초안 `S1~S11` | 편 상태 **ST1~ST7**, 초안 **D1~D9** |
| 4 | DB 11개 테이블, `renders.kind=jianying\|opencut` | **17개 테이블**(api_keys·uploads·source_item_details·item_uses·keyword_bundles 등), kind **preview\|final\|draft\|tproject**, `source_items.origin` |
| 5 | `timeline.json` schemaVersion 2.0, 모든 시간 tick | schemaVersion **3.0**, 시간 **초(float)**, µs/tick은 exporter에서만 |
| 6 | DraftParams 94(76+18) 본문 나열 | **기본 18개 노출 + `[고급]` 76개(8그룹)**, 프리셋 7종(내레이션형 기본) |
| 7 | 없음 | **Gemini 키 5개 로테이션·YouTube Data API 키 분리**, 3카드 시작, `이미 만든 영상 숨기기`, 지연 상세, 장바구니 `나머지 전자동으로`, 장면별 블러 모달, `final_{hash}.mp4`, 플랫폼별 문구·마지막 게시 수동·쿠팡 키/상품명 매칭 |
| 8 | Phase 0 18 Step, Phase 1 23 Step | Phase 0 **20 Step**, Phase 1 **26 Step(W1~W6)** |
| 9 | 업로드/발행이 Phase 3 **말미(P3-3)** 1개, 대량·예약 제작 없음 | **다뿌려 업로드가 Phase 3의 중심으로 앞당겨짐**, 대량·예약은 Phase 2(U10), 공식 API 발행은 Phase 4 예고 |
| 10 | API·환경변수 표가 v2.1 기준 | §10.6 API·이벤트, §10.5 운영 규칙, §7 키·환경변수 표를 v3.0 기준으로 교체 |
| 11 | (v3.0-후속) 화면 몇 줄로 막을 수 있는 마찰 7개가 남아 있었고, 키 5개를 넣어도 AI 호출은 2개만 돌았다 | **7가지 UX 보완 + AI 5키 병렬 분산**(설계안 §16.6 v3.0-후속, D43·D44): ⑤ 필드 `locked`·`[제목만 바꾸기]`, ③·④ `소재 준비 중` 배너, ⑥ 입력 몰아서·노출 10분 간격, 플랫폼 잘림선 미리보기, OS 토스트·작업표시줄 진행률, `⚠ 확인 필요 N` 인박스, 첫 실행 3분 샘플 편, AI 병렬 = 활성 키 수(최대 5)·다운로드/인코딩 1~2 큐 |

---

## 0. 이 문서 쓰는 법 (Codex 사용 팁)

1. **설계안을 레포 안에 둔다.** `shop-shorts/docs/쇼핑-쇼츠-윈도우앱-설계안.md`로 복사한 뒤, Codex 입력에서 `@docs/쇼핑-쇼츠-윈도우앱-설계안.md`로 멘션한다. 파일이 약 2,300줄이므로 항상 **절을 함께 지정**한다 — 예: "설계안 §10.5와 §10.6만 근거로".
2. **공통 규칙은 `AGENTS.md`에 고정한다.** 아래 §1 공통 프리앰블을 `shop-shorts/AGENTS.md`로 저장해 두면 매 프롬프트에 반복할 필요가 없다. Codex는 레포 루트의 `AGENTS.md`를 자동으로 읽는다.
3. **한 프롬프트 = 한 커밋/PR.** 브랜치·커밋 메시지에 Step ID를 넣는다(`feat(P0-1b): sidecar bootstrap + electron shell`). 여러 Step을 한 번에 시키면 실패했을 때 원인을 나눌 수 없다.
4. **완료 기준은 Codex가 직접 실행할 수 있는 명령으로 적는다.** `npm run build -w apps/web`, `pytest -q sidecar/tests`, `ffprobe -v error -show_entries format=duration`, `sqlite3 app.db ".tables"` 같은 명령과 **기대값**을 주고, 실행 로그를 커밋 메시지나 PR 본문에 붙이게 한다.
5. **스파이크 코드는 제품 코드에 합치지 않는다**(설계안 §14.2). 실험은 `tools/spikes/{번호}_{이름}/`에만 두고, 제품에 남길 부분(URL 정규식 표·복원 규칙처럼 검증된 순수 모듈)만 `sidecar/`·`packages/`로 옮긴다.
6. **"하지 말 것"을 항상 붙인다.** 특히 ① 비상업·무라이선스 코드 번들 금지(설계안 §13.4) ② 차단 자동 우회(캡차 솔버·프록시 로테이션·UA 스푸핑) 금지(§12.5) ③ `timeline.json` 정본 훼손 금지(§10.4) ④ **되돌릴 수 없는 일 자동화 금지**(업로드 마지막 `게시`·링크 페이지 대행 호스팅, §15 D40).
7. **실패하면 멈추게 한다.** "실패 시 ① 시도한 것 ② 실제 오류 ③ 다음 후보 2개를 3줄로 적고 멈춘다. 같은 명령을 그대로 반복하지 않는다."
8. **파일을 프롬프트에 붙여넣지 말고 경로로 지시한다.** 레포가 곧 컨텍스트다. 새 세션에서 이어갈 때는 `AGENTS.md` + 직전 커밋 해시만 준다.
9. **키가 필요한 Step은 mock 모드로 통과시킨다.** 쿠팡파트너스·Gemini·YouTube Data API·유료 API는 키가 없으면 fixture 응답으로 개발하고, 키가 들어오면 같은 코드 경로가 실호출로 바뀌게 만든다(설계안 §16.3 U1~U12).
10. **스파이크는 반나절~2일을 넘기지 않는다**(§14.2). 넘기면 그 자체가 "이 경로는 비싸다"는 판정이므로 §14.2의 실패 분기로 간다.
11. **번호를 새로 만들지 않는다.** 화면은 6단계, 편 상태는 ST1~ST7, 초안은 D1~D9다. `Step0~7`·`E1~E7`·`S1~S11`·`5단계 위저드`라는 옛 이름은 v3.0에서 폐기됐다(§2.2 각주).
12. **정본 스키마는 초(seconds)다.** v3.0 `timeline.json`은 `schemaVersion:"3.0"`, 시간은 **초(float)**, 좌표는 **정규화 0~1**이다. µs·tick은 **exporter에서만** 변환한다(§10.4). v2.x의 "모든 시간은 tick" 규칙을 되살리지 않는다.

---

## 1. 공통 프리앰블 (모든 프롬프트 앞에 붙인다 → `AGENTS.md`)

```text
너는 shop-shorts 저장소의 구현자다. 아래 규칙은 모든 작업에 적용된다.

[제품] 링크 하나(또는 카테고리 대량 스캔, 제품명 하나)로 시작하면 → AI가 비슷한 제품 영상을
플랫폼별로 찾아 조회·좋아요와 함께 보여주고 → 마음에 드는 것을 장바구니에 담으면 → 문장마다 다른
장면이 붙은 쇼츠를 대본·AI 음성·자막·썸네일·제목까지 만들고 → 유튜브 쇼츠·틱톡·릴스·스레드·
페이스북에 한 번에 올리는 Windows 10/11 로컬 데스크톱 앱. 화면은 「편 작업」 홈 + 6단계
(① 링크·검색 ② 비슷한 제품 ③ 대본·음성 ④ 자동 편집 ⑤ 썸네일·제목 ⑥ 내보내기·업로드).
설계 근거는 docs/쇼핑-쇼츠-윈도우앱-설계안.md (v3.0)이며, 충돌 시 설계안이 우선한다.

[번호] 화면 = 6단계, 편 상태 = ST1~ST7(§2.2), 내부 초안 = D1~D9(§8), 스파이크 = S1~S7(§14.2),
결정 = D1~D44(§15). 옛 이름(Step0~7, E1~E7, S1~S11, 5단계 위저드)을 쓰지 않는다.

[스택] Electron (최신 안정) + React 19 + TypeScript + Vite + Zustand + TanStack Query + Tailwind 4
       Python 3.11 + FastAPI + uvicorn (사이드카, 127.0.0.1 랜덤포트) + SQLite(WAL)
       FFmpeg 7.x(ffprobe) · faster-whisper · edge-tts/Gemini TTS · RapidOCR · Pillow · Playwright(Chromium)
       수집: catbus CLI + 동봉 node.exe (실패 시 mediacrawl 폴백)

[절대 규칙]
1. 정본은 data/projects/{id}/timeline.json 하나다. 프리뷰·MP4·초안·프로젝트 export는 모두 이 파일을 읽는다.
   schemaVersion "3.0", 시간은 초(float), 좌표는 정규화 0~1. µs(CapCut)·tick(1/120000, OpenCut)은
   exporter에서만 변환한다(설계안 §10.4).
2. 렌더러(React)는 파일시스템에 직접 접근하지 않는다. 모든 미디어·DB 접근은 사이드카 HTTP API 경유.
   contextIsolation:true, nodeIntegration:false, sandbox:true, 경로 traversal 차단.
3. 사이드카는 127.0.0.1에만 바인딩하고 Bearer SIDECAR_TOKEN(실행 시 생성)으로 인증한다.
   토큰은 IPC로만 전달하고 디스크·로그에 남기지 않는다.
4. 모든 HTTP 응답은 {ok, data, error} 봉투로 통일한다. 실패도 같은 모양이다.
5. 파일은 반드시 project_id(또는 job_id·scan_batch_id) 하위에만 쓰고, DB에는 프로젝트 루트 기준
   상대경로를 저장한다. 절대경로·".."는 거부한다. 한글 사용자명 경로(C:\Users\사용자\...)를
   기본 가정한다(pathlib/path.join, core/paths.py 한 곳).
6. 비상업 라이선스(ShilongLee/Crawler)·무라이선스(shorts-auto, ShoppingPlatImgCatcher, YABBE,
   all-platform-video-extract) 코드를 복사·번들·실행하지 않는다. 문서화된 동작·수치·필드명만 보고
   클린룸 재작성한다(§13.4). MIT/Apache만 이식하고 NOTICE.md를 유지한다(catbus MIT,
   pyJianYingDraft Apache-2.0, RapidOCR Apache-2.0, OFL 폰트).
7. 캡차·차단을 자동 우회하지 않는다. 감지하면 job을 blocked로 두고 사용자에게 verifyUrl을 보여준다
   (§12.5). 캡차 솔버·프록시 로테이션·UA 스푸핑을 넣지 않는다.
8. 로그에 쿠키·토큰·세션ID·API 키를 남기지 않는다(x-goog-api-key: ***, unb=***, sessionid=***).
   URL은 쿼리를 제거하고 기록한다.
9. API 키(Gemini 5개·YouTube Data API·쿠팡·유료 TTS)는 DPAPI(CryptProtectData)로 암호화해
   **api_keys(키 풀) 또는 settings(is_secret=1, 그 밖의 비밀)** 에만 저장한다. 화면에는 마지막 4자만 표시하고, 전체 키를 복사하는 버튼을
   만들지 않는다(§7.3). 키는 서버·클라우드로 보내지 않는다.
10. 되돌릴 수 없는 일은 자동으로 하지 않는다(§15 D40): 업로드는 마지막 '게시' 버튼 앞에서 멈추고
    (기본 ON), 링크 페이지는 로컬 생성만 하며 우리가 호스팅하지 않는다. 자동 게시·대량 자동 게시·
    벤더 도메인 대행은 제품 요구사항이 아니다.
11. 상태(ST1~ST7)는 산출물 증거로만 계산한다(§2.4). 화면에서 수동으로 올리지 않는다. 유일한 예외는
    ST7의 [끝으로 표시]다.

[코딩 규칙]
- TS: strict, any 금지(불가피하면 unknown + 좁히기), zod로 경계 검증, 순수 함수는 packages/에.
- Python: type hints + pydantic, loguru, aiosqlite, pytest. 서비스 로직은 api/가 아니라 core/·도메인 모듈에.
- 공유 계약(timeline·SourceItem·DraftParams·SelectionManifest)은 packages/와 sidecar가 같은 스키마를
  쓰게 하고, 불일치는 테스트로 잡는다(fixture 1개를 양쪽에서 읽는 parity test).
- DraftParams는 총 94개(기본 노출 18 + 고급 76)다. 개수를 스키마 테스트로 고정한다(§8.3).
- 주석은 "왜"만 적는다. 설계안 절 번호를 주석에 남긴다(예: # §4.6 원본 해상도 복원).

[작업 방식]
- 이번 프롬프트에 적힌 범위만 바꾼다. 무관한 리팩터링·파일 이동·의존성 추가를 하지 않는다.
- 새 라이브러리가 필요하면 설계안 §10.2 스택과 비교해 한 줄로 근거를 적는다.
- 설계안에 없는 제품 결정이 필요하면 임의로 정하지 말고, 선택지 2개 + 추천 + 영향받는 파일을
  적고 멈춘다.
- 실패 시: ① 시도한 것 ② 실제 오류 메시지 ③ 다음 후보 2개를 3줄로 적고 멈춘다.
- 완료 보고는 항상: 바꾼 파일 목록 / 실행한 검증 명령과 결과(붙여넣기) / 남은 리스크 3줄.
```

---

## 2. Phase 0 — 스파이크 (S1~S7)

Phase 0의 목적은 **구현이 아니라 판정**이다(설계안 §14.1·§14.2). 기간은 **2주**이고, 각 판정은 `docs/adr/0001-phase0-결과.md`에 "통과 / 실패 / 부분 + 근거 명령·수치"로 남긴다. 실패면 §14.2의 분기를 따른다.

| Step | 스파이크 | 판정 대상 | 통과 기준(설계안 §14.2) | 실패 시 분기 |
|---|---|---|---|---|
| P0-1a~1d | — (스캐폴딩) | 저장소·DDL·정본 계약·사이드카 뼈대 | `npm run dev`로 창이 뜨고 job이 돈다 | 없음(다음 Step 진행 불가) |
| P0-2a | **S1**(전반) | 링크 1개 → 분석·질의 세트 | URL 10종 판별 + 프레임 6~8장 + `AnalysisCard` | 프레임 없이 메타 분석으로 축소 |
| P0-2b | **S1** | 더우인·샤오홍슈 검색·정렬·다운로드 | 각 5건+, 더우인 `stats` 포함 여부 확인 | catbus 실패 시 mediacrawl, 알리 제외 |
| P0-2c | **S1·S2** | 타오바오(Playwright)·알리 + 원본 복원 | 타오바오 카드 5건+영상 1건, 복원 20케이스 | 복원 규칙 수동 보정 |
| P0-2d | **S2** | SourceItem·3층 정렬·장바구니·지연 상세·`이미 만든 영상` | 4소스 중 3소스 5건+ 정규화, 120항목 골든, 2,000행 50ms | 정렬 축 단순화(백분위 생략) |
| P0-3a | **S6** | 내장 브라우저 담기 | 3플랫폼 중 2개 이상 담기·세션 유지 | URL 입력 방식으로 축소 |
| P0-3b | **S2·S6** | 담기 → 다운로드 → `selection.json` | 3건 저장·이미지 ≥720px·중복 1건 + manifest + 동결 스키마 | 동결은 편 생성 시점으로 이동 |
| P0-4a | **S3** | 22초 9:16 단일 패스 렌더 | 재생·길이 오차 ±40ms | 단계별 제외로 원인 특정 |
| P0-4b | **S3** | TTS·Whisper·한국어 ASS | 줄별 길이·단어 타임스탬프·동봉 폰트 렌더 | 자막 싱크 근사(비례 배분) |
| P0-4c | **S3** | 블러 영역 + OCR·비전 글자 판별 + 22초 완성 | 영역 1곳이 모든 클립에서 가려짐, 판별 3단계 동작 | 글자 판별은 OCR 단독 + 수동 확정 |
| P0-5a | **S4(G1 전반)** | OpenCut-classic 로컬 실행 | 에디터 화면 로드 + 외부 호스트 목록 | 출구 ② 삭제(MP4·초안만) |
| P0-5b | **S4(G1)** | 프로젝트 주입·열기·export | 요소 수 일치 + MP4 저장 | 출구 ② 삭제 |
| P0-6a | **S5** | 캡컷 5.9 초안 | 초안이 열리고 자막·클립 보임 | "생성만"으로 축소 |
| P0-6b | **S5** | 초안 폴더 연결 UX·실패 폴백 | 쓰기 테스트 + MP4 폴백 | 폴더 수동 안내만 |
| P0-7a | **S7①** | Gemini 키 5개 로테이션 | 한도 소진 시 자동 전환 + 리셋 시각 표시 | 키 2개 수동 전환으로 축소 |
| P0-7b | **S7②③** | 업로드 반자동(유튜브·인스타) | **게시 버튼 앞에서 멈추고** 사용자가 누르면 올라감 | "폼 채우기 + 문구 복사"로 축소 |
| P0-8 | — | 판정 정리 | S1~S7·G1 전부 판정 + 근거 | Phase 1 범위 조정 |

> `S1~S7`은 **스파이크 번호**이고 `ST1~ST7`은 **편 상태**다. 같은 숫자가 다른 뜻이므로 문서·코드·커밋에서 항상 접두사를 붙인다.

---

### P0-1a · 워크스페이스 스캐폴딩

- **목표(역할)**: `shop-shorts` 워크스페이스를 설계안 §10.3 트리대로 세우고, 빌드·테스트가 도는 최소 골격을 만든다.
- **참조**: 설계안 §10.3 저장소 레이아웃, §10.3 모듈 경계, §10.2 스택, §14.4 스캐폴딩
- **수정/생성**: `package.json`, `tsconfig.base.json`, `.gitignore`, `README.md`, `AGENTS.md`, `apps/desktop/`, `apps/web/`, `packages/{timeline,board,editor,ui}/`, `sidecar/app/{api,core,collect,media,vision,audio,compose,export,ai,projects}/`, `sidecar/vendor/`, `tools/`, `docs/adr/`
- **완료 기준**: 설치·빌드가 0으로 끝나고, 디렉터리 트리가 §10.3과 일치하며, `git status`가 깨끗하다.

```text
[P0-1a] 저장소 스캐폴딩
설계안 §10.3, §10.2, §14.4를 근거로 shop-shorts 워크스페이스를 만든다.

1) npm workspaces 루트: workspaces = ["apps/*", "packages/*"]. Node 22 LTS 기준.
2) §14.4의 명령을 실행하되, 생성물이 §10.3 트리와 다르면 트리를 §10.3에 맞춘다:
   apps/desktop(main·preload·electron-builder.yml), apps/web(Vite React),
   apps/web/src/features/{home,start,board,script,edit,meta,publish,downloads,eraser,batch,settings}
   (기능 폴더 11개는 빈 index.ts로 먼저 만든다 — 6단계 화면·유틸의 자리다),
   packages/{editor,timeline,board,ui}, sidecar/app/{api,core,collect,media,vision,audio,compose,export,ai,projects},
   sidecar/vendor/{node.exe,catbus,mediacrawl,ffmpeg,fonts}, tools/{fetch-vendor.mjs,make-installer.mjs,spikes/},
   docs/{adr/, archive/}.
   - packages/*는 package.json(name: @shop-shorts/timeline 등) + src/index.ts 를 가진 빈 패키지.
   - sidecar/app/*/__init__.py 를 만들고, api/·core/·collect/·media/·vision/·audio/·compose/·export/·
     ai/·projects/ 에 이 문서의 Step이 지목한 파일명대로 빈 모듈을 만든다(내용은 해당 Step에서).
3) Python 3.11 venv(sidecar/.venv) + requirements.txt. 패키지는 §14.4 목록 그대로:
   fastapi, uvicorn[standard], pydantic, aiosqlite, loguru, pillow, faster-whisper, edge-tts,
   playwright, imagehash, numpy, pyyaml, httpx, rapidocr-onnxruntime (+ pytest, pytest-asyncio 는 dev).
4) 루트 스크립트: dev:web, dev:desktop, sidecar:dev, build, test:web(vitest), test:py(pytest),
   dist:win(electron-builder). TS는 strict, paths 별칭(@shop-shorts/*)을 tsconfig.base.json 에 정의.
5) .gitignore: node_modules, .venv, dist, dist-electron, release, data, cache, profiles, *.db*, 
   sidecar/vendor/{node.exe,ffmpeg,catbus,mediacrawl}.
6) AGENTS.md 에 §1 공통 프리앰블 전문을 그대로 넣는다.
7) docs/adr/README.md 에 "결정 기록 형식: 배경/선택지/결정/근거/영향"을 적는다.

하지 말 것: 제품 로직 작성, 의존성 임의 추가, 화면 구현, sidecar/vendor 에 바이너리 커밋,
packages 이름을 @shop-shorts/ 밖으로 바꾸기.

검증(로그를 붙일 것):
- npm install && npm run build -w apps/web 성공(빈 앱이라도)
- sidecar: source .venv/Scripts/activate && python -c "import app, fastapi, loguru"
- 트리 출력(tree -L 3 또는 dir /s /b)이 §10.3과 일치
```

---

### P0-1b · 사이드카 부트스트랩 + Electron 셸 최소

- **목표(역할)**: Electron 셸과 Python 사이드카를 실제로 띄워 토큰 인증·SSE로 연결한다.
- **참조**: 설계안 §10.1 프로세스 구성, §10.3 `%LOCALAPPDATA%` 구조, §10.6 API·이벤트, §14.4 스캐폴딩
- **수정/생성**: `sidecar/app/main.py`, `sidecar/app/core/{events,logging,paths}.py`, `apps/desktop/src/{main.ts,sidecar.ts,preload.ts}`, `apps/web/src/{main.tsx,App.tsx}`
- **완료 기준**: 앱을 띄우면 창이 뜨고 `/health`가 200이며, SSE로 `log` 이벤트 1건이 도착하고, 토큰이 로그·디스크에 없다.

```text
[P0-1b] 사이드카 부트스트랩 + Electron 셸 최소
설계안 §10.1, §10.3, §10.6, §14.4를 근거로 한다.

1) sidecar/app/main.py
   - SIDECAR_TOKEN 없으면 기동 거부(exit 2), SIDECAR_PORT 필수. 127.0.0.1 바인딩만(0.0.0.0 거부).
   - GET /health → {ok:true} (인증 없음)
   - GET /api/events → SSE. 이벤트 이름은 설계안 §10.6의 5종 그대로:
     job / key / risk / stage / log. data 는 JSON 한 줄.
   - 전역 예외를 {ok:false,data:null,error:{code,message}} 로 감싸는 핸들러.
   - 개발 모드에서만 POST /api/_debug/emit → log 이벤트 1건 발행.
2) sidecar/app/core/paths.py: %LOCALAPPDATA%\ShopShorts\{app,data,projects,logs,cache,profiles,config}
   를 pathlib로 계산. safe_join(root, *parts) 로 루트 밖 탈출을 거부. 한글·공백 경로 그대로 처리.
3) sidecar/app/core/logging.py: loguru, logs/app-YYYY-MM-DD.log 20MB/14일 로테이션,
   쿠키·토큰·sessionid·API 키 마스킹 필터, URL은 쿼리 제거.
4) apps/desktop/src/main.ts: 단일 인스턴스(app.requestSingleInstanceLock), BrowserWindow(1280x860,
   contextIsolation:true, nodeIntegration:false, sandbox:true), 개발/패키지 분기 로드.
5) apps/desktop/src/sidecar.ts: sidecar spawn + SIDECAR_TOKEN/SIDECAR_PORT 전달,
   /health 폴링(최대 30초), 비정상 종료 시 1회 재시작, 토큰은 메모리에만.
6) apps/desktop/src/preload.ts: contextBridge로 app.sidecarInfo()만 노출({baseUrl, token}).
   파일시스템·child_process·ipcRenderer 원본은 노출하지 않는다. ipcMain.handle('sidecar:info')는 main.ts.
7) apps/web: 빈 셸 + "사이드카: 연결됨/끊김" + SSE log 이벤트 1건을 출력하는 디버그 뷰.

하지 말 것: 토큰을 localStorage·파일·콘솔에 남기기, nodeIntegration 켜기, 원격 URL 로드,
SSE 이벤트 이름을 board 같은 옛 이름으로 만들기(§10.6은 job/key/risk/stage/log).

검증:
- npm run sidecar:dev (SIDECAR_TOKEN=test SIDECAR_PORT=8799) → curl /health 200
- npm run dev → 창이 뜨고 디버그 뷰에 log 이벤트 1건 표시
- 사이드카 강제 종료 → 5초 내 1회 재시작 로그
- grep -r "<발급한 토큰 값>" . (data/, logs/ 포함) 결과 0건
```

---

### P0-1c · SQLite DDL 초기화 + 크래시 복구

- **목표(역할)**: 설계안 §10.5의 테이블·컬럼을 그대로 적용해 데이터 계층과 크래시 복구(`running→queued`)를 확보한다.
- **참조**: 설계안 §10.5 SQLite 핵심 테이블·운영 규칙, §2.5 편 번호 채번, §4.5 `item_uses`, §8 D1~D9, §10.5 `renders` kind
- **수정/생성**: `sidecar/app/core/db.py`, `sidecar/app/migrations/0001_init.sql`, `sidecar/tests/test_db.py`
- **완료 기준**: 새 데이터 폴더에서 §10.5의 테이블이 모두 생기고, 두 번 실행해도 안전하며, `running→queued` 복구와 멱등 인덱스가 동작한다.

```text
[P0-1c] SQLite DDL 초기화
설계안 §10.5 의 테이블·컬럼을 migrations/0001_init.sql 로 옮긴다. 전문 DDL은 archive v2.2 §11.4를
바탕으로 하되, 아래 v3.0 차이를 반영한다(차이가 나면 v3.0 §10.5가 우선).

[테이블 — §10.5 순서]
1  projects: id, title, product_id, timeline_path, cover_path, project_no(UNIQUE, 재사용 금지),
   stage(ST1~ST7 캐시), stage_progress, stage_updated_at, finished_at(ST7 [끝으로 표시]),
   archived_at, deleted_at(휴지통 30일), created_at, updated_at
2  products: id, source(coupang|manual), external_id, name, price, currency, image_url, category,
   brand, queries_json(QuerySet 재사용), phash, affiliate_url, raw, fetched_at, UNIQUE(source, external_id)
3  scan_batches: id, title, platform, bundles_json, extra_keywords_json, pages, time_range, sort,
   estimate_min, items_found, state(queued|running|paused|done|failed|canceled), created_at, finished_at
4  keyword_bundles: id, name_ko, platform, keywords_json, negatives_json, count, default_pages,
   default_time, default_sort, is_builtin, version, updated_at
5  board_sessions: id, project_id(NULL 허용), scan_batch_id, query_json, state_json, created_at,
   CHECK(project_id IS NOT NULL OR scan_batch_id IS NOT NULL)
6  source_items: id(platform:item_id), session_id, platform, item_id, url, title, text, author_json,
   cover_url, video_count, image_count, duration_sec, aspect, m_views, m_likes, m_comments, m_collects,
   m_shares, m_sales, display_json, exactness(exact|rounded|unknown), price, currency, published_at,
   matched_query, relevance, duplicate_group, used_at, used_project_id, detail_state
   (none|queued|partial|done|blocked), detail_fetched_at, batch_id,
   origin(auto|pick)  ← §12.3: 자동 수집과 직접 고르기를 같은 테이블에서 구분, raw, fetched_at,
   UNIQUE(session_id, platform, item_id)
7  source_item_details: source_item_id PK, detail_json, fetched_at, expires_at(기본 7일), version
8  item_uses: source_item_id, project_id, used_at, stage(selected|rendered),
   PRIMARY KEY(source_item_id, project_id)   ← §4.5 "이미 만든 영상"의 근거
9  media_assets: id, project_id, source_item_id, platform, item_id, kind(video|image|detail),
   origin_url, origin_url_norm(UNIQUE), path(UNIQUE), proxy_path, thumb_path, width, height,
   duration_sec, bytes, sha256, phash, quality(ok|lowres), status(pending|partial|done|failed|blocked),
   created_at
10 selections: project_id PK, items_json(파일이 정본, DB는 미러), created_at, updated_at
11 jobs: id, project_id, scan_batch_id, parent_id, kind, status(queued|running|paused|blocked|failed|
   canceled|done), priority, payload, result, payload_hash, progress, attempts, error_code,
   error_message, worker(sidecar|catbus|playwright|ffmpeg), started_at, finished_at, created_at
   + idx_jobs_status, UNIQUE idx_jobs_idem(project_id, kind, payload_hash) WHERE status IN
   ('queued','running','done'), UNIQUE idx_jobs_idem_batch(scan_batch_id, kind, payload_hash)
   WHERE scan_batch_id IS NOT NULL AND status IN ('queued','running','done')
12 draft_stages: project_id, stage(D1~D9), input_hash, output_path, output_json, ms, created_at,
   PRIMARY KEY(project_id, stage, input_hash)
13 renders: id, project_id, timeline_hash, kind(preview|final|draft|tproject), path, encoder, duration,
   bytes, wall_ms, created_at
14 uploads: id, project_id, platform, url, published_at, state, error_message, created_at
15 api_keys: id, label, provider(google|anthropic|openai|xai), secret_enc(DPAPI), state
   (active|idle|quota|invalid), quota_reset_at, last_used_at, last_error, usage_today(JSON), created_at
16 sessions: platform PK, state(ok|expired|missing|blocked), account, last_checked, note
17 settings: key PK, value, is_secret   ← 쿠팡 키·YouTube 키처럼 키 풀 밖 비밀은 is_secret=1
(+ 선택) stage_events: id, project_id, stage, direction, reason, created_at — 감사용. 화면 표시 아님.

[구현]
1) core/db.py: aiosqlite 연결 팩토리.
   - PRAGMA journal_mode=WAL, foreign_keys=ON, busy_timeout=5000
   - migrate(): PRAGMA user_version 로 버전 관리, 0001_init.sql 을 1회만 적용(멱등)
   - startup(): migrate 후 settings 기본값 시드(아래 키) — 없을 때만 넣는다.
     collector.concurrency.search=2, .download=3, .ocr=2, .tts=2, .ai=2, .render=1, .exporter=1,
     scan.concurrency=1, scan.secPerPage=70, scan.dailyKeywordPage=120, collect.dailyItems=300,
     collector.maxResultsPerSource=30, collector.queriesPerProduct=3, collector.timeoutSec=90,
     media.maxItemBytes=314572800, media.maxBatchBytes=3221225472, media.minFreeBytes=3221225472,
     cache.maxGb=30, board.maxSelection=60, render.loudnessLufs=-14, ui.locale=ko,
     aiBudgetKrw=0, project_no_seq=0, scriptSecPerChar=0.055, lastPresetId=''
   - recover_jobs(): status='running' → 'queued', attempts 유지. 'blocked'는 건드리지 않는다(§10.5).
2) backup(): data/app.db → data/backup/app-YYYYMMDD.db (7개 유지) 함수 + 스케줄 훅 자리.
3) 테스트(test_db.py):
   - 빈 임시 폴더 → startup() → §10.5의 17개 테이블 + 인덱스 존재
   - startup() 2회 호출 → 예외 없음, user_version 그대로
   - jobs 에 (project_id, kind, payload_hash) 중복 INSERT(status='queued') → IntegrityError
     / status='failed' 로 바꾼 뒤 같은 조합 INSERT → 성공
   - running job 1건 + blocked job 1건 → recover_jobs() → running만 queued
   - source_items.origin 기본값 auto, item_uses PK 중복 거부, renders.kind CHECK 값
   - PRAGMA journal_mode 가 'wal'

하지 말 것: 테이블·컬럼명 변경, ORM 도입, D1~D9 대신 S1~S11 사용, renders kind 에 jianying/opencut
(§10.5는 draft|tproject), api_keys·uploads 생략, 키를 평문 컬럼에 저장.

검증: pytest -q sidecar/tests/test_db.py (전부 통과, 로그 붙이기) + sqlite3 app.db ".tables"
```

---

### P0-1d · `packages/timeline` 계약 골격 (정본 스키마)

- **목표(역할)**: 정본 `timeline.json`의 타입·불변식·원자 저장·exporter 변환 경계를 코드로 고정한다.
- **참조**: 설계안 §10.4 데이터 계약, §11.1 셸 전략, §11.2 자막·오버레이, §8.2 `locked`, §11.4 µs, §11.5 tick
- **수정/생성**: `packages/timeline/src/{schema.ts,validate.ts,time.ts,save.ts,index.ts}`, `packages/timeline/src/__tests__/*.test.ts`, `packages/timeline/fixtures/timeline.example.json`
- **완료 기준**: §10.4 계약이 zod로 파싱되고, 불변식(겹침·절대경로·Rect·locked)이 규칙대로 처리되며, 초↔µs/tick 변환이 exporter 경계에서만 동작한다.

```text
[P0-1d] packages/timeline 계약 골격
설계안 §10.4, §11.1, §11.2, §8.2 를 근거로 한다. 이 패키지가 정본 계약의 유일한 정의다.

1) src/schema.ts: §10.4 Timeline 을 그대로 정의한다.
   - schemaVersion: "3.0", id, meta{title, titleLines?[2], productName?, productUrl?, affiliateUrl?,
     disclosure, createdAt, updatedAt}, canvas{1080,1920,30,background}, duration,
     tracks[](kind video|audio|text|sticker|effect, index 오름차순), markers[], presets{titleBar,badge,
     subtitle}, draft{paramsHash, stageHashes Record<D1..D9,string>, manualLocks[]},
     attribution[]{platform,author?,url}, seo?{title,description,hashtags,pinnedComment,cta},
     render?{encoder,crf,loudnessLufs}.
   - Clip 공통 {id,start,duration,enabled,locked?,origin?}. VideoClip{source{path,proxyPath,in,out,
     width,height,fps,sha256}, fit:"cover"|"contain", transform, keyframes?, speed, filters[], volume,
     muteOriginal?}, TextClip{text, style, box?, animation?, highlight{ranges,color}, words[]}.
   - Filter 유니온: region_blur{rect, mode:"boxblur"|"delogo", strength, feather} | region_cover |
     crop | color | lut. Rect 는 0~1 정규화.
   - 선택 필드는 optional 로 두어 v2.x 파일도 읽히게 한다(마이그레이션은 읽을 때).
2) src/validate.ts: §10.4 불변식
   - duration 은 max(start+duration) 계산값을 우선(저장값과 다르면 계산값 + 경고 반환)
   - 같은 트랙 안 클립 시간 겹침 → 앞 클립을 잘라 겹침을 없애고 경고(중단하지 않음)
   - source.path 는 상대경로만, ".."·절대경로·드라이브 문자 거부
   - Rect 모든 값 0~1 클램프(거부 아님), locked 클립은 어떤 정규화도 건드리지 않음
   반환형: {ok:true, timeline, warnings[]} | {ok:false, errors:[{path,message}]}
3) src/time.ts: 정본은 **초(float)**.
   - toMicros(sec)=Math.round(sec*1_000_000) — CapCut exporter 전용
   - toTicks(sec)=Math.round(sec*120_000) — OpenCut exporter 전용
   - xfade 겹침을 반영한 start 재계산 relayoutWithTransitions(clips) → 총 길이 반환.
   - 0.1초=12000 tick, 2.4초=2400000µs 테스트 포함. 정본 값을 tick/µs로 저장하는 API 는 만들지 않는다.
4) src/save.ts: 원자 저장(tmp → fsync → rename, .bak 1개 유지), 손상 시 .bak 자동 복구·경고.
5) fixtures/timeline.example.json: §10.4 구조의 22초 예시(영상 5클립·자막·제목 2줄·블러 1영역·
   attribution·draft.stageHashes D1~D9). 축약하지 말 것.
6) 테스트: 예시 파싱 / 겹침 → 앞 클립 보정+경고 / 절대경로 거부 / Rect 1.2 → 1.0 클램프 /
   locked 보존 / µs·tick 왕복 / 전환 0.25초 2개일 때 총 길이 = 클립 합 - 0.5 / .bak 복구.

하지 말 것: 정본 시간을 ms·tick·µs로 바꾸기, 정규화 좌표를 픽셀로 저장, Clip 종류 추가,
v2.x의 schemaVersion "2.0"으로 되돌리기, 불변식 위반을 조용히 통과.

검증: npm run test -w @shop-shorts/timeline (통과 로그 + 불변식 케이스 표)
```
---

### P0-2a · 시작 입력 판별 + 깊은 분석 (S1 전반)

- **목표(역할)**: 3개 카드의 입력(링크·영상 / 제품명·릴스)을 한 파일의 표로 판별하고, 벤치마킹 영상에서 프레임·구조를 읽는 "깊은 분석"을 검증한다.
- **참조**: 설계안 §3.1 카드 ①·URL 판별 표, §3.4 카드 ③, §3.5 깊은 분석 A1~A4, §13.4 저작권 경계
- **수정/생성**: `sidecar/app/collect/urls.py`(제품 코드), `sidecar/tests/test_urls.py`, `tools/spikes/01_collect/{resolve_probe.py,analyze_probe.py,fixtures/}`
- **완료 기준**: §3.1 표의 모든 입력 형태가 올바른 모드로 분류되고, 유튜브 쇼츠 1건에서 프레임 6~8장 + `AnalysisCard`(mock LLM 포함)가 나온다.

```text
[P0-2a] 입력 판별 + 깊은 분석 스파이크
설계안 §3.1, §3.4, §3.5 를 근거로 한다.

1) sidecar/app/collect/urls.py (제품 코드 — 여기만 남는다)
   - classify(url) -> {mode:"product"|"benchmark"|"video_direct"|"keyword", platform, id}
     §3.1 표의 모든 행을 행 단위로 관리:
     coupang.com/vp/products/{id}, link.coupang.com/a/{x} → product(coupang, 리다이렉트 추적)
     item.taobao.com/item.htm?id=, detail.tmall.com/…, m.tb.cn/{x} → product(taobao)
     aliexpress.com/item/{id}.html → product(aliexpress)
     douyin.com/video/{id}, v.douyin.com/{x} → video_direct(douyin)
     xiaohongshu.com/explore/{id}, xhslink.com/{x} → video_direct(xhs)
     youtube.com/shorts/{id}, youtu.be/{id}, watch?v= → video_direct(youtube)
     tiktok.com/@…/video/{id}, vm.tiktok.com/{x} → video_direct(tiktok)
     instagram.com/reel/{id}, /p/{id} → video_direct(instagram)
     bilibili.com/video/{BV…} → video_direct(bilibili)
     그 외/텍스트만 → keyword
   - 첫 링크가 대표 영상(§3.1). 최대 12개까지 받고, 인식 못 한 줄은
     {mode:"unsupported", reason} 로 돌려 화면이 빨간 테두리를 그린다.
   - 리다이렉트 추적: httpx HEAD/GET 우선, JS 리다이렉트만 Playwright. 최종 URL로 재분류.
2) tests/test_urls.py: 위 형태 각 1개 + 오탐 3개(다른 커머스 URL, 검색어만, 빈 문자열) → 16케이스 이상.
3) tools/spikes/01_collect/analyze_probe.py — §3.5 깊은 분석
   - 입력 URL 1건 → 영상 저장(yt-dlp 있으면 사용, 없으면 썸네일+oEmbed 메타만) →
     ffmpeg 대표 프레임 6~8장 추출(analysis/{id}/frames/*.jpg, 균등 간격) — A1
   - LLM 구조화 출력 1회(키 없으면 fixtures/analysis_card.mock.json) → A2
     AnalysisCard {sourceUrl, platform, summary, features[3~6], keywords{ko,en,zh,ja},
     productImages[], category?, brand?, frames[{t,path}]}
   - 키워드마다 '+' 승격 → QuerySet 갱신 JSON — A3. 요약 제품명으로 쿠팡 검색 후보 3개 — A4(선택).
   - 프레임은 analysis/ 폴더에만 두고 media/로 복사 금지(§3.5 저작권 경계, §13.4).
   - 영상을 못 받으면(로그인·지역) 자막·설명·썸네일만으로 분석하고 "프레임 없이 분석됨" 배지를 단다.
4) 카드 ③의 국내 인기 릴스로 찾기(얕은 분석)도 이 Step에서 판별만 확인한다: 링크가 오면 영상을 받지 않고 공개 메타
   (캡션·해시태그·OG 이미지)만 읽는 경로(§3.4). 실제 생성은 P1-2d.
5) 결과 요약을 docs/adr/0001-phase0-결과.md 의 S1 절에 붙인다(판별 16케이스, 프레임 수, 소요 초, 실패 사유).

하지 말 것: 프레임을 소재로 쓰기, 영상 원본을 프로젝트 media/에 넣기, LLM 키 하드코딩,
지원하지 않는 링크를 조용히 keyword 로 처리(반드시 unsupported).

검증:
- pytest -q sidecar/tests/test_urls.py
- python tools/spikes/01_collect/analyze_probe.py --url "https://youtube.com/shorts/<id>"
  → analysis/<id>/frames/ 6~8장 + analysis_card.json (필드 누락 0)
```

---

### P0-2b · catbus 래퍼: 더우인·샤오홍슈 검색·정렬·다운로드 (S1)

- **목표(역할)**: catbus CLI로 더우인·샤오홍슈의 검색·정렬·다운로드가 실제로 되는지, 지표(`stats`)가 오는지 확인한다.
- **참조**: 설계안 §12.1 소스 역할, §12.2 catbus 매핑·종료코드, §12.5 호출 예절, §4.2 지표의 진실
- **수정/생성**: `sidecar/app/collect/catbus.py`, `sidecar/tests/test_catbus_envelope.py`, `tools/fetch-vendor.mjs`, `tools/spikes/01_collect/catbus_probe.py`
- **완료 기준**: 더우인 5건(정렬 적용) / 샤오홍슈 5건 / 영상 1건 다운로드, 종료코드 2~7 매핑 단위 테스트 통과.

```text
[P0-2b] catbus 래퍼 스파이크
설계안 §12.1, §12.2, §12.5, §4.2 를 근거로 한다.

1) tools/fetch-vendor.mjs: catbus npm pack tarball 을 sidecar/vendor/catbus/ 에 풀고,
   Node 22 LTS node.exe(sidecar/vendor/node.exe), ffmpeg 정적 빌드, 폰트를 배치.
   각 버전·sha256을 sidecar/vendor/VERSIONS.md 에 기록.
2) sidecar/app/collect/catbus.py
   - run(platform, resource, action, args) -> envelope. 실행 형태:
     {vendor}/node.exe {vendor}/catbus/bin/catbus.js <platform> <resource> <action> ... -o jsonl
   - stdout 의 JSON 봉투만 신뢰(로그·진행률은 stderr → loguru). 봉투:
     {ok, platform, endpoint, resource, action, account, data, page, error}
   - env: CATBUS_HOME=%LOCALAPPDATA%\ShopShorts\profiles\catbus (전용, 다른 사용처와 분리)
   - search: douyin item search <kw> --sort general|popular|latest --type video
               --time all|day|week|half_year --limit N
             xhs    item search <kw> --sort general|latest|popular|comments|collects --limit N
   - media:  {p} item media <item> / download: {p} item download <item> --meta --comments --dir <dest>
   - 종료코드 → 우리 오류코드 매핑(§12.2 표 그대로):
     0 ok / 2 OUR_BUG(USAGE·UNSUPPORTED·CONFIRM_REQUIRED) / 3 AUTH(세션만료) /
     4 NOT_IMPLEMENTED(기능 숨김) / 5 RISK_CONTROL(detail.kind=captcha|rate_limit|blocked) /
     6 NETWORK(백오프 5→20→60초) / 7 UPSTREAM(그 항목만 실패)
   - 타임아웃: 검색 90초, 미디어 해석 30초. 플랫폼별 동시성 1, 검색 간 2~5초 랜덤.
   - auth_status(platform) → sessions 테이블 반영용 상태 문자열.
3) 지표 정규화 규칙(§4.2·§12.2): 샤오홍슈 views 는 항상 null, "1.8万"→18000 + exactness="rounded",
   더우인 stats 없으면 null 유지(0으로 채우지 않는다). display_json 에 원문 보관.
4) tests/test_catbus_envelope.py: fixtures 로 코드 2~7 응답을 넣어 매핑 검증,
   RISK_CONTROL 의 detail.kind 3종 구분, 비정상 JSON(stdout 오염) 처리, 1.8万 파싱.
5) tools/spikes/01_collect/catbus_probe.py: 키워드 1개로 더우인 5건·샤오홍슈 5건을 뽑아
   - 각 항목의 stats 필드 존재 여부(특히 더우인 search 응답의 stats)를 표로 출력
   - 더우인 1건 item media → download 로 cache/media/douyin/{id}/ 에 저장
   - 로그인 상태·소요 초·차단 여부를 출력
6) 결과를 ADR S1 절에 붙인다(소스별 카드 수, stats 유무, 다운로드 성공, 차단 여부).

하지 말 것: catbus 소스 병합·수정, 별도 계정 세션 재사용, 자동 로그인 구현(QR은 사용자에게 보여줌),
같은 계정으로 병렬 호출.

검증:
- pytest -q sidecar/tests/test_catbus_envelope.py
- python tools/spikes/01_collect/catbus_probe.py --kw "무선 청소기" --zh "无线吸尘器"
  → 더우인 5건 + 샤오홍슈 5건 + mp4 1개, 표 출력
```

---

### P0-2c · 타오바오(Playwright)·알리 카드 + 원본 해상도 복원 + 감독 (S1·S2)

- **목표(역할)**: 타오바오 Playwright 수집(카드·상세 영상 URL)과 원본 해상도 복원 규칙, 차단 감지(감독)를 검증한다.
- **참조**: 설계안 §12.4 타오바오·알리, §12.5 감독·호출 예절, §4.6 원본 화질 복원, §13.4 라이선스
- **수정/생성**: `sidecar/app/collect/{taobao.py,aliexpress.py,risk.py}`, `sidecar/tests/{test_original_url.py,test_risk.py}`, `tools/spikes/01_collect/taobao_probe.py`
- **완료 기준**: 타오바오 카드 5건 + 상세 영상 URL 1건, 원본복원 20케이스 통과, 위험 감지 3패턴 테스트 통과.

```text
[P0-2c] 타오바오·알리 + 원본 복원 + 감독 스파이크
설계안 §12.4, §12.5, §4.6, §13.4 를 근거로 한다.

1) collect/taobao.py
   - launch_persistent_context(user_data_dir=profiles/taobao, locale="zh-CN",
     timezone_id="Asia/Shanghai", 실제 UA, --disable-blink-features=AutomationControlled)
   - s.taobao.com/search?q=<kw> → 카드 앵커 수집: 제목, 상점명, 판매량 표시 문자열("2.3万+"),
     썸네일, 상품ID(item.htm / detail.tmall.com 정규식)
   - 판매량은 숫자로 파싱하되 salesDisplay 원문을 함께 보관
   - 상세 페이지 이동 후 응답 가로채기: .mp4 / cloud.video.taobao / mvideo / pcdetail 응답에서
     영상 URL, 상세 이미지 목록, 가격, 옵션 이미지 추출
   - 목록은 무한스크롤 최대 3스크롤. 그 이상은 사용자가 [더 불러오기]를 누를 때만(제품 UI는 P1).
   - 로그인 프로필 없거나 만료 → AUTH_REQUIRED 오류(로그인은 사용자가 headed 창에서 직접)
2) collect/aliexpress.py: 공개 SEO 카드만(제목·가격·주문수·이미지·상품ID). 상세·리뷰 요청 금지(CAPTCHA).
   media_count=0 허용. "이 상품이 중국에서도 팔리는가"의 교차 검증에만 쓴다(§12.1).
3) collect/risk.py: §12.5 의 감지 상수 한 곳
   - URL 패턴: x5sec, punish, captcha, verify, safecheck, login.taobao.com
   - 본문 텍스트: 滑动验证, 安全验证, 请完成验证, 访问过于频繁, 验证码, 异常流量
   - DOM: #nocaptcha, .nc-container, iframe[src*=captcha]
   detect(page) -> None | RiskControl(kind: captcha|rate_limit|blocked, verify_url)
4) urls.py 의 ORIGINAL_RULES 적용 함수 restore_original(url):  ← §4.6
   - /s\d+x\d+_jfs/ → /jfs/, /n\d+/ → /n0/, 쿼리 imageView2|imageMogr2|watermark|x-oss-process 제거,
     알리 _640x640.jpg 같은 크기 세그먼트 제거
   - 치환 후 HEAD 로 Content-Length 비교, 더 작아지면 치환 전 URL 반환
5) tests: test_original_url.py 20예제(§4.6 표 기반), test_risk.py 3패턴 + 오탐 2.
6) tools/spikes/01_collect/taobao_probe.py: 로그인된 프로필로 키워드 검색 → 카드 5건 출력,
   첫 상품 상세에서 영상 URL 1건 캡처. 차단되면 verifyUrl 을 열고 사용자가 직접 푼 뒤
   1회만 재시도하고, 또 걸리면 중단 → ADR 에 사유·스크린샷 경로.

하지 말 것: Crawler/ShoppingPlatImgCatcher 코드 복사, 캡차 자동 해결, 프록시 로테이션,
UA 반복 변경, 새 계정 생성, blocked 상태에서 같은 요청 재시도.

검증:
- pytest -q sidecar/tests/test_original_url.py sidecar/tests/test_risk.py
- python tools/spikes/01_collect/taobao_probe.py --kw "无线吸尘器" → 카드 5건 + 영상 URL 1건(또는 차단 사유)
```

---

### P0-2d · SourceItem·3층 정렬·장바구니·지연 상세·`이미 만든 영상` (S2)

- **목표(역할)**: 4소스 결과를 SourceItem으로 통일하고, 정렬 3층·관련도·중복·지연 상세·이미 만든 영상의 계약을 확정한다.
- **참조**: 설계안 §4.1 카드 필드, §4.2 정렬 3층·관련도, §4.3 장바구니, §4.5 이미 만든 영상, §4.6 중복, §4.7 `selection.json`
- **수정/생성**: `packages/board/src/{source-item.ts,sort.ts,relevance.ts,duplicates.ts,selection.ts}`, `packages/board/src/__tests__/*`, `sidecar/app/collect/{normalize.py,rank.py}`, `packages/board/fixtures/board-120.json`
- **완료 기준**: 120항목 골든 스냅샷 고정, null-last·백분위·동점 규칙 통과, 2,000행 정렬 50ms 이내, 선택 동결 스키마 통과.

```text
[P0-2d] SourceItem 정규화 + 3층 정렬 + 선택 계약
설계안 §4.1~§4.7, §12.2 를 근거로 한다.

1) packages/board/src/source-item.ts: 필드명은 §4.1 표와 DB §10.5 source_items 를 그대로.
   {id(platform:item_id), platform, itemId, url, title, author, coverUrl, videoCount, imageCount,
    durationSec, aspect, metrics{views,likes,comments,collects,shares,sales}, display,
    exactness("exact"|"rounded"|"unknown"), price, currency, publishedAt, matchedQuery, relevance,
    duplicateGroup, detailState("none"|"queued"|"partial"|"done"|"blocked"),
    usedAt, usedProjectId, origin("auto"|"pick"), fetchedAt}
2) sidecar/app/collect/normalize.py: catbus Item / 타오바오 카드 / 알리 카드를 SourceItem dict 로.
   - 샤오홍슈 views 항상 null, "1.8万"→18000 + exactness="rounded"
   - 더우인 stats 없으면 null 유지(0 금지). 타오바오는 sales 원문 + 파싱값.
   - fetchedAt 은 ISO(+09:00). 같은 세션 안의 값만 비교한다.
3) packages/board/src/sort.ts: sortItems(items, key, dir, mode)
   - L1 단일 지표: null 은 방향과 무관하게 항상 뒤(null-last). 0 과 null 을 구분.
   - L2 소스 내 백분위: 소스별 지표(더우인 likes / 샤오홍슈 likes / 타오바오 sales / 알리 주문수)를
     그 소스 결과 집합 안에서 0~100 백분위로 변환해 소스 간 비교
   - L3 종합 인기: 0.45*relevance + 0.30*인기백분위 + 0.15*소재풍부도 + 0.10*최신성
   - 동점은 (relevance desc, id asc) 안정 정렬. 원본 배열은 변경하지 않는다.
   - 카드 뷰 기본 정렬은 좋아요순, 표 뷰(정밀)는 종합 인기(§4.2 마지막 줄).
4) relevance.ts: 100*(0.40*textSim + 0.25*imageSim + 0.15*brandModelHit + 0.12*mediaRichness +
   0.08*aspectFit) - 25*(부정어 적중), 0~100 클램프. textSim 은 중국어 2~3-gram 자카드 +
   숫자·단위 추출. ≥70 추천 / 50~69 참고(기본 접힘) / <50 낮음.
5) duplicates.ts: ① 정규화 URL ② sha256 ③ (선택) 첫 프레임 pHash(해밍 ≤10) + 제목 유사도 ≥0.7.
   duplicateGroup 은 대표 1건 + 멤버 목록. 같은 상품의 다른 영상은 중복이 아니다.
6) selection.ts: SelectionManifest(§4.7) 타입 — schemaVersion "1.0", projectId, createdAt,
   representative, querySet{ko,zh…}, items[{sourceItemId, order, role(hook|product|feature|proof|cta),
   media[]}], attribution[]. order 는 장바구니 순서다(표 순서 아님).
7) `이미 만든 영상`(§4.5): item_uses 에 행이 있는 항목 = usedAt/usedProjectId 채움.
   숨김은 삭제가 아니라 필터다. "이미 만든 37건 숨김 · [보기]"를 위해 숨긴 건수를 별도 집계한다.
   매칭은 같은 플랫폼+item_id·정규화 URL·중복 그룹 멤버·다운로드 후 sha256.
8) 지연 상세(§4.1·D33): 1차 필드와 2차 필드(판매량·가격·원본 URL·해상도·상세 이미지·댓글 20)를
   분리한 타입을 두고, 상세는 detailState 로만 표시한다. 미로딩 값은 null("—")이지 0이 아니다.
9) fixtures/board-120.json: 4소스 × 30건 합성(지표 null 섞기, 한국어/중국어 제목, 중복 2쌍,
   이미 만든 영상 3건). 골든: 종합 인기·좋아요(백분위)·판매량(원값) 3가지 정렬의 id 순서를 파일로 고정.
10) 성능: 2,000건 정렬 50ms 이내, 120건 필터+정렬 20ms 이내. python rank.py 와 id 순서 parity.

하지 말 것: 서버에서 정렬(정렬은 클라이언트 순수 함수, §4.2), null 을 0 으로 채우기,
소스별 지표를 한 축으로 합치기, 이미 만든 영상을 삭제로 구현, 상세 값을 1차 목록에 넣기.

검증: npm run test -w @shop-shorts/board / pytest -q sidecar/tests/test_normalize.py
(골든 스냅샷 diff 0, 성능 수치 출력)
```
---

### P0-3a · 내장 브라우저 `WebContentsView` + 담기 (S6)

- **목표(역할)**: 앱 안 브라우저에서 사용자가 직접 고르고 담는 경로(로그인·세션 포함)를 검증한다.
- **참조**: 설계안 §12.3 직접 고르기, §10.1 [4c], §13.4 약관·자동화 경계, §4.3 장바구니
- **수정/생성**: `apps/desktop/src/{pick-browser.ts,preload-pick.ts}`, `apps/web/src/features/board/{PickPage.tsx,PickTray.tsx}`, `tools/spikes/06_pick/`
- **완료 기준**: 3개 플랫폼 중 2개 이상에서 담기 성공, 앱 재시작 후 세션 유지, 초기화 동작, 자동 클릭·스크롤 코드 0건.

```text
[P0-3a] 내장 브라우저 담기 스파이크
설계안 §12.3, §10.1, §13.4, §4.3 을 근거로 한다.

1) apps/desktop: WebContentsView 기반 픽 브라우저
   - 플랫폼 탭: 유튜브·틱톡·인스타·스레드·더우인·샤오홍슈·타오바오 (7개)
   - 파티션: persist:pick-{platform} (플랫폼별 세션 분리). 뷰 크기는 콘텐츠 영역에 맞춰 resize.
   - 툴바: 뒤로/앞으로/새로고침/주소표시/[외부 브라우저로 열기]
   - 검색 URL 템플릿 표(파일 하나): youtube.com/results?search_query={q},
     tiktok.com/search?q={q}, instagram.com/explore/search/keyword/?q={q}, threads.com/search?q={q},
     douyin.com/search/{q}, xiaohongshu.com/search_result?keyword={q}, s.taobao.com/search?q={q}
   - 키워드 칩: QuerySet 의 ko/en/zh/ja. 클릭하면 그 키워드의 검색 URL을 **열기만** 한다
     (다중 검색·자동 스크롤 금지).
   - [로그인 전달]: 사용자가 그 창에서 직접 로그인. 앱은 비밀번호를 받지 않는다.
   - [이 플랫폼 로그인 초기화]: 해당 파티션 데이터 삭제 후 재로드.
2) 담기: 사용자가 [담기]를 누른 순간에만 현재 페이지에서 og:image, og:title, video.duration
   (없으면 null), location.href 를 읽어 {id, platform, url, title, cover, durationSec, pickedAt,
   pageUrl, origin:"pick"} 로 저장. 같은 URL 재담기 → "이미 담았어요" 토스트, 중복 저장 금지.
   스파이크에서는 data/spike/picked.json.
3) PickTray: 오른쪽 고정 트레이(커버·길이·플랫폼 배지·제목·순서·[✕]), 드래그로 순서 변경.
   기본 필터: 10초 미만 제외, 200MB 상한, 참여도 높은 순(정렬은 표시용).
4) 자동화 경계(중요): 페이지를 대신 클릭·스크롤하는 코드를 넣지 않는다. executeJavaScript 는
   "담기" 버튼을 누른 뒤 메타를 읽는 1회 호출만 허용. 이 선이 "자동 크롤러"와 "내가 보는 화면을
   도와주는 도구"를 가른다(§12.3·§13.4).
5) 검증: 틱톡·샤오홍슈·유튜브 3개 탭에서 담기 시도 → 2개 이상 성공. 앱 재시작 후 로그인 유지 확인.
   초기화 후 로그아웃 상태 확인. 스크린샷을 docs/adr/ 에 경로로 남긴다.

하지 말 것: 자동 로그인·쿠키 추출, 무한 스크롤 자동화, DOM 자동 클릭, 외부 사이트에 우리 스크립트 주입,
자동 다중 검색.

검증:
- npm run dev → 3개 플랫폼 담기 결과를 ADR S6 절에 기록(성공/실패·사유)
- grep -rn "scrollTo\|querySelector.*click" apps/desktop/src/pick-browser.ts → 0건
```

---

### P0-3b · 담은 영상 3건 → 다운로드 → `selection.json` 초안 (S2·S6)

- **목표(역할)**: 담은 3건을 내려받아 파일·매니페스트를 남기고 선택 동결(`selection.json`)까지 이어 본다.
- **참조**: 설계안 §4.6 다운로드·파일 규칙, §4.7 선택의 동결, §12.3 다운로드, §2.2 ST1
- **수정/생성**: `sidecar/app/media/download.py`(최소), `apps/desktop/src/downloads.ts`, `tools/spikes/06_pick/download_probe.py`
- **완료 기준**: 담은 3건이 `cache/media/{platform}/{itemId}/`에 저장되고(이미지 ≥720px) `manifest.json`이 남으며, 중복 1건이 링크 처리되고, 트레이 순서가 `selection.json`에 반영된다.

```text
[P0-3b] 담은 영상 3건 다운로드 + selection 초안
설계안 §4.6, §4.7, §12.3, §2.2(ST1) 를 근거로 한다.

1) 담은 항목 3건 다운로드: catbus 가 지원하는 플랫폼이면 item download, 아니면 yt-dlp(있는 경우),
   둘 다 없으면 [원본 링크로 열기]만 제공하고 실패로 기록. 같은 URL 1건을 일부러 다시 담아
   **중복 1건이 링크 처리되는지** 확인한다.
2) 저장 규칙(§4.6): cache/media/{platform}/{itemId}/video_01_{w}x{h}.mp4 + manifest.json
   (origin_url, 정규화 전 URL, 해상도, sha256, bytes, 다운로드 시각, 출처 author/url — 저작권 출처 기록 겸용)
3) apps/desktop/src/downloads.ts: will-download 로 저장 경로를 프로젝트 폴더로 고정,
   완료·실패 이벤트를 렌더러로 전달(§10.1 [2]의 다운로드 가로채기와 같은 패턴).
4) 트레이 [다음: 대본 쓰기 →] 클릭 시 data/projects/spike/selection.json 생성:
   §4.7 스키마(schemaVersion "1.0", projectId, createdAt, representative, querySet{ko,zh},
   items[{sourceItemId, order, role, media[]}], attribution[]) — 순서는 트레이의 위→아래.
   media 는 선택한 것만(영상 1 + 이미지 최대 4).
5) 동결 시 item_uses 에 (source_item_id, project_id, stage='selected') 를 기록하고
   source_items.used_at/used_project_id 를 갱신한다(§4.5·§4.7).
6) 검증: 3건 다운로드 성공(이미지 ≥720px), 중복 1건 링크, ffprobe 로 길이·해상도 확인,
   selection.json 이 스키마와 일치, 트레이 드래그 후 order 재생성 확인, item_uses 행 확인.

하지 말 것: 원본을 프로젝트 폴더에 복사, 파일명에 한글 제목 넣기(경로 길이·특수문자),
다운로드 실패를 조용히 넘기기, 30장 상세 이미지를 전부 selection 에 넣기.

검증: python tools/spikes/06_pick/download_probe.py --picked data/spike/picked.json --limit 3
→ cache/media/... 파일 3건 + manifest.json + data/projects/spike/selection.json + item_uses 3행
  (중복 1건은 파일 재작성 없이 링크)
```

---

### P0-4a · FFmpeg 단일 패스 렌더 골격 (S3)

- **목표(역할)**: FFmpeg 단일 패스로 22초 9:16 렌더의 뼈대(클립·오버레이·오디오)를 세운다.
- **참조**: 설계안 §11.3 렌더, §11.2 자막·오버레이, §10.2 인코더 자동 선택, §14.6 비용
- **수정/생성**: `sidecar/app/core/{ffmpeg.py,caps.py,paths.py}`, `sidecar/app/compose/{render.py,overlays.py}`, `sidecar/tests/test_render_plan.py`, `tools/spikes/03_render/make_assets.py`
- **완료 기준**: 합성 클립 3개로 22초 1080×1920 MP4가 나오고, 길이 오차 ≤40ms, 인코더 폴백 로그가 남는다.

```text
[P0-4a] FFmpeg 렌더 골격
설계안 §11.3, §11.2, §10.2, §14.6 을 근거로 한다.

1) core/caps.py: §10.2 PREF 순서(h264_nvenc → h264_qsv → h264_amf → libx264 veryfast) +
   probe_one_frame(), 결과를 settings('render.encoder')에 캐시, 강제 지정 옵션.
   선택 근거를 로그 1줄로 남긴다.
2) core/paths.py: filter_complex 경로용 정규화(슬래시 /, 따옴표 이스케이프, 한글 경로 허용),
   상대경로 → 절대경로 변환은 여기 한 곳에서만.
3) compose/render.py
   - build_plan(timeline, opts) -> {inputs[], filter_script, output, expectedFrames}
   - 항상 -filter_complex_script 파일 사용(명령 길이 한도 회피, §11.3)
   - 클립 체인: trim(-ss/-to) → scale force_original_aspect_ratio=increase,crop=1080:1920 →
     transform.scale 반영 scale/crop → setsar=1,fps=30 → [vN]
   - 연결: 전환 없으면 concat, 있으면 xfade 체인(offset 은 겹침 반영 start 로 계산 —
     재계산은 packages/timeline 의 relayoutWithTransitions 만 사용)
   - 오버레이: PNG 를 overlay=...:enable='between(t,a,b)' 로 얹기(제목바·배지·(광고))
   - 오디오: BGM volume/afade, 음성 adelay, amix=inputs=2:duration=first:dropout_transition=2,
     loudnorm=I=-14:TP=-1.5:LRA=11
   - 공통 출력: -pix_fmt yuv420p -movflags +faststart -c:a aac -b:a 192k -ar 48000 -r 30
   - 실행 전 plan 을 logs/render-{jobId}.plan.json 으로 저장(실패 재현용)
4) tools/spikes/03_render/make_assets.py: 색+톤 합성 클립 3개(9:16 1080x1920, 16:9 1920x1080, 1:1),
   제목바 PNG 1장, BGM 22초, 무음 음성 트랙 1개 생성.
5) tests/test_render_plan.py: 3클립·전환 0.25초 2개일 때 총 길이 계산, 필터 문자열에 따옴표/한글
   경로가 들어갔을 때 이스케이프 확인, 입력 누락 시 명확한 오류, locked 클립 불변.
6) 실측: NVENC 환경과 libx264 강제 환경의 렌더 초를 ADR S3 절에 기록(§11.3 성능 목표 대비).

하지 말 것: 브라우저 렌더로 대체, 클립별 개별 인코딩 후 재인코딩(단일 패스 원칙, D12),
ffmpeg 를 PATH 에 의존(항상 sidecar/vendor/ffmpeg 사용), 전환 offset 계산을 두 곳에서 구현.

검증:
- python tools/spikes/03_render/make_assets.py --out work/s3
- python -m sidecar.app.compose.render --plan work/s3/plan.json (또는 CLI 래퍼)
- ffprobe -v error -show_entries format=duration:stream=width,height,r_frame_rate out.mp4
  → duration 22.0±0.04, 1080x1920, 30/1
```

---

### P0-4b · TTS + Whisper + 한국어 ASS 자막 (S3)

- **목표(역할)**: edge-tts·faster-whisper·ASS로 한국어 내레이션과 자막이 붙은 초안을 만든다.
- **참조**: 설계안 §5.1.2 텍스트 규칙, §5.1.3 제목 2줄·강조 단어, §5.1.4 목소리·속도·시간표, §11.2 ASS
- **수정/생성**: `sidecar/app/audio/{tts.py,whisper.py}`, `sidecar/app/compose/subtitle_ass.py`, `sidecar/tests/test_ass.py`, `tools/spikes/03_render/tts_probe.py`
- **완료 기준**: 12줄 TTS의 줄별 길이가 나오고, 단어 타임스탬프를 얻어 ASS가 생성되며, 동봉 폰트로 렌더된다.

```text
[P0-4b] TTS + Whisper + ASS
설계안 §5.1.2, §5.1.3, §5.1.4, §11.2 를 근거로 한다.

1) audio/tts.py
   - provider 추상화: edge(기본, ko-KR voices) / gemini(Gemini 키로 호출) / piper(폴백 자리) /
     elevenlabs(키 없으면 비활성)
   - synthesize(line, voice) -> {path: voice/lNN.mp3, durationSec}
   - 캐시 키 hash(text, provider, voiceId, rate, pitch) — 같으면 재합성하지 않는다(D3)
   - rate 0.9~1.2, pitch/volume, sentencePause 는 합성 후 무음 삽입으로 처리
   - 실패 시 예외 → 상위에서 "무음 초안" 배지(§8.5), 원본 길이는 유지
2) audio/whisper.py: faster-whisper large-v3 int8, word_timestamps=True,
   initial_prompt 에 상품명·가격·브랜드 넣기(§13.6 오인식 대응). 실패 시 문장 길이 비례 배분 폴백.
3) compose/subtitle_ass.py: §11.2 형식
   - PlayResX 1080, PlayResY 1920, WrapStyle 2
   - 스타일은 DraftParams 18개 노출 항목(자막 크기 56·높이 0.46·테두리 0·글꼴 Black Han Sans·
     5색 칩)과 [고급] 자막 그룹에서 온다
   - 자동 축소: 14자 이하 62 / 20자 이하 54 / 그 이상 2줄 분할. 줄바꿈은 우리가 계산한 배열을 쓰고
     브라우저 자동 줄바꿈을 끈다
   - sanitize: { } \ 이스케이프, 줄바꿈 \N, 숫자·문장부호 보존
   - 강조 단어는 {\c&H…} 인라인 또는 TextClip.highlight.ranges 로 같은 강조색
   - \fad(120,120). 카라오케 \k 는 선택
4) 동봉 폰트: sidecar/vendor/fonts/ 에 Black Han Sans·Noto Sans KR(정적) + fontsdir 로 ass 필터에 지정.
5) tools/spikes/03_render/tts_probe.py: 12줄 원고 → TTS 12개 + durations 표 + ASS 생성 →
   ffmpeg 로 자막 포함 22초 렌더 → 3프레임 추출.
6) tests/test_ass.py: 14자 분할, 중괄호 이스케이프, 0길이 줄 무시, \N 삽입, 위치 좌표 변환,
   강조 단어 색 적용.

하지 말 것: 폰트를 시스템에 설치했다고 가정, 자막을 이미지로 굽기(자막은 ASS), TTS 실패를 숨기기,
목소리를 바꿀 때 12줄 전체를 무조건 다시 합성(캐시 사용).

검증:
- python tools/spikes/03_render/tts_probe.py --script work/s3/script.txt
  → voice/l01..l12.mp3, durations.csv, subs.ass, preview.mp4
- ffmpeg 로 렌더한 프레임에서 자막이 보이는지 확인(프레임 경로 ADR 첨부)
- 폰트 미설치 환경(다른 PC)에서도 렌더 성공
```

---

### P0-4c · 장면별 블러 영역 + OCR·비전 글자 판별 + 22초 완성 (S3 판정)

- **목표(역할)**: 중국어 자막·워터마크 영역을 가리고, **원본 자막 위치를 OCR 후보 → 비전 모델 판별 → 사용자 확인** 3단계로 찾는 경로를 검증한 뒤 22초 MP4의 오차를 측정한다.
- **참조**: 설계안 §5.2.3 글자 있는 장면 처리, §5.2.4 장면별 블러 편집, §7.2 모델 라우팅(비전), §11.3 렌더
- **수정/생성**: `sidecar/app/compose/render.py`(region 필터), `sidecar/app/vision/{ocr_regions.py,text_judge.py}`, `tools/spikes/03_render/measure.py`, `docs/adr/0001-phase0-결과.md`(S3 절)
- **완료 기준**: 3가지 소재 유형(영상/이미지+켄번즈/16:9)에서 22초 MP4가 나오고, 지정 영역 1곳이 모든 클립에서 가려지며, 글자 판별 3단계가 장면 1개에서 동작하고, 길이·오디오·자막 싱크 수치가 기록된다.

```text
[P0-4c] 블러 영역 + 글자 판별 + 최종 렌더 측정
설계안 §5.2.3, §5.2.4, §7.2, §11.3 을 근거로 한다.

1) region_blur 구현(정규화 Rect → 픽셀):  ← §5.2.3
   - boxblur: split → crop → boxblur=strength:2 → overlay (자막 띠 기본)
   - delogo: delogo=x:y:w:h:show=0 (1px 안쪽, 짝수 좌표)
   - cover: drawbox=...:color=black:t=fill + ASS 로 한글 자막 재작성
   - 좌표 변환 함수 하나만 사용(프록시 540x960 과 렌더 1080x1920 이 같은 결과).
   - 영역은 sceneId 별로 저장한다(§5.2.4 "장면 단위 저장"). 스키마:
     cleanup.regions[{id, sceneId, rect, mode:"boxblur"|"delogo"|"cover", strength, feather}]
2) 글자 판별 3단계(§5.2.4):
   a. RapidOCR 0.5초 샘플링 → 후보 Rect(중국어 비율 높은 박스, minAreaRatio 필터) + confidence
   b. 비전 모델 1회 호출(Flash 계열, 키 없으면 fixture) → 후보가 "지워야 하는 자막·워터마크"인지
      "상품 라벨"인지 판별. 응답은 구조화 JSON {verdict:"subtitle"|"label"|"unknown", reason}
   c. 사용자 확인(점선=자동 후보 → 확정 시 실선). 자동 감지가 틀릴 수 있음을 전제로 한다.
   - 캐시: hash(sceneId, frameSha) 로 장면당 1회. 90초 초과·키 소진 → "찾지 못함 · 직접 그려 주세요".
   - 렌더 시작 전 필요한 장면만 모아 한 번에 돌린다(지연 실행).
3) 이미지 소재: zoompan z='min(1+0.10*on/180,1.10)':d=180:s=1080x1920:fps=30,
   16:9 는 cover 중앙 크롭, 1:1 은 cover + scale 1.06 + 켄번즈.
4) measure.py: 렌더 결과를 ffprobe 로 검사해 표로 출력
   - duration, 비디오/오디오 스트림 길이 차, 프레임 수, 해상도, fps
   - 자막 싱크: 3개 시점 프레임을 뽑아 자막 등장/소멸 시각과 육안 대조(체크리스트)
   - 렌더 초(NVENC/QSV/libx264), 입력 소재 길이
5) 최종 산출물: work/s3/final_22s.mp4 (자막 1 + 제목 2줄 + 블러 1영역 + BGM + 음성)
6) docs/adr/0001-phase0-결과.md 의 S3 절: 통과/실패, 위 수치 표, 자막 싱크 육안 결과,
   글자 판별 정확도(후보 3장면 중 몇 개가 맞았는지), 실패 시 어느 단계(TTS/Whisper/필터/판별)를
   빼면 되는지.

하지 말 것: 원본 영상 덮어쓰기(파생은 항상 새 파일 {원본}_{clean|clean_hq}.mp4),
프리뷰 해상도로 최종 렌더, 40ms 넘는 오차를 "괜찮다"고 넘기기, 비전 판별을 사용자 확인 없이 적용,
장면별이 아니라 전역 영역 1개로 고정.

검증: python tools/spikes/03_render/measure.py --in work/s3/final_22s.mp4
(표 출력 + ADR 기입, 오차 40ms 이내)
```
---

### P0-5a · OpenCut-classic 로컬 실행 (S4 / G1 전반)

- **목표(역할)**: OpenCut-classic을 로컬에서 띄워 에디터 화면과 외부 의존을 확인한다.
- **참조**: 설계안 §11.5 OpenCut 판정 근거, §11.1 셸 전략, §13.6 기술 리스크
- **수정/생성**: `tools/spikes/04_opencut/{build.md,serve.mjs}`, `apps/desktop/src/opencut-window.ts`
- **완료 기준**: classic 웹이 127.0.0.1에서 뜨고 BrowserWindow로 에디터 화면이 로드되며, 에디터 화면이 요구하는 외부 네트워크가 목록화된다.

```text
[P0-5a] OpenCut-classic 로컬 실행
설계안 §11.5, §11.1, §13.6 을 근거로 한다.

1) OpenCut-app/opencut-classic 을 아카이브 상태 그대로(커밋 해시 고정)
   tools/spikes/04_opencut/vendor/ 에 클론. 버전·해시를 build.md 에 기록.
2) serve.mjs: npm ci → next build → next start -p 4311 (127.0.0.1 바인딩). 기동 로그를 파일로.
3) apps/desktop/src/opencut-window.ts: BrowserWindow(1440x900, partition "persist:opencut",
   contextIsolation true, sandbox false) 로 http://127.0.0.1:4311/projects/{pid} 로드.
   프로세스·포트는 사이드카 관리 코드와 같은 패턴으로 기동/종료.
4) 에디터 화면이 외부 네트워크(Cloudflare·Upstash·인증·DB)를 요구하는지 확인:
   webContents 의 요청 로그를 수집해 호스트 목록을 표로 만든다. 에디터 기능에 필수인 것과
   아니어도 되는 것을 구분.
5) [프로젝트 없음] 상태에서도 에디터가 뜨는지 확인(주입 전 기준선).
6) 결과(기동 시간, 외부 호스트 목록, 에러 콘솔 로그)를 ADR S4 절에 기록.

하지 말 것: 포크 수정, hosted(opencut.app) 사용, 외부 서비스 가입·키 입력, 버전 자동 업데이트,
Next 서버 의존을 숨기고 "정적 파일로 뜬다"고 보고.

검증:
- node tools/spikes/04_opencut/serve.mjs → http://127.0.0.1:4311 응답 200
- npm run dev 로 opencut 창 열기 → 에디터 UI 스크린샷 저장(경로 ADR 기재)
- 외부 호스트 목록 표(에디터 경로에서 발생한 요청만)
```

---

### P0-5b · 프로젝트 JSON·미디어 주입 → 열기 → export 가로채기 (S4 / G1)

- **목표(역할)**: 우리 프로젝트를 주입해 열리고 export가 저장되는지(G1) 판정한다.
- **참조**: 설계안 §11.5 결정·게이트 G1, §10.4 tick 변환 경계, §10.1 다운로드 가로채기
- **수정/생성**: `tools/spikes/04_opencut/{payload_builder.py,inject.js,verify.ts}`, `apps/desktop/src/opencut-window.ts`, `sidecar/app/export/opencut.py`(최소)
- **완료 기준**: 주입한 프로젝트가 오류 없이 열리고 타임라인 요소 수가 일치하며, 내보낸 MP4가 지정 폴더에 저장된다.

```text
[P0-5b] OpenCut 프로젝트 주입 스파이크 (G1)
설계안 §11.5(주입 경로 A→B, 비용, 게이트 G1), §10.4, §10.1 을 근거로 한다.

1) payload_builder.py: 우리 timeline.json(픽스처) → TProject
   - pid = "ss_" + ourProjectId, version 31, settings.canvasSize 1080x1920, canvasSizeMode "custom",
     fps 30, background
   - main 트랙 = 첫 video 트랙(여러 개면 사전 합성 클립 1개), overlay[] = 나머지(video/text/sticker/
     effect)를 track.index 오름차순, audio[] 순서 유지
   - 시간: startTime/duration/trimStart/trimEnd = toTicks(초) = round(초*120000).
     정본(초)은 건드리지 않고 exporter 안에서만 변환한다.
   - 미디어: 파일을 OPFS media-files-{pid} 로 복사 + IndexedDB media-metadata 에 메타 기록
   - 텍스트: 문장별 text 요소로 분해, 스타일 params 는 🔬 실제 키를 확인해 기록(추측 금지)
2) inject.js (페이지 컨텍스트, 우리가 번들한 고정 스크립트 — 문자열 조합 금지):
   - IndexedDB video-editor-projects/projects key=pid 에 SerializedProject 저장
   - OPFS media-files-{pid} + IndexedDB media-metadata 저장
   - 새로고침 후 /projects/{pid} 로드
3) apps/desktop: did-finish-load 에서 inject.js 실행(executeJavaScript(파일 내용)). 경로 A(정적 주입) 우선.
4) will-download 가로채기: 내보내기 파일을 data/projects/{id}/exports/opencut/ 로 고정,
   완료 이벤트 전달.
5) verify.ts: 로드 후 EditorCore 의 timeline 요소 수·id 목록을 읽어 우리 timeline 과 대조,
   텍스트 params 키 목록을 JSON 으로 저장(docs/adr/opencut-text-params.json).
6) 측정: 500MB 프로젝트 주입 소요(OPFS 복사), 콘솔 에러 유무, export 결과 파일 크기·길이.
7) 판정: 프로젝트 열림 + 요소 수 일치 + MP4 저장 3개 모두 만족해야 G1 통과. 실패 시
   "출구 ② 삭제" 결정을 ADR 에 적고 Phase 2 범위에서 제외(P2-3 취소).

하지 말 것: classic 코드 포크·패치, 페이지 내부 API 를 임의 문자열로 호출,
주입 실패를 성공으로 보고, 프로젝트 JSON 스키마를 우리 마음대로 바꾸기, tick 을 정본에 저장.

검증: python tools/spikes/04_opencut/payload_builder.py --timeline fixtures/timeline.example.json
→ 주입 → 에디터 열림 스크린샷 + verify.ts 출력(요소 수) + exports/opencut/*.mp4
```

---

### P0-6a · CapCut 5.9 드래프트 생성 프로토타입 (S5)

- **목표(역할)**: pyJianYingDraft로 만든 초안이 CapCut 5.9에서 열리는지 판정한다.
- **참조**: 설계안 §11.4 CapCut 초안 구조·버전 매트릭스, §6.3 내보내기 세 출구, §13.4 라이선스
- **수정/생성**: `sidecar/app/export/jianying.py`, `tools/spikes/05_capcut/{make_draft.py,notes.md}`
- **완료 기준**: 초안 폴더가 만들어지고 **CapCut 5.9에서 열려 자막·클립이 보인다**(스크린샷). 5.9가 없으면 멈추고 보고한다.

```text
[P0-6a] CapCut 5.9 초안 생성
설계안 §11.4, §6.3, §13.4 를 근거로 한다.

1) pyJianYingDraft(Apache-2.0)를 의존성으로 추가한다(포크·코드 복사 아님, 라이선스 허용).
2) export/jianying.py: build_draft(timeline, draft_dir) -> path
   - canvas_config 1080x1920, ratio "9:16"
   - 시간은 마이크로초: toMicros(초) = int(round(초*1_000_000)), source_timerange 는 out-in
   - tracks: video(순서 유지) / text(자막 1줄 = 텍스트 세그먼트 1개, 클립 이름=문장) /
     audio(줄별 TTS wav + BGM)
   - 자산은 초안 폴더 assets/ 로 복사하고 placeholder 경로(##_draftpath_placeholder_UUID_##)로 참조
   - 필터(블러·델로고)는 대응 없음 → 이미 구운 {원본}_{clean}.mp4 를 소재로 사용
   - 썸네일 cover.jpg, 폰트는 assets/fonts/ 복사 + fontFamily 매핑
   - 버전 필드는 5.9 기준 표로 분리(하드코딩 금지). `new_version`·`app_version` 은 표에서만 읽는다.
3) tools/spikes/05_capcut/make_draft.py: 픽스처 timeline → 초안 생성 → 폴더 경로 출력.
4) 사용자가 설정에서 지정한 초안 폴더 하위에 {상품명 슬러그}_{YYMMDD-HHMM} 생성(충돌 시 -2).
5) 판정: CapCut 5.9에서 초안을 열어 (a) 열림 (b) 영상 클립 보임 (c) 자막 텍스트 보임 (d) 오디오 재생
   4개를 확인. **5.9가 설치돼 있지 않으면 임의로 "통과"라고 적지 말고, 확인 불가로 보고하고 멈춘다.**
6) 결과(버전, 폴더 경로, 스크린샷 경로, 실패 필드)를 ADR S5 절에 기록.

하지 말 것: 캡컷 UI 자동화(uiautomation) 시도, 자동 내보내기, 7+ 버전 지원 가정,
초안 폴더 밖 자산 참조, 정본 시간(초)을 µs로 바꾸기.

검증: python tools/spikes/05_capcut/make_draft.py --timeline fixtures/timeline.example.json
--dir "%USERPROFILE%\Documents\CapCut Drafts" → 초안 폴더 생성 + 캡컷에서 열기 결과 기록
```

---

### P0-6b · 드래프트 폴더 연결 UX + 실패 폴백

- **목표(역할)**: 초안 폴더 1회 연결 UX와 실패 시 MP4 폴백을 만든다.
- **참조**: 설계안 §11.4 폴더 연결·폰트, §6.3 세 출구, §13.6 캡컷 버전 리스크
- **수정/생성**: `sidecar/app/export/jianying.py`, `sidecar/app/api/settings.py`, `apps/web/src/features/publish/ExportPanel.tsx`(껍데기)
- **완료 기준**: 폴더 쓰기 테스트가 동작하고, 실패 시 명확한 안내와 MP4 폴백이 제시된다.

```text
[P0-6b] CapCut 초안 폴더 연결 UX
설계안 §11.4, §6.3, §13.6 을 근거로 한다.

1) settings 키: capcut.draftDir. 처음 한 번만 지정. [폴더 선택] [기본 경로 제안] [복사].
   기본 후보: %USERPROFILE%\Documents\CapCut Drafts, %LOCALAPPDATA%\CapCut\User Data\... (버전별 상이 표시)
2) 쓰기 테스트: 선택 폴더에 .ss_write_test 파일 생성→삭제. 실패 시 이유(권한/없음/네트워크 드라이브) 표시.
3) 안내문(설계안 취지 그대로): "CapCut → 설정 → 편집(저장) → 초안 위치를 위 폴더로 지정하세요.
   미설정 시 CapCut 목록에 보이지 않습니다."
4) 내보낸 뒤: [CapCut에서 열기](가능할 때) / [폴더 열기] / "열리지 않으면 MP4로 보기" 안내.
5) 폴더명 규칙 테스트: 한글 상품명 슬러그, 공백·특수문자 제거, 충돌 -2, 260자 경로 초과 방지.
6) 실패 폴백: 초안 생성 실패 → 같은 타임라인으로 MP4 내보내기 버튼 활성 + 로그 경로 표시.
7) 폰트 누락 시 EXPORT_NOTES.md 에 대체 폰트명과 경고를 남긴다(§11.4).

하지 말 것: 사용자 몰래 폴더 생성·삭제, CapCut 설치 경로 하드코딩, 실패를 성공 토스트로 표시,
MP4 폴백 없이 "초안만" 남기기.

검증: pytest -q sidecar/tests/test_settings.py (쓰기 실패·폴더명 케이스) + 수동 1회(스크린샷)
```

---

### P0-7a · Gemini 키 5개 로테이션 (S7①)

- **목표(역할)**: 키 2개(다른 계정)로 한도 소진 시 자동 전환과 상태·리셋 시각 표시가 되는지 검증한다.
- **참조**: 설계안 §7.1 키 풀 모델, §7.2 모델 라우팅, §7.3 상태 4종·한도 판정·YouTube 키 분리, §7.4 무료/유료, §7.7 키가 없을 때, **§7.8 AI 병렬 분산**
- **수정/생성**: `sidecar/app/ai/{keypool.py,models.py}`, `sidecar/app/api/ai.py`, `sidecar/tests/test_keypool.py`, `tools/spikes/07_keys/keypool_probe.py`
- **완료 기준**: 두 번째 키로 자동 전환되고 상태가 active/idle/quota/invalid로 표시되며, 리셋 시각이 계산되고, 키 형식 3세대를 모두 받아들인다.

```text
[P0-7a] 키 풀 로테이션 스파이크
설계안 §7.1~§7.3, §7.7 을 근거로 한다.

1) keypool.py
   - 키 풀 최대 5개. 필드: id, label, provider("google"), secret(DPAPI 암호문), state
     (active|idle|quota|invalid), quota_reset_at, last_used_at, last_error, usage_today
   - 회전: **라운드로빈 + 복귀**. 1번부터 쓰다가 한도·오류면 다음 번호로, 한도가 풀리면 다시 1번부터.
     "가장 많이 남은 키"를 고르는 규칙을 넣지 않는다(§7.3).
   - 한도 판정: HTTP 429·403 또는 본문에 RESOURCE_EXHAUSTED/quota/rate limit/exceeded.
     reset_at 은 RetryInfo 우선, 없으면 태평양 자정 → KST 17:00(서머타임 16:00).
   - 422·500 같은 일시 오류는 키를 죽이지 않는다: 3회 백오프(2s→8s→30s) 후 다음 키.
   - 모든 키가 quota → AllKeysExhausted(earliest_reset)
   - 동시 호출 = **서로 다른 계정의 활성 키 수(최대 5)**(§7.8). 한 키에 두 호출을 겹치지 않고,
     같은 계정 키는 병렬도에 세지 않는다. 비-AI 자원(중국 다운로드·FFmpeg)은 별도로 1~2 큐.
   - 키 형식 AIza… / AQ.… / AQA… 를 모두 허용(형식 검사로 정상 키를 막지 않는다)
2) models.py: 모델 이름을 코드에 박지 않는다. models.json {analysis, text, tts, image} +
   키로 사용 가능한 모델 1회 조회 → 최신 Flash 자동 선택. 5가지 일(분석·장면 글자 판별·텍스트·
   TTS·AI 썸네일)의 라우팅은 §7.2 표 그대로.
3) api/ai.py: GET /api/ai/keys(마지막 4자만), POST /api/ai/keys, POST /api/ai/keys/test,
   DELETE /api/ai/keys/{id}. 테스트는 키마다 1토큰 호출. 저장 시 1회 자동 테스트, 이후 수동.
   SSE key 이벤트 {id, state, resetAt}.
4) YouTube Data API 키 분리(§7.3): settings.youtube.dataApiKey 를 별도 칸으로 둔다. Gemini 키와
   섞지 않는다. 없으면 유튜브 검색은 catbus·직접 고르기로 동작(기능 축소 안내만, 오류 아님).
5) 글 작업 선택 키(§7.6): llm.text 우선순위 [gemini, claude, openai, grok]. 이미지·TTS는 Gemini 고정.
6) 키가 없을 때(§7.7): 작업 시작 전 키 넣기 창, 저장된 키가 틀리면 즉시 안내. 앱이 죽지 않는다.
7) tests/test_keypool.py: 429 → 다음 키, 리셋 시각 KST 17:00, 모든 키 소진, 400/401 → invalid,
   형식 3세대 통과, 라운드로빈 복귀, **병렬도 = 활성 키 수(같은 계정 키는 세지 않음)·한 키 중복 호출 없음**.
8) tools/spikes/07_keys/keypool_probe.py: 키 2개(다른 계정)로 작은 호출을 반복해 한도 소진을 만들고
   전환·상태·리셋 시각을 표로 출력. 유료 호출은 하지 않는다.

하지 말 것: 키를 평문·로그·화면에 노출, 전체 키 복사 버튼, 같은 계정 키 5개를 "한도 5배"로 안내,
한도 소진 시 앱 중단, 계정 1개당 1키 경고문을 빼기(§7.1 고정 경고).

검증: pytest -q sidecar/tests/test_keypool.py
- python tools/spikes/07_keys/keypool_probe.py → 전환 로그 + 상태 표 + 리셋 시각(KST)
```

---

### P0-7b · 업로드 반자동: 마지막 '게시' 앞에서 멈춘다 (S7②③)

- **목표(역할)**: 유튜브 쇼츠 1건을 자동 입력해 **게시 버튼 앞에서 멈추고**, 인스타 1건에서 해시태그 추천 팝업을 처리하는지 검증한다.
- **참조**: 설계안 §6.2.1 로그인·세션, §6.2.2 마지막 '게시'는 내가 직접, §6.2.4 플랫폼별 문구, §6.2.5 해시태그 팝업, §15 D40
- **수정/생성**: `apps/desktop/src/upload-browser.ts`, `sidecar/app/upload/{base.py,youtube.py,instagram.py,limits.py}`, `tools/spikes/07_keys/upload_probe.md`
- **완료 기준**: 유튜브·인스타 모두 파일·제목·설명·공개범위까지 채우고 최종 제출만 멈추며, 사용자가 누르면 실제로 올라가고, 팝업이 게시 버튼을 가리면 닫고 기다린다.

```text
[P0-7b] 업로드 반자동 스파이크
설계안 §6.2.1, §6.2.2, §6.2.4, §6.2.5, §15(D40) 을 근거로 한다.

1) upload-browser.ts: 사이트별 BrowserWindow + 파티션 persist:upload-{platform}
   (youtube|tiktok|instagram|threads|facebook|xhs). 다른 사이트 계정이 섞이지 않는다.
   [로그인 브라우저 열기] → 사용자가 직접 로그인 → 창을 닫으면 세션 저장(비밀번호는 받지 않는다).
   로그인 감지: 쿠키 + 스튜디오 진입/업로드 버튼 존재(플랫폼별 셀렉터 표).
2) youtube.py: 파일 선택(dialog 경로 주입 또는 input[type=file]) → 제목(100자)·설명·공개범위
   (비공개/일부공개/공개)·썸네일(1280x720) 채우기 → **'게시' 버튼을 누르지 않고 멈춘다.**
   사용자가 창에서 직접 누르면 업로드가 진행된다.
3) instagram.py: 릴스 업로드 화면에서 파일·캡션 입력 → 공유 버튼 앞에서 멈춘다.
   해시태그 추천 팝업이 뜨면 **닫기(×) 먼저**, 게시 버튼이 커질 때까지 대기 후 사용자에게 넘긴다
   (§6.2.5 — 팝업이 마지막 버튼을 가리는 문제).
4) "마지막 게시는 내가 직접" 기본 ON(§6.2.2). 끄는 UI는 Phase 3에서 만들고, **첫 3편은 끌 수 없다**.
   스파이크에서는 끄는 경로를 구현하지 않는다.
5) 문구: 플랫폼별 제목·설명·해시태그·고정 댓글을 §6.2.4 규칙으로 채운다. 글자 수 상한은
   platform_limits.json 표로 미리 자른다(플랫폼이 조용히 자르면 문구가 깨진다).
   상품 번호(#12)는 제목·설명·고정 댓글의 자리를 채운다.
6) 결과: 성공 시 URL을 uploads 에 저장(platform, url, published_at, state). 실패 시
   "화면이 바뀐 것 같아요" + 진단 스크린샷(마스킹) + [다시 시도]. 조용히 실패하지 않는다.
7) 판정 기록: 유튜브 1건·인스타 1건을 **게시 직전에서 멈춘 스크린샷**과 사용자가 눌러 올라간 URL.
   실패 시 "폼 채우기 + 문구 복사"로 축소한다(§14.2 S7 실패 분기).

하지 말 것: 자동으로 '게시' 클릭, 첫 3편에서 자동 게시 허용, 쿠키·비밀번호 추출, 캡차 우회,
같은 영상·같은 문구를 노출 간격 없이 5곳에 동시에 올리기(노출 10분 이상, §6.2.3 — 작업 입력은 몰아서 해도 된다), 해시태그 팝업을 무시하고 버튼 누르기.

검증:
- 유튜브: 게시 직전 스크린샷 + 사용자가 눌러 URL 확보 → uploads 1행
- 인스타: 캡션 입력 + 팝업 닫힘 로그 + 게시 직전 스크린샷
- 두 경우 모두 "자동 게시 클릭" 코드가 없음을 grep 으로 확인
```

---

### P0-8 · Phase 0 판정 정리와 Phase 1 진입 결정

- **목표(역할)**: S1~S7·G1 판정과 Phase 1 범위 변경을 근거와 함께 확정한다.
- **참조**: 설계안 §14.2 판정표·분기, §14.5 Phase 0 체크리스트, §11.5 G1/G2/G3, §16.5 한계
- **수정/생성**: `docs/adr/0001-phase0-결과.md`
- **완료 기준**: S1~S7 각각 통과/실패/부분 + 근거(명령·수치·파일 경로)가 있고, Phase 1 범위 변경이 명시된다.

```text
[P0-8] Phase 0 판정 정리
설계안 §14.2, §14.5, §11.5, §16.5 를 근거로 스파이크 결과를 정리한다.

1) docs/adr/0001-phase0-결과.md 를 아래 형식으로 완성한다.
   - 표: | 스파이크 | 판정(통과/실패/부분) | 근거(명령 출력·수치·파일 경로) | 분기 결정 |
   - S1: 4소스 중 성공 소스 수, 더우인 stats 유무, 다운로드 성공 수
   - S2: 원본복원 20케이스, 3건 다운로드, 중복 1건 감지, 2,000행 정렬 ms
   - S3: 22초 MP4 오차 ms, 자막 싱크 육안, 렌더 초(NVENC/x264), 글자 판별 3단계 결과
   - S4(G1): 프로젝트 열림, 요소 수 일치, export 저장, 텍스트 params 키 확인 여부
   - S5: CapCut 5.9 열림 여부(미설치면 "확인 불가"로)
   - S6: 3플랫폼 중 담기 성공 수, 세션 유지·초기화
   - S7: 키 전환 성공·리셋 시각 표시, 유튜브·인스타 게시 직전 정지, 해시태그 팝업 처리
2) 각 판정에는 반드시 실행한 명령과 결과를 붙인다. 근거 없는 "통과"를 쓰지 않는다.
3) 실패·부분 항목은 §14.2의 실패 시 분기를 그대로 적는다(예: 알리 제외, 출구 ② 삭제,
   담기는 URL 입력으로 축소, 초안은 생성만, 업로드는 폼 채우기로 축소).
4) Phase 1에서 바꿀 것 목록(범위·일정)을 5줄 이내로 적는다.
5) §16.5의 🔬 항목 중 아직 모르는 것을 "Phase 1에서 확인" 목록으로 옮긴다.
6) G1 결과에 따라 Phase 2의 OpenCut exporter(P2-3) 유지/삭제를 결정해 적는다.
7) S7 결과에 따라 Phase 3(P3-1) 범위를 "5플랫폼 자동 입력" 또는 "폼 채우기+문구 복사"로 확정한다.

하지 말 것: 근거 없는 수치, 스크린샷 경로 없는 "확인함", 실패를 숨긴 요약,
S1~S7 대신 옛 S1~S6로 적기.

검증: 문서 링크·경로가 실제로 존재하는지 확인(grep + ls), 표 7행 모두 채워짐
```
---

## 3. Phase 1 — MVP (6단계 화면 + 「편 작업」 홈 + 키 풀 + MP4)

Phase 1의 완료 정의는 설계안 §14.1 그대로다: **링크 1개 → 보드 → 3소재 → 대본·음성 → 자동 편집 → MP4까지 10분 내 1편, 편 30개 홈 관리.** 기간은 **5.5~6주**이고 각 Step은 §14.3 주차 순서(W1→W6)를 따른다. Phase 0에서 실패한 항목의 분기가 있으면 해당 Step을 그 분기에 맞춰 줄인다.

| Step | 주차(§14.3) | 결과물 |
|---|---|---|
| P1-1a~1c | W1 | 사이드카 job 큐·SSE·복구, Electron 수명주기, FFmpeg 캡슐화·프록시 |
| P1-2a~2d | W2 | **앱 셸(상단·좌측 6단계·우측 미리보기)** + ① 시작 3카드 + URL 판별 + 쿠팡 상품 |
| P1-3a~3e | W3 | ② 보드(카드·장바구니·3층 정렬·지연 상세·이미 만든 영상) + 다운로드 + `selection.json` |
| P1-4a~4c | W4 | **키 풀·모델 라우팅·연결 테스트** + ③ 대본·음성 + D1~D4 |
| P1-5a~5f | W5 | ④ 자동 편집(문장-장면 카드·18옵션·블러 모달·미리보기) + D5~D9 + 렌더 + 경량 편집기 |
| P1-6a~6e | W6 | ⑤ 썸네일·제목 + 「편 작업」 홈(ST1~ST7) + ⑥ 문구·출구·체크리스트 + 유틸 + 설치본·E2E |

- **순서가 중요하다**: 셸·홈은 모든 화면의 전제라 뒤로 밀면 라우팅·상태를 다시 뜯는다. ⑥ 업로드는 Phase 3이지만 **화면 골격은 W2(P1-2a)에 만든다**(비활성 + "Phase 3에서 열립니다"). P1-6c는 그 위에 문구·출구·체크리스트를 채운다.
- Phase 1의 마지막 산출물은 `final_{hash}.mp4`이고, **업로드는 하지 않는다**. 마지막 '게시' 자동화는 Phase 3에서도 기본 OFF다(§6.2.2·D40).

---

### P1-1a · 사이드카 코어: job 큐·SSE·복구

- **목표(역할)**: 동시성·멱등·복구를 갖춘 job 큐와 SSE 허브를 사이드카에 만든다.
- **참조**: 설계안 §10.5 jobs·운영 규칙, §10.6 API·이벤트, §8.5 실패 허용, §14.3 W1
- **수정/생성**: `sidecar/app/core/{events.py,jobs.py,db.py}`, `sidecar/app/api/jobs.py`, `sidecar/tests/test_jobs.py`
- **완료 기준**: 동시성 상한이 지켜지고, 강제 종료 후 재기동하면 `running→queued`로 복구되며, 같은 payload는 같은 job으로 합쳐진다.

```text
[P1-1a] 사이드카 job 큐
설계안 §10.5, §10.6, §8.5 를 근거로 한다.

1) core/jobs.py: SQLite jobs 테이블 기반 큐 + asyncio 워커.
   - kind 동시성(§10.5): 검색 2 · 중국 다운로드 2 · OCR 2 · TTS 2 · **AI = 활성 키 수(최대 5, §7.8)** · 렌더 1 · exporter 1 · 스캔 배치 1
     (settings 값에서 읽고, 변경 시 다음 job 부터 적용)
   - 상태: queued → running → done | failed | blocked | paused | canceled
   - 생성 시 (project_id, kind, payload_hash) 멱등: queued/running/done 인 같은 job 이 있으면
     새로 만들지 않고 기존 id 반환(idx_jobs_idem). 스캔·상세 job 은 scan_batch_id 기준
     idx_jobs_idem_batch 를 쓴다.
   - parent_id 로 그룹 job 진행률 = 완료 하위 job 수 / 전체. 항목 실패는 그 항목만 failed.
   - attempts, error_code, error_message, worker(sidecar|catbus|playwright|ffmpeg) 기록
   - 취소: running 은 협조적 취소(핸들러가 취소 토큰 확인), queued 는 즉시 canceled
   - 재시도: NETWORK 는 5→20→60초 백오프 3회, RISK_CONTROL 은 재시도 금지
2) core/events.py: SSE 허브. 이벤트 5종(job, key, risk, stage, log) — payload 는 §10.6 예시 형식.
   클라이언트별 큐, 끊김 시 정리, 마지막 이벤트 id 로 재접속 지원.
   stage 이벤트는 {projectId, state:"ST1".."ST7", progress}.
3) api/jobs.py: GET /api/jobs?status=&project_id=, POST /api/jobs/{id}/cancel,
   POST /api/jobs/{id}/retry, GET /api/jobs/{id}. 모두 {ok,data,error} 봉투.
4) 기동 시 recover_jobs()(P0-1c) 호출 후 워커 시작. blocked 는 복구 대상이 아니다.
5) tests/test_jobs.py: 동시성 관찰(최대 동시 실행 수), 멱등(같은 payload 2회 → 같은 id),
   그룹 진행률 3/5, 취소, 백오프 시퀀스, running→queued 복구, scan_batch 멱등(NULL project_id).

하지 말 것: in-memory 큐만 쓰기(재시작 시 소실), job 없이 긴 작업 실행, 진행률을 폴링으로만 제공,
이벤트 이름을 board 로 만들기(§10.6은 stage), blocked 를 자동 복구.

검증: pytest -q sidecar/tests/test_jobs.py (동시성 수치·복구 로그 붙이기)
```

---

### P1-1b · Electron main/preload 완성 (사이드카 수명주기·보안 경계)

- **목표(역할)**: Electron 메인/프리로드로 사이드카 수명주기, 다운로드 가로채기, 업로드 브라우저 창의 틀, 보안 경계를 완성한다.
- **참조**: 설계안 §10.1 프로세스, §10.2 윈도우 요구, §10.3 `%LOCALAPPDATA%`, §10.6 다운로드·업로드, **§9.6 백그라운드 알림(OS 토스트·작업표시줄 진행률)**, §14.4 패키징
- **수정/생성**: `apps/desktop/src/{main.ts,sidecar.ts,preload.ts,downloads.ts,upload-browser.ts,notifications.ts}`, `apps/desktop/electron-builder.yml`
- **완료 기준**: 패키지 빌드에서도 사이드카가 뜨고, 렌더러가 파일시스템에 접근할 수 없으며, 토큰이 어디에도 남지 않는다. 앱이 뒤에 있어도 렌더 완료·배치 완료·업로드 실패가 **Windows 토스트**로 뜨고, 진행 중에는 **작업표시줄 진행률**이 보인다.

```text
[P1-1b] Electron 메인/프리로드 완성
설계안 §10.1, §10.2, §10.3, §10.6, §14.4 를 근거로 한다.

1) main.ts: 단일 인스턴스, 창 크기·위치 저장, 트레이(최소화), 종료 시 사이드카 graceful shutdown
   (SIGTERM → 5초 후 kill), 개발/패키지 리소스 경로 분기(process.resourcesPath).
   렌더·업로드 job 진행 중 창을 닫으면 1회 확인(§1.3 이탈 경고), job 은 백그라운드 계속.
2) sidecar.ts: spawn + SIDECAR_TOKEN/SIDECAR_PORT + /health 폴링(30초) + 비정상 종료 1회 재시작,
   3회 실패 시 진단 모달(로그 폴더 열기). 자식 stdout/stderr → logs/sidecar.log.
3) preload.ts: contextBridge 로 아래만 노출
   - app.sidecarInfo(): {baseUrl, token}
   - app.openExternal(url) / app.showItemInFolder(path) / app.exportFolder()
   - app.pickFile({kind:"video"|"script"|"folder"}) → 다이얼로그 결과 경로
   - app.openUploadWindow(platform) / app.openOpencutWindow(projectId)
   - onDownloadEvent(cb) — downloads.ts 의 완료·실패만
   fs·child_process·ipcRenderer 원본은 노출하지 않는다.
4) downloads.ts: will-download 로 저장 경로를 data/projects/{id}/exports/ 로 고정, 진행률·완료 이벤트.
5) upload-browser.ts: 사이트별 BrowserWindow + 파티션 persist:upload-{platform} (5+1 사이트).
   [로그인 브라우저 열기]로 사용자가 직접 로그인, 창을 닫으면 세션 유지. 자동 로그인 코드 없음.
6) powerSaveBlocker: 렌더 job running 동안 prevent-app-suspension, 종료 시 해제.
7) electron-builder.yml: appId kr.shopshorts.app, NSIS + portable x64, extraResources 로
   sidecar/dist/sidecar → sidecar, sidecar/vendor → sidecar/vendor.
8) CSP: default-src 'self'; connect-src http://127.0.0.1:*; 사이드카 외 원격 호출 금지.
9) notifications.ts(§9.6): job SSE(`stage`·`job` 이벤트)를 받아 Electron 메인에서 알린다.
   - `new Notification({title, body})` — 렌더 완료 `편 033 완성 · 14.4초`, 배치 완료 `8편 중 7편 완료 · 1편 막힘`,
     업로드 실패 `인스타 업로드 실패 · 로그인이 만료됐어요`, 키 한도 `AI 한도 소진 · 오후 05:00부터 다시`.
   - 클릭 시 해당 편·화면으로 이동(창 생성/포커스 후 `focusTarget` IPC). 앱이 꺼져 있으면 띄운 뒤 그 편으로.
   - `win.setProgressBar(0~1)` — 렌더·다운로드 진행 중에만. 동시 job 여러 개면 **가장 앞선 1개**만.
     종료·실패·취소 시 `setProgressBar(-1)`로 지운다(진행률이 남아 있으면 거짓 상태다).
   - 트레이 아이콘: 진행 중 점, 완료 후 3초 초록.
   - **방해 금지(기본 22:00~08:00)**: 그 시간에는 `Notification`을 띄우지 않고 인박스(§1.1.2)에만 남긴다.
     성공 토스트는 1회·자동 소멸, **실패는 사라지지 않고 인박스에 남는다**. 종류별 on/off는 `settings.notify_*`.
   - 알림 권한을 OS에서 끈 경우 트레이 표시만 쓴다(설정 강요 금지).
10) 윈도우 요구(§10.2): 10 1903+/11 x64, RAM 8GB(16 권장), 디스크 20GB+캐시 30GB.
   Node·Python 설치를 사용자에게 요구하지 않는다(동봉). 한글 사용자명 경로를 기본 가정.

하지 말 것: nodeIntegration, 원격 코드 로드, 토큰을 렌더러 localStorage·쿠키·URL 쿼리에 넣기,
사이드카를 관리자 권한으로 실행, 업로드 창에서 자동 로그인·쿠키 추출.

검증:
- npm run dev → 창·사이드카 정상, 강제 종료 후 1회 재시작 로그
- 앱 번들 빌드 후 설치 없이 실행(npm run start:packaged) → 사이드카 기동
- 렌더러에서 window.require 호출 시도 → undefined (테스트 코드로 확인)
- grep -ri "<token>" logs/ data/ → 0건
```

---

### P1-1c · FFmpeg 캡슐화 + 프록시·필름스트립·썸네일

- **목표(역할)**: FFmpeg 실행을 한 곳으로 캡슐화하고, 540×960 프록시·필름스트립·썸네일을 만들어 ④ 미리보기와 ⑤의 입력을 준비한다.
- **참조**: 설계안 §11.3 렌더, §10.2 스택·인코더, §5.2.5 미리보기, §10.5 캐시 30GB LRU
- **수정/생성**: `sidecar/app/core/{ffmpeg.py,caps.py,paths.py,cleanup.py}`, `sidecar/app/media/{proxy.py,still.py}`, `sidecar/app/api/media.py`(프록시 부분), `sidecar/tests/test_ffmpeg.py`
- **완료 기준**: 45초 원본의 540×960 프록시가 8~15초에 만들어지고, 프록시·필름스트립 10장·썸네일이 캐시되며, 30GB LRU가 참조 중 파일을 지우지 않는다.

```text
[P1-1c] FFmpeg 캡슐화 + 미디어 파생
설계안 §11.3, §10.2, §5.2.5, §10.5 를 근거로 한다.

1) core/ffmpeg.py: run(args, job_id) 하나로 실행. 항상 sidecar/vendor/ffmpeg 사용(PATH 의존 금지).
   - stderr 진행률 파싱(-progress pipe:1) → job.progress, SSE job 이벤트
   - 취소 토큰 확인, 자식 프로세스 트리 종료
   - 명령·필터는 logs/render-{jobId}.plan.json 에 남긴다
2) core/caps.py: h264_nvenc→h264_qsv→h264_amf→libx264(veryfast) 1프레임 probe 후 선택,
   settings('render.encoder') 캐시·강제 옵션.
3) media/proxy.py: 540x960 H.264 veryfast 프록시 + 필름스트립 10장 + (선택) 파형.
   cache/proxy/{assetId}_v1.mp4, _strip.jpg. 이미 있으면 재생성하지 않는다.
   원본은 렌더에만 쓰고 프리뷰는 프록시로만(D17).
4) media/still.py: 지정 시각 프레임 추출(썸네일 후보), 원본/클린 클립 양쪽 지원.
5) core/cleanup.py: 캐시 상한 30GB LRU. cache/media·proxy·models·ocr 순서로 오래된 것부터,
   projects/{id}/timeline.json 이 참조하는 파일과 item_uses 가 참조하는 소재는 보존.
   여유 3GB 미만이면 다운로드·렌더 시작 차단(§10.5).
6) api/media.py: POST /api/media/{assetId}/proxy, GET /api/media/{assetId}/still?t=.
7) 성능 측정: 45초 원본 프록시 8~15초, 필름스트립 1초 이내(수치 기록).
8) 실패 허용: 프록시 실패 → 원본으로 프리뷰("프리뷰 느림" 배지, §8.5), 썸네일 실패 → 프레임만.

하지 말 것: 원본 해상도 프리뷰, 프록시를 렌더 입력으로 사용, 프레임을 프로젝트 밖에 저장,
캐시 정리에서 참조 중 파일 삭제.

검증: pytest -q sidecar/tests/test_ffmpeg.py + 3개 샘플(영상/이미지/16:9) 처리 후 수치 표
```

---

### P1-2a · 앱 셸 — 상단 상태바(Isom Studio · 쇼츠 자동화) · 좌측 6단계 · 우측 고정 미리보기

- **목표(역할)**: 설계안 §1의 앱 셸을 만든다. 어느 단계에서든 같은 자리에 미리보기가 있고, 단계 이동이 한 번의 클릭이다.
- **참조**: 설계안 §1.1 상단 상태바, **§1.1.1 화면 테마 3종**, **§1.1.2 `⚠ 확인 필요 N` 통합 인박스**, §1.2 좌측 사이드바, §1.3 화면 전환·복귀 규칙, §9.4 설정(화면·알림 탭), §9.6 백그라운드 알림, §14.3(⑥ 골격은 W2), §10.3 `apps/web/src/features/*`
- **수정/생성**: `apps/web/src/{App.tsx,layout/{TopBar,Sidebar,PreviewPane,StageRouter}.tsx}`, `apps/web/src/features/inbox/{InboxPanel.tsx,InboxBadge.tsx}`, `apps/web/src/features/publish/PublishPage.tsx`(비활성 골격), `packages/ui/src/{Dictionary.ts,StepRail.tsx,Badge.tsx,ThemeToggle.tsx,tokens.css}`, `packages/platform/src/{client.ts,sse.ts,types.ts}`
- **완료 기준**: 상단 6개 요소 + **테마 칩 3종**·좌측 6단계·우측 9:16 미리보기 자리가 §1과 같고, ⑥이 비활성 골격으로 존재하며, `Ctrl+1~6`·`Ctrl+N`·`Ctrl+Enter`·`Esc`가 동작하고, SSE가 끊겨도 자동 재접속한다. **`다크`/`화이트`/`미드나잇`을 바꿔도 배치가 그대로이고, 화면 어디에도 보이지 않거나 대비가 무너지는 글자가 없어야 한다**(라이트 모드 전 화면 육안 확인). **상단 `⚠ 확인 필요 N` 배지가 0개면 숨고, 누르면 통합 인박스(§1.1.2)가 드롭다운으로 열려 `[풀기]`가 그 화면·그 자리로 이동한다.**

```text
[P1-2a] 앱 셸 + platform 클라이언트
설계안 §1, §1.1.1, §1.3, §9.4, §10.3, §10.6 을 근거로 한다.

1) packages/platform/src/client.ts: createClient({baseUrl, token}) → get/post/put/delete.
   - 응답 봉투 {ok,data,error} 파싱, ok=false 면 ApiError{code,message,detail}
   - 타임아웃(기본 30초, 작업 시작 API 10초), 재시도 없음(멱등 POST 는 호출 측이 결정)
   - If-Match 헤더 지원(timeline PUT)
   - TanStack Query 훅: useJob/useBoard/useTimeline/useProject
2) sse.ts: EventSource 대체(토큰 헤더 필요 → fetch 스트림 파서). event: job|key|risk|stage|log.
   재접속 지수 백오프(1→2→4→8초, 최대 30초), last-event-id 유지, 중복 이벤트 무시.
3) 앱 셸 3분할
   - 상단 상태바 6개(§1.1): ⓪ **🛒 Isom Studio · 쇼츠 자동화** + `v3.0`(가장 왼쪽 고정 — 모든 화면에서 같은 자리)
     ① 현재 편(제품명 ▾, 최근 편 10개 + [홈]) ② [✚ 새로 시작]
     ③ **AI 연결됨 · 키 N개**(한도 소진 시 "키 5개 · 2개 한도", 키 0개면 빨간 점 → 키 창)
     ④ **로그인 X/5** ⑤ 이용 상태 대신 **빌드 채널**(dev|beta|stable, ⚠️ 자체 라이선스 없음)
     ⑥ 언어(ko/en/ja/zh) · 💬 · ❓ · ⚙️ — **언어 왼쪽에 테마 칩 3종**(`●다크 ○화이트 ●미드나잇`, 9번)
     ⑦ **`⚠ 확인 필요 N`** — ⑥ 왼쪽(또는 ③ 키 요약 옆). **0개면 숨긴다**(빈 배지 금지). 숫자는 인박스 항목 수
   - 좌측 사이드바(§1.2): **Isom Studio · 쇼츠 자동화**(작은 워드마크) / 📊 내 성과 / 🏠 편 작업 / **① 링크·검색 → ② 비슷한 제품 →
     ③ 대본·음성 → ④ 자동 편집 → ⑤ 썸네일·제목 → ⑥ 내보내기·업로드** / 🗂 대량·예약 제작 BETA /
     ⬇ 멀티 다운로더 · ✨ 자막 지우개 · ⚙️ 설정 / 🛍 쿠팡파트너스 홈페이지 꾸미기 /
     💡 피드백 + 최근 업데이트(첫 줄, 클릭 시 내역)
   - 우측 고정 미리보기 9:16(모든 단계에서 같은 자리, 프록시·자막 실시간)
   - 6단계 라우트는 빈 화면 + 제목만. **⑥은 로그인 X/5 자리·대상 칩·`Phase 3에서 열립니다` 비활성
     골격까지 W2에 만든다**(§14.3). 각 단계 왼쪽에 ①~⑥, 완료=초록 체크·현재=주황·잠김=회색(§2.3).
4) 규칙(§1.3): 입력 필드 300ms 디바운스 자동 저장("저장 버튼" 없음), 편 전환 시 그 편의
   가장 뒤처진 미완료 단계로 이동, 앞 단계 건너뛰기는 경고만(강제 잠금 없음),
   필요한 단계만 쓰는 경로(③ 대본만/⑥ MP4만)를 막지 않는다.
5) 단축키: Ctrl+1~6, Ctrl+N, Ctrl+Enter(현재 단계 주 버튼), Esc(모달 닫기).
6) packages/ui: UI 문자열 ko/en/ja/zh 4개 JSON. **AI에는 contentLanguage 파라미터를 따로 준다**
   (한국어 채널에 중국어 대본이 나오는 사고 방지). 하드코딩 문자열 금지.
7) 에러 표시: risk 는 전역 모달, job 실패는 토스트+로그 열기, 네트워크 끊김은 배너.
8) 편이 없을 때도 상단이 보인다(편 이름 자리에 `편 작업`).
9) **화면 테마 3종(§1.1.1)** — `dark`(기본) / `light` / `midnight`(추천).
   - `packages/ui/src/tokens.css`: `:root`(dark) + `[data-theme="light"]` + `[data-theme="midnight"]`
     세 블록에 같은 토큰 이름을 정의한다: `--bg·--bg2·--panel·--panel2·--panel3·--surface-1/2·--inset·--field·--chip*`
     `--line·--line2·--line3·--line-soft` / `--tx·--tx2·--tx3·--tx4·--tx-mid` / `--orange·--orange-bg·--orange-ln·--orange-tx·--on-accent`
     `--green·--green-bg·--green-ln·--green-tx` `--red…` `--blue…` `--yellow…` `--media-a/b/c`(사진·영상 자리).
   - **컴포넌트에 hex 금지**: 모든 배경·보더·글자·배지는 `var(--…)`만. 새 색이 필요하면 토큰을 3개 테마에
     모두 추가한다(한 테마에만 추가 금지). 리뷰에서 `grep -E "#[0-9a-fA-F]{6}" apps/web/src packages/ui/src`
     결과가 `tokens.css` 밖에 나오면 실패로 본다(썸네일용 사용자 색상값은 예외).
   - `ThemeToggle.tsx`: 상단 상태바 ⑥ 언어 앞에 세그먼트 칩 3개(`다크`·`화이트`·`미드나잇`). 누르면
     `<html data-theme>`를 바꾸고 `settings.theme`에 저장(`PUT /settings`). 설정 창(§9.4 `화면`)에도
     같은 값을 쓰는 카드 3장 — **한쪽을 바꾸면 다른 쪽 표시도 즉시 바뀐다**. 실행 중 재시작 없이 적용.
   - **라이트 모드 배지 튜닝**: 배지·태그 글자는 라이트에서 더 진한 값을 쓴다(초록 `#15803d`, 주황 `#b45309`,
     빨강 `#b91c1c`, 노랑 `#a16207`, 파랑 `#1d4ed8`). 원색(`#35d07f`·`#ff8a3d`·`#ffd400`)을 라이트 배지 글자에 직접 쓰지 않는다.
   - **9:16 미리보기**: 폰 프레임·주변 패널은 테마를 따르고, 영상 화면(장면·자막·블러 영역)은 모든 테마에서
     어두운 영상 톤을 유지한다(흰 배경 위 흰 자막 사고 방지). ② 카드·⑤ 썸네일의 사진 자리도 중간 톤 고정.
   - 상태는 색만으로 말하지 않는다(§2.3) — 테마가 바뀌어도 `✓`·`●`·`✕`와 글자가 함께 있어야 한다.
   - 검증: 3테마 × 12화면을 스크린샷으로 남기고, 라이트에서 배지·표·인풋·사이드바 글자 대비를 눈으로 확인한다.
     자동 검사(텍스트 색 vs 배경색 대비 3:1 미만 목록)를 스크립트로 뽑아 0건이 되게 한다(그라데이션 배경·숨김 체크표시는 제외).
10) **통합 인박스(§1.1.2)** — `features/inbox`
   - 데이터: `GET /api/inbox` → `{items:[{id,kind,severity,projectId?,projectNo?,title,reason,resolveAt?,target}]}`.
     `kind = blocked | login | quota | upload_failed | disk`, `target = {screen:"s4"|"settings", ref:"key:2"|"login:instagram"|…}`.
   - 세는 것/세지 않는 것(§1.1.2 표)을 **서버에서 계산**한다: 자동 재시도 중·백그라운드 계속 job·렌더 대기 순번·
     한도 리셋 대기는 목록에 넣지 않는다. 편당 최대 1줄, 정렬 ①막힘 ②로그인 ③키 ④업로드 ⑤디스크(같은 종류는 최근 순).
   - `InboxBadge`: 0이면 **렌더하지 않는다**. `stage`·`job`·`key` SSE 이벤트로 숫자가 바뀌면 한 번 깜빡임(모달·소리 금지).
   - `InboxPanel`: 상단바 아래 **드롭다운**(모달 아님), 바깥 클릭·`Esc`로 닫힘, `Ctrl+Shift+I`로 어느 화면에서든 열림.
     줄마다 `[풀기]` → `target.screen`으로 이동하며 `ref`가 가리키는 칸에 포커스·스크롤(키 행 강조, ⑥ 로그인 칸 강조).
   - **해결 자동 소거**: 키 재시도 성공·로그인 복구·업로드 재시도 성공·디스크 확보 시 서버 목록에서 빠지면 배지도 준다.
     사용자가 체크해 지우는 목록이 아니다(해소 전에는 지울 수 없다).
   - 홈의 `막힘 편 3 · [보기]`(§2.1)는 **그대로 여기에 같이 둔다**: 인박스의 `[풀기]`가 홈의 `막힘` 필터로 들어간다.
11) `⚙️ 설정`에 **알림 탭**(§9.4·§9.6)을 같이 만든다 — 렌더 완료·배치 완료·업로드 실패·한도 토스트 on/off,
   `방해 금지 22:00~08:00` 기본 ON, 작업표시줄 진행률 표시. 값은 `settings.notify_*`.

하지 말 것: 화면별 fetch 직접 호출, SSE 폴링 대체, 영어 문구 하드코딩, 5단계 레일·위저드 명칭,
상단에 자체 라이선스 상태 표시(우리 앱에는 없다), 단계 강제 잠금,
**컴포넌트 안 hex 색상·테마별로 다른 레이아웃(테마는 색만 바꾼다)·영상 화면까지 밝히는 라이트 테마,
인박스에 자동 재시도 중·백그라운드 job을 세기, 0개 배지·모달/소리로 알리기, 인박스에서 사용자가 임의로 항목 지우기.**

검증: npm run test -w @shop-shorts/platform (봉투·에러·재접속 목 테스트)
- 화면 스크린샷(상단·사이드바·미리보기 자리) + Ctrl+1~6 이동 확인
```

---

### P1-2b · ① 시작 카드 — 링크·영상 넣기 + 쿠팡 상품

- **목표(역할)**: 링크 최대 12개·내 PC 영상으로 시작하고, 쿠팡 상품 URL을 상품 카드로 해석한다.
- **참조**: 설계안 §3.1 카드 ①·URL 표, §6.4 쿠팡 API 연결, §12.1 쿠팡 역할
- **수정/생성**: `sidecar/app/collect/{urls.py,query.py,coupang.py}`, `sidecar/app/api/start.py`, `apps/web/src/features/start/{StartPage.tsx,LinkCard.tsx,ProductCard.tsx,PlatformChips.tsx}`, `sidecar/tests/test_query.py`
- **완료 기준**: 10종 URL이 각각 올바른 모드로 처리되고, 쿠팡 상품 URL이 상품명·가격·이미지·딥링크로 해석되며, 첫 링크가 대표 영상이 된다.

```text
[P1-2b] 시작 카드 ① 링크·영상 + 쿠팡
설계안 §3.1, §3.3, §6.4, §12.1 을 근거로 한다.

1) 화면(§3.1): 한 줄에 링크 1개, 최대 12개. 붙여넣는 즉시 오른쪽에 플랫폼 배지
   (틱톡·샤오홍슈·유튜브·인스타·더우인·빌리빌리·타오바오·쿠팡). 인식 못 한 줄은 빨간 테두리 +
   "지원하지 않는 링크". 첫 줄 = 대표 영상(★).
   [동영상 고르기](mp4/mov/webm) → 링크 없이 1편 시작, 파일은 cache/local/{sha8}/로 복사
   (원본 이동·삭제 없음).
   ☑ 비슷한 제품 영상도 찾아서 보여주기 — **기본 ON**. 끄면 2단계를 건너뛴다.
   어디서 찾을까요? [유튜브] [틱톡] [샤오홍슈] [인스타] [빌리빌리] — 기본 선택 유튜브·틱톡·샤오홍슈,
   인스타는 "로그인 필요" 안내.
   [분석 시작] 옆에 예상 시간(`링크 2개 · 3플랫폼 · 예상 1~3분`).
2) POST /api/start/resolve {projectId?, links[]|localFile|keyword|productName, platforms[], similar}
   → {mode, productCard?, analysisCard?, querySet, representative}
   - classify 는 P0-2a 재사용. product → 상품 카드, video_direct → 그 1건 + 유사 검색,
     keyword → 카드 ③과 같은 취급, unsupported → 줄별 오류.
3) collect/coupang.py: 쿠팡파트너스 OpenAPI HMAC 서명.
   - GET products(키워드·상품ID), POST deeplink. 키는 settings(coupang.accessKey/secretKey, DPAPI).
   - 키 없으면 mock fixtures/coupang_product.json + 응답에 mock:true.
   - 단축 URL(link.coupang.com/a/)은 리다이렉트 추적 후 상품ID.
   - 응답 필드·호출 한도는 실측 전 ⚠️ 주석(§16.5).
4) collect/query.py: QuerySet 생성 — 상품명 정규화(대괄호·특수문자·과장어 제거, 용량·수치 보존),
   ko 3~5, zh 2~3(LLM 1회, 실패 시 카테고리 사전), en·ja 2~3, brand, model, features, phash,
   negatives(카테고리별). products.queries_json 에 저장, 같은 상품 재해석 시 LLM 호출 0회.
5) 진행: "분석 중… 12초"처럼 **초를 센다**(멈춘 것처럼 보이지 않게). [중지]는 즉시(다음 요청부터 안 보냄),
   이미 받은 결과는 남긴다.
6) 화면 안내문 그대로: **"대본·음성을 만들어도 원본 영상이 자동으로 생기지는 않아요"**(§3.1).
   대본과 소재는 별개이고, 둘이 만나는 곳은 ④ `[장면·대본 자동 맞추기]`이다.
7) tests/test_query.py: 정규화 8케이스, 키워드 개수, 재해석 캐시(호출 카운터), negatives,
   unsupported 3케이스.

하지 말 것: 12개 초과 입력 허용, 첫 링크를 대표로 두지 않기, 키 없는 실호출, 번역을 브랜드·모델명에 적용,
"대본과 소재는 별개" 안내 제거.

검증: pytest -q sidecar/tests/test_query.py + 10가지 입력 수동 확인(mode·결과 요약을 PR에)
```

---

### P1-2c · ② 카테고리 대량 스캔 — 견적·job·진행

- **목표(역할)**: 팔 상품이 없어도 시작할 수 있게, 검색어 묶음·견적·백그라운드 스캔·부분 실패를 만든다.
- **참조**: 설계안 §3.2 카드 ②·내장 묶음, §3.3 견적식·job 구조·상한, §4.8 부분 실패
- **수정/생성**: `sidecar/app/collect/{bundles.py,scan.py}`, `sidecar/app/api/scan.py`, `apps/web/src/features/start/{ScanCard.tsx,EstimateBar.tsx,ScanProgress.tsx}`, `sidecar/tests/test_estimate.py`
- **완료 기준**: 견적이 §3.3 식과 화면 숫자에 맞고, 60분 초과 확인 모달이 뜨며, 키워드×페이지 단위로 이어하기·캐시가 동작한다.

```text
[P1-2c] 카테고리 대량 스캔
설계안 §3.2, §3.3, §4.8 을 근거로 한다.

1) 내장 7묶음(합 39개) — 칩에 개수만. 호버에 실제 중국어 검색어 목록 + [이 묶음만 편집](사용자 사본).
   묶음마다 negatives_zh(세제·수세미·리필 등)를 갖고 결과에서 기본 제외(접기 가능).
   초기값은 §3.2 표(주방 10·수납·정리 8·청소·도구 6·욕실 5·세탁 4·현관·생활 4·기타 2).
   단어는 우리 초기값(⚠️)이며 Phase 0에서 20~30개 스캔으로 품질을 검증한다.
2) 입력: 추가 검색어(쉼표·줄바꿈, 최대 20) — 한국어면 [중국어로 번역해 넣기] 제안.
   페이지 1~5(기본 3), 기간 전체·1일·1주·반년(기본), 정렬 좋아요순(기본)·최신·종합.
3) 견적(§3.3): N = 선택 묶음 count 합 + 추가 검색어 수,
   M ≈ N × P × 70초 / 60 (+ 선택한 상세 K × 4초). 화면: `검색어 39개 · 약 138분 · 좋아요순`.
   70초/페이지는 settings.scan.secPerPage. **누르기 전에** 보여준다.
   60분 초과면 확인 모달 + `백그라운드로 돌리고 다른 편 작업하기`.
4) job 구조: scan.batch(bundles[], extraKeywords[], pages, time, sort, platform)
   → 하위 scan.search:{platform}:{kw}:{p} (키워드×페이지 = 멱등 단위).
   - 완료한 (kw,page)는 건너뛴다. 페이지 경계에서만 멈춘다(중간에 끊으면 서명 오류).
   - 진행: `키워드 12/39 · 34% · 남은 약 1시간 10분`.
   - 상한: 배치당 40검색어(초과 확인), 일일 120(kw×page). 보관 14일, 1차는 썸네일만(≈40KB/건).
   - 캐시: 같은 날·같은 (플랫폼·키워드·페이지·기간·정렬) 24시간, [새 항목만 보기].
5) 부분 실패(§4.8): 한 키워드가 차단되면 그 키워드만 blocked, 나머지 계속.
   소스 칩에 사유 + [다시 시도]. 전부 실패면 빈 보드 + `진단 로그 열기`.
6) API: POST /api/scan/batch → {batchId, estimateMin, jobId}, GET /api/scan/{id} → 진행·결과 요약.
   board_sessions 는 project_id NULL + scan_batch_id 로 만든다.
7) tests/test_estimate.py: 39×3 → 136.5분±, 20개×5 → 계산, 60분 경계, 상한 40/120, 이어하기 멱등.

하지 말 것: 견적 없이 시작, 138분을 "2시간"으로 반올림해 숨기기, 중간 페이지에서 강제 중단,
차단된 키워드를 빈 결과로 속이기, 프로젝트 없이 못 돌게 만들기.

검증: pytest -q sidecar/tests/test_estimate.py + 위젯 화면에서 숫자 일치 확인(39/3/138)
```

---

### P1-2d · ③ 제품명·릴스로 시작 (국내 인기 릴스로 찾기 → 깊은 분석 승격)

- **목표(역할)**: 상품 URL도 영상도 없이 제품명만으로, 또는 국내 인기 릴스에서 원본을 찾아 중국어 키워드 3~6개를 만든다.
- **참조**: 설계안 §3.4 카드 ③ 두 갈래·키워드 규칙, §3.5 깊은 분석 A1~A4, §5.1.1 "영상 없이" 경로
- **수정/생성**: `sidecar/app/collect/{reels.py,keywords.py}`, `apps/web/src/features/start/{NameCard.tsx,KeywordPreview.tsx}`, `sidecar/tests/test_keywords.py`
- **완료 기준**: 제품명만으로 중국어 키워드 3~6개(근거·신뢰도)와 대본 후보가 나오고, 국내 인기 릴스로 찾기는 영상을 받지 않고 2~5초에 끝나며, 로그인 벽이면 링크를 버리고 제품명만 쓴다.

```text
[P1-2d] 카드 ③ 제품명·릴스로 찾기
설계안 §3.4, §3.5, §5.1.1 을 근거로 한다.

1) 화면: 카드 ②의 A/B 탭은 `A. 도우인 인기` / `B. 국내 인기 릴스로 찾기`, B의 실행 버튼은
   `[릴스로 원본 찾기]`. 제품명(한국어) [싱크대 냄비 정리대] / 릴스 링크(선택) / 메모(선택) /
   [중국어 키워드 만들기] [대본만 쓰기] → 키워드 3~6개 미리보기 → [②로 넘기기].
2) 제품명만: AI 대본·음성 후보 + 중국어 키워드 3~6 (10초~1분). 프로젝트 없이 ③만 쓰는 길을
   막지 않는다(§1.2 "필요한 단계만"). [대본만 쓰기]는 ③ 화면으로 바로 간다.
3) 국내 인기 릴스로 찾기(얕은 분석, §3.4): **영상을 받지 않는다.** 공개 메타(캡션·해시태그·OG 이미지)만 읽고
   2~5초에 키워드 3~6개 + 근거·신뢰도를 낸다. 로그인 벽·지역 제한이면 링크를 버리고
   제품명·메모만 사용(화면에 "링크는 못 읽었어요" 배지).
4) 깊은 분석 승격: [깊게 분석] → §3.5 A1~A4(P0-2a 프로브 승격). 프레임은 analysis/에만 두고
   media/로 복사하지 않는다. 영상 못 받으면 자막·설명·썸네일만으로 분석 + "프레임 없이 분석됨" 배지.
5) 키워드 규칙: 간체 중국어 2~8자, 상품명 위주(동작·수사 금지), 한국어 음차·브랜드명 금지,
   너무 넓은 단어(`收纳`만) 금지. 생성 후 로컬 사전으로 한자 포함 확인.
   사용자가 키워드를 고치면 그 수정본을 캐시해 다음에 같은 제품이면 먼저 제시.
6) 저장: products.queries_json + board_sessions(스캔으로 넘길 때). 릴스 메타 원문은 raw 에.
7) tests/test_keywords.py: 3~6개, 한자 포함, 브랜드/음차 거부, 넓은 단어 거부, 수정본 캐시.

하지 말 것: 릴스 영상 다운로드, 로그인 우회, 키워드에 브랜드·한국어 음차, 7개 이상 남발,
프로젝트 없이는 못 쓰게 만들기.

검증: pytest -q sidecar/tests/test_keywords.py + 제품명 1건·릴스 1건 수동(응답 초 기록)
```
---

### P1-3a · 수집 라우터 + catbus 어댑터 제품화

- **목표(역할)**: 소스별 하위 job·부분 실패·캐시를 갖춘 수집 라우터를 만들고 catbus를 어댑터로 승격한다.
- **참조**: 설계안 §12.1 소스 역할, §12.2 catbus 매핑·오류, §4.8 부분 실패, §3.2 job 구조, §10.5 `source_items.origin`
- **수정/생성**: `sidecar/app/collect/{base.py,router.py,catbus.py,normalize.py}`, `sidecar/app/api/collect.py`(검색), `sidecar/tests/test_router.py`
- **완료 기준**: 4소스 검색이 소스별 하위 job으로 돌고, 1개가 실패해도 나머지 결과로 보드가 뜨며, 같은 상품·같은 날 재검색은 캐시를 쓴다.

```text
[P1-3a] 수집 라우터 + catbus 어댑터
설계안 §12.1, §12.2, §4.8, §3.2 를 근거로 한다.

1) collect/base.py: SourceAdapter Protocol — platform, sort_keys, search(q, sort, limit, ctx),
   media(item, ctx), download(refs, dest, ctx). 어댑터는 자기 실패를 예외로 던지고 라우터가
   SourceState 로 바꾼다.
2) collect/router.py: POST /api/collect/search {projectId?, querySet, sources[], sort}
   - board_sessions 1행 생성(state_json: 소스별 상태 ok|expired|blocked|error)
   - 소스별 하위 job collect.search:{platform} (검색 동시성 2, 플랫폼별 1)
   - 질의는 상품당 최대 3개, 소스당 결과 30, 검색 타임아웃 90초
   - 지원하지 않는 정렬은 가장 가까운 축으로 내리고 applied_sort 를 결과에 실어 보낸다
     (예: xhs views → likes, "좋아요 순으로 대신 정렬됨" 표시)
   - 부분 실패(§4.8): 1개 실패 → 나머지 표시, 로그인 필요 → 배지, 전부 실패 → 빈 보드 + 진단,
     타임아웃(소스 90초) → 부분 결과 + "N건까지만"
   - SSE: 소스별 상태는 job 이벤트 {id, kind:"collect.search:{platform}", status, progress}로,
     차단은 risk 이벤트(verifyUrl)로 보낸다. stage 이벤트는 편 상태(ST1~ST7) 전용이다(§10.6).
3) collect/catbus.py: P0-2b 래퍼를 어댑터로 감싼다. search/media/download 3함수만 노출.
   normalize.py 로 SourceItem 변환(P0-2d 재사용). 세션 만료 → sessions 테이블 + AUTH 배지.
4) 캐시: 같은 project·같은 product·같은 날 → 기존 세션 결과 재사용(수동 [다시 검색]은 force=true).
5) 두 모드 통합(§12.3): 자동 수집 결과(origin="auto")와 직접 고르기 담기(origin="pick")가
   같은 source_items 에 들어가고, 정렬·중복·다운로드·선택이 한곳에서 동작한다.
6) 테스트: 어댑터 1개 예외 → 나머지 3개 결과, applied_sort, 캐시 재사용, 전부 실패 상태,
   origin 구분, 90초 타임아웃 부분 결과.

하지 말 것: 소스별 결과를 다른 스키마로 화면에 넘기기(C1 계약 위반), 실패 소스를 빈 배열로 속이기,
플랫폼 병렬 호출(동시성 1), 직접 고르기 결과를 별도 테이블에 넣기.

검증: pytest -q sidecar/tests/test_router.py + 실검색 1회(소스별 카드 수·상태 표)
```

---

### P1-3b · 타오바오·알리 어댑터 + 감독(Supervisor)

- **목표(역할)**: 타오바오·알리 어댑터와 감독(차단 감지 → 사용자 해결 → 1회 재개) 흐름을 완성한다.
- **참조**: 설계안 §12.4 타오바오·알리, §12.5 감독·호출 예절, §10.6 risk 이벤트, §13.4 자동 우회 없음
- **수정/생성**: `sidecar/app/collect/{taobao.py,aliexpress.py,risk.py}`, `sidecar/app/api/collect.py`, `apps/web/src/features/board/RiskModal.tsx`
- **완료 기준**: 캡차 감지 시 job이 `blocked`가 되고 verifyUrl 모달이 뜨며, 사용자가 푼 뒤 1회만 자동 재개된다. 두 번째 차단은 세션 종료까지 blocked다.

```text
[P1-3b] 타오바오·알리 어댑터 + 감독
설계안 §12.4, §12.5, §10.6, §13.4 를 근거로 한다.

1) collect/taobao.py: P0-2c 프로브를 어댑터로 승격.
   - 프로필 profiles/taobao, zh-CN/Asia/Shanghai, persistent context
   - 카드 수집 + 상세 응답 가로채기(영상 URL·상세 이미지·가격·옵션)
   - 최대 3스크롤, 판매량 salesDisplay 병기, 요청 간 2~5초 랜덤
2) collect/aliexpress.py: 공개 SEO 카드만. media_count 0 허용. 상세·리뷰 요청 금지.
3) risk.py: detect(page) -> RiskControl | None. 감지 즉시 페이지 작업 중단(§12.5 상수 한 곳).
4) 감독 흐름:
   - RISK_CONTROL → job.status='blocked', error_code=RISK_CONTROL, detail{kind, verify_url}
   - SSE risk 이벤트 → 전역 모달 "타오바오 확인이 필요합니다 — 브라우저에서 직접 풀어주세요
     [브라우저 열기]"
   - 2초 폴링으로 해결 감지 → 같은 job 1회 재개. 또 걸리면 그 소스는 세션 종료까지 blocked
   - blocked 는 자동 재시도·기동 복구 대상이 아니다
5) 호출 예절: 검색 2~5초·이미지 CDN 1~3초·상세 3~6초 랜덤, 플랫폼별 동시성 1,
   시간당 타오바오 30·더우인 50·샤오홍슈 30, 하루 수집 300항목·스캔 120(kw×page).
   야간 자동 실행 없음(사용자가 시작한 작업만, 예약은 §9.3).
6) 로그: 키워드·페이지·건수·차단 사유만. 쿠키·토큰 마스킹.
7) 테스트: 캡차 fixture → blocked + verify_url, 해결 fixture → resume 1회, 2회차 → source blocked,
   블록 상태에서 재시도 호출이 거부되는지.

하지 말 것: 캡차 해결 자동화·프록시 로테이션·UA 변경 반복, blocked 상태에서 재시도,
risk 를 로그로만 남기고 UI에 안 보여주기, "차단됨"을 "느림"으로 표시.

검증: pytest -q sidecar/tests/test_risk_flow.py + 실패 시나리오 수동 1회(모달 스크린샷)
```

---

### P1-3c · 보드 API — 지연 상세·이미 만든 영상·관련도·중복

- **목표(역할)**: 보드 조회·2차 상세·이미 만든 영상 필터를 API로 완성한다(정렬은 클라이언트).
- **참조**: 설계안 §4.1 카드 필드·지연 로딩(D33), §4.2 정렬·관련도, §4.5 이미 만든 영상, §4.6 중복, §10.5 `source_item_details`·`item_uses`
- **수정/생성**: `sidecar/app/collect/{normalize.py,rank.py}`, `sidecar/app/api/board.py`, `packages/board/src/{selectors.ts,filters.ts}`, `sidecar/tests/test_board_api.py`
- **완료 기준**: 120항목 보드가 300ms 안에 첫 표시되고, 상세는 요청한 N건만 로딩되며, `이미 만든 영상` 필터가 숨김 건수를 드러내고 null 지표 항목이 사라지지 않는다.

```text
[P1-3c] 보드 API + 지연 상세 + 이미 만든 영상
설계안 §4.1, §4.2, §4.5, §4.6, §10.5 를 근거로 한다.

1) 수집 시점에 계산해 source_items 에 저장: relevance(§4.2), duplicate_group, exactness,
   display_json, origin, detail_state.
2) GET /api/board/{sessionId}?sources=&kinds=&minDuration=&maxDuration=&verticalOnly=&minLikes=
   &minSales=&minRelevance=70&hideDuplicates=&hideUsed=1&page=&pageSize=
   - 서버는 필터·페이지·중복 접기만 하고 **정렬은 하지 않는다**(정렬은 클라이언트 순수 함수)
   - 응답 항목은 SourceItem(P0-2d) 그대로. raw 는 포함하지 않는다.
   - 그룹 정보 {duplicateGroup, groupSize, representativeId} 포함
   - hideUsed: item_uses 에 행이 있는 항목 제외 + 응답에 {usedHiddenCount} 를 반드시 함께 반환
     ("이미 만든 37건 숨김 · [보기]"용). 숨김은 삭제가 아니다.
3) POST /api/board/{sessionId}/detail {itemIds[]} — 2차 상세(판매량·가격·원본 URL·해상도·상세 이미지·
   댓글 20)를 source_item_details 에 캐시(7일). 호출 규칙: ①카드 더블클릭 ②[선택한 N개 자세히 보기]
   (라벨에 `약 N×4초`) ③[상위 30개 상세]. 동시성 플랫폼당 1, 요청 간 3~6초, 실패 3회 백오프.
   detail_state: none|queued|partial|done|blocked.
4) 미로딩 값은 `—`(null)이지 0이 아니다. 판매량 정렬을 고르면
   `상세 로딩된 43건만 판매량 비교 · [더 불러오기]` 배너를 띄운다.
5) packages/board/src/selectors.ts: useBoard(items, sortKey, dir, mode) — 정렬·필터 메모이즈,
   2,000행 50ms 목표. filters.ts 는 서버 필터와 같은 의미를 클라이언트에서도 제공(즉시 반응).
6) GET /api/board/{sessionId}/items/{id}/raw (개발 모드만).
7) 테스트: 필터 조합, 페이지 경계, hideDuplicates 대표 1건만, relevance 70 미만 접힘(삭제 아님),
   hideUsed 건수 반환, 상세 캐시 만료, null 유지.

하지 말 것: 서버 정렬 추가, 숨김을 삭제로 구현, raw 를 목록 응답에 넣기, 상세를 전량 선로딩,
이미 만든 영상을 조용히 빼고 건수를 숨기기.

검증: pytest -q sidecar/tests/test_board_api.py + 120항목 첫 표시 시간 측정(React Profiler 값 기록)
```

---

### P1-3d · ② 보드 UI — 카드 그리드 + 장바구니 + 두 버튼

- **목표(역할)**: "지표와 함께 훑고, 담아서, 담은 순서가 영상 순서가 되는" 보드 화면을 만든다.
- **참조**: 설계안 §4 화면, §4.3 장바구니, §4.4 두 개의 버튼(수동 vs 전자동), §4.5 이미 만든 영상, §4.9 카드 1개로 새 편
- **수정/생성**: `apps/web/src/features/board/{BoardPage.tsx,CardGrid.tsx,BoardTable.tsx,FilterBar.tsx,SortMenu.tsx,Cart.tsx,SummaryBar.tsx,AutoRunDialog.tsx,NewProjectFromCard.tsx}`, `packages/board/src/selection.ts`
- **완료 기준**: 카드 그리드(기본)·표(정밀)가 같은 데이터를 보여주고, 장바구니 순서가 `selection.json`으로 동결되며, `[나머지 전자동으로]`가 확인 지점을 지키며 ⑥까지 달린다.

```text
[P1-3d] 보드 UI + 장바구니 + 2단 분기
설계안 §4, §4.3, §4.4, §4.5, §4.9 를 근거로 한다.

1) 상단 소스 칩 **8종을 두 줄로 고정**(설계안 §4) — 윗줄 `샤오홍슈 20 · 타오바오 14 · 더우인 24 · 알리 9`,
   아랫줄 `빌리빌리 8 · 틱톡 20 · 인스타 0(로그인 필요) · 유튜브 20`. 칩 = 소스 이름 + 건수(오른쪽 정렬)
   + 그 아래 작은 지표/상태(좋아요·판매량·주문수 기준, 막힘은 `로그인 필요`). 한 줄에 8개를 밀어 넣지 않는다.
   + [🔍 비슷한 제품 더 찾기]. ①의 `어디서 찾을까요?` 칩도 **같은 8종·같은 순서**.
2) 카드 그리드(기본): 썸네일·길이·제목·작성자·좋아요/댓글/조회/수집/공유(있으면, **한국어 만 단위
   축약 `336만`**, 호버에 원값·`≈`)·게시일. 카드 클릭 = 담기/빼기(체크), `[▶ 보기]`는 앱 안 미리보기
   (다운로드 진행 %). 글자가 박힌 클립은 `글자 있음` 배지. 같은 클립을 또 쓰면 `2번 사용함` 배지.
   표 뷰(정밀)는 같은 데이터의 열 형태 — 카드 기본 정렬 좋아요순, 표 기본 종합 인기(§4.2).
3) 필터·정렬: 소스, 종류(영상/이미지), 길이, 세로만, 좋아요≥, 판매량≥, 관련도≥(기본 70),
   중복 숨기기, **이미 만든 영상 숨기기(기본 ON)**. 정렬은 L1/L2/L3 안내 문구 + 동점 규칙 고정.
   필터 변경은 즉시(서버 재조회 없음), 선택은 유지.
4) 이미 만든 영상(§4.5): 끄면 흐리게(40%) + `편 013 사용` 배지, 호버에 [그 편 열기] [사용 취소].
   상단에 `이미 만든 37건 숨김 · [보기]` — 숨겼다는 사실을 반드시 드러낸다.
5) 장바구니(우측 고정): ★ 대표 영상(기본은 ①의 첫 링크, 다른 카드로 옮길 수 있음),
   담은 순서 드래그/▴▾, [✕], 1.5초 미만 노란 배지, 같은 URL 재담기 무시+토스트,
   [＋ 내 동영상 추가], 상한 60, 하단 `선택 3 · 영상 2 · 이미지 14 · 예상 210MB`.
6) 두 버튼(§4.4):
   - [다음: 대본 쓰기 →] → ③으로 이동. 한 단계씩 확인하며 만든다.
   - [🍊 나머지 전자동으로] → ③~⑥을 **저장된 편 프리셋**으로 연속 실행하고 ⑥에서 멈춘다.
     안전장치: 상단 진행 바(`전자동 · ③ 대본 42%`) + 중간 개입,
     `대본 나오면 멈추기`·`편집 나오면 멈추기` 체크(기본: 편집 후 멈춤),
     **절대 자동 게시하지 않는다**, 단계 실패 시 그 단계에서 멈추고 배지.
     전자동은 "한 편을 0으로 만드는 버튼"이 아니라 "확인 지점을 뒤로 미루는 버튼"이다.
7) 카드 1개로 새 편(§4.9): 0개/2개 이상이면 비활성+안내, 1개면 확인 모달(제품명 번역 후보,
   `⚠ 이 영상 1개로 시작하면 컷이 반복됩니다. 2~4개를 권장합니다.` + [소재 더 담기] [그대로 시작]).
   이미 만든 영상이면 `편 013에서 이미 사용한 영상입니다` + [편 013 계속] [새 편 034] [다른 영상].
   결과: 편 번호 채번 → 그 1건 먼저 다운로드 → 오른쪽 아래 토스트 `편 034 생성됨 [열기]`.
8) 선택 상한 60, 61번째는 안내 후 차단. `[선택 항목 다운로드]`는 P1-3e.

하지 말 것: 선택을 화면 상태로만 유지, 정렬을 서버 요청, null 을 0 으로 표시, 이미 만든 영상을
조용히 숨기기, 전자동이 게시까지 가기, 1건으로 시작한 편에 `소재 더 담기` 배지 없이 넘어가기.

검증: 120행 첫 표시 ≤300ms, 필터 변경 후 선택 유지, 장바구니 순서 드래그, 60 상한,
이미 만든 영상 37건 숨김 표시, 전자동 1회(중간 멈춤 확인)
```

---

### P1-3e · 일괄 다운로드 + `selection.json` 동결

- **목표(역할)**: 선택 → 일괄 다운로드 → `selection.json` 동결을 끝까지 연결하고 ST1을 완성한다.
- **참조**: 설계안 §4.6 중복·원본화질·다운로드, §4.7 선택의 동결, §10.5 `media_assets`·`item_uses`, §2.2 ST1·ST2
- **수정/생성**: `sidecar/app/media/{download.py,dedupe.py,probe.py}`, `sidecar/app/api/media.py`, `sidecar/app/api/board.py`(select), `apps/web/src/features/board/DownloadProgress.tsx`
- **완료 기준**: 선택 3건이 원본 해상도로 내려오고, 중복 1건이 링크 처리되며, 중간에 앱을 꺼도 이어받고, `selection.json`이 §4.7 스키마와 일치하며 ST1이 선다.

```text
[P1-3e] 일괄 다운로드 + 선택 동결
설계안 §4.6, §4.7, §10.5, §2.2 를 근거로 한다.

1) POST /api/media/batch {projectId, itemIds[], mediaSelection?}
   → media.batch 그룹 job + 항목별 하위 job: media.resolve:{itemId} → media.download:{itemId} →
     media.probe:{itemId} → media.derive:{itemId}. 그룹 진행률 = 완료/전체, 실패 항목은 계속 진행.
2) 다운로드: 원본 해상도 복원(P0-2c) 후 저장. URL 정규화 → sha256 2단계 중복(중복이면 파일 재작성
   없이 기존 경로 링크 + 참조 카운트). .part + Range 재개, 백오프 5/20/60초 3회.
   항목 단위라 실패한 3건만 재시도.
3) 가드: 동시 3(소스별 1), 이미지 1~3초·영상 2~5초 간격, 항목 300MB·배치 3GB(초과 확인 모달),
   여유 3GB 미만이면 시작 차단, 완료 후 ffprobe/Pillow 검증·손상 시 1회 재시도.
4) 파일: cache/media/{platform}/{itemId}/video_01_{w}x{h}.mp4, image_01_{w}x{h}.jpg, manifest.json
   (정규화 전 URL, sha256, bytes, 해상도, 시각, 출처). width<720 이미지는 quality='lowres' +
   "저화질" 배지(9:16 크롭에서 화질이 무너진다).
5) SelectionManifest(§4.7): POST /api/board/{sessionId}/select
   - items[{sourceItemId, order(장바구니 순서), role(hook|product|feature|proof|cta), media[]}]
     media 는 선택한 것만(기본 영상 1 + 이미지 최대 4)
   - representative, querySet{ko,zh}, attribution[] 유지(삭제 금지), schemaVersion "1.0"
   - 파일: data/projects/{id}/selection.json + selections 테이블 미러
   - 동결 시 item_uses(selected) 기록 + source_items.used_at 갱신 → 다음 스캔에서 숨김(§4.5)
6) 상태: selection.json 존재 + 선택 항목 중 media.status='done' ≥ 1 → **ST1 완료**.
   프록시·필름스트립·region.confirmed_at 이 모두 있으면 **ST2 완료**(§2.2). stage 이벤트 발행.
7) DownloadProgress: SSE job 이벤트로 {done,total,bytes,currentItem}, 항목별 실패 [다시 시도].
8) 테스트: 3건 성공, 중복 1건 링크, 재개(중간 kill), 61번째 선택 거부, manifest 스키마,
   ST1/ST2 계산, item_uses 행.

하지 말 것: 원본 덮어쓰기, 중복을 삭제로 처리, 실패 항목을 조용히 건너뛰기,
상세 이미지 30장을 전부 selection 에 넣기, ST1을 수동으로 올리기.

검증: pytest -q sidecar/tests/test_download.py + selection.json 스키마 통과 + ST1/ST2 이벤트 확인
```

---

### P1-4a · Gemini 키 풀·모델 라우팅·연결 테스트 (제품화)

- **목표(역할)**: P0-7a를 제품 기능으로 승격해, 상단 상태바·설정 화면·키 0개 UX까지 연결한다.
- **참조**: 설계안 §7.1 키 풀, §7.2 라우팅, §7.3 상태 4종·YouTube 키 분리·검증·보관, §7.4 무료/유료, §7.5 비용·대기·중지, §7.6 글 작업 키, §7.7 키가 없을 때, **§7.8 AI 병렬 분산**
- **수정/생성**: `sidecar/app/ai/{keypool.py,models.py,router.py}`, `sidecar/app/api/ai.py`, `apps/web/src/features/settings/{AiKeysPanel.tsx,KeyRow.tsx,FirstRunDialog.tsx}`, `sidecar/tests/test_keypool.py`
- **완료 기준**: 키 5칸 저장·마지막 4자 표시·연결 테스트·상태 4종·리셋 시각이 동작하고, 상단 `AI 연결됨 · 키 N개`가 실제 1회 호출 성공을 반영하며, 키 0개면 작업을 시작하지 않는다.

```text
[P1-4a] 키 풀 제품화
설계안 §7.1~§7.7 을 근거로 한다.

1) AiKeysPanel(§7.1): 키 5칸, 상태 라벨 🟢 지금 사용 중 / ✅ 대기 중 /
   🟠 오늘 한도 다 씀 · 오후 05:00부터 다시 / 🔴 키가 올바르지 않음.
   [붙여넣기] [💾 저장] [🧪 연결 테스트] [지우기]. 화면에는 마지막 4자만.
   고정 경고문: `키는 구글 계정 1개당 1개만! 같은 계정으로 만든 키 2개는 한도가 같아요.
   다른 구글 계정으로 만든 키를 넣어주세요.`(§7.1 실제 문구)
   무료/유료 안내: 무료 키 하루 영상 약 2편, 유료 1편당 약 10~100원.
   무료 키 프라이버시 경고를 설정 화면에 명시: "무료 키로 보낸 상품 정보·대본은 구글 제품 개선에
   쓰일 수 있습니다. 민감한 내용은 넣지 마세요."(§7.4)
2) 저장·검증(§7.3): DPAPI 암호화 → **api_keys.secret_enc**(base64). §7.3의 "settings에 base64"는
   저장 위치를 느슨하게 적은 것이고, §10.5의 api_keys 테이블이 정본이다(부록 C). 저장 시 1회 자동 테스트(1토큰),
   이후 수동. 삭제 시 암호문 삭제 + 로그 마스킹 확인. 전체 키 복사 버튼 없음.
3) 상단 요약(§1.1): `AI 연결됨 · 키 5개`는 **방금 1회 호출이 성공**했다는 뜻. 저장만 된 키는
   `키 5개(미검증)`. 한도 소진이 있으면 `키 5개 · 2개 한도`. 키 0개면 빨간 점 + 클릭 시 키 창.
4) 키 0개 UX(§7.7): 작업 시작 버튼이 키 창을 띄우고 **작업을 시작하지 않는다**. 첫 실행 창:
   ①키 넣기(aistudio.google.com/apikey 1분 안내) ②업로드 로그인(나중에) ③초안 폴더(나중에).
   저장된 키가 틀리면 `API 키를 ⚙️ 설정에 넣어야 사용할 수 있습니다` 즉시 안내.
5) 모델 라우팅(§7.2): models.json {analysis,text,tts,image}, 사용 가능 모델 조회 후 최신 Flash 자동 선택.
   5가지 일(분석·장면 글자 판별·텍스트·TTS·AI 썸네일)의 모델 계열은 표 그대로.
   글 작업은 **한 번의 구조화 호출**로 제목 10개+설명+해시태그+썸네일 문구를 함께 받는다.
6) YouTube Data API 키 분리(§7.3): 설정의 별도 칸. 없으면 유튜브 검색은 catbus·직접 고르기로
   동작(기능 축소 안내만).
7) 글 작업 선택 키(§7.6): llm.text 우선순위 [gemini, claude, openai, grok], 실패 시 다음.
   이미지·TTS는 Gemini 고정. 없으면 Gemini만. 키가 하나도 없으면 템플릿 대본(§8.5)으로 앱이 돈다.
8) 비용·대기(§7.5): 유료 키일 때만 예상 금액(`이 편 예상 약 40원`), aiBudgetKrw 기본 0(경고만).
   job 카드에 `AI 응답 대기 · 12초`처럼 초를 센다, 60초 타임아웃 → 1회 재시도 → 실패 배지,
   [중지]는 즉시(다음 토큰 버림, 받은 부분 보존).
9) **병렬 분산(§7.8)**: 호출 대기열의 job을 번호 순서대로 빈 키에 하나씩 붙인다.
   `parallel = min(활성 키 수(active+idle), 5)` — **같은 계정 키는 병렬도에 세지 않는다**(계정 단위).
   한 키에 두 호출을 겹치지 않고, 한 키가 quota·invalid가 되면 남은 키로 계속(이미 돌고 있는 호출은 끝까지).
   한도가 플린 키가 생기면 병렬도가 자동으로 올라간다(재시작 불필요). 상단 요약은 `AI 연결됨 · 키 5개 · 동시 4`.
   편 안의 의존 단계(D1→D2→D3)는 병렬로 돌리지 않는다. 결과는 **요청 순서대로** 조립한다.
   중국 사이트 다운로드·FFmpeg 인코딩은 AI 병렬과 **다른 축**으로 1~2 큐(§7.8 표). 유료 키면 `aiBudgetKrw`
   합산으로 병렬도를 낮춘다.
10) tests: 429→다음 키, 리셋 KST 17:00, 전 키 소진, 400/401→invalid, 형식 3세대,
   **병렬도 = 활성 키 수·한 키 중복 호출 없음·같은 계정 키 미계상·요청 순서 보존**, 키 0개 시작 거부, 미검증 표시.

하지 말 것: 키 평문·로그 노출, 상단 "연결됨"을 저장만으로 표시, 같은 계정 5키를 한도 5배로 안내,
키 0개로 작업 시작, 유료 비용을 무료 키에 표시.

검증: pytest -q sidecar/tests/test_keypool.py + 화면에서 키 2개 저장·테스트·한도 전환(스크린샷)
```

---

### P1-4b · 초안 파이프라인 D1~D4 (대본·분해·TTS·자막)

- **목표(역할)**: D1~D4를 캐시·의존·실패 폴백과 함께 구현한다.
- **참조**: 설계안 §8 D1~D4·캐시 키, §5.1.2 텍스트 규칙, §5.1.4 목소리·시간표, §8.4 생성 규칙, §8.5 실패 허용, §11.2 ASS
- **수정/생성**: `sidecar/app/compose/{script_parse.py,pipeline.py,subtitle_ass.py}`, `sidecar/app/audio/{tts.py,whisper.py}`, `sidecar/app/api/draft.py`, `sidecar/tests/{test_script_parse.py,test_stage_cache.py}`
- **완료 기준**: 엔터=자막·빈 줄=영상 규칙이 정확히 동작하고, 같은 입력은 캐시로 재실행 0회이며, 목소리만 바꾸면 D3·D4만 다시 돈다.

```text
[P1-4b] D1~D4
설계안 §8(D1~D4), §5.1.2, §5.1.4, §8.4, §8.5, §11.2 를 근거로 한다.

0) compose/pipeline.py: D1~D9 오케스트레이터(§10.3 트리에 없음 — ADR에 근거 기록). 의존은 데이터로
   선언하고(코드 if문 금지), 산출물은 data/projects/{id}/stages/{D}/{hash}/ 에 둔다. 같은 해시면
   파일이 있으면 실행하지 않는다.
1) D1 대본: 입력 제품/분석 카드·script.*·소재 요약 → script.json(제목 2줄·강조어·문단).
   LLM 구조화 출력 1회 — {titleLines[2], highlights[], lines:[{text, section}], tone, lengthSec,
   sellingPoints}. 프롬프트에 금지어(최저가·완벽·1위·효능 단정) + 대가성 규칙 포함.
   후처리에서 금지어 치환("최저가"→"가성비 좋은") — LLM 무시 대비 이중 방어(§8.4).
   실패 시 템플릿 대본(상품명+가격+특징 3개) + "템플릿 대본" 배지(§8.5).
2) D2 문장 분해·길이 배분: parse_script(text)
   - 엔터 = 자막 1줄, 연속 빈 줄(2줄 이상) = 영상 1개 경계 (1줄은 경계 아님)
   - "- ", "· ", "1) " 불릿 제거, 앞뒤 공백 정리, 빈 섹션 무시
   - 한 줄이 4단어를 넘으면 그 지점에서 장면을 다시 배치(§5.1.2)
   - estSec = sum(글자수×scriptSecPerChar + 0.35), 첫 3편은 실측 TTS와 비교해 보정
   - lengthSec 목표로 줄별 target duration 배분, 0.8초 미만 줄은 합치기 제안
   - sectionBreaks(줄 인덱스) 편집 반영: 영상 나누기/위 영상과 합치기
3) D3 TTS: 줄별 합성 voice/lNN.wav, 줄별 duration. 캐시 hash(text, provider, voiceId, rate, pitch).
   provider: edge 기본 / gemini(Gemini 키) / piper / elevenlabs(키 없으면 비활성). rate 0.9~1.2,
   sentencePause 는 무음 삽입. 실패 → 무음 + 자막만(길이 유지) + "무음 초안" 배지. 변경된 줄만 재합성.
4) D4 자막 정렬: Whisper word_timestamps → 단어 타임스탬프. 실패 시 문장 길이 비례 배분
   ("자막 싱크 근사" 배지). subtitle.* 로 ASS 생성(14자 규칙, 위치 0~1, 안전영역 상단 8%·하단 14%,
   배경 박스·투명도, 강조 단어 같은 색). 텍스트 규칙·금지어 후처리는 D1·D2에서 끝낸다.
5) 캐시 검증 테스트:
   (a) voice.rate 1.15→1.1 → 실행 {D3,D4}
   (b) subtitle.color 변경 → {D4}
   (c) 대본 문장 1개 수정(잠금) → {D2,D3,D4} (바뀐 문장만 TTS, 나머지 캐시)
   (d) 아무것도 안 바꾸고 [적용] → 0단계
   job 로그로 증명(테스트가 실행 단계 목록을 수집).
6) tests/test_script_parse.py: 6픽스처(불릿, 빈 줄 2개, 빈 줄 1개, 공백만, 영문 혼합, 0줄),
   추정 오차(실측 TTS ±20%), 금지어 치환.

하지 말 것: 빈 줄 1개를 영상 경계로 처리, 확정 후 원고를 몰래 수정, LLM 실패를 빈 대본으로 넘기기,
전체 재생성, 자막을 이미지로 굽기.

검증: pytest -q sidecar/tests/test_script_parse.py sidecar/tests/test_stage_cache.py
(4케이스 실행 단계 목록 출력, 0단계 확인)
```

---

### P1-4c · ③ 대본·음성 화면

- **목표(역할)**: 3입력·첫 문장 추천·제목 2줄·강조 단어·목소리·줄별 시간표를 한 화면에 만든다.
- **참조**: 설계안 §5.1 화면, §5.1.1 대본 3입력, §5.1.2 텍스트 규칙, §5.1.3 제목 2줄·강조 단어, §5.1.4 목소리·속도·시간표
- **수정/생성**: `apps/web/src/features/script/{ScriptPage.tsx,ScriptInput.tsx,HookChips.tsx,TitleLines.tsx,VoicePanel.tsx,TimingList.tsx}`, `apps/web/src/features/script/DubMeter.tsx`
- **완료 기준**: 3입력이 모두 동작하고, 첫 문장 칩이 첫 문장만 바꾸며, 상태줄이 200ms 디바운스로 갱신되고, 줄별 시작~끝 시간표가 ④의 입력으로 저장된다.

```text
[P1-4c] ③ 대본·음성 화면
설계안 §5.1~§5.1.4 를 근거로 한다.

1) 상단: 제품 이름(링크)만 넣어도 AI 대본을 바로 써 줍니다 + [AI 대본 쓰기].
   영상 언어 [한국어▾] 톤 [정보형▾] 길이 [30s▾] 추가 요청(선택).
2) 3입력(§5.1.1): AI 대본 / 원고 넣기(.txt·.md 붙여넣기·파일, 엔터=자막·빈 줄=영상 안내) /
   녹음 넣기(파일 → Whisper 전사 → 대본 칸, 오인식 수정 UI, 원본은 voice/manual.wav) /
   영상 없이(제품 이름만 → AI 대본; 프로젝트 없이 ③만 쓰는 길).
3) 제목 2줄·강조 단어(§5.1.3): 제목 1줄(선택)·2줄(강조색 #FFD400), 강조 단어 쉼표 구분.
   저장은 timeline.meta.titleLines + TextClip.highlight.ranges — **이미지로 굽지 않는다**.
   한 줄 16자 권장(넘으면 자동 축소·2줄 분할 안내).
4) 첫 문장(시선 끌기) 추천(§5.1.2): 대본 위에 칩 3~5개. 누르면 **첫 문장만** 교체, 나머지는 그대로.
   후보는 D1과 같은 호출에서 받아 추가 비용이 없다.
5) 본문 편집: `1줄 = 1문장 = 1~2컷` 안내. 상태줄 `5문장 · 82자 · 예상 약 12초`(200ms 디바운스).
   [📋 대본 복사] [💾 대본 저장] [확정] → 줄 locked + [재수정]. 줄 사이 구분선으로 영상 나누기,
   줄 위 [위 영상과 합치기].
6) 음성(§5.1.4): provider 탭 Google TTS(Gemini 키)·edge-tts(무료 기본)·ElevenLabs·Piper.
   목소리 카드에 성별·톤 태그, 속도 0.9~1.2(`×1.15`), [🔊 음성 만들기].
   배속 변경 시 `배속 변경 → 12컷 재배치 · 약 6초`처럼 **미리 알린다**.
   결과: `▶ 0:00 / 0:32`, `✅ Google · Korean · 32.5초`, 줄별 `0.0~2.1s 문장` 목록,
   [📄 음성 저장](voice/full.mp3 + 줄별 wav). 바뀐 줄만 재합성(`바뀐 2문장만 다시 만듭니다 · 약 4초`).
   합성은 화면을 막지 않고 우하단 job 토스트로 진행(`음성 생성 100%`).
7) 하단: [📋 대본 복사] [💾 대본 저장] [다음: 자동 편집 →]. ST3(script.json + voice/* done) 이벤트.
8) 미리보기: 오른쪽 고정 9:16에서 자막·제목 2줄이 같은 폰트·같은 줄바꿈으로 보인다(§11.2).
9) 언어는 UI 언어와 별개(contentLanguage). 영어 UI로 한국어 영상을 만들 수 있어야 한다.

하지 말 것: 첫 문장 칩이 대본 전체를 바꾸기, 확정 후 몰래 수정, 음성 합성 동안 화면 잠금,
목소리 변경 시 전체 재합성, 제목을 이미지로 굽기.

검증: 3입력 각 1회, 첫 문장 칩 교체, 상태줄 갱신, 줄별 시간표 저장, 음성 저장 파일 재생
```
---

### P1-5a · 초안 파이프라인 D5~D9 + 부분 재생성(diff/apply)

- **목표(역할)**: 샷·씬 배분·오버레이·조립·썸네일을 완성하고, "무엇을 다시 만들지 + 예상 초"를 계산하는 부분 재생성을 붙인다.
- **참조**: 설계안 §8 D5~D9·캐시, §8.1 영향표, §8.2 `locked`, §8.5 실패 허용, §5.2.1 문장-장면 카드 매칭, §10.4 불변식
- **수정/생성**: `sidecar/app/{vision/detect_scene.py,compose/{scenes.py,timeline.py,overlays.py}}`, `sidecar/app/api/draft.py`, `sidecar/tests/{test_assemble.py,test_impact.py}`
- **완료 기준**: 22초 타임라인이 zod를 통과하고, locked 클립이 재생성 후에도 그대로이며, §8.1의 11가지 변경이 정확한 단계 집합을 낸다.

```text
[P1-5a] D5~D9 + diff/apply
설계안 §8, §8.1, §8.2, §8.5, §5.2.1, §10.4 를 근거로 한다.

1) D5 샷 분석: shots[] {index, start, end, duration, keyframePath, motionScore, hasText, aspect}
   - 키프레임 간격 최소 1.0초, 너무 많은 컷은 상위 N개로 병합, motionScore = 프레임 차분 평균
   - hasText 는 P0-4c OCR 후보가 있으면 true. 실패 시 장바구니 순서 균등 배분("순서 배분" 배지).
2) D6 씬 배분(§5.2.1): 문장 1개 = 카드 1개, 카드 안에 클립 1~2개(길이 합 = TTS 문장 길이).
   - cutSync=narration 기본: 줄 i 의 TTS 길이 = 클립 i 의 duration. 길면 트림, 짧으면 onShortClip
     (slow 0.5× 하한 / loop / freeze / trim)
   - 배분: 장바구니 순서 → 문장 순서. 대표 영상(★)의 가장 좋은 프레임은 첫 문장(훅)에 배치
   - clipReuse=false 면 같은 클립 재사용 금지(부족 시 "신규 클립 부족" + [새 소재 검색])
   - 교체 후보 3~5개는 유사도(OCR 글자 유무·움직임·주제)로 정렬, `✕`는 onShortClip 정책으로 채움
   - locked 클립·사용자가 바꾼 scenes[].mediaAssetId 는 재생성에서 유지(§8.2)
3) D7 오버레이·클린: 제목 2줄·배지·(광고) 라벨·핸들을 Pillow PNG 로. 템플릿 슬롯
   (title, price, badge, handle, adLabel, custom) 치환, scope(intro/persistent/outro) 별 enable 구간.
   블러·델로고는 확정된 장면별 regions 로 파생 클립({원본}_{clean}.mp4)을 만들고 원본은 덮지 않는다.
4) D8 조립: packages/timeline 스키마로 timeline.json 생성·검증. draft.paramsHash/stageHashes(D1~D9)/
   manualLocks 기록, 원자 저장(tmp→fsync→rename, .bak 1개). **ST4 = timeline.json 존재**.
5) D9 썸네일·프리뷰: D6 대표프레임 + 문구 + 프록시 → thumbnail.png(1080×1920) + draft_preview.mp4.
   D9는 값을 바꿀 때마다 항상 다시 돈다(저화질 480p·5fps, 3~8초).
6) 부분 재생성 API:
   - POST /api/draft/{id}/diff {params} → {impacts:[{stage,reason}], cached[], estimateSec, cost}
     실행하지 않는다. §8.1 영향표 + stages 캐시 존재 여부로 "진짜 실행할 단계"만 남긴다.
     응답 문구: "목소리 변경 → TTS + 자막 + 컷 12개 · 약 9초".
   - POST /api/draft/{id}/apply {params, confirm:true} → job group draft.apply
     영향 단계만 순서대로 실행, 실행 중 새 요청은 현재 단계 종료 후 최신 값으로 **1회만** 재실행.
     실패 단계는 이전 산출물 유지 + 오류 위치 표시.
7) 영향표(§8.1) 11행을 데이터로 고정: 톤·소구점·CTA·언어 / 길이 / 원고 잠금 / 목소리·속도 /
   자막 스타일 / 컷 / BGM / 글자 있는 장면 / 제목바·광고 / 해상도·인코더 / 제목·설명.
   "제목·설명·해시태그 → 없음(문구만) 즉시"도 포함.
8) tests: locked 보존, 22초 duration, 전환 겹침 길이, §8.1 11행 단계 집합, 2회 적용 시 0회,
   실행 중 변경 병합, 실패 시 이전 timeline 유지.

하지 말 것: locked 클립 덮어쓰기, 자동 전체 재생성, 캐시 무시, D9를 건너뛰기,
diff 없이 바로 apply, 실행 중 요청을 큐에 전부 쌓기.

검증: pytest -q sidecar/tests/test_assemble.py sidecar/tests/test_impact.py
(11행 표 + 22초 프리뷰 재생 확인)
```

---

### P1-5b · ④ 자동 편집 화면 — 문장-장면 카드 + 18개 옵션 + `[고급]`

- **목표(역할)**: 문장마다 다른 장면이 붙은 카드를 보여주고, 기본 18개만 노출하며, 나머지 76개는 `[고급]`에 접는다.
- **참조**: 설계안 **§5.0 ③·④ 공통 `소재 준비 중` 배너**, §5.2 화면, §5.2.1 카드 매칭·재매칭/재렌더, §5.2.2 기본 노출 18개, §5.2.6 편집기·렌더, §8.3 고급 76·프리셋
- **수정/생성**: `apps/web/src/features/edit/{EditPage.tsx,SceneCards.tsx,SceneCard.tsx,OptionsPanel.tsx,AdvancedPanel.tsx,PresetBar.tsx}`, `packages/timeline/src/{draft-params.ts,presets.ts}`, `sidecar/tests/test_params_count.py`
- **완료 기준**: 18개 라벨·필드·기본값이 §5.2.2와 같고, `[고급]` 8그룹에 76개가 접혀 있으며, `[다음 영상에도 이 설정으로]`가 편 프리셋으로 저장된다.

```text
[P1-5b] ④ 자동 편집 화면
설계안 §5.2, §5.2.1, §5.2.2, §5.2.6, §8.3 을 근거로 한다.

1) 카드 영역: `문장 3 · 통을 잠가 손잡이를 가볍게 돌려주면 끝납니다.` + `[클립1 4.1s ✕] [클립2 6.2s ✕]
   [＋ 장면 추가]`. 카드 클릭 → 오른쪽 미리보기가 그 문장 구간으로 점프(0.5초 프리롤).
   [＋ 장면 추가]는 그 문장에 어울리는 후보 3~5개(OCR 글자·움직임·주제 유사도), `✕`는 정책대로 채움.
   같은 클립 재사용 시 `2번 사용함` 배지(§13.5 가드).
2) 재매칭·재렌더(§5.2.1): `[🔁 장면·대본 자동 맞추기]`은 **사용자가 누를 때만** 다시 돈다
   (자동 재실행 없음). `[🎬 최종 영상]`은 몇 번이든 다시 만들 수 있고, 이미 만든 MP4는 renders 에
   쌓여 최신이 ST5가 된다. 진행은 `장면·대본 자동 맞추기 88% · 29초`.
3) 옵션(§5.2.2 18개, 라벨·필드·기본값 그대로):
   대본 방식 scriptMode(AI) / 영상 언어 contentLanguage(ko) / 톤 tone(정보형) / 길이 lengthSec(30) /
   목소리 voiceId(Kore) / 속도 rate(1.15) / 컷 길이 cutLength(2.2) / 영상 맞춤 onShortClip(slow) /
   화면 구성 fit(cover) / 글꼴 fontFamily(Black Han Sans) / 자막 크기·높이·테두리 subFontSize(56)·
   subPositionY(0.46)·subOutline(0) / 색상 subColor(흰·노랑 5칩) / 자막 뒤 반투명 상자 subBoxEnabled(off)·
   subBoxOpacity(60%) / 원본 소리 keepOriginalAudio(0) / (광고) 표시 adLabel(on) / 배경음악 bgmId(없음)·
   bgmVolume(0.12) / 글자 있는 장면 stageTextMode(글자 없는 장면 먼저) / 썸네일을 첫 장면에
   thumbInFirstScene(on).
   각 항목 옆에 변경 영향: `자막 크기 → 미리보기·자막만 · 약 2초`, `목소리 → TTS+자막+컷 12개 · 약 9초`.
4) [고급](§8.3): 76개를 8그룹(대본·자막·컷·비주얼·오디오·클린업·출력·SEO)으로 접고, 그룹 헤더에
   `기본값에서 N개 바뀜`만 표시. 필드명·기본값은 §8.3 그룹 목록을 그대로.
   **DraftParams 총 94개(18+76)** 를 스키마 테스트로 고정한다.
5) 프리셋(§8.3): `[다음 영상에도 이 설정으로]` → 이름 붙인 편 프리셋 + settings.lastPresetId.
   내장 7종: 기본 정보형·짧은 훅형·리뷰형·위급형·무음 자막형·수동 편집용·**내레이션형(기본)**.
   "나머지 전자동"(§4.4)도 이 프리셋을 쓴다.
6) [편집기로 열기] → 경량 편집기(Phase 1 범위, §11.1). 편집한 클립은 locked=true,
   draft.manualLocks 갱신 → 재생성 시 보존(§8.2).
7) [렌더] → ST5. 렌더는 큐에 들어가고 동시성 1, 버튼 옆에 `렌더 대기 3번째`.
   완료 시 하단 `완성 · 21.9초 · 18.4MB [재생] [폴더] [다음: 썸네일·제목 →]`(OS 토스트는 §9.6).
8) **소재 준비 중 상태(§5.0)** — ②에서 담은 소재의 다운로드·전처리가 끝나기 전에 들어온 경우
   - 상단 고정 배너: `소재 12/60 준비 중 · 남은 약 3분` + 진행 바 + `[②에서 보기]`.
     값은 `job` 이벤트(다운로드·전처리 그룹)에서 온다. 남은 시간은 최근 3건의 평균 속도로 추정하고,
     추정이 흔들리면 시간을 빼고 `12/60 준비 중`만 표시한다(틀린 숫자보다 없는 숫자가 낫다).
   - **준비된 클립부터** 카드에 붙인다. 0개면 배너 대신 `아직 쓸 수 있는 소재가 없어요` +
     `[②에서 소재 담기]` `[내 동영상으로 시작]` `[대본만 계속]`.
   - `[🎬 최종 영상]`은 쓸 수 있는 클립 **0개면 비활성** + 사유 툴팁(`쓸 수 있는 클립이 없어요`).
     1개 이상이면 누를 수 있고 `지금 12개로 먼저 만들고, 나머지가 오면 다시 만들 수 있어요` 안내.
   - 완료되면 배너가 사라지고 `소재 60/60 준비됨` 토스트 1회. 부분 실패는
     `소재 57/60 준비됨 · 3개는 받지 못했어요 [보기]`(§4.8과 같은 태도, 전체 실패로 돌리지 않는다).
   - **배너는 잠금이 아니다** — ③로의 단계 이동을 막지 않는다(§2.4).
9) tests/test_params_count.py: 18개 노출 키 목록 일치, 총 94, 그룹 8개, 프리셋 7종 로드.
   추가: 소재 0개 → `[🎬 최종 영상]` 비활성·사유, 3개 → 활성 + 안내, 부분 실패 문구, 준비 완료 시 배너 제거.

하지 말 것: 94개를 전부 펼쳐 보여주기, 필드명 축약, 옵션 변경 즉시 자동 전체 재생성,
재매칭 자동 실행, 프리셋 없이 전자동 실행, **소재 0개인데 `[🎬 최종 영상]`을 누를 수 있게 두기·배너를 단계 잠금으로 쓰기**.

검증: npm run test -w @shop-shorts/timeline (94/18/8/7 출력) + 화면 스크린샷(카드·옵션·고급 접힘)
```

---

### P1-5c · 장면별 블러 편집 모달

- **목표(역할)**: 장면마다 따로 글자 영역을 그리고, 자동 후보(점선)→확정(실선), 안전영역, 지금 찾기를 제공한다.
- **참조**: 설계안 §5.2.4 장면별 블러 편집, §5.2.3 stageTextMode, §7.2 비전 판별, §11.3 좌표계
- **수정/생성**: `apps/web/src/features/edit/{BlurModal.tsx,RegionCanvas.tsx,SafeAreaOverlay.tsx,SceneTimeSlider.tsx}`, `sidecar/app/api/media.py`(regions), `sidecar/tests/test_regions.py`
- **완료 기준**: 장면 3에서 영역 추가·이동·크기·삭제가 저장되고, 점선 후보가 실선으로 확정되며, 지금 찾기가 90초 안에 응답하고, 미리보기(540)와 렌더(1080)가 같은 곳을 가린다.

```text
[P1-5c] 장면별 블러 편집 모달
설계안 §5.2.4, §5.2.3, §7.2, §11.3 을 근거로 한다.

1) 모달 제목 `🎬 블러 편집 · 장면 3`. 안내문: 번 곳을 골라 영역 추가 · 영역을 골라 이동 ·
   오른쪽 아래 모서리로 크기 조절 · ×/Delete 로 삭제 · 점선은 자동으로 찾은 원본 자막 위치 ·
   배경 어두운 부분은 완성 영상에서 잘리는 곳.
   ☑ 자동으로 찾은 원본 글자도 흐리게.
2) 영역: 정규화 Rect(cleanup.regions[], sceneId 포함). 이동·리사이즈·삭제, [＋ 영역 추가],
   [🧽 직접 그린 영역 모두 지우기], [🔍 원본 자막 위치 지금 찾기], [▶ 미리보기], [💾 저장].
   장면 안 시점 슬라이더(`장면 안내 시점 5.3s`) → 그 프레임에서 그린다.
3) 자동 후보: OCR 후보(점선) + 비전 판별 결과. `자동으로 찾은 원본 글자도 흐리게`로 일괄 적용.
   아직 찾지 않았으면 `아직 이 장면의 원본 자막 위치를 찾지 않았어요 (최종 영상을 만들 때 자동으로 찾아요)`.
4) 지금 찾기: 그 장면만 호출. **지연 실행이 기본**(최종 렌더 때 필요한 장면만 모아 1회),
   급할 때만 수동. 대기 표시 `gemini-flash-latest 응답 기다리는 중 (보통 제한 90초)`.
   90초 초과·키 소진 → `찾지 못함 · 직접 그려 주세요` + 빈 영역 세트.
5) 안전영역: 9:16 크롭 경계를 어두운 오버레이로 보여준다. 그 밖의 영역은 완성 영상에서 잘린다.
6) 저장: 장면 단위 저장. 다음에 그 장면을 열면 그대로. 영역은 프록시·원본·미리보기에서 같은 정규화
   좌표를 쓴다(변환 함수 하나).
7) mode: boxblur(기본) / delogo(로고·워터마크) / cover(검은 박스+자막). stageTextMode 4모드
   (흐리게+대본 / 가리기 / 그대로 / 유료 인페인팅)와 연결되되, **유료 인페인팅은 호출하지 않는다**(stub).
8) tests: 정규화→픽셀 왕복, 경계 클램프, 540/1080 좌표 동일, 장면별 저장 분리, 후보 없는 장면.

하지 말 것: 전역 영역 1개로 모든 장면 처리, 사용자 확정 없이 렌더 적용, 픽셀 좌표 저장,
90초 넘겨 무한 대기, 유료 인페인팅 실호출.

검증: pytest -q sidecar/tests/test_regions.py + 장면 3개 편집 스크린샷 + 렌더 프레임 3장 대조
```

---

### P1-5d · 미리보기 (오른쪽 고정, 540×960)

- **목표(역할)**: 미리보기와 렌더가 같은 그림이 되도록 Canvas2D 합성·같은 폰트·같은 줄바꿈을 만든다.
- **참조**: 설계안 §5.2.5 미리보기, §11.2 자막·오버레이, §1 셸 우측 미리보기, §10.2 미리보기 스택
- **수정/생성**: `apps/web/src/features/preview/{PreviewPage.tsx,CanvasCompositor.ts,FilmstripScrubber.tsx,FrameCompare.tsx}`(FrameCompare는 Phase 2 자리), `apps/web/src/features/preview/fonts.ts`
- **완료 기준**: 카드 클릭 → 그 구간 재생, 타임라인 스크럽 0.3초 이내 반응, 자막이 렌더와 같은 위치·줄바꿈으로 보이고, 미리보기에서 자막을 드래그하면 0~1 좌표가 저장된다.

```text
[P1-5d] 미리보기
설계안 §5.2.5, §11.2, §1 을 근거로 한다.

1) 소스: 540×960 프록시, Canvas2D 합성, 30fps 목표. 원본 해상도 사용 금지.
2) 동기화: 카드 클릭 → 그 구간 재생(0.5초 프리롤). 필름스트립 스크럽은 0.3초 이내 반응.
3) 자막: **같은 폰트 파일·같은 줄바꿈 배열**로 그린다(브라우저 자동 줄바꿈 끔). 폰트는
   sidecar/vendor/fonts 를 로드해 렌더와 동일하게. 미리보기와 렌더의 폰트 힌팅·블러 반경 차이는
   인정하고 [프레임 비교](Phase 2)로 잡는다.
   - **자막 드래그**(D29): 미리보기에서 자막 블록을 끌면 subPositionX/Y(0~1)가 저장되고
     안전영역(상단 8%·하단 14%)에 스냅한다. "모든 줄에 적용 / 이 줄만" 확인, [여기서 줄바꿈].
4) 표시 요소: 자막·제목 2줄·(광고)·썸네일 첫 장면(thumbInFirstScene)·BGM 파형(선택).
5) 재생 중 컷 이동·옵션 변경에도 끊기지 않게(프록시 프리로드 2~3클립).
6) 미리보기는 모든 단계 오른쪽 같은 자리(§1). ③에서는 대본·자막, ④에서는 카드 구간,
   ⑤에서는 썸네일 프레임, ⑥에서는 최종 파일 정보를 보여준다.
7) 성능: 30초 타임라인 스크럽 0.3초 이내, 메모리 사용(프록시 10개) 기록.

하지 말 것: 원본으로 프리뷰, 브라우저 기본 줄바꿈 의존, 미리보기 파일을 최종본으로 사용,
시스템 폰트 가정.

검증: 3프레임 캔버스 vs 렌더 비교 스크린샷 + 스크럽 반응 시간 기록
```

---

### P1-5e · 렌더 큐 + MP4 내보내기 (`final_{hash}.mp4`, 정본 출구 ①)

- **목표(역할)**: `timeline.json`만으로 최종 MP4를 만들고, ST5를 세우며, ⑤가 가리킬 `final_{hash}.mp4`를 남긴다.
- **참조**: 설계안 §11.3 렌더, §6.1.1 `final_{hash}.mp4 · 14.4초` 표시, §6.3 세 출구, §2.2 ST5, §10.5 `renders`
- **수정/생성**: `sidecar/app/{compose/render.py,export/mp4.py}`, `sidecar/app/api/export.py`, `apps/web/src/features/edit/RenderPanel.tsx`, `sidecar/tests/render_smoke.py`
- **완료 기준**: `timeline.json`만으로 최종 MP4가 나오고, 길이 오차 ≤40ms, 3케이스 SSIM ≥0.98, 실패 시 5층 진단이 남으며, `renders.kind='final'`과 `timeline_hash`가 일치한다.

```text
[P1-5e] MP4 내보내기 + 렌더 큐
설계안 §11.3, §6.1.1, §6.3, §2.2, §10.5 를 근거로 한다.

1) POST /api/export/{id} {kind:"mp4", quality:{mode,value}, encoder:"auto"} → job render.export
   - 입력은 timeline.json 하나. DB·화면 상태를 읽지 않는다.
   - build_plan → filters.txt → 단일 패스(§11.3). 클립 10개 초과여도 script 파일이라 안전.
   - 렌더는 **큐**에 들어가고 동시성 1. 대기 순번을 버튼 옆에 표시(`렌더 대기 3번째`).
2) 파일명:
   - 내부 정본 렌더: data/projects/{id}/renders/final_{hash8}.mp4 (hash8 = timeline_hash 앞 8자)
   - ⑤·⑥ 화면에는 `final_a1b2c3d4.mp4 · 14.4초`처럼 **파일명·길이**를 항상 보여준다(§6.1.1)
   - 폴더에 저장/최종 배포용 사본: exports/편033_무선청소기.mp4 (편 번호 + 상품명 슬러그)
   - 옆에 {파일명}.meta.json (timeline hash, encoder, crf, duration, bytes, wall_ms, attribution, disclosure)
3) 진행률 SSE(프레임 기준), 취소, powerSaveBlocker 연동.
4) 진단 5층: 입력 존재·ffprobe → 필터 dry-run → 인코더 probe → 출력 검증(±100ms 경고) →
   logs/render-{jobId}.txt 보고서. **렌더 plan(입력·필터 문자열·출력·예상 프레임)을 renders 에 기록**해
   실패를 재현할 수 있게 한다(§11.3). 실패 시 이전 렌더 보존, 재시도 버튼.
5) 상태(§2.2 ST5): renders.kind='final' + 파일 존재 + timeline_hash == 현재 timeline hash 일 때만 완성.
   타임라인을 고치면 hash 가 바뀌어 ST5가 다시 미완료가 된다("완성"→"자동 편집") — 버그가 아니라 정확성.
   stage 이벤트 발행.
6) 골든 스모크(CI, GPU 없이 libx264 고정): 3케이스(영상만 / 이미지+켄번즈 / 자막+제목 2줄+블러 1영역)
   → duration ±40ms, 대표 3프레임 SSIM ≥0.98.
7) tests: plan 생성·따옴표/한글 경로 이스케이프, 취소, 이전 렌더 보존, hash 불일치 시 ST5 아님,
   meta.json 필드.

하지 말 것: 브라우저 렌더 사용, 프리뷰 파일을 최종본으로 복사, 클립별 개별 인코딩 후 이어붙이기,
ST5를 수동으로 올리기, 파일명에 한글 상품명만 쓰기(경로 길이·특수문자 — 사본에만 슬러그).

검증: pytest -q sidecar/tests/render_smoke.py + 실렌더 1편(초·용량·파일명 기록) + ST5 이벤트
```

---

### P1-5f · 경량 편집기 (EditorHost, Phase 1 범위)

- **목표(역할)**: `timeline.json`에 직접 붙는 경량 편집기를 만들어 `[편집기로 열기]`를 완성한다. 멀티트랙·키프레임은 Phase 2다.
- **참조**: 설계안 §11.1 셸 A·EditorHost·Phase 1 범위, §11.2 자막, §10.4 불변식·원자 저장, §8.2 locked, §5.2.6
- **수정/생성**: `packages/editor/src/{host.ts,Editor.tsx,Timeline.tsx,Preview.tsx,Inspector.tsx}`, `apps/web/src/features/edit/StudioPage.tsx`, `sidecar/tests/test_atomic_save.py`
- **완료 기준**: 자르기·분할·순서·자막·제목바·BGM 볼륨이 되고, undo 50, 300ms 디바운스 원자 저장, 편집한 클립이 재생성에서 보존된다.

```text
[P1-5f] 경량 편집기
설계안 §11.1, §11.2, §10.4, §8.2 를 근거로 한다.

1) packages/editor/src/host.ts: §11.1 EditorHost 인터페이스 그대로
   mount(el,{timeline,proxies}), onChange(cb), play, pause, seek, dispose.
   셸이 바뀌어도 이 6개만 구현하면 교체 가능하다(Phase 2 G2).
2) Editor: 단일 비디오 트랙 + 자막/텍스트 + 오디오(BGM·음성) 표시. Phase 1 범위만:
   - 클립 자르기(양끝 핸들), 분할(S·Ctrl+B), 순서 이동, 삭제·숨김
   - 자막 텍스트·위치·스타일, 제목바·배지 교체, BGM 교체·볼륨
   - 값 조정 방식의 블러/델로고 영역(드래그는 Phase 2)
   - undo/redo 50, 단축키, 모든 드래그에 스냅
3) 데이터: Zustand 불변 갱신 → 300ms 디바운스 → PUT /api/projects/{id}/timeline
   (If-Match: updatedAt). 사이드카는 tmp→fsync→rename + .bak 1개(§10.4), 충돌 시 409 + 최신본 안내.
4) 편집한 클립은 locked=true, draft.manualLocks 갱신 → 재생성 시 보존(§8.2).
5) 프리뷰: 540x960 프록시, Canvas2D 합성(§5.2.5). 재생 중 컷 이동해도 끊기지 않게.
6) ④ [편집기로 열기]로 진입하고, 닫을 때 timeline hash 변경 → ST5 역행을 stage 이벤트로 알린다.
7) tests: 20회 편집 undo/redo, 저장 중 강제 종료 → .bak 복구, If-Match 409, locked 보존,
   시간이 초(float)로 저장되는지(µs·tick 누출 0).

하지 말 것: 멀티트랙·키프레임·40종 전환(Phase 2), 원본 해상도 프리뷰, 저장 없이 화면 상태만 유지,
정본을 우회하는 자체 프로젝트 파일.

검증: 수동 편집 5종 + test_atomic_save.py + MP4와 3프레임 대조
```

---

### P1-6a · ⑤ 썸네일·제목 — 제목 10개·문구 세트·쿠팡 연결

- **목표(역할)**: 제목 10개를 각도 다르게 만들고, 하나를 고르면 설명·해시태그·썸네일 문구가 따라오게 한다. 같은 호출에서 **선택한 플랫폼별 맞춤 문구 5벌**을 함께 만들고, 쿠팡 키·상품명 매칭도 붙인다.
- **참조**: 설계안 §6.1 화면, **§6.1.1 제목 10개·필드 단위 `locked`·`[제목만 바꾸기]`**, §6.1.2 썸네일, §6.1.3 SEO 문구 세트, **§6.1.4 플랫폼별 맞춤 문구·JSON 스키마·피드 잘림선 미리보기**, §6.4 쿠팡 연결·상품명 매칭, §7.2 호출 1회 원칙, §13.1 대가성
- **수정/생성**: `packages/timeline/src/seo.ts`(공통+`platforms{}` zod), `sidecar/app/compose/seo.py`(신설 — ADR 기록), `sidecar/app/api/{draft.py,settings.py}`, `apps/web/src/features/meta/{MetaPage.tsx,TitleList.tsx,ThumbnailPanel.tsx,SeoPanel.tsx,PlatformCopy.tsx,FeedPreview.tsx,CoupangPanel.tsx}`, `sidecar/app/upload/limits.py`(플랫폼 한도 표 공유)
- **완료 기준**: 제목 10개(각도 10종)·설명·해시태그·썸네일 문구가 **한 호출**로 나오고, **같은 응답의 `platforms{}`가 탭 5개(유튜브·틱톡·인스타·스레드·페북)를 채우며**, 선택 시 나머지가 채워지고, 금지어·중복·대가성 누락이 필드 단위로 표시되며, 플랫폼 탭 전환에 **AI 호출이 0회**이고, `[선택 플랫폼 문구 AI로 다시 채우기]`가 그 1곳만 다시 만들고, 쿠팡 상품명 매칭에 "확인 필요" 배지가 붙는다. **제목을 바꿔도 직접 고친 2칸이 유지되고(확인 1회 + 1단계 되돌리기), 탭마다 피드 미리보기와 잘림선(유튜브 38자·인스타 2줄)이 보인다.**

```text
[P1-6a] ⑤ 썸네일·제목
설계안 §6.1~§6.1.3, §6.4, §13.1 을 근거로 한다.

1) 상단: `업로드할 영상: 🎬 final_a1b2c3d4.mp4 · 14.4초` — 어느 렌더가 올라가는지 항상 명확하게.
2) [✨ 제목·설명 추천받기]: ①제품·분석 카드 ②대본 ③최근 20편 제목(중복 회피) ④**선택한 플랫폼 목록**으로
   LLM **1회** 구조화 호출 → **제목 10개 + 공통 문구 + 플랫폼별 문구 세트(§6.1.4)**.
   10개는 각도가 다르게: 문제제기·결과 약속·숫자·반전·공감·가격·비교·계절/상황·호기심·리뷰체.
   1개 클릭 → 설명 3~5문장·해시태그 10~15·썸네일 문구 2줄을 **같은 호출 결과**에서 채운다.
   응답 스키마(설계안 §6.1.4 그대로, responseSchema 로 강제):
   {common:{titles:[{text,angle}×10], description, hashtags[], thumbLines[2], pinnedComment},
    platforms:{youtube:{title,description,tags[3~5],pinnedComment},
               tiktok:{hook,caption,tags[5~8]}, instagram:{hook,caption,hashtags[10~15]},
               threads:{text}, facebook:{text,tags[3~5]}},
    meta:{contentLanguage,generatedAt,model}}
   - **platforms 키는 ⑥의 업로드 대상 중 고른 것만** 요청한다(기본 youtube·tiktok·instagram). 응답에
     없는 플랫폼은 탭에 `공통 문구 그대로` 로 표시하고, 그 탭을 열어도 AI 를 부르지 않는다.
   - 검증은 zod/Pydantic 으로. **실패한 플랫폼 키만** `AI 문구를 받지 못했어요 · 공통 문구로 시작`,
     나머지 플랫폼과 제목 10개는 살린다(전체 실패로 돌리지 않는다).
3) 검사: 금지어(최저가·완벽·1위·효능 단정) → 빨간 배지 + 대체 문구. 최근 20편과 자카드 0.7 이상 →
   `최근 제목과 비슷해요`. 제목 40자 이내(플랫폼별 별도 필드는 §6.2.4).
4) 썸네일(§6.1.2): 프레임 스크럽(기본 1번 클립=대표 영상 첫 프레임, 글자 박힌 프레임이면
   [먼저 글자 지우기] 안내), 문구 2줄(줄당 12자 권장)·강조색, 서체·크기 60~120·색 4칩·테두리 0~6,
   (광고) 우상단 기본 표시. AI 썸네일은 선택(기본 꺼짐, 상품 변형 방지 위해 원본 컷 합성 모드 권장).
   굽기: thumbnail.png(1080×1920) + 유튜브용 1280×720 옵션. **문구·좌표는 timeline.json에 남겨
   언제든 다시 굽는다**. thumbInFirstScene ON이면 0~0.5초 정지 프레임.
5) SEO 문구 세트(§6.1.3): 제목·설명(3~5문장+대가성+구매 링크 자리)·해시태그 10~15(3묶음)·
   태그(검색어) 10~15·고정 댓글(`상품 링크는 프로필 링크 → #12` + 대가성)·**플랫폼 문구 5벌**.
   검사 후 [텍스트 전체 다운로드](seo.md: 공통 + 플랫폼별 5벌) / 필드별·탭별 [복사].
   **링크를 직접 넣지 않는다**(§13.2).
6) 플랫폼별 맞춤 문구 UI(§6.1.4): 화면 하단 `▸ 플랫폼별 맞춤 문구` 패널에
   탭 `[유튜브][틱톡][인스타][스레드][페북]` + 상태 `✨ AI 맞춤 생성됨 · 11:42` / `✎ 직접 고침` /
   `공통 문구 그대로` + 버튼 `[선택 플랫폼 문구 AI로 다시 채우기]`.
   - 탭 내용: 유튜브 = 제목(100자)+태그 3~5+설명+고정 댓글 / 틱톡 = 훅+캡션+태그 5~8 /
     인스타 = 첫 줄(2줄 이내)+본문+해시태그 10~15 / 스레드 = 본문(`#12` 유도) /
     페북 = 소개문+태그 3~5. 글자 카운터는 platform_limits.json 값으로.
   - **탭 전환에 AI 호출 0회** — `seo.json.platforms` 를 읽기만 한다.
   - `[다시 채우기]` = 그 플랫폼 1곳만 작은 호출 1회(공통 제목·대본·그 플랫폼 규칙만 입력).
     먼저 `바꿀 칸 3개 · 유지 2개(직접 고침)` 확인 → `[모두 바꾸기]` 를 골라야 덮어쓴다.
     **1단계 되돌리기**를 둔다. 다른 탭은 건드리지 않는다.
   - **필드 단위 `locked`(§6.1.1)**: 설명·해시태그·썸네일 문구·플랫폼 문구의 **고친 칸은 각각 `locked`** + `✎ 직접 고침` 배지.
     이미 고른 제목이 있고 잠긴 칸이 있으면, 다른 제목을 누를 때 확인 1회:
     `제목을 바꾸면 설명·해시태그가 새 제목에 맞춰 바뀝니다 · 직접 고친 2칸은 유지합니다` + `[제목만 바꾸기]` `[취소]`.
     기본 동작은 **직접 고친 칸 유지**. 제목 변경으로 문구가 바뀌면 **1단계 되돌리기**를 둔다(§6.1.4와 같은 장치).
     제목을 바꿨다는 이유로 잠긴 칸을 다시 채우지 않는다 — 이게 없으면 매 편 반복되는 손실이 된다.
   - **피드 잘림선 미리보기(§6.1.4)**: 플랫폼 탭 아래에 `FeedPreview` 카드 1장 — 프로필명·영상 썸네일·
     제목/캡션 **2줄 접힘**·`… 더 보기`·해시태그 색. 잘리는 지점에 **점선 + `여기서 잘려요 (38자)`**.
     기준값은 `platform_limits.json`의 `title_cut`(유튜브 38)·`caption_lines`(인스타 2)·`hook_warn`(틱톡 40)을 쓴다.
     **440px에서도 한 장**에 들어가게 하고, 좁으면 탭 아래로 내려간다. 잘림선을 넘어도 자르지 않고 점선만 보여준다.
     저장·복사 시점에 한 번 더 경고(`저장할 때 플랫폼이 38자 뒤를 자릅니다`).
   - 직접 고친 칸은 `locked`(필드 단위). 대가성 문구는 모델 출력을 믿지 않고 **코드가 삽입**한다.
7) 쿠팡(§6.4): Access Key·Secret Key 입력, DPAPI 로컬 저장(서버 전송 없음), 마지막 4자 표시,
   [저장하고 테스트]·[키 삭제], 연결 테스트는 파트너스 API 1회.
   딥링크: 상품 URL → deeplink API → link.coupang.com/a/… (앞뒤 공백 제거).
   **링크가 비어 있으면 상품명으로 자동 생성**: ①상품명 검색 ②1위 상품 딥링크 ③카드에
   **"자동 매칭 · 확인 필요" 배지** → 사용자가 한 번 확인해야 확정(짧은 이름은 실패, 상세 상품명이 1번째).
   대가성 4곳(제목 앞 (광고)·설명 첫 줄 전문·고정 댓글·영상 자막 (광고)).
   상품 번호 #12 는 편 번호와 별개, 저장하면 제목·설명·고정 댓글·CTA 자막·**플랫폼 문구 5벌**의 자리를 채운다.
8) ST6(seo.json + thumbnail.png) 이벤트. ⑥ 체크리스트에 넘길 값(대가성·번호·금지어)과
   **플랫폼 문구 생성 상태**를 요약한다.
9) tests: 금지어 6개 검출·치환, 고지 누락, 해시태그 개수 경계, 40자 초과 거부, 제목 10개 각도 중복 0,
   상품명 매칭 배지, 번호 삽입, **플랫폼 스키마 검증(5키)·한도 절단·탭 전환 호출 0회·
   다시 채우기가 그 플랫폼만 바꿈·locked 칸 유지·1단계 되돌리기**.

하지 말 것: 제목 1개만 추천, 금지어를 경고 없이 통과, 구매 링크를 설명·댓글에 직접 넣기,
썸네일 문구를 이미지에만 두고 원본 미저장, 자동 매칭을 확인 없이 확정,
**플랫폼 탭마다 AI 를 부르기, 쓰지 않을 플랫폼까지 생성해 토큰 쓰기, 다시 채우기로 직접 고친 칸 덮어쓰기**.

검증: pytest + 화면 1회 생성(제목 10·설명·해시태그·문구 2줄·CTA 4·**플랫폼 탭 5벌**), 쿠팡 mock/실키 1회,
**탭 5회 전환 시 호출 로그 1건 그대로**
```

---

### P1-6b · 「편 작업」 홈 — 카드 그리드 + ST1~ST7

- **목표(역할)**: 편 30개를 한 화면에서 굴리는 작업대를 만든다. 상태는 산출물에서 계산한다.
- **참조**: 설계안 §2 편 작업 홈, §2.1 카드 그리드, **§2.1.1 첫 실행 빈 홈·3분 샘플 편**, §2.2 ST1~ST7, §2.3 색·표시, §2.4 상태 계산, §2.5 채번
- **수정/생성**: `apps/web/src/features/home/{HomePage.tsx,ProjectCard.tsx,ProgressBar7.tsx,FilterChips.tsx,BlockedBanner.tsx,EmptyHome.tsx}`, `apps/web/src/features/sample/{SampleTour.tsx,sampleAssets.ts}`, `sidecar/app/projects/{stage.py,projects.py}`, `sidecar/app/api/projects.py`, `sidecar/tests/test_stage.py`
- **완료 기준**: 카드 4열·7칸 바·필터·정렬·`⋯` 메뉴가 §2.1과 같고, ST1~ST7이 산출물로 계산되며, ST7만 `[끝으로 표시]`로 수동이다. **편이 0개일 때 `[예시로 1편 끝까지 (약 3분)]` 샘플 편이 돌고, 각 단계 상단에 `이 화면에서 할 일` 한 줄이 보이며, 샘플은 통계·중복 검사에서 빠진다.**

```text
[P1-6b] 편 작업 홈
설계안 §2, §2.1~§2.5 를 근거로 한다.

1) 상단: [편 작업] · 대량·예약 · 설정 / AI 연결됨·키 5개 / [+ 새 편].
   필터 `전체 33 · 진행 중 18 · 완성·끝 12 · 막힘 3`, 검색, 정렬(최신 번호 기본·최근 수정·
   막힌 편 먼저·단계 빠른 순).
2) 카드 4열(≈240×96, 좁아지면 3→2열): 3자리 번호(033, 1,000편 이상 4자리), 제품 썸네일 32×32,
   7칸 바(초록=지나온 칸·주황=현재·주황 점선=큐 대기·빨강 점+막힘·회색=아직), 현재 상태 라벨
   (`대본·음성`, 막힘이면 `자동 편집 · 막힘`), `⋯`(이름 변경·복제·보관·휴지통 30일).
   호버: 제품명·소재 n개·`렌더 62% · 12/18`·`3시간 전`·차단 사유.
3) 상태 7개(§2.2) 이름·완료 판정·점프를 그대로:
   ST1 원본 모으기(selection.json + media done ≥1) → ②
   ST2 전처리(프록시·필름스트립 done + region.confirmed_at) → ② 하단 진행 패널
   ST3 대본·음성(script.json + voice/* done) → ③
   ST4 자동 편집(timeline.json) → ④
   ST5 완성(renders kind=final + 파일 + hash 일치) → ④ 렌더 패널
   ST6 썸네일·제목·문구(seo.json + thumbnail.png) → ⑤
   ST7 끝(사용자 [끝으로 표시] 1회) → ⑥
4) compute_state(§2.4): blocked_job → selection_done → preprocess_done → script_voice_done →
   timeline_exists → final_render_matches → seo_done → finished_confirmed → DONE.
   계산 시점: ①job 종료 ②앱 기동 시 전체 ③카드 클릭 시 그 편. projects.stage 는 그리드 속도용
   캐시이고 상세는 다시 계산한다. 수동 올리기 없음(예외 ST7).
5) ST7 전 체크리스트: MP4 저장됨 · 문구 복사됨 · 대가성 고지 포함 · 썸네일 있음. `[끝으로 표시]`.
6) 채번(§2.5): settings.project_no_seq 를 단일 트랜잭션에서 +1, MAX+1 검증, 재사용 금지.
   화면·로그·파일명(`편033_무선청소기.mp4`)·SEO 제목까지 같은 번호.
7) 막힌 편이 있으면 첫 진입에 상단 배너 `막힌 편 3 · [보기]`.
   카드 클릭 → 그 편의 현재 단계. 미완료 job이 있으면 상단 `[이어서]`.
8) 상단 편 드롭다운: 최근 10개 + [홈]. 다른 편을 열면 가장 뒤처진 미완료 단계로.
9) **첫 실행 빈 홈 + 3분 샘플 편(§2.1.1)**
   - 편이 0개면 그리드 대신 **샘플 카드 1장**: `[예시로 1편 끝까지 (약 3분)]` + 한 줄 설명,
     옆에 `[샘플 건너뛰고 새 편]`. 그리드·필터·검색은 빈 상태로 보여준다(기능이 없다고 오해하지 않게).
   - 샘플은 `fixture`로 돌린다: ② 샘플 소재 6개 · ③ 샘플 대본 5문장·샘플 음성 · ④ 샘플 클립 배치 ·
     ⑤ 샘플 제목 10개 중 1개·썸네일 1장. **AI·TTS·다운로드 호출을 하지 않는다**(첫 경험이 키 한도에 막히지 않게).
   - 단계마다 상단 한 줄 `이 화면에서 할 일: 대본 3문장을 고르고 [음성 만들기]`(`SampleTour`).
   - ⑥은 실제 업로드 없이 `여기서 올리면 됩니다` + `[이 편을 내 것처럼 연습해 보기]`.
   - `projects.is_sample=1`: 통계·중복 검사(§13.5)·성과(§9.5)에서 제외. 끝나면 그리드에 썸네일을 남기지 않는다.
   - `⚙️ 설정 → 정보`에 `[샘플 편 다시 보기]`(기본 숨김).
10) tests/test_stage.py: 7상태 각 1, 막힘 우선, hash 변경 → ST5 역행, ST7 수동, 번호 재사용 금지,
   30편 그리드 렌더 시간. 추가: 편 0개 → 샘플 카드, 샘플 편이 통계·중복 검사에서 빠짐,
   샘플 진행 중 외부 호출 0회(fixture 경로만).

하지 말 것: 색만으로 상태 표시, ST7 자동 확정, 상태 수동 올리기, 편 번호 재사용,
카드에서 7칸 바를 빼고 텍스트만 쓰기, **샘플 편을 실제 프로젝트처럼 통계·중복 검사에 포함시키기·샘플에 실제 AI 호출 하기**.

검증: pytest -q sidecar/tests/test_stage.py + 30편 목 데이터 스크린샷(4열·7칸·필터)
```

---

### P1-6c · ⑥ 내보내기·업로드 화면 완성(문구·출구·체크리스트)

- **목표(역할)**: P1-2a의 ⑥ 골격 위에 로그인 상태·업로드 대상·플랫폼별 문구·예약·세 출구·체크리스트를 채운다. 업로드 실행은 Phase 3까지 비활성으로 둔다.
- **참조**: 설계안 §6.2 화면·§6.2.1~§6.2.5(**§6.2.3 입력 몰아서/노출 벌려서**), §6.3 세 출구, §6.6 체크리스트, §14.3(⑥ 골격 W2·실행은 Phase 3)
- **수정/생성**: `apps/web/src/features/publish/{PublishPage.tsx,LoginStatus.tsx,UploadTargets.tsx,PlatformCopy.tsx,ScheduleRow.tsx,Checklist.tsx,ExportExits.tsx}`, `sidecar/app/api/export.py`(draft/tproject 자리)
- **완료 기준**: 6요소가 §6.2 화면과 같고, MP4 출구가 동작하며, CapCut/OpenCut은 "Phase 2/3에서 열립니다"로 비활성이고, 체크리스트가 상시 보인다. **`간격` 옆에 `입력은 한 번에, 공개는 10분 간격`이 보이고, 진행 카드(`지금 유튜브 · 다음 10:20 틱톡 · 남은 3곳` + `[일시정지]`)가 큐 상태를 보여준다.**

```text
[P1-6c] ⑥ 화면 완성 + 세 출구
설계안 §6.2~§6.3, §6.6, §14.3 을 근거로 한다.

1) 로그인 상태(§6.2.1): 페이스북 릴스·인스타 릴스·스레드·틱톡·유튜브 쇼츠·샤오홍슈 6칸,
   `✅ 로그인됨` / `✕ 로그인 필요`, [↻ 새로 고침] [🔑 로그인 브라우저 열기].
   `로그인 X/5`는 **선택한 업로드 대상 기준**으로 센다. 세션은 사이트별 파티션.
2) 업로드할 곳: [페이스북][인스타 릴스][스레드][틱톡][유튜브 쇼츠] 칩.
   ☑ `마지막 '게시' 버튼은 내가 직접 누르기 (확인 후 게시)` 기본 ON.
   ▸ 플랫폼별 문구(⑤에서 자동 작성, 고쳐도 됨) — 유튜브 제목 100자·설명 5000자 카운터.
     탭마다 `✨ AI 맞춤 생성됨 · 11:42` / `✎ 직접 고침` / `공통 문구 그대로` 상태 + 머리줄
     `[✨ 선택 플랫폼 맞춤 문구 AI 생성]` + 탭별 `[AI 문구 다시 채우기]`(§6.1.4).
     문구 데이터는 `seo.json.platforms` 에서 읽고, **탭 전환으로 AI 를 부르지 않는다**.
   ▸ 플랫폼별 항상 넣을 문구(첫 줄·마지막 줄).
   ▸ 예약 [없음▾] · **노출 간격** [10분▾] + 한 줄 `입력은 한 번에, 공개는 10분 간격`(§6.2.3).
     `간격`은 **노출 간격**이다 — 작업(입력)은 몰아서 끝낸다. 예약 미지원 플랫폼은 `알림만` 모드로 같은 표에 줄을 둔다.
     탭마다 `피드 미리보기`(§6.1.4)를 그대로 띄운다(유튜브 38자·인스타 2줄 접힘) — ⑤와 같은 컴포넌트를 쓴다.
   [⬆ 업로드 시작] [폴더에 저장].
   ▸ **진행 카드**(업로드 시작 후, Phase 3에서 실제 동작): `✅ 지금 유튜브 (비공개 · 예약 19:00) · ⏭ 다음 19:10 틱톡 · 남은 3곳`
     + 진행 바 + `[일시정지]`. `일시정지`는 **아직 시작하지 않은** 항목만 멈춘다. 창을 닫아도 남은 큐는 유지되고
     다시 열면 `[이어서]`. Phase 1에서는 이 카드를 **비활성 골격**으로 자리만 잡아 둔다.
3) **Phase 1 동작**: 업로드 시작 버튼은 비활성 + `Phase 3에서 열립니다` 툴팁. 로그인 칸은
   실제 세션 상태를 읽어 표시만 한다. 문구 탭·번호 삽입·글자수 제한은 지금 구현한다.
4) 세 출구(§6.3): MP4(기본·정본) 활성 — 파일명·길이·[폴더 열기] [재생] [다시 렌더].
   CapCut/젠잉 초안(Phase 3) 비활성, OpenCut 프로젝트(Phase 2/G1) 비활성 — 각각 사유 표시.
   "완성 MP4만 있는 경우" 경로: [완성 영상 올리기] → 파일 선택 → ⑥(편 없이 동작, Phase 3에서 활성).
5) 체크리스트(§6.6) 상시 표시(체크해야 버튼 활성되는 방식 아님):
   영상 속 상품 = 링크 상품인가 / 대가성 표시 4곳 / 금지 표현 / 자막 오타·상품명 / 링크 페이지 번호 /
   썸네일 9:16 크롭. 강제하면 습관적으로 다 체크하므로 안내로 둔다.
6) ST7 [끝으로 표시]는 이 화면에서. 완료 시 projects.finished_at.
7) 화면 골격은 P1-2a(W2)에 있고, 이 Step은 상태·문구·출구·체크리스트를 실제 모양으로 채운다.
   Phase 3에서 업로드 실행만 켜면 되게 한다.

하지 말 것: Phase 1에서 실제 업로드 실행, 자동 게시 토글 제공(첫 3편 금지 포함),
체크리스트를 강제 게이트로 만들기, CapCut/OpenCut 버튼을 눌리게 두기,
**`간격`을 작업 간격처럼 설명하기(간격은 노출 간격이다)·⑤의 플랫폼 문구와 다른 값을 ⑥에서 따로 만들기**.

검증: 화면 스크린샷(로그인 6칸·대상 5칩·문구 탭·예약·체크리스트) + MP4 출구 1회
```

---

### P1-6d · 유틸 2종(멀티 다운로더·자막 지우개) + 설정

- **목표(역할)**: 편과 무관하게 도는 도구 2종과 설정 7탭을 만든다. 대량·예약 제작은 Phase 2다(U10).
- **참조**: 설계안 §9.1 멀티 다운로더, §9.2 자막 지우개, §9.4 설정, §9.3 대량·예약은 Phase 2
- **수정/생성**: `apps/web/src/features/{downloads/DownloaderPage.tsx,eraser/EraserPage.tsx,settings/SettingsPage.tsx}`, `sidecar/app/api/{downloads.py,eraser.py,settings.py}`, `sidecar/app/vision/ocr_regions.py`(재사용)
- **완료 기준**: 링크 50개 다운로드가 원본 복원·중복·재개로 동작하고, 자막 지우개 6단계가 원본을 덮지 않으며, 설정 7탭과 진단 로그(마스킹)가 동작한다.

```text
[P1-6d] 유틸 2종 + 설정
설계안 §9.1, §9.2, §9.4 를 근거로 한다.

1) ⬇ 멀티 다운로더(§9.1)
   - 링크 한 줄 1개, 최대 50. 플랫폼 자동 판별(§3.1 표 재사용), 지원 안 하는 링크 빨간 표시.
   - 옵션: 저장 폴더, ☑ 원본 화질 복원, ☑ 중복 건너뛰기, ☑ 글자 있는 영상만 표시,
     ☐ 자동으로 자막 지우기.
   - 엔진은 P1-3e 다운로드 파이프라인 그대로(원본 복원·2단계 중복·재개·가드).
   - 출력: {저장폴더}/{platform}/{itemId}/video_01_1080x1920.mp4 + manifest.json.
   - [이 파일들로 새 편] → 장바구니에 로컬 소재로 담기(내 동영상 추가와 같은 경로).
   - 로그인 필요한 플랫폼은 세션이 없으면 실패 → [로그인] 안내.
2) ✨ 자막 지우개(§9.2) — 6단계
   ①영상 선택(mp4/mov/webm, 최대 10분, 또는 편에서 [이 클립 지우기]) ②자동 감지(RapidOCR 0.5초
   샘플링 → 시간 구간별 후보) ③확인·수정(박스 드래그·리사이즈, [구간 전체 적용]/[이 구간만])
   ④방식(흐리게/가리기/덮기/유료 인페인팅 — **유료는 비활성**) ⑤3초 미리보기 → [처리] →
   {원본}_{clean}.mp4 ⑥A/B 비교 플레이어(좌 원본·우 클린), [이 파일로 편 시작].
   - **원본을 덮어쓰지 않는다.** 처리 전후 용량·해상도·길이 표. cleanup.regions[] 같은 스키마 →
     ④ 블러 모달과 같은 코드.
   - 무료 결과의 흐릿한 박스를 정직하게 표시("유료 인페인팅은 흔적이 거의 없지만 초당 과금").
3) ⚙️ 설정 7탭(§9.4): AI(키 5·글 작업 우선순위·유료 예산·모델 새로고침) / 제작 기본값 /
   저장·캐시(작업 폴더·30GB·[캐시 정리]·DB 백업) / 업로드(사이트별 로그인·초기화·첫 줄/마지막 줄·
   예약 간격) / 쿠팡(파트너스 키·링크 페이지·대가성 문구) / 렌더(인코더·해상도·fps·음량) /
   정보(버전·업데이트 확인·진단 로그·라이선스 고지).
   - [업데이트 확인]은 이 PC 버전과 서버 최신 버전을 같이 보여준다(§9.4).
   - 진단 로그 내보내기: 쿠키·토큰·키 마스킹 zip.
4) 사이드바 유틸은 편 컨텍스트를 요구하지 않는다. 편이 없어도 동작.

하지 말 것: 유료 인페인팅 실호출, 원본 덮어쓰기, 진단 로그에 키·쿠키 포함, 대량·예약 제작을
Phase 1에 넣기(U10), 유틸 진입에 편 생성을 요구.

검증: 50링크 중 3건 다운로드·중복 1건, 자막 지우개 1편 A/B, 설정 7탭 스크린샷, 진단 zip 마스킹 확인
```

---

### P1-6e · 설치본 · E2E · "10분 1편" 검증

- **목표(역할)**: 설치본·E2E로 "10분 1편"을 실측하고 Phase 1을 닫는다.
- **참조**: 설계안 §10.2 윈도우 요구, §10.3 설치 크기·경로, §14.3 W6, §14.1 완료 기준
- **수정/생성**: `tools/{fetch-vendor.mjs,make-installer.mjs}`, `apps/desktop/electron-builder.yml`, `e2e/{happy-path.spec.ts,checklist.md}`, `docs/adr/0002-phase1-결과.md`
- **완료 기준**: Python·Node가 설치되지 않은 Windows에서 설치본이 실행되고, E2E가 ①~⑥→MP4까지 통과하며, 1편 소요 시간이 측정된다.

```text
[P1-6e] 설치본 + E2E
설계안 §10.2, §10.3, §14.3, §14.1 을 근거로 한다.

1) tools/fetch-vendor.mjs: ffmpeg 정적 빌드(해시 고정), node-win-x64, catbus npm pack,
   mediacrawl(폴백), 폰트, (선택) whisper 모델. sidecar/vendor/VERSIONS.md 에 버전·sha256.
2) PyInstaller onedir → dist/sidecar/sidecar.exe, electron-builder NSIS + portable x64,
   extraResources 매핑. 코드사이닝 없으면 SmartScreen 안내를 README 에.
   설치본 ≈ 500MB(앱 180 + ffmpeg 90 + node 80 + catbus 25 + Chromium 150), Whisper 선택 +3.6GB.
3) 첫 실행: 초기 설정 창(키 넣기 / 업로드 로그인 나중에 / 초안 폴더 나중에), data 폴더·DDL·백업,
   프로필 폴더 생성.
4) e2e/happy-path.spec.ts (Playwright, Electron):
   링크 입력 → 분석 → 수집(모의 어댑터 주입) → 3건 담기 → 다운로드 → 대본·음성 → 자동 편집
   (18옵션 1개 변경) → 최종 영상 → ⑤ 제목 선택·썸네일 → MP4 저장 → 파일 존재·길이 확인 →
   홈에서 카드가 ST6/ST7로 표시. 외부 네트워크 의존은 E2E_MOCK=1 fixture, 실수집은 수동 체크리스트.
5) docs/adr/0002-phase1-결과.md: 10분 1편 실측(단계별 초), 실패 지점, 설치본 크기,
   남은 §16.5 항목, Phase 2 진입 판단.
6) CI(windows-latest): 태그 시 설치본 아티팩트 + 렌더 스모크(libx264).

하지 말 것: 사용자 PC 에 Python/Node 설치 요구, vendor 바이너리 커밋, 실패한 E2E 를 skip 으로 통과,
업로드까지 E2E 에 넣기(Phase 3).

검증:
- npm run dist:win → release/*.exe
- 새 Windows VM(깨끗한 사용자 계정)에서 설치·실행 → 사이드카 기동
- npx playwright test e2e/happy-path.spec.ts (E2E_MOCK=1)
- 실수집 1회 수동: 링크 → MP4 저장 시간 기록(10분 이내)
```
---

## 4. Phase 2 — 스튜디오 (참고용 초안)

Phase 2는 **설계안 v3.0의 4~6주 로드맵**이다(§14.1). Phase 0·1처럼 5요소를 촘촘히 고정하지 않고 **방향·인터페이스·지켜야 할 제약**만 적는다. 실행할 때는 §부록 B의 ADR 형식으로 결정을 남기고, Phase 1의 계약(`timeline.json` 정본, EditorHost, exporter 순수 함수)을 깨지 않는지 먼저 확인한다.

**Phase 2 공통 제약**
- 정본은 계속 `timeline.json` 하나다(§10.4). 셸이 바뀌어도 **왕복 무손실 테스트**(timeline → 셸 → timeline)를 통과해야 한다(§11.1).
- exporter는 사이드카의 **순수 함수**다. 외부 도구는 우리 타임라인을 소비할 뿐 정본을 갖지 않는다(§10.1).
- Phase 1의 `SourceItem`·`DraftParams`(94개)·`SelectionManifest` 스키마를 깨지 않는다. 필드 추가는 optional로.
- 렌더 경로(FFmpeg 단일 패스)를 유지한다. 편집기 성능을 이유로 렌더 방식을 바꾸지 않는다(D12).
- 대량·예약 제작은 **MVP 이후**다(§16.3 U10). `내 성과`에 수익 수치는 넣지 않는다(U9).

### P2-0 · 편집기 셸 결정 스파이크 (G2, 1주)

- **목표(역할)**: 편집 셸(Indiecut 포크 vs 자체 확장)을 1주 안에 판정한다.
- **참조**: 설계안 §11.1 셸 전략·EditorHost·이중 모델 비용, §11.5 G2, §13.6 유지보수 리스크
- **수정/생성**: `packages/editor-host-indiecut/`, `docs/adr/0003-editor-shell.md`
- **완료 기준**: 6개 계약 메서드가 구현되고, 시험 5항목 결과·붙이는 데 걸린 시간·잃는 필드 목록이 ADR에 수치로 남는다.
- **판정**: Indiecut(MIT) 포크 vs 자체 경량 확장. 1주 안에 멀티트랙·키프레임·자막이 우리 데이터로 동작하고 왕복 무손실이면 포크, 아니면 자체 확장.
- **산출물**: `docs/adr/0003-editor-shell.md`(측정: 붙이는 데 걸린 일수, 잃는 필드 목록, 유지보수 판단)

```text
[P2-0] 편집기 셸 결정 스파이크 (G2)
설계안 §11.1, §11.5(G2), §13.6 을 근거로 한다. 1주(5영업일)를 넘기면 자동으로 "자체 확장"으로 결론내고 멈춘다.

1) Indiecut(MIT)을 별도 브랜치에서 클론해 packages/editor-host-indiecut/ 로 EditorHost 계약을 구현한다.
   - mount/onChange/play/pause/seek/dispose 6개만. 우리 timeline → Indiecut 모델 변환기 1개.
2) 시험 항목: ① 멀티트랙(V1/V2/A1/T1) ② 키프레임(확대·이동) ③ 자막 텍스트·스타일
   ④ 30초 타임라인 로드 ⑤ 왕복: timeline → 셸 → timeline 이 허용 손실 외 차이 0.
3) 측정: 붙이는 데 걸린 시간, 변환기 코드 줄 수, 잃는 필드(cleanup.regions, transition 등) 목록,
   유지보수 위험(의존성·업데이트 주기).
4) 판정: 5개 중 4개 이상 + 왕복 무손실 → 포크 채택. 미달 → 자체 확장으로 확정.
5) 결과를 docs/adr/0003-editor-shell.md 에 수치와 함께 기록하고, 채택안의 다음 3개 작업을 적는다.

하지 말 것: 1주를 넘겨 계속 붙잡기, 판정 없이 코드만 늘리기, Phase 1 편집기 삭제,
왕복 손실을 "나중에"로 미루기.
```

### P2-1 · 캡컷형 멀티트랙 편집기

- **목표(역할)**: 6트랙 멀티트랙 편집기를 정본 직결로 확장한다.
- **참조**: 설계안 §11.1 셸 전략(셸 A/B), §11.2 자막·오버레이, §11.3 렌더, §8.2 locked
- **인터페이스**: `EditorHost` 유지, `timeline.json`의 `keyframes`·`transform`·`filters`·`markers` 사용
- **완료 기준**: 6트랙(V1·V2·A1·A2·T1·S1), 키프레임 이징 3종, 전환 40종, 속도 0.25~4×, undo 100, 프리뷰 30fps

```text
[P2-1] 멀티트랙 편집기
설계안 §11.1, §11.2, §11.3, §8.2 를 근거로 한다. P2-0에서 채택한 셸 위에서 구현한다.

1) 트랙: V1(주), V2(오버레이 영상), A1(음성), A2(BGM), T1(자막), S1(스티커·도형).
   레이어 순서는 track.index 오름차순, 같은 트랙은 start 순. 캔버스·FFmpeg·exporter가 같은 그림.
2) 키프레임: 확대·이동·회전, 이징 linear/ease-in/ease-out. timeline.keyframes 에 초 단위로 저장.
3) 전환: 40여종을 xfade 이름 표로 매핑(파일 하나), duration 0.1~1.5초, 겹침 start 재계산은
   packages/timeline 의 relayoutWithTransitions 만 사용.
4) 속도 0.25~4×(atempo 분할), 프리즈 프레임, 마스크·블러·델로고 영역 드래그(렌더와 같은 좌표계).
5) 스티커·도형·LUT·블렌드, undo/redo 100, 단축키 표.
6) 프리뷰: 재생 중 편집해도 끊기지 않게(프록시 + Canvas2D, 30fps). 정지 프레임 대조 도구
   (같은 시각 캔버스 프레임 vs 렌더 프레임 + 차이맵)를 넣어 "미리보기와 결과가 다르다"를 잡는다.
7) 편집한 클립은 locked=true, draft.manualLocks 갱신 → 재생성 시 보존(§8.2).
8) 검증: 30초 6트랙 프로젝트에서 프리뷰 30fps, 왕복 무손실, MP4와 3프레임 대조.

하지 말 것: 자체 모델을 정본으로 만들기, 렌더를 브라우저로 전환, 전환 오프셋 계산 중복 구현,
locked 클립 덮어쓰기.
```

### P2-2 · 프리셋 7종 + 배치 5편 + 차별화 가드

- **목표(역할)**: 편 프리셋 7종과 배치 5편 생성, 5층 차별화 가드를 붙인다.
- **참조**: 설계안 §8.3 프리셋 7종, §8.2 잠금, §13.5 차별화 가드, §14.1 Phase 2 "5편 연속 생산"
- **수정/생성**: `packages/timeline/src/presets.ts`, `sidecar/app/compose/{batch.py,guard.py}`, `apps/web/src/features/batch/{BatchPage.tsx,FingerprintPreview.tsx}`, `sidecar/tests/test_guard.py`
- **완료 기준**: 프리셋 저장·복제·적용이 되고, 같은 소재·다른 파라미터로 5편을 순차 생성하며, 5편의 지문이 서로 다르다.

```text
[P2-2] 프리셋 + 배치 5편 + 가드
설계안 §8.3, §13.5, §14.1 을 근거로 한다.

1) 프리셋: 내장 7종(기본 정보형·짧은 훅형·리뷰형·위급형·무음 자막형·수동 편집용·내레이션형(기본)).
   DraftPreset {id, name, patch: DeepPartial<DraftParams>} — 18개 + 고급 변경분을 함께 저장.
   저장/불러오기/복제, 프로젝트 간 공유(파일), 적용 시 바뀌는 단계 미리보기.
2) 배치 5편: 한 프로젝트의 selection 을 고정한 채 파라미터 변주(톤·길이·훅·템플릿·자막 스타일)
   5세트를 큐에 넣고 순차 생성. 생성 전 5편의 "지문"(scriptDigest, clipSet, templateId, hookType) 미리보기.
3) 가드(§13.5): 원고(최근 5편 문장 유사도 0.8↑ → 다른 도입 강제) · 훅(같은 hookType 3연속 경고) ·
   클립(최근 3편 겹침 60%↑ → 신규 클립 부족 + [새 소재 검색]) · 템플릿(같은 templateId 3연속 제안) ·
   제목(최근 20편 자카드 0.7↑ 경고) · 이미 만든 영상(보드 기본 숨김).
   경고이지 차단이 아니다. 확인 1회로 진행.
4) 결과물: 편별 MP4 + renders.fingerprint + 다양성 요약(클립 재사용률·훅 분포·템플릿 분포).
   플랫폼 중복 판정 확률 같은 단정은 표시하지 않는다(⚠️).
5) 검증: 5편 생성 완료, 지문 5개 중복 0(또는 경고 표시), 렌더 시간 합계 기록.

하지 말 것: 5편을 동시에 렌더(렌더 동시성 1 유지), 가드를 자동 차단으로 바꾸기,
플랫폼 중복 판정 추정 표시, 프리셋에 94개 전체를 노출.
```

### P2-3 · OpenCut 프로젝트 exporter (G1 통과 시)

- **목표(역할)**: `timeline.json` → TProject exporter를 제품화한다.
- **참조**: 설계안 §11.5 주입 경로·비용·G1/G3, §6.3 출구 ②, §10.4 tick 변환 경계
- **인터페이스**: `sidecar/app/export/opencut.py`의 `export(timeline) -> {projectJson, media[]}` (순수 함수)
- **완료 기준**: timeline → TProject 변환이 tick(120,000/초) 정확, 텍스트 params 키 매핑, 손실 필드 목록이 문서와 일치

```text
[P2-3] OpenCut exporter
설계안 §11.5, §6.3, §10.4 를 근거로 한다. G1(P0-5b)을 통과한 경우에만 제품에 넣는다.
통과하지 못했으면 "JSON·폴더만 생성" 모드로 두거나 P2-3을 취소한다.

1) export(timeline) -> TProject: version 31, canvasSize 1080x1920, fps 30,
   MediaTime = toTicks(초) = round(초*120000), main=첫 video 트랙(여러 개면 사전 합성),
   overlay[]=index 순, audio[] 순서 유지, clip.id=element.id.
2) 텍스트: 문장별 text 요소, 스타일 params 키는 P0-5b에서 확인한 표(docs/adr/opencut-text-params.json)만 사용.
3) 대응 없는 필드(cleanup.regions, 전환, ducking)는 사전 렌더 클립으로 굽거나 손실 목록에 기록.
   손실을 조용히 버리지 않는다.
4) export job: data/projects/{id}/exports/opencut/ 에 JSON + 미디어 사본.
   G1 통과 시 [OpenCut에서 열기], 아니면 [폴더 열기]만.
5) 역변환은 지원 필드만 병합("OpenCut에서 바꾼 3가지만 가져옴" 표시). 전면 역변환을 요구사항으로 삼지 않는다.
6) 테스트: 왕복 손실 목록 외 차이 0, tick 왕복, 500MB 프로젝트 주입 시간.

하지 말 것: classic 포크, 아카이브 베이스의 의존성 업그레이드, 손실 필드를 조용히 버리기,
G3(분기 재평가) 전에 MCP·헤드리스 기능을 있는 것으로 가정.
```

### P2-4 · 대량·예약 제작 + `내 성과`

- **목표(역할)**: 여러 편을 한꺼번에 굴리는 화면과 "이 앱이 시간을 아껴 주는지" 보는 대시보드를 만든다.
- **참조**: 설계안 §9.3 대량·예약 제작, §9.5 내 성과, **§7.8 AI 병렬 분산**, §16.3 U9·U10
- **수정/생성**: `apps/web/src/features/batch/{BulkPage.tsx,SchedulePage.tsx}`, `apps/web/src/features/settings/PerformancePage.tsx`, `sidecar/app/projects/{batch.py,metrics.py}`, `sidecar/app/api/{batch.py,metrics.py}`
- **완료 기준**: 링크 목록·스캔 결과·프리셋 3모드가 동작하고, 앱이 켜져 있을 때만 예약이 돌며, `내 성과`가 편 수·업로드·AI 사용량을 보여준다.

```text
[P2-4] 대량·예약 제작 + 내 성과
설계안 §9.3, §9.5, §16.3(U9·U10) 을 근거로 한다.

1) 대량 3모드(§9.3):
   - 링크 목록: 링크 5~50개(각 줄=1편) 또는 CSV → 각 링크를 1편으로 ②까지 자동 → 보드에서 확인 후 [나머지 전자동]
   - 스캔 결과: N건 선택 → N편 생성(§4.9의 [이 영상으로 새 편] ×N)
   - 프리셋: 저장된 편 1개를 템플릿으로 소재만 바꿔 N편(대본도 새로)
2) 예약: 렌더 시각/업로드 시각에 job 시작. **앱이 꺼져 있으면 시작하지 않는다**(윈도우 서비스 상주 금지).
   윈도우 작업 스케줄러 등록은 선택.
3) 자원(§7.8): **AI 호출은 활성 키 수만큼 병렬(최대 5)** — 8편을 돌리면 AI만 먼저 5 병렬로 지나가고,
   **중국 사이트 다운로드·FFmpeg 렌더는 1~2 큐**로 줄을 세운다(차단·발열·PC 멈춤 방지). TTS 2.
   편 단위로는 순차가 기본. 한 편이 막히면 그 편만 멈추고 다음 계속,
   목록에 `막힘` 표시. 검수 게이트(각 편 대본/편집에서 멈추기/끝까지, 기본 편집에서 멈춤).
   **대량 자동 게시는 제공하지 않는다.** 상한 50편·30일.
   표시 `대량 8편 · 완료 3 · 진행 2 · 대기 3`, 카드 클릭 → 그 편.
4) 내 성과(§9.5): 이번 달 편 수·완성 수·평균 제작 시간 / 플랫폼별 업로드·실패·성공률 /
   키별 호출 수·한도 소진 횟수·유료 추정 비용 / 반복 위험(최근 10편 클립 재사용률·제목 중복·같은 템플릿 연속) /
   번호별 상품·업로드 편 수. 데이터 원천은 projects·uploads·jobs·api_keys 뿐(외부 호출 없음).
5) **성과(조회·수익) 수치는 넣지 않는다.** 플랫폼 통계를 우리가 추정하면 거짓말이 된다.
   필요하면 Phase 4에서 사용자가 직접 입력하는 메모로 둔다(U9).
6) 테스트: 3모드 각 1, 예약 시각에 앱 꺼짐 → 미실행, 막힌 편만 멈춤, 50편 상한, 대시보드 수치 원천.

하지 말 것: 대량 자동 게시, 앱 꺼진 상태에서 예약 업로드, 수익 추정 표시, 렌더 병렬,
실패한 편을 조용히 건너뛰기.
```

---

## 5. Phase 3 — 업로드·외부 연동 (참고용 초안)

Phase 3은 **3~4주**다(§14.1). v2.x에서 Phase 3이던 캡컷 초안에 더해 **다뿌려 업로드(5플랫폼)가 Phase 3으로 앞당겨졌다** — 레퍼런스 가치의 절반이 "5개 플랫폼에 한 번에"에 있고, 이 기능이 없으면 앱이 "MP4 생성기"로 남기 때문이다. 대신 **마지막 게시는 수동**이라 안전하다(§14.1 각주).

**Phase 3 공통 제약**
- 캡컷·젠잉 초안은 **파생물**이다. `timeline.json`에서 언제든 다시 만들 수 있어야 하고 정본이 되면 안 된다(§11.4).
- 캡컷 7+는 열기·내보내기가 불가하다(§11.4). **UI 자동화를 제품 요구사항으로 넣지 않는다**(D24).
- 업로드는 **마지막 '게시' 앞에서 멈춘다**(기본 ON, 첫 3편은 끌 수 없다, §6.2.2). 자동 우회·세션 탈취 금지.
- 개인 링크 페이지는 **로컬 생성**만 한다. 우리가 호스팅하지 않는다(D40·§6.5).

### P3-1 · 다뿌려 업로드 — 5플랫폼 자동 입력 + 마지막 게시 수동

- **목표(역할)**: 유튜브 쇼츠·틱톡·인스타 릴스·스레드·페이스북 릴스에 파일·문구·공개범위까지 채우고, **게시 버튼 앞에서 멈춘다**.
- **참조**: 설계안 §6.2 화면, §6.2.1 로그인·세션, §6.2.2 마지막 '게시', §6.2.3 예약·간격, §6.2.4 플랫폼별 문구·번호 삽입·**⑤ 맞춤 문구 세트 연결**, **§6.1.4 플랫폼별 맞춤 문구**, §6.2.5 결과·실패, §6.4 쿠팡, §15 D40·**D42**
- **수정/생성**: `apps/desktop/src/upload-browser.ts`, `sidecar/app/upload/{base.py,youtube.py,tiktok.py,instagram.py,threads.py,facebook.py,limits.py}`, `apps/web/src/features/publish/{PublishPage.tsx,PlatformCopy.tsx,UploadProgress.tsx}`, `sidecar/app/api/{draft.py,upload.py}`, `sidecar/tests/test_upload_flow.py`
- **완료 기준**: 3플랫폼 이상 자동 입력 + 사용자가 눌러 게시, **⑥ 탭이 ⑤의 `seo.json.platforms` 값으로 이미 채워져 있고**(탭 전환 AI 호출 0회), 플랫폼별 문구·항상 넣을 줄·번호가 채워지고, `[✨ 선택 플랫폼 맞춤 문구 AI 생성]` 이 미생성분만 만들며, 해시태그 팝업·로그인 만료·구조 변경이 조용히 실패하지 않는다.

```text
[P3-1] 다뿌려 업로드
설계안 §6.2, §6.2.1~§6.2.5, §6.4, §15(D40) 을 근거로 한다.

1) 대상(§6.2.1): 유튜브 쇼츠·틱톡·인스타 릴스·스레드·페이스북 릴스 (+샤오홍슈 선택).
   `로그인 X/5`는 선택한 대상 기준. 로그인 감지: 쿠키 + 스튜디오 진입/업로드 버튼/프로필 아바타.
   [로그인 브라우저 열기] → 사이트별 탭, 사용자가 직접 로그인, 창을 닫으면 세션 저장.
   파티션 persist:upload-{platform} 로 계정이 섞이지 않게.
2) 입력(§6.2): MP4 + ⑤의 제목·설명·해시태그·고정 댓글·썸네일(1280×720) + 공개범위.
   파일 선택·제목·설명·공개범위까지 채우고 **최종 제출만 멈춘다**(§6.2.2).
   끄는 UI는 확인 모달(`자동 게시를 켭니다. 공개 전 확인은 생략됩니다.`)을 거치고,
   **첫 3편은 끌 수 없다**.
3) 플랫폼별 문구(§6.2.4): 탭마다 따로 편집·저장, 글자수(`294 / 5000`), 저장 안 하고 시작하면
   `저장 안 된 문구가 있어요` 1회. **플랫폼별 항상 넣을 첫 줄·마지막 줄** 저장.
   `platform_limits.json` 표로 넘으면 미리 자른다. 상품 번호 저장 시 제목·설명·고정 댓글·CTA 자막의
   `(프로필 링크 #12 검색)` 자리를 그 번호로 채우고, 다음 영상부터 번호만 바뀐다(§6.4).
   **⑤의 플랫폼별 맞춤 문구를 그대로 연다**(§6.1.4):
   - 탭을 만들 때 `seo.json.platforms[platform]` 를 읽어 유튜브=제목/설명/태그, 틱톡=훅/캡션/태그,
     인스타=첫 줄/본문/해시태그, 스레드/페북=본문으로 매핑해 **입력칸을 미리 채운다**.
   - 상태 라벨: `✨ AI 맞춤 생성됨 · 11:42` / `✎ 직접 고침` / `공통 문구 그대로`.
   - 머리줄 `[✨ 선택 플랫폼 맞춤 문구 AI 생성]`: 비어 있는(또는 `공통 문구 그대로`인) 탭만
     만든다. 이미 만든 탭은 호출하지 않는다(로그로 검증). 대본·제품 카드가 없으면
     버튼 비활성 + `③ 대본이 있어야 맞춤 문구를 만들 수 있어요`.
   - 탭별 `[AI 문구 다시 채우기]`: 그 플랫폼 1곳만 1회. 직접 고친 칸은 `바꿀 칸 n · 유지 m` 확인 후
     `[모두 바꾸기]` 를 골라야 덮어쓴다. **1단계 되돌리기**.
   - 탭 이름 옆 필수 항목 점: 유튜브 `#shorts`·태그 3개↑, 인스타 해시태그 10개↑, 틱톡 훅 40자 이내.
     빠지면 주황 점 → 누르면 그 칸으로 이동(막지 않는다).
4) 방해 요소(§6.2.5): 인스타·페이스북의 **해시태그 추천 창**이 게시 버튼을 가리면
   닫기(×) 먼저 → 게시 버튼이 커질 때까지 대기 → 사용자에게 넘긴다. 이 처리를 빼면
   "게시 버튼을 누르지 못하고 멈추는" 버그가 재현된다.
5) 예약·간격(§6.2.3) — **두 축을 분리**한다. `간격`은 작업 간격이 아니라 **노출 간격**이다.
   - **작업은 몰아서**: 5개 창을 연달아 열어 파일·문구 입력을 끝내고, 사용자는 게시 버튼만 연속으로 누른다
     (창마다 1~2분, 5곳 합계 5~10분). 예전처럼 10분씩 기다리지 않는다.
   - **노출은 벌려서**: 플랫폼 예약 게시가 되면 시작 시각을 **10분씩 어긋나게** 채운다(기본 10분, 5~60분).
     미지원 플랫폼은 `알림만` 모드(그 시각에 앱이 창을 띄움).
   - **⑥ 상단 진행 카드**: `✅ 지금 유튜브 (비공개 · 예약 19:00) · ⏭ 다음 19:10 틱톡 · 남은 3곳` + 진행 바 + `[일시정지]`.
     `[일시정지]`는 **아직 시작하지 않은** 항목만 멈춘다. 창을 닫아도 남은 큐·예약 시각은 `uploads`·`jobs`에 남고
     다시 열면 `[이어서]`로 남은 곳부터.
   - 하루 1~3편 권장, 초과는 경고만. 같은 영상·같은 문구가 동시에 5곳에 뜨지 않게 하는 것이 노출 간격의 이유다.
6) 결과·실패(§6.2.5): 성공 URL을 uploads 에 저장(platform, url, published_at, state). 성공 토스트에 링크.
   일부 실패는 플랫폼별 재시도(성공한 곳은 다시 올리지 않음). 로그인 만료는 그 플랫폼만 `로그인 필요`.
   구조 변경은 `업로드 실패 · 화면이 바뀐 것 같아요` + [진단 스크린샷](마스킹).
   사용자가 창을 닫으면 "아무것도 올라가지 않았음"을 명시.
7) 대가성(§13.1): 설명 첫 줄 전문·고정 댓글·제목 앞 (광고)·영상 자막 (광고) 4곳을 확인.
8) 테스트: 유튜브·인스타·틱톡 3곳 자동 입력, 게시 직전 정지, 자동 게시 첫 3편 차단,
   해시태그 팝업 fixture, 글자수 절단, 번호 삽입, 세션 만료,
   **⑥ 탭 프리필(5플랫폼)·탭 전환 호출 0회·`[AI 생성]` 이 빈 탭만 호출·다시 채우기가 그 1곳만·
   locked 칸 유지·스레드/페북 매핑**.

하지 말 것: 자동 '게시' 클릭, 첫 3편 자동 게시 허용, 쿠키·비밀번호 추출, 캡차 우회,
같은 링크를 5곳에 동시에(간격 없이), 실패를 성공 토스트로 표시, 대량 자동 게시,
**⑥ 탭마다 AI 를 새로 부르기, ⑤ 문구를 무시하고 빈 칸으로 올리기, AI 문구를 확인 없이 덮어쓰기**.
```

### P3-2 · 캡컷/젠잉 초안 exporter 고도화

- **목표(역할)**: 캡컷/젠잉 초안 exporter를 레퍼런스 배치까지 고도화한다.
- **참조**: 설계안 §11.4 드래프트 구조·버전 매트릭스·폴더 연결·폰트, §6.3 출구 ③, §13.4 pyJianYingDraft
- **수정/생성**: `sidecar/app/export/{jianying.py,version_matrix.py}`, `sidecar/app/api/export.py`, `apps/web/src/features/publish/CapcutPanel.tsx`, `sidecar/tests/test_jianying.py`
- **완료 기준**: 5.9/6.8에서 초안이 열리고, 자막 트랙·TTS wav·템플릿 PNG·`*_clean.mp4`·`(광고)` 라벨이 레퍼런스 배치와 같으며, 실패 시 MP4 폴백 안내가 뜬다.

```text
[P3-2] 캡컷/젠잉 초안 exporter 고도화
설계안 §11.4, §6.3, §13.4 를 근거로 한다.

1) 버전 매트릭스 표(파일 하나): 5.9 / 6.8 / 7+. 필드·앱버전·new_version 값은 표에서만 읽는다.
   5.9·6.8은 열기·자동 내보내기 가능, **7+는 열기·내보내기 불가** → 초안 생성까지만 보장(D24).
   신버전 평문 아님(fallback_loader) 감지 시 경로 분기, 열 수 없으면 "MP4로 보기" 안내.
2) 드래프트 구성(§11.4 레퍼런스 배치 그대로):
   - 폴더 {capcutDraftDir}\{상품명 슬러그}_{YYMMDD-HHMM} (충돌 시 -2)
   - 자막 1줄 = 텍스트 클립 1개(클립 이름=문장), 스타일은 ⑤ 자막 스타일 매핑
   - 영상 트랙 {sha8}.mp4, 오디오 트랙 줄별 TTS wav + (옵션) 원본 오디오
   - 템플릿 PNG(intro/persistent/outro), (광고) 라벨·핸들 텍스트 클립
   - 미디어함 cover.jpg + *_clean.mp4
   - 시간 µs: toMicros(초), source_timerange 는 out-in
   - 자산은 assets/ 로 복사 + placeholder 경로
3) 폰트: 동봉 폰트를 assets/fonts/ 로 복사 + fontFamily 매핑. 없으면 대체 이름과 경고를 EXPORT_NOTES.md 에.
4) 폴더 연결 UX 유지(1회 지정·쓰기 테스트·안내문), 내보낸 뒤 [CapCut에서 열기]/[폴더 열기]/MP4 폴백.
5) 무료 사용자 팁 카드 1회(자동 캡션 트랙 지우기, Ctrl+Shift+A 로 글꼴 일괄 변경).
6) 테스트: 폴더명·경로 길이·충돌, µs 변환, 자막 클립 수 = 줄 수, 5.9/6.8 실기 열림 체크리스트.

하지 말 것: uiautomation 으로 캡컷 자동 실행, 7+ 지원 가정, 초안 폴더 밖 자산 참조, 폰트 미동봉,
초안을 정본으로 삼기.
```

### P3-3 · 쿠팡 연결 마감 + 개인 링크 페이지

- **목표(역할)**: 쿠팡파트너스 연결을 마감하고, 번호로 상품을 찾는 로컬 링크 페이지를 만든다. 호스팅은 사용자 몫으로 남긴다.
- **참조**: 설계안 §6.4 쿠팡파트너스 API, §6.5 개인 링크 페이지, §13.2 링크는 설명란에서 눌리지 않는다, §15 D40·U11
- **수정/생성**: `sidecar/app/compose/{coupang.py,linkpage.py}`, `apps/web/src/features/settings/{CoupangPanel.tsx,LinkPagePanel.tsx}`, `sidecar/tests/test_linkpage.py`
- **완료 기준**: 딥링크·상품명 자동 매칭(확인 필요 배지)·번호 발급이 동작하고, `linkpage/index.html`+`links.json`이 오프라인으로 열리며, 우리가 호스팅하지 않는다.

```text
[P3-3] 쿠팡 연결 마감 + 개인 링크 페이지
설계안 §6.4, §6.5, §13.2, §15(D40·U11) 을 근거로 한다.

1) 쿠팡(§6.4): Access/Secret Key DPAPI 로컬 저장(서버 전송 없음), 마지막 4자 표시,
   [저장하고 테스트](파트너스 API 1회)·[키 삭제]. 딥링크: 상품 URL → deeplink API →
   link.coupang.com/a/… (앞뒤 공백 제거). ☑ 링크가 비어 있으면 상품명으로 자동 생성,
   ☑ 대가성 문구 자동 삽입.
   자동 매칭은 ①상품명 검색 ②1위 상품 딥링크 ③**"자동 매칭 · 확인 필요" 배지** →
   사용자가 확인해야 확정(오매칭 위험).
2) 번호(§6.4·§6.5): 편 번호와 별개로 **상품 번호 #12**를 순서대로 발급. 영상 끝·고정 댓글·제목의
   같은 번호. 번호를 저장하면 제목·설명·고정 댓글·CTA 자막의 자리를 채운다.
3) 링크 페이지(§6.5): [자동 등록 켜기] 아이디·이름, [저장하고 페이지 생성] → linkpage/index.html
   (검색·번호 복사·모바일 우선) + links.json + 썸네일. **정적 파일이라 서버가 필요 없다.**
   업로드할 때마다 번호·상품명·딥링크·썸네일·편 번호를 links.json 에 추가.
   [미리보기 열기] [폴더 열기] [복사]. 오프라인에서도 열린다.
4) 호스팅(§6.5): **우리가 호스팅하지 않는다.** 사용자의 GitHub Pages·Notion·기존 블로그에
   올리도록 안내만 하고 대신 올리지 않는다(D40·U11). 벤더 도메인 의존 구조를 이식하지 않는다.
5) 프로필 링크: 어느 주소를 각 플랫폼 프로필에 넣을지 체크리스트로 안내(§6.6).
6) 검증: 링크 페이지 오프라인 열림, 번호 검색, 링크 클릭 시 딥링크 이동, 호스팅 대행 코드 0건.

하지 말 것: 우리 도메인·서버에 페이지 호스팅, 자동 매칭을 확인 없이 확정, 설명란에 링크 직접 삽입,
키를 서버로 전송, 번호와 편 번호 혼용.
```

### P3-4 · (Phase 4 예고) 공식 API 발행 옵션

- **목표(역할)**: 공식 API로 유튜브 쇼츠·인스타 릴스 발행을 붙이는 **Phase 4 초안**을 정리한다.
- **참조**: 설계안 §14.1 Phase 4, §13.1 대가성, §6.2.2 마지막 게시, §16.3 U1
- **수정/생성**: `sidecar/app/publish/{youtube_api.py,instagram_api.py,tokens.py}`, `sidecar/app/api/publish.py`, `apps/web/src/features/publish/PublishApiPanel.tsx`, `sidecar/tests/test_publish_api.py`
- **완료 기준**: 공식 API로 비공개 업로드 1편이 성공하고, 딜링크·대가성 고지가 자동 삽입되며, 실패해도 로컬 파일은 그대로 남는다.

```text
[P3-4] 공식 API 발행 (Phase 4 예고)
설계안 §14.1(Phase 4), §13.1, §16.3(U1) 을 근거로 한다.
※ 설계안 로드맵에서 이 묶음은 Phase 4다. Phase 3 범위로 약속하지 않는다.

1) 대상: 유튜브 쇼츠(YouTube Data API v3 resumable upload), 인스타 릴스(Instagram Graph API).
   U1 결정(스레드·틱톡 포함) 전에는 2개만.
2) 입력: MP4 + seo.json(제목·설명·태그·고정 댓글) + 썸네일. 업로드 전 미리보기·확인 1회.
3) 자동 삽입: 설명·고정 댓글에 쿠팡 딜링크 + 대가성 고지. [구매 링크] 자리 치환은 사용자 확인 후.
4) 결과: uploads 에 platform·url·published_at·state, 공개 범위. 실패해도 로컬 MP4·seo 유지, 재시도.
   토큰 만료는 재인증 안내. 자격 증명은 DPAPI·OS 키체인만.
5) 검증: 테스트 채널 비공개 업로드 1편 + URL 열림, 고지·딜링크 포함, 취소 시 부분 업로드 정리.

하지 말 것: 비공식 업로드 자동화(브라우저 조작), 사용자 확인 없는 공개 업로드,
자격 증명 파일 저장, Phase 3 완료 조건에 이 묶음을 넣기.
```

---

## 6. 부록

### A. 결정 D1~D44 → 프롬프트 매핑

| # | 결정(설계안 §15) | 이 문서의 Step |
|---|---|---|
| D1 | 데스크톱 셸 Electron | P0-1a, P1-1b |
| D2 | React 19 + TS + Vite + Zustand + Tailwind | P0-1a, P1-2a |
| D3 | Python FastAPI 사이드카 | P0-1b, P1-1a |
| D4 | HTTP + SSE + Bearer | P0-1b, P1-1a, P1-2a |
| D5 | 더우인·샤오홍슈 catbus | P0-2b, P1-3a |
| D6 | 타오바오 Playwright 자체 어댑터 | P0-2c, P1-3b |
| D7 | 쿠팡 파트너스 OpenAPI(HMAC) | P1-2b, P1-6a |
| D8 | 알리 공개 카드 + 공식 API 검토 | P0-2c, P1-3b |
| D9 | 보드(카드/표) + 지표 정렬 + 장바구니 | P0-2d, P1-3c, P1-3d |
| D10 | 초안 파라미터 타입드 스키마 + 단계 무효화 | P0-1d, P1-5a, P1-5b |
| D11 | 정본 `timeline.json` 단일 | P0-1d, P1-5e |
| D12 | FFmpeg 단일 패스 + HW 인코더 자동 | P0-4a, P1-5e |
| D13 | 편집 UI 자체 경량 → Phase 2 셸 결정 | P1-5b, P1-5f, P2-0, P2-1 |
| D14 | OpenCut 포크 안 함, exporter만 | P0-5a, P0-5b, P2-3 |
| D15 | 캡컷/젠잉 초안 Phase 3 exporter(생성까지만) | P0-6a, P0-6b, P3-2 |
| D16 | 차단 감독 패턴, 자동 우회 없음 | P0-2c, P1-3b |
| D17 | 540×960 프록시 + Canvas 미리보기 | P1-1c, P1-5d |
| D18 | MIT/Apache만 이식, 나머지 클린룸 | §1 프리앰블, P0-2c, P0-5a |
| D19 | 단일 지표 + 소스 내 백분위 + 종합 | P0-2d, P1-3c, P1-3d |
| D20 | 항목별 job + 2단계 중복 제거 | P1-3e |
| D21 | 단계 캐시(D1~D9) + 의존표 | P0-1d, P1-4b, P1-5a |
| D22 | 선택 동결 `selection.json` | P0-3b, P1-3e |
| D23 | 정본→TProject export 기본 | P0-5b, P2-3 |
| D24 | 캡컷 초안 생성까지만(5.9/6.8) | P0-6a, P3-2 |
| D25 | 상품 URL + 벤치마킹 영상 URL 모두 1급 | P0-2a, P1-2b, P1-2d |
| D26 | 자동 수집 + 내장 브라우저 직접 고르기 | P0-3a, P1-3a |
| D27 | **6단계** 레일 + 단계별 다음 게이트 | P1-2a, P1-6b |
| D28 | 내레이션 길이 = 클립 길이(기본) | P1-4b, P1-5a |
| D29 | 자막 스타일 패널 + 미리보기 드래그 | P1-4b, P1-4c, P1-5d |
| D30 | 비용 가시성(예상 시간·호출·비용) | P1-4a, P1-5e |
| D31 | 앱 진입점 「편 작업」 홈(ST1~ST7) | P1-6b |
| D32 | 시작 카드 ②(검색어 묶음)·③(국내 인기 릴스로 찾기) | P1-2c, P1-2d |
| D33 | 2단계 지연 상세 | P0-2d, P1-3c |
| D34 | `이미 만든 영상 숨기기` 기본 ON | P0-2d, P1-3d |
| **D35** | **Gemini 키 5개 라운드로빈** | P0-7a, P1-4a |
| **D36** | **상단 상태바 + 좌측 6단계·유틸 + 우측 고정 미리보기** | P1-2a |
| **D37** | **시작 화면 3카드** | P1-2b, P1-2c, P1-2d |
| **D38** | **장바구니 2단 분기(수동/전자동)** | P1-3d |
| **D39** | **기본 18개 + 고급 76개(접힘)** | P1-5b |
| **D40** | **되돌릴 수 없는 일은 자동으로 하지 않는다** | P0-7b, P1-6c, P3-1, P3-3 |
| **D41** | **화면 테마 3종(`dark`·`light`·`midnight`) — 토큰 기반, 상단 칩·설정 카드 두 입구가 한 상태를 공유** | P1-2a |
| **D42** | **플랫폼별 맞춤 문구 5벌 — 공통 문구와 같은 구조화 호출 1회로 생성, ⑥ 탭은 `seo.json`을 읽기만 함** | P1-6a, P1-6c, P3-1 |
| **D43** | **7가지 UX 보완** — ⑤ 필드 `locked`+`[제목만 바꾸기]` · ③·④ `소재 준비 중` 배너 · 업로드 입력 몰아서/노출 10분 간격 · 플랫폼 잘림선 미리보기 · OS 토스트+작업표시줄 진행률 · `⚠ 확인 필요 N` 인박스 · 첫 실행 3분 샘플 편 | P1-2a(인박스), P1-1b(토스트·작업표시줄), P1-5b(배너), P1-6a(locked·미리보기), P1-6b(샘플), P1-6c(두 축), P3-1 |
| **D44** | **AI 병렬 분산** — 서로 다른 계정의 활성 키 수만큼 동시(최대 5), 다운로드·FFmpeg은 1~2 큐 | P0-7a, P1-4a, P2-4, P3-1 |

### B. 스파이크·ADR 기록 템플릿

```text
# ADR-000X: {제목}
- 날짜 / 작성 / 관련 스파이크: S#
- 배경: 해결하려는 질문 1~2문장
- 시도한 것: 명령·환경(Windows 버전, GPU, 캡컷 버전, catbus 버전, Gemini 키 수)
- 결과: 수치 표(소요 초, 성공 건수, 오차 ms, 파일 크기) + 로그·스크린샷 경로
- 판정: 통과 / 실패 / 부분 — 근거 한 줄
- 분기: 설계안 §14.2(또는 §11.5 G1/G2/G3)의 어느 분기를 따르는가
- 남은 것: 다음에 확인할 항목, Phase 1/2/3에 반영할 변경
```

### C. v3.0 설계안과 이 문서의 해석 규칙

v3.0은 **약 2,000줄로 압축된 정본**이라 전문 DDL·파일 목록을 요약표로만 둔 곳이 있다. 아래는 이 문서가 그 요약을 구현 단위로 풀어 쓴 방식이며, **이름이 충돌하면 항상 설계안 v3.0이 우선**한다.

| 항목 | 설계안 v3.0 | 이 문서 | 이유 |
|---|---|---|---|
| DB DDL 전문 | §10.5는 "핵심 테이블만" 표 | 표의 17개 테이블·컬럼을 `0001_init.sql`로 구체화. D1~D9·renders kind·api_keys·uploads·source_items.origin은 v3.0 기준으로 추가 | §10.5가 권위. archive v2.2 §11.4는 컬럼 상세 참고용이며, v3.0과 다르면 v3.0을 따른다 |
| 소스 파일명 | §10.3은 폴더·모듈 경계만 | `collect/urls.py`·`query.py`·`scan.py`·`reels.py`, `compose/pipeline.py`, `compose/seo.py`, `projects/stage.py` 등 신설 파일명 지정. `sidecar/app/upload/`(P3-1)·`sidecar/app/publish/`(P3-4)는 §10.3 트리에 없어 신설 | §10.3은 "핵심만" 트리. 실제 구현 단위가 필요. 신설 모듈은 ADR에 근거를 남긴다 |
| 최종 MP4 이름 | §6.1.1 `final_{hash}.mp4 · 14.4초` / §6.3 `편033_무선청소기.mp4` | **내부 렌더 정본** `renders/final_{hash8}.mp4`, **폴더 저장·배포 사본** `exports/편033_상품명.mp4` | 두 표기를 모두 만족. ⑤·⑥은 `final_{hash}`를, 사람이 받는 파일은 편 번호를 쓴다 |
| ⑤ 산출물 | §6.1.3은 제목·설명·해시태그·태그·고정 댓글·플랫폼 CTA | `seo.json` + `seo.md` + `thumbnail.png`, `renders.kind`에 별도 seo 행을 만들지 않음 | v3.0 `renders` kind는 preview\|final\|draft\|tproject뿐(§10.5). SEO는 `seo.json`이 정본 |
| 키가 없을 때 | §7.7 "작업을 시작하지 않고 키 창" / §7.6 "키가 하나도 없으면 템플릿 대본으로도 앱이 돈다" | **AI 호출이 필요한 작업**은 시작하지 않고 키 창을 띄운다. **AI 없는 경로**(템플릿 대본·수동 원고·멀티 다운로더·자막 지우개·MP4 내보내기)는 동작한다 | 두 문장을 경로별로 나눠 읽는다. 유틸·수동 작업까지 막으면 §1.2 "필요한 단계만"과 충돌 |
| ⑥ 업로드 시점 | §14.3 "⑥ 골격은 W2에 만들고 Phase 3에서 열린다" | P1-2a(W2)가 **비활성 골격**, P1-6c(W6)가 문구·출구·체크리스트, P3-1이 실행 | 로드맵 그대로. "골격"과 "화면 완성"을 나눴다 |
| 키 저장 위치 | §7.3은 "DPAPI → settings에 base64", §10.5는 `api_keys` 테이블 | **`api_keys.secret_enc`(DPAPI)가 정본**, settings는 비밀이 아닌 설정만. YouTube Data API 키는 `settings.youtube.dataApiKey`(DPAPI) | 두 절을 함께 읽어 테이블 쪽을 정본으로 한다. 키 풀의 상태·리셋 시각은 `api_keys` 컬럼이 이미 갖고 있다 |
| `media_assets.origin_url_norm` | §10.5 "origin_url_norm UNIQUE" | 전역 UNIQUE로 구현하되, 편별 행이 필요하면 `UNIQUE(project_id, origin_url_norm)`로 바꾸고 ADR에 기록 | 같은 파일을 여러 편이 링크하는 중복 제거(D20)와 충돌하지 않게 한다 |
| 유틸 2종의 주차 | §14.3 W1~W6 표에 명시 없음 | **P1-6d(W6)** — 다운로드·클린 파이프라인 재사용이라 추가 비용이 작다. 대량·예약은 Phase 2(U10) | 유틸은 편과 무관해 언제든 붙일 수 있지만, ⑥·설치본과 같은 주차에 두어 W6을 닫는다 |
| Phase 4 | §14.1 Phase 4(발행 자동화) | P3-4를 **Phase 4 예고**로 표시 | Phase 3 완료 조건에 넣지 않는다 |
| 대량·예약 | §16.3 U10 "MVP 이후(Phase 2)" | P2-4 | 화면만 확인된 기능(⚠️) |
| `내 성과` | §16.3 U9 수익 수치 없음 | P2-4에서 편 수·업로드·AI 사용량만 | 플랫폼 통계를 추정하지 않는다 |
| 스파이크/상태 번호 | `S1~S7`(스파이크) vs `ST1~ST7`(상태) | 항상 접두사로 구분 | 같은 숫자의 혼동 방지 |
| 옛 이름 | `E1~E7`·`Step0~7`·`S1~S11`·`5단계 위저드` 폐기(§2.2) | 새 코드·문서에 쓰지 않음. 기존 DB 마이그레이션에서만 읽는다 | 3계층 번호 고정 |
| 난이도·기간 | §14.1 Phase 0 2주, Phase 1 5.5~6주 | Step 배치를 W1~W6에 맞춤 | 주차가 바뀌면 셸·홈을 먼저 만든다 |

### D. 키·환경 변수·설정 표

| 이름 | 종류 | 쓰는 곳 | 없을 때 |
|---|---|---|---|
| `SIDECAR_TOKEN` | 환경변수(실행 시 생성) | 사이드카 인증 | 기동 거부(의도된 동작) |
| `SIDECAR_PORT` | 환경변수 | 127.0.0.1 포트 | 기동 거부 |
| `CATBUS_HOME` | 환경변수 | catbus 세션 격리(`profiles/catbus`) | 기본값 사용 금지 — 반드시 지정 |
| `api_keys` (최대 5, provider=google) | 테이블(`secret_enc`, DPAPI) | Gemini 키 풀(§7) | 키 넣기 창, AI 작업 시작 안 함 |
| `settings.ai.textProvider` | settings | 글 작업 provider 우선순위 [gemini, claude, openai, grok](§7.6) | Gemini만 |
| `settings.aiBudgetKrw` | settings | 유료 키 예산(기본 0=경고만, §7.4) | 0 |
| `models.json` | 파일 | analysis/text/tts/image 모델명(§7.2) | 내장 최신 Flash |
| `settings.youtube.dataApiKey` | settings(DPAPI) | 유튜브 공개 조회 전용(§7.3, Gemini와 분리) | catbus·직접 고르기로 동작 |
| `settings.coupang.accessKey` / `.secretKey` | settings(DPAPI) | 쿠팡파트너스 상품·딥링크(§6.4) | mock fixture + "자동 매칭 확인 필요" |
| `settings.tts.google.key` / `.elevenlabs.key` | settings(DPAPI) | 유료 TTS(선택) | edge-tts만 활성 |
| `settings.cleanup.external.key` / `.monthlyCapKrw` | settings(DPAPI) | 유료 인페인팅(§5.2.3) | 기능 비활성(기본 0원) |
| `settings.capcut.draftDir` | settings | 캡컷 초안 폴더(§11.4) | [폴더 선택] 안내 |
| `settings.render.encoder` | settings | 인코더 강제(§10.2) | 자동 probe |
| `platform_limits.json` | 파일 | 플랫폼별 제목·설명 글자수(§6.2.4) | 내장 기본값 |
| `settings.project_no_seq` | settings | 편 번호 채번(§2.5) | 0에서 시작, MAX+1 검증 |
| `settings.ui.locale` / `contentLanguage` | settings / 파라미터 | UI 4개 언어(ko/en/ja/zh) / 생성 콘텐츠 언어(§1.3) | ko / ko |
| `settings.cache.maxGb` | settings | 캐시 상한(기본 30GB, §10.5) | 30 |
| `settings.scan.secPerPage` | settings | 스캔 견적 상수(기본 70초, §3.3) | 70 |
| `settings.board.maxSelection` | settings | 선택 상한(기본 60, §4.3) | 60 |
| `E2E_MOCK=1` | 환경변수 | E2E·개발(외부 호출 fixture) | 실호출 |

### E. 실행 전 체크리스트 (매 Step 공통)

- [ ] 이 Step의 참조 절을 Codex에 함께 줬는가(`@docs/...` + `설계안 §번호`)
- [ ] 이전 Step의 완료 기준을 실제로 통과했는가(로그 있음)
- [ ] 바꾼 파일이 이 Step의 범위 안인가(`git diff --stat`)
- [ ] `timeline.json` 정본(초·정규화 좌표)·경로 규칙·라이선스·자동 우회·**D40(되돌릴 수 없는 일)** 5개 금지선을 건드리지 않았는가
- [ ] 번호가 3계층(6단계 / ST1~ST7 / D1~D9)에 맞는가 — `E1~E7`·`S1~S11`·`5단계 위저드`가 새로 생기지 않았는가
- [ ] DraftParams 개수(18+76=94)를 깨지 않았는가
- [ ] 완료 보고 3줄(바꾼 파일 / 검증 결과 / 남은 리스크)이 있는가
- [ ] 스파이크라면 `tools/spikes/` 밖으로 코드가 새지 않았는가
- [ ] 새 결정이 있으면 `docs/adr/`에 남겼는가
- [ ] 키·토큰·쿠키가 로그·화면·DB 평문에 없는가
- [ ] AI 병렬이 **활성 키 수(최대 5)**를 넘지 않고, 다운로드·FFmpeg이 **1~2 큐**를 넘지 않는가(§7.8)
- [ ] 인박스에 **자동 재시도 중·백그라운드 job을 세지 않았는가**(§1.1.2)

### F. 설계안 절 → Step 빠른 찾기

| 설계안 v3.0 | Step |
|---|---|
| §1 앱 셸 · **§1.1.2 `⚠ 확인 필요 N` 통합 인박스** | P1-2a |
| §2 편 작업 홈·ST1~ST7 · **§2.1.1 첫 실행 샘플 편** | P1-6b (상태 계산은 P1-3e·P1-4c·P1-5e에서 이벤트) |
| §3 시작 3카드 | P0-2a(판별), P1-2b(①), P1-2c(②), P1-2d(③) |
| §4 비슷한 제품·장바구니·2단 분기 | P0-2d(계약), P1-3c(API), P1-3d(UI), P1-3e(동결) |
| §5 ③ 대본·음성 / ④ 자동 편집 · **§5.0 소재 준비 중 배너** | P0-4b(ASS), P1-4b(D1~D4), P1-4c(③), P1-5a(D5~D9), P1-5b(④·배너), P1-5c(블러), P1-5d(미리보기) |
| §6 ⑤·⑥·쿠팡·링크 페이지 · **§6.2.3 두 축(입력 몰아서/노출 간격)** | P1-6a(⑤ + §6.1.4 플랫폼 문구·잘림선), P1-6c(⑥ 골격·문구 UI·진행 카드), P1-5e(MP4), P3-1(업로드·두 축), P3-3(쿠팡·링크) |
| §7 AI 키 풀 · **§7.8 AI 병렬 분산** | P0-7a, P1-4a, P2-4 |
| §8 D1~D9·18+76 | P0-1d(스키마), P1-4b(D1~D4), P1-5a(D5~D9·diff), P1-5b(18+고급) |
| §9 유틸·대량·설정·내 성과 · **§9.6 백그라운드 알림** | P1-6d(유틸 2·설정), P2-4(대량·예약·내 성과), P1-1b(토스트·작업표시줄), P1-2a(알림 설정 탭) |
| §10 아키텍처·데이터·API | P0-1a~1d, P1-1a~1c |
| §11 편집기·렌더·출구 | P0-4a(렌더), P0-5a/b(OpenCut), P0-6a/b(캡컷), P1-5d/e, P1-5f(경량 편집기), P2-0/1/3, P3-2 |
| §12 수집 엔진 | P0-2b~2d, P0-3a/b, P1-3a/b |
| §13 정책·리스크 | §1 프리앰블, P0-2c, P1-3b, P1-6a, P2-2, P3-1 |
| §14 로드맵 | Phase 0~3 전체 배치 |
| §15 D1~D44 | 부록 A |
| §16 부록·한계 | P0-8(§16.5), 부록 C |

### G. API·이벤트 계약 (설계안 §10.6) → Step

| 경로 | 용도 | 구현 Step |
|---|---|---|
| `POST /api/start/resolve` | 링크·키워드·릴스 → ProductCard·AnalysisCard·QuerySet | P1-2b, P1-2d |
| `POST /api/scan/batch` · `GET /api/scan/{id}` | 카테고리 일괄 스캔 + 견적·진행 | P1-2c |
| `GET /api/board/{sessionId}` | 보드 조회(정렬은 클라이언트) | P1-3c |
| `POST /api/board/{sessionId}/select` | 선택 동결(`selection.json`) | P1-3e |
| `POST /api/board/{sessionId}/detail` | 선택한 N건 상세 로딩 | P1-3c |
| `POST /api/media/batch` · `GET /api/downloads` | 다운로드 | P1-3e |
| `GET/PUT /api/projects/{id}/timeline` | 정본 읽기·쓰기(`If-Match`) | P1-5a, P1-5e |
| `POST /api/draft/{id}/diff` · `/apply` | 영향 단계·예상 시간 · 부분 재생성 | P1-5a |
| `POST /api/ai/keys/test` · `GET /api/ai/keys` | 키 검증·상태 | P1-4a |
| `POST /api/export/{id}` | `{kind: mp4\|draft\|tproject}` | P1-5e (mp4), P3-2(draft), P2-3(tproject) |
| `POST /api/upload/{id}` · `GET /api/upload/{id}/status` | 업로드 실행·상태 | P3-1 (Phase 1은 비활성) |
| `GET /api/events` | SSE | P1-1a |

- **이벤트 5종**(§10.6): `job` `key` `risk` `stage` `log`. `stage`는 편 상태(ST1~ST7) 전용,
  보드의 소스별 상태는 `job`, 차단은 `risk`로 보낸다.
- 위 표 밖의 보조 엔드포인트(`/api/jobs`, `/api/media/{id}/proxy`, `/api/settings`, `/api/coupang/…`,
  `/api/linkpage/…`)는 §10.6의 계약을 확장한 구현 세부다. 경로·이름을 바꿀 때 ADR에 남기고,
  응답은 항상 `{ok,data,error}` 봉투를 지킨다.

---

*이 문서는 설계안 **v3.0 정본**(2026-11-25)에 맞춰 동기화되었다. 이전 가안 v0.1(v2.1 기준)은 `docs/archive/쇼핑-쇼츠-Codex-개발-프롬프트-v0.1-2026-11-25.md`에 보존한다. 구현 중 각 결정의 근거는 `docs/adr/`에 남긴다.*
