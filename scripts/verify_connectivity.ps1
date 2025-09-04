param([string]$BaseUrl=$env:AI_BASE_URL, [string]$ApiKey=$env:AI_API_KEY)
if(-not $BaseUrl){ $BaseUrl="http://127.0.0.1:1234/v1" }

$ok=$false;$msg=""
try{
  $res=Invoke-WebRequest -Uri "$($BaseUrl.TrimEnd('/'))/models" -Headers @{Authorization="Bearer $ApiKey"} -UseBasicParsing -TimeoutSec 3
  $ok = $res.StatusCode -eq 200
}catch{ $msg=$_.Exception.Message }

$latest = Get-ChildItem .\exports -File | Where-Object { $_.Name -match "\.(zip|tgz|tar\.gz)$" } |
  Sort-Object LastWriteTime -Descending | Select-Object -First 1

$out = @{
  ts=(Get-Date).ToString("s")
  base_url=$BaseUrl
  llm_ok=$ok
  llm_err=$msg
  latest_backup=if($latest){$latest.Name}else{$null}
  latest_backup_time=if($latest){$latest.LastWriteTime.ToString("s")}else{$null}
}
$json = $out | ConvertTo-Json -Compress
"$json" | Add-Content RUNLOG.md
Write-Output $json