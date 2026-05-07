# Claim 파싱 파이프라인 모듈

## 개요

자기소개서 텍스트에서 검증 가능한 Claim을 자동으로 추출하고 분류하는 파이프라인입니다.

**핵심 기능:**
- 텍스트를 의미 있는 단위(Span)로 분할
- 각 Span을 ClaimType과 SubType으로 분류
- 질문 가능성을 점수화하여 최종 Confidence 계산
- Confidence 기준 상위 2개 Claim 반환

**참고:** 이 파이프라인은 Claim 분류 및 점수 계산만 수행합니다. 벡터 DB 저장은 파이프라인 외부(`ClaimParserService`)에서 처리됩니다.

---

## 파이프라인 전체 흐름

```
입력: [(source_question, raw_text), ...]
  ↓
[1단계] 문항 블록 생성 (QuestionProcessor)
  → QuestionBlock 리스트
  ↓
[2단계] 전체 텍스트 생성
  → raw_text (문자 위치 계산용)
  ↓
[3단계] 문장 분할 (SentenceSplitter)
  → SentenceBlock 리스트 (kss 우선, regex fallback)
  ↓
[4단계] Span 생성 (SpanCreator)
  → Span 리스트 (문제-행동-결과 묶기, 맥락 보조)
  ↓
[5단계] Embedding 배치 계산 (Encoder)
  → 모든 Span의 embedding 벡터 (성능 최적화)
  ↓
[6단계] 각 Span 처리 (반복)
  ├─ ClaimType 추론 (ModelScorer)
  ├─ SubType 추론 (ModelScorer)
  ├─ Rule Score 계산 (RuleScorer)
  ├─ Model Score 계산 (ModelScorer)
  ├─ Confidence 계산 (ConfidenceCalculator)
  ├─ SourceQuestion 추정 (SourceQuestionEstimator)
  └─ Claim JSON 생성
  ↓
[7단계] Confidence 기준 정렬 및 필터링
  → 상위 2개 Claim 반환
```

---

## 단계별 상세 설명

### 1단계: 문항 블록 생성 (`QuestionProcessor`)

**입력:** `[(source_question, raw_text), ...]` 튜플 리스트  
**출력:** `QuestionBlock` 리스트

각 문항(Q1, Q2, Q3)을 독립적인 블록으로 분리하고 문자 위치 정보를 계산합니다.

```python
QuestionBlock(
    question_text="Q1.",
    answer_text="지원 동기 텍스트...",
    question_start_char=0,
    question_end_char=3,
    answer_start_char=5,
    answer_end_char=50
)
```

**역할:**
- 문항별 텍스트 분리
- 전체 텍스트 내 문자 위치 추적

---

### 2단계: 전체 텍스트 생성

**입력:** 문항 텍스트 리스트  
**출력:** `raw_text` (하나의 연결된 문자열)

모든 문항을 하나의 텍스트로 결합하여 Span의 문자 위치를 정확히 계산할 수 있도록 합니다.

```
"Q1. 지원 동기 텍스트...

Q2. 어려움 극복 텍스트...

Q3. 프로젝트 경험 텍스트..."
```

---

### 3단계: 문장 분할 (`SentenceSplitter`)

**입력:** `QuestionBlock` 리스트  
**출력:** `(QuestionBlock, sentences)` 튜플 리스트

각 문항의 답변 텍스트를 문장 단위로 분할합니다.

**분할 방식:**
1. **kss 라이브러리 우선 사용** (한국어 문장 분할 전용)
2. **정규표현식 fallback** (kss 실패 시)

**출력 형식:**
```python
[
    (QuestionBlock(...), [
        ("첫 번째 문장.", start_char, end_char),
        ("두 번째 문장.", start_char, end_char),
        ...
    ]),
    ...
]
```

**특징:**
- 원문의 문자 시퀀스 보존
- 각 문장의 정확한 문자 위치 추적

---

### 4단계: Span 생성 (`SpanCreator`)

**입력:** 문장 블록 리스트  
**출력:** `Span` 리스트

문장들을 의미 있는 단위로 묶어 Span을 생성합니다.

**묶기 규칙:**

1. **문제-행동-결과 패턴**
   - 이전 문장: 문제 키워드 (문제, 이슈, 과제, 어려움 등)
   - 현재 문장: 행동 키워드 (개발, 구현, 해결 등) 또는 결과 키워드 (결과, 성과, 향상 등)
   - → 두 문장을 하나의 Span으로 묶음

2. **맥락 보조 키워드**
   - 현재 문장에 "그때", "이를 통해", "이러한", "이후", "그 결과" 등 포함
   - → 이전 문장과 함께 묶어 맥락 보완

3. **링크/자료 제시 문장**
   - 링크나 첨부 파일을 제시하는 문장
   - → 앞/뒤 문장과 함께 묶기 (최대 3문장)

**출력 형식:**
```python
Span(
    span_id="span_0",
    span_text="문제 상황이 발생했습니다. 이를 해결하기 위해...",
    start_char=10,
    end_char=50,
    question_block_index=0,
    sentences=[...]
)
```

---

### 5단계: Embedding 배치 계산 (`Encoder`)

**입력:** 모든 Span 텍스트 리스트  
**출력:** Embedding 벡터 배치

**모델:** KLUE RoBERTa Large  
**방식:** CLS 토큰 embedding 사용  
**최적화:** 모든 Span을 한 번에 배치 처리 (개별 계산보다 빠름)

**싱글톤 패턴:** 모델을 한 번만 로드하여 재사용

---

### 6단계: 각 Span 처리 (반복)

각 Span에 대해 다음 작업을 수행합니다:

#### 6-1. ClaimType 추론 (`ModelScorer`)

**방식:** Prototype Similarity (시드 문장과의 유사도)

**과정:**
1. Span embedding과 각 ClaimType의 시드 문장 embedding 비교
2. Top-K 유사도 평균 계산 (상위 3개 시드의 평균)
3. 점수 보정: 0.7 미만은 0점 처리
4. 어미 필터링: 미래시제/포부형 어미 포함 시 0점

**출력:** `{ClaimType: score}` 딕셔너리

**ClaimType 종류:**
- `CAPABILITY`: 능력/역량
- `EXPERIENCE`: 경험
- `ACHIEVEMENT`: 성과/성취

---

#### 6-2. SubType 추론 (`ModelScorer`)

**방식:** ClaimType과 동일 (Prototype Similarity)

**출력:** `{ClaimSubType: score}` 딕셔너리

**SubType 종류:**
- `PROBLEM`: 문제 상황
- `ACTION`: 행동/조치
- `RESULT`: 결과/성과
- `MIXED`: 혼합 (다른 타입들의 평균으로 근사)

---

#### 6-3. Rule Score 계산 (`RuleScorer`)

**목적:** Span의 질문 가능성을 수치화

**평가 기준 (총 1.0점):**

1. **구조 일관성 (0.35점)**
   - PROBLEM, ACTION, RESULT 키워드 중 2개 이상 발견

2. **구체성 및 경계 (0.30점)**
   - ACTION 또는 ROLE 관련 키워드 발견

3. **검증 가능성 (0.35점)**
   - 숫자, 퍼센트, 기간, 산출물 중 하나라도 발견

**필터링:**
- **미래시제 어미** ("싶습니다", "하겠습니다" 등) 포함 시 → **0점**
- **포부형 어미** ("느꼈습니다", "배웠습니다" 등) 포함 시 → **-0.5점 감점**

**출력:** `rule_score` (0~1)

---

#### 6-4. Model Score 계산 (`ModelScorer`)

**방식:**
```python
model_score = (claim_type_max + sub_type_max) / 2.0
```

- `claim_type_max`: ClaimType 점수 중 최대값
- `sub_type_max`: SubType 점수 중 최대값

**출력:** `model_score` (0~1)

---

#### 6-5. Confidence 계산 (`ConfidenceCalculator`)

**목적:** Rule Score와 Model Score를 결합하여 최종 신뢰도 계산

**가중치:**
- `rule_score`: 70%
- `model_score`: 30%

**Gated Logic:**
- `rule_score`가 0이면 → 최종 `confidence`도 0

**계산식:**
```python
confidence = 0.7 * rule_score + 0.3 * model_score
```

**출력:** `confidence` (0~1)

---

#### 6-6. SourceQuestion 추정 (`SourceQuestionEstimator`)

**목적:** Span이 어떤 문항(Q1/Q2/Q3)에서 나왔는지 확률 추정

**방식:**
- 키워드 기반 점수 계산
- 문항 블록 정보 활용 (있는 경우 가중치 추가)
- 확률 분포로 정규화

**출력:** `SourceQuestionProb(Q1, Q2, Q3)`

---

#### 6-7. Claim JSON 생성

**출력 형식:**
```python
{
    'span_id': 'span_0',
    'raw_text': 'Span 텍스트...',
    'claim_type': ClaimType.CAPABILITY,
    'sub_type': ClaimSubType.ACTION,
    'start_char': 10,
    'end_char': 50,
    'source_question': SourceQuestion.Q1,
    'confidence': 0.85,
    'rule_score': 0.80,
    'model_score': 0.90,
    'claim_type_scores': {...},
    'sub_type_scores': {...},
    'source_question_prob': {...}
}
```

---

### 7단계: Confidence 기준 정렬 및 필터링

**과정:**
1. 모든 Claim을 `confidence` 기준 내림차순 정렬
2. 상위 2개만 선택하여 반환

**최종 출력:** `List[Dict]` (상위 2개 Claim)

---

## 모듈 구조

```
pipeline/
├── __init__.py                      # ClaimPipeline export
├── claim_pipeline.py                # 메인 파이프라인 (전체 흐름 통합)
│
├── question_processor.py            # [1단계] 문항 블록 생성
├── sentence_splitter.py             # [3단계] 문장 분할
├── span_creator.py                  # [4단계] Span 생성
│
├── encoder.py                       # [5단계] Embedding 계산 (RoBERTa)
├── model_scorer.py                  # [6-1, 6-2, 6-4] ClaimType/SubType 추론, Model Score
├── rule_scorer.py                   # [6-3] Rule Score 계산
├── confidence.py                    # [6-5] Confidence 계산
├── source_question_estimator.py     # [6-6] SourceQuestion 추정
│
├── models.py                        # 데이터 모델 (QuestionBlock, Span, SourceQuestionProb)
│
├── prototypes/                      # 시드 문장 정의
│   ├── __init__.py                  # PrototypeSeeds 클래스
│   └── seeds.py                     # 시드 문장 데이터 (타입당 3~6개)
│
└── rules/                           # Rule 패턴 정의
    ├── __init__.py                  # 패턴 export
    └── patterns.py                  # 정규표현식 패턴 (PROBLEM, ACTION, RESULT, ROLE, NUM, PCT, TIME, ARTIFACT 등)
```

---

## 사용 방법

### 파이프라인 직접 사용

```python
from app.services.pipeline import ClaimPipeline

pipeline = ClaimPipeline()

# 텍스트 리스트: (source_question, raw_text) 튜플
texts = [
    ("Q1", "지원 동기 텍스트..."),
    ("Q2", "어려움 극복 텍스트..."),
    ("Q3", "프로젝트 경험 텍스트...")
]

# 파이프라인 실행
claims = pipeline.process_from_texts(texts)

# 결과: confidence 기준 상위 2개 Claim 리스트
for claim in claims:
    print(f"Claim Type: {claim['claim_type']}")
    print(f"Sub Type: {claim['sub_type']}")
    print(f"Confidence: {claim['confidence']}")
    print(f"Rule Score: {claim['rule_score']}")
    print(f"Model Score: {claim['model_score']}")
```

### ClaimParserService를 통한 사용 (벡터 DB 저장 포함)

```python
from app.services.claim_parser import ClaimParserService

service = ClaimParserService(db=db_session)

# 파이프라인 실행 + PostgreSQL 및 Vector DB 저장
claims = await service.parse_claims(
    application_id="app_123",
    texts=[...]
)

# Vector DB에 Claim embedding이 자동으로 저장됨
```

---

## 주요 알고리즘 및 개선 사항

### Model Score (Prototype Similarity)

**개선 사항:**
- **시드 다변화**: 타입당 5~8개 시드 문장 (기존 2~3개)
- **Top-K 평균**: 상위 3개 시드의 유사도 평균 사용 (기존 Max 방식)
- **점수 보정**: 0.7 미만은 0점 처리하여 변별력 향상
- **어미 필터링**: 미래시제/포부형 문장 완벽 제거

**시드 문장 예시:**
```python
# CAPABILITY 타입 시드
[
    "프로젝트에서 백엔드 API를 설계하고 구현했습니다.",
    "데이터베이스 최적화를 통해 쿼리 성능을 개선했습니다.",
    ...
]
```

### Rule Score (질문 가능성 평가)

**3가지 평가 기준:**
1. **구조 일관성 (0.35점)**: PROBLEM, ACTION, RESULT 중 2개 이상 발견
2. **구체성 및 경계 (0.30점)**: ACTION 또는 ROLE 관련 키워드 발견
3. **검증 가능성 (0.35점)**: 숫자, 퍼센트, 기간, 산출물 중 하나라도 발견

**필터링:**
- **미래시제 필터링**: "싶습니다", "하겠습니다" 등 0점 처리
- **포부형 감점**: "느꼈습니다", "배웠습니다" 등 약한 감점 (-0.5점)

### Confidence (최종 신뢰도)

**가중치 조정:**
- `rule_score`: 70% (기존 50%)
- `model_score`: 30% (기존 50%)

**Gated Logic:**
- `rule_score`가 0이면 → 최종 `confidence`도 0
- Rule 기반 필터링을 우선시하여 검증 가능한 Claim만 선택

---

## 벡터 DB 사용

파이프라인 자체는 벡터 DB를 사용하지 않지만, `ClaimParserService`를 통해 파이프라인 결과를 저장할 때 벡터 DB에 Claim embedding이 저장됩니다.

**역할 분리:**
- **파이프라인**: Claim 분류 및 점수 계산만 수행 (벡터 DB 독립적)
- **ClaimParserService**: 파이프라인 결과를 PostgreSQL과 Vector DB에 저장
- **검증 단계**: Vector DB를 사용하여 Claim과 Answer 간 유사도 계산

---

## 성능 최적화

1. **Embedding 배치 처리**: 모든 Span의 embedding을 한 번에 계산
2. **시드 Embedding 캐싱**: 초기화 시 모든 시드 문장의 embedding을 미리 계산하여 캐싱
3. **싱글톤 패턴**: Encoder, ModelScorer, ConfidenceCalculator를 싱글톤으로 관리하여 모델 재사용

---

## 데이터 모델

### QuestionBlock
```python
@dataclass
class QuestionBlock:
    question_text: str              # "Q1."
    answer_text: str                # 문항 답변 텍스트
    question_start_char: int        # 질문 시작 위치
    question_end_char: int          # 질문 끝 위치
    answer_start_char: int         # 답변 시작 위치
    answer_end_char: int           # 답변 끝 위치
```

### Span
```python
@dataclass
class Span:
    span_id: str                    # "span_0"
    span_text: str                  # Span 텍스트 (여러 문장 결합)
    start_char: int                 # 시작 문자 위치
    end_char: int                   # 끝 문자 위치
    question_block_index: int       # 소속 문항 인덱스
    sentences: List[Tuple]          # 문장 리스트 (텍스트, 시작, 끝)
```

### SourceQuestionProb
```python
@dataclass
class SourceQuestionProb:
    Q1: float                       # Q1에서 나왔을 확률
    Q2: float                       # Q2에서 나왔을 확률
    Q3: float                       # Q3에서 나왔을 확률
```
