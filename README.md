# 티치미 (TeachMe)

> 내가 가르치며 배우는 AI 학생

티치미는 사용자가 AI에게 답을 받는 것이 아니라, AI 학생에게 개념을 설명하며 자신의 이해도를 점검하는 학습 웹 서비스입니다. AI 학생은 정답을 먼저 알려주는 튜터가 아니라, 사용자의 설명을 듣고 요약하거나 추가 질문을 던지는 학습 상대 역할을 합니다.

## 작품 개요

대부분의 학습 서비스는 강의, 문제 풀이, AI 답변처럼 지식을 외부에서 사용자에게 전달하는 방식에 집중합니다. 하지만 실제로 어떤 개념을 이해했는지는 그 개념을 자신의 말로 설명할 수 있을 때 더 분명하게 확인할 수 있습니다.

티치미는 "다른 사람을 가르쳐 보며 배운다"는 방식에 착안했습니다. 사용자는 선택한 주제를 AI 학생에게 설명하고, AI 학생은 설명을 듣고 더 구체적인 질문을 합니다. 학습이 끝나면 대화 내용을 바탕으로 개념 정확도, 설명 명확성, 논리성, 예시 활용도를 평가한 학습 리포트를 제공합니다.

## 핵심 기능

- 이산수학, Java 단원을 선택해 학습 세션을 시작합니다.
- 사용자가 AI 학생에게 개념을 설명하면 AI 학생이 요약과 질문으로 응답합니다.
- WebSocket 기반 채팅으로 새 메시지를 즉시 표시합니다.
- 강의록 PDF를 텍스트로 색인하고, 임베딩 검색으로 관련 자료를 찾아 LLM 프롬프트에 제공합니다.
- 학습 종료 시 개념 정확도, 설명 명확성, 논리성, 예시 활용도 점수를 확인합니다.
- 강점, 부족한 부분, 누락된 핵심 개념, 오개념 위험도, 다음 학습 질문을 리포트로 확인합니다.
- 지난 학습 세션과 완료된 리포트를 다시 열어볼 수 있습니다.

## 제출 전 준비

제출 파일에는 소스 코드와 발표자료가 포함됩니다. PDF 강의록 원본과 로컬 DB는 Git에 포함하지 않습니다.

제출 전 확인할 것:

```bash
uv run python manage.py check
uv run python manage.py test
```

현재 발표자료는 아래 경로에 있습니다.

```text
presentation/
├── TeachMe_교내_소프트웨어_경진대회_발표자료.pptx
├── TeachMe_발표대본.md
└── generate_teachme_contest_ppt.py
```

## 빠른 시작: 안정 시연 Mock 모드

Mock 모드는 API 키, 인터넷, Ollama 설치 없이 전체 학습 흐름을 시연할 수 있는 모드입니다. 심사장 환경이 불안정하면 이 모드를 사용합니다.

### 준비물

- Python 3.11 이상
- [uv](https://docs.astral.sh/uv/)

### 실행 순서

```bash
# 1. 프로젝트 폴더로 이동
cd teachme

# 2. 환경변수 파일 생성
cp .env.example .env

# 3. 기본값이 mock인지 확인
# .env 안의 LLM_PROVIDER=mock

# 4. 의존성 설치
uv sync

# 5. 데이터베이스 준비
uv run python manage.py migrate
uv run python manage.py seed_learning_data

# 6. PDF 자료 백그라운드 처리자 실행 (별도 터미널)
uv run python manage.py qcluster

# 7. 서버 실행
uv run python manage.py runserver
```

`qcluster`는 업로드된 PDF를 파싱하고 임베딩하는 DB 기반 백그라운드 작업자입니다. 이 프로세스가 실행 중이지 않으면 자료는 `처리 중` 상태에 머물며 학습에 사용되지 않습니다. 현재는 Redis 없이 시작할 수 있도록 Django Q2의 ORM 큐를 사용합니다.

브라우저에서 아래 주소를 엽니다.

```text
http://127.0.0.1:8000/
```

## 보안 환경 설정과 launchd 운영

기본 환경은 `TEACHME_ENV=development`입니다. `.env.example`의 값은 로컬 Mock 시연 전용이며, `127.0.0.1`에서만 실행합니다. 이 설정은 외부 공개용이 아닙니다.

production은 TLS가 종료되는 실제 배포 환경에서만 `TEACHME_ENV=production`으로 명시합니다. 다음 값은 모두 필수이며, 하나라도 빠지거나 `DEBUG=True`이면 Django가 시작 전에 실패합니다.

```dotenv
TEACHME_ENV=production
DJANGO_SECRET_KEY=<새로 생성한_긴_무작위_비밀키>
DEBUG=False
ALLOWED_HOSTS=teachme.example.com
CSRF_TRUSTED_ORIGINS=https://teachme.example.com
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_HOST_USER=<SMTP_사용자>
EMAIL_HOST_PASSWORD=<SMTP_비밀번호>
EMAIL_USE_TLS=True
EMAIL_TIMEOUT=10
DEFAULT_FROM_EMAIL=TeachMe <noreply@teachme.example.com>
```

비밀 키와 SMTP 비밀번호는 로컬에서 생성하거나 이메일 제공자의 비밀 관리 수단에만 저장합니다. 실제 키를 문서·Git·채팅에 넣지 마십시오. 개발 기본값인 `console.EmailBackend`는 터미널에만 메일을 출력하므로, 회원가입 이메일 인증을 공개 운영하려면 반드시 SMTP 또는 동등한 실제 메일 제공자를 설정해야 합니다.

```bash
uv run python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

production에서는 보안 쿠키, HTTPS 리디렉션, HSTS가 자동으로 활성화되므로 TLS 없이 실행하면 안 됩니다. 설정 검증은 다음처럼 합니다.

```bash
uv run python manage.py check --deploy
```

production은 TLS 종료를 맡는 **신뢰할 수 있는 프록시** 뒤에서만 운영합니다. 이때 Django는 production에서만 `X-Forwarded-Proto: https`를 HTTPS 신호로 신뢰해 리디렉션 루프를 방지합니다. 프록시를 우회해 앱에 직접 접근할 수 있거나 해당 헤더를 외부 사용자가 주입할 수 있는 구성에서는 사용하면 안 됩니다.

launchd plist는 로그인 또는 로드만으로 Django/ngrok/Ollama를 실행하지 않습니다. Django를 명시적으로 실행하는 방법과 해제 방법은 [ops/launchd/README.md](ops/launchd/README.md)를 참고하세요. ngrok plist는 애플리케이션 수준의 인증(authentication)과 리소스 소유권(ownership) 제어가 구현될 때까지 의도적으로 비활성화되어 있으며, 공개 URL을 제공하지 않습니다. Ollama plist도 수동 전용입니다.

## 실제 AI 시연: Ollama 모드

맥미니에서 실제 모델로 시연하려면 Ollama를 사용합니다. 발표 안정성을 위해 실제 AI 모드와 Mock 모드를 모두 준비해 두는 것을 권장합니다.

### Ollama 모델 준비

```bash
ollama serve
ollama pull gemma4:e4b
ollama pull nomic-embed-text
```

`gemma4:e4b`는 학생 응답과 리포트 생성을 담당하고, `nomic-embed-text`는 강의록 검색용 임베딩을 생성합니다.

### .env 설정

```dotenv
DJANGO_SECRET_KEY=change-me
DEBUG=True
LLM_PROVIDER=ollama
OPENAI_API_KEY=
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=gemma4:e4b
OLLAMA_EMBEDDING_MODEL=nomic-embed-text
```

### 실행 순서

```bash
cd teachme
uv sync
uv run python manage.py migrate
uv run python manage.py seed_learning_data
uv run python manage.py runserver
```

Ollama 응답이 느리거나 오류가 나면 `.env`에서 아래처럼 바꾼 뒤 서버를 다시 시작하면 됩니다.

```dotenv
LLM_PROVIDER=mock
```

## 강의록 PDF와 임베딩 준비

강의록 PDF 원본은 Git에 커밋하지 않습니다. 로컬에서만 아래 경로에 넣습니다.

```text
data/lecture_notes/
├── discrete-mathematics/  # 이산수학
└── java/                  # Java
```

PDF를 추가하거나 교체한 뒤에는 색인과 임베딩을 갱신합니다.

```bash
uv run python manage.py seed_learning_data
uv run python manage.py index_lecture_notes
uv run python manage.py embed_lecture_chunks
```

특정 PDF만 다시 색인하려면 `--file`에 `data/lecture_notes` 기준 상대 경로를 넣습니다.

```bash
uv run python manage.py index_lecture_notes --file java/01-class-object.pdf
uv run python manage.py embed_lecture_chunks
```

텍스트 색인만 갱신하고 임베딩을 나중에 만들려면:

```bash
uv run python manage.py index_lecture_notes --skip-embeddings
uv run python manage.py embed_lecture_chunks
```

이미 임베딩이 있는 조각까지 다시 생성하려면:

```bash
uv run python manage.py embed_lecture_chunks --refresh
```

## 시연 흐름

1. 메인 화면에서 **학습 시작하기**를 누릅니다.
2. 과목과 단원을 선택합니다. 추천: `Java` → `클래스와 객체`, 또는 `이산수학` → `그래프`.
3. AI 학생의 첫 메시지에 맞춰 개념을 자신의 말로 설명합니다.
4. AI 학생의 질문에 답하거나 예시를 추가합니다.
5. **설명 완료 / 학습 종료**를 눌러 리포트를 생성합니다.
6. 점수, 강점, 부족한 부분, 누락된 핵심 개념, 오개념 위험도, 다음 학습 질문을 확인합니다.
7. 상단의 **지난 학습**에서 완료된 리포트와 진행 중인 세션을 다시 엽니다.

초기 데이터는 다음과 같습니다.

| 과목 | 단원 |
| --- | --- |
| 이산수학 | 명제논리, 집합, 관계, 그래프 |
| Java | 클래스와 객체, 상속, 인터페이스, 예외처리 |

`seed_learning_data`는 여러 번 실행해도 같은 과목과 단원을 중복 생성하지 않습니다.

## LLM 설정값

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | `change-me` | Django 비밀 키입니다. 배포 환경에서는 반드시 변경합니다. |
| `DEBUG` | `True` | 개발 모드 활성화 여부입니다. |
| `LLM_PROVIDER` | `mock` | `mock` 또는 `ollama`를 선택합니다. |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama 서버 주소입니다. |
| `OLLAMA_MODEL` | `gemma3:4b` | 학생 응답과 리포트 생성에 사용할 Ollama 모델입니다. |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | 강의록 임베딩 검색에 사용할 Ollama 모델입니다. |
| `OPENAI_API_KEY` | 빈 값 | 향후 OpenAI Provider 확장을 위해 예약된 값이며 현재는 사용하지 않습니다. |

## 개발과 테스트

```bash
# 자동 테스트 실행
uv run python manage.py test

# Django 설정과 모델 검사
uv run python manage.py check

# 관리자 계정 생성 후 /admin/에서 학습 데이터를 확인
uv run python manage.py createsuperuser
```

테스트는 Mock Provider를 사용해 세션 생성, 메시지 응답, 리포트 생성, 완료 세션 보호, 강의록 검색, 리포트 점수 정규화, 시드 명령 중복 실행을 확인합니다.

## 프로젝트 구조

```text
config/                 Django 설정, URL, ASGI 설정
learning/
  llm/                  Mock/Ollama Provider와 프롬프트
  management/commands/  데이터 시드, PDF 색인, 임베딩 생성 명령
  templates/learning/   화면 템플릿
  consumers.py          WebSocket 채팅 Consumer
  embeddings.py         Ollama 임베딩 생성과 유사도 계산
  lecture_notes.py      강의록 컨텍스트 검색
  models.py             학습 데이터 모델
  rubrics.py            과목/단원별 평가 루브릭
  services.py           세션·메시지·리포트 비즈니스 로직
  views.py              HTTP 요청 처리
static/css/style.css    단일 UI 스타일시트
presentation/           발표자료와 발표대본
```

## 문제 해결

### 과목 목록이 비어 있습니다

초기 데이터를 생성하지 않은 경우입니다.

```bash
uv run python manage.py seed_learning_data
```

### Ollama 연결 오류가 표시됩니다

Ollama 모드라면 서버와 모델을 확인합니다.

```bash
ollama serve
ollama list
```

발표 중 오류가 계속되면 `.env`에서 `LLM_PROVIDER=mock`으로 바꾸고 Django 서버를 다시 시작합니다.

### 리포트 생성이 느립니다

실제 Ollama 모델을 사용할 때 첫 응답은 모델 로딩 때문에 느릴 수 있습니다. 발표 직전에 한 번 미리 대화를 보내 모델을 warm-up 해두는 것을 권장합니다.

### 임베딩할 강의록 조각이 0개라고 나옵니다

이미 모든 강의록 조각에 임베딩이 저장된 상태입니다. 강제로 다시 만들려면:

```bash
uv run python manage.py embed_lecture_chunks --refresh
```

### 데이터를 처음부터 다시 시작하고 싶습니다

개발 환경에서만 서버를 멈춘 뒤 `db.sqlite3`을 삭제하고 아래 순서로 다시 실행합니다.

```bash
uv run python manage.py migrate
uv run python manage.py seed_learning_data
uv run python manage.py index_lecture_notes
uv run python manage.py embed_lecture_chunks
```

기존 학습 기록도 함께 삭제됩니다.

## 현재 범위와 향후 확장

현재 범위는 단일 사용자 기준의 설명 기반 학습, AI 학생 질의응답, 강의록 임베딩 검색, 리포트 확인입니다. 회원가입·로그인, OpenAI Provider, 리포트 기반 복습 세션, 사용자별 장기 학습 분석은 아직 포함하지 않습니다.

향후에는 리포트 기반 추가 질답, 취약 개념 자동 복습, 주간 리포트, 시험·면접 모드, 음성 입력, 모바일 최적화를 추가할 수 있습니다.
