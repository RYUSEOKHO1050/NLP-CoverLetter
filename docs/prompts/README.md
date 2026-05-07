# 질문 생성 프롬프트

LLM 기반 검증 질문 생성을 위한 프롬프트 파일들입니다.

## 파일 구조

| 파일 | 설명 | 형식 |
|------|------|------|
| `system_prompt.md` | LLM에게 전달되는 기본 지시사항 | Markdown |
| `base_template.md` | Claim 정보와 모듈 지침을 포함한 메인 프롬프트 템플릿 | Markdown |
| `modules.yaml` | Claim Type/Sub Type 조합별 질문 생성 지침 | YAML |
| `fallback_messages.md` | 지침이 없을 때 사용할 메시지 | Markdown |

## 프롬프트 생성 흐름

```
1. system_prompt.md 로드
2. base_template.md 로드
3. modules.yaml에서 Claim Type/Sub Type에 맞는 지침 추출
4. base_template.md의 {MODULE_INSTRUCTIONS}에 지침 삽입
5. 완성된 프롬프트를 LLM에 전달
```

## 파일 수정 가이드

### 시스템 프롬프트 변경
`system_prompt.md` - LLM의 기본 역할과 출력 형식 정의

### 질문 생성 로직 변경
`modules.yaml` - Claim Type/Sub Type 조합별 질문 생성 지침 수정
- Q1/Q2/Q3 단계별 구분
- 각 조합마다 `instruction`, `template`, `condition` 정의

### 프롬프트 템플릿 구조 변경
`base_template.md` - 프롬프트의 전체 구조 변경
- `{claim_id}`, `{claim_type}`, `{sub_type}`, `{raw_text}`, `{MODULE_INSTRUCTIONS}` 플레이스홀더 사용

### 폴백 메시지 변경
`fallback_messages.md` - 지침이 없을 때 표시되는 메시지 변경
