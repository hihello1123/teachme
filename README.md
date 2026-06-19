# 티치미 (TeachMe)

> 내가 가르치며 배우는 AI 학생

티치미는 사용자가 AI 학생에게 공부한 개념을 설명하고, 학생의 질문에 답하면서 자신의 이해도를 점검하는 학습 서비스입니다. AI는 정답을 먼저 길게 알려주는 튜터가 아니라, 이해하기 위해 질문하는 학생 역할을 합니다.

## 핵심 기능

- 과목과 단원 선택 후 학습 세션 시작
- AI 학생과의 설명 기반 채팅
- 학습 종료 시 개념 정확도, 명확성, 논리성, 예시 활용도, 질문 대응력 리포트 생성
- 강점, 부족한 부분, 오개념 위험도, 복습 추천 제공
- 지난 학습 기록과 리포트 재조회
- API 키 없이 동작하는 Mock LLM Provider
- 선택 가능한 로컬 Ollama Provider

## 기술 스택

- Python, Django, Django Template
- SQLite
- 단일 CSS 파일
- `uv` 패키지 관리
- LLM Provider: Mock / Ollama

## 실행 방법

```bash
# 1. 예제 환경변수 복사
cp .env.example .env

# 2. 의존성 설치 및 가상환경 생성
uv sync

# 3. 데이터베이스 마이그레이션
uv run python manage.py migrate

# 4. 초기 과목·단원 생성
uv run python manage.py seed_learning_data

# 5. 개발 서버 실행
uv run python manage.py runserver
```

브라우저에서 `http://127.0.0.1:8000/`을 열면 됩니다.

## 환경변수

`.env.example`을 `.env`로 복사해 사용합니다.

- `DJANGO_SECRET_KEY`: Django 비밀 키
- `DEBUG`: 개발 모드 여부
- `LLM_PROVIDER`: `mock`(기본값) 또는 `ollama`
- `OLLAMA_BASE_URL`: Ollama 서버 주소, 기본값 `http://localhost:11434`
- `OLLAMA_MODEL`: Ollama 모델명, 기본값 `gemma3:4b`
- `OPENAI_API_KEY`: 향후 OpenAI Provider 확장을 위해 예약된 값이며 현재 사용하지 않음

Ollama를 쓰려면 해당 서버가 실행 중이고 지정한 모델이 내려받아져 있어야 합니다. 심사 시연은 별도 설정 없이 `LLM_PROVIDER=mock`으로 진행할 수 있습니다.

## MVP 범위

회원가입·로그인, 실시간 채팅, OpenAI 연동, RAG는 포함하지 않습니다. 단일 사용자가 설명 기반 학습과 리포트 확인을 끝까지 수행하는 흐름에 집중합니다.

## 향후 확장

- 사용자별 학습 기록과 로그인
- OpenAI 및 추가 LLM Provider
- 방통대 강의자료 기반 단원과 RAG
- 취약 개념 자동 복습, 주간 리포트
- 시험·면접 모드, 음성 입력, 모바일 최적화
