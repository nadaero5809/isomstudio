# ADR-0003: v0.2.1 실행 복구
- Electron 재현: 샌드박스 프로세스가 다른 프로젝트의 Electron dist 폴더 ACL에 의해 접근 거부, 종료 코드 1.
- 추가 재현: /health 정상이나 최초 HTML 조회 중 시간 초과. Windows mimetypes.guess_type 초기화가 레지스트리 조회에 시간을 소비함.
- 수정: 정적 파일 확장자→MIME 고정 매핑. JS/CSS/HTML 헤더 직접 지정. 접근 권한/보안 설정은 변경하지 않음.
- 기본 .cmd는 Electron/Node를 거치지 않는 Python 로컬 웹 런처로 변경. 앱·API·FFmpeg는 동일. Desktop 런처는 별도 파일로 유지, 실패 시 웹 모드.
- --check로 서버·HTML·JS·CSS·프로젝트 API 점검. 오류 로그는 data/logs/isom-startup.log.
- 실제 Chrome UI E2E: 홈→샘플→3소재→자동 편집→MP4 완료 통과. 수집/기본 MP4 E2E 2개 통과(전체 약 2초). 기존 28초 지연 제거.
- 별도 Portable 실행 폴더 구성(Python/Pillow/FFmpeg/FFprobe 포함), 기존 데이터 미포함.
- Electron 네이티브 창 경로는 ACL 때문에 여전히 미검증. 웹 모드로 실행 복구.
