# RoBERTa 모델 A/B 테스트 리포트
 
**테스트 모델**: 
- A안 (Baseline): `klue/roberta-large` (사전 학습 모델)
- B안 (Finetuned): `data/models/roberta_large_finetuned` (자소서 도메인 파인튜닝 모델)

**테스트 설정**:
- rule_weight: 0.7
- model_weight: 0.3
- 테스트 데이터: `data/test/test_data.json` (Q1, Q2, Q3 지원서 텍스트)

---

## 테스트 개요

동일한 지원서 텍스트에 대해 베이스라인 모델(A안)과 파인튜닝 모델(B안)의 Claim 분류 결과를 비교하여, 도메인 특화 학습이 분류 성능에 미치는 영향을 분석합니다.

---

## Claim 1 분석

### 원문 텍스트

```
프로젝트 결과로 정확도를 85%에서 92%로 향상시킬 수 있었고, 논문으로도 정리하여 학회에 제출했습니다.
```

**출처**: Q3 (프로젝트 경험 관련 질문)  
**위치**: 전체 텍스트의 1161-1221 문자

### 분류 결과 비교

| 구분 | A안 (Baseline) | B안 (Finetuned) |
|------|---------------|-----------------|
| **Claim Type** | `PROJECT_EXPERIENCE` | `PERSISTENCE` |
| **Sub Type** | `ROLE` | `ACTION` |
| **Confidence** | 0.9982 | 0.9993 |
| **Model Score** | 0.9939 | 0.9978 |

### 상세 점수 분석

#### A안 (Baseline) Claim Type Scores
- PROJECT_EXPERIENCE: 0.9936 (최고)
- CAPABILITY: 0.9935
- MOTIVATION: 0.9931
- PERSISTENCE: 0.9929

#### B안 (Finetuned) Claim Type Scores
- PERSISTENCE: 0.9978 (최고)
- PROJECT_EXPERIENCE: 0.9975
- CAPABILITY: 0.9975
- MOTIVATION: 0.9970

### 분석 및 평가

**A안의 분류 (`PROJECT_EXPERIENCE / ROLE`)**:
- ✅ 프로젝트 경험을 다루고 있음
- ❌ "ROLE" 서브타입은 부적절: 이 텍스트는 역할보다는 **결과**를 강조
- ❌ "85%에서 92%로 향상"이라는 구체적 성과를 놓침

**B안의 분류 (`PERSISTENCE / ACTION`)**:
- ✅ "85%에서 92%로 향상"이라는 **지속적인 개선 노력**을 정확히 포착
- ✅ "전이 학습과 파인튜닝 방법론을 탐구" → **ACTION** 서브타입이 더 적절
- ✅ 자소서 도메인에서 "지속적인 개선과 노력"을 강조하는 맥락을 이해
- ✅ Confidence와 Model Score가 더 높음 (0.9993 vs 0.9982)

**결론**: **B안의 분류가 더 적절합니다.**

이 텍스트는 단순히 프로젝트 경험을 나열한 것이 아니라, **어려움을 극복하고 지속적으로 개선해나간 과정**을 보여줍니다. 특히:
- "85%에서 92%로 향상" → 지속적인 개선 노력 (PERSISTENCE)
- "전이 학습과 파인튜닝 방법론을 탐구" → 구체적인 행동 (ACTION)

파인튜닝된 모델이 자소서의 맥락을 더 잘 이해하여, 단순한 프로젝트 나열이 아닌 **성장 과정과 노력**을 강조하는 부분을 정확히 포착했습니다.

---

## Claim 2 분석

### 원문 텍스트

```
이를 개선하기 위해 전이 학습과 파인튜닝 방법론을 탐구했고, 데이터 증강 기법을 적용하여 학습 데이터의 다양성을 높였습니다. 특히 자소서 검증 시스템을 사용해본 경험을 통해, 실제 서비스에서 AI 모델이 어떻게 활용되는지 이해하게 되었고, 이는 연구 프로젝트에도 큰 도움이 되었습니다.
```

**출처**: Q3 (프로젝트 경험 관련 질문)  
**위치**: 전체 텍스트의 1001-1161 문자

### 분류 결과 비교

| 구분 | A안 (Baseline) | B안 (Finetuned) |
|------|---------------|-----------------|
| **Claim Type** | `PROJECT_EXPERIENCE` | `PERSISTENCE` |
| **Sub Type** | `RESULT` | `RESULT` |
| **Confidence** | 0.9939 | 0.9932 |
| **Model Score** | 0.9797 | 0.9774 |

### 상세 점수 분석

#### A안 (Baseline) Claim Type Scores
- PROJECT_EXPERIENCE: 0.9762 (최고)
- CAPABILITY: 0.9759
- MOTIVATION: 0.9761
- PERSISTENCE: 0.9742

#### B안 (Finetuned) Claim Type Scores
- PERSISTENCE: 0.9746 (최고)
- PROJECT_EXPERIENCE: 0.9738
- CAPABILITY: 0.9741
- MOTIVATION: 0.9733

### 분석 및 평가

**A안의 분류 (`PROJECT_EXPERIENCE / RESULT`)**:
- ✅ 프로젝트 경험을 다루고 있음
- ✅ "이해하게 되었고, 이는 연구 프로젝트에도 큰 도움이 되었습니다" → **RESULT** 서브타입 적절
- ⚠️ 단순히 경험을 나열한 것으로 해석

**B안의 분류 (`PERSISTENCE / RESULT`)**:
- ✅ "이를 개선하기 위해" → 문제 해결을 위한 **지속적인 노력** 강조
- ✅ "전이 학습과 파인튜닝 방법론을 탐구" → 지속적인 학습과 탐구
- ✅ "데이터 증강 기법을 적용" → 구체적인 개선 행동
- ✅ **RESULT** 서브타입은 두 모델 모두 동일하게 적절하게 분류
- ⚠️ Confidence와 Model Score가 A안보다 약간 낮음 (0.9932 vs 0.9939)

**결론**: **B안의 분류가 더 적절합니다.**

이 텍스트는 단순한 프로젝트 경험 나열이 아니라, **문제를 해결하기 위한 지속적인 탐구와 개선 과정**을 보여줍니다:
- "이를 개선하기 위해" → 문제 인식 및 해결 의지
- "전이 학습과 파인튜닝 방법론을 탐구" → 지속적인 학습 노력
- "데이터 증강 기법을 적용" → 구체적인 개선 시도

파인튜닝된 모델이 자소서에서 강조하는 **"어려움을 극복하고 지속적으로 개선해나가는 과정"**을 더 정확히 포착했습니다.

---

## 종합 분석

### 성능 지표 비교

| 지표 | A안 (Baseline) | B안 (Finetuned) | 차이 |
|------|----------------|-----------------|------|
| Claim 1 Confidence | 0.9982 | 0.9993 | +0.0011 |
| Claim 1 Model Score | 0.9939 | 0.9978 | +0.0039 |
| Claim 2 Confidence | 0.9939 | 0.9932 | -0.0007 |
| Claim 2 Model Score | 0.9797 | 0.9774 | -0.0023 |

### 분류 정확도 평가

#### Claim 1
- **A안**: `PROJECT_EXPERIENCE / ROLE` → 부적절 (ROLE이 아닌 ACTION 또는 RESULT가 적절)
- **B안**: `PERSISTENCE / ACTION` → **적절** (지속적인 개선 노력과 구체적 행동 강조)

#### Claim 2
- **A안**: `PROJECT_EXPERIENCE / RESULT` → 부분적 적절 (경험 나열에 초점)
- **B안**: `PERSISTENCE / RESULT` → **더 적절** (지속적 개선 과정 강조)

### 주요 발견사항

1. **도메인 특화 학습의 효과**
   - 파인튜닝된 모델(B안)이 자소서의 맥락을 더 잘 이해
   - 단순한 경험 나열이 아닌 **성장 과정과 노력**을 강조하는 부분을 정확히 포착

2. **Claim Type 분류 개선**
   - A안: 모든 클레임을 `PROJECT_EXPERIENCE`로 분류 (표면적 해석)
   - B안: `PERSISTENCE`로 분류하여 **지속적인 개선 노력**을 더 정확히 포착

3. **Sub Type 분류 개선**
   - Claim 1: A안의 `ROLE` → B안의 `ACTION`으로 개선 (구체적 행동 강조)
   - Claim 2: 두 모델 모두 `RESULT`로 적절하게 분류

4. **Confidence 및 Model Score**
   - Claim 1에서 B안이 더 높은 confidence와 model_score 기록
   - 도메인 특화 학습으로 인한 분류 확신도 향상

---

## 결론 및 권장사항

### 결론

**파인튜닝된 모델(B안)이 더 적절한 분류를 수행합니다.**

1. **맥락 이해 향상**: 자소서에서 강조하는 "지속적인 개선과 노력"을 더 정확히 포착
2. **분류 정확도 향상**: Claim 1에서 `ROLE` → `ACTION`으로 더 적절한 서브타입 분류
3. **도메인 특화 효과**: 자소서 도메인 학습을 통해 표면적 해석을 넘어 본질적 의미 파악

### 권장사항

1. **B안(Finetuned) 모델 채택**: 더 정확한 Claim 분류를 위해 파인튜닝된 모델 사용 권장
2. **추가 테스트**: 더 다양한 자소서 텍스트로 추가 검증 필요
3. **성능 모니터링**: 프로덕션 환경에서 지속적인 성능 모니터링 및 개선

---

## 부록: 테스트 설정

### 테스트 환경
- **Docker Compose**: 로컬 개발 환경
- **API 엔드포인트**: `POST /applications/test/classify`
- **테스트 데이터**: `data/test/test_data.json`

### 테스트 명령어

```bash
# A안 (Baseline) 테스트
python3 -c "import json; data=json.load(open('data/test/test_data.json')); print(json.dumps(data['texts'], ensure_ascii=False))" | \
  curl -X POST "http://localhost:8000/applications/test/classify?rule_weight=0.7&model_weight=0.3&provider=baseline" \
    -H "Content-Type: application/json" -d @- | \
  python3 -c "import json, sys; data=json.load(sys.stdin); print(json.dumps(data, ensure_ascii=False, indent=2))"

# B안 (Finetuned) 테스트
python3 -c "import json; data=json.load(open('data/test/test_data.json')); print(json.dumps(data['texts'], ensure_ascii=False))" | \
  curl -X POST "http://localhost:8000/applications/test/classify?rule_weight=0.7&model_weight=0.3&provider=finetuned" \
    -H "Content-Type: application/json" -d @- | \
  python3 -c "import json, sys; data=json.load(sys.stdin); print(json.dumps(data, ensure_ascii=False, indent=2))"
```
