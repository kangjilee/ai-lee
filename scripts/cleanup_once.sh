#!/usr/bin/env bash
set -euo pipefail

echo "[clean] AI-LEE 전체 청소 시작"
echo "============================="

# 1) Python 캐시 정리
echo "[clean] Python 캐시 정리 중..."
find . -type d -name '__pycache__' -prune -exec rm -rf {} + 2>/dev/null || true
find . -type f -name '*.pyc' -delete 2>/dev/null || true
echo "[clean] Python 캐시 정리 완료"

# 2) exports 정리 (백업 10개 보존)
echo "[clean] exports 디렉토리 정리 중..."
if [ -f "scripts/purge_exports.sh" ]; then
    bash scripts/purge_exports.sh 10 || echo "[clean] exports 정리 실패"
    echo "[clean] exports 정리 완료"
else
    echo "[clean] purge_exports.sh를 찾을 수 없습니다." >&2
fi

# 3) 임시 파일 정리 (선택사항)
echo "[clean] 임시 파일 정리 중..."

# temp_repo 확인
if [ -d "temp_repo" ]; then
    echo "[clean] temp_repo 발견, 정리 여부를 확인하세요."
fi

# 대용량 로그 파일 확인 (100MB 이상)
if [ -d "logs" ]; then
    find logs -type f -size +100M 2>/dev/null | while IFS= read -r file; do
        size=$(du -h "$file" | cut -f1)
        echo "[clean] 대용량 로그 파일 발견: $file ($size)"
    done
fi

echo "[clean] 임시 파일 정리 완료"

echo ""
echo "[clean] 전체 청소 완료"
echo "====================="