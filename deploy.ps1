$ErrorActionPreference = "Stop"

Write-Host "`n=== BEISHAMBA DEPLOY ===" -ForegroundColor Green

# Hakikisha tuko kwenye branch sahihi
$branch = git branch --show-current
if ($branch -ne "main") {
    Write-Host "ERROR: Branch si main." -ForegroundColor Red
    exit 1
}

# Hakikisha .env haijawahi kuingizwa Git
$trackedEnv = git ls-files | Where-Object {
    $_ -match '(^|/)\.env($|\.)' -and $_ -ne ".env.example"
}
if ($trackedEnv) {
    Write-Host "ERROR: Kuna .env file inayofuatiliwa na Git. Hakuna push iliyofanyika." -ForegroundColor Red
    exit 1
}

# Ongeza mabadiliko
git add -A
if ($LASTEXITCODE -ne 0) { exit 1 }

# Angalia kama kuna mabadiliko
git diff --cached --quiet
if ($LASTEXITCODE -eq 0) {
    Write-Host "Hakuna mabadiliko mapya ya kutuma." -ForegroundColor Yellow
    exit 0
}

# Commit
$message = Read-Host "Andika ujumbe wa mabadiliko (Enter kwa default)"
if ([string]::IsNullOrWhiteSpace($message)) {
    $message = "Update BeiShamba"
}

git commit -m $message
if ($LASTEXITCODE -ne 0) { exit 1 }

# Push GitHub
git push origin main
if ($LASTEXITCODE -ne 0) {
    Write-Host "Push imeshindwa. Angalia GitHub connection." -ForegroundColor Red
    exit 1
}

Write-Host "`nSUCCESS! Code imetumwa GitHub." -ForegroundColor Green
Write-Host "Railway itaanza deployment automatically." -ForegroundColor Cyan
