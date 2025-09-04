#!/usr/bin/env bash
set -euo pipefail
TS="$(date +%Y%m%d-%H%M%S)"; ROOT="$(pwd)"; OUTDIR="exports"; mkdir -p "$OUTDIR"
OUT="$OUTDIR/FULL_CODE_${TS}.txt"
SAFE="${PUBLISH_GIST_FULL:-0}" # 0=safe, 1=full
EXCL_DIR=( ".git" ); [ "$SAFE" = "0" ] && EXCL_DIR+=( ".venv" "node_modules" "__pycache__" "exports" "vault" "temp_repo" "logs" "memory/summaries" )
EXCL_FILE=( ); [ "$SAFE" = "0" ] && EXCL_FILE+=( "*.sqlite" "*.db" "*.bin" "*.tgz" "*.zip" ".env" ".env.*" "memory/session_*.txt" )
INCL_EXT=( py md txt json yaml yml toml ini sh ps1 bat gitignore gitattributes )

list() { find . -type f \( $(printf -- "-name '*.%s' -o " "${INCL_EXT[@]}") -false \) ; }
filter() {
  awk -v RS='\0' '1' # noop placeholder; excl handled in loop below
}
> "$OUT"
while IFS= read -r -d '' f; do
  rel="${f#./}"
  skip=0
  for d in "${EXCL_DIR[@]}"; do [[ "$rel" == $d* ]] && skip=1 && break; done
  if [ "$skip" -eq 1 ]; then continue; fi
  for p in "${EXCL_FILE[@]}"; do [[ "$(basename "$rel")" == $p ]] && skip=1 && break; done
  [ "$skip" -eq 1 ] && continue
  echo "===== FILE: ${rel} =====" >> "$OUT"
  cat "$f" >> "$OUT"; echo >> "$OUT"
done < <(list | tr '\n' '\0')

if [ $(stat -c%s "$OUT") -gt $((8*1024*1024)) ]; then
  rm -f "$OUT"; LINKS=()
  mapfile -t FILES < <(list)
  B=80; COUNT=${#FILES[@]}
  for ((i=0;i<COUNT;i+=B)); do
    CHUNK=( "${FILES[@]:i:B}" )
    DESC="AI-LEE full code batch ${TS} #$((i/B+1))"
    LINK="$(gh gist create "${CHUNK[@]}" -d "$DESC" --public)"
    LINKS+=( "$LINK" )
  done
  printf "%s\n" "${LINKS[@]}" | tee "$OUTDIR/last_full_code_gist.txt"
  echo "[PUBLISH-GIST:BATCH] ${LINKS[*]}"
else
  LINK="$(gh gist create "$OUT" -d "AI-LEE FULL CODE ${TS} (single-file concat)" --filename "$(basename "$OUT")" --public)"
  echo "$LINK" | tee "$OUTDIR/last_full_code_gist.txt"
  echo "[PUBLISH-GIST:SINGLE] $LINK"
fi