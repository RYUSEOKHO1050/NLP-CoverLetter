"""
Rule Score 계산을 위한 패턴 정의

문장 끝 매칭을 위한 패턴과 키워드 패턴들을 정의합니다.
"""
import re


# 그룹 1: 즉시 최하단으로 보낼 어미 (미래형/의지) - 문장 끝에만 매칭
EXCLUDE_ENDING_RE = re.compile(r"(겠습니다|싶습니다|좋겠습니다|합니다)[.!\s]*$")

# 그룹 2: 점수만 깎을 어미 (경험/소감) - 문장 끝에만 매칭
SOFT_PENALTY_RE = re.compile(r"(느꼈습니다|배웠습니다|생각합니다|아쉬웠습니다)[.!\s]*$")

# 문제 인식 단서
PROBLEM_RE = re.compile(r"(오류|오동작|지연|병목|누락|불균형|겪었습니다|발생했습니다|당면했습니다)")

# 행동 단서
ACTION_RE = re.compile(
    r"(분석|개선|구현|설계|적용|실험|구축|정리|수정|개발|도입|자동화)"
)

# 결과 단서
RESULT_RE = re.compile(
    r"(결과|성과|개선|감소|증가|달성|기록|확인|성공)"
)

# 역할/경계 단서
ROLE_RE = re.compile(
    r"(담당|맡았|기여|역할|책임|주도|참여)"
)

# 검증 가능성 단서
NUM_RE = re.compile(r"\d")

PCT_RE = re.compile(r"\d+\s*%")

TIME_RE = re.compile(r"\d+\s*(일|주|개월|년)")

ARTIFACT_RE = re.compile(
    r"(로그|대시보드|리포트|코드|스크립트|모델|실험|지표|파일)"
)

