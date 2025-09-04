# AI-LEE 자동 패치 생성 및 Gist 업로드 스크립트 (PowerShell)
# 역할: 현재 커밋/staged 변경사항을 패치로 생성하고 비공개 Gist로 업로드

param(
    [switch]$Verbose = $false
)

# 에러 발생시 중단
$ErrorActionPreference = "Stop"

# 타임스탬프 생성
$ts = Get-Date -Format "yyyyMMdd-HHmmss"

# exports 디렉토리 생성
if (-not (Test-Path "exports")) {
    New-Item -ItemType Directory -Path "exports" -Force | Out-Null
}

Write-Host "[INFO] Generating patch for timestamp: $ts" -ForegroundColor Green

# Git 변경사항 확인 및 패치 생성
$patchFile = "exports/ai-lee_$ts.patch"

try {
    # 현재 커밋에 대한 패치 생성 (HEAD~1..HEAD)
    Write-Host "[INFO] Creating patch for current commit (HEAD~1..HEAD)" -ForegroundColor Cyan
    
    # 첫 커밋인지 확인
    $hasParent = git rev-parse --verify HEAD~1 2>$null
    if ($LASTEXITCODE -eq 0) {
        # HEAD~1이 존재하면 diff 사용
        git diff --no-ext-diff --binary HEAD~1..HEAD | Out-File -FilePath $patchFile -Encoding UTF8
    } else {
        # 첫 커밋이면 git show 사용
        Write-Host "[INFO] First commit detected, using git show HEAD" -ForegroundColor Yellow
        git show --no-ext-diff --binary --format=format: HEAD | Out-File -FilePath $patchFile -Encoding UTF8
    }
    
    # 패치가 비어있는지 확인
    $patchContent = Get-Content -Path $patchFile -Raw -ErrorAction SilentlyContinue
    if (-not $patchContent -or $patchContent.Trim() -eq "") {
        Write-Host "[WARN] No changes in current commit, creating placeholder" -ForegroundColor Yellow
        "# No changes in current commit at $ts" | Out-File -FilePath $patchFile -Encoding UTF8
    }
} catch {
    Write-Host "[WARN] Git diff failed, creating empty patch" -ForegroundColor Yellow
    "# Git diff failed at $ts" | Out-File -FilePath $patchFile -Encoding UTF8
}

# 파일 크기 확인
$patchSize = (Get-Item $patchFile).Length
Write-Host "[INFO] Generated patch size: $patchSize bytes" -ForegroundColor Green

# 민감정보 마스킹
Write-Host "[INFO] Applying security filters..." -ForegroundColor Green

# 원본 백업
Copy-Item $patchFile "$patchFile.orig"

# 패치 파일 내용 읽기
$content = Get-Content -Path $patchFile -Raw -Encoding UTF8

# 민감정보 패턴 마스킹
# API 키, 시크릿, 토큰 등을 REDACTED로 치환
$content = $content -replace '(API[_-]?KEY|SECRET|TOKEN|PASSWORD)\s*=\s*\S+', '$1=REDACTED'

# 추가 민감정보 패턴들
$content = $content -replace '(PRIVATE[_-]?KEY|CLIENT[_-]?SECRET|ACCESS[_-]?TOKEN)\s*=\s*\S+', '$1=REDACTED'

# GitHub Personal Access Token 패턴
$content = $content -replace 'ghp_[a-zA-Z0-9]{36}', 'ghp_REDACTED'

# OpenAI API Key 패턴
$content = $content -replace 'sk-[a-zA-Z0-9]{48}', 'sk-REDACTED'

# 마스킹된 내용 저장
$content | Out-File -FilePath $patchFile -Encoding UTF8 -NoNewline

# 마스킹 후 크기 확인
$maskedSize = (Get-Item $patchFile).Length
Write-Host "[INFO] Patch size after masking: $maskedSize bytes" -ForegroundColor Green

# GitHub CLI 확인
$ghInstalled = Get-Command gh -ErrorAction SilentlyContinue
if (-not $ghInstalled) {
    Write-Host "[ERROR] GitHub CLI (gh) is not installed" -ForegroundColor Red
    Write-Host "Install with: winget install GitHub.cli" -ForegroundColor Yellow
    exit 1
}

# GitHub CLI 인증 확인
try {
    gh auth status 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "Not authenticated"
    }
} catch {
    Write-Host "[ERROR] Not authenticated with GitHub CLI" -ForegroundColor Red
    Write-Host "Run: gh auth login" -ForegroundColor Yellow
    exit 1
}

Write-Host "[INFO] GitHub CLI authenticated, creating private gist..." -ForegroundColor Green

# --- TLS 1.2 강제 (일부 환경 필수) ---
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

# Gist 생성 (비공개) - 3단계 폴백 순서
$gistUrl = ""
if ($patchSize -gt 0 -and $maskedSize -gt 0) {
    $full  = (Resolve-Path $patchFile).Path
    $fname = Split-Path $full -Leaf

    function Save-GistUrl($u) {
      if ($u -and $u -match '^https://gist\.github\.com/') {
        Write-Host "Gist: $u" -ForegroundColor Green
        Set-Content -Path "exports\last_gist_url.txt" -Value $u
        return $true
      }
      return $false
    }

    # 1) 기본: gh gist create (비공개 = --public 사용하지 않음)
    $gist = gh gist create $full -d "AI-LEE patch $ts" --filename $fname 2>&1
    if (Save-GistUrl $gist) { 
        $gistUrl = $gist.Trim()
    } else {
        Write-Host "[WARN] gh gist create failed (exit=$LASTEXITCODE). trying gh api fallback..." -ForegroundColor Yellow

        # 2) gh api POST /gists 폴백 (비공개)
        $body = @{
          description = "AI-LEE patch $ts"
          public      = $false
          files       = @{ $fname = @{ content = (Get-Content -Raw -LiteralPath $full) } }
        } | ConvertTo-Json -Depth 6

        try {
          $resp = $body | gh api -X POST /gists --input - 2>&1
          $url  = ($resp | ConvertFrom-Json).html_url
          if (Save-GistUrl $url) { 
              $gistUrl = $url
          } else {
              Write-Host "[WARN] gh api returned: $resp" -ForegroundColor Yellow
              throw "gh api failed"
          }
        } catch {
          Write-Host "[WARN] gh api exception: $($_.Exception.Message)" -ForegroundColor Yellow

          # 3) 최종 폴백: 직접 HTTP (Invoke-RestMethod)
          try {
            $token = gh auth token
            $hdrs  = @{ Authorization="token $token"; "User-Agent"="ai-lee"; Accept="application/vnd.github+json" }
            $resp2 = Invoke-RestMethod -Method Post -Uri "https://api.github.com/gists" `
                     -Headers $hdrs -Body $body -ContentType "application/json; charset=utf-8"
            if (Save-GistUrl $resp2.html_url) {
                $gistUrl = $resp2.html_url
            } else {
                throw "Direct HTTP failed"
            }
          } catch {
            Write-Host "[ERROR] All upload methods failed" -ForegroundColor Red
            Write-Host "Local: $full" -ForegroundColor Yellow
            $gistUrl = "file://$PWD/$patchFile"
          }
        }
    }
} else {
    Write-Host "[WARN] Empty patch, creating placeholder gist" -ForegroundColor Yellow
    "# Empty patch generated at $ts" | Out-File -FilePath $patchFile -Encoding UTF8
    $gistUrl = "file://$PWD/$patchFile"
}

# URL 저장 (이미 각 단계에서 저장되므로 중복 제거)

# 콘솔 출력 (Git hook에서 보기 쉽도록)
Write-Host ""
Write-Host "======================================" -ForegroundColor Cyan
Write-Host "🔗 Gist: $gistUrl" -ForegroundColor White
Write-Host "📁 Local: $patchFile" -ForegroundColor White  
Write-Host "⏰ Timestamp: $ts" -ForegroundColor White
Write-Host "======================================" -ForegroundColor Cyan
Write-Host ""

# 성공 종료
exit 0