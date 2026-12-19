$ErrorActionPreference = "Continue"
$paths = @("$env:APPDATA\xdg.config\.wrangler\config\default.toml", "$env:USERPROFILE\.wrangler\config\default.toml")
$t = $null
foreach ($p in $paths) {
  if (Test-Path $p) {
    $c = Get-Content $p -Raw
    if ($c -match 'oauth_token\s*=\s*"([^"]+)"') { $t = $Matches[1]; break }
  }
}
if (-not $t) { Write-Output "NO_TOKEN_FOUND"; exit 1 }
$h = @{ Authorization = "Bearer $t" }
$acct = "a97b83c8638576d26a2f530bbd3ca7b4"
try {
  $g = Invoke-RestMethod -Uri "https://api.cloudflare.com/client/v4/accounts/$acct/workers/subdomain" -Headers $h -Method Get
  Write-Output ("GET success=" + $g.success + " subdomain=" + $g.result.subdomain)
} catch { Write-Output ("GET ERR: " + $_.Exception.Message); if ($_.ErrorDetails.Message) { Write-Output $_.ErrorDetails.Message } }
foreach ($name in @("crash-relay", "crashbot-relay")) {
  try {
    $r = Invoke-RestMethod -Uri "https://api.cloudflare.com/client/v4/accounts/$acct/workers/subdomain" -Headers $h -Method Put -Body ('{"subdomain":"' + $name + '"}') -ContentType "application/json"
    Write-Output ("PUT $name success=" + $r.success + " subdomain=" + $r.result.subdomain)
    if ($r.success) { break }
  } catch {
    Write-Output ("PUT $name ERR: " + $_.Exception.Message)
    if ($_.ErrorDetails.Message) { Write-Output $_.ErrorDetails.Message }
  }
}