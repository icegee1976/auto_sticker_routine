param(
    [string]$Config = ".\automation\config.json",
    [int]$Sets = 3,
    [int]$Count = 24,
    [switch]$Mock,
    [switch]$Upload,
    [switch]$Submit,
    [switch]$UploadNonInteractive,
    [int]$UploadFormTimeoutSeconds = 300,
    [int]$UploadKeepOpenSeconds = 0,
    [switch]$IgnoreThemeMemory,
    [switch]$RecordMockMemory
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$EnvPath = Join-Path $Root ".env"

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.UTF8Encoding]::new()
[Environment]::SetEnvironmentVariable("PYTHONIOENCODING", "utf-8", "Process")

if (Test-Path $EnvPath) {
    Get-Content -LiteralPath $EnvPath | ForEach-Object {
        $line = $_.Trim()
        if (-not $line -or $line.StartsWith("#") -or -not $line.Contains("=")) { return }
        $parts = $line.Split("=", 2)
        $name = $parts[0].Trim()
        $value = $parts[1].Trim().Trim('"')
        if ($name) {
            [Environment]::SetEnvironmentVariable($name, $value, "Process")
        }
    }
}

$LogDir = Join-Path $Root "runs\logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$LogPath = Join-Path $LogDir "daily-$Stamp.log"

function Stop-WithLog {
    param([string]$Message)
    $Message | Tee-Object -FilePath $LogPath -Append
    throw $Message
}

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    $python = Get-Command py -ErrorAction SilentlyContinue
}
if (-not $python) {
    Stop-WithLog "Python was not found. Install Python 3.11+ before running automation."
}

if (-not $Mock) {
    $openAiKey = [Environment]::GetEnvironmentVariable("OPENAI_API_KEY", "Process")
    if (-not $openAiKey -or $openAiKey -match "replace_with|your_openai_api_key") {
        Stop-WithLog "OPENAI_API_KEY is not configured. Add it to $EnvPath before running production automation."
    }
}

$argsList = @("-m", "automation.daily_pipeline", "--config", $Config, "--sets", "$Sets", "--count", "$Count")
if ($Mock) { $argsList += "--mock" }
if ($Upload) { $argsList += "--upload" }
if ($Submit) { $argsList += "--submit" }
if ($UploadNonInteractive) { $argsList += "--upload-non-interactive" }
if ($UploadFormTimeoutSeconds) { $argsList += @("--upload-form-timeout-seconds", "$UploadFormTimeoutSeconds") }
if ($UploadKeepOpenSeconds) { $argsList += @("--upload-keep-open-seconds", "$UploadKeepOpenSeconds") }
if ($IgnoreThemeMemory) { $argsList += "--ignore-theme-memory" }
if ($RecordMockMemory) { $argsList += "--record-mock-memory" }

Push-Location $Root
try {
    Write-Host "Running daily LINE sticker automation..."
    Write-Host "Log: $LogPath"
    & $python.Source @argsList 2>&1 | Tee-Object -FilePath $LogPath
    if ($LASTEXITCODE -ne 0) {
        throw "Automation failed with exit code $LASTEXITCODE"
    }
} finally {
    Pop-Location
}
