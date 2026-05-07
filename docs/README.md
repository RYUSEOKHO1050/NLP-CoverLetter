# 자소서 검증 시스템

## 프로젝트 목적

자소서 텍스트가 더 이상 신뢰 신호가 되지 않는 환경에서, 지원자의 주장을 Claim 단위로 분해하고, 각 Claim에 대해 즉석 후속 질문(Q1/Q2/Q3)을 통해 해당 주장이 **실제 경험에서 나온 것인지 "검증"**하기 위한 시스템입니다.

## 기술 스택

### Backend Framework
- **FastAPI** - RESTful API 프레임워크
- **Uvicorn** - ASGI 서버
- **SQLAlchemy** - ORM
- **Alembic** - 데이터베이스 마이그레이션
- **Pydantic** - 데이터 검증 및 설정 관리

### 데이터베이스
- **PostgreSQL** - 관계형 데이터베이스
- **FAISS** - 벡터 유사도 검색 (Claim-Answer 유사도 계산)

### 머신러닝/자연어처리
- **Transformers** - Hugging Face Transformers 라이브러리
- **PyTorch** - 딥러닝 프레임워크
- **sentence-transformers** - 문장 임베딩 생성
- **klue/roberta-large** - 한국어 RoBERTa 모델 (Claim 파싱)
- **kss** - 한국어 문장 분할 라이브러리

### LLM (Large Language Model)
- **OpenAI API** - 질문 생성 및 피드백 생성 (GPT-4o-mini)
- **Google Gemini API** - 질문 생성 및 피드백 생성 (A/B 테스트)

### 기타
- **Docker** - 컨테이너화
- **Docker Compose** - 멀티 컨테이너 오케스트레이션

## 주요 기능

- **Claim 파싱**: 자소서 텍스트에서 검증 가능한 주장(Claim) 추출
- **질문 생성**: 각 Claim에 대한 검증 질문(Q1/Q2/Q3) 자동 생성
- **답변 검증**: 단계별 검증을 통한 주장의 신뢰성 평가
- **상세 피드백**: 검증 실패 케이스에 대한 LLM 기반 상세 피드백 생성
- **학습용 데이터 지원**: 학습용 자소서 데이터 저장 및 임베딩 생성

## API 목록

1. `POST /applications` - 지원서 제출 및 Claim 파싱
2. `GET /applications/{application_id}/claims` - Claim 조회
3. `POST /applications/{application_id}/questions` - 질문 생성
4. `GET /applications/{application_id}/questions` - 질문 조회
5. `POST /answers` - 답변 제출
6. `POST /applications/{application_id}/verify` - 검증 실행
7. `GET /applications/{application_id}/result` - 검증 결과 조회
8. `POST /applications/{application_id}/feedback/detailed` - 상세 피드백 생성
9. `GET /health` - 헬스 체크

## 프로젝트 구조

```
khuda-homepage-ai/
├── backend/                          # FastAPI 백엔드 애플리케이션
│   ├── app/
│   │   ├── api/                      # API 엔드포인트
│   │   │   ├── applications.py       # 지원서 관련 API
│   │   │   ├── claims.py             # Claim 조회 API
│   │   │   ├── questions.py          # 질문 생성/조회 API
│   │   │   ├── answers.py            # 답변 제출 API
│   │   │   ├── verification.py       # 검증 실행 API
│   │   │   └── dependencies.py       # 의존성 주입
│   │   ├── core/                     # 핵심 설정
│   │   │   └── config.py             # 환경 변수 및 설정
│   │   ├── db/                       # 데이터베이스 설정
│   │   │   └── base.py               # SQLAlchemy Base
│   │   ├── models/                   # 데이터베이스 모델
│   │   │   ├── application.py        # 지원서 모델
│   │   │   ├── application_text.py   # 지원서 텍스트 모델
│   │   │   ├── claim.py              # Claim 모델
│   │   │   ├── question.py           # 질문 모델
│   │   │   ├── question_set.py       # 질문 세트 모델
│   │   │   ├── answer.py             # 답변 모델
│   │   │   └── verification_result.py # 검증 결과 모델
│   │   ├── schemas/                  # Pydantic 스키마
│   │   ├── services/                 # 비즈니스 로직
│   │   │   ├── claim_parser.py       # Claim 파싱 서비스
│   │   │   ├── question_generator.py # 질문 생성 서비스
│   │   │   ├── verification.py       # 검증 서비스
│   │   │   ├── feedback_generator.py # 피드백 생성 서비스
│   │   │   ├── vector_db.py          # FAISS 벡터 DB 서비스
│   │   │   ├── prompt_manager.py     # 프롬프트 관리 서비스
│   │   │   └── pipeline/             # Claim 파싱 파이프라인
│   │   │       ├── claim_pipeline.py # 메인 파이프라인
│   │   │       ├── encoder.py        # RoBERTa 임베딩
│   │   │       ├── model_scorer.py   # 모델 기반 점수 계산
│   │   │       ├── rule_scorer.py    # 규칙 기반 점수 계산
│   │   │       ├── confidence.py     # 최종 신뢰도 계산
│   │   │       ├── question_processor.py # 문항 처리
│   │   │       ├── sentence_splitter.py  # 문장 분할
│   │   │       ├── span_creator.py       # Span 생성
│   │   │       ├── source_question_estimator.py # 문항 추정
│   │   │       ├── models.py         # 데이터 모델
│   │   │       ├── prototypes/       # 시드 문장 정의
│   │   │       └── rules/            # 규칙 패턴 정의
│   │   ├── prompts/                   # LLM 프롬프트 템플릿
│   │   │   ├── verification_questions/ # 검증 질문 프롬프트
│   │   │   └── feedback/             # 피드백 프롬프트
│   │   ├── utils/                    # 유틸리티 함수
│   │   │   └── uuid.py               # UUID 생성
│   │   └── main.py                   # FastAPI 애플리케이션 진입점
│   ├── migrations/                   # Alembic 마이그레이션
│   │   └── versions/                 # 마이그레이션 버전 파일
│   ├── scripts/                      # 유틸리티 스크립트
│   ├── data/                         # 모델 및 데이터 파일
│   ├── Dockerfile                    # 개발용 Docker 이미지
│   ├── Dockerfile.prod               # 프로덕션용 Docker 이미지
│   ├── requirements.txt              # Python 의존성
│   └── alembic.ini                   # Alembic 설정
├── colab/                            # Google Colab 학습 노트북
│   └── train_roberta_large.ipynb     # RoBERTa 모델 학습
├── data/                             # 학습 및 테스트 데이터
│   ├── training/                     # 학습용 데이터
│   │   └── ground_truth.jsonl        # 정답 데이터셋
│   ├── test/                         # 테스트 데이터
│   │   └── test_data.json            # 테스트용 자소서
│   └── models/                       # 학습된 모델 저장소
│       └── roberta_large_finetuned/  # Fine-tuned RoBERTa 모델
├── docs/                             # 프로젝트 문서
│   ├── README.md                     # 메인 문서 (이 파일)
│   ├── deployment/                   # 배포 가이드
│   │   └── README.md
│   ├── pipeline/                     # 파이프라인 문서
│   │   └── README.md
│   ├── colab/                        # Colab 학습 가이드
│   │   └── README.md
│   ├── prompts/                      # 프롬프트 문서
│   │   └── README.md
│   ├── diagrams/                     # 아키텍처 다이어그램
│   │   ├── infrastructure_architecture.puml
│   │   ├── docker_execution_flow.puml
│   │   ├── sequence_diagram_*.puml
│   │   └── sequence_diagram_detailed.puml
│   └── ROBERTA_AB_TEST_REPORT.md     # 모델 A/B 테스트 리포트
├── docker-compose.yml                # 개발용 Docker Compose
├── docker-compose.prod.yml           # 프로덕션용 Docker Compose
└── .env.example                      # 환경 변수 예시 파일
```

## 개발 환경 설정

### 사전 요구사항

- Docker Engine 20.10 이상
- Docker Compose 2.0 이상

### 빠른 시작

```bash
# 환경 변수 설정
cp .env.example .env.local
# .env.local 파일 편집

# 컨테이너 실행
docker compose up -d

# 헬스 체크
curl http://localhost:8000/health

# API 문서: http://localhost:8000/docs
```

### 데이터베이스 마이그레이션

```bash
docker compose exec backend alembic upgrade head
```

### 학습용 데이터 임베딩 생성

```bash
docker compose exec backend python scripts/generate_embeddings_from_db.py
```

### API 테스트

#### Claim 분류 테스트 (A안)

```bash
python3 -c "import json; data=json.load(open('data/test/test_data.json')); print(json.dumps(data['texts'], ensure_ascii=False))" | \
  curl -X POST "http://localhost:8000/applications/test/classify?rule_weight=0.7&model_weight=0.3" \
    -H "Content-Type: application/json" \
    -d @- | python3 -m json.tool
```

#### 데이터 구조

- **학습용 데이터**: `data/training/ground_truth.jsonl` - 정답 데이터셋 (JSONL 형식)
- **테스트 데이터**: `data/test/test_data.json` - 테스트용 입력 자소서 데이터

## 프로덕션 배포

### AWS 배포

AWS RDS PostgreSQL과 EC2를 사용하여 배포되며, GitHub Actions를 통한 자동 배포가 설정되어 있습니다.

자세한 배포 방법은 [배포 가이드](./deployment/README.md)를 참고하세요.

### 로컬 프로덕션 테스트

```bash
cp .env.example .env
# .env 파일 편집

docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec backend alembic upgrade head
```

## 테스트 기록

### 전체 플로우 테스트

전체 플로우 테스트를 수행했습니다: 지원서 제출 → Claim 파싱 → 질문 생성 → 답변 제출 → 검증 평가

#### 테스트 데이터
- 파일: `data/test/test_data.json`

#### 전체 플로우 테스트 명령어

```bash
# 1. 지원서 제출
APPLICATION_ID=$(curl -s -X POST "http://localhost:8000/applications" \
  -H "Content-Type: application/json" \
  -d @data/test/test_data.json | jq -r '.data.application_id')

# 2. Claim 파싱 대기 (약 15초)
sleep 15

# 3. 질문 생성
curl -X POST "http://localhost:8000/applications/$APPLICATION_ID/questions"

# 4. 질문 조회
curl "http://localhost:8000/applications/$APPLICATION_ID/questions"

# 5. 답변 제출 (각 질문별로)
curl -X POST "http://localhost:8000/answers" \
  -H "Content-Type: application/json" \
  -d '{
    "application_id": "...",
    "claim_id": "...",
    "stage": "Q1",
    "answer_text": "...",
    "time_spent_sec": 120
  }'

# 6. 검증 실행
curl -X POST "http://localhost:8000/applications/$APPLICATION_ID/verify"

# 7. 검증 결과 조회
curl "http://localhost:8000/applications/$APPLICATION_ID/result"
```

## 추가 문서

- [배포 가이드](./deployment/README.md)
- [Claim 파싱 파이프라인](./pipeline/README.md)
- [Colab 학습 가이드](./colab/README.md)
- [프롬프트 문서](./prompts/README.md)
- [RoBERTa 모델 A/B 테스트 리포트](./ROBERTA_AB_TEST_REPORT.md)
- [아키텍처 다이어그램](./diagrams/) - 인프라 아키텍처, 시퀀스 다이어그램, Docker 실행 흐름 등
