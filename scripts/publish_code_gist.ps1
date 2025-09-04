Param([switch]$Full)
$ErrorActionPreference="Stop"
function TS { Get-Date -Format "yyyyMMdd-HHmmss" }
$ts = TS
$root = (Resolve-Path ".").Path
$outDir = "exports"; New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$out = Join-Path $outDir ("FULL_CODE_" + $ts + ".txt")

# 제외 규칙(SAFE) / FULL 모드면 거의 다 포함(.git만 제외 권장)
$dirEx = @(".git",".venv","node_modules","__pycache__","exports","vault","temp_repo","logs")
$fileEx = @("*.sqlite","*.db","*.bin","*.tgz","*.zip",".env",".env.*")
if ($Full) { $dirEx = @(".git"); $fileEx = @() }

# 수집할 확장자(필요시 추가)
$inc = "*.py","*.md","*.txt","*.json","*.yaml","*.yml","*.toml","*.ini","*.sh","*.ps1","*.bat",".gitignore",".gitattributes"

# 전체 텍스트 파일을 하나의 파일로 합치기
Get-ChildItem $root -Recurse -File -Include $inc `
| Where-Object {
    $rel=$_.FullName.Substring($root.Length).TrimStart('\','/')
    -not ($dirEx | ForEach-Object { $rel -like "$_*" }) -and
    -not ($fileEx | ForEach-Object { $_.Name -like $_ })
  } `
| Sort-Object FullName `
| ForEach-Object {
    "===== FILE: $($_.FullName.Replace('\','/')) =====" | Out-File $out -Append -Encoding utf8
    Get-Content $_.FullName -Encoding utf8 | Out-File $out -Append -Encoding utf8
    "`n" | Out-File $out -Append -Encoding utf8
  }

# 8MB 초과하면 파일별 Gist(배치)로 분할 업로드
$limit = 8MB
if ((Get-Item $out).Length -gt $limit) {
  Remove-Item $out -ErrorAction SilentlyContinue
  $files = Get-ChildItem $root -Recurse -File -Include $inc `
    | Where-Object {
        $rel=$_.FullName.Substring($root.Length).TrimStart('\','/')
        -not ($dirEx | ForEach-Object { $rel -like "$_*" }) -and
        -not ($fileEx | ForEach-Object { $_.Name -like $_ })
      }
  $batch=80; $links=@()
  for ($i=0; $i -lt $files.Count; $i+=$batch) {
    $chunk=$files[$i..([Math]::Min($i+$batch-1,$files.Count-1))] | ForEach-Object { $_.FullName }
    $desc = "AI-LEE full code batch $(TS) #$([int]($i/$batch)+1)"
    $url = gh gist create $chunk -d $desc --public
    $links += $url
  }
  $links -join "`n" | Tee-Object -FilePath (Join-Path $outDir "last_full_code_gist.txt")
  Write-Host "[PUBLISH-GIST:BATCH]" ($links -join " ")
} else {
  $url = gh gist create $out -d "AI-LEE FULL CODE $(TS) (single-file concat)" --filename ([IO.Path]::GetFileName($out)) --public
  $url | Tee-Object -FilePath (Join-Path $outDir "last_full_code_gist.txt")
  Write-Host "[PUBLISH-GIST:SINGLE]" $url
}