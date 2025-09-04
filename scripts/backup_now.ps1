Param(
    [ValidateSet("zip","tgz")] [string]$Format = "zip",
    [int]$KeepBackups = 10
)
$ErrorActionPreference="Stop"

$ts = Get-Date -Format "yyyyMMdd-HHmmss"
$dir = "exports"
New-Item -ItemType Directory -Force -Path $dir | Out-Null

Write-Host "[backup] 수동 백업 생성 시작 ($Format 형식)"

# 제외 패턴
$ex = @(".git",".venv","node_modules","__pycache__","exports","logs","vault","temp_repo")

# 백업 파일명
if ($Format -eq "zip") {
    $out = Join-Path $dir ("backup-$ts.zip")
    if (Test-Path $out) { Remove-Item $out -Force }
    
    # PowerShell 기본 압축 사용
    try {
        Compress-Archive -Path * -DestinationPath $out -CompressionLevel Optimal -Force -Exclude $ex 2>$null
    } catch {
        Write-Warning "Compress-Archive 실패, tar 시도 중..."
        if (Get-Command tar -ErrorAction SilentlyContinue) {
            tar.exe -czf $out --exclude=.git --exclude=.venv --exclude=node_modules --exclude=__pycache__ --exclude=exports --exclude=logs --exclude=vault --exclude=temp_repo .
        } else {
            throw "zip과 tar 모두 실패했습니다."
        }
    }
} else {
    $out = Join-Path $dir ("backup-$ts.tgz")
    if (-not (Get-Command tar -ErrorAction SilentlyContinue)) {
        throw "tar 명령을 찾을 수 없습니다."
    }
    tar.exe -czf $out --exclude=.git --exclude=.venv --exclude=node_modules --exclude=__pycache__ --exclude=exports --exclude=logs --exclude=vault --exclude=temp_repo .
}

Write-Host "[backup] 생성: $out"

# 보존 규칙 적용
if (Test-Path "scripts/purge_exports.ps1") {
    Write-Host "[backup] 백업 정리 실행 중..."
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts/purge_exports.ps1" -KeepBackups $KeepBackups
} else {
    Write-Warning "[backup] purge_exports.ps1을 찾을 수 없습니다."
}

Write-Host "[backup] 완료"