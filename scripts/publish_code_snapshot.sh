#!/usr/bin/env bash
set -euo pipefail

TS="$(date +%Y%m%d-%H%M%S)"
ROOT="$(pwd)"
DEST="temp_repo/code_${TS}"

mkdir -p "$DEST"

# 1) 제외 규칙
SAFE="${PUBLISH_FULL:-0}" # 0=SAFE, 1=FULL
mapfile -t EXTRA < <( [ -f ".publishignore" ] && grep -vE '^\s*#' .publishignore || true )

copy_include() {
  rsync -a --delete \
    --filter='dir-merge,- .gitignore' \
    --exclude='.git' \
    $( [ "$SAFE" = "0" ] && printf -- "--exclude=%s " ".venv" "node_modules" "__pycache__" "exports" "logs" "vault" "temp_repo" "memory/summaries" ) \
    $( [ "$SAFE" = "0" ] && printf -- "--exclude=%s " "*.sqlite" "*.db" "*.bin" "*.tgz" "*.zip" ".env" ".env.*" "memory/session_*.txt" ) \
    $( for e in "${EXTRA[@]}"; do printf -- "--exclude=%s " "$e"; done ) \
    ./ "$DEST"/
}

copy_include

# 2) .gitignore(SAFE 모드에서만)
if [ "${PUBLISH_FULL:-0}" = "0" ]; then
  cat > "$DEST/.gitignore" <<'EOF'
exports/
logs/
__pycache__/
vault/
temp_repo/
*.sqlite
*.db
*.bin
*.tgz
*.zip
.env
.env.*
EOF
fi

# 3) Git 초기화/커밋
pushd "$DEST" >/dev/null
git init
git add .
git commit -m "code snapshot ${TS}"

# 4) 공개 리포 생성/푸시
if ! gh auth status >/dev/null 2>&1; then
  echo "[ERROR] gh not logged in"; exit 1
fi
USER="$(gh api user -q .login || true)"
REPO="${USER}/ai-lee-code-snapshots"
gh repo view "$REPO" >/dev/null 2>&1 || gh repo create ai-lee-code-snapshots --public -y

BR="snap-${TS}"
git branch -M "$BR"
git remote add origin "https://github.com/${REPO}.git"
git push -u origin "$BR"
git tag "$BR" && git push origin "$BR"

URL="https://github.com/${REPO}/tree/${BR}"
popd >/dev/null

mkdir -p exports
echo "$URL" | tee "exports/last_code_snapshot_url.txt"
echo "[PUBLISH] $URL"