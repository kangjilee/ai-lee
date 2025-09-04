Param()
$ErrorActionPreference="Stop"

Write-Host "[smoke] AI-LEE 스모크 테스트 실행"
Write-Host "================================="

# 1) 메모리 테스트 (핵심 유지 스크립트)
if (Test-Path "scripts\test_memory_enhanced.py") {
    Write-Host "[smoke] 메모리 테스트 실행 중..."
    try {
        python scripts\test_memory_enhanced.py
    } catch {
        Write-Warning "[smoke] 메모리 테스트 실패: $($_.Exception.Message)"
    }
    Write-Host ""
}

# 2) 스모크 테스트 (smoke_test.py)
if (Test-Path "smoke_test.py") {
    Write-Host "[smoke] 기본 스모크 테스트 실행 중..."
    try {
        python smoke_test.py
    } catch {
        Write-Warning "[smoke] 스모크 테스트 실패: $($_.Exception.Message)"
    }
    Write-Host ""
}

# 3) YAML 기반 평가
if (Test-Path "evals\smoke.yaml") {
    Write-Host "[smoke] YAML 평가 파일 내용:"
    Write-Host "---"
    Get-Content "evals\smoke.yaml"
    Write-Host "---"
    Write-Host ""
}

Write-Host "[smoke] 스모크 테스트 완료"