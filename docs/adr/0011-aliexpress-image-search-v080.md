# ADR 0011 — 알리 상품 이미지 검색 v0.8.0

- 제휴 이미지 검색의 공식 TOP HTTPS 엔드포인트에 `aliexpress.affiliate.image.search` multipart 요청을 보낸다. `app_signature`를 별도 입력한다. HMAC-MD5 서명은 문자 필드를 담고 파일 필드를 제외한다. [공식 API 문서](https://developer.alibaba.com/docs/api.htm?apiId=50490)
- 사용자가 선택한 JPG·PNG·정지 WebP의 형식과 크기를 확인해 메타데이터 없는 100KB 이하 JPEG로 변환한다. 전송은 검색 버튼 클릭 이후에만 발생한다. URL 가져오기와 원본 사진의 편 저장은 제공하지 않는다.
- API 응답 순서를 유지하며 **이미지 유사 후보**로 보여준다. 공식 응답의 유효한 썸네일, 상품 ID, 출처, 영상 주소 여부를 표시한다. 선택한 영상은 발견 경로를 기존 소재의 출처에 추가한다.
- 테스트용 응답으로 multipart 필드와 서명, JPEG 변환, 손상 파일 거부, 응답 순서, 썸네일 주소 검사, 영상 출처 연결, 키와 원본 이미지 미저장을 검증했다. 운영 API 호출과 실제 검색 후보의 품질은 검증 전이다.
