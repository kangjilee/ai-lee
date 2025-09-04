#!/usr/bin/env bash
set -euo pipefail

FMT="${1:-tgz}"   # tgz|zip
KEEP="${2:-10}"
DIR="exports"
TS="$(date +%Y%m%d-%H%M%S)"

mkdir -p "$DIR"

echo "[backup] 수동 백업 생성 시작 ($FMT 형식)"

if [ "$FMT" = "zip" ]; then
    OUT="$DIR/backup-$TS.zip"
    if command -v zip >/dev/null 2>&1; then
        zip -r "$OUT" . -x ".git/*" ".venv/*" "node_modules/*" "__pycache__/*" "exports/*" "logs/*" "vault/*" "temp_repo/*"
    else
        echo "[backup] zip 명령을 찾을 수 없어 tar로 fallback"
        OUT="$DIR/backup-$TS.tgz"
        tar --exclude=.git --exclude=.venv --exclude=node_modules --exclude=__pycache__ --exclude=exports --exclude=logs --exclude=vault --exclude=temp_repo -czf "$OUT" .
    fi
else
    OUT="$DIR/backup-$TS.tgz"
    tar --exclude=.git --exclude=.venv --exclude=node_modules --exclude=__pycache__ --exclude=exports --exclude=logs --exclude=vault --exclude=temp_repo -czf "$OUT" .
fi

echo "[backup] 생성: $OUT"

# 보존 규칙 적용
if [ -f "scripts/purge_exports.sh" ]; then
    echo "[backup] 백업 정리 실행 중..."
    bash scripts/purge_exports.sh "$KEEP"
else
    echo "[backup] purge_exports.sh를 찾을 수 없습니다." >&2
fi

echo "[backup] 완료"