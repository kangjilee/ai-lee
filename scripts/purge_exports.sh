#!/usr/bin/env bash
set -euo pipefail

KEEP="${1:-10}"
DIR="exports"

[ -d "$DIR" ] || { echo "[purge] exports/ 없음"; exit 0; }

echo "[purge] exports/ 정리 시작 (백업 보존: $KEEP 개)"

# 1) 패치 파일 제거
patch_count=$(find "$DIR" -type f -name '*.patch' | wc -l)
find "$DIR" -type f -name '*.patch' -print0 | xargs -0 -r rm -f

# 2) 백업 보존: backup-*.zip / backup-*.tgz
mapfile -t BACKUPS < <(find "$DIR" -maxdepth 1 -type f \( -name 'backup-*.zip' -o -name 'backup-*.tgz' \) -printf '%T@ %p\n' | sort -r -n | awk '{print $2}')

delete_count=0
if [ "${#BACKUPS[@]}" -gt "$KEEP" ]; then
    for ((i=KEEP;i<${#BACKUPS[@]};i++)); do
        rm -f "${BACKUPS[$i]}"
        ((delete_count++))
    done
fi

# 3) 로그
echo "[purge] patch 삭제: $patch_count 개"
echo "[purge] backup 전체: ${#BACKUPS[@]} / 삭제: $delete_count / 보존: $( [ ${#BACKUPS[@]} -gt $KEEP ] && echo $KEEP || echo ${#BACKUPS[@]} )"
echo "[purge] 완료"