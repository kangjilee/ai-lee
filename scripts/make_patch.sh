#!/usr/bin/env bash
set -euo pipefail

TS="$(date +%Y%m%d-%H%M%S)"
DIR="exports"
mkdir -p "$DIR"

OUT="$DIR/ai-lee_${TS}.patch"

echo "[patch] 패치 파일 생성 중: $OUT"

# 최신 커밋의 패치 생성
git show --patch --stat > "$OUT"

echo "[patch] 패치 생성 완료: $OUT"

# 선택적 Gist 업로드
if [[ "${PATCH_GIST:-0}" == "1" ]]; then
    echo "[patch] Gist 업로드 시도 중..."
    if command -v gh >/dev/null 2>&1; then
        if gh gist create "$OUT" -d "AI-LEE patch $TS" --filename "$(basename "$OUT")" --public | tee "$DIR/last_gist_url.txt"; then
            echo "[patch] Gist 업로드 성공"
        else
            echo "[patch] Gist 업로드 실패" >&2
        fi
    else
        echo "[patch] gh CLI를 찾을 수 없습니다. Gist 업로드 건너뜀" >&2
    fi
fi

echo "[patch] 완료"