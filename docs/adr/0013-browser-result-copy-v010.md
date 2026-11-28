# ADR 0013 — 브라우저 검색 결과 복사 v0.10.0

- Manifest V3의 사용자 클릭으로 활성 탭을 검사한다. 더우인·샤오홍슈·타오바오·티몰의 허용 호스트만 처리한다. 브라우저에 렌더링된 링크를 검사하고, 상세 페이지에서는 현재 상세 링크 한 건만 복사한다.
- 별도 요청과 브라우저 저장소는 사용하지 않는다. 화면에서 찾은 제목과 정규화한 링크만 클립보드에 넣는다. 접근 제한 제목이 보이면 복사를 중지한다.
- 앱의 자동 분류는 혼합 목록을 플랫폼별 최대 30건으로 가져온다. HTML 파일, 클립보드 HTML 및 개별 공유 링크 입력은 유지한다.
- Chrome 테스트에서 세 플랫폼의 모의 결과 DOM에서 링크 추출, 중복·숨김 링크·접근 확인 제외, 추적 인자 제거, 혼합 목록의 자동 분류와 보드 등록을 검증했다. 사용자 브라우저 프로필에 확장 프로그램을 설치하거나 운영 사이트의 결과 화면을 검증하지는 않았다.
- 참고 문서: [Chrome 활성 탭 권한](https://developer.chrome.com/docs/extensions/develop/concepts/activeTab), [Edge 확장 프로그램 로드](https://learn.microsoft.com/en-us/microsoft-edge/extensions/getting-started/extension-sideloading).
