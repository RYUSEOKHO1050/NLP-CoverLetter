# AWS 배포 가이드

## 배포 구성

- **Amazon RDS for PostgreSQL**: 관리형 데이터베이스 (db.t3.micro, 프리티어 가능)
- **EC2 인스턴스**: Backend 서버 (t3.micro, 프리티어 가능)
- **GitHub Actions**: 자동 배포 (CI/CD)

## 사전 준비

### AWS 리소스 생성

#### RDS PostgreSQL
- 엔진: PostgreSQL 15
- 템플릿: 프리 티어
- 인스턴스 클래스: db.t3.micro
- 보안 그룹: 5432 포트 허용 (EC2 보안 그룹에서만)

#### EC2 인스턴스
- AMI: Ubuntu 22.04 LTS
- 인스턴스 타입: t3.micro (프리티어 가능)
- 보안 그룹:
  - SSH (22): 본인 IP + GitHub Actions IP 범위
    - `140.82.112.0/20`
    - `143.55.64.0/20`
    - `185.199.108.0/22`
    - `192.30.252.0/22`
  - HTTPS (443): 0.0.0.0/0 (향후 Nginx SSL 설정용)
  - Custom TCP (8000): 0.0.0.0/0 (테스트용, Nginx 설정 후 제거 권장)

## 배포 단계

### 1. EC2 초기 설정

EC2 인스턴스에 SSH 접속 후 Docker 및 Docker Compose 설치:

```bash
ssh -i your-key.pem ubuntu@your-ec2-ip

# Docker 설치
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg lsb-release git

sudo mkdir -p /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg

echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

sudo usermod -aG docker $USER

# 재로그인 필요
exit
ssh -i your-key.pem ubuntu@your-ec2-ip
```

### 2. 프로젝트 배포

```bash
git clone https://github.com/your-username/khuda-homepage-ai.git
cd khuda-homepage-ai
cp env.example .env
# .env 파일 편집
```

`.env` 파일 설정 (EC2 인스턴스의 `~/khuda-homepage-ai/.env`):
```env
# Database settings
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_rds_password
POSTGRES_DB=khuda_db
POSTGRES_PORT=5432

# Backend API settings
BACKEND_PORT=8000

# OpenAI API settings
OPENAI_API_KEY=your_openai_api_key

# Application settings
ENVIRONMENT=production
LOG_LEVEL=INFO

# Vector DB settings
FAISS_INDEX_PATH=/app/data/faiss_index.bin
FAISS_METADATA_PATH=/app/data/faiss_metadata.pkl
EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2

# CORS settings
CORS_ORIGINS=*

# RDS Database URL
DATABASE_URL=postgresql://postgres:your_rds_password@your-rds-endpoint.region.rds.amazonaws.com:5432/khuda_db
```

### 3. 첫 배포

```bash
# 프로젝트 디렉토리로 이동
cd ~/khuda-homepage-ai

# .env 파일 생성 및 설정
cp env.example .env
nano .env  # 또는 vi .env

# Docker 이미지 빌드 및 컨테이너 실행
docker compose -f docker-compose.prod.yml up -d --build

# 데이터베이스 마이그레이션 실행
docker compose -f docker-compose.prod.yml exec backend alembic upgrade head

# 컨테이너 상태 확인
docker compose -f docker-compose.prod.yml ps

# API 테스트
curl http://localhost:8000/health
```

## GitHub Actions CI/CD

### GitHub Secrets 설정

Repository → Settings → Secrets and variables → Actions에서 다음 Secrets를 추가:

1. **EC2_HOST**: EC2 퍼블릭 IP 주소 (예: `3.34.30.153`)
2. **EC2_USERNAME**: `ubuntu`
3. **EC2_SSH_KEY**: EC2 키 페어의 private key 전체 내용
   ```bash
   # 로컬에서 키 파일 내용 확인
   cat ~/your-key.pem
   # 출력된 전체 내용을 복사하여 Secret에 추가
   ```

### 자동 배포

`main` 브랜치에 푸시하면 자동으로 다음 작업이 실행됩니다:
1. EC2에 SSH 접속
2. 최신 코드 가져오기 (`git pull`)
3. Docker 이미지 빌드 및 배포 (`docker compose up -d --build`)
4. 데이터베이스 마이그레이션 실행 (`alembic upgrade head`)

배포 상태는 GitHub Actions 탭에서 확인할 수 있습니다.

## 유용한 명령어

```bash
# 컨테이너 상태 확인
docker compose -f docker-compose.prod.yml ps

# 서비스 재시작
docker compose -f docker-compose.prod.yml restart backend

# 로그 확인
docker compose -f docker-compose.prod.yml logs -f backend

# 최근 로그 확인 (50줄)
docker compose -f docker-compose.prod.yml logs backend --tail 50

# 마이그레이션 실행
docker compose -f docker-compose.prod.yml exec backend alembic upgrade head

# 마이그레이션 상태 확인
docker compose -f docker-compose.prod.yml exec backend alembic current

# 컨테이너 내부 접속
docker compose -f docker-compose.prod.yml exec backend bash

# Docker 시스템 정리 (디스크 공간 확보)
docker system prune -a --volumes -f
```

## 프론트엔드 협업

### CORS 설정

`.env` 파일에서 프론트엔드 도메인 허용:
```env
CORS_ORIGINS=https://your-frontend-domain.com,http://localhost:3000
```

### API 엔드포인트

- **헬스 체크**: `http://your-ec2-ip:8000/health`
- **API 문서**: `http://your-ec2-ip:8000/docs`
- **ReDoc**: `http://your-ec2-ip:8000/redoc`

### 보안 고려사항

- 현재 포트 8000은 테스트용으로 열려있습니다
- 프로덕션 환경에서는 Nginx + SSL 설정 후 포트 8000 규칙을 제거하고 HTTPS(443)만 사용하는 것을 권장합니다
- CORS 설정은 `.env` 파일의 `CORS_ORIGINS`에서 프론트엔드 도메인을 명시적으로 지정하는 것을 권장합니다

