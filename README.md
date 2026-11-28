# 삼성전자 AI 주가 분석 비서 (3-2 AI Agent 개발 미션)

Firebase Firestore에 저장된 삼성전자 시계열 주가 데이터(150거래일)를 분석하고, 데이터 요약을 컨텍스트로 주입해 맞춤형 인사이트를 제공하는 풀스택 AI 웹 서비스입니다.

## 배포 URL
- **프론트엔드 (Vercel)**: https://samsung-ai-assistant-frontend.vercel.app
- **백엔드 API (Render)**: https://samsung-ai-assistant.onrender.com
- **API 문서 (Swagger UI)**: https://samsung-ai-assistant.onrender.com/docs

## 기술 스택
- **Frontend**: HTML5, CSS3, Vanilla JavaScript (Vercel 배포)
- **Backend**: Python, FastAPI, Uvicorn (Render 배포)
- **Database**: Firebase Firestore (`data`, `conversations` 컬렉션)
- **AI Model**: OpenAI 호환 API (`gpt-5-mini` / `gemini-3-flash` Fallback)

## 주요 기능
1. **데이터 요약 배너**: 분석 기간, 총 레코드 수, 평균/최근 종가, 최고/최저가, 최근 구간 추세 자동 계산
2. **데이터 기반 AI 채팅**: Firestore 요약 수치를 시스템 프롬프트에 동적 주입해 근거 기반 답변 생성
3. **데이터 관리 (CRUD)**: 시계열 주가 레코드 조회, 신규 추가, 수정, 삭제 실시간 반영
4. **대화 기록 관리**: Firestore에 세션별 대화 내역 자동 저장, 이전 대화 불러오기 및 삭제

## 실행 화면 스크린샷
### 1. 데이터 요약 및 AI 챗봇 질의응답
![채팅 및 요약 화면](01_chat_summary.png)

### 2. 시계열 데이터 관리 (CRUD)
![데이터 관리 화면](02_data_crud.png)

### 3. 대화 기록 저장 및 불러오기
![대화 기록 화면](03_history_load.png)
