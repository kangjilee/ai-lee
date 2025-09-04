Param(
  [switch]$Full
)
$ErrorActionPreference = "Stop"

function Get-Timestamp { (Get-Date -Format "yyyyMMdd-HHmmss") }

$TS   = Get-Timestamp
$ROOT = (Resolve-Path ".").Path
$DEST = Join-Path $ROOT ("temp_repo\code_" + $TS)

New-Item -ItemType Directory -Force -Path $DEST | Out-Null

# 1) 복사 규칙
$defaultExcludes = @(".git",".venv","node_modules","__pycache__","exports","logs","vault","temp_repo","memory/summaries")
$defaultFileEx   = @("*.sqlite","*.db","*.bin","*.tgz","*.zip",".env",".env.*","memory/session_*.txt")

# .publishignore 적용(선택)
$pubIgnore = Join-Path $ROOT ".publishignore"
$extraExcludes = @()
if (Test-Path $pubIgnore) {
  $extraExcludes = Get-Content $pubIgnore | Where-Object { $_ -and -not $_.StartsWith("#") }
}

$excludeDirs = if ($Full) { @(".git") } else { $defaultExcludes + $extraExcludes }
$excludeFiles = if ($Full) { @() } else { $defaultFileEx }

# 2) 전체 복사 (디렉터리/파일 제외 적용)
Get-ChildItem $ROOT -Recurse -Force | ForEach-Object {
  $rel = Resolve-Path $_.FullName | ForEach-Object { $_.Path.Substring($ROOT.Length).TrimStart('\','/') }
  if ($rel -eq "") { return }
  foreach($d in $excludeDirs) { if ($rel -like "$d*") { return } }
  foreach($f in $excludeFiles) { if ($_ -is [IO.FileInfo] -and $_.Name -like $f) { return } }

  $target = Join-Path $DEST $rel
  if ($_ -is [IO.DirectoryInfo]) {
    New-Item -ItemType Directory -Force -Path $target | Out-Null
  } else {
    New-Item -ItemType Directory -Force -Path ([IO.Path]::GetDirectoryName($target)) | Out-Null
    Copy-Item $_.FullName $target -Force
  }
}

# 3) .gitignore(가독/보안용, SAFE 모드일 때만)
if (-not $Full) {
  @"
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
"@ | Set-Content -Encoding UTF8 (Join-Path $DEST ".gitignore")
}

# 4) Git 초기화/커밋
Push-Location $DEST
git init
git add .
git commit -m ("code snapshot " + $TS)

# 5) 공개 리포 생성/푸시
$USER = (gh api user -q ".login")
$REPO = "$USER/ai-lee-code-snapshots"
if (-not (gh repo view $REPO 2>$null)) {
  gh repo create "ai-lee-code-snapshots" --public -y | Out-Null
}

$BR = "snap-$TS"
git branch -M $BR
git remote add origin "https://github.com/$REPO.git"
git push -u origin $BR

# 6) 태그와 URL 출력
git tag $BR
git push origin $BR

$URL = "https://github.com/$REPO/tree/$BR"
Pop-Location

New-Item -ItemType Directory -Force -Path (Join-Path $ROOT "exports") | Out-Null
$LAST = Join-Path $ROOT "exports\last_code_snapshot_url.txt"
$URL | Tee-Object -FilePath $LAST
Write-Host "[PUBLISH] $URL"