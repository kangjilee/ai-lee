Param([switch]$Full)
$ErrorActionPreference="Stop"

$ts = Get-Date -Format "yyyyMMdd-HHmmss"
$root = (Get-Location).Path
$outDir = "exports"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$out = Join-Path $outDir "FULL_CODE_$ts.txt"

# 제외 규칙
$dirEx = @(".git",".venv","node_modules","__pycache__","exports","vault","temp_repo","logs","memory/summaries")
$fileEx = @("*.sqlite","*.db","*.bin","*.tgz","*.zip",".env",".env.*","memory/session_*.txt")
if ($Full) { 
    $dirEx = @(".git")
    $fileEx = @() 
}

# 수집할 확장자
$inc = @("*.py","*.md","*.txt","*.json","*.yaml","*.yml","*.toml","*.ini","*.sh","*.ps1","*.bat",".gitignore",".gitattributes")

# 빈 파일 생성
"" | Out-File $out -Encoding utf8

# 파일 수집 및 처리
Get-ChildItem $root -Recurse -File -Include $inc | ForEach-Object {
    $rel = $_.FullName.Substring($root.Length).TrimStart('\','/')
    
    # 디렉터리 제외 확인
    $skipDir = $false
    foreach($d in $dirEx) { 
        if ($rel -like "$d*") { 
            $skipDir = $true
            break 
        } 
    }
    if ($skipDir) { return }
    
    # 파일 제외 확인
    $skipFile = $false
    foreach($f in $fileEx) { 
        if ($_.Name -like $f) { 
            $skipFile = $true
            break 
        } 
    }
    if ($skipFile) { return }
    
    # 파일 내용 추가
    "===== FILE: $($_.FullName.Replace('\','/')) =====" | Add-Content $out -Encoding utf8
    Get-Content $_.FullName -Encoding utf8 | Add-Content $out -Encoding utf8
    "" | Add-Content $out -Encoding utf8
}

# Gist 업로드
$desc = "AI-LEE FULL CODE $ts (single-file concat)"
$url = gh gist create $out -d $desc --filename (Split-Path $out -Leaf) --public
$url | Tee-Object -FilePath (Join-Path $outDir "last_full_code_gist.txt")
Write-Host "[PUBLISH-GIST:SINGLE] $url"