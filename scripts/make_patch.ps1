Param(
    [switch]$Gist
)
$ErrorActionPreference="Stop"

$ts = Get-Date -Format "yyyyMMdd-HHmmss"
$dir = "exports"
New-Item -ItemType Directory -Force -Path $dir | Out-Null

$out = Join-Path $dir ("ai-lee_${ts}.patch")

Write-Host "[patch] 패치 파일 생성 중: $out"

try {
    # 최신 커밋의 패치 생성
    git show --patch --stat | Out-File -FilePath $out -Encoding UTF8
    Write-Host "[patch] 패치 생성 완료: $out"
    
    # 선택적 Gist 업로드
    if ($Gist -or $env:PATCH_GIST -eq "1") {
        Write-Host "[patch] Gist 업로드 시도 중..."
        if (Get-Command gh -ErrorAction SilentlyContinue) {
            $filename = Split-Path $out -Leaf
            $gistUrl = gh gist create $out -d "AI-LEE patch $ts" --filename $filename --public
            if ($gistUrl) {
                $gistUrl | Out-File -FilePath (Join-Path $dir "last_gist_url.txt") -Encoding UTF8
                Write-Host "[patch] Gist 업로드 성공: $gistUrl"
            }
        } else {
            Write-Warning "[patch] gh CLI를 찾을 수 없습니다. Gist 업로드 건너뜀"
        }
    }
    
    Write-Host "[patch] 완료"
    
} catch {
    Write-Error "[patch] 실패: $($_.Exception.Message)"
    exit 1
}