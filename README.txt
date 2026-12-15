NEWS CRAWLER 2.0
1. Windows: 새 폴더에 압축 해제, START.bat 실행. Python 3.12 필요.
2. 무료 요약: 일반 산업 용어와 변화 표현만 추출하는 규칙 방식. 70자 이하이나 70자에 못 미칠 수 있고 맥락/기업명 제거/시장 방향성 정확도는 보장하지 않음. 원문 검토 필요.
3. 클라우드: GitHub 저장소를 만들고 이 폴더의 파일(숨김 .github 포함)을 업로드. 회사 공개 정책 및 언론사 약관 확인 후 공개 저장소 사용. 수신 이메일 주소는 아래 비밀 설정에만 등록.
4. Settings > Secrets and variables > Actions: GMAIL_USER, GMAIL_APP_PASSWORD, NEWS_RECIPIENT 등록. Gmail 2단계 인증 및 앱 비밀번호 필요(계정 정책에 따라 불가). 비밀번호를 파일에 넣지 말 것.
5. Settings > Actions > General: workflow read/write 권한 확인. Actions에서 Daily briefing 활성화. 수동 실행도 실제 이메일 발송하므로 주의. 예약은 07:30 KST 수집 시작, 08:30 KST 이후 발송 목표. GitHub 지연/수집 지연으로 정시 보장 불가.
6. Settings > Pages: Source를 GitHub Actions로 선택. 동봉된 workflow가 HTML을 배포. 공개 URL은 Pages 설정에서 확인.
7. 기사 URL 기반 발송 이력 유지. 최근 3개 날짜 범위에서 미발송 기사 검색. 목록 구조/robots/접속 제한에 따라 누락 가능. 기사 전문 공개하지 않음. 실제 사이트/SMTP/호스팅 테스트는 미완료.
