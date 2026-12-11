param([string]$Out, [string]$Header = "")
$t = Get-Clipboard -Raw
if ($null -eq $t) { Write-Error "clipboard is empty"; exit 1 }
$t = $t -replace "\r\n", "`n"
$body = if ($Header -ne "") { $Header + "`n`n" + $t } else { $t }
Set-Content -LiteralPath $Out -Value $body -Encoding UTF8 -NoNewline
Write-Output ("WROTE " + $Out + " chars=" + $t.Length)