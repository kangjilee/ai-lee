Param()
$ErrorActionPreference = "Stop"
$ts = Get-Date -Format "yyyyMMdd-HHmmss"
$dir = "exports"
$tgz = Join-Path $dir "ai-lee_snapshot_$ts.tgz"
New-Item -ItemType Directory -Force -Path $dir | Out-Null

tar.exe -czf $tgz --exclude=.git --exclude=.venv --exclude=node_modules --exclude=__pycache__ `
    --exclude=exports --exclude=logs --exclude=vault --exclude=temp_repo `
    --exclude=memory/summaries --exclude=memory/session_*.txt `
    --exclude='*.sqlite' --exclude='*.db' --exclude='*.tgz' --exclude='*.zip' --exclude='*.bin' .

# gh 로그인 체크
gh auth status | Out-Null

# 로그인 사용자
$USER = (gh api user -q ".login").Trim()
if (-not $USER) { throw "Cannot get GitHub username" }
$REPO = "$USER/ai-lee-snapshots"

# 리포 없으면 생성(비공개)
if (-not (gh repo view $REPO 2>$null)) {
  gh repo create ai-lee-snapshots --private -y | Out-Null
}

$TAG   = "snap-$ts"
$TITLE = "AI-LEE snapshot $ts"

gh release create $TAG -R $REPO -t $TITLE -n "Automated full snapshot" 2>$null | Out-Null
gh release upload  $TAG -R $REPO $tgz --clobber | Out-Null

$URL = "https://github.com/$REPO/releases/tag/$TAG"
$URL | Tee-Object -FilePath (Join-Path $dir "last_snapshot_url.txt")
Write-Host "[SNAPSHOT] $URL"