#!/usr/bin/env bash
# AI-LEE 변경사항 압축 및 공유 링크 생성 (Git 미사용 환경용)
# transfer.sh를 통한 임시 파일 공유

set -euo pipefail

# 타임스탬프 생성
ts=$(date +%Y%m%d-%H%M%S)

# exports 디렉토리 생성
mkdir -p exports

echo "[INFO] Creating archive for timestamp: $ts"

# 압축할 파일들 결정
archive_name="ai-lee_changes_$ts"
temp_dir="/tmp/$archive_name"
archive_file="exports/${archive_name}.tar.gz"

# 임시 디렉토리 생성
mkdir -p "$temp_dir"

echo "[INFO] Collecting changed files..."

# 변경된 파일들 수집 (여러 방법 시도)
files_copied=0

# 방법 1: Git이 있다면 최근 변경 파일들
if command -v git &> /dev/null && git rev-parse --git-dir &> /dev/null; then
    echo "[INFO] Using Git to detect changes"
    
    # 최근 수정된 파일들 (tracked files)
    git ls-files --modified 2>/dev/null | while read -r file; do
        if [[ -f "$file" ]]; then
            mkdir -p "$temp_dir/$(dirname "$file")"
            cp "$file" "$temp_dir/$file"
            ((files_copied++))
        fi
    done
    
    # Staged 파일들
    git diff --staged --name-only 2>/dev/null | while read -r file; do
        if [[ -f "$file" ]]; then
            mkdir -p "$temp_dir/$(dirname "$file")"
            cp "$file" "$temp_dir/$file"
            ((files_copied++))
        fi
    done
    
    # Untracked 파일들 (선택적)
    git ls-files --others --exclude-standard 2>/dev/null | head -20 | while read -r file; do
        if [[ -f "$file" ]] && [[ ! "$file" =~ ^(\.git|node_modules|__pycache__|\.env) ]]; then
            mkdir -p "$temp_dir/$(dirname "$file")"
            cp "$file" "$temp_dir/$file"
            ((files_copied++))
        fi
    done
fi

# 방법 2: Git이 없다면 최근 수정된 파일들 (1일 이내)
if [[ $files_copied -eq 0 ]]; then
    echo "[INFO] Using filesystem to detect recent changes"
    
    # 최근 1일 내 수정된 파일들 찾기
    find . -type f -mtime -1 \
        -not -path "./.git/*" \
        -not -path "./node_modules/*" \
        -not -path "./__pycache__/*" \
        -not -path "./.*" \
        -not -name "*.log" \
        -not -name "*.tmp" | head -50 | while read -r file; do
        
        rel_path="${file#./}"
        mkdir -p "$temp_dir/$(dirname "$rel_path")"
        cp "$file" "$temp_dir/$rel_path"
        ((files_copied++))
    done
fi

# 방법 3: 주요 소스 파일들 강제 포함 (백업용)
if [[ $files_copied -eq 0 ]]; then
    echo "[INFO] Including main source files as fallback"
    
    for pattern in "*.py" "*.js" "*.ts" "*.yaml" "*.yml" "*.json" "*.md" "*.sh"; do
        find . -name "$pattern" -type f \
            -not -path "./.git/*" \
            -not -path "./node_modules/*" | head -10 | while read -r file; do
            
            rel_path="${file#./}"
            mkdir -p "$temp_dir/$(dirname "$rel_path")"
            cp "$file" "$temp_dir/$rel_path"
            ((files_copied++))
        done
    done
fi

# 정보 파일 추가
cat > "$temp_dir/ARCHIVE_INFO.txt" << EOF
AI-LEE Archive Information
Generated: $ts
Hostname: $(hostname 2>/dev/null || echo "unknown")
User: $(whoami 2>/dev/null || echo "unknown")
Working Directory: $PWD
Files Included: $files_copied

This archive was created automatically by AI-LEE's change tracking system.
EOF

echo "[INFO] Copied $files_copied files to temporary directory"

# 민감정보 마스킹
echo "[INFO] Applying security filters to all files..."
find "$temp_dir" -type f \( -name "*.txt" -o -name "*.py" -o -name "*.js" -o -name "*.yaml" -o -name "*.yml" -o -name "*.json" -o -name "*.env*" \) -exec sed -i.bak -E 's/(API[_-]?KEY|SECRET|TOKEN|PASSWORD)[[:space:]]*=[[:space:]]*[^[:space:]]+/\1=REDACTED/g' {} \; 2>/dev/null || true

# 백업 파일 제거
find "$temp_dir" -name "*.bak" -delete 2>/dev/null || true

# 압축 생성
echo "[INFO] Creating archive: $archive_file"
tar -czf "$archive_file" -C "/tmp" "$archive_name" 2>/dev/null || {
    echo "[ERROR] Failed to create archive"
    rm -rf "$temp_dir"
    exit 1
}

# 임시 디렉토리 정리
rm -rf "$temp_dir"

# 파일 크기 확인
archive_size=$(wc -c < "$archive_file" | tr -d ' ')
echo "[INFO] Archive size: $archive_size bytes"

# transfer.sh로 업로드
echo "[INFO] Uploading to transfer.sh..."
upload_url=""

if command -v curl &> /dev/null; then
    upload_url=$(curl --upload-file "$archive_file" "https://transfer.sh/${archive_name}.tar.gz" 2>/dev/null || echo "")
elif command -v wget &> /dev/null; then
    # wget으로는 업로드가 복잡하므로 생략
    echo "[WARN] curl not available, skipping upload"
fi

# 결과 출력
if [[ -n "$upload_url" ]]; then
    echo "$upload_url" | tee exports/last_upload_url.txt
    echo ""
    echo "======================================"
    echo "🔗 Upload URL: $upload_url"
    echo "📁 Local Archive: $archive_file"
    echo "📊 Size: $archive_size bytes"
    echo "⏰ Timestamp: $ts"
    echo "⚠️  이 링크는 7일 후 만료됩니다"
    echo "======================================"
else
    local_url="file://$PWD/$archive_file"
    echo "$local_url" | tee exports/last_upload_url.txt
    echo ""
    echo "======================================"
    echo "📁 Local Archive: $archive_file"
    echo "📊 Size: $archive_size bytes"
    echo "⏰ Timestamp: $ts"
    echo "⚠️  네트워크 업로드 실패 - 로컬 파일만 생성됨"
    echo "======================================"
fi

echo ""
exit 0