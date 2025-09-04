Param([string]$Path)
$ErrorActionPreference = "Stop"
if (-not $Path) { throw "Path required" }

$b64 = "$Path.b64"
[IO.File]::WriteAllText($b64, [Convert]::ToBase64String([IO.File]::ReadAllBytes($Path)))
$ts = Get-Date -Format "yyyyMMdd-HHmmss"
$url = gh gist create $b64 -d "AI-LEE full snapshot (base64) $ts" --filename ([IO.Path]::GetFileName($b64)) --public
$url | Tee-Object -FilePath "exports\last_snapshot_url.txt"
Write-Host "[SNAPSHOT-B64] $url"