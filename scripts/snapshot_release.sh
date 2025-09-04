#!/usr/bin/env bash
set -euo pipefail

TS="$(date +%Y%m%d-%H%M%S)"
SNAPDIR="exports"
SNAPTGZ="${SNAPDIR}/ai-lee_snapshot_${TS}.tgz"

mkdir -p "$SNAPDIR"

# 전체 스냅샷(tar.gz)
tar --exclude=.git --exclude=.venv --exclude=node_modules --exclude=__pycache__ \
    --exclude=exports --exclude=logs --exclude=vault --exclude=temp_repo \
    --exclude=memory/summaries --exclude=memory/session_*.txt \
    --exclude='*.sqlite' --exclude='*.db' --exclude='*.tgz' --exclude='*.zip' --exclude='*.bin' \
    -czf "$SNAPTGZ" .

# gh 로그인 확인
if ! gh auth status >/dev/null 2>&1; then
  echo "[ERROR] gh not logged in"; exit 1
fi

# 로그인 사용자 추출
USER="$(gh api user -q .login | tr -d '\r\n' || echo "")"
if [ -z "$USER" ]; then
  echo "[ERROR] Cannot get GitHub username"; exit 1
fi
REPO="${USER}/ai-lee-snapshots"

# 스냅샷 전용 리포가 없으면 생성(비공개)
if ! gh repo view "$REPO" >/dev/null 2>&1; then
  gh repo create "ai-lee-snapshots" --private -y
fi

TAG="snap-${TS}"
TITLE="AI-LEE snapshot ${TS}"

# 릴리즈 생성(이미 있으면 통과)
gh release create "$TAG" -R "$REPO" -t "$TITLE" -n "Automated full snapshot" || true
# 자산 업로드(덮어쓰기 허용)
gh release upload  "$TAG" -R "$REPO" "$SNAPTGZ" --clobber

# URL 출력 및 기록
ASSET_URL="https://github.com/${REPO}/releases/tag/${TAG}"
echo "$ASSET_URL" | tee "exports/last_snapshot_url.txt"
echo "[SNAPSHOT] ${ASSET_URL}"