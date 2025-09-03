# AI-LEE 자동 패치 링크 생성 시스템

이 시스템은 **커밋할 때마다 자동으로 비공개 패치 링크를 생성**하여 변경사항을 안전하게 공유할 수 있도록 합니다.

## 🚀 빠른 시작

### 1. 자동 설정 실행
```bash
./scripts/setup_patch_automation.sh
```

이 스크립트가 다음을 자동으로 처리합니다:
- GitHub CLI 설치 확인
- GitHub CLI 인증 확인  
- 필요한 디렉토리 생성
- 실행 권한 설정
- 테스트 실행

### 2. 사용법
이제 평소처럼 커밋하면 자동으로 패치 링크가 생성됩니다:

```bash
git add .
git commit -m "새 기능 추가"
# 커밋 후 자동으로 Gist 링크가 생성되어 출력됩니다
```

## 📁 생성되는 파일들

| 파일 | 설명 |
|------|------|
| `exports/ai-lee_YYYYMMDD-HHMMSS.patch` | 로컬 패치 파일 |
| `exports/last_gist_url.txt` | 최근 생성된 Gist URL |
| `exports/last_upload_url.txt` | 대안 업로드 URL (transfer.sh) |

## 🔧 스크립트 설명

### 주요 스크립트

1. **`scripts/make_patch_and_gist.sh`** (macOS/Linux)
   - Git diff를 생성하고 민감정보를 마스킹
   - 비공개 Gist로 업로드
   - 로컬 패치 파일 저장

2. **`scripts/make_patch_and_gist.ps1`** (Windows PowerShell)
   - 위와 동일한 기능의 Windows 버전

3. **`.git/hooks/post-commit`** 
   - 커밋 후 자동으로 실행되는 Git 훅
   - OS를 자동 감지하여 적절한 스크립트 실행

### 보조 스크립트

4. **`scripts/setup_patch_automation.sh`**
   - 시스템 설정 및 테스트를 위한 도우미 스크립트

5. **`scripts/changed_zip_and_link.sh`**
   - Git 미사용 환경을 위한 대안
   - 변경된 파일들을 압축하여 transfer.sh로 업로드

## 🔒 보안 기능

### 민감정보 자동 마스킹

다음 패턴들이 자동으로 `REDACTED`로 치환됩니다:

```bash
# API 키 패턴들
API_KEY=secret123        → API_KEY=REDACTED
SECRET=mysecret         → SECRET=REDACTED  
TOKEN=abc123            → TOKEN=REDACTED
PASSWORD=pass123        → PASSWORD=REDACTED

# 특수 패턴들
ghp_abcdef123456...     → ghp_REDACTED        # GitHub Token
sk-abcdef123456...      → sk-REDACTED         # OpenAI API Key
```

### 추가 패턴 확장

`scripts/make_patch_and_gist.sh`의 다음 부분을 수정하여 패턴을 추가할 수 있습니다:

```bash
# 추가 민감정보 패턴 예시
sed -i.bak -E 's/(PRIVATE[_-]?KEY|CLIENT[_-]?SECRET)[[:space:]]*=[[:space:]]*[^[:space:]]+/\1=REDACTED/g' "$patch_file"
```

## 🌐 플랫폼 지원

| 플랫폼 | 지원 수준 | 사용 스크립트 |
|--------|-----------|---------------|
| macOS | 완전 지원 | `make_patch_and_gist.sh` |
| Linux | 완전 지원 | `make_patch_and_gist.sh` |
| Windows | 완전 지원 | `make_patch_and_gist.ps1` |
| Git Bash | 부분 지원 | `make_patch_and_gist.sh` |

## 📋 필수 요구사항

### 1. GitHub CLI 설치

- **macOS**: `brew install gh`
- **Linux**: `sudo apt install gh` (Ubuntu/Debian)
- **Windows**: `winget install GitHub.cli`
- **기타**: https://cli.github.com/

### 2. GitHub CLI 인증

```bash
gh auth login
```

브라우저 또는 토큰을 통해 GitHub 계정과 연결합니다.

## 🛠️ 수동 실행

자동화 없이 직접 패치를 생성하려면:

```bash
# Unix/Linux/macOS
./scripts/make_patch_and_gist.sh

# Windows PowerShell
./scripts/make_patch_and_gist.ps1

# Git 미사용 환경 (변경 파일 압축)
./scripts/changed_zip_and_link.sh
```

## 🔍 문제 해결

### GitHub CLI 문제

```bash
# 설치 확인
gh --version

# 인증 상태 확인  
gh auth status

# 재인증
gh auth login
```

### 권한 문제

```bash
# 스크립트 실행 권한 부여
chmod +x scripts/*.sh .git/hooks/post-commit

# Git hook 권한 확인
ls -la .git/hooks/post-commit
```

### Windows에서 PowerShell 실행 정책

```powershell
# 실행 정책 확인
Get-ExecutionPolicy

# 실행 정책 변경 (관리자 권한 필요)
Set-ExecutionPolicy RemoteSigned
```

## 🎯 고급 설정

### Git Hook 비활성화

임시로 자동 패치 생성을 중단하려면:

```bash
# Hook 파일 이름 변경
mv .git/hooks/post-commit .git/hooks/post-commit.disabled

# 다시 활성화
mv .git/hooks/post-commit.disabled .git/hooks/post-commit
```

### 커스텀 Gist 설명

`scripts/make_patch_and_gist.sh`에서 다음 라인을 수정:

```bash
# 기본값
--description "AI-LEE patch $ts (auto-generated)"

# 커스텀 예시  
--description "AI-LEE: $(git log -1 --pretty=%s) [$ts]"
```

### 민감정보 패턴 추가

정규식 패턴을 추가하여 더 많은 민감정보를 마스킹:

```bash
# .env 파일의 데이터베이스 연결 정보
sed -i.bak -E 's/(DATABASE_URL|DB_PASSWORD)[[:space:]]*=[[:space:]]*[^[:space:]]+/\1=REDACTED/g' "$patch_file"

# 이메일 주소
sed -i.bak -E 's/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/EMAIL@REDACTED/g' "$patch_file"
```

## 📊 로그 및 모니터링

### 생성된 패치 확인

```bash
# 최근 패치 목록
ls -la exports/ai-lee_*.patch

# 최근 Gist URL 확인
cat exports/last_gist_url.txt

# 패치 내용 미리보기 (민감정보 제거된 버전)
head -20 exports/ai-lee_$(ls exports/ai-lee_*.patch | tail -1)
```

### 통계 확인

```bash
# 총 생성된 패치 수
ls exports/ai-lee_*.patch | wc -l

# 디스크 사용량
du -sh exports/
```

## 🚨 주의사항

1. **Gist 링크는 비공개**이지만 URL을 알면 접근 가능합니다
2. **민감정보 마스킹**이 완벽하지 않을 수 있으니 중요한 정보는 별도 확인하세요
3. **transfer.sh는 7일 후 만료**됩니다
4. **로컬 패치 파일**은 수동으로 정리가 필요할 수 있습니다

## 📞 지원

문제가 발생하면 다음을 확인하세요:

1. GitHub CLI 설치 및 인증 상태
2. 스크립트 실행 권한
3. Git 저장소 상태
4. 네트워크 연결 상태

---

*AI-LEE 자동 패치 링크 생성 시스템 v1.0*
*생성일: 2025-09-04*