$ErrorActionPreference = "Stop"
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
try {
  $r = Invoke-RestMethod -Uri "https://api.cloudflare.com/client/v4/accounts/a97b83c8638576d26a2f530bbd3ca7b4/workers/subdomain" -Headers $h -Method Put -Body '{"subdomain":"crash-relay"}'
  Write-Output ("success=" + $r.success + " subdomain=" + $r.result.subdomain + " errors=" + ($r.errors | ConvertTo-Json -Compress))
} catch {
  Write-Output ("ERR: " + $_.Exception.Message)
  if ($_.ErrorDetails.Message) { Write-Output $_.ErrorDetails.Message }
}