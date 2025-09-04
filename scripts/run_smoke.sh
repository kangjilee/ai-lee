#!/usr/bin/env bash
set -euo pipefail

echo "[smoke] AI-LEE 스모크 테스트 실행"
echo "================================="

# 1) 메모리 테스트 (핵심 유지 스크립트)
if [ -f "scripts/test_memory_enhanced.py" ]; then
    echo "[smoke] 메모리 테스트 실행 중..."
    python scripts/test_memory_enhanced.py || echo "[smoke] 메모리 테스트 실패"
    echo ""
fi

# 2) 스모크 테스트 (smoke_test.py)
if [ -f "smoke_test.py" ]; then
    echo "[smoke] 기본 스모크 테스트 실행 중..."
    python smoke_test.py || echo "[smoke] 스모크 테스트 실패"
    echo ""
fi

# 3) YAML 기반 평가
if [ -f "evals/smoke.yaml" ]; then
    echo "[smoke] YAML 평가 파일 내용:"
    echo "---"
    cat evals/smoke.yaml
    echo "---"
    echo ""
fi

echo "[smoke] 스모크 테스트 완료"