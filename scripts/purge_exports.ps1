Param(
    [int]$KeepBackups = 10
)
$ErrorActionPreference="Stop"

$root = (Resolve-Path ".").Path
$dir  = Join-Path $root "exports"

if (-not (Test-Path $dir)) { 
    Write-Host "[purge] exports/ 없음"
    exit 0 
}

Write-Host "[purge] exports/ cleanup started (keeping $KeepBackups backups)"

# 1) 패치 파일 전부 제거
$patchFiles = Get-ChildItem $dir -File -Include "*.patch" -Recurse
$patchCount = $patchFiles.Count
$patchFiles | ForEach-Object { Remove-Item $_.FullName -Force }

# 2) 백업 보존: backup-*.zip / backup-*.tgz 중 "최근 $KeepBackups"만 남기고 삭제
$backups = Get-ChildItem $dir -File | Where-Object { $_.Name -like "backup-*" -and ($_.Extension -eq ".zip" -or $_.Extension -eq ".tgz") } | Sort-Object LastWriteTime -Descending
$toDelete = $backups | Select-Object -Skip $KeepBackups
$deleteCount = $toDelete.Count
$toDelete | ForEach-Object { Remove-Item $_.FullName -Force }

# 3) 로그
Write-Host "[purge] patch deleted: $patchCount files"
Write-Host "[purge] backup total: $($backups.Count) / deleted: $deleteCount / kept: $([Math]::Min($KeepBackups,$backups.Count))"
Write-Host "[purge] completed"