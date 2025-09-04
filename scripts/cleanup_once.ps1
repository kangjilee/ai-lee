Param()
$ErrorActionPreference="Stop"

Write-Host "[clean] AI-LEE 전체 청소 시작"
Write-Host "============================="

# 1) Python 캐시 정리
Write-Host "[clean] Python 캐시 정리 중..."
try {
    Get-ChildItem -Recurse -Directory -Name "__pycache__" | ForEach-Object { 
        Remove-Item $_ -Recurse -Force -ErrorAction SilentlyContinue 
    }
    Get-ChildItem -Recurse -File -Include *.pyc | Remove-Item -Force -ErrorAction SilentlyContinue
    Write-Host "[clean] Python 캐시 정리 완료"
} catch {
    Write-Warning "[clean] Python 캐시 정리 중 오류: $($_.Exception.Message)"
}

# 2) exports 정리 (백업 10개 보존)
Write-Host "[clean] exports 디렉토리 정리 중..."
if (Test-Path "scripts\purge_exports.ps1") {
    try {
        powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts\purge_exports.ps1" -KeepBackups 10
        Write-Host "[clean] exports 정리 완료"
    } catch {
        Write-Warning "[clean] exports 정리 실패: $($_.Exception.Message)"
    }
} else {
    Write-Warning "[clean] purge_exports.ps1을 찾을 수 없습니다."
}

# 3) 임시 파일 정리 (선택사항)
Write-Host "[clean] 임시 파일 정리 중..."
try {
    if (Test-Path "temp_repo") {
        Write-Host "[clean] temp_repo 발견, 정리 여부를 확인하세요."
    }
    
    # 로그 파일이 너무 크면 정리 (100MB 이상)
    if (Test-Path "logs") {
        Get-ChildItem logs -File | Where-Object { $_.Length -gt 100MB } | ForEach-Object {
            Write-Host "[clean] 대용량 로그 파일 발견: $($_.Name) ($([math]::Round($_.Length/1MB, 2))MB)"
        }
    }
    Write-Host "[clean] 임시 파일 정리 완료"
} catch {
    Write-Warning "[clean] 임시 파일 정리 중 오류: $($_.Exception.Message)"
}

Write-Host ""
Write-Host "[clean] 전체 청소 완료"
Write-Host "====================="