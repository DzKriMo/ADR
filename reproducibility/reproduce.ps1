# One-command offline reproducibility wrapper for Windows PowerShell (zero API keys required).
# Usage: .\reproducibility\reproduce.ps1 [fast|verify-only|full]
param(
    [ValidateSet("fast", "verify-only", "full")]
    [string]$Mode = "fast",
    [switch]$SkipReports
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Push-Location $RepoRoot
try {
    $argsList = @("reproducibility/reproduce.py", "--mode", $Mode)
    if ($SkipReports) { $argsList += "--skip-reports" }
    & python @argsList
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
