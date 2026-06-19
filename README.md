# 티치미 (TeachMe)

> 내가 가르치며 배우는 AI 학생

티치미는 사용자가 AI 학생에게 개념을 설명하고, 학생의 질문에 답하며 자신의 이해도를 점검하는 웹 서비스입니다. AI는 정답을 길게 알려주는 튜터가 아니라, 사용자의 설명을 듣고 더 깊은 설명을 요청하는 학생 역할을 합니다.

## 무엇을 할 수 있나요?

- 이산수학, Java, 자료구조의 단원을 골라 학습 세션을 시작합니다.
- AI 학생에게 개념을 설명하면 학생이 요약과 질문으로 응답합니다.
- 학습 종료 시 개념 정확도, 설명 명확성, 논리성, 예시 활용도, 질문 대응력 점수를 확인합니다.
- 강점, 부족한 부분, 오개념 위험도, 다음 복습 추천을 리포트로 확인합니다.
- 이전 학습 세션과 완료된 리포트를 다시 열어볼 수 있습니다.

## 빠른 시작: 심사용 Mock 모드

Mock 모드는 API 키나 Ollama 설치 없이 전체 학습 흐름을 시연할 수 있는 기본 모드입니다.

### 준비물

- Python 3.11 이상
- [uv](https://docs.astral.sh/uv/)

### 실행

프로젝트 루트에서 아래 명령을 순서대로 실행합니다.

```bash
# 1. 환경변수 파일 생성. 기본값은 Mock 모드입니다.
cp .env.example .env

# 2. 의존성 설치 및 가상환경 생성
uv sync

# 3. 데이터베이스 테이블 생성
uv run python manage.py migrate

# 4. 과목과 단원 초기 데이터 생성
uv run python manage.py seed_learning_data

# 5. 개발 서버 실행
uv run python manage.py runserver
```

브라우저에서 `http://127.0.0.1:8000/`을 엽니다.

## 시연 흐름

1. 메인 화면에서 **학습 시작하기**를 누릅니다.
2. 과목과 단원을 선택합니다. 예: `자료구조` → `스택`.
3. AI 학생의 첫 메시지에 맞춰 개념을 자신의 말로 설명합니다.
4. AI 학생의 질문에 답하거나 예시를 추가합니다.
5. **설명 완료 / 학습 종료**를 눌러 리포트를 생성합니다.
6. 점수, 강점, 부족한 부분, 오개념 위험도, 복습 추천을 확인합니다.
7. 상단의 **지난 학습**에서 완료된 리포트와 진행 중인 세션을 다시 엽니다.

초기 데이터는 다음과 같습니다.

| 과목 | 단원 |
| --- | --- |
| 이산수학 | 명제논리, 집합, 관계, 그래프 |
| Java | 클래스와 객체, 상속, 인터페이스, 예외처리 |
| 자료구조 | 스택, 큐, 트리, 그래프 |

`seed_learning_data`는 여러 번 실행해도 같은 과목과 단원을 중복 생성하지 않습니다.

## 강의록 PDF 준비

과목별 강의록 PDF는 아래 경로에 넣습니다. PDF 원본은 Git에 커밋되지 않습니다.

```text
data/lecture_notes/
├── discrete-mathematics/  # 이산수학
├── java/                  # Java
└── understanding-korean-history/  # 한국사의 이해
```

예를 들어 한국사 강의록은 `data/lecture_notes/understanding-korean-history/01-lecture.pdf`에 넣습니다. 파일을 넣은 뒤에는 텍스트를 추출하고 현재 단원과 관련된 부분만 Ollama에 전달하는 연동 기능을 추가합니다.

PDF를 추가하거나 교체한 뒤에는 아래 명령으로 SQLite 강의록 색인을 갱신합니다. 이미지 기반 PDF는 로컬 Tesseract OCR을 사용합니다.

```bash
uv run python manage.py seed_learning_data
uv run python manage.py index_lecture_notes
```

특정 PDF만 다시 색인하려면 `--file`에 `data/lecture_notes` 기준 경로를 넣습니다.

```bash
uv run python manage.py index_lecture_notes --file understanding-korean-history/강의록_한국사의이해_1강.pdf
```

## LLM 설정

`.env.example`을 `.env`로 복사한 뒤 필요한 값을 수정합니다. `.env`는 Git에 포함되지 않습니다.

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | `change-me` | Django 비밀 키입니다. 배포 환경에서는 반드시 변경합니다. |
| `DEBUG` | `True` | 개발 모드 활성화 여부입니다. |
| `LLM_PROVIDER` | `mock` | `mock` 또는 `ollama`를 선택합니다. |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama 서버 주소입니다. |
| `OLLAMA_MODEL` | `gemma3:4b` | 사용할 Ollama 모델명입니다. |
| `OPENAI_API_KEY` | 빈 값 | 향후 OpenAI Provider 확장을 위해 예약된 값이며 현재는 사용하지 않습니다. |

### Mock Provider

`LLM_PROVIDER=mock`이 기본값입니다. 사용자 메시지와 단원명을 바탕으로 학생 역할의 질문을 만들며, API 키 없이 리포트까지 생성합니다. 경진대회 시연은 이 모드로 바로 진행할 수 있습니다.

### Ollama Provider

로컬 LLM을 사용하려면 Ollama 서버를 실행하고 모델을 내려받습니다.

```bash
ollama pull gemma3:4b
ollama serve
```

그 다음 `.env`의 값을 아래처럼 바꾸고 Django 서버를 다시 시작합니다.

```dotenv
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=gemma3:4b
```

Ollama는 학생 응답을 생성하고, 학습 종료 시 JSON 형식의 리포트를 생성합니다. 서버가 실행 중이지 않거나 모델이 없다면 티치미는 오류 메시지를 표시하고 세션을 완료하지 않습니다.

## 개발과 테스트

```bash
# 자동 테스트 실행
uv run python manage.py test

# Django 설정과 모델 검사
uv run python manage.py check

# 관리자 계정 생성 후 /admin/에서 학습 데이터를 확인
uv run python manage.py createsuperuser
```

테스트는 Mock Provider를 사용해 세션 생성, 메시지 응답, 리포트 생성, 완료 세션 보호, 시드 명령 중복 실행을 확인합니다.

## 프로젝트 구조

```text
config/                 Django 설정과 최상위 URL
learning/
  llm/                  Mock/Ollama Provider와 프롬프트
  management/commands/  seed_learning_data 명령
  templates/learning/   화면 템플릿
  models.py             학습 데이터 모델
  services.py           세션·메시지·리포트 비즈니스 로직
  views.py              HTTP 요청 처리
static/css/style.css    단일 UI 스타일시트
```

## 문제 해결

### 과목 목록이 비어 있습니다

초기 데이터를 생성하지 않은 경우입니다. 아래 명령을 실행한 뒤 페이지를 새로고침합니다.

```bash
uv run python manage.py seed_learning_data
```

### Ollama 연결 오류가 표시됩니다

Mock 모드로 시연하려면 `.env`에서 `LLM_PROVIDER=mock`으로 변경합니다. Ollama 모드라면 `ollama serve`가 실행 중인지, `OLLAMA_MODEL`에 지정한 모델이 설치됐는지 확인합니다.

### 데이터를 처음부터 다시 시작하고 싶습니다

개발 환경에서만 서버를 멈춘 뒤 `db.sqlite3`을 삭제하고 `migrate`, `seed_learning_data` 순서로 다시 실행합니다. 기존 학습 기록도 함께 삭제됩니다.

## MVP 범위와 향후 확장

이번 MVP는 단일 사용자 기준의 설명 기반 학습과 리포트 확인에 집중합니다. 회원가입·로그인, 실시간 채팅, OpenAI 연동, RAG는 포함하지 않습니다.

향후에는 사용자별 학습 기록, OpenAI 및 추가 LLM Provider, 방통대 강의자료 기반 RAG, 취약 개념 자동 복습, 주간 리포트, 시험·면접 모드, 음성 입력, 모바일 최적화를 추가할 수 있습니다.
