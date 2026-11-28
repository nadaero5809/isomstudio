# ADR 0008 — 알리익스프레스 제휴 API v0.6.0

- 설계 §12.1의 공식 경로를 적용한다. AliExpress Open Platform의 `aliexpress.affiliate.product.query`에 앱 키·Tracking ID와 HMAC-SHA256 서명을 사용한다. 1페이지·20개, 검색어 120자, 사용자가 명시적으로 실행한 요청만 처리한다.
- 기준 상품과 카탈로그 모드는 유지한다. API 상품 ID로 원본 상품 URL을 구성하고, 검색 결과를 상품명 유사 또는 확인 필요로 표시한다. 응답에 없는 GTIN과 모델명은 추정하지 않는다.
- `product_video_url`은 HTTPS·허용 호스트·직접 영상 확장자 조건을 통과한 경우 쓰며, API를 영상 후보의 출처로 기록한다. 이미지나 서명 주소 등은 제외하고 후보 상품을 선택하면 기존 상세 페이지 검사를 제공한다. 사용 권한 확인 이후 다운로드한다.
- UI에서 입력한 자격 증명과 공식 검색 결과는 서버 메모리에 보관한다. 파일 카탈로그, 선택해 등록한 영상 후보의 출처 및 다운로드한 영상은 기존 프로젝트 저장소에 보관한다. API 오류의 원문은 사용자 응답과 로그에 쓰지 않는다.
- 검증 범위는 테스트 API 응답의 서명, 상품 후보, 이미지·서명 주소 제외, 오류와 빈 결과, 키 삭제와 재시작, 출처 연결, 브라우저의 다운로드·MP4 렌더다. 실제 제휴 계정 호출은 App Key·App Secret·Tracking ID와 상품 검색 권한 확보 후 확인한다.
- 공급처 문서: [상품 검색 API](https://developer.alibaba.com/docs/api.htm?apiId=45803), [Open Platform 서명](https://developer.alibaba.com/docs/doc.htm?articleId=120692&docType=1&treeId=727).
