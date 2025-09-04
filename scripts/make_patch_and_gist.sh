#!/usr/bin/env bash
# AI-LEE 자동 패치 생성 및 Gist 업로드 스크립트
# 역할: 현재 커밋/staged 변경사항을 패치로 생성하고 비공개 Gist로 업로드

set -euo pipefail

# 타임스탬프 생성
ts=$(date +%Y%m%d-%H%M%S)

# exports 디렉토리 생성
mkdir -p exports

echo "[INFO] Generating patch for timestamp: $ts"

# Git 변경사항 확인 및 패치 생성 (HEAD~1..HEAD)
patch_file="exports/ai-lee_${ts}.patch"

echo "[INFO] Creating patch for current commit (HEAD~1..HEAD)"

# 첫 커밋인지 확인
if git rev-parse --verify HEAD~1 &>/dev/null; then
    # HEAD~1이 존재하면 diff 사용
    git diff --no-ext-diff --binary HEAD~1..HEAD > "$patch_file"
else
    # 첫 커밋이면 git show 사용
    echo "[INFO] First commit detected, using git show HEAD"
    git show --no-ext-diff --binary --format=format: HEAD > "$patch_file"
fi

# 패치가 비어있는지 확인
if [ ! -s "$patch_file" ]; then
    echo "[WARN] No changes in current commit, creating placeholder"
    echo "# No changes in current commit at $ts" > "$patch_file"
fi

# 파일 크기 확인
patch_size=$(wc -c < "$patch_file" | tr -d ' ')
echo "[INFO] Generated patch size: $patch_size bytes"

# 민감정보 마스킹
echo "[INFO] Applying security filters..."

# 백업 파일 생성 (원본 보존)
cp "$patch_file" "$patch_file.orig"

# 민감정보 패턴 마스킹
# API 키, 시크릿, 토큰 등을 REDACTED로 치환
sed -i.bak -E 's/(API[_-]?KEY|SECRET|TOKEN|PASSWORD)[[:space:]]*=[[:space:]]*[^[:space:]]+/\1=REDACTED/g' "$patch_file" || true

# 추가 민감정보 패턴들 (확장 가능)
# .env 파일의 일반적인 민감 변수들
sed -i.bak2 -E 's/(PRIVATE[_-]?KEY|CLIENT[_-]?SECRET|ACCESS[_-]?TOKEN)[[:space:]]*=[[:space:]]*[^[:space:]]+/\1=REDACTED/g' "$patch_file" || true

# GitHub Personal Access Token 패턴
sed -i.bak3 -E 's/ghp_[a-zA-Z0-9]{36}/ghp_REDACTED/g' "$patch_file" || true

# OpenAI API Key 패턴  
sed -i.bak4 -E 's/sk-[a-zA-Z0-9]{48}/sk-REDACTED/g' "$patch_file" || true

# 백업 파일들 정리
rm -f "$patch_file".bak* 2>/dev/null || true

# 마스킹 후 크기 확인
masked_size=$(wc -c < "$patch_file" | tr -d ' ')
echo "[INFO] Patch size after masking: $masked_size bytes"

# GitHub CLI 확인
if ! command -v gh &> /dev/null; then
    echo "[ERROR] GitHub CLI (gh) is not installed"
    echo "Install with: brew install gh (macOS) or apt install gh (Linux)"
    exit 1
fi

# GitHub CLI 인증 확인
if ! gh auth status &> /dev/null; then
    echo "[ERROR] Not authenticated with GitHub CLI"
    echo "Run: gh auth login"
    exit 1
fi

echo "[INFO] GitHub CLI authenticated, creating private gist..."

# Gist 생성 (비공개) - stdin으로 파이프하여 경로 문제 방지
gist_url=""
if [ "$patch_size" -gt 0 ] && [ "$masked_size" -gt 0 ]; then
    # 패치 파일 내용을 stdin으로 파이프해서 Gist 생성
    gist_url=$(gh gist create -d "AI-LEE patch ${ts}" -f "ai-lee_${ts}.patch" - < "$patch_file" 2>/dev/null || echo "")
        
    if [ -n "$gist_url" ]; then
        echo "[SUCCESS] Gist created successfully"
    else
        echo "[ERROR] gh gist create failed. exit=$?"
        echo "Local: $patch_file"
        gist_url="file://$PWD/$patch_file"
    fi
else
    echo "[WARN] Empty patch, creating placeholder gist"
    echo "# Empty patch generated at $ts" > "$patch_file"
    gist_url="file://$PWD/$patch_file"
fi

# URL 저장 및 출력
echo "$gist_url" | tee exports/last_gist_url.txt

# 콘솔 출력 (Git hook에서 보기 쉽도록)
echo ""
echo "======================================"
echo "🔗 Gist: $gist_url"
echo "📁 Local: $patch_file"
echo "⏰ Timestamp: $ts"
echo "======================================"
echo ""

# 성공 종료
exit 0