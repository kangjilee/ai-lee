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
    # staged changes 확인
    $stagedChanges = git diff --staged --quiet 2>$null
    $LASTEXITCODE = 0  # PowerShell에서 git 종료 코드 리셋
    
    if ($LASTEXITCODE -eq 0) {
        # staged changes가 없으면 HEAD와의 diff 생성
        Write-Host "[INFO] No staged changes, creating patch from HEAD" -ForegroundColor Yellow
        $diffOutput = git diff --no-ext-diff --binary HEAD 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $diffOutput) {
            Write-Host "[WARN] No changes detected, creating empty patch" -ForegroundColor Yellow
            "# No changes detected at $ts" | Out-File -FilePath $patchFile -Encoding UTF8
        } else {
            $diffOutput | Out-File -FilePath $patchFile -Encoding UTF8
        }
    } else {
        # staged changes가 있으면 staged diff 생성
        Write-Host "[INFO] Creating patch from staged changes" -ForegroundColor Cyan
        git diff --no-ext-diff --binary --staged | Out-File -FilePath $patchFile -Encoding UTF8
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

# Gist 생성 (비공개)
$gistUrl = ""
if ($patchSize -gt 0 -and $maskedSize -gt 0) {
    try {
        # 패치에 내용이 있을 때만 업로드
        $gistUrl = gh gist create $patchFile --description "AI-LEE patch $ts (auto-generated)" --private --filename "ai-lee_$ts.patch" 2>$null
        
        if ($gistUrl) {
            Write-Host "[SUCCESS] Gist created successfully" -ForegroundColor Green
        } else {
            throw "Failed to create gist"
        }
    } catch {
        Write-Host "[ERROR] Failed to create gist, falling back to local storage" -ForegroundColor Yellow
        $gistUrl = "file://$PWD/$patchFile"
    }
} else {
    Write-Host "[WARN] Empty patch, creating placeholder gist" -ForegroundColor Yellow
    "# Empty patch generated at $ts" | Out-File -FilePath $patchFile -Encoding UTF8
    $gistUrl = "file://$PWD/$patchFile"
}

# URL 저장
$gistUrl | Out-File -FilePath "exports/last_gist_url.txt" -Encoding UTF8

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